#!/usr/bin/env python3
"""selftest_builder_stalled_steward_key.py: regression check for
RIMMANDRAKE_HUNT_TICK_KEPT_RENAME_STOP_AFTER_FIX_WRECKEDMACHINES.

Two faults joined on 2026-12-05 at 7:32:56 PM PST:
1. The dispatch runner clone's HEAD was 5124ce81c (which held b417b5ec3b), while its verified-pointer overlay ran
   c05f580323bb (pre-fix), so decide() kept WreckedMachines' rename stop on mod_built — and neither reading.json,
   ticks.jsonl, nor the tick's status/journal clone line printed running_code.
2. After the first builder_stalled steward ran and ended while the stop still stood, decide() set last_run to that
   steward. maturation_autonomy._route read unit from last_run instead of stop["why"], hashing a new steward key and
   launching a second Opus steward naming the first steward as the stalled builder.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))

import control as C                 # noqa: E402
import maturation_autonomy as AUT   # noqa: E402
import maturation_dispatch as MD    # noqa: E402
import verified_pointer as VP       # noqa: E402

NOW = 1796527976.0
CFG = {"enabled": True, "max_live": 2, "cap_tokens": 20_000_000, "stage_ceiling_tokens": 100_000_000,
       "advancing": ["WreckedMachines"], "steward_enabled": True, "steward_cap_tokens": 2_000_000}

FAILS = []


def ok(cond, msg, got=None):
    if cond:
        print("PASS ", msg)
    else:
        print("FAIL ", msg, "" if got is None else "(read %r)" % (got,))
        FAILS.append(msg)


def _facts(live=(), last_end=None):
    return {"WreckedMachines": {
        "mod": "WreckedMachines", "stage": "offline_build", "version": "0.1.0", "owed": "build",
        "refused_bars": [], "build_refusals": ["mod_built"], "hand_steps": [], "other_refusals": [],
        "bar_fp": {"b1": "fp1"}, "live_units": list(live), "last_end": last_end,
        "stage_runs": {}, "run_tokens": {}, "killed": {},
    }}


def _fx():
    return {"open_items": lambda ids: [], "designer_state": lambda m: {}, "version_locked": lambda m: True,
            "version_evidence": lambda m: None, "designer_unit": lambda m: None, "designer_chain": lambda m: None,
            "exam_gate": lambda m: None}


def test_builder_stalled_keeps_stopped_builder_key():
    """After steward 1 runs and ends on an unlifted stop, last_run is steward 1 yet no second steward launches;
    if a road back closes later, the follow-up steward still names the stopped builder and its item."""
    builder = "rm-detached-bench-rimmandrake-autobuild-wreckedmachines-se-1795802462"
    steward1 = "rm-detached-bench-rimmandrake-triage-wreckedmachines-build-1796525441"
    item = "RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_SEVEN_BARS_LEFT_RUN_TWO"
    st = {"mods": {"WreckedMachines": {
        "launches": [{"unit": builder, "item": item, "stage": "offline_build", "refused": 7}],
        "stopped": {"ids": ["mod_built"], "at": NOW - 3000,
                    "why": "run %s ended and the refused bars went 1 -> 1, none resolved" % builder},
        "last_run": {"unit": builder, "refused_before": 1, "refused_after": 1, "ended_seen": NOW - 3000},
    }}}
    # Tick 1: first steward is launched for the stalled builder
    f1 = _facts(last_end=NOW - 3000)
    rows, launches = MD.decide(CFG, st, f1, NOW - 2500)
    rows, launches = AUT.resolve(REPO, CFG, st, f1, rows, launches, NOW - 2500, _fx())
    r1 = rows[0]
    key1 = r1.get("steward_key")
    ok(r1.get("steward_kind") == "builder_stalled" and launches == ["WreckedMachines"]
       and builder in str(r1.get("steward_need")) and item in str(r1.get("steward_need")),
       "first steward launches naming the stopped builder and its item",
       (r1.get("decision"), r1.get("steward_kind"), key1))
    st["mods"]["WreckedMachines"].setdefault("steward", {})[key1] = {
        "item": "RIMMANDRAKE_TRIAGE_WRECKEDMACHINES_BUILDER_RESOLVED_NOTHING",
        "unit": steward1, "at": NOW - 2500, "failed": None, "tries": 1,
    }
    # Tick 2: steward 1 is seen live
    f_live = _facts(live=[steward1])
    MD.decide(CFG, st, f_live, NOW - 1500)
    # Tick 3: steward 1 ends and settles while the stop still stands (last_run becomes steward 1)
    f_end = _facts(last_end=NOW - 240)
    rows, launches = MD.decide(CFG, st, f_end, NOW)
    rows, launches = AUT.resolve(REPO, CFG, st, f_end, rows, launches, NOW, _fx())
    r3 = rows[0]
    ok(st["mods"]["WreckedMachines"]["last_run"]["unit"] == steward1
       and r3.get("decision") == "steward_spent" and not launches,
       "after steward 1 ends on an unlifted stop, no second builder_stalled steward launches",
       (st["mods"]["WreckedMachines"]["last_run"]["unit"], r3.get("decision"), launches))
    # Tick 4: if a road back closes and advances the key, the follow-up brief still names the builder (and pilot_launches)
    st["mods"]["WreckedMachines"]["steward"][key1]["road_back_closed"] = NOW + 10
    st["mods"]["WreckedMachines"]["pilot_launches"] = st["mods"]["WreckedMachines"].pop("launches")
    rows, launches = MD.decide(CFG, st, f_end, NOW + 60)
    rows, launches = AUT.resolve(REPO, CFG, st, f_end, rows, launches, NOW + 60, _fx())
    r4 = rows[0]
    need4 = str(r4.get("steward_need"))
    ok(r4.get("steward_kind") == "builder_stalled" and builder in need4 and item in need4 and steward1 not in need4,
       "follow-up steward after road back still names the stopped builder and its pilot_launches item, not steward 1",
       need4)


def _git(cwd, *args):
    who = {"GIT_AUTHOR_NAME": "selftest", "GIT_AUTHOR_EMAIL": "selftest@example.invalid",
           "GIT_COMMITTER_NAME": "selftest", "GIT_COMMITTER_EMAIL": "selftest@example.invalid"}
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, check=True,
                       env=dict(os.environ, **who))
    return r.stdout.strip()


def test_tick_records_running_code_under_overlay():
    """An applying tick under a verified-pointer overlay records running_code in reading.json, ticks.jsonl,
    and status/journal clone output so HEAD is never mistaken for the loaded code commit."""
    d = tempfile.mkdtemp(prefix="rm-selftest-running-code-log-")
    sd = tempfile.mkdtemp(prefix="rm-selftest-running-code-sd-")
    try:
        _git(d, "init", "-q")
        p = os.path.join(d, "src", "RimMandrake", "rimflow", "x.py")
        os.makedirs(os.path.dirname(p))
        with open(p, "w", encoding="utf-8") as f:
            f.write("old = 1\n")
        _git(d, "add", "-A")
        _git(d, "commit", "-q", "-m", "a")
        pointer = _git(d, "rev-parse", "HEAD")
        with open(p, "w", encoding="utf-8") as f:
            f.write("fixed = 2\n")
        _git(d, "commit", "-q", "-am", "b")
        head = _git(d, "rev-parse", "HEAD")
        _git(d, "config", VP.MARK_KEY, "true")
        with open(p, "w", encoding="utf-8") as f:
            f.write("old = 1\n")
        pblob = _git(d, "hash-object", p)
        hblob = _git(d, "rev-parse", "HEAD:src/RimMandrake/rimflow/x.py")
        with open(os.path.join(d, ".git", VP.OVERLAY_FILE), "w", encoding="utf-8") as f:
            json.dump({"pointer": pointer, "head": head, "paths": {"src/RimMandrake/rimflow/x.py": {
                "p": pblob, "h": hblob, "mode": "100644"}}}, f)
        fx = {"autonomy": False, "running_code": lambda: MD.running_code(d),
              "sync_clone": lambda: "sync: IN SYNC " + head[:9],
              "clone": lambda: (0, 0), "clone_head": lambda: head,
              "record": lambda unit: {"status": "finished"}, "facts": dict,
              "account": lambda: (True, "test"), "releases": lambda: ([], 0),
              "pause": lambda now: {}, "pins": dict, "known": set,
              "build_provider": "claude",
              "convergence": lambda root, rd: None}
        cfg = {"enabled": False, "advancing": []}
        with (patch.object(MD, "sdir", return_value=sd),
              patch.object(MD, "REPO", d),
              patch.object(MD.OH, "load", side_effect=dict),
              patch.object(C, "heartbeat", return_value=None),
              patch.object(C, "queue_apply", side_effect=list),
              patch.object(MD.PC, "state", return_value={}),
              patch.object(MD.PC, "off", return_value=None)):
            rd = MD.tick(d, cfg, True, fx=fx, now=NOW)
        ticks_path = os.path.join(sd, "ticks.jsonl")
        tline = json.loads(open(ticks_path, encoding="utf-8").read().strip().splitlines()[-1])
        sl = "\n".join(MD.status_lines(rd, NOW))
        ok(rd.get("running_code") == pointer,
           "reading records the overlaid running_code pointer, not HEAD", (rd.get("running_code"), pointer, head))
        ok(tline.get("running_code") == pointer[:10],
           "ticks.jsonl records the overlaid running_code short sha", (tline.get("running_code"), pointer[:10]))
        ok(("running code " + pointer[:10]) in sl,
           "status_lines shows running_code beside clone_line", sl)
    finally:
        shutil.rmtree(d, ignore_errors=True)
        shutil.rmtree(sd, ignore_errors=True)


def main():
    test_builder_stalled_keeps_stopped_builder_key()
    test_tick_records_running_code_under_overlay()
    if FAILS:
        print("%d FAIL" % len(FAILS))
        return 1
    print("all PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
