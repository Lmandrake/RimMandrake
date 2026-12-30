import cv2,numpy as np
def L(p): return cv2.imread(p,cv2.IMREAD_UNCHANGED).astype(np.float32)
OLD={'Oasis':[0,1],'VEE_Cenotes':[2],'Valley':[3],'VEE_SerpentineCanyons':[3],'Chasm':[3],'Crevasse':[3],'VEE_DryRiver':[4],'VEE_StagnantRivulet':[1],'DryLake':[5],'VEE_DustBowl':[5],'Cavern':[6],'TerraformingScar':[7],'Ruins':[7],'Hollow':[8],'HotSprings':[0]}
LM={'Oasis':[0,1,9,10],'VEE_Cenotes':[2,10],'Valley':[3,12,15],'VEE_SerpentineCanyons':[12],'Chasm':[12],'Crevasse':[12,3],'VEE_DryRiver':[4,13],'VEE_StagnantRivulet':[1,9],'DryLake':[5,14],'VEE_DustBowl':[5],'Cavern':[6,16],'TerraformingScar':[7,17],'Ruins':[11],'RUT_ComplexStructures':[11],'AncientGarrison':[11],'Hollow':[8,17],'HotSprings':[0]}
def base(st):
    T={n:(L(f'ship/{st}/RM_{n}.png'),s) for n,s in dict(FeverWood=11,Greentide=11,Contagion=13,Stillsand=13,Rockland=13,Hills=15,Mountains=18).items()}
    return dict(tex=T,sheets=[L(f'ship/{st}/RM_Sheet.png'),L(f'ship/{st}/RM_Sheet2.png')]+([L(f'ship/{st}/RM_Sheet3.png')] if st!='relief' else []),land=LM,ragged=.42,sigma=.42,crisp=1.6,macro=.11,
     relief=[('Hills',{2:.75,3:1.0,4:1,5:1}),('Mountains',{3:.25,4:1.0,5:1.15})],reliefk=.75,reliefa=.97,rock={'RM_Contagion':((100,46,46),.86)},rockgain={'*':1.12},veg={'RM_FeverWood':1,'RM_Greentide':1,'RM_Webwork':1,'RM_Miasma':1,'RM_LeaningScrub':.45},vegshade=.95,bare=dict(Hills=0,Mountains=1),landtint=.45,
     foot=.42,footblur=16,footshift=16,landsize=.78,landalpha=.93,landgain=.9,gain=1.0,
     biomes={'RM_FeverWood':('FeverWood',None,0),'RM_Greentide':('Greentide',None,0),'RM_Contagion':('Contagion',None,0),'RM_Stillsand':('Stillsand',(186,156,114),.85),
      'RM_Webwork':('FeverWood',(52,74,62),.95),'RM_Miasma':('Greentide',(82,84,46),.95),'RM_FloodedCanyon':('Rockland',None,0),'RM_Wastes':('Rockland',(158,155,146),.95),
      'RM_WeepingStones':('Rockland',(150,158,146),.95),'RM_LeaningScrub':('Rockland',(134,136,98),.95),'RM_Pyrelands':('Rockland',(158,122,74),.95),'RM_LongShade':('Stillsand',(150,120,82),.9)},
     River=dict(col={'*':(38,82,112),'RM_Miasma':(84,82,44),'RM_Contagion':(128,26,30),'RM_Wastes':(70,82,60)},bend=.10,bank=(120,122,82),banka=.55,bankw=1.35,bankpx=9,bankblur=6,blur=1.1,alpha=.94,grain=.03),
     Road=dict(col={'*':(196,172,136)},bend=.045,bank=(70,54,38),banka=.55,bankw=1.2,bankpx=7,bankblur=3,blur=.9,alpha=.92,grain=.05),
     beach=(196,182,142),beacha=.5)
