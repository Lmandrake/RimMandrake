# geometry guides: the pump's own arms and drum outline, with the fitting's top drawn at the pump's ellipse
from PIL import Image,ImageDraw
import math
P=Image.open('fw/Textures/Things/Building/FlowWorks/Machinery/RM_LiquidPump.png').convert('RGBA')
K=4  # work at 2048 = 4 px per texture px
CX,CY,RX,RY=257,211,139,81   # top rim ellipse of the pump (texture px)
def el(d,cx,cy,rx,ry,**k): d.ellipse([(cx-rx)*K,(cy-ry)*K,(cx+rx)*K,(cy+ry)*K],**k)
def base():
    im=P.resize((512*K,512*K),Image.LANCZOS); d=ImageDraw.Draw(im)
    el(d,CX,CY,RX,RY,fill=(176,140,70,255)); return im,d
R=RY/RX
def intake():
    im,d=base()
    el(d,CX,CY,118,118*R,fill=(60,40,30,255)); el(d,CX,CY-4,114,114*R,fill=(176,92,60,255))
    for i in range(-6,7):
        for j in range(-6,7):
            x,y=i*17,j*17
            if math.hypot(x,y)<101: el(d,CX+x,CY-4+y*R,5.2,5.2*R,fill=(20,14,12,255))
    for a in (45,135,225,315):
        el(d,CX+128*math.cos(math.radians(a)),CY+128*R*math.sin(math.radians(a)),9,9*R,fill=(214,180,100,255))
    return im
def outlet():
    im,d=base()
    el(d,CX,CY+2,116,116*R,fill=(90,62,30,255)); el(d,CX,CY-12,116,116*R,fill=(225,180,80,255))
    el(d,CX,CY-12,98,98*R,fill=(150,78,50,255)); el(d,CX,CY-4,80,80*R,fill=(105,52,36,255)); el(d,CX,CY+2,60,60*R,fill=(8,6,6,255))
    x,y=CX+100,CY+48
    el(d,x,y,25,25*R,fill=(190,40,36,255)); el(d,x,y,18,18*R,fill=(90,60,30,255)); el(d,x,y,6,6*R,fill=(190,40,36,255))
    return im
for n,f in (('intake',intake),('outlet',outlet)):
    f().resize((1024,1024),Image.LANCZOS).save(f'guide_{n}.png')
s=Image.new('RGB',(1700,850),(112,96,78))
for i,n in enumerate(('intake','outlet')):
    g=Image.open(f'guide_{n}.png').resize((840,840)); s.paste(g,(i*850,0),g)
s.save('guides.png')
