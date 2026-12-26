#!/usr/bin/env python3
"""PreToolUse hook - in the Conductor window, the first line of the answer comes before the first tool call.

Item RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, part 6. His card answer of about
9:17 AM PST 2026-12-04: "Answer first, always". MEASURED 2026-12-05 on the Conductor transcript a8332525: the window's
first output came 4 to 8 s after his message, but it ran tool calls before any text (the ledger record of his words,
a commit, `./publish`, which took up to about 250 s), so most first lines came after 1 minute.

WHAT. When the Conductor window (AGENT_SEAT BENCH, no RM_ROLE_UNIT) calls a tool, and his newest message (typed, or
queued while a turn ran) has no assistant text after it in the transcript, the call is held back once (exit 2) with
the repair: write the first line now, then repeat the call. A second call for the same message passes, so the hook can
cost one round trip per message and never more. A card (AskUserQuestion) passes: it is itself an answer surface.
Machine input (a ring, a notification, a seat peer) is not his message (seat_restart._is_human_input).
Claude Code writes a message to the transcript when the whole message ends, but starts this hook as soon as the call
is complete. MEASURED 2026-12-26 on the Conductor transcript 34b008a2: 21 of 21 first calls were held, and each had
its answer line in the same message, not yet in the file. So the hook judges only when the call's own record
(`tool_use_id`) is in the file: the text before it is then there too. It waits up to WAIT_S for that record; with no
record it cannot know, and the call passes.
It reads only the last TAIL bytes of the transcript: a message of his further back is not this turn's. A transcript
that cannot be read, or a mark that cannot be written, lets the call through (this hook asks for a line of text; it
guards no harm that a refusal loop would be worth).
Page: design/specs/2026-12-05-conductor-finish/boundary_first_line.md.

    python3 .claude/hooks/selftest_first_line_before_tools.py
"""
import fcntl
import json
import os
import sys
import time

RIMFLOW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "RimMandrake", "rimflow")
sys.path.append(RIMFLOW)  # appended: shadows nothing

SEAT = "BENCH"
TAIL = 4 << 20       # bytes read from the end of the transcript: a turn's records since his message fit in it
# WAIT_S, measured 2026-12-26 (5 calls, claude 2.1.358): the record came 0.06 to 0.08 s after the hook's start for the
# last call of a message, and after 0.63 and 1.18 s for the earlier calls of a three-call message.
WAIT_S = 1.0  # budget: danger=a message that goes on with more calls holds this call until the message ends; evidence=an earlier call of a message waited 1.18 s for its record; longest=0.083s (one measured run 2026-12-26, a last call)
POLL_S = 0.05
UNREAD = object()    # the call's own message is not in the transcript yet: whether a line stands before it is unknown
PASS_TOOLS = ("AskUserQuestion",)


def is_conductor_window(env):
    return (env.get("AGENT_SEAT") or "").strip().upper() == SEAT and not (env.get("RM_ROLE_UNIT") or "").strip()


def _tail(path):
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        start = max(0, f.tell() - TAIL)
        f.seek(start)
        lines = f.read().split(b"\n")
    return lines[1:] if start else lines


def _is_text(r):
    c = (r.get("message") or {}).get("content")
    return isinstance(c, str) and bool(c.strip()) or isinstance(c, list) and any(
        isinstance(b, dict) and b.get("type") == "text" and (b.get("text") or "").strip() for b in c)


def _calls(r):
    c = (r.get("message") or {}).get("content")
    return [b.get("id") for b in c if isinstance(b, dict) and b.get("type") == "tool_use"] if isinstance(c, list) else []


def unanswered(path, peers, call):
    """-> the key of his newest message when no assistant text follows it in the tail, else None; UNREAD when no text
    follows it but the record of `call` (its tool_use id) does not either. Reads backwards from the end and stops at
    the first assistant text (answered) or message of his (not answered). Raises OSError."""
    import seat_restart as SR
    written = False
    for raw in reversed(_tail(path)):
        if not raw.strip():
            continue
        try:
            r = json.loads(raw)
        except ValueError:
            continue                    # a torn last line or a cut first line hides nothing else
        if not isinstance(r, dict) or r.get("isSidechain"):
            continue
        if r.get("type") == "assistant":
            if _is_text(r):
                return None
            written = written or call in _calls(r)
        u = SR._queued_as_user(r) or (r if r.get("type") == "user" else None)
        if u and SR._is_human_input(u, peers):
            return "%s|%s" % (r.get("uuid") or "", r.get("timestamp") or "") if written else UNREAD
    return None


def unanswered_when_written(path, peers, call):
    """unanswered(), asked again for up to WAIT_S while the call's own message is not in the transcript yet."""
    end = time.monotonic() + WAIT_S
    while True:
        key = unanswered(path, peers, call)
        if key is not UNREAD or time.monotonic() >= end:
            return key
        time.sleep(POLL_S)


def marks_path(session):
    d = os.environ.get("RM_FIRST_LINE_MARKS")
    if not d:
        sys.path.insert(0, os.path.expanduser("~/dev/Lodestar/bin/lib"))
        import agent_storage   # noqa: E402  - fails by name when the root is unset
        d = os.path.join(agent_storage.root(), "rimmandrake", "conductor", "first_line_marks")
    return os.path.join(d, "%s.json" % (session or "unknown"))


def held_before(session, key):
    """-> True when this message was already held once (the second call passes); else marks it and returns False.
    A mark that cannot be read or written reads as held before: the call passes."""
    p = marks_path(session)
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".lock", "a", encoding="utf-8") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                with open(p, encoding="utf-8") as f:
                    if json.load(f).get("key") == key:
                        return True
            except FileNotFoundError:
                pass
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"key": key}, f)
    except (OSError, ValueError):
        return True
    return False


MESSAGE = ("First line first (first_line_before_tools.py): his message has no answer text yet. Write the first line "
           "of your answer now, before any tool call: the answer, or what you know and what you check now. Record "
           "his words, commit and publish after that line. Then repeat this call; it passes. Measured 2026-12-05: "
           "tool calls before the first line (a ledger record, a commit, a publish) made 9 of 13 first lines late.")


class _Peers:
    """The seat peer names, loaded on first use: only a cross-session message needs them, and the load (a schedule
    read from the control store) took about 40 ms of a 100 ms call, measured 2026-12-16 (waste read 324)."""
    def __init__(self):
        self._names = None

    def _load(self):
        if self._names is None:
            try:
                import seat_restart as SR
                self._names = list(SR.peer_names())
            except Exception:  # noqa: BLE001 - the peer list is a refinement; his typed message is still read
                self._names = []
        return self._names

    def __iter__(self):
        return iter(self._load())

    def __bool__(self):
        return bool(self._load())


def verdict(payload, env):
    if not isinstance(payload, dict) or payload.get("tool_name") in PASS_TOOLS:
        return None
    if not is_conductor_window(env):
        return None
    path, call = payload.get("transcript_path"), payload.get("tool_use_id")
    if not path or not call:
        return None
    try:
        key = unanswered_when_written(path, _Peers(), call)
    except OSError:
        return None
    if key is None or key is UNREAD or held_before(payload.get("session_id"), key):
        return None
    return MESSAGE


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    try:
        out = verdict(payload, os.environ)
    except Exception as e:  # noqa: BLE001 - a nudge, never a stop: an error lets the call through, said
        sys.stderr.write("first_line_before_tools: not checked (%s)\n" % type(e).__name__)
        return 0
    if out:
        sys.stderr.write(out + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
