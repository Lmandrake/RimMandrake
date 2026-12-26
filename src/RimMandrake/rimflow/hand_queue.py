#!/usr/bin/env python3
"""hand_queue.py -- a hand launch refused for machine load or full slots waits in a queue; the dispatcher starts it.

Page: design/specs/2026-12-15-hand-launch-queue/boundary.md. Line RIMMANDRAKE_ROUTER_DISPATCHER_FORM_ERROR_A_HAND_LAUNCH.
On 2026-12-15 `detached_helper.py launch` refused four of the Conductor's hand launches with "wait for a Claude host
with room: ... no free Claude slots; ... at or over the machine's line" and kept nothing, so the Conductor retried by
hand. Now such a launch (a hand launch: no --by-program) is kept here with its brief and its flags, and exits
QUEUED_RC. The list-dispatch tick (`list_dispatch.py tick --apply`, rm-list-dispatch.timer) drains the queue before its
own lane work: it runs each kept launch again, oldest first, and stops at the first one that still waits for room (one
that --host pins to a machine holds only the later ones pinned to that machine). A start writes one line in the
Conductor log; a refusal of another kind (an account line, a pause, a closed item) drops the entry with one NEEDS
CONDUCTOR line, which wakes the Conductor window, because a wait for room is all this queue holds. The launch reads the
faults that its caller can repair before it is queued (detached_helper.caller_faults), and a queued launch starts with
its brief as written.

    python3 src/RimMandrake/rimflow/hand_queue.py show
    python3 src/RimMandrake/rimflow/hand_queue.py drain           what the drain would try (changes nothing)
    python3 src/RimMandrake/rimflow/hand_queue.py drain --apply   the tick's drain
    python3 src/RimMandrake/rimflow/hand_queue.py drop <ID> --why "<why>"
"""
import argparse
import fcntl
import json
import os
import re
import shlex
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DH_PATH = os.path.join(HERE, "detached_helper.py")
QUEUED_RC = 3           # the launch is queued (or, run from the queue, still waits for room); 0 started, 2 refused
ENTRY_ENV = "RM_HAND_QUEUE_ENTRY"       # set on a launch the drain runs: it never queues itself again
# the environment the principal and the run record read from the launcher's own process (principal.who,
# detached_helper.parent_of, RM_PICKED_ACCOUNT): the drain replays them, so a queued launch starts as the one who gave it
REPLAY_KEYS = ("RM_ROLE_UNIT", "RIMFLOW_SEAT", "AGENT_SEAT", "RM_PICKED_ACCOUNT")
DRAINER_TIMER = "rm-list-dispatch.timer"
# Hang guard for one replayed launch: the list tick's own guard for the same command (list_dispatch.LAUNCH_TIMEOUT_S).
LAUNCH_TIMEOUT_S = 10800  # budget: class=launch
SYSTEMCTL_TIMEOUT_S = 60  # budget: danger=a hung systemctl holds a refused hand launch; longest=0.01s (three runs on Archmagi, 2026-12-15)
# a machine's clause of the router's wait (work_router._claude_wait_reason) that room ends: a full slot count or a
# load line; and this machine's own hand load hold (machine_line.hand_hold)
CAPACITY = re.compile(r"no free Claude slots|is at or over the machine's line|machine over its load line|"
                      r"^(?:REFUSED: )?HELD: the load on ")

# the head that wakes the Conductor window: its Stop hook waits on the Conductor log (run_end_wake.CONDUCTOR_LOG_TAGS)
DROP_HEAD = "NEEDS CONDUCTOR (hand_queue)"

DRAINER_CHECK = None    # a test's stand-in for drainer_running (-> (bool, why))


def qdir(create=True):
    d = os.environ.get("RM_HAND_QUEUE_DIR")
    if not d:
        import doorbell
        d = os.path.join(doorbell.state_dir(), "hand_queue")
    if create:
        os.makedirs(d, exist_ok=True)
    return d


def capacity_wait(text):
    """True when a launch's refusal text is a wait that room ends: some machine's clause is a full slot count or a load
    line, or this machine's own load hold. An account line, a pause, a hold or any other refusal is not. Pure."""
    t = str(text or "").strip()
    return bool(t) and any(CAPACITY.search(c.strip()) for c in re.split(r";\s*|\n", t))


