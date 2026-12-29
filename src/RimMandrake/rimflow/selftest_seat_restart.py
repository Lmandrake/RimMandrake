#!/usr/bin/env python3
"""selftest_seat_restart.py — the fresh-window-per-ticket restart (seat_restart.py, wired into dispatcher.py).

FOUNDRY_CONTEXT_BUILD_FRESH_PER_TICKET. Every case runs on SIMULATED windows in a temp dir: no real Claude process is
killed or launched, nothing outside the temp dir is written. Covered:
  off by default        the schedule key `seat_restart` disabled -> nothing is decided, a request is left alone
  helper alive          a request is HELD while any helper of the window is alive (its subagent transcript is not
                        ended); a stale one holds too and alarms; the seat-side `request` refuses outright
  bridge / game hold    game a's lock or this shell's driver lock held by the seat, an unreadable bridge, or a transitional
                        game event by the seat -> HELD, never killed
  grace cancel          new input in the window's transcript after the request -> cancelled, never killed
  relaunch argv         the in-tile relaunch line is the WT profile's own LAUNCH + a first prompt: --remote-control and
                        --name carry 'AGENT <SEAT>'; the fallback is launch_fleet.ps1 narrowed to -Seats <SEAT>
  doorbell re-armed     verified only when armed/<SEAT>.json names the NEW session; otherwise failed + alarm
plus: kill only after sessions/<pid>.json names the session, dry-run never kills, busy -> failed, the backstop
threshold, the in-tile claim fires once per kill, and the Dispatcher neither rings nor 'recovers' a seat mid-restart.
"""
import inspect
import json
import time
import subprocess
import os
import sys
import shutil
import tempfile
from unittest.mock import patch
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_seat_restart_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["TESTQ_QUEUE"] = os.path.join(TMP, "testq")
os.environ["RM_SEAT_LOG_DIR"] = os.path.join(TMP, "seat_log")
os.environ["SEAT_RESTART_NO_TICK"] = "1"
# The wake reads the ledger (model.read) and folds it: bound to an empty ledger of the test's own, so no case reads the real
# 69 MB ledger (39 folds of it were 78 of the test's 153 s on Monolith, 2026-12-24) and no case depends on its content.
os.makedirs(os.path.join(TMP, "ledger", "events"), exist_ok=True)
open(os.path.join(TMP, "ledger", "events.jsonl"), "a").close()
os.environ["RIMFLOW_LEDGER"] = os.path.join(TMP, "ledger", "events.jsonl")
# hermetic on any machine: a launch argv needs a Fable id (role_launch.launch_model), and SteveDesktop's settings carry
# none (2026-11-24: the test crashed there before any verdict). The id is a fixture; no check reads its value.
os.environ.setdefault("ANTHROPIC_DEFAULT_FABLE_MODEL", "claude-fable-selftest")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
import dispatcher as D  # noqa: E402
import schedule_fixture as SF  # noqa: E402
import seat_restart as SR  # noqa: E402

# A simulated window has no Windows Terminal window to read: its input box is empty. selftest_unsent_draft.py holds the
# cases of a box with text; this stand-in also serves each test that imports this module.
SR.read_draft = lambda cfg, pid: dict(SR.SD.EMPTY)
SR.SD.typed_at = lambda pid: None

FAILS = []
CLONE = os.path.join(TMP, "foundry")
T0 = 1_000_000.0


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def t_dispatcher_ticks_use_wall_clock_slots():
    calls = []

    def record(argv, **kw):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0)

    with patch.object(SR.subprocess, "run", record):
        for value in ("1", "yes"):
            with patch.dict(os.environ, SEAT_RESTART_NO_TICK=value):
                SR._tick_soon(1)
            check(not calls, "dispatcher-ticks-use-wall-clock-slots: SEAT_RESTART_NO_TICK=%s issues no commands" % value)
            calls.clear()
        with patch.dict(os.environ, SEAT_RESTART_NO_TICK=""), patch.object(SR.time, "time", return_value=T0 + 0.5) as now:
            SR._tick_soon(1, 31)
            rearm_at = len(calls)
            now.return_value += 5
            SR._tick_soon(1, 31)

    launches = [(i, argv) for i, argv in enumerate(calls) if argv[0] == "systemd-run"]
    expected = ["--on-calendar=" + time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(T0 + offset))
                for offset in (2, 32, 7, 37)]
    check(len(launches) == 4 and all(due in argv and not any(x.startswith("--on-active") for x in argv)
                                    for due, (_, argv) in zip(expected, launches)),
          "dispatcher-ticks-use-wall-clock-slots: every arm uses its absolute wall-clock due time")
    units = [[x for x in argv if x.startswith("--unit=")] for _, argv in launches]
    check(units == [["--unit=rm-dispatcher-soon-%d" % delay] for delay in (1, 31, 1, 31)],
          "dispatcher-ticks-use-wall-clock-slots: rearming reuses the fixed unit for that delay")
    for delay in (1, 31):
        unit = "rm-dispatcher-soon-%d" % delay
        stop = ["systemctl", "--user", "stop", unit + ".timer", unit + ".service"]
        rearm = [i for i, argv in launches if i >= rearm_at and "--unit=" + unit in argv]
        check(len(rearm) == 1 and stop in calls[rearm_at:rearm[0]],
              "dispatcher-ticks-use-wall-clock-slots: rearming delay %d stops its timer and helper first" % delay)
    check(len(launches) == 4 and all(argv[-4:] == ["systemctl", "--user", "start", "rm-dispatcher.service"]
                                    and "--collect" in argv and "--timer-property=AccuracySec=1s" in argv
                                    and "--timer-property=RemainAfterElapse=no" in argv
                                    for _, argv in launches),
          "dispatcher-ticks-use-wall-clock-slots: the one-shot starts the Dispatcher and unloads after elapse")


def sched(enabled=True, **seat_kw):
    seat = {"session_name": "AGENT FOUNDRY", "clone": CLONE, "model": "sonnet", "backstop": True}
    seat.update(seat_kw)
    s = {"seats": {"FOUNDRY": {"enabled": True, "wake": True, "recover_dead": True, "session_name": "AGENT FOUNDRY",
                               "clone": CLONE, "model": "sonnet"}},
         "seat_restart": {"enabled": enabled, "seats": {"FOUNDRY": seat}},
         "ledger_notes": False, "publish": False}
    p = os.path.join(TMP, "sched.json")
    with open(p, "w") as f:
        json.dump(SF.fill(s), f)
    return D.load_schedule(p)


def sess(sid="sid-old", status="idle", pid=4242, name="AGENT FOUNDRY"):
    return {"name": name, "status": status, "sessionId": sid, "pid": pid, "kind": "interactive", "cwd": CLONE,
            "procStart": "77"}


def _no_presence():
    raise AssertionError("seat_restart read the owner's presence (owner 2026-10-30: never)")


def obs(sessions=None, request=None, tx=None, helpers=(), bridge=None, game=None, armed=None, intile=None,
        paused=None, killed=None, work=(), human_since=(), cursor=(), last_human=(None, None, None, 0)):
    """One tick's reading. Defaults: the window idle and quiet (ended its turn long ago), nothing held."""
    tx = dict({"last_kind": "assistant_end", "last_at": T0 - 600, "last_user_at": T0 - 900, "ctx_tokens": 50_000},
              **(tx or {}))
    if "size" not in tx and last_human:  # the size reading ends where the last_human read did unless a test says not
        tx["size"] = last_human[3]
    return {"paused": paused,
            "owner": _no_presence,      # owner 2026-10-30: never read; calling it fails the tick
            "agents": {"state": "MEASURED", "sessions": [sess()] if sessions is None else sessions},
            "seat_restart": {"request": lambda seat: request,
                        "tx": lambda seat, s: tx,
                        "helpers": lambda seat, s: None if helpers is None else list(helpers),
                        "killed": lambda seat: killed,
                        "start": lambda pid: 77,
                        "bridge": lambda seat: bridge or {"state": "MEASURED", "holders": []},
                        "game": lambda seat: game,
                        "armed": lambda seat: armed,
                        "intile": lambda seat, killed_at: intile,
                        "work": lambda seat, since: None if work is None else list(work),
                        "human_since": lambda seat, s, off, after: None if human_since is None else list(human_since),
                        "cursor": lambda seat, s, rs: None if cursor is None else (clean_scan() if cursor == () else cursor),
                        "last_human": lambda seat, s: last_human}}


def clean_scan(**kw):
    """A full cursor read that found nothing: no input, every record parsed, a fixed size (no growth)."""
    return dict({"human": [], "inputs": [], "last_at": None, "size": 100, "malformed": None, "torn": None}, **kw)


def req(ts=T0, sid="sid-old", pid=4242):
    return {"seat": "FOUNDRY", "pid": pid, "session_id": sid, "ticket": "SOME_TICKET_DONE", "reason": "closed", "ts": ts,
            "start": 77}


def fresh():
    return {"seats": {}, "wakes": [], "recovers": [], "alarms": {}}


def run(sch, st, o, now, apply=True):
    acts = []

    def act(**kw):
        kw.setdefault("at", D.iso(now))
        acts.append(kw)
    SR.decide(sch, st, o, now, apply, act)
    return acts


def dos(acts):
    return [a["do"] for a in acts]


def plain(acts):
    """dos() without the one Conductor-log line every restart's first hold writes (_held_tell)."""
    return [a["do"] for a in acts if not str(a.get("kind") or "").endswith(":held_first")]


def state(st):
    return (st.get("seat_restart") or {}).get("FOUNDRY", {}).get("state")


def to_claim(sch, st, o, apply=True):
    """Request at T0, then a tick after the grace window: -> the actions of that second tick."""
    run(sch, st, o, T0 + 1, apply)
    return run(sch, st, o, T0 + SR.DEFAULTS["grace_s"] + 5, apply)


# ---------------------------------------------------------------------------------------------------------------------

def test_off_by_default():
    with open(FIXTURE_ROOT / "rimflow/dispatcher_schedule.json") as f:
        real = json.load(f)
    sr = real.get("seat_restart") or {}
    # Owner 2026-10-28 ("Less cautioun, more progress?") took it live after the dry request was taken, held and
    # cancelled on new input: the shipped schedule is now enabled and wet, or switched off.
    check(sr.get("enabled") is False or (sr.get("enabled") is True and sr.get("dry") in (False, None)),
          "the shipped schedule has seat_restart present and either enabled:false or enabled live (dry off)")
    sch, st = sched(enabled=False), fresh()
    acts = run(sch, st, obs(request=req()), T0 + 500)
    check(acts == [] and not st.get("seat_restart"), "disabled: a request decides nothing (%s)" % dos(acts))


def test_grace_then_kill():
    sch, st = sched(), fresh()
    a1 = run(sch, st, obs(request=req()), T0 + 1)
    check(state(st) == "pending" and "restart_kill" not in dos(a1), "inside grace: pending, no kill (%s)" % dos(a1))
    check("restart_request" in dos(a1), "the taken request is journalled and consumed (%s)" % dos(a1))
    a2 = run(sch, st, obs(request=None), T0 + SR.DEFAULTS["grace_s"] + 5)
    k = [a for a in a2 if a["do"] == "restart_kill"]
    check(len(k) == 1 and k[0]["pid"] == 4242 and k[0]["session_id"] == "sid-old" and state(st) == "claimed",
          "after grace, quiet, nothing held: one restart_kill of the request's pid/session (%s)" % dos(a2))


def test_grace_cancel_on_new_input():
    sch, st = sched(), fresh()
    run(sch, st, obs(request=req()), T0 + 1)
    a = run(sch, st, obs(tx={"last_user_at": T0 + 30, "last_kind": "assistant_end", "last_at": T0 + 60}),
            T0 + SR.DEFAULTS["grace_s"] + 5)
    check(state(st) == "cancelled" and "restart_kill" not in dos(a) and "restart_cancel" in dos(a),
          "input after the request -> cancelled, never killed (%s)" % dos(a))
    st2 = fresh()
    run(sch, st2, obs(request=req()), T0 + 1)
    run(sch, st2, obs(sessions=[sess(sid="sid-other")]), T0 + 2)
    check((st2["seat_restart"]["FOUNDRY"]["state"]) == "cancelled", "the window's session changed under the request -> cancelled")
    st3 = fresh()
    a3 = run(sch, st3, obs(request=req(sid="sid-stale")), T0 + 1)
    check(state(st3) == "cancelled" and "restart_kill" not in dos(a3),
          "a request naming another session than the live one is cancelled at once")


def test_helper_alive_holds():
    sch, st = sched(), fresh()
    live = [{"id": "agent-a1", "alive": True, "last_at": T0 + 100}]
    a = to_claim(sch, st, obs(request=req(), helpers=live))
    check("restart_kill" not in dos(a) and "restart_hold" in dos(a) and state(st) == "pending",
          "a live helper holds the restart (%s)" % dos(a))
    check(any("helper" in (x.get("why") or "") for x in a if x["do"] == "restart_hold"), "the hold names the helper")
    a = run(sch, st, obs(helpers=[{"id": "agent-a1", "alive": False, "last_at": T0 + 100}]), T0 + 400)
    check("restart_kill" in dos(a), "the helper ended -> the kill goes ahead (%s)" % dos(a))
    st2 = fresh()
    stale = [{"id": "agent-old", "alive": True, "last_at": T0 - 2 * SR.DEFAULTS["helper_stale_s"]}]
    a2 = to_claim(sch, st2, obs(request=req(), helpers=stale))
    check("restart_kill" not in dos(a2) and any(x["do"] == "alarm" for x in a2),
          "a STALE live-looking helper still holds, and alarms (never read as dead) (%s)" % dos(a2))


def test_request_gate_is_identity_only():
    ok, why = SR.check_request("FOUNDRY", {"pid": 4242, "sessionId": "sid-old", "name": "AGENT FOUNDRY"},
                               [{"id": "agent-a1", "alive": True, "last_at": T0}])
    check(ok, "a live helper never refuses a request: only the kill waits (%s)" % why)
    ok, why = SR.check_request("FOUNDRY", {"pid": 4242, "sessionId": "sid-old", "name": "AGENT FOUNDRY"}, [])
    check(ok, "no helper -> request allowed (%s)" % why)
    ok, why = SR.check_request("FOUNDRY", {"pid": 4242, "sessionId": "sid-old", "name": "AGENT BENCH"}, [])
    check(not ok, "a window whose session name is not the seat's cannot request the seat's restart")
    # CONDUCTOR_RCNAME_RENAME_DISPATCHER_ALIAS: seat BENCH answers to CONDUCTOR and its pre-rename alias AGENT BENCH
    for n in ("CONDUCTOR", "CONDUCTOR \u25b6 ITEM_X", "AGENT BENCH", "AGENT BENCH \u25b6 ITEM_X"):
        ok, why = SR.check_request("BENCH", {"pid": 4242, "sessionId": "sid-old", "name": n}, [])
        check(ok, "BENCH's window named %r may request its restart (%s)" % (n, why))
    for n in ("AGENT CONDUCTOR", "CONDUCTORX", "AGENT FOUNDRY"):
        ok, why = SR.check_request("BENCH", {"pid": 4242, "sessionId": "sid-old", "name": n}, [])
        check(not ok, "a window named %r cannot request BENCH's restart (%s)" % (n, why))
    cfg = SR.config({"seats": {"BENCH": {"session_name": "CONDUCTOR", "session_aliases": ["AGENT BENCH"],
                                            "clone": "/c"}},
                        "seat_restart": {"enabled": True, "seats": {"BENCH": {}}}})["BENCH"]
    check(cfg["session_name"] == "CONDUCTOR" and cfg.get("session_aliases") == ["AGENT BENCH"],
          "seat_restart's cfg carries the schedule's session_aliases")
    argv = SR.relaunch_argv("BENCH", cfg)
    check(argv[argv.index("--name") + 1] == "CONDUCTOR" == argv[argv.index("--remote-control") + 1],
          "a BENCH relaunch takes the NEW name, never the alias")


def test_unpublished_shard_is_named():
    """V3_CUTOVER_MIGRATE_BENCH_LANE_TO_FOUNDRY: a close-out must not end with the seat's shard only in the clone."""
    root = tempfile.mkdtemp(prefix="unpub_", dir=TMP)
    origin, clone = os.path.join(root, "o.git"), os.path.join(root, "c")
    g = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
                                  + list(a), cwd=clone, capture_output=True, text=True)
    subprocess.run(["git", "init", "-q", "--bare", origin], capture_output=True)
    subprocess.run(["git", "clone", "-q", origin, clone], capture_output=True)
    shard = os.path.join(clone, "infrastructure", "state", "ledger", "events", "FOUNDRY.jsonl")
    os.makedirs(os.path.dirname(shard))
    open(shard, "w").write('{"a":1}\n')
    g("checkout", "-q", "-b", "main")
    g("add", "--", shard); g("commit", "-q", "-m", "x", "--", shard); g("push", "-q", "origin", "HEAD:main")
    g("fetch", "-q", "origin")
    check(SR.unpublished_shard("FOUNDRY", clone) is None, "a pushed, clean shard is published")
    open(shard, "a").write('{"a":2}\n')
    why = SR.unpublished_shard("FOUNDRY", clone)
    check(why is not None and "uncommitted" in why, "uncommitted shard lines are named (%s)" % why)
    g("commit", "-q", "-m", "y", "--", shard)
    why = SR.unpublished_shard("FOUNDRY", clone)
    check(why is not None and "not pushed" in why, "a committed but unpushed shard is named (%s)" % why)
    check(SR.unpublished_shard("BENCH", clone) is None, "another seat's shard is not this seat's concern")
    why = SR.unpublished_shard("FOUNDRY", os.path.join(root, "not_a_clone"))
    check(why is not None and why.startswith("UNMEASURED"), "a place git cannot read is UNMEASURED, never clean (%s)" % why)


def test_bridge_and_game_hold():
    sch = sched()
    for label, o in (
            ("shared bridge held by the seat", obs(request=req(), bridge={"state": "MEASURED", "holders": ["FOUNDRY"]})),
            ("bridge unreadable", obs(request=req(), bridge={"state": "UNMEASURED", "holders": [], "why": "x"})),
            ("game LOADING by the seat", obs(request=req(), game={"state": "LOADING", "at": T0 - 60})),
            ("PAUSE", obs(request=req(), paused="owner paused")),
            ("window busy", obs(request=req(), sessions=[sess(status="busy")]))):
        st = fresh()
        a = to_claim(sch, st, o)
        check("restart_kill" not in dos(a) and state(st) == "pending", "%s -> held, not killed (%s)" % (label, dos(a)))
    st = fresh()
    a = to_claim(sch, st, obs(request=req(), bridge={"state": "MEASURED", "holders": ["BENCH"]},
                              game={"state": "UP", "at": T0 - 60}))
    check("restart_kill" in dos(a), "bridge held by ANOTHER seat and a settled game -> not this seat's hold")
    st = fresh()
    st["seats"]["FOUNDRY"] = {"ring": {"ring_id": "r1", "rung_at": T0, "rung_iso": D.iso(T0), "attempt": 1}}
    a = to_claim(sch, st, obs(request=req()))
    check("restart_kill" not in dos(a), "a doorbell ring in flight holds the restart")


def test_busy_fails():
    sch, st = sched(), fresh()
    o = obs(request=req(), tx={"last_kind": "assistant_tool", "last_at": T0 + 100})
    run(sch, st, o, T0 + 1)
    for i in range(SR.DEFAULTS["busy_ticks"]):
        a = run(sch, st, o, T0 + SR.DEFAULTS["grace_s"] + 5 + 120 * i)
    check(state(st) == "failed" and "restart_kill" not in dos(a) and any(x["do"] == "alarm" for x in a),
          "never quiet for %d ticks -> failed: busy + alarm (%s)" % (SR.DEFAULTS["busy_ticks"], dos(a)))


def test_relaunch_argv():
    sch = sched()
    cfg = SR.config(sch)["FOUNDRY"]
    argv = SR.relaunch_argv("FOUNDRY", cfg)
    rc = argv.index("--remote-control")
    check(argv[rc + 1] == "AGENT FOUNDRY" and argv[argv.index("--name") + 1] == "AGENT FOUNDRY",
          "relaunch argv carries --remote-control 'AGENT FOUNDRY' and --name 'AGENT FOUNDRY' (%s)" % argv)
    check("--resume" not in argv and "--bg" not in argv and "-p" not in argv and "/login" not in " ".join(argv),
          "a FRESH interactive window: no --resume, no --bg, no -p, no /login")
    check("seat_restart.py wake --seat FOUNDRY" in argv[-1], "the first prompt runs the wake read (%s)" % argv[-1])
    import install_wt_seat_profiles as W
    launch = W.LAUNCH.format(script=W.BOUNDED.format(home=CLONE), label="AGENT_FOUNDRY", model="sonnet",
                             effort=W.EF.level("sonnet"))
    launch = [x.replace("'AGENT_FOUNDRY'", "AGENT FOUNDRY") for x in launch.split()]
    check(argv[:-1] == launch, "relaunch argv is the WT profile's own LAUNCH line + the prompt (%s vs %s)"
          % (argv[:-1], launch))
    fb = SR.fallback_argv("FOUNDRY", {"relaunch": "powershell.exe -NoProfile -Command \"& 'X\\launch_fleet.ps1' "
                                                  "-Seats SERVER,HESTIA,EMERGENCY,FOUNDRY,BENCH\""})
    check(fb is not None and "-Seats FOUNDRY" in " ".join(fb) and "BENCH" not in " ".join(fb),
          "fallback narrows the fleet relaunch to -Seats FOUNDRY (%s)" % fb)


def test_kill_execute_and_dry():
    sch = sched()
    calls = []
    fx = {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "AGENT FOUNDRY", "status": "idle"},
          "kill": lambda pid, start=None: calls.append(("kill", pid)) or "SIGTERM",
          "write_killed": lambda seat, rec: calls.append(("killed", seat, rec)),
          "recheck": lambda *a: [], "start": lambda pid: 77}
    st = fresh()
    a = [x for x in to_claim(sch, st, obs(request=req())) if x["do"] == "restart_kill"][0]
    res = SR.execute(a, sch, st, False, T0 + 200, fx)
    check(calls == [] and state(st) == "dry" and "DRY" in res.upper(), "dry run: nothing killed (%s, %s)" % (calls, res))
    st = fresh()
    a = [x for x in to_claim(sch, st, obs(request=req())) if x["do"] == "restart_kill"][0]
    bad = dict(fx, session_file=lambda pid: {"pid": pid, "sessionId": "sid-OTHER", "name": "AGENT FOUNDRY"})
    res = SR.execute(a, sch, st, True, T0 + 200, bad)
    check(calls == [] and state(st) == "failed", "sessions/<pid>.json names another session -> no kill (%s)" % res)
    st = fresh()
    a = [x for x in to_claim(sch, st, obs(request=req())) if x["do"] == "restart_kill"][0]
    reads = iter(["sid-old"])
    swap = dict(fx, session_file=lambda pid: {"pid": pid, "sessionId": next(reads, "sid-swapped"), "name": "AGENT FOUNDRY",
                                              "status": "idle"})
    SR.execute(a, sch, st, True, T0 + 200, swap)
    check(("kill", 4242) not in calls, "a session swapped under the pid at the final fence is not killed")
    calls.clear()
    st = fresh()
    a = [x for x in to_claim(sch, st, obs(request=req())) if x["do"] == "restart_kill"][0]
    res = SR.execute(a, sch, st, True, T0 + 200, fx)
    check(("kill", 4242) in calls and state(st) == "killed", "apply: the confirmed pid is killed (%s)" % res)
    rec = [c for c in calls if c[0] == "killed"][0][2]
    check("--remote-control" in rec["argv"] and rec["old_pid"] == 4242, "the killed record hands the tile its argv")


def killed_state(st, at=T0 + 200):
    st["seat_restart"] = {"FOUNDRY": {"state": "killed", "session_id": "sid-old", "pid": 4242, "killed_at": at,
                                 "ts": T0, "source": "request", "ticket": "SOME_TICKET_DONE"}}
    return st


def test_verify_and_rearm():
    sch = sched()
    st = killed_state(fresh())
    a = run(sch, st, obs(sessions=[]), T0 + 210)
    check(state(st) == "killed" and not [x for x in a if x["do"] in ("alarm", "restart_fallback")],
          "just killed, no window yet: wait")
    a = run(sch, st, obs(sessions=[sess(sid="sid-new", pid=5555)], intile={"at": T0 + 205}), T0 + 230)
    check(state(st) == "relaunched" and st["seat_restart"]["FOUNDRY"]["new_session"] == "sid-new",
          "a new session with the seat's name -> relaunched (%s)" % dos(a))
    a = run(sch, st, obs(sessions=[sess(sid="sid-new", pid=5555)], armed={"session_id": "sid-old", "pid": 4242}),
            T0 + 260)
    check(state(st) == "relaunched", "the OLD session's armed file is not a re-arm")
    a = run(sch, st, obs(sessions=[sess(sid="sid-new", pid=5555)], armed={"session_id": "sid-new", "pid": 5555}),
            T0 + 300)
    check(state(st) == "verified" and "restart_verified" in dos(a), "doorbell armed for the NEW session -> verified")
    st = killed_state(fresh())
    run(sch, st, obs(sessions=[sess(sid="sid-new", pid=5555)]), T0 + 230)
    a = run(sch, st, obs(sessions=[sess(sid="sid-new", pid=5555)], armed=None), T0 + 230 + SR.DEFAULTS["arm_s"] + 1)
    check(state(st) == "failed" and any(x["do"] == "alarm" for x in a),
          "never re-armed within arm_s -> failed + alarm (%s)" % dos(a))
    new = {"session_id": "sid-new", "pid": 5555}
    torn = obs(sessions=[sess(sid="sid-new", pid=5555)], armed=new)
    torn["seat_restart"]["tx"] = lambda seat, s: None
    for name, o in (("is gone", obs(sessions=[], armed=new)),
                    ("has an unreadable transcript", torn),
                    ("died on an API error", obs(sessions=[sess(sid="sid-new", pid=5555)], armed=new, tx={"api_end": True}))):
        st = killed_state(fresh())
        run(sch, st, obs(sessions=[sess(sid="sid-new", pid=5555)]), T0 + 230)
        run(sch, st, o, T0 + 260)
        check(state(st) == "relaunched", "armed but %s: not verified" % name)
        a = run(sch, st, o, T0 + 230 + SR.DEFAULTS["arm_s"] + 1)
        check(state(st) == "failed" and name in str(a), "armed but %s -> failed, and says so (%s)" % (name, dos(a)))


def test_fallback_and_fail():
    sch = sched(machine={"relaunch": ["launch_fleet.ps1", "-Seats", "FOUNDRY"]})   # not the real machine.json
    st = killed_state(fresh())
    a = run(sch, st, obs(sessions=[]), T0 + 200 + SR.DEFAULTS["intile_wait_s"] + 1)
    check("restart_fallback" in dos(a), "no in-tile relaunch claimed in time -> launch_fleet fallback (%s)" % dos(a))
    a = run(sch, st, obs(sessions=[]), T0 + 210 + SR.DEFAULTS["intile_wait_s"] + 1)
    check("restart_fallback" not in dos(a), "the fallback fires once")
    a = run(sch, st, obs(sessions=[]), T0 + 200 + SR.DEFAULTS["intile_wait_s"] + SR.DEFAULTS["verify_s"] + 2)
    check(state(st) == "failed" and any(x["do"] == "alarm" for x in a), "no window at all -> failed + alarm")


