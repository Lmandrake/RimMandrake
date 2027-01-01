#!/usr/bin/env python3
"""home_path: ssh between Archmagi's Linux and Guardian's Linux takes the home network, and Tailscale's relay when that is silent.

Page: design/specs/2026-12-31-home-path/boundary.md. Each Linux sits behind its Windows, so Tailscale joins the two
Linux sides only through its relay. Each Windows reaches the other machine's Linux directly on the home network, so the home
way is this machine's own Windows `tailscale.exe nc`. It opens no port and uses no new key: Tailscale SSH at the far end
admits the Windows side by its Tailscale identity, as it admits the Linux side.

`install` puts a copy of this file at ~/.local/bin/rm-home-path and one marked block in ~/.ssh/config, so every user of the
name `stevedesktop-wsl` (on Guardian: `archmagi-wsl`) has the new way with no change. Stdlib only: the copy stands alone.

    home_path.py install [--apply]     this machine; tries the new way in a second connection before it replaces the config
    home_path.py remove                this machine: take the block out (ssh then goes by Tailscale only)
    home_path.py check                 both directions and Guardian's held login files now; exit 1 relay or fault, 3 not read
    rm-home-path connect HOST PORT     the ProxyCommand (ssh calls it; ProxyUseFdpass)

    RM_HOME_PATH=off ssh ...           this one connection goes by Tailscale only
    RM_HOME_PATH_SAY=1 ssh ...         prints the way that this connection took; =path also reads whether Windows is direct
"""
import hashlib
import json
import os
import queue
import re
import select
import signal
import socket
import subprocess
import sys
import threading
import time
import warnings

TAILSCALE_EXE = "/mnt/c/Program Files/Tailscale/tailscale.exe"
PEERS = {"archmagi": "stevedesktop-wsl", "stevedesktop": "archmagi-wsl"}     # this machine -> the far Linux's ssh name
# The home way is tried, tried again after AGAIN_S, and has HEAD_START_S in all before the relay starts beside it. The first to
# greet wins, so nothing is refused. The second try: under load WSL now and then loses the start of a Windows program for 10 s
# ("UtilAcceptVsock accept4 failed 110": 21 of 46 starts in one minute on Guardian, 2026-12-31, and none of 480 two minutes later).
# budget: danger=a silent home way holds back each connection; longest=0.95 s to the greeting of the last of 30 at once
# budget: (2026-12-31); ends no work: the relay starts beside it
AGAIN_S, HEAD_START_S = 0.7, 1.5
# The caller's -o ConnectTimeout is used when it gave one: ssh does not apply it to a ProxyUseFdpass helper.
# budget: danger=neither way answers and the ssh hangs for ever; evidence=ssh's own TCP connect gives up after about 130 s;
# budget: longest=13.3s (the slowest greeting seen, by the home way, 2026-12-31)
LIMIT_S = 180
READY_UNIT = "rm-ssh-ready.service"     # infrastructure/stevedesktop/ssh_ready/
# budget: danger=each ssh is slow and nobody is told; evidence=the order on the item: red after more than an hour;
# budget: ends no work: one ticket is filed and ssh goes on
RELAY_MAX_S = 3600
BEGIN = "# BEGIN rm-home-path (RimMandrake src/RimMandrake/Utils/home_path.py install; remove: home_path.py remove)"
END = "# END rm-home-path"
SAID = re.compile(r"^rm-home-path: \S+ by (home direct|home relayed|home unread|home|relay) copy=(\w+)", re.M)
# budget: danger=a hung check holds the whole deadman pass; evidence=two connections, one inside the other, of LIMIT_S each;
# budget: longest=22s (the install's trial on a cold way, 2026-12-31)
CHECK_S = 400


# ------------------------------------------------------------------------------------------------ the ProxyCommand
def ssh_limit(ppid=None):
    """The caller's ConnectTimeout, read from the command line of the ssh that started this helper; LIMIT_S without one."""
    try:
        with open("/proc/%d/cmdline" % (ppid or os.getppid()), "rb") as f:
            line = f.read().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        return LIMIT_S
    m = re.search(r"ConnectTimeout[= ]\s*(\d+)", line, re.I)
    return int(m.group(1)) if m and int(m.group(1)) else LIMIT_S


