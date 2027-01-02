"""driver_lock.py - the exclusive bridge DRIVER lock, keyed on process identity (BRIDGE_LOCK_HARDEN_ALIVE_MEANS_A_PID).

The ledger lock (`rimflow bridge take`) knows SEATS and judges liveness from ledger events, so two BENCH windows
cannot be told apart (CLAUDE.md, handoff.py) and a crashed window stays "alive" for 45 minutes. This lock is a
second, stricter witness the ledger lock now consults:

  * ONE file on the drive every clone and python.exe can see (D:\\ClaudeWork\\rimmandrake\\scratch\\DRIVER_LOCK.json),
    created with O_CREAT|O_EXCL - the filesystem picks exactly one winner.
  * the holder is a PROCESS: {pid, start time, boot_id, platform}. The owner process is the nearest `claude` or `codex`
    ancestor (the agent window), else the parent shell - not the short-lived rimflow process.
  * liveness is that process existing with the same start time on the same boot; a pid reused by a new process
    is a different holder. Heartbeat age is reported; it decides only when the process cannot be inspected.
  * an UNREADABLE lock is an explicit failure (never read as free); --force breaks it and records why.
  * every take bumps a generation (kept beside the lock), so a stale holder can tell it was superseded.
  * every change to an EXISTING lock (renew, heartbeat, break, release) runs inside a fence: a short-lived
    `<lock>.op` file made with O_CREAT|O_EXCL (DRIVER_LOCK_FIX_UNFENCED_WRITES). Without it a holder that read the
    lock, then lost it to a newer generation, overwrote (heartbeat) or deleted (release) the replacement, and both
    believed they held it. Creating a lock that is absent needs no fence: O_EXCL already picks one winner.

Release requires the same identity, or force (recorded). Disabled under a redirected RIMFLOW_LEDGER unless
RIMFLOW_DRIVER_LOCK names a path, so selftests never touch the real lock.
"""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[3] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import calendar
import contextlib
import json
import os
import re
import socket
import subprocess
import sys
import time

DEFAULT = rm_win("scratch", "DRIVER_LOCK.json") if os.name == "nt" else rm_str("scratch", "DRIVER_LOCK.json")
STALE_HEARTBEAT_S = 45 * 60          # only consulted when the holder process cannot be inspected
WRITING_GRACE_S = 3.0
FENCE_STALE_S = 60.0                 # a fence is held for milliseconds; one this old whose holder cannot be inspected
                                     # belongs to a crashed process (an inspectable holder: its liveness decides)
FENCE_EMPTY_S = 2.0                  # an empty fence younger than this is still being written
FENCE_WAIT_S = 15.0
# How long a deploy's game is kept for the mod it served (reserve). Danger: a mod whose driver never starts (no run slot,
# a hold, a launch refusal) keeps a game from every other mod. Evidence: tick_steps.jsonl on Archmagi, 5,319 ticks over
# 210 h to 2026-12-13: gap median 133 s, longest 1,245 s; a visit launch after the tick takes about 1 min
# (old-pipeline:design/specs/2026-11-24-game-deploy-own-unit/boundary.md LIMITS). When it ends the tick frees the game and says so.
RESERVE_S = 1800  # budget: danger=a mod whose driver never starts keeps a game from all others; ends no work, frees a game


# The hold history beside each lock: one JSON line per new hold ("take") and per release, so how long each game was held,
# by whom and for what can be read afterwards (RIMMANDRAKE_ADD_STEVE3_AND_MEASURE_HELD_GAME_USE: the lock kept only its
# current holder, and three days of holds could be rebuilt only as a lower bound). A heartbeat renewal writes nothing.
HISTORY_SUFFIX = ".holds.jsonl"
QUEUE_SUFFIX = ".queue"    # <lock>.queue/: the waiters for the game (game_wait.py); a directory that holds no ticket is removed
# budget: danger=a history that grows with no bound fills the data root; ends no work: past it the file moves to .1 (one
# old copy kept) and a new one starts. Evidence: a take and a release are ~400 bytes; 4 MB holds about 10,000 holds.
HISTORY_MAX_BYTES = 4 * 1024 * 1024


