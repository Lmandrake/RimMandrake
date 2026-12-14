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
Planted fault: PLANT=no_keep (reserved_against ignores run keeps) turns the incident case red.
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


def t_every_reading_agrees_with_the_take():
    import game_lock as GL
    import maturation as M
    path = fresh_lock()
    DL.keep_for_run(path, "attemptJ", "Pyrelands visit 6", mod="Pyrelands", keeper=ident())
    with Env(RM_ATTEMPT_ID=None):
        q = GL.query("a", pipe=False, path=path)
        go, line = M.bridge_idle("another visit", game="a", lock=lambda g, pipe, path=None: q)
    check("game_lock.query names the run the free game is kept for", q["state"] == "FREE" and q.get("kept_for_run")
          and "kept for run" in q["line"], q.get("line"))
    check("the tick's bridge reading reads a game kept for another run NOT TAKEABLE", not go, line)
    with Env(RM_ATTEMPT_ID="attemptJ"):
        q2 = GL.query("a", pipe=False, path=path)
        go2, _ = M.bridge_idle("its own visit", game="a", lock=lambda g, pipe, path=None: q2)
    check("the run it is kept for reads it TAKEABLE", go2 and q2.get("kept_mine"), q2)

    with Env(RM_ATTEMPT_ID=None):
        go2_arg, line2_arg = M.bridge_idle("its own visit", game="a", lock=lambda g, pipe, path=None: q, attempt="attemptJ")
    check("bridge_idle reads a local game TAKEABLE when its own attempt is passed (as launch_mod calls it from the tick)",
          go2_arg, line2_arg)

    class R:
        returncode = 0
        stderr = ""
        stdout = json.dumps(dict(q, line=q["line"])) + "\n"
    import run_host
    fwas, dwas = M._far_game, run_host.door
    try:
        M._far_game = lambda g: ("stevedesktop", "b")
        run_host.door = lambda m: "x@y"
        with Env(RM_ATTEMPT_ID=None):
            go3, line3 = M.remote_idle("stevedesktop.b", runner=lambda *a, **k: R())
            go3_mine, line3_mine = M.remote_idle("stevedesktop.b", runner=lambda *a, **k: R(), attempt="attemptJ")
            go3_other, line3_other = M.remote_idle("stevedesktop.b", runner=lambda *a, **k: R(), attempt="attemptOTHER")
        with Env(RM_ATTEMPT_ID="attemptJ"):
            go3_env, line3_env = M.remote_idle("stevedesktop.b", runner=lambda *a, **k: R())
    finally:
        M._far_game, run_host.door = fwas, dwas
    check("another machine's game kept for a run reads NOT TAKEABLE over its door", not go3, line3)
    check("another machine's game kept for its own attempt reads TAKEABLE over its door (by attempt arg)",
          go3_mine, line3_mine)
    check("another machine's game kept for its own attempt reads TAKEABLE over its door (by RM_ATTEMPT_ID env)",
          go3_env, line3_env)
    check("another machine's game kept for another attempt still reads NOT TAKEABLE over its door",
          not go3_other, line3_other)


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
    import types
    import detached_helper as DH
    order, seen_env = [], {}

    class Shadow:
        def __init__(self, *a, **k):
            pass

        def finish(self):
            return ""
    saved = (DH.keep_chosen_game, DH._launch, sys.modules.get("ticket_preflight"))
    try:
        sys.modules["ticket_preflight"] = types.SimpleNamespace(Shadow=Shadow)
        DH.keep_chosen_game = lambda env, item, notes: (order.append("keep") or (
            dict(env, RM_ATTEMPT_ID="a1"), {"unkeep": lambda: order.append("unkeep")}))

        def fake_launch(*a, **k):
            order.append("launch")
            seen_env.update(a[14] if len(a) > 14 else k.get("env") or {})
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
        if saved[2] is None:
            sys.modules.pop("ticket_preflight", None)
        else:
            sys.modules["ticket_preflight"] = saved[2]
    check("the launch keeps its game before any other step, and a refused launch drops the keep",
          refused == ["keep", "launch", "unkeep"], refused)
    check("a launch that started keeps it, and its steps get the attempt the unit carries",
          order == ["keep", "launch"] and seen_env.get("RM_ATTEMPT_ID") == "a1", (order, seen_env))

    import maturation_dispatch as MD
    seen = []
    row = {"game": "stevedesktop.b"}
    att = MD.keep_chosen_game(row, "Pyrelands", "Pyrelands visit 6", lambda g, a, p, m: seen.append((g, a, m)) or (True, "KEPT"))
    check("the Dispatch step keeps the game it chose before the item is filed",
          att and seen == [("stevedesktop.b", att, "Pyrelands")] and row["game_kept"] == "KEPT", (att, seen))
    check("a launch stand-in keeps nothing live", MD.keep_chosen_game(row, "M", "p", None) is None
          and not MD.real_launcher({"launch": 1}))