def test_backstop():
    sch = sched(backstop_ctx_tokens=100_000, backstop_idle_s=900)
    st = fresh()
    a = run(sch, st, obs(tx={"ctx_tokens": 50_000, "last_at": T0 - 2000}), T0)
    check(not st.get("seat_restart", {}).get("FOUNDRY"), "under the context threshold: no backstop")
    a = run(sch, st, obs(tx={"ctx_tokens": 130_000, "last_at": T0 - 100}), T0)
    check(not st.get("seat_restart", {}).get("FOUNDRY"), "over threshold but idle only 100 s: no backstop")
    a = run(sch, st, obs(tx={"ctx_tokens": 130_000, "last_at": T0 - 2000},
                         helpers=[{"id": "h", "alive": True, "last_at": T0}]), T0)
    check(not st.get("seat_restart", {}).get("FOUNDRY"), "a live helper: no backstop")
    a = run(sch, st, obs(tx={"ctx_tokens": 130_000, "last_at": T0 - 2000}), T0)
    check(state(st) == "pending" and st["seat_restart"]["FOUNDRY"]["source"] == "backstop",
          "idle, no helper, context over threshold -> backstop restart pending (%s)" % dos(a))
    sch2 = sched(backstop=False)
    st2 = fresh()
    run(sch2, st2, obs(tx={"ctx_tokens": 130_000, "last_at": T0 - 2000}), T0)
    check(not st2.get("seat_restart", {}).get("FOUNDRY"), "backstop off for the seat -> nothing")


