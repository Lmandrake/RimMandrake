"""contact sheet: sheet.py out.png cols cellpx file[:label[:w,h cells]]..."""
import sys,os
from PIL import Image,ImageDraw,ImageFont
T=os.path.expanduser('~/hansolo/runs/FlowWorks-20261218T055626Z/mod/FlowWorks/Textures/')
out,cols,cell=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
F=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',13)
items=[]
for a in sys.argv[4:]:
    p=a.split(':');f=p[0]
    if not f.startswith('/'): f=T+f
    if not f.endswith('.png'): f+='.png'
    items.append((f,p[1] if len(p)>1 and p[1] else os.path.basename(f)[:-4]))
rows=(len(items)+cols-1)//cols
im=Image.new('RGB',(cols*cell,rows*(cell+18)),(121,104,80));d=ImageDraw.Draw(im)
for i,(f,l) in enumerate(items):
    x,y=i%cols*cell,i//cols*(cell+18)
    d.rectangle((x,y,x+cell,y+17),fill=(30,30,30));d.text((x+3,y+1),l[:int(cell/7.4)],font=F,fill=(255,255,255))
    if not os.path.exists(f): d.text((x+5,y+40),'MISSING',font=F,fill=(255,0,0));continue
    s=Image.open(f).convert('RGBA');k=min((cell-6)/s.width,(cell-6)/s.height)
    s=s.resize((max(1,int(s.width*k)),max(1,int(s.height*k))),Image.BOX if k<1 else Image.LANCZOS)
    im.paste(s,(x+(cell-s.width)//2,y+18+(cell-s.height)//2),s)
im.save(out)
