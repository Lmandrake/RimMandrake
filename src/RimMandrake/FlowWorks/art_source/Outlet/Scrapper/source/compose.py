"""compose.py <soil-reference.png>: render the Scrapper outlet sheet from a staging folder."""
import argparse
from PIL import Image,ImageDraw,ImageFont
import numpy as np
T='fw/Textures/';F=lambda s:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',s)
SH=Image.open(T+'RimMandrake/FlowWorks/Pipe/Scrapper/UniversalPipe_Straights.png').convert('RGBA');c=SH.width//4
e=c//8;HP,VP=SH.crop((e,e,c-e,c-e)).resize((512,512),3),SH.crop((e,c+e,c-e,2*c-e)).resize((512,512),3)   # the game shows the middle 3/4 of a tile
PUMP=Image.open(T+'Things/Building/FlowWorks/Machinery/RM_LiquidPump.png').convert('RGBA')
OLD=Image.open('old_outlet.png').convert('RGBA');N={k:Image.open(f'pieces/RM_Outlet_{k}.png').convert('RGBA') for k in ('south','north','east','west')}
def dirt(w,h):
    t=Image.new('RGB',(ref.width*2,ref.height*2));t.paste(ref,(0,0));t.paste(ref.transpose(0),(ref.width,0));t.paste(t.crop((0,0,t.width,ref.height)).transpose(1),(0,ref.height))
    o=Image.new('RGB',(w,h));[o.paste(t,(x,y)) for x in range(0,w,t.width) for y in range(0,h,t.height)];return o
def socket():   # the game's own drawing of a pipe over the capped front (PumpSouthSocket, Scrapper cap)
    V=np.asarray(VP).astype(float);o=np.zeros((512,512,4));X,Z,hw,hh=.4997,.1251,.0650,.0561;lo,hi=.4318,.5682
    for y in range(int((1-Z-hh)*512),512):
        z=1-(y+.5)/512;f=min(z/Z,1);cx=.5*(1-f)+X*f;w=(hi-lo)/2*(1-f)+hw*f
        for x in range(200,312):
            a=((x+.5)/512-cx)/w
            if abs(a)<=1 and (z<=Z or z<=Z+hh*(1-a*a)**.5):o[y,x]=V[y,min(511,int((lo+(a+1)/2*(hi-lo))*512))]
    return Image.fromarray(o.round().astype(np.uint8),'RGBA')
SOCK=socket()
def scene(im,sides,px,pipe=.7,pad=.1,ground=True):
    # the thing in its cell with a pipe arriving from each side in sides; the picture is trimmed to what is there
    p=int(512*pipe);q=int(512*pad);L,R,U,D=[p if s in sides else q for s in 'WENS']
    b=Image.new('RGBA',(L+512+R,U+512+D),(0,0,0,0))
    if 'W' in sides:b.alpha_composite(HP.crop((512-L,0,512,512)),(0,U));b.alpha_composite(HP.crop((0,0,30,512)),(L,U))
    if 'E' in sides:b.alpha_composite(HP.crop((0,0,R,512)),(L+512,U));b.alpha_composite(HP.crop((482,0,512,512)),(L+482,U))
    if 'N' in sides:b.alpha_composite(VP.crop((0,512-U,512,512)),(L,0));b.alpha_composite(VP.crop((0,0,512,50)),(L,U))
    if 'S' in sides:b.alpha_composite(VP.crop((0,0,512,D)),(L,U+512))
    b.alpha_composite(im,(L,U))
    if 'S' in sides:b.alpha_composite(SOCK,(L,U))
    b=b.resize((round(b.width*px/512),round(b.height*px/512)),Image.LANCZOS)
    if not ground:return b
    g=dirt(*b.size);g.paste(b,(0,0),b);return g
BACK=dict(south='N',north='S',east='W',west='E')
if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("soil_reference")
    with Image.open(parser.parse_args().soil_reference) as soil:
        ref = soil.convert("RGB").crop((34, 84, 150, 170))
    S=Image.new('RGB',(1500,2400),(28,28,30));d=ImageDraw.Draw(S)
    def text(x,y,t,s=22):d.text((x,y),t,font=F(s),fill=(235,235,235))
    def put(im,x,y,l=None,s=21):
        S.paste(im,(x,y))
        if l:text(x,y+im.height+6,l,s)
        return im.height
    text(30,18,'The pipe outlet, redrawn as one open mouth that faces one side',34)
    y=84;h=put(scene(OLD,'N',340,.35),30,y,'old: open on top, a pipe stub on all four sides')
    put(scene(PUMP,'W',340,.35),760,y,'the liquid pump, for the angle and the pipe size')
    y+=h+56;text(30,y,'New: the same outlet turned to each side, joined to its pipe',28);y+=50
    for i,k in enumerate(('south','north')):put(scene(N[k],BACK[k],480,.45,.08),30+i*730,y,f'faces {k}'+(', toward you' if i==0 else ', away from you'))
    y+=scene(N['south'],'N',480,.45,.08).height+50
    for i,k in enumerate(('east','west')):h=put(scene(N[k],BACK[k],450,.45,.08),30+i*730,y,f'faces {k}')
    y+=h+56;text(30,y,'At a normal playing zoom',28);y+=48;x=30
    for im,s,l in ((OLD,'N','old'),(PUMP,'NW','pump'),*((N[k],BACK[k],k) for k in ('south','north','east','west'))):
        c=scene(im,s,96,.6,.12);put(c,x,y,l);x+=max(c.width,150)+40
    y+=220;S=S.crop((0,0,1500,y+10));S.save('outlet.png');print(S.size)
    S.save('look.png')