def test_transcript_readers():
    proj = os.path.join(TMP, "proj")
    sub = os.path.join(proj, "sid-x", "subagents")
    os.makedirs(sub)

    def rec(t, kind, ts, **kw):
        r = {"type": t, "timestamp": ts}
        r.update(kw)
        return r
    main = [rec("user", "u", "2026-10-28T01:00:00Z", message={"role": "user", "content": "do the thing"}),
            rec("assistant", "a", "2026-10-28T01:00:05Z", message={"stop_reason": "tool_use", "usage": {
                "input_tokens": 10, "cache_read_input_tokens": 90_000, "cache_creation_input_tokens": 1_000}}),
            rec("user", "tr", "2026-10-28T01:00:06Z", message={"role": "user", "content": [
                {"type": "tool_result", "content": "x"}]}),
            rec("assistant", "a", "2026-10-28T01:00:09Z", message={"stop_reason": "end_turn", "usage": {
                "input_tokens": 5, "cache_read_input_tokens": 95_000, "cache_creation_input_tokens": 0}})]
    with open(os.path.join(proj, "sid-x.jsonl"), "w") as f:
        f.write("garbage{\n" + "\n".join(json.dumps(r) for r in main) + "\n")
    check(SR.tx_summary(os.path.join(proj, "sid-x.jsonl")) is None,
          "tx_summary: a malformed line is UNMEASURED, not skipped (review 2 P0-2: fail closed)")
    with open(os.path.join(proj, "sid-x.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(r) for r in main) + "\n")
    s = SR.tx_summary(os.path.join(proj, "sid-x.jsonl"))
    check(s["last_kind"] == "assistant_end" and s["ctx_tokens"] == 95_005
          and s["last_user_at"] == SR._ts("2026-10-28T01:00:00Z"),
          "tx_summary: end_turn, context = last usage, a tool_result is not user input (%s)" % s)
    with open(os.path.join(sub, "agent-done.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(r) for r in main) + "\n")
    with open(os.path.join(sub, "agent-live.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(r) for r in main[:3]) + "\n"
                + json.dumps({"type": "attachment", "timestamp": "2026-10-28T01:00:07Z"}) + "\n")
    hs = {h["id"]: h["alive"] for h in SR.helpers_of(os.path.join(proj, "sid-x.jsonl"), now=None)}
    check(hs == {"agent-done": False, "agent-live": True}, "helpers_of: ended vs live subagent transcripts (%s)" % hs)
    # dead helpers: an API/auth error as the last record, or a transcript silent past helper_stale_s (lesson 20261030T163434Z)
    err = {"type": "assistant", "timestamp": "2026-10-28T01:00:09Z", "error": "authentication_failed",
           "isApiErrorMessage": True, "message": {"role": "assistant", "model": "<synthetic>", "stop_reason": "stop_sequence",
                                                  "content": [{"type": "text", "text": "Login expired \u00b7 Please run /login"}]}}
    with open(os.path.join(sub, "agent-authdead.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(r) for r in main[:3]) + "\n" + json.dumps(err) + "\n")
    with open(os.path.join(sub, "agent-stale.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(r) for r in main[:3]) + "\n")
    old = time.time() - SR.DEFAULTS["helper_stale_s"] - 100
    os.utime(os.path.join(sub, "agent-stale.jsonl"), (old, old))
    hl = {h["id"]: h for h in SR.helpers_of(os.path.join(proj, "sid-x.jsonl"), now=time.time())}
    check(not hl["agent-authdead"]["alive"] and hl["agent-authdead"].get("retired")
          and not hl["agent-stale"]["alive"] and hl["agent-stale"].get("retired")
          and hl["agent-live"]["alive"] and not hl["agent-live"].get("retired")
          and SR.DEFAULTS["helper_stale_s"] > 600,
          "helpers_of: auth-error tail and stale transcript retire; a fresh live one stays alive (%s)" % hl)
    ok, why = SR.check_request("FOUNDRY", {"pid": 1, "sessionId": "s", "name": "AGENT FOUNDRY"},
                               [h for h in hl.values() if h["id"] in ("agent-authdead", "agent-stale")])
    check(ok and "agent-authdead" in why and "agent-stale" in why, "check_request passes and names retired helpers (%s)" % why)
    os.remove(os.path.join(sub, "agent-authdead.jsonl"))
    os.remove(os.path.join(sub, "agent-stale.jsonl"))
    # NEGATIVE (GPT review 2026-11-01 #2): a follow-up delivered to an ended helper lands only as a queued_command
    # attachment; the helper is running on it, so it is alive. Control: any other attachment after the end is not input
    with open(os.path.join(sub, "agent-requeued.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(r) for r in main) + "\n" + json.dumps(
            {"type": "attachment", "timestamp": "2026-10-28T01:00:20Z",
             "attachment": {"type": "queued_command", "commandMode": "prompt", "prompt": "one more thing"}}) + "\n")
    with open(os.path.join(sub, "agent-otherattach.jsonl"), "w") as f:
        f.write("\n".join(json.dumps(r) for r in main) + "\n" + json.dumps(
            {"type": "attachment", "timestamp": "2026-10-28T01:00:20Z", "attachment": {"type": "todo_reminder"}}) + "\n")
    hq = {h["id"]: h["alive"] for h in SR.helpers_of(os.path.join(proj, "sid-x.jsonl"), now=None)}
    check(hq.get("agent-requeued") is True and hq.get("agent-otherattach") is False,
          "helpers_of: a queued_command after the ended turn keeps the helper alive; another attachment does not (%s)" % hq)
    os.remove(os.path.join(sub, "agent-requeued.jsonl"))
    os.remove(os.path.join(sub, "agent-otherattach.jsonl"))


def test_intile_claim_once():
    root = os.path.join(TMP, "intile")
    os.makedirs(root)
    rec = {"seat": "FOUNDRY", "old_pid": 4242, "killed_at": T0, "argv": ["/x/claude_bounded.sh", "--remote-control",
                                                                          "AGENT FOUNDRY", "hi"]}
    SR.write_killed("FOUNDRY", rec, root=root)
    alive = {4242: False}
    a1 = SR.intile_claim("FOUNDRY", T0 + 5, alive=lambda p: alive.get(p, False), root=root)
    a2 = SR.intile_claim("FOUNDRY", T0 + 6, alive=lambda p: alive.get(p, False), root=root)
    check(a1 == rec["argv"] and a2 is None, "the in-tile relaunch is claimed exactly once per kill (%s, %s)" % (a1, a2))
    check(SR.read_intile("FOUNDRY", T0, root=root) is not None, "the claim leaves a marker the Dispatcher reads")
    SR.write_killed("FOUNDRY", dict(rec, killed_at=T0 + 100), root=root)
    check(SR.intile_claim("FOUNDRY", T0 + 100 + SR.DEFAULTS["intile_window_s"] + 1, alive=lambda p: False,
                          root=root) is None, "an old kill is never relaunched by a tile")
    SR.write_killed("FOUNDRY", dict(rec, killed_at=T0 + 200), root=root)
    check(SR.intile_claim("FOUNDRY", T0 + 205, alive=lambda p: True, root=root) is None,
          "the killed pid still alive -> no relaunch beside it")


def test_dispatcher_holds_seat_mid_restart():
    sch = sched()
    sch["seats"]["FOUNDRY"]["recover_dead"] = True
    st = killed_state(fresh())
    st["seats"]["FOUNDRY"] = {"session_id": "sid-old", "dead_since": T0 - 10_000}
    o = obs(sessions=[])
    o.update({"peek": lambda seat: None,
              "events": lambda seat, since: [], "consumed": lambda seat, rid: None, "alive": lambda pid: True})
    acts = D.decide(sch, st, o, T0 + 220, True)
    check("recover" not in dos(acts) and "ring" not in dos(acts),
          "Dispatcher: a seat mid-restart is neither rung nor 'recovered' (%s)" % dos(acts))
    calls = []
    fx = {"seat_restart": {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "AGENT FOUNDRY",
                                                         "status": "idle"},
                           "kill": lambda pid, start=None: calls.append(pid) or "SIGTERM",
                           "write_killed": lambda s, r: None, "recheck": lambda *a: [], "start": lambda pid: 77,
                           "consume": lambda seat, **k: None, "fallback": lambda argv: calls.append(argv) or "ran"},
          "lock": lambda: None}
    st2 = fresh()
    run(sch, st2, obs(request=req()), T0 + 1)
    o2 = obs()
    o2.update({k: o[k] for k in ("peek", "events", "consumed", "alive")})
    acts = D.decide(sch, st2, o2, T0 + SR.DEFAULTS["grace_s"] + 5, False)
    D.execute(acts, sch, st2, os.path.join(TMP, "dry"), False, T0 + SR.DEFAULTS["grace_s"] + 5, fx)
    check("restart_kill" in dos(acts) and calls == [], "dispatcher dry-run decides the kill and kills nothing")
    with open(os.path.join(TMP, "dry", "journal.jsonl")) as f:
        j = [json.loads(x) for x in f]
    check(any(r["do"] == "restart_kill" and "DRY" in str(r.get("result")).upper() for r in j),
          "the dry kill is journalled")


def test_dry_key_under_live_apply():
    """seat_restart.dry true: the live --apply timer walks the whole restart and kills nothing, so the first ticket after
    enabling is a dry ticket (golive §10 step 2: the timer is no longer dry by then)."""
    sch = sched()
    sch["seat_restart"]["dry"] = True
    calls = []
    fx = {"seat_restart": {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "AGENT FOUNDRY",
                                                         "status": "idle"},
                           "kill": lambda pid, start=None: calls.append(pid) or "SIGTERM",
                           "write_killed": lambda s, r: None, "recheck": lambda *a: [], "start": lambda pid: 77,
                           "consume": lambda seat, **k: calls.append("consume") or None,
                           "fallback": lambda argv: calls.append(argv) or "ran"},
          "lock": lambda: None}
    o = {"owner": _no_presence, "peek": lambda seat: None,
         "events": lambda seat, since: [], "consumed": lambda seat, rid: None, "alive": lambda pid: True}
    st = fresh()
    root = os.path.join(TMP, "livedry")
    os.makedirs(root, exist_ok=True)
    all_acts = []
    for now, ob in ((T0 + 1, obs(request=req())), (T0 + SR.DEFAULTS["grace_s"] + 5, obs(request=req()))):
        ob.update(o)
        acts = D.decide(sch, st, ob, now, True)
        D.execute(acts, sch, st, root, True, now, fx)
        all_acts += acts
    check("restart_kill" in dos(all_acts) and calls == [],
          "seat_restart.dry under --apply: the kill is decided, nothing is killed, consumed or launched (%s, %s)"
          % (dos(all_acts), calls))
    with open(os.path.join(root, "journal.jsonl")) as f:
        j = [json.loads(x) for x in f]
    check(any(r["do"] == "restart_kill" and "WOULD SIGTERM" in str(r.get("result")).upper() for r in j),
          "seat_restart.dry: the would-be kill is journalled in the LIVE journal")
    rs = st["seat_restart"]["FOUNDRY"]
    check(rs.get("state") == "dry" and not SR.in_flight(st, "FOUNDRY", sch, T0 + SR.DEFAULTS["grace_s"] + 125),
          "seat_restart.dry: the dry ticket ends in state dry, which does not fence FOUNDRY's rings (%s)" % rs.get("state"))


def test_wt_profile_wrap_only_when_enabled():
    import install_wt_seat_profiles as W
    off = os.path.join(TMP, "sched_off.json")
    on = os.path.join(TMP, "sched_on.json")
    with open(off, "w") as f:
        json.dump({"seat_restart": {"enabled": False, "seats": {"FOUNDRY": {}}}}, f)
    with open(on, "w") as f:
        json.dump({"seat_restart": {"enabled": True, "seats": {"FOUNDRY": {}}}}, f)
    check(W.restart_seats(off) == set() and W.restart_seats(os.path.join(TMP, "missing.json")) == set(),
          "WT installer: key off or unreadable -> no seat wrapped")
    check(W.restart_seats(on) == {"FOUNDRY"}, "WT installer: key on -> the listed seat is wrapped")
    real = W.restart_seats
    try:
        # The FOUNDRY tile was deleted (255013e116, owner card 2026-11-05): BENCH is the one Claude tile left to wrap.
        W.restart_seats = lambda path=None: set()
        plain = W.build("BENCH")[0]["commandline"]
        W.restart_seats = lambda path=None: {"BENCH"}
        wrapped = W.build("BENCH")[0]["commandline"]
    finally:
        W.restart_seats = real
    check("seat_loop.sh" not in plain and plain.endswith('exec $SHELL -l"') and "-eq 143 ] && exit 0" in plain, "WT: off -> the launch line is unchanged")
    check("seat_loop.sh BENCH " in wrapped and "--remote-control" in wrapped and not wrapped.endswith('exec $SHELL -l"'),
          "WT: on -> seat_loop.sh wraps the LAUNCH line (%s)" % wrapped[-160:])


def test_rollback_releases_the_seat():
    st = killed_state(fresh())
    check(SR.in_flight(st, "FOUNDRY", sched()), "enabled + killed: the restart owns the seat")
    check(not SR.in_flight(st, "FOUNDRY", sched(enabled=False)),
          "key turned off mid-restart: the Dispatcher gets the seat back (rollback)")


# ---- GPT review 2026-10-28 (foundry_fresh/gpt/review.md): HIGH 1-7, MEDIUM 8-10

def test_driver_lock_detached_holder():
    """RIMMANDRAKE_FIX_RESTART_HELD_BY_OWN_HELPERS_DRIVER_LOCK: a driver lock the seat's DETACHED run holds (its owner pid
    outside the window's process tree: detached_helper.py, parent systemd) survives the kill, so it holds nothing; one
    the window or a process under it holds still holds; a holder whose tree cannot be read holds, saying UNMEASURED."""
    sch, win = sched(), 4242               # sess() is pid 4242
    host = __import__("socket").gethostname()
    tree = {9001: 1500, 1500: 1,           # detached: claude -p under systemd --user, under init
            9002: 4242,                    # a shell the window started
            9004: 7000}                    # 7000's parent unreadable

    def drv(pid, platform="wsl", shared=()):
        return {"state": "MEASURED", "holders": list(shared) + ["FOUNDRY"], "bridge": list(shared),
                "driver": {"seat": "FOUNDRY", "identity": {"pid": pid, "start": 1, "platform": platform, "host": host}}}

    def tick(br):
        st, o = fresh(), obs(request=req(), bridge=br)
        o["seat_restart"]["ppid"] = lambda pid: tree.get(pid)
        a = to_claim(sch, st, o)
        why = " | ".join(x.get("why") or "" for x in a if x.get("do") == "restart_hold")
        return a, st, why
    a, st, why = tick(drv(9001))
    check("restart_kill" in dos(a), "driver lock held by the seat's DETACHED run -> no hold (%s; %s)" % (dos(a), why))
    for label, br in (("the window itself", drv(win)), ("a process under the window", drv(9002)),
                      ("the shared bridge by the seat, driver detached", drv(9001, shared=("FOUNDRY",)))):
        a, st, why = tick(br)
        check("restart_kill" not in dos(a) and state(st) == "pending" and "held by FOUNDRY" in why,
              "driver lock / bridge held by %s -> held (%s; %s)" % (label, dos(a), why))
    for label, br in (("a holder whose ancestry is unreadable", drv(9004)), ("a gone holder pid", drv(9003)),
                      ("a Windows-side holder", drv(9001, platform="nt"))):
        a, st, why = tick(br)
        check("restart_kill" not in dos(a) and "UNMEASURED" in why, "%s -> held, UNMEASURED (%s; %s)" % (label, dos(a), why))
    # the kill-time recheck reads the same thing (recheck_at_kill -> bridge_hold)
    check(SR.bridge_hold("FOUNDRY", drv(9001), win, lambda p: tree.get(p)) is None,
          "bridge_hold: detached holder -> None")
    check("UNMEASURED" in (SR.bridge_hold("FOUNDRY", drv(9001), None, lambda p: tree.get(p)) or ""),
          "bridge_hold: no window pid -> UNMEASURED hold")
    check("held by FOUNDRY" in (SR.bridge_hold("FOUNDRY", {"state": "MEASURED", "holders": ["FOUNDRY"]}, win) or ""),
          "bridge_hold: a reading without provenance -> held as before")
    # bridge_reading itself carries the provenance bridge_hold needs
    import driver_lock as DL
    from rimflow import model as M
    saved = (DL.lock_path, DL.status, M.game_a_lock_record)
    ident = {"pid": 9001, "start": 1, "platform": "wsl", "host": host}
    try:
        DL.lock_path, M.game_a_lock_record = (lambda: "/nonexistent/DRIVER_LOCK.json"), (lambda: None)
        DL.status = lambda p: {"state": "HELD", "seat": "foundry", "identity": ident}
        r = SR.bridge_reading("FOUNDRY")
    finally:
        DL.lock_path, DL.status, M.game_a_lock_record = saved
    check(r.get("holders") == ["FOUNDRY"] and r.get("bridge") == [] and (r.get("driver") or {}).get("identity") == ident,
          "bridge_reading names the driver lock's holder identity apart from the shared bridge (%s)" % r)


def test_goodbye_not_held_by_a_detached_runs_bridge_or_game():
    """RIMMANDRAKE_FREE_GOODBYE_RESTART_HELD_BY_DETACHED_HELPERS_LOCK (measured 2026-11-17 07:05-07:27Z): a goodbye and a
    HANDOFF READY held 21 min on "bridge/driver lock held by BENCH" and "game action by BENCH: LOADING". The SHARED bridge
    named the seat because a detached run (parent systemd) took it, the driver lock was that run's pid, and the LOADING
    was a measured correction (probe: "BRIDGE NOT PROBED ... a DEFAULT"), no action of the window's. Neither survives the
    window's kill or is its to clear: no hold. The window or its child holding either still holds; an unplaceable
    holder holds UNMEASURED, and every hold names the real holder."""
    sch, win = sched(), 4242
    host = __import__("socket").gethostname()
    tree = {9001: 1500, 1500: 1, 9002: 4242, 9004: 7000}
    det = "rm-detached-foundry-some-item-1794898927"

    def ident(pid):
        return {"pid": pid, "start": 1, "boot_id": "b", "platform": "wsl", "host": host}

    def br(shared=None, driver=None):
        r = {"state": "MEASURED", "holders": [], "bridge": []}
        if shared is not None:
            r["holders"].append("FOUNDRY")
            r["bridge"].append("FOUNDRY")
            r["shared"] = dict({"holder": "FOUNDRY", "purpose": "launch both games", "clone": "/c/X.det"}, **shared)
        if driver is not None:
            r["holders"].append("FOUNDRY")
            r["driver"] = {"seat": "FOUNDRY", "identity": ident(driver)}
        return r
    hold = lambda b: SR.bridge_hold("FOUNDRY", b, win, lambda p: tree.get(p))  # noqa: E731
    check("held by FOUNDRY" in (hold(br(shared={"identity": ident(win)})) or ""), "shared bridge by the window -> held")
    check("held by FOUNDRY" in (hold(br(driver=9002)) or ""), "driver lock by a window child -> held")
    check(hold(br(driver=9001)) is None, "driver lock by a detached run -> no hold")
    check(hold(br(shared={"identity": ident(9001), "role_unit": det}, driver=9001)) is None,
          "shared bridge AND driver lock by a detached run (the 07:05Z case) -> no hold (%s)"
          % hold(br(shared={"identity": ident(9001), "role_unit": det}, driver=9001)))
    check(hold(br(shared={"role_unit": det})) is None,
          "a shared record with no pid but a detached run's role_unit -> no hold")
    h = hold(br(shared={"identity": ident(9004)})) or ""
    check("UNMEASURED" in h and "9004" in h and "launch both games" in h,
          "shared bridge holder pid unmeasurable -> held UNMEASURED, naming pid and purpose (%s)" % h)
    h = hold(br(shared={})) or ""
    check("UNMEASURED" in h and "launch both games" in h and "/c/X.det" in h,
          "a shared record with no identity at all -> held UNMEASURED, naming purpose and clone (%s)" % h)
    h = hold(br(shared={"identity": ident(9001)}, driver=9002)) or ""
    check("held by FOUNDRY" in h and "driver" in h, "detached shared bridge but the window's driver lock -> held (%s)" % h)
    # the game hold
    g = lambda **kw: dict({"state": "LOADING", "at": T0 - 60}, **kw)  # noqa: E731
    check(SR.game_hold("FOUNDRY", g(), T0, 1800) is not None, "game LOADING by the window -> held")
    check(SR.game_hold("FOUNDRY", g(role_unit=det), T0, 1800) is None, "game LOADING by a detached run -> no hold")
    check(SR.game_hold("FOUNDRY", g(measured=True), T0, 1800) is None,
          "a measured LOADING correction (no action of the window's) -> no hold")
    check(SR.game_hold("FOUNDRY", g(state="UP"), T0, 1800) is None, "a settled game -> no hold")
    check(SR.game_hold("FOUNDRY", g(at=T0 - 4000), T0, 1800) is None, "an old transition -> no hold")
    evs = [{"event": "game", "state": "LOADING", "measured": True, "evidence": "x", "ts": D.iso(T0 - 30)},
           {"event": "game", "state": "LOADING", "role_unit": det, "ts": D.iso(T0 - 20)}]
    r = SR.game_reading("FOUNDRY", CLONE, lambda c, s, since: evs, T0, 1800)
    check(r and r.get("role_unit") == det, "game_reading carries the event's role_unit (%s)" % r)
    r = SR.game_reading("FOUNDRY", CLONE, lambda c, s, since: evs[:1], T0, 1800)
    check(r and r.get("measured") is True, "game_reading carries a measured correction's flag (%s)" % r)

    # a whole tick: both holds a detached run's -> the restart goes
    def tick(b, game):
        st, o = fresh(), obs(request=req(), bridge=b, game=game)
        o["seat_restart"]["ppid"] = lambda pid: tree.get(pid)
        return to_claim(sch, st, o), st
    a, st = tick(br(shared={"identity": ident(9001), "role_unit": det}, driver=9001), g(measured=True))
    check("restart_kill" in dos(a), "a tick with only a detached run's bridge, lock and LOADING -> restart goes (%s; %s)"
          % (dos(a), [x.get("why") for x in a if x.get("do") == "restart_hold"]))
    a, st = tick(br(shared={"identity": ident(9004)}), None)
    first = [x for x in a if str(x.get("kind") or "").endswith(":held_first")]
    rf = first[0].get("raise_first") if first else ""
    check("9004" in rf and "launch both games" in rf,
          "the held restart's RAISE FIRST line names the real holder (%s)" % rf)


def test_game_a_lock_record_keeps_its_takers_identity():
    """Game a's driver lock is the one trace of WHO took the bridge (the shared file is retired,
    RIMMANDRAKE_BUILD_ONE_GAME_LOCK_CLAIM_FOUR_RECORDS_DISAGREE): the take writes the taker's process identity, its
    role unit and its clone, and model.game_a_lock_record reads them back; a holder that is gone reads as free."""
    from rimflow import model as M
    import driver_lock as DL
    p = os.path.join(TMP, "DRIVER_LOCK_a.json")
    saved = {k: os.environ.get(k) for k in ("RIMFLOW_DRIVER_LOCK", "RM_ROLE_UNIT", "RM_GAME_INSTANCE", "RM_HOST")}
    # game a's lock is read on Archmagi only (model.game_a_lock_path); pin the host so the test runs on any machine
    os.environ.update(RIMFLOW_DRIVER_LOCK=p, RM_ROLE_UNIT="rm-detached-x-1", RM_HOST="archmagi")
    os.environ.pop("RM_GAME_INSTANCE", None)
    try:
        me = DL.my_identity()
        got = DL.acquire(p, "FOUNDRY", "launch both games", me)
        rec = M.game_a_lock_record()
        dead = dict(me, pid=999999, start=1.0)
        DL.release(p, "FOUNDRY", me)
        DL.acquire(p, "FOUNDRY", "launch both games", dead)
        gone = M.game_a_lock_record()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check(got.get("ok") and rec and rec.get("holder") == "FOUNDRY" and rec.get("identity") == me
          and rec.get("role_unit") == "rm-detached-x-1" and rec.get("clone") == M.ROOT,
          "the lock's record carries the taker's identity, role unit and clone (%s)" % rec)
    check(gone is None, "a holder whose process is gone reads as free (%s)" % gone)


def at_kill(sch, st, now=None):
    run(sch, st, obs(request=req()), T0 + 1)
    return run(sch, st, obs(), now or T0 + SR.DEFAULTS["grace_s"] + 5)


def test_r1_recheck_at_the_kill():
    sch, st = sched(), fresh()
    acts = at_kill(sch, st)
    k = [a for a in acts if a["do"] == "restart_kill"][0]
    calls = []
    fx = {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "AGENT FOUNDRY", "status": "idle"},
          "kill": lambda pid, start=None: calls.append(pid) or "SIGTERM", "write_killed": lambda s_, r: None,
          "recheck": lambda seat, sch_, rs, sf: ["helper(s) alive: agent-x"], "start": lambda pid: 77}
    res = SR.execute(k, sch, st, True, T0 + 130, fx)
    check(calls == [] and state(st) == "pending", "R1 a hold that appears between decide and kill stops it (%s)" % res)
    st2 = fresh()
    k2 = [a for a in at_kill(sch, st2) if a["do"] == "restart_kill"][0]
    fx2 = dict(fx, recheck=lambda *a: [], session_file=lambda pid: {"pid": pid, "sessionId": "sid-old",
                                                                     "name": "AGENT FOUNDRY"})
    SR.execute(k2, sch, st2, True, T0 + 130, fx2)
    check(calls == [] and state(st2) != "killed", "R1 a session file without status is not idle: no kill")


def test_r2_owner_presence_never_holds():
    """Owner 2026-10-30: "I really, really need you to strip "when I come back to the machine" as an event for
    anything changing." obs()'s owner observer raises if read; the restart goes ahead with no owner hold."""
    sch, st = sched(), fresh()
    run(sch, st, obs(request=req()), T0 + 1)
    acts = run(sch, st, obs(), T0 + SR.DEFAULTS["grace_s"] + 5)
    check("restart_kill" in dos(acts) and not any("owner" in (a.get("why") or "").lower() and a["do"] == "restart_hold"
                                                  for a in acts),
          "R2 presence is never read and never holds: grace over -> kill (%s)" % dos(acts))
    check(not hasattr(SR, "owner_ok") and not hasattr(SR, "owner_need")
          and "owner_idle_s" not in SR.DEFAULTS and "backstop_owner_idle_s" not in SR.DEFAULTS,
          "R2 the owner-idle gate and its knobs are gone")


def test_r3_helpers_unreadable_hold_and_never_age_out():
    sch, st = sched(), fresh()
    run(sch, st, obs(request=req()), T0 + 1)
    acts = run(sch, st, obs(helpers=None), T0 + SR.DEFAULTS["grace_s"] + 5)
    check(plain(acts) == ["restart_hold"], "R3 helper inventory unreadable -> held (%s)" % dos(acts))
    tdir = os.path.join(TMP, "r3")
    sub = os.path.join(tdir, "sid", "subagents")
    os.makedirs(sub, exist_ok=True)
    main = os.path.join(tdir, "sid.jsonl")
    open(main, "w").close()
    with open(os.path.join(sub, "agent-old.jsonl"), "w") as f:
        f.write(json.dumps({"type": "assistant", "message": {"stop_reason": "tool_use"}}) + "\n")
    os.utime(os.path.join(sub, "agent-old.jsonl"), (1, 1))
    h = SR.helpers_of(main, now=time.time())
    check([x["id"] for x in h if x["alive"]] == [] and h[0].get("retired"),
          "R3 (superseded by CONDUCTOR_AUTHORITY 2026-10-30) a helper silent past helper_stale_s is retired, named, not alive")
    check([x["id"] for x in SR.helpers_of(main, now=None) if x["alive"]] == ["agent-old"], "R3 without a clock, silence proves nothing")
    check(SR.helpers_of(os.path.join(tdir, "nope.jsonl"), now=time.time()) is None,
          "R3 no main transcript -> helpers UNMEASURED (None), not 'none'")


def test_r4_pid_identity_and_death():
    p = subprocess.Popen(["sleep", "60"])
    try:
        start = SR.proc_start(p.pid)
        check(start is not None, "R4 a live pid has a start time")
        check(SR.kill_pid(p.pid, start=start + 1).startswith("refused"), "R4 a different start time (pid reused) -> refused")
        check(SR.proc_alive(p.pid, start), "R4 ... and the process was not touched")
        if not hasattr(os, "pidfd_open"):
            # No pidfd here (macOS), so the real pinned kill cannot be performed at all. The reuse refusal above IS
            # measured — proc_start works everywhere now — but the kill half is not, and it must say so rather than
            # pass. Before this, kill_pid raised AttributeError and the whole test CRASHED on every Mac run.
            res = SR.kill_pid(p.pid, start=start)
            check(res.startswith("refused") and "pidfd_open" in res and SR.proc_alive(p.pid, start),
                  "R4 with no pidfd: the kill is REFUSED by name and the process is left alive (%s)" % res)
            print("UNMEASURED, not a pass or a fail — R4's pinned-kill half needs os.pidfd_open (%s has none): kill_pid "
                  "refuses for the missing pidfd before it compares starts, so neither the reuse refusal nor the kill "
                  "was measured here" % sys.platform)
            return
        # RIMMANDRAKE_READ_UNREADABLE_PID_AS_UNKNOWN_NOT_DEAD_YET: a reading that fails is never a death
        real_read = SR._proc_read
        SR._proc_read = lambda pid: ("unknown", "test: /proc unreadable", None)
        try:
            check(SR.proc_alive(p.pid, start) is None, "R4 an unreadable reading of a live pid is None, not dead")
            res = SR.kill_pid(p.pid, start=start)
            check(res.startswith("refused") and "could not be read" in res,
                  "R4 an unreadable pid is refused by name, no signal (%s)" % res)
            res = SR.kill_pid(p.pid)
            check(res.startswith("refused") and "could not be read" in res,
                  "R4 an unreadable pid with no start given is refused, not 'already gone' (%s)" % res)
        finally:
            SR._proc_read = real_read
        check(p.poll() is None and SR.proc_alive(p.pid, start), "R4 ... and the process was not touched")
        res = SR.kill_pid(p.pid, start=start)
        p.wait(timeout=5)
        check(res.startswith("SIGTERM") and not SR.proc_alive(p.pid, start), "R4 the right process is killed (%s)" % res)
    finally:
        if p.poll() is None:            # a refused kill leaves it running: this test's own child, not a seat's window
            p.kill()
            p.wait(timeout=5)


def test_r5_fallback_and_tile_share_one_election():
    root = os.path.join(TMP, "r5")
    killed_at = T0 + 200
    SR.write_killed("FOUNDRY", {"seat": "FOUNDRY", "old_pid": 999999, "session_id": "sid-old", "killed_at": killed_at,
                                "argv": ["/bin/true"]}, root=root)
    ran = []
    st = killed_state(fresh(), at=killed_at)
    a = {"do": "restart_fallback", "seat": "FOUNDRY", "argv": ["x"], "killed_at": killed_at}
    def dead(pid):
        return False

    r1 = SR.execute(a, sched(), st, True, killed_at + 40, {"fallback": lambda argv: ran.append(1) or "ran",
                                                            "alive": dead, "root": root})
    check(ran == [1], "R5 the fallback claims the launch first (%s)" % r1)
    check(SR.intile_claim("FOUNDRY", killed_at + 41, alive=dead, root=root) is None,
          "R5 ... so a late tile cannot launch a second window")
    r2 = SR.execute(a, sched(), st, True, killed_at + 42, {"fallback": lambda argv: ran.append(2) or "ran",
                                                            "alive": dead, "root": root})
    check(ran == [1] and "claimed" in r2, "R5 a claimed launch is never run twice (%s)" % r2)


def test_r6_crash_after_the_kill_reconciles():
    sch, st = sched(), fresh()
    at_kill(sch, st)
    check(state(st) == "claimed", "R6 setup: claimed")
    acts = run(sch, st, obs(sessions=[], killed={"session_id": "sid-old", "killed_at": T0 + 126, "old_pid": 4242,
                                                  "old_alive": False}),
               T0 + 200)
    check(state(st) == "killed" and st["seat_restart"]["FOUNDRY"]["killed_at"] == T0 + 126,
          "R6 a killed record for the claimed session moves it to killed (%s)" % dos(acts))


def test_r7_rollback_fences_a_killed_window():
    st = killed_state(fresh(), at=time.time() - 30)
    check(SR.in_flight(st, "FOUNDRY", sched(enabled=False)), "R7 disabled right after a kill: still the restart's")
    st = killed_state(fresh(), at=time.time() - 3600)
    check(not SR.in_flight(st, "FOUNDRY", sched(enabled=False)), "R7 disabled, old kill: the Dispatcher's again")


def test_m8_recover_in_flight_holds():
    sch, st = sched(), fresh()
    run(sch, st, obs(request=req()), T0 + 1)
    st["seats"]["FOUNDRY"] = {"recover": {"at": T0}}
    acts = run(sch, st, obs(), T0 + SR.DEFAULTS["grace_s"] + 5)
    check(plain(acts) == ["restart_hold"], "M8 a recovery in flight holds the restart")


def test_m9_fallback_argv_tokenised():
    m = {"relaunch": ["powershell.exe", "-File", "launch_fleet.ps1", "-Seats", "SERVER,FOUNDRY,BENCH"]}
    check(SR.fallback_argv("FOUNDRY", m)[-2:] == ["-Seats", "FOUNDRY"], "M9 a tokenised -Seats list is narrowed")
    m = {"relaunch": ["pwsh", "-Command", "& 'x.ps1' -Seats FOUNDRY"]}
    check(SR.fallback_argv("FOUNDRY", m) == m["relaunch"], "M9 an already-narrow launcher is used as is")


def test_helper_stale_floor():
    # NEGATIVE (GPT review 2026-11-01 #1): silence retires a helper; a configured bound under the watchdog would retire
    # one inside a long tool call, so config() floors it
    c = SR.config({"seat_restart": {"enabled": True, "seats": {"FOUNDRY": {"helper_stale_s": 300}}}})
    check(c["FOUNDRY"]["helper_stale_s"] >= 1200, "a helper_stale_s of 300 is floored (%s)" % c["FOUNDRY"]["helper_stale_s"])
    c = SR.config({"seat_restart": {"enabled": True, "seats": {"FOUNDRY": {"helper_stale_s": 3600}}}})
    check(c["FOUNDRY"]["helper_stale_s"] == 3600, "control: a longer bound stands")


def test_m10_consume_only_the_request_read():
    root = os.path.join(TMP, "m10")
    p = SR.request_path("FOUNDRY", root)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        json.dump({"ts": 222.0}, f)
    SR.consume_request("FOUNDRY", root, ts=111.0)
    check(os.path.exists(p), "M10 a newer request than the one decided on is left in place")
    done = os.path.join(SR.restart_dir(root), "done")
    check(not os.path.isdir(done) or not os.listdir(done), "M10 the mismatched request left no copy in done/")
    SR.consume_request("FOUNDRY", root, ts=222.0)
    check(not os.path.exists(p), "M10 the request decided on is consumed")
    # NEGATIVE (GPT review 2026-11-01 #2): request B replaces A between the decision and the move; the move judges the
    # bytes it moved, so B goes back unread. And when C replaced B meanwhile, C stands (B is not linked over it)
    for later in (None, {"ts": 444.0}):
        with open(p, "w") as f:
            json.dump({"ts": 333.0}, f)       # B, the file at the move; the tick decided on A (ts 111)
        real = SR._read_json

        def racing(path, real=real, later=later):
            if later is not None and path != p:
                with open(p, "w") as f:
                    json.dump(later, f)
            return real(path)
        SR._read_json = racing
        try:
            SR.consume_request("FOUNDRY", root, ts=111.0)
        finally:
            SR._read_json = real
        want = 444.0 if later else 333.0
        check((SR._read_json(p) or {}).get("ts") == want,
              "M10 a replacement request is never archived unread: %s stands (%s)" % (want, SR._read_json(p)))
    # NEGATIVE (GPT round 2): a filesystem with no hard links must not strand B in done/: it is moved back
    with open(p, "w") as f:
        json.dump({"ts": 555.0}, f)
    real_link = SR.os.link

    def no_link(a, b):
        raise PermissionError(1, "no hard links")
    SR.os.link = no_link
    try:
        SR.consume_request("FOUNDRY", root, ts=111.0)
    finally:
        SR.os.link = real_link
    check((SR._read_json(p) or {}).get("ts") == 555.0, "M10 no hard links: the replacement request is moved back")


# ---- GPT confirmation round 2026-10-28 (foundry_fresh/gpt/review2.md)

def test_c1_recheck_reads_pause_not_owner():
    sch, st = sched(), fresh()
    rs = {"ts": T0, "session_id": "sid-old"}
    pdir = os.path.join(TMP, "state")
    os.makedirs(pdir, exist_ok=True)
    holds = SR.recheck_at_kill("FOUNDRY", sch, rs, {"pid": 1, "sessionId": "sid-old", "cwd": CLONE},
                               paused=lambda: "owner said stop")
    check(any("PAUSE" in h for h in holds) and not any("idle" in h for h in holds),
          "C1 the kill-time recheck reads PAUSE again, never an owner idle clock (%s)" % holds)
    check("owner" not in inspect.signature(SR.recheck_at_kill).parameters, "C1 recheck_at_kill takes no owner reader")


def test_q1_recheck_reapplies_quiet_at_kill():
    sch = sched()
    rs = {"ts": T0, "session_id": "sid-old"}
    sf = {"pid": 1, "sessionId": "sid-old", "cwd": CLONE}
    old = SR.tx_summary
    try:
        for label, at, want in (("just ended", time.time() - 2, True), ("quiet", time.time() - 3600, False),
                                ("no timestamp", None, True)):
            SR.tx_summary = lambda path, *a, **k: {"last_kind": "assistant_end", "last_at": at, "last_user_at": 0}
            holds = SR.recheck_at_kill("FOUNDRY", sch, rs, sf, paused=lambda: None, work=lambda s_, ts: [])
            # the temp path leaves the hold text first: under an unresolved seat it is .seat-tmp/unknown/..., and a
            # word in a path ("unknown", "quiet") is not an unknown-quiet hold
            got = any(("quiet" in h) or ("unknown" in h) for h in (x.replace(TMP, "") for x in holds))
            check(got == want, "Q1 kill-time recheck, assistant_end %s: quiet hold=%s want %s (%s)" % (label, got, want, holds))
    finally:
        SR.tx_summary = old


def test_c3_unlistable_subagents_dir_is_unmeasured():
    tdir = os.path.join(TMP, "c3")
    os.makedirs(tdir, exist_ok=True)
    main = os.path.join(tdir, "sid.jsonl")
    open(main, "w").close()
    with open(os.path.join(tdir, "sid"), "w") as f:     # 'sid' is a FILE: the subagents dir cannot be listed
        f.write("x")
    check(SR.helpers_of(main, now=time.time()) is None, "C3 a subagents path that cannot be listed -> None")
    os.makedirs(os.path.join(TMP, "c3b"), exist_ok=True)
    m2 = os.path.join(TMP, "c3b", "s2.jsonl")
    open(m2, "w").close()
    check(SR.helpers_of(m2, now=time.time()) == [], "C3 no subagents dir at all -> no helpers (a window that never had one)")


def test_c6_reconcile_only_when_the_old_pid_is_dead():
    sch, st = sched(), fresh()
    at_kill(sch, st)
    run(sch, st, obs(killed={"session_id": "sid-old", "killed_at": T0 + 126, "old_pid": 4242, "old_alive": True}),
        T0 + 200)
    check(state(st) == "claimed", "C6 a killed record whose pid is still alive is NOT read as a kill (%s)" % state(st))


def test_c7_claimed_is_fenced_when_disabled():
    st = fresh()
    st["seat_restart"] = {"FOUNDRY": {"state": "claimed", "claimed_at": time.time() - 20, "session_id": "sid-old"}}
    check(SR.in_flight(st, "FOUNDRY", sched(enabled=False)), "C7 disabled right after a claim: still fenced")


def test_c8_pending_does_not_freeze_a_recovery():
    st = fresh()
    st["seat_restart"] = {"FOUNDRY": {"state": "pending", "ts": T0, "session_id": "sid-old"}}
    check(not SR.in_flight(st, "FOUNDRY", sched()), "C8 a PENDING restart leaves ring/recover to the Dispatcher")


# ---- GPT confirmation round 3 (foundry_fresh/gpt/review3.md)

def test_d1_kill_needs_the_birth_identity_seen_at_the_request():
    sch = sched()
    for label, start in (("a different start time", 78), ("no start time", None)):
        st, calls = fresh(), []
        k = [a for a in at_kill(sch, st) if a["do"] == "restart_kill"][0]
        if start is None:
            st["seat_restart"]["FOUNDRY"].pop("start", None)
        fx = {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "AGENT FOUNDRY",
                                           "status": "idle"},
              "kill": lambda pid, start=None: calls.append(pid) or "SIGTERM", "write_killed": lambda s_, r: None,
              "recheck": lambda *a: [], "start": lambda pid: start if start is not None else 77}
        res = SR.execute(k, sch, st, True, T0 + 130, fx)
        check(calls == [] and state(st) == "failed", "D1 %s than the request's -> refused (%s)" % (label, res))


def test_d2_helpers_use_the_listing_they_checked():
    tdir = os.path.join(TMP, "d2")
    sub = os.path.join(tdir, "sid", "subagents")
    os.makedirs(sub, exist_ok=True)
    main = os.path.join(tdir, "sid.jsonl")
    open(main, "w").close()
    with open(os.path.join(sub, "agent-run.jsonl"), "w") as f:
        f.write(json.dumps({"type": "assistant", "message": {"stop_reason": "tool_use"}}) + "\n")
    real = SR.glob.glob
    SR.glob.glob = lambda *a, **k: []
    try:
        h = SR.helpers_of(main, now=time.time())
    finally:
        SR.glob.glob = real
    check(h and h[0]["alive"], "D2 a second enumeration that comes back empty cannot hide a live helper (%s)" % h)


def test_d3_no_tile_claim_after_the_relaunch_deadline():
    cfg = SR.config(sched(intile_window_s=999))["FOUNDRY"]
    check(cfg["intile_window_s"] <= cfg["intile_wait_s"] + cfg["verify_s"],
          "D3 a tile can never claim after decide() has given the relaunch up (%s)" % cfg["intile_window_s"])
    check(SR.DEFAULTS["intile_window_s"] <= SR.DEFAULTS["intile_wait_s"] + SR.DEFAULTS["verify_s"],
          "D3 ... and the tile's own default window agrees")


def test_e1_backstop_binds_the_registered_birth_identity():
    sch = sched(backstop_ctx_tokens=100_000, backstop_idle_s=900)
    for label, sf, seen in (("a reused pid (registered 77, live 78)", sess(), 78),
                            ("a registration without procStart", dict(sess(), procStart=None), 77)):
        st = fresh()
        o = obs(sessions=[sf], tx={"ctx_tokens": 130_000, "last_at": T0 - 2000})
        o["seat_restart"]["start"] = lambda pid, seen=seen: seen
        run(sch, st, o, T0)
        check(not st.get("seat_restart", {}).get("FOUNDRY"), "E1 backstop refused for %s" % label)
    st = fresh()
    run(sch, st, obs(tx={"ctx_tokens": 130_000, "last_at": T0 - 2000}), T0)
    check(st.get("seat_restart", {}).get("FOUNDRY", {}).get("start") == 77,
          "E1 a matching registration -> the backstop binds that birth time")


def test_e2_tile_claim_obeys_the_deadline_written_at_the_kill():
    sch = sched(intile_wait_s=10, verify_s=20)
    st, recs = fresh(), []
    k = [a for a in at_kill(sch, st) if a["do"] == "restart_kill"][0]
    fx = {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "AGENT FOUNDRY", "status": "idle"},
          "kill": lambda pid, start=None: "SIGTERM", "write_killed": lambda s_, r: recs.append(r),
          "recheck": lambda *a: [], "start": lambda pid: 77}
    SR.execute(k, sch, st, True, T0 + 130, fx)
    check(recs and recs[0].get("window_s") == 30, "E2 the killed record carries the configured window (%s)" % recs)
    root = os.path.join(TMP, "e2")
    os.makedirs(root, exist_ok=True)
    SR.write_killed("FOUNDRY", {"seat": "FOUNDRY", "old_pid": 1, "killed_at": T0, "argv": ["x"], "window_s": 30},
                    root=root)
    check(SR.intile_claim("FOUNDRY", T0 + 40, alive=lambda p: False, root=root) is None,
          "E2 a tile 40 s after a kill whose window was 30 s does not claim")


def test_e3_helpers_never_skip_the_listing_on_a_stat_error():
    tdir = os.path.join(TMP, "e3")
    sub = os.path.join(tdir, "sid", "subagents")
    os.makedirs(sub, exist_ok=True)
    main = os.path.join(tdir, "sid.jsonl")
    open(main, "w").close()
    with open(os.path.join(sub, "agent-run.jsonl"), "w") as f:
        f.write(json.dumps({"type": "assistant", "message": {"stop_reason": "tool_use"}}) + "\n")
    real = SR.os.path.lexists
    SR.os.path.lexists = lambda p: False
    try:
        h = SR.helpers_of(main, now=time.time())
    finally:
        SR.os.path.lexists = real
    check(h and h[0]["alive"], "E3 a failed stat of the session dir cannot hide a live helper (%s)" % h)


def test_e4_no_launcher_fails_only_after_the_tile_window():
    sch = sched()
    cfg = SR.config(sch)["FOUNDRY"]
    st = killed_state(fresh())
    real = SR.fallback_argv
    SR.fallback_argv = lambda *a, **k: None
    try:
        a = run(sch, st, obs(sessions=[]), T0 + 200 + cfg["intile_wait_s"] + 1)
        check(state(st) == "killed" and "alarm" not in dos(a),
              "E4 no fleet launcher: no failure while a tile may still claim (%s)" % dos(a))
        a = run(sch, st, obs(sessions=[]), T0 + 200 + cfg["intile_wait_s"] + cfg["verify_s"])
        check(state(st) == "failed" and "alarm" in dos(a), "E4 ... failed + alarm at the deadline (%s)" % dos(a))
    finally:
        SR.fallback_argv = real
    root = os.path.join(TMP, "e4")
    os.makedirs(root, exist_ok=True)
    SR.write_killed("FOUNDRY", {"seat": "FOUNDRY", "old_pid": 1, "killed_at": T0, "argv": ["x"],
                                "window_s": cfg["intile_window_s"]}, root=root)
    check(SR.intile_claim("FOUNDRY", T0 + cfg["intile_wait_s"] + cfg["verify_s"], alive=lambda p: False,
                          root=root) is None, "E4 ... and no tile claims at that same second")


def test_e5_a_reused_old_pid_does_not_block_the_relaunch():
    me = os.getpid()
    root = os.path.join(TMP, "e5")
    os.makedirs(root, exist_ok=True)
    SR.write_killed("FOUNDRY", {"seat": "FOUNDRY", "old_pid": me, "old_start": SR.proc_start(me) + 1,
                                "killed_at": T0, "argv": ["x"]}, root=root)
    check(SR.intile_claim("FOUNDRY", T0 + 5, root=root) == ["x"],
          "E5 the killed pid now belongs to another process -> the tile still claims")
    SR.write_killed("FOUNDRY", {"seat": "FOUNDRY", "old_pid": me, "old_start": SR.proc_start(me) + 1,
                                "killed_at": T0 + 1, "argv": ["x"]}, root=root)
    res = SR.execute({"do": "restart_fallback", "seat": "FOUNDRY", "argv": ["y"], "killed_at": T0 + 1},
                     sched(), fresh(), True, T0 + 40, {"root": root, "fallback": lambda argv: "launched"})
    check(res == "launched", "E5 ... and so does the fallback (%s)" % res)


def test_e6_the_deadline_is_the_one_written_at_the_kill():
    st = fresh()
    k = [a for a in at_kill(sched(), st) if a["do"] == "restart_kill"][0]
    fx = {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "AGENT FOUNDRY", "status": "idle"},
          "kill": lambda pid, start=None: "SIGTERM", "write_killed": lambda s_, r: None,
          "recheck": lambda *a: [], "start": lambda pid: 77}
    SR.execute(k, sched(), st, True, T0 + 130, fx)
    small = sched(intile_wait_s=10, verify_s=20)          # the config shrinks after the kill
    real = SR.fallback_argv
    SR.fallback_argv = lambda *a, **k: None
    try:
        a = run(small, st, obs(sessions=[]), T0 + 130 + 31)
        check(state(st) == "killed" and "alarm" not in dos(a),
              "E6 a shrunk config cannot fail the restart while the kill-time tile window is open (%s)" % dos(a))
        a = run(small, st, obs(sessions=[]), T0 + 130 + SR.DEFAULTS["intile_window_s"])
        check(state(st) == "failed", "E6 ... it fails at the kill-time window (%s)" % dos(a))
    finally:
        SR.fallback_argv = real
    st2 = fresh()
    st2["seat_restart"] = {"FOUNDRY": {"state": "claimed", "session_id": "sid-old", "pid": 4242, "ts": T0,
                                       "claimed_at": T0 + 120, "source": "request"}}
    run(sched(), st2, obs(sessions=[], killed={"session_id": "sid-old", "killed_at": T0 + 125, "old_alive": False,
                                              "window_s": 77}), T0 + 126)
    check(st2["seat_restart"]["FOUNDRY"].get("window_s") == 77, "E6 reconciliation restores the kill-time window")


# ---- v3 does MORE (owner 2026-10-28 ~21:50 PDT: "All three. We don't want to waste time waiting.")

def test_v1_foundry_grace_is_30_s():
    with open(str(FIXTURE_ROOT / "rimflow/dispatcher_schedule.json"), encoding="utf-8") as f:
        live = json.load(f)
    g = SR.config(live).get("BENCH", {}).get("grace_s")
    check(isinstance(g, (int, float)) and 0 < g < 600,
          "V1 the live schedule gives BENCH a short restart grace, under 10 min (%s; the owner tunes it)" % g)


def _tx_file(name, recs):
    p = os.path.join(TMP, "v2_%s.jsonl" % name)
    with open(p, "w") as f:
        f.write("\n".join(json.dumps(r) for r in recs) + "\n")
    return p


def _u(ts, content, **kw):
    r = {"type": "user", "timestamp": ts, "message": {"role": "user", "content": content}}
    r.update(kw)
    return r


def test_v2_only_a_human_prompt_counts_as_new_input():
    """The dry request of 2026-10-29 was cancelled at 04:27:29Z by the Dispatcher's own ring (a Stop-hook
    task-notification). Machine and peer-seat input must never cancel a restart; a human prompt must."""
    end = {"type": "assistant", "timestamp": "2026-10-29T04:20:05Z", "message": {"stop_reason": "end_turn"}}
    human = _u("2026-10-29T04:20:00Z", "do the thing", origin={"kind": "human"}, promptSource="typed")
    machine = [
        _u("2026-10-29T04:27:29Z", "<task-notification>\n<summary>Stop hook feedback</summary>\n</task-notification>\n"
           "<system-reminder>\nStop hook blocking error from command \"Stop\": [RimFlow Dispatcher \u2014 a program, not "
           "a person; ring FOUNDRY-1-1]\n</system-reminder>",
           origin={"kind": "task-notification", "producer": "session-task"}, promptSource="system",
           turnOrigin="task_notification"),
        _u("2026-10-29T04:28:00Z", "<task-notification> <task-id>a1</task-id> done", origin={"kind": "task-notification"},
           promptSource="system", turnOrigin="task_notification"),
        _u("2026-10-29T04:28:10Z", 'Another Claude session sent a message: <cross-session-message from-name="CONDUCTOR" '
           'from-mode="bypass">\ngo\n</cross-session-message>', origin={"kind": "peer", "name": "CONDUCTOR"},
           promptSource="system", turnOrigin="peer"),
        _u("2026-10-29T04:28:20Z", 'Another Claude session sent a message: <cross-session-message '
           'from-name="AGENT BENCH \u25b6 ITEM_X" from-mode="bypass">\ngo\n</cross-session-message>',
           origin={"kind": "peer"}, promptSource="system", turnOrigin="peer"),
        _u("2026-10-29T04:28:30Z", "[RimFlow Dispatcher \u2014 a program, not a person; ring FOUNDRY-2-1]\nSeat FOUNDRY"),
        _u("2026-10-29T04:28:40Z", "[RimFlow seat restart] You are a FRESH FOUNDRY window"),
        _u("2026-10-29T04:28:50Z", "[Cross-session idle notice] \"bench-66\" is idle now", promptSource="system",
           turnOrigin="system"),
        _u("2026-10-29T04:29:00Z", "probe", promptSource="sdk", turnOrigin="sdk"),
        _u("2026-10-29T04:29:05Z", "scheduled probe", promptSource="system", turnOrigin="scheduled"),
    ]
    names = ["CONDUCTOR", "AGENT BENCH", "AGENT FOUNDRY"]
    s = SR.tx_summary(_tx_file("machine", [human, end] + machine + [end]), peers=names)
    check(s["last_user_at"] == SR._ts("2026-10-29T04:20:00Z"),
          "V2 rings, task notifications, seat peers (CONDUCTOR / AGENT BENCH), [RimFlow] prompts, sdk and scheduled "
          "input are not new input (last_user_at %s)" % SR._iso(s["last_user_at"] or 0))
    for i, h in enumerate([
            _u("2026-10-29T04:30:00Z", "stop that", origin={"kind": "human"}, promptSource="typed"),
            _u("2026-10-29T04:30:00Z", "queued words", origin={"kind": "human"}, promptSource="queued"),
            _u("2026-10-29T04:30:00Z", "legacy prompt with no origin"),
            _u("2026-10-29T04:30:00Z", 'Another Claude session sent a message: <cross-session-message from-name="OWNER" '
               'from-mode="bypass">\nGame is up\n</cross-session-message>', origin={"kind": "peer", "name": "OWNER"},
               promptSource="system", turnOrigin="peer")]):
        s = SR.tx_summary(_tx_file("human%d" % i, [human, end] + machine + [h, end]), peers=names)
        check(s["last_user_at"] == SR._ts("2026-10-29T04:30:00Z"),
              "V2 a human prompt still counts as new input (%d: %s)" % (i, h["message"]["content"][:30]))
    dflt = SR.peer_names()
    check("CONDUCTOR" in dflt and "AGENT BENCH" in dflt,
          "V2 the default peer names come from the schedule and include the Conductor's (%s)" % dflt)
    s = SR.tx_summary(_tx_file("dflt", [human, end] + machine + [end]))
    check(s["last_user_at"] == SR._ts("2026-10-29T04:20:00Z"),
          "V2 tx_summary with no peers argument still ignores the Conductor")


def test_v2_a_launched_run_is_not_his_input():
    """A detached run, a role run and a HanSolo run send a window messages; nobody typed one, so none may cancel a
    restart or count as his input. A message named OWNER is his, and HESTIA relays his words."""
    names = ["CONDUCTOR", "AGENT BENCH"]
    start = "2026-10-29T04:20:00Z"
    end = {"type": "assistant", "timestamp": "2026-10-29T04:20:05Z", "message": {"stop_reason": "end_turn"}}
    human = _u(start, "do the thing", origin={"kind": "human"}, promptSource="typed")

    def wrap(name):
        return ('<cross-session-message from="uds:/x.sock" from-name="%s" from-mode="bypass">\ngo\n'
                '</cross-session-message>' % name)

    def queued(name):
        return {"type": "attachment", "timestamp": "2026-10-29T04:30:00Z",
                "attachment": {"type": "queued_command", "commandMode": "prompt", "prompt": wrap(name),
                               "origin": {"kind": "peer", "name": name}}}
    for i, (name, his) in enumerate([("DETACHED BENCH RIMMANDRAKE_X", False),
                                     ("ROLE Operations rm-role-operations-1", False),
                                     ("SOLO: Ignition review", False), ("OWNER", True), ("HESTIA", True)]):
        p = _tx_file("run%d" % i, [human, end, queued(name), end])
        s = SR.tx_summary(p, peers=names)
        check(s["last_user_at"] == SR._ts("2026-10-29T04:30:00Z" if his else start),
              "V2 %s: a queued message %s his input (last_user_at %s)"
              % (name, "is" if his else "is not", SR._iso(s["last_user_at"] or 0)))
        got = len(SR.cursor_scan(p, 0, peers=names)["human"])
        check(got == (2 if his else 1), "V2 %s: the cancel cursor holds %d of his inputs" % (name, got))
        check(SR.is_his_prompt(wrap(name), names) is his, "V2 %s: the hook's prompt reads his=%s" % (name, his))
        e = _tx_file("enq%d" % i, [{"type": "queue-operation", "operation": "enqueue", "content": wrap(name),
                                    "timestamp": "2026-10-29T04:30:00Z"}])
        check(len(SR.undelivered(e, peers=names)) == int(his), "V2 %s: undelivered counts it his=%s" % (name, his))


def test_v2_no_ring_while_a_restart_is_pending():
    """A ring into a window whose restart is pending would start a new ticket in it (then busy -> failed). Rings wait
    while the restart is pending, but only for a bounded time, so a held restart cannot starve the seat."""
    sch = sched()
    st = fresh()
    st["seat_restart"] = {"FOUNDRY": {"state": "pending", "ts": T0, "session_id": "sid-old"}}
    why = SR.ring_hold(st, "FOUNDRY", sch, T0 + 20)
    check(bool(why), "V2 a fresh pending restart holds the Dispatcher's ring (%s)" % why)
    check(not SR.ring_hold(st, "FOUNDRY", sch, T0 + 10_000), "V2 a long-held pending restart no longer holds rings")
    st["seat_restart"]["FOUNDRY"]["state"] = "cancelled"
    check(not SR.ring_hold(st, "FOUNDRY", sch, T0 + 20), "V2 no restart pending -> rings as usual")
    st = fresh()
    st["seat_restart"] = {"FOUNDRY": {"state": "pending", "ts": T0, "session_id": "sid-old"}}
    st["seats"]["FOUNDRY"] = {"session_id": "sid-old", "idle_since": T0 - 10_000}
    o = obs()
    o.update({"peek": lambda seat: {"id": "SOME_ITEM", "needs": "offline"}, "events": lambda seat, since: [], "consumed": lambda seat, rid: None,
              "alive": lambda pid: True, "armed": lambda seat: {"session_id": "sid-old", "pid": 4242}})
    acts = D.decide(sch, st, o, T0 + 20, True)
    check("ring" not in dos(acts), "V2 the Dispatcher does not ring a seat whose restart is pending (%s)" % dos(acts))
    st["seat_restart"]["FOUNDRY"]["state"] = "cancelled"
    acts = D.decide(sch, st, o, T0 + 20, True)
    check("ring" in dos(acts), "V2 control: the same idle seat with no restart pending IS rung (%s)" % dos(acts))


def _request(sch, ctx, extra=(), seat="FOUNDRY", name="AGENT FOUNDRY"):
    """cmd_request on a simulated window whose transcript says ctx tokens -> (exit, printed, request written?)."""
    import contextlib
    import io
    saved = {k: getattr(SR, k) for k in ("unpublished_shard", "_schedule", "session_file", "helpers_of", "reg_start",
                                         "proc_start", "tx_summary", "last_human", "last_goodbye")}
    try:
        # his last message is the goodbye, ending at byte 100 of a 200-byte transcript (a Conductor request binds it)
        SR.last_human = lambda path, peers=None: (T0 - 5, {"message": {"content": "goodbye"}}, 100, 200)
        SR.last_goodbye = lambda path, is_bye, peers=None: (T0 - 5, {"message": {"content": "goodbye"}}, 100)
        SR.unpublished_shard = lambda seat, clone: None
        SR._schedule = lambda: sch
        SR.session_file = lambda pid: {"pid": pid, "sessionId": "sid-old", "name": name, "cwd": CLONE,
                                       "procStart": "77"}
        SR.helpers_of = lambda path, now=None, stale_s=None: []
        SR.reg_start = lambda sf: 77
        SR.proc_start = lambda pid: 77
        SR.tx_summary = lambda path, *a, **k: {"last_kind": "assistant_tool", "last_at": T0, "last_user_at": T0 - 5,
                                               "ctx_tokens": ctx}
        rp = SR.request_path(seat)
        if os.path.exists(rp):
            os.remove(rp)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = SR.main(["request", "--seat", seat, "--ticket", "T_DONE", "--pid", "4242", "--note", "landed x"]
                         + list(extra))
        return rc, out.getvalue(), os.path.exists(rp)
    finally:
        for k, v in saved.items():
            setattr(SR, k, v)


def test_v3_close_out_continues_while_context_is_ok():
    """FOUNDRY_IDLE_DIAGNOSE_CAP_STARVES_TRIAGE: one ring per sub-minute ticket spent the wake cap. Under the backstop
    the close-out writes NO request and tells the seat to pull its next ticket itself; over it, it asks for a fresh
    window."""
    raw = {"seats": {"FOUNDRY": {"session_name": "AGENT FOUNDRY", "clone": CLONE}},
           "seat_restart": {"enabled": True, "seats": {"FOUNDRY": {"backstop_ctx_tokens": 110_000}}}}

    def landed():
        # earlier tests write "landed x" to this same seat log: each call here is read as its own new entry
        try:
            with open(SR.seat_log_path("FOUNDRY"), encoding="utf-8") as f:
                return f.read().count("landed x")
        except OSError:
            return 0
    seen = [landed()]

    def call(*a, **k):      # _request, with the log count read after it
        r = _request(*a, **k)
        seen.append(landed())
        return r
    rc, out, wrote = call(raw, 60_000)
    check(rc == 0 and not wrote and "next --seat FOUNDRY" in out and "CONTEXT OK" in out,
          "V3 context 60k < 110k: no request written, the seat is told to run next (rc %s, wrote %s, %r)"
          % (rc, wrote, out[-200:]))
    rc, out, wrote = call(raw, 120_000)
    check(rc == 0 and wrote and "RESTART REQUESTED" in out,
          "V3 context 120k >= 110k: the fresh-window request is written (rc %s, wrote %s)" % (rc, wrote))
    rc, out, wrote = call(raw, None)
    check(rc == 0 and wrote, "V3 context UNMEASURED: ask for the fresh window (never continue blind) (wrote %s)" % wrote)
    rc, out, wrote = call(raw, 60_000, ["--fresh"])
    check(rc == 0 and wrote, "V3 --fresh asks for the fresh window whatever the context (wrote %s)" % wrote)
    raw["seat_restart"]["seats"]["FOUNDRY"]["grace_s"] = 30
    rc, out, wrote = call(raw, 120_000)
    check("30 s grace" in out, "V3 the request names the seat's configured grace, not the default (%r)" % out[-160:])
    check(all(b == a + 1 for a, b in zip(seen, seen[1:])) and len(seen) == 6,
          "V3 the note reaches the seat log once per call, whether or not a restart is requested (counts %s)" % seen)


# ---- Codex review 2026-10-29 (rev/out.txt P1 1 + 2)

def _ev(event, tid, ts, **kw):
    e = {"seat": "FOUNDRY", "event": event, "id": tid, "ts": ts}
    e.update(kw)
    return e


def test_w1_new_work_after_the_request_voids_it():
    """SEAT_RESTART_FIX_KILL_AFTER_NEW_WORK: a seat that took new work after its restart request (a ring, `next`, a
    peer-assigned ticket) and then idles at a turn boundary must not be killed by the stale request."""
    sch = sched()
    later = SR._iso(T0 + 10)
    for name, ev in [("lease take", _ev("lease", "NEW_TICKET_1", later, action="take")),
                     ("claim", _ev("claim", "NEW_TICKET_1", later)),
                     ("start", _ev("start", "NEW_TICKET_1", later)),
                     ("lease renew of another ticket", _ev("lease", "NEW_TICKET_1", later, action="renew"))]:
        st = fresh()
        run(sch, st, obs(request=req()), T0 + 1)
        a = run(sch, st, obs(work=[ev]), T0 + SR.DEFAULTS["grace_s"] + 5)
        check(state(st) == "cancelled" and "restart_kill" not in dos(a) and "restart_cancel" in dos(a),
              "W1 %s after the request -> void, never killed (%s %s)" % (name, state(st), dos(a)))
    st = fresh()
    run(sch, st, obs(request=req()), T0 + 1)
    a = run(sch, st, obs(work=[_ev("lease", "SOME_TICKET_DONE", later, action="release"),
                               _ev("close", "SOME_TICKET_DONE", later),
                               _ev("lease", "SOME_TICKET_DONE", later, action="renew")]),
            T0 + SR.DEFAULTS["grace_s"] + 5)
    check("restart_kill" in dos(a), "W1 control: the request's own ticket closing/releasing is not new work (%s)" % dos(a))
    st = fresh()
    run(sch, st, obs(request=req()), T0 + 1)
    a = run(sch, st, obs(work=None), T0 + SR.DEFAULTS["grace_s"] + 5)
    check(state(st) == "pending" and "restart_kill" not in dos(a),
          "W1 the seat's shard unreadable (UNMEASURED) holds, never kills (%s %s)" % (state(st), dos(a)))
    # machine rings alone still do not cancel (0cf054ade8): a ring transcript record with no new ledger work
    st = fresh()
    run(sch, st, obs(request=req()), T0 + 1)
    a = run(sch, st, obs(work=[]), T0 + SR.DEFAULTS["grace_s"] + 5)
    check("restart_kill" in dos(a), "W1 control: no new work and no human input -> the restart proceeds (%s)" % dos(a))
    # the reader: a real shard, events at or after the request's second, other seats ignored
    clone = os.path.join(TMP, "w1clone")
    shard = os.path.join(clone, "infrastructure", "state", "ledger", "events")
    os.makedirs(shard, exist_ok=True)
    with open(os.path.join(shard, "FOUNDRY.jsonl"), "w") as f:
        for e in [_ev("lease", "OLD", SR._iso(T0 - 5), action="take"), dict(_ev("claim", "X", later), seat="BENCH"),
                  _ev("lease", "NEW_TICKET_1", later, action="take")]:
            f.write(json.dumps(e) + "\n")
    got = SR.work_since(clone, "FOUNDRY", T0 + 0.5)
    check([e["id"] for e in got or []] == ["NEW_TICKET_1"],
          "W1 work_since reads the seat's own shard from the request's second on (%s)" % got)
    # NEGATIVE (GPT review 2026-11-01 #3): a torn or junk line may be the claim itself, so the reading is UNMEASURED,
    # never []; so is a work event whose time cannot be read
    with open(os.path.join(shard, "FOUNDRY.jsonl"), "a") as f:
        f.write('{"event": "claim", "seat": "FOUNDRY", "id": "TORN\n')
    check(SR.work_since(clone, "FOUNDRY", T0 + 0.5) is None, "W1 a junk line in the shard -> UNMEASURED (None), not []")
    with open(os.path.join(shard, "FOUNDRY.jsonl"), "w") as f:
        f.write(json.dumps(dict(_ev("claim", "NO_TS", later), ts="yesterday")) + "\n")
    check(SR.work_since(clone, "FOUNDRY", T0 + 0.5) is None, "W1 a work event with no readable time -> UNMEASURED")
    with open(os.path.join(shard, "FOUNDRY.jsonl"), "w") as f:
        f.write(json.dumps(dict(_ev("note", "NO_TS", later), ts="yesterday")) + "\n\n")
    check(SR.work_since(clone, "FOUNDRY", T0 + 0.5) == [], "W1 control: a non-work event's bad time and a blank line read")
    check(SR.work_since(os.path.join(TMP, "w1none"), "FOUNDRY", T0) == [], "W1 no shard yet -> no work (empty)")
    # NEGATIVE (SEATRESTART_AUDIT_WHOLE_FILE): the Conductor writes its work as seat CONDUCTOR into BENCH.jsonl; it is
    # BENCH's work. RELENTLESS events in the same shard are another holder's.
    with open(os.path.join(shard, "BENCH.jsonl"), "w") as f:
        for e in [dict(_ev("start", "C_WORK", later), seat="CONDUCTOR"), dict(_ev("start", "R_WORK", later), seat="RELENTLESS")]:
            f.write(json.dumps(e) + "\n")
    check([e["id"] for e in SR.work_since(clone, "BENCH", T0 + 0.5) or []] == ["C_WORK"],
          "W1 BENCH's work includes its CONDUCTOR alias, never RELENTLESS (%s)" % SR.work_since(clone, "BENCH", T0 + 0.5))
    # the kill-time re-check reads it again
    holds = SR.recheck_at_kill("FOUNDRY", sch, {"ts": T0, "ticket": "SOME_TICKET_DONE", "session_id": "sid-old"},
                               {"pid": 1, "sessionId": "sid-old", "cwd": CLONE},
                               paused=lambda: None,
                               work=lambda seat, ts: [_ev("lease", "NEW_TICKET_1", later, action="take")])
    check(any("new work" in h for h in holds), "W1 the kill-time re-check holds on new work (%s)" % holds)
    holds = SR.recheck_at_kill("FOUNDRY", sch, {"ts": T0, "ticket": "SOME_TICKET_DONE", "session_id": "sid-old"},
                               {"pid": 1, "sessionId": "sid-old", "cwd": CLONE},
                               paused=lambda: None,
                               work=lambda seat, ts: None)
    check(any("UNMEASURED" in h for h in holds), "W1 the kill-time re-check holds on an unreadable shard (%s)" % holds)


def test_w2_human_origin_beats_text_markers():
    """SEAT_RESTART_FIX_HUMAN_INPUT_MARKERS: the record's structural origin decides; text markers are only the fallback
    for a record that carries none. MEASURED 2026-10-29 over every bench/foundry transcript: no origin.kind human
    record carries a machine marker, every ring is a task-notification or an sdk prompt."""
    names = ["CONDUCTOR", "AGENT BENCH", "AGENT FOUNDRY"]
    for i, h in enumerate([
            _u("2026-10-29T04:30:00Z", "Explain \u201ca program, not a person\u201d", origin={"kind": "human"},
               promptSource="typed", turnOrigin="human"),
            _u("2026-10-29T04:30:00Z", "[RimFlow Dispatcher \u2014 a program, not a person; ring X] why did this fire?",
               origin={"kind": "human"}, promptSource="queued", turnOrigin="human"),
            _u("2026-10-29T04:30:00Z", "<task-notification> pasted by me", turnOrigin="human"),
            _u("2026-10-29T04:30:00Z", "[RimFlow pasted", promptSource="typed")]):
        check(SR._is_human_input(h, names), "W2 a human-origin prompt quoting a machine marker is human (%d)" % i)
    for i, m in enumerate([
            _u("2026-10-29T04:30:00Z", "[RimFlow Dispatcher \u2014 a program, not a person; ring X]"),
            _u("2026-10-29T04:30:00Z", "<task-notification> x", origin={"kind": "task-notification"},
               turnOrigin="human"),
            _u("2026-10-29T04:30:00Z", "plain words", origin={"kind": "human"}, promptSource="sdk")]):
        check(not SR._is_human_input(m, names),
              "W2 no structural origin -> text markers decide; a machine field anywhere wins (%d)" % i)


def test_w3_fleet_wake_prompt_is_not_human():
    """The first prompt of a fleet launch (install_wt_seat_profiles.WAKE_PROMPT, RESTART_WAKE_PROMPT) lands as a typed
    prompt, as a relaunch prompt does; nobody typed it. MEASURED in the review of 2026-12-04 (Part E): 8 such records in
    64 Conductor windows were read as his messages. A person who quotes the prompt among his own words stays human."""
    import install_wt_seat_profiles as W
    names = ["CONDUCTOR", "AGENT BENCH", "AGENT FOUNDRY"]
    for i, text in enumerate([W.WAKE_PROMPT["BENCH"], W.RESTART_WAKE_PROMPT.format(seat="FOUNDRY")]):
        r = _u("2026-12-04T10:00:00Z", text, origin={"kind": "human"}, promptSource="typed", turnOrigin="human")
        check(not SR._is_human_input(r, names), "W3 a fleet wake prompt is not his input (%d)" % i)
    r = _u("2026-12-04T10:00:00Z", "why did you say: " + W.WAKE_PROMPT["BENCH"], origin={"kind": "human"},
           promptSource="typed", turnOrigin="human")
    check(SR._is_human_input(r, names), "W3 control: his message that quotes the wake prompt is human")


# ---- CONDUCTOR_GOODBYE_DESIGN_FRESH_EACH_TIME: the Conductor (seat BENCH) restarts after his goodbye. BENCH has no
# doorbell (its Stop hook is FOUNDRY-only), so it verifies by the new window ending its first turn, and its relaunch
# prompt is the Conductor's wake, not the doorbell ritual.

BCLONE = os.path.join(TMP, "bench")
BLOG = os.path.join(TMP, "conductor", "log.md")


def bsched(**seat_kw):
    seat = {"kind": "conductor", "grace_s": 120, "goodbye_quiet_s": 600, "seat_log": BLOG, "backstop": True,
            "backstop_ctx_tokens": 120_000, "backstop_idle_s": 3600, "backstop_human_idle_s": 14_400}
    seat.update(seat_kw)
    s = {"seats": {"BENCH": {"enabled": True, "wake": False, "recover_dead": False, "session_name": "CONDUCTOR",
                             "session_aliases": ["AGENT BENCH"], "clone": BCLONE, "model": "fable"}},
         "seat_restart": {"enabled": True, "seats": {"BENCH": seat}},
         "ledger_notes": False, "publish": False}
    p = os.path.join(TMP, "bsched.json")
    with open(p, "w") as f:
        json.dump(SF.fill(s), f)
    return D.load_schedule(p)


def bsess(sid="sid-old", status="idle", pid=4242, name="CONDUCTOR"):
    return dict(sess(sid, status, pid, name), cwd=BCLONE)


def breq(ts=T0, sid="sid-old"):
    return dict(req(ts, sid), seat="BENCH", ticket="GOODBYE", reason="goodbye", tx_offset=0)


def bstate(st):
    return (st.get("seat_restart") or {}).get("BENCH", {}).get("state")


def test_g1_bench_relaunch_argv_is_the_conductor_wake():
    cfg = SR.config(bsched())["BENCH"]
    argv = SR.relaunch_argv("BENCH", cfg, "goodbye")
    import install_wt_seat_profiles as W
    import seat_model as SEAT_M
    want_model = SEAT_M.read_seat("conductor")["model"]
    check(argv[argv.index("--name") + 1] == "CONDUCTOR" and argv[argv.index("--remote-control") + 1] == "CONDUCTOR"
          and argv[argv.index("--model") + 1] == want_model,
          "G1 BENCH relaunch: --name/--remote-control CONDUCTOR, --model %s (%s)" % (want_model, argv[:-1]))
    launch = W.LAUNCH.format(script=W.BOUNDED.format(home=BCLONE), label="CONDUCTOR", model=want_model,
                             effort=W.seat_effort("BENCH"))
    launch = [x.strip("'") for x in launch.split()]
    check(argv[:-1] == launch, "G1 BENCH relaunch argv is the WT profile's own LAUNCH line (%s vs %s)" % (argv[:-1], launch))
    check(argv[argv.index("--effort") + 1] == "medium",
          "G1 BENCH relaunch: the Conductor window restarts at medium, the owner's order of 2026-12-05 (%s)"
          % argv[argv.index("--effort") + 1])
    p = argv[-1]
    check("Conductor" in p and "seat_restart.py wake --seat CONDUCTOR" in p and "doorbell" not in p
          and "status report" in p and "v3" not in p,
          "G1 the BENCH first prompt is the Conductor wake, not the doorbell ritual, and orders no status report (%r)" % p)
    f = SR.relaunch_argv("FOUNDRY", SR.config(sched())["FOUNDRY"])[-1]
    check("doorbell" in f and "Conductor" not in f, "G1 control: FOUNDRY keeps its doorbell prompt (%r)" % f[:80])


def test_g2_bench_restart_holds_on_helpers_input_owner_and_reply():
    sch = bsched()
    late = T0 + 605                      # past goodbye_quiet_s (600 s; review 2 P0-1), not just the 120 s grace
    st = fresh()
    a = run(sch, st, obs(sessions=[bsess(name="CONDUCTOR ▶ SOME_ITEM")], request=breq()), T0 + 1)
    check(bstate(st) == "pending" and "restart_kill" not in dos(a), "G2 a goodbye request is pending through the grace")
    a = run(sch, st, obs(sessions=[bsess()]), T0 + 60)
    check(bstate(st) == "pending" and "restart_kill" not in dos(a), "G2 inside the 120 s grace: no kill (%s)" % dos(a))
    a = run(sch, st, obs(sessions=[bsess()], helpers=[{"id": "agent-h1", "alive": True, "last_at": late}]), late)
    check(bstate(st) == "pending" and "restart_kill" not in dos(a)
          and any("helper" in (x.get("why") or "") for x in a), "G2 a live helper of the Conductor holds the kill (%s)" % a[-1:])
    a = run(sch, st, obs(sessions=[bsess()], helpers=None), late)
    check(bstate(st) == "pending" and "restart_kill" not in dos(a), "G2 helper inventory UNMEASURED holds the kill")
    # owner 2026-11-01: nothing but a helper/bridge/PAUSE holds a goodbye; mid-reply and new text do not
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], request=breq()), T0 + 1)
    a = run(sch, st, obs(sessions=[bsess(status="busy")], tx={"last_kind": "assistant_tool", "last_at": late - 1}), late)
    check("restart_kill" in dos(a), "G2 the window mid-reply IS killed at the countdown end (%s)" % dos(a))
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], request=breq()), T0 + 1)
    a = run(sch, st, obs(sessions=[bsess()], tx={"last_user_at": T0 + 90, "last_kind": "assistant_end",
                                                  "last_at": T0 + 95}), late)
    check(bstate(st) != "cancelled" and "restart_kill" in dos(a),
          "G2 he wrote again during the grace -> still killed on time (%s)" % dos(a))
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], request=breq()), T0 + 1)
    a = run(sch, st, obs(sessions=[bsess()]), late)
    k = [x for x in a if x["do"] == "restart_kill"]
    check(len(k) == 1 and k[0]["session_names"] == ["CONDUCTOR", "AGENT BENCH"] and "Conductor" in k[0]["argv"][-1],
          "G2 control: grace over, nothing held, quiet -> one kill carrying the Conductor relaunch (%s)" % dos(a))
    st = fresh()
    run(sch, st, obs(sessions=[bsess(), bsess(sid="sid-2", pid=9, name="AGENT BENCH")], request=breq()), T0 + 1)
    check(bstate(st) == "cancelled", "G2 two windows answer to the Conductor's names -> cancelled, never a guess")


