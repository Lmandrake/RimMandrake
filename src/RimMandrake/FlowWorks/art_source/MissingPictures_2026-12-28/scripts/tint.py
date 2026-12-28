import json,os,numpy as np
from PIL import Image,ImageDraw
W=os.path.dirname(os.path.abspath(__file__))+'/final/Textures/Things/Filth/'
C={'salt crust':('RM_ResidueCrust',(236,236,228)),'boiler scale':('RM_ResidueCrust',(168,160,146)),'toxic scale':('RM_ResidueCrust',(150,168,60)),'bog mud':('RM_ResidueSkin',(58,44,30)),'red slime':('RM_ResidueSkin',(110,38,32)),'green slime':('RM_ResidueSkin',(46,84,34)),'white slime':('RM_ResidueSkin',(196,188,160)),'yellow slime':('RM_ResidueSkin',(168,146,52)),'flood mud':('RM_FloodMud',(86,66,44))}
im=Image.new('RGB',(3*150+3*76+3*44+140,len(C)*152),(118,100,76));d=ImageDraw.Draw(im)
for r,(n,(k,c)) in enumerate(C.items()):
    d.text((4,r*152+66),n,fill=(255,255,255)); x=130
    for s in (144,64,32):
        for v in 'abc':
            a=np.asarray(Image.open(f'{W}{k}/{k}_{v}.png').convert('RGBA')).astype(float).copy(); a[...,:3]*=np.array(c)/255
            b=Image.fromarray(a.round().astype('uint8'),'RGBA').resize((s,s),Image.BOX); im.paste(b,(x,r*152+(150-s)//2),b); x+=s+6
judge = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'judge')
os.makedirs(judge, exist_ok=True)
im.save(os.path.join(judge, 'D2.png'))
