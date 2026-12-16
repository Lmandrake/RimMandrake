#!/usr/bin/env python3
"""owner_door.py: the owner's message door. No model stands in front of it.

Item RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT; page
design/specs/2026-12-03-owner-message-door/boundary.md; checks selftest_owner_door.py.
WHY. The owner had urgent words for the Conductor while its window was in a long turn at 483k tokens, and the window
closed in the middle of his questions (2026-12-03). Typing into a busy, bloated window is slow; this door is not.

    ./door "<his words>"                         one line in the inbox (the same as `owner_door.py say`)
    owner_door.py say "<words>" [--who OWNER] [--via MESSENGER] [--no-ledger]    words, or `-` for stdin
    owner_door.py unread                         print the unread lines word for word; marks nothing
    owner_door.py ack --ids <id,id> --by <run> [--log]   mark lines read (a Conductor run printed them); --log
                                                 writes each line into the Conductor log, word for word
    owner_door.py ledger                         write each OWNER line not yet on the ledger (`--owner-said`), once

The inbox is `<doorbell.state_dir()>/owner_door/` (or RM_OWNER_DOOR_DIR): inbox.jsonl, one line per message, and
marks.jsonl (shown / read / ledger / ledger_fail). Both are append-only. The readers: the Conductor window's Stop hook
(run_end_wake.py) shows each unread line at the turn's end and marks it read at that session's next Stop;
`seat_restart.py wake` prints them first; the Conductor role's headless run carries them and acks them with --log.
A line is read only after a Conductor turn printed it, so a restart loses none. Exit 0 done, 1 failed, 2 bad call.
"""
import argparse
import fcntl
import json
import os
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import time_budget  # noqa: E402

CLI = os.path.join(HERE, "cli.py")
# The item whose ledger carries his door words as --owner-said notes. Env override for a test ledger only.
LEDGER_ITEM = os.environ.get("RM_OWNER_DOOR_ITEM") or "RIMMANDRAKE_BUILD_OWNER_MESSAGE_DOOR_CONDUCTOR_BUSY_OR_OVER_CONTEXT"
LEDGER_SEAT = "BENCH"
LEDGERED_EVS = ("ledger",)
# budget: danger=a hung `date` holds the owner's command; `date` returns in milliseconds; past it the time is Python's
DATE_S = 10
# budget: class=rimflow
LEDGER_S = time_budget.RIMFLOW_S
TZ = "America/Los_Angeles"


class Unreadable(OSError):
    """The door folder or a file in it could not be read; the cause is in the text."""


class TestDoor(Unreadable):
    """A test process reached for his real inbox. A reader treats it as no door (the test did not ask for one)."""


def door_dir():
    """The folder of the door: RM_OWNER_DOOR_DIR, else <dispatcher state>/owner_door. Read at each call."""
    p = os.environ.get("RM_OWNER_DOOR_DIR")
    if p:
        return p
    import doorbell
    return os.path.join(doorbell.state_dir(), "owner_door")


def _live_dir():
    import doorbell
    return os.path.join(doorbell.DEFAULT_STATE, "owner_door")


def _real_ledger_dir():
    return os.path.realpath(os.path.join(REPO, "infrastructure", "state", "ledger"))


def _ledger_is_real():
    """True when RIMFLOW_LEDGER is unset or resolves into this checkout's real ledger."""
    led = (os.environ.get("RIMFLOW_LEDGER") or "").strip()
    if not led:
        return True
    real = _real_ledger_dir()
    resolved = os.path.realpath(led)
    return resolved == real or resolved.startswith(real + os.sep)


def _guard_ledger():
    """A test process never writes the real ledger (test_process.py): point RIMFLOW_LEDGER at a temp file."""
    try:
        from test_process import under_test
    except ImportError:
        return
    if under_test() and _ledger_is_real():
        raise TestDoor("a test process may not write the real ledger (%s): point RIMFLOW_LEDGER at a temp file"
                       % (os.environ.get("RIMFLOW_LEDGER") or _real_ledger_dir()))


def _guard(d):
    """A test process never reads or writes his real inbox (test_process.py, the one definition of a test)."""
    try:
        from test_process import under_test
    except ImportError:          # no rule to read: not a test by that rule
        return
    if under_test() and os.path.realpath(d) == os.path.realpath(_live_dir()):
        raise TestDoor("a test process may not touch the real owner door (%s): point RM_DISPATCHER_STATE or "
                         "RM_OWNER_DOOR_DIR at a temp folder" % d)