def test_g3_bench_verifies_by_the_first_turn_not_the_doorbell():
    sch = bsched()

    def kst():
        st = fresh()
        st["seat_restart"] = {"BENCH": {"state": "killed", "session_id": "sid-old", "pid": 4242, "killed_at": T0 + 200,
                                        "ts": T0, "source": "request", "ticket": "GOODBYE"}}
        return st
    st = kst()
    new = [bsess(sid="sid-new", pid=5555)]
    run(sch, st, obs(sessions=new, intile={"at": T0 + 205}), T0 + 230)
    check(bstate(st) == "relaunched", "G3 a new CONDUCTOR window -> relaunched")
    a = run(sch, st, obs(sessions=new, tx={"last_kind": "assistant_tool", "last_at": T0 + 240}), T0 + 250)
    check(bstate(st) == "relaunched", "G3 the fresh window still in its first turn -> not yet verified")
    a = run(sch, st, obs(sessions=new, tx={"last_kind": "assistant_end", "last_at": T0 + 100}), T0 + 260)
    check(bstate(st) == "relaunched", "G3 a turn end OLDER than the relaunch is not the new window's (stale read)")
    a = run(sch, st, obs(sessions=new, tx={"last_kind": "assistant_end", "last_at": T0 + 290}), T0 + 300)
    check(bstate(st) == "verified" and "restart_verified" in dos(a),
          "G3 the fresh Conductor ended its first turn -> verified with no doorbell (%s)" % dos(a))
    st = kst()
    run(sch, st, obs(sessions=new), T0 + 230)
    late = T0 + 230 + SR.DEFAULTS["arm_s"] + 1
    a = run(sch, st, obs(sessions=new, tx={"last_kind": "assistant_tool", "last_at": T0 + 205}), late)
    check(bstate(st) == "failed" and any(x["do"] == "alarm" for x in a),
          "G3 never ended a turn and silent for arm_s -> failed + alarm")
    # 2026-11-26 17:51Z: a live Conductor window worked its first turn for 40 min; arm_s alone alarmed it as dead
    st = kst()
    run(sch, st, obs(sessions=new), T0 + 230)
    a = run(sch, st, obs(sessions=new, tx={"last_kind": "assistant_tool", "last_at": late - 60}), late)
    check(bstate(st) == "relaunched" and not [x for x in a if x["do"] == "alarm"],
          "G3 still writing its first turn at arm_s -> not failed (%s)" % dos(a))
    a = run(sch, st, obs(sessions=new, tx={"last_kind": "assistant_end", "last_at": late + 30}), late + 60)
    check(bstate(st) == "verified", "G3 and verified when that first turn ends")
    st = killed_state(fresh())
    run(sched(), st, obs(sessions=[sess(sid="sid-new", pid=5555)]), T0 + 230)
    run(sched(), st, obs(sessions=[sess(sid="sid-new", pid=5555)], tx={"last_kind": "assistant_end", "last_at": T0 + 290}),
        T0 + 300)
    check(state(st) == "relaunched", "G3 mutation control: a doorbell seat (FOUNDRY) is NOT verified by a turn end")


