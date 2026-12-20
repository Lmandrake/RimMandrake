#!/usr/bin/env python3
"""Selftest: a `pipe` write on a machine that reads only Archmagi's copy of the control store refuses loudly.

Danger guarded: on SteveDesktop `./pipe on <Mod>` wrote the local store, no reader there reads it (they read Archmagi's
copy), and the act printed a calm line: the stop stayed in force and two runs believed it lifted (seen
RIMMANDRAKE_LIFT_THE_NO_FACTION_WORK_RULE_AND_THE_HELD, 2026-12-20). Temp store only; never the live one."""
import contextlib
import io
import os
import sqlite3
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS = []
TMP = tempfile.mkdtemp(prefix="selftest-control-copy-write-")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "control.db")
os.environ["RM_CONTROL_MODS"] = "Graffiti,Cauldron,Pyrelands"
os.environ["RM_CONTROL_TICK_UNIT"] = ""
os.environ.pop("RM_CONTROL_SNAPSHOT", None)
import control as C  # noqa: E402


def check(ok, msg, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", msg, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(msg)


def pipe(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = C.main(list(args))
    return code, out.getvalue()


def acts():
    c = sqlite3.connect(os.environ["RM_CONTROL_DB"])
    try:
        return c.execute("SELECT COUNT(*) FROM acts").fetchone()[0]
    finally:
        c.close()


def t_a_copy_machine_refuses_a_shared_scope_write():
    pipe("init")
    os.environ["RM_CONTROL_SNAPSHOT"] = os.path.join(TMP, "copy.json")      # this process now reads a copy, as SteveDesktop does
    try:
        before = acts()
        for argv in (("on", "Graffiti", "--why", "lift it"), ("off", "Graffiti", "--why", "x"),
                     ("grant", "Graffiti", "look", "1", "--why", "x"), ("void", "run1", "--why", "x"),
                     ("queue", "top", "Graffiti", "--why", "x"), ("model", "Graffiti", "opus", "--why", "x")):
            code, out = pipe(*argv)
            check(code == C.REFUSED and "archmagi-wsl" in out and "./pipe " + argv[0] in out and "REFUSED" in out,
                  "pipe %s on a copy machine refuses and names the ssh command" % argv[0], (code, out))
        check(acts() == before, "no refused write reached the local store", (before, acts()))
        code, out = pipe("on", "Graffiti", "--why", "it's \"quoted\"")
        import shlex
        cmd = shlex.split(out.split("ssh mandrake@archmagi-wsl ", 1)[1].strip())[0]
        check(shlex.split(cmd) == ["cd", "~/rm/bench", "&&", "./pipe", "on", "Graffiti", "--why", "it's \"quoted\""],
              "the command to run on Archmagi carries the why intact", cmd)
    finally:
        os.environ.pop("RM_CONTROL_SNAPSHOT", None)


def t_a_copy_machine_keeps_its_own_scopes_and_reads():
    import control_snapshot
    snapshot = os.path.join(TMP, "copy.json")
    control_snapshot.write_local(control_snapshot.build(), snapshot)
    os.environ["RM_CONTROL_SNAPSHOT"] = snapshot
    try:
        scope = "unit:rm-nothing"
        count = "SELECT COUNT(*) FROM acts WHERE kind='off' AND scope=?"
        with contextlib.closing(sqlite3.connect(os.environ["RM_CONTROL_DB"])) as c:
            before = c.execute(count, (scope,)).fetchone()[0]
            code, out = pipe("off", scope, "--why", "local scope binds here")
            after = c.execute(count, (scope,)).fetchone()[0]
        check(code == C.OK and after == before + 1 and "archmagi-wsl" not in out,
              "a unit: stop succeeds and records one local off act for that unit", (code, out, before, after))
        code, out = pipe("model")
        check("archmagi-wsl" not in out, "a read (pipe model listing) is not refused", out)
        code, out = pipe("queue", "list")
        check("archmagi-wsl" not in out, "pipe queue list is not refused", out)
    finally:
        os.environ.pop("RM_CONTROL_SNAPSHOT", None)


def t_the_home_machine_still_writes():
    before = acts()
    code, out = pipe("off", "Graffiti", "--why", "home machine writes")
    check(code == C.OK and acts() > before and "archmagi-wsl" not in out, "no copy: the write lands as before", (code, out))


def main():
    for t in (t_a_copy_machine_refuses_a_shared_scope_write, t_a_copy_machine_keeps_its_own_scopes_and_reads,
              t_the_home_machine_still_writes):
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:      # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    print("PASS selftest_control_copy_write")
    return 0


if __name__ == "__main__":
    sys.exit(main())
