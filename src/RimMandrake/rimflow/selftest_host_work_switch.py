#!/usr/bin/env python3
"""selftest_host_work_switch.py - the host work switch, and the owner's age filter on every bundle.

Item RIMMANDRAKE_VET_WORK_BOUND_FOR_STEVEDESKTOP_HE_SAW_FIREHAWK_AGAIN. Failures that happened on 2026-11-25:
- the owner's order (SteveDesktop works pipeline improvements only) had no switch that a program reads; the filler,
  the list launcher and the bundles could each put mod work on SteveDesktop;
- four bundles took 60 tickets, many filed before the Maturation Pipeline, with no test that was red that day; the
  reality sort closed only the green ones and admitted the rest. The owner, 2026-11-25: "We must ALWAYS Filter old
  tickets into any process, yes. The older, the more grinding required to prove they're not harmful."

  python3 selftest_host_work_switch.py      every check; exit 1 on any failure

A temp switch file stands in for the real one; no ledger, ssh, git or game is touched.
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_SAVED_ENV = {k: os.environ.get(k) for k in ("RM_HOST_SWITCH_FILE", "RM_DISPATCHER_STATE")}
TMP = tempfile.mkdtemp(prefix="hws_")
SW = os.path.join(TMP, "host_work_switch.json")
os.environ["RM_HOST_SWITCH_FILE"] = SW
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")

import host_work_switch as H  # noqa: E402

FAILS = []
SAID = "I'd like to have SteveDesktop working 100% on closing out non-mod work today please."
NOT_CONDUCTOR = {"RM_ROLE_UNIT": "rm-detached-bench-x", "AGENT_SEAT": "BENCH"}


def check(ok, what):
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def raises(fn, kind):
    try:
        fn()
    except kind:
        return True
    except Exception:  # noqa: BLE001 - the wrong kind is a failure of the check
        return False
    return False


def t_switch():
    with open(SW, "w") as f:
        json.dump({"switches": []}, f)
    check(H.switched("SteveDesktop") is None, "no row: SteveDesktop is not switched")
    check(raises(lambda: H.set_switch("SteveDesktop"), ValueError), "set without authority is refused")
    H.set_switch("SteveDesktop", said=SAID, today="2026-11-24")
    sw = H.switched("Steve2")
    check(bool(sw) and SAID in sw and "lift Guardian" in sw,
          "set with his words: Steve1/Steve2 read it, with his words and the lift command (%s)" % sw)
    check(H.switched("ArchBig") is None, "the other machine is not switched")
    check(raises(lambda: H.lift("SteveDesktop", per_ruling=H.CONDUCTOR_ACT, why="x", env=NOT_CONDUCTOR), ValueError),
          "a helper (RM_ROLE_UNIT set) cannot lift it by the Conductor's ruling")
    check(raises(lambda: H.lift("SteveDesktop"), ValueError), "a lift without authority is refused")
    gone = H.lift("SteveDesktop", said="Lift it.", today="2026-11-26")
    check(H.switched("SteveDesktop") is None and gone.get("lifted_said") == "Lift it.",
          "his lift removes it and keeps the lifted row with his words")
    cond_env = {"AGENT_SEAT": "BENCH"}
    H.set_switch("SteveDesktop", per_ruling=H.CONDUCTOR_ACT, why="pipeline focus", env=cond_env, today="2026-11-27")
    sw_cond = H.switched("SteveDesktop")
    check(bool(sw_cond) and "the Conductor's act, 2026-11-27: pipeline focus" in sw_cond,
          "the Conductor window can set the switch by ruling (%s)" % sw_cond)
    gone_cond = H.lift("SteveDesktop", per_ruling=H.CONDUCTOR_ACT, why="done", env=cond_env, today="2026-11-28")
    check(H.switched("SteveDesktop") is None and gone_cond.get("lifted_by") == "CONDUCTOR"
          and gone_cond.get("lifted_why") == "done",
          "the Conductor window can lift the switch by ruling and keeps the lifted row")
    check(raises(lambda: H.lift("SteveDesktop", said="again"), KeyError), "lifting an unswitched host says so")
    with open(SW, "w") as f:
        f.write("{not json")
    check(bool(H.switched("SteveDesktop")), "an unreadable file reads as switched (could not look)")
    with open(SW, "w") as f:
        json.dump({"switches": ""}, f)
    sw_str = H.switched("SteveDesktop")
    check(bool(sw_str) and H.UNREADABLE in sw_str,
          "a non-list switches value reads as switched (could not look), never unswitched")
    with open(SW, "w") as f:
        json.dump({"switches": [{"host": "UnknownBox"}]}, f)
    sw_bad = H.switched("SteveDesktop")
    check(bool(sw_bad) and H.UNREADABLE in sw_bad,
          "a malformed row (unknown host or missing key) reads as switched (could not look), never crashes")


def t_loads_by_path_from_a_clean_interpreter():
    """STEVE_LANE_UNSTICK_IDLE_UNOWNED_IDLEEMPTY_JZIADU: a program with rimflow off sys.path loads these modules by file
    path. A bare `from settings_source import` before the module put its own folder on sys.path
    killed every fill from 2026-11-30 ~12:00Z,."""
    import subprocess
    code = ("import importlib.util, os\n"
            "for n in ('host_work_switch', 'mod_owner_hold', 'incident'):\n"
            "    s = importlib.util.spec_from_file_location('by_path_' + n, os.path.join(%r, n + '.py'))\n"
            "    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)\n"
            "print('LOADED')\n" % HERE)
    with open(SW, "w") as f:
        json.dump({"switches": []}, f)
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import time_budget  # noqa: E402
    r = subprocess.run([sys.executable, "-I", "-c", code], cwd="/", capture_output=True, text=True,
                       timeout=time_budget.CALL_S, env=dict(os.environ))
    check(r.returncode == 0 and "LOADED" in r.stdout,
          "host_work_switch, mod_owner_hold and incident load by path with rimflow off sys.path (rc=%s %s)"
          % (r.returncode, (r.stderr.strip().splitlines() or [""])[-1]))


def main():
    try:
        t_loads_by_path_from_a_clean_interpreter()
        t_switch()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
        for k, v in _SAVED_ENV.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("FAILED %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