W3=[18,21,22,23,25,18,22,23,25]
LM3=dict(LM,Oasis=W3,VEE_StagnantRivulet=[18,23],HotSprings=[25],VEE_Cenotes=[23])
def crisp(d):
    T=d['tex']
    for n,s in dict(FeverWood=9.5,Greentide=9.5,Contagion=9.5,Stillsand=10.5,Rockland=9.5,Hills=12,Mountains=14.5).items(): T[n]=(T[n][0],s)
    d.update(land=LM3,ragged=.55,bite=.95,crisp=2.1,rockbite=1.6,rockcrisp=2.2,crest=.45,sharp=.35,landtint=.35)
    d['River'].update(wob=.14,var=.16,bankw=1.12,bankpx=8,bankblur=4)
    d['Road'].update(kindcol={'DirtRoad':(176,150,114),'DirtPath':(176,150,114),'StoneRoad':(206,192,168)},worn=.35,bankpx=5,bankw=1.1)
# ---------- the finished looks: every biome its own texture, the landforms from the 4 x 4 sheets of forms.py
ROCK={'RM_Contagion':.78,'RM_WeepingStones':.75,'RM_Wastes':.6,'RM_Abyss':.9,'RUT_Umbra':.9,'RM_SleepingIce':.8,'RM_BlueDesert':.85,'RM_TheForge':.85,'RM_TheSump':.85,'RM_Cauldron':.75,'RM_RustCathedral':.8,'RM_GelatinousSlime':.8,'RM_TheRot':.7,'RM_Warscar':.6,'RM_FloodedCanyon':.6,'RM_LongShade':.6}   # how far the rock of a range takes the colour of its ground; .35 for the others
def full(k,d):
    import glob,os
    from forms import SHEETS,WHERE,WATER,LANDMARKS
    L=lambda p:cv2.imread(p,cv2.IMREAD_UNCHANGED)     # bytes, not floats: 31 large files
    S=list(SHEETS); code=lambda f:S.index(WHERE[f][0])*16+WHERE[f][1]; T={os.path.basename(p)[:-4]:(L(p),9.5) for p in glob.glob(f'ship/{k}/Ground/*.png')}
    T['RM_Stillsand']=(T['RM_Stillsand'][0],10.5); T['Hills']=(L(f'ship/{k}/Hills.png'),12); T['Mountains']=(L(f'ship/{k}/Mountains.png'),14.5); T['Rockland']=T['RM_Rockland']
    mean=lambda n:tuple(T[n][0].reshape(-1,3)[::97].mean(0)[::-1])
    d.update(tex=T,sheets=[L(f'ship/{k}/Landforms/{s}.png') for s in S],grid=4,land={m:[code(f) for f in fs] for m,fs in LANDMARKS.items()},own={code(f) for f in WATER},pools={code(f) for f in WHERE if f.startswith('pool_')},
        biomes={n:(n,None,0) for n in T if n[:3] in('RM_','RUT')},rock={n:(tuple(c*1.12+6 for c in mean(n)),v) for n,v in ROCK.items() if n in T},landsize=d['landsize']*1.22)
    d['veg']=dict(d['veg'],RM_Cauldron=.7,RM_LeaningScrub=.3); return d
