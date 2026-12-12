"""Offline scene entries must actually execute and have distinct evidence logs."""
import ast
import json
from pathlib import Path
import subprocess
import sys
import tempfile

path = Path(__file__).with_name('make_test_table.py')
tree = ast.parse(path.read_text())
functions = [n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('offline_argv','offline_log_name','run_offline','certified_run','previous_run','input_build')]
ns = {'sys':sys,'Path':Path,'json':json}
exec(compile(ast.Module(body=functions,type_ignores=[]),str(path),'exec'),ns)
assert 'offline_argv' in ns, 'offline scene entries are never executed by table maker'
def t_offline_scene_entries_run():
    plain = {'file':'check.py','entry':None}
    a = dict(plain,entry='scene_a')
    b = dict(plain,entry='scene_b')
    assert ns['offline_argv'](plain) == [sys.executable,'check.py']
    assert ns['offline_argv'](a) == [sys.executable,'check.py','scene_a']
    assert ns['offline_log_name'](a) != ns['offline_log_name'](b)
    import time
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'check.py').write_text('import sys\nfrom pathlib import Path\nPath("ran.mark").write_text(sys.argv[1])\nprint(sys.argv[1:])\nsys.exit(int(sys.argv[1]))\n')
        ns.update(ROOT=root,VER=root,RUNS=root/'logs',subprocess=subprocess,time=time,
                  input_build=lambda t: 'after-command' if (root/'ran.mark').exists() else 'before-command')
        good=ns['run_offline'](dict(file='check.py',entry='0',command='python3 check.py 0'))
        (root/'ran.mark').unlink()
        red=ns['run_offline'](dict(file='check.py',entry='1',command='python3 check.py 1'))
        assert good.get('build')=='before-command' and good.get('command')=='python3 check.py 0', good
        assert red.get('build')=='before-command' and red.get('command')=='python3 check.py 1', red
        assert good['rc']==0 and good['result']=='PASS'
        assert red['rc']==1 and red['result']=='FAIL'
        assert good['log']!=red['log']
    print('table maker worst=0 omitted entries or log collisions; limit=0; cases=6')


def t_table_build_records_offline_scene_runs():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        concept = root / "design/concepts/LeaningScrub"
        version = concept / "version"
        maker = version / "pilot_throwaway" / path.name
        maker.parent.mkdir(parents=True)
        maker.write_bytes(path.read_bytes())

        mod = root / "src/RimMandrake/LeaningScrub"
        mod.mkdir(parents=True)
        for name in (
            "selftest_leaningscrub.py",
            "selftest_leaningscrub_fauna_behaviours.py",
            "selftest_leaningscrub_gpt_fixes.py",
            "selftest_leaningscrub_shirrel_glide.py",
            "selftest_leaningscrub_site.py",
            "selftest_scrub_soundscape.py",
            "selftest_scrub_wildlife_zero_paths.py",
            "selftest_scrub_wind.py",
            "selftest_sweetline_shed_probe.py",
            "selftest_leaningscrub_fuzz.py",
            "lint_leaningscrub_defs.py",
            "selftest_stage3_batch.py",
        ):
            (mod / name).touch()

        script = mod / "check.py"
        script.write_text(
            "import sys\n"
            "from pathlib import Path\n"
            "def scene_good():\n"
            "    print('scene_good ran')\n"
            "    return 0\n"
            "def scene_bad():\n"
            "    print('scene_bad ran')\n"
            "    return 1\n"
            "def scene_live():\n"
            "    Path('live-ran.mark').touch()\n"
            "sys.exit(globals()[sys.argv[1]]())\n"
        )
        scenes = [
            {"id": entry, "entry_point": f"{script.relative_to(root)}::{entry}",
             "requirement": ["observer"]}
            for entry in ("scene_good", "scene_bad")
        ]
        scenes.append({
            "id": "scene_live",
            "entry_point": f"{script.relative_to(root)}::scene_live",
            "requirement": ["live_observer"],
        })
        for file, data in (
            (concept / "tree.json", {"leaves": [
                {"id": "observer", "tier_proposed": "offline"},
                {"id": "live_observer", "tier_proposed": "live_minimal"},
            ]}),
            (concept / "record.json", {"inventory": []}),
            (concept / "scenes.json", {"scenes": scenes}),
            (concept / "coverage_verdict.json", {"checklist": []}),
            (version / "locked_bars.json", {"ids": ["observer", "live_observer"]}),
        ):
            file.write_text(json.dumps(data))
        held = root / "design/RimMandrake/validation_holding/owner_look_defects_2026-11-12.md"
        held.parent.mkdir(parents=True)
        held.touch()

        subprocess.run([sys.executable, str(maker)], cwd=root, check=True, capture_output=True)
        table = json.loads((version / "test_table.json").read_text())
        live = table["tests"]["scene_live"]
        assert live["kind"] == "live_minimal", live
        assert not (root / "live-ran.mark").exists(), "live scene executed during table construction"
        assert live["runs_today"]["ran"] is False, live
        logs = []
        for entry, rc, result in (("scene_good", 0, "PASS"), ("scene_bad", 1, "FAIL")):
            run = table["tests"][entry]["runs_today"]
            assert run["ran"] is True, f"{entry} was not executed during table construction"
            assert (run["rc"], run["result"]) == (rc, result), run
            log = Path(run["log"])
            assert log.read_text().strip() == f"{entry} ran", run
            logs.append(log)
        assert logs[0] != logs[1], logs
        print("table build worst=0 missing, incorrect, or unexpected scene runs; limit=0; cases=3")


def t_certified_runs_are_reused():
    assert 'certified_run' in ns, 'table rebuild discards current certified runs'
    test=dict(id='scene',file='check.py',entry='0',command='python3 check.py 0',reads=['check.py'])
    stamp=dict(ran=True,rc=0,result='PASS',command=test['command'],build='current')
    table={'tests':{'scene':{'runs_today':stamp}}}
    assert ns['certified_run'](test,table,lambda t:'current')==stamp
    assert ns['certified_run'](test,table,lambda t:'changed') is None
    assert ns['certified_run'](dict(test,command='another command'),table,lambda t:'current') is None
    red_stamp=dict(stamp,rc=1)
    assert ns['certified_run'](test,{'tests':{'scene':{'runs_today':red_stamp}}},lambda t:'current') is None
    import time
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'check.py').write_text('from pathlib import Path\nPath("executed.mark").write_text("ran")\n')
        (root/'test_table.json').write_text(json.dumps(table))
        ns.update(ROOT=root,VER=root,RUNS=root/'logs',subprocess=subprocess,time=time,input_build=lambda t:'current')
        reused=ns['run_offline'](test)
        assert {k:reused.get(k) for k in stamp}==stamp and reused.get('reused') is True, reused
        assert not (root/'executed.mark').exists(), 'a certified unchanged command executed again'
        ns['input_build']=lambda t:'changed'
        rerun=ns['run_offline'](test)
        assert (root/'executed.mark').exists() and rerun.get('build')=='changed' and rerun['result']=='PASS', rerun
    print('certified run reuse worst=0 stale or repeated runs; limit=0; cases=6')


def main():
    t_certified_runs_are_reused()
    t_offline_scene_entries_run()
    t_table_build_records_offline_scene_runs()
    return 0


if __name__ == "__main__":
    sys.exit(main())
