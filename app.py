"""Loopback-only web UI. At most one active job, no uploaded files written."""
import json
import os
from pathlib import Path
import secrets
import sys
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
for folder in ('.runtime','.deps'):
    if os.path.isfile(ROOT/folder/'cv2/__init__.py'):
        sys.path.insert(0,str(ROOT/folder))
from render import render, SIZES, STYLES
from vision import available

OUT = ROOT/'outputs'
JOBS = {}
BUSY = threading.Lock()
MAX_SIZE = 40*1024*1024
ASSETS = {'/':('index.html','text/html'), '/style.css':('style.css','text/css'),
          '/ui.js':('ui.js','text/javascript'), '/sample.svg':('sample.svg','image/svg+xml')}


def parse(body):
    if len(body)<6:
        raise ValueError
    n = int.from_bytes(body[:4],'big')
    if n>4096:
        raise ValueError
    cfg = json.loads(body[4:4+n])
    sizes = cfg.pop('sizes')
    if not (1<=len(sizes)<=4 and all(type(s)==int and 0<s<=12*1024**2 for s in sizes)
            and 4+n+sum(sizes)==len(body)):
        raise ValueError
    if (cfg['style'] not in STYLES or cfg['ratio'] not in SIZES or
        type(cfg['duration'])!=int or cfg['duration'] not in (10,15,20) or
        not all(type(cfg[k]) is bool for k in ('music','cutout'))):
        raise ValueError
    for key,limit in [('name',18),('tagline',22),('cta',8)]:
        if not isinstance(cfg[key],str) or len(cfg[key])>limit or not (cfg[key] or ' ').isprintable():
            raise ValueError
    pos = 4+n
    images = []
    for size in sizes:
        images.append(body[pos:pos+size])
        pos += size
    return images,cfg


def work(key,images,opts):
    state,event = JOBS[key]
    tmp = OUT/(key+'.tmp.mp4')
    try:
        def report(percent,message):
            state.update(percent=percent,message=message)
        kinds = render(images,opts,tmp,report,event.is_set)
        if event.is_set():
            raise InterruptedError
        tmp.replace(OUT/(key+'.mp4'))
        state.update(status='done',percent=100,message='成片已保存',kinds=kinds)
    except InterruptedError:
        state.update(status='cancelled',message='已停止生成')
    except Exception as exc:
        traceback.print_exc()
        msg = str(exc) if isinstance(exc,ValueError) else '请检查图片格式与本地编码环境后重试'
        state.update(status='failed',message=msg)
    finally:
        BUSY.release()
        tmp.unlink(missing_ok=True)


class App(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self, data, mime='application/json', code=200):
        raw = data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def valid(self, post=False):
        host = self.headers.get('Host')
        return host==self.server.local and (not post or
            (self.headers.get('Origin')=='http://'+host and self.headers.get('X-FrameMint')=='1'))

    def do_GET(self):
        if not self.valid():
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path in ASSETS:
            f,mime = ASSETS[path]
            return self.reply((ROOT/'web'/f).read_bytes(),mime)
        if path=='/info':
            return self.reply({'model':available()})
        key = path.split('/')[-1]
        if key in JOBS:
            state = JOBS[key][0]
            if path=='/status/'+key:
                return self.reply(state.copy())
            if path=='/movie/'+key and state['status']=='done':
                return self.movie(OUT/(key+'.mp4'))
        self.send_error(404)

    def movie(self,path):
        size = path.stat().st_size
        start,end = 0,size-1
        req = self.headers.get('Range','')
        if req:
            try:
                a,b = req.removeprefix('bytes=').split('-')
                start = int(a) if a else max(0,size-int(b))
                end = min(int(b),size-1) if b and a else size-1
                if not 0<=start<=end<size:
                    raise ValueError
            except ValueError:
                return self.send_error(416)
        self.send_response(206 if req else 200)
        self.send_header('Content-Type','video/mp4')
        self.send_header('Accept-Ranges','bytes')
        self.send_header('Content-Length',str(end-start+1))
        if req:
            self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.end_headers()
        try:
            with path.open('rb') as f:
                f.seek(start)
                self.wfile.write(f.read(end-start+1))
        except (ConnectionResetError,BrokenPipeError,ConnectionAbortedError):
            pass

    def do_POST(self):
        if not self.valid(True):
            return self.send_error(403)
        if self.path.startswith('/cancel/'):
            key = self.path.split('/')[-1]
            if key in JOBS:
                JOBS[key][1].set()
            return self.reply({})
        if self.path!='/make':
            return self.send_error(404)
        if not BUSY.acquire(False):
            return self.reply({'error':'已有视频正在合成，请稍后重试'},code=409)
        try:
            size = int(self.headers.get('Content-Length',0))
            if not 0<size<=MAX_SIZE+4100:
                raise ValueError
            self.connection.settimeout(15)
            images,options = parse(self.rfile.read(size))
            key = secrets.token_hex(16)
            JOBS[key] = ({'status':'running','percent':0,'message':'准备分镜'},threading.Event())
            threading.Thread(target=work,args=(key,images,options),daemon=True).start()
        except (ValueError,KeyError,TypeError,AttributeError,OSError,RecursionError):
            BUSY.release()
            return self.reply({'error':'图片或参数无效，请检查文件格式与大小'},code=400)
        self.reply({'id':key})


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1',int(os.getenv('FRAMEMINT_PORT',0))),App) as server:
        server.local = '127.0.0.1:'+str(server.server_port)
        url = 'http://'+server.local
        print('FrameMint  |  '+url+'  |  Ctrl+C to stop',flush=True)
        if '--no-browser' not in sys.argv:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