def _greeted(s, limit):
    """S, once the far ssh server's greeting stands in it (peeked, so ssh still reads it). Raises OSError."""
    s.settimeout(limit)
    got = s.recv(4, socket.MSG_PEEK)
    if not got or not b"SSH-".startswith(got):
        raise OSError("closed before the far ssh server greeted" if not got else "not an ssh server")
    s.setblocking(True)
    return s


class Spawned:
    """The Windows process of one try, and a second handle on its end of the socket."""
    lock, over = threading.Lock(), False      # over: the race is decided, so a late try starts nothing

    def __init__(self, host, port, theirs):
        self.end = theirs
        self.pid = subprocess.Popen([TAILSCALE_EXE, "nc", host, str(port)], stdin=theirs, stdout=theirs,
                                    stderr=subprocess.DEVNULL, cwd="/", start_new_session=True).pid
        self.fd = os.pidfd_open(self.pid)

    def kill(self):
        try:
            signal.pidfd_send_signal(self.fd, signal.SIGKILL)
        except ProcessLookupError:
            pass


def by_home(host, port, limit, started):
    ours, theirs = socket.socketpair()
    with Spawned.lock:
        if Spawned.over:
            raise OSError("the race is over")
        proc = Spawned(host, port, theirs)
        started.append(proc)
    poll = select.poll()
    poll.register(ours, select.POLLIN)
    poll.register(proc.fd, select.POLLIN)
    if ours.fileno() not in dict(poll.poll(limit * 1000)):       # the second handle hides the end of a process that quits
        raise OSError("tailscale.exe ended" if poll.poll(0) else "no answer in %d s" % limit)
    return _greeted(ours, limit)


def end_with_ssh(proc):
    """A forked watcher ends the Windows process when ssh is gone, and itself when that process ends. Without it, WSL keeps the
    process of an ssh that was killed with unread data (measured 2026-12-31: a killed bulk pull left it running)."""
    with warnings.catch_warnings():
        # Python warns of a fork beside a live thread (a losing way's), on the caller's stderr; this child takes no lock
        warnings.simplefilter("ignore", DeprecationWarning)
        if os.fork():
            return
    os.setsid()
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)        # a caller that reads ssh's stderr to its end must not wait for the watcher
    keep = {0, 1, 2, proc.fd, proc.end.fileno()}
    for fd in map(int, os.listdir("/proc/self/fd")):
        if fd not in keep:
            try:
                os.close(fd)
            except OSError:
                pass             # the handle of the listing itself
    poll = select.poll()
    poll.register(proc.fd, select.POLLIN)
    poll.register(proc.end, 0)   # only the hang-up: ssh closed its end
    if proc.fd not in dict(poll.poll()):
        poll.unregister(proc.end)
        # budget: danger=the last bytes of ssh, still on their way, are cut off; evidence=a live process ends within 0.1 s of them
        poll.poll(2000)
        proc.kill()
    os._exit(0)


def by_relay(host, port, limit, started):
    s = socket.create_connection((host, port), timeout=limit)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    return _greeted(s, limit)


def end_losers(started, winner):
    with Spawned.lock:
        Spawned.over = True
        for name, procs in started.items():
            for p in procs:
                if name != winner:
                    p.kill()