def _history(path, event, body, **extra):
    """Append one line to path's hold history. Never raises: a history that cannot be written loses its line, never the
    take or the release it records."""
    try:
        h = path + HISTORY_SUFFIX
        try:
            if os.path.getsize(h) > HISTORY_MAX_BYTES:
                os.replace(h, h + ".1")
        except OSError:
            pass
        ident = (body or {}).get("identity") or {}
        row = {"at": _now(), "event": event, "seat": (body or {}).get("seat"), "purpose": (body or {}).get("purpose"),
               "generation": (body or {}).get("generation"), "pid": ident.get("pid"), "host": ident.get("host"),
               "acquired": (body or {}).get("acquired"), "role_unit": (body or {}).get("role_unit"),
               "clone": (body or {}).get("clone")}
        row.update(extra)
        with open(h, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    except Exception:  # noqa: BLE001 - the history is a record, never a gate
        pass


def holds(path, since, until):
    """-> the hold history rows of lock `path` (its one old copy first) whose time lies in [since, until] (epochs),
    oldest first; None when that span cannot be read: no lock path, no history, a line or time that cannot be read, or
    a history that begins after `since` (what came before it is unknown). The history is a record, never a gate: its
    reader decides what an unread span means (left_open_continue.no_game keeps its guard)."""
    if not path:
        return None
    rows, first = [], None
    for h in (path + HISTORY_SUFFIX + ".1", path + HISTORY_SUFFIX):
        try:
            with open(h, encoding="utf-8") as f:
                lines = [ln for ln in f if ln.strip()]
        except FileNotFoundError:
            continue
        except OSError:
            return None
        for ln in lines:
            try:
                row = json.loads(ln)
                t = calendar.timegm(time.strptime(row["at"], "%Y-%m-%dT%H:%M:%SZ"))
            except (ValueError, KeyError, TypeError):
                return None
            first = t if first is None else min(first, t)
            if since <= t <= until:
                rows.append(row)
    if first is None or first > since:
        return None
    return rows


class FenceBusy(Exception):
    pass


class _Moved(Exception):
    """The lock changed between the unfenced liveness judgment and the fenced re-read: judge again."""


def held_at(path, t):
    """-> the take row of the hold that stood on lock `path` at epoch `t` (the last history row at or before t, when it
    is a take), or None when the last row before t is a release. Raises ValueError when that cannot be known: no lock
    path, no history, an unreadable line, or no row at or before t (what stood then is unknown). `holds` gives only the
    rows inside a span, so a game held from before a run's launch to after its end shows no row there."""
    if not path:
        raise ValueError("no lock path")
    last = None
    for h in (path + HISTORY_SUFFIX + ".1", path + HISTORY_SUFFIX):
        try:
            with open(h, encoding="utf-8") as f:
                lines = [ln for ln in f if ln.strip()]
        except FileNotFoundError:
            continue
        for ln in lines:
            try:
                row = json.loads(ln)
                when = calendar.timegm(time.strptime(row["at"], "%Y-%m-%dT%H:%M:%SZ"))
            except (ValueError, KeyError, TypeError) as e:
                raise ValueError("a history line of %s cannot be read (%s)" % (h, e))
            if when <= t and (last is None or when >= last[0]):
                last = (when, row)
    if last is None:
        raise ValueError("the history of %s has no row at or before that time" % path)
    return last[1] if last[1].get("event") == "take" else None


def lock_path():
    env = os.environ.get("RIMFLOW_DRIVER_LOCK")
    if env is not None:
        return env or None
    if os.environ.get("RIMFLOW_LEDGER"):
        return None
    if (os.environ.get("RM_GAME_INSTANCE") or "").strip().lower() not in ("", "a"):
        import game_instance            # a second game has its own driver, so its own lock, beside its data
        path = game_instance.lock_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path
    return DEFAULT if os.path.isdir(os.path.dirname(DEFAULT)) else None


# the clone whose code took the lock: wrapup releases a hold its ending agent left from its own clone (= model.ROOT)
TAKER_CLONE = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def current_boot_id():
    if sys.platform == "darwin":
        return _darwin_boot_id()
    try:
        with open("/proc/sys/kernel/random/boot_id") as fh:
            return fh.read().strip()
    except OSError:
        return None


def _proc_start(pid):
    """Start time of a Linux pid in seconds since boot (from /proc/<pid>/stat), or None."""
    try:
        with open("/proc/%d/stat" % pid) as fh:
            rest = fh.read().rsplit(")", 1)[1].split()
        return round(int(rest[19]) / os.sysconf("SC_CLK_TCK"), 2)
    except (OSError, IndexError, ValueError):
        return None


_DARWIN_STARTS = {}     # macOS pid -> UTC start epoch float, read once per process
_DARWIN_BOOT_ID = None  # cached kern.bootsessionuuid on macOS


def _darwin_boot_id():
    """-> immutable per-boot UUID from sysctl kern.bootsessionuuid (macOS equivalent of Linux boot_id), or None."""
    global _DARWIN_BOOT_ID
    if _DARWIN_BOOT_ID is not None:
        return _DARWIN_BOOT_ID
    try:
        r = subprocess.run(["sysctl", "-n", "kern.bootsessionuuid"], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=15)  # budget: class=call
    except (OSError, subprocess.SubprocessError):
        return None
    val = (r.stdout or "").strip() if r.returncode == 0 else ""
    if not val or len(val) < 8 or any(c.isspace() for c in val):
        return None
    _DARWIN_BOOT_ID = val
    return _DARWIN_BOOT_ID


def _darwin_probe(pid):
    """-> ('alive', utc_start_epoch) | ('gone', None) | ('unknown', None) on macOS (no /proc).
    Uses os.kill(pid, 0) for definite ESRCH ('gone') and `ps -o lstart=` in UTC to tell a live process from a
    reused pid. Any ps timeout/error/unparseable output while the pid exists returns 'unknown' (heartbeat decides)."""
    if pid <= 0:
        return "gone", None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return "gone", None
    except PermissionError:
        pass
    except OSError:
        return "unknown", None
    r = None
    try:
        r = subprocess.run(["ps", "-o", "lstart=", "-p", str(int(pid))], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, env=dict(os.environ, LC_ALL="C", TZ="UTC"),
                           timeout=15)  # budget: class=call
    except (OSError, subprocess.SubprocessError):
        pass
    if r is not None and r.returncode == 0:
        out = " ".join((r.stdout or "").split())
        if out:
            try:
                return "alive", float(calendar.timegm(time.strptime(out, "%a %b %d %H:%M:%S %Y")))
            except ValueError:
                return "unknown", None
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return "gone", None
    except OSError:
        pass
    return "unknown", None


def _darwin_start(pid):
    if _DARWIN_STARTS.get(pid) is None:
        _DARWIN_STARTS[pid] = _darwin_probe(pid)[1]
    return _DARWIN_STARTS[pid]


def _comm(pid):
    if sys.platform == "darwin":
        try:
            r = subprocess.run(["ps", "-o", "comm=", "-p", str(int(pid))], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=15)  # budget: class=call
            return os.path.basename((r.stdout or "").strip()) if r.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError, ValueError):
            return ""
    try:
        with open("/proc/%d/comm" % pid) as fh:
            return fh.read().strip()
    except OSError:
        return ""


def _ppid(pid):
    if sys.platform == "darwin":
        try:
            r = subprocess.run(["ps", "-o", "ppid=", "-p", str(int(pid))], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=15)  # budget: class=call
            return int((r.stdout or "").strip()) if r.returncode == 0 else None
        except (OSError, subprocess.SubprocessError, ValueError):
            return None
    try:
        with open("/proc/%d/stat" % pid) as fh:
            return int(fh.read().rsplit(")", 1)[1].split()[1])
    except (OSError, IndexError, ValueError):
        return None


# Processes that are ancestors of many unrelated runs and outlive them: a hold recorded on one would read as "this process
# tree" to every run below it. WSL names its relay "Relay(<pid>)" and its session leader "SessionLeader" (both /init): the
# Abyss run's orphaned waiter claimed Steve1 under the relay on 2026-12-22, and four other runs were told the game was theirs.
SESSION_MANAGERS = ("systemd", "init", "launchd", "SessionLeader", "tmux", "tmux: server")


def is_session_manager(comm):
    return comm in SESSION_MANAGERS or comm.startswith(("Relay(", "init("))


def owner_pid():
    """The process that owns a take: RM_DRIVER_PID, else the nearest Claude/Codex ancestor, else the parent."""
    env = os.environ.get("RM_DRIVER_PID")
    if env and env.isdigit():
        return int(env)
    if os.name == "nt":
        return os.getppid()
    p = os.getpid()
    for _ in range(12):
        p = _ppid(p)
        if not p or p <= 1:
            break
        if _comm(p) in ("claude", "codex"):
            return p
    parent = os.getppid()
    # An orphan (a waitalive job runs in its own session) has systemd --user or init for its parent: that process is every
    # detached run's ancestor and never ends, so a take it held would be read as its own by every other run (ArchBig,
    # 2026-12-15 02:05). The orphan then owns its take itself; a job that must hold past its own end carries
    # RM_DRIVER_PID (waitalive.driver_env).
    if parent <= 1 or is_session_manager(_comm(parent)):
        return os.getpid()
    return parent


_NT_STARTS = {}     # Windows pid -> its start time, read once per process: a pid's start never changes while we live


def my_identity():
    pid = owner_pid()
    if os.name == "nt":
        # RIMMANDRAKE_MEASURE_FLOWWORKS_DIG_CALL_QUARTER_SECOND_ON_SITTING_MAP: _win_start spawns powershell.exe
        # (~230 ms), and host_guard._reentrant asks for this identity before every mutating bridge call. Only a read
        # start is kept; an unreadable one (None) is asked again next time.
        if _NT_STARTS.get(pid) is None:
            _NT_STARTS[pid] = _win_start(pid)
        return {"pid": pid, "start": _NT_STARTS[pid], "boot_id": None, "platform": "nt", "host": socket.gethostname()}
    if sys.platform == "darwin":
        return {"pid": pid, "start": _darwin_start(pid), "boot_id": _darwin_boot_id(), "platform": "darwin",
                "host": socket.gethostname()}
    me = {"pid": pid, "start": _proc_start(pid), "boot_id": current_boot_id(), "platform": "wsl",
          "host": socket.gethostname()}
    if os.environ.get("WSL_DISTRO_NAME"):   # lets a Windows python.exe find this holder's /proc (_wsl_proc_root)
        me["distro"] = os.environ["WSL_DISTRO_NAME"]
    return me