def get(k):
    if k=='Orbit': return full(k,get('sat'))
    if k=='LowSun': return full(k,get('lowsun'))
    if k in ('Relief','Chart'):     # the numbers of the live game (BiomesShell/WorldLooks/looks.xml), as far as this composer has them
        d=full(k,get('sat')); T=d['tex']; r=k=='Relief'
        for n,s in dict(Hills=12.5 if r else 12,Mountains=16 if r else 14.5).items(): T[n]=(T[n][0],s)
        if r:
            d.update(foot=.24,footcol=(38,40,70),macro=.07,sat=1.05,contrast=1.08,rockbite=.8,rockcrisp=1.6,beach=(236,226,204),beacha=.45)
            d['River']['col']={'*':(62,122,170),'RM_Miasma':(124,112,58),'RM_Contagion':(178,46,48),'RM_Wastes':(104,140,150)}; d['Road'].update(bank=(112,72,50),banka=.8,kindcol={'DirtRoad':(236,190,140),'DirtPath':(236,190,140),'StoneRoad':(236,190,140)})
            for n in d['biomes']: d['rock'].setdefault(n,((196,178,172),.6))
        else:
            d.update(foot=.22,footcol=(70,48,30),macro=.06,sat=.95,contrast=1.04,beach=(92,68,44),beacha=.35)
            d['River']['col']={'*':(66,96,112),'RM_Miasma':(104,96,56),'RM_Contagion':(138,44,40),'RM_Wastes':(92,100,86)}; d['Road'].update(bank=(74,50,30),banka=.85,kindcol={'DirtRoad':(206,170,118),'DirtPath':(206,170,118),'StoneRoad':(206,170,118)})
        return d
    if k=='sat':
        d=base('sat'); crisp(d); d['River']['col'].update({'*':(38,72,88)}); d['rock']={'RM_Contagion':((112,56,52),.78),'RM_WeepingStones':((150,134,112),.75),'RM_Wastes':((158,146,128),.6)}; d['Road']['kindcol'].update(DirtRoad=(146,108,72),DirtPath=(146,108,72)); d['Road'].update(bank=(214,196,164),banka=.4); d['rockgain']={'*':1.0}; d.update(sat=.92,contrast=1.03,landblend=.35); return d
    if k=='relief':
        d=base('relief')
        T=d['tex']
        def soft(n,c,scale):   # calmer wash: contrast of the file, not of the renderer
            t,_=T[n]; m=t[...,:3].reshape(-1,3).mean(0); t=t.copy(); t[...,:3]=m+(t[...,:3]-m)*c; T[n]=(t,scale)
        soft('Greentide',.95,12); soft('FeverWood',.8,11); soft('Contagion',.8,13); soft('Rockland',.75,14); soft('Stillsand',1.1,16); soft('Mountains',1.5,18); m0=T['Mountains'][0].copy(); T['Hills']=(m0,12.5); soft('Hills',.72,12.5); T['Mountains'][0][...,:3]=np.clip(T['Mountains'][0][...,:3]*.86-6,0,255); T['Hills'][0][...,:3]=np.clip(T['Hills'][0][...,:3]*.93-2,0,255)
        d.update(biomes={'RM_FeverWood':('FeverWood',(108,110,64),.9),'RM_Greentide':('Greentide',(122,150,86),.95),'RM_Contagion':('Contagion',(170,88,90),.8),'RM_Stillsand':('Stillsand',(222,196,150),.8),
          'RM_Webwork':('FeverWood',(88,124,112),.95),'RM_Miasma':('FeverWood',(142,138,82),.95),'RM_FloodedCanyon':('Rockland',(200,176,150),.9),'RM_Wastes':('Rockland',(204,202,198),.95),
          'RM_WeepingStones':('Rockland',(196,204,194),.95),'RM_LeaningScrub':('Rockland',(182,184,142),.95),'RM_Pyrelands':('Rockland',(208,170,118),.95),'RM_LongShade':('Stillsand',(200,172,132),.9)},
          rock={'RM_Contagion':((168,92,98),.85)},rockgain={'*':1.0},foot=.22,footblur=20,footshift=18,macro=.07,crisp=1.15,vegshade=1.15,landtint=.5,landalpha=.85,landgain=1.0,landsize=.62,relief=[('Hills',{2:.7,3:1.0,4:1,5:1}),('Mountains',{3:.3,4:1.05,5:1.2})],
          beach=(236,226,204),beacha=.45,sat=1.05,contrast=1.12,lift=-16,landcut=(150,250),landblend=.85,reliefcut=(-.05,.6))
        d['River']=dict(col={'*':(62,112,152),'RM_Miasma':(116,112,62),'RM_Contagion':(158,38,44),'RM_Wastes':(96,122,120)},bend=.10,bank=(236,232,214),banka=.45,bankw=1.2,bankpx=7,bankblur=5,blur=1.2,alpha=.95,grain=0)
        d['Road']=dict(col={'*':(128,82,52)},bend=.045,bank=(244,232,208),banka=.6,bankw=1.3,bankpx=6,bankblur=3,blur=.9,alpha=.92,grain=0,wide=.75)
        return d
    if k=='lowsun':
        d=base('lowsun'); T=d['tex']
        d.update(biomes={'RM_FeverWood':('FeverWood',(58,56,32),.9),'RM_Greentide':('Greentide',(56,72,38),.85),'RM_Contagion':('Contagion',None,0),'RM_Stillsand':('Stillsand',(184,142,98),.9),
          'RM_Webwork':('Greentide',(38,58,56),.95),'RM_Miasma':('FeverWood',(98,84,44),.95),'RM_FloodedCanyon':('Rockland',(158,122,100),.6),'RM_Wastes':('Rockland',(148,136,134),.95),
          'RM_WeepingStones':('Rockland',(142,140,136),.95),'RM_LeaningScrub':('Rockland',(130,118,78),.95),'RM_Pyrelands':('Rockland',(156,108,66),.95),'RM_LongShade':('Stillsand',(160,112,70),.9)},
          rock={'RM_Contagion':((108,46,44),.8)},rockgain={'*':1.0},foot=.5,footcol=(22,20,44),footblur=20,footshift=42,macro=.13,vegshade=1.1,landtint=.4,landalpha=.9,landgain=.85,landsize=.72,landcut=(150,250),
          haze=.16,hazecol=(222,158,100),beach=(236,180,120),beacha=.55,sat=.84,contrast=1.04,lift=3,cast=(1.02,1.0,1.0))
        d['River']=dict(col={'*':(40,66,100),'RM_Miasma':(88,74,44),'RM_Contagion':(136,28,28),'RM_Wastes':(70,76,72)},bend=.10,bank=(26,26,34),banka=.55,bankw=1.3,bankpx=9,bankblur=6,blur=1.1,alpha=.94,grain=.03)
        d['Road']=dict(col={'*':(226,178,124)},bend=.045,bank=(30,22,30),banka=.6,bankw=1.2,bankpx=7,bankblur=4,blur=.9,alpha=.92,grain=.04,wide=.85)
        crisp(d); T['FeverWood']=(T['FeverWood'][0],6.5); T['Greentide']=(T['Greentide'][0],7); d['bite']=.6; d['Road']['kindcol']={'DirtRoad':(196,152,106),'DirtPath':(196,152,106),'StoneRoad':(226,194,150)}; d['land']=dict(d['land'],DryLake=[14],VEE_DustBowl=[5],TerraformingScar=[17]); d['landblend']=.3; d['River']['col']['*']=(50,82,108); d['biomes']['RM_FeverWood']=('FeverWood',(52,54,31),.92); d['sharp']=.45; d['vegshade']=.6; d['relief']=[('Hills',{2:.8,3:.7,4:.6,5:.5}),('Mountains',{2:.1,3:.75,4:1.1,5:1.2})]
        d['biomes'].update(RM_FeverWood=('FeverWood',(66,66,40),.92),RM_Greentide=('Greentide',(68,86,46),.88),RM_Webwork=('Greentide',(54,76,72),.95),RM_WeepingStones=('Rockland',(158,144,126),.95),RM_Wastes=('Rockland',(170,152,136),.95),RM_Pyrelands=('Rockland',(156,116,80),.95))
        d['rock']={'RM_Contagion':((112,48,46),.86),'RM_WeepingStones':((146,126,104),.7),'RM_LeaningScrub':((128,122,82),.6),'RM_Wastes':((156,138,118),.6)}; d['foot']=.35; return d