def race(host, port, limit, ways):
    """-> (way, socket, its Windows process | None) of the first way that greets: WAYS is [(name, connect, head start of the ways after it)].
    Raises OSError naming each way's failure when none greets inside LIMIT."""
    answers, started, why = queue.Queue(), {}, {}
    Spawned.over = False
    end, waiting, left = time.monotonic() + limit, 0, list(ways)
    next_at = time.monotonic()

    def run(name, connect):
        try:
            answers.put((name, connect(host, port, max(0.1, end - time.monotonic()), started[name]), None))
        except Exception as e:  # noqa: BLE001 - one way's failure, of any kind, must leave the other way running
            answers.put((name, None, "%s: %s" % (type(e).__name__, e)))
    while True:
        now = time.monotonic()
        if left and (now >= next_at or not waiting):
            name, connect, head = left.pop(0)
            started[name] = []
            threading.Thread(target=run, args=(name, connect), daemon=True).start()
            waiting, next_at = waiting + 1, now + head
        if not waiting and not left:
            break
        try:
            name, s, err = answers.get(timeout=max(0.0, min(end, next_at if left else end) - time.monotonic()))
        except queue.Empty:
            if time.monotonic() >= end:
                break
            continue
        waiting -= 1
        if s is not None:
            end_losers(started, name)
            return name, s, (started[name] or [None])[0]
        why[name] = err
    end_losers(started, None)
    raise OSError("; ".join("%s: %s" % (n, why.get(n, "no answer in %d s" % limit)) for n in started))


def windows_relays(host):
    """True when this machine's Windows itself reaches HOST by the relay; False when directly. Raises on no reading."""
    for _ in range(3):       # WSL can lose the start of a Windows program (AGAIN_S)
        # budget: danger=a hung Windows process holds the check; longest=0.2 s (2026-12-31; a lost start ends itself in 10 s)
        r = subprocess.run([TAILSCALE_EXE, "status", "--json"], capture_output=True, text=True, cwd="/", timeout=30)
        if r.stdout.strip():
            break
    for p in (json.loads(r.stdout).get("Peer") or {}).values():
        if host in (p.get("TailscaleIPs") or []) or str(p.get("DNSName", "")).split(".")[0].lower() == host.lower():
            return not p.get("CurAddr")
    raise ValueError("Windows' Tailscale does not know %s" % host)


