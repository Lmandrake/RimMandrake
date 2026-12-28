#!/usr/bin/env python3
"""said.py: the user's typed words, captured by a program and kept open until their work is done.

The user, 2026-12-14: "So we need some kind of system that Conductor uses to FAST-write any rulings from me to a file
that doesn't get cleared until the actions are done & finished or ticketed up." On that day four of his orders lived for
hours only in worker briefs in a scratch folder. Page: design/specs/2026-12-14-his-words-stay-open/boundary.md.

    rimflow said list [--all | --released] [--for-him] [--session S]
    rimflow said bind <key> [--to <item | direct line | run unit>]... [--line "<the job>"] [--his-order]
    rimflow said answered <key>... [--why "<one line>"]
    rimflow said noted <key>... --why "<one line>"
    rimflow said land                          land the spool's lines on origin/main now (the hooks start it)
    rimflow said backfill <audit page> [--apply]

The record. The capture hook (.claude/hooks/said_capture.py, UserPromptSubmit of the Conductor window) appends each
typed message whole to the host's spool (<agent storage>/said/spool.jsonl; RM_SAID_SPOOL), before the model starts.
The Stop hook (.claude/hooks/said_stop.py) captures from the transcript each message typed while a turn ran (queued:
no UserPromptSubmit fires for it). The lander builds one commit from origin/main's infrastructure/state/said/said.jsonl
plus the spool's missing lines, by plumbing in a private index, and pushes it under the machine's push lock; it never
writes the clone's working tree. A spool line leaves the spool only once origin/main holds it.

An entry's state is read, never set: from its bind/answered/noted events and from the ledger (items, direct lines, the
end notes of detached runs). The work stays in the ledger; this file holds his words and what each is bound to.
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))  # appended: shadows nothing
import shared_append  # noqa: E402  the one append that loses no record on a Windows drive
if HERE not in sys.path:
    sys.path.append(HERE)
DEFAULT_REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REL = "infrastructure/state/said/said.jsonl"
SEAT = "BENCH"
REMOTE, BRANCH = "origin", "main"
KEY_RE = re.compile(r"^S\d{8}T\d{6}Z-[0-9a-f]{4}$")
UNIT_RE = re.compile(r"^rm-[\w.@-]+$")
PASTED_RE = re.compile(r"<pasted_content\b[^>]*>(.*?)</pasted_content>", re.S)
# budget: danger=a hung git call holds the lander forever; a local git call takes well under 5 s, a fetch or push under 30 s
GIT_TIMEOUT_S = 300
# budget: danger=a lander that loses the push race for ever never ends; 8 tries with a growing pause
LAND_TRIES = 8
# budget: danger=duplicating a hook submission at Stop. Measured clocks differ by under 2 s. Allow delayed
# queued delivery, pairing each hook submission with at most one transcript record.
SAME_MESSAGE_S = 600
SWEEP_TAIL = 4 << 20        # bytes of the transcript the Stop sweep reads: one turn's records fit (first_line_before_tools)
PACIFIC = "America/Los_Angeles"

RELEASED = ("answered", "noted")
MACHINE_HEADS = ("[RimFlow]",)   # a ring's head with no space (run_end_wake.render); seat_restart's markers take "[RimFlow "
NOBODY_TYPED = "nobody typed this"     # the sentence every launcher wake prompt carries (install_wt_seat_profiles.py)


# ------------------------------------------------------------------ paths

def repo():
    return os.environ.get("RM_SAID_REPO") or DEFAULT_REPO


def record_path():
    return os.path.join(repo(), REL)


def spool_path():
    env = os.environ.get("RM_SAID_SPOOL", "").strip()
    if env:
        return env
    sys.path.insert(0, os.path.expanduser("~/dev/Lodestar/bin/lib"))
    import agent_storage   # noqa: E402  fails by name when the root is unset
    return os.path.join(agent_storage.root(), "rimmandrake", "said", "spool.jsonl")


def marks_dir():
    return os.path.join(os.path.dirname(spool_path()), "marks")


# ------------------------------------------------------------------ time

def iso(t=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if t is None else t))


def epoch(s):
    try:
        import calendar
        return calendar.timegm(time.strptime(str(s)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        return None


def pacific(s):
    """ISO UTC -> '1:05 PM PST Dec 14' (the user's clock)."""
    t = epoch(s)
    if t is None:
        return str(s)
    try:
        from zoneinfo import ZoneInfo
        import datetime as dt
        d = dt.datetime.fromtimestamp(t, ZoneInfo(PACIFIC))
        return d.strftime("%-I:%M %p %Z %b %-d")
    except Exception:  # noqa: BLE001 - no tz database: UTC, said
        return time.strftime("%H:%M UTC %b %d", time.gmtime(t))


def age(s, now=None):
    t = epoch(s)
    if t is None:
        return "age unknown"
    d = max(0, (now or time.time()) - t)
    return "%d min" % (d // 60) if d < 3600 else "%.1f h" % (d / 3600) if d < 172800 else "%d days" % (d // 86400)


# ------------------------------------------------------------------ the store: spool + landed file

def _append(path, evs):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = "".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in evs).encode("utf-8")
    shared_append.append(path, data, sync=True)


def _parse(text):
    out = []
    for ln in (text or "").split("\n"):
        ln = ln.strip()
        if not ln:
            continue
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("eid") and e.get("ev"):
            out.append(e)
    return out


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            fcntl.flock(f, fcntl.LOCK_SH)
            return f.read()
    except FileNotFoundError:
        return ""


def _git(*args, inp=None, env=None, cwd=None):
    return subprocess.run(["git", "-C", cwd or repo()] + list(args), input=inp, capture_output=True,
                          timeout=GIT_TIMEOUT_S, env=env, stdin=None if inp is not None else subprocess.DEVNULL)


def _origin_text():
    r = _git("cat-file", "blob", "%s/%s:%s" % (REMOTE, BRANCH, REL))
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


def events(include_origin=True):
    """-> every event: the working tree's copy, origin/main's copy (the remote-tracking ref, no fetch) and the spool,
    each eid once, oldest first."""
    seen, out = set(), []
    texts = [_read(record_path())]
    if include_origin:
        texts.append(_origin_text())
    try:
        texts.append(_read(spool_path()))
    except Exception:  # noqa: BLE001 - no spool on this host: the landed record still reads
        pass
    for t in texts:
        for e in _parse(t):
            if e["eid"] not in seen:
                seen.add(e["eid"])
                out.append(e)
    return sorted(out, key=lambda e: (e.get("at") or "", e["eid"]))


def write(evs, land_now=True):
    """Append events to the spool; then land them (inline) unless land_now is False. -> the landing line."""
    _append(spool_path(), evs)
    if not land_now or os.environ.get("RM_SAID_NO_LAND"):
        return "not landed now (the next hook lands it)"
    return land()


# ------------------------------------------------------------------ the lander

def _land_once(spool_evs):
    """One try: fetch, build origin's copy + the missing lines, push. -> ("landed"|"nothing"|"race"|"failed", text)."""
    f = _git("fetch", "-q", REMOTE, BRANCH)
    if f.returncode:
        return "failed", "fetch failed: %s" % f.stderr.decode("utf-8", "replace").strip()
    up = _git("rev-parse", "%s/%s" % (REMOTE, BRANCH)).stdout.decode().strip()
    theirs = _origin_text()
    have = {e["eid"] for e in _parse(theirs)}
    missing = [e for e in spool_evs if e["eid"] not in have]
    if not missing:
        return "nothing", up
    body = theirs if (not theirs or theirs.endswith("\n")) else theirs + "\n"
    body += "".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in missing)
    gd = _git("rev-parse", "--absolute-git-dir").stdout.decode().strip()
    idx = os.path.join(gd, "said-landing.%d.idx" % os.getpid())
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    try:
        for args, inp in ((("read-tree", up), None),):
            r = _git(*args, env=env)
            if r.returncode:
                return "failed", "read-tree failed: %s" % r.stderr.decode("utf-8", "replace").strip()
        blob = _git("hash-object", "-w", "--stdin", inp=body.encode("utf-8")).stdout.decode().strip()
        r = _git("update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, REL), env=env)
        if r.returncode:
            return "failed", "update-index failed: %s" % r.stderr.decode("utf-8", "replace").strip()
        tree = _git("write-tree", env=env).stdout.decode().strip()
        msg = ("said: %d event(s) of his words from %s (said.py lander)\n\nThe spool keeps each line until origin/main "
               "holds it (design/specs/2026-12-14-his-words-stay-open/boundary.md).\n" % (len(missing), socket.gethostname()))
        tip = _git("commit-tree", tree, "-p", up, "-F", "-", inp=msg.encode("utf-8"), env=env).stdout.decode().strip()
    finally:
        for p in (idx, idx + ".lock"):
            with contextlib.suppress(OSError):
                os.unlink(p)
    if not tip:
        return "failed", "commit-tree made no commit"
    p = _git("push", "-q", REMOTE, "%s:refs/heads/%s" % (tip, BRANCH))
    if p.returncode == 0:
        _git("fetch", "-q", REMOTE, BRANCH)
        return "landed", tip
    _git("fetch", "-q", REMOTE, BRANCH)
    now_up = _git("rev-parse", "%s/%s" % (REMOTE, BRANCH)).stdout.decode().strip()
    if _git("merge-base", "--is-ancestor", tip, now_up).returncode == 0:
        return "landed", tip
    if now_up != up:
        return "race", "origin moved"
    return "failed", "push refused: %s" % p.stderr.decode("utf-8", "replace").strip()[-400:]  # cut-ok: the tail of git's refusal shown in one status line


@contextlib.contextmanager
def _push_lock():
    """The machine's push lock (publish.PushLock), so this lander takes its turn with every ./publish. A lock that
    cannot be taken is said and the push goes on (publish's own rule: could not look is not a refusal)."""
    if os.environ.get("RM_SAID_NO_PUSH_LOCK"):
        yield
        return
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
        import publish
        lk = publish.PushLock()
        lk.take()
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("said: push lock not taken (%s); pushing without it\n" % e)
        yield
        return
    try:
        yield
    finally:
        lk.drop()


def _prune(landed_eids):
    """Remove from the spool each line origin/main holds. A line that a hook adds meanwhile stays (shared_append.rewrite)."""
    dropped = []

    def change(old):
        keep = []
        for ln in old.splitlines(keepends=True):
            try:
                e = json.loads(ln)
            except ValueError:
                keep.append(ln)             # a torn line is never dropped by the pruner
                continue
            (dropped if isinstance(e, dict) and e.get("eid") in landed_eids else keep).append(ln)
        return b"".join(keep)
    try:
        shared_append.rewrite(spool_path(), change)
    except FileNotFoundError:
        return 0
    return len(dropped)


def land(wait=True):
    """Land every spool line origin/main lacks. -> one line. One lander per host at a time (<spool>.land.lock): a second
    one with wait=False leaves at once, and the holder reads the spool again before it ends, so nothing waits behind it."""
    sp = spool_path()
    os.makedirs(os.path.dirname(sp), exist_ok=True)
    with open(sp + ".land.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            return "said land: another lander holds this host's spool; it lands these lines"
        said = []
        for attempt in range(LAND_TRIES * 4):
            spool = _parse(_read(sp))
            if not spool:
                return "said land: " + ("; ".join(said) if said else "the spool is empty")
            with _push_lock():
                how, text = _land_once(spool)
            if how in ("landed", "nothing"):
                theirs = {e["eid"] for e in _parse(_origin_text())}
                n = _prune(theirs)
                said.append("%s %s (%d spool line(s) cleared)" % ("LANDED" if how == "landed" else "already on origin",
                                                                   text[:12], n))
                if not _parse(_read(sp)):
                    return "said land: " + "; ".join(said)
                continue        # a hook appended while this ran: land that too
            if how == "failed" or attempt >= LAND_TRIES:
                return "said land: NOT LANDED (%s); the spool keeps every line and the next hook tries again" % text
            time.sleep(min(0.5 * (attempt + 1), 5))
        return "said land: NOT LANDED (the spool kept growing); the next hook tries again"


def spawn_lander():
    """Start `said.py land --no-wait` in its own session (the hook never waits for git). Never raises."""
    try:
        if os.environ.get("RM_SAID_NO_LAND"):
            return
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "land", "--no-wait"], cwd=repo(),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, env=dict(os.environ))
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("said: lander not started (%s)\n" % e)


