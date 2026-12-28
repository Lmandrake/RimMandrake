import sys,os,time,json,subprocess
sys.path.insert(0,'src/RimMandrake/Utils')
import public_monitors as P
sd='/mnt/d/ClaudeWork/scratch/stopmach/pm'
k=json.load(open(sd+'/solo_cache.json'))
import resource
for n in k: print(n,len(k[n]))
c=P.solo_cmd('/home/mandrake/hansolo',{r:d.get('_sig') for r,d in k['Archmagi'].items()})
t=time.time(); o=subprocess.run(['bash','-c',c],capture_output=True,text=True).stdout; print('wall',time.time()-t, 'cpu',resource.getrusage(resource.RUSAGE_CHILDREN)[:2])
for d in json.loads(o):
    if d and not d.get('_held'): print(d.get('_run') or d.get('_later'), (d.get('state') or {}).get('key'), (d.get('walk') or {}).get('needed'), P.keepable(d) is not None)
