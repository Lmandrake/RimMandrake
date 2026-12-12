"""Compare an actual TakingEvent receipt with native facts and the typed store.

Native facts come from the read-only engine edge, never from the store's answer.
A fixture exercises this predicate offline; only original live packets can count
as observations in the authorized pass.
"""


class Missing(ValueError):pass
class Fault(ValueError):pass


def fields(row,names):
    if not isinstance(row,dict) or any(name not in row for name in names.split()):
        raise Missing('missing native channel: '+names)


def need(ok,why):
    if not ok:raise Fault(why)


def taking(packet):
    cases=0
    try:
        fields(packet,'schema source native event before after')
        if packet['schema']!=1 or packet['source']!='property_spine':raise Missing('unverified taking-spine packet')
        native,event,before,after=(packet[k] for k in ('native','event','before','after'))
        fields(native,'tick map map_size population complete actor thing source actor_cell actor_present property_enabled shared_enabled observers')
        fields(event,'tick actor thing authorized witnesses');fields(before,'acts contacts');fields(after,'acts contacts')
        if native['actor_present'] is not True or event['authorized'] is not False:
            raise Missing('a present unauthorized actor is the required taking opportunity')
        if type(native['tick']) is not int or not isinstance(native['observers'],list):raise Missing('native clock/census unread')
        def point(value):
            return isinstance(value,list) and len(value)==2 and all(type(x) is int for x in value)
        if native['complete'] is not True or type(native['population']) is not int or native['population']<0:
            raise Missing('native population census incomplete')
        if not point(native['map_size']) or min(native['map_size'])<=0 or not point(native['source']) or not point(native['actor_cell']):
            raise Missing('native source/actor/map geometry unread')
        if not all(0<=v<n for cell in (native['source'],native['actor_cell']) for v,n in zip(cell,native['map_size'])):
            raise Missing('native taking position outside the observed map')
        for key in ('map','actor','thing'):
            if not isinstance(native[key],str) or not native[key]:raise Missing('native '+key+' identity unread')
        expected=[];seen=set()
        for row in native['observers']:
            fields(row,'id map cell alive spawned downed awake humanlike range_source range_actor los_source los_actor')
            for key in ('alive','spawned','downed','awake','humanlike','range_source','range_actor','los_source','los_actor'):
                if type(row[key]) is not bool:raise Missing('native '+key+' is not a boolean read')
            if not isinstance(row['id'],str) or row['id'] in seen:raise Missing('native observer identity absent/duplicated')
            if row['id']==native['actor'] or not point(row['cell']):raise Missing('native observer population/position unread')
            seen.add(row['id']);cases+=1
            if (row['id']!=native['actor'] and row['map']==native['map'] and row['alive'] and row['spawned']
                    and not row['downed'] and row['awake'] and row['humanlike'] and row['range_source']
                    and row['range_actor'] and row['los_source'] and row['los_actor']):expected.append(row['id'])
        if sum(row['spawned'] and row['map']==native['map'] for row in native['observers'])!=native['population']:
            raise Missing('native observer census dropped a potential reporter')
        enabled=native['property_enabled'] and native['shared_enabled']
        if type(native['property_enabled']) is not bool or type(native['shared_enabled']) is not bool:
            raise Missing('actual adapter settings unread')
        if not enabled:expected=[]
        need(event['tick']==native['tick'] and event['actor']==native['actor'] and event['thing']==native['thing'],
             'TakingEvent actor/item/time contradicts independent native read')
        observed=event['witnesses']
        if observed is None and not enabled:observed=[]
        if not isinstance(observed,list):raise Missing('returned native witness list unread')
        need(len(observed)==len(set(observed)) and set(observed)==set(expected),'native reporting gates and actual receipt disagree')
        if not all(isinstance(x,list) for x in (before['acts'],after['acts'],before['contacts'],after['contacts'])):
            raise Missing('typed store channels unread')
        prior={x['id'] for x in before['acts']}
        added=[x for x in after['acts'] if x['id'] not in prior]
        if enabled:
            need(len(added)==1,'actual taking did not create one independent typed event')
            act=added[0];fields(act,'id kind tick bookkeeping_maker source')
            need(act['kind']=='taking' and act['tick']==native['tick'] and act['bookkeeping_maker']==native['actor']
                 and act['source']==native['source'],'typed store changed actual taking actor/source/time')
            contacts=[x for x in after['contacts'] if x['act']==act['id']]
            need(len(contacts)==len(expected) and {x['observer'] for x in contacts}==set(expected)
                 and all(x['identified'] is True and x['justified']==native['tick'] for x in contacts),
                 'typed projection is not the actual report-capable witness set')
        else:need(not added,'disabled adapter created a witness event')
        return dict(outcome='PASS',worst=0,limit=0,cases=cases)
    except Fault as error:return dict(outcome='FAIL',worst=1,limit=0,cases=cases,why=str(error))
    except (Missing,KeyError,TypeError,ValueError,OverflowError) as error:
        return dict(outcome='UNMEASURED',worst=None,limit=0,cases=cases,why=str(error))