def _paths(root=None):
    d = root or door_dir()
    _guard(d)
    return d, os.path.join(d, "inbox.jsonl"), os.path.join(d, "marks.jsonl")


@contextmanager
def _locked(d, name="lock", block=True):
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name), "a") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | (0 if block else fcntl.LOCK_NB))
        except BlockingIOError:
            yield False
            return
        yield True


def _append(path, objs):
    with open(path, "a", encoding="utf-8") as f:
        for o in objs:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def _read_jsonl(path):
    """-> (rows, torn). A missing file is no rows (looked); a folder or file that cannot be read raises Unreadable."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
    except FileNotFoundError:
        if os.path.exists(os.path.dirname(path)) and not os.path.isdir(os.path.dirname(path)):
            raise Unreadable("the door folder is not a folder: %s" % os.path.dirname(path))
        return [], 0
    except OSError as e:
        raise Unreadable("%s: %s" % (path, e))
    rows, torn = [], 0
    for ln in text.split("\n"):        # LF only: str.splitlines also splits at U+2028 inside his words
        if not ln.strip():
            continue
        try:
            o = json.loads(ln)
        except ValueError:
            torn += 1
            continue
        if isinstance(o, dict):
            rows.append(o)
        else:
            torn += 1
    return rows, torn


def now_text(date=None):
    """-> the Pacific time from `date`, or Python's with a note when `date` failed."""
    run = date or subprocess.run
    try:
        r = run(["date", "+%Y-%m-%d %H:%M:%S %Z"], capture_output=True, text=True, timeout=DATE_S,
                env=dict(os.environ, TZ=TZ))
        out = (r.stdout or "").strip()
        if r.returncode == 0 and out:
            return out
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        from zoneinfo import ZoneInfo
        import datetime
        return datetime.datetime.now(ZoneInfo(TZ)).strftime("%Y-%m-%d %H:%M:%S %Z") + " (date failed: Python's clock)"
    except Exception:  # noqa: BLE001 - the line is never lost to its time
        return "%s UTC (date failed: Python's clock)" % time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())


def say(words, who="OWNER", via=None, root=None, date=None, clock=time.time, spawn=True):
    """Append one line: the time from `date`, who wrote it, and the words byte for byte. -> the line.
    spawn: start the ledger pass in its own process for an OWNER line (the command returns before it)."""
    if not isinstance(words, str) or not words.strip():
        raise ValueError("the words are empty")
    who = (who or "OWNER").strip().upper()
    d, inbox, _ = _paths(root)
    rec = {"id": time.strftime("%Y%m%d-%H%M%S", time.gmtime(clock())) + "-" + uuid.uuid4().hex[:6],
           "at": now_text(date), "t": clock(), "who": who, "words": words,
           **({"via": via} if via else {})}
    with _locked(d):
        _append(inbox, [rec])
    if spawn and who == "OWNER":
        spawn_ledger(root)
    return rec


def lines(root=None):
    """-> (every line, oldest first; the count of torn lines)."""
    _, inbox, _ = _paths(root)
    rows, torn = _read_jsonl(inbox)
    return [r for r in rows if r.get("id") and isinstance(r.get("words"), str)], torn


def marks(root=None):
    _, _, mp = _paths(root)
    return _read_jsonl(mp)[0]


def _folded(root=None):
    """-> (lines, torn, read ids, {id: set of `to` it was shown to}, ledgered ids)."""
    rows, torn = lines(root)
    read, shown, ledgered = set(), {}, set()
    for m in marks(root):
        ev, i = m.get("ev"), m.get("id")
        if ev == "read":
            read.add(i)
        elif ev == "shown":
            shown.setdefault(i, set()).add(m.get("to"))
        elif ev in LEDGERED_EVS:
            ledgered.add(i)
    return rows, torn, read, shown, ledgered


def unread(root=None):
    rows, _, read, _, _ = _folded(root)
    return [r for r in rows if r["id"] not in read]


def unread_with_torn(root=None):
    rows, torn, read, _, _ = _folded(root)
    return [r for r in rows if r["id"] not in read], torn


def pending_for(to, root=None):
    """-> the unread lines not yet shown to `to` (read only; marks nothing)."""
    rows, _, read, shown, _ = _folded(root)
    return [r for r in rows if r["id"] not in read and to not in shown.get(r["id"], ())]


