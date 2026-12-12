"""Offline scene entries must actually execute and have distinct evidence logs."""
import ast
from pathlib import Path
import sys
import tempfile

path = Path(__file__).with_name('make_test_table.py')
tree = ast.parse(path.read_text())
functions = [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('offline_argv','offline_log_name','run_offline')]
ns = {'sys':sys,'Path':Path}
exec(compile(ast.Module(body=functions,type_ignores=[]),str(path),'exec'),ns)
assert 'offline_argv' in ns, 'offline scene entries are never executed by table maker'
def t_offline_scene_entries_run():
    plain = {'file':'check.py','entry':None}
    a = dict(plain,entry='scene_a')
    b = dict(plain,entry='scene_b')
    assert ns['offline_argv'](plain) == [sys.executable,'check.py']
    assert ns['offline_argv'](a) == [sys.executable,'check.py','scene_a']
    assert ns['offline_log_name'](a) != ns['offline_log_name'](b)
    import subprocess,time
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'check.py').write_text('import sys\nprint(sys.argv[1:])\nsys.exit(int(sys.argv[1]))\n')
        ns.update(ROOT=root,RUNS=root/'logs',subprocess=subprocess,time=time)
        good=ns['run_offline'](dict(file='check.py',entry='0'))
        red=ns['run_offline'](dict(file='check.py',entry='1'))
        assert good['rc']==0 and good['result']=='PASS'
        assert red['rc']==1 and red['result']=='FAIL'
        assert good['log']!=red['log']
    print('table maker worst=0 omitted entries or log collisions; limit=0; cases=6')


def main():
    t_offline_scene_entries_run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
