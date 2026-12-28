"""sheet of finished fwpic jobs: got.py out.png cell cols id-substring..."""
import sys,glob,os,json
from PIL import Image,ImageDraw,ImageFont
A='/mnt/d/ClaudeWork/rimmandrake/artpipe/_artsrc/'
out,cell,cols=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
F=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',13)
ids=[os.path.basename(f)[:-5] for f in sorted(glob.glob('/mnt/d/ClaudeWork/rimmandrake/artpipe/done/fwpic_*.json')) if not f.endswith('manifest.json')]
ids=[i for i in ids if any(k in i for k in sys.argv[4:])]
if not ids:
    raise SystemExit('No finished jobs match: ' + ', '.join(sys.argv[4:]))
L=['Scrapper','Industrial','Modern','Futuristic']
ids.sort(key=lambda i:(i.rsplit('_',1)[0],L.index(i.rsplit('_',1)[1]) if i.rsplit('_',1)[1] in L else i))
rows=-(-len(ids)//cols); im=Image.new('RGB',(cols*cell,rows*(cell+18)),(121,104,80)); d=ImageDraw.Draw(im)
for n,i in enumerate(ids):
    fs=[f for f in glob.glob(A+i+'/*.png')]; x,y=n%cols*cell,n//cols*(cell+18)
    d.rectangle((x,y,x+cell,y+17),fill=(30,30,30)); d.text((x+3,y+1),i[6:],font=F,fill=(255,255,255))
    f=sorted(fs,key=lambda f:Image.open(f).size[0])[-1]; s=Image.open(f).convert('RGBA'); s=s.crop(s.getbbox())
    k=min((cell-8)/s.width,(cell-8)/s.height); s=s.resize((int(s.width*k),int(s.height*k)),Image.LANCZOS); im.paste(s,(x+(cell-s.width)//2,y+18+(cell-s.height)//2),s)
im.save(out)