USER_HZ = 100                           # /proc/<pid>/stat's clock: fixed at 100 by the Linux x86 ABI (getconf CLK_TCK)
_UNC = ("\\\\wsl.localhost\\", "\\\\wsl$\\")


def _wsl_distro():
    """-> the WSL distro this code lives in, from its own path when Windows python runs it from a WSL clone
    (\\\\wsl.localhost\\<distro>\\... or \\\\wsl$\\<distro>\\...), else WSL_DISTRO_NAME, else None."""
    here = os.path.abspath(__file__).replace("/", "\\")
    for pre in _UNC:
        if here.lower().startswith(pre):
            return here[len(pre):].split("\\", 1)[0] or None
    return os.environ.get("WSL_DISTRO_NAME") or None


def _wsl_proc_root(ident):
    """-> the directory a Windows python reads a WSL holder's /proc through, or None (cannot inspect it)."""
    distro = ident.get("distro") or _wsl_distro()
    return "\\\\wsl.localhost\\%s\\proc" % distro if distro else None


def _wsl_alive_from_windows(ident, root):
    """True / False / None for a WSL holder seen from Windows python, through the distro's /proc share (about 4 ms,
    measured 2026-11-21). Without it a Windows caller judged a WSL holder by heartbeat alone: a holder that died read
    held for 45 min, and one holding longer than 45 min read gone, so a python.exe claim could break a live hold
    (RIMMANDRAKE_READ_GAME_LOCK_FRESH_WINDOWS_PYTHON_SLIPPED_PAST_ONCE). Only a definite answer is True or False: a
    share that cannot be read is None, and the heartbeat decides."""
    try:
        with open(os.path.join(root, "sys", "kernel", "random", "boot_id")) as fh:
            boot = fh.read().strip()
    except OSError:
        return None
    if ident.get("boot_id") and boot and ident["boot_id"] != boot:
        return False
    try:
        with open(os.path.join(root, str(int(ident.get("pid") or 0)), "stat")) as fh:
            rest = fh.read().rsplit(")", 1)[1].split()
        st = round(int(rest[19]) / USER_HZ, 2)
    except FileNotFoundError:
        return False
    except (OSError, IndexError, ValueError):
        return None
    return ident.get("start") is not None and abs(st - ident["start"]) < 0.05


def clone_key(path):
    """A clone path in one spelling for both sides, or None for an empty one: \\\\wsl.localhost\\Ubuntu\\home\\x and
    /home/x -> /home/x; D:\\Luke\\dev and /mnt/d/Luke/dev -> /mnt/d/luke/dev (a Windows drive is case-blind)."""
    if not path:
        return None
    p = str(path).replace("\\", "/")
    for pre in ("//wsl.localhost/", "//wsl$/"):
        if p.lower().startswith(pre):
            rest = p[len(pre):].split("/", 1)
            p = "/" + (rest[1] if len(rest) > 1 else "")
            break
    else:
        if len(p) >= 2 and p[1] == ":":
            p = "/mnt/%s%s" % (p[0].lower(), p[2:])
    p = p.rstrip("/") or "/"
    return p.lower() if p.lower().startswith("/mnt/") else p


def _win_probe(pid):
    """-> ("alive", start) | ("gone", None) | ("unknown", None). Only a definite "no such process" is "gone": a
    timeout, a missing powershell.exe, a refused StartTime or unparseable output is "unknown" (cannot inspect, so the
    heartbeat decides) - never death (DRIVER_LOCK_FIX_UNFENCED_WRITES: a PowerShell timeout on a LIVE holder read as
    dead and let an ordinary take break a fresh lock)."""
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                            "$p = Get-Process -Id %d -ErrorAction SilentlyContinue; if ($null -eq $p) { 'GONE' } "
                            "else { ([DateTimeOffset]$p.StartTime).ToUnixTimeMilliseconds() }" % pid],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return "unknown", None
    out = (r.stdout or "").strip()
    if r.returncode == 0 and out == "GONE":
        return "gone", None
    try:
        return "alive", int(out) / 1000.0
    except ValueError:
        return "unknown", None


def _win_start(pid):
    """Start time of a Windows pid, or None (gone or not inspectable - callers that must tell them apart use
    _win_probe)."""
    return _win_probe(pid)[1]


def _local_host():
    return socket.gethostname().lower()


def process_alive(ident):
    """True / False / None (cannot inspect). Same pid AND same start time, or it is a different process.

    A holder on ANOTHER machine (identity host differs; BRIDGE_LOCK_WIDEN_ONE_PER_HOST) cannot be inspected from
    here: its pid means nothing in this machine's /proc, so it reads None and the heartbeat decides. Without this a
    lock Archmagi took on SteveDesktop read as "process gone" at once and any local take broke it."""
    host = (ident.get("host") or "").lower()
    if host and host != _local_host():
        return None
    plat = ident.get("platform")
    if plat == "wsl" and os.name != "nt" and sys.platform != "darwin":
        if ident.get("boot_id") and current_boot_id() and ident["boot_id"] != current_boot_id():
            return False
        st = _proc_start(int(ident.get("pid") or 0))
        return st is not None and ident.get("start") is not None and abs(st - ident["start"]) < 0.05
    if plat == "wsl" and os.name == "nt":                   # seen from Windows python: read the distro's /proc through its share
        root = _wsl_proc_root(ident)
        return _wsl_alive_from_windows(ident, root) if root else None
    if plat == "darwin":
        if sys.platform != "darwin":
            return None
        if ident.get("boot_id") and _darwin_boot_id() and ident["boot_id"] != _darwin_boot_id():
            return False
        state, st = _darwin_probe(int(ident.get("pid") or 0))
        if state == "gone":
            return False
        if state != "alive" or ident.get("start") is None:
            return None
        return abs(st - ident["start"]) < 0.5
    if plat == "nt":
        state, st = _win_probe(int(ident.get("pid") or 0))
        if state == "gone":
            return False
        if state != "alive" or ident.get("start") is None:
            return None                       # cannot inspect: the heartbeat decides, never "dead"
        return abs(st - ident["start"]) < 1.0
    return None


def same_process(a, b):
    return bool(a and b) and a.get("pid") == b.get("pid") and a.get("start") == b.get("start") \
        and a.get("boot_id") == b.get("boot_id") and a.get("platform") == b.get("platform")


def _read(path):
    """-> (dict|None, problem|None). Missing -> (None, None)."""
    try:
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
    except FileNotFoundError:
        return None, None
    except OSError as e:
        return None, "UNREADABLE (%s)" % e
    try:
        d = json.loads(raw)
        if not isinstance(d, dict) or "identity" not in d:
            raise ValueError("no identity")
        return d, None
    except ValueError as e:
        try:
            young = time.time() - os.path.getmtime(path) < WRITING_GRACE_S and not raw.strip()
        except OSError:
            young = False
        return None, ("WRITING" if young else "UNREADABLE (%s: %r)" % (e, raw[:60]))


def _gen_path(path):
    return path + ".gen"


def _last_gen(path, cur=None):
    g = (cur or {}).get("generation") or 0
    try:
        with open(_gen_path(path)) as fh:
            g = max(g, int(fh.read().strip() or 0))
    except (OSError, ValueError):
        pass
    return g


def _heartbeat_age(cur):
    try:
        # calendar.timegm, not mktime + time.timezone: the latter is an hour off whenever DST is in force, so every
        # heartbeat read 3600 s too old and a not-inspectable holder was ALWAYS stale (found 2026-10-25, PDT).
        return time.time() - calendar.timegm(time.strptime(cur.get("heartbeat", ""), "%Y-%m-%dT%H:%M:%SZ"))
    except (ValueError, OverflowError):
        return None


