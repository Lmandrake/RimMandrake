#!/usr/bin/env python3
"""judge_sheet.py <out.png> <pose,pose> : the renders of f/ on sand, tinted as the game tints them, as one sheet for a judge."""
import cv2,numpy as np,sys
if '-h' in sys.argv or '--help' in sys.argv: sys.exit(print(__doc__))
from PIL import Image,ImageDraw,ImageFont
SK=dict(OrangeBrown=(150,90,56),DarkGreen=(120,125,90),SandyOlive=(150,140,86),ClayBrown=(170,108,66),GreenGrey=(118,118,108))
def game(f,c,bg=(176,150,112)):
    i=cv2.imread(f,-1).astype(float)/257; a=i[...,3:]/255; k=np.array(c[::-1])/255
    t=i[...,:3]*k; eye=(i[...,2]>i[...,0]*2.1)&(i[...,2]>110); t[eye]=i[...,:3][eye]
    o=t*a+np.array(bg[::-1])*(1-a); return Image.fromarray(o[...,::-1].clip(0,255).astype(np.uint8))
if __name__=='__main__':
    F=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',26)
    rows=[('standing','rest',('ClayBrown','SandyOlive','DarkGreen')),('asleep','sleep',('ClayBrown','SandyOlive','DarkGreen')),('dead','dead',('ClayBrown','SandyOlive','DarkGreen'))]
    rows=[r for r in rows if r[1] in sys.argv[2].split(',')]
    W=720; im=Image.new('RGB',(W*3,560*len(rows)),(30,30,30)); d=ImageDraw.Draw(im)
    for y,(n,p,sk) in enumerate(rows):
        for x,(v,s) in enumerate(zip(('east','south','north'),sk)):
            g=game(f'f/{p}_{v}.png',SK[s]).resize((W,W),Image.LANCZOS).crop((0,60,W,620)); im.paste(g,(x*W,y*560)); d.text((x*W+10,y*560+8),f'{n}, seen from '+dict(east='the side',south='the front',north='behind')[v],fill=(20,20,20),font=F)
    im.save(sys.argv[1])