def copy_mark(path=None):
    with open(path or os.path.abspath(__file__), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


def connect(host, port):
    ways = [("relay", by_relay, 0.0)]
    if os.environ.get("RM_HOME_PATH", "").lower() != "off":
        ways[:0] = [("home", by_home, AGAIN_S), ("home again", by_home, HEAD_START_S - AGAIN_S)]
    try:
        way, s, proc = race(host, port, ssh_limit(), ways)
    except OSError as e:
        # the words of ssh's own failure, which callers look for (machine_route.check_route)
        print("rm-home-path: connect to host %s port %d: Connection timed out or refused (%s)" % (host, port, e), file=sys.stderr)
        return 1
    say = os.environ.get("RM_HOME_PATH_SAY")
    if say:
        way = way.split()[0]
        if way != "relay" and say == "path":
            try:
                way = "home relayed" if windows_relays(host) else "home direct"
            except Exception as e:  # noqa: BLE001 - the connection stands; only this line lacks the second reading
                way = "home unread"
                print("rm-home-path: Windows' own path was not read: %s: %s" % (type(e).__name__, e), file=sys.stderr)
        print("rm-home-path: %s by %s copy=%s" % (host, way, copy_mark()), file=sys.stderr, flush=True)
    try:
        with socket.socket(fileno=os.dup(1)) as to_ssh:
            socket.send_fds(to_ssh, [b"\0"], [s.fileno()])
    except OSError:          # ssh was killed while the ways raced: nobody is there to take the connection
        if proc:
            proc.kill()
        return 1
    s.close()
    if proc:
        end_with_ssh(proc)
    return 0


# ------------------------------------------------------------------------------------------------ install
def this_machine():
    return socket.gethostname().split(".")[0].lower()


def copy_path():
    return os.path.expanduser("~/.local/bin/rm-home-path")


def config_path():
    return os.path.expanduser("~/.ssh/config")


def without_block(text):
    return re.sub(r"\n*%s\n.*?%s\n?" % (re.escape(BEGIN), re.escape(END)), "\n", text, flags=re.S)


def with_block(text, names, copy):
    """TEXT with the one block, last. The block holds only while the copy is there: with no copy, ssh goes as before."""
    return "%s\n\n%s\n" % (without_block(text).rstrip("\n"), "\n".join([
        BEGIN,
        'Match originalhost %s exec "test -x %s"' % (",".join(names), copy),
        "    ProxyCommand %s connect %%h %%p" % copy,
        "    ProxyUseFdpass yes",
        END]))


def _replace(path, data, mode):
    tmp = "%s.rm-home-path.%d" % (path, os.getpid())
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def _names(peer):
    """The peer's ssh name and its Tailscale address (read now, never kept in the repo), so `ssh <address>` takes the way too."""
    # budget: danger=a hung tailscaled holds the install; longest=0.1 s (one run, 2026-12-31)
    r = subprocess.run(["tailscale", "ip", "-4", peer], capture_output=True, text=True, timeout=30)
    return [peer] + r.stdout.split()


def install(apply, peer=None, runner=subprocess.run):
    peer = peer or PEERS[this_machine()]
    conf, copy = config_path(), copy_path()
    with open(conf, encoding="utf-8") as f:
        old = f.read()
    names = _names(peer)
    new = with_block(old, names, copy)
    if not apply:
        print("plan: copy this file to %s; %s the block in %s (add --apply)" % (copy, "keep" if new == old else "write", conf))
        return 0
    with open(os.path.abspath(__file__), "rb") as f:
        code = f.read()
    trial, trial_copy = conf + ".rm-home-path-trial", copy + "-trial"      # every live ssh runs the old copy until the trial holds
    _replace(trial_copy, code, 0o755)
    _replace(trial, with_block(old, names, trial_copy).encode(), 0o600)
    try:
        r = runner(["ssh", "-F", trial, "-o", "BatchMode=yes", peer, "true"], capture_output=True, text=True,
                   env=dict(os.environ, RM_HOME_PATH_SAY="path", RM_HOME_PATH=""), timeout=CHECK_S, stdin=subprocess.DEVNULL)
        m = SAID.search(r.stderr or "")
        if r.returncode or not m:
            print("NOT INSTALLED: a second connection with the new config failed (exit %s): %s" % (r.returncode, (r.stderr or "").strip()))
            return 1
        _replace(copy, code, 0o755)
        if new != old:
            _replace(conf + ".before-rm-home-path", old.encode(), 0o600)
            _replace(conf, new.encode(), 0o600)
    finally:
        os.unlink(trial)
        os.unlink(trial_copy)
    print("installed: %s goes by %s" % (peer, m.group(1)))
    return 0


def remove():
    with open(config_path(), encoding="utf-8") as f:
        old = f.read()
    _replace(config_path(), without_block(old).encode(), 0o600)
    print("removed: ssh to the far Linux goes by Tailscale only")
    return 0


# ------------------------------------------------------------------------------------------------ the standing check
def read_ways(runner=subprocess.run, here=None):
    """-> {subject: "good" | "fault: why" | "relay: why" | "UNREAD: why"}. Each direction is a subject: one real ssh to the far
    machine and, inside it, one back, each through that machine's own ssh config. Guardian's held login files are the third."""
    here = here or this_machine()
    far = next(m for m in PEERS if m != here)
    there, back = "%s to %s" % (here, far), "%s to %s" % (far, here)
    inner = "RM_HOME_PATH_SAY=path ssh -o BatchMode=yes %s echo BACK-OK" % PEERS[far]
    try:
        r = runner(["ssh", "-o", "BatchMode=yes", PEERS[here],
                    "echo THERE-OK; echo THERE-OK >&2; echo READY=$(systemctl is-active %s); %s" % (READY_UNIT, inner)], capture_output=True, text=True, stdin=subprocess.DEVNULL,
                   env=dict(os.environ, RM_HOME_PATH_SAY="path"), timeout=CHECK_S)
    except (OSError, subprocess.SubprocessError) as e:
        return dict.fromkeys((there, back), "UNREAD: %s" % type(e).__name__)
    first, _, second = (r.stderr or "").partition("THERE-OK")
    ours = copy_mark()

    def way(ok, text):
        if not ok:
            return "UNREAD: no connection: %s" % " ".join(text.split())[-200:]     # cut-ok: a one-line reason
        m = SAID.search(text)
        if not m:
            return "relay: the ssh config does not use rm-home-path"
        if m.group(1) == "home unread":
            return "UNREAD: Windows' own path was not read"
        if m.group(1) != "home direct":
            return "relay: %s" % ("the home way did not answer first" if m.group(1) == "relay" else
                                  "the Windows side itself goes by the relay")
        return "good" if m.group(2) == ours else "fault: the installed copy differs from the repo's"
    out = r.stdout or ""
    got = {there: way("THERE-OK" in out, first),
           back: way("BACK-OK" in out, second) if "THERE-OK" in out else "UNREAD: %s was not reached" % far}
    if far == "stevedesktop":
        m = re.search(r"^READY=(\S+)", out, re.M)
        got["login files of stevedesktop"] = ("UNREAD: no answer" if not m else "good" if m.group(1) == "active" else
                                              "fault: %s is %s" % (READY_UNIT, m.group(1)))
    return got


def judge(ways, before, now):
    """-> (state, faults). STATE is {subject: {"way", "relay_since"}}: the start of the relay's span is kept over an unread
    pass, and only a reading of the home way ends it."""
    state, faults = {}, []
    for d, w in ways.items():
        since = ((before or {}).get(d) or {}).get("relay_since")
        if w.startswith("relay"):
            since = since or now
        elif not w.startswith("UNREAD"):
            since = None
        state[d] = {"way": w, "relay_since": since}
        if w.startswith("relay") and now - since > RELAY_MAX_S:
            faults.append("%s by the slow relay for %d min (%s)" % (d, (now - since) // 60, w))
        elif w.startswith("fault"):
            faults.append("%s: %s" % (d, w[7:]))
    return state, faults


def reading_path():
    import deadman_check as DM
    return DM.ops_dir() / "home_path.json"


def arm(runner=subprocess.run, here=None, now=None):
    """The deadman arm: {"home_path": reason | None}; {} when a subject was not read and no other is at fault, so no open
    ticket is closed on it. A reading of `relay` inside the hour is no fault yet; while one stands, an open ticket stays too."""
    now, here = now or time.time(), here or this_machine()
    if here not in PEERS:
        return {}
    path = reading_path()
    try:
        before = json.loads(path.read_text(encoding="utf-8")).get("subjects")
    except (OSError, ValueError, AttributeError):
        before = None
    state, faults = judge(read_ways(runner, here), before, now)
    path.parent.mkdir(parents=True, exist_ok=True)
    _replace(str(path), json.dumps({"t": now, "status": "alarm" if faults else "ok" if all(
        s["way"] == "good" for s in state.values()) else "watching", "subjects": state}, indent=1).encode(), 0o644)
    if faults:
        return {"home_path": "ssh between the two Linux sides: %s. Read RUNBOOK.md, 'The ssh between the two Linux sides'" % "; ".join(faults)}
    return {} if any(s["way"] != "good" for s in state.values()) else {"home_path": None}


def main(argv):
    if argv[:1] == ["connect"] and len(argv) == 3:       # each ssh comes here: no argparse, which costs its import
        return connect(argv[1], int(argv[2]))
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("install", help="this machine; a plan unless --apply").add_argument("--apply", action="store_true")
    sub.add_parser("remove", help="take the block out of ~/.ssh/config")
    sub.add_parser("check", help="read both directions now")
    a = ap.parse_args(argv)
    if a.cmd == "install":
        return install(a.apply)
    if a.cmd == "remove":
        return remove()
    ways = read_ways()
    for d, w in ways.items():
        print("%s: %s" % (d, w))
    return 1 if any(w.startswith(("relay", "fault")) for w in ways.values()) else 3 if any(
        w.startswith("UNREAD") for w in ways.values()) else 0


if __name__ == "__main__":
    rc = main(sys.argv[1:])
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(rc)     # a losing way's thread may still wait on its socket; it must not hold ssh