def drainer_running(runner=subprocess.run):
    """-> (True, why) when this machine's list-dispatch timer is active (it drains the queue), else (False, why)."""
    if DRAINER_CHECK is not None:
        return DRAINER_CHECK()
    try:
        r = runner(["systemctl", "--user", "is-active", DRAINER_TIMER], capture_output=True, text=True,
                   timeout=SYSTEMCTL_TIMEOUT_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "could not read %s (%s: %s)" % (DRAINER_TIMER, type(e).__name__, e)
    state = (r.stdout or "").strip() or "unknown"
    return state == "active", "%s is %s" % (DRAINER_TIMER, state)


def _path(eid):
    return os.path.join(qdir(), eid + ".json")


def entries():
    """-> the queued launches, oldest first (queued_at, then id). A file that cannot be read is skipped, never lost:
    it stays on disk and `show` names it."""
    out = []
    d = qdir(create=False)
    if not os.path.isdir(d):
        return out
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            try:
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    e = json.load(fh)
            except (OSError, ValueError):
                continue
            if isinstance(e, dict) and e.get("id"):
                out.append(e)
    return sorted(out, key=lambda e: (e.get("queued_at") or 0, e["id"]))


def unreadable():
    d = qdir(create=False)
    if not os.path.isdir(d):
        return []
    good = {e["id"] + ".json" for e in entries()}
    return [f for f in sorted(os.listdir(d)) if f.endswith(".json") and f not in good]


def _write(e):
    p = _path(e["id"])
    tmp = "%s.tmp.%d" % (p, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(e, fh, indent=1)
    os.replace(tmp, p)


def _remove(e):
    for p in (_path(e["id"]), e.get("brief_file")):
        if p and os.path.exists(p):
            os.remove(p)


def key_of(item, direct):
    return item or ("direct: " + (direct or "").strip())


def _without_brief(argv):
    """-> argv less its --brief / --brief-file and their values (both spellings: `--brief X`, `--brief=X`)."""
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
            continue
        if a in ("--brief", "--brief-file"):
            skip = True
            continue
        if a.startswith("--brief=") or a.startswith("--brief-file="):
            continue
        out.append(a)
    return out


def pinned(argv):
    """-> the key of the machine that a launch's --host pins it to (the last --host, as argparse reads it), or None."""
    import game_names
    host = ""
    for i, a in enumerate(argv):
        if a == "--host" and i + 1 < len(argv):
            host = argv[i + 1]
        elif a.startswith("--host="):
            host = a.partition("=")[2]
    return game_names.machine_key(host) or host.strip().lower() or None


class _Lock:
    """The queue's lock: held only while files are read and written, never while a launch runs."""
    def __init__(self, name=".lock", wait=True):
        self.name, self.wait, self.got = name, wait, False

    def __enter__(self):
        self.f = open(os.path.join(qdir(), self.name), "w")
        try:
            fcntl.flock(self.f, fcntl.LOCK_EX | (0 if self.wait else fcntl.LOCK_NB))
            self.got = True
        except BlockingIOError:
            self.got = False
        return self

    def __exit__(self, *a):
        self.f.close()


def _update(eid, **fields):
    """Write `fields` on entry `eid` as it stands now (a hand launch may have replaced its argv meanwhile); a gone entry
    stays gone. -> the entry, or None."""
    with _Lock():
        e = next((x for x in entries() if x["id"] == eid), None)
        if e is not None:
            e.update(fields)
            _write(e)
    return e


def _take(eid):
    with _Lock():
        e = next((x for x in entries() if x["id"] == eid), None)
        if e is not None:
            _remove(e)
    return e


def put(argv, brief, item, direct, why, now=None, environ=None, line=None):
    """Keep a refused hand launch. argv: the launch's own argv (from "launch" on); brief: its brief as given (before
    --said's block, which the replay adds again). One entry per item (or per direct line's text): a second launch of
    a queued item replaces the argv and brief and keeps the first one's place. line: the direct line that this launch
    opened before its machine had no room, or that an earlier try of it opened (line_of reads it). -> (entry, replaced, ahead)."""
    now = time.time() if now is None else now
    environ = os.environ if environ is None else environ
    key = key_of(item, direct)
    with _Lock():
        old = next((e for e in entries() if e.get("key") == key), None)
        if old:
            eid = old["id"]
        else:
            slug = re.sub(r"[^A-Za-z0-9]+", "-", key)[:60].strip("-").lower()
            base = "hq-%d-%s" % (int(now * 1000), slug)
            eid = base
            suffix = 2
            while os.path.exists(_path(eid)):
                eid = "%s-%d" % (base, suffix)
                suffix += 1
        brief_file = os.path.join(qdir(), eid + ".brief.md")
        with open(brief_file, "w", encoding="utf-8") as fh:
            fh.write(brief or "")
        e = {"id": eid, "key": key, "item": item, "direct": direct, "queued_at": old["queued_at"] if old else now,
             "argv": _without_brief(list(argv)) + ["--brief-file", brief_file], "brief_file": brief_file,
             "env": {k: environ[k] for k in REPLAY_KEYS if environ.get(k)}, "why": why, "cwd": os.getcwd(),
             "tries": (old or {}).get("tries", 0), "last_try": (old or {}).get("last_try"),
             "last_why": (old or {}).get("last_why"), "line": line}
        _write(e)
        ahead = sum(1 for x in entries() if (x["queued_at"], x["id"]) < (e["queued_at"], e["id"]))
    return e, bool(old), ahead


def keep_line(eid, line):
    """Keep on entry `eid` the direct line that its replay opened before its machine had no room."""
    return _update(eid, line=line)


def line_of(direct, item=None, eid=None):
    """-> the direct line that an earlier try of this queued launch opened, or None: the entry `eid` when the drain runs
    it, else the entry of the same one-line job (and the same --item, when one is given)."""
    want = (direct or "").strip()
    for e in entries():
        if e["id"] == eid if eid else ((e.get("direct") or "").strip() == want and item in (None, e.get("item"), e.get("line"))):
            return e.get("line")
    return None


def forget(item, direct=None):
    """A launch of `item` started some other way (a hand launch with --despite-load, say): its queued entry goes, or the
    drain would meet ONE LIVE RUN PER ITEM. -> the ids removed."""
    keys = {k for k in (item, key_of(None, direct) if direct else None) if k}
    gone = []
    if not keys or not os.path.isdir(qdir(create=False)):
        return gone
    with _Lock():
        for e in entries():
            if e.get("key") in keys or (item and item in (e.get("item"), e.get("line"))):
                _remove(e)
                gone.append(e["id"])
    return gone


def _say(head, text, now):
    import detached_helper as DH
    try:
        DH.conductor_line(text, now, head=head, owed=True)
    except Exception as e:  # noqa: BLE001 - the drain goes on; the line's loss is printed
        return "Conductor log line NOT WRITTEN (%s: %s): %s" % (type(e).__name__, e, text)
    return "%s: %s" % (head, text)


def _first_lines(out, n=3):
    lines = [ln.strip() for ln in (out or "").splitlines() if ln.strip()]
    return " | ".join(lines[:n]) or "no output"


REFUSAL_LINE = re.compile(r"(?i)^(refused|held|still waiting|launch_failed|could not look|guiding prose: returned)\b")


def _refusal_lines(out, n=3):
    """-> the lines that say why a launch did not start: from its first refusal line on, or its last lines when none is
    marked. The first lines of a direct launch only name the line it opened (2026-12-26T02:40:51Z: the drop line held no
    word of the refusal). Pure."""
    lines = [ln.strip() for ln in (out or "").splitlines() if ln.strip()]
    at = next((i for i, ln in enumerate(lines) if REFUSAL_LINE.match(ln)), None)
    return " | ".join(lines[-n:] if at is None else lines[at:at + n]) or "no output"


def drain(apply=True, runner=subprocess.run, now=None):
    """Run the queued launches again, oldest first. Started (exit 0): the entry goes and one Conductor log line says so.
    Still waiting for room (exit QUEUED_RC): it stays, and no later entry is tried (first come, first served), except
    that an entry pinned to one machine holds only the later entries pinned to that machine: on 2026-12-24 one launch
    pinned to a full Guardian held two launches that Archmagi could take. Any other refusal: the entry goes with one
    NEEDS CONDUCTOR log line naming the refusal. A replay that raises or hangs: the entry stays and the drain stops (a system
    failure, tried again next tick). -> the drain's report, one line per entry."""
    now = time.time() if now is None else now
    out = []
    if not os.path.isdir(qdir(create=False)) or not entries():
        return "hand queue: empty"
    with _Lock(".drain.lock", wait=False) as dl:
        if not dl.got:
            return "hand queue: another drain is running; this one does nothing"
        full = set()        # the machines that an entry pinned to them waits for
        for e in entries():
            pin = pinned(e["argv"])
            if pin in full:
                out.append("%s waits behind an older launch pinned to the same machine (%s)" % (e["id"], pin))
                continue
            waited = "%d min" % max(0, round((now - e["queued_at"]) / 60))
            cmd = [sys.executable, DH_PATH] + e["argv"]
            if not apply:
                out.append("would try %s (%s, queued %s ago): %s" % (e["id"], e["key"], waited, shlex.join(cmd[1:])))
                continue
            env = {k: v for k, v in os.environ.items() if k not in REPLAY_KEYS}
            env.update(e.get("env") or {})
            env[ENTRY_ENV] = e["id"]
            tries = e.get("tries", 0) + 1
            try:
                r = runner(cmd, cwd=REPO, env=env, capture_output=True, text=True, timeout=LAUNCH_TIMEOUT_S,
                           stdin=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError) as x:
                _update(e["id"], tries=tries, last_try=now, last_why="replay failed: %s: %s" % (type(x).__name__, x))
                out.append("%s: replay failed (%s: %s); kept, the drain stops" % (e["id"], type(x).__name__, x))
                break
            text = (r.stdout or "") + (r.stderr or "")
            if r.returncode == 0:
                _take(e["id"])
                out.append(_say("QUEUED LAUNCH STARTED", "%s (queued %s ago, %d tries): %s" % (
                    e["key"], waited, tries, _first_lines(text)), now))
                continue
            if r.returncode == QUEUED_RC:
                why = _refusal_lines(text, 1)
                _update(e["id"], tries=tries, last_try=now, last_why=why)
                out.append("%s still waits for room (queued %s ago): %s; %s wait behind it" % (
                    e["id"], waited, why[:300],     # cut-ok: the tick's printed line; the entry keeps it whole
                    "later entries pinned to %s" % pin if pin else "later entries"))
                if not pin:
                    break
                full.add(pin)
                continue
            _take(e["id"])
            out.append(_say(DROP_HEAD, "QUEUED LAUNCH DROPPED: %s (queued %s ago) was refused for a reason that room does not end "
                            "(exit %d), so it left the queue; launch it again when that reason is gone: %s" % (
                                e["key"], waited, r.returncode, _refusal_lines(text)), now))
    return "\n".join(out) or "hand queue: empty"


def show():
    q = entries()
    lines = ["hand queue: %d queued launch(es), oldest first (%s)" % (len(q), qdir(create=False))]
    for e in q:
        lines.append("  %s  %s  queued %s; tries %d; last: %s" % (
            e["id"], e["key"], time.strftime("%Y-%m-%d %H:%M", time.localtime(e["queued_at"])), e.get("tries", 0),
            (e.get("last_why") or e.get("why") or "")[:200]))    # cut-ok: show's line; the entry keeps it whole
    for f in unreadable():
        lines.append("  UNREADABLE %s (kept on disk; never drained)" % f)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    d = sub.add_parser("drain")
    d.add_argument("--apply", action="store_true")
    x = sub.add_parser("drop")
    x.add_argument("id")
    x.add_argument("--why", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "show":
        print(show())
        return 0
    if a.cmd == "drain":
        print(drain(apply=a.apply))
        return 0
    e = next((e for e in entries() if e["id"] == a.id), None)
    if not e:
        print("drop: no queued launch %s\n%s" % (a.id, show()))
        return 2
    _take(e["id"])
    print(_say("QUEUED LAUNCH DROPPED", "%s by hand: %s" % (e["key"], a.why), time.time()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
