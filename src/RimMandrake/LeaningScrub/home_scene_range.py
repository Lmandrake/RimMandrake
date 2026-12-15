"""One saved home composite, plus original normal-generated island maps."""
import home_routes_range as routes
import home_workload_range as workload
import home_growth_range as growth
import home_wind_range as wind
import home_islands_range as islands
import home_growth_observation as G
from home_workload_range import Port
SIZE=(160,192)
DISTURBS=['weather','wind']
INTERFERERS=['fire','hostile','downed','error']
READS_NEEDS=True
MODULES=dict(routes=routes,workload=workload,wind=wind,growth=growth,islands=islands)
OFFSETS=dict(routes=(4,4,64,56),workload=(80,4,72,72),wind=(4,88,48,48),growth=(60,88,96,96))
BARS=tuple(b for module in MODULES.values() for b in getattr(module,'BARS',getattr(getattr(module,'P',None),'BARS',())))


def bars(module):return getattr(module,'BARS',getattr(getattr(module,'P',None),'BARS',()))


def _shell(session,name,rect):
    x,z,w,h=rect
    cells=sorted({(a,b) for a in range(x,x+w) for b in (z,z+h-1)}|{(a,b) for a in (x,x+w-1) for b in range(z,z+h)})
    session.stage(things={name:dict(thing='Wall',stuff='BlocksGranite',at=cells)})


def stage(session,bay):
    x,z,w,h=bay['rect'];G.need(w>=SIZE[0] and h>=SIZE[1],'composite home bay below declared160x192 footprint')
    p=Port(session,bay['rect']);initial=p.native();parts={};pawns=[];aux=[];maps=[]
    for name,module in MODULES.items():
        r=OFFSETS.get(name,(4,4,64,56));rect=[x+r[0],z+r[1],r[2],r[3]]
        sub=dict(bay,name=bay['name']+'.'+name,rect=rect)
        if name!='islands':_shell(session,'ls_home_shell_'+name+'_'+str(x)+'_'+str(z),rect)
        part=module.stage(session,sub);parts[name]=part
        pawns.extend(part.get('bay_pawns',[]));aux.extend(part.get('aux_rects',[]));maps.extend(part.get('range_maps',[]))
    G.need(len(pawns)==len(set(pawns)),'composite duplicated original actor identity')
    return dict(name=bay['name'],rect=list(bay['rect']),map=initial['map'],parts=parts,bay_pawns=pawns,aux_rects=aux,range_maps=maps)


def read(session,staged,split=None):
    """Each part reads from the composite save loaded back (fresh), so a part that raises loses only its own bars."""
    import split_read as SR
    split=split or SR.Split()
    p=Port(session,staged['rect']);name='ls_home_composite_'+str(staged['map']);p.save(name);out={}
    def read_part(key,module):
        p.reload(name)
        return module.read(session,staged['parts'][key])

    try:
        for key,module in MODULES.items():
            reading=split.run('home.'+key,read_part,key,module,fresh=True)
            if reading is None:reading={bar:split.unread(bar,'home.'+key) for bar in bars(module)}
            G.need(not(set(reading)&set(out)),'two primary readers claimed the same home bar')
            out.update(reading)
    finally:p.reload(name)
    return out
