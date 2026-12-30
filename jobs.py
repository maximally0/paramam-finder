import json,math
import multiprocessing as mp
import sqlite3
import threading
import time

import finder
import maps_source
import sheets

def child(pipe,row):
    try:
        answer=finder.lookup(row,lambda s:pipe.send(('step',s)))
        pipe.send(('result',answer))
    except Exception as exc:
        pipe.send(('result',dict(status='Retry',note='Worker error: '+type(exc).__name__)))
    finally:
        pipe.close()

def isolated(row,progress,cancel,timeout=32,target=child):
    ctx=mp.get_context('spawn')
    reader,writer=ctx.Pipe(False)
    process=ctx.Process(target=target,args=(writer,row),daemon=True)
    process.start()
    writer.close()
    end=time.monotonic()+timeout
    try:
        while not cancel.is_set():
            if time.monotonic()>=end:
                return dict(status='Retry',note='Reached the lookup time limit. Try again later or add a website.')
            if reader.poll(.12):
                kind,data=reader.recv()
                if kind=='result':return data
                progress(data)
            elif not process.is_alive():
                break
    except EOFError:pass
    finally:
        if process.is_alive():process.terminate()
        process.join(1)
        if process.is_alive():process.kill()
        reader.close()
    return dict(status='Retry',note='Lookup interrupted. Retry this row.')

def perform(row,progress,cancel):
    if row.get('provided'):
        return dict(status='Review',mobile=row['provided'],source='Imported spreadsheet',steps=['Number found on this row'],note='Check the supplied number before accepting.')
    if row.get('maps'):
        hit=maps_source.lookup(row,progress,cancel)
        if hit['status']!='No match' or cancel.is_set():return hit
        local=finder.lookup(dict(row,online=False))
        if local['status'] in ('Review','Partial'):
            local['steps']=hit['steps']+local['steps']
            return local
        return hit
    local=finder.lookup(dict(row,online=False))
    if not row['online'] or local.get('mobile'):return local
    return isolated(row,progress,cancel)

