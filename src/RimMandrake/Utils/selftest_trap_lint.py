#!/usr/bin/env python3
"""trap_lint.py on a made-up git tree: each rule goes red on a planted instance and stays green on its clean twin.

Page: design/specs/2026-12-20-trap-checkers/boundary.md.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trap_lint as L  # noqa: E402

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


def git(root, *a):
    subprocess.run(["git", "-C", root, *a], check=True, capture_output=True)


class T(unittest.TestCase):
    def tree(self, extra=None):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        root = t.name
        git(root, "init", "-q")
        for rel, text in {**CLEAN, **(extra or {})}.items():
            p = Path(root, rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        git(root, "add", "-A")
        return root

    def run_(self, root, *a):
        with contextlib.redirect_stdout(io.StringIO()) as o:
            rc = L.main(["--root", root, "--baseline", os.path.join(root, "none.json"), *a])
        return rc, o.getvalue()

    def test_the_clean_tree_is_green(self):
        rc, out = self.run_(self.tree())
        self.assertEqual(rc, 0, out)
        self.assertIn("OK", out)

    def test_each_planted_trap_goes_red_alone(self):
        for rule, (rel, text) in PLANTS.items():
            with self.subTest(rule=rule):
                rc, out = self.run_(self.tree({rel: text}))
                self.assertEqual(rc, 1, out)
                fails = [l.split()[1] for l in out.splitlines() if l.startswith("FAIL ")]
                self.assertEqual(fails, [rule], out)

    def test_command_text_forms(self):
        red = ["while pgrep -f foo; do sleep 1; done", "pkill -f 'claude -p'", "x; pgrep -af pat | head",
               "taskkill.exe /F /IM python.exe", 'cmd.exe /c "taskkill /im dotnet.exe"',
               "kill $(pgrep -f 'lane2/plant_faults[.]py' | head -1)", "timeout 30 pkill -f x",
               "ssh -o BatchMode=yes host 'pkill -f rimworld'", "env A=1 pgrep -f pat"]
        green = ["pgrep -A -f foo", "pgrep -fA foo", "pkill --ignore-ancestors -f foo", "pgrep foo",
                 "Never `pkill -f`.", "taskkill /PID 12 /F", "grep -c pgrep notes.txt",
                 'git grep -n "pgrep -f foo"', "echo taskkill /IM x.exe", "ssh host 'pgrep -Af x'"]
        for c in red:
            self.assertTrue(L.command_hits(c), c)
        for c in green:
            self.assertFalse(L.command_hits(c), c)

    def test_a_trap_ok_mark_allows_one_line(self):
        rc, out = self.run_(self.tree({"src/kept.py": 'import subprocess\nsubprocess.run(["pgrep", "-f", "x"])  '
                                                     '# trap-ok: filters itself below\n',
                                       "src/kept.sh": "# trap-ok: one game only on this box\ntaskkill /IM a.exe\n"}))
        self.assertEqual(rc, 0, out)

    def test_a_baselined_script_is_not_held_but_a_new_one_is(self):
        root = self.tree({"src/old_cli.py": PLANTS["help-acts"][1], "src/new_cli.py": PLANTS["help-acts"][1]})
        b = os.path.join(root, "base.json")
        Path(b).write_text(json.dumps({"help-acts": ["src/old_cli.py"]}))
        with contextlib.redirect_stdout(io.StringIO()) as o:
            rc = L.main(["--root", root, "--baseline", b])
        self.assertEqual(rc, 1)
        self.assertIn("help-acts src/new_cli.py", o.getvalue())
        self.assertNotIn("old_cli", o.getvalue())

    def test_selftests_and_fixtures_are_not_read(self):
        rel, text = PLANTS["mktime-timezone"]
        rc, out = self.run_(self.tree({"src/selftest_x.py": text, "src/fixtures/y.py": text}))
        self.assertEqual(rc, 0, out)

    def test_could_not_look_is_not_green(self):
        with tempfile.TemporaryDirectory() as d:
            rc, out = self.run_(d)                                   # not a git tree: git ls-files fails
        self.assertEqual(rc, 3, out)
        rc, out = self.run_(self.tree({"src/broken.py": "import time\ntime.mktime(\n"}))
        self.assertEqual(rc, 3, out)
        self.assertIn("COULD NOT LOOK src/broken.py", out)

    def test_the_real_tree_reads_and_is_green(self):
        top = L.TOP
        every = L.tracked(top)
        self.assertGreater(sum(p.endswith(".py") for p in every), 1000)     # sanity probe: the lister saw the tree
        with contextlib.redirect_stdout(io.StringIO()) as o:
            rc = L.main(["--root", top])
        self.assertEqual(rc, 0, o.getvalue()[-2000:])


if __name__ == "__main__":
    unittest.main()