# ------------------------------------------------------------------ capture

def is_conductor_window(env=None):
    """The Conductor window is the interactive Claude Code of seat BENCH with no run unit. A `claude -p` session
    (CLAUDE_CODE_ENTRYPOINT sdk-*) is never it: a fresh reader's repair resumed with `claude -p --resume` strips
    RM_ROLE_UNIT (fresh_read_claude.MAKER_VARS), and on 2026-12-14 6:44 PM PST its repair prompt was recorded as his."""
    env = os.environ if env is None else env
    if (env.get("CLAUDE_CODE_ENTRYPOINT") or "").strip().lower().startswith("sdk"):
        return False
    return (env.get("AGENT_SEAT") or "").strip().upper() == SEAT and not (env.get("RM_ROLE_UNIT") or "").strip()


# the session names of launched runs: a detached run, a role run, a HanSolo run
RUN_NAMES = ("DETACHED ", "ROLE ", "SOLO:")


def from_launched_run(text):
    """-> True when `text` is a cross-session message whose sender is a launched run, so nobody typed it. HESTIA's
    messages are not: they relay his words. The one rule for the said record and the follow-through audit."""
    import seat_restart as SR
    m = SR._FROM_NAME.match((text or "").strip())
    return bool(m and m.group(1).startswith(RUN_NAMES))


