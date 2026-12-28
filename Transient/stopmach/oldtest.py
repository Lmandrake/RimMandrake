import subprocess,sys,re
def show(f,name,n=45):
    s=subprocess.run(['git','show','main:'+f],capture_output=True,text=True).stdout.split('\n')
    k=re.sub(r'[-\s]','_',name.replace("'",''))
    i=[j for j,l in enumerate(s) if re.search(r'def (t_|test_)?%s\b'%re.escape(k),l)]
    print('=====',name,'@',f.split('/')[-1],i)
    if not i:
        i=[j for j,l in enumerate(s) if name in l or k in l]
        for j in i[:4]: print('   ',s[j][:200])
        return
    j=i[0]; ind=len(s[j])-len(s[j].lstrip())
    out=[s[j]]
    for l in s[j+1:j+n]:
        if l.strip() and len(l)-len(l.lstrip())<=ind: break
        out.append(l[:170])
    print('\n'.join(out))
R='src/RimMandrake/rimflow/'; U='src/RimMandrake/Utils/'
for a in sys.argv[1:]:
    f,n=a.split('::'); show((U if f.startswith('U/') else R)+f.replace('U/','')+'.py',n)
