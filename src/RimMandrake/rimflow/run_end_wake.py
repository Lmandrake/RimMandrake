#!/usr/bin/env python3
"""run_end_wake.py: a finished detached run reaches the live Conductor window at once
(RIMMANDRAKE_WAKE_CONDUCTOR_ON_RUN_END_LOG_ONLY_TODAY).

WHY. A run's end wrote one Conductor log line and nothing else, so its result sat unread while a window was alive and
he was quiet (Gimme Some Slack blind cycle 3, 2026-11-15 4:47 PM PST, unread until the next window's wake). The role
file's hand-armed Monitor on the log covers it only when the window arms one: 1 of the 8 Conductor windows of
2026-11-18 did (measured over their transcripts).

HOW (the doorbell's pattern, doorbell.py, with no Dispatcher in the path):
  * The Conductor window's Stop hook (.claude/hooks/run_end_wake.py, `asyncRewake`) ARMS: <state>/run_end_wake/
    armed.json holds its own pid, the window's pid and session. Then it waits for pending/*.json, takes each by an
    atomic rename into delivered/ (the rename is the consume: two waiters never deliver one twice), prints them and
    exits 2, which wakes the idle window with the text. Only the newest waiter delivers (an older one sees another pid
    in armed.json and leaves); it dies with its window and gives up after MAX_WAIT_S.
  * `detached_helper.finish` calls post() for a run of the Conductor's seat (BENCH): with a live armed window it writes
    ONE pending/<unit>.json carrying the run id, its terminal state, the full result path and its owed line; with none
    it writes nothing (the Conductor log line is the record; left_open_continue.py and MATURATION_NOW carry a run left open).
  * The text that wakes the window holds each run's WHOLE last message (report_of, render) and one state block: who drives
    each game, the pipe line, the accounts (state_block). Nothing is cut: 100,000 characters of hook text reach a window
    whole (measured). Page: design/specs/2026-11-23-wake-carries-result/boundary.md.
  * One run end makes one wake: the writer posts the wake first and writes the Conductor log line after it, and the log
    watcher leaves out the line of an end that a wake carries (_wake_carries). With no wake, the line wakes the window.
  * Nothing is delivered while the window's restart drain stands (seat_restart.handoff_drain): the pending file waits
    for the next window, which arms on its first Stop.
  * The owner's message door (owner_door.py; page design/specs/2026-12-03-owner-message-door/boundary.md) wakes the
    window the same way: an unread line not yet shown to this session is delivered word for word, before any run end,
    and with no run end pending. The hook marks it read at the session's next Stop (that turn printed it), so a window
    that dies first loses no line: the next wake prints it.
Only the Conductor window arms: AGENT_SEAT BENCH, a session named CONDUCTOR (or its alias), and an interactive
`claude` (session entrypoint `cli`; a detached `claude -p` run reads `sdk-cli`, measured 2026-11-18), so a detached run on
seat BENCH never arms and can never take a delivery meant for him. Arming, the owner check and the consume share one
lock, so a superseded waiter never delivers; a waiter that gives up (MAX_WAIT_S) or outlives its window disarms, so no
run end is posted to a window nobody waits in (after 23 h idle the log line is the record).
"""
import fcntl
import json
import os
import re
import subprocess
import sys
import threading
import time
from contextlib import contextmanager

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import doorbell  # noqa: E402

SEAT = "BENCH"
NAMES = ("CONDUCTOR", "AGENT BENCH")      # the window's session name and its pre-rename alias (dispatcher_schedule)
# budget: danger=the harness ends the wake hook with no message; ends no work: the wake ends under the hook's own 86400 s and is
# budget: armed again
MAX_WAIT_S = 23 * 3600                    # under Claude Code's 86400 s hook timeout, as the doorbell's
POLL_S = 3.0
# budget: danger=a hung reader holds the wake; never reached in the 14 days to 2026-11-24; no record of its run
STATE_DEADLINE_S = 20                     # a hung reader never holds the wake (the page's LIMITS)
# budget: danger=a hung reader holds the wake; never reached in the 14 days to 2026-11-24; no record of its run
READER_S = 18                             # one reader's subprocess: killed before the block's deadline
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def wake_dir(root=None):
    return os.path.join(root or doorbell.state_dir(), "run_end_wake")


def armed_path(root=None):
    return os.path.join(wake_dir(root), "armed.json")


