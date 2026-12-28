import re,sys
sys.path.insert(0,'src/RimMandrake/rimflow')
import control_settings as S
D=set(S.DECLARATIONS); fam={d.split('.')[0] for d in D}|{'ticket_lane','slot_allocator','router','mod_pipeline','role_models','role_caps'}
for p in sys.argv[1:]:
    for n,l in enumerate(open(p),1):
        for m in re.findall(r'["\']((?:%s)\.[a-z_.A-Z0-9]+)["\']'%'|'.join(fam),l):
            if m not in D and not any(d.startswith(m+'.') for d in D) and not m.endswith(('.py','.json','.jsonl','.md')): print(p.split('/')[-1],n,m, l.strip()[:110])
