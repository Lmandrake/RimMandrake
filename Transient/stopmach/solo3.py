import sys,os,time,json,subprocess
sys.path.insert(0,'src/RimMandrake/Utils')
import public_monitors as P
k=json.load(open('/mnt/d/ClaudeWork/scratch/stopmach/pm/solo_cache.json'))['Archmagi']
print(len(k), sum(':' in (d.get('_sig') or '') for d in k.values()), {d['_sig'].partition(':')[2][:8] for d in k.values()})
for i in range(3):
    t=time.time();x=subprocess.run(['python3','-c',P.LOCKS],cwd='/home/mandrake/hansolo',capture_output=True,text=True);print(x.stdout[:8],x.stderr[-200:],round(time.time()-t,1));time.sleep(3)
env=dict(os.environ,HS_LOCKS=x.stdout.strip())
o=subprocess.run(['python3','-c',P.PICK_RUN,json.dumps({r:d['_sig'] for r,d in k.items()})],cwd='/home/mandrake/hansolo',capture_output=True,text=True,env=env).stdout.split()
print(len(o),[x for x in o if x[0]!='='])
