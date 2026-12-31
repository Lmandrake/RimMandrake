#!/usr/bin/env python3
"""selftest_game_kept_for_its_run.py - the game a launch chose is kept for that run until the run takes it.

RIMMANDRAKE_THE_GAME_THE_DISPATCH_STEP_CHOSE_FOR_A_RUN; page design/specs/2026-12-14-game-kept-for-its-run/boundary.md
(each t_ function is one promise, by name). 2026-12-14: the Maturation tick read Steve2 free at 8:37 AM PST
and launched Pyrelands's visit 6 (unit ...-1797266424, launched 8:40:24, clone 42 s). Steve2's hold history: free from
8:37:16 (a testq job released it) to 8:40:33, when a hand-launched worker with no mod took it; the visit's take at 8:42
was refused (exit 75) and the run ended with no check run. Nothing kept the game between the choice and the take.

The cases (every lock is a temporary file; no live game is touched):
  - the incident replayed: a run keep refuses a taker with no mod (the hand worker), a taker of the same mod (a testq
    job), and passes the run's own take (RM_ATTEMPT_ID), which ends the keep;
  - his OWNER take and a --force take pass a run keep;
  - the keep ends when its unit is dead, when (before a unit) its launcher process is gone, and at RESERVE_S;
  - a keep never overwrites another run's standing keep; the same attempt refreshes its own without extending it;
  - the read-only gate (refusal, `bridge idle`) and game_lock.query agree with the take; the tick's bridge reading
    (maturation.bridge_idle, remote_idle) reads a game kept for another run NOT TAKEABLE;
  - `rimflow bridge take` waits while its kept game is held, and not when the game is not kept for it;
  - the launchers: detached_helper.keep_chosen_game sets the attempt the unit carries and keeps the game; the Dispatch
    step's keep_chosen_game keeps before filing and its in-game launch carries RM_ATTEMPT_ID, dropping the keep when
    the launch fails.
  - his walk (RIMMANDRAKE_HAND_A_STAGED_WALK_OVER_WITH_NO_GAP; 2026-12-31 3:20 PM PST, ArchSmall): a set-up's hold passes to the
    walk in one write while a waiter polls; the walk's keep stands over a run's, with and without a live holder.
Planted faults: PLANT=no_keep (reserved_against ignores run keeps) turns the incident case red; PLANT=gap (the hand-over frees
the game and takes it again, as the walk tools did) turns the hand-over case red.
"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
os.environ.pop("RM_ATTEMPT_ID", None)
os.environ.pop("RM_CONTROL_MOD", None)
import driver_lock as DL  # noqa: E402

FAILS = []


def check(what, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + what + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(what)


def ident(pid=None):
    me = DL._fence_identity()
    return dict(me, pid=pid) if pid else me


def dead_identity():
    """A process that ran and ended: its pid with a start time no live process has."""
    return dict(DL._fence_identity(), pid=2 ** 22 - 3, start=1)


class Env:
    def __init__(self, **kw):
        self.kw = kw

    def __enter__(self):
        self.was = {k: os.environ.get(k) for k in self.kw}
        for k, v in self.kw.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def __exit__(self, *a):
        for k, v in self.was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


_TMP_DIRS = []


def fresh_lock():
    d = tempfile.mkdtemp(prefix="game_kept_")
    _TMP_DIRS.append(d)
    return os.path.join(d, "DRIVER_LOCK.json")


def other_taker():
    """An identity of another live process (the parent shell): a different holder from this one."""
    return dict(DL._fence_identity(), pid=os.getppid(), start=DL._proc_start(os.getppid()))


def t_a_kept_game_refuses_every_taker_but_its_run():
    path = fresh_lock()
    ok, rec = DL.keep_for_run(path, "attemptA", "Pyrelands in-game visit 6", mod="Pyrelands", keeper=ident())
    check("a launch keeps the free game it chose for its run", ok and rec.get("attempt") == "attemptA", rec)
    with Env(RM_ATTEMPT_ID=None, RM_CONTROL_MOD=None):
        why_other = DL.refusal(path, other_taker())
        r = DL.acquire(path, "BENCH", "RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS", other_taker())
    check("the read-only gate refuses another taker while a run keep stands", bool(why_other) and "kept for" in why_other, why_other)
    check("the incident: a hand-launched worker with no mod is refused the kept game (it took Steve2 at 8:40)",
          not r["ok"] and r.get("reserved") and "kept for" in r["why"], r)
    with Env(RM_ATTEMPT_ID=None, RM_CONTROL_MOD=None):
        r = DL.acquire(path, "RUNNER", "testq J1.a1", other_taker(), for_mod="Pyrelands")
    check("a testq job of the same mod is refused too: the keep is the run's, not the mod's", not r["ok"], r)
    with Env(RM_ATTEMPT_ID="attemptA", RM_CONTROL_MOD="Pyrelands"):
        why = DL.refusal(path, ident())
        r = DL.acquire(path, "BENCH", "Pyrelands in-game acceptance visit 6", ident())
    check("the read-only gate lets the run that the game is kept for through", why is None, why)
    check("the run the game is kept for takes it", r["ok"], r)
    check("its take ends the keep", DL.reservation(path) is None, DL.reservation(path))


def t_his_owner_take_and_a_forced_take_pass():
    path = fresh_lock()
    DL.keep_for_run(path, "attemptB", "a visit", mod="Pyrelands", keeper=ident())
    with Env(RM_ATTEMPT_ID=None):
        why = DL.reserved_against(path, None, "OWNER")
        r = DL.acquire(path, "BENCH", "the Conductor's cut", other_taker(), force="the Conductor: needed now")
    check("his OWNER take passes a run keep", why is None, why)
    check("a --force take passes a run keep (recorded as forced)", r["ok"], r)
    check("a forced take by another does not end the run's keep (the run then waits for the game)",
          (DL.reservation(path) or {}).get("attempt") == "attemptB", DL.reservation(path))


def t_the_keep_ends_with_its_run_or_its_bound():
    path = fresh_lock()
    DL.keep_for_run(path, "attemptC", "a visit", mod="M", unit="rm-detached-x-1")
    check("a keep whose unit runs stands", DL.run_keep(path, unit_state=lambda u: "active") is not None)
    check("a keep whose unit is gone ends, and its record is removed",
          DL.run_keep(path, unit_state=lambda u: "inactive") is None and DL.reservation(path) is None)
    DL.keep_for_run(path, "attemptD", "a visit", mod="M", unit="rm-detached-x-2")
    check("a unit that could not be looked at is never read as dead",
          DL.run_keep(path, unit_state=lambda u: "unknown") is not None)
    path = fresh_lock()
    DL.keep_for_run(path, "attemptE", "a visit", mod="M", keeper=dead_identity())
    with Env(RM_ATTEMPT_ID=None):
        r = DL.acquire(path, "BENCH", "another run", other_taker())
    check("a keep whose launcher ended before a run started holds nothing", r["ok"], r)
    path = fresh_lock()
    DL.keep_for_run(path, "attemptF", "a visit", mod="M", keeper=ident(), ttl=60, now=time.time() - 120)
    check("a keep ends at its bound (RESERVE_S): an idle game is never kept for good", DL.run_keep(path) is None)
    check("the bound is the deploy keep's, with its evidence", DL.RESERVE_S == 1800)


def t_a_keep_never_overwrites_another():
    path = fresh_lock()
    DL.keep_for_run(path, "attemptG", "visit of A", mod="A", keeper=ident(), ttl=600)
    ok, why = DL.keep_for_run(path, "attemptH", "visit of B", mod="B", keeper=ident())
    check("a keep never overwrites another run's standing keep", not ok and "kept for" in why, why)
    before = DL.reservation(path)["until"]
    ok, rec = DL.keep_for_run(path, "attemptG", "visit of A", mod="A", unit="rm-x", keeper=ident())
    check("the same attempt refreshes its own keep (its unit named) without extending it",
          ok and rec["unit"] == "rm-x" and abs(rec["until"] - before) < 1, rec)
    check("a mod-only unreserve never drops a run keep", not DL.unreserve(path, "A") and DL.reservation(path))
    path = fresh_lock()
    DL.reserve(path, "Other", "deploy of Other")
    ok, why = DL.keep_for_run(path, "attemptI", "visit of M", mod="M", keeper=ident())
    check("a deploy's standing keep for another mod is not overwritten", not ok, why)


def t_the_run_waits_for_its_kept_game():
    sys.path.insert(0, os.path.dirname(HERE))
    from rimflow import cli
    reads = []
    held = {"state": "HELD", "line": "Steve2: HELD by RUNNER", "kept_for": {"attempt": "attemptK", "until": time.time() + 600}}
    seq = [held, held, {"state": "FREE", "line": "Steve2: FREE", "kept_for": held["kept_for"]}]
    slept = []
    with Env(RM_ATTEMPT_ID="attemptK"):
        waited = cli.wait_for_kept_game("stevedesktop.b", sleep=slept.append, read=lambda hk: reads.append(hk) or seq.pop(0))
    check("a run whose kept game is held waits for it, then takes it (bridge take does not end the run)",
          waited == 2 * cli.KEEP_POLL_S and len(slept) == 2, (waited, slept))
    with Env(RM_ATTEMPT_ID="attemptOTHER"):
        w2 = cli.wait_for_kept_game("stevedesktop.b", sleep=slept.append, read=lambda hk: held)
    check("a run whose game is not kept for it never waits (it is refused as before)", w2 is None, w2)
    with Env(RM_ATTEMPT_ID="attemptK"):
        w3 = cli.wait_for_kept_game("x", sleep=slept.append, read=lambda hk: dict(held, kept_for={}))
    check("the wait ends with the keep (no keep: no wait)", w3 is None, w3)


    from types import SimpleNamespace
    from unittest.mock import patch

    game = "stevedesktop.b"
    args = SimpleNamespace(action="take", to=None, host=game, force=False, purpose="visit")
    world = SimpleNamespace(bridge_holder=None, bridge_since=None, bridge_purpose=None)
    polling = []
    reading = held

    def poll(seconds):
        nonlocal reading
        polling.append(seconds)
        reading = dict(held, state="FREE", line="Steve2: FREE")

    def take(args, seat, world, host):
        return 0 if host == game and reading["state"] == "FREE" else cli.host_guard.EX_HELD

    wait = cli.wait_for_kept_game
    with Env(RM_ATTEMPT_ID="attemptK"), patch.multiple(
        cli, load=lambda: ([], world), _refuse_pipe_hold=lambda *a: None,
        lock_reading=lambda host: reading if host == game else None,
        wait_for_kept_game=lambda host: wait(host, sleep=poll), _bridge_other_host=take,
    ):
        rc = cli.cmd_bridge(args, "BENCH")
    check("bridge take polls its kept game before taking it after release",
          rc == 0 and polling == [cli.KEEP_POLL_S], (rc, polling))


def t_each_launch_that_names_a_game_keeps_it():
    import detached_helper as DH
    calls = []

    class GLStub:
        @staticmethod
        def keep(game, attempt, purpose, mod=None, unit=None, keeper=None):
            calls.append(("keep", game, attempt, mod, unit))
            return {"ok": True, "line": "KEPT"}

        @staticmethod
        def unkeep(game, attempt):
            calls.append(("unkeep", game, attempt))
            return True
    notes = []
    env, kept = DH.keep_chosen_game({"RM_GAME_INSTANCE": "b", "RM_CONTROL_MOD": "Pyrelands"}, "ITEM_X", notes, gl=GLStub)
    check("a detached launch that names a game keeps it for its attempt, which the unit carries (RM_ATTEMPT_ID)",
          kept and env.get("RM_ATTEMPT_ID") and calls[-1][:3] == ("keep", "b", env["RM_ATTEMPT_ID"]), (env, calls))
    env2, kept2 = DH.keep_chosen_game({"RM_GAME_INSTANCE": "b", "RM_ATTEMPT_ID": "fromTick"}, "ITEM_X", notes, gl=GLStub)
    check("a launch keeps the attempt its launcher chose (the tick's keep and the host's are one keep)",
          env2["RM_ATTEMPT_ID"] == "fromTick" and calls[-1][2] == "fromTick", calls[-1])
    kept2["unkeep"]()
    check("a launch that failed drops its keep", calls[-1] == ("unkeep", "b", "fromTick"), calls[-1])
    env3, kept3 = DH.keep_chosen_game({"RM_CONTROL_MOD": "M"}, "ITEM_Y", notes, gl=GLStub)
    check("a launch with no game keeps nothing", kept3 is None and "RM_ATTEMPT_ID" not in env3)


def t_the_keep_comes_first_of_the_launch():
    """2026-12-14 9:50:28 to 9:50:46 AM PST: a continuation's launch read the ledger, passed the origin gate and waited
    for its clone before it kept Steve2, and a testq job took the game at 9:50:41. The keep comes before all of it."""
    import subprocess
    import detached_helper as DH
    order, seen_env = [], {}

    saved = (DH.keep_chosen_game, DH._launch)
    try:
        DH.keep_chosen_game = lambda env, item, notes: (order.append("keep") or (
            dict(env, RM_ATTEMPT_ID="a1"), {"unkeep": lambda: order.append("unkeep")}))

        def fake_launch(*a, **k):
            order.append("launch")
            seen_env.update(a[13] if len(a) > 13 else k.get("env") or {})
            return fake_launch.rc, "refused: a stand-in"
        DH._launch = fake_launch
        fake_launch.rc = 2
        DH.launch("BENCH", "ITEM_Z", "a brief", "opus", None, 0, runner=subprocess.run,
                  env={"RM_GAME_INSTANCE": "b"})
        refused = list(order)
        order.clear()
        fake_launch.rc = 0
        DH.launch("BENCH", "ITEM_Z", "a brief", "opus", None, 0, runner=subprocess.run,
                  env={"RM_GAME_INSTANCE": "b"})
    finally:
        DH.keep_chosen_game, DH._launch = saved[0], saved[1]
    check("the launch keeps its game before any other step, and a refused launch drops the keep",
          refused == ["keep", "launch", "unkeep"], refused)
    check("a launch that started keeps it, and its steps get the attempt the unit carries",
          order == ["keep", "launch"] and seen_env.get("RM_ATTEMPT_ID") == "a1", (order, seen_env))


def t_every_reading_agrees_with_the_take():
    import game_lock as GL
    path = fresh_lock()
    DL.keep_for_run(path, "attemptJ", "Pyrelands visit 6", mod="Pyrelands", keeper=ident())
    with Env(RM_ATTEMPT_ID=None):
        q = GL.query("a", pipe=False, path=path)
    check("game_lock.query names the run the free game is kept for", q["state"] == "FREE" and q.get("kept_for_run")
          and "kept for run" in q["line"], q.get("line"))
    with Env(RM_ATTEMPT_ID="attemptJ"):
        q2 = GL.query("a", pipe=False, path=path)
    check("the run it is kept for reads it TAKEABLE", q2.get("kept_mine"), q2)


WALK = "his-walk-JawaPeopleWalk6"


def t_a_walk_of_the_user_refuses_every_run():
    """2026-12-31: `game_lock.py keep` for the walk answered NOT KEPT: already kept for run attempt SQ-44d2d749a59a."""
    path = fresh_lock()
    DL.keep_for_run(path, "SQ-1", "SOLO: Kept review", keeper=ident())
    ok, rec = DL.keep_for_walk(path, WALK, "the Jawa walk")
    check("his walk's keep stands over a launch's keep, and names what gave way", ok and "SQ-1" in str(rec.get("gave_way")), rec)
    check("it stands for as long as a walk's holder may (12 h), not a launch's half hour", rec["until"] - time.time() > 11 * 3600, rec)
    with Env(RM_ATTEMPT_ID="SQ-1", RM_CONTROL_MOD=None):
        r = DL.acquire(path, "HANSOLO", "Kept 0.0.15", other_taker())
    check("the run that the game was kept for before is refused, and told of the walk and of the way out", not r["ok"]
          and "a walk of the user stands on it" in r["why"] and "--unkeep" in r["why"], r)
    with Env(RM_ATTEMPT_ID=None, RM_CONTROL_MOD=None):
        r = DL.acquire(path, "BENCH", "another sitting", other_taker(), his_words=True)
        check("a take with his words for another sitting is refused too", not r["ok"], r)
        ok, why = DL.keep_for_run(path, "SQ-2", "a later launch", keeper=ident())
        check("no later launch writes over it", not ok and "the user's walk" in why, why)
        DL.reserve(path, "ModA", "a deploy")
        check("no deploy writes over it", DL.reservation(path).get("attempt") == WALK, DL.reservation(path))
        ok, why = DL.keep_for_walk(path, "his-walk-Other", "a second walk")
        check("a second walk does not write over the first", not ok and WALK in why, why)
        r = DL.acquire(path, "OWNER", "owner walk", ident())
        check("the walk's own hold (OWNER) passes", r["ok"], r)
        DL.release(path, "OWNER", ident())
        with Env(RM_ATTEMPT_ID=WALK):
            r = DL.acquire(path, "HANSOLO", "the walk's signs", other_taker())
        check("a take that carries the walk's id passes, and the walk still stands after it", r["ok"]
              and (DL.reservation(path) or {}).get("attempt") == WALK, (r, DL.reservation(path)))
        DL.release(path, "HANSOLO", other_taker())
        r = DL.acquire(path, "BENCH", "a queued run", other_taker())
        check("with the walk's holder gone the walk still stands: a queued run is refused", not r["ok"], r)
        check("the walk's end drops it", DL.unreserve(path, attempt=WALK))
        r = DL.acquire(path, "BENCH", "a queued run", other_taker())
        check("after the walk's end a run takes the game", r["ok"], r)
        ok, _rec = DL.keep_for_walk(path, WALK, "the Jawa walk")
        check("a run that holds the game keeps its hold while a walk waits for it",
              DL.acquire(path, "BENCH", "the same run", other_taker())["ok"])
    path = fresh_lock()
    DL.keep_for_walk(path, WALK, "a walk that nobody ended", now=time.time() - DL.WALK_KEEP_S - 5)
    with Env(RM_ATTEMPT_ID=None, RM_CONTROL_MOD=None):
        r = DL.acquire(path, "BENCH", "a run", other_taker())
    check("a walk that nobody ended frees the game at its bound", r["ok"], r)


def t_his_words_pass_a_launchs_keep():
    """2026-12-31 3:09 PM PST: a claim with his words was refused, because a launch had kept the free game for a queued run."""
    import game_lock as GL
    path = fresh_lock()
    DL.keep_for_run(path, "SQ-1", "SOLO: Kept review", keeper=ident())
    with Env(RM_ATTEMPT_ID=None, RM_CONTROL_MOD=None, RIMFLOW_LEDGER=path + ".ledger", RM_CONTROL_DB=path + ".nodb"):
        r = GL.claim("b", "a queued run", seat="HANSOLO", path=path, identity=other_taker())
        check("a claim without his words is refused the kept game", not r["ok"] and r["code"] == 75, r)
        r = GL.claim("b", "the walk's set-up", seat="HANSOLO", path=path, identity=other_taker(), with_owner="I'd like to review")
        check("a claim with his words takes it", r["ok"], r)


def t_a_keep_written_while_a_take_is_judged_refuses_it():
    """The reservation was read before the fence and never again: a waiter that had read "no keep" took the game after the
    keep was written and the hold released."""
    path = fresh_lock()
    real = DL._fence

    def late(p):
        DL._fence = real
        write = getattr(DL, "keep_for_walk", None) or (lambda p_, w, why: DL.keep_for_run(p_, w, why))
        write(path, WALK, "the Jawa walk")
        return real(p)
    DL._fence = late
    try:
        with Env(RM_ATTEMPT_ID=None, RM_CONTROL_MOD=None):
            r = DL.acquire(path, "BENCH", "a queued run", other_taker())
    finally:
        DL._fence = real
    check("a keep written after the taker read none still refuses the taker", not r["ok"] and r.get("reserved"), r)


def t_a_staged_walk_is_handed_over_with_no_gap():
    """The set-up of 2026-12-31 replayed through the commands: the set-up holds the game, a launch's keep for another run stands,
    a run waits in the queue, and the walk takes the hold over from inside the set-up."""
    import subprocess
    d = os.path.dirname(fresh_lock())
    lock = os.path.join(d, "inst", "b", "DRIVER_LOCK.json")
    os.makedirs(os.path.dirname(lock))
    gl = [sys.executable, os.path.join(HERE, "game_lock.py")]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RM_", "RIMFLOW_")) or k == "RM_DATA_ROOT"}
    env.update(RM_INSTANCES_ROOT=os.path.join(d, "inst"), RIMFLOW_LEDGER=os.path.join(d, "l"), RM_CONTROL_DB=os.path.join(d, "control.db"),
               RIMFLOW_OWNER_ACT_STAMP=os.path.join(d, "stamp.json"), RIMFLOW_PROBE="no-reading",
               RM_HOST="archmagi", PLANT=os.environ.get("PLANT", ""), PYTHONDONTWRITEBYTECODE="1")
    os.makedirs(os.path.join(d, "site"))       # an OWNER take of game b must not pause a launch guard of the real ArchSmall
    with open(os.path.join(d, "site", "sitecustomize.py"), "w") as f:
        f.write("import sys, types\nm = types.ModuleType('launch_behind')\nm.pause = m.resume = lambda g: {'line': 'stub'}\n"
                "m.silence_unheld = lambda g: None\nsys.modules['launch_behind'] = m\n"
                "import os\nif os.environ.get('PLANT') == 'gap':\n"
                "    sys.path.insert(0, %r)\n    import driver_lock as D, time\n"
                "    def gap(path, holder, seat, purpose, identity):\n"
                "        D.unreserve(path, attempt=%r)\n        D.release(path, 'x', holder)\n        time.sleep(0.5)\n"
                "        return D.acquire(path, seat, purpose, identity)\n    D.hand_over = gap\n" % (HERE, WALK))
    env["PYTHONPATH"] = os.path.join(d, "site")
    import control
    control.init(env["RM_CONTROL_DB"])
    old = ["--despite-old-companion", "selftest"]
    waiter = None
    seen, looks, said = [], 0, os.path.join(d, "waiter.txt")
    inside = os.path.join(d, "inside.py")
    with open(inside, "w") as f:        # what walk.py begin does inside the set-up's hold
        f.write("""import json, subprocess, sys, time