def his_words(text, peers=None):
    """-> (the words to record, or None, and why not). Machine text and restart prompts record nothing; a
    <pasted_content> block is replaced by a marker with its size; a message of only pasted text records nothing.
    peers: the peer seat names, or None to read them only when a cross-session message needs them (the schedule read
    costs about 90 ms of the hook's time)."""
    t = (text or "").strip()
    if not t:
        return None, "empty"
    import seat_restart as SR
    if SR.RESTART_PROMPT_RE.fullmatch(t) or (t.startswith("wake. Fresh ") and NOBODY_TYPED in t[:300]):  # cut-ok: a search window
        # the second test: a launcher's wake text older than the template (measured 2026-12-14 in the Conductor's
        # transcripts: the fleet wake of an older install_wt_seat_profiles.py text did not match RESTART_PROMPT_RE)
        return None, "a relaunch prompt"
    if t.startswith(SR.MACHINE_MARKERS + MACHINE_HEADS) or SR.RING_MARK in t[:200]:  # cut-ok: a search window
        return None, "machine text"
    if from_launched_run(t):     # 24 such messages were filed as his by 2026-12-27
        return None, "a message from a launched run"
    if t.startswith("<cross-session-message"):
        m = SR._FROM_NAME.search(t)
        name = m.group(1) if m else None
        import session_match as SM
        if peers is None:
            peers = _peers()
        if not name or SM.name_matches(name, list(peers or []) + [SR.MACHINE_PEER]):
            return None, "a message from a peer seat"
    pasted = []

    def mark(m):
        pasted.append(len(m.group(1)))
        return "[pasted text, %d characters, not his words]" % len(m.group(1))
    own = PASTED_RE.sub(mark, t)
    if pasted and not PASTED_RE.sub("", t).strip():
        return None, "only pasted text"
    return own, ""


def key_of(at, words, session):
    h = hashlib.sha1(("%s\n%s\n%s" % (at, session, words)).encode("utf-8")).hexdigest()[:4]
    return "S%s-%s" % (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(epoch(at) or time.time())), h)


def entry_event(words, session, at=None, source="typed", uuid=None):
    at = at or iso()
    k = key_of(at, words, session)
    ev = {"ev": "said", "eid": k, "key": k, "at": at, "session": session or "", "host": socket.gethostname(),
          "source": source, "words": words}
    if uuid:
        ev["uuid"] = uuid
    return ev


def _match_submission(pending, session, words, at):
    """Consume one hook capture for a transcript record that has no known UUID match."""
    t = epoch(at)
    for key, e in pending.items():
        if e.get("session") != session or e.get("words") != words:
            continue
        te = epoch(e.get("at"))
        if t is None or te is None or abs(te - t) <= SAME_MESSAGE_S:
            return pending.pop(key)
    return None


def _record(words, session, at, source, uuid, keys):
    ev = entry_event(words, session, at, source, uuid)
    # Equal submissions in the same second have the same time and words. Keep the public four-hex format.
    key = ev["key"]
    while key in keys:
        key = key[:-4] + secrets.token_hex(2)
    ev["eid"] = ev["key"] = key
    _append(spool_path(), [ev])
    return ev


def capture(prompt, session, peers=None, at=None, source="typed", uuid=None):
    """Every prompt submission is a new message. Only the transcript sweep reconciles duplicates."""
    words, why = his_words(prompt, peers)
    if words is None:
        return None, why
    # Serialize key allocation across hooks. A fast lander can empty the spool between two submissions
    # in the same second, so keep that second's issued keys locally without waiting for git.
    path = spool_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".keys", "a+", encoding="utf-8") as issued:
        fcntl.flock(issued, fcntl.LOCK_EX)
        at = at or iso()
        issued.seek(0)
        keys = set(issued.read().split())
        keys.update(e["eid"] for e in _parse(_read(path)) if e.get("ev") == "said" and e.get("at") == at)
        ev = _record(words, session, at, source, uuid, keys)
        keys.add(ev["key"])
        issued.seek(0)
        issued.truncate()
        issued.write(" ".join(k for k in keys if k[:-4] == ev["key"][:-4]))
        return ev, ""