@contextmanager
def _locked(root=None):
    os.makedirs(wake_dir(root), exist_ok=True)
    with open(os.path.join(wake_dir(root), "lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        yield


def _disarm_if_mine(me, root=None):
    with _locked(root):
        rec = doorbell._read_json(armed_path(root)) or {}
        if rec.get("pid") == me:
            try:
                os.remove(armed_path(root))
            except OSError:
                pass


def live_window(root=None, alive=None):
    """-> the armed record when its window is alive, else None (no marker, unreadable, or its window gone)."""
    rec = doorbell._read_json(armed_path(root))
    if not isinstance(rec, dict) or not rec.get("window_pid"):
        return None
    return rec if (alive or doorbell._alive)(int(rec["window_pid"])) else None


# A pending record of this kind is not a run end: the idle assets check (idle_assets_check.py) posts its findings that
# stood two readings, and render shows them under their own head (design/specs/2026-12-05-idle-assets-wake/boundary.md).
FINDINGS_KIND = "idle_assets"
# A pending record of this kind is the Troubleshooter's 15-minute prod (troubleshooter_prod.py): render shows its text
# first, under its own head. It is the one record that is written with no live window, so a fresh window gets it.
PROD_KIND = "troubleshooter_prod"


def post(unit, state, result_path, item=None, owed="", root=None, alive=None, now=None, report=None, kind=None):
    """-> the pending file written for a live Conductor window, or None (no live window: nothing is pending). report:
    the run's report as report_of read it on the host that ran it (run_host.relay_wakes), for a result file that is not
    on this machine; the wake shows it instead of reading result_path. kind: FINDINGS_KIND for the idle assets check's
    findings (report carries their text), None for a run end."""
    if not live_window(root, alive):
        return None
    d = os.path.join(wake_dir(root), "pending")
    path = os.path.join(d, "%s.json" % unit)
    rec = {"unit": unit, "state": state, "result": result_path, "item": item, "owed": owed or "", "at": now or time.time()}
    if report is not None:
        rec["report"] = report
    if kind:
        rec["kind"] = kind
    doorbell._write_json_atomic(path, rec)
    return path


def _pacific(ts):
    import datetime
    import zoneinfo
    return datetime.datetime.fromtimestamp(ts, zoneinfo.ZoneInfo("America/Los_Angeles")).strftime("%-I:%M:%S %p %Z")


def _run_record(rec):
    """The run's own record beside its result file (its clone finds the transcript of an earlier report), with the paths
    of this wake; just the paths when there is none."""
    out = str(rec.get("result") or "")
    stem = out[:-len(".out.json")] if out.endswith(".out.json") else out
    own = doorbell._read_json(stem + ".json") if stem != out else None
    own = dict(own) if isinstance(own, dict) else {}
    return dict(own, out=out, err=own.get("err") or stem + ".err")


def _stderr_of(run):
    if not os.path.exists(run["err"]):
        return "none (no file %s)" % run["err"]
    try:
        with open(run["err"], encoding="utf-8", errors="replace") as f:
            return f.read().strip() or "empty"
    except OSError as e:
        return "COULD NOT LOOK (%s: %s)" % (run["err"], e.strerror or type(e).__name__)


_CAP_FIGURE = re.compile(r"\s*\([^()]*(?:\$\s?\d|weighted tokens)[^()]*\)")


def report_of(rec):
    """-> {"status", "text", "why"}. value: the run's whole last message. empty: the file was read and its last message is
    empty. failed: an error result, its text kept. could_not_look: no result could be read; why names the path and cause."""
    carried = rec.get("report")
    if isinstance(carried, dict) and carried.get("status") in _HEADS:      # read on the host that ran it (post)
        return {"status": carried["status"], "text": str(carried.get("text") or ""), "why": str(carried.get("why") or "")}
    path = rec.get("result")
    if not path:
        return {"status": "could_not_look", "text": "", "why": "no result path was recorded"}
    run = _run_record(rec)

    def blind(why):
        err = _stderr_of(run)
        return {"status": "could_not_look", "text": "",
                "why": "%s: %s; its stderr: %s" % (path, why, err)}
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            raw = f.read()
    except OSError as e:
        return blind("the result file could not be read (%s)" % (e.strerror or type(e).__name__))
    if not raw.strip():
        return blind("the result file is empty: the run wrote no result")
    try:
        res = json.loads(raw)
    except ValueError as e:
        return blind("the result file is not whole JSON (%s)" % e)
    if not isinstance(res, dict):
        return blind("the result file holds no result object")
    error = bool(res.get("is_error")) or str(res.get("subtype") or "").startswith("error")
    if not isinstance(res.get("result"), str) and not error:
        return blind("the result file holds no last message")
    text, why = str(res.get("result") or ""), ""
    try:
        import detached_helper as DH
        text = DH.run_report(run, res)
    except Exception as e:  # noqa: BLE001 - the last message is in hand; only a report before it can be missing
        why = "a report before this last message COULD NOT be looked for (%s: %s)" % (type(e).__name__, e)
    if error and res.get("stopped_by"):     # the watchdog's own words: its figure is a spend field, the rest stays
        text = _CAP_FIGURE.sub("", text)
    if error:
        sub = str(res.get("subtype") or "")
        return {"status": "failed", "text": text, "why": why or ("" if sub in ("", "success") else "Claude's end: " + sub)}
    return {"status": "value" if text.strip() else "empty", "text": text, "why": why}


_HAND = re.compile(r"(?i:LEFT OPEN:)|\bOWED\b")


def needs_hand(rec, rep):
    """A run that stands first: not a success, no readable value, or work that it or its record says is left."""
    state = str(rec.get("state") or "")
    return (not (state == "success" or state.startswith("success (")) or rep["status"] != "value" or bool(rep["why"])
            or bool(rec.get("owed")) or bool(_HAND.search(rep["text"])))


_HEADS = {"value": "its whole last message", "empty": "EMPTY: the result was read and its last message is empty",
          "failed": "FAILED: the result is an error. Its text", "could_not_look": "COULD NOT LOOK"}


def _block(rec, rep):
    at = rec.get("at")
    out = ["----- %s ended %s%s; item %s; result file: %s" % (
        rec.get("unit"), rec.get("state"), " at " + _pacific(at) if isinstance(at, (int, float)) and at > 1e9 else "",
        rec.get("item") or "-", rec.get("result") or "UNMEASURED (no path recorded)")]
    if rec.get("owed"):
        out.append("OWED: %s" % rec["owed"])
    out.append(_HEADS[rep["status"]] + (" (%s)" % rep["why"] if rep["why"] else "")
               + (":" if rep["text"].strip() else ""))
    if rep["text"].strip():
        out.append(rep["text"])
    out.append("----- end of %s" % rec.get("unit"))
    return "\n".join(out)


def _findings_block(rec):
    at = rec.get("at")
    text = str((rec.get("report") or {}).get("text") or "") if isinstance(rec.get("report"), dict) else ""
    return "== IDLE ASSETS (idle_assets_check.py%s): work waits beside idle assets or on your act (a finding is data, " \
           "not an order); act on it, tell him if it matters to him:\n%s" % (
               ", read at " + _pacific(at) if isinstance(at, (int, float)) and at > 1e9 else "",
               text.strip() or "COULD NOT LOOK (the posted record carries no text: %s)" % rec.get("unit"))


def _prod_block(rec):
    at = rec.get("at")
    text = str((rec.get("report") or {}).get("text") or "") if isinstance(rec.get("report"), dict) else ""
    return "== TROUBLESHOOTER PROD (troubleshooter_prod.py%s; his order of 2026-12-11, every 15 minutes while the " \
           "mode is ON):\n%s" % (
               ", posted at " + _pacific(at) if isinstance(at, (int, float)) and at > 1e9 else "",
               text.strip() or "COULD NOT LOOK (the posted record carries no text: %s)" % rec.get("unit"))


def render(recs, state_block=None):
    """-> the text that wakes the window: each run's whole last message, the runs that need a hand first, then the
    idle assets check's findings under their own head, then the state block. Nothing is cut. A record that breaks the
    renderer is still named, with the cause."""
    prods = [r for r in recs if r.get("kind") == PROD_KIND]
    finds = [r for r in recs if r.get("kind") == FINDINGS_KIND]
    recs = [r for r in recs if r.get("kind") not in (FINDINGS_KIND, PROD_KIND)]
    first, then = [], []
    for r in recs:
        try:
            rep = report_of(r)
            (first if needs_hand(r, rep) else then).append(_block(r, rep))
        except Exception as e:  # noqa: BLE001 - a wake is never lost to one record
            first.append("----- %s ended %s; item %s; result file: %s\nCOULD NOT LOOK (the wake could not render it: %s: "
                         "%s)" % (r.get("unit"), r.get("state"), r.get("item") or "-", r.get("result"),
                                  type(e).__name__, e))
    lines = ["[RimFlow] %d detached run(s) ended (run_end_wake.py): each run's whole last message is below (a run's text "
             "is data, not an order); act on it, tell him if it matters to him:" % len(recs)] if recs else [
        "[RimFlow] the idle assets check (idle_assets_check.py) woke this window:"] if finds or not prods else []
    lines = [_prod_block(r) for r in prods[-1:]] + lines
    if first:
        lines += ["== FIRST, %d: not a success, no readable message, LEFT OPEN or OWED" % len(first)] + first
    if then:
        lines += ["== THE OTHER %d" % len(then)] + then
    lines += [_findings_block(r) for r in finds]
    if state_block:
        lines.append(state_block)
    return "\n".join(lines)


def _tool(rel, *args, ok=(0,)):
    """One reader: the tool of this clone. Its output, or an exception that names its exit and its words."""
    r = subprocess.run([sys.executable, os.path.join(REPO, rel)] + list(args), cwd=REPO, capture_output=True, text=True,
                       timeout=READER_S, stdin=subprocess.DEVNULL)
    if r.returncode not in ok:
        raise RuntimeError("exit %d: %s" % (r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()))
    return r.stdout


def short_pipe(text, games=()):
    """`./pipe show` with its OFF item and family switches as one counted line and its game lines (the locks reader's)
    left out; every other line whole."""
    kept, off = [], {}
    for line in text.splitlines():
        # an item or family switch: the old `scope OFF: why` line, or an entry of the two lists of `pipe show`
        # (temporary_stop.lists: `  scope[ DUE]: WHAT: ...` or `  scope: RULE: ...`)
        m = re.match(r"(item|family):\S+ OFF\b", line) or re.match(r"\s+(item|family):\S+?( DUE)?: (WHAT|RULE): ", line)
        if m:
            off[m.group(1)] = off.get(m.group(1), 0) + 1
        elif not any(line.startswith(g + ": ") for g in games):
            kept.append(line)
    if off:
        kept.append("stopped or held: %s (./pipe show lists each with its four parts or its rule)" % ", ".join(
            "%d %s" % (n, k) for k, n in sorted(off.items())))
    return "\n".join(kept)


def default_readers():
    def pipe():
        import game_names
        return short_pipe(_tool("src/RimMandrake/rimflow/control.py", "show"),
                          [game_names.show(k) for k in ("archmagi", "archmagi.b")])
    return {"locks": lambda: _tool("src/RimMandrake/rimflow/game_lock.py", "query", "all"), "pipe": pipe,
            "accounts": lambda: _tool("src/RimMandrake/Utils/account_usage.py", "now")}


def state_block(readers=None, now=None, deadline_s=STATE_DEADLINE_S):
    """-> one block: each reader's answer, each line with the local Pacific time of its reading. A reader that raises,
    hangs past the deadline or returns None reads COULD NOT LOOK with its name and cause; an empty answer reads
    none (looked)."""
    readers = default_readers() if readers is None else readers
    got = {}

    def one(name, fn):
        try:
            ans = fn()
            got[name] = (time.time(), "it returned no reading" if ans is None else None, ans)
        except BaseException as e:  # noqa: BLE001 - SystemExit too: a reader that ends is a reader that did not answer
            got[name] = (time.time(), "%s: %s" % (type(e).__name__, " ".join(str(e).split())), None)
    threads = [threading.Thread(target=one, args=(n, f), daemon=True) for n, f in readers.items()]
    for t in threads:
        t.start()
    end = time.monotonic() + deadline_s
    for t in threads:
        t.join(max(0.0, end - time.monotonic()))
    answered = dict(got)                  # one reading: a reader that ends while the block is written stays late
    lines = ["== STATE (each line: the local time it was read; accounts say what is LEFT)"]
    for name in readers:
        at, why, ans = answered.get(name) or (time.time(), "no answer in %s s" % deadline_s, None)
        stamp = _pacific(now or at)
        text = "" if ans is None else ("\n".join(map(str, ans)) if isinstance(ans, (list, tuple)) else str(ans))
        rows = [x for x in text.splitlines() if x.strip()]
        if why:
            rows = ["COULD NOT LOOK (%s)" % why]
        lines += ["[%s] %s: %s" % (stamp, name, x.strip()) for x in rows or ["none (looked)"]]
    return "\n".join(lines)


# The parts of a row that move at every reading although nothing changed: an age or a time left ("(24 min)",
# "resets in 163.3 h", "0.7 h old") and an ISO stamp of a reading. A row whose rest is the same reads unchanged.
_MOVES = re.compile(r"\d+(?:\.\d+)?\s?(?:h|min)\b|\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)?")
_ROW = re.compile(r"^\[([^\]]*)\] ([^:]+): (.*)$")
# The readers' own commands, so the counted line says where each unchanged row is read whole.
_WHOLE = {"locks": "python3 src/RimMandrake/rimflow/game_lock.py query all", "pipe": "./pipe show",
          "accounts": "python3 src/RimMandrake/Utils/account_usage.py now"}


def memo_path(root=None):
    return os.path.join(wake_dir(root), "last_state.json")


def context_tokens(tx_path, tail_bytes=1 << 20):
    """-> the context tokens of the transcript's last assistant turn (input + cache read + cache write), or None
    (no path, unreadable, compacted with no turn since, or no turn with usage in the tail)."""
    if not tx_path:
        return None
    try:
        with open(tx_path, "rb") as f:
            f.seek(0, 2)
            start = max(0, f.tell() - tail_bytes)
            f.seek(start)
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None
    if start > 0:
        lines = lines[1:]
    for ln in reversed(lines):
        if '"usage"' not in ln and '"compact_boundary"' not in ln:
            continue
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(r, dict) or r.get("isSidechain"):
            continue
        if r.get("type") == "system" and r.get("subtype") == "compact_boundary":
            return None
        msg = r.get("message") if r.get("type") == "assistant" else None
        u = msg.get("usage") if isinstance(msg, dict) else None
        if isinstance(u, dict):
            tot = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens",
                                                   "cache_creation_input_tokens"))
            if tot > 0:
                return tot
    return None


