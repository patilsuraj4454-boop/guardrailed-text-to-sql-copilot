from text_to_sql import Copilot,UnsafeQuery,UnsupportedQuestion,classify_intent
import json,os
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
ROOT=Path(__file__).parent
def body(h):
 n=int(h.headers.get('Content-Length',0)); raw=h.rfile.read(n) if n else b'{}'
 return json.loads(raw or b'{}')
class H(BaseHTTPRequestHandler):
 def sendj(self,obj,code=200):
  d=json.dumps(obj,default=str).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(d)));self.end_headers();self.wfile.write(d)
 def do_GET(self):
  if self.path in ('/','/dashboard.html'):
   d=(ROOT/'dashboard.html').read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(d)));self.end_headers();self.wfile.write(d)
  elif self.path=='/api/health':self.sendj({'status':'ok'})
  else:self.sendj({'error':'not found'},404)
 def log_message(self,*a):pass

 def do_POST(self):
  try:
   b=body(self)
   with Copilot() as c:
    if self.path=='/api/ask':self.sendj(c.ask(b.get('question','')))
    elif self.path=='/api/intent':self.sendj(classify_intent(b.get('question','')))
    elif self.path=='/api/sql':
     rows=c.run_sql(b.get('sql',''));self.sendj({'rows':rows})
    else:self.sendj({'error':'not found'},404)
  except (UnsafeQuery,UnsupportedQuestion,ValueError) as e:self.sendj({'error':str(e)},400)
if __name__=='__main__':
 port=int(os.environ.get('PORT','8000'));print(f'http://localhost:{port}');ThreadingHTTPServer(('0.0.0.0',port),H).serve_forever()
