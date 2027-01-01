#!/usr/bin/env python3
"""selftest_hold_time.py - the promises of design/specs/2026-12-23-hold-past-its-time/boundary.md, one test each.

The locks are throwaway files, the holder and the waiter are real processes, and no game or bridge is reached. The machine
is Guardian for this test, whose third game (Steve3, port 5176) is no game of the machine that runs it.
"""
import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

TMP = tempfile.mkdtemp(prefix="st_hold_time_")
HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _k in list(os.environ):
    if _k.startswith(("RM_GAME", "RM_HOST_GUARD", "RIMFLOW_", "GABP", "RM_CONTROL", "RIMBRIDGE_")) or _k in (
            "RM_DRIVER_PID", "RM_ROLE_UNIT", "RM_ATTEMPT_ID"):
        os.environ.pop(_k)
os.makedirs(os.path.join(TMP, "ledger", "items"))
os.environ.update(RM_HOST="stevedesktop", RM_INSTANCES_ROOT=os.path.join(TMP, "instances"), RM_GAME_INSTANCES="c",
                  RIMFLOW_LEDGER=os.path.join(TMP, "ledger"), RM_CONTROL_DB=os.path.join(TMP, "control.db"), RIMFLOW_SEAT="BENCH")
for _p in (UTILS, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import driver_lock as DL         # noqa: E402

LOCK = os.path.join(TMP, "instances", "c", "DRIVER_LOCK.json")
FAILS, PROCS = [], []


def check(cond, msg, detail=""):
    print(("ok   " if cond else "FAIL ") + msg + ("" if cond else "  %s" % (detail,))[:900])
    if not cond:
        FAILS.append(msg)


def someone():
    p = subprocess.Popen(["sleep", "600"])
    PROCS.append(p)
    return p.pid


def gl(*args, pid):
    p = subprocess.run([sys.executable, os.path.join(HERE, "game_lock.py"), *args], capture_output=True, text=True,
                       env=dict(os.environ, RM_DRIVER_PID=str(pid)))
    return p.returncode, p.stdout, p.stderr


def client(pid):
    """One bridge call of the process `pid` -> what the client said on stderr (the port answers nobody here)."""
    p = subprocess.run([sys.executable, os.path.join(UTILS, "rimbridge_client.py"), "--port", "5176", "--token", "x", "--call",
                        "rimworld/get_game_info"], capture_output=True, text=True,
                       env=dict(os.environ, RM_DRIVER_PID=str(pid), RM_GAME_INSTANCE="c"))
    return p.stderr


def held(purpose, ago_min):
    """Steve3 held for `purpose` since `ago_min` minutes ago -> the holder's pid."""
    shutil.rmtree(os.path.dirname(LOCK), True)
    os.makedirs(os.path.dirname(LOCK))
    pid = someone()
    rc, out, err = gl("claim", "Steve3", "--for", purpose, "--despite-old-companion", "a selftest", pid=pid)
    check(rc == 0, "Steve3 is claimed for %r" % purpose, out + err)
    with open(LOCK, encoding="utf-8") as f:
        cur = json.load(f)
    cur["acquired"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - ago_min * 60))
    with open(LOCK, "w", encoding="utf-8") as f:
        json.dump(cur, f)
    return pid


def waiter():
    """A real `game_lock.py wait` of another run -> (its process, the file of what it says)."""
    said = open(os.path.join(TMP, "wait.txt"), "w+", encoding="utf-8")
    p = subprocess.Popen([sys.executable, os.path.join(HERE, "game_lock.py"), "wait", "Steve3", "--for", "the next run's bars"],
                         stdout=said, stderr=said, env=dict(os.environ, RM_DRIVER_PID=str(someone())))
    PROCS.append(p)
    end = time.time() + 20
    while "QUEUED for" not in open(said.name, encoding="utf-8").read() and time.time() < end:
        time.sleep(0.05)
    return p, said.name


def t_the_asked_time_is_read_from_the_claims_words():
    for words, want in (("bars 1 to 13 (about 50 min)", 50), ("a 5 min load, then bars, 40 minutes", 40), ("walk copy, 2 h", 120),
                        ("1 h 30 min of bars", 90), ("1.5 hours", 90), ("30-40 min", 40), ("bars 1-13 of 0.3.11", None),
                        ("a day and a half of play", None), ("", None),
                        ("his walk [with the owner: give me 10 minutes]", None)):
        check(DL.asked_min({"purpose": words}) == want, "%r asks for %s" % (words, want), DL.asked_min({"purpose": words}))


def t_a_hold_past_its_asked_time_says_by_how_much():
    held("bars (about 50 min)", 85.2)
    other = someone()
    for verb in (("query", "Steve3"), ("query", "all")):
        out = gl(*verb, pid=other)[1]
        check("35 min over the 50 min it asked for" in out, " ".join(verb) + " says it", out)
    out = gl("claim", "Steve3", "--for", "x", pid=other)[1]
    check("35 min over the 50 min it asked for" in out, "a refused claim says it", out)
    p, said = waiter()
    p.terminate()
    p.wait()
    text = open(said, encoding="utf-8").read()
    check("35 min over the 50 min it asked for" in text, "the view of the queue says it", text)
    d = json.loads(gl("query", "Steve3", "--json", pid=other)[1])
    check((d.get("asked_min"), d.get("over_min")) == (50, 35), "--json has both numbers", d)
    held("bars (about 50 min)", 20.2)
    out = gl("query", "Steve3", pid=other)[1]
    check("29 min left of the 50 min it asked for" in out and "over" not in out, "a hold within its time says what is left", out)


