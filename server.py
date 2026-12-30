"""Loopback-only UI. All files are processed in RAM, with no outbound network."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import argparse,base64,binascii,json,pathlib
from spriteslot import build,validate_spec,strict_json,MAX_FILES,MAX_INPUT_BYTES,MAX_IMAGE_BYTES
from demo import make_demo

ROOT=pathlib.Path(__file__).resolve().parent
class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(15)
        super().setup()
    def send(self,status,data,ctype,attachment=None,layout=None):
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        if attachment:self.send_header('Content-Disposition',f'attachment; filename="{attachment}"')
        if layout is not None:self.send_header('X-SpriteSlot-Layout',base64.b64encode(json.dumps(layout,separators=(',',':')).encode()).decode())
        self.end_headers();self.wfile.write(data)
    def do_GET(self):
        paths={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
        if self.path in paths:
            f,ct=paths[self.path];return self.send(200,(ROOT/f).read_bytes(),ct)
        if self.path=='/demo':
            s,files=make_demo();return self.send(200,json.dumps({'spec':s,'files':[{'layer':l,'action':a,'slot':i,'data':base64.b64encode(raw).decode()} for (l,a,i),raw in files.items()]}).encode(),'application/json')
        return self.send(404,b'Not found','text/plain')
    def do_POST(self):
        if self.path!='/build':return self.send(404,b'Not found','text/plain')
        origin=self.headers.get('Origin')
        expected=f'http://127.0.0.1:{self.server.server_port}'
        if origin!=expected or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':return self.send(403,b'Loopback same-origin requests only','text/plain')
        if self.headers.get('Content-Type')!='application/json':return self.send(415,b'JSON required','text/plain')
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=(MAX_INPUT_BYTES*4//3+1_000_000):raise ValueError('Request size limit')
            req=strict_json(self.rfile.read(n))
            if not isinstance(req,dict) or set(req)!={'spec','files','previous'}:raise ValueError('Invalid request')
            files={};total=0
            if not isinstance(req['files'],list) or len(req['files'])>MAX_FILES:raise ValueError('File count limit')
            for item in req['files']:
                if not isinstance(item,dict) or set(item)!={'layer','action','slot','data'}:raise ValueError('Invalid file mapping')
                key=item['layer'],item['action'],item['slot']
                if any(type(v) is not str for v in key[:2]) or type(key[2]) is not int:raise ValueError('Invalid frame key')
                if key in files:raise ValueError('Duplicate frame key')
                if type(item['data']) is not str or len(item['data'])>MAX_IMAGE_BYTES*4//3+8:raise ValueError('Frame size limit')
                raw=base64.b64decode(item['data'],validate=True);total+=len(raw)
                if total>MAX_INPUT_BYTES:raise ValueError('Input batch exceeds safety limit')
                files[key]=raw
            spec=validate_spec(req['spec']);output,manifest=build(spec,files,req['previous'])
            layout={'spec':spec,'contract_sha256':manifest['contract_sha256']}
            return self.send(200,output,'application/zip','spriteslot-export.zip',layout)
        except (ValueError,KeyError,TypeError,binascii.Error,OverflowError) as exc:
            return self.send(400,json.dumps({'error':str(exc)}).encode(),'application/json')
    def log_message(self,format,*args):pass

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);a=p.parse_args()
    server=HTTPServer(('127.0.0.1',a.port),Handler);print(f'Open http://127.0.0.1:{server.server_port}',flush=True);server.serve_forever()
if __name__=='__main__':main()
