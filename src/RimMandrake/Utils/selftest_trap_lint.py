#!/usr/bin/env python3
"""trap_lint.py and block_trap_commands.py: each rule goes red on a planted instance and stays green on its clean twin.

Page: design/specs/2026-12-20-trap-checkers/boundary.md (one t_ test for each promise there).

    python3 src/RimMandrake/Utils/selftest_trap_lint.py
"""
import contextlib
import io
import json
import os
import shutil
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import trap_lint as L  # noqa: E402

HOOK_TEST = HERE.parents[2] / ".claude" / "hooks" / "selftest_block_trap_commands.py"

CLEAN = {
    "src/ok_time.py": "import calendar, time\nt = calendar.timegm(time.strptime(s, F))\nu = time.mktime(x)\n",
    "src/ok_pgrep.py": ('"""Never `pgrep -f foo` here."""\nimport subprocess\n'
                        '# pkill -f foo would match itself\n'
                        'subprocess.run(["pgrep", "-A", "-f", "foo"])\nsubprocess.run("pgrep -Af foo", shell=True)\n'
                        'subprocess.run(["pgrep", "foo"])\nBRIEF = "Never `pkill -f`."\n'),
    "src/ok_kill.sh": "#!/bin/sh\n# taskkill /IM x.exe kills them all\ntaskkill.exe /PID 1234 /F\npgrep -A -f foo\n",
    "src/ok_defs.py": "class A:\n    def f(self): pass\nclass B:\n    def f(self): pass\ndef g(): pass\n",
    "src/ok_cli.py": ("import argparse, sys\nif __name__ == '__main__':\n    a = argparse.ArgumentParser().parse_args()\n"
                      "    open(sys.argv[1], 'w').write('x')\n"),
    "src/Tools/a.py": "x = 1\n",
    "src/Tools/b.py": "x = 2\n",
}

PLANTS = {
    "mktime-timezone": ("src/bad_time.py",
                        "import time\nt = time.mktime(time.strptime(s, F)) - time.timezone\n"),
    "pgrep-f-self": ("src/bad_pgrep.py", 'import subprocess\nsubprocess.run(["pgrep", "-f", "my_tool.py"])\n'),
    "taskkill-im": ("src/bad_kill.ps1", "taskkill /im RimWorldWin64.exe /F\n"),
    "twice-defined": ("src/bad_defs.py", "def calm():\n    return 1\ndef calm():\n    return 2\n"),
    "case-twin-paths": ("src/tools/c.py", "x = 3\n"),
    "help-acts": ("src/bad_cli.py", "import sys\nif __name__ == '__main__':\n    open(sys.argv[1], 'w').write('x')\n"),
}

TEMPS = []