def take_for(to, root=None, clock=time.time):
    """Under the lock: -> the unread lines not yet shown to `to`, marked shown to it. Never marks a line read."""
    d, _, mp = _paths(root)
    with _locked(d):
        got = pending_for(to, root)
        if got:
            _append(mp, [dict(ev="shown", id=r["id"], to=to, t=clock()) for r in got])
    return got


def show_all(to, root=None, clock=time.time):
    """Under the lock: -> (every unread line, torn), each marked shown to `to` (the wake prints them all)."""
    d, _, mp = _paths(root)
    with _locked(d):
        got, torn = unread_with_torn(root)
        if got:
            _append(mp, [dict(ev="shown", id=r["id"], to=to, t=clock()) for r in got])
    return got, torn


def ack_shown(to, root=None, clock=time.time):
    """The session `to` ended a turn: mark read each unread line that was shown to it. -> the ids marked."""
    d, _, mp = _paths(root)
    with _locked(d):
        ms = marks(root)            # the marks alone answer it: one read, the inbox not at all (each Stop runs this)
        ids = sorted({m.get("id") for m in ms if m.get("ev") == "shown" and m.get("to") == to}
                     - {m.get("id") for m in ms if m.get("ev") == "read"})
        if ids:
            _append(mp, [dict(ev="read", id=i, by=to, t=clock()) for i in ids])
    return ids


def ack(ids, by, root=None, log=False, clock=time.time):
    """A Conductor run printed these lines: mark each unread one read; with log, write it into the Conductor log
    first, word for word. -> the lines marked."""
    d, _, mp = _paths(root)
    with _locked(d):
        rows, _, read, _, _ = _folded(root)
        got = [r for r in rows if r["id"] in set(ids) and r["id"] not in read]
        if log and got:
            import detached_helper as DH
            for r in got:
                DH.conductor_line(render_one(r), clock(), head="OWNER DOOR (printed by %s)" % by)
        if got:
            _append(mp, [dict(ev="read", id=r["id"], by=by, t=clock()) for r in got])
    return got


def render_one(r):
    via = (" via %s" % r["via"]) if r.get("via") else ""
    return "--- %s, %s%s (line %s):\n%s" % (r.get("at"), r.get("who"), via, r["id"], r["words"])


def render(recs, torn=0, head=None):
    """-> the text a reader prints: each line's words byte for byte, oldest first. Nothing is cut."""
    out = [head or ("== HIS WORDS THROUGH THE DOOR (owner_door.py): %d unread line(s), word for word, oldest first. "
                    "They come before anything else: answer him or act on them first." % len(recs))]
    out += [render_one(r) for r in recs]
    if torn:
        out.append("(%d line(s) of the inbox did not parse: %s)" % (torn, os.path.join(door_dir(), "inbox.jsonl")))
    return "\n".join(out)


def ledger_owed(root=None):
    rows, _, _, _, ledgered = _folded(root)
    return [r for r in rows if r.get("who") == "OWNER" and r["id"] not in ledgered]


def is_live(root=None):
    """True when the door folder is his real one (doorbell.DEFAULT_STATE/owner_door)."""
    return os.path.realpath(root or door_dir()) == os.path.realpath(_live_dir())


def ledger_pass(root=None, run=None, clock=time.time):
    """Write each OWNER line not yet on the ledger as --owner-said, once. Another pass holding the lock -> [].
    Only the live door writes the real ledger: a door on another folder (a test, a try from a shell) writes nothing,
    unless the caller brings its own `run` (a test's fake ledger command)."""
    if run is None and not is_live(root):
        return []
    if run is None:
        _guard_ledger()
    run = run or subprocess.run
    d, _, mp = _paths(root)
    done = []
    with _locked(d, "ledger.lock", block=False) as mine:
        if not mine:
            return done
        for r in ledger_owed(root):
            via = (" via %s" % r["via"]) if r.get("via") else ""
            argv = [sys.executable, CLI, "note", LEDGER_ITEM, "--owner-said", r["words"],
                    "--text", "owner door line %s, written %s%s" % (r["id"], r.get("at"), via),
                    "--seat", LEDGER_SEAT, "--why", "owner_door.py: his words through the door, recorded once",
                    "--publish"]
            try:
                p = run(argv, cwd=REPO, capture_output=True, text=True, timeout=LEDGER_S)
                rc, out = p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()
            except (OSError, subprocess.SubprocessError) as e:
                rc, out = None, "%s: %s" % (type(e).__name__, e)
            if rc in (0, 4):        # 4: written on the ledger, its landing failed (rimflow names the cause)
                sha = next((w.split()[1] for w in out.splitlines() if w.startswith("PUBLISHED ")), None)
                m = dict(ev="ledger", id=r["id"], t=clock(), rc=rc, sha=sha, out=out)
            else:
                m = dict(ev="ledger_fail", id=r["id"], t=clock(), rc=rc, out=out)
            with _locked(d):
                _append(mp, [m])
            done.append(m)
    return done


