from contextlib import closing
"""Local inference for uneven business lists. Changes are previewed before queueing."""
import csv
import re
import io
import zipfile
import sqlite3
import difflib
from collections import Counter
from functools import lru_cache

import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
import finder
from sheets import clean, GST

ALIASES={
    'name':'company name|company|business name|client name|party name|customer name|trade name|legal name|name of firm|name of party|client|organisation|organization|customer|buyer|party|dealer name|vendor name|firm|account name|account ledger|ledger name|ledger|supplier|consignee|retailer|distributor|buyer name|billing name|name|business|company legal name|party ledger|cmpny nm|c name|vendor|client firm|firm name|trade style|व्यापार नाम|कंपनी का नाम|नाम',
    'city':'city|town|district|dist|distt|city name|town name|place|location|bill city|billing city|station|शहर|जिला',
    'state':'state|state name|province|region|billing state|place of supply|राज्य',
    'gst':'gst in|gst|gstin uin|gst number|gst no|gstn|gst registration number|gstin number|gst id|gst code|gsg|gstr|gstin no|party gstin|gst num|जीएसटी',
    'website':'website|website url|web site|company website|url|domain|web|homepage',
    'mobile':'mobile|mobile number|phone|phone no|mobile no|cell|mob|contact number|whatsapp|telephone|tel|contact no'
}
STATE_NAMES='Jammu and Kashmir|Himachal Pradesh|Punjab|Chandigarh|Uttarakhand|Haryana|Delhi|Rajasthan|Uttar Pradesh|Bihar|Sikkim|Arunachal Pradesh|Nagaland|Manipur|Mizoram|Tripura|Meghalaya|Assam|West Bengal|Jharkhand|Odisha|Chhattisgarh|Madhya Pradesh|Gujarat|Daman and Diu|Dadra and Nagar Haveli and Daman and Diu|Maharashtra|Andhra Pradesh|Karnataka|Goa|Lakshadweep|Kerala|Tamil Nadu|Puducherry|Andaman and Nicobar Islands|Telangana|Andhra Pradesh|Ladakh'.split('|')
STATE_BY_CODE={f'{i:02}':s for i,s in enumerate(STATE_NAMES,1)}
STATES={finder.key(s):s for s in STATE_NAMES}
CITIES={finder.region(x) for x in 'Mumbai|Chennai|Delhi|New Delhi|Bengaluru|Bengaluru Urban|Kolkata|Karnal|Panchkula|Chandigarh|Mohali|Lucknow|Patna|Jaipur|Hyderabad|Ahmedabad|Gurgaon|Noida|Surat|Ahmedabad|Indore|Agra|Pune|Ludhiana|Thane|Chandigarh|Kanpur|Rajkot|Nagpur|Bhopal|Kochi|Coimbatore|Nashik|Mysore|Howrah|Vadodara|Ambala|Amritsar|Jalandhar|Rohtak|Dehradun|Shimla|Guwahati|Varanasi|Panipat|Faridabad|Meerut|SAS Nagar'.split('|')}
BUSINESS=re.compile(r'\b(?:pvt|private|ltd|limited|llp|pharma\w*|lab\w*|traders?|solutions?|associates|industr\w+|medical|services?|enterprises?|agency|agencies|healthcare|supplies|corporation|biotech|store|factory|international|distributors|chemicals?|sons|textiles?|motors|technologies|exports?|hospital|surgicals?|drugs|care|foundation|impex|company|works|studio|engineering)\b',re.I)
URL=re.compile(r'^(?:https?://)?(?:[a-z0-9-]+\.)+[a-z]{2,}(?:/.*)?$',re.I)
PHONE=re.compile(r'^(?:91|0)?[6-9]\d{9}$')
SKIP=re.compile(r'^(?:grand total|total|subtotal|sub total|balance|page \d+|summary|closing balance|opening balance|nil|n/a|none|null|unknown|na)$',re.I)
EXCLUDE=re.compile(r'^(?:address|email|sales|revenue|rate|amount|value|invoice|tax|person|contact person|employee|representative|owner|manager|agent|remarks?|category|type|salesman|contact name|first name|last name|product|item|date|sno|serial|code|rank|pin code)',re.I)

def norm(s):return ''.join(x for x in s.casefold() if x.isalnum())
HEAD={k:{norm(a) for a in s.split('|')} for k,s in ALIASES.items()}

