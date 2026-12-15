import json,sys,re,collections
for line in open(sys.argv[1]):
    m, u, p = line.rstrip().split(maxsplit=2)
    c=collections.Counter()
    for l in open(p,errors="replace"):
        if '"tool_use"' in l:
            for g in re.findall(r"\b(ArchSmall|ArchBig|Steve1|Steve2|Steve3)\b", l): c[g]+=1
    print(m,u[-45:],dict(c.most_common(3)))
