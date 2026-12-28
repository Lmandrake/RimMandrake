import subprocess,ast,sys
for p in sys.argv[1:]:
    def d(src):
        return {n.name:(n.end_lineno-n.lineno+1, (ast.get_docstring(n) or '').split('\n')[0][:110]) for n in ast.parse(src).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    a=d(subprocess.run(['git','show','main:'+p],capture_output=True,text=True).stdout); b=d(open(p).read())
    print('==',p)
    for k in a:
        if k not in b: print('  -',k,*a[k])
