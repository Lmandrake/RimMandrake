import json,subprocess,concurrent.futures as F,sys,os
d=json.load(open('src/RimMandrake/Utils/publish_tree_checks.json'))
os.makedirs('/tmp/tree',exist_ok=True)
def run(c):
    p=c['test']
    if not os.path.exists(p): return p,'ABSENT',''
    r=subprocess.run(['nice','-n','15','python3',p]+c.get('args',[]),capture_output=True,text=True,stdin=subprocess.DEVNULL,timeout=1500)
    out=r.stdout+r.stderr
    open('/tmp/tree/'+p.replace('/','_')+'.log','w').write(out)
    return p,r.returncode,'\n'.join([l[:220] for l in out.splitlines() if 'FAIL' in l or 'Error' in l][:6])
with F.ThreadPoolExecutor(4) as ex:
    for p,rc,o in ex.map(run,d['checks']):
        if rc!=0: print('RED',p,rc); print(o)
