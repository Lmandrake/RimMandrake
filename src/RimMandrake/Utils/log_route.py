#!/usr/bin/env python3
r"""log_route.py - one Player.log per game when two RimWorld 1.7 games run as one Windows user.

Page: design/specs/2026-12-04-one-log-per-game/boundary.md (RIMMANDRAKE_RESTORE_SECOND_STEVE_GAME_ON_ONE_SEVEN_LOGS_COLLIDE).

RimWorld 1.7 writes Player.log in <LocalLow>\Ludeon Studios\RimWorld by Ludeon Studios\Logs, and nothing moves it; the
start of a second game of the same Windows user truncates the first game's live log (measured on SteveDesktop
2026-12-04). Here `Logs` becomes a directory junction. In a start window it points at the starting game's own folder
(game a: <shared folder>\Logs.a; a named game: <instances root>\<letter>\Logs). Waylith opens Logs\Player.log once in
the boot, and keeps writing to that file wherever the junction points later. When the window ends, the junction points
at Logs.a again, so a hand start of game a is safe outside a window.

    python3 src/RimMandrake/Utils/log_route.py status                       the junction, its target, the lock
    python3 src/RimMandrake/Utils/log_route.py window <a|b> [--for WHY] -- CMD...
                                    run CMD (a start of that game) in its start window, then wait for its log to open
    python3 src/RimMandrake/Utils/log_route.py restore                      point Logs at Logs.a again (a repair)

Exit 0 done; 1 CMD failed; 2 could not look; 3 refused (the repair named).
"""
import argparse
import contextlib
import errno
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

LINK = "Logs"                   # the folder RimWorld 1.7 writes, a junction once routed
A_DIR = "Logs.a"                # game a's own folder, beside the junction
LOCK = "Logs.route.lock"        # one start window per machine (a directory: mkdir is atomic for WSL and Windows python)
LOG = "Player.log"
ROUTED_FROM = (1, 7)
# Danger of each limit (page §LIMITS): a window held for a start that never came, or that never opens its log, holds
# every start of the other game on this machine. SEEN_S: Steam showed game a's process in 29 s with a cloud sync
# (2026-11-16) and game_instance.STEAM_SEEN_S waits 120 s. OPEN_BOUND_S: the time from process start to Waylith's open
# is UNMEASURED; the open is in the boot before any mod loads, and the two ends above end a window sooner.
SEEN_S = 180
OPEN_BOUND_S = 900
LOCK_STALE_S = SEEN_S + OPEN_BOUND_S + 60
SKEW_S = 2                      # a WSL clock against an NTFS mtime of the same machine
CMD_EXE = "/mnt/c/Windows/System32/cmd.exe"
EX_OK, EX_FAIL, EX_BLIND, EX_REFUSED = 0, 1, 2, 3


class Refused(RuntimeError):
    pass


# --- where -------------------------------------------------------------------------------------------------------------

def shared_root():
    """Game a's LocalLow folder, the one that holds Logs (the parent of game_instance.a_config_dir())."""
    import game_instance
    return os.path.dirname(game_instance.a_config_dir())


def own_dir(name):
    """The folder that holds game `name`'s own Player.log."""
    import game_instance
    name = game_instance.check_name(name)
    if name == game_instance.DEFAULT:
        return os.path.join(shared_root(), A_DIR)
    return os.path.join(game_instance.data_dir(name), LINK)


def own_log(name):
    return os.path.join(own_dir(name), LOG)


def _routed_version(name):
    """True when game `name` expects RimWorld ROUTED_FROM or later. A version that cannot be read is True: an unrouted
    1.7 start truncates the other game's live log, and a routed one costs a junction."""
    import game_names
    import game_version
    try:
        mm = game_version.expected_for(game_names.show(name))
        major, minor = (int(x) for x in mm.split("."))
    except Exception:  # noqa: BLE001 - CouldNotLook or a malformed value: fail toward two logs
        return True
    return (major, minor) >= ROUTED_FROM


def needed(name):
    """Does a start of game `name` take a window? A named game: when it expects 1.7 or later. Game a: when Logs is
    already a junction, or when a named game of this machine expects 1.7 or later (promise
    no-route-where-no-named-game-runs-1-7)."""
    import game_instance
    name = game_instance.check_name(name)
    if name != game_instance.DEFAULT:
        return _routed_version(name)
    if is_link(os.path.join(shared_root(), LINK)):
        return True
    return any(_routed_version(n) for n in game_instance.instances() if n != game_instance.DEFAULT)