def test_g4_bench_backstop_only_after_long_human_idle():
    sch = bsched()
    over = {"ctx_tokens": 150_000, "last_kind": "assistant_end", "last_at": T0 - 4000}
    for lu, why in ((T0 - 600, "he wrote 10 min ago"), (None, "no human message readable (fails closed)"),
                    (T0 - 14_000, "he wrote 3.9 h ago")):
        st = fresh()
        run(sch, st, obs(sessions=[bsess()], tx=dict(over, last_user_at=lu), last_human=(lu, {}, 10, 100)), T0)
        check(bstate(st) is None, "G4 BENCH backstop does not fire: %s" % why)
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], tx=dict(over, last_user_at=T0 - 15_000), last_human=(T0 - 15_000, {}, 10, 100)), T0)
    check(bstate(st) == "pending" and st["seat_restart"]["BENCH"]["source"] == "backstop",
          "G4 control: context over, idle 1 h, no human message for 4 h+ -> backstop pending")
    st = fresh()
    run(sched(), st, obs(tx={"ctx_tokens": 130_000, "last_at": T0 - 2000, "last_user_at": None}), T0)
    check(state(st) == "pending", "G4 FOUNDRY (no backstop_human_idle_s) is unchanged by the human-idle gate")


def test_g5_live_schedule_has_the_conductor_entry():
    with open(str(FIXTURE_ROOT / "rimflow/dispatcher_schedule.json"), encoding="utf-8") as f:
        live = json.load(f)
    raw = ((live.get("seat_restart") or {}).get("seats") or {}).get("BENCH") or {}
    # judged as it would run with enabled forced true, so a later off switch does not blind this test
    on = json.loads(json.dumps(live))
    on["seat_restart"]["seats"]["BENCH"]["enabled"] = True
    c = SR.config(on).get("BENCH") or {}
    check(c.get("kind") == "conductor" and c.get("session_name") == "CONDUCTOR" and c.get("model") == "claude-fable-5-2"
          and c.get("clone") == "/home/mandrake/rm/bench", "G5 the live schedule restarts BENCH as the Conductor (%s)"
          % {k: c.get(k) for k in ("kind", "session_name", "model", "clone")})
    check(isinstance(c.get("goodbye_quiet_s"), (int, float)) and 0 <= c["goodbye_quiet_s"] < 600,
          "G5 BENCH goodbye fires within minutes (%s; shipped 0 = instantly; grace_s never times a goodbye)" % c.get("goodbye_quiet_s"))
    check(c.get("backstop") is not True or ((c.get("backstop_human_idle_s") or 0) >= 1200
                                            and (c.get("backstop_idle_s") or 0) >= 1800),
          "G5 a BENCH backstop waits >= 20 min (AFK, owner 2026-12-07) without a human message and >= 30 min idle (%s / %s)"
          % (c.get("backstop_human_idle_s"), c.get("backstop_idle_s")))
    nh = (live.get("no_handoff") or {}).get("conductor_log") or D.no_handoff_rule(live).get("conductor_log")
    check(c.get("seat_log") == nh, "G5 the close-out note goes to the Conductor log (%s vs %s)" % (c.get("seat_log"), nh))
    ph = raw.get("goodbye_phrases") or []
    need = {"goodbye", "bye", "gn", "good night", "done for now", "thats all"}
    check(need <= set(ph), "G5 goodbye_phrases carry the ruled list (missing %s)" % sorted(need - set(ph)))
    check(all(raw.get(k) for k in ("_why", "_why_backstop")), "G5 the BENCH entry explains itself (_why, _why_backstop)")
    check((SR.config(live).get("FOUNDRY") or {}).get("kind", "doorbell") == "doorbell", "G5 FOUNDRY stays a doorbell seat")


def test_gc_a_cancelled_goodbye_alarms_the_conductor():
    """GOODBYE_CANCEL_FIX_PEER_ATE_THE_NIGHT (2026-11-01): a peer's message cancelled his goodbye with one journal line,
    and the window ran all night. Text no longer cancels a goodbye (G2), but a stale request, an ambiguous window or a
    changed pid still does. Each such cancel alarms the Conductor log, so a goodbye never dies unseen."""
    sch = bsched()

    def bye_alarm(a):
        return [x for x in a if x["do"] == "alarm" and x.get("kind") == "restart:BENCH:goodbye_cancelled"
                and x.get("conductor_log") and x.get("note")]
    st = fresh()
    a = run(sch, st, obs(sessions=[bsess()], request=breq()), T0 + SR.DEFAULTS["request_max_age_s"] + 60)
    check(bstate(st) == "cancelled" and bye_alarm(a), "GC a stale goodbye request is cancelled AND alarmed (%s)" % dos(a))
    st = fresh()
    a = run(sch, st, obs(sessions=[bsess(), bsess(sid="sid-2", pid=9, name="AGENT BENCH")], request=breq()), T0 + 1)
    check(bstate(st) == "cancelled" and bye_alarm(a), "GC two Conductor windows: the goodbye is cancelled AND alarmed (%s)" % dos(a))
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], request=breq()), T0 + 1)
    a = run(sch, st, obs(sessions=[bsess(pid=777)]), T0 + 605)      # past the fixture's 600 s countdown
    check(bstate(st) == "cancelled" and bye_alarm(a), "GC a goodbye whose window pid changed is cancelled AND alarmed (%s)" % dos(a))
    st = fresh()
    a = run(sched(), st, obs(sessions=[sess()], request=req()), T0 + SR.DEFAULTS["request_max_age_s"] + 60)
    check(state(st) == "cancelled" and not [x for x in a if "goodbye_cancelled" in (x.get("kind") or "")],
          "GC control: a doorbell seat's stale request cancels with no goodbye alarm (%s)" % dos(a))


def test_g6_wake_lists_his_messages_after_the_goodbye():
    import contextlib
    import io
    home = os.path.join(TMP, "claude_home")
    os.environ["CLAUDE_CONFIG_DIR"] = home
    sch = bsched()
    saved = SR._schedule
    try:
        SR._schedule = lambda: sch
        tx = SR.transcript_path(BCLONE, "sid-bye")
        os.makedirs(os.path.dirname(tx), exist_ok=True)
        with open(tx, "w") as f:
            first = json.dumps(_u("1970-01-12T13:45:00Z", "goodbye", origin={"kind": "human"}, promptSource="typed"))
            f.write(first + "\n")
            for r in (
                      _u("1970-01-12T13:47:00Z", "oh and park the hose test", origin={"kind": "human"},
                         promptSource="typed"),
                      _u("1970-01-12T13:47:30Z", "[RimFlow Dispatcher - a program, not a person; ring]",
                         origin={"kind": "task-notification"}, promptSource="system")):
                f.write(json.dumps(r) + "\n")
        os.makedirs(os.path.dirname(BLOG), exist_ok=True)
        with open(BLOG, "w") as f:
            f.write("## earlier\nconductor note ABC\n")
        SR.write_killed("BENCH", {"seat": "BENCH", "session_id": "sid-bye", "killed_at": T0 + 300,
                                  "req_ts": SR._ts("1970-01-12T13:46:00Z"), "ticket": "GOODBYE", "gen": "g6",
                                  "tx_path": tx, "tx_offset": len(first) + 1})
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(SR, "_live_jobs", return_value=[]):
            rc = SR.main(["wake", "--seat", "BENCH", "--gen", "g6"])
        o = _replay_only(out.getvalue())
    finally:
        SR._schedule = saved
        os.environ.pop("CLAUDE_CONFIG_DIR", None)
    check(rc == 0 and "conductor note ABC" not in o and "wake --seat BENCH --full" in o,
          "G6 the compact wake points to the full log instead of printing it (%r)" % o[:120])
    # only the section of his messages: the rest of the wake prints the live queue, whose titles may say "a program"
    # (RIMMANDRAKE_STUDY_STUCK_ITEMS_HE_ASKS_WHO_UNSTICKS_THEM's wait made this red on 2026-11-26)
    his = o.split("== his messages to the old window")[-1].split("\n== ")[0] if "== his messages to the old window" in o else ""
    check("park the hose test" in his and "goodbye\n" not in his and "a program" not in his,
          "G6 wake lists his messages to the old window after the request, and only his (%r)" % (his or o[-400:]))
    check("doorbell" not in o, "G6 the Conductor wake does not tell it to wait for a doorbell")


def test_g7_killed_record_carries_the_request_time():
    sch = bsched()
    calls = []
    fx = {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "CONDUCTOR", "status": "idle"},
          "kill": lambda pid, start=None: "SIGTERM", "write_killed": lambda seat, rec: calls.append(rec),
          "recheck": lambda *a: [], "start": lambda pid: 77, "final": lambda *a: []}
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], request=breq()), T0 + 1)
    a = [x for x in run(sch, st, obs(sessions=[bsess()]), T0 + 605) if x["do"] == "restart_kill"][0]
    SR.execute(a, sch, st, True, T0 + 610, fx)
    check(calls and calls[0].get("req_ts") == T0, "G7 the killed record carries the request time (%s)" % calls[:1])


def test_g8_bench_request_logs_to_the_conductor_log():
    raw = bsched()
    rc, out, wrote = _request(raw, 30_000, ["--fresh"], seat="BENCH", name="CONDUCTOR")
    check(rc == 0 and wrote and "RESTART REQUESTED" in out, "G8 a goodbye request (--fresh) is written at any context")
    with open(BLOG, encoding="utf-8") as f:
        log = f.read()
    check("landed x" in log, "G8 the close-out note lands in the Conductor log, not seat_log/BENCH.md")


def test_g8b_recovery_does_not_replay_what_a_dead_window_answered():
    """Codex closeout review #3: fresh window A answered H1, then died owing H2. Window B reads H2 only."""
    import contextlib
    import io
    root = os.path.join(TMP, "g8b")
    os.makedirs(os.path.join(root, "restart"))
    a = _tx_file("g8b_a", [_u("1970-01-12T13:50:00Z", "ANSWERED_H1", origin={"kind": "human"}, promptSource="typed"),
                           {"type": "assistant", "timestamp": "1970-01-12T13:50:30Z", "message": {"stop_reason": "end_turn"}},
                           _u("1970-01-12T13:51:00Z", "OWED_H2", origin={"kind": "human"}, promptSource="typed")])
    old = _tx_file("g8b_old", [_u("1970-01-12T13:45:00Z", "goodbye", origin={"kind": "human"}, promptSource="typed")])
    rec = {"seat": "BENCH", "session_id": "sid-old", "killed_at": T0, "req_ts": T0, "gen": "g", "tx_path": old,
           "tx_offset": os.path.getsize(old), "woken_tx": a}
    real = SR.transcript_for
    out = io.StringIO()
    try:
        SR.transcript_for = lambda me, cfg: "/tx/" + me["sessionId"]
        with contextlib.redirect_stdout(out):
            SR._wake_conductor("BENCH", SR.config(bsched())["BENCH"], rec, root=root, me={"sessionId": "b"})
    finally:
        SR.transcript_for = real
    check("OWED_H2" in out.getvalue() and "ANSWERED_H1" not in out.getvalue(),
          "G8b the wake gives the unanswered message and not the answered one (%r)" % out.getvalue()[:300])


def test_wake_never_overwrites_a_newer_restart_record():
    """NEGATIVE (GPT round 3): wake N must not write its record over restart N+1's, written while N read."""
    import contextlib
    import io
    root = os.path.join(TMP, "wake_newer")
    os.makedirs(os.path.join(root, "restart"))
    old = _tx_file("wake_newer_old", [_u("1970-01-12T13:45:00Z", "goodbye", origin={"kind": "human"}, promptSource="typed")])
    rec = {"seat": "BENCH", "session_id": "sid-old", "killed_at": T0, "req_ts": T0, "gen": "gN", "tx_path": old,
           "tx_offset": os.path.getsize(old)}
    SR.write_killed("BENCH", dict(rec, gen="gN1", session_id="sid-new"), root)
    real = SR.transcript_for
    try:
        SR.transcript_for = lambda me, cfg: "/tx/" + me["sessionId"]
        with contextlib.redirect_stdout(io.StringIO()):
            SR._wake_conductor("BENCH", SR.config(bsched())["BENCH"], rec, root=root, me={"sessionId": "b"})
    finally:
        SR.transcript_for = real
    got = SR._read_json(SR.killed_path("BENCH", root)) or {}
    check(got.get("gen") == "gN1" and not got.get("woken_at"), "a wake leaves a newer restart's record alone (%s)" % got)


def test_undelivered_peer_wrapper_is_not_his():
    """NEGATIVE (GPT round 4): an enqueue has no origin, so a queued cross-session message from a peer seat must be
    judged by its from-name, never replayed as the owner's prompt. Control: his own queued prompt still counts."""
    p = os.path.join(TMP, "undelivered_peer.jsonl")
    peer = '<cross-session-message from="uds:/x.sock" from-name="CONDUCTOR" from-mode="bypass">\nDo X\n</cross-session-message>'
    with open(p, "w") as f:
        for c in (peer, "please check the build"):
            f.write(json.dumps({"type": "queue-operation", "operation": "enqueue", "timestamp": "1970-01-12T13:50:00Z",
                                "sessionId": "s", "content": c}) + "\n")
    got = [SR._text(r) for r in SR.undelivered(p, peers=["CONDUCTOR"])]
    check(got == ["please check the build"], "undelivered: a peer's queued wrapper is not his, his prompt is (%s)" % got)


def test_g8c_a_recovered_message_is_not_replayed_after_the_next_message():
    """Codex review at 96e854cc, goodbye #2: B recovers X and answers it, takes Y and dies. C gets Y, not X.
    If B died before ending a turn, C must still get X."""
    import contextlib
    import io
    def iso(t):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))

    for answered_x in (True, False):
        root = os.path.join(TMP, "g8c%d" % answered_x)
        os.makedirs(os.path.join(root, "restart"))
        old = _tx_file("g8c_old%d" % answered_x, [_u("1970-01-12T13:45:00Z", "goodbye", origin={"kind": "human"},
                                                     promptSource="typed")])
        off = os.path.getsize(old)
        with open(old, "a") as f:
            f.write(json.dumps(dict(_u("1970-01-12T13:46:00Z", "OLD_NOTE", origin={"kind": "human"}, promptSource="typed"),
                                    uuid="u-old")) + "\n")
        a = _tx_file("g8c_a%d" % answered_x, [dict(_u("1970-01-12T13:50:00Z", "NOTE_X", origin={"kind": "human"},
                                                      promptSource="typed"), uuid="u-x")])
        rec = {"seat": "BENCH", "session_id": "sid-old", "killed_at": T0, "req_ts": T0, "gen": "g", "tx_path": old,
               "tx_offset": off, "woken_tx": a}
        b = os.path.join(TMP, "g8c_b%d.jsonl" % answered_x)
        open(b, "w").close()
        real = SR.transcript_for
        try:
            SR.transcript_for = lambda me, cfg: {"b": b}.get(me["sessionId"], "/tx/" + me["sessionId"])
            first = io.StringIO()
            with contextlib.redirect_stdout(first):
                SR._wake_conductor("BENCH", SR.config(bsched())["BENCH"], rec, root=root, me={"sessionId": "b"})
            check("NOTE_X" in first.getvalue() and "OLD_NOTE" in first.getvalue(), "G8c B recovers X and the old note")
            r2 = SR._read_json(SR.killed_path("BENCH", root))
            later = iso(r2["woken_at"] + 5)
            recs = [{"type": "assistant", "timestamp": later, "message": {"stop_reason": "end_turn"}}] if answered_x else []
            recs.append(dict(_u(iso(r2["woken_at"] + 9), "NOTE_Y", origin={"kind": "human"}, promptSource="typed"), uuid="u-y"))
            with open(b, "w") as f:
                f.write("".join(json.dumps(x) + "\n" for x in recs))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                SR._wake_conductor("BENCH", SR.config(bsched())["BENCH"], r2, root=root, me={"sessionId": "c"})
        finally:
            SR.transcript_for = real
        o = out.getvalue()
        check("NOTE_Y" in o, "G8c C gets Y (%r)" % o[:300])
        check(("NOTE_X" in o) != answered_x and ("OLD_NOTE" in o) != answered_x,
              "G8c X and the old note come back only if B never ended a turn on them (ended=%s, %r)" % (answered_x, o[:300]))


def test_g9_wt_bench_keeps_the_conductor_wake_under_seat_loop():
    import install_wt_seat_profiles as W
    real = W.restart_seats
    try:
        W.restart_seats = lambda path=None: {"BENCH"}
        b = W.build("BENCH")[0]["commandline"]
    finally:
        W.restart_seats = real
    check("seat_loop.sh BENCH " in b and "Fresh CONDUCTOR window" in b and "doorbell" not in b,
          "G9 WT: BENCH under seat_loop keeps its Conductor wake prompt (%s)" % b[-200:])
    # The FOUNDRY doorbell control went with its tile (255013e116, owner card 2026-11-05): no doorbell tile is left.


# ---------------------------------------------------------------------------------------------------------------------
# Blind review round 1 (v3_review/blind/goodbye/review.md): each test fails on the code before the fix.

H_HOME = os.path.join(TMP, "claude_home_h")


def _hu(iso, text, **kw):
    return _u(iso, text, origin={"kind": "human"}, promptSource="typed", **kw)


def _ha(iso, stop="end_turn", pad=0):
    return {"type": "assistant", "timestamp": iso,
            "message": {"role": "assistant", "stop_reason": stop, "content": [{"type": "text", "text": "x" * pad}],
                        "usage": {"input_tokens": 10}}}


def _bt(sid, recs):
    """A BENCH transcript at the path transcript_for() resolves (CLAUDE_CONFIG_DIR = H_HOME) -> (path, line ends)."""
    os.environ["CLAUDE_CONFIG_DIR"] = H_HOME
    p = SR.transcript_path(BCLONE, sid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    ends, n = [], 0
    with open(p, "w", encoding="utf-8") as f:
        for r in recs:
            line = json.dumps(r) + "\n"
            f.write(line)
            n += len(line.encode("utf-8"))
            ends.append(n)
    return p, ends


GB = "1970-01-12T13:45:00Z"           # the goodbye (T0 is 1970-01-12T13:46:40Z)
GB_T = SR._ts(GB)


def _brequest(recs, extra=("--fresh",), unpub=None):
    """cmd_request in the BENCH window over a REAL transcript file (only identity and git are faked)."""
    import contextlib
    import io
    _bt("sid-old", recs)
    sch = bsched()
    saved = {k: getattr(SR, k) for k in ("unpublished_shard", "_schedule", "session_file", "helpers_of", "reg_start",
                                         "proc_start")}
    try:
        SR.unpublished_shard = lambda seat, clone: unpub
        SR._schedule = lambda: sch
        SR.session_file = lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "CONDUCTOR", "cwd": BCLONE,
                                       "procStart": "77"}
        SR.helpers_of = lambda path, now=None, stale_s=None: []
        SR.reg_start = lambda sf: 77
        SR.proc_start = lambda pid: 77
        rp = SR.request_path("BENCH")
        if os.path.exists(rp):
            os.remove(rp)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = SR.main(["request", "--seat", "BENCH", "--ticket", "GOODBYE", "--reason", "goodbye", "--pid", "4242",
                          "--note", "n"] + list(extra))
        return rc, out.getvalue(), SR._read_json(rp)
    finally:
        for k, v in saved.items():
            setattr(SR, k, v)


def test_h1_cancel_window_starts_at_the_goodbye_not_the_request():
    # owner 2026-11-01: text after the goodbye does not refuse the request; it binds his LAST goodbye
    rc, out, rq = _brequest([_hu(GB, "Good night!"), _ha("1970-01-12T13:45:10Z", "tool_use"),
                             _hu("1970-01-12T13:45:30Z", "wait, continue with the hose"),
                             _ha("1970-01-12T13:46:00Z", "tool_use")])
    p0, ends0 = _bt("sid-old", [_hu(GB, "Good night!"), _ha("1970-01-12T13:45:10Z", "tool_use"),
                                _hu("1970-01-12T13:45:30Z", "wait, continue with the hose"),
                                _ha("1970-01-12T13:46:00Z", "tool_use")])
    check(rc == 0 and rq and rq.get("input_ts") == GB_T and rq.get("tx_offset") == ends0[0],
          "H1 a message after the goodbye does not refuse the request: cursor just past the goodbye (%s, %s)"
          % (rc, out.strip()[-120:]))
    rc, out, rq = _brequest([_hu(GB, "Good night!"), _hu("1970-01-12T13:45:30Z", "second thought"),
                             _hu("1970-01-12T13:46:00Z", "Good night!")])
    p1, ends1 = _bt("sid-old", [_hu(GB, "Good night!"), _hu("1970-01-12T13:45:30Z", "second thought"),
                                _hu("1970-01-12T13:46:00Z", "Good night!")])
    check(rc == 0 and rq and rq.get("tx_offset") == ends1[2], "H1 two goodbyes: the request binds his LAST one")
    rc, out, rq = _brequest([_hu(GB, "just a message"), _ha("1970-01-12T13:45:10Z", "tool_use")])
    check(rc == 3 and rq is None and "REFUSED" in out, "H1 no goodbye at all: REFUSED (%s)" % out.strip()[-100:])
    rc, out, rq = _brequest([_hu("1970-01-12T10:00:00Z", "Good night!"), _hu("1970-01-12T13:45:30Z", "more work")])
    check(rc == 3 and rq is None and "REFUSED" in out, "H1 a goodbye over request_max_age_s before his last message: REFUSED")
    rc, out, rq = _brequest([_hu(GB, "Good night!"), _ha("1970-01-12T13:45:10Z", "tool_use")])
    p, ends = _bt("sid-old", [_hu(GB, "Good night!"), _ha("1970-01-12T13:45:10Z", "tool_use")])
    check(rc == 0 and rq and rq.get("input_ts") == GB_T and rq.get("tx_offset") == ends[0],
          "H1 the request binds the goodbye: input_ts %s, cursor %s (want %s, %s)" % (
              (rq or {}).get("input_ts"), (rq or {}).get("tx_offset"), GB_T, ends[0]))
    # a human message between the goodbye and the request time does not cancel the pending restart
    sch, st = bsched(), fresh()
    r = dict(breq(), input_ts=GB_T, tx_offset=ends[0])
    run(sch, st, obs(sessions=[bsess()], request=r, tx={"last_user_at": GB_T + 20}), T0 + 1)
    check(bstate(st) == "pending", "H1 input after the goodbye but before the request ts does not cancel (%s)" % bstate(st))


def test_h2_cancel_evidence_survives_a_long_tail():
    # P0-2: his "stop" followed by > 4 MiB of output must still cancel; tx_summary's tail cannot see it
    big = [_ha("1970-01-12T13:45:%02dZ" % (20 + i), "tool_use", pad=600_000) for i in range(8)]
    p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _hu("1970-01-12T13:45:15Z", "no wait, keep going")] + big
                  + [_ha("1970-01-12T13:46:00Z")])
    tail = SR.tx_summary(p)
    check(tail and tail.get("last_user_at") is None, "H2 control: the 4 MiB tail cannot see his message (%s)" % (
        (tail or {}).get("last_user_at")))
    hs = SR.human_since_offset(p, ends[0])
    check(hs and "keep going" in SR._text(hs[0]), "H2 the cursor scan from the goodbye finds it (%s)" % (hs and len(hs)))
    check(SR.human_since_offset(p, ends[-1] + 10) is None, "H2 a cursor past EOF (truncated) is UNMEASURED")
    sch, st = bsched(), fresh()
    r = dict(breq(), input_ts=GB_T, tx_offset=ends[0])
    o = obs(sessions=[bsess()], request=r, tx={"last_user_at": None})
    o["seat_restart"]["cursor"] = lambda seat, s, rs: SR.cursor_scan(p, rs.get("tx_offset"))
    a = run(sch, st, o, T0 + 1)
    check(bstate(st) == "pending", "H2 decide() does not cancel on what the cursor scan finds (%s)" % bstate(st))
    a = run(sch, st, o, T0 + 700)
    check("restart_kill" in dos(a), "H2 and the countdown still kills (%s)" % dos(a))
    sch, st = bsched(), fresh()
    o = obs(sessions=[bsess()], request=r, tx={"last_user_at": None})
    o["seat_restart"]["cursor"] = lambda seat, s, rs: None
    run(sch, st, o, T0 + 1)
    a = run(sch, st, o, T0 + 700)
    check("restart_kill" in dos(a), "H2 a goodbye reads no cursor: UNMEASURED cursor does not hold the countdown (%s)" % dos(a))
    sch, st = bsched(), fresh()
    o = obs(sessions=[bsess()], request=dict(breq(), tx_offset=None), tx={"last_user_at": None})
    run(sch, st, o, T0 + 1)
    a = run(sch, st, o, T0 + 700)
    check("restart_kill" in dos(a), "H2 a goodbye request with no cursor still reaches the kill (%s)" % dos(a))
    rs = {"ts": T0, "cancel_after": GB_T, "tx_offset": ends[0], "source": "request"}
    holds = SR.recheck_at_kill("BENCH", sch, rs, bsess(),
                               paused=lambda: None, work=lambda s_, ts: [])
    check(not any("keep going" in h or "new input" in h for h in holds), "H2 the kill-time re-check ignores input after the cursor (%s)"
          % holds)


def test_h3_final_fence_after_the_killed_record():
    # P0-3 (narrowed): one more cursor read after the killed record is written, right before the signal
    sch = bsched()
    kills, recs = [], []
    fx = {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "CONDUCTOR", "status": "idle"},
          "kill": lambda pid, start=None: kills.append(pid) or "SIGTERM", "write_killed": lambda seat, rec: recs.append(json.loads(json.dumps(rec))),
          "recheck": lambda *a: [], "start": lambda pid: 77, "final": lambda *a: ["new input at 13:47 (fence)"]}
    st = fresh()
    r = dict(breq(), input_ts=GB_T, tx_offset=0)
    o = obs(sessions=[bsess()], request=r)
    o["seat_restart"]["human_since"] = lambda *a: []
    run(sch, st, o, T0 + 1)
    a = [x for x in run(sch, st, o, T0 + 605) if x["do"] == "restart_kill"]
    res = SR.execute(a[0], sch, st, True, T0 + 610, fx) if a else "no kill action"
    check(not kills and recs and recs[-1].get("aborted") and bstate(st) == "pending",
          "H3 input seen at the final fence: no signal, killed record aborted, back to pending (%s)" % res)
    p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z"), _hu("1970-01-12T13:47:00Z", "one more")])
    f = SR.final_fence("BENCH", sch, {"cancel_after": GB_T, "tx_offset": ends[0]}, bsess())
    check(f and "new input" in f[0], "H3 the default fence reads the old transcript from the cursor (%s)" % f)
    check(SR.final_fence("BENCH", sch, {"cancel_after": GB_T}, bsess()), "H3 the fence holds a Conductor kill with no cursor")
    check(SR.final_fence("FOUNDRY", sched(), {"ts": T0}, sess()) == [], "H3 control: FOUNDRY without a cursor passes")


