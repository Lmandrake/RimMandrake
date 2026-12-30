"""Settlements of the planet on one picture: who, name, point, tile width, height of the sun."""
from cam import *
F=dict(Faction_12='Empire',Faction_5='Hive',Faction_6='FreeDroids',Faction_7='Helix',Faction_11='Blackstar',Faction_4='Wildsteam',Faction_3='Deepwater',Faction_2='Hutts',Faction_1='Junkers',Faction_0='Moot',Faction_10='Tusken',Faction_8='Homestead')
def on(centre,alt,size=(2494,1658),rim=.012,m=60):
    S=[s for s in W['settlements'] if s['faction'] in F]; T=np.array([s['tile'] for s in S]); xy,vis,sc=project(T,centre,alt,size); n=V[centre]; out=[]
    for s,p,v,c in zip(S,xy,vis,sc):
        if v and -m<p[0]<size[0]+m and -m<p[1]<size[1]+m and V[s['tile']]@n>100/alt+rim*(alt>400): out.append((F[s['faction']],s['name'],(float(p[0]),float(p[1])),float(c)*TA*100,90-float(np.degrees(np.arccos(V[s['tile']][0])))))
    return out
