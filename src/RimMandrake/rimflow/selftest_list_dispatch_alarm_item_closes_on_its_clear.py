#!/usr/bin/env python3
"""selftest: the ticket lane closes an alarm item once its alarm reads clear, with or without a check of its own
(RIMMANDRAKE_FIND_WHY_CLEARED_ALARM_ITEMS_STAY_READY_FOR_DAYS; page design/specs/2026-11-29-true-reading-ring/boundary.md,
promises the-lane-closes-a-no-check-alarm-once-it-reads-clear and a-sweep-ring-clears-on-the-sweeps-kept).

The three cases of 2026-12-10..13, read from the ledger and the lane's state.json on Archmagi:
- OPS_RED_OVERDUE_CHASE_AEUZ_LOAN: ops_watch rang 12-12T12:02Z, the Operations run ended 13:20Z with no close (the alarm
  had not cleared yet), ops_watch noted it clear 13:33Z. The item has no outcome check and no split, so `listed` gave it
  no row: nothing closed it for 4.6 h, until the Conductor closed it by hand.
- OPS_DESIGNER_UNSTICK_READY_AND_WAITING_GZKV: ops_watch rang 12-10T07:36Z, the sweep wrote `kept` 08:18Z, ops_watch
  noted it clear 08:22Z. No outcome check; a route to the Conductor from its 11-26 ring was still on it, so the lane read
  it `routed` for 58 h, until the Conductor closed it by hand.
- LIVE_RESTORE_RM_POOL_ROOM: the live sweep (rm-deadman) rang it 12-12T02:33Z (its reading was stale), the check holds,
  the plain close was refused for the died-N guard, and the sweep wrote `kept` 12-13T11:18Z. The lane waits only for
  ops_watch's cleared note, which never comes for a sweep ring, so it read `stopped` and told the Conductor.

    python3 src/RimMandrake/rimflow/selftest_list_dispatch_alarm_item_closes_on_its_clear.py
"""
import os
import shutil
import subprocess as SP
import sys
import tempfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
sys.path[:0] = [HERE, UTILS]

TMP = tempfile.mkdtemp(prefix="selftest_ld_alarm_clear_")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(TMP, "ops")
os.environ["RM_UNDER_SELFTEST"] = "1"
for _k, _d in (("RM_LIST_DISPATCH_DIR", "ld"), ("RM_WORK_BUNDLE_DIR", "bundles"), ("RM_DISPATCHER_STATE", "state")):
    os.environ[_k] = os.path.join(TMP, _d)
    os.makedirs(os.environ[_k], exist_ok=True)

import list_dispatch as LD  # noqa: E402
import list_effect as LE  # noqa: E402
import model  # noqa: E402
from settings_source import SETTINGS_NAMES  # noqa: E402

FAILS = []
ID = "OPS_ALARM_NO_CHECK_TEST"
WATCH_RING = "Ops alarm NIGHTLY_RED_OVERDUE: selftest_review_map.py red since 2026-12-06T13:00:00Z"
CLEAR_TEXT = "ops_watch: cleared at 2026-12-12T13:33:45Z (testing.nightly_reds_overdue now 0)"
SWEEP_RING = "reading /home/mandrake/.local/state/rm-ssd/pool_room_ok.json is 12068 s old (max 10800)"

FILED = {"event": "file", "id": ID, "for": "BENCH", "title": "Ops alarm NIGHTLY_RED_OVERDUE", "kind": "task"}
PASS1 = {"event": "verify", "id": ID, "sha": "abcdef1", "level": "L0", "result": "pass", "config": "c", "evidence": "e"}
CLOSED = {"event": "close", "id": ID, "sha": "abcdef1", "live": "once: alarm item; the alarm id reopens on a repeat"}
CLOSED_NO_LIVE = {"event": "close", "id": ID, "sha": "abcdef1"}
W_BROKEN = {"seat": "RUNNER", "event": "live", "id": ID, "result": "broken", "detail": WATCH_RING}
S_BROKEN = {"seat": "RUNNER", "event": "live", "id": ID, "result": "broken", "detail": SWEEP_RING, "by": "sweep"}
KEPT = {"seat": "RUNNER", "event": "live", "id": ID, "result": "kept", "detail": "sweep: running again", "by": "sweep"}
CLEARED = {"seat": "RUNNER", "event": "note", "id": ID, "text": CLEAR_TEXT}
STALE_ROUTE = {"who": "conductor", "ask": "Lift the owed class guard on this host as the Conductor act",
               "resumes": "the Conductor's act"}