def test_h4_unmeasured_publication_refuses():
    # P1-4: git cannot say whether the shard is published -> REFUSED, no request
    rc, out, rq = _brequest([_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z", "tool_use")],
                            unpub="UNMEASURED: git failed (timeout)")
    check(rc == 3 and rq is None and "REFUSED" in out, "H4 UNMEASURED publication refuses the request (%s)" % out.strip()[-120:])


def test_h5_wake_gives_every_message_whole():
    # P1-5: no 2000-char cut, non-text blocks named, nothing lost past an 8 MiB tail, coverage stated
    import contextlib
    import io
    long_msg = "start " + "y" * 3000 + " END_OF_LONG"
    big = [_ha("1970-01-12T13:47:%02dZ" % (10 + i), "tool_use", pad=1_200_000) for i in range(8)]
    img = _hu("1970-01-12T13:46:50Z", "", uuid="u-img")
    img["message"]["content"] = [{"type": "text", "text": "see pic"}, {"type": "image", "source": {"type": "base64"}}]
    p, ends = _bt("sid-bye2", [_hu(GB, "goodbye"), _hu("1970-01-12T13:46:45Z", long_msg), img] + big)
    sch = bsched()
    saved = SR._schedule
    try:
        SR._schedule = lambda: sch
        SR.write_killed("BENCH", {"seat": "BENCH", "session_id": "sid-bye2", "killed_at": T0 + 300, "req_ts": T0,
                                  "input_ts": GB_T, "tx_offset": ends[0], "ticket": "GOODBYE", "gen": "g5",
                                  "tx_path": p})
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(SR, "_live_jobs", return_value=[]):
            SR.main(["wake", "--seat", "BENCH", "--gen", "g5"])
        o = out.getvalue()
    finally:
        SR._schedule = saved
    check("END_OF_LONG" in o, "H5 a message past 2000 chars is printed whole")
    check("see pic" in o and "image" in o and "u-img" in o, "H5 an image block is named with its record uuid")
    check("from byte %d of %s" % (ends[0], p) in o, "H5 the wake states its coverage (%r)" % o[-200:])


def _queued(iso, text):
    """A message he typed while a turn ran: the transcript holds only this attachment (MEASURED: 440 of 444)."""
    return {"type": "attachment", "timestamp": iso, "uuid": "u-q-" + iso,
            "attachment": {"type": "queued_command", "prompt": text, "commandMode": "prompt",
                           "origin": {"kind": "human"}, "timestamp": iso}}


def test_h6_a_message_typed_mid_turn_is_seen_not_cancelling():
    # found while fixing P0-1: a "wait" typed DURING the close-out turn lands only as a queued_command attachment
    recs = [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z", "tool_use"),
            _queued("1970-01-12T13:45:20Z", "wait, one more thing"), _ha("1970-01-12T13:45:40Z")]
    p, ends = _bt("sid-old", recs)
    tx = SR.tx_summary(p)
    check(tx and tx.get("last_user_at") == SR._ts("1970-01-12T13:45:20Z") and tx.get("last_kind") == "assistant_end",
          "H6 tx_summary sees the queued prompt as his input, turn state unchanged (%s)" % tx)
    hs = SR.human_since_offset(p, ends[0])
    check(hs and "one more thing" in SR._text(hs[0]), "H6 the cursor scan sees it (%s)" % (hs and len(hs)))
    rc, out, rq = _brequest(recs)
    check(rc == 0 and rq and rq.get("tx_offset") == ends[0], "H6 a goodbye request after a queued 'wait' is written, cursor past the goodbye (%s)" % out.strip()[-120:])
    m = [_queued("1970-01-12T13:45:20Z", "x")]
    m[0]["attachment"]["commandMode"] = "task-notification"
    p, ends = _bt("sid-old", [_hu(GB, "goodbye")] + m + [_ha("1970-01-12T13:45:40Z")])
    check(SR.human_since_offset(p, ends[0]) == [], "H6 control: a queued task notification is not his input")


# --- blind review 2 (2026-10-29): quiet window, fail closed, no clock filter, tx_path, generation -------------------

def _j_run(sch, st, o, times):
    """-> {tick time: [actions]} over a pending BENCH request."""
    return {t: run(sch, st, o, t) for t in times}


def test_j1_conductor_goodbye_counts_down_goodbye_quiet_s_whatever_happens():
    # owner 2026-11-01: thirty seconds from the request, then the kill; transcript growth restarts nothing
    check(SR.DEFAULTS.get("goodbye_quiet_s") == 0, "J1 goodbye_quiet_s defaults to 0 s (%s)"
          % SR.DEFAULTS.get("goodbye_quiet_s"))
    sch = bsched(goodbye_quiet_s=30)
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], request=breq()), T0 + 1)
    a = run(sch, st, obs(sessions=[bsess()]), T0 + 20)
    check(bstate(st) == "pending" and "restart_kill" not in dos(a), "J1 inside the 30 s countdown: no kill (%s)" % dos(a))
    run(sch, st, obs(sessions=[bsess()], cursor=clean_scan(size=250)), T0 + 25)
    a = run(sch, st, obs(sessions=[bsess()], cursor=clean_scan(size=250, last_at=T0 + 29)), T0 + 31)
    check([x for x in a if x["do"] == "restart_kill"],
          "J1 transcript growth and a later record stamp restart nothing: kill at +31 (%s)" % a)
    # (c) a Conductor restart that is not a goodbye keeps the old quiet rule
    cfg = dict(SR.DEFAULTS, kind="conductor", goodbye_quiet_s=600)
    rs = {"ts": T0, "tx_offset": 1, "source": "backstop"}
    base = {"human": [], "inputs": [], "last_at": T0, "size": 10, "malformed": None, "torn": None}
    check(SR.cursor_verdict(cfg, dict(rs), dict(base), T0 + 100)[0] == "hold", "J1c non-request: inside the quiet window it holds")
    check(SR.cursor_verdict(cfg, dict(rs), dict(base, inputs=[{"type": "queue-operation"}]), T0 + 100)[0] == "cancel",
          "J1c non-request: any input still cancels")
    check(SR.cursor_verdict(cfg, dict(rs), dict(base, malformed="bad"), T0 + 100)[0] == "cancel",
          "J1c non-request: a malformed record still cancels")
    check(SR.cursor_verdict(cfg, dict(rs), dict(base), T0 + 700)[0] == "ok", "J1c non-request: ten silent minutes -> ok")


def test_j2_no_input_after_the_goodbye_cancels_a_conductor():
    # P0-1 simplified: a ring, a task notification or a queue enqueue after the goodbye all cancel, not just his text
    tn = _u("1970-01-12T13:47:30Z", "[RimFlow Dispatcher - a program, not a person; ring]",
            origin={"kind": "task-notification"}, promptSource="system")
    enq = {"type": "queue-operation", "operation": "enqueue", "timestamp": "1970-01-12T13:47:31Z",
           "content": "hello?"}
    for extra, what in (([tn], "a task notification"), ([enq], "a queue-operation enqueue"),
                        ([_queued("1970-01-12T13:47:32Z", "x")], "a queued_command attachment")):
        p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z")] + extra)
        sc = SR.cursor_scan(p, ends[1])
        check(sc and sc["inputs"], "J2 cursor_scan counts %s as input (%s)" % (what, sc and len(sc["inputs"])))
        sch, st = bsched(), fresh()
        o = obs(sessions=[bsess()], request=dict(breq(), input_ts=GB_T, tx_offset=ends[1]))
        o["seat_restart"]["cursor"] = lambda seat, s_, rs, p=p: SR.cursor_scan(p, rs.get("tx_offset"))
        run(sch, st, o, T0 + 1)
        check(bstate(st) == "pending", "J2 %s after the goodbye does not cancel the Conductor restart (%s)" % (what, bstate(st)))
        a = run(sch, st, o, T0 + 700)
        check("restart_kill" in dos(a), "J2 %s after the goodbye: the countdown still kills (%s)" % (what, dos(a)))
    p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z"),
                              {"type": "queue-operation", "operation": "dequeue", "timestamp": "1970-01-12T13:47:33Z"}])
    sc = SR.cursor_scan(p, ends[1])
    check(sc and not sc["inputs"] and not sc["human"], "J2 control: a dequeue alone is not input (%s)" % sc)


def test_j2b_peer_and_his_text_after_goodbye_kill_on_time_and_land_in_the_log():
    # (a) a peer cross-session message after the goodbye does not delay the kill
    peer = _u("1970-01-12T13:47:30Z", "peer: are you there?", origin={"kind": "peer", "from": "SOMEONE"})
    p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z"), peer])
    sch, st = bsched(goodbye_quiet_s=30), fresh()
    o = obs(sessions=[bsess()], request=dict(breq(), input_ts=GB_T, tx_offset=ends[0]))
    o["seat_restart"]["cursor"] = lambda seat, s_, rs: SR.cursor_scan(p, rs.get("tx_offset"))
    run(sch, st, o, T0 + 1)
    check(bstate(st) == "pending", "J2b a peer message after the goodbye does not cancel (%s)" % bstate(st))
    a = run(sch, st, o, T0 + 31)
    check("restart_kill" in dos(a), "J2b a peer message after the goodbye: the kill comes at +31 s (%s)" % a)
    # (b) his text after the goodbye still kills, and lands in the seat log the next window reads
    logp = os.path.join(TMP, "after_goodbye_log.md")
    if os.path.exists(logp):
        os.remove(logp)
    p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z"),
                              _hu("1970-01-12T13:47:00Z", "AFTER_TEXT_MARKER please keep the hose test")])
    sch, st = bsched(goodbye_quiet_s=30, seat_log=logp), fresh()
    r = dict(breq(), input_ts=GB_T, tx_offset=ends[0], tx_path=p)
    o = obs(sessions=[bsess()], request=r)
    o["seat_restart"]["cursor"] = lambda seat, s_, rs: SR.cursor_scan(p, rs.get("tx_offset"))
    run(sch, st, o, T0 + 1)
    a = [x for x in run(sch, st, o, T0 + 31) if x["do"] == "restart_kill"]
    check(len(a) == 1, "J2b his text after the goodbye: one kill at +31 s (%s)" % a)
    kills = []
    fx = {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "CONDUCTOR", "status": "busy"},
          "kill": lambda pid, start=None: kills.append(pid) or "SIGTERM", "write_killed": lambda seat, rec: None,
          "recheck": lambda *a_: [], "start": lambda pid: 77, "final": lambda *a_: []}
    if a:
        SR.execute(a[0], sch, st, True, T0 + 35, fx)
    log = open(logp, encoding="utf-8").read() if os.path.exists(logp) else ""
    check(kills and "AFTER_TEXT_MARKER" in log and "AFTER GOODBYE" in log,
          "J2b the kill happens and his text lands in the seat log (%s, %r)" % (kills, log[-120:]))


def test_j3_malformed_cancels_and_torn_holds():
    # P0-2: no record is skipped; a bad complete line cancels, a half-written last line holds, every reader fails closed
    p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z")])
    with open(p, "a") as f:
        f.write("{not json\n")
    sc = SR.cursor_scan(p, ends[1])
    check(sc and sc["malformed"] and not sc["torn"], "J3 a malformed complete line is reported (%s)" % sc)
    check(SR.human_since_offset(p, ends[1]) is None, "J3 human_since_offset is UNMEASURED on a malformed line")
    check(SR.last_human(p) is None, "J3 last_human is UNMEASURED on a malformed line")
    sch, st = bsched(), fresh()
    o = obs(sessions=[bsess()], request=dict(breq(), input_ts=GB_T, tx_offset=ends[1]))
    o["seat_restart"]["cursor"] = lambda seat, s_, rs: SR.cursor_scan(p, rs.get("tx_offset"))
    run(sch, st, o, T0 + 1)
    check(bstate(st) == "pending", "J3 a malformed record after the goodbye does not cancel (%s)" % bstate(st))
    a = run(sch, st, o, T0 + 700)
    check("restart_kill" in dos(a), "J3 a malformed record after the goodbye: the countdown still kills (%s)" % dos(a))
    p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z")])
    with open(p, "a") as f:
        f.write(json.dumps(_hu("1970-01-12T13:47:00Z", "wait"))[:40])       # torn: no newline yet
    sc = SR.cursor_scan(p, ends[1])
    check(sc and sc["torn"] and not sc["malformed"], "J3 a torn last record is reported (%s)" % sc)
    check(SR.human_since_offset(p, ends[1]) is None, "J3 human_since_offset is UNMEASURED on a torn record")
    check(SR.tx_summary(p) is None, "J3 tx_summary is UNMEASURED on a torn tail")
    try:
        SR._tail_records(p, 1 << 20)
        raised = False
    except SR.Torn:
        raised = True
    check(raised, "J3 _tail_records raises Torn on a torn tail, never drops it")
    sch, st = bsched(), fresh()
    o = obs(sessions=[bsess()], request=dict(breq(), input_ts=GB_T, tx_offset=ends[1]))
    o["seat_restart"]["cursor"] = lambda seat, s_, rs: SR.cursor_scan(p, rs.get("tx_offset"))
    run(sch, st, o, T0 + 1)
    a = run(sch, st, o, T0 + 2000)
    check("restart_kill" in dos(a), "J3 a torn record does not hold a goodbye: it kills on time (%s)" % dos(a))
    sub = os.path.join(os.path.dirname(p), "sid-old", "subagents")
    os.makedirs(sub, exist_ok=True)
    with open(os.path.join(sub, "agent-torn.jsonl"), "w") as f:
        f.write(json.dumps(_ha("1970-01-12T13:45:10Z")) + "\n" + '{"type": "assi')
    check([h["alive"] for h in SR.helpers_of(p)] == [True], "J3 a torn helper transcript is alive, never UNMEASURED")
    os.remove(os.path.join(sub, "agent-torn.jsonl"))


def test_j4_no_clock_filter_after_the_cursor():
    # P0-3: a human record after the cursor whose clock reads BEFORE the goodbye still cancels
    p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z"),
                              _hu("1970-01-12T13:44:00Z", "clock went backwards, still me")])
    hs = SR.human_since_offset(p, ends[1])
    check(hs and "backwards" in SR._text(hs[0]), "J4 the scan after the cursor ignores timestamps (%s)" % hs)
    sch, st = bsched(), fresh()
    o = obs(sessions=[bsess()], request=dict(breq(), input_ts=GB_T, tx_offset=ends[1]))
    o["seat_restart"]["cursor"] = lambda seat, s_, rs: SR.cursor_scan(p, rs.get("tx_offset"))
    run(sch, st, o, T0 + 1)
    check(bstate(st) == "pending", "J4 decide() does not cancel on it (%s)" % bstate(st))
    # the backstop binds its cursor to the end of his LAST input, not offset 0 plus a time filter
    over = {"ctx_tokens": 150_000, "last_kind": "assistant_end", "last_at": T0 - 4000, "last_user_at": T0 - 15_000}
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], tx=over, last_human=(T0 - 15_000, {}, 4321, 9000)), T0)
    rs = st["seat_restart"].get("BENCH") or {}
    check(rs.get("source") == "backstop" and rs.get("tx_offset") == 9000,
          "J4 the backstop cursor is EOF of the read that found his last input (%s)" % rs.get("tx_offset"))
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], tx=over, last_human=None), T0)
    check(bstate(st) is None, "J4 an unreadable transcript gives no backstop (fail closed)")


WORDS_HEADS = ("HIS WORDS", "HIS TYPED MESSAGES WITH NO HOME")


def _replay_only(o):
    """The wake's output without wake_words.py's blocks (his words, each mod, his messages with no home): those print
    his messages on purpose, so a check that a message is NOT replayed reads the rest."""
    parts = ("\n" + o).split("\n== ")
    keep = [parts[0]] + ["== " + x for x in parts[1:] if not x.startswith(WORDS_HEADS)]
    return "\n".join(keep)[1:]


def _wake(rec, gen):
    import contextlib
    import io
    sch = bsched()
    saved = SR._schedule
    try:
        SR._schedule = lambda: sch
        SR.write_killed("BENCH", rec)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(SR, "_live_jobs", return_value=[]):
            SR.main(["wake", "--seat", "BENCH"] + (["--gen", gen] if gen else []))
        return _replay_only(out.getvalue()), SR._read_json(SR.killed_path("BENCH")) or {}
    finally:
        SR._schedule = saved


def test_j5_wake_reads_the_transcript_the_record_names():
    # P1-4: the old window ran in another clone (or CLAUDE_CONFIG_DIR): the wake follows tx_path, not cfg["clone"]
    other = os.path.join(TMP, "elsewhere", "sid-far.jsonl")
    os.makedirs(os.path.dirname(other), exist_ok=True)
    first = json.dumps(_hu(GB, "goodbye")) + "\n"
    with open(other, "w") as f:
        f.write(first + json.dumps(_hu("1970-01-12T13:47:00Z", "FAR_AWAY_NOTE")) + "\n")
    check(other != SR.transcript_path(BCLONE, "sid-far"), "J5 control: the path is not the cfg clone's")
    o, _ = _wake({"seat": "BENCH", "session_id": "sid-far", "killed_at": T0 + 300, "req_ts": T0, "ticket": "GOODBYE",
                  "gen": "g-far", "tx_path": other, "tx_offset": len(first)}, "g-far")
    check("FAR_AWAY_NOTE" in o, "J5 the wake reads the transcript named in the killed record (%r)" % o[-200:])


def test_j6_wake_is_bound_to_one_restart():
    # P1-5: aborted, another generation, no --gen, or already woken -> nothing replayed; a full read marks it woken
    p = os.path.join(TMP, "elsewhere", "sid-gen.jsonl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    first = json.dumps(_hu(GB, "goodbye")) + "\n"
    with open(p, "w") as f:
        f.write(first + json.dumps(_hu("1970-01-12T13:47:00Z", "GEN_NOTE")) + "\n")
    rec = {"seat": "BENCH", "session_id": "sid-gen", "killed_at": T0 + 300, "req_ts": T0, "ticket": "GOODBYE",
           "gen": "g1", "tx_path": p, "tx_offset": len(first)}
    o, _ = _wake(dict(rec, aborted="final fence: input"), "g1")
    check("GEN_NOTE" not in o and "ABORTED" in o, "J6 an aborted restart is not replayed (%r)" % o[-160:])
    o, _ = _wake(rec, "g0")
    check("GEN_NOTE" not in o, "J6 another restart's generation is not replayed")
    o, _ = _wake(rec, None)
    check("GEN_NOTE" in o, "J6 a wake without --gen reads an unanswered restart (a fallback window has no token)")
    o, after = _wake(rec, "g1")
    check("GEN_NOTE" in o and after.get("woken_at"), "J6 the right generation reads it and marks it woken (%s)"
          % after.get("woken_at"))
    o, _ = _wake(after, "g1")
    check("GEN_NOTE" in o, "J6 a read no window can vouch for is read again")
    o, _ = _wake(dict(rec, woken_at=T0), "g1")
    check("GEN_NOTE" not in o and "already" in o, "J6 a wake from before woken_by counts as answered")
    o, _ = _wake(dict(rec, woken_at=T0, woken_by="s", owed=0), None)
    check("GEN_NOTE" not in o and "already" in o, "J6 a wake that had nothing to read is not replayed")
    o, after = _wake(dict(rec, tx_path=p + ".missing"), "g1")
    check("UNMEASURED" in o and not after.get("woken_at"), "J6 an UNMEASURED read is not marked woken")
    cfg = SR.config(bsched())["BENCH"]
    argv = SR.relaunch_argv("BENCH", cfg, "goodbye", gen="abc123")
    check("wake --seat CONDUCTOR --gen abc123" in argv[-1], "J6 the relaunch prompt carries the generation (%r)" % argv[-1])


def test_j7_fence_scans_then_status_last():
    # P0-1: the order of the final fence: transcript scan, then the window status (no owner clock since 2026-10-30)
    order = []
    p, ends = _bt("sid-old", [_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z")])
    real = SR.cursor_scan
    try:
        SR.cursor_scan = lambda *a, **k: order.append("scan") or real(*a, **k)
        rs = {"cancel_after": GB_T, "tx_offset": ends[1], "tx_path": p, "seen_size": os.path.getsize(p),
              "quiet_since": T0 - 5000, "ts": T0 - 5000}
        f = SR.final_fence("BENCH", bsched(), rs, bsess(), now=T0 + 5000)
    finally:
        SR.cursor_scan = real
    check(f == [] and order == ["scan"] and "owner" not in inspect.signature(SR.final_fence).parameters,
          "J7 the fence scans and reads no owner clock (%s, %s)" % (order, f))
    rs2 = dict(rs, seen_size=rs["seen_size"] - 1)
    f = SR.final_fence("BENCH", bsched(), rs2, bsess(), now=T0 + 5000)
    check(f and "grew" in f[0], "J7 any growth since the claiming tick holds at the fence (%s)" % f)
    sch, st = bsched(), fresh()
    order2, kills = [], []
    fx = {"session_file": lambda pid: order2.append("status") or {"pid": pid, "sessionId": "sid-old",
                                                                  "name": "CONDUCTOR", "status": "idle"},
          "kill": lambda pid, start=None: kills.append(pid) or "SIGTERM", "write_killed": lambda seat, rec: None,
          "recheck": lambda *a: [], "start": lambda pid: 77, "final": lambda *a: order2.append("final") or []}
    run(sch, st, obs(sessions=[bsess()], request=breq()), T0 + 1)
    a = [x for x in run(sch, st, obs(sessions=[bsess()]), T0 + 605) if x["do"] == "restart_kill"]
    SR.execute(a[0], sch, st, True, T0 + 610, fx) if a else None
    i = order2.index("final") if "final" in order2 else -1
    check(a and kills and i >= 0 and "status" in order2[i + 1:],
          "J7 execute re-reads the window status after the fence, right before the signal (%s)" % order2)
    fx["session_file"] = lambda pid, n=[0]: (n.__setitem__(0, n[0] + 1) or
                                             {"pid": pid, "sessionId": "sid-old", "name": "CONDUCTOR",
                                              "status": "idle" if n[0] == 1 else "busy"})
    kills.clear()
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], request=breq()), T0 + 1)
    a = [x for x in run(sch, st, obs(sessions=[bsess()]), T0 + 605) if x["do"] == "restart_kill"]
    res = SR.execute(a[0], sch, st, True, T0 + 610, fx) if a else "no kill"
    check(kills, "J7 busy at the last status read: a goodbye is signalled anyway, mid-reply (%s)" % res)


def test_j8_request_stores_the_transcript_it_read():
    rc, out, rq = _brequest([_hu(GB, "goodbye"), _ha("1970-01-12T13:45:10Z", "tool_use")])
    p = SR.transcript_path(BCLONE, "sid-old")
    check(rc == 0 and rq and rq.get("tx_path") == p, "J8 the request carries tx_path (%s)" % (rq or {}).get("tx_path"))



CONDUCTOR_LIMITS = {"backstop": True, "backstop_ctx_tokens": 110000, "backstop_busy": True, "backstop_hard_tokens": 200000,
                    "backstop_hard_alarm_s": 3600, "backstop_idle_s": 1800, "grace_s": 20, "quiet_s": 20,
                    "helper_stale_s": 1800, "backstop_human_idle_s": 14_400, "goodbye_quiet_s": 0}


def _conductor_like_foundry():
    """BENCH's limits as shipped 2026-11-01 (the owner tunes the live file; the cases run on these), on the test seat."""
    raw = CONDUCTOR_LIMITS
    keys = ("grace_s", "quiet_s", "goodbye_quiet_s", "backstop", "backstop_ctx_tokens", "backstop_busy", "backstop_hard_tokens",
            "backstop_hard_alarm_s", "backstop_idle_s", "backstop_human_idle_s", "helper_stale_s")
    return bsched(**{k: raw[k] for k in keys})


def test_conductor_backstop_foundry_limits():
    # owner by card 2026-11-01: "Should the Conductor restart itself like Foundry? -> Same limits as Foundry"
    with open(str(FIXTURE_ROOT / "rimflow/dispatcher_schedule.json"), encoding="utf-8") as f:
        seats = json.load(f)["seat_restart"]["seats"]
    b = seats["BENCH"]
    # he matched FOUNDRY's limits (CONDUCTOR_LIMITS, the seat retired 2026-11-02) and tunes them since: the live file
    # keeps every key, switched on, with numbers that make sense; the cases below run on the pinned copy
    nums = [k for k, v in CONDUCTOR_LIMITS.items() if not isinstance(v, bool)]
    bad = {k: b.get(k) for k in nums if not isinstance(b.get(k), (int, float)) or isinstance(b.get(k), bool) or b.get(k) < 0}
    check(not bad and b.get("backstop") is True and b.get("backstop_busy") is True
          and b["backstop_ctx_tokens"] < b["backstop_hard_tokens"] and b["backstop_human_idle_s"] >= 1200,
          "CB live: BENCH has every limit he matched, soft under hard, human idle >= 20 min (%s)" % bad)
    check("mid-conversation" in b.get("_why_backstop", ""), "CB live: the schedule states the hard line outruns human idle")
    sch = _conductor_like_foundry()
    recent = (T0 - 600, {}, 10, 100)

    soft = {"ctx_tokens": 150_000, "last_kind": "assistant_end", "last_at": T0 - 4000, "last_user_at": T0 - 600}
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], tx=soft, last_human=recent), T0)
    check(bstate(st) is None, "CB soft: over 110k, idle, but he wrote 10 min ago: no restart")
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], tx=dict(soft, last_user_at=T0 - 15_000), last_human=(T0 - 15_000, {}, 10, 100)), T0)
    check(bstate(st) == "pending", "CB soft control: 4 h+ since he wrote: pending (%s)" % bstate(st))
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], tx=dict(soft, last_user_at=T0 - 15_000), last_human=recent), T0)
    check(bstate(st) is None, "CB soft: a stale tx read cannot outrun the read that found his last input")

    big = {"ctx_tokens": 210_000, "last_kind": "assistant_end", "last_at": T0 - 600, "last_user_at": T0 - 600}
    st = fresh()
    a = run(sch, st, obs(sessions=[bsess(status="busy")], tx=dict(big, last_kind="tool_use", last_at=T0), last_human=recent), T0)
    rs = st["seat_restart"].get("BENCH") or {}
    check(rs.get("source") == "backstop_hard" and "restart_kill" not in dos(a), "CB hard: a busy 200k Conductor goes pending, unkilled")
    a = run(sch, st, obs(sessions=[bsess()], tx=dict(big, last_at=T0 + 25), last_human=recent), T0 + 30)
    check("restart_kill" not in dos(a), "CB hard: 5 s of quiet is not quiet_s 20 (%s)" % dos(a))
    a = run(sch, st, obs(sessions=[bsess()], tx=dict(big, last_at=T0), last_human=recent), T0 + 30)
    check("restart_kill" in dos(a), "CB hard: ended turn, grace 20, quiet 20: killed although he wrote 10 min ago (%s)" % dos(a))
    st = fresh()
    run(sch, st, obs(sessions=[bsess(status="busy")], tx=dict(big, last_kind="tool_use", last_at=T0), last_human=recent), T0)
    run(sch, st, obs(sessions=[bsess()], tx=dict(big, last_user_at=T0 + 10), last_human=recent), T0 + 30)
    check(bstate(st) == "cancelled", "CB hard: his typing cancels it (%s)" % bstate(st))

    # a goodbye: instant from rest, and instant through either pending backstop, whatever he typed with it
    bye = dict(breq(ts=T0 + 5), input_ts=T0 + 4, tx_offset=77, tx_path="/x", closeout=True, gaps=["g"])
    st = fresh()
    a = run(sch, st, obs(sessions=[bsess()], request=dict(bye), last_human=recent), T0 + 5)
    check("restart_kill" in dos(a), "CB goodbye: grace_s 20 does not delay it (%s)" % dos(a))
    for name, tx, sid in (("soft", dict(soft, last_user_at=T0 - 15_000), "backstop"),
                         ("hard", dict(big, last_user_at=T0 - 15_000), "backstop_hard")):
        st = fresh()
        run(sch, st, obs(sessions=[bsess(status="busy" if name == "hard" else "idle")], last_human=(T0 - 15_000, {}, 10, 100),
                         tx=dict(tx, last_kind="tool_use", last_at=T0) if name == "hard" else tx), T0)
        rs = st["seat_restart"].get("BENCH") or {}
        check(rs.get("source") == sid and rs.get("state") == "pending", "CB goodbye %s: the backstop is pending first" % name)
        a = run(sch, st, obs(sessions=[bsess(status="busy")], request=dict(bye), last_human=recent,
                             tx=dict(tx, last_user_at=T0 + 4, last_kind="tool_use", last_at=T0 + 5)), T0 + 5)
        rs = st["seat_restart"]["BENCH"]
        check("restart_kill" in dos(a) and rs.get("source") == "request",
              "CB goodbye %s: fires on the same tick, mid-reply, his input cancelling nothing (%s)" % (name, dos(a)))
        check(rs.get("tx_offset") == 77 and rs.get("closeout") is True and rs.get("gaps") == ["g"],
              "CB goodbye %s: its cursor and closeout survive the join" % name)
    st = fresh()
    run(sch, st, obs(sessions=[bsess()], tx=dict(soft, last_user_at=T0 - 15_000), last_human=(T0 - 15_000, {}, 10, 100)), T0)
    old = dict(breq(ts=T0 - 90_000), input_ts=T0 - 90_001)
    a = run(sch, st, obs(sessions=[bsess()], request=old, tx=dict(soft, last_user_at=T0 - 15_000)), T0 + 5)
    check(st["seat_restart"]["BENCH"].get("source") == "backstop" and "restart_kill" not in dos(a),
          "CB goodbye: a stale request in the same session does not join")


