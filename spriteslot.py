"""Stable, versioned sprite sheets from separate artist-exported PNGs."""
from __future__ import annotations
import argparse, hashlib, io, json, os, pathlib, re, stat, sys, zipfile
from PIL import Image

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_INPUT_BYTES = 48 * 1024 * 1024
MAX_CANVAS_PIXELS = 8_388_608
MAX_TOTAL_PIXELS = 32_000_000
MAX_FILES = 1024
ID = re.compile(r'[a-z][a-z0-9_-]{0,31}\Z')
FILENAME = re.compile(r'([a-z][a-z0-9_-]{0,31})__([a-z][a-z0-9_-]{0,31})__([0-9]{1,3})\.png\Z')
RESERVED = {'con','prn','aux','nul','com1','com2','com3','com4','com5','com6','com7','com8','com9','lpt1','lpt2','lpt3','lpt4','lpt5','lpt6','lpt7','lpt8','lpt9','composite'}

def canonical(o):
    return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8')
def strict_json(b):
    def pairs(items):
        obj={}
        for k,v in items:
            if k in obj:raise ValueError(f"Duplicate JSON key: {k}")
            obj[k]=v
        return obj
    return json.loads(b,object_pairs_hook=pairs)
def pretty(o):
    return (json.dumps(o,indent=2,ensure_ascii=False)+'\n').encode()
def sha(b):
    return hashlib.sha256(b).hexdigest()
def keys(o,expected):
    if not isinstance(o,dict) or set(o)!=set(expected):
        raise ValueError(f'Expected fields: {", ".join(expected)}')
def bounded_int(v,lo,hi,label):
    if type(v) is not int or not lo<=v<=hi:
        raise ValueError(f'{label} must be an integer from {lo} to {hi}')
    return v
def valid_id(v):
    if not isinstance(v,str) or not ID.fullmatch(v) or '__' in v or v in RESERVED:
        raise ValueError(f'Invalid identifier: {v!r}')
    return v

def validate_spec(spec):
    keys(spec,('version','cell_width','cell_height','columns','layers','actions'))
    if type(spec['version']) is not int or spec['version']!=1:raise ValueError('Unsupported layout version')
    w=bounded_int(spec['cell_width'],8,1024,'Cell width')
    h=bounded_int(spec['cell_height'],8,1024,'Cell height')
    cols=bounded_int(spec['columns'],1,64,'Reserved slots per row')
    if not isinstance(spec['layers'],list) or not 1<=len(spec['layers'])<=8:raise ValueError('Choose 1 to 8 layers')
    layers=[valid_id(x) for x in spec['layers']]
    if len(set(layers))!=len(layers):raise ValueError('Duplicate layer')
    if not isinstance(spec['actions'],list) or not 1<=len(spec['actions'])<=64:raise ValueError('Choose 1 to 64 action rows')
    actions=[dict(a) if isinstance(a,dict) else a for a in spec['actions']]
    for a in actions:
        keys(a,('id','frames','fps'));valid_id(a['id'])
        bounded_int(a['frames'],1,cols,f"{a['id']} active frames")
        bounded_int(a['fps'],1,60,f"{a['id']} fps")
    if len({a['id'] for a in actions})!=len(actions):raise ValueError('Duplicate action')
    if w*cols>8192 or h*len(actions)>8192:raise ValueError("Atlas dimension exceeds 8192 pixels")
    n=w*h*cols*len(actions)
    if n>MAX_CANVAS_PIXELS or n*(len(layers)+1)>MAX_TOTAL_PIXELS:raise ValueError('Atlas or total layer size exceeds safety limit')
    if sum(a['frames'] for a in actions)*len(layers)>MAX_FILES:raise ValueError('Too many active frames')
    return {'version':1,'cell_width':w,'cell_height':h,'columns':cols,'layers':layers,'actions':actions}

def contract(spec):
    return {k:spec[k] for k in ('version','cell_width','cell_height','columns','layers')}|{'action_rows':[a['id'] for a in spec['actions']]}

def check_revision(spec,previous):
    if previous is None:return
    keys(previous,('spec','contract_sha256'))
    old=validate_spec(previous['spec'])
    if previous['contract_sha256']!=sha(canonical(contract(old))):raise ValueError('Previous layout fingerprint is inconsistent')
    if contract(old)!=contract(spec):raise ValueError('Layout changed: start a new layout instead of shifting reserved slots')
    for a,b in zip(old['actions'],spec['actions']):
        if b['frames']<a['frames']:raise ValueError(f"{a['id']}: active frame count decreased; start a new layout to remove established slots")

def parse_filename(name):
    m=FILENAME.fullmatch(name)
    if not m:raise ValueError(f"Use layer__action__001.png: {name}")
    layer,action,slot=m.groups()
    if int(slot)==0:raise ValueError('Slot numbers start at 1')
    return layer,action,int(slot)

def load_frame(raw,w,h):
    if not isinstance(raw,bytes) or len(raw)>MAX_IMAGE_BYTES:raise ValueError('Frame exceeds input size limit')
    try:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format!='PNG' or im.size!=(w,h) or getattr(im,'n_frames',1)!=1:raise ValueError(f'Every input must be one PNG of exactly {w} × {h} pixels')
            return im.convert('RGBA')
    except (OSError,Image.DecompressionBombError) as exc:raise ValueError('Invalid or unsafe image') from exc

