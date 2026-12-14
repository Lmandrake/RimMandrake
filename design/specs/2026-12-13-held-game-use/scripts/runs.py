import json,glob,os,re,sys,collections
D='/mnt/d/ClaudeWork/rimmandrake/dispatcher/detached'
T0=int(sys.argv[1]); out=[]
for f in glob.glob(D+'/rm-*.json'):
    if f.endswith('.alive.json'): continue
    m=re.search(r'-(\d{10})\.json$',f)
    if not m: continue
    try: d=json.load(open(f))
    except Exception: continue
    env=d.get('env') or {}
    st=d.get('at') or int(m.group(1))
    he=d.get('host_end') or {}
    end=he.get('ended') or d.get('ended')
    if (end or 9e12) < T0: continue
    if st < T0-86400*2 and end is None: continue
    out.append(dict(unit=d.get('unit'),item=d.get('item'),host=d.get('host'),inst=env.get('RM_GAME_INSTANCE'),
        stage=env.get('RM_CONTROL_STAGE'),mod=env.get('RM_CONTROL_MOD'),start=st,end=end,status=d.get('status'),
        result=he.get('result'),model_s=d.get('model_seconds'),tool_s=d.get('tool_seconds')))
json.dump(out,open(sys.argv[2],'w'),indent=0)
c=collections.Counter((r['host'],r['inst'],r['stage']) for r in out)
for k,v in c.most_common(40): print(k,v)
print(len(out))
