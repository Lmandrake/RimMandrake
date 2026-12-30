import json,os; from cam import *
S={s['name']:s['tile'] for s in W['settlements']}
def mid(*n,up=0,right=0):
    p=np.mean([V[S[x]] for x in n],0); p/=np.linalg.norm(p); i=int(np.argmax(V@p)); 
    if up or right:
        a,e,u=basis(i); p=V[i]+np.radians(up)*u-np.radians(right)*e; p/=np.linalg.norm(p); i=int(np.argmax(V@p))
    return i
A=128
v=dict(c_moot=(mid('The Claim Jump','The Ore Moot'),A),c_tusken=(mid('The Long Camp'),A),c_hutt=(mid("Gorga the Immense's Palace"),A),c_empire=(mid('Ashgarrison'),A),c_hive=(mid('The Unfinished Work'),A),c_fuel=(mid('The Fuel Works'),A),c_umbra=(mid('The Cracking Station'),A),
 c_jungle=(mid('Oxalate Watch'),A),m_day=(mid('The Claim Jump','Toll Rock','Ashgarrison','The Unfinished Work',up=2),235),m_dusk=(mid('The Fuel Works','Misty Isles'),215),m_hutt=(mid("Gorga the Immense's Palace",'Hollow Hive','No Master'),225),g_edge=(20791,620),g_day=(mid('Oxalate Watch','Hollow Hive'),620))
json.dump(v,open(os.path.dirname(os.path.abspath(__file__))+'/views.json','w')); from places import on
for k,(t,a) in v.items(): print(k,t,a,[(p[0],p[1],int(p[2][0]),int(p[2][1]),int(p[3])) for p in on(t,a)] if a<500 else len(on(t,a)))
