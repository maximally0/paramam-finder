import csv,io,re,socket,ipaddress,urllib.parse as url
import phonenumbers as pn
from bs4 import BeautifulSoup
import urllib3,certifi
from ddgs import DDGS
import openpyxl

def read(data,xlsx=False):
    if xlsx:
        book=openpyxl.load_workbook(io.BytesIO(data),read_only=True,data_only=True)
        return [parse(s.values) for s in book if s.sheet_state=='visible']
    t=data.decode('utf-8-sig',errors='replace')
    return [parse(csv.reader(io.StringIO(t),delimiter=max(',\t;',key=t.count)))]

def parse(rows):
    out=[]
    header=None
    for row in rows:
        row=[str(x or '').strip() for x in row]
        keys=[re.sub('[^a-z]','',x.lower()) for x in row]
        name=next((x for x in keys if x in ('companyname','company','businessname','clientname','partyname','name','customername','tradename','legalname','firmname')),None)
        if name:
            header=keys,name
            continue
        if not header:continue
        if not any(row) and out: break
        d=dict(zip(header[0],row))
        n=d.get(header[1])
        if n and n.lower() not in ('total','grand total'):
            out.append([n,d.get('city') or d.get('district',''),d.get('state',''),d.get('gstin') or d.get('gstno','')])
    return out

def page(link):
    u=url.urlsplit(link)
    if u.scheme!='https' or not u.hostname or u.port not in (443,None):return ''
    host=u.hostname.encode('idna').decode()
    ip=socket.gethostbyname(host)
    if not ipaddress.ip_address(ip).is_global:return ''
    with urllib3.HTTPSConnectionPool(ip,server_hostname=host,assert_hostname=host,ca_certs=certifi.where(),cert_reqs='CERT_REQUIRED') as pool:
        r=pool.urlopen('GET',u.path or '/',headers={'Host':host,'User-Agent':'ParamamFinder/1.0'},timeout=4,retries=False,redirect=False,preload_content=False)
        if r.status!=200 or 'html' not in r.headers.get('Content-Type',''):return ''
        soup=BeautifulSoup(r.read(650000),'html.parser')
        return soup.get_text(' ',strip=True)[:40000]+' '+' '.join(a['href'] for a in soup.select('a[href^="tel:"],a[href^="mailto:"],a[href*="wa.me/"]'))

def lookup(row):
    n,c,s,g=row
    n=re.sub(r'\b(private|pvt|ltd|limited)\b','',n,flags=re.I).strip()
    q=' '.join([n,c,s,'India contact phone address'])
    try: hits=DDGS(timeout=9).text(q,region='in-en',max_results=10)
    except Exception:return ['Search failed','','','','','']
    words=set(re.findall('[a-z0-9]+',n.lower()))-{'and','the'}
    best=['No match','','','','','']
    score=0
    fetched=0
    for h in hits:
        link=h['href']
        if not link.startswith(('https://','http://')):continue
        snippet=h['title']+' '+h['body']
        if not words or not words.issubset(set(re.findall('[a-z0-9]+',snippet.lower()))):continue
        identity=re.sub('[^a-z0-9]','',(h['title']+' '+link).lower())
        if not all(w in identity for w in words) and not re.search(r'\b'+''.join(w[0] for w in n.lower().split() if w!='and')+r'\b',h['title'].lower()):continue
        extra=''
        if fetched<4:
            fetched+=1
            try:extra=page(link)
            except Exception:pass
        t=snippet+' '+extra
        local=any(x and x.lower() in t.lower() for x in (c,s))
        mobile=''
        for m in pn.PhoneNumberMatcher(re.sub(r'wa.me/91','+91',t),'IN'):
            if m.number.country_code==91 and pn.number_type(m.number)==pn.PhoneNumberType.MOBILE:
                mobile=str(m.number.national_number)
                break
        email=re.search(r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}',t)
        if email and email[0].lower().endswith(('@thecompanycheck.com','@justdial.com','@dial4trade.com','@indiacustomercare.com')):email=None
        addr=re.search(r'[^|\n]{0,100}\b[1-9]\d{2} ?\d{3}\b',t)
        if addr and not re.search(r'road|street|plot|floor|sector|nagar|colony|building|industrial|phase|bhawan|near|block|lane|district|location|office|address|panchkula|chandigarh|patna|lucknow',addr[0],re.I):addr=None
        rank=1+bool(mobile)*10+local*5+bool(addr)*2+bool(email)
        if rank>score:
            score=rank
            best=['Review' if local else 'Check location',mobile,addr[0].strip() if addr else '',email[0] if email else '',link,h['title']]
        if score==19:break
    return best
