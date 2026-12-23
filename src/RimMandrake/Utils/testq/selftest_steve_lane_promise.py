#!/usr/bin/env python3
"""selftest_steve_lane_promise.py - the SteveDesktop lane's live promise reads a free game beside work, not a dry queue.

Page: design/specs/2026-11-23-steve-two-games-lane/boundary.md, promise
`the-promise-reading-goes-stale-only-for-a-free-game-beside-work`. The class guard of
RIMMANDRAKE_FILL_BOTH_STEVEDESKTOP_GAMES_HE_SAYS_IT_HOLDS_TWO: that item's --live promise read steve_both_busy.json,
which only a tick with both games busy rewrites. The deadman reopened the item twice for a lane that did its job:
2026-11-25 (the Conductor's fill.stop, then the owner's lane pause) and 2026-11-28 (the filler queues only owed work
since d08d5a44a3, and the owner throttled development to one mod). A dry queue, a stop and a pause are not faults of
the lane. The fault is a Steve game that may take a job and sits idle while a ready job waits.

In process, on a temp queue: plants pending, running, pause and stop records and calls testq.games_reading() (it reads only local
files: no ssh, no worker). Fast, so the guard rerun at close stays far inside its limit.
"""
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="steve_lane_promise_")
QUEUE = os.path.join(TMP, "queue")
os.environ["TESTQ_QUEUE"] = QUEUE
for k in ("RM_HOST_SWITCH_FILE", "TESTQ_UNIT"):
    os.environ.pop(k, None)
sys.path.insert(0, HERE)
import testq as T  # noqa: E402

READING = "steve_no_free_game_beside_work.json"
OLD = "2020-01-01T00:00:00Z"
FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def p(*parts):
    return os.path.join(QUEUE, *parts)


def clean():
    shutil.rmtree(QUEUE, ignore_errors=True)
    T.ensure_dirs()
    with open(p(READING), "w") as f:      # a stale reading: a tick that may not rewrite it leaves this stamp
        json.dump({"at": OLD}, f)


def job(jid, **kw):
    j = {"schema": T.S.JOB_SCHEMA, "id": jid, "mod": "Mock", "requested_by": "BENCH", "lane": "stevedesktop",
         "priority": 40, "profile": "minimal", "submitted": "2026-11-28T00:00:00Z", "selector": {"chains": ["c1"]}}
    j.update(kw)
    return j


def pend(jid, **kw):
    with open(p("pending", jid + ".json"), "w") as f:
        json.dump(job(jid, **kw), f)


def run(jid, host):
    rec = {"job": job(jid), "attempt": jid + ".a1", "sent": "2026-11-28T00:00:00Z", "attempts": [jid + ".a1"]}
    if host != T.STEVE:
        rec["host"] = host
    with open(p("running", jid + ".json"), "w") as f:
        json.dump(rec, f)


def touch(name, body=None):
    with open(p(name), "w") as f:
        if body is not None:
            json.dump(body, f)


def stamp():
    """-> the reading's `at` after one games_reading() call, or None when the file is absent."""
    T.games_reading()
    try:
        with open(p(READING)) as f:
            return json.load(f).get("at")
    except (OSError, ValueError):
        return None


def fresh(at):
    return bool(at) and at != OLD and abs(T.S.parse_ts(at) - time.time()) < 600


def until():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 86400))


