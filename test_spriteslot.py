import copy,io,json,tempfile,unittest,zipfile
from PIL import Image
from spriteslot import build,png,parse_filename
from demo import make_demo

def unzip(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return {n:z.read(n) for n in z.namelist()}
def read_image(data):
    return Image.open(io.BytesIO(data)).convert('RGBA')
class SpriteSlotTests(unittest.TestCase):
    def setUp(self):self.s,self.f=make_demo()
    def test_exact_pixels_and_reserve(self):
        raw,m=build(self.s,self.f);z=unzip(raw)
        self.assertEqual(set(z),{'layout.json','manifest.json','body.png','body.json','jacket.png','jacket.json','composite.png','composite.json','godot_loader.gd'})
        for (l,a,i),source in self.f.items():
            c=m['animations'][a]['frames'][i-1];im=read_image(z[l+'.png']);self.assertEqual(im.crop((c['x'],c['y'],c['x']+c['w'],c['y']+c['h'])).tobytes(),read_image(source).tobytes())
        im=read_image(z['jacket.png']);self.assertEqual(im.crop((2*64,0,6*64,64)).getbbox(),None)
        self.assertEqual(read_image(z['composite.png']).tobytes(),Image.alpha_composite(read_image(z['body.png']),im).tobytes())
        self.assertEqual(raw,build(self.s,self.f)[0])
    def test_add_frame_preserves_coordinates_and_all_other_slots(self):
        raw,m=build(self.s,self.f);old=unzip(raw);s=copy.deepcopy(self.s);s['actions'][1]['frames']=5
        f=self.f.copy()
        for l in self.s['layers']:f[l,'walk',5]=png(Image.new('RGBA',(64,64),(123,11,42,128)))
        raw2,m2=build(s,f,json.loads(old['layout.json']));new=unzip(raw2)
        self.assertEqual(m['contract_sha256'],m2['contract_sha256'])
        for a,anim in m['animations'].items():
            self.assertEqual(anim['frames'],m2['animations'][a]['frames'][:len(anim['frames'])])
        for l in self.s['layers']+['composite']:
            a,b=read_image(old[l+'.png']),read_image(new[l+'.png'])
            for row in range(3):
                for col in range(6):
                    if (row,col)==(1,4):continue
                    box=(col*64,row*64,(col+1)*64,(row+1)*64)
                    self.assertEqual(a.crop(box).tobytes(),b.crop(box).tobytes())
        self.assertEqual(read_image(new['body.png']).getpixel((4*64,64)),(123,11,42,128))
    def test_revision_reorder_refused(self):
        prev=json.loads(unzip(build(self.s,self.f)[0])['layout.json']);s=copy.deepcopy(self.s);s['actions'].reverse()
        with self.assertRaisesRegex(ValueError,'Layout changed'):build(s,self.f,prev)
    def test_revision_geometry_refused(self):
        prev=json.loads(unzip(build(self.s,self.f)[0])['layout.json']);s=copy.deepcopy(self.s);s['columns']=7
        with self.assertRaisesRegex(ValueError,'Layout changed'):build(s,self.f,prev)
    def test_revision_shrink_refused(self):
        prev=json.loads(unzip(build(self.s,self.f)[0])['layout.json']);s=copy.deepcopy(self.s);s['actions'][1]['frames']=3
        with self.assertRaisesRegex(ValueError,'decreased'):build(s,self.f,prev)
    def test_tampered_contract_refused(self):
        prev=json.loads(unzip(build(self.s,self.f)[0])['layout.json']);prev['contract_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'fingerprint'):build(self.s,self.f,prev)
    def test_missing_known_layer_refused(self):
        f=self.f.copy();del f['jacket','walk',2]
        with self.assertRaisesRegex(ValueError,'Missing'):build(self.s,f)
    def test_extra_frame_refused(self):
        f=self.f.copy();f['jacket','walk',5]=f['jacket','walk',4]
        with self.assertRaisesRegex(ValueError,'Unexpected'):build(self.s,f)
    def test_wrong_dimensions_refused(self):
        f=self.f.copy();f['body','idle',1]=png(Image.new('RGBA',(32,32)))
        with self.assertRaisesRegex(ValueError,'exactly'):build(self.s,f)
    def test_transparent_frame_valid(self):
        f=self.f.copy();f['jacket','idle',1]=png(Image.new('RGBA',(64,64)))
        z=unzip(build(self.s,f)[0]);assert read_image(z['jacket.png']).crop((0,0,64,64)).getbbox() is None
    def test_overflow_and_bad_id(self):
        s=copy.deepcopy(self.s);s['actions'][0]['frames']=7
        with self.assertRaises(ValueError):build(s,self.f)
        s=copy.deepcopy(self.s);s['layers'][0]='../evil'
        with self.assertRaises(ValueError):build(s,self.f)
    def test_file_mapping(self):
        self.assertEqual(parse_filename('body__walk__001.png'),('body','walk',1))
        for name in ('body__walk__000.png','../body__walk__001.png','body__walk__001.jpg'):
            with self.assertRaises(ValueError):parse_filename(name)
if __name__=='__main__':unittest.main()
