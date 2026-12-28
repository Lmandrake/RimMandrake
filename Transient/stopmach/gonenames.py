"""names defined at top level on origin/main in Utils/rimflow/.claude/hooks but nowhere now; uses of .name / 'name' in live non-test code"""
import subprocess,ast,re,os,collections
def g(*a): return subprocess.run(['git']+list(a),capture_output=True,text=True).stdout
D=('src/RimMandrake/Utils/','src/RimMandrake/rimflow/','.claude/hooks/')
def names(src):
    try:t=ast.parse(src)
    except Exception:return set()
    o=set()
    for n in ast.walk(t):
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)): o.add(n.name)
    for n in t.body:
        if isinstance(n,ast.Assign):
            for x in n.targets:
                for y in ast.walk(x):
                    if isinstance(y,ast.Name): o.add(y.id)
    return o
old=[f for f in g('ls-tree','-r','origin/main','--name-only').split('\n') if f.startswith(D) and f.endswith('.py') and '/selftest' not in f]
p=subprocess.Popen(['git','cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
on=collections.defaultdict(set)
for f in old:
    p.stdin.write(('origin/main:%s\n'%f).encode()); p.stdin.flush()
    h=p.stdout.readline().split(); 
    if len(h)<3: continue
    b=p.stdout.read(int(h[2])); p.stdout.read(1)
    for n in names(b.decode('utf-8','replace')): on[n].add(f)
nn=set(); allf=[f for f in g('ls-files','*.py').split('\n') if f and os.path.exists(f)]
txt={}
for f in allf:
    s=open(f,encoding='utf-8',errors='replace').read(); txt[f]=s
    nn|=names(s)
gone={n for n in on if n not in nn and len(n)>3}
import pathlib,argparse,threading,sqlite3,datetime,shutil,tempfile,hashlib,signal,socket,json,time,collections as C2,http.server,urllib.request,xml.etree.ElementTree as ET,contextlib,random,math,itertools,zipfile
STD=set()
for o in [str,bytes,list,dict,set,int,float,tuple,re,re.compile('x'),re.match('x','x'),pathlib.Path,argparse.ArgumentParser,threading.Thread,threading,sqlite3,sqlite3.Connection,datetime.datetime,datetime.date,datetime.timedelta,shutil,tempfile,hashlib,signal,socket,socket.socket,json,time,C2.deque,C2.Counter,os,os.path,subprocess,subprocess.Popen,http.server.BaseHTTPRequestHandler,urllib.request,ET,ET.Element,contextlib,random,math,itertools,ast,ast.NodeVisitor,zipfile.ZipFile,collections]: STD|=set(dir(o))
STD|={'args','stdout','normal','elts','text','line','size','sign','row','name','info','polygon','rectangle','ellipse','rotate','convert','paste','resize','load','save','index','data','body','path','where','stack','color','zeros','inner'}
gone-=STD
print(len(gone),'gone names')
r=re.compile(r'\.([A-Za-z_]\w+)\b')
for f in sorted(allf):
    if '/selftest' in f or not f.startswith(('src/','.claude')): continue
    try:t=ast.parse(txt[f])
    except Exception: continue
    hit=collections.defaultdict(list)
    for n in ast.walk(t):
        if isinstance(n,ast.Attribute) and n.attr in gone: hit[n.attr].append(n.lineno)
        if isinstance(n,ast.Call) and getattr(n.func,'id','')in('getattr','hasattr') and len(n.args)>1 and isinstance(n.args[1],ast.Constant) and n.args[1].value in gone: hit[n.args[1].value].append(n.lineno)
    if hit: print(f.replace('src/RimMandrake/',''),{k:(v[:4],sorted(on[k])[0].split('/')[-1]) for k,v in hit.items()})
