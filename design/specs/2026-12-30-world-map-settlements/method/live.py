#!/usr/bin/env python3
"""live.py <Game> [today|clean] [view..]: pictures of the world map from the chosen views, first with the icons of today, then with every settlement taken off the
loaded planet. Nothing is saved. The caller holds the game, and our planet is loaded (load.py)."""
import os,sys,time,json
U=os.getcwd()+'/src/RimMandrake/Utils'; sys.path[:0]=[U+'/maptable',U]
import game as G
VIEWS=json.load(open(os.path.dirname(os.path.abspath(__file__))+'/views.json'))
O=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/live/'
G.use_game(sys.argv[1])
with G.Game(folder=O+'dump') as g:
    ask=lambda t,m,*a: str(g.call('jawa/static_call',type='RimMandrake.Biomes.'+t,method=m,**({'args':'|'.join(a)} if a else {}))['result'])
    try: g.call('jawa/world_selection',select=-1)
    except G.GameSays: pass
    print(ask('RM_WorldLooks','Info')[:200])
    if 'Orbit' not in ask('RM_WorldLooks','Info').split('\n')[0][:400]: print(ask('RM_WorldLooks','Choose','Orbit')[:200]); time.sleep(8)
    print(ask('RM_WorldSeaLooks','Switch','clock','40')[:200])
    ONLY=[a for a in sys.argv[2:] if a in VIEWS]
    def go(tag):
        t,alt=list(VIEWS.values())[0]; g.look(t,alt,select=False); time.sleep(4)   # wait-for: the first flight of the camera is long
        for n,(t,alt) in VIEWS.items():
            if ONLY and n not in ONLY: continue
            g.look(t,alt,select=False); time.sleep(1.4)   # wait-for: the camera stops
            g.picture(O+f'{n}_{tag}.png'); print(n,tag,flush=True)
    if 'clean' not in sys.argv[2:]: go('today'); json.dump(g.places(),open(O+'places.json','w'))
    pl=g.places()
    if 'today' in sys.argv[2:]: sys.exit()
    ids=[p.get('id',p.get('ID')) for p in pl]
    try:
        if ids: g.call('jawa/world_objects_remove',ids=','.join(map(str,ids)))
    except G.GameSays as e:   # an asteroid complains while it goes; what is left is the test
        print(str(e)[:200])
    print('left',len(g.places()))
    go('clean')