def test_conductor_backstop_cursor_is_eof_of_its_read():
    # blind review 3 F2 and F3, on a real transcript: what came before the bind cannot cancel, what comes after does
    def note(ts):
        # a machine input that is not his and still cancels a soft backstop: the Dispatcher's poke. A helper's notice
        # no longer cancels one (_waits_out_notice, selftest_conductor_send_restart.py), so it cannot be the control.
        return {"type": "user", "timestamp": ts, "origin": {"kind": "peer", "name": SR.MACHINE_PEER},
                "message": {"role": "user", "content": "poke"}}
    p, ends = _bt("sid-old", [_hu("1970-01-12T09:00:00Z", "last thing he said"), _ha("1970-01-12T09:00:10Z"),
                              note("1970-01-12T09:30:00Z"), _ha("1970-01-12T09:30:10Z")])
    lh = SR.last_human(p, [])
    check(lh and lh[2] == ends[0] and lh[3] > ends[0], "CB cursor fixture: the notification sits after his last input (%s)" % (lh,))
    sc = SR.cursor_scan(p, lh[2], [])
    verdict = SR.cursor_verdict({"kind": "conductor"}, {"source": "backstop", "tx_offset": lh[2], "ts": T0}, sc, T0)
    check(verdict[0] == "cancel", "CB cursor control: from his input the old notification would cancel (%s)" % (verdict,))
    sch, st = _conductor_like_foundry(), fresh()
    over = {"ctx_tokens": 150_000, "last_kind": "assistant_end", "last_at": T0 - 4000, "last_user_at": T0 - 15_000}
    o = obs(sessions=[bsess()], tx=over, last_human=(T0 - 15_000, {}, lh[2], lh[3]))
    o["seat_restart"]["cursor"] = lambda seat, s_, rs: SR.cursor_scan(p, rs.get("tx_offset"), [])
    a = run(sch, st, o, T0) + run(sch, st, o, T0 + 25) + run(sch, st, o, T0 + 50)
    check(st["seat_restart"]["BENCH"].get("tx_offset") == lh[3] and "restart_kill" in dos(a),
          "CB cursor: bound at EOF, the old notification cancels nothing and it reaches the kill (%s %s)" % (bstate(st), dos(a)))
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(_hu("1970-01-12T10:00:00Z", "still here")) + "\n")
    sc = SR.cursor_scan(p, lh[3], [])
    verdict = SR.cursor_verdict({"kind": "conductor"}, {"source": "backstop", "tx_offset": lh[3], "ts": T0}, sc, T0)
    check(verdict[0] == "cancel", "CB cursor: his message after the bind cancels (%s)" % (verdict,))


def t_hard_limit_defers_on_a_helper_notice():
    # RIMMANDRAKE_DEFER_HARD_RESTART_ON_HELPER_NOTICE_NOT_CANCEL: measured 2026-11-22..29, 99 of 184 hard-limit
    # restarts of the Conductor were cancelled by a helper's notice (78 as a user record, 21 as the queued_command
    # attachment that a notice delivered mid-turn is), and each re-armed and waited grace again (median 27 min, peak
    # 521,918 tokens). The owner's rule of 2026-11-20 is "at the next ended turn": a notice only runs a turn, so the
    # restart goes at that turn's end. His typed input still cancels.
    def note_user(iso):
        return {"type": "user", "timestamp": iso, "origin": {"kind": "task-notification"},
                "message": {"role": "user", "content": "<task-notification>helper done</task-notification>"}}

    def note_attach(iso):
        return {"type": "attachment", "timestamp": iso, "attachment": {
            "type": "queued_command", "commandMode": "task-notification", "origin": {"kind": "task-notification"},
            "prompt": "<task-notification>another helper done</task-notification>"}}

    def tool(iso):
        return {"type": "assistant", "timestamp": iso, "message": {"role": "assistant", "stop_reason": "tool_use",
                "content": [{"type": "tool_use", "name": "Bash", "input": {}}], "usage": {"input_tokens": 10}}}

    def arm():
        p, ends = _bt("sid-old", [_hu("1970-01-12T09:00:00Z", "last thing he said"), _ha("1970-01-12T09:00:10Z")])
        lh = SR.last_human(p, [])
        sch, st = _conductor_like_foundry(), fresh()
        over = {"ctx_tokens": 250_000, "last_kind": "assistant_end", "last_at": T0 - 4000, "last_user_at": T0 - 15_000}
        o = obs(sessions=[bsess()], tx=over, last_human=(T0 - 15_000, {}, lh[2], lh[3]))
        o["seat_restart"]["cursor"] = lambda seat, s_, rs: SR.cursor_scan(p, rs.get("tx_offset"), [])
        a = run(sch, st, o, T0)
        rs = st["seat_restart"].get("BENCH") or {}
        check(rs.get("state") == "pending" and rs.get("source") == "backstop_hard" and rs.get("tx_offset") == lh[3],
              "HN fixture: the hard limit arms a pending restart bound at EOF (%s %s)" % (rs, dos(a)))
        return p, sch, st

    def tick(sch, st, p, now, status, kind, last_at):
        tx = {"ctx_tokens": 250_000, "last_kind": kind, "last_at": last_at, "last_user_at": T0 - 15_000}
        o = obs(sessions=[bsess(status=status)], tx=tx)
        o["seat_restart"]["cursor"] = lambda seat, s_, rs: SR.cursor_scan(p, rs.get("tx_offset"), [])
        return run(sch, st, o, now)

    def append(p, *recs):
        with open(p, "a", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r) + "\n")

    def note_enqueue(iso):      # Claude Code writes the submit's enqueue before the notice's user record
        return {"type": "queue-operation", "operation": "enqueue", "timestamp": iso,
                "content": "<task-notification>helper done</task-notification>"}

    # a helper's notice starts a turn; a second notice lands mid-turn as an attachment; the turn ends
    p, sch, st = arm()
    enqueue = note_enqueue(SR._iso(T0 + 4))
    append(p, enqueue)
    scan = SR.cursor_scan(p, st["seat_restart"]["BENCH"]["tx_offset"], [])
    check(scan and scan["inputs"] == [enqueue], "HN the cursor sees the notice enqueue before delivery")
    a = tick(sch, st, p, T0 + 4, "busy", "user", T0 + 4)
    check(bstate(st) == "pending" and not {"restart_cancel", "restart_kill"}.intersection(dos(a)),
          "HN the enqueue alone leaves the hard restart pending (%s)" % dos(a))
    append(p, {"type": "queue-operation", "operation": "dequeue", "timestamp": SR._iso(T0 + 5)},
           note_user(SR._iso(T0 + 5)), tool(SR._iso(T0 + 8)))
    a = tick(sch, st, p, T0 + 10, "busy", "assistant_tool", T0 + 8)
    check("restart_cancel" not in dos(a) and bstate(st) == "pending",
          "HN a helper's notice turn does not cancel the hard-limit restart (%s %s)" % (bstate(st), dos(a)))
    append(p, note_attach(SR._iso(T0 + 40)), tool(SR._iso(T0 + 45)))
    a = tick(sch, st, p, T0 + 50, "busy", "assistant_tool", T0 + 45)
    check("restart_cancel" not in dos(a) and "restart_kill" not in dos(a) and bstate(st) == "pending",
          "HN a notice delivered mid-turn (attachment) neither cancels nor kills the running turn (%s %s)" % (bstate(st), dos(a)))
    ended = _ha(SR._iso(T0 + 60))
    ended["message"]["usage"]["input_tokens"] = 250_000
    append(p, ended)
    a = tick(sch, st, p, T0 + 100, "idle", "assistant_end", T0 + 60)
    check("restart_kill" in dos(a),
          "HN the restart goes at the end of the notice's turn (%s %s)" % (bstate(st), dos(a)))
    kills = []
    fx = {"session_file": lambda pid: bsess(pid=pid), "start": lambda pid: 77,
          "write_killed": lambda seat, rec: None,
          "kill": lambda pid, start=None: kills.append((pid, start)) or "SIGTERM",
          "recheck": lambda seat, schedule, rs, sf: SR.recheck_at_kill(
              seat, schedule, rs, sf, paused=lambda: None, work=lambda seat, since: [])}
    action = next((act for act in a if act["do"] == "restart_kill"), None)
    with patch.object(SR, "time", wraps=time) as clock, \
            patch.object(SR, "bridge_reading", return_value={"state": "MEASURED", "holders": []}), \
            patch.object(SR, "conductor_holds", return_value=[]):
        clock.time.return_value = T0 + 100
        result = SR.execute(action, sch, st, True, T0 + 100, fx) if action else "no kill action"
    check(kills == [(4242, 77)] and bstate(st) == "killed",
          "HN the kill-time recheck and final fence allow the ended notice turn (%s)" % result)
    # his typed input after the bind still cancels
    p, sch, st = arm()
    append(p, note_user(SR._iso(T0 + 5)), _hu(SR._iso(T0 + 7), "wait, one more thing"), tool(SR._iso(T0 + 8)))
    a = tick(sch, st, p, T0 + 10, "busy", "assistant_tool", T0 + 8)
    check(bstate(st) == "cancelled" and "restart_kill" not in dos(a),
          "HN his typed input after a notice still cancels the hard-limit restart (%s %s)" % (bstate(st), dos(a)))
    # a peer's message is not a helper's notice: it still cancels, as before
    p, sch, st = arm()
    append(p, {"type": "user", "timestamp": SR._iso(T0 + 5), "origin": {"kind": "peer", "name": "AGENT FOUNDRY"},
               "message": {"role": "user", "content": "peer says hi"}})
    a = tick(sch, st, p, T0 + 10, "busy", "assistant_tool", T0 + 5)
    check(bstate(st) == "cancelled", "HN a peer's message still cancels (only a helper's notice defers) (%s %s)" % (bstate(st), dos(a)))


def test_backstop_cursor_from_eligibility_snapshot():
    # blind review 3 P0-2 (item FOUNDRY_BACKSTOP_REPAIR_CURSOR_HIDES_INPUT): the backstop is judged on one tx reading;
    # a message that lands after that reading but before the last_human read must never sit behind the cursor. Real
    # files, real tx_summary / last_human / cursor_scan; his message is backdated or has no timestamp at all.
    def note(ts):
        # a machine input that is not his and still cancels a soft backstop: the Dispatcher's poke. A helper's notice
        # no longer cancels one (_waits_out_notice, selftest_conductor_send_restart.py), so it cannot be the control.
        return {"type": "user", "timestamp": ts, "origin": {"kind": "peer", "name": SR.MACHINE_PEER},
                "message": {"role": "user", "content": "poke"}}
    # last_user_at as the size reading saw it (his 09:00 message), so a backdated late one passes the timestamp check
    LATE = "1970-01-12T09:00:05Z"   # arrives at 13:46 but stamped 4.7 h back: past the 4 h gate, after 09:00
    over = {"ctx_tokens": 150_000, "last_kind": "assistant_end", "last_at": T0 - 4000,
            "last_user_at": SR._ts("1970-01-12T09:00:00Z")}
    # both backstop paths: the soft one (150k) and the hard context limit (>= backstop_hard_tokens, 200k), whose
    # _hard_pending binds its own cursor; the checker's mutant (hard cursor back to lh[3]) killed over his message
    hard = int(_conductor_like_foundry()["seat_restart"]["seats"]["BENCH"].get("backstop_hard_tokens") or 0)
    check(0 < hard < 250_000, "P0-2 fixture: the hard limit is armed below 250k (%s)" % hard)
    for ctx in (150_000, 250_000):
        at = dict(over, ctx_tokens=ctx)
        for label, late, hi0 in (("backdated", _hu(LATE, "wait, one more thing"), False),
                                 ("no timestamp", dict(_hu(LATE, "wait, one more thing"), timestamp=None),
                                  True),
                                 ("queued mid-read", {"type": "attachment", "timestamp": LATE,
                                                      "attachment": {"type": "queued_command", "commandMode": "prompt",
                                                                     "prompt": "wait, one more thing",
                                                                     "origin": {"kind": "human"}}}, True)):
            p, ends = _bt("sid-old", [_hu("1970-01-12T09:00:00Z", "last thing he said"), _ha("1970-01-12T09:00:10Z"),
                                      note("1970-01-12T09:30:00Z"), _ha("1970-01-12T09:30:10Z")])
            tx = SR.tx_summary(p, peers=[])
            check(tx and tx.get("size") == os.path.getsize(p) == ends[-1],
                  "P0-2 ctx=%d %s: tx_summary records where its read ended (%s vs %d)" % (ctx, label, (tx or {}).get("size"), ends[-1]))
            end = ends[-1]                                # the bytes that reading judged
            with open(p, "a", encoding="utf-8") as f:     # he types between the size reading and the last_human read
                f.write(json.dumps(late) + "\n")
            lh = SR.last_human(p, [])
            check(lh and lh[2] == os.path.getsize(p), "P0-2 ctx=%d %s fixture: last_human sees the late message (%s)" % (ctx, label, lh))
            sch, st = _conductor_like_foundry(), fresh()
            if hi0:   # a seat with no human-idle gate (FOUNDRY's doorbell line): only the cursor can catch it
                sch["seat_restart"]["seats"]["BENCH"]["backstop_human_idle_s"] = 0
            o = obs(sessions=[bsess()], tx=dict(at, size=end), last_human=lh)
            o["seat_restart"]["cursor"] = lambda seat, s_, rs, p=p: SR.cursor_scan(p, rs.get("tx_offset"), [])
            a = []
            for k in range(12):
                a += run(sch, st, o, T0 + 25 * k)
            rs = st["seat_restart"].get("BENCH") or {}
            check("restart_kill" not in dos(a),
                  "P0-2 ctx=%d %s: his message after the size reading is never killed over (%s %s cursor=%s)" % (
                      ctx, label, bstate(st), dos(a), rs.get("tx_offset")))
            check(rs.get("tx_offset") is None or rs["tx_offset"] <= end,
                  "P0-2 ctx=%d %s: no cursor past the bytes the backstop judged (%s > %s)" % (ctx, label, rs.get("tx_offset"), end))
    # an input that is not his, landing between the reads, sits AFTER the cursor and a Conductor restart cancels on it
    p, ends = _bt("sid-old", [_hu("1970-01-12T09:00:00Z", "last thing he said"), _ha("1970-01-12T09:00:10Z")])
    end = ends[-1]
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(note("1970-01-12T05:00:00Z")) + "\n")
    lh = SR.last_human(p, [])
    sch, st = _conductor_like_foundry(), fresh()
    o = obs(sessions=[bsess()], tx=dict(over, size=end), last_human=lh)
    o["seat_restart"]["cursor"] = lambda seat, s_, rs: SR.cursor_scan(p, rs.get("tx_offset"), [])
    a = run(sch, st, o, T0) + run(sch, st, o, T0 + 25)
    rs = st["seat_restart"].get("BENCH") or {}
    check(rs.get("tx_offset") == end and "restart_cancel" in dos(a) and "restart_kill" not in dos(a),
          "P0-2 control: bound at the size reading's end, the notification between the reads cancels (%s %s)" % (
              rs.get("tx_offset"), dos(a)))
    # the snapshot rule in isolation: no byte end, a shrunk file, his input past the end -> no cursor
    check(SR._snapshot_cursor({"size": None}, (None, None, None, 10))[0] is None, "P0-2: no size reading -> no cursor")
    check(SR._snapshot_cursor({"size": 50}, (None, None, None, 40))[0] is None, "P0-2: file shorter than the read -> none")
    check(SR._snapshot_cursor({"size": 50}, (1.0, {}, 60, 60))[0] is None, "P0-2: his input past the read -> none")
    check(SR._snapshot_cursor({"size": 50}, (1.0, {}, 40, 70)) == (50, None), "P0-2: else the read's own end")


def test_k1_goodbye_kill_on_backstop_off():
    # owner 2026-10-29 after blind review 3: "Leave the goodbye kill on. If I'm typing at the same time it's an
    # acceptable risk." The context backstop came on by his card of 2026-11-01 (test_conductor_backstop_foundry_limits)
    with open(str(FIXTURE_ROOT / "rimflow/dispatcher_schedule.json"), encoding="utf-8") as f:
        live = json.load(f)
    raw = live["seat_restart"]["seats"]["BENCH"]
    check(raw.get("enabled") is True and raw.get("backstop") is True and "_why_off" not in raw
          and "acceptable risk" in (raw.get("_why_enabled") or "") and "2026-10-29" in raw.get("_why_enabled", ""),
          "K1 live: BENCH enabled true with his words and date in _why_enabled, backstop true, no _why_off")
    check("BENCH" in SR.config(live) and "FOUNDRY" not in SR.config(live),
          "K1 live: BENCH is in seat_restart.config and the retired FOUNDRY is not (%s)" % sorted(SR.config(live)))
    over = {"ctx_tokens": 150_000, "last_kind": "assistant_end", "last_at": T0 - 40_000, "last_user_at": T0 - 40_000}

    def ticks(sch, st, request):
        seen = []
        for t in range(0, 20_000, 300):   # a backstop-eligible window, every tick for 5.5 h
            a = run(sch, st, obs(sessions=[bsess()], request=breq() if (request and t == 0) else None, tx=over,
                                 last_human=(T0 - 40_000, {}, 10, 100)), T0 + t)
            seen += [x["do"] for x in a if x.get("seat") == "BENCH"]
        return seen
    # the backstop switched off, on the test seat: no goodbye, so only a backstop could kill
    off = bsched(backstop=False)
    seen = []
    for start in (None, "cancelled"):
        st = fresh()
        if start:
            st["seat_restart"] = {"BENCH": {"state": start, "source": "backstop", "ts": T0 - 90_000, "ended_at": T0 - 90_000}}
        seen += ticks(off, st, False)
    check(not [d for d in seen if d in ("restart_kill", "restart_request")],
          "K1 backstop off: no backstop restart_request or restart_kill over 5.5 h of eligible ticks (%s)" % sorted(set(seen)))
    ctl = ticks(bsched(backstop=True), fresh(), False)
    check("restart_kill" in ctl, "K1 control: backstop on, the same ticks reach restart_kill (%s)" % sorted(set(ctl)))
    gb = ticks(off, fresh(), True)
    check("restart_kill" in gb, "K1 goodbye on: with the backstop off, a goodbye request still reaches restart_kill (%s)"
          % sorted(set(gb)))
    # the guard stays: a seat switched off is never killed, whatever action reaches execute
    sch = bsched(enabled=False, backstop=False)
    kills = []
    fx = {"session_file": lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "CONDUCTOR", "status": "idle"},
          "kill": lambda pid, start=None: kills.append(pid) or "SIGTERM", "write_killed": lambda seat, rec: None,
          "recheck": lambda *a: [], "start": lambda pid: 77, "final": lambda *a: []}
    st = fresh()
    st["seat_restart"] = {"BENCH": {"state": "claimed", "session_id": "sid-old", "pid": 4242, "start": 77}}
    act = {"do": "restart_kill", "seat": "BENCH", "pid": 4242, "session_id": "sid-old", "session_name": "CONDUCTOR",
           "session_names": ["CONDUCTOR"], "argv": ["x", "p"], "gen": "g"}
    res = SR.execute(act, sch, st, True, T0, fx)
    check(not kills and res.startswith("refused") and st["seat_restart"]["BENCH"]["state"] == "cancelled",
          "K1 BENCH off: execute refuses a restart_kill that reaches it, nothing signalled (%s)" % res)
    lo = json.loads(json.dumps(live))
    lo["seat_restart"]["seats"]["BENCH"]["enabled"] = False
    res = SR.execute(act, lo, st, True, T0, fx)
    check(not kills and res.startswith("refused"), "K1 the live schedule with BENCH switched off refuses it too (%s)" % res)
    # control: the same action with the seat on reaches the kill path (the guard is what stopped it)
    st["seat_restart"]["BENCH"]["state"] = "claimed"
    SR.execute(act, bsched(), st, True, T0, fx)
    check(kills == [4242], "K1 control: BENCH switched on, the same claimed action signals (%s)" % kills)
    # the window's own request asks for nothing while off
    import contextlib
    import io
    saved = (SR._schedule, SR.unpublished_shard)
    try:
        SR._schedule = lambda: sch
        SR.unpublished_shard = lambda seat, clone: None     # a published shard: only the off switch can stop it
        rp = SR.request_path("BENCH")
        if os.path.exists(rp):
            os.remove(rp)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = SR.main(["request", "--seat", "BENCH", "--ticket", "GOODBYE", "--reason", "goodbye", "--pid", "4242",
                          "--note", "n", "--fresh"])
    finally:
        SR._schedule, SR.unpublished_shard = saved
    check(rc == 0 and not os.path.exists(rp) and "not enabled" in out.getvalue(),
          "K1 BENCH off: `request` writes no request (%r)" % out.getvalue()[-120:])


def test_k2_dead_window_routes():
    cfg = SR.config(bsched())["BENCH"]
    cases = [("nothing owed", {}, [], None, "cancelled", "restart_cancel"),
             ("unreadable transcript", {}, None, None, "claimed", "restart_orphan"),
             ("owed", {}, [{}], None, "claimed", "restart_orphan"),
             ("owed under PAUSE", {"paused": "x"}, [{}], None, "pending", "restart_hold"),
             ("owed beside another live window", {"agents": {"sessions": [{"name": cfg["session_name"]}]}}, [{}], None,
              "cancelled", "alarm"),
             ("a live pid is /clear, not a death", {}, [{}], 7, "cancelled", "restart_cancel")]
    for label, obs, owed, start, state, do in cases:
        acts, rs = [], {"pid": 5, "start": 7, "ts": T0, "session_id": "s", "gen": "g"}
        SR._gone("BENCH", cfg, rs, obs, {"start": lambda p: start, "owed": lambda r: owed}, T0, lambda **k: acts.append(k), "gone")
        check(rs["state"] == state and do in [a["do"] for a in acts], "K2 dead window, %s: %s by %s (%s %s)" % (
            label, state, do, rs["state"], [a["do"] for a in acts]))
    acts, rs = [], {"pid": 5, "start": 7, "ts": T0}
    SR._gone("BENCH", dict(cfg, kind="doorbell"), rs, {}, {"start": lambda p: None, "owed": lambda r: [{}]}, T0,
             lambda **k: acts.append(k), "gone")
    check(rs["state"] == "cancelled", "K2 a doorbell seat is recovered by the Dispatcher: only a Conductor is adopted")
    armed = {"req_ts": T0, "session_id": "s", "old_alive": True}
    for label, st, rec, want in [("alive", "cancelled", armed, 1), ("dead", "cancelled", dict(armed, old_alive=False), 0),
                                 ("another restart", "failed", dict(armed, req_ts=1), 0), ("verified", "verified", armed, 0)]:
        acts = []
        SR._disarm("BENCH", {"state": st, "ts": T0, "session_id": "s"}, "pending", {"killed": lambda s: rec},
                   lambda **k: acts.append(k))
        check(len(acts) == want, "K2 disarm, %s: %d abort(s)" % (label, want))


def test_k3_relaunched_rebinds_to_the_replacement():
    cfg = SR.config(bsched())["BENCH"]
    a, b = {"name": cfg["session_name"], "sessionId": "b", "pid": 9}, {"name": cfg["session_name"], "sessionId": "old", "pid": 8}
    rs = {"state": "relaunched", "session_id": "old", "new_session": "a", "killed_at": T0, "relaunched_at": T0}
    ro = {"tx": lambda seat, s: {"last_kind": "assistant_end", "last_at": T0 + 1}}
    SR._one("BENCH", cfg, {"BENCH": rs}, {}, {"seat_restart": ro}, [a, b], T0 + 5, True, lambda **k: None)
    check(rs.get("new_session") == "b" and rs["state"] == "verified", "K3 a replacement's first turn verifies the restart")
    rs = dict(rs, state="relaunched", new_session="a", relaunched_at=T0)
    SR._one("BENCH", cfg, {"BENCH": rs}, {}, {"seat_restart": ro}, [b], T0 + cfg["arm_s"], True, lambda **k: None)
    check(rs["state"] == "failed", "K3 the old session is no replacement (%s)" % rs["state"])


