"""rmf.py <paths or fnmatch patterns>...: git rm, then sweep test rows, pipeline_files rows and boundary page rows. Appends gone pages to /tmp/pages_all"""
import sys,os,json,glob,subprocess,fnmatch
B='src/RimMandrake/Utils/pipeline_tests.d/'
t=[x for x in subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.split('\n') if x]
sel=[]
for p in sys.argv[1:]:
    m=[x for x in t if x==p or fnmatch.fnmatch(x,p)]
    if not m: print('NO MATCH',p)
    sel+=m
sel=sorted(set(sel))
for i in range(0,len(sel),300): subprocess.run(['git','rm','-q','-f','--']+sel[i:i+300],check=True)
import re; SS=set(sel); TR=[x for x in t if x not in SS]; import functools; TS=set(TR); ALL='\n'.join(TR)
@functools.lru_cache(None)
def ex(p):
    if p in TS: return True
    if not any(c in p for c in '*?['): return False
    r=re.compile(fnmatch.translate(p)); return any(r.match(x) for x in TR)
n=0
for j in glob.glob(B+'tests/*.json'):
    d=json.load(open(j))
    if not os.path.exists(d['test']): os.remove(j); n+=1; continue
    i=[x for x in d.get('inputs') or [] if ex(x) or not x.startswith(('src/','design/','.claude/','infrastructure/'))]
    if i!=(d.get('inputs') or []): d['inputs']=i; open(j,'w').write(json.dumps(d,indent=2,ensure_ascii=False)+'\n'); n+=1
for j in glob.glob(B+'pipeline_files/*.json'):
    if not ex(json.load(open(j))['glob']): os.remove(j); n+=1
pg=[]
for j in glob.glob('src/RimMandrake/Utils/boundary_pages.d/*.json'):
    d=json.load(open(j)); q=(d.get('tests') or '').split('::')[0]
    if q and not os.path.exists(q): os.remove(j); pg.append(d['page'])
open('/tmp/pages_all','a').write(''.join(p+'\n' for p in pg))
print('removed',len(sel),'files; rows',n,'; pages',len(pg))
