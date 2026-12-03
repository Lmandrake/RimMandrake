#!/usr/bin/env python3
"""Selftest: the Work Desktop Gemini worker reads the control store's copy in git (control_copy.py) and obeys what
binds it: owner holds, `./pipe off <Mod>` and a live `all` switch, from the door's copy and from git alike (item
RIMMANDRAKE_CARRY_CONTROL_COPY_BY_GIT_TO_WORK_DESKTOP; page design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md).
A local fake DOOR only; temp stores and temp repos; never the live store, never Archmagi."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="selftest-gw-control-copy-")
ENV = {"RM_CONTROL_DB": os.path.join(TMP, "unused.db"), "RM_CONTROL_MODS": "Graffiti,Cauldron,Pyrelands",
       "RM_CONTROL_TICK_UNIT": "", "RM_CONTROL_SNAPSHOT": None, "RM_DOOR_NO_LIVE_READS": "1"}

import control as C  # noqa: E402
import control_snapshot as SNAP  # noqa: E402
import control_copy as CC  # noqa: E402
import gemini_worker as GW  # noqa: E402
import selftest_gemini_worker_hold_read as HR  # noqa: E402
import selftest_gemini_worker_door as DR  # noqa: E402

FAILS = []
N = [0]


def check(ok, msg, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", msg, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(msg)


def store_world(stop_all=False):
    """-> (acts list, copy dict, last act ts): a seeded store with an owner hold (Graffiti), a `pipe off` (Cauldron)
    and, when asked, a live `all` switch; its acts and its whole copy at one revision."""
    N[0] += 1
    store = os.path.join(TMP, "s%d.db" % N[0])
    C.init(store, seed_settings=True)
    C.switch("mod:Graffiti", True, "the owner holds it", layer="owner", said="hold it", date="2026-12-03", p=store)
    C.switch("mod:Cauldron", True, "pipe off Cauldron", p=store)
    if stop_all:
        C.switch("all", True, "pipe off all", p=store)
    out = os.path.join(TMP, "a%d.jsonl" % N[0])
    C.export_acts(out, p=store)
    with open(out, encoding="utf-8") as f:
        acts = [json.loads(x) for x in f.read().splitlines()]
    copy = SNAP.build(p=store)
    return acts, copy, acts[-1]["ts"]


def repo_with(td, acts, copy=None, copy_text=None):
    repo = HR._make_repo(td, acts)
    if copy is not None or copy_text is not None:
        (repo / CC.SNAPSHOT_REL).write_text(copy_text if copy_text is not None
                                            else json.dumps(copy, sort_keys=True, indent=1) + "\n", encoding="utf-8")
        HR._git(repo, "add", CC.SNAPSHOT_REL)
        HR._git(repo, "commit", "-m", "the copy")
    return repo


def t_git_copy_is_read_and_binds():
    acts, copy, last = store_world()
    with tempfile.TemporaryDirectory(prefix="gw_cc_") as td:
        repo = repo_with(td, acts, copy)
        cs = GW.read_control_state(repo=str(repo), state_dir=str(Path(td) / "state"), use_door=False, now=last + 10)
    check(cs["source"] == "git" and cs["rev"] == acts[-1]["rev"],
          "a commit with the copy is read from the copy", (cs.get("source"), cs.get("rev")))
    check(cs["held_mods"] == ["Cauldron", "Graffiti"],
          "the owner hold and the `pipe off` mod are both held (the git replay saw the owner hold only)",
          cs.get("held_mods"))
    check(cs.get("stops") == [], "no all switch: no stop", cs.get("stops"))


def t_git_copy_all_switch_stops():
    acts, copy, last = store_world(stop_all=True)
    with tempfile.TemporaryDirectory(prefix="gw_cc_") as td:
        repo = repo_with(td, acts, copy)
        cs = GW.read_control_state(repo=str(repo), state_dir=str(Path(td) / "state"), use_door=False, now=last + 10)
    check([s["scope"] for s in cs.get("stops") or []] == ["all"], "a live all switch in the copy is a stop",
          cs.get("stops"))


def t_git_copy_refused_takes_nothing():
    acts, copy, last = store_world()
    bad = dict(copy, rev=copy["rev"] - 1)
    with tempfile.TemporaryDirectory(prefix="gw_cc_") as td:
        repo = repo_with(td, acts, bad)
        try:
            cs = GW.read_control_state(repo=str(repo), state_dir=str(Path(td) / "state"), use_door=False,
                                       now=last + 10)
            got = ("read", cs.get("source"), cs.get("held_mods"))
        except GW.ControlReplicaError as e:
            got = str(e)
    check(isinstance(got, str) and "revision" in got,
          "a copy off the acts revision is refused; no replay stands in for it", got)


def t_door_copy_switches_bind():
    acts, copy, last = store_world(stop_all=True)
    now = time.time()
    v = GW._decode_door_snapshot(json.dumps(dict(copy, sent_at=now - 5)), "door.json", now=now)
    check(v["held_mods"] == ["Cauldron", "Graffiti"] and [s["scope"] for s in v.get("stops") or []] == ["all"],
          "the door's copy: the `pipe off` mod is held and the all switch is a stop", (v["held_mods"], v.get("stops")))
    old = {k: val for k, val in copy.items() if k not in ("switches", "last_act_at")}
    v = GW._decode_door_snapshot(json.dumps(dict(old, sent_at=now - 5)), "door.json", now=now)
    check(v["held_mods"] == ["Cauldron", "Graffiti"] and [s["scope"] for s in v.get("stops") or []] == ["all"],
          "a door copy from an older Archmagi build (no switch list) still reads mod_switches and all_switches",
          (v["held_mods"], v.get("stops")))


def t_pass_takes_nothing_on_a_store_stop():
    acts, copy, last = store_world(stop_all=True)
    for runner in ("run_one_pass", "run_slots_pass"):
        with tempfile.TemporaryDirectory(prefix="gw_cc_pass_") as td:
            state = Path(td) / "state"
            state.mkdir()
            cfg = Path(td) / "door_cfg.json"
            cfg.write_text(json.dumps({"snapshot": dict(copy, sent_at=HR.NOW - 5, rev=10 ** 6),
                                       "messages": []}), encoding="utf-8")
            door = DR._write_fake_door(Path(td) / "fake_door.py", cfg)
            repo = repo_with(td, acts)
            sessions = []
            kw = dict(repo=str(repo), state_dir=str(state), now_fn=lambda: HR.NOW, door_cmd=door, machine="Fixture",
                      signin_check=lambda: (True, "ok"), syncer=lambda: (True, "ok"),
                      events_reader=lambda: [HR._file_ev("RM_STOPPED_ONE", "Review offline notes")],
                      publisher=lambda *a: (True, "ok", None),
                      session_runner=lambda *a, **k: sessions.append(1) or {"rc": 0},
                      effect_runner=lambda *a: ("fails", ""), changed_files_reader=lambda: [],
                      preland_hands_off_reader=lambda: [], printer=lambda *a, **k: None)
            if runner == "run_slots_pass":
                kw["slots"] = 2
            out = getattr(GW, runner)(**kw)
            status = (repo / GW.STATUS_REL).read_text(encoding="utf-8") if (repo / GW.STATUS_REL).exists() else ""
        check(out.get("action") == "store_stopped" and not sessions and "control store stop" in status,
              "%s takes nothing while an all switch is live, and says so in STATUS.md" % runner,
              (out.get("action"), len(sessions), status[-300:]))


def _run(tests):
    """Run `tests` under this file's environment (restored after, so a caller's later tests see their own), and
    raise AssertionError naming each failure: the form selftest_gemini_worker.py's main() reads."""
    saved = {k: os.environ.get(k) for k in ENV}
    for k, v in ENV.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    before = len(FAILS)
    try:
        for t in tests:
            print("== %s" % t.__name__)
            try:
                t()
            except Exception as e:      # noqa: BLE001
                import traceback
                traceback.print_exc()
                check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    if len(FAILS) > before:
        raise AssertionError("; ".join(FAILS[before:]))


def t_git_copy_reads_holds_switches_and_advancing_and_fails_closed():
    _run((t_git_copy_is_read_and_binds, t_git_copy_all_switch_stops, t_git_copy_refused_takes_nothing,
          t_door_copy_switches_bind))


def t_store_stop_takes_nothing():
    _run((t_pass_takes_nothing_on_a_store_stop,))


def main():
    for t in (t_git_copy_reads_holds_switches_and_advancing_and_fails_closed, t_store_stop_takes_nothing):
        try:
            t()
        except AssertionError:
            pass
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    print("PASS selftest_gemini_worker_control_copy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
