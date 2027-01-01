# Run from the run folder AFTER art_source/second_looks.py: fills the wall-coloured cut-outs of the dark negative-stencil second looks with bone paint,
# because on a dark wall the cut-out vanished and the mark read as a blob (live 2026-12-17). usage: second_looks_fill.py apply|preview <folders>
# Applied to: RM_Graffiti_Stencil_Crown RM_Graffiti_Glyph_HumanPrimacy RM_Graffiti_Glyph_Supremacist RM_Graffiti_Glyph_Rancher RM_Graffiti_Glyph_Guilty
from PIL import Image, ImageDraw
import numpy as np, glob, os, sys
base='mod/Graffiti/Textures/Things/Filth/Art/'
names=sys.argv[2:]
apply=sys.argv[1]=='apply'
tiles=[]
def holes_of(alpha):
    trans=(alpha<0.35)
    m=np.pad(trans,1,constant_values=True).astype('uint8')*255
    im=Image.fromarray(m,'L').copy(); im.load(); ImageDraw.floodfill(im,(0,0),128)
    return (np.array(im)[1:-1,1:-1]==255)
for d in names:
    f=glob.glob(base+d+'/*_1.png')[0]
    im=Image.open(f).convert('RGBA'); a=np.array(im).astype(float)
    alpha=a[...,3]/255
    holes=holes_of(alpha)
    print(d, os.path.basename(f), im.size, 'holes px', int(holes.sum()), 'opaque px', int((alpha>0.5).sum()), 'mean lum', round(float((a[...,:3].mean(axis=2)[alpha>0.5]).mean())))
    filled=a.copy()
    pale=np.array([236,228,196])
    # keep the texture's own soft edge: blend pale under what is there
    oa=alpha[holes][:,None]
    filled[holes,:3]=a[holes,:3]*oa+pale*(1-oa); filled[holes,3]=235
    if apply: Image.fromarray(filled.astype('uint8'),'RGBA').save(f)
    for arr in (a,filled):
        for wall in ((60,50,48),(150,120,90)):
            bg=Image.new('RGBA',im.size,wall+(255,)); bg.alpha_composite(Image.fromarray(arr.astype('uint8'),'RGBA'))
            tiles.append(bg.resize((96,int(96*im.size[1]/im.size[0])),Image.LANCZOS))
W=4*100; H=len(names)*100
sheet=Image.new('RGB',(W,H),(30,30,30))
for i,t in enumerate(tiles): sheet.paste(t.convert('RGB'),((i%4)*100,(i//4)*100))
sheet.resize((W*2,H*2),Image.NEAREST).save('captures/negfix_preview.png')