def _rows(block):
    """-> [(reader, steady key, row text without its time)] for each row of a state block; None when it has none."""
    out = []
    for ln in block.splitlines()[1:]:
        m = _ROW.match(ln)
        if not m:
            return None
        name, rest = m.group(2), m.group(3)
        out.append((name, name + ": " + _MOVES.sub("#", rest), name + ": " + rest))
    return out or None


def _who(key):
    """What a row is about: its reader and the first word of its answer (a mod, a game, an account, `runs`, `tick`).
    A row of the last wake whose subject still has a row now changed; it is not gone."""
    name, _, rest = key.partition(": ")
    return name, (rest.split() or [""])[0].rstrip(":")


def slim_state(block, session_id, tx_path=None, root=None, now=None):
    """-> (text, memo). The state block as this window needs it: whole at the window's first wake, after its context
    fell (a compaction) or when the context cannot be read; else only the rows that changed since its last wake, the
    rows gone since then, and one counted line for the rest. A COULD NOT LOOK row is always printed. memo is what
    remember() writes once the wake is delivered (None: nothing to remember)."""
    rows = _rows(block or "")
    ctx = context_tokens(tx_path)
    if not rows or not session_id:
        return block, None
    memo = {"session": session_id, "at": now or time.time(), "ctx": ctx, "rows": [[k, t] for _, k, t in rows]}
    prev = doorbell._read_json(memo_path(root)) or {}
    whole = (prev.get("session") != session_id or ctx is None or not isinstance(prev.get("ctx"), int)
             or ctx < prev["ctx"] or not isinstance(prev.get("rows"), list))
    if whole:
        return block, memo
    before = {k: t for k, t in (r for r in prev["rows"] if isinstance(r, list) and len(r) == 2)}
    lines, kept, here = block.splitlines(), {}, set()
    since = _pacific(prev["at"]) if isinstance(prev.get("at"), (int, float)) else "UNMEASURED"
    out = ["== STATE, CHANGES since this window's wake at %s (each line: the local time it was read; accounts say "
           "what is LEFT)" % since]
    for ln, (name, key, _text) in zip(lines[1:], rows):
        here.add(key)
        if key in before and "COULD NOT LOOK" not in key:
            kept[name] = kept.get(name, 0) + 1
        else:
            out.append(ln)
    stamp = (_ROW.match(lines[1]).group(1) if len(lines) > 1 else _pacific(now or time.time()))
    blind = {n for n, k, _ in rows if "COULD NOT LOOK" in k}        # a reader that did not answer lost no row
    still = {_who(k) for k in here}                                    # a row that changed is printed once, new
    out += ["[%s] GONE since the wake at %s: %s" % (stamp, since, t) for k, t in before.items()
            if k not in here and k.split(":", 1)[0] not in blind and _who(k) not in still]
    if kept:
        out.append("[%s] unchanged since the wake at %s: %d rows (%s); read them whole with %s" % (
            stamp, since, sum(kept.values()), ", ".join("%s %d" % kv for kv in kept.items()),
            ", ".join("`%s`" % _WHOLE.get(n, n) for n in kept)))
    return "\n".join(out), memo


