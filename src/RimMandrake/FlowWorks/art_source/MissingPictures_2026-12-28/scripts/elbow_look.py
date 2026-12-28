import sys
from PIL import Image
import os
T=os.path.expanduser('~/hansolo/runs/FlowWorks-20261218T055626Z/mod/FlowWorks/Textures/RimMandrake/FlowWorks/Pipe/')
def tile(l,i):   # linked atlas cell i (4x4, row 0 at the bottom)
    a=Image.open(T+l+'/UniversalPipe_Atlas.png').convert('RGBA'); c=a.width//4
    x,y=i%4,i//4; m=round(c*0.0)
    t=a.crop((x*c,(3-y)*c,(x+1)*c,(4-y)*c))
    pad=c//11  # drawn cell has a border: 1/32? keep whole
    return t
if __name__=='__main__':
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        raise SystemExit('usage: elbow_look.py [source-directory] output.png')
    src, out = (args[0], args[1]) if len(args) == 2 else (None, args[0])
    im=Image.new('RGBA',(3*264,4*270),(80,64,48,255))
    for r,l in enumerate(['Scrapper','Industrial','Modern','Futuristic']):
        g=Image.open((src or T+l+'/Pit/')+(f'{l}_ground_' if src else 'ground_')+'E.png').convert('RGBA')
        im.alpha_composite(g,(0,r*270))
        t=tile(l,10).resize((264,264),Image.LANCZOS); im.alpha_composite(t,(264,r*270)); im.alpha_composite(t,(528,r*270))
    im.resize((im.width*2,im.height*2),Image.LANCZOS).convert('RGB').save(out)