def test_k4_reclaim_is_bounded():
    root = os.path.join(TMP, "reclaim")
    os.makedirs(os.path.join(root, "restart"))
    live = SR._live_window
    rec = {"reads": True, "gen": "g", "killed_at": T0, "arm_s": 900}
    SR._write_json(SR.intile_path("BENCH", T0, root), {"at": T0, "by_pid": None})
    try:
        SR._live_window = lambda s: False
        p = SR._reclaim("BENCH", rec, T0 + 5, root)
        check(p and p.endswith(".2.json"), "K4 an unanswered restart gets a second claim (%s)" % p)
        check(not SR._reclaim("BENCH", dict(rec, reads=False), T0 + 5, root), "K4 a doorbell seat's record has none")
        check(not SR._reclaim("BENCH", dict(rec, gen=None), T0 + 5, root), "K4 nor a record with no token")
        check(not SR._reclaim("BENCH", dict(rec, woken_at=T0), T0 + 5, root), "K4 nor an answered one")
        check(not SR._reclaim("BENCH", rec, T0 + 900, root), "K4 nor one past arm_s of the last claim")
        SR._write_json(SR.intile_path("BENCH", T0, root), {"at": T0, "by_pid": os.getpid(), "by_start": SR.proc_start(os.getpid())})
        check(not SR._reclaim("BENCH", rec, T0 + 5, root), "K4 nor beside a live claimer")
        SR._write_json(SR.intile_path("BENCH", T0, root), {"at": T0})
        SR._live_window = lambda s: True
        check(not SR._reclaim("BENCH", rec, T0 + 5, root), "K4 nor beside a live window")
        SR._live_window = lambda s: False
        SR._write_json(p, {"at": T0})
        third = SR._reclaim("BENCH", rec, T0 + 5, root)
        SR._write_json(third, {"at": T0})
        check(third.endswith(".3.json") and not SR._reclaim("BENCH", rec, T0 + 5, root), "K4 MAX_CLAIMS bounds it")
    finally:
        SR._live_window = live


def test_k5_review_of_the_death_fixes():
    import argparse
    import contextlib
    import io
    t = "1970-01-12T13:4%d:00Z"
    woke = SR._ts(t % 6)
    enq = {"type": "queue-operation", "operation": "enqueue", "timestamp": t % 8, "content": "QUEUED_NOTE", "commandUuid": "c1"}
    deq = {"type": "queue-operation", "operation": "dequeue", "timestamp": t % 8, "commandUuid": "c1"}
    # an ended turn answers what came before it, not what he typed after it
    ok, _ = _bt("sid-k5a", [_hu(t % 5, "the wake"), _ha(t % 7)])
    rec = {"woken_at": woke, "woken_by": "s", "woken_tx": ok, "owed": 1}
    check(SR.answered(rec), "K5 an ended turn after the read answers it")
    late, _ = _bt("sid-k5b", [_hu(t % 5, "the wake"), _ha(t % 7), _hu(t % 8, "LATE_NOTE")])
    check(not SR.answered(dict(rec, woken_tx=late)), "K5 a message after the answer leaves it unanswered")
    check(not SR.answered(dict(rec, woken_tx=late, owed=0)), "K5 even when the wake had nothing to read")
    # submitted, never delivered
    q, _ = _bt("sid-k5c", [_ha(t % 7), enq])
    check([SR._text(r) for r in SR.unanswered(q, 0)] == ["QUEUED_NOTE"], "K5 an enqueue no delivery follows is owed")
    d, _ = _bt("sid-k5d", [_ha(t % 7), enq, deq])
    check(SR.unanswered(d, 0) == [], "K5 a dequeued enqueue is not owed twice")
    first = json.dumps(_hu(GB, "goodbye")) + "\n"
    base = {"seat": "BENCH", "session_id": "sid", "killed_at": T0, "req_ts": T0, "gen": "g", "tx_offset": len(first)}
    p = os.path.join(TMP, "elsewhere", "sid-k5e.jsonl")
    with open(p, "w") as f:
        f.write(first + json.dumps(enq) + "\n")
    o, _ = _wake(dict(base, tx_path=p), "g")
    check("QUEUED_NOTE" in o, "K5 the wake lists a message that was queued and never delivered (%r)" % o[-160:])
    # a torn prior transcript gives what it holds and says what it cannot
    torn = os.path.join(TMP, "elsewhere", "sid-k5f.jsonl")
    with open(torn, "w") as f:
        f.write(json.dumps(_hu(t % 8, "PRIOR_NOTE")) + "\n" + '{"type": "assis')
    o, _ = _wake(dict(base, tx_path=p, woken_tx=torn), "g")
    check("PRIOR_NOTE" in o and "UNMEASURED" in o, "K5 a torn prior transcript is read and flagged (%r)" % o[-200:])
    # a window is on the chain before it reads, so its death mid-wake leaves it findable
    root = os.path.join(TMP, "k5reg")
    os.makedirs(os.path.join(root, "restart"))
    real = SR.write_killed, SR.transcript_for
    seen = []
    try:
        SR.write_killed = lambda seat, r, root=None: (seen.append(dict(r)), real[0](seat, r, root))
        SR.transcript_for = lambda me, cfg: "/tx/" + me["sessionId"]
        with contextlib.redirect_stdout(io.StringIO()):
            SR._wake_conductor("BENCH", SR.config(bsched())["BENCH"], dict(base, tx_path=p, woken_tx="/tx/a"), root=root,
                               me={"sessionId": "b"})
    finally:
        SR.write_killed, SR.transcript_for = real
    check(seen and seen[0].get("woken_tx") == "/tx/b" and seen[0].get("prior_tx") == ["/tx/a"]
          and not seen[0].get("woken_at") and seen[-1].get("woken_at"),
          "K5 the window registers before it reads, and is marked woken after (%s)" % seen[:1])
    # a fallback launch is not yet a window: no reclaim beside it inside the grace
    root = os.path.join(TMP, "k5fall")
    os.makedirs(os.path.join(root, "restart"))
    SR._write_json(SR.intile_path("BENCH", T0, root), {"at": T0, "by": "fallback"})
    live = SR._live_window
    r2 = {"reads": True, "gen": "g", "killed_at": T0, "arm_s": 900}
    try:
        SR._live_window = lambda s: False
        check(not SR._reclaim("BENCH", r2, T0 + 5, root), "K5 no reclaim beside a fallback launch")
        check(SR._reclaim("BENCH", r2, T0 + SR.FALLBACK_GRACE_S + 1, root), "K5 a fallback that never appeared can be reclaimed")
    finally:
        SR._live_window = live
    check(SR.FALLBACK_GRACE_S > 180, "K5 the grace outlasts run_fallback's timeout")
    # a prompt queued behind the goodbye sits before the cursor
    q2 = os.path.join(TMP, "elsewhere", "sid-k5g.jsonl")
    head = json.dumps(enq) + "\n" + first
    with open(q2, "w") as f:
        f.write(head)
    check([SR._text(r) for r in SR.unanswered(q2, len(head))] == ["QUEUED_NOTE"], "K5 an enqueue before the cursor is still owed")
    # a dead window's session file on a reused pid is not a live window
    saved_home, saved_sch = SR.claude_home, SR._schedule
    home = os.path.join(TMP, "k5home")
    os.makedirs(os.path.join(home, "sessions"))
    sch = bsched()
    try:
        SR.claude_home, SR._schedule = (lambda: home), (lambda: sch)
        name = SR.SM.names_of(SR.config(sch)["BENCH"])
        name = name[0] if isinstance(name, (list, tuple)) else name
        sf = {"pid": os.getpid(), "name": name, "procStart": SR.proc_start(os.getpid()) + 1}
        SR._write_json(os.path.join(home, "sessions", "1.json"), sf)
        check(not SR._live_window("BENCH"), "K5 a reused pid is not the session's window")
        SR._write_json(os.path.join(home, "sessions", "1.json"), dict(sf, procStart=SR.proc_start(os.getpid())))
        check(SR._live_window("BENCH"), "K5 the session's own process is")
    finally:
        SR.claude_home, SR._schedule = saved_home, saved_sch
    # a record published between the tile's claim and its state read is still claimed
    calls = []
    saved = SR.intile_claim, SR.orphan_owed, SR.os.execv
    def claim(seat, now):
        calls.append(now)
        return ["relaunch"] if len(calls) > 1 else None
    def execv(a, b):
        raise SystemExit(7)
    try:
        SR.intile_claim, SR.orphan_owed, SR.os.execv = claim, lambda *a: False, execv
        try:
            rc = SR.cmd_intile(argparse.Namespace(seat="BENCH"))
        except SystemExit as e:
            rc = e.code
    finally:
        SR.intile_claim, SR.orphan_owed, SR.os.execv = saved
    check(rc == 7, "K5 the tile claims once more before it gives up (%s)" % rc)


LIVE4 = [{"id": "agent-h%d" % i, "alive": True, "last_at": T0 + 100, "desc": "job %d" % i} for i in range(4)]


def _deferred(ctx=300_000, helpers=LIVE4, unpub=None):
    """cmd_request with helpers live, the shard dirty as theirs always makes it -> (exit, printed, the request)."""
    import contextlib
    import io
    raw = {"seats": {"FOUNDRY": {"session_name": "AGENT FOUNDRY", "clone": CLONE}},
           "seat_restart": {"enabled": True, "seats": {"FOUNDRY": {}}}}
    rp = SR.request_path("FOUNDRY")
    names = ("unpublished_shard", "helpers_of", "_schedule", "session_file", "reg_start", "proc_start", "tx_summary",
             "last_human", "_other_unpushed")
    saved = {k: getattr(SR, k) for k in names}
    try:
        SR.helpers_of = lambda path, now=None, stale_s=None: helpers
        # the request reads REPO's own unpushed commits: a fixed fake, so the real clone's state never reaches the print
        # (RIMMANDRAKE_ISOLATE_SEAT_RESTART_D1_FROM_REAL_UNPUSHED_COMMITS: an unpushed item named ..._REFUSED failed D1)
        SR._other_unpushed = lambda clone, rel: ["src/fixture_unpushed.py"]
        SR.last_human = lambda path, peers=None: (T0 - 5, {"message": {"content": "x"}}, 100, 200)
        SR.unpublished_shard = lambda seat, clone: unpub
        SR._schedule = lambda: raw
        SR.session_file = lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "AGENT FOUNDRY", "cwd": CLONE,
                                       "procStart": "77"}
        SR.reg_start = lambda sf: 77
        SR.proc_start = lambda pid: 77
        SR.tx_summary = lambda path, *a, **k: {"last_kind": "assistant_tool", "last_at": T0, "last_user_at": T0 - 5,
                                               "ctx_tokens": ctx}
        if os.path.exists(rp):
            os.remove(rp)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = SR.main(["request", "--seat", "FOUNDRY", "--ticket", "T_DONE", "--pid", "4242", "--note", "landed x"])
        return rc, buf.getvalue(), SR._read_json(rp)
    finally:
        for k, v in saved.items():
            setattr(SR, k, v)


def test_d1_request_records_and_only_the_kill_waits():
    rc, out, rq = _deferred(unpub="infrastructure/state/ledger/events/FOUNDRY.jsonl has uncommitted lines")
    check(rc == 0 and "DEFERRED" in out and "REFUSED" not in out, "D1 4 live helpers and a dirty shard: DEFERRED (%s)" % out[:200])
    check(rq and rq.get("deferred") is True and rq.get("ctx_tokens") == 300_000
          and [h["id"] for h in rq["helpers"]] == [h["id"] for h in LIVE4] and "uncommitted" in rq.get("shard_owed", ""),
          "D1 the request records intent, context reading, helpers and what is owed (%s)" % rq)
    check("job 2" in out, "D1 the print names the helpers by what they do")
    rc, out, rq = _deferred(helpers=None)
    check(rc == 0 and "DEFERRED" in out and rq and rq.get("deferred") is True, "D1 an unreadable inventory defers too")
    rc, out, rq = _deferred(ctx=1000)
    check(rc == 0 and "CONTEXT OK" in out and "DEFERRED" not in out, "D1 under the backstop a helper changes nothing")
    rc, out, rq = _deferred(helpers=[], unpub="x has uncommitted lines")
    check(rc == 3 and "REFUSED" in out, "D1 no helper alive: a dirty shard is the seat's own and is still refused")


def _defer_req():
    return dict(req(), deferred=True)


def _renew(ts_s, ticket="HELPER_ITEM"):
    return {"event": "lease", "action": "renew", "id": ticket, "seat": "FOUNDRY", "ts": SR._iso(ts_s)}


def test_d10_listed_helper_gone_by_first_poll_still_reaches_the_wake():
    sch, st = sched(), fresh()
    rq = dict(_defer_req(), helpers=[{"id": "agent-quick", "desc": "quick job"}])
    run(sch, st, obs(request=rq, helpers=[]), T0 + 30)
    check(st["seat_restart"]["FOUNDRY"].get("drained") == {"agent-quick": "quick job"},
          "D10 a helper done before the first poll is still listed (%s)" % st["seat_restart"]["FOUNDRY"])


def test_d11_shard_rechecked_at_the_kill():
    sch = sched()
    rs = {"ts": T0, "ticket": "T_DONE", "session_id": "sid-old", "deferred": True}
    sf = {"pid": 1, "sessionId": "sid-old", "cwd": CLONE}
    holds = SR.recheck_at_kill("FOUNDRY", sch, rs, sf, paused=lambda: None, work=lambda s_, ts: [],
                               shard=lambda s_: "x has uncommitted lines")
    check(any("unpublished" in h for h in holds), "D11 an append after the verdict holds the kill (%s)" % holds)
    holds = SR.recheck_at_kill("FOUNDRY", sch, rs, sf, paused=lambda: None, work=lambda s_, ts: [], shard=lambda s_: None)
    check(not any("unpublished" in h for h in holds), "D11 a published shard does not hold (%s)" % holds)
    # NEGATIVE (GPT review 2026-11-01 #5): a plain request or a goodbye append after their gate (or never
    # passed one): the fence holds every source but a size restart
    for src in ("request",):
        holds = SR.recheck_at_kill("FOUNDRY", sch, dict(rs, deferred=False, source=src), sf, paused=lambda: None,
                                   work=lambda s_, ts: [], shard=lambda s_: "x has uncommitted lines")
        check(any("unpublished" in h for h in holds), "D11 %s: an unpublished shard holds the kill (%s)" % (src, holds))
    holds = SR.recheck_at_kill("FOUNDRY", sch, dict(rs, deferred=False, source="backstop_hard", hard=True), sf,
                               paused=lambda: None, work=lambda s_, ts: [], shard=lambda s_: "x has uncommitted lines")
    check(not any("unpublished" in h for h in holds), "D11 control: a size restart is not fenced (%s)" % holds)


def test_d2_helper_events_never_void_a_drain():
    sch, st = sched(), fresh()
    ev = [_renew(T0 + 50), {"event": "start", "id": "HELPER_ITEM", "seat": "FOUNDRY", "ts": SR._iso(T0 + 60)}]
    a = run(sch, st, obs(request=_defer_req(), helpers=LIVE4, work=ev), T0 + 30)
    a += run(sch, st, obs(helpers=LIVE4, work=ev), T0 + 300)
    check(state(st) == "pending" and "restart_kill" not in dos(a), "D2 helper claims and renewals do not cancel a drain (%s)" % a)
    check(st["seat_restart"]["FOUNDRY"].get("deferred") is True, "D2 the deferral reaches the Dispatcher's record")
    # planted fault: the same events on a request with no deferral still cancel (the old guard stands)
    st2 = fresh()
    a2 = run(sch, st2, obs(request=req(), helpers=[], work=ev), T0 + 30)
    check(state(st2) != "pending", "D2 no deferral: new work still voids the request (%s)" % dos(a2))


def test_d3_last_helper_ends_then_kill_never_before():
    sch, st = sched(), fresh()
    run(sch, st, obs(request=_defer_req(), helpers=LIVE4), T0 + 30)
    a = run(sch, st, obs(helpers=LIVE4[:1]), T0 + 400)
    check("restart_kill" not in dos(a) and any("job 0" in (x.get("why") or "") for x in a), "D3 one left: held, by name")
    done = [dict(h, alive=False, last_at=T0 + 500) for h in LIVE4]
    work = []
    def since(seat, ts):
        work.append(ts)
        return [_renew(T0 + 490)]
    o = obs(helpers=done)
    o["seat_restart"]["work"] = since
    a = run(sch, st, o, T0 + 600)
    check("restart_kill" in dos(a), "D3 all ended: the kill goes, the final renewal is no new work (%s)" % dos(a))
    check(work and work[-1] > T0 + 500, "D3 new work is read from past the second the last helper stopped in (%s)" % work)
    rs = st["seat_restart"]["FOUNDRY"]
    check(sorted(rs.get("drained") or {}) == sorted(h["id"] for h in LIVE4), "D3 the drained helpers stay on the record")
    # after the last helper the SEAT takes a ticket: voided, it would be killed mid-ticket
    sch, st = sched(), fresh()
    run(sch, st, obs(request=_defer_req(), helpers=LIVE4), T0 + 30)
    done = [dict(h, alive=False, last_at=T0 + 200) for h in LIVE4]
    a = run(sch, st, obs(helpers=done, work=[{"event": "start", "id": "SEAT_ITEM", "seat": "FOUNDRY",
                                              "ts": SR._iso(T0 + 300)}]), T0 + 400)
    check(state(st) == "cancelled" and "restart_cancel" in dos(a) and "restart_kill" not in dos(a),
          "D3 real new work after the drain ended still cancels (state %s, %s)" % (state(st), dos(a)))


def test_d4_alarm_names_them_at_the_bound():
    sch, st = sched(), fresh()
    run(sch, st, obs(request=_defer_req(), helpers=LIVE4), T0 + 30)
    run(sch, st, obs(helpers=LIVE4), T0 + 300)
    fresh4 = [dict(h, last_at=T0 + 2900) for h in LIVE4]
    a = run(sch, st, obs(helpers=fresh4), T0 + 3000)
    check(not any(x["do"] == "alarm" for x in a), "D4 no alarm before the bound (%s)" % dos(a))
    live = [dict(h, last_at=T0 + 3800) for h in LIVE4]
    a = run(sch, st, obs(helpers=live), T0 + 3950)
    al = [x for x in a if x["do"] == "alarm"]
    check(al and all(h["id"] in al[0]["why"] and h["desc"] in al[0]["why"] for h in LIVE4),
          "D4 past 3600 s the alarm carries every name (%s)" % al[:1])
    check("restart_kill" not in dos(a) and state(st) == "pending", "D4 the alarm kills nothing")


def test_d5_hold_for_the_shard_and_no_busy_failure():
    sch, st = sched(), fresh()
    run(sch, st, obs(request=_defer_req(), helpers=LIVE4), T0 + 30)
    done = [dict(h, alive=False, last_at=T0 + 200) for h in LIVE4]
    o = obs(helpers=done)
    o["seat_restart"]["shard"] = lambda seat: "shard has uncommitted lines"
    st0 = fresh()                    # the shard alone goes to the kill, whose re-check publishes it (_kill_shard)
    run(sch, st0, obs(request=_defer_req(), helpers=LIVE4), T0 + 30)
    a = run(sch, st0, o, T0 + 400)
    check("restart_kill" in dos(a), "D5 the shard the refusal skipped goes to the kill, which publishes it (%s)" % dos(a))
    SR.note_shard_refused(st["seat_restart"]["FOUNDRY"], "ledger shard unpublished: x. Smallest fix: y", T0 + 390)
    a = run(sch, st, o, T0 + 400)
    check("restart_kill" not in dos(a) and any("unpublished" in (x.get("why") or "") for x in a),
          "D5 a refused auto-publish of the shard holds the kill (%s)" % dos(a))
    # its last helper's notice wakes it: busy for many ticks is no failed request
    sb = obs(helpers=done, sessions=[sess(status="busy")], tx={"last_kind": "assistant_tool", "last_at": T0 + 500})
    for t in range(5):
        a = run(sch, st, sb, T0 + 500 + 60 * t)
    check(state(st) == "pending", "D5 a window working out its helper's result is held, not failed (%s)" % state(st))
    # planted fault: without the deferral the same ticks fail
    st2 = fresh()
    run(sch, st2, obs(request=req(), helpers=[]), T0 + 30)
    for t in range(5):
        run(sch, st2, obs(helpers=[], sessions=[sess(status="busy")], tx={"last_kind": "assistant_tool", "last_at": T0 + 500}), T0 + 500 + 60 * t)
    check(state(st2) != "pending", "D5 no deferral: the busy failure still fires (%s)" % state(st2))


def test_d6_conductor_drain_survives_a_notice_not_his_word():
    cfg = dict(SR.DEFAULTS, kind="conductor", goodbye_quiet_s=600)
    notice = {"type": "attachment", "attachment": {"type": "queued_command", "commandMode": "task-notification",
                                                   "prompt": "<task-notification> done"}}
    peer = {"type": "user", "message": {"content": "peer says hi"}, "origin": {"kind": "peer"}}
    base = {"human": [], "inputs": [notice], "last_at": T0, "size": 10, "malformed": None, "torn": None}
    rs = {"ts": T0, "tx_offset": 1, "source": "request"}
    # owner 2026-11-01: a goodbye cannot be interrupted by text; the countdown reads no input at all
    check(SR.cursor_verdict(cfg, dict(rs), dict(base), T0 + 1)[0] == "hold", "D6 no deferral: input does not cancel a goodbye, it counts down")
    check(SR.cursor_verdict(cfg, dict(rs, deferred=True), dict(base), T0 + 1)[0] == "hold",
          "D6 deferred: a helper's notice does not void the goodbye")
    check(SR.cursor_verdict(cfg, dict(rs, deferred=True), dict(base, inputs=[notice, peer]), T0 + 1)[0] == "hold",
          "D6 deferred: any other input still does not cancel")
    check(SR.cursor_verdict(cfg, dict(rs), dict(base, inputs=[notice, peer]), T0 + 601)[0] == "ok",
          "D6 the countdown ends after goodbye_quiet_s whatever came in")


def test_d7_drain_is_derived_and_bound_to_one_session():
    root = tempfile.mkdtemp(prefix="drain_", dir=TMP)
    os.makedirs(SR.restart_dir(root))
    now = T0 + 10
    D = lambda sid: SR.drain_of("FOUNDRY", sid, root=root, now=now)
    keep = SR._schedule
    SR._schedule = lambda: {"seats": {"FOUNDRY": {"clone": CLONE}}, "seat_restart": {"enabled": True, "seats": {"FOUNDRY": {}}}}
    try:
        _d7(root, D, now)
    finally:
        SR._schedule = keep


def _d7(root, D, now):
    check(D("sid-old") is None, "D7 nothing on disk: no drain")
    SR._write_json(SR.request_path("FOUNDRY", root), req())
    check(D("sid-old"), "D7 a recorded request drains before any tick has read it")
    check(D("sid-new") is None, "D7 another session is not drained by it")
    check(D(None) is None, "D7 an unknown session fails open")
    check(SR.drain_of("FOUNDRY", "sid-old", root=root, now=T0 + 2 * SR.DEFAULTS["request_max_age_s"]) is None,
          "D7 a request nobody read ages out")
    stf = os.path.join(root, "state.json")
    SR._write_json(stf, {"seat_restart": {"FOUNDRY": {"state": "cancelled", "session_id": "sid-old", "req_ts": T0}}})
    check(D("sid-old") is None, "D7 a cancelled restart ends the drain though the request file stays")
    SR._write_json(stf, {"seat_restart": {"FOUNDRY": {"state": "pending", "session_id": "sid-old", "hard": True,
                                                      "reason": "hard context limit"}}})
    os.remove(SR.request_path("FOUNDRY", root))
    check("hard" in (D("sid-old") or ""), "D7 the hard limit drains with no request at all")
    check(D("sid-new") is None, "D7 a pending restart of the old session never freezes the next window")
    on = SR._schedule
    SR._schedule = lambda: dict(on(), seat_restart={"enabled": False})
    check(D("sid-old") is None, "D7 restarts switched off: a pending record freezes nobody")
    SR._schedule = on
    with open(stf, "w") as f:
        f.write("{torn")
    check(D("sid-old") is None, "D7 an unreadable state fails open")


def test_d8_ring_held_through_a_drain():
    sch, st = sched(), fresh()
    run(sch, st, obs(request=_defer_req(), helpers=LIVE4), T0 + 30)
    check("draining" in (SR.ring_hold(st, "FOUNDRY", sch, T0 + 99999) or ""), "D8 no ring however long a drain runs")
    st2 = fresh()
    run(sch, st2, obs(request=req(), helpers=[]), T0 + 1)
    check(SR.ring_hold(st2, "FOUNDRY", sch, T0 + 99999) is None, "D8 a plain request keeps its bounded ring hold")


def test_d9_torn_helper_alive_and_wake_lists_them():
    root = tempfile.mkdtemp(prefix="torn_", dir=TMP)
    main = os.path.join(root, "s.jsonl")
    sub = os.path.join(root, "s", "subagents")
    os.makedirs(sub)
    open(main, "w").close()
    p = os.path.join(sub, "agent-t.jsonl")
    with open(p, "w") as f:
        f.write('{"type":"assistant","message":{"stop_reason":"end_turn","content":[{"type":"text","text":"x"}]}}\n{"type":"us')
    SR._write_json(os.path.join(sub, "agent-t.meta.json"), {"description": "torn job"})
    h = SR.helpers_of(main, now=time.time())
    check(h and h[0]["alive"] and h[0].get("desc") == "torn job", "D9 a transcript mid-write is alive, never UNMEASURED (%s)" % h)
    os.utime(p, (time.time() - 99999, time.time() - 99999))
    h = SR.helpers_of(main, now=time.time())
    check(h and not h[0]["alive"] and h[0].get("retired"), "D9 torn and silent past the bound retires (%s)" % h)
    with open(p, "w") as f:
        f.write('not json\n')
    check(SR.helpers_of(main, now=time.time()) is None, "D9 a whole bad line stays UNMEASURED")
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        SR._wake_helpers({"tx_path": main, "drained": {"agent-t": "torn job"}})
    check("agent-t" in buf.getvalue() and "torn job" in buf.getvalue() and sub in buf.getvalue(), "D9 the wake lists each drained helper and its transcript")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        SR._wake_helpers({"tx_path": main, "drained": {"a": ""}, "aborted": True})
    check(not buf.getvalue(), "D9 an aborted record lists nothing")


def test_ticket_that_is_no_item():
    real = SR.UNFILED
    SR.UNFILED = lambda t: None if t == "FILED_ITEM" else "REFUSED: --ticket %s was never filed" % t
    try:
        check(SR.unfiled_ticket("GOODBYE") is None, "the goodbye label is no unfiled item")
        check(SR.unfiled_ticket("FILED_ITEM") is None, "a filed ticket passes")
        check("never filed" in (SR.unfiled_ticket("TYPO_DONE") or ""), "a free-typed ticket is refused")
    finally:
        SR.UNFILED = real
    check(SR.takes_note(None) and SR.takes_note("X_Y_Z") and not SR.takes_note("GOODBYE"),
          "an automatic restart with no ticket still notes its alarm item; only a label does not")
    check(SR.note_item("GOODBYE") is None and SR.note_item("X_Y_Z") == "X_Y_Z", "only a label has no note item")
    st = {"seat_restart": {"BENCH": {"state": "relaunched", "new_session": "sid-new", "killed_at": T0, "relaunched_at": T0,
                                     "ticket": "GOODBYE", "kind": "conductor"}}}
    a = run(bsched(), st, obs(sessions=[bsess(sid="sid-new", pid=5555)],
                              tx={"last_kind": "assistant_end", "last_at": T0 + 5}), T0 + 10)
    v = [x for x in a if x.get("do") == "restart_verified"]
    check(v and not v[0]["note"], "a goodbye restart notes no ledger item")


def _restart_tests():
    return [fn for name, fn in sorted(globals().items()) if name.startswith("test_") and callable(fn)]


def main():
    SR.UNFILED = lambda t: None      # fixtures name no real item; test_ticket_that_is_no_item drives the refusal
    for fn in (*_restart_tests(), t_dispatcher_ticks_use_wall_clock_slots, t_hard_limit_defers_on_a_helper_notice):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    try:            # TMP holds git repos; left behind they waited for the scratch cleaner's bundles (2026-11-18)
        rc = main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(rc)