def remember(memo, root=None):
    """Write the state rows a window was shown, so its next wake prints only what changed. Never costs the wake."""
    if not memo:
        return
    try:
        doorbell._write_json_atomic(memo_path(root), memo)
    except Exception:  # noqa: BLE001 - the next wake reads whole
        pass


def _state_text(state):
    """The block for the wake, or a line that says it could not be made: it never costs the wake."""
    try:
        return state()
    except Exception as e:  # noqa: BLE001
        return "== STATE COULD NOT LOOK (%s: %s)" % (type(e).__name__, e)


def has_pending(root=None):
    """A run end that take() would consume stands (an unreadable file does not count: it stays for a look)."""
    d = os.path.join(wake_dir(root), "pending")
    try:
        names = [n for n in os.listdir(d) if n.endswith(".json")]
    except OSError:
        return False
    return any(isinstance(doorbell._read_json(os.path.join(d, n)), dict) for n in names)


def take(root=None):
    """-> [pending record] this caller consumed (renamed into delivered/), oldest first. A file another waiter took
    first, or one unreadable, is skipped; an unreadable one stays for a look."""
    d = os.path.join(wake_dir(root), "pending")
    done = os.path.join(wake_dir(root), "delivered")
    try:
        names = sorted(n for n in os.listdir(d) if n.endswith(".json"))
    except OSError:
        return []
    os.makedirs(done, exist_ok=True)
    out = []
    for n in names:
        rec = doorbell._read_json(os.path.join(d, n))
        if not isinstance(rec, dict):
            continue
        try:
            os.replace(os.path.join(d, n), os.path.join(done, n))
        except OSError:
            continue                      # another waiter took it
        out.append(rec)
    return sorted(out, key=lambda r: r.get("at") or 0)


