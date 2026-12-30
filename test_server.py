import base64,io,json,pathlib,threading,unittest,urllib.error,urllib.request,zipfile
from http.server import HTTPServer
from demo import make_demo
from spriteslot import png
from PIL import Image
from server import Handler
class HttpTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.s=HTTPServer(('127.0.0.1',0),Handler);cls.t=threading.Thread(target=cls.s.serve_forever,daemon=True);cls.t.start();cls.origin=f'http://127.0.0.1:{cls.s.server_port}'
 @classmethod
 def tearDownClass(cls):cls.s.shutdown();cls.s.server_close();cls.t.join()
 def request(self,obj,origin=None,raw=None):
  req=urllib.request.Request(self.origin+'/build',data=raw if raw is not None else json.dumps(obj).encode(),headers={'Content-Type':'application/json','Origin':origin or self.origin})
  try:
   with urllib.request.urlopen(req,timeout=8) as r:return r.status,r.headers,r.read()
  except urllib.error.HTTPError as e:return e.code,e.headers,e.read()
 def data(self):
  spec,files=make_demo()
  return {'spec':spec,'previous':None,'files':[{'layer':l,'action':a,'slot':i,'data':base64.b64encode(b).decode()} for (l,a,i),b in files.items()]}
 def test_revision_header_tracks_latest_exact_spec(self):
  obj=self.data();code,h,b=self.request(obj);self.assertEqual(code,200)
  old=json.loads(base64.b64decode(h['X-SpriteSlot-Layout']))
  with zipfile.ZipFile(io.BytesIO(b)) as z:self.assertEqual(old,json.loads(z.read('layout.json')))
  obj['previous']=old;obj['spec']['actions'][1]['frames']=5
  for l in obj['spec']['layers']:obj['files'].append({'layer':l,'action':'walk','slot':5,'data':base64.b64encode(png(Image.new('RGBA',(64,64),(25,50,75,128)))).decode()})
  code,h,b=self.request(obj);self.assertEqual(code,200)
  latest=json.loads(base64.b64decode(h['X-SpriteSlot-Layout']))
  self.assertEqual(latest['spec']['actions'][1]['frames'],5)
  obj['previous']=latest;obj['spec']['actions'][1]['frames']=4;obj['files']=[f for f in obj['files'] if not(f['action']=='walk' and f['slot']==5)]
  code,h,b=self.request(obj);self.assertEqual(code,400);self.assertIn('decreased',json.loads(b)['error'])
 def test_wrong_origin_refused(self):self.assertEqual(self.request(self.data(),'https://example.invalid')[0],403)
 def test_duplicate_json_keys_refused(self):self.assertEqual(self.request({},raw=b'{"spec":{},"spec":{},"previous":null,"files":[]}')[0],400)
 def test_duplicate_mapping_refused(self):
  obj=self.data();obj['files'].append(obj['files'][0]);self.assertEqual(self.request(obj)[0],400)
if __name__=='__main__':unittest.main()