def _peers():
    try:
        import seat_restart as SR
        return SR.peer_names()
    except Exception:  # noqa: BLE001 - the peer list refines; machine markers still apply
        return []


def binding_on():
    """-> (on, line): the one switch of the binding of his words, read from the control store at each call
    (control.said_binding; set with `rimflow said switch on|off`). A store that cannot be read acts as OFF and the line
    says so; a hook never blocks a reply because of its own fault."""
    try:
        import control as C
        return C.said_binding()["on"], ""
    except Exception as e:  # noqa: BLE001 - OFF, said once
        return False, "said.py: the binding switch could not be read (%s: %s); acting as OFF, capture goes on" % (
            type(e).__name__, e)


def prompt_hook_main(stdin=None, env=None, out=sys.stdout):
    """UserPromptSubmit: capture the message, print its key and any entry the last reply left unbound. Never blocks."""
    env = os.environ if env is None else env
    try:
        payload = json.load(stdin or sys.stdin)
    except Exception:  # noqa: BLE001
        sys.stderr.write("said capture: could not read JSON payload\n")
        return 0
    if not isinstance(payload, dict) or not is_conductor_window(env):
        return 0
    prompt = payload.get("prompt")
    session = payload.get("session_id") or ""
    try:
        on, unread = binding_on()
        if unread:
            out.write(unread + "\n")
        if isinstance(prompt, str):
            ev, _why = capture(prompt, session)    # the capture goes on when the binding is OFF: it costs and loses nothing
            if ev and on:
                out.write("SAID %s: his message is recorded by program (said.py). Bind it to its work, or release it: "
                          "`rimflow said bind %s [--to <item|direct line|run unit>]`, `rimflow said answered %s`, "
                          "`rimflow said noted %s --why \"<one line>\"`.\n" % (ev["key"], ev["key"], ev["key"], ev["key"]))
        for line in (reminder_lines(session) if on else []):
            out.write(line + "\n")
    except Exception as e:  # noqa: BLE001 - never block his message
        sys.stderr.write("said capture: %s: %s\n" % (type(e).__name__, e))
    spawn_lander()
    return 0


# ------------------------------------------------------------------ the Stop sweep and the reply-end check

def _marks(session):
    p = os.path.join(marks_dir(), "%s.json" % (re.sub(r"[^\w.-]", "_", session or "unknown")))
    try:
        with open(p, encoding="utf-8") as f:
            return p, json.load(f)
    except (OSError, ValueError):
        return p, {}