def t_the_dispatch_step_keeps_before_it_files():
    """The in-game launch passes RM_ATTEMPT_ID to the run and drops the keep when the launch fails."""
    import maturation_dispatch as MD
    events = []
    mod, game = "Pyrelands", "b"

    def keep(chosen, attempt, purpose, for_mod):
        events.append(("keep", chosen, attempt, for_mod))
        return True, "KEPT"

    def file_item(item, title, why, needs):
        events.append(("file", item))
        return True, "filed"

    def launch(chosen_mod, cap, item, *, game, env):
        events.append(("launch", item, game, env.get("RM_ATTEMPT_ID")))
        return 1, "systemd-run refused the launch", None

    def unkeep(chosen, attempt):
        events.append(("unkeep", chosen, attempt))
        return True

    row = {"mod": mod, "stage": "in_game", "visit": 6, "cap": 1000, "game": game}
    fx = {"keep": keep, "unkeep": unkeep, "file": file_item, "launch": launch, "known": set}
    with tempfile.TemporaryDirectory(prefix="dispatch_keep_") as root:
        MD.execute(root, {"stage_hosts": False}, {"mods": {mod: {}}}, [row], [mod], 100, fx=fx)
    attempt = events[0][2] if events and events[0][0] == "keep" else None
    item = events[1][1] if len(events) > 1 and events[1][0] == "file" else None
    check("Dispatch keeps before filing, passes the attempt, and unkeeps when the launch fails",
          attempt and item and row.get("decision") == "launch_failed" and events == [
              ("keep", game, attempt, mod), ("file", item),
              ("launch", item, game, attempt), ("unkeep", game, attempt),
          ], (row, events))
    import maturation as M
    seen_attempt = []
    bwas, gwas = M.brief_text, M.bridge_idle
    try:
        M.brief_text = lambda root, mod, budget_usd, bars=None: ("# brief\n", {"stage": "in_game", "owed": "run", "visit": 6})
        def spy_bridge(purpose, seat="BENCH", runner=None, game=None, lock=None, attempt=None):
            seen_attempt.append((game, attempt))
            return False, "STOP_HERE"
        M.bridge_idle = spy_bridge
        with Env(RM_ATTEMPT_ID=None):
            rc, txt, _u = M.launch_mod(".", "Pyrelands", 5.0, "ITEM_X", model="opus", game="a",
                                       env={"RM_ATTEMPT_ID": "attemptL"})
    finally:
        M.brief_text, M.bridge_idle = bwas, gwas
    check("launch_mod passes its env RM_ATTEMPT_ID to bridge_idle so a tick never self-refuses its own keep",
          seen_attempt == [("a", "attemptL")], (seen_attempt, rc, txt))


def main():
    import shutil
    if os.environ.get("PLANT") == "no_keep":
        DL.run_keep = lambda path, now=None, unit_state=None, rec=False: None
    try:
        for t in (t_a_kept_game_refuses_every_taker_but_its_run, t_his_owner_take_and_a_forced_take_pass, t_the_keep_ends_with_its_run_or_its_bound, t_a_keep_never_overwrites_another, t_every_reading_agrees_with_the_take,
                  t_the_run_waits_for_its_kept_game, t_each_launch_that_names_a_game_keeps_it,
                  t_the_keep_comes_first_of_the_launch, t_the_dispatch_step_keeps_before_it_files):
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