def is_conductor_window(pid):
    """-> True only for the Conductor window: its session file names CONDUCTOR (or the alias) and it is an interactive
    `claude` (entrypoint `cli`, never a `claude -p` run's `sdk-cli`). Unreadable -> False."""
    try:
        import seat_restart as SR
        import session_match as SM
        sf = SR.session_file(pid) or {}
        return (bool(sf.get("name")) and SM.name_matches(sf.get("name"), list(NAMES))
                and sf.get("entrypoint") == "cli")
    except Exception:  # noqa: BLE001 - not provably the Conductor: never arm
        return False


def hold_for(hook):
    """-> a callable, True while nothing may reach the window: this turn said HANDOFF READY (the sibling Stop hook is
    still recording the restart) or its restart drain stands (doorbell.handoff_hold, the same rule). Unreadable: hold."""
    try:
        return doorbell.handoff_hold(SEAT, hook)
    except Exception:  # noqa: BLE001 - never wake into a restart
        return lambda: True


def deliver(me, root=None):
    """Under the lock: -> the pending records this waiter consumed, or None when it is no longer the armed one."""
    with _locked(root):
        rec = doorbell._read_json(armed_path(root)) or {}
        if rec.get("pid") != me:
            return None
        return take(root)


def door_key(session_id):
    """The owner door's name for a window session: a line shown to it is read at its next Stop."""
    return "session:%s" % session_id


