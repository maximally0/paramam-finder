from contextlib import closing
"""Offline matching and bounded public website discovery for Indian companies."""
import ipaddress
import re
import socket
import sqlite3
import time
import urllib.parse as url
from pathlib import Path
from urllib.robotparser import RobotFileParser

import certifi
import phonenumbers as pn
import urllib3
from bs4 import BeautifulSoup
from ddgs.engines.duckduckgo import Duckduckgo
from ddgs.engines.yahoo import Yahoo

import sys
DIRECTORY=Path(__file__).with_name('india.sqlite')
if getattr(sys,'frozen',False) and not DIRECTORY.exists():
    exe=Path(sys.executable)
    DIRECTORY=(exe.parents[3] if sys.platform=='darwin' else exe.parent)/'india.sqlite'
ENGINES={'Yahoo':Yahoo,'DuckDuckGo':Duckduckgo}
UA='ParamamFinder/0.2 (+https://github.com/maximally0/paramam-finder)'
SUFFIX=re.compile(r'\b(private|pvt|ltd|limited|llp|m/s|the|and)\b',re.I)
BLOCKED={'justdial.com','indiamart.com','thecompanycheck.com','facebook.com','linkedin.com','instagram.com',
         'indiacustomercare.com','youtube.com','dial4trade.com','zaubacorp.com','tradeindia.com','bharatbz.com'}

def words(s):
    return ' '.join(re.findall(r'[^\W_]+',SUFFIX.sub(' ',s.lower())))

def key(s):
    return words(s).replace(' ','')

def region(s):
    s=key(s)
    return {'sasnagar':'mohali','sahibzadaajitsinghnagar':'mohali','bangalore':'bengaluru',
            'bengaluruurban':'bengaluru','gurgaon':'gurugram','bombay':'mumbai'}.get(s,s)

def mobile(t):
    for m in pn.PhoneNumberMatcher(t,'IN',max_tries=80):
        if m.number.country_code==91 and pn.number_type(m.number)==pn.PhoneNumberType.MOBILE:
            return str(m.number.national_number)
    return ''

def rank_phones(choices):
    choices.sort(key=lambda x:(bool(x['mobile']),bool(x['listed_phone']),bool(x['local']),bool(x.get('website'))),reverse=True)
    best=choices[0]
    seen={re.sub(r'\D','',best['listed_phone'])[-10:]}
    others=[]
    for x in choices[1:]:
        digits=re.sub(r'\D','',x['listed_phone'])[-10:]
        if digits and digits not in seen:
            others.append(x['listed_phone']+' · '+x['address'])
            seen.add(digits)
    best['other_phones']=' | '.join(others[:8])
    return best

def offline(row,db=DIRECTORY):
    if not db.is_file(): return None,'No offline directory installed'
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro&immutable=1',uri=True)) as con:
        rows=con.execute('select city,region,address,tel,site,id from places where k=? limit 51',(key(row['name']),)).fetchall()
    if not rows:return None,'No exact name in directory'
    city,state=region(row['city']),region(row['state'])
    chosen=[]
    for c,s,a,t,w,id_ in rows:
        same=bool(city==region(c) or city in region(a)) if city else (not state or state==region(s))
        chosen.append(dict(mobile=mobile(t),address=a,website=w,source='Overture Maps',link=id_,listed_phone=t,local=same))
    best=rank_phones(chosen)
    return best,'Exact name and area' if best['local'] else 'Name match, other branch or unconfirmed area'

def checked(link):
    link=link.strip()
    if '://' not in link:link='https://'+link
    u=url.urlsplit(link)
    if u.scheme not in ('http','https') or not u.hostname or u.port not in (None,443) or u.username is not None or '\\' in link:
        raise ValueError('Unsupported URL')
    host=u.hostname.encode('idna').decode().lower().rstrip('.')
    if not re.fullmatch('[a-z0-9.-]+',host) or '.' not in host:raise ValueError('Invalid domain')
    return host,'https://'+host+url.quote(u.path or '/',safe='/%-_.~')

