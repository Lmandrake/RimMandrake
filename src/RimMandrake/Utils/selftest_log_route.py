#!/usr/bin/env python3
"""selftest_log_route.py - one Player.log per game when two RimWorld 1.7 games run as one Windows user.

Page: design/specs/2026-12-04-one-log-per-game/boundary.md; each test is named for its promise. The real log_route code
runs on POSIX temp folders, a symlink standing for the junction; fake games open Logs/Player.log as Waylith's
FileLog.StartLocked does (delete Player-prev.log, move Player.log, open with truncation). No game, no Windows.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TMP = tempfile.mkdtemp(prefix="log_route_")
SHARED = os.path.join(TMP, "LocalLow", "Ludeon Studios", "RimWorld by Ludeon Studios")
INST = os.path.join(TMP, "instances")
V17 = os.path.join(TMP, "versions_17.json")
V16 = os.path.join(TMP, "versions_16.json")
json.dump({"games": {"ArchSmall": "1.7", "Steve2": "1.7"}}, open(V17, "w"))
json.dump({"games": {"ArchSmall": "1.6", "Steve2": "1.6"}}, open(V16, "w"))
ENV = {"RM_GAME_A_USERDATA": SHARED, "RM_INSTANCES_ROOT": INST, "RM_GAME_VERSIONS_FILE": V17,
       "RM_GAME_INSTANCES": "a,b"}
for k in ("RM_GAME_INSTANCE", "RM_GAME_LOGDIR", "RM_GAME_USERDATA", "RM_GAME_A_LOGDIR"):
    os.environ.pop(k, None)
os.environ.update(ENV)
sys.path.insert(0, HERE)
import log_route as R  # noqa: E402

FAILS = []
LINK, A_DIR, B_DIR = os.path.join(SHARED, "Logs"), os.path.join(SHARED, "Logs.a"), os.path.join(INST, "b", "Logs")


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def reset(real_logs=None):
    """A fresh shared folder: no Logs, or a real Logs holding `real_logs` {file: text}."""
    import shutil
    shutil.rmtree(TMP + "/LocalLow", ignore_errors=True)
    shutil.rmtree(INST, ignore_errors=True)
    os.makedirs(os.path.join(SHARED, "Config"))
    os.makedirs(os.path.join(INST, "b"))
    if real_logs is not None:
        os.makedirs(LINK)
        for f, t in real_logs.items():
            open(os.path.join(LINK, f), "w").write(t)
    os.environ["RM_GAME_VERSIONS_FILE"] = V17


class FakeGame:
    """A 1.7 game: at start it opens <shared>/Logs/Player.log as Waylith does, and keeps the handle."""
    def __init__(self, tag):
        self.tag, self.f = tag, None

    def start(self):
        logs = os.path.join(SHARED, "Logs")
        os.makedirs(logs, exist_ok=True)         # Waylith makes Logs when absent: a real folder
        prev, cur = os.path.join(logs, "Player-prev.log"), os.path.join(logs, "Player.log")
        if os.path.exists(prev):
            os.remove(prev)
        if os.path.exists(cur):
            os.rename(cur, prev)
        self.f = open(cur, "w")                  # FileMode.Create: truncates
        self.say("start")

    def say(self, what):
        self.f.write("[%s] %s\n" % (self.tag, what))
        self.f.flush()

    def stop(self):
        self.f.close()


def started(name, game, pid=lambda: 4242):
    with R.window(name, "selftest") as w:
        game.start()
        w.wait_open(pid, sleep=lambda s: None)
    return w


def t_route_points_the_link_at_the_starting_game():
    reset()
    seen = {}
    with R.window("b", "selftest") as w:
        seen["in"] = R.target(LINK)
        w.wait_open(lambda: 1, sleep=lambda s: None, seen_s=0, bound=0)
    check(seen["in"] == os.path.realpath(B_DIR),
          "route-points-the-link-at-the-starting-game: in b's window Logs -> b's own folder (%s)" % seen["in"])
    check(R.target(LINK) == os.path.realpath(A_DIR),
          "route-points-the-link-at-the-starting-game: after the window Logs -> Logs.a (%s)" % R.target(LINK))
    try:
        with R.window("b", "selftest"):
            raise KeyError("a start that blew up")
    except KeyError:
        pass
    check(R.target(LINK) == os.path.realpath(A_DIR),
          "route-points-the-link-at-the-starting-game: a start that raised still leaves Logs -> Logs.a (%s)" % R.target(LINK))


def t_route_converts_a_real_logs_folder_once():
    reset({"Player.log": "old a\n", "Player-prev.log": "older a\n"})
    with R.window("a", "selftest") as w:
        pass
    check(R.is_link(LINK) and R.target(LINK) == os.path.realpath(A_DIR)
          and open(os.path.join(A_DIR, "Player.log")).read() == "old a\n"
          and open(os.path.join(A_DIR, "Player-prev.log")).read() == "older a\n",
          "route-converts-a-real-logs-folder-once: a real Logs became Logs.a with its files (%s; %s)" % (
              R.status(), w.text()))
    # a real Logs again beside Logs.a (a hand-removed junction): its files move into Logs.a
    os.unlink(LINK)
    os.makedirs(LINK)
    open(os.path.join(LINK, "Player.log"), "w").write("newer a\n")
    with R.window("b", "selftest"):
        pass
    check(R.is_link(LINK) and open(os.path.join(A_DIR, "Player.log")).read() == "newer a\n",
          "route-converts-a-real-logs-folder-once: beside Logs.a, a real Logs's files move into it (%s)" % R.status())


def t_convert_with_windows_rename_collision():
    reset({"Player.log": "newer a\n"})
    os.makedirs(A_DIR)
    with open(os.path.join(A_DIR, "Player.log"), "w") as f:
        f.write("older a\n")

    def windows_rename(src, dst):
        if os.path.exists(dst):
            raise FileExistsError(dst)
        os.rename(src, dst)

    with patch.object(R, "_rename", windows_rename):
        try:
            with R.window("b", "selftest"):
                pass
        except R.Refused as e:
            check(False, "route-converts-a-real-logs-folder-once: Windows refused a stopped game's conversion (%s)" % e)
            return
    with open(os.path.join(A_DIR, "Player.log")) as f:
        check(R.is_link(LINK) and f.read() == "newer a\n",
              "route-converts-a-real-logs-folder-once: Windows conversion replaces the older destination log")


def t_named_start_refuses_while_the_shared_folder_is_held():
    reset({"Player.log": "a lives\n"})
    real = R._rename

    def held(src, dst):
        raise PermissionError(13, "Access to the path is denied", src)
    R._rename = held
    try:
        try:
            with R.window("b", "selftest"):
                pass
            check(False, "named-start-refuses-while-the-shared-folder-is-held: b's start was not refused")
        except R.Refused as e:
            check("stop" in str(e) and "junction" in str(e) and os.path.isdir(LINK) and not R.is_link(LINK),
                  "named-start-refuses-while-the-shared-folder-is-held: b refused, the repair named, Logs untouched (%s)"
                  % str(e)[:160])
        check(not os.path.exists(os.path.join(SHARED, R.LOCK)),
              "named-start-refuses-while-the-shared-folder-is-held: the refusal released the lock")
        with R.window("a", "selftest") as w:
            pass
        check(not w.routed and "unrouted" in w.note and open(os.path.join(LINK, "Player.log")).read() == "a lives\n",
              "named-start-refuses-while-the-shared-folder-is-held: a's start goes on unrouted and says so (%s)" % w.note)
    finally:
        R._rename = real


def t_no_route_where_no_named_game_runs_1_7():
    reset({"Player.log": "archbig\n"})
    os.environ["RM_GAME_VERSIONS_FILE"] = V16
    with R.window("a", "selftest") as w:
        lock_seen = os.path.exists(os.path.join(SHARED, R.LOCK))
    check(not w.routed and not lock_seen and os.path.isdir(LINK) and not R.is_link(LINK)
          and not os.path.exists(A_DIR),
          "no-route-where-no-named-game-runs-1-7: a's start with every named game on 1.6 changes nothing (%s)" % R.status())
    with R.window("b", "selftest") as w:
        pass
    check(not w.routed and not R.is_link(LINK),
          "no-route-where-no-named-game-runs-1-7: a 1.6 named game is not routed either (-logfile keeps its log apart)")
    os.environ["RM_GAME_VERSIONS_FILE"] = V17


def t_one_window_at_a_time():
    reset()
    lock = os.path.join(SHARED, R.LOCK)
    os.makedirs(lock)
    json.dump({"pid": 1, "for": "another start"}, open(os.path.join(lock, "owner.json"), "w"))
    waits = []
    clock = [0.0]

    def sleep(s):
        waits.append(s)
        clock[0] += s
        if len(waits) == 3:
            import shutil
            shutil.rmtree(lock)              # the other window ends
    with R.window("b", "selftest", sleep=sleep, clock=lambda: clock[0]):
        mine = json.loads(R._owner(lock))
    check(len(waits) == 3 and mine.get("pid") == os.getpid(),
          "one-window-at-a-time: b's start waited for the other window, then held the lock (%d waits)" % len(waits))
    os.makedirs(lock)
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    json.dump({"pid": gone.pid, "host": __import__("socket").gethostname(), "kind": os.name},
              open(os.path.join(lock, "owner.json"), "w"))
    with R.window("b", "selftest") as w:
        pass
    check("its start process gone" in w.note,
          "one-window-at-a-time: a fresh lock whose start process is gone is broken at once, and said (%s)" % w.note)
    os.makedirs(lock)
    json.dump({"pid": os.getpid(), "host": "another-host", "kind": os.name}, open(os.path.join(lock, "owner.json"), "w"))
    old = os.path.getmtime(lock) - R.LOCK_STALE_S - 10
    os.utime(lock, (old, old))
    with R.window("b", "selftest") as w:
        pass
    check("broke a start-window lock" in w.note,
          "one-window-at-a-time: a lock older than LOCK_STALE_S is broken, and said (%s)" % w.note)
    os.makedirs(lock)
    clock[0] = 0.0
    try:
        with R.window("b", "selftest", sleep=lambda s: clock.__setitem__(0, clock[0] + 100), clock=lambda: clock[0]):
            pass
        check(False, "one-window-at-a-time: a live lock held past LOCK_STALE_S did not refuse")
    except R.Refused as e:
        check("holds the Player.log route" in str(e), "one-window-at-a-time: a start waits no longer than the stale age "
              "and is refused, naming the holder (%s)" % str(e)[:120])
    import shutil
    shutil.rmtree(lock, ignore_errors=True)


def t_two_stale_lock_reclaimers():
    reset()
    lock = os.path.join(SHARED, R.LOCK)
    os.mkdir(lock)
    with open(os.path.join(lock, "owner.json"), "w") as f:
        json.dump({"host": "stale host"}, f)
    old = os.path.getmtime(lock) - R.LOCK_STALE_S - 10
    os.utime(lock, (old, old))

    observed, resume, decided, released = (threading.Event() for _ in range(4))
    overlapped = []
    dead_owner = R._dead_owner
    main = threading.current_thread()

    def pause_first_reader(*args):
        dead = dead_owner(*args)
        if threading.current_thread() is not main and not observed.is_set():
            observed.set()
            if not resume.wait(5):
                raise TimeoutError("second starter did not acquire the lock")
        return dead

    def wait_for_release(_):
        decided.set()
        if not released.wait(5):
            raise TimeoutError("second starter did not release the lock")

    def contend():
        with R._lock("first reclaimer", sleep=wait_for_release):
            overlapped.append(not released.is_set())
            decided.set()

    with patch.object(R, "_dead_owner", pause_first_reader), ThreadPoolExecutor(1) as pool:
        first = pool.submit(contend)
        try:
            if not observed.wait(5):
                raise TimeoutError("first starter did not observe the stale lock")
            with R._lock("second reclaimer"):
                resume.set()
                if not decided.wait(5):
                    raise TimeoutError("first starter did not recheck the lock")
        finally:
            resume.set()
            released.set()
        first.result()
    check(overlapped == [False], "one-window-at-a-time: a delayed stale-lock reclaimer waits for the replacement owner")


def t_recent_old_log_does_not_end_window():
    reset()
    os.makedirs(B_DIR)
    with open(R.own_log("b"), "w") as f:
        f.write("old b\n")
    game = FakeGame("b")
    with R.window("b", "selftest") as w:
        saw_route = []

        def delayed_start(_):
            saw_route.append(R.target(LINK))
            game.start()

        ended = w.wait_open(lambda: 7, sleep=delayed_start)
        check(saw_route == [os.path.realpath(B_DIR)] and ended.startswith("its log opened"),
              "window-ends-when-the-log-opens-or-the-game-is-gone: recent old log cannot end b's window before its open")
    if game.f is not None:
        game.stop()


def t_window_ends_when_the_log_opens_or_the_game_is_gone():
    reset()
    clock = [0.0]

    def tick(s):
        clock[0] += s
    ends = {}
    with R.window("b", "selftest") as w:
        FakeGame("b").start()
        ends["opened"] = w.wait_open(lambda: 7, sleep=tick, clock=lambda: clock[0])
    seq = iter([7, 7, None])
    with R.window("b", "selftest") as w:
        os.utime(R.own_log("b"), (1, 1))     # the old log, not opened by this start
        ends["died"] = w.wait_open(lambda: next(seq, None), sleep=tick, clock=lambda: clock[0])
    with R.window("b", "selftest") as w:
        ends["never"] = w.wait_open(lambda: None, sleep=tick, clock=lambda: clock[0], seen_s=5)
    with R.window("b", "selftest") as w:
        ends["bound"] = w.wait_open(lambda: 7, sleep=tick, clock=lambda: clock[0], bound=5)
    check(ends["opened"].startswith("its log opened"), "window-ends-...: the log opened (%s)" % ends["opened"])
    check("exited before its log opened" in ends["died"], "window-ends-...: the process died (%s)" % ends["died"])
    check("no game process within 5 s" in ends["never"], "window-ends-...: no process came (%s)" % ends["never"])
    check("did not open within 5 s" in ends["bound"], "window-ends-...: the bound (%s)" % ends["bound"])
    print("      (window-ends-when-the-log-opens-or-the-game-is-gone)")


def t_two_games_two_logs():
    reset({"Player.log": "a's last run\n"})
    a, b = FakeGame("a"), FakeGame("b")
    wa = started("a", a)
    a.say("token a-secret")
    wb = started("b", b)
    a.say("after b started")
    b.say("b works")
    a2 = FakeGame("a")                       # a restarts while b runs
    a.stop()
    started("a", a2)
    a2.say("second life")
    b.say("b still works")
    for g in (a2, b):
        g.stop()
    la = open(os.path.join(A_DIR, "Player.log")).read()
    lprev = open(os.path.join(A_DIR, "Player-prev.log")).read()
    lb = open(os.path.join(B_DIR, "Player.log")).read()
    check("[a] token a-secret" in lprev and "[a] after b started" in lprev and "[b]" not in lprev,
          "two-games-two-logs: a's first log kept its token and its lines after b's start, none of b's (%r)" % lprev)
    check(la.startswith("[a] start") and "second life" in la and "[b]" not in la,
          "two-games-two-logs: a's second log holds only a (%r)" % la)
    check(lb.startswith("[b] start") and "b still works" in lb and "[a]" not in lb,
          "two-games-two-logs: b's log holds only b, after a's restart too (%r)" % lb)
    check(R.target(LINK) == os.path.realpath(A_DIR) and wa.routed and wb.routed,
          "two-games-two-logs: Logs -> Logs.a between starts (%s)" % R.status())


def _py(code, **env):
    e = dict(os.environ, **env)
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=e, cwd=HERE)
    return (r.stdout.strip().splitlines() or ["<no output: %s>" % r.stderr.strip()[-300:]])[-1]


def t_readers_read_each_games_own_log():
    reset()
    a, b = FakeGame("a"), FakeGame("b")
    started("a", a)
    started("b", b)
    with R.window("b", "selftest"):         # a reader in the middle of a window: Logs points at b
        os.utime(os.path.join(B_DIR, "Player.log"), None)
        a_log = os.path.join(A_DIR, "Player.log")
        os.utime(a_log, (os.path.getmtime(a_log) - 50,) * 2)
        got = {
            "game_paths.PLAYER_LOG a": _py("import game_paths; print(game_paths.PLAYER_LOG)",
                                           RM_GAME_LOGDIR=SHARED, RM_GAME_USERDATA=SHARED),
            "game_paths.player_log_in a": _py("import game_paths; print(game_paths.player_log_in(%r))" % SHARED),
            "rimbridge_client.newer_player_log a": _py("import rimbridge_client as C; print(C.newer_player_log(%r))"
                                                       % SHARED),
            "game_instance.a_player_log a": _py("import game_instance as G; print(G.a_player_log())",
                                                RM_GAME_A_LOGDIR=SHARED),
            "worker.game_log_path a": _py("import importlib.util as U; s=U.spec_from_file_location('w', %r); "
                                          "w=U.module_from_spec(s); s.loader.exec_module(w); print(w.game_log_path())"
                                          % os.path.join(REPO, "infrastructure", "stevedesktop", "worker.py"),
                                          RM_GAME_LOGDIR=SHARED),
        }
        rw = os.path.join(REPO, "infrastructure", "stevedesktop", "rw_game.sh")
        r = subprocess.run(["bash", "-c", 'eval "$(sed -n \'/^newest_log()/,/^}/p\' "$1")"; RM_GAME_LOGDIR="$2"; '
                            'newest_log', "x", rw, SHARED], capture_output=True, text=True)
        got["rw_game.sh newest_log a"] = r.stdout.strip() or "<none: %s>" % r.stderr.strip()[-200:]
        got_b = {
            "game_paths.PLAYER_LOG b": _py("import game_paths; print(game_paths.PLAYER_LOG)", RM_GAME_INSTANCE="b"),
            "worker.game_log_path b": _py("import importlib.util as U; s=U.spec_from_file_location('w', %r); "
                                          "w=U.module_from_spec(s); s.loader.exec_module(w); print(w.game_log_path())"
                                          % os.path.join(REPO, "infrastructure", "stevedesktop", "worker.py"),
                                          RM_GAME_LOGDIR=os.path.join(INST, "b")),
        }
    want_a = os.path.realpath(os.path.join(A_DIR, "Player.log"))
    for k, v in got.items():
        check(os.path.realpath(v) == want_a and "Logs.a" in v,
              "readers-read-each-games-own-log: %s reads Logs.a, never the junction (%s)" % (k, v))
    want_b = os.path.realpath(os.path.join(B_DIR, "Player.log"))
    for k, v in got_b.items():
        check(os.path.realpath(v) == want_b, "readers-read-each-games-own-log: %s reads b's own folder (%s)" % (k, v))
    named = _py("import game_instance as G; print(json.dumps(G._named_logs('b', G.data_dir('b'))))".replace(
        "import game_instance", "import json, game_instance"))
    try:
        paths = json.loads(named)
    except ValueError:
        paths = [named]
    check(not any(os.path.realpath(p).startswith(os.path.realpath(SHARED)) for p in paths),
          "readers-read-each-games-own-log: game_instance._named_logs lists no log of game a (%s)" % paths)
    a.stop()
    b.stop()


def t_window_cli_failed_start_command():
    reset()
    seen_kwargs = {}
    seen_targets = []
    real_run = R.subprocess.run

    def capture_run(cmd, **kwargs):
        seen_kwargs.update(kwargs)
        seen_targets.append(R.target(LINK))
        return real_run(cmd, **kwargs)

    from io import StringIO
    from contextlib import redirect_stdout
    buf = StringIO()
    with patch.object(R.subprocess, "run", side_effect=capture_run), redirect_stdout(buf):
        rc = R.main(["window", "b", "--for", "selftest", "--", sys.executable, "-c", "import sys; sys.exit(2)"])
    out = buf.getvalue()
    check(rc == R.EX_FAIL and "start command exited 2" in out and seen_kwargs.get("stdin") == R.subprocess.DEVNULL
          and seen_targets == [os.path.realpath(B_DIR)]
          and R.target(LINK) == os.path.realpath(A_DIR)
          and not os.path.exists(os.path.join(SHARED, R.LOCK)),
          "window-ends-when-the-log-opens-or-the-game-is-gone: failed start command uses DEVNULL, exits EX_FAIL, names "
          "exit code, restores Logs -> Logs.a, and releases lock (rc=%s stdin=%r targets=%r target=%r out=%r)" % (
              rc, seen_kwargs.get("stdin"), seen_targets, R.target(LINK), out))


def main():
    for t in (t_route_points_the_link_at_the_starting_game, t_route_converts_a_real_logs_folder_once,
              t_convert_with_windows_rename_collision, t_named_start_refuses_while_the_shared_folder_is_held,
              t_no_route_where_no_named_game_runs_1_7, t_one_window_at_a_time, t_two_stale_lock_reclaimers,
              t_window_ends_when_the_log_opens_or_the_game_is_gone, t_recent_old_log_does_not_end_window,
              t_window_cli_failed_start_command, t_two_games_two_logs, t_readers_read_each_games_own_log):
        try:
            t()
        except Exception as e:  # noqa: BLE001 - a test that raises is a failed test, named
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("%s selftest_log_route: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