def _save_marks(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp.%d" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(tmp, p)


def sweep(transcript, session, peers=()):
    """Capture each human message in the transcript's tail that no entry holds (a message typed while a turn ran lands
    only in the transcript). -> [events written]."""
    import seat_restart as SR
    try:
        with open(transcript, "rb") as f:
            f.seek(0, os.SEEK_END)
            start = max(0, f.tell() - SWEEP_TAIL)
            f.seek(start)
            raws = f.read().split(b"\n")
    except OSError:
        return []
    if start:
        raws = raws[1:]
    known = [e for e in events() if e["ev"] == "said"]
    keys = {e["key"] for e in known}
    mark_path, marks = _marks(session)
    # Remember pairings after the matched record drops out of the transcript tail.
    matches = marks.setdefault("matches", {})
    previous_matches = len(matches)
    paired = set(matches.values())
    seen = set(matches) | {e["uuid"] for e in known if e.get("uuid")}
    pending = {e["key"]: e for e in known if not e.get("uuid") and e["key"] not in paired}
    out = []
    for raw in raws:
        if not raw.strip():
            continue
        try:
            r = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(r, dict) or r.get("isSidechain"):
            continue
        u = SR._queued_as_user(r) or (r if r.get("type") == "user" else None)
        if not u or not SR._is_human_input(u, peers):
            continue
        uuid = r.get("uuid")
        if uuid and uuid in seen:
            continue
        words, _ = his_words(SR._text(u), peers)
        if words is None:
            continue
        at = (r.get("timestamp") or "")[:19] + "Z" if r.get("timestamp") else iso()
        sid = session or r.get("sessionId") or ""
        match = _match_submission(pending, sid, words, at)
        if uuid:
            seen.add(uuid)
        if match:
            if uuid:
                matches[uuid] = match["key"]
            continue
        source = "queued" if u.get("queued_command") or r.get("promptSource") == "queued" else "typed"
        ev = _record(words, sid, at, source, uuid, keys)
        keys.add(ev["key"])
        out.append(ev)
    if len(matches) != previous_matches:
        _save_marks(mark_path, marks)
    return out


def state_of_events(evs):
    """-> {key: {"entry": said event, "binds": [targets], "his_order": bool, "released": (verb, why, at) or None}}."""
    out = {}
    for e in evs:
        k = e.get("key")
        if e.get("ev") == "said":
            out.setdefault(k, {"entry": None, "binds": [], "his_order": False, "released": None, "outcomes": []})
            out[k]["entry"] = e
    for e in evs:
        k = e.get("key")
        if k not in out or e.get("ev") == "said":
            continue
        if e.get("ev") == "bind":
            for t in e.get("to") or []:
                if t not in out[k]["binds"]:
                    out[k]["binds"].append(t)
            out[k]["his_order"] = out[k]["his_order"] or bool(e.get("his_order"))
        elif e.get("ev") in RELEASED:
            out[k]["released"] = (e["ev"], e.get("why") or "", e.get("at") or "")
    return out


def unbound_of_session(session, evs=None):
    st = state_of_events(events() if evs is None else evs)
    return [k for k, s in sorted(st.items()) if s["entry"] and s["entry"].get("session") == session
            and not s["binds"] and not s["released"]]


def bind_command(k):
    return ("rimflow said bind %s [--to <item|direct line|run unit>]   or   rimflow said answered %s   or   "
            "rimflow said noted %s --why \"<one line>\"" % (k, k, k))


def reminder_lines(session):
    """The entries the last reply left unbound (marked by the Stop hook), with the command that binds each."""
    p, m = _marks(session)
    warned = set(m.get("warned") or [])
    if not warned:
        return []
    left = [k for k in unbound_of_session(session) if k in warned]
    if not left:
        return []
    st = state_of_events(events())
    out = ["UNBOUND (said.py): your last reply left %d message(s) of his unbound. Bind or release each now; a reply "
           "that leaves one unbound again is held:" % len(left)]
    for k in left:
        out.append("  %s  \"%s\"" % (k, clip(st[k]["entry"].get("words"), 160)))
        out.append("    " + bind_command(k))
    return out


def stop_hook_main(stdin=None, env=None, err=sys.stderr, out=sys.stdout):
    """Stop: capture queued messages from the transcript; when the binding is ON, mark this session's unbound entries
    and hold a reply that leaves an already-marked entry unbound. OFF (or an unreadable switch): capture only, nothing
    printed (an unreadable switch prints one line). Exit 2 holds; any failure exits 0."""
    env = os.environ if env is None else env
    try:
        payload = json.load(stdin or sys.stdin)
    except Exception:  # noqa: BLE001
        err.write("said stop: could not read JSON payload\n")
        return 0
    if not isinstance(payload, dict) or not is_conductor_window(env):
        return 0
    session = payload.get("session_id") or ""
    code = 0
    try:
        if payload.get("transcript_path"):
            sweep(payload["transcript_path"], session, _peers())
        on, unread = binding_on()
        if not on:
            if unread:
                out.write(json.dumps({"systemMessage": unread}) + "\n")
            spawn_lander()
            return 0
        left = unbound_of_session(session)
        p, m = _marks(session)
        warned = set(m.get("warned") or [])
        again = [k for k in left if k in warned]
        new = [k for k in left if k not in warned]
        if new:
            m["warned"] = sorted(warned | set(new))
            _save_marks(p, m)
            out.write(json.dumps({"systemMessage": "said.py: %d message(s) of his left unbound by this reply: %s. The "
                                  "next prompt shows the command that binds each." % (len(new), ", ".join(new))}) + "\n")
        if again:
            st = state_of_events(events())
            err.write("HELD (said_stop.py): a second reply left his message(s) unbound. Bind or release each, then "
                      "end the reply:\n" + "\n".join("  %s  \"%s\"\n    %s" % (k, clip(st[k]["entry"].get("words"), 160),
                                                                              bind_command(k)) for k in again) + "\n")
            code = 2
    except Exception as e:  # noqa: BLE001 - a hook never breaks the window
        err.write("said stop: %s: %s\n" % (type(e).__name__, e))
        code = 0
    spawn_lander()
    return code


# ------------------------------------------------------------------ reading the bound work

def clip(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"  # cut-ok: a display line; `said list --all --json` gives the words whole


def _ledger(evs=None):
    try:
        from rimflow import model
    except ImportError:
        sys.path.insert(0, os.path.dirname(HERE))
        from rimflow import model
    evs = model.read() if evs is None else evs
    return evs, model.replay(evs)


RESULT_STATUS = re.compile(r"\bSTATUS:\s*(DONE|LEFT OPEN|BLOCKED)\b")


def run_end(unit, ledger_events):
    """-> (the end note's text, its STATUS or None) of a detached run, from the ledger, or (None, None) while none."""
    head = "DETACHED run %s ended" % unit
    for e in reversed(ledger_events):
        if e.get("event") == "note" and str(e.get("text") or "").startswith(head):
            m = RESULT_STATUS.search(e["text"])
            return e["text"], (m.group(1) if m else None)
    return None, None


def target_state(t, world, ledger_events, now=None, depth=0):
    """-> (state, text): DONE, WAITING, TICKET (an open ticket), OPEN. t: "item:<ID>" or "unit:<unit>"."""
    kind, _, ref = t.partition(":")
    if kind == "unit":
        text, status = run_end(ref, ledger_events)
        if text is None:
            return "OPEN", "run %s: no end note on the ledger yet (running, or its end is not landed)" % ref
        if status == "DONE":
            return "DONE", "run %s ended with RESULT STATUS: DONE" % ref
        return "OPEN", "run %s ended with %s" % (ref, ("RESULT STATUS: " + status) if status else "no RESULT STATUS line")
    it = world.items.get(ref)
    if it is None:
        return "OPEN", "%s: not on the ledger (filed but not landed, or a wrong id)" % ref
    if it.state == "superseded" and getattr(it, "superseded_by", None) and depth < 5:
        st, text = target_state("item:" + it.superseded_by, world, ledger_events, now, depth + 1)
        return st, "%s superseded by %s" % (ref, text)
    direct = bool(getattr(it, "direct", None)) or str(it.kind or "") == "direct"
    what = "direct line" if direct else "ticket" if str(it.kind or "") != "owed" else "owed act"
    if it.state == "done":
        return "DONE", "%s %s closed: %s" % (what, ref, outcome_of(ref, ledger_events) or (it.closed_sha or "")[:12])
    if it.state == "dropped":
        return "OPEN", "%s %s was DROPPED: bind other work or release the entry" % (what, ref)
    if direct or what == "owed act":
        return "OPEN", "%s %s open (%s)" % (what, ref, it.state)
    return "TICKET", "ticket %s %s, filed %s ago" % (ref, it.state, age(getattr(it, "created_at", None) or "", now))


def outcome_of(iid, ledger_events):
    """-> the close's written outcome: its sha and its evidence line (noCode) or reason."""
    for e in reversed(ledger_events):
        if e.get("event") == "close" and e.get("id") == iid:
            parts = [str(e.get("noCode") or ""), str(e.get("sha") or "")[:12] if not e.get("noCode") else "",
                     str(e.get("reason") or "") if not e.get("noCode") else ""]
            return " | ".join(p for p in parts if p)
    return ""


def entry_rows(evs=None, ledger=None, now=None):
    """-> [row] oldest first: {key, entry, state, targets: [(target, state, text)], released}."""
    evs = events() if evs is None else evs
    st = state_of_events(evs)
    need = any(s["binds"] for s in st.values())
    lev, world = (ledger if ledger is not None else (_ledger() if need else ([], None)))
    rows = []
    for k, s in st.items():
        if not s["entry"]:
            continue
        tgt = [(t,) + target_state(t, world, lev, now) for t in s["binds"]]
        if s["released"]:
            state = "RELEASED"
        elif not tgt:
            state = "UNBOUND"
        elif any(x[1] == "OPEN" for x in tgt):
            state = "OPEN"
        elif all(x[1] == "DONE" for x in tgt):
            state = "DONE"
        elif s["his_order"]:
            state = "TICKETED BY HIS ORDER"
        else:
            state = "WAITING"
        rows.append({"key": k, "entry": s["entry"], "state": state, "targets": tgt, "released": s["released"]})
    return sorted(rows, key=lambda r: (r["entry"].get("at") or "", r["key"]))


OPEN_STATES = ("UNBOUND", "OPEN", "WAITING")


def row_lines(r, words_n=300):
    e = r["entry"]
    out = ["%s  %-8s %s  \"%s\"" % (r["key"], r["state"], pacific(e.get("at")), clip(e.get("words"), words_n))]
    for t, st, text in r["targets"]:
        out.append("    -> %s: %s" % (st, text))
    if r["released"]:
        out.append("    -> %s: %s" % (r["released"][0], r["released"][1] or "(no reason written)"))
    if r["state"] == "UNBOUND":
        out.append("    " + bind_command(r["key"]))
    return out


FOR_HIM = {"UNBOUND": "nothing is tied to it yet: the Conductor still owes it a ticket, a job or an answer.",
           "OPEN": "its work is under way, and not yet done.",
           "WAITING": "it waits on a ticket that is filed and not yet worked to its end.",
           "TICKETED BY HIS ORDER": "it is a ticket, as you asked.",
           "DONE": "its work is done.",
           "RELEASED": "the Conductor read it as no command."}


def for_him_lines(rows):
    out = []
    for r in rows:
        e = r["entry"]
        out.append("Your message of %s: \"%s\"" % (pacific(e.get("at")), clip(e.get("words"), 400)))
        tail = "; ".join(text for _, _, text in r["targets"])
        out.append("  Where it stands: %s%s" % (FOR_HIM.get(r["state"], r["state"]), (" (" + tail + ")") if tail else ""))
    return out or ["Nothing you said is open: every message of yours is done, ticketed as you asked, or answered."]


def wake_lines(now=None):
    """The wake block: every UNBOUND, OPEN and WAITING entry, oldest first, with its bound work read now. Binding OFF:
    no block (an unreadable switch: one line saying so)."""
    on, unread = binding_on()
    if not on:
        return [unread] if unread else []
    try:
        rows = [r for r in entry_rows(now=now) if r["state"] in OPEN_STATES]
    except Exception as e:  # noqa: BLE001 - the wake must reach its last line
        return ["== HIS WORDS STILL OPEN: UNMEASURED (%s: %s): run `rimflow said list`" % (type(e).__name__, e)]
    if not rows:
        return ["== HIS WORDS STILL OPEN: none (rimflow said list)"]
    out = ["== HIS WORDS STILL OPEN (%d; said.py, oldest first): bind each to its work or release it" % len(rows)]
    for r in rows:
        out += row_lines(r, 240)
    return out


def wake_count_lines(now=None):
    """The short wake's block (RIMMANDRAKE_MAKE_THE_CONDUCTOR_WINDOW_SMALLER_FEWER_TOOLS_AND): one count line that names
    the command of the whole list, then one line for each UNBOUND entry, oldest first: nothing holds that order yet, so
    the fresh window binds it or releases it. An OPEN or WAITING entry has its work, so it is counted. Binding OFF: no block."""
    on, unread = binding_on()
    if not on:
        return [unread] if unread else []
    try:
        rows = [r for r in entry_rows(now=now) if r["state"] in OPEN_STATES]
    except Exception as e:  # noqa: BLE001 - the wake must reach its last line
        return ["== HIS WORDS STILL OPEN: UNMEASURED (%s: %s): run `rimflow said list`" % (type(e).__name__, e)]
    if not rows:
        return ["== HIS WORDS STILL OPEN: none (rimflow said list)"]
    loose = [r for r in rows if r["state"] == "UNBOUND"]
    out = ["== HIS WORDS STILL OPEN: %d (%s). Whole list: python3 src/RimMandrake/rimflow/cli.py said list%s" % (
        len(rows), ", ".join("%s %d" % (s, sum(1 for r in rows if r["state"] == s)) for s in OPEN_STATES),
        ". Bind each UNBOUND one to its work or release it; the list prints the command" if loose else "")]
    return out + ["  UNBOUND %s %s \"%s\"" % (r["key"], pacific(r["entry"].get("at")), clip(r["entry"].get("words"), 120))
                  for r in loose]


# ------------------------------------------------------------------ the verbs

def resolve(prefix, st):
    if prefix in st:
        return prefix
    hits = [k for k in st if k.startswith(prefix)]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit("said: %s %s. REPAIR: `rimflow said list --all` shows the keys" % (
        prefix, "matches no entry" if not hits else "matches %d entries (%s)" % (len(hits), ", ".join(hits[:5]))))


def _by():
    return (os.environ.get("RM_ROLE_UNIT") or os.environ.get("AGENT_SEAT") or "a person").strip()


def _direct_open(line):
    """Open a direct line marked mine through rimflow, in the ledger's own clone. -> (its id, rimflow's landing line
    or ""). A line that is written but whose landing failed (rimflow exit 4, ledger_landing.LANDING_FAILED) is open on
    this clone's ledger: it is bound, and the landing line is said. Raises SystemExit with rimflow's words when no line
    opened."""
    cmd = [sys.executable, os.path.join(HERE, "cli.py"), "direct", "open", "mine", line, "--seat", SEAT]
    if not os.environ.get("RM_SAID_NO_LAND"):
        cmd.append("--publish")
    r = subprocess.run(cmd, cwd=DEFAULT_REPO, capture_output=True, text=True,
                       timeout=600, stdin=subprocess.DEVNULL)  # budget: class=rimflow
    said_ = ((r.stdout or "") + (r.stderr or "")).strip()
    m = re.search(r"direct line (\S+) \(mine\)", r.stdout or "")
    if not m:
        raise SystemExit("said bind: the direct line did not open (exit %d): %s" % (r.returncode, said_[-600:]))  # cut-ok: the tail of rimflow's output shown in the refusal
    return m.group(1), ("" if r.returncode == 0 else "rimflow exit %d: %s" % (r.returncode, said_[-400:]))  # cut-ok: the tail of rimflow's output shown beside the binding


def cmd_bind(a):
    st = state_of_events(events())
    k = resolve(a.key, st)
    targets = []
    lev, world = None, None
    for t in a.to or []:
        t = t.strip()
        if t.startswith("unit:") or UNIT_RE.match(t):
            targets.append("unit:" + t.split(":", 1)[-1])
            continue
        ref = t.split(":", 1)[-1] if t.startswith("item:") else t
        if world is None:
            lev, world = _ledger()
        if ref not in world.items:
            raise SystemExit("said bind: %s is no item, direct line or run unit on this clone's ledger. REPAIR: file it "
                             "first, or give a run unit (rm-…)" % ref)
        targets.append("item:" + ref)
    if not targets:
        line = (a.line or "").strip() or "His words of %s: %s" % (pacific(st[k]["entry"].get("at")),
                                                                   clip(st[k]["entry"].get("words"), 120))
        iid, landing = _direct_open(line)
        targets.append("item:" + iid)
        if landing:
            print("said bind: the direct line %s is open on this clone's ledger; its landing: %s" % (iid, landing))
    ev = {"ev": "bind", "eid": "%s-b-%s" % (k, hashlib.sha1((iso() + repr(targets)).encode()).hexdigest()[:6]), "key": k,
          "at": iso(), "to": targets, "by": _by()}
    if a.his_order:
        ev["his_order"] = True
    print("said %s bound to %s" % (k, ", ".join(targets)))
    print(write([ev]))
    return 0


def cmd_release(a, verb):
    if verb == "noted" and not (a.why or "").strip():
        raise SystemExit("said noted needs --why \"<one line>\": the reason is what he reads in `said list --released`")
    st = state_of_events(events())
    evs = []
    for p in a.keys:
        k = resolve(p, st)
        evs.append({"ev": verb, "eid": "%s-%s" % (k, verb[0]), "key": k, "at": iso(), "why": (a.why or "").strip(),
                    "by": _by()})
    print("said %s: %s" % (verb, ", ".join(e["key"] for e in evs)))
    print(write(evs))
    return 0


def cmd_list(a):
    rows = entry_rows()
    if a.session:
        rows = [r for r in rows if r["entry"].get("session") == a.session]
    if a.released:
        rows = [r for r in rows if r["state"] == "RELEASED"]
    elif not a.all:
        rows = [r for r in rows if r["state"] in OPEN_STATES]
    if a.json:
        print(json.dumps(rows, indent=1, ensure_ascii=False, default=list))
        return 0
    if a.for_him:
        print("\n".join(for_him_lines(rows)))
        return 0
    if not rows:
        print("said: no %s entry (read %s, origin/main and the spool)" % ("released" if a.released else "open" if not a.all
                                                                          else "", REL))
        return 0
    for r in rows:
        print("\n".join(row_lines(r)))
    return 0


# ------------------------------------------------------------------ launch --said

def brief_block(keys):
    """-> (the block a brief starts with: each entry's words whole, with key and time, and the resolved keys).
    Raises SystemExit naming an unknown key: nothing is launched."""
    st = state_of_events(events())
    got = [resolve(k, st) for k in keys]
    out = ["## His words (captured by program, said.py; whole and word for word)", ""]
    for k in got:
        e = st[k]["entry"]
        out += ["%s, %s:" % (k, pacific(e.get("at"))), "<<<", e.get("words") or "", ">>>", ""]
    return "\n".join(out) + "\n", got


def bind_launch(keys, output, item):
    """After a launch that started: bind each key to the run's unit (read from the launch's output) and its item.
    -> the line to print."""
    units = sorted(set(re.findall(r"\b(rm-detached-[\w.-]+?)(?=[\s.,;:)]|$)", output or "")))
    targets = ["unit:" + u for u in units[:1]] + (["item:" + item] if item else [])
    if not targets:
        return "said: NOT BOUND: the launch printed no run unit and named no item; bind by hand: " + bind_command(keys[0])
    evs = [{"ev": "bind", "eid": "%s-b-%s" % (k, hashlib.sha1((iso() + repr(targets)).encode()).hexdigest()[:6]),
            "key": k, "at": iso(), "to": targets, "by": "detached_helper launch --said"} for k in keys]
    return "said: %s bound to %s; %s" % (", ".join(keys), ", ".join(targets), write(evs))


# ------------------------------------------------------------------ backfill from the audit page

ID_RE = re.compile(r"\b((?:RIMMANDRAKE|RIMMASTER)_[A-Z0-9_]+)\b")
OWED_STATE = re.compile(r"NOT DONE|WAITING|NOT RECORDED|PARTLY", re.I)     # the audit's states of an order not done
ORDER_KIND = re.compile(r"ORDER|RULING", re.I)
DAY_RE = re.compile(r"^##\s+(20\d\d-\d\d-\d\d)\s*$")
PST_OFFSET_S = 8 * 3600         # the audit's times are PST (UTC-8 in December)


def _cells(ln):
    return [c.strip() for c in ln.strip().strip("|").split("|")]


def audit_rows(text):
    """-> [{row, words, at, ids, state}] for each table row of the audit (design/RimMandrake/rulings_audit_2026-12-14.
    tables.md) whose kind is an order or ruling and whose state says not done, partly done, waiting or recorded nowhere.
    Tables with and without outer pipes are read by their header line (the one with 'his words' and 'state')."""
    out, day, hdr = [], "", None
    for ln in text.splitlines():
        m = DAY_RE.match(ln)
        if m:
            day, hdr = m.group(1), None
            continue
        if "|" not in ln:
            continue
        cells = _cells(ln)
        low = [c.lower() for c in cells]
        if any(c.startswith("his words") for c in low) and "state" in low:
            hdr = low
            continue
        if not hdr or len(cells) != len(hdr) or set("".join(cells)) <= set("-: "):
            continue
        d = dict(zip(hdr, cells))
        words = next((v for k, v in d.items() if k.startswith("his words")), "").strip().strip('"“”').strip()
        if not words or not ORDER_KIND.search(d.get("kind", "")) or not OWED_STATE.search(d.get("state", "")):
            continue
        tm = re.search(r"(\d{1,2}):(\d\d)", d.get("time pst", ""))
        at = ""
        if day and tm:
            at = iso((epoch(day + "T%02d:%s:00" % (int(tm.group(1)), tm.group(2))) or 0) + PST_OFFSET_S)
        out.append({"row": d.get("row", ""), "words": words, "at": at or (day + "T20:00:00Z" if day else iso()),
                    "ids": sorted(set(ID_RE.findall(ln))), "state": d.get("state", "")})
    return out


def cmd_backfill(a):
    try:
        with open(a.page, encoding="utf-8") as f:
            text = f.read()
    except OSError as e:
        print("said backfill: the page cannot be read (%s); nothing done" % e)
        return 3
    rows = audit_rows(text)
    have = {e.get("audit_row") for e in events() if e.get("ev") == "said" and e.get("audit_row")}
    lev, world = _ledger()
    evs, added = [], 0
    for r in rows:
        if r["row"] and r["row"] in have:
            print("have   %s  \"%s\"" % (r["row"], clip(r["words"], 90)))
            continue
        ev = entry_event(r["words"], "backfill:%s" % os.path.basename(a.page), r["at"], "backfill")
        ev["audit_row"], ev["audit_state"] = r["row"], r["state"]
        evs.append(ev)
        added += 1
        # bind only what is still open: an order the audit reads not done, bound to a closed item, would clear at once
        tgt = ["item:" + i for i in r["ids"] if i in world.items and world.items[i].state not in ("done", "dropped",
                                                                                                  "superseded")]
        if tgt:
            evs.append({"ev": "bind", "eid": ev["key"] + "-b-backfill", "key": ev["key"], "at": iso(), "to": tgt,
                        "by": "said backfill"})
        print("%s %s  \"%s\"  -> %s" % ("ADD" if a.apply else "would add", r["row"], clip(r["words"], 90),
                                         ", ".join(t[5:] for t in tgt) or "unbound"))
    if a.apply and evs:
        print(write(evs))
    print("said backfill: %d row(s) list an order or ruling not done, partly done, waiting or recorded nowhere; %d new "
          "entr%s %s" % (len(rows), added, "y" if added == 1 else "ies", "written" if a.apply else "(dry run; --apply writes)"))
    return 0


# ------------------------------------------------------------------ CLI

def cmd_switch(a):
    """`said switch` prints the switch; `said switch on|off --why "<reason>"` sets it (this host's control store)."""
    try:
        import control as C
        if a.state:
            C.set_said_binding(a.state == "on", a.why)
        print(C.said_binding_line(C.said_binding()))
        return 0
    except Exception as e:  # noqa: BLE001 - say it, exit 3 (could not look / act)
        print("said switch: the control store could not be read or written (%s: %s)" % (type(e).__name__, e))
        return 3


def build_parser():
    ap = argparse.ArgumentParser(prog="rimflow said", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list")
    s.add_argument("--all", action="store_true")
    s.add_argument("--released", action="store_true")
    s.add_argument("--for-him", action="store_true")
    s.add_argument("--session")
    s.add_argument("--json", action="store_true")
    s = sub.add_parser("bind")
    s.add_argument("key")
    s.add_argument("--to", action="append", help="an item or direct line id, or a run unit (rm-…); repeat for several")
    s.add_argument("--line", help="with no --to: the direct line's one line (default: from his words)")
    s.add_argument("--his-order", action="store_true", help="he asked for a ticket in that message")
    for verb in RELEASED:
        s = sub.add_parser(verb)
        s.add_argument("keys", nargs="+")
        s.add_argument("--why", default="")
    s = sub.add_parser("land")
    s.add_argument("--no-wait", action="store_true")
    s = sub.add_parser("backfill")
    s.add_argument("page")
    s.add_argument("--apply", action="store_true")
    sub.add_parser("hook-prompt")
    sub.add_parser("hook-stop")
    s = sub.add_parser("switch", help="the one switch of the binding of his words: no argument prints it")
    s.add_argument("state", nargs="?", choices=("on", "off"))
    s.add_argument("--why", default="")
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    if a.cmd == "list":
        return cmd_list(a)
    if a.cmd == "bind":
        return cmd_bind(a)
    if a.cmd in RELEASED:
        return cmd_release(a, a.cmd)
    if a.cmd == "land":
        line = land(wait=not a.no_wait)
        print(line)
        return 0 if "NOT LANDED" not in line else 4
    if a.cmd == "backfill":
        return cmd_backfill(a)
    if a.cmd == "hook-prompt":
        return prompt_hook_main()
    if a.cmd == "hook-stop":
        return stop_hook_main()
    if a.cmd == "switch":
        return cmd_switch(a)
    return 1


if __name__ == "__main__":
    sys.exit(main())
