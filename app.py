import multiprocessing as mp
if __name__=='__main__':
    mp.freeze_support()

import http.client
import json
import mimetypes
import os
from pathlib import Path
import secrets
import socketserver
import sys
import tempfile
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import finder
from jobs import Queue
import sheets
import importer

UI=Path(__file__).with_name('ui')
BASE=Path(os.environ.get('LOCALAPPDATA',Path.home()/'Library'/'Application Support'))/'ParamamFinder'/'QueuePreview'
TOKEN=secrets.token_hex(32)
WINDOW=None

class LocalServer(ThreadingHTTPServer):
    def server_bind(self):
        # The superclass performs a blocking reverse-DNS lookup at launch.
        socketserver.TCPServer.server_bind(self)
        self.server_name,self.server_port=self.server_address[:2]

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,b,kind='application/json',code=200):
        if kind=='application/json':b=json.dumps(b,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; style-src 'self' 'unsafe-inline'")
        self.send_header('Content-Length',str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.headers.get('Host')!=self.server.host:return self.send_error(403)
        if self.path=='/':
            html=(UI/'index.html').read_bytes().replace(b'TOKEN_HERE',TOKEN.encode())
            if (UI/'assets/icons.svg').exists():
                html=html.replace(b'<!--local-icons-->',(UI/'assets/icons.svg').read_bytes())
            else:html=html.replace(b'<body>',b'<body class="plain">')
            return self.reply(html,'text/html; charset=utf-8')
        file=(UI/self.path.lstrip('/')).resolve()
        if file.is_relative_to(UI.resolve()) and file.is_file():
            kind={'.js':'application/javascript','.css':'text/css','.woff2':'font/woff2','.webp':'image/webp','.svg':'image/svg+xml'}.get(file.suffix,mimetypes.guess_type(file.name)[0])
            return self.reply(file.read_bytes(),kind or 'application/octet-stream')
        self.send_error(404)

    def do_POST(self):
        if self.headers.get('Host')!=self.server.host or self.headers.get('X-Key')!=TOKEN:
            return self.send_error(403)
        q=self.server.queue
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<=n<=25_000_000: raise ValueError('Use a file smaller than 25 MB.')
            raw=self.rfile.read(n)
            if self.path in ('/csv','/xlsx'):
                try:tables=importer.matrices(raw,self.path=='/xlsx')
                except Exception as e:
                    raise ValueError('Could not read this file. Try a UTF-8 CSV or an unprotected Excel workbook.') from e
                configs=[]
                corpus=[]
                for title,table in tables.items():
                    if not any(table):continue
                    cfg=importer.infer(table)
                    if cfg['start']>cfg['end'] or not cfg['columns']:continue
                    corpus.append(table)
                    configs.append(dict(title=title,**cfg))
                if not configs:raise ValueError('No rows found. Check the sheet or save it as CSV.')
                batch=secrets.token_hex(8)
                if len(self.server.uploads)>=40:self.server.uploads.pop(next(iter(self.server.uploads)))
                self.server.uploads[batch]=corpus
                return self.reply(dict(batch=batch,configs=configs))
            d=json.loads(raw or '{}')
            if self.path=='/rate':
                q.set_rate(d['seconds'])
                return self.reply(True)
            if self.path in ('/mapping','/import'):
                items=d.get('files') or [d]
                collected=[]
                for item in items:
                    tables=self.server.uploads.get(item['batch'])
                    if tables is None:raise ValueError('Preview expired. Select the files again.')
                    info=importer.build(tables[item['index']],item['config'])
                    if self.path=='/mapping':
                        info['count']=len(info['rows'])
                        info['rows']=info['rows'][:4]
                        return self.reply(info)
                    if not info['rows']:raise ValueError('Choose a business name column for each file.')
                    collected.extend(info['rows'])
                if 'rate' in d:q.set_rate(d['rate'])
                ids=q.add(collected,bool(d['online']),bool(d.get('maps')))
                for item in items:self.server.uploads.pop(item['batch'],None)
                if ids:q.run(automatic=True)
                return self.reply(ids)
            if self.path=='/paste':
                fields=importer.paste(d['text'])
                return self.reply(fields)
            if self.path=='/manual':
                q.manual(d['id'],d['phone'],d['link'],d['resume'])
                return self.reply(True)
            if self.path=='/state':
                snapshot=q.snapshot(d.get('version',-1))
                if hasattr(self.server,'checked'):snapshot['testing']=True
                return self.reply(snapshot)
            if self.path=='/rendered' and hasattr(self.server,'checked'):
                self.server.checked.set()
                return self.reply(True)
            if self.path=='/add':
                ids=q.add(d['rows'],bool(d['online']),bool(d.get('maps')))
                if ids:q.run(automatic=True)
                return self.reply(ids)
            if self.path=='/action':
                q.action(d['op'],d.get('ids',[]),d.get('web',False),d.get('website'),bool(d.get('maps')))
            elif self.path=='/open':
                link=d['link']
                if not link.startswith('https://'):raise ValueError('Only HTTPS links can open.')
                finder.checked(link)
                webbrowser.open(link)
            elif self.path=='/export':
                data=sheets.export(q.snapshot()['rows'])
                if WINDOW is None:return self.reply(data,'application/octet-stream')
                import webview
                paths=WINDOW.create_file_dialog(webview.FileDialog.SAVE,save_filename='Paramam Contacts.xlsx',file_types=('Excel workbook (*.xlsx)',))
                if not paths:return self.reply(False)
                p=Path(paths if isinstance(paths,str) else paths[0])
                if p.suffix.lower()!='.xlsx':p=Path(str(p)+'.xlsx')
                p.write_bytes(data)
            else:raise ValueError('Unknown action.')
            self.reply(True)
        except ValueError as exc:self.reply({'error':str(exc)},code=400)
        except Exception as exc:self.reply({'error':'Could not complete this action ('+type(exc).__name__+'). Check the file and retry.'},code=500)

def serve(folder):
    folder.mkdir(exist_ok=True,parents=True)
    server=LocalServer(('127.0.0.1',0),Handler)
    server.host='127.0.0.1:'+str(server.server_port)
    server.uploads={}
    server.queue=Queue(folder/'lookup.sqlite')
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server

def test_server(server):
    def request(path,data=None):
        c=http.client.HTTPConnection(server.host,timeout=8)
        try:
            c.request('GET' if data is None else 'POST',path,data,{'X-Key':TOKEN})
            r=c.getresponse()
            assert r.status==200,(path,r.status)
            return r.read()
        finally:c.close()
    assert TOKEN.encode() in request('/')
    assert b'function' in request('/app.js')
    upload=json.loads(request('/csv',b'Company,City\nSample Studio,Delhi'))
    rows=json.loads(request('/mapping',json.dumps(dict(batch=upload['batch'],index=0,config=upload['configs'][0]))))['rows']
    assert json.loads(request('/add',json.dumps(dict(rows=rows,online=False))))
    server.queue.thread.join(6)
    assert not json.loads(request('/state',b'{}'))['busy']
    assert request('/export',b'{}').startswith(b'PK')
    assert finder.mobile('+91 98765 43210')
    if finder.DIRECTORY.exists():
        probe=finder.lookup(dict(name='Jaipur Rugs',city='Surat',state='Gujarat'))
        assert probe['status']=='Review' and probe['source']=='Overture Maps'
    for engine in finder.ENGINES.values():engine(timeout=3)
    from jobs import isolated
    test=isolated(dict(rows[0],online=False),lambda _:None,threading.Event(),timeout=15)
    assert test['status'] in ('No match','Partial','Review'),test

def desktop(server,check):
    global WINDOW
    import webview
    WINDOW=webview.create_window('Finder by Paramam · 0.4.0','http://'+server.host+'/',width=1360,height=860,min_size=(890,640),background_color='#ffffff')
    def verify():
        try:
            WINDOW.events.loaded.wait(10)
            if server.checked.wait(22):
                Path('passed.txt').write_text('Rendered UI, loaded data and checked export.')
        finally:
            time.sleep(.4)
            WINDOW.destroy()
    webview.start(verify if check else None,gui='edgechromium' if sys.platform=='win32' else None)

def browser(server,check):
    address='http://'+server.host+'/'
    # Verify the actual UI before handing this address to the OS.
    connection=http.client.HTTPConnection(server.host,timeout=10)
    try:
        connection.request('GET','/')
        response=connection.getresponse()
        if response.status!=200 or TOKEN.encode() not in response.read():
            raise RuntimeError('Finder could not load its local page')
    finally:
        connection.close()
    print('Finder is ready. Keep this window open.')
    print('Open in Chrome or Edge if needed:',address,flush=True)
    if check:
        if not server.checked.wait(60):
            raise RuntimeError('Browser did not render the sample row')
        return
    while True:
        try:
            webbrowser.open(address)
        except OSError:
            print('Could not open a tab automatically. Copy the address above.')
        if input('Press Enter to reopen Finder, or type Q then Enter to quit. ').strip().lower()=='q':
            return

def main():
    check='--test' in sys.argv
    tmp=tempfile.TemporaryDirectory() if check else None
    folder=Path(tmp.name) if check else BASE
    folder.mkdir(parents=True,exist_ok=True)
    # Keep two processes from claiming the same queue after reopening.
    guard=open(folder/'instance.lock','a+b')
    if not check:
        try:
            if os.name=='nt':
                import msvcrt
                guard.seek(0)
                msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            if '--browser' in sys.argv:
                sys.exit('Close the other Finder window before starting this copy.')
            import webview
            webview.create_window('Finder by Paramam · 0.4.0',html='<p style="font:18px system-ui;padding:24px">Finder is already running. Switch to its open window to continue.</p>',width=450,height=180)
            webview.start()
            return
    server=serve(folder)
    try:
        if check:
            server.checked=threading.Event()
            test_server(server)
        if '--browser' in sys.argv:browser(server,check)
        else:desktop(server,check)
    finally:
        server.shutdown()
        server.server_close()
        server.queue.close()
        guard.close()
        if tmp:tmp.cleanup()

if __name__=='__main__':main()