def owner_held(cur, verdict=None):
    """His OWNER lock binds while its process lives, and for 45 min after: his `bridge take` process exits at once, the
    hold does not. Only a caller that measured his last interaction may pass (host_guard says why). verdict: an
    _alive(cur) already measured."""
    if not cur or cur.get("seat") != "OWNER":
        return False
    age = _heartbeat_age(cur)
    return (verdict or _alive(cur))[0] or (age is not None and age < STALE_HEARTBEAT_S)


def _alive(cur):
    """Holder liveness: process identity first; heartbeat only when the process cannot be inspected."""
    ident = cur.get("identity") or {}
    foreign = (ident.get("host") or "").lower() not in ("", _local_host())   # another machine's boot_id never matches
    local_plat = "nt" if os.name == "nt" else ("darwin" if sys.platform == "darwin" else "wsl")
    if not foreign and ident.get("platform") == local_plat and local_plat in ("wsl", "darwin") \
            and ident.get("boot_id") and current_boot_id() and ident["boot_id"] != current_boot_id():
        return False, "holder's machine has rebooted since (boot_id changed)"
    a = process_alive(ident)
    if a is not None:
        return a, "holder process pid %s %s" % (ident.get("pid"), "alive" if a else "gone")
    age = _heartbeat_age(cur)
    if age is not None and age < STALE_HEARTBEAT_S:
        return True, "holder process not inspectable from here; heartbeat %d s old" % age
    return False, "holder process not inspectable and heartbeat stale/absent"


def _create(path, body):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(body, fh)
        fh.flush()
        os.fsync(fh.fileno())
    try:
        with open(_gen_path(path), "w") as fh:
            fh.write(str(body["generation"]))
    except OSError:
        pass


def _fence_path(path):
    return path + ".op"


def _fence_identity():
    """The fence holder is THIS process (the fence lives milliseconds, not a window's take)."""
    pid = os.getpid()
    if os.name == "nt":
        return {"pid": pid, "start": None, "boot_id": None, "platform": "nt", "host": socket.gethostname()}
    if sys.platform == "darwin":
        return {"pid": pid, "start": _darwin_start(pid), "boot_id": _darwin_boot_id(), "platform": "darwin",
                "host": socket.gethostname()}
    return {"pid": pid, "start": _proc_start(pid), "boot_id": current_boot_id(), "platform": "wsl",
            "host": socket.gethostname()}


def _fence_stale(raw, age):
    """-> True when the fence whose content is `raw` and mtime age is `age` belongs to a dead process.
    🔴 Age alone never breaks a fence an inspectable LIVE process holds (RIMMANDRAKE_HARDEN_BRIDGE_LOCK_OWNER_HOLES:
    a 10 s mtime rule let a holder stalled inside the fence - a slow D: drive - have it renamed away under it, and two
    writers both entered the critical section). Its holder gone: stale at once. Not inspectable (another machine, a
    legacy "pid host time" fence, an unparseable one): stale after FENCE_STALE_S."""
    if not raw.strip():
        return age > FENCE_EMPTY_S
    try:
        ident = json.loads(raw)
        if not isinstance(ident, dict) or "pid" not in ident:
            raise ValueError("not a fence identity")
    except ValueError:
        return age > FENCE_STALE_S
    me = _fence_identity()
    if all(ident.get(k) == me[k] for k in ("pid", "platform", "host")):
        return False                              # this very process holds it: live by definition
    alive = process_alive(ident)
    if alive is False:
        return True
    if alive is True:
        return False
    return age > FENCE_STALE_S


