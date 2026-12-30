"""Original synthetic test art; not a commercial asset pack."""
from PIL import Image, ImageDraw
from spriteslot import png
def make_demo(walk_frames=4):
    spec={'version':1,'cell_width':64,'cell_height':64,'columns':6,'layers':['body','jacket'],'actions':[{'id':'idle','frames':2,'fps':4},{'id':'walk','frames':walk_frames,'fps':8},{'id':'jump','frames':3,'fps':6}]}
    files={}
    for ai,a in enumerate(spec['actions']):
        for s in range(1,a['frames']+1):
            x=32+(s%2)*2; y=22-(s*3 if ai==2 else 0)
            b=Image.new('RGBA',(64,64));d=ImageDraw.Draw(b)
            d.rounded_rectangle((x-13,y+16,x+13,y+35),radius=5,fill='#31413f')
            d.ellipse((x-12,y-9,x+12,y+15),fill='#e3b987',outline='#624b3d',width=1)
            d.rectangle((x-7,y-1,x+9,y+2),fill='#222b31')
            d.rectangle((x-7-s%2,y+35,x-2-s%2,y+42),fill='#59483e')
            d.rectangle((x+2+s%2,y+35,x+7+s%2,y+42),fill='#59483e')
            files['body',a['id'],s]=png(b)
            j=Image.new('RGBA',(64,64));jd=ImageDraw.Draw(j)
            jd.rounded_rectangle((x-13,y+16,x+13,y+31),radius=4,fill=(210,95,55,255))
            jd.line((x,y+17,x,y+31),fill='#fff1a1',width=2)
            jd.point((x-12,y+17),fill=(123,42,18,128))
            files['jacket',a['id'],s]=png(j)
    return spec,files