def spawn_ledger(root=None):
    """Start `owner_door.py ledger` in its own session; the caller does not wait. -> True when it started. Only for
    the live door (ledger_pass)."""
    if not is_live(root):
        return False
    _guard_ledger()
    try:
        env = dict(os.environ, **({"RM_OWNER_DOOR_DIR": root} if root else {}))
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "ledger"], cwd=REPO, env=env,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        return True
    except OSError:
        return False


def spawn_ledger_if_owed(root=None):
    try:
        return bool(ledger_owed(root)) and spawn_ledger(root)
    except OSError:
        return False


def refuse_as_owner(who, via, live, terminal):
    """-> None, or why this call may not write a line as OWNER.
    Danger guarded: a run's words reach the Conductor and the ledger as the owner's words. Evidence: line
    20261213-135703-53f641, a fresh reader in a scratch clone ran `./door <six file paths>` to land its files, and
    the Conductor window was woken with the paths as his words. The owner types in a terminal; the messenger window
    passes --via. A test door (not his real folder) takes any caller."""
    if (who or "OWNER").strip().upper() != "OWNER" or via or not live or terminal:
        return None
    return ("./door is the owner's own message door to the Conductor: this call has no terminal and names no "
            "relaying window (--via), so it is a run's call and nothing was written. To land files use ./publish; "
            "to tell the Conductor something, put it in your result or run `rimflow note <ID> --text ...`.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("say", help="write one line: his words, whole")
    s.add_argument("words", nargs="+", help="the words (several arguments are joined by one space), or - for stdin")
    s.add_argument("--who", default="OWNER")
    s.add_argument("--via", default=None, help="the window that relayed his words, e.g. MESSENGER")
    s.add_argument("--no-ledger", action="store_true", help="do not start the ledger pass now")
    sub.add_parser("unread", help="print the unread lines; marks nothing")
    a = sub.add_parser("ack", help="mark lines read: a Conductor run printed them")
    a.add_argument("--ids", required=True)
    a.add_argument("--by", required=True)
    a.add_argument("--log", action="store_true", help="write each line into the Conductor log first")
    sub.add_parser("ledger", help="write the OWNER lines not yet on the ledger")
    args = p.parse_args(argv)
    try:
        if args.cmd == "say":
            # stdin byte for byte: no newline translation, no trim
            words = sys.stdin.buffer.read().decode("utf-8", "replace") if args.words == ["-"] else " ".join(args.words)
            no = refuse_as_owner(args.who, args.via, is_live(),
                                 any(f.isatty() for f in (sys.stdin, sys.stdout, sys.stderr)))
            if no:
                print("refused: %s" % no, file=sys.stderr)
                return 2
            try:
                rec = say(words, who=args.who, via=args.via, spawn=not args.no_ledger)
            except ValueError as e:
                print("refused: %s" % e, file=sys.stderr)
                return 2
            print("WRITTEN %s at %s (%s): the Conductor sees it at its next ended turn or wake" % (
                rec["id"], rec["at"], rec["who"]))
            return 0
        if args.cmd == "unread":
            got, torn = unread_with_torn()
            print(render(got, torn) if got else "owner door: none unread (looked)%s" % (
                " (%d torn line(s))" % torn if torn else ""))
            return 0
        if args.cmd == "ack":
            got = ack([i for i in args.ids.split(",") if i.strip()], args.by, log=args.log)
            print("READ %d line(s)%s: %s" % (len(got), " (written into the Conductor log)" if args.log else "",
                                            ", ".join(r["id"] for r in got) or "none (each was read already)"))
            return 0
        if args.cmd == "ledger":
            done = ledger_pass()
            for m in done:
                print("%s %s rc=%s %s" % (m["ev"], m["id"], m.get("rc"), m.get("sha") or m.get("out") or ""))
            return 1 if any(m["ev"] == "ledger_fail" for m in done) else 0
    except Unreadable as e:
        print("COULD NOT LOOK: %s" % e, file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