# --- the junction --------------------------------------------------------------------------------------------------------

def is_link(p):
    """A junction (WSL reads it as a symlink; Windows python 3.12+ as a junction) or a symlink."""
    return os.path.islink(p) or bool(getattr(os.path, "isjunction", lambda _p: False)(p))


def _key(p):
    return os.path.normcase(os.path.realpath(p)).replace("\\", "/").rstrip("/")


def target(p):
    """-> the folder the junction at `p` points at, or None when `p` is not a link."""
    return os.path.realpath(p) if is_link(p) else None


def _win(p):
    m = re.match(r"^/mnt/([a-zA-Z])(?:/(.*))?$", p)
    return "%s:\\%s" % (m.group(1).upper(), (m.group(2) or "").replace("/", "\\")) if m else p


def _windows_drive(p):
    return bool(re.match(r"^/mnt/[a-zA-Z]/", p) or re.match(r"^[A-Za-z]:[\\/]", p))


def make_link(p, to):
    """A directory junction at `p` to `to` on a Windows drive (mklink /J: a symlink made from WSL is not one Windows
    follows); a symlink elsewhere (the selftest's temp folders)."""
    if _windows_drive(p):
        cmd = CMD_EXE if os.path.exists(CMD_EXE) else "cmd.exe"
        r = subprocess.run([cmd, "/c", "mklink", "/J", _win(p), _win(to)], capture_output=True, text=True, timeout=60,
                           stdin=subprocess.DEVNULL, cwd="/mnt/c" if os.path.isdir("/mnt/c") else None)
        if r.returncode != 0 or not is_link(p):
            raise OSError("mklink /J %s %s failed (exit %d): %s" % (_win(p), _win(to), r.returncode,
                                                                     (r.stdout + r.stderr).strip()))
        return
    os.symlink(to, p)


def drop_link(p):
    """Remove the junction at `p` and never its target (WSL's unlink of a junction removes the link only, measured)."""
    if not is_link(p):
        raise OSError("%s is not a junction; nothing removed" % p)
    if os.name == "nt":
        os.rmdir(p)
    else:
        os.unlink(p)


def _rename(src, dst):
    """A seam: the selftest plants the refusal Windows gives for a folder that holds an open file."""
    os.rename(src, dst)


def point(link, to):
    """Make `link` a junction to `to` (made when absent), unless it already points there."""
    os.makedirs(to, exist_ok=True)
    if is_link(link):
        if _key(target(link)) == _key(to):
            return
        drop_link(link)
    make_link(link, to)


def convert(root):
    """A real Logs folder -> Logs.a (its files kept); then nothing real stands at Logs. Raises OSError when a running
    game holds a file in it (Windows refuses the rename)."""
    link, a_dir = os.path.join(root, LINK), os.path.join(root, A_DIR)
    if not os.path.isdir(a_dir):
        _rename(link, a_dir)
        return
    for f in os.listdir(link):
        src, dst = os.path.join(link, f), os.path.join(a_dir, f)
        if os.path.isdir(dst):
            _rename(src, dst + ".moved")
        elif os.path.isfile(dst):
            os.replace(src, dst)
        else:
            _rename(src, dst)
    os.rmdir(link)


def ensure(name):
    """Route Logs to game `name`'s own folder -> (routed, note). Raises Refused for a named game while Logs is a real
    folder that a running game holds (promise named-start-refuses-while-the-shared-folder-is-held)."""
    import game_instance
    root = shared_root()
    link = os.path.join(root, LINK)
    if os.path.isdir(link) and not is_link(link):
        try:
            convert(root)
        except OSError as e:
            if game_instance.check_name(name) == game_instance.DEFAULT:
                return False, ("%s is a real folder that a running game holds (%s): %s starts unrouted, as before the "
                               "route" % (link, e, game_instance._n(name)))
            raise Refused("%s cannot start: %s is a real folder that a running game holds (%s), and its start would "
                          "truncate that game's live Player.log. Repair: stop %s once; its next start makes Logs a "
                          "junction (log_route.py)" % (game_instance._n(name), link, e,
                                                        game_instance._n(game_instance.DEFAULT)))
        note = "converted %s to %s and a junction" % (link, A_DIR)
    else:
        note = ""
    point(link, own_dir(name))
    return True, ("Logs -> %s%s" % (own_dir(name), "; " + note if note else ""))


