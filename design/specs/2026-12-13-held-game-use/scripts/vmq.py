import json,sys,urllib.request,urllib.parse
q,start,end,step,out=sys.argv[1:6]
u='http://127.0.0.1:8428/api/v1/query_range?'+urllib.parse.urlencode(dict(query=q,start=start,end=end,step=step))
d=json.load(urllib.request.urlopen(u,timeout=300))
json.dump(d,open(out,'w'))
print(d.get('status'),len(d['data']['result']))
