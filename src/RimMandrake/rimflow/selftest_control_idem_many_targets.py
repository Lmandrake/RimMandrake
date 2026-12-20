#!/usr/bin/env python3
"""selftest_control_idem_many_targets.py -- `pipe off A B C --idem K` switches every target, and a replay none.

    python3 src/RimMandrake/rimflow/selftest_control_idem_many_targets.py

Danger guarded: one --idem key was used for each target's act, so the second and later targets read as replays of the
first: on 2026-12-19 a `pipe off` of 14 targets stopped only family:cert_rerun while its WHAT line listed all 14 (lesson
pipe-off-with-idem-several-targets). Offline: a temp control store.
"""
import contextlib
import io
import os
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="selftest-control-idem-")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "c.db")
os.environ["RM_CONTROL_UNSEEDED"] = "1"
os.environ["RM_CONTROL_MODS"] = "Graffiti,Cauldron,Pyrelands"
os.environ["RM_CONTROL_TICK_UNIT"] = ""
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "md")
os.environ["RM_CONTROL_CONCEPTS"] = os.path.join(TMP, "concepts")
os.environ["RM_PIPE_ROOT"] = TMP
os.makedirs(os.environ["RM_MATURATION_DISPATCH_DIR"])
os.makedirs(os.environ["RM_CONTROL_CONCEPTS"])
import control as C  # noqa: E402

C.init(os.environ["RM_CONTROL_DB"])

FAILS = []


def ok(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


def off_scopes():
    with sqlite3.connect(os.environ["RM_CONTROL_DB"]) as c:
        return sorted(r[0] for r in c.execute("SELECT scope FROM acts WHERE kind='off'"))


def pipe(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = C.main(list(argv))
    return rc, out.getvalue()


rc, out = pipe("off", "Graffiti", "Cauldron", "Pyrelands", "--why", "selftest", "--idem", "k-many")
got = off_scopes()
ok(got == ["mod:Cauldron", "mod:Graffiti", "mod:Pyrelands"], "every target of one --idem call is switched off (%s; %s)"
   % (got, out.strip()))
rc, out = pipe("off", "Graffiti", "Cauldron", "Pyrelands", "--why", "selftest", "--idem", "k-many")
ok(off_scopes() == got and out.count("already applied") == 3, "a replay of the same call writes nothing for any target "
   "and says so for each (%s)" % out.strip())
rc, out = pipe("off", "Graffiti", "--why", "selftest", "--idem", "k-one")
expected = sorted(got + ["mod:Graffiti"])
ok(rc == 0 and off_scopes() == expected, "a fresh key records one more Graffiti act (%s)" % out.strip())
rc, out = pipe("off", "Graffiti", "--why", "selftest", "--idem", "k-one")
ok(rc == 0 and off_scopes() == expected and "already applied" in out, "a one-target --idem replay still reads as a replay (%s)" % out.strip())
print("\n%s" % ("ALL PASS" if not FAILS else "%d failed" % len(FAILS)))
sys.exit(1 if FAILS else 0)