def png(image):
    out=io.BytesIO();image.save(out,format='PNG');return out.getvalue()

def build(spec,files,previous=None):
    spec=validate_spec(spec);check_revision(spec,previous)
    w,h,cols=spec['cell_width'],spec['cell_height'],spec['columns']
    actions,layers=spec['actions'],spec['layers']
    want={(l,a['id'],i) for l in layers for a in actions for i in range(1,a['frames']+1)}
    if len(files)>MAX_FILES or sum(len(b) for b in files.values())>MAX_INPUT_BYTES:raise ValueError('Input batch exceeds safety limit')
    missing=want-set(files);extra=set(files)-want
    if missing or extra:
        fmt=lambda items:', '.join(f'{l} / {a} / {i}' for l,a,i in sorted(items)[:8])
        raise ValueError(('Missing: '+fmt(missing) if missing else '')+('; ' if missing and extra else '')+('Unexpected: '+fmt(extra) if extra else ''))
    size=(w*cols,h*len(actions)); sheets={l:Image.new('RGBA',size) for l in layers}; frame_hashes=[]
    for row,a in enumerate(actions):
        for slot in range(1,a['frames']+1):
            for l in layers:
                raw=files[l,a['id'],slot]; image=load_frame(raw,w,h)
                sheets[l].paste(image,((slot-1)*w,row*h))  # no mask: preserve every RGBA channel
                frame_hashes.append({'layer':l,'action':a['id'],'slot':slot,'png_sha256':sha(raw),'rgba_sha256':sha(image.tobytes())})
    composite=Image.new('RGBA',size)
    for l in layers:composite=Image.alpha_composite(composite,sheets[l])
    sheets['composite']=composite
    layout={'spec':spec,'contract_sha256':sha(canonical(contract(spec)))}
    manifest={'version':1,'contract_sha256':layout['contract_sha256'],'size':{'w':size[0],'h':size[1]},'layers':layers,'animations':{},'frame_hashes':frame_hashes}
    for row,a in enumerate(actions):
        manifest['animations'][a['id']]={'fps':a['fps'],'frames':[{'slot':slot,'x':(slot-1)*w,'y':row*h,'w':w,'h':h} for slot in range(1,a['frames']+1)],'reserved_slots':cols}
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        def write(name,data):
            zi=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));zi.compress_type=zipfile.ZIP_DEFLATED;zi.external_attr=0o100644<<16
            z.writestr(zi,data,compresslevel=6)
        write('layout.json',pretty(layout));write('manifest.json',pretty(manifest))
        write('godot_loader.gd',pathlib.Path(__file__).with_name('godot_loader.gd').read_bytes())
        for l,im in sheets.items():
            write(f'{l}.png',png(im))
            frame_map={}
            for a,anim in manifest['animations'].items():
                for f in anim['frames']:
                    frame_map[f"{a}/{f['slot']:03}"]={'frame':{k:f[k] for k in ('x','y','w','h')},
                      'rotated':False,'trimmed':False,'spriteSourceSize':{'x':0,'y':0,'w':w,'h':h},'sourceSize':{'w':w,'h':h}}
            atlas={'frames':frame_map,'meta':{'app':'SpriteSlot Studio','version':'0.1','image':l+'.png','format':'RGBA8888','size':{'w':size[0],'h':size[1]},'scale':'1'}}
            write(f'{l}.json',pretty(atlas))
    return out.getvalue(),manifest

def read_bounded(path,limit):
    fd=os.open(path,os.O_RDONLY|getattr(os,'O_NONBLOCK',0)|getattr(os,'O_NOFOLLOW',0))
    with os.fdopen(fd,'rb') as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):raise ValueError('Regular file required')
        b=f.read(limit+1)
    if len(b)>limit:raise ValueError(f'Input too large: {path.name}')
    return b

def cli():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('spec',type=pathlib.Path);p.add_argument('frames',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--previous',type=pathlib.Path);args=p.parse_args()
    try:
        spec=strict_json(read_bounded(args.spec,65536));previous=strict_json(read_bounded(args.previous,65536)) if args.previous else None
        data={};total=0
        for file in sorted(args.frames.glob('*.png')):
            if file.is_symlink():raise ValueError('Symlink input refused')
            key=parse_filename(file.name)
            if key in data:raise ValueError('Duplicate filename mapping')
            raw=read_bounded(file,MAX_IMAGE_BYTES);total+=len(raw)
            if total>MAX_INPUT_BYTES or len(data)>=MAX_FILES:raise ValueError('Input batch exceeds safety limit')
            data[key]=raw
        output,manifest=build(spec,data,previous)
        with args.output.open('xb') as f:f.write(output)
        print(json.dumps({'status':'ok','output':str(args.output),'contract_sha256':manifest['contract_sha256'],'size':manifest['size']}));return 0
    except (OSError,ValueError,TypeError,KeyError) as exc:
        print(json.dumps({'status':'error','reason':str(exc)}),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(cli())
