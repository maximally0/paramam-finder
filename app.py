from finder import *
import sys,json,os,secrets,webbrowser,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
token=secrets.token_hex(20)
home=Path(os.getenv('LOCALAPPDATA',Path.home()))/'ParamamFinder'
state=home/'session.json'
html=Path(__file__).with_name('index.html').read_text('utf8').replace('TOKEN_HERE',token).encode()
lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Windowed Windows builds have no console or stderr stream.
        if sys.stderr is not None:
            super().log_message(fmt, *args)

    def reply(self,b,kind='application/json',code=200):
        self.send_response(code)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        if self.headers.get('Host')!=host or self.path!='/':return self.send_error(404)
        self.reply(html,'text/html; charset=utf-8')
    def do_POST(self):
        if self.headers.get('Host')!=host or self.headers.get('X-Key')!=token:return self.send_error(403)
        try:
            length=int(self.headers['Content-Length'])
            if not 0<=length<=25000000:raise ValueError
            data=self.rfile.read(length)
            if self.path=='/quit':
                self.reply(b'true')
                server.shutdown()
                return
            if self.path=='/load':return self.reply(state.read_bytes() if state.exists() else b'[]')
            if self.path=='/save':
                with lock:
                    home.mkdir(exist_ok=True)
                    tmp=state.with_suffix('.tmp')
                    tmp.write_bytes(data)
                    tmp.replace(state)
                return self.reply(b'true')
            if self.path=='/lookup':out=lookup(json.loads(data))
            elif self.path in ['/xlsx','/csv']:out=read(data,self.path=='/xlsx')
            elif self.path=='/export':
                book=openpyxl.Workbook()
                sheet=book.active
                sheet.append(['Company','City','State','GSTIN','Status','Possible mobile','Address excerpt','Email','Source','Page title'])
                for row in json.loads(data):
                    sheet.append(row)
                    for cell in sheet[sheet.max_row]:cell.data_type='s'
                sheet.freeze_panes='B2'
                sheet.auto_filter.ref=sheet.dimensions
                for k,w in zip('ABCDEFGHIJ',[42,20,20,20,20,21,60,30,56,40]):sheet.column_dimensions[k].width=w
                b=io.BytesIO()
                book.save(b)
                return self.reply(b.getvalue(),'application/octet-stream')
            else:raise ValueError
            self.reply(json.dumps(out).encode())
        except Exception:self.reply(b'null',code=400)

if __name__=='__main__':
    if '--test' in sys.argv:
        assert read(b'Company,City\nAcme,Delhi')[0][0][0]=='Acme'
        assert pn.is_valid_number(pn.example_number_for_type('IN',pn.PhoneNumberType.MOBILE))
        from ddgs.ddgs import DDGS
        assert DDGS()
        import http.client, tempfile
        with tempfile.TemporaryDirectory() as folder:
            home=Path(folder)
            state=home/'session.json'
            with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
                host='127.0.0.1:'+str(server.server_port)
                threading.Thread(target=server.serve_forever,daemon=True).start()
                def check(path, body=None):
                    conn=http.client.HTTPConnection(host,timeout=5)
                    try:
                        conn.request('GET' if body is None else 'POST',path,body,{'X-Key':token})
                        response=conn.getresponse()
                        assert response.status==200
                        return response.read()
                    finally:
                        conn.close()
                assert token.encode() in check('/')
                assert check('/load',b'')==b'[]'
                assert check('/save',b'[]')==b'true'
                assert b'Acme' in check('/csv',b'Company,City\nAcme,Delhi')
                assert check('/quit',b'')==b'true'
        Path('passed.txt').write_text('ok')
    else:
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        host='127.0.0.1:'+str(server.server_port)
        webbrowser.open('http://'+host+'/')
        server.serve_forever()
