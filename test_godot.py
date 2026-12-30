"""Optional Godot 4 native integration proof using only generated fixtures."""
import copy,io,json,os,pathlib,subprocess,tempfile,zipfile
from PIL import Image
from spriteslot import build,png
from demo import make_demo

SCRIPT='''extends SceneTree
const Loader=preload("res://v1/godot_loader.gd")
func _initialize():
	var old_body=Loader.load_layer("res://v1","body")
	var old_jacket=Loader.load_layer("res://v1","jacket")
	var new_body=Loader.load_layer("res://v2","body")
	var new_jacket=Loader.load_layer("res://v2","jacket")
	if not old_body or not old_jacket or not new_body or not new_jacket:
		print("FAIL load"); quit(1); return
	for n in ["idle","walk","jump"]:
		var count={"idle":2,"walk":4,"jump":3}[n]
		if old_body.get_frame_count(n)!=count or old_jacket.get_frame_count(n)!=count or new_body.get_frame_count(n)!=(count+1 if n=="walk" else count) or new_jacket.get_frame_count(n)!=(count+1 if n=="walk" else count):
			print("FAIL frame count"); quit(1); return
		for i in range(count):
			var a: AtlasTexture=old_body.get_frame_texture(n,i)
			var b: AtlasTexture=new_body.get_frame_texture(n,i)
			var c: AtlasTexture=old_jacket.get_frame_texture(n,i)
			var d: AtlasTexture=new_jacket.get_frame_texture(n,i)
			if a.region!=b.region or a.region!=c.region or a.region!=d.region:
				print("FAIL coordinate"); quit(1); return
			if a.get_image().get_data()!=b.get_image().get_data() or c.get_image().get_data()!=d.get_image().get_data():
				print("FAIL image data"); quit(1); return
	var frame: AtlasTexture=new_body.get_frame_texture("walk",4)
	if frame.region!=Rect2(256,64,64,64) or new_jacket.get_frame_texture("walk",4).region!=frame.region:
		print("FAIL added cell"); quit(1); return
	if new_body.get_animation_speed("walk")!=8.0:
		print("FAIL fps"); quit(1); return
	print("PASS Godot native: 4 SpriteFrames resources, 18 old layer frames, exact coords and pixels across revision, 2 added slots, fps 8")
	quit(0)
'''
def main():
    with tempfile.TemporaryDirectory() as td:
        d=pathlib.Path(td);(d/'v1').mkdir();(d/'v2').mkdir()
        s,f=make_demo();raw,_=build(s,f)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            z.extractall(d/'v1');prev=json.loads(z.read('layout.json'))
        s=copy.deepcopy(s);s['actions'][1]['frames']=5
        for l in s['layers']:f[l,'walk',5]=png(Image.new('RGBA',(64,64),(123,11,42,128)))
        with zipfile.ZipFile(io.BytesIO(build(s,f,prev)[0])) as z:z.extractall(d/'v2')
        (d/'project.godot').write_text('config_version=5\n[application]\nconfig/name="SpriteSlot Native Test"\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
        (d/'test.gd').write_text(SCRIPT)
        env=os.environ.copy()
        for key in ('XDG_CACHE_HOME','XDG_DATA_HOME','XDG_CONFIG_HOME'):
            p=d/key.lower();p.mkdir();env[key]=str(p)
        r=subprocess.run([os.environ.get('GODOT_BIN','godot'),'--headless','--path',str(d),'--script',str(d/'test.gd')],env=env,timeout=60,check=True,capture_output=True,text=True)
        print(r.stdout);assert "PASS Godot native" in r.stdout
if __name__=='__main__':main()