def fetch(link):
    host,link=checked(link)
    ip=socket.gethostbyname(host)
    addr=ipaddress.ip_address(ip)
    if not addr.is_global or addr.is_multicast: raise ValueError('Non-public host')
    with urllib3.HTTPSConnectionPool(ip,server_hostname=host,assert_hostname=host,ca_certs=certifi.where(),cert_reqs='CERT_REQUIRED') as pool:
        with pool.urlopen('GET',url.urlsplit(link).path,headers={'Host':host,'User-Agent':UA,'Accept-Encoding':'identity'},
                          timeout=urllib3.Timeout(connect=2.8,read=3.2),retries=False,redirect=False,preload_content=False) as r:
            if r.status in (301,302,303,307,308):
                return r.status,url.urljoin(link,r.headers.get('Location',''))
            if r.status!=200:return r.status,''
            if not link.endswith('robots.txt') and 'html' not in r.headers.get('Content-Type','').lower():
                return 415,''
            if r.headers.get('Content-Encoding','identity')!='identity':return 415,''
            return 200,r.read(640000).decode('utf-8','replace')

def page(link,rules):
    for _ in range(3):
        host,link=checked(link)
        if host not in rules:
            code,t=fetch('https://'+host+'/robots.txt')
            if code not in (200,404,410):raise ValueError('Site policy unavailable · HTTP '+str(code))
            rp=RobotFileParser()
            rp.parse(t.splitlines())
            rules[host]=rp
        if not rules[host].can_fetch(UA,link): raise ValueError('Page restricted')
        code,t=fetch(link)
        if code==200: return link,BeautifulSoup(t,'html.parser')
        if code not in (301,302,303,307,308) or checked(t)[0].removeprefix('www.')!=host.removeprefix('www.'):
            raise ValueError('Website HTTP '+str(code))
        link=t
    raise ValueError('Redirect limit')

def search(provider,query):
    engine=ENGINES[provider](timeout=5)
    payload=engine.build_payload(query,region='in-en',safesearch='moderate',timelimit=None)
    r=engine.http_client.request('GET',engine.search_url,params=payload)
    if r.status_code!=200:return [],'HTTP '+str(r.status_code)
    items=engine.post_extract_results(engine.extract_results(r.text))
    hits=[(x.title,url.unquote(x.href) if x.href.startswith('https%') else x.href,x.body) for x in items[:9]]
    return hits,('Results returned' if hits else 'No readable results')

def details(soup,row,link,known):
    host=checked(link)[0]
    text=' '.join(soup.stripped_strings)[:48000]
    n=key(row['name'])
    domain=host.removeprefix('www.').split('.')[0]
    identity=n in key(text[:4500]) and (n in key((soup.title or soup).get_text(' ',strip=True)[:150]) or n in domain or domain in n and len(domain)>5)
    if not identity and not known:return None
    links=' '.join(x['href'] for x in soup.select('a[href^="tel:"],a[href*="wa.me/"],a[href^="mailto:"]'))
    m=mobile(re.sub(r'wa.me/91','+91',links)) or mobile(text)
    if not known and len(n)<5:return None
    email=re.search(r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}',links+' '+text)
    addr=soup.find('address')
    location=region(row['city'])
    address=addr.get_text(' ',strip=True)[:270] if addr else ''
    if not address:
        for x in re.finditer(r'[^|]{0,135}\b[1-9]\d{2} ?\d{3}\b',text):
            if re.search(r'road|street|plot|floor|sector|nagar|colony|building|industrial|phase|bhawan|near|block|lane|district|office|address',x[0],re.I):
                address=x[0].strip()
                break
    confirmed=bool(location and location in region(text))
    return dict(mobile=m,address=address,email=email[0] if email else '',source='Supplied site' if known else 'Business website',
                link=link,website='https://'+host,local=confirmed)