def t_a_hold_that_named_no_time_says_so():
    pid = held("bars 1 to 13", 300)
    out = gl("query", "Steve3", pid=someone())[1]
    check("no time named" in out and "left" not in out and "over" not in out, "query says no time named", out)
    check("YOUR HOLD IS" not in gl("query", "Steve3", pid=pid)[2], "and its holder is told nothing")
    other = someone()
    views = {"query": out, "query all": gl("query", "all", pid=other)[1],
             "a refused claim": gl("claim", "Steve3", "--for", "x", pid=other)[1]}
    p, said = waiter()
    p.terminate()
    p.wait()
    with open(said, encoding="utf-8") as f:
        views["the view of the queue"] = f.read()
    for name, text in views.items():
        rows = [ln.strip() for ln in text.splitlines() if "bars 1 to 13" in ln]
        check(bool(rows) and all("no time named" in ln for ln in rows), name + " says no time named", text)
        check(bool(rows) and not any(re.search(r"\b(left|over|on time|within)\b", ln, re.I) for ln in rows),
              name + " does not say that the hold is on time or over it", text)


def t_the_holder_is_told_at_its_next_use_of_the_lock_and_of_the_bridge():
    pid = held("bars (about 50 min)", 85.2)
    p, _said = waiter()
    want = ("35 min OVER the 50 min", "1 run waits for it", "the next run's bars", "release Steve3", "more-time Steve3 --min")
    for verb in (("query", "Steve3"), ("query", "all"), ("mine", "Steve3"), ("claim", "Steve3", "--for", "again")):
        err = gl(*verb, pid=pid)[2]
        check(all(w in err for w in want), "%s tells the holder" % " ".join(verb[:2]), err)
    err = client(pid)
    check(all(w in err for w in want), "the bridge client tells the holder", err)
    check("YOUR HOLD IS" not in client(pid), "its next call within 10 minutes does not repeat it")
    os.utime(LOCK + ".told", (time.time() - 700,) * 2)
    check("YOUR HOLD IS" in client(pid), "a call after 10 minutes says it again")
    os.remove(LOCK + ".told")
    other = someone()
    check("YOUR HOLD IS" not in gl("query", "Steve3", pid=other)[2] + client(other), "another run is not told that the hold is its own")
    check(len(os.listdir(LOCK + ".queue")) == 1, "the waiter keeps its place through all of it", os.listdir(LOCK + ".queue"))
    p.terminate()
    p.wait()


def t_the_holder_states_a_new_time():
    pid = held("bars (about 50 min)", 85.2)
    rc, out, err = gl("more-time", "Steve3", "--min", "30", "--why", "two bars are left", pid=someone())
    check(rc == 75 and "35 min over" in gl("query", "Steve3", pid=pid)[1], "another run's more-time is refused", (rc, out, err))
    rc, out, err = gl("more-time", "Steve3", "--min", "30", "--why", "two bars are left", pid=pid)
    q = gl("query", "Steve3", pid=pid)
    check(rc == 0 and "left of the 115 min it asked for" in q[1] and "OVER" not in q[2], "the new time counts from now", (rc, out, err, q))
    check(gl("release", "Steve3", pid=pid)[0] == 0, "it is released")
    with open(LOCK + DL.HISTORY_SUFFIX, encoding="utf-8") as f:
        row = json.loads(f.read().splitlines()[-1])
    check((row["event"], row.get("asked_min")) == ("release", 115), "the history has the time that was asked for last", row)


def t_a_hold_over_its_time_is_never_ended_or_taken():
    pid = held("bars (about 5 min)", 600)
    rc, out, _err = gl("claim", "Steve3", "--for", "x", pid=someone())
    with open(LOCK, encoding="utf-8") as f:
        check(rc == 75 and json.load(f)["identity"]["pid"] == pid, "another run's claim is refused and the hold stands", (rc, out))
    check(gl("mine", "Steve3", pid=pid)[0] == 0, "the holder drives the game as before")


def main():
    try:
        for f in (t_the_asked_time_is_read_from_the_claims_words,
                  t_a_hold_past_its_asked_time_says_by_how_much,
                  t_a_hold_that_named_no_time_says_so,
                  t_the_holder_is_told_at_its_next_use_of_the_lock_and_of_the_bridge,
                  t_the_holder_states_a_new_time,
                  t_a_hold_over_its_time_is_never_ended_or_taken):
            print("== " + f.__name__[2:], flush=True)
            try:
                f()
            except Exception as e:      # noqa: BLE001
                check(False, f.__name__, "%s: %s" % (type(e).__name__, e))
    finally:
        for p in PROCS:
            if p.poll() is None:
                p.kill()
            p.wait()
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    atexit.register(shutil.rmtree, TMP, True)
    sys.exit(main())
