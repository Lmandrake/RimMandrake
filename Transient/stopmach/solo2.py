import sys,os,time,json,subprocess,resource
sys.path.insert(0,'src/RimMandrake/Utils')
import public_monitors as P
sd='/mnt/d/ClaudeWork/scratch/stopmach/pm'
os.environ.update(HANSOLO_HOME='/home/mandrake/hansolo',RM_DATA_ROOT='/mnt/d/ClaudeWork/rimmandrake',RM_PUBLIC_MONITORS_SOLO_REMOTES='SteveDesktop=stevedesktop-wsl')
for i in range(2):
    a=resource.getrusage(resource.RUSAGE_CHILDREN); t=time.time(); r=P.gather_solo(t,sd); b=resource.getrusage(resource.RUSAGE_CHILDREN)
    print('pass',i,'wall %.0f cpu %.1f'%(time.time()-t,b.ru_utime+b.ru_stime-a.ru_utime-a.ru_stime), len(r['rows']),'rows', [x for x in r['rows'] if x.get('could_not')])
print([(w['mod'],w['state']) for w in P.sn_walks([x for x in r['rows'] if 'mod' in x],t)])