def tree(extra=None):
    root = tempfile.mkdtemp(prefix="trap-lint-")
    TEMPS.append(root)
    subprocess.run(["git", "-C", root, "init", "-q"], check=True, capture_output=True)
    for rel, text in {**CLEAN, **(extra or {})}.items():
        p = Path(root, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    subprocess.run(["git", "-C", root, "add", "-A"], check=True, capture_output=True)
    # A case-insensitive disk (macOS) writes src/tools/c.py into src/Tools/, so the index then holds no case twin.
    # Put each planted path in the index under its exact case, as a case-sensitive disk (Linux) would.
    listed = subprocess.run(["git", "-C", root, "ls-files", "-z"], check=True, capture_output=True,
                            text=True).stdout.split("\0")
    for rel, text in (extra or {}).items():
        wrong = [x for x in listed if x.lower() == rel.lower() and x != rel]
        if not wrong:
            continue
        subprocess.run(["git", "-C", root, "rm", "-q", "--cached", *wrong], check=True, capture_output=True)
        blob = subprocess.run(["git", "-C", root, "hash-object", "-w", "--stdin"], input=text, check=True,
                              capture_output=True, text=True).stdout.strip()
        subprocess.run(["git", "-C", root, "update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, rel)],
                       check=True, capture_output=True)
    return root


def lint(root, *a, baseline=None):
    with contextlib.redirect_stdout(io.StringIO()) as o:
        rc = L.main(["--root", root, "--baseline", baseline or os.path.join(root, "none.json"), *a])
    return rc, o.getvalue()


def t_each_rule_red_alone_and_clean_twin_green():
    rc, out = lint(tree())
    assert rc == 0 and "OK" in out, out
    for rule, (rel, text) in PLANTS.items():
        rc, out = lint(tree({rel: text}))
        fails = [line.split()[1] for line in out.splitlines() if line.startswith("FAIL ")]
        assert rc == 1 and fails == [rule], (rule, out)


def t_command_text_read_as_invocations_not_mentions():
    red = ["while pgrep -f foo; do sleep 1; done", "pkill -f 'claude -p'", "x; pgrep -af pat | head",
           "taskkill.exe /F /IM python.exe", 'cmd.exe /c "taskkill /im dotnet.exe"',
           "kill $(pgrep -f 'lane2/plant_faults[.]py' | head -1)", "timeout 30 pkill -f x",
           "ssh -o BatchMode=yes host 'pkill -f rimworld'", "env A=1 pgrep -f pat",
           "cat <<EOF > x\nbody\nEOF\npkill -f 'maxdepth 6 -name'"]
    green = ["pgrep -A -f foo", "pgrep -fA foo", "pkill --ignore-ancestors -f foo", "pgrep foo",
             "Never `pkill -f`.", "taskkill /PID 12 /F", "grep -c pgrep notes.txt",
             'git grep -n "pgrep -f foo"', "echo taskkill /IM x.exe", "ssh host 'pgrep -Af x'",
             "python3 - <<'E'\nimport os  # pgrep -f y\nos.system('taskkill /IM a.exe')\nE\necho done"]
    for c in red:
        assert L.command_hits(c), c
    for c in green:
        assert not L.command_hits(c), c


def t_trap_ok_mark_allows_one_line():
    rc, out = lint(tree({"src/kept.py": 'import subprocess\nsubprocess.run(["pgrep", "-f", "x"])  '
                                        '# trap-ok: filters itself below\n',
                         "src/kept.sh": "# trap-ok: one game only on this box\ntaskkill /IM a.exe\n"}))
    assert rc == 0, out
    rc, out = lint(tree({"src/kept.py": 'import subprocess\nsubprocess.run(["pgrep", "-f", "x"])  '
                                        '# trap-ok: filters itself below\n'
                                        'subprocess.run(["pgrep", "-f", "y"])\n',
                         "src/kept.sh": "# trap-ok: one game only on this box\ntaskkill /IM a.exe\n"
                                        "taskkill /IM b.exe\n"}))
    places = sorted(line.split()[2] for line in out.splitlines() if line.startswith("FAIL "))
    assert rc == 1 and places == ["src/kept.py:3", "src/kept.sh:3"], out


def t_baseline_holds_old_scripts_not_new_ones():
    root = tree({"src/old_cli.py": PLANTS["help-acts"][1], "src/new_cli.py": PLANTS["help-acts"][1]})
    b = os.path.join(root, "base.json")
    Path(b).write_text(json.dumps({"help-acts": ["src/old_cli.py"]}))
    rc, out = lint(root, baseline=b)
    assert rc == 1 and "help-acts src/new_cli.py" in out and "old_cli" not in out, out


def t_selftests_and_fixtures_not_read():
    text = PLANTS["mktime-timezone"][1]
    rc, out = lint(tree({"src/selftest_x.py": text, "src/fixtures/y.py": text}))
    assert rc == 0, out


def t_could_not_look_is_not_green():
    empty = tempfile.mkdtemp(prefix="trap-lint-nogit-")
    TEMPS.append(empty)
    rc, out = lint(empty)                                  # not a git tree: git ls-files fails
    assert rc == 3, out
    rc, out = lint(tree({"src/broken.py": "import time\ntime.mktime(\n"}))
    assert rc == 3 and "COULD NOT LOOK src/broken.py" in out, out
    rc, out = lint(tree({"src/plain.py": "def broken(\n"}))
    assert rc == 3 and "COULD NOT LOOK src/plain.py" in out, out


def t_real_tree_read_and_green():
    every = L.tracked(L.TOP)
    assert sum(p.endswith(".py") for p in every) > 1000, "sanity probe: the lister saw too few files"
    with contextlib.redirect_stdout(io.StringIO()) as o:
        rc = L.main(["--root", L.TOP])
    assert rc == 0, o.getvalue()[-2000:]


def t_hook_refuses_each_trap_and_passes_mentions():
    r = subprocess.run([sys.executable, str(HOOK_TEST)], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0 and "RESULT: PASS" in r.stdout, r.stdout[-3000:] + r.stderr[-1000:]


def t_delete_through_a_link_into_a_game_refused():
    spec = importlib.util.spec_from_file_location("selftest_block_trap_commands", str(HOOK_TEST))
    hook_test = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook_test)
    assert hook_test.link_delete_cases() == 0, "a link-delete case of the hook's selftest failed (its lines above)"


def main():
    tests = [t_each_rule_red_alone_and_clean_twin_green, t_command_text_read_as_invocations_not_mentions,
             t_trap_ok_mark_allows_one_line, t_baseline_holds_old_scripts_not_new_ones,
             t_selftests_and_fixtures_not_read, t_could_not_look_is_not_green, t_real_tree_read_and_green,
             t_hook_refuses_each_trap_and_passes_mentions, t_delete_through_a_link_into_a_game_refused]
    bad = 0
    try:
        for t in tests:
            try:
                t()
                print("PASS %s" % t.__name__)
            except AssertionError as e:
                bad += 1
                print("FAIL %s: %s" % (t.__name__, e))
    finally:
        for d in TEMPS:
            shutil.rmtree(d, ignore_errors=True)
    print("RESULT: %s (%d of %d failed)" % ("PASS" if not bad else "FAIL", bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
