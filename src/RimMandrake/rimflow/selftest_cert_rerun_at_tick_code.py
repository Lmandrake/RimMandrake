#!/usr/bin/env python3
"""The zero-token certificate rerun stamps at the code the tick runs (maturation_dispatch.cert_rerun_worker).

RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_THREE (2026-12-10, measured): ~/rm/dispatch on Archmagi runs
the verified pointer's code (b8c434fe05) under a newer HEAD. The rerun unit ran `certificate --run` in a pool clone at
origin/main's code (2d4624eca8 and later: a test's build skips version/evidence/red_seen.json), and stamped
WreckedMachines' T_ONBOARDING_COMPLETE with build 00947d43aa11517a7049. The tick, at the pointer's judge_certificate.py
(the build still hashes red_seen.json), read that test's build as ed6d94235542d1b3481e, so seven bars read "ran on an
older build" after every rerun, and the tick owed a form repair ("left its own build stale"). The danger: a stamp and
its reader that hash with two different build functions never agree, and the mod waits for a hand.
The look calibration unit already lays the tick's code over its pool clone (_look_cal_lay); the rerun unit does the same.

Checks: the unit's argv carries --code; the worker lays that code before `certificate --run` and puts the clone's own
code back before its publish (only the table is published); the launch hands the tick's running code to the unit and
books it. Written before the fix and watched failing on the base.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))

import maturation_dispatch as MD  # noqa: E402

FAILS = []
MOD = "WreckedMachines"
CODE = "b8c434fe053d9753c5f2cac3c279c71e1a297913"
LAID = ["src/RimMandrake/rimflow/judge_certificate.py", "src/RimMandrake/rimflow/maturation.py"]


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def t_the_unit_argv_carries_the_code():
    seen = []     # a mod on the advancing list: control admits its unit (the fake runner starts nothing)
    try:
        rc, text, unit = MD.cert_rerun_unit("ExplosiveKnockback", "k1", runner=lambda argv, **k: seen.append(argv) or
                                             subprocess.CompletedProcess(argv, 0, "", ""), now=1796929755, code=CODE)
    except TypeError as e:
        ok(False, "the unit takes the tick's code (%s)" % e)
        return
    a = seen[0] if seen else []
    ok(rc == 0 and unit and "--code" in a and a[a.index("--code") + 1] == CODE,
       "the unit's argv names the code the tick runs (--code %s): %s %s" % (CODE[:10], a[-8:], text))
    seen.clear()
    MD.cert_rerun_unit("ExplosiveKnockback", "k1", runner=lambda argv, **k: seen.append(argv) or
                       subprocess.CompletedProcess(argv, 0, "", ""), now=1796929755)
    ok(seen and "--code" not in seen[0], "no code read: the unit runs at its clone's HEAD, as before")


def t_the_worker_stamps_at_the_tick_code_and_publishes_only_records(*, replay=False, failure=False):
    d = tempfile.mkdtemp(prefix="cert_rerun_code_")
    was = os.environ.get("RM_MATURATION_DISPATCH_DIR")
    os.environ["RM_MATURATION_DISPATCH_DIR"] = d
    clone = os.path.join(d, "clone")
    os.makedirs(os.path.join(clone, "design", "concepts", MOD, "version"))
    open(os.path.join(clone, "design", "concepts", MOD, "version", "test_table.json"), "w").write("{}")
    table = "design/concepts/%s/version/test_table.json" % MOD
    red_seen = "design/concepts/%s/version/evidence/red_seen.json" % MOD
    ran = []
    dirty = []

    def runner(argv, **k):
        ran.append(list(argv))
        if argv[:2] == ["git", "diff"]:
            return subprocess.CompletedProcess(argv, 0, "\0".join(LAID + ["src/RimMandrake/WreckedMachines/x.py"]) +
                                               "\0", "")
        if argv[:2] == ["git", "ls-tree"]:
            return subprocess.CompletedProcess(argv, 0, "\0".join(LAID) + "\0", "")
        if "certificate" in argv:
            if failure:
                return subprocess.CompletedProcess(argv, 1, "", "certificate failed")
            rows = [{"status": "REFUSED", "clause": "red_seen"}] if replay else []
            verdict = {"ok": not replay, "rows": rows}
            if "--run" in argv:
                verdict["run"] = {"ran": 1}
                dirty.append(table)
            return subprocess.CompletedProcess(argv, 0, json.dumps(verdict), "")
        if "red-seen" in argv and "--replay" in argv:
            dirty.append(red_seen)
            verdict = {"replayed": 1, "certificate": {"ok": True, "rows": []}}
            return subprocess.CompletedProcess(argv, 0, json.dumps(verdict), "")
        if argv[:2] == ["git", "status"]:
            return subprocess.CompletedProcess(argv, 0, "".join(" M %s\n" % path for path in dirty), "")
        if argv and argv[0] == "./publish":
            return subprocess.CompletedProcess(argv, 0, "PUBLISHED 0123abcd\n", "")
        return subprocess.CompletedProcess(argv, 0, "", "")
    try:
        try:
            res = MD.cert_rerun_worker(MOD, "k1", "rm-cert-rerun-1", runner=runner, take=lambda name: (clone, "made"),
                                       now=lambda: 1796929755.0, code=CODE)
        except TypeError as e:
            ok(False, "the worker takes the tick's code (%s)" % e)
            return
    finally:
        if was is None:
            os.environ.pop("RM_MATURATION_DISPATCH_DIR", None)
        else:
            os.environ["RM_MATURATION_DISPATCH_DIR"] = was
        shutil.rmtree(d, ignore_errors=True)

    def at(pred):
        return next((i for i, a in enumerate(ran) if pred(a)), None)
    lay = at(lambda a: a[:3] == ["git", "checkout", CODE])
    cert = at(lambda a: "certificate" in a)
    back = at(lambda a: a[:3] == ["git", "checkout", "HEAD"])
    pub = at(lambda a: a and a[0] == "./publish")
    ok(cert is not None and "--run" in ran[cert], "the certificate command actually runs the tests (--run)")
    ok(lay is not None and cert is not None and lay < cert and set(LAID) <= set(ran[lay]),
       "the tick's code is laid over the pool clone before `certificate --run` (%s)" % (ran[lay] if lay is not None
                                                                                       else ran))
    ok(lay is not None and "src/RimMandrake/WreckedMachines/x.py" not in ran[lay],
       "a mod's own file is never laid: the tick reads the mod at HEAD")
    if failure:
        ok(cert is not None and back is not None and cert < back and set(LAID) <= set(ran[back]),
           "a certificate failure restores the laid code")
        ok("certificate failed" in (res.get("error") or "") and pub is None,
           "a certificate failure reports its error without publishing")
        return
    if replay:
        replay_at = at(lambda a: "red-seen" in a and "--replay" in a)
        ok(cert is not None and replay_at is not None and back is not None and cert < replay_at < back,
           "the red-seen replay runs while the tick's code is laid")
    ok(cert is not None and back is not None and pub is not None and cert < back < pub
       and set(LAID) <= set(ran[back]),
       "the clone's own code goes back before the publish (%s)" % (ran[back] if back is not None else "no checkout HEAD"))
    expected_paths = [table, red_seen] if replay else [table]
    ok(pub is not None and ran[pub][3:] == expected_paths,
       "the publish names only the changed records (%s)" % expected_paths)
    ok(res.get("code") == CODE and res.get("laid") == len(LAID) and not res.get("error"),
       "the result names the code it stamped at and how many files it laid (%s)" % {k: res.get(k) for k in
                                                                                     ("code", "laid", "error")})


def command_hands_the_code_to_worker():
    with patch.object(MD, "cert_rerun_worker", return_value={"error": None}) as worker:
        try:
            rc = MD.main(["cert-rerun", MOD, "--key", "k1", "--unit", "u", "--code", CODE])
        except SystemExit as exc:
            ok(False, "the cert-rerun command accepts --code (%s)" % exc)
            return
    ok(rc == 0 and worker.call_args_list == [((MOD, "k1", "u"), {"code": CODE})],
       "the cert-rerun command passes --code to the worker (%s)" % worker.call_args_list)


def t_the_launch_hands_the_unit_the_tick_code():
    got = []

    def starter(mod, key, code=None):
        got.append((mod, key, code))
        return 0, "STARTED rm-cert-rerun-x", "rm-cert-rerun-x"
    st = {"mods": {MOD: {}}}
    row = {"mod": MOD, "cert_rerun_key": "k1"}
    fx = {"cert_rerun": starter, "running_code": lambda: CODE}
    MD.cert_rerun_launch({}, st, row, 1796929755.0, fx)
    ok(got and got[0][2] == CODE, "the launch hands the unit the code the tick runs (%s)" % got)
    ok((st["mods"][MOD].get("cert_rerun") or {}).get("run_code") == CODE,
       "the book names the code the rerun stamps at (%s)" % st["mods"][MOD].get("cert_rerun"))
    old = []
    st2 = {"mods": {MOD: {}}}
    MD.cert_rerun_launch({}, st2, {"mod": MOD, "cert_rerun_key": "k1"}, 1796929755.0,
                         {"cert_rerun": lambda mod, key: old.append((mod, key)) or (0, "STARTED u", "u")})
    ok(old == [(MOD, "k1")], "a starter that takes no code is still called as before (%s)" % old)


def main():
    t_the_unit_argv_carries_the_code()
    t_the_worker_stamps_at_the_tick_code_and_publishes_only_records()
    t_the_worker_stamps_at_the_tick_code_and_publishes_only_records(replay=True)
    t_the_worker_stamps_at_the_tick_code_and_publishes_only_records(failure=True)
    command_hands_the_code_to_worker()
    t_the_launch_hands_the_unit_the_tick_code()
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
