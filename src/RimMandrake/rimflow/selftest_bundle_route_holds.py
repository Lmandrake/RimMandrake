#!/usr/bin/env python3
"""selftest_bundle_route_holds.py - a work bundle never takes a ticket that a routed whole job holds on Archmagi
(RIMMANDRAKE_GATE_BUNDLE_LAUNCH_ON_UNPUBLISHED_GEMINI_CLAIM; page design/specs/2026-12-10-bundle-route-holds/boundary.md,
each t_ function one promise by name).

The case: the Conductor's direct Gemini whole job took HARNESS_REPAIR_CAUSE_DE655A6A at 22:23Z on Archmagi. Its routing
claim lived only in Archmagi's Workshop lane state, and its ledger claim reached origin at 22:36Z inside its code commit.
SteveDesktop's tick read 0 routed claims and launched a work bundle on the same ticket at 22:27Z: two runs built two
fixes. Offline: lane records are handed in, the Archmagi request is replaced, and the bundle store is a throwaway.
"""
import atexit
import io
import json
import os
import shutil
import sys
import tempfile
import types
from contextlib import redirect_stderr, redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
TMP = tempfile.mkdtemp(prefix="selftest_bundle_route_holds_")
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(TMP, "store")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "dispatcher")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.log")
os.makedirs(os.path.join(TMP, "dispatcher", "detached"), exist_ok=True)
FAILS = []
NOW = 1796941626.0


