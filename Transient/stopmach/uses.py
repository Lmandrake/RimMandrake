import ast,re,json,sys,collections
E=json.load(open('/mnt/d/ClaudeWork/scratch/stopmach/edges.json'))['edges']
P=re.compile(r'^(maturation\w*|modledger\w*)$')
for f in sorted(E):
    if not f.startswith('src/RimMandrake/') or 'selftest' in f or P.match(f.split('/')[-1][:-3]) or not f.endswith('.py'): continue
    if not any(P.match(x.split('/')[-1][:-3]) and k=='import' for x,k in E[f].items()): continue
    t=ast.parse(open(f).read()); al={}; use=collections.defaultdict(set)
    for n in ast.walk(t):
        if isinstance(n,ast.Import):
            for a in n.names:
                b=a.name.split('.')[-1]
                if P.match(b): al[a.asname or a.name]=b; use[b]
        elif isinstance(n,ast.ImportFrom):
            m=(n.module or '').split('.')[-1]
            for a in n.names:
                if P.match(m): use[m].add(a.name)
                elif P.match(a.name): al[a.asname or a.name]=a.name; use[a.name]
    for n in ast.walk(t):
        if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id in al: use[al[n.value.id]].add(n.attr)
    print(f.replace('src/RimMandrake/','')+': '+'; '.join('%s(%s)'%(k,', '.join(sorted(v))) for k,v in use.items()))