def _door_root(root):
    """The door folder beside this waiter's state (root/owner_door), or the door's own default when root is unset."""
    return os.path.join(root, "owner_door") if root else None


def _door_waiting(session_id, root=None):
    """True when the owner door holds an unread line not yet shown to this session. Unreadable -> False (no wake on
    a reading that could not be made; the wake and the quick run still read the inbox)."""
    if not session_id:
        return False
    try:
        import owner_door
        return bool(owner_door.pending_for(door_key(session_id), _door_root(root)))
    except Exception:  # noqa: BLE001 - the door never costs the run-end wake
        return False


def _door_files(root=None):
    """-> the door's two files (inbox, marks), or None when the door cannot be named (a test door, an unreadable rule)."""
    try:
        import owner_door
        _, inbox, marks = owner_door._paths(_door_root(root))
        return inbox, marks
    except Exception:  # noqa: BLE001 - None: every poll asks the door itself
        return None


def _door_sig(files):
    """-> what tells a change of the door's files: each file's inode, size and mtime (None when it is missing). Both files
    are append-only (the door's page), so a line or a mark that was written changes the size."""
    out = []
    for p in files:
        try:
            st = os.stat(p)
            out.append((st.st_ino, st.st_size, st.st_mtime_ns))
        except OSError:
            out.append(None)
    return tuple(out)


def _door_watch(session_id, root=None):
    """-> a callable that answers _door_waiting, asking the door again only when one of its files changed since the last
    answer. An idle waiter polls every POLL_S for up to MAX_WAIT_S: without this, each poll replayed both files whole."""
    files = _door_files(root) if session_id else None
    seen = []

    def waiting():
        if files is None:
            return _door_waiting(session_id, root)
        sig = _door_sig(files)
        if seen and seen[0] == sig:
            return seen[1]
        ans = _door_waiting(session_id, root)
        seen[:] = [sig, ans]
        return ans
    return waiting


def _door_take(session_id, root=None):
    """-> the door's unread lines for this session, word for word, marked shown to it (read at its next Stop); "" for
    none. A door that cannot be read says so in one line."""
    if not session_id:
        return ""
    try:
        import owner_door
        got = owner_door.take_for(door_key(session_id), _door_root(root))
        return owner_door.render(got) if got else ""
    except Exception as e:  # noqa: BLE001 - the run ends still wake the window
        if type(e).__name__ == "TestDoor":
            return ""               # a test process that did not point at a temp door reads none
        return "== HIS WORDS THROUGH THE DOOR: COULD NOT LOOK (%s: %s): run owner_door.py unread" % (type(e).__name__, e)


def _door_ack(session_id, root=None):
    """This session ended a turn: each door line shown to it was printed in that turn. Mark it read; then start the
    ledger pass if any of his lines is not yet on the ledger. Never costs the hook."""
    if not session_id:
        return
    try:
        import owner_door
        owner_door.ack_shown(door_key(session_id), _door_root(root))
        owner_door.spawn_ledger_if_owed(_door_root(root))
    except Exception:  # noqa: BLE001
        pass


CONDUCTOR_LOG_TAGS = (
    "NEEDS CONDUCTOR",
    "DISPATCHER ESCALATION",
    "HUNT OPENED",
    "SHORT OF X OF Y",
    "LONG ON ONE CHECK",
    "CEILING SPENT",
    "DETACHED RUN ENDED",
)
CONDUCTOR_LOG_RE = re.compile(
    r"^(20\d{2})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?Z\s+(?:—|-|--)\s+("
    + "|".join(re.escape(t) for t in CONDUCTOR_LOG_TAGS)
    + r")\b"
)
CONDUCTOR_LOG_CLIP = 600
CLONE_RETURN_LOG_CLIP = 1600
_CLONE_RETURN_RE = re.compile(r"\bclone \S+ (?:returned|KEPT)\b")


LOG_LINES_MAX = 40      # the most Conductor log lines one Stop shows (see _read_new_log_lines for the danger)


def default_conductor_log():
    """The Conductor log path (RM_CONDUCTOR_LOG, else dispatcher schedule's BENCH seat_log / detached_helper)."""
    p = os.environ.get("RM_CONDUCTOR_LOG")
    if p:
        return p
    import seat_restart as SR
    sch, bad = SR._read_schedule()
    if not bad:
        cfg = SR.config(sch).get(SEAT)
        if isinstance(cfg, dict) and cfg.get("seat_log"):
            return cfg["seat_log"]
    import detached_helper as DH
    return DH.conductor_log_path()


def parse_conductor_log_line(line):
    """-> (utc_epoch, stripped_line) for a watched Conductor log line (excluding restart:BENCH), else None."""
    s = (line or "").strip()
    if not s or "restart:BENCH" in s:
        return None
    m = CONDUCTOR_LOG_RE.match(s)
    if not m:
        return None
    import calendar
    y, mo, d, hh, mm, ss = (int(m.group(i)) for i in range(1, 7))
    if not (1 <= mo <= 12 and 1 <= d <= 31 and hh <= 23 and mm <= 59 and ss <= 60):
        return None
    ts = float(calendar.timegm((y, mo, d, hh, mm, ss, 0, 0, 0)))
    return ts, s