gl, lock, walk = %r, %r, %r
print(subprocess.run(gl + ["keep", "ArchSmall", "--attempt", walk, "--walk", "--for", "the Jawa walk"], capture_output=True, text=True))
time.sleep(1)
p = subprocess.Popen(gl + ["run", "ArchSmall", "--seat", "OWNER", "--hand-over", "--for", "owner walk", "--with-owner", "his words",
                           "--despite-old-companion", "selftest", "--", "sleep", "300"], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(300):
    try:
        if json.load(open(lock))["seat"] == "OWNER":
            break
    except (OSError, ValueError):
        pass
    time.sleep(0.05)
print("holder", p.pid)
""" % (gl, lock, WALK))
    holder = None
    try:
        # the set-up takes the game, then a launch keeps it for another run and that run waits
        setup = subprocess.Popen(gl + ["run", "ArchSmall", "--seat", "HANSOLO", "--for", "walk port"] + old
                                 + ["--", sys.executable, "-c", "import subprocess, sys; sys.stdin.readline(); "
                                    "sys.exit(subprocess.call([sys.executable, sys.argv[1]]))", inside],
                                 env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        t0 = time.time()
        while not os.path.exists(lock) and time.time() - t0 < 30:
            time.sleep(0.05)
        DL.keep_for_run(lock, "SQ-1", "SOLO: Kept review", keeper=ident())
        with open(said, "w") as f:
            waiter = subprocess.Popen(gl + ["wait", "ArchSmall", "--for", "Kept review", "--poll", "0.02"] + old, stdout=f,
                                      stderr=subprocess.STDOUT, env=dict(env, RM_ATTEMPT_ID="SQ-1", RM_GAME_JOB="Kept"))
        while not os.path.isdir(lock + ".queue") and time.time() - t0 < 60:
            time.sleep(0.05)
        setup.stdin.write("go\n")
        setup.stdin.flush()
        while setup.poll() is None and time.time() - t0 < 120:      # every look at the lock during the hand-over
            cur, problem = DL._read(lock)
            now, looks = problem or (cur or {}).get("seat") or "FREE", looks + 1
            if seen[-1:] != [now]:
                seen.append(now)
        out = setup.stdout.read()
        holder = int(out.split("holder ")[1].split()[0]) if "holder " in out else None
        time.sleep(1)
        cur = DL._read(lock)[0] or {}
        check("the walk holds the game after its set-up ended", cur.get("seat") == "OWNER" and cur.get("purpose", "").startswith("owner walk"),
              (cur, out))
        check("at every look the set-up or the walk held the game: never free, never the waiter's", seen == ["HANSOLO", "OWNER"],
              (seen, looks))
        check("a waiter that polls during the hand-over gets nothing", waiter.poll() is None, open(said).read()[-600:])
        r = subprocess.run(gl + ["query", "ArchSmall"], env=env, capture_output=True, text=True)
        check("the query reads his hold", r.returncode == 3, r.stdout)
        if holder and DL._proc_start(holder):
            os.killpg(holder, 9)        # the walk's holder is killed, and its lock is taken away: the walk stands still
            holder = None
        time.sleep(0.3)
        DL.release(lock, "OWNER", cur.get("identity") or {}, force="selftest")
        time.sleep(1)
        check("with the walk's holder killed the waiter still gets nothing", waiter.poll() is None, open(said).read()[-600:])
        r = subprocess.run(gl + ["query", "ArchSmall"], env=env, capture_output=True, text=True)
        check("the game does not read FREE while his walk stands on it", r.returncode == 3 and "a walk of the user stands on it" in r.stdout,
              r.stdout + r.stderr)
        r = subprocess.run(gl + ["query", "ArchSmall"], env=dict(env, RM_ATTEMPT_ID=WALK), capture_output=True, text=True)
        check("the walk itself reads the game free for it", r.returncode == 0, r.stdout + r.stderr)
        r = subprocess.run(gl + ["keep", "ArchSmall", "--attempt", WALK, "--for", "over", "--unkeep"], env=env, capture_output=True, text=True)
        check("the walk's end drops its keep", "UNKEPT" in r.stdout, r.stdout + r.stderr)
        try:
            waiter.wait(timeout=60)
        except subprocess.TimeoutExpired:
            pass
        check("after the walk's end the waiter gets the game", waiter.poll() == 0, open(said).read()[-600:])
    finally:
        for p in (waiter, locals().get("setup")):
            if p and p.poll() is None:
                p.kill()
                p.wait()
        if holder and DL._proc_start(holder):
            os.killpg(holder, 9)


def t_a_hand_over_takes_only_the_callers_own_hold():
    import game_lock as GL
    path = fresh_lock()
    mine = dict(other_taker())
    with Env(RM_ATTEMPT_ID=None, RM_CONTROL_MOD=None, RIMFLOW_LEDGER=path + ".ledger", RM_CONTROL_DB=path + ".nodb",
             RM_DRIVER_PID=None, RM_HOST_GUARD_GEN=None):
        import subprocess
        stranger = subprocess.Popen(["sleep", "60"])
        try:
            theirs = dict(DL._fence_identity(), pid=stranger.pid, start=DL._proc_start(stranger.pid))
            DL.acquire(path, "BENCH", "another job", theirs)
            r = GL.claim("b", "owner walk", seat="OWNER", path=path, identity=ident(), with_owner="his words", hand_over=True)
            check("a live hold of another job is never handed over", not r["ok"] and DL._read(path)[0]["purpose"] == "another job", r)
            DL.release(path, "BENCH", theirs)
        finally:
            stranger.kill()
            stranger.wait()
        r = GL.claim("b", "owner walk", seat="OWNER", path=path, identity=ident(), with_owner="his words", hand_over=True)
        check("with no hold to hand over the walk claims the free game", r["ok"] and DL._read(path)[0]["seat"] == "OWNER", r)
        DL.release(path, "OWNER", ident())
        DL.acquire(path, "HANSOLO", "set-up", mine)
        gen = DL._read(path)[0]["generation"]
        r = GL.claim("b", "owner walk", seat="OWNER", path=path, identity=ident(), with_owner="his words", hand_over=True)
        cur = DL._read(path)[0]
        check("the caller's hold passes, under a new generation", r["ok"] and cur["generation"] == gen + 1
              and cur["identity"]["pid"] == os.getpid(), (r, cur))
        r = DL.release(path, "HANSOLO", mine)
        check("the set-up's own release at its end frees nothing", not r["ok"] and DL._read(path)[0]["seat"] == "OWNER", r)
        check("the set-up's heartbeat touches nothing", DL.heartbeat(path, mine) is False)


def main():
    import shutil
    if os.environ.get("PLANT") == "no_keep":
        DL.run_keep = lambda path, now=None, unit_state=None, rec=False: None
    try:
        for t in (t_a_kept_game_refuses_every_taker_but_its_run, t_his_owner_take_and_a_forced_take_pass, t_the_keep_ends_with_its_run_or_its_bound, t_a_keep_never_overwrites_another, t_the_run_waits_for_its_kept_game, t_each_launch_that_names_a_game_keeps_it,
                 t_the_keep_comes_first_of_the_launch,
                 t_every_reading_agrees_with_the_take, t_a_walk_of_the_user_refuses_every_run,
                 t_his_words_pass_a_launchs_keep, t_a_keep_written_while_a_take_is_judged_refuses_it,
                 t_a_staged_walk_is_handed_over_with_no_gap, t_a_hand_over_takes_only_the_callers_own_hold):
            try:
                t()
            except Exception as e:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                check("%s ran" % t.__name__, False, "%s: %s" % (type(e).__name__, e))
    finally:
        for d in _TMP_DIRS:
            shutil.rmtree(d, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