def _read_raw(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


@contextlib.contextmanager
def _fence(path):
    """Hold `<lock>.op` (O_EXCL) for one read-check-write of the lock. Raises FenceBusy after FENCE_WAIT_S. A fence is
    broken only when _fence_stale says its holder is dead, and only the very fence that was judged: it is renamed aside
    and compared, and anything else (a fence made in between) is put back. Ours is removed only while it still holds
    our nonce, so a fence broken as stale and re-made by another process is never deleted by us."""
    op = _fence_path(path)
    nonce = json.dumps(dict(_fence_identity(), t="%.6f" % time.time()))
    deadline = time.time() + FENCE_WAIT_S
    judged = {}                                   # fence content -> its liveness probe, at most one probe each
    while True:
        try:
            fd = os.open(op, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except (FileExistsError, PermissionError):  # Windows: a fence pending delete refuses with access denied
            try:
                raw = _read_raw(op)
                age = time.time() - os.path.getmtime(op)
                if raw is not None:
                    key = (raw, age > FENCE_STALE_S, age > FENCE_EMPTY_S)
                    if key not in judged:
                        judged[key] = _fence_stale(raw, age)
                    if judged[key]:
                        aside = "%s.stale.%d" % (op, os.getpid())
                        os.rename(op, aside)
                        if _read_raw(aside) != raw:   # another process made a fresh fence between read and rename
                            try:
                                fd2 = os.open(op, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
                                with os.fdopen(fd2, "w", encoding="utf-8") as fh:
                                    fh.write(_read_raw(aside) or "")
                            except OSError:
                                pass
                        os.remove(aside)
                        continue
            except OSError:
                pass
            if time.time() > deadline:
                raise FenceBusy("driver lock fence %s held past %.0f s" % (op, FENCE_WAIT_S))
            time.sleep(0.05)
            continue
        except OSError as e:                          # no lock directory, read-only disk: never act unfenced
            raise FenceBusy("driver lock fence %s cannot be made (%s)" % (op, e))
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(nonce)
        break
    try:
        yield
    finally:
        try:
            with open(op, encoding="utf-8") as fh:
                mine = fh.read() == nonce
            if mine:
                os.remove(op)
        except OSError:
            pass


def _reserved_path(path):
    return path + ".reserved"


def reservation(path, now=None):
    """-> the game's reservation {mod, purpose, at, until, unit, attempt, expired} or None. A reservation is a courtesy
    that a deploy leaves for the visit it served (a mod keep), or that a launch leaves for the run it starts (a run keep:
    `attempt`, keep_for_run), so a record that cannot be read holds nothing (its tick sweep removes it)."""
    try:
        with open(_reserved_path(path), encoding="utf-8") as fh:
            d = json.load(fh)
        if (not isinstance(d, dict) or not (d.get("mod") or d.get("attempt"))
                or not isinstance(d.get("until"), (int, float))):
            raise ValueError("no mod, no run or no end")
    except (OSError, ValueError):
        return None
    return dict(d, expired=(now if now is not None else time.time()) >= d["until"])


def reserve(path, mod, purpose, unit=None, ttl=None, now=None, attempt=None, keeper=None):
    """Keep the game of lock `path` for `mod`'s visit until `ttl` (RESERVE_S) from now. Written by a deploy while it still
    holds the lock, so the game is never free and unreserved between the deploy and its visit. attempt: a run keep
    (keep_for_run), for that one launch attempt only. -> the record; a standing walk keep of another (keep_for_walk) is
    never written over: then that record comes back."""
    at = now if now is not None else time.time()
    body = {"mod": mod, "purpose": purpose, "unit": unit, "at": at, "until": at + (ttl if ttl is not None else RESERVE_S)}
    if attempt:
        body.update(attempt=attempt, keeper=keeper)
    with _keep_fence(path):
        his = _walk_keep(path, now)
        if his and his["attempt"] != attempt:
            return his
        _replace(_reserved_path(path), body)
    return body


@contextlib.contextmanager
def _keep_fence(path):
    """The lock's fence round one read-check-write of the reservation: a run's keep read the record before his walk's keep was
    written, and wrote over it after. A busy fence is an OSError, which every writer of a keep already says."""
    try:
        with _fence(path):
            yield
    except FenceBusy as e:
        raise OSError(str(e))


# --- his walk's keep: a walk of the user stands on this game ----------------------------------------------------------
# Danger guarded: 2026-12-31 3:20 PM PST the Jawa walk stood ready on ArchSmall. The keep that its set-up asked for was
# refused, because a launch had kept the game for another run; the set-up released its hold, and in the 2 s before the
# walk's claim that run took the game and put its own mods on it. His walk's keep stands over every other keep, is
# written over by none, and only his OWNER take, the walk's own take (RM_ATTEMPT_ID) or a --force take passes it. It
# stands while the walk does, held or not: a walk whose holder was killed still refuses every run.
# budget: danger=a walk that nobody ended keeps a game from every run for good; ends no work, frees a game. Evidence: the
# budget: walk's own holder ends at 12 h (HanSolo walk.py HOLD_MAX_S)
WALK_KEEP_S = 12 * 3600


def _walk_keep(path, now=None):
    """-> the standing walk keep of lock `path`, or None. One file read, no process looked at: it is asked inside the fence."""
    rec = reservation(path, now=now)
    return rec if rec and rec.get("walk") and rec.get("attempt") and not rec["expired"] else None


def keep_for_walk(path, walk, purpose, ttl=None, now=None):
    """Keep the game of lock `path` for the user's walk `walk` (an id that its own takes carry as RM_ATTEMPT_ID). A run's or a
    deploy's keep gives way; another walk's never does. -> (True, record; `gave_way`: the keep that it replaced, in words) or
    (False, why)."""
    if not walk:
        return False, "no walk named to keep it for"
    at = now if now is not None else time.time()
    body = {"mod": None, "purpose": purpose, "unit": None, "at": at, "until": at + (ttl if ttl is not None else WALK_KEEP_S),
            "attempt": walk, "keeper": None, "walk": True}
    with _keep_fence(path):
        cur = reservation(path, now=now)
        cur = None if not cur or cur["expired"] or cur.get("attempt") == walk else cur
        if cur and cur.get("walk"):
            return False, _walk_words(cur)
        _replace(_reserved_path(path), body)
    return True, dict(body, gave_way=_keep_who(cur) if cur else None)


def _walk_words(rec):
    return ("a walk of the user stands on it (%s, %s) until %s: no run takes it before that walk ends (HanSolo's walk.py end); "
            "take another free game. A walk that is over and was never ended: `game_lock.py keep <Game> --attempt %s --for over "
            "--unkeep`" % (rec["attempt"], rec.get("purpose") or "-", _hhmm(rec["until"]), rec["attempt"]))


# --- the run keep: the game a launch chose is kept for the run it starts, until that run takes it -----------------------
# Danger guarded: between a launch's choice of a free game and its run's first take (the Dispatch step files the item,
# writes the brief, a host syncs and makes the clone: 8:37 to 8:42 AM PST 2026-12-14, Steve2) any other taker won the
# game, and the run ended with no check run (RIMMANDRAKE_THE_GAME_THE_DISPATCH_STEP_CHOSE_FOR_A_RUN). The keep names the
# launch attempt (RM_ATTEMPT_ID, which the launched unit carries); only a take of that attempt, his OWNER take or a
# --force take passes it. It ends at the run's take, when its unit or (before the unit) its launcher process is gone,
# or at RESERVE_S (the same bound and evidence as a deploy's keep).
ATTEMPT_ENV = "RM_ATTEMPT_ID"
DEAD_UNIT_STATES = ("inactive", "failed", "not-found")


def my_attempt():
    """-> this run's launch attempt (RM_ATTEMPT_ID), or None."""
    return (os.environ.get(ATTEMPT_ENV) or "").strip() or None


def _unit_state(unit):
    """-> the unit's systemd ActiveState here, or "unknown" (could not look: never proof of death)."""
    try:
        r = subprocess.run(["systemctl", "--user", "show", "-p", "ActiveState", "-p", "LoadState", unit],
                           capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)  # budget: class=call
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    vals = dict(x.split("=", 1) for x in (r.stdout or "").splitlines() if "=" in x)
    if vals.get("LoadState") == "not-found":
        return "not-found"
    return vals.get("ActiveState") or "unknown"


def run_keep_dead(rec, unit_state=None):
    """-> why a run keep holds nothing any more (its unit, or before the unit its launcher, is gone), or None."""
    if rec.get("unit"):
        st = (unit_state or _unit_state)(rec["unit"])
        return "its run %s is %s" % (rec["unit"], st) if st in DEAD_UNIT_STATES else None
    keeper = rec.get("keeper")
    if isinstance(keeper, dict) and process_alive(keeper) is False:
        return "its launcher (pid %s) ended before a run started" % keeper.get("pid")
    return None


def run_keep(path, now=None, unit_state=None, rec=False):
    """-> the standing run keep of lock `path` ({attempt, unit, mod, purpose, until, ...}) or None: none, a mod keep,
    expired, or its run dead or never started (then the record is removed here, so a stale keep idles no game). rec: the
    reservation already read (one read of the record per query)."""
    rec = reservation(path, now=now) if rec is False else rec
    if not rec or not rec.get("attempt"):
        return None
    if rec["expired"] or run_keep_dead(rec, unit_state):
        unreserve(path, attempt=rec["attempt"])
        return None
    return rec


def keep_for_run(path, attempt, purpose, mod=None, unit=None, keeper=None, ttl=None, now=None):
    """Keep the game of lock `path` for launch `attempt` (a run keep). Another standing keep (a deploy's for another mod,
    or another run's) is never overwritten. -> (True, record) or (False, why it was not kept)."""
    if not attempt:
        return False, "no launch attempt to keep it for"
    cur = reservation(path, now=now)
    if cur and not cur["expired"] and cur.get("attempt") != attempt:
        other = run_keep(path, now=now) if cur.get("attempt") else (None if cur.get("mod") == mod else cur)
        if other:
            return False, "already kept for %s until %s" % (_keep_who(other), _hhmm(other["until"]))
    if cur and cur.get("walk") and cur.get("attempt") == attempt and not cur["expired"]:
        return True, cur        # a walk's keep is not made into a run's by a run that carries the walk's id
    if cur and cur.get("attempt") == attempt:
        unit = unit or cur.get("unit")
        keeper = keeper if keeper is not None else cur.get("keeper")
        now = now if now is not None else time.time()
        ttl = ttl if ttl is not None else max(0, cur["until"] - now)
    rec = reserve(path, mod, purpose, unit=unit, ttl=ttl, now=now, attempt=attempt, keeper=keeper)
    return (True, rec) if rec.get("attempt") == attempt else (False, _walk_words(rec))


def _keep_who(rec):
    if rec.get("walk"):
        return "the user's walk %s" % rec.get("attempt")
    return "run %s" % (rec.get("unit") or "attempt %s" % rec.get("attempt")) if rec.get("attempt") else \
        "%s's visit" % rec.get("mod")


def _hhmm(t):
    return time.strftime("%H:%M %Z", time.localtime(t))


def unreserve(path, mod=None, attempt=None):
    """Drop the reservation (only `mod`'s when given; only that run's keep when `attempt` is given). A run keep is
    dropped by its own attempt only, never by a mod. -> True when one was removed."""
    if not os.path.exists(_reserved_path(path)):
        return False
    try:
        with _keep_fence(path):         # never the keep that another writer put there after this look
            rec = reservation(path)
            if attempt and rec and rec.get("attempt") != attempt:
                return False
            if not attempt and rec and rec.get("attempt"):
                return False
            if mod and rec and rec["mod"] != mod:
                return False
            os.remove(_reserved_path(path))
            return True
    except OSError:
        return False


# A live judge look's marker beside the lock (judge_beside.live_look): the game it reads is not given back, and the held
# reading (held_idle.py) reads the hold as a look, never idle. Page: design/specs/2026-12-13-held-game-use/boundary.md.
LOOK_SUFFIX = ".look"


@contextlib.contextmanager
def look_mark(path, mod, scene):
    """Hold `<lock>.look` naming this process, `mod` and `scene` for the block; removed after (only while it is still
    ours). A marker that cannot be written costs only the reading, never the look."""
    me = _fence_identity()
    body = {"mod": mod, "scene": scene, "at": time.time(), "identity": me}
    p = path + LOOK_SUFFIX
    try:
        _replace(p, body)
    except OSError:
        pass
    try:
        yield body
    finally:
        try:
            with open(p, encoding="utf-8") as fh:
                if same_process((json.load(fh) or {}).get("identity"), me):
                    os.remove(p)
        except (OSError, ValueError, AttributeError):
            pass


def look_reading(path):
    """-> the live look marker of lock `path` ({mod, scene, at, identity}), or None: none, unreadable, or its process
    is gone. A marker whose process cannot be inspected counts while younger than STALE_HEARTBEAT_S."""
    try:
        with open(path + LOOK_SUFFIX, encoding="utf-8") as fh:
            rec = json.load(fh)
        if not isinstance(rec, dict) or not isinstance(rec.get("identity"), dict):
            return None
    except (OSError, ValueError):
        return None
    alive = process_alive(rec["identity"])
    if alive is None:
        alive = isinstance(rec.get("at"), (int, float)) and time.time() - rec["at"] < STALE_HEARTBEAT_S
    return rec if alive else None


def reserved_against(path, mod, seat, attempt=None, his_words=False):
    """-> why a take by a run of `mod` is refused, or None. A run keep (keep_for_run) refuses every take but its own
    attempt's; a mod keep refuses only a run of another mod, while it stands: the user's OWNER take, a run with no mod (a
    hand or Conductor take) and a --force take pass, as does every `pipe off` (read before this, game_lock.pipe_hold).
    his_words: the take of a sitting with him present (`--with-owner`): it passes every keep but his walk's."""
    if seat == "OWNER":
        return None
    kept = run_keep(path)
    if kept:
        if attempt and attempt == kept["attempt"]:
            return None
        if kept.get("walk"):
            return _walk_words(kept)
        if his_words:
            return None
        return ("the game is kept for %s (%s) until %s: a launch chose it for that run, which has not taken it yet; "
                "take another free game" % (_keep_who(kept), kept.get("purpose") or "-", _hhmm(kept["until"])))
    if not mod or his_words:
        return None
    rec = reservation(path)
    if rec and rec.get("attempt"):
        return None
    if not rec or rec["expired"] or rec["mod"] == mod:
        return None
    return "the game is kept for %s's visit until %s (its deploy just ended there: %s); a run of %s waits for that visit" % (
        rec["mod"], time.strftime("%H:%M %Z", time.localtime(rec["until"])), rec.get("purpose") or "-", mod)


def acquire(path, seat, purpose, identity, force=None, spare_owner=False, owner_heartbeat=None, for_mod=None, his_words=False):
    """-> {ok, generation, why, broke, holder, reserved}. force: a reason string to break a live or unreadable lock.
    for_mod: the mod this take is for, else the run's RM_CONTROL_MOD: a game a deploy kept for another mod is refused.
    his_words: see reserved_against."""
    mod = for_mod or os.environ.get("RM_CONTROL_MOD") or None
    attempt = my_attempt()

    def kept():
        return None if force else reserved_against(path, mod, seat, attempt, his_words)
    res = _acquire_fenced(path, seat, purpose, identity, force, spare_owner, owner_heartbeat, kept)
    if res.get("ok") and attempt and not _walk_keep(path):
        unreserve(path, attempt=attempt)    # the run it was kept for has taken it (his walk's keep stands until the walk ends)
    if res.get("ok") and mod:
        unreserve(path, mod)        # the mod it was kept for has taken it
    return res


def _keep_id(path):
    """-> what the reservation file holds now, without the clock: the same value means the same keep."""
    rec = reservation(path)
    return rec and {k: v for k, v in rec.items() if k != "expired"}


def _acquire_fenced(path, seat, purpose, identity, force, spare_owner, owner_heartbeat, kept=lambda: None):
    # Liveness is judged OUTSIDE the fence (a Windows probe may take 30 s; a fence that old reads as a crashed
    # holder's), then the fenced pass acts only on the very lock that was judged, and judges again if it moved. The keep is
    # judged the same way (kept(): why this take is refused, or None): a keep written after the judgment refuses the take.
    for _ in range(20):
        pre, _p = _read(path)
        why = None if pre is not None and same_process(pre["identity"], identity) else kept()     # its holder has it already
        keep = _keep_id(path)
        if why:
            return {"ok": False, "why": why, "reserved": True}
        verdict = _alive(pre) if pre is not None else None

        def judge(cur, pre=pre, verdict=verdict):
            if cur != pre:
                raise _Moved()
            return verdict
        try:
            with _fence(path):
                if _keep_id(path) != keep:
                    raise _Moved()
                res = _acquire(path, seat, purpose, identity, force, spare_owner, owner_heartbeat, judge)
            if res.get("ok") and seat == "OWNER":
                gline = _owner_acquired(path)
                if gline is not None:
                    res["guard"] = gline
            elif res.get("ok") and os.path.exists(path + ".sound"):       # launch_behind.SOUND_MARK: a walk left it loud
                line = _silence(path)
                if line:
                    print(line, file=sys.stderr)
            return res
        except _Moved:
            continue
        except FenceBusy as e:
            return {"ok": False, "why": "driver lock contended: %s" % e}
    return {"ok": False, "why": "driver lock contended: it kept changing under 20 judgments"}


def _acquire(path, seat, purpose, identity, force, spare_owner, owner_heartbeat, judge):
    for _ in range(20):
        cur, problem = _read(path)
        broke = False
        prev = None
        if problem == "WRITING":
            time.sleep(0.3)
            continue
        if problem:
            if not force:
                return {"ok": False, "why": "driver lock %s is %s - refusing to read it as free; break it with "
                        "--force \"<why>\" after looking at it" % (path, problem)}
            prev = None
        elif cur is not None:
            if same_process(cur["identity"], identity):
                cur["heartbeat"] = _now()
                cur["purpose"] = purpose or cur.get("purpose")
                _replace(path, cur)
                return {"ok": True, "generation": cur.get("generation"), "why": "already held by this process",
                        "broke": False}
            # owner_heartbeat: the lock of his the caller's verdict was measured on; any newer one was not cleared
            if owner_heartbeat and cur.get("seat") == "OWNER" and seat != "OWNER" \
                    and cur.get("heartbeat") != owner_heartbeat:
                return {"ok": False, "holder": cur, "why": "the OWNER's lock moved after his hold was measured (%s, "
                        "measured %s): measure again" % (cur.get("heartbeat"), owner_heartbeat)}
            alive, how = judge(cur)
            if (alive and not force) or (spare_owner and seat != "OWNER" and owner_held(cur, (alive, how))):
                return {"ok": False, "holder": cur, "why": "driver lock held by %s (%s), %s; for: %s" % (
                    cur.get("seat"), _who(cur["identity"]), how, cur.get("purpose"))}
            prev = cur
        if cur is not None or problem:
            aside = "%s.broken.%s.%d" % (path, time.strftime("%Y%m%dT%H%M%S"), os.getpid())
            try:
                os.rename(path, aside)
            except FileNotFoundError:
                continue
            took, _p = _read(aside)
            # the WHOLE lock must be the one judged, not just its generation: a heartbeat renewed between the check
            # and the rename keeps the generation but was never judged (a writer outside the fence: an older clone)
            if prev is not None and (took != prev or (
                    owner_heartbeat and prev.get("seat") == "OWNER"
                    and (took or {}).get("heartbeat") != owner_heartbeat)):
                try:                                  # someone re-took or renewed between read and rename: put it back
                    if took is not None:              # (an unreadable one stays aside: _create(None) wrote "null")
                        _create(path, took)
                except (FileExistsError, OSError, TypeError):
                    pass
                continue
            broke = True
        body = {"seat": seat, "purpose": purpose, "identity": identity, "acquired": _now(), "heartbeat": _now(),
                "generation": _last_gen(path, prev) + 1, "clone": TAKER_CLONE}
        if os.environ.get("RM_ROLE_UNIT"):            # which launched unit took it (seat_restart, wrapup attribute by it)
            body["role_unit"] = os.environ["RM_ROLE_UNIT"]
        if os.environ.get("RM_GAME_JOB"):             # the job it is for (HanSolo's door): game_wait, game_lock.in_my_tree
            body["job"] = os.environ["RM_GAME_JOB"]
        if force and (broke or problem):
            body["override"] = force
        if broke and prev is not None:
            body["took_from"] = {"seat": prev.get("seat"), "identity": prev.get("identity"),
                                 "generation": prev.get("generation")}
        try:
            _create(path, body)
        except FileExistsError:
            continue
        _history(path, "take", body, broke=bool(broke) or None, took_from=(body.get("took_from") or {}).get("seat"))
        return {"ok": True, "generation": body["generation"], "broke": broke, "why": "taken"}
    return {"ok": False, "why": "driver lock contended: gave up after 20 attempts"}


def hand_over(path, holder, seat, purpose, identity):
    """The hold of lock `path` passes from `holder` (the identity on the lock) to `identity` in one write: the lock file is
    replaced and never absent, so a taker that polls finds a live holder at every look. The old holder's later release and
    heartbeat find another holder and do nothing. -> {ok, generation, why}. The caller has checked that the hold is its own."""
    try:
        with _fence(path):
            cur, problem = _read(path)
            if problem or not cur or not same_process(cur["identity"], holder):
                return {"ok": False, "why": "the hold to hand over is gone (%s)" % (
                    problem or (cur and "held by %s, %s" % (cur.get("seat"), _who(cur["identity"]))) or "the game is free")}
            body = {"seat": seat, "purpose": purpose, "identity": identity, "acquired": _now(), "heartbeat": _now(),
                    "generation": _last_gen(path, cur) + 1, "clone": TAKER_CLONE,
                    "handed_from": {"seat": cur.get("seat"), "identity": cur["identity"], "generation": cur.get("generation")}}
            _replace(path, body)
            try:
                with open(_gen_path(path), "w") as fh:
                    fh.write(str(body["generation"]))
            except OSError:
                pass
            _history(path, "release", cur, held_s=_held_s(cur), asked_min=asked_min(cur), handed_to=seat)
            _history(path, "take", body, handed_from=cur.get("seat"))
    except FenceBusy as e:
        return {"ok": False, "why": "driver lock contended: %s" % e}
    if seat == "OWNER":
        _owner_acquired(path)
    return {"ok": True, "generation": body["generation"], "why": "handed over by %s" % cur.get("seat")}


def refusal(path, identity):
    """What acquire would say, without touching the lock -> why, or None (free, ours, or its holder is gone). A read-only
    gate must agree with the take behind it (TICK_SPEED_FIX_GAME_IDLES_WAITING: `bridge idle` said TAKEABLE, ours, while
    a window of the same seat held this lock, so Relentless planned 17 deploys per tick before the take refused it)."""
    cur, problem = _read(path)
    if problem == "WRITING":
        return None
    if problem:
        return "driver lock %s is %s" % (path, problem)
    kept = lambda: reserved_against(path, os.environ.get("RM_CONTROL_MOD") or None, None, my_attempt())  # noqa: E731  as acquire does
    if cur is None:
        return kept()
    if same_process(cur["identity"], identity):
        return None
    alive, how = _alive(cur)
    if not alive:
        return kept()
    return "driver lock held by %s (%s), %s; for: %s" % (cur.get("seat"), _who(cur["identity"]), how, cur.get("purpose"))


def _who(i):
    return "%s pid %s" % (i.get("platform"), i.get("pid"))


def _replace(path, body):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(body, fh)
    os.replace(tmp, path)


def heartbeat(path, identity):
    """Renew our own lock -> True, or False when it is not ours (any more) or the fence stayed busy. Fenced: a holder
    superseded after its read can no longer overwrite the newer generation."""
    try:
        with _fence(path):
            cur, _problem = _read(path)
            if cur and same_process(cur["identity"], identity):
                cur["heartbeat"] = _now()
                _replace(path, cur)
                return True
            return False
    except FenceBusy:
        return False


_ANY_LOCK = object()


def release(path, seat, identity, force=None, spare_owner=False, owner_heartbeat=None, expect=_ANY_LOCK):
    """spare_owner: a forced release still refuses a held OWNER lock (owner_held); owner_heartbeat: the heartbeat of the
    lock of his a caller's verdict measured - any other OWNER lock was not cleared. Both are judged INSIDE the fence, on
    the lock about to be removed (a check on an earlier unfenced read could delete a newer OWNER hold)."""
    cur, problem = _read(path)
    if cur is None and not problem:
        return {"ok": True, "why": "already free"}      # nothing to fence (and no fence to make if the dir is gone)
    try:
        with _fence(path):
            res = _release(path, seat, identity, force, spare_owner, owner_heartbeat, expect)
    except FenceBusy as e:
        return {"ok": False, "why": "driver lock contended: %s" % e}
    if res.get("ok") and cur is not None and cur.get("seat") == "OWNER":
        res["guard"] = _owner_released(path)
    return res


def _owner_acquired(path):
    """His OWNER hold on a game is taken: pause every live launch guard for that game (walk.md: a held game has no
    background launch guard). Best effort and never raises: an acquire never fails on the guard. -> the line to show,
    or None when the lock is no game's."""
    try:
        import game_lock
        g = game_lock.game_of_lock(path)
        if g is None:
            return None
        utils = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")
        if utils not in sys.path:
            sys.path.insert(0, utils)
        import launch_behind
        return launch_behind.pause(g)["line"]
    except Exception as e:      # noqa: BLE001
        return "guard: COULD NOT PAUSE (%s: %s)" % (type(e).__name__, e)


def _silence(path):
    """A seat takes a game whose last walk did not end with its silence (a holder that was killed): its sound goes off
    (launch_behind.silence_unheld; a game that is still held for him keeps it). Never raises: a claim never fails on the sound.
    -> the line to show, or None."""
    try:
        import game_lock
        g = game_lock.game_of_lock(path)
        if g is None:
            return None
        utils = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")
        if utils not in sys.path:
            sys.path.insert(0, utils)
        import launch_behind
        return launch_behind.silence_unheld(g)
    except Exception as e:      # noqa: BLE001
        return "sound: COULD NOT SILENCE (%s: %s)" % (type(e).__name__, e)


def _owner_released(path):
    """His OWNER hold on a game is released: the launch guard, which went OFF for his walk, comes back for that game
    (launch_behind.resume; it checks the game is free by game_lock.query). Best effort and never raises: a release never
    fails on the guard. -> the line to show, or None when the lock is no game's."""
    try:
        import game_lock
        g = game_lock.game_of_lock(path)
        if g is None:
            return None
        utils = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")
        if utils not in sys.path:
            sys.path.insert(0, utils)
        import launch_behind
        return launch_behind.resume(g)["line"]
    except Exception as e:      # noqa: BLE001
        return "guard: COULD NOT RESUME (%s: %s)" % (type(e).__name__, e)


def _release(path, seat, identity, force, spare_owner=False, owner_heartbeat=None, expect=_ANY_LOCK):
    cur, problem = _read(path)
    if cur is None and not problem:
        return {"ok": True, "why": "already free"}
    if expect is not _ANY_LOCK and cur != expect:     # None describes an unreadable lock, never a live holder
        return {"ok": False, "why": "driver lock changed under the release (now %s generation %s): nothing released"
                % ((cur or {}).get("seat"), (cur or {}).get("generation"))}
    if cur is not None and cur.get("seat") == "OWNER" and seat != "OWNER" \
            and not same_process(cur["identity"], identity):
        if spare_owner and owner_held(cur):
            return {"ok": False, "holder": cur, "why": "the OWNER holds this lock; --force does not cut it (45 min "
                    "after his last interaction, or he releases it)"}
        if owner_heartbeat and cur.get("heartbeat") != owner_heartbeat:
            return {"ok": False, "holder": cur, "why": "the OWNER's lock moved after his hold was measured (%s, "
                    "measured %s): measure again" % (cur.get("heartbeat"), owner_heartbeat)}
    if problem and not force:
        return {"ok": False, "why": "driver lock is %s; release it with --force after looking" % problem}
    if cur is not None and not same_process(cur["identity"], identity) and not force:
        return {"ok": False, "why": "driver lock is held by %s (%s), not this process; only the holder releases "
                "it (or force, which is recorded)" % (cur.get("seat"), _who(cur["identity"]))}
    # remove only the lock that was judged: rename it aside, compare, put back anything else (a writer outside the
    # fence - an older clone - may have replaced it since the read)
    aside = "%s.release.%d" % (path, os.getpid())
    try:
        os.rename(path, aside)
    except FileNotFoundError:
        return {"ok": True, "why": "already free"}
    took, _p = _read(aside)
    if took != cur:
        restored = False
        try:
            if took is not None:
                _create(path, took)
                restored = True
        except (FileExistsError, OSError, TypeError):
            pass
        if restored:                                  # else the aside is the only copy left: keep it as the record
            try:
                os.remove(aside)
            except OSError:
                pass
        return {"ok": False, "why": "driver lock changed under the release (now %s generation %s): nothing released%s"
                % ((took or {}).get("seat"), (took or {}).get("generation"),
                   "" if restored else "; it could not be put back and is kept at %s" % aside)}
    try:
        os.remove(aside)
    except OSError:
        pass
    _history(path, "release", cur, held_s=_held_s(cur), asked_min=asked_min(cur), forced=force or None)
    return {"ok": True, "why": "released" + (" (forced: %s)" % force if force else "")}


# --- the time that a hold asked for (design/specs/2026-12-23-hold-past-its-time/boundary.md) -------------------------
_ASK = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|minutes?|mins?)\b", re.I)


def asked_min(cur):
    """-> the minutes that lock `cur`'s holder asked for: stated later (more_time), else the last time in the words of its
    claim ("about 50 min", "2 h", "1 h 30 min"), else None: it named no time."""
    if isinstance((cur or {}).get("asked_min"), (int, float)):
        return cur["asked_min"]
    words = ((cur or {}).get("purpose") or "").split(" [with the owner:")[0]    # the user's own words name no hold's time
    got = list(_ASK.finditer(words))
    if not got:
        return None

    def minutes(m):
        return float(m.group(1)) * (60 if m.group(2)[0] in "hH" else 1)
    n = minutes(got[-1])
    if len(got) > 1 and got[-1].group(2)[0] in "mM" and got[-2].group(2)[0] in "hH" and \
            words[got[-2].end():got[-1].start()].strip(" ,") in ("", "and"):
        n += minutes(got[-2])
    return round(n)


def over_min(cur):
    """-> the whole minutes that hold `cur` is past the time it asked for (negative: what is left), or None: no time
    named, or no start that can be read."""
    ask, held = asked_min(cur), _held_s(cur)
    return None if ask is None or held is None else int(held / 60.0 - ask)


def time_text(cur):
    """-> "35 min over the 50 min it asked for", "15 min left of the 50 min it asked for", or "no time named"."""
    ask, over = asked_min(cur), over_min(cur)
    if ask is None:
        return "no time named"
    if over is None:
        return "asked for %d min; COULD NOT LOOK at its start" % ask
    return "%d min %s the %d min it asked for" % (abs(over), "over" if over > 0 else "left of", ask)


def more_time(path, identity, minutes, why):
    """The holder `identity` states a new time: `minutes` from now -> the minutes asked for in all, or None when the lock is
    not its (any more) or the fence stayed busy. The words go on the lock; the release row has the last number."""
    try:
        with _fence(path):
            cur, _problem = _read(path)
            held = _held_s(cur)
            if not cur or held is None or not same_process(cur["identity"], identity):
                return None
            cur["asked_min"] = int(held / 60.0 + minutes)
            cur["more_time_why"] = why
            _replace(path, cur)
            return cur["asked_min"]
    except FenceBusy:
        return None


def _held_s(cur):
    """-> seconds since cur's `acquired`, or None when it cannot be read."""
    try:
        return int(time.time() - calendar.timegm(time.strptime(str((cur or {}).get("acquired")), "%Y-%m-%dT%H:%M:%SZ")))
    except (TypeError, ValueError):
        return None


def status(path):
    cur, problem = _read(path)
    if problem:
        return {"state": problem}
    if cur is None:
        return {"state": "FREE", "generation": _last_gen(path)}
    alive, how = _alive(cur)
    return {"state": "HELD" if alive else "STALE", "seat": cur.get("seat"), "purpose": cur.get("purpose"),
            "identity": cur.get("identity"), "generation": cur.get("generation"), "heartbeat": cur.get("heartbeat"),
            "acquired": cur.get("acquired"), "how": how}


if __name__ == "__main__":
    p = lock_path()
    print(json.dumps({"path": p, "me": my_identity(), "status": status(p) if p else None}, indent=1))
    sys.exit(0)
