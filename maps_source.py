import json,os,subprocess,tempfile,time
from pathlib import Path
import finder,signal

ROOT=Path(__file__).resolve().parent
ENGINE='maps-engine.exe' if os.name=='nt' else 'maps-engine'
BIN=ROOT/ENGINE
if not BIN.exists():BIN=ROOT/'private-maps'/ENGINE
if not BIN.exists():BIN=ROOT/'private-maps/google_maps_scraper-1.33.0-darwin-arm64'
CACHE=Path(os.environ['LOCALAPPDATA']) if os.name=='nt' else Path.home()/'Library/Caches'
NODE=CACHE/'ms-playwright-go/1.64.1'/('node.exe' if os.name=='nt' else 'node')
FLAGS=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0

def browser_ready(progress,cancel):
    if NODE.exists() and (CACHE/'ms-playwright/chromium_headless_shell-1248').exists():return True
    progress('Setting up Chromium for the first time. This can take several minutes.')
    with tempfile.TemporaryDirectory() as tmp:
        with subprocess.Popen([str(BIN)],cwd=tmp,start_new_session=True,creationflags=FLAGS,
              env={**os.environ,'DISABLE_TELEMETRY':'1','PLAYWRIGHT_INSTALL_ONLY':'1'},
              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as proc:
            deadline=time.monotonic()+600
            while proc.poll() is None:
                if cancel.wait(.25) or time.monotonic()>deadline:
                    if os.name=='nt':subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],creationflags=FLAGS,timeout=10)
                    else:os.killpg(proc.pid,signal.SIGKILL)
                    return False
            return proc.returncode==0 and NODE.exists()

CENTRES={'bengaluru':'12.9716,77.5946','panchkula':'30.6942,76.8606','patna':'25.5941,85.1376','chandigarh':'30.7333,76.7794','karnal':'29.6857,76.9905','mohali':'30.7046,76.7179','lucknow':'26.8467,80.9462'}

def search(row,cancel,runner=BIN,detailed=False):
    city=finder.region(row['city'])
    geo=CENTRES.get(city,'22.5937,78.9629')
    if row.get('wide'):row=dict(row,city='',state='',name=finder.words(row['name']))
    query=' '.join(' '.join([row['name'],row['city'],row['state'],'India']).split())
    if '#!#' in query or '://' in query:raise ValueError('Expected a company name')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        (p/'query.txt').write_text(query+'\n',encoding='utf8')
        args=[str(runner),'-fast-mode','-geo',geo,'-radius','30000','-depth','1','-c','1','-lang','en','-input','query.txt','-json','-results','matches.jsonl','-exit-on-inactivity','12s']
        if detailed=='card':
            args=[str(NODE),str(ROOT/'maps_card.cjs')]
        elif detailed:
            args=[str(runner),'-depth','1','-c','1','-lang','en','-input','query.txt','-json','-results','matches.jsonl','-exit-on-inactivity','20s']
        with open(p/'log','wb') as log:
            proc=subprocess.Popen(args,cwd=tmp,start_new_session=True,creationflags=FLAGS,env={**os.environ,'DISABLE_TELEMETRY':'1'},stdout=log,stderr=log)
            end=time.monotonic()+(50 if detailed else 18)
            while proc.poll() is None:
                if cancel.wait(.12) or time.monotonic()>end:
                    if os.name=='nt':
                        subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],capture_output=True,timeout=5)
                    else:os.killpg(proc.pid,signal.SIGKILL)
                    proc.wait()
                    raise TimeoutError()
        raw=(p/'log').read_text(errors='replace')
        out=p/'matches.jsonl'
        hits=[json.loads(x) for x in out.read_text(encoding='utf-8').splitlines() if x.strip()] if out.exists() else []
        return [h for line in hits for h in (line if isinstance(line,list) else [line]) if isinstance(h,dict)],raw,proc.returncode

def choose(row,hits):
    expected=finder.words(row['name'])
    city=finder.region(row['city'])
    state=finder.key(row['state'])
    choices=[]
    for h in hits:
        title=h.get('title') or ''
        name=finder.words(title)
        if len(expected)<3 or not (name==expected or name.startswith(expected+' ') or finder.key(title)==finder.key(expected)):
            continue
        address=h.get('address') or ''
        area=finder.region(address)
        aliases={'bengaluru':['bangalore'],'mohali':['sasnagar','sahibzadaajitsinghnagar'],'gurugram':['gurgaon']}
        same=any(c in area for c in [city]+aliases.get(city,[])) if city else (not state or state in area)
        raw=h.get('phone') or ''
        number=finder.mobile(raw)
        site=h.get('web_site') or h.get('website') or ''
        link=h.get('link') or ''
        if not link.startswith(('https://www.google.com/maps/','https://maps.google.com/')):link=''
        choices.append(dict(status='Review' if raw else 'Partial',mobile=number,address=address,website=site,
            link=link,source='Google Maps',listing=title,listed_phone=raw,local=same,
            note=('Requested area. ' if same else 'Other branch or location unconfirmed. ')+('Check the listed number.' if raw else 'No phone on this listing.')))
    if not choices:return None
    return finder.rank_phones(choices)

def lookup(row,progress,cancel):
    steps=[]
    def log(message):
        steps.append(message)
        progress(message)
    first=True if finder.region(row['city']) not in CENTRES else False
    best=None
    attempts=[(first,False),('card',False)]
    if row['city'] or row['state']:attempts.extend([(first,True),('card',True)])
    skip_card=False
    for detailed,wide in attempts:
        if cancel.is_set():break
        if detailed=='card' and skip_card:continue
        skip_card=False
        log('Google Maps · '+('name only · ' if wide else '')+('place card' if detailed=='card' else 'browser search' if detailed else 'fast search'))
        try:
            if detailed and not browser_ready(log,cancel):
                return dict(status='Retry',source='Google Maps',note='Chromium setup failed. Check connectivity and retry.',steps=steps)
            hits,raw,rc=search(dict(row,wide=wide),cancel,detailed=detailed)
        except (OSError,ValueError) as exc:
            log('Maps unavailable · '+type(exc).__name__)
            return dict(status='Retry',source='Google Maps',note='Check the Maps runtime or connection.',steps=steps)
        if any(s in raw.lower() for s in ('captcha','status code 429','status code 403','unusual traffic')):
            log('HTTP 429 or verification requested')
            return dict(status='Retry',source='Google Maps',note='Google requires a manual check. Use Browser.',steps=steps)
        if detailed is True and 'scrollHeight' in raw and not hits:continue
        if rc or '"level":"error"' in raw and not hits:
            log('Scraper returned an error')
            return dict(status='Retry',source='Google Maps',note='Google Maps could not complete this search.',steps=steps)
        log(str(len(hits))+' listings returned')
        match=choose(row,hits)
        if match:
            best=match
            if match.get('listed_phone'):return dict(match,steps=steps)
        skip_card=bool(hits)
    if best:return dict(best,steps=steps)
    return dict(status='No match',source='Google Maps',note='No matching company name found.',steps=steps)