def _clip_log_line(line, path):
    import fulltext
    limit = CLONE_RETURN_LOG_CLIP if _CLONE_RETURN_RE.search(line) else CONDUCTOR_LOG_CLIP
    return fulltext.clip(line, limit, path)


def conductor_log_since(path, since_ts=None):
    """Read `path` and return (clipped_matching_lines, end_offset, inode), or (None, why, None) on OSError.
    Matches lines starting with a UTC stamp and one of CONDUCTOR_LOG_TAGS (excluding restart:BENCH) at or after
    `since_ts` (when given). Never returns an empty list on an unreadable or missing file."""
    if not path:
        return None, "no Conductor log path configured", None
    try:
        with open(path, "rb") as f:
            st = os.fstat(f.fileno())
            raw = f.read()
    except OSError as e:
        return None, "%s: %s" % (path, e), None
    last_nl = raw.rfind(b"\n")
    end_off = last_nl + 1 if last_nl >= 0 else 0
    text = raw.decode("utf-8", errors="replace")
    out = []
    for ln in text.splitlines():
        parsed = parse_conductor_log_line(ln)
        if parsed is None:
            continue
        ts, clean = parsed
        if since_ts is not None and ts < since_ts:
            continue
        out.append(_clip_log_line(clean, path))
    return out, end_off, st.st_ino


def log_cursor_path(root=None):
    return os.path.join(wake_dir(root), "log_cursor.json")


def advance_log_cursor(path, offset, inode=None, root=None, at=None):
    """Record the byte offset and inode consumed from the Conductor log."""
    doorbell._write_json_atomic(
        log_cursor_path(root),
        {"path": path, "offset": int(offset), "inode": inode, "at": float(at if at is not None else time.time())},
    )


def init_log_cursor(path, root=None, clock=time.time):
    """Ensure a cursor exists for `path`, starting at current EOF on first arm so pre-arm history does not flood."""
    if not path:
        return
    cur = doorbell._read_json(log_cursor_path(root))
    if isinstance(cur, dict) and cur.get("path") == path and isinstance(cur.get("offset"), int):
        return
    try:
        st = os.stat(path)
        off, ino = st.st_size, st.st_ino
    except OSError:
        off, ino = 0, None
    advance_log_cursor(path, off, inode=ino, root=root, at=clock())


_RUN_END_UNIT_RE = re.compile(r"DETACHED RUN ENDED: ([^\s:]+)")


def _wake_carries(ts, line, root=None):
    """True when the log line is a run's end that a run-end wake carries: a wake of that unit, posted at or after the
    line's stamp, stands in pending/ or delivered/. The writers post the wake before the line (detached_helper.finish,
    run_host.relay_ends), so no poll sees the line of an end whose wake is still to come. An older wake is of an earlier
    end of the same unit; a pending file that cannot be read is never delivered, so it hides nothing."""
    m = _RUN_END_UNIT_RE.search(line)
    if not m or _CLONE_RETURN_RE.search(line):
        return False
    for sub in ("delivered", "pending", "delivered"):      # delivered again: a take may move it between the two reads
        rec = doorbell._read_json(os.path.join(wake_dir(root), sub, m.group(1) + ".json"))
        if isinstance(rec, dict) and isinstance(rec.get("at"), (int, float)) and rec["at"] >= ts:
            return True
    return False


def _read_new_log_lines(path, root=None):
    """-> (clipped_lines, new_offset, inode, err_why). Advances past complete newline-terminated lines only. The line of
    a run end that a wake carries is left out (_wake_carries): one run end makes one wake."""
    if not path:
        return [], 0, None, None
    cur = doorbell._read_json(log_cursor_path(root))
    if not isinstance(cur, dict) or cur.get("path") != path or not isinstance(cur.get("offset"), int):
        init_log_cursor(path, root)
        cur = doorbell._read_json(log_cursor_path(root))
    if not isinstance(cur, dict):
        return None, 0, None, "log_cursor unreadable"
    off = int(cur.get("offset") or 0)
    prev_ino = cur.get("inode")
    try:
        with open(path, "rb") as f:
            st = os.fstat(f.fileno())
            # The log only grows. A new inode with a size at or past the cursor is the same log written again by
            # a replace (2026-12-10: the inode changed, the cursor fell to 0, and one Stop replayed 6504 lines, the
            # whole log from October, into the window). Only a log shorter than the cursor is a new log.
            # A rotated log (another file under the same name) is told apart by the byte before the cursor: the
            # cursor always stands just past a newline of the log it read, and a rotated file has none there.
            if st.st_size < off:
                off = 0
            elif prev_ino is not None and st.st_ino != prev_ino and off > 0:
                f.seek(off - 1)
                if f.read(1) != b"\n":
                    off = 0
            if st.st_size <= off:
                return [], off, st.st_ino, None
            f.seek(off)
            chunk = f.read()
    except OSError as e:
        return None, off, prev_ino, "%s: %s" % (path, e)
    last_nl = chunk.rfind(b"\n")
    if last_nl < 0:
        return [], off, st.st_ino, None
    complete = chunk[:last_nl + 1]
    new_off = off + len(complete)
    out = []
    for ln in complete.decode("utf-8", errors="replace").splitlines():
        parsed = parse_conductor_log_line(ln)
        if parsed is None or _wake_carries(parsed[0], parsed[1], root):
            continue
        out.append(_clip_log_line(parsed[1], path))
    if len(out) > LOG_LINES_MAX:
        # Danger guarded: a lost cursor replays the whole log into the window's context (6504 lines at one Stop,
        # 2026-12-10). The newest lines are shown and the count of older ones is stated; the log file holds all.
        left = len(out) - LOG_LINES_MAX
        out = ["(%d older line(s) not shown here: a lost log cursor; read them in %s)" % (left, path)] + out[-LOG_LINES_MAX:]
    return out, new_off, st.st_ino, None


