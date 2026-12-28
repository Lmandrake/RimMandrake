import json,re,sys,os,collections
D='/mnt/d/ClaudeWork/scratch/stopmach/'
E=json.load(open(D+'edges.json'))['edges']
GO=re.compile(open(D+'go.rx').read().replace('\n','').strip())
rev=collections.defaultdict(set)
for f,o in E.items():
    for g,k in o.items(): rev[g].add((f,k))
go=[f for f in E if GO.search(f)]
test=lambda f:'selftest' in f or '/acceptance/' in f or '/tests/' in f or 'accept' in f
gs=set(go)
users=collections.defaultdict(list)
for g in go:
    if test(g): continue
    for f,k in rev[g]:
        if f not in gs and not test(f): users[f].append(os.path.basename(g)[:-3]+('' if k=='import' else '*'))
print(len(go),'go files; outside users:')
b=lambda f:f.replace('src/RimMandrake/','')
for f,u in sorted(users.items(),key=lambda x:-len(x[1])): print(b(f),':',' '.join(sorted(u)))
