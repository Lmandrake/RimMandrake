#!/usr/bin/env python3
"""selftest_steve_game_hold.py -- steve.game_hold_max_h (RIMMANDRAKE_MEASURE_STEVE_GAME_HOLD_AGE_PER_HOLDER).

The danger: on 2026-12-10 one Codex run held Steve1 for 9 hours with no progress, and no reading saw it
(steve.last_done_age_min stays low while the other Steve game keeps finishing jobs); the Conductor found it by hand
(ct_000928). The reading: the hours the longest current holder has held one Steve game, from each game's own driver
lock on SteveDesktop (host_guard.py status --json there, one ssh for both games). A lock the probe cannot read, or
one with no acquired time, is UNMEASURED, never 0. A beat with no room for the ssh gives no reading.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["RM_OPS_WATCH_DIR"] = tempfile.mkdtemp(prefix="steve_hold_")
import ops_watch as OW  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(name)


NOW = OW.epoch("2026-12-11T14:00:00Z")


def held(hours, seat="BENCH", purpose="RIMMANDRAKE_BUILD_QUIET_TEST_MAPS: codex run"):
    acq = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - hours * 3600))
    return json.dumps({"state": "HELD", "seat": seat, "purpose": purpose, "acquired": acq, "generation": 4,
                       "heartbeat": "2026-12-11T13:59:00Z", "how": "pid 12 alive"}, indent=1)


FREE = json.dumps({"state": "FREE", "generation": 3}, indent=1)
A, B, C, *LATER = OW.STEVE_HOLD_GAMES      # Steve1, Steve2, Steve3, then each later game; C and LATER are FREE below unless a case names it
REST = {g: FREE for g in LATER}
LETTERS = OW.game_names.letters_on("stevedesktop")

# ---- the reading from probe outputs
r = OW.c_steve_holds(NOW, {**REST, A: held(9.0), B: FREE, C: FREE})[OW.STEVE_HOLD_KEY]
check("a 9 h hold of Steve1 reads 9 h, MEASURED, naming the game, seat and purpose",
      r["m"] == "MEASURED" and abs(r["v"] - 9.0) < 0.01 and r["x"]["games"][A]["seat"] == "BENCH"
      and "QUIET_TEST_MAPS" in r["x"]["games"][A]["purpose"] and r["x"]["games"][B]["state"] == "FREE", r)
r = OW.c_steve_holds(NOW, {**REST, A: held(10 / 60.0), B: held(0.5), C: FREE})[OW.STEVE_HOLD_KEY]
check("short holds read the longest of them (0.5 h), under any line worth an alarm", r["m"] == "MEASURED"
      and abs(r["v"] - 0.5) < 0.01, r)
r = OW.c_steve_holds(NOW, {**REST, A: FREE, B: FREE, C: held(9.0)})[OW.STEVE_HOLD_KEY]
check("a 9 h hold of Steve3 reads 9 h when Steve1 and Steve2 are free",
      r["m"] == "MEASURED" and abs(r["v"] - 9.0) < 0.01, r)
r = OW.c_steve_holds(NOW, {**REST, A: FREE, B: FREE, C: FREE})[OW.STEVE_HOLD_KEY]
check("both games free reads 0, MEASURED", r["m"] == "MEASURED" and r["v"] == 0, r)
r = OW.c_steve_holds(NOW, {**REST, A: json.dumps({"state": "STALE", "seat": "X", "acquired": "2026-12-11T02:00:00Z"}), B: FREE, C: FREE})
check("a STALE lock (its holder gone) still counts: the game is not free to take until someone clears it",
      abs(r[OW.STEVE_HOLD_KEY]["v"] - 12.0) < 0.01, r)
r = OW.c_steve_holds(NOW, {**REST, A: json.dumps({"state": "HELD", "seat": "X"}), B: FREE, C: FREE})[OW.STEVE_HOLD_KEY]
check("a held lock with no acquired time is UNMEASURED, never 0", r["m"] == "UNMEASURED" and "acquired" in r["why"], r)
r = OW.c_steve_holds(NOW, {**REST, A: "steve runner on stevedesktop has no game_instance.py: update it", B: FREE, C: FREE})[OW.STEVE_HOLD_KEY]
check("an unreadable status is UNMEASURED, naming the game", r["m"] == "UNMEASURED" and A in r["why"], r)
r = OW.c_steve_holds(NOW, {**REST, A: held(9.0), B: "unreadable status", C: FREE})[OW.STEVE_HOLD_KEY]
check("an unreadable game makes the maximum UNMEASURED even when the other game is held",
      r["m"] == "UNMEASURED" and B in r["why"], r)
r = OW.c_steve_holds(NOW, {**REST, A: FREE})[OW.STEVE_HOLD_KEY]
check("a game the probe did not answer for is UNMEASURED", r["m"] == "UNMEASURED" and B in r["why"], r)
r = OW.c_steve_holds(NOW, "ssh to mandrake@stevedesktop-wsl timed out")[OW.STEVE_HOLD_KEY]
check("an unreachable machine is UNMEASURED with the cause", r["m"] == "UNMEASURED" and "timed out" in r["why"], r)
check("a beat with no room for the probe gives no reading", OW.c_steve_holds(NOW, None) == {})

# ---- steve.game_wait_max_min: the longest live waiter of a Steve game's queue (Miasma, 2026-12-22: 10:00-16:10 PST no turn)
def queue(**waits):
    """game letter -> list of hours each live waiter has waited."""
    def since(h):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - h * 3600))
    return json.dumps({"games": [{"game": g, "state": "HELD", "waiting": [
        {"seat": "BENCH", "purpose": "SOLO: Miasma review" if h >= 6 else "SOLO: Other review", "since": since(h)}
        for h in waits.get(g, [])]} for g in LETTERS]})


r = OW.c_steve_waits(NOW, {"queue": queue(a=[0.5, 6.2, 1.0], c=[6.0])})[OW.STEVE_WAIT_KEY]
check("a 6.2 h waiter reads 372 min, MEASURED, naming its game and purpose", r["m"] == "MEASURED"
      and abs(r["v"] - 372.0) < 0.2 and r["x"]["games"]["a"]["waiting"] == 3 and "Miasma" in r["x"]["games"]["a"]["purpose"]
      and "Miasma" in r["x"]["said"], r)
rule = [t for t in json.load(open(HERE.parent / "rimflow" / "fixtures" / "settings" / "Utils" / "ops_watch_rules.json"))["targets"] if t["key"] == OW.STEVE_WAIT_KEY]
check("the reading has an alarm rule, and Miasma's 370 min crosses it", len(rule) == 1 and rule[0]["alarm"]
      and rule[0]["op"] == ">" and 223 < rule[0]["value"] < 370, rule)
r = OW.c_steve_waits(NOW, {"queue": queue()})[OW.STEVE_WAIT_KEY]
check("no waiter anywhere reads 0, MEASURED", r["m"] == "MEASURED" and r["v"] == 0, r)
r = OW.c_steve_waits(NOW, {"queue": json.dumps({"games": [{"game": g} for g in LETTERS if g != "b"] + [
    {"game": "b", "waiting": [{"since": None}]}]})})[OW.STEVE_WAIT_KEY]
check("a waiter with no since is UNMEASURED, never 0", r["m"] == "UNMEASURED" and "since" in r["why"], r)
r = OW.c_steve_waits(NOW, {"queue": json.dumps({"games": [{"game": "a"}, {"game": "b"}]})})[OW.STEVE_WAIT_KEY]
check("a game missing from the queue answer is UNMEASURED, naming it", r["m"] == "UNMEASURED" and "c" in r["why"], r)
r = OW.c_steve_waits(NOW, {"queue": "Traceback: no game_lock here"})[OW.STEVE_WAIT_KEY]
check("a queue answer that is no JSON is UNMEASURED with its text", r["m"] == "UNMEASURED" and "Traceback" in r["why"], r)
r = OW.c_steve_waits(NOW, {A: FREE})[OW.STEVE_WAIT_KEY]
check("no queue frame is UNMEASURED", r["m"] == "UNMEASURED", r)
check("an unreachable machine is UNMEASURED for the waits too",
      OW.c_steve_waits(NOW, "ssh timed out")[OW.STEVE_WAIT_KEY]["m"] == "UNMEASURED")
check("a beat with no room gives no waiter reading", OW.c_steve_waits(NOW, None) == {})

# ---- steve.game_private_max_gb: a swollen game starves the others (Steve1, 2026-12-14: 23.9 GB private)
import tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "sizes.json"

    def size(rec):
        f.write_text(json.dumps(rec))
        return OW.c_steve_sizes(NOW, f)[OW.STEVE_SIZE_KEY]
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 60))
    small = {"game": "Steve3", "private_gb": 3.5, "act": None}
    r = size({"at": at, "limit_gb": 16, "games": [small, {"game": "Steve1", "private_gb": 23.9, "act": "held", "holder": "BENCH"}]})
    check("a held game at 23.9 GB reads 23.9, MEASURED, named", r["m"] == "MEASURED" and r["v"] == 23.9 and "Steve1" in r["x"]["said"], r)
    rule = [t for t in json.load(open(HERE.parent / "rimflow/fixtures/settings/Utils/ops_watch_rules.json"))["targets"] if t["key"] == OW.STEVE_SIZE_KEY]
    check("one alarm rule: 23.9 GB crosses it, a normal game (3.8 GB) does not", len(rule) == 1 and rule[0]["alarm"]
          and rule[0]["op"] == ">" and 3.8 < rule[0]["value"] < 23.9, rule)
    r = size({"at": at, "games": [small, {"game": "Steve1", "private_gb": 23.9, "act": "stopped"}]})
    check("a game the look stopped is not counted", r["v"] == 3.5, r)
    r = size({"at": at, "games": []})
    check("a look that found no game up reads 0, MEASURED", r["m"] == "MEASURED" and r["v"] == 0, r)
    r = size({"at": at, "error": "exit 2: BLIND"})
    check("a failed look is UNMEASURED with its cause, never 0", r["m"] == "UNMEASURED" and "BLIND" in r["why"], r)
    r = size({"at": "2026-12-11T13:00:00Z", "games": [small]})
    check("an hour-old look is UNMEASURED", r["m"] == "UNMEASURED" and "60 min old" in r["why"], r)
    f.unlink()
    check("no look file is UNMEASURED", OW.c_steve_sizes(NOW, f)[OW.STEVE_SIZE_KEY]["m"] == "UNMEASURED")

# ---- the probe: one ssh, both games, framed output parsed back per game
calls = []


class Done:
    def __init__(self, out, rc=0):
        self.stdout, self.stderr, self.returncode = out, "", rc


def fake_run(argv, **kw):
    calls.append((argv, kw))
    return Done("".join("hold-start %s\n%s\nhold-end\n" % (g, held(9.0) if g == A else FREE) for g in OW.STEVE_HOLD_GAMES) + "hold-start queue\n%s\nhold-end\n" % queue(b=[1.0]))


got = OW.steve_hold_probe(run=fake_run, deadline=None)
check("probe: one ssh reads both games' locks through host_guard status --json",
      len(calls) == 1 and calls[0][0][0] == "ssh" and calls[0][0][-1].count("host_guard.py status --json") == len(OW.STEVE_HOLD_GAMES)
      and "RM_GAME_INSTANCE=b" in calls[0][0][-1] and "RM_GAME_INSTANCE=c" in calls[0][0][-1], calls)
check("probe: each game's output comes back under its own name", json.loads(got[A])["state"] == "HELD"
      and json.loads(got[B])["state"] == "FREE" and json.loads(got[C])["state"] == "FREE", got)
check("probe: the same ssh reads the Steve queues through game_lock.py query all --json, framed as queue",
      "game_lock.py query all --json" in calls[0][0][-1] and "hold-start queue" in calls[0][0][-1]
      and abs(OW.c_steve_waits(NOW, got)[OW.STEVE_WAIT_KEY]["v"] - 60) < 0.2,
      (calls, got.get("queue")))
check("probe: its ssh is bounded", 0 < calls[0][1]["timeout"] <= OW.STEVE_HOLD_MAX_S, calls[0][1])
calls.clear()
check("probe: a beat with less room than STEVE_HOLD_MIN_S runs no ssh and gives None",
      OW.steve_hold_probe(run=fake_run, deadline=time.time() + 1.0) is None and not calls, calls)


def slow_run(argv, **kw):
    raise OW.subprocess.TimeoutExpired(argv, kw.get("timeout"))


check("probe: a hung ssh comes back as its cause (a string), not an exception",
      "timed out" in OW.steve_hold_probe(run=slow_run, deadline=None))
check("probe: an ssh failure with no frames names its exit code",
      "rc 255" in OW.steve_hold_probe(run=lambda a, **k: Done("", 255), deadline=None))

# ---- the lock's own status carries acquired, so the far reading can age it
import driver_lock  # noqa: E402

lk = Path(tempfile.mkdtemp(prefix="steve_hold_lock_")) / "driver.lock"
res = driver_lock.acquire(str(lk), "BENCH", "selftest hold", identity=driver_lock.my_identity())
st = driver_lock.status(str(lk))
check("driver_lock.status of a held lock carries its acquired time", res.get("ok", True) and st.get("state") == "HELD"
      and OW.epoch(st.get("acquired")) is not None, (res, st))

print("RESULT: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
sys.exit(1 if FAILS else 0)