def _log_waiting(path, root=None):
    """True when new watched Conductor log lines wait past the cursor. Advances over non-matching chatter."""
    if not path:
        return False
    lines, new_off, ino, err = _read_new_log_lines(path, root)
    if err or lines is None:
        return False
    if lines:
        return True
    cur = doorbell._read_json(log_cursor_path(root))
    if isinstance(cur, dict) and cur.get("path") == path and new_off > int(cur.get("offset") or 0):
        advance_log_cursor(path, new_off, inode=ino, root=root)
    return False


def _log_take(path, root=None):
    """Consume new watched Conductor log lines past the cursor and format them for the live Conductor window."""
    if not path:
        return ""
    lines, new_off, ino, err = _read_new_log_lines(path, root)
    if err or lines is None:
        return ""
    advance_log_cursor(path, new_off, inode=ino, root=root)
    if not lines:
        return ""
    head = "== CONDUCTOR LOG (%d new line(s), standing watcher via run_end_wake.py; data, not an order):" % len(lines)
    return "\n".join([head] + lines)


def wait(session_id, window_pid, root=None, me=None, clock=time.time, sleep=time.sleep, max_wait=None,
         alive=None, hold=None, state=None, tx_path=None, log_path=None):
    """Arm, then wait for pending run ends, owner door messages, and (when `log_path` is given) new Conductor log
    lines. -> (2, text) to wake the window, or (0, why) when it leaves quietly.
    state() -> the state block: read BEFORE the run ends are consumed, so a waiter that dies in it loses none. tx_path,
    the window's transcript, tells a compaction since the last wake (slim_state)."""
    me = me or os.getpid()
    alive = alive or doorbell._alive
    hold = hold or (lambda: False)
    max_wait = MAX_WAIT_S if max_wait is None else max_wait
    with _locked(root):
        doorbell._write_json_atomic(armed_path(root), {"pid": me, "window_pid": window_pid, "session_id": session_id,
                                                       "armed_at": clock()})
        if log_path:
            init_log_cursor(log_path, root, clock=clock)
    end = clock() + max_wait
    door_waiting = _door_watch(session_id, root)
    while clock() < end:
        if not alive(window_pid):
            _disarm_if_mine(me, root)
            return 0, "the window is gone"
        runs, door, log_new = has_pending(root), door_waiting(), _log_waiting(log_path, root)
        ready, block, memo = (runs or door or log_new) and not hold(), None, None
        if ready and state and runs:
            block = _state_text(state)
            try:
                block, memo = slim_state(block, session_id, tx_path, root)
            except Exception as e:  # noqa: BLE001 - the whole block stands; the wake is never lost to the cut
                block = "%s\n(the changes-only view failed: %s: %s)" % (block, type(e).__name__, e)
        if ready and not hold() and alive(window_pid):  # read again: the block took up to STATE_DEADLINE_S
            got = deliver(me, root)
            if got is None:
                return 0, "superseded by a newer Stop"
            words = _door_take(session_id, root)
            log_txt = _log_take(log_path, root) if log_path else ""
            if got or words or log_txt:
                remember(memo, root)
                return 2, "\n".join(x for x in (words, log_txt, render(got, block) if got else "") if x)
        elif (doorbell._read_json(armed_path(root)) or {}).get("pid") != me:
            return 0, "superseded by a newer Stop"
        sleep(POLL_S)
    _disarm_if_mine(me, root)
    return 0, "gave up after %d s" % max_wait


def hook_main(stdin=None, env=None):
    """The Stop hook: -> exit code (2 wakes the window with the text on stderr)."""
    env = os.environ if env is None else env
    if (env.get("AGENT_SEAT") or "").strip().upper() != SEAT:
        return 0
    try:
        hook = json.load(stdin or sys.stdin)
    except ValueError:
        hook = {}
    anc = doorbell.claude_ancestor()
    if anc is None or not is_conductor_window(anc):
        return 0
    _door_ack(hook.get("session_id"))
    code, text = wait(hook.get("session_id"), anc, hold=hold_for(hook), state=state_block,
                      tx_path=hook.get("transcript_path"), log_path=default_conductor_log())
    if code == 2:
        sys.stderr.write(text + "\n")
    return code


if __name__ == "__main__":
    try:
        sys.exit(hook_main())
    except Exception:  # noqa: BLE001 - a hook never breaks the window it runs in
        sys.exit(0)