def t_the_promise_reading_goes_stale_only_for_a_free_game_beside_work():
    name = "the-promise-reading-goes-stale-only-for-a-free-game-beside-work"
    # the instance: Steve2 on, the filler found no owed work, nothing pending or running (2026-11-28 10:42Z onward)
    clean()
    touch("steve2.on")
    at = stamp()
    check(fresh(at), "%s: both games idle, nothing waits (a dry queue) -> the reading is rewritten (%s)" % (name, at))
    # the Conductor's fill.stop: no filler job, nothing pending (2026-11-25 01:28Z)
    clean()
    touch("steve2.on")
    touch("fill.stop")
    at = stamp()
    check(fresh(at), "%s: fill.stop, nothing waits -> rewritten (%s)" % (name, at))
    # the owner's lane pause with jobs still waiting (2026-11-25 08:38Z): a paused game is not free
    clean()
    touch("steve2.on")
    pend("J_P1")
    touch("paused.json", {"since": T.S.utcnow(), "until": until(), "reason": "test: the machine's pause"})
    at = stamp()
    check(fresh(at), "%s: the machine paused, a job waits -> rewritten (%s)" % (name, at))
    # both games run a job, one more waits: no game is free
    clean()
    touch("steve2.on")
    run("J_R1", T.STEVE)
    run("J_R2", T.STEVE2)
    pend("J_P2")
    at = stamp()
    check(fresh(at), "%s: both games busy, a job waits -> rewritten (%s)" % (name, at))
    # Steve2 under its own pause, Steve1 busy, a job waits: Steve2 may not take it, so it is not free
    clean()
    touch("steve2.on")
    touch("stevedesktop.b_paused.json", {"since": T.S.utcnow(), "until": until(), "reason": "test: Steve2's pause"})
    run("J_R1", T.STEVE)
    pend("J_P3")
    at = stamp()
    check(fresh(at), "%s: Steve2 paused by itself, Steve1 busy, a job waits -> rewritten (%s)" % (name, at))
    # an owner-gated job cannot run, so it does not wait for a game
    clean()
    touch("steve2.on")
    pend("J_G1", owner_gate="his look")
    at = stamp()
    check(fresh(at), "%s: only an owner-gated job pending, both idle -> rewritten (%s)" % (name, at))
    clean()
    pend("J_D1", not_before=until())
    at = stamp()
    with open(p("steve_games.json")) as f:
        waiting = json.load(f).get("waiting")
    check(fresh(at) and waiting == 0,
          "%s: only a deferred job pending -> rewritten with no ready jobs (%s, waiting %s)" % (name, at, waiting))
    # Steve1 under its lane stop (lane_stop.on_finish: two equal endings in a row), Steve2 off, a job waits: Steve1 is
    # idle, but steve_lanes lists it not, so it may not take the job and is not free
    clean()
    touch("%s_stop.json" % T.STEVE, {"since": T.S.utcnow(), "until": until(), "signature": "REFUSED/SYNC: test"})
    pend("J_S1")
    at = stamp()
    check(fresh(at), "%s: Steve1 under its lane stop, Steve2 off, a job waits -> rewritten (%s)" % (name, at))
    # both games held outside testq (live host_guard driver or pipe hold), a job waits: neither game is free
    clean()
    touch("steve2.on")
    touch("worker_hold.json", {"reason": "guard: BENCH (quiet maps)", "since": T.S.utcnow(), "at": T.S.utcnow(), "epoch": time.time()})
    touch("stevedesktop.b_worker_hold.json", {"reason": "guard: BENCH (FlowWorks visit 3)", "since": T.S.utcnow(), "at": T.S.utcnow(), "epoch": time.time()})
    pend("J_WH1")
    at = stamp()
    with open(p("steve_games.json")) as f:
        gwh = json.load(f)
    check(fresh(at) and gwh.get("free_beside_work") == []
          and (gwh.get("games") or {}).get("Steve1", {}).get("state") == "held"
          and (gwh.get("games") or {}).get("Steve2", {}).get("state") == "held",
          "%s: both games held outside testq, a job waits -> rewritten with both held (%s, %s)" % (name, at, gwh))
    # both games held outside testq (including a running job deferred on late GUARD_HELD on Steve1): both read held, not busy
    clean()
    touch("steve2.on")
    run("J_RD1", T.STEVE)
    touch("worker_hold.json", {"reason": "guard: HANSOLO (GelatinousSlime)", "since": T.S.utcnow(), "at": T.S.utcnow(), "epoch": time.time()})
    touch("stevedesktop.b_worker_hold.json", {"reason": "guard: HANSOLO (BlueDesert)", "since": T.S.utcnow(), "at": T.S.utcnow(), "epoch": time.time()})
    at = stamp()
    with open(p("steve_games.json")) as f:
        gwh_run = json.load(f)
    check(fresh(at) and gwh_run.get("free_beside_work") == [] and gwh_run.get("both_busy") is False
          and (gwh_run.get("games") or {}).get("Steve1", {}).get("state") == "held"
          and (gwh_run.get("games") or {}).get("Steve1", {}).get("job") == "J_RD1"
          and (gwh_run.get("games") or {}).get("Steve2", {}).get("state") == "held",
          "%s: running job deferred by worker_hold reads held with its job, not busy (%s, %s)" % (name, at, gwh_run))
    # Steve1 held outside testq, Steve2 on and idle, a ready job waits: Steve2 IS free beside work
    clean()
    touch("steve2.on")
    touch("worker_hold.json", {"reason": "guard: BENCH (quiet maps)", "since": T.S.utcnow(), "at": T.S.utcnow(), "epoch": time.time()})
    pend("J_WH2")
    at = stamp()
    with open(p("steve_games.json")) as f:
        gwh2 = json.load(f)
    check(at == OLD and gwh2.get("free_beside_work") == ["Steve2"],
          "%s: Steve1 held outside testq, Steve2 free beside work -> not rewritten, names Steve2 (%s, %s)"
          % (name, at, gwh2))
    # the fault: Steve1 busy, Steve2 on and idle, a ready job waits
    clean()
    touch("steve2.on")
    run("J_R1", T.STEVE)
    pend("J_P4")
    at = stamp()
    check(at == OLD, "%s: Steve2 free beside a ready job -> not rewritten, it ages (%s)" % (name, at))
    # the fault on one game: Steve2 off, Steve1 idle, a ready job waits
    clean()
    pend("J_P5", lane="any")
    at = stamp()
    check(at == OLD, "%s: Steve2 off, Steve1 free beside a ready job -> not rewritten (%s)" % (name, at))
    # steve_games.json names the free game beside the work, for the person who reads the alarm
    try:
        with open(p("steve_games.json")) as f:
            g = json.load(f)
    except (OSError, ValueError) as e:
        g = {"error": str(e)}
    check(g.get("free_beside_work") == ["Steve1"] and g.get("waiting") == 1,
          "%s: steve_games.json names the free game and the waiting count (%s)" % (name, g))


def main():
    try:
        t_the_promise_reading_goes_stale_only_for_a_free_game_beside_work()
    except Exception as e:  # noqa: BLE001 - a crashing test is a failed promise, named
        check(False, "crashed: %s: %s" % (type(e).__name__, str(e)[:300]))
    shutil.rmtree(TMP, ignore_errors=True)
    print("%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