def restore():
    """Point Logs at Logs.a again when it is a junction -> a note ('' when nothing changed)."""
    root = shared_root()
    link = os.path.join(root, LINK)
    if not is_link(link):
        return ""
    a_dir = os.path.join(root, A_DIR)
    if _key(target(link)) == _key(a_dir):
        return ""
    point(link, a_dir)
    return "Logs -> %s again" % a_dir


# --- the lock --------------------------------------------------------------------------------------------------------------

def _lock_owner(path):
    """Return this generation's owner file, including the fixed name used by older starters."""
    try:
        entries = os.listdir(path)
    except FileNotFoundError:
        return None
    for name in entries:
        if name == "owner.json" or (name.startswith("owner-") and name.endswith(".json")):
            return os.path.join(path, name)
    return None


def _remove_lock(path, owner):
    """Only the caller that unlinks this owner can remove its directory."""
    if owner is not None:
        try:
            os.unlink(owner)
        except FileNotFoundError:
            return False
    try:
        os.rmdir(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        if e.errno not in (errno.ENOTEMPTY, errno.EEXIST):
            raise
        # A new owner can already have replaced the empty directory.
        return False
    return True


def _try_lock(path, purpose, owner_name):
    # Publish the owner and the lock directory as one operation. Even where rename
    # can replace an empty directory, it cannot replace a directory with an owner.
    with tempfile.TemporaryDirectory(prefix=LOCK + ".", dir=os.path.dirname(path)) as pending:
        with open(os.path.join(pending, owner_name), "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "host": socket.gethostname(), "kind": os.name, "for": purpose,
                       "since": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, f)
        try:
            os.rename(pending, path)
        except OSError as e:
            if e.errno not in (errno.ENOTEMPTY, errno.EEXIST):
                raise
            return False
    return True


@contextlib.contextmanager
def _lock(purpose, sleep=time.sleep, clock=time.time):
    """One start window per machine. Waits for another window to end and reports a stale-lock break."""
    path = os.path.join(shared_root(), LOCK)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    owner_name = "owner-%s.json" % uuid.uuid4().hex
    t0, note = clock(), ""
    while True:
        if not os.path.lexists(path) and _try_lock(path, purpose, owner_name):
            break
        owner = _lock_owner(path)
        try:
            age = time.time() - os.path.getmtime(path)
        except FileNotFoundError:
            continue
        dead = _dead_owner(owner)
        if age > LOCK_STALE_S or dead:
            description = _read_owner(owner)
            if _remove_lock(path, owner):
                note = "broke a start-window lock %d s old%s (%s)" % (age, ", its start process gone" if dead else "",
                                                                      description)
            continue
        if clock() - t0 > LOCK_STALE_S:
            raise Refused("another start holds the Player.log route of this machine (%s); not starting" % _owner(path))
        sleep(1)
    try:
        yield note
    finally:
        _remove_lock(path, os.path.join(path, owner_name))


def _dead_owner(owner):
    """True when the lock's owner is a process of this interpreter's kind on this host that is gone (a killed start):
    then nothing waits LOCK_STALE_S for it. Another host or kind (WSL python against Windows python) is never judged."""
    if owner is None:
        return False
    try:
        with open(owner, encoding="utf-8") as f:
            o = json.load(f)
        if o.get("host") != socket.gethostname() or o.get("kind") != os.name or os.name == "nt":
            return False
        os.kill(int(o["pid"]), 0)
    except ProcessLookupError:
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False
    return False


def _owner(path):
    return _read_owner(_lock_owner(path))


def _read_owner(owner):
    if owner is None:
        return "owner unreadable"
    try:
        with open(owner, encoding="utf-8") as f:
            return json.dumps(json.load(f))
    except (OSError, ValueError):
        return "owner unreadable"


# --- the window ------------------------------------------------------------------------------------------------------------

def _log_signature(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size


class Window:
    def __init__(self, name, routed, note, log=None):
        self.name, self.routed, self.note, self.log = name, routed, note, log
        self.t0 = time.time()
        self.before = _log_signature(log) if routed else None
        self.ended = ""

    def wait_open(self, pid_fn, sleep=time.sleep, clock=time.time, seen_s=SEEN_S, bound=OPEN_BOUND_S):
        """Wait until this game's own Player.log is written at or after the start -> the text of the end (promise
        window-ends-when-the-log-opens-or-the-game-is-gone)."""
        if not self.routed:
            self.ended = "unrouted"
            return self.ended
        start, seen = clock(), False
        while True:
            current = _log_signature(self.log)
            if current is not None and current != self.before and current[2] >= (self.t0 - SKEW_S) * 1e9:
                self.ended = "its log opened after %d s" % (clock() - start)
                return self.ended
            try:
                up = pid_fn()
            except Exception as e:  # noqa: BLE001 - a process list that cannot be read is no evidence of death
                up, why = None, "%s: %s" % (type(e).__name__, e)
            else:
                why = ""
            if up:
                seen = True
            elif seen and not why:
                self.ended = "the game exited before its log opened (%d s)" % (clock() - start)
                return self.ended
            elif not seen and clock() - start > seen_s:
                self.ended = "no game process within %d s%s" % (seen_s, " (%s)" % why if why else "")
                return self.ended
            if clock() - start > bound:
                self.ended = "its log did not open within %d s (OPEN_BOUND_S)" % bound
                return self.ended
            sleep(1)

    def text(self):
        parts = [self.note, self.ended]
        return "log route: " + "; ".join(p for p in parts if p) if any(parts) else ""


@contextlib.contextmanager
def window(name, purpose="a game start", sleep=time.sleep, clock=time.time):
    """The start window of game `name`: lock, route Logs to its own folder, yield a Window; at the end point Logs at
    Logs.a again and release. On a machine that needs no route, a Window that does nothing (no lock)."""
    import game_instance
    name = game_instance.check_name(name)
    if not needed(name):
        yield Window(name, False, "")
        return
    with _lock("%s: %s" % (game_instance._n(name), purpose), sleep, clock) as broke:
        w = None
        try:
            routed, note = ensure(name)
            w = Window(name, routed, "; ".join(x for x in (broke, note) if x), own_log(name) if routed else None)
            yield w
        finally:
            back = restore()
            if back and w is not None:
                w.note = "; ".join(x for x in (w.note, back) if x)


def status():
    root = shared_root()
    link = os.path.join(root, LINK)
    lock = os.path.join(root, LOCK)
    kind = "junction" if is_link(link) else ("real folder" if os.path.isdir(link) else "absent")
    return {"shared": root, "Logs": kind, "target": target(link), "Logs.a": os.path.isdir(os.path.join(root, A_DIR)),
            "lock": _owner(lock) if os.path.isdir(lock) else None}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[argv.index("--") + 1:] if "--" in argv else []
    argv = argv[:argv.index("--")] if "--" in argv else argv
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("restore")
    w = sub.add_parser("window")
    w.add_argument("game")
    w.add_argument("--for", dest="purpose", default="a game start")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "status":
            print(json.dumps(status()))
            return EX_OK
        if a.cmd == "restore":
            print(restore() or "Logs already points at %s, or is no junction" % A_DIR)
            return EX_OK
        if not cmd:
            ap.error("window needs -- CMD...")
        import game_instance
        with window(a.game, a.purpose) as win:
            # Hang guard: past LOCK_STALE_S the window's lock reads stale and another start may take it, so a CMD
            # that runs longer already breaks the one-window promise (CMD is a start that returns once launched).
            try:
                rc = subprocess.run(cmd, timeout=LOCK_STALE_S, stdin=subprocess.DEVNULL).returncode
            except subprocess.TimeoutExpired:
                print("FAILED: the start command ran past %d s (the window's lock is stale then)" % LOCK_STALE_S)
                rc = EX_FAIL
            if rc == 0:
                win.wait_open(lambda: game_instance.pid(a.game))
            else:
                win.ended = "start command exited %d" % rc
        print(win.text() or "log route: none needed")
        return EX_OK if rc == 0 else EX_FAIL
    except Refused as e:
        print("REFUSED: %s" % e)
        return EX_REFUSED
    except OSError as e:
        print("COULD NOT LOOK: %s: %s" % (type(e).__name__, e))
        return EX_BLIND


if __name__ == "__main__":
    sys.exit(main())
