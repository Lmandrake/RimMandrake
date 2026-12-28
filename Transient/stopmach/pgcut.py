"""pgcut.py PAGE promise... : cut whole `- **promise.**` bullets (to the next bullet, blank line or heading)."""
import sys,re
p=sys.argv[1]; L=open(p).read().split('\n')
for w in sys.argv[2:]:
    i=[n for n,l in enumerate(L) if re.match(r'\s*[-*] \*\*`?%s`?[.:]?\*\*'%re.escape(w),l)]
    if len(i)!=1: print('NO',w,len(i)); continue
    j=i[0]+1
    while j<len(L) and L[j].strip() and not re.match(r'[-*] |#',L[j]): j+=1
    del L[i[0]:j]
open(p,'w').write('\n'.join(L))