def chk(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def item(iid):
    return types.SimpleNamespace(id=iid, state="proposed", effect="cmd:true", title=iid.lower(), home=None,
                                 blocked=False, blocked_reason=None, blocked_on=None, blocked_also=(), blocked_kind=None,
                                 blocked_until=None, blocked_lift_at=None, wait_until=None, wait_reason=None, lease=None,
                                 owner=None, history=[], caused_by=None, created_at="2026-12-10T00:00:00Z", kind="bug",
                                 raised=False, spawned_by=None, runs=[], findings=[], live_broken=None)


# the lane records of the incident and its neighbours, in the shape of Archmagi's codex_lane state
LANE = {
    "HARNESS_REPAIR_CAUSE_DE655A6A": {"state": "sent", "kind": "gemini", "whole": True, "direct": True,
                                      "unit": "rm-gemini-job-89ab8e4369914f25841c72bf58ae476d",
                                      "request": {"provider": "gemini", "model": "gemini-4-neon-high"}},
    "LEAD_X": {"state": "queued", "kind": "codex", "request": {"provider": "codex", "bundle_members": ["LEAD_X", "MEM_Y"]}},
    "BUILT_Z": {"state": "built", "kind": "codex"},
    "LANDING_Z": {"state": "landing", "kind": "codex"},
    "UNKNOWN_Z": {"state": "unknown", "kind": "codex"},
    "BARE_LANE": {"state": "landing", "unit": "rm-codex-lane-bare-1795812694"},   # an old lane record: no kind, no request
    "DONE_Z": {"state": "whole_returned", "kind": "gemini", "request": {"provider": "gemini"}},
}


def t_a_routed_whole_job_holds_its_ticket():
    import whole_jobs as WJ
    held = WJ.route_holds([*LANE, "MEM_Y", "FREE"], state=LANE)
    chk(sorted(held) == ["BARE_LANE", "BUILT_Z", "HARNESS_REPAIR_CAUSE_DE655A6A", "LANDING_Z", "LEAD_X", "MEM_Y",
                            "UNKNOWN_Z"],
        "all five holding states hold their tickets and bundle members; returned and free tickets are absent: %s"
        % sorted(held))
    why = held.get("HARNESS_REPAIR_CAUSE_DE655A6A", "")
    chk("rm-gemini-job-89ab8e4369914f25841c72bf58ae476d" in why and "gemini" in why and "sent" in why,
        "the reason names the unit, the provider and the state: %r" % why)
    chk("LEAD_X" in held.get("MEM_Y", ""), "a bundle member's reason names its lead: %r" % held.get("MEM_Y"))
    bare = held.get("BARE_LANE", "")
    chk("routed codex whole job rm-codex-lane-bare-1795812694" in bare and "whole whole" not in bare,
        "a record with no provider or kind reads codex, the lane's own rule (live: 'routed whole whole job'): %r" % bare)
    ld_dir = os.path.join(os.environ["RM_DISPATCHER_STATE"], "list_dispatch")
    os.makedirs(ld_dir, exist_ok=True)
    state_file = os.path.join(ld_dir, "state.json")
    with open(state_file, "w", encoding="utf-8") as fh:
        json.dump({"codex_lane": {"items": LANE}}, fh)
    old_host, old_argv, old_stdin = WJ.local_host, sys.argv, sys.stdin
    try:
        WJ.local_host = lambda: WJ.ARCH
        live_held = WJ.route_holds(["HARNESS_REPAIR_CAUSE_DE655A6A", "MEM_Y", "DONE_Z", "FREE"])
        chk(sorted(live_held) == ["HARNESS_REPAIR_CAUSE_DE655A6A", "MEM_Y"]
            and "rm-gemini-job-89ab8e4369914f25841c72bf58ae476d" in live_held["HARNESS_REPAIR_CAUSE_DE655A6A"],
            "on Archmagi with state=None, route_holds reads saved dispatcher state: %s" % live_held)
        buf = io.StringIO()
        sys.argv = ["whole_jobs.py", "held"]
        sys.stdin = io.StringIO(json.dumps({"items": ["HARNESS_REPAIR_CAUSE_DE655A6A", "MEM_Y", "FREE"]}))
        with redirect_stdout(buf):
            WJ.main()
        cli_held = json.loads(buf.getvalue()).get("held")
        chk(isinstance(cli_held, dict) and sorted(cli_held) == ["HARNESS_REPAIR_CAUSE_DE655A6A", "MEM_Y"],
            "Archmagi whole_jobs.py held CLI returns the held map for requested items: %s" % cli_held)
        WJ.local_host = lambda: WJ.STEVE
        sys.argv = ["whole_jobs.py", "held"]
        sys.stdin = io.StringIO(json.dumps({"items": ["HARNESS_REPAIR_CAUSE_DE655A6A"]}))
        err_buf = io.StringIO()
        try:
            with redirect_stderr(err_buf):
                WJ.main()
            chk(False, "whole_jobs.py held off Archmagi refuses")
        except SystemExit as exc:
            chk(exc.code == 2 and "Archmagi" in err_buf.getvalue(),
                "whole_jobs.py held off Archmagi refuses (rc=%s): %r" % (exc.code, err_buf.getvalue().strip()))
    finally:
        WJ.local_host, sys.argv, sys.stdin = old_host, old_argv, old_stdin


def t_off_archmagi_the_read_asks_archmagi():
    import whole_jobs as WJ
    asked = []
    old_host, old_req = WJ.local_host, WJ.request
    try:
        WJ.local_host = lambda: WJ.STEVE
        WJ.request = lambda host, cmd, packet=None: (asked.append((host, cmd, packet)) or
                                                     {"held": {"A": "the routed x", "NOT_ASKED": "y"}})
        held = WJ.route_holds(["A", "B"])
        chk(asked == [(WJ.ARCH, "held", {"items": ["A", "B"]})] and held == {"A": "the routed x"},
            "SteveDesktop asks Archmagi's `held` once and keeps only its own members: %s %s" % (asked, held))
        WJ.request = lambda host, cmd, packet=None: {"nothing": 1}
        try:
            WJ.route_holds(["A"])
            chk(False, "an answer without a held map raises")
        except ValueError:
            chk(True, "an answer without a held map raises (could not look, never an empty set)")
    finally:
        WJ.local_host, WJ.request = old_host, old_req


def t_the_bundle_leaves_out_a_routed_ticket():
    import work_bundle as W
    items = {i: item(i) for i in ("HARNESS_REPAIR_CAUSE_DE655A6A", "FREE_1")}
    route_reason = "the routed gemini whole job holds it"
    launched = []
    rc, rec = W.launch_bundle("pipeline:test-lane", list(items), items, "a test", "workshop", now=NOW,
                              launcher=lambda r, b: (launched.append(r["members"]) or (0, "ok", "rm-unit-1")),
                              route_holds=lambda ms: {m: route_reason for m in ms
                                                      if m == "HARNESS_REPAIR_CAUSE_DE655A6A"})
    chk(rc == 0 and launched == [["FREE_1"]]
        and (rec.get("left_out") or {}).get("HARNESS_REPAIR_CAUSE_DE655A6A") == route_reason,
        "the routed ticket is left out with its reason, the free one launches: rc=%s launched=%s left_out=%s"
        % (rc, launched, rec.get("left_out")))
    W.store_write(dict(rec, state="done"))
    launched.clear()
    rc, why = W.launch_bundle("pipeline:test-lane", ["HARNESS_REPAIR_CAUSE_DE655A6A"], items, "again", "workshop",
                              now=NOW + 60, launcher=lambda r, b: (launched.append(r) or (0, "ok", "rm-unit-2")),
                              route_holds=lambda ms: {m: route_reason for m in ms})
    chk(rc == 2 and not launched and "routed gemini" in str(why), "every member routed: nothing launches (2, why): %s %s" % (rc, why))
    old_reader = W.route_reader
    try:
        W.route_reader = lambda: (lambda ms: {m: route_reason for m in ms if m == "HARNESS_REPAIR_CAUSE_DE655A6A"})
        launched.clear()
        rc, rec = W.launch_bundle("pipeline:test-lane", list(items), items, "via route_reader", "workshop",
                                  now=NOW + 90, launcher=lambda r, b: (launched.append(r["members"]) or (0, "ok", "rm-unit-2b")))
        chk(rc == 0 and launched == [["FREE_1"]]
            and (rec.get("left_out") or {}).get("HARNESS_REPAIR_CAUSE_DE655A6A") == route_reason,
            "launch_bundle with route_holds=None calls route_reader(): rc=%s launched=%s left_out=%s"
            % (rc, launched, rec.get("left_out") if isinstance(rec, dict) else rec))
        W.store_write(dict(rec, state="done"))
        launched.clear()
        got = W.bundle_command("pipeline:test-lane", list(items), items, "hand batch", NOW + 105,
                               prose_of=lambda i: "", run_effect=lambda c, r: ("fails", "red"),
                               run_script_fn=lambda p, r: ("fails", "red"), sha="abc1234",
                               refused=lambda i: None, held=lambda i: None, leased=lambda it: False,
                               launcher=lambda r, b: (launched.append(r["members"]) or (0, "ok", "rm-unit-2c")))
        chk(got["rc"] == 0 and got["ready"] == ["FREE_1"]
            and got["out"].get("HARNESS_REPAIR_CAUSE_DE655A6A") == route_reason
            and launched == [["FREE_1"]],
            "bundle_command (./pipe bundle) removes the routed member from ready and reports it in out: %s"
            % {k: got[k] for k in ("rc", "ready", "out")})
        if isinstance(got.get("rec"), dict):
            W.store_write(dict(got["rec"], state="done"))
    finally:
        W.route_reader = old_reader


def t_an_unread_route_launches_nothing():
    import work_bundle as W
    items = {"FREE_2": item("FREE_2")}
    before = set(os.listdir(W.store_dir()))
    launched = []

    def blind(ms):
        raise OSError("ssh: connect to host archmagi-wsl: timed out")
    rc, why = W.launch_bundle("pipeline:blind-lane", ["FREE_2"], items, "a test", "workshop", now=NOW + 120,
                              launcher=lambda r, b: (launched.append(r) or (0, "ok", "rm-unit-3")), route_holds=blind)
    chk(rc == 2 and str(why).startswith("COULD NOT LOOK") and "timed out" in str(why)
        and not launched and set(os.listdir(W.store_dir())) == before,
        "Archmagi unreadable: no record, no launch, the cause named: %s %s" % (rc, why))


def t_a_throwaway_store_reads_no_live_route():
    import work_bundle as W
    import whole_jobs as WJ
    keys = ("RM_WORK_BUNDLE_DIR", "RM_UNDER_SELFTEST", "RM_DOOR_NO_LIVE_READS")
    saved = {k: os.environ.get(k) for k in keys}
    argv0 = sys.argv[0]
    try:
        for k in keys:
            os.environ.pop(k, None)
        sys.argv[0] = "/x/list_dispatch.py"
        chk(W.route_reader() is WJ.route_holds, "a real launch (no test signal) reads whole_jobs.route_holds")
        for k in keys:
            os.environ[k] = "1"
            chk(W.route_reader() is None, "%s alone: no live route is read" % k)
            os.environ.pop(k)
        sys.argv[0] = "/x/selftest_workshop_intake.py"
        chk(W.route_reader() is None, "a selftest process that mocks the store reads no live route")
    finally:
        sys.argv[0] = argv0
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def main():
    for fn in (t_a_routed_whole_job_holds_its_ticket, t_off_archmagi_the_read_asks_archmagi,
               t_the_bundle_leaves_out_a_routed_ticket, t_an_unread_route_launches_nothing,
               t_a_throwaway_store_reads_no_live_route):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            chk(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, str(e)[:300]))
    if FAILS:
        print("%d FAILED" % len(FAILS))
        return 1
    print("selftest_bundle_route_holds: all ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