class Queue:
    def __init__(self,path,worker=perform,delay=None):
        self.db=sqlite3.connect(path,check_same_thread=False)
        self.db.row_factory=sqlite3.Row
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA synchronous=NORMAL;
        CREATE TABLE IF NOT EXISTS pacing(id integer primary key,seconds integer,last_start real,hold text);
        INSERT OR IGNORE INTO pacing VALUES(1,60,0,'');
        CREATE TABLE IF NOT EXISTS jobs(id integer primary key autoincrement, identity text unique,
          input text, status text, result text, label text);
        CREATE INDEX IF NOT EXISTS state_idx ON jobs(status,id);
        UPDATE jobs SET status='Queued' WHERE status='Searching';
        """)
        self.work=worker
        pace=self.db.execute('SELECT * FROM pacing WHERE id=1').fetchone()
        self.delay=pace['seconds'] if delay is None else delay
        self.last_start=pace['last_start']
        self.lock=threading.RLock()
        self.cancel=threading.Event()
        self.cancel.set()
        self.busy=False
        self.active=0
        self.message=pace['hold']
        self.revision=0
        self.cooldown=0
        self.issue=0

    def set_rate(self,seconds):
        if seconds not in (30,60):raise ValueError('Choose 30 or 60 seconds.')
        with self.lock,self.db:
            self.db.execute('UPDATE pacing SET seconds=? WHERE id=1',(seconds,))
            self.delay=seconds
            self.revision+=1

    def add(self,rows,online,maps=False):
        with self.lock,self.db:
            added=[]
            for raw in rows:
                r=sheets.clean(raw)
                if not finder.key(r['name']):raise ValueError('Include the business name before Pvt Ltd.')
                if r['website']:r['website']=finder.checked(r['website'])[1]
                identity=json.dumps([r[k].lower() for k in sheets.FIELDS])
                r['maps']=maps
                r['online']=online and not maps
                if raw.get('provided'):r['provided']=finder.mobile(raw['provided'])
                cur=self.db.execute("INSERT OR IGNORE INTO jobs(identity,input,status,result,label) VALUES(?,?,'Queued','{}',?)",
                                    (identity,json.dumps(r),' '.join(r[k] for k in sheets.FIELDS).lower()))
                if cur.rowcount:added.append(cur.lastrowid)
            self.revision+=1
            return added

    def run(self,automatic=False):
        with self.lock,self.db:
            if self.busy or (automatic and self.message):return
            self.db.execute("UPDATE pacing SET hold='' WHERE id=1")
            self.revision+=1
            self.busy=True
            self.message=''
            self.issue=0
            self.cancel.clear()
            self.thread=threading.Thread(target=self.loop,daemon=True)
            self.thread.start()

    def loop(self):
        failures=0
        try:
            while not self.cancel.is_set():
                with self.lock,self.db:
                    entry=self.db.execute("SELECT * FROM jobs WHERE status='Queued' ORDER BY id LIMIT 1").fetchone()
                    if not entry:
                        self.busy=False
                        return
                    row=json.loads(entry['input'])
                    i=entry['id']
                    # Only explicit approvals already in this workspace are eligible.
                    reuse=None
                    if row.get('gst') and sheets.GST.fullmatch(row['gst']) and not row.get('provided'):
                        previous=self.db.execute(
                            "SELECT input,result FROM jobs WHERE status='Accepted' AND json_extract(input,'$.gst')=?",
                            (row['gst'],)).fetchall()
                        numbers={json.loads(rec['result']).get('mobile') for rec in previous
                                 if finder.key(json.loads(rec['input'])['name'])==finder.key(row['name'])}
                        if len(numbers)==1 and None not in numbers:
                            reuse=dict(status='Review',mobile=numbers.pop(),source='Accepted contact',
                                       note='Same GSTIN and company name. Confirm this branch.',
                                       steps=['Reused an accepted number in this workspace'])
                if not reuse and not row.get('provided') and (row.get('online') or row.get('maps')):
                    while True:
                        with self.lock,self.db:
                            if self.cancel.is_set():return
                            now=time.time()
                            gap=self.last_start+self.delay-now
                            if gap<=0:
                                self.last_start=now
                                self.db.execute('UPDATE pacing SET last_start=? WHERE id=1',(now,))
                                self.cooldown=0
                                break
                            self.cooldown=time.monotonic()+gap
                        if self.cancel.wait(min(gap,.5)):return
                with self.lock,self.db:
                    if self.cancel.is_set():return
                    self.active=i
                    self.db.execute("UPDATE jobs SET status='Searching',result='{}' WHERE id=?",(i,))
                    self.revision+=1
                steps=[]
                def progress(step):
                    steps.append(step)
                    with self.lock,self.db:
                        self.db.execute('UPDATE jobs SET result=? WHERE id=?',(json.dumps(dict(steps=steps)),i))
                        self.revision+=1
                try:
                    result=reuse or self.work(row,progress,self.cancel)
                except Exception as exc:
                    result=dict(status='Retry',note='Could not run lookup ('+type(exc).__name__+').')
                result.setdefault('steps',steps)
                with self.lock,self.db:
                    if self.cancel.is_set():result={'status':'Queued','note':'Paused. Resume to check again.'}
                    self.db.execute('UPDATE jobs SET status=?,result=? WHERE id=?',(result['status'],json.dumps(result),i))
                    self.revision+=1
                    self.active=0
                    failures=failures+1 if result['status']=='Retry' else 0
                    if result['status']=='Retry' and any('HTTP 202' in s or 'HTTP 429' in s or 'HTTP 403' in s for s in result.get('steps',[])):
                        self.issue=i
                        self.message='A provider blocked or limited a lookup. Use Browser on this row to check it yourself, or resume later.'
                        break
                    if failures>=3:
                        self.issue=i
                        self.message='Three consecutive source failures. Paused to avoid repeated requests. Check connections, then retry.'
                        break
        except Exception as exc:
            self.message='Queue stopped ('+type(exc).__name__+'). Reopen the app to recover unfinished rows.'
        finally:
            with self.lock:
                if self.thread is not threading.current_thread():return
                self.cooldown=0
                self.busy=False
                if self.message:
                    with self.db:self.db.execute('UPDATE pacing SET hold=? WHERE id=1',(self.message,))
                self.active=0
                self.cancel.set()
                self.revision+=1

    def action(self,op,ids,web=False,website=None,maps=False):
        with self.lock,self.db:
            if op=='pause':
                self.message='Queue paused. Resume when ready.'
                self.cancel.set()
                return
            if op=='run':
                self.run()
                return
            if self.busy:raise ValueError('Pause the queue first.')
            if op=='clear':
                self.db.execute('DELETE FROM jobs')
                self.db.execute("UPDATE pacing SET hold='' WHERE id=1")
                self.issue=0
                self.message=''
            elif op=='retry':
                self.db.execute("UPDATE jobs SET status='Queued', result='{}' WHERE status='Retry'")
            elif op in ('recheck','approve','reject','web'):
                for i in ids:
                    entry=self.db.execute('SELECT * FROM jobs WHERE id=?',(i,)).fetchone()
                    if not entry:continue
                    r=json.loads(entry['input'])
                    data=json.loads(entry['result'])
                    if op in ('approve','reject'):
                        if not (data.get('mobile') or data.get('listed_phone')):continue
                        status='Accepted' if op=='approve' else 'Rejected'
                        if op=='reject':data.update(mobile='',listed_phone='',other_phones='',address='',email='',note='Rejected during review.')
                    else:
                        if op=='web' and entry['status'] not in ('No match','Partial','Retry'):continue
                        r['maps']=maps
                        r['online']=web and not maps
                        r.pop('provided',None)
                        if website is not None:r['website']=finder.checked(website)[1] if website else ''
                        status='Queued'
                        data={}
                    identity=json.dumps([r[k].lower() for k in sheets.FIELDS])
                    self.db.execute('UPDATE jobs SET status=?,result=?,input=?,identity=? WHERE id=?',
                                    (status,json.dumps(data),json.dumps(r),identity,i))
            self.revision+=1
        if op in ('recheck','retry','web'):self.run()

    def manual(self,i,phone,link,resume):
        mobile=finder.mobile(phone)
        if not mobile:raise ValueError('Enter a valid Indian mobile number.')
        if link:link=finder.checked(link)[1]
        with self.lock,self.db:
            entry=self.db.execute('SELECT * FROM jobs WHERE id=?',(i,)).fetchone()
            if not entry or entry['status']=='Searching':raise ValueError('Pause this lookup first.')
            old=json.loads(entry['result'])
            data=dict(status='Review',source='Manual entry',mobile=mobile,link=link,
                      note='Entered by hand. Confirm the source and number.',
                      steps=old.get('steps',[])+['Number added manually'])
            self.db.execute("UPDATE jobs SET status='Review',result=? WHERE id=?",(json.dumps(data),i))
            self.revision+=1
        if resume:self.run()

    def snapshot(self,version=-1):
        with self.lock:
            out=dict(version=self.revision,busy=self.busy,active=self.active,issue=self.issue,message=self.message,
                     rate=self.delay,waiting=max(0,math.ceil(self.cooldown-time.monotonic())),directory=finder.DIRECTORY.exists())
            if version!=self.revision:
                out['rows']=[{**json.loads(r['input']),**json.loads(r['result']),'id':r['id'],'status':r['status']}
                             for r in self.db.execute('SELECT * FROM jobs ORDER BY id')]
            return out

    def close(self):
        self.cancel.set()
        if hasattr(self,'thread'):self.thread.join(3)
        with self.lock:
            if not self.busy:self.db.close()