GUARD_REFUSAL = ("close refused (a guard): close: %s has not earned its close at 2f9bebbf51: guard this fix died 2 "
                 "time(s), so it closes only with a class guard test shown failing on the instance: `rimflow guard %s "
                 "--test <selftest*.py>`" % (ID, ID))
CFG = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
       "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
T0 = 1_797_082_515.0


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def build_item(*evs):
    w = model.World()
    for i, e in enumerate(evs):
        ts = "2026-12-12T12:%02d:%02dZ" % (i // 60, i % 60)
        model._apply(dict({"ts": ts, "tsn": i + 1, "seat": "BENCH"}, **e), i, w, True)
    return w.items[ID]


def runner(evs, effect=None, route=None, runs=None, extra=None):
    """-> (tick, closes, needs, launched): decide + execute over the facts that gather gives this item, with a close
    that answers as `rimflow close` does (the true-reading gate, then the guard gate)."""
    closes, needs, launched = [], [], []

    def fake_close(iid, text, why, ring_class=None, live=None):
        closes.append({"iid": iid, "text": text, "ring_class": ring_class, "live": live})
        x = build_item(*evs)
        if not live and not x.live:
            return 1, "close: %s needs a live line: it is an Operations alarm." % iid
        if ring_class == "true-reading":
            if model.ring_unclear(x):
                return 1, "close refused (a guard): close: %s. Nothing changed." % model.ring_unclear(x)
            x = model.as_true_reading(x)
        return (1, GUARD_REFUSAL) if model.guard_owed(x) else (0, "closed")

    fx = {"close": fake_close, "need": lambda text, now: needs.append(text) or "log",
          "launch": lambda *a, **k: launched.append(a[0]) or (0, "", "u-new")}

    def tick(st, now):
        x = build_item(*evs)
        f = {"state": x.state, "blocked": False, "effect": effect, "depth": 0, "waits_on": [], "title": x.title,
             "events": len(x.history)}
        if effect:
            f.update(verdict="holds", out="PASS")
        if route:
            f["route"] = route
        f.update(extra or {})
        f.update(LD.alarm_facts(x))
        facts = {"items": {ID: f}, "runs": {ID: runs if runs is not None else {"ended": []}}, "other_live": 0}
        rows, launches = LD.decide(dict(CFG), st, facts, now)
        LD.execute(dict(CFG), st, rows, launches, facts, now, fx=fx)
        return rows[0]

    return tick, closes, needs, launched


def t_no_check_alarm_closes_once_ops_watch_reads_it_clear():
    """AEUZ_LOAN: no check, no split; ring -> ops_watch's cleared note -> one true-reading close, no Conductor line."""
    evs = [FILED, PASS1, CLOSED, W_BROKEN]
    tick, closes, needs, launched = runner(evs)
    st = {"items": {}}
    r = tick(st, T0)
    check(not closes and r["decision"] != "close", "before the alarm reads clear: no close (%s)" % r["decision"])
    evs.append(CLEARED)
    r = tick(st, T0 + 600)
    check(r["decision"] == "closed_by_check" and len(closes) == 1 and closes[0]["ring_class"] == "true-reading"
          and not needs and not launched,
          "ops_watch's cleared note closes a no-check alarm item true-reading, no Conductor line (%s, closes=%s, "
          "needs=%d)" % (r["decision"], [c["ring_class"] for c in closes], len(needs)))
    check(bool(closes) and CLEAR_TEXT in closes[0]["text"],
          "the close carries ops_watch's clear reading as evidence (%s)" % (closes[0]["text"][:160] if closes else None))
    check(LD.listed(None, None, False, None, None, None, alarm_clear=True),
          "gather lists a no-check alarm item whose alarm read clear (AEUZ_LOAN had no row)")
    check(not LD.listed(None, None, False, None, None, None, alarm_clear=False),
          "gather still lists no bare no-check item")


def t_stale_route_does_not_hold_a_cleared_no_check_alarm():
    """GZKV: ring -> sweep kept -> ops_watch cleared note, with an old route to the Conductor on it -> one close."""
    evs = [FILED, PASS1, CLOSED, W_BROKEN, KEPT, CLEARED]
    tick, closes, needs, _ = runner(evs, route=STALE_ROUTE)
    r = tick({"items": {}}, T0)
    check(r["decision"] == "closed_by_check" and len(closes) == 1 and closes[0]["ring_class"] == "true-reading"
          and not needs,
          "a cleared no-check alarm item with a route left from an earlier ring closes true-reading (%s: %s)"
          % (r["decision"], r.get("why", "")[:160]))


def t_no_check_alarm_with_no_clear_reading_gives_no_close():
    """An ops_watch ring with the sweep's kept alone, or with nothing since, is no clear reading."""
    for evs, label in (([FILED, PASS1, CLOSED, W_BROKEN, KEPT], "the sweep's kept alone"),
                       ([FILED, PASS1, CLOSED, W_BROKEN], "nothing since the ring"),
                       ([FILED, PASS1, CLOSED, W_BROKEN, CLEARED, W_BROKEN], "a clear note older than a newer ring")):
        tick, closes, needs, _ = runner(evs)
        r = tick({"items": {}}, T0)
        check(not closes and r["decision"] != "close", "%s: no close (%s)" % (label, r["decision"]))


def t_a_live_run_on_a_cleared_no_check_alarm_owns_its_close():
    """A run still live on the item closes it itself: the lane sends no close past it."""
    evs = [FILED, PASS1, CLOSED, W_BROKEN, CLEARED]
    tick, closes, _, _ = runner(evs, runs={"live": ["rm-role-operations-1"], "ended": []})
    r = tick({"items": {}}, T0)
    check(not closes and r["decision"] == "live", "a live run holds the close (%s)" % r["decision"])
    tick, closes, _, _ = runner(evs, extra={"claimed": "doing under BENCH, whose lease is live"})
    r = tick({"items": {}}, T0)
    check(not closes and r["decision"] == "live", "a live claim holds the close (%s)" % r["decision"])
    tick, closes, _, _ = runner(evs, extra={"run_hold_blind": "the item's run record could not be read"})
    r = tick({"items": {}}, T0)
    check(not closes and r["decision"] == "blind", "an unreadable run record holds the close (%s)" % r["decision"])


def t_an_alarm_item_with_no_live_line_closes_once():
    """An alarm item spawned by ops_watch and never closed holds no live line: the lane's close names `once:`."""
    evs = [FILED, W_BROKEN, CLEARED]
    tick, closes, needs, _ = runner(evs)
    r = tick({"items": {}}, T0)
    check(r["decision"] == "closed_by_check" and len(closes) == 1 and str(closes[0]["live"]).startswith("once:"),
          "a no-live-line alarm item closes with a once: live line (%s, live=%s)"
          % (r["decision"], closes[0]["live"] if closes else None))
    evs = [FILED, PASS1, CLOSED, W_BROKEN, CLEARED]
    tick, closes, _, _ = runner(evs)
    tick({"items": {}}, T0)
    check(len(closes) == 1 and closes[0]["live"] is None, "an item that holds a live line keeps it (live=%s)"
          % (closes[0]["live"] if closes else "no close"))


MOD_WORK = {"mod": "Ignition", "why": "its home is mod:Ignition", "unreadable": None}
WALK_WAIT = "waits for the walk of Ignition 0.1.0: it decides no bar of the locked version"


def t_cleared_alarm_closes_past_a_walk_wait():
    """SELFTEST_FIX_FLOWWORKS_PIT_DRAW_CENSUS_KFMH (home Ignition, at his_walk): ops_watch read it clear
    2026-12-27T12:28Z and the row still read walk_wait; its plain close was refused for the guard on every list_effect
    beat."""
    name = "cleared-alarm-closes-past-a-walk-wait"
    walk = {"mod_work": MOD_WORK, "walk_wait": WALK_WAIT}
    rung = [FILED, PASS1, CLOSED, W_BROKEN]
    cmd = "cmd:python3 src/RimMandrake/FlowWorks/selftest_flowworks_pit_draw_census.py"
    for label, evs, effect, extra, want in (
            ("no check, at the walk", rung + [CLEARED], None, walk, "closed_by_check"),
            ("no check, plain mod work", rung + [CLEARED], None, {"mod_work": MOD_WORK}, "closed_by_check"),
            ("its check holds (KFMH)", rung + [CLEARED], cmd, walk, "closed_by_check"),
            ("no clear reading", rung, None, walk, "walk_wait"),
            ("no clear reading, plain mod work", rung, None, {"mod_work": MOD_WORK}, "mod_work"),
            ("its check fails", rung + [CLEARED], cmd, dict(walk, verdict="fails", out="FAIL"), "walk_wait"),
            ("its check could not be read", rung + [CLEARED], cmd, dict(walk, verdict="unmeasured"), "walk_wait"),
            ("the lane is off", rung + [CLEARED], None, dict(walk, off="OFF (family:list_dispatch)"), "off")):
        tick, closes, needs, launched = runner(evs, effect=effect, extra=extra)
        r = tick({"items": {}}, T0)
        closed = want == "closed_by_check"
        check(r["decision"] == want and [c["ring_class"] for c in closes] == (["true-reading"] if closed else [])
              and not needs and not launched,
              "%s: %s -> %s (%s: %s)" % (name, label, want, r["decision"], str(r.get("why"))[:160]))
    refused = {"items": {ID: {"close_refused": {"why": "close refused: something else", "at": T0 - 60,
                                                "ring_class": "true-reading", "ring_n": 1}}}}
    tick, closes, needs, launched = runner(rung + [CLEARED], effect=cmd, extra=walk)
    r = tick(refused, T0)
    check(r["decision"] == "stopped" and not closes and len(needs) == 1 and not launched,
          "%s: a refused true-reading close of a mod's item starts no run and tells the Conductor once (%s)"
          % (name, r["decision"]))


def t_gather_reads_a_cleared_mod_alarm_past_its_mods_stop():
    """mod:Ignition carried a stop on every new start (2026-12-19) while KFMH read clear: a close starts nothing, so
    gather reads the item's switches without its mod's, and runs its check. A ring not yet clear keeps both as before."""
    import visit_first as VF
    cmd = "cmd:python3 src/RimMandrake/FlowWorks/selftest_flowworks_pit_draw_census.py"
    for evs, clear in (([FILED, W_BROKEN, CLEARED], True), ([FILED, W_BROKEN], False)):
        x = build_item(*evs)
        x.effect = cmd
        w = model.World()
        w.items[ID] = x
        ran = []

        def run_many(cmds, *a, **k):
            ran.extend(cmds)
            return {c: ("holds", "PASS") for c in cmds}, {}
        with mock.patch.object(LE, "_world", lambda observe=None: w), mock.patch.object(
                model, "read", lambda *a, **k: []), mock.patch("mod_work.reading", lambda *a, **k: dict(MOD_WORK)), \
                mock.patch.object(VF.Waits, "of", lambda self, mod, iid: WALK_WAIT), mock.patch.multiple(
                LD, _off=lambda iid, mod, *a, **k: ("OFF (mod:%s)" % mod, None) if mod else (None, None),
                safe_bundle_inbox=lambda now: {}, safe_close_inbox=lambda now: ({}, {}), filing_handoffs=lambda i: {},
                _runs_kept=lambda *a, **k: ({}, None), load_now=lambda: mock.Mock(ok=True, value=1.0),
                host_facts=lambda *a: {}, old_facts=lambda *a, **k: {}, _paused=lambda now: None, _mods=lambda: [],
                pause_reading=lambda *a: {"on": False, "held": 0},
                game_pause_reading=lambda *a: {"on": False, "held": 0}):
            facts = LD.gather({"items": {}}, now=T0, root=TMP, run_many=run_many)
        d = facts["items"][ID]
        rows, launches = LD.decide(dict(CFG), {"items": {}}, facts, T0)
        got = (bool(d.get("off")), ran, rows[0]["decision"], rows[0].get("ring_class"), launches)
        want = (False, [cmd], "close", "true-reading", []) if clear else (True, [], "walk_wait", None, [])
        check(got == want, "gather, ring clear %s: %s (want %s)" % (clear, got, want))


def t_a_refused_true_reading_close_is_not_sent_again():
    """A true-reading close that `rimflow close` refused for this ring is told to the Conductor once, never resent."""
    evs = [FILED, PASS1, CLOSED, W_BROKEN, CLEARED]
    tick, closes, needs, _ = runner(evs)
    st = {"items": {ID: {"close_refused": {"fp": [None, 5], "why": "close refused: something else", "at": T0 - 60,
                                            "ring_class": "true-reading", "ring_n": 1}}}}
    r = tick(st, T0)
    check(not closes and r["decision"] == "stopped" and len(needs) == 1,
          "a refused true-reading close of this ring: no resend, one Conductor line (%s, needs=%d)"
          % (r["decision"], len(needs)))


def t_the_sweeps_kept_clears_a_sweep_ring():
    """LIVE_RESTORE_RM_POOL_ROOM: a sweep ring, a held check, a refused plain close, then the sweep's kept -> close."""
    evs = [FILED, PASS1, CLOSED, S_BROKEN]
    tick, closes, needs, _ = runner(evs, effect="cmd:python3 src/RimMandrake/rimflow/list_shape.py holds X")
    st = {"items": {}}
    r = tick(st, T0)
    check(r["decision"] == "close_refused" and len(closes) == 1, "the plain close is refused for the guard (%s)"
          % r["decision"])
    evs.append(KEPT)
    af = LD.alarm_facts(build_item(*evs))
    check(af.get("ring_clear") is True and "kept" in str(af.get("clear_note")),
          "alarm_facts reads the sweep's kept as the clear of a sweep ring (%s)" % af)
    r = tick(st, T0 + 3 * 3600)
    check(r["decision"] == "closed_by_check" and len(closes) == 2 and closes[1]["ring_class"] == "true-reading"
          and not needs,
          "the sweep's kept closes the sweep-rung item true-reading, no Conductor line (%s: %s)"
          % (r["decision"], r.get("why", "")[:200]))


def t_kept_does_not_clear_an_episode_that_ops_watch_rang():
    """A sweep ring and an ops_watch ring in one episode: the sweep's kept alone does not clear the ops_watch ring."""
    for evs, label in (([FILED, PASS1, CLOSED, W_BROKEN, KEPT, S_BROKEN, KEPT], "ops_watch ring, then a sweep ring"),
                       ([FILED, PASS1, CLOSED, S_BROKEN, W_BROKEN, KEPT], "a sweep ring, then ops_watch's"),
                       ([FILED, PASS1, CLOSED, W_BROKEN, KEPT], "an ops_watch ring alone"),
                       ([FILED, PASS1, CLOSED, dict(S_BROKEN, by=None), KEPT], "a ring with no writer named")):
        af = LD.alarm_facts(build_item(*evs))
        check(af.get("ring_clear") is False, "%s: the sweep's kept is no clear reading (%s)" % (label, af))
    af = LD.alarm_facts(build_item(FILED, PASS1, CLOSED, W_BROKEN, CLEARED, S_BROKEN, KEPT))
    check(af.get("ring_clear") is True,
          "ops_watch's ring cleared by its note, then a sweep ring: the sweep's kept clears it (%s)" % af)


def t_end_to_end_real_cli_closes_a_spawned_alarm_and_reads_a_sweep_ring():
    """Real cli.py on a temp ledger: an alarm item filed and rung, never closed (no live line), read clear by
    ops_watch's note -> the lane's close passes the real gates (true-reading, a once: live line) and the item is done.
    And `rimflow live --by sweep` rings and keeps an item so that alarm_facts reads the sweep's kept as its clear."""
    repo, led = os.path.join(TMP, "e2e_repo"), os.path.join(TMP, "e2e_ledger", "events.jsonl")
    os.makedirs(repo)
    os.makedirs(os.path.dirname(led))
    open(led, "w").close()
    tree = os.path.join(repo, "src", "RimMandrake")

    def _no_live_settings(d, names):
        skip = shutil.ignore_patterns("__pycache__", "selftest*", "queue")(d, names)
        return skip | ({n for n in names if n in SETTINGS_NAMES} if os.path.samefile(d, HERE) else set())

    shutil.copytree(HERE, os.path.join(tree, "rimflow"), ignore=_no_live_settings)
    os.makedirs(os.path.join(tree, "Utils"))
    for f in ("rmpaths.py", "bridge_holder.py", "time_budget.py", "shared_append.py"):
        shutil.copy(os.path.join(UTILS, f), os.path.join(tree, "Utils"))
    env = {k: v for k, v in os.environ.items()
           if k not in ("AGENT_SEAT", "CLAUDE_SESSION_ID", "RIMFLOW_GITINDEX", "RM_ROLE_UNIT") and not k.startswith("GIT_")}
    env.update(RIMFLOW_LEDGER=led, RIMFLOW_SEAT="BENCH", RIMFLOW_ITEMS=os.path.join(TMP, "e2e_items"),
               RIMFLOW_PROBE="no-reading", RIMFLOW_GITINDEX="off", HOME=os.path.join(TMP, "e2e_home"),
               RM_DATA_ROOT=os.path.join(TMP, "e2e_data"), GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    os.makedirs(env["HOME"], exist_ok=True)

    def rf(*a, seat="BENCH"):
        return SP.run([sys.executable, os.path.join(tree, "rimflow", "cli.py")] + list(a), cwd=repo,
                      env=dict(env, RIMFLOW_SEAT=seat), capture_output=True, text=True, timeout=120)

    SP.run(["git", "init", "-q", "-b", "main"], cwd=repo, env=env, capture_output=True)
    SP.run(["git", "commit", "-q", "--allow-empty", "-m", "base"], cwd=repo, env=env, capture_output=True)
    SP.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=repo, env=env, capture_output=True)

    def world():
        old = model.EVENTS
        try:
            model.EVENTS = led
            return model.replay()
        finally:
            model.EVENTS = old

    iid = "OPS_ALARM_E2E_NO_CHECK"
    r = rf("file", iid, "--for", "BENCH", "--title", "Ops alarm e2e")
    check(r.returncode == 0, "e2e file (%s)" % (r.stdout + r.stderr)[-200:])
    r = rf("live", iid, "--result", "broken", "--detail", WATCH_RING, seat="RUNNER")
    check(r.returncode == 0, "e2e ops_watch ring (%s)" % (r.stdout + r.stderr)[-200:])
    r = rf("note", iid, "--text", CLEAR_TEXT, seat="RUNNER")
    check(r.returncode == 0, "e2e ops_watch cleared note (%s)" % (r.stdout + r.stderr)[-200:])

    def real_close(item_id, text, why, ring_class=None, live=None):
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.multiple(LE, HERE=os.path.join(tree, "rimflow"),
                                                                                REPO=repo):
            return LE.close_item(item_id, text, why, publish=False, ring_class=ring_class, live=live)

    st = {"items": {}}
    # The fresh CLI fixture would otherwise qualify for Shape intake on its filing date.
    gather_cfg = dict(LD._shipped(), shape_from=None)
    with mock.patch.dict(os.environ, env, clear=True), mock.patch.multiple(
        model, EVENTS=led, ITEMS=env["RIMFLOW_ITEMS"], CLOSED=os.path.join(env["RIMFLOW_ITEMS"], "closed"),
    ), mock.patch.multiple(
        LD, _shipped=lambda: gather_cfg, safe_bundle_inbox=lambda now: {}, safe_close_inbox=lambda now: ({}, {}),
        filing_handoffs=lambda items: {}, _runs_kept=lambda *a, **k: ({}, None),
        load_now=lambda: mock.Mock(ok=True, value=1.0), host_facts=lambda *a: {},
        old_facts=lambda *a, **k: {}, _paused=lambda now: None, _mods=lambda: [],
        pause_reading=lambda *a: {"on": False, "held": 0}, game_pause_reading=lambda *a: {"on": False, "held": 0},
    ):
        facts = LD.gather(st, now=T0, root=repo, run_many=lambda *a, **k: ({}, {}))
    listed = iid in (facts.get("items") or {})
    check(listed, "e2e: gather lists a cleared alarm with no outcome check or split")
    if not listed:
        return
    needs = []
    rows, launches = LD.decide(dict(CFG), st, facts, T0)
    LD.execute(dict(CFG), st, rows, launches, facts, T0,
               fx={"close": real_close, "need": lambda text, now: needs.append(text) or "log"})
    x = world().items[iid]
    old = model.EVENTS
    try:
        model.EVENTS = led
        closes = [e for e in model.read() if e.get("id") == iid and e.get("event") == "close"]
    finally:
        model.EVENTS = old
    check(rows[0]["decision"] == "closed_by_check" and x.state == "done" and not needs,
          "e2e: the real gates take the lane's close of a no-check alarm item (%s: %s; state %s)"
          % (rows[0]["decision"], rows[0].get("why", "")[:300], x.state))
    check(bool(closes) and closes[-1].get("ringClass") == "true-reading"
          and str(closes[-1].get("live") or x.live).startswith("once:") and CLEAR_TEXT in str(closes[-1]),
          "e2e: the close is true-reading, carries the clear reading and a once: live line (%s)"
          % (str(closes[-1])[:300] if closes else None))

    sid = "LIVE_RESTORE_E2E_SWEEP"
    check(rf("file", sid, "--for", "BENCH", "--title", "Live promise e2e").returncode == 0, "e2e file sweep item")
    r = rf("live", sid, "--result", "broken", "--detail", SWEEP_RING, "--by", "sweep", seat="RUNNER")
    check(r.returncode == 0, "e2e `live --by sweep` ring (%s)" % (r.stdout + r.stderr)[-200:])
    check(rf("live", sid, "--result", "kept", "--detail", "sweep: running again", "--by", "sweep",
             seat="RUNNER").returncode == 0, "e2e `live --by sweep` kept")
    af = LD.alarm_facts(world().items[sid])
    check(af.get("ring_clear") is True, "e2e: the sweep's kept clears the ring it wrote itself (%s)" % af)


# the promise each test proves (boundary 2026-11-29-true-reading-ring); selftest_true_reading_ring.py runs each group
PROMISES = {
    "the-lane-closes-a-no-check-alarm-once-it-reads-clear": (
        "t_no_check_alarm_closes_once_ops_watch_reads_it_clear", "t_stale_route_does_not_hold_a_cleared_no_check_alarm",
        "t_no_check_alarm_with_no_clear_reading_gives_no_close", "t_a_live_run_on_a_cleared_no_check_alarm_owns_its_close",
        "t_an_alarm_item_with_no_live_line_closes_once", "t_a_refused_true_reading_close_is_not_sent_again",
        "t_end_to_end_real_cli_closes_a_spawned_alarm_and_reads_a_sweep_ring"),
    "cleared-alarm-closes-past-a-walk-wait": (
        "t_cleared_alarm_closes_past_a_walk_wait", "t_gather_reads_a_cleared_mod_alarm_past_its_mods_stop"),
    "a-sweep-ring-clears-on-the-sweeps-kept": (
        "t_the_sweeps_kept_clears_a_sweep_ring", "t_kept_does_not_clear_an_episode_that_ops_watch_rang",
        "t_end_to_end_real_cli_closes_a_spawned_alarm_and_reads_a_sweep_ring"),
}


if __name__ == "__main__":
    only = set(PROMISES[sys.argv[sys.argv.index("--promise") + 1]]) if "--promise" in sys.argv else None
    try:
        for name, fn in sorted(globals().items()):
            if name.startswith("t_") and callable(fn) and (only is None or name in only):
                try:
                    fn()
                except Exception as e:  # noqa: BLE001 - one broken case is a FAIL line, the others still run
                    check(False, "%s raised %s: %s" % (name, type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("FAIL: %d" % len(FAILS) if FAILS else "PASS")
    sys.exit(1 if FAILS else 0)
