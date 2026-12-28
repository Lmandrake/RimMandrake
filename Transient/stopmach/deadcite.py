import re,sys,subprocess,os,collections
tracked=set(subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.split('\n'))
base=collections.defaultdict(list)
for t in tracked: base[os.path.basename(t)].append(t)
gone=set(subprocess.run('git diff --diff-filter=D --name-only main',shell=True,capture_output=True,text=True).stdout.split('\n'))
gb={os.path.basename(g):g for g in gone if g}
for f in sys.argv[1:]:
    for i,l in enumerate(open(f,encoding='utf-8',errors='replace'),1):
        hits=[]
        for w in re.findall(r'[\w./*<>-]+\.(?:py|md|json|jsonl|timer|service|sh|html|txt)\b',l):
            b=os.path.basename(w)
            if '<' in w or '*' in w: continue
            if b in gb and b not in base: hits.append(b)
            elif '/' in w and w in gone: hits.append(w)
        if hits: print('%s:%d: %s'%(f,i,' '.join(sorted(set(hits)))))
