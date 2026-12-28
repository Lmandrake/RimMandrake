import sys,os,time,resource
sys.path.insert(0,os.path.join(os.getcwd(),'src/RimMandrake/Utils'))
os.environ.update(RM_DATA_ROOT='/mnt/d/ClaudeWork/rimmandrake',AUGUR_HOME='/mnt/d/ClaudeWork/augur',HANSOLO_HOME='/home/mandrake/hansolo',RM_PUBLIC_MONITORS_SOLO_REMOTES='SteveDesktop=stevedesktop-wsl')
import public_monitors as P
def cpu():
    a=resource.getrusage(resource.RUSAGE_SELF);b=resource.getrusage(resource.RUSAGE_CHILDREN)
    return a.ru_utime+a.ru_stime, b.ru_utime+b.ru_stime
sd='/mnt/d/ClaudeWork/scratch/stopmach/pm'; now=time.time()
def t(n,f):
    c=cpu();w=time.time();r=f();d=cpu();print('%-10s self %.1f kids %.1f wall %.1f'%(n,d[0]-c[0],d[1]-c[1],time.time()-w),file=sys.stderr);return r
t('roadmap',lambda:P.refresh_roadmap(now,sd,sd+'/site'))
t('fleet',lambda:P.gather_fleet(now)); s=t('solo',lambda:P.gather_solo(now,sd)); t('code',lambda:P.gather_code(now,sd)); t('mods',lambda:P.gather_mods(now,sd)); t('ops',lambda:P.gather_ops(now))
t('build',lambda:P.build(now,sd,sd+'/site'))
print([ (r.get('machine'),r.get('name') or r.get('run'), r.get('state')) for r in s['rows']][:60],file=sys.stderr)