def describe(e):
    if isinstance(e,ValueError):return str(e)[:65]
    if isinstance(e,socket.gaierror):return 'DNS unavailable'
    if 'timeout' in type(e).__name__.lower():return 'Timed out'
    return 'Could not connect ('+type(e).__name__+')'

def lookup(row,notify=lambda s:None,db=DIRECTORY):
    steps=[]
    def log(s):
        steps.append(s)
        notify(s)
    def result(status,note,item=None):
        return dict(**(item or {}),status=status,note=note,steps=steps)
    log('Checking local directory')
    try: best,reason=offline(row,db)
    except (OSError,sqlite3.Error):
        best,reason=None,'Directory unreadable'
    log(reason)
    if best and best.get('listed_phone') and (best.get('mobile') or not row.get('online')):
        return result('Review',reason+'. Check the listed phone.',best)
    if not row.get('online',False):
        if best:return result('Partial',reason.rstrip('.')+'. No usable local mobile.',best)
        return result('No match' if reason!='Directory unreadable' else 'Retry',reason)
    rules={}
    tried=set()
    errors=0
    q=' '.join(filter(None,[words(row['name']),row['city'],row['state'],'contact']))
    deadline=time.monotonic()+24
    blocked=set()
    def visit(link,known=False):
        nonlocal best,errors
        try:
            host,link=checked(link)
            if any(host==s or host.endswith('.'+s) for s in BLOCKED):return
            if link in tried or len(tried)>=5 or host in blocked:return
            tried.add(link)
            log('Reading '+host)
            final,soup=page(link,rules)
            info=details(soup,row,final,known)
            if not info:
                log('Company name missing on page')
                return
            def score(x):
                return 10*bool(x.get('mobile'))+3*bool(x.get('local'))+bool(x.get('email'))+bool(x.get('address'))
            if not best or score(info)>score(best):best=info
            if not info['mobile'] and time.monotonic()<deadline:
                for a in soup.select('a[href]'):
                    if re.search('contact',a.get_text()+' '+a['href'],re.I):
                        next_url=url.urljoin(final,a['href'])
                        if checked(next_url)[0]==checked(final)[0] and checked(next_url)[1] not in tried:
                            visit(next_url,known)
                            break
        except Exception as e:
            errors+=1
            if 'host' in locals():blocked.add(host)
            log(describe(e))
    site=row.get('website') or (best or {}).get('website')
    if site:visit(site,bool(row.get('website')))
    elif re.search(r'\b(?:pharma|industries|laboratories|healthcare|textiles|solutions|enterprises|biotech|traders|exports|motors|engineering|furniture|ceramics|technologies|rugs|foods|chemicals)\b',words(row['name'])):
        # Only a candidate domain. Require business identity on the actual page.
        stem=key(row['name'])
        if re.fullmatch('[a-z][a-z0-9]{7,38}',stem):
            log('Checking name-based website candidates')
            for ending in ('.com','.in'):
                visit('https://www.'+stem+ending)
                if best and best.get('mobile'):break
    readable=False
    for provider in ENGINES:
        if (best and best.get('mobile')) or time.monotonic()>=deadline:break
        log('Searching '+provider)
        try: hits,why=search(provider,q)
        except Exception as e:hits,why=[],describe(e)
        log(provider+' · '+why)
        readable=readable or bool(hits)
        for title,link,body in hits:
            if time.monotonic()>=deadline:break
            try:host,link=checked(link)
            except ValueError:continue
            n=key(row['name'])
            if not n or (n not in key(title) and n not in key(host)):continue
            visit(link,False)
            if best and best.get('mobile'): break
    if best and best.get('mobile'):
        note='City appears on page. Confirm branch and mobile.' if best.get('local') else 'City unconfirmed. Check the source and branch.'
        return result('Review',note,best)
    if best and (best.get('email') or best.get('address') or best.get('website')):
        return result('Partial','No mobile found. Check the source or try another website.',best)
    if not readable or errors:return result('Retry','Sources unavailable or unreadable. Check the activity log and retry later.')
    return result('No match','No reliable business page matched. Add a website or refine the city.')
