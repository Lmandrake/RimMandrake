import json,sys
d=json.load(open(sys.argv[1]))
last=None
for s in d['snaps']:
    def cr(v):
        return None if v is None else ('T' if 'canReach=True' in v else 'F' if 'canReach=False' in v else v[:20])
    pk=(s.get('pocket') or '')
    pk=' '.join(x for x in pk.split() if x.split('=')[0] in ('pocket','size','depth'))
    key=(tuple(s['dl']),cr(s.get('in')),cr(s.get('in68')),cr(s.get('plot')),tuple(s.get('at') or ()),s.get('job'),pk)
    if key!=last:
        sw=(s.get('swim') or '')
        sw=' '.join(x for x in sw.split() if x.split('=')[0] in ('water','deepCell','exhaustion'))
        print(s['t'],s['tag'],'dl',s['dl'],'in',cr(s.get('in')),'in68',cr(s.get('in68')),'plot',cr(s.get('plot')),'at',s.get('at'),s.get('job'),'|',pk,'|',sw)
        last=key
print('arrived',d.get('arrived'),'order',d.get('orderSaid'),'reachAfter',d.get('reachAfter'))