@lru_cache(maxsize=4096)
def heading(s):
    if not s or len(s)>44 or any(c.isdigit() for c in s):return '',0
    a=norm(s)
    if not a:return '',0
    for k,v in HEAD.items():
        if a in v:return k,1
    if EXCLUDE.match(s) or len(a)<4 or len(a)>25 or BUSINESS.search(s) and 'name' not in a:return '',0
    if 'gst' in a and not re.search('amount|tax|rate|value',a):return 'gst',.89
    score,k=max(((difflib.SequenceMatcher(None,a,b).ratio(),k) for k,v in HEAD.items() for b in v if len(b)>=4 and abs(len(b)-len(a))<4),default=(0,""))
    return (k,score) if score>=.78 else ('',0)

@lru_cache(maxsize=1)
def cities():
    d=CITIES.copy()
    if finder.DIRECTORY.is_file():
        try:
            with closing(sqlite3.connect(finder.DIRECTORY.as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
                d.update(x[0] for x in db.execute('select k from cities'))
        except sqlite3.Error:pass
    return d

def gstin(s):
    compact=re.sub('[^A-Z0-9]','',s.upper())
    return compact[-15:] if GST.fullmatch(compact[-15:]) else ''

def likely(s):
    if gstin(s):return 'gst'
    if URL.match(s):return 'website'
    if PHONE.match(re.sub(r'[ ()+.-]','',s)):return 'mobile'
    if not s or '@' in s or SKIP.match(s) or len(s)>155 or sum(c.isalpha() for c in s)<2:return ''
    if finder.key(s) in STATES:return 'state'
    if BUSINESS.search(s):return 'firm'
    if finder.region(s) in cities():return 'city'
    if sum(c.isdigit() for c in s)>4 or re.search(r'\b(?:road|street|block|lane|sector|floor|plot|rs|invoice)\b',s,re.I):return ''
    return 'text'

def matrices(data,xlsx):
    def materialize(rows):
        result=[]
        for i,row in enumerate(rows):
            if i>=20000 or len(row)>350:raise ValueError('Use a smaller sheet with fewer than 20,000 rows and 350 columns.')
            v=[str(x if x is not None else '').strip()[:400] for x in row]
            while v and not v[-1]:v.pop()
            result.append(v)
        return result
    if xlsx:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist())>100_000_000:raise ValueError('Save the relevant sheet as CSV.')
        book=openpyxl.load_workbook(io.BytesIO(data),read_only=True,data_only=True)
        try:
            return {s.title:materialize(s.values) for s in book if s.sheet_state=='visible'}
        finally:book.close()
    if data.startswith((b'\xff\xfe',b'\xfe\xff')):text=data.decode('utf-16')
    else:
        try:text=data.decode('utf-8-sig')
        except UnicodeDecodeError:text=data.decode('cp1252',errors='replace')
    lines=text.splitlines()[:120]
    delim=max('\t;|,',key=lambda d:(sum(d in l for l in lines),sum(l.count(d) for l in lines)))
    return {'CSV':materialize(csv.reader(io.StringIO(text),delimiter=delim))}

def at(r,i):return r[i] if isinstance(i,int) and 0<=i<len(r) else ''

def infer(data):
    pre=data[:80]
    heads=[]
    for i,row in enumerate(pre):
        if not row or any(gstin(v) for v in row):continue
        found={j:heading(v) for j,v in enumerate(row) if heading(v)[0]}
        kind=set(f[0] for f in found.values())
        score=len(kind)+int('name' in kind)
        if 'name' in kind or len(kind)>=2:heads.append((score,-i,found))
    first=next((i for i,r in enumerate(pre) if any(gstin(x) for x in r)),999)
    heads=[h for h in heads if -h[1]<first]
    score,neg,hints=max(heads,default=(0,0,{}))
    start=1-neg if hints else next((i for i,r in enumerate(pre) if any(r) and (sum(bool(v) for v in r)>=2 or len(r)==1)),0)
    if not hints and 0<first<999 and all(sum(bool(v) for v in r)<=1 for r in data[:first]):start=first
    header=data[start-1] if hints else []
    last=len(data)
    for j in range(start+1,len(data)-1):
        if not data[j] and len(data[j+1])==1 and j+2<len(data) and len(data[j+2])>=2:
            last=j;break
    samples=[r for r in data[start:last] if any(r)][:80]
    width=max([len(header)]+[len(r) for r in samples])
    stats=[]
    columns=[]
    for j in range(width):
        values=[at(r,j) for r in samples if at(r,j)]
        title=at(header,j)
        columns.append(get_column_letter(j+1)+' · '+(' / '.join(filter(None,[title,*values[:2]])))[:65])
        if not values:continue
        profile=Counter(likely(v) for v in values)
        freq=lambda k:profile[k]/len(values)
        h,conf=hints.get(j,('',0))
        if EXCLUDE.match(title) and not h and freq('gst')<.5:continue
        for k in ALIASES:
            points=conf*11 if h==k else 0
            if k=='name':
                points+=freq('firm')*10+freq('text')*3+min(1,len(set(values))/len(values))*.5
                if h and h!=k:points-=10
                if freq('gst')+freq('mobile')+freq('website')>.5:continue
            else:
                points+=freq(k)*(18 if k=='gst' else 9)
                if h and h!=k and k!='gst':points-=8
            if points>=(2.5 if k=='name' else 3.7):
                stats.append((round(points,3),-j,k,conf if h==k else freq('firm' if k=='name' else k)))
    mapping={};uncertain=[]
    for pts,negcol,k,conf in sorted(stats,reverse=True):
        j=-negcol
        if k in mapping or j in mapping.values():continue
        mapping[k]=j
        if conf<.85 or any(abs(pts-p)<1.6 and c!=negcol and kind==k for p,c,kind,_ in stats):uncertain.append(k)
    if 'name' not in mapping:uncertain.append('name')
    return dict(start=start+1,end=last,mapping=mapping,uncertain=uncertain,columns=columns,total=len(data))

def build(data,config):
    mapping=config['mapping']
    if len(set(mapping.values()))!=len(mapping):raise ValueError('Assign each column to only one field.')
    rows=[]; skipped=0; derived=0; repaired=0
    start=int(config['start']);end=int(config['end'])
    if not 1<=start<=end<=len(data):raise ValueError('Check the first and last row numbers.')
    for r in data[start-1:end]:
        if not any(r):continue
        raw={k:at(r,mapping.get(k)) for k in ALIASES}
        n=raw['name']
        if not n or SKIP.match(n) or norm(n) in HEAD['name'] or likely(n) in ('gst','mobile','website') or '@' in n:
            skipped+=1;continue
        if not gstin(raw['gst']) and 'gst' in mapping:
            actual=next((v for v in r if gstin(v)),None)
            if actual:raw['gst']=actual;repaired+=1
        raw['gst']=gstin(raw['gst'])
        if not raw['state'] and raw['gst']:
            raw['state']=STATE_BY_CODE.get(raw['gst'][:2],'')
            derived+=int(bool(raw['state']))
        for k in ('city','state'):
            if likely(raw[k]) in ('website','gst','mobile','firm') or '@' in raw[k] or raw[k].isdigit():raw[k]=''
        if raw['website'] and not URL.fullmatch(raw['website']):raw['website']=''
        try:item=clean(raw)
        except ValueError:skipped+=1;continue
        if not finder.key(item['name']):skipped+=1;continue
        if 'mobile' in mapping and raw['mobile']:
            item['provided']=finder.mobile(raw['mobile'])
        rows.append(item)
    return dict(rows=rows,skipped=skipped,derived=derived,repaired=repaired)

def paste(text):
    row=matrices(text.encode(),False)['CSV'][0]
    parts=[v for v in row if v]
    if len(parts)==1:return {'name':parts[0]}
    found={'gst':next((gstin(x) for x in parts if gstin(x)),''),'website':next((x for x in parts if URL.match(x)),'')}
    candidates=[(x,likely(x)) for x in parts if likely(x) in ('firm','city','state','text')]
    found['name']=next((x for x,k in candidates if k=='firm'),next((x for x,k in candidates if k=='text'),parts[0]))
    remaining=[x for x,k in candidates if x!=found['name']]
    found['state']=next((x for x in remaining if finder.key(x) in STATES),'')
    if found['state']:remaining.remove(found['state'])
    found['city']=next((x for x in remaining if finder.region(x) in cities()),remaining[0] if remaining else '')
    if not found['state']:
        found['state']=STATE_BY_CODE.get(found['gst'][:2],'') or (remaining[1] if len(remaining)>1 else '')
    return found
