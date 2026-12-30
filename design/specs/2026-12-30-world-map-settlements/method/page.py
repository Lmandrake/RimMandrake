"""Writes look.html from img/ (run from work/)."""
import os
W=[ # number, title, what, fails, why better
(1,'The real town from above','Each people’s own town, painted from straight above, lies on the land and throws a shadow.','In forest it sits on the treetops and across the river. From the whole globe it is a crumb: you cannot read whose it is. On the dark side it almost goes out.'),
(2,'Cleared ground','The land shows the people: a scorched ring, tracks, fields, spoil heaps.','The yard needs room, so the town is smaller. From the whole globe it is a stain with no name.'),
(3,'Light and smoke','Windows and fires burn in the dark. By day the sun sparks on roofs and thin smoke leaves the town.','By day it adds little: smoke is thin and gone from the whole globe. It needs the dark, and most of our settlements stand in the sun.'),
(4,'A seal of worn metal','A small engraved medal with the sign of the faction, in the faction’s metal, with a shadow.','It is still an icon. Close by it is a coin on a landscape: it says who, and shows no town.'),
(5,'A hologram','A ring on the ground, a thin beam, and the sign of the faction in light, as on a briefing table.','Light is weak on bright sand, and thirty at once turn the planet into a control panel.'),
(6,'The blend','Close: the town on its own ground, with light and smoke, and no icon. Whole globe: the seal. Under the mouse: the hologram with the name.','At the middle height the town and a small seal stand together, so that height is the busiest. It is also the most work to build.')]
def fig(f,c): return f'<figure><a href="img/{f}.jpg"><img loading="lazy" src="img/{f}.jpg"></a><figcaption>{c}</figcaption></figure>' if os.path.exists(f'../img/{f}.jpg') else ''
def way(n,t,w,f):
    h=f'<section id="w{n}"><h2>{n}. {t}{" <em>recommended</em>" if n==6 else ""}</h2><p>{w}</p><p class="fail"><b>Where it fails:</b> {f}</p>'
    if n==1: h+='<div class="two">'+fig('c_moot_0','Close, today')+fig('c_moot_1','Close, way 1')+fig('g_edge_0','Whole globe, today')+fig('g_edge_1','Whole globe, way 1')+'</div>'
    else: h+=fig(f'c_moot_{n}','Close, in daylight: the Junkers and the Jawa west of the Grey Sea')
    h+=fig(f'six_{n}','Six peoples, close')
    h+=fig(f'c_fuel_{n}','Close, on the dark side: the Fuel Works of the Junkers')
    h+=fig(f'm_day_{n}','Middle height'+(', the Unfinished Work under the mouse' if n==6 else ''))
    if n!=1: h+=fig(f'g_edge_{n}','Whole globe, day and dark'+(', the Fuel Works under the mouse' if n==6 else ''))
    return h+'</section>'
C='''body{margin:0;background:#14161a;color:#d9dde3;font:18px/1.5 Segoe UI,sans-serif}main{max-width:1900px;margin:auto;padding:24px}h1{font-size:34px;margin:.2em 0}h2{font-size:28px;margin:2.2em 0 .2em;border-top:1px solid #333;padding-top:1em}
h2 em{font-size:16px;color:#e6b45c;font-style:normal;margin-left:12px}p{margin:.3em 0;max-width:1000px}.fail{color:#e3a08c}figure{margin:16px 0}img{width:100%;display:block;border-radius:4px}figcaption{color:#9aa3ad;font-size:16px;padding-top:4px}
nav{position:sticky;top:0;background:#14161aee;padding:10px 0;z-index:2}nav a{color:#9cc4ff;margin-right:22px;text-decoration:none}.two{display:grid;grid-template-columns:1fr 1fr;gap:12px}.two figure{margin:0}.set{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;text-align:center;font-size:15px}.set img{background:#8d7a60}'''
NM=dict(Hutts='Hutts',Junkers='Junkers',Tusken='Tusken',Moot='Jawa',Empire='Empire',Hive='Geonosians',Homestead='Moisture farmers',Blackstar='Blackstar',Wildsteam='Wildsteam',Deepwater='Deepwater',Helix='Helix',FreeDroids='Free droids')
from PIL import Image
for k in NM:
    for d in('towns','ground','seals'): Image.open(f'../assets/{d}/{k}.png').resize((420,420),Image.LANCZOS).save(f'../img/a_{d}_{k}.png')
import sys; sys.path.insert(0,'../method')
if all(os.path.exists(f'../img/m_day_{n}.jpg') for n in range(7)):
    import json; from places import on; from PIL import ImageDraw,ImageFont
    P={p[1]:p[2] for p in on(*json.load(open('../method/views.json'))['m_day'],Image.open('../img/m_day_0.jpg').size)}; x,y=((P['The Ore Moot'][0]+P['Bitterleaf'][0])/2,(P['The Claim Jump'][1]+P['Bitterleaf'][1])/2+20); f=ImageFont.truetype('/mnt/c/Windows/Fonts/bahnschrift.ttf',26)
    R=Image.new('RGB',(7*560+6*8,560),(20,22,26)); 
    for n in range(7):
        a=Image.open(f'../img/m_day_{n}.jpg'); x0=int(min(max(0,x-280),a.width-560)); y0=int(min(max(0,y-270),a.height-560)); c=a.crop((x0,y0,x0+560,y0+560)); R.paste(c,(n*568,0)); d=ImageDraw.Draw(R); d.rectangle((n*568,0,n*568+(92 if n==0 else 34),36),fill=(20,22,26)); d.text((n*568+8,4),'today' if n==0 else str(n),font=f,fill=(230,232,236))
    R.save('../img/all_ways.jpg',quality=92)
o=f'<!doctype html><meta charset="utf-8"><title>Settlements on the painted planet</title><style>{C}</style><main><h1>Settlements on the painted planet</h1><p>The ground is the game as it runs, with its icons taken off. The settlements on it are painted in, at their true places. Nothing is in the game yet. Click a picture for its full size.</p>'
o+='<nav>'+''.join(f'<a href="#w{n}">{n}. {t}</a>' for n,t,*_ in W)+'<a href="#all">All towns</a></nav>'+fig('all_ways','The same place seven times: today, then ways 1 to 6 (middle height)')
o+=''.join(way(*w) for w in W)
o+='<section id="all"><h2>All twelve peoples</h2><p>Town, ground and seal, each its own picture, ready for the build.</p><div class="set">'+''.join(f'<div>'+''.join(f'<img loading="lazy" src="img/a_{d}_{k}.png">' for d in('towns','ground','seals'))+f'{v}</div>' for k,v in NM.items())+'</div></section></main>'
open('../look.html','w',encoding='utf-8').write(o)
