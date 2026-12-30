#!/usr/bin/env python3
"""seat_restart.py — a fresh Claude window per ticket: the seat asks, the Dispatcher restarts it (FOUNDRY_CONTEXT_BUILD_FRESH_PER_TICKET).

Why: a long-lived seat window (FOUNDRY) carries every ticket's context into the next — stale beliefs, "already ruled"
errors, compaction drift. The fix is ONE restart mechanism, shared with the Conductor's goodbye restart
(design/RimMandrake/conductor_briefing_2026-10-28.md Part B): the window is killed and relaunched as a NEW interactive
window with Remote Control on — never `claude -p`, never `--resume`, never /login.

Flow (state per seat in the Dispatcher's state.json, key "seat_restart"):
  request    the seat, at the end of its ticket's unit of work with no helper alive, runs
             `seat_restart.py request --seat FOUNDRY --ticket <ID> --reason closed --note "<3-5 lines>"`: the note goes
             to its seat log (read by the fresh window). While the window's context is under backstop_ctx_tokens it
             prints CONTEXT OK and writes NO request: the seat runs `rimflow next` and keeps going
             (FOUNDRY_IDLE_DIAGNOSE_CAP_STARVES_TRIAGE). Over it (or UNMEASURED, or --fresh) the request goes to
             <dispatcher state>/restart/<SEAT>.request.json.
             Refused while any helper of the window is alive. Backstop: the Dispatcher also starts one for a window that
             is idle, has no live helper, and whose context (last usage in its transcript) is past a threshold.
             A Conductor's reset switch (reset_mode.py) overrides these lines: hold stands them down up to its ceiling,
             ready restarts at the next ended turn at any size. Only a goodbye or a handoff outranks hold.
             Busy windows (backstop_busy): past backstop_ctx_tokens the seat is told once through its
             doorbell (restart_tell); past backstop_hard_tokens a restart goes pending whatever the window does, killed
             at the next ended turn with nothing held; no such boundary in backstop_hard_alarm_s alarms the Conductor
             (his log; routes program), and in backstop_hard_stuck_s raises restart:<seat>:hard_stuck for Operations.
  pending    grace (grace_s; FOUNDRY 20 s); cancelled by new HUMAN input in the window's transcript after the request
             (never by the Dispatcher's ring, a task notification or a seat's cross-session message: _is_human_input;
             a Conductor's goodbye restart cannot be cancelled by text at all: _goodbye),
             or by the window's session changing. No ring while pending (ring_hold, bounded). HELD (never killed) while: a helper is alive (a stale one also alarms), the bridge or
             driver lock is held by the seat or unreadable (a driver lock whose holder pid is outside the window's
             process tree - a detached run - does not hold: bridge_hold), the seat's last game event is transitional, PAUSE, or a
             doorbell ring is in flight, or the window's input box holds text that he did not send, cannot be read, or he
             typed there a moment ago (seat_draft.py; every source, a goodbye too). Not quiet (idle + last record an ended assistant turn, 30 s old) for 3 ticks
             -> failed: busy. The seat's own unpublished shard lines do not hold: the kill's re-check publishes them itself
             (publish_owed_shard); only a refused publish holds, naming its blocker and fix. A hold is seen: one Conductor-log
             line at the first, and held_tell_s after a HANDOFF READY or goodbye one alarm restart:<seat>:held (_held_tell).
  claimed    -> restart_kill: ~/.claude/sessions/<pid>.json must name the session and the seat's window name; then
             <state>/restart/<SEAT>.killed.json is written (the relaunch argv) and the pid gets SIGTERM, SIGKILL after
             10 s. The input box is read once more before that, and what it shows is saved for the next window's wake. Never fleet_stop, never pkill -f. Dry run: journalled, nothing killed.
  killed     the tile relaunches itself: the WT profile runs seat_loop.sh, which on Claude's exit calls `intile`, which
             claims the kill once and execs the relaunch argv (the profile's own LAUNCH line + a first prompt). No
             claim in 30 s -> fallback: machine.json's launch_fleet.ps1 narrowed to `-Seats <SEAT>` (a new tab; the old
             one is left at a shell). No window in 90 s more -> failed + alarm.
  relaunched a new session with the seat's name; verified once the doorbell is ARMED for that new session (the first
             prompt makes it end a turn), else failed + alarm after arm_s.
             A Conductor window has no doorbell: an ended first turn verifies it, or a question card open since the kill.
Process death (selftest_seat_restart_death.py; TLC: Utils/arena/formal/Handoff.tla, run_tlc.py d_* rows). The killed record is the persisted claim: state.json is
saved only when a tick ends, so a pending state with an armed record of the same restart whose window is dead reconciles
to killed; a restart that ends with the window alive disarms its record (restart_abort). A Conductor window that dies by
itself with his message unanswered is adopted (restart_orphan writes the record the kill would have written; `intile`
waits orphan_wait_s for it). A wake is read until a window has ENDED A TURN after it (`answered`): the tile may relaunch
up to MAX_CLAIMS times for an unanswered restart, and a window without the token reads it too.
Every step is journalled (dispatcher journal.jsonl); failures alarm and note the ticket. Off unless the schedule key
`seat_restart.enabled` is true (design/RimMandrake/dispatcher_golive_wave1.md, "Seat restart: enable steps").
"""
import effort as EF  # the one effort table (RIMMANDRAKE_PASS_EFFORT_ON_EVERY_LAUNCH_STEVEDESKTOP_RAN_MEDIUM)
import argparse
import collections
import contextlib
import datetime
import fcntl
import glob
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
import uuid
try:                                    # whole text, never a silent cut (RIMMANDRAKE_STORE_TEXT_WHOLE_NO_CUTS)
    from . import fulltext
except ImportError:
    import fulltext  # noqa: E402

# `--seat CONDUCTOR` names the Conductor's window, whose config key is BENCH (SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP).
SEAT_ALIAS = {"CONDUCTOR": "BENCH"}

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
HOME_REPO = REPO                # the clone this file lives in, whatever a test points REPO at (publish_shard's guard)
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, os.path.dirname(HERE), UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from account_stop_notice import hard_stop_reason
import session_match as SM  # noqa: E402
from settings_source import settings_path  # noqa: E402
import doorbell  # noqa: E402
import reset_mode as RM  # noqa: E402
import seat_draft as SD  # noqa: E402
from rmpaths import rm_str  # noqa: E402

DEFAULTS = {"grace_s": 120, "quiet_s": 30, "busy_ticks": 3, "verify_s": 90, "arm_s": 900, "intile_wait_s": 30,
            "intile_window_s": 90, "backstop_ctx_tokens": 110_000, "backstop_idle_s": 1800,
            "helper_stale_s": 1800, "game_hold_s": 3600, "cooldown_s": 1800,
            "hold_alarm_s": 3600, "request_max_age_s": 3600, "claimed_max_s": 300,
            "fence_s": 1020, "ring_hold_s": 600, "orphan_wait_s": 180,
            "kind": "doorbell", "backstop_human_idle_s": 0, "goodbye_quiet_s": 0,
            # SEAT_CONTEXT_BACKSTOP_BUILD_BUSY_WINDOWS_TOO: off unless a seat keys them (_busy_on)
            "backstop_busy": False, "backstop_hard_tokens": 0, "backstop_hard_alarm_s": 3600,
            # RELAPSE_SEATS_FIX_DIED_TWICE: hard_no_boundary is the Conductor log's; this long over hard is Operations'
            "backstop_hard_stuck_s": 14400,
            # RESTART_NOW_BUILD_WINDOW_SAYS_READY: `request --now` vouches for its boundary, so a short ended-turn
            # check stands in for grace + quiet_s; now_hold_s bounds how long rm-restart-now ticks before the timer
            "now_quiet_s": 3, "now_hold_s": 240,
            # CONDUCTOR_RESET_FIX_KILLED_MID_READ: the ceiling of `hold` (_hold_stands)
            "hold_ceiling_tokens": 400_000, "hold_max_s": 14400,
            # RIMMANDRAKE_PUBLISH_HELD_RESTART_LEDGER_LINE_SILENT_TWO_HOURS: a handoff or goodbye held this long alarms
            # the Conductor log once (restart:<seat>:held); any other restart at hold_alarm_s
            "held_tell_s": 600,
            # RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_THREE_TO_SEVEN_AND_SOFT_RESTART (his card, about 9:17 AM PST
            # 2026-12-04: "Soft restart at a quiet moment"): over backstop_quiet_tokens, a window whose turn ended
            # backstop_quiet_idle_s ago with his last message answered restarts without backstop_human_idle_s; 0 = off
            "backstop_quiet_tokens": 0, "backstop_quiet_idle_s": 600,
            # RIMMANDRAKE_HOLD_SEAT_RESTART_WHILE_HE_HAS_UNSENT_TEXT: seat_draft.py names the danger of each
            "draft_typed_s": SD.TYPED_S, "draft_hold_max_s": SD.HOLD_MAX_S}
# budget: danger=a live helper reads as dead at a restart; ends no work: the floor of a reading's age
HELPER_STALE_FLOOR_S = 1200
ACTIVE = ("pending", "claimed", "killed", "relaunched")
OWNS = ("claimed", "killed", "relaunched")      # pending leaves ring/recover running (review2: no recovery deadlock)
TRANSITIONAL = ("DEPLOYING", "LOADING", "GOING_DOWN")
DOES = ("restart_request", "restart_kill", "restart_fallback", "restart_orphan", "restart_abort", "restart_tell")
# budget: danger=a restart is reclaimed beside a launch; ends no work: the reclaim waits
FALLBACK_GRACE_S = 200                          # past run_fallback's own 180 s timeout: no reclaim beside a launch
TELL_RETRY_S = 300
# budget: danger=two rings in one tick; ends no work: the ring waits a tick
TELL_RING_HOLD_S = 60                           # under a tick: the doorbell polls every 3 s, so one tick clears it
MAX_CLAIMS = 3                                  # tile relaunches of one restart, the first included
BOUNDED = "{clone}/src/RimMandrake/Utils/claude_bounded.sh"
MACHINE = os.path.expanduser("~/.claude-accounts/machine.json")
PROMPT = ("[RimFlow seat restart] You are a FRESH {seat} window: the last one was restarted "
          "({why}). Run `python3 src/RimMandrake/rimflow/seat_restart.py wake --seat {seat}{gen}`, read what it prints, "
          "then end your turn: the Dispatcher hands you your next ticket through the doorbell.")
# kind "conductor" (CONDUCTOR_GOODBYE_DESIGN_FRESH_EACH_TIME): the BENCH window is the owner's Conductor. It has no
# doorbell (doorbell.py is FOUNDRY's Stop hook only) and no ticket to wait for. The fresh window reads the wake once,
# answers a message of his that has no answer, else writes one line and ends the turn: it writes no status report
# (the owner's card of 2026-12-04, item RIMMANDRAKE_REWRITE_CONDUCTOR_IDENTITY_AND_SPLIT_ROLE_FILE_INTO_CARDS). {seat}
# stays a field of the template (relaunch_argv fills it) though the text names the window CONDUCTOR.
CONDUCTOR_PROMPT = ("[RimFlow seat restart] You are a FRESH Conductor window, seat {seat}: the last one closed out "
                    "({why}) and the Dispatcher restarted it; nobody typed this. Run `python3 "
                    "src/RimMandrake/rimflow/seat_restart.py wake --seat CONDUCTOR{gen}` once and read what it prints. "
                    "If it shows a message of the owner with no answer, answer that message first. Next, act on any "
                    "Conductor log lines it prints. If it shows none of either, write one line and end the turn. "
                    "Write no status report.")
CONDUCTOR_STOP_PROMPT = CONDUCTOR_PROMPT.replace(
    "the last one closed out ({why}) and the Dispatcher restarted it", "the prior window was stopped ({why})")
PROMPTS = {"doorbell": PROMPT, "conductor": CONDUCTOR_PROMPT, "conductor_stop": CONDUCTOR_STOP_PROMPT}
# The first prompt of a fleet launch (install_wt_seat_profiles) lands as typed too, and nobody typed it either (8 such
# records were read as his in 64 windows, review of 2026-12-04 Part E). The installer holds those texts.
import install_wt_seat_profiles as _W  # noqa: E402
FIRST_PROMPTS = list(PROMPTS.values()) + list(_W.WAKE_PROMPT.values()) + [_W.RESTART_WAKE_PROMPT]
# The whole text of a first prompt, built from the templates so it cannot drift; a person quoting one among his own words
# does not match. Claude Code stamps an argv prompt exactly as it stamps typing, so structure cannot tell them apart.
# The Windows Terminal profiles are installed from the template once, so a profile installed before the template changed
# still carries the older text (MEASURED 2026-12-14: the installed BENCH profile lacks "Next, act on any Conductor log
# lines it prints", and its first prompts of 12-13 10:04 AM and 12-14 10:16 AM read as his words). These texts stay matched
# until the profiles are refreshed (`python3 src/RimMandrake/Utils/install_wt_seat_profiles.py`) and as long after as a
# window launched from an old profile can run. Boundary: design/specs/2026-12-14-list-open-direct-lines/boundary.md.
LEGACY_FIRST_PROMPTS = [
    "wake. Fresh CONDUCTOR window from a fleet launch, boot or account switch: nobody typed this. Run python3 "
    "src/RimMandrake/rimflow/seat_restart.py wake --seat CONDUCTOR once and read what it prints. If it shows a message "
    "of the owner with no answer, answer that message first. If it shows none, write one line and end the turn. "
    "Write no status report.",
]
RESTART_PROMPT_RE = re.compile("|".join(re.escape(x) for x in LEGACY_FIRST_PROMPTS) + "|" + "|".join(
    ".*?".join(re.escape(x) for x in re.split(r"\{(?:seat|why|gen)\}", t)) for t in FIRST_PROMPTS), re.S)
TELL = ("[RimFlow context] This window is at {ctx} tokens, over the {soft} line (backstop_ctx_tokens). Reach a stopping "
        "point, write your handoff, commit by explicit path, then run `python3 src/RimMandrake/rimflow/seat_restart.py "
        "request --seat {seat} --ticket <ticket> --fresh --note \"<3-5 lines: what is done, what is open>\"` and end your "
        "turn. Do not take another ticket first. You are told this once. At {hard} tokens the Dispatcher restarts this "
        "window itself at the next ended turn with nothing held, and the fresh window gets only what is on disk and a "
        "digest of this transcript.")


# ---------------------------------------------------------------------------------------------------------------------
# config and paths

def config(sch):
    """-> {seat: cfg with defaults} for the seats seat_restart covers; {} while the key is off."""
    sr = sch.get("seat_restart") or {}
    if sr.get("enabled") is not True:
        return {}
    out = {}
    for seat, c in sorted((sr.get("seats") or {}).items()):
        if not isinstance(c, dict) or c.get("enabled") is False:
            continue
        base = dict((sch.get("seats") or {}).get(seat) or {})
        cfg = dict(DEFAULTS)
        cfg.update({k: v for k, v in sr.items() if k in DEFAULTS})
        cfg.update({k: base[k] for k in ("session_name", "session_aliases", "clone", "model") if k in base})
        cfg.update(c)
        cfg.setdefault("session_name", "AGENT " + seat)
        # a tile may never claim a relaunch decide() has already given up on (review3 #3)
        cfg["intile_window_s"] = min(cfg["intile_window_s"], cfg["intile_wait_s"] + cfg["verify_s"])
        # silence retires a helper only past the 600 s subagent watchdog and a 600 s tool call: a typo of 300 would
        # read a helper in one long command as dead and let the kill through (GPT review 2026-11-01 #1)
        cfg["helper_stale_s"] = max(cfg["helper_stale_s"], HELPER_STALE_FLOOR_S)
        out[seat] = cfg
    return out


def restart_dir(root=None):
    return os.path.join(root or doorbell.state_dir(), "restart")


def request_path(seat, root=None):
    return os.path.join(restart_dir(root), "%s.request.json" % seat)


def now_dir():
    """The `--now` stamps rm-restart-now.path watches. Linux-native on purpose: MEASURED 2026-11-02, a systemd path unit
    on drvfs (/mnt/d) never fired in 3 s while one on ext4 fired in 37 ms, so it cannot live beside the request."""
    return os.environ.get("RM_RESTART_NOW_DIR") or os.path.expanduser("~/rm/restart-now")


def now_stamp_path(seat):
    return os.path.join(now_dir(), seat)


def refused_path(seat, root=None):
    return os.path.join(restart_dir(root), "%s.refused.json" % seat)


def killed_path(seat, root=None):
    return os.path.join(restart_dir(root), "%s.killed.json" % seat)


def intile_path(seat, killed_at, root=None):
    return os.path.join(restart_dir(root), "%s.intile.%d.json" % (seat, int(killed_at)))


def seat_log_path(seat, cfg=None):
    if cfg and cfg.get("seat_log"):
        return cfg["seat_log"]
    return os.path.join(os.environ.get("RM_SEAT_LOG_DIR") or rm_str("seat_log"), "%s.md" % seat)


def intile_claims(seat, killed_at, root=None):
    """-> the claim markers of one kill, oldest first: the O_EXCL marker, then one per re-claim."""
    first = intile_path(seat, killed_at, root)
    more = glob.glob(first[:-len(".json")] + ".*.json")
    return ([first] if os.path.exists(first) else []) + sorted(more, key=lambda f: int(f.split(".")[-2]))


def _write_json(path, data):
    if os.path.abspath(path).startswith(os.path.join(doorbell.DEFAULT_STATE, "")):
        import test_process      # on 2026-12-29 a selftest's wake named itself the reader in the live killed record
        test_process.refuse("write the live restart state " + path, "set RM_DISPATCHER_STATE to a temporary folder")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def _ts(s):
    """ISO (with or without milliseconds, Z or offset) -> epoch, or None."""
    if not isinstance(s, str) or not s:
        return None
    try:
        d = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d.timestamp()


# ---------------------------------------------------------------------------------------------------------------------
# readers: transcript, helpers, session file, bridge, game

def claude_home():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")


def session_file(pid):
    """~/.claude/sessions/<pid>.json (pid, sessionId, cwd, name, status...) or None."""
    try:
        return _read_json(os.path.join(claude_home(), "sessions", "%d.json" % int(pid)))
    except (TypeError, ValueError):
        return None


def transcript_path(cwd, session_id):
    return os.path.join(claude_home(), "projects", re.sub(r"[^A-Za-z0-9]", "-", cwd), "%s.jsonl" % session_id)


def transcript_for(sess, cfg):
    sf = session_file(sess.get("pid")) or {}
    cwd = sess.get("cwd") or sf.get("cwd") or cfg.get("clone")
    sid = sess.get("sessionId") or sf.get("sessionId")
    return transcript_path(cwd, sid) if cwd and sid else None


class Malformed(ValueError):
    """A transcript line that is not one whole JSON record, or a record still being written at EOF (no newline). Every
    reader fails CLOSED on it (blind review 2 2026-10-29 P0-2: skipping it read an interrupted write as "nothing new").
    MEASURED 2026-10-29: 0 malformed lines in 2597 transcripts on SteveDesktop, 1 file without a final newline."""


class Torn(Malformed):
    """The last record at EOF has no newline yet: a write in progress (a hold, not proof of anything)."""


def _parse_line(raw):
    """-> the dict on one complete transcript line, None for a blank line; Malformed for anything else."""
    if not raw.strip():
        return None
    try:
        r = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise Malformed("undecodable transcript line (%d bytes)" % len(raw))
    if not isinstance(r, dict):
        raise Malformed("transcript line is not a record")
    return r


def _tail_records(path, nbytes, info=None):
    """-> the records in the last nbytes of path. Raises Malformed on a bad line or a torn last record (callers turn it
    into UNMEASURED; OSError likewise). info, a dict, gets "end": the byte offset just past the last byte parsed (the
    file may have grown after the seek; this is where THIS read stopped)."""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        start = max(0, size - nbytes)
        f.seek(start)
        data = f.read()
    if info is not None:
        info["end"] = start + len(data)
    lines = data.split(b"\n")
    if lines and lines[-1].strip():
        raise Torn("torn last record (no newline at EOF)")
    if size > nbytes:
        lines = lines[1:]           # the first line of a tail is a fragment
    out = []
    for raw in lines:
        r = _parse_line(raw)
        if r is not None:
            out.append(r)
    return out


def _is_input(rec):
    """A user record that is real input (a typed or delivered prompt), not a tool result or a meta line."""
    if rec.get("isMeta") or rec.get("isCompactSummary"):
        return False
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, str):
        return bool(content.strip())
    if isinstance(content, list):
        kinds = {b.get("type") for b in content if isinstance(b, dict)}
        return "tool_result" not in kinds and bool(kinds & {"text", "image"})
    return False


# Input no person typed. MEASURED 2026-10-29 over every transcript on SteveDesktop: a Dispatcher ring arrives as a
# Stop-hook task-notification (origin.kind task-notification, promptSource system) — the one that cancelled the dry
# restart at 04:27:29Z; a helper's or background task's end the same; a peer message as origin.kind "peer" with the
# sender's session name; `claude -p` prompts as promptSource sdk; scheduled prompts as turnOrigin scheduled.
MACHINE_ORIGINS = ("task-notification",)
MACHINE_SOURCES = ("system", "sdk")
MACHINE_TURNS = ("task_notification", "scheduled", "system", "sdk")
HUMAN_ORIGINS = ("human",)
HUMAN_TURNS = ("human",)
HUMAN_SOURCES = ("typed", "queued")
MACHINE_MARKERS = ("[RimFlow ", "<task-notification>", "[Cross-session idle notice]")
RING_MARK = "a program, not a person"
MACHINE_PEER = "RIMFLOW DISPATCHER"      # = login_watch.POKE_SENDER (login_watch imports this module, not the reverse)
_FROM_NAME = re.compile(r'<cross-session-message\b[^>]*\bfrom-name="([^"]*)"')


def _text(rec):
    c = (rec.get("message") or {}).get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(b.get("text") or "" for b in c if isinstance(b, dict) and b.get("type") == "text")
    return ""


def peer_names(sch=None):
    """-> every session name of every scheduled seat (CONDUCTOR, AGENT BENCH, AGENT FOUNDRY, ...): a cross-session
    message from one of them is a seat talking, not the owner. A peer of any other name (OWNER: broadcast.py stamps it
    for the owner's `./game` messages) still counts as his input."""
    if sch is None:
        sch = _schedule()
    out = []
    for seat in sorted((sch.get("seats") or {})):
        for n in SM.seat_names(seat, sch):
            if n not in out:
                out.append(n)
    return out


def _is_human_input(rec, peers):
    """Real input (_is_input) that a person typed or delivered — never the Dispatcher's ring, a task notification, a
    [RimFlow] prompt, a `claude -p`/scheduled prompt, or a cross-session message from a seat named in peers or from a
    launched run (said.from_launched_run)."""
    if not _is_input(rec):
        return False
    o = rec.get("origin") if isinstance(rec.get("origin"), dict) else {}
    text = _text(rec).lstrip()
    if o.get("kind") == "peer" or rec.get("turnOrigin") == "peer":
        m = _FROM_NAME.search(text)
        name = o.get("name") or (m.group(1) if m else None)
        import said                     # here: said imports this module
        if said.from_launched_run(text):
            return False
        # login_watch's poke of a stranded window (login_watch.POKE_SENDER) is the Dispatcher, not a person
        return not (name and SM.name_matches(name, list(peers or []) + [MACHINE_PEER]))
    if o.get("kind") in MACHINE_ORIGINS or rec.get("promptSource") in MACHINE_SOURCES \
            or rec.get("turnOrigin") in MACHINE_TURNS:
        return False
    # MEASURED 2026-11-01 over 281 seat transcripts: a relaunch's first prompt (relaunch_argv) lands as promptSource typed,
    # origin human, turnOrigin human; nobody typed it. Counted human, a fresh window read as "a human is here" for its
    # first limit, the bring-back's fresh deadline left it alone instead of raising, and his 45-min chat clock restarted.
    if RESTART_PROMPT_RE.fullmatch(text.rstrip()):
        return False
    # Structure over text (SEAT_RESTART_FIX_HUMAN_INPUT_MARKERS, Codex review 2026-10-29 P1 2): a record Claude Code
    # stamped as typed/queued by a person is human whatever it quotes (the owner may paste a ring or ask about "a
    # program, not a person"). MEASURED 2026-10-29 over every bench/foundry transcript: 1590 origin.kind human records,
    # none carrying a machine marker; every ring arrived as a task-notification or an sdk prompt.
    if o.get("kind") in HUMAN_ORIGINS or rec.get("turnOrigin") in HUMAN_TURNS \
            or rec.get("promptSource") in HUMAN_SOURCES:
        return True
    if text.startswith(MACHINE_MARKERS) or RING_MARK in text[:200]:   # fallback: a record with no origin fields; cut-ok: a search window
        return False
    return True


def _text_record(text):
    """An input of which only the text is known (a hook's prompt, a queue entry) as a user record for _is_human_input.
    MEASURED 2026-11-01: an enqueue carries no origin (keys content/operation/sessionId/timestamp/type, 117 of 1887
    cross-session wrappers): a wrapper is judged as a peer's, by its from-name (GPT round 4)."""
    text = text or ""
    return dict({"type": "user", "message": {"role": "user", "content": text}},
                **({"origin": {"kind": "peer"}} if text.lstrip().startswith("<cross-session-message") else {}))


def is_his_prompt(text, peers=()):
    """Is the prompt that a UserPromptSubmit hook was handed a message of his? The same rule as every transcript reader
    (_is_human_input), on the text alone. A prompt with no text is his: an image he sent; no program sends an empty one."""
    return not (text or "").strip() or _is_human_input(_text_record(text), peers)


def _queued_as_user(rec):
    """A message he typed WHILE a turn ran is delivered into that turn and lands in the transcript ONLY as
    {type: attachment, attachment: {type: queued_command, commandMode: prompt, origin: {kind: human}, prompt}}, no user
    record. MEASURED 2026-10-29 over every ~/.claude/projects transcript: 444 such prompts, 440 never echoed as a user
    record (task notifications use commandMode task-notification). -> a user-shaped record for _is_human_input, or None.
    Without this a "wait" typed during the goodbye close-out was invisible to every cancel check."""
    a = rec.get("attachment") if rec.get("type") == "attachment" else None
    if not isinstance(a, dict) or a.get("type") != "queued_command" or a.get("commandMode") != "prompt":
        return None
    pr = a.get("prompt")
    content = pr if isinstance(pr, (str, list)) else ""
    out = {"type": "user", "timestamp": rec.get("timestamp") or a.get("timestamp"), "uuid": rec.get("uuid"),
           "isSidechain": rec.get("isSidechain"), "message": {"role": "user", "content": content},
           "queued_command": True}
    if isinstance(a.get("origin"), dict):
        out["origin"] = a["origin"]
    return out


STRANDING_ERRORS = ("authentication_failed", "rate_limit", "server_error")    # measured in transcripts, 10-2026


def api_ended(rec):
    """-> the error of a turn that ended on an API error (its record stops on stop_sequence), else None: over, but the
    Stop hook never ran, so no ring reaches that window."""
    if (rec and rec.get("type") == "assistant" and rec.get("isApiErrorMessage") and rec.get("error") in STRANDING_ERRORS
            and (rec.get("message") or {}).get("stop_reason") == "stop_sequence"):
        return rec["error"]
    return None


def killable_turn(tx):
    """The kill fences only: a turn that ended, or one an API error ended. A window on an API error is quiet and
    login_watch restarts it, but it is NOT an ended turn: the fresh-window proof and the backstop stay on last_kind,
    so a window that dies on the error is never verified good (LOGIN_LOSS_FIX_DEAD_SIGNALS)."""
    return tx.get("last_kind") == "assistant_end" or bool(tx.get("api_end"))


def _assistant_kind(rec):
    sr = (rec.get("message") or {}).get("stop_reason")
    return "assistant_end" if sr == "end_turn" else "assistant_tool" if sr == "tool_use" else "assistant_other"


def _tool_name(rec):
    c = (rec.get("message") or {}).get("content")
    names = [x.get("name") for x in c if isinstance(x, dict) and x.get("type") == "tool_use"] if isinstance(c, list) else []
    return names[-1] if names else None


def tx_summary(path, tail_bytes=4 << 20, peers=None):
    """-> {last_kind, last_at, last_user_at, ctx_tokens, open_tool} from the main transcript's tail, or None (unreadable).
    last_kind: assistant_end (turn ended) | assistant_tool | assistant_other | user. ctx_tokens: the last assistant
    record's input + cache read + cache creation tokens (what the next call re-sends). A record with a zero total is
    an API error's synthetic reply, not a size: the last true reading stands. A compact_boundary ends the old reading:
    None until the next call, so a size the window no longer has can start nothing. last_user_at: the last HUMAN input
    only (_is_human_input; peers default to every scheduled seat's names) — that is what cancels a restart. open_tool:
    the tool the last record asked for, None once its result is in. size: the byte offset where this read ended, so a
    restart this reading starts can bind its cursor to the very bytes it judged (_snapshot_cursor). end_at: the time of
    the last ended turn (end_turn) in the tail, whatever came after it: a first turn he answers within a tick is still
    an ended turn (OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY)."""
    info = {}
    try:
        recs = _tail_records(path, tail_bytes, info)
    except (OSError, Malformed):          # fail closed: an unreadable or torn tail is no reading at all
        return None
    if peers is None:
        sch, bad = _read_schedule()
        if bad:
            return None
        peers = peer_names(sch)
    s = {"last_kind": None, "last_at": None, "last_user_at": None, "ctx_tokens": None, "open_tool": None,
         "size": info.get("end"), "end_at": None}
    for r in recs:
        q = _queued_as_user(r)
        if q is not None:                # typed mid-turn: counts as his input, does not change the turn's state
            if not q.get("isSidechain") and _is_human_input(q, peers):
                s["last_user_at"] = _ts(q.get("timestamp"))
            continue
        t = r.get("type")
        if t == "system" and r.get("subtype") == "compact_boundary" and not r.get("isSidechain"):
            s["ctx_tokens"] = None
            continue
        if t not in ("user", "assistant") or r.get("isSidechain"):
            continue
        at = _ts(r.get("timestamp"))
        if t == "assistant":
            s["last_kind"] = _assistant_kind(r)
            if s["last_kind"] == "assistant_end":
                s["end_at"] = at
            s["api_end"] = api_ended(r)
            s["open_tool"] = _tool_name(r)
            u = (r.get("message") or {}).get("usage") or {}
            size = sum(int(u.get(k) or 0) for k in (
                "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            if size:
                s["ctx_tokens"] = size
        else:
            s["last_kind"] = "user"
            s["api_end"] = None
            s["open_tool"] = None
            if _is_human_input(r, peers):
                s["last_user_at"] = at
        s["last_at"] = at
    return s if s["last_kind"] else None


def _lines_from(path, offset):
    """Yield (record dict, end byte offset) for EVERY record from offset to EOF, any type: a full streaming read with
    no tail cap (review 1 P0-2). Raises Malformed on a bad line or a torn last record (review 2 P0-2), OSError as is."""
    with open(path, "rb") as f:
        f.seek(offset)
        pos = offset
        for raw in f:
            pos += len(raw)
            if not raw.endswith(b"\n"):
                raise Torn("torn last record at byte %d (no newline at EOF)" % (pos - len(raw)))
            r = _parse_line(raw)
            if r is not None:
                yield r, pos


def scan_records(path, offset=0):
    """Yield (record, end byte offset) for every main-chain user/assistant record (a queued_command prompt as a user
    record, _queued_as_user) from offset to EOF. Fails closed: raises Malformed (see _lines_from)."""
    for r, pos in _lines_from(path, offset):
        r = _queued_as_user(r) or r
        if r.get("type") in ("user", "assistant") and not r.get("isSidechain"):
            yield r, pos


def _is_any_input(raw, rec):
    """Input of ANY origin (his, a ring, a task notification, a peer): a user input record, a queued_command attachment
    of any mode, or a queue-operation enqueue. MEASURED 2026-10-29 over the bench transcripts: Claude Code writes the
    queue-operation enqueue (4569 of them) when a prompt is SUBMITTED, before its user record, so it is the earliest
    trace of a submit."""
    if raw.get("isSidechain"):
        return False
    if raw.get("type") == "queue-operation":
        return raw.get("operation") == "enqueue"
    if raw.get("type") == "attachment":
        return (raw.get("attachment") or {}).get("type") == "queued_command"
    return rec.get("type") == "user" and _is_input(rec)


def cursor_scan(path, offset, peers=None):
    """-> what the transcript holds from byte `offset` to EOF, read in full:
    {human: [his input records], inputs: [records of ANY input], last_at: newest record timestamp or None, size,
     malformed: None or why (a complete line that is not a record), torn: None or why (the last record has no newline
     yet)} — both fail CLOSED (cursor_verdict: malformed cancels, torn holds)
    or None (UNMEASURED: no path or cursor, unreadable, or the file is now shorter than the cursor).
    No timestamp filter (blind review 2 P0-3): every record after the cursor counts, whatever its clock says."""
    if not path or offset is None:
        return None
    out = {"human": [], "inputs": [], "last_at": None, "size": None, "malformed": None, "torn": None}
    try:
        out["size"] = os.path.getsize(path)
        if out["size"] < offset:
            return None
        if peers is None:
            sch, bad = _read_schedule()
            if bad:
                return None
            peers = peer_names(sch)
        for raw, _ in _lines_from(path, offset):
            at = _ts(raw.get("timestamp")) if raw.get("timestamp") else None
            if at is not None and (out["last_at"] is None or at > out["last_at"]):
                out["last_at"] = at
            r = _queued_as_user(raw) or raw
            if _is_any_input(raw, r):
                out["inputs"].append(r)
            if r.get("type") == "user" and not r.get("isSidechain") and _is_human_input(r, peers):
                out["human"].append(r)
    except Torn as e:
        out["torn"] = str(e)
    except Malformed as e:
        out["malformed"] = str(e)
    except OSError:
        return None
    return out


def unanswered(path, offset, peers=None):
    """-> his inputs from byte offset that no ended assistant turn follows ([] = the window owes him nothing), or None
    (UNMEASURED: no cursor, unreadable, shorter than the cursor, or a malformed/torn record)."""
    if not path or offset is None:
        return None
    owed = []
    try:
        if os.path.getsize(path) < offset:
            return None
        if peers is None:
            sch, bad = _read_schedule()
            if bad:
                return None
            peers = peer_names(sch)
        for r, _ in scan_records(path, offset):
            if r.get("type") == "user" and _is_human_input(r, peers):
                owed.append(r)
            elif r.get("type") == "assistant" and _assistant_kind(r) == "assistant_end":
                owed = []
    except (Malformed, OSError):
        return None
    return owed + undelivered(path, peers)


def undelivered(path, peers=None, notices=False):
    """-> his prompts (notices: the program notices) that were submitted and never delivered, as user records: a queue-operation enqueue no dequeue or
    remove followed (MEASURED 2026-10-31: 156 enqueues, 128 dequeues, 28 removes). From byte 0, whatever the cursor: a
    prompt queued behind the goodbye sits before it. Reads up to a bad line: the caller's own scan says UNMEASURED."""
    queued = []
    try:
        for raw, _ in _lines_from(path, 0):
            if raw.get("type") != "queue-operation":
                continue
            if raw.get("operation") == "enqueue":
                queued.append(raw)
            elif queued:                 # dequeue or remove: by id, else by content, else the oldest (FIFO)
                del queued[_queue_match(queued, raw)]
    except (Malformed, OSError):
        pass
    recs = [dict(_text_record(str(q.get("content") or "")), timestamp=q.get("timestamp"), uuid=q.get("commandUuid"))
            for q in queued]
    if peers is None:
        peers = peer_names()
    return [r for r in recs if (_notice_as_user(r, peers) if notices else _is_human_input(r, peers))]


def _queue_match(queued, raw):
    """-> the index of the enqueue a dequeue/remove ends. Claude Code writes an enqueue with commandUuid None and a
    remove WITH one (MEASURED 2026-11-05, a5d80dfe: 27 enqueues uuid None, 16 dequeues uuid None, 11 removes with uuid
    and content), so pairing by id alone left every removed (delivered) prompt open and the wake replayed messages the
    old window had answered (SEAT_WAKE_FIX_ANSWERED_MESSAGES_REPLAYED)."""
    cid = raw.get("commandUuid")
    if cid is not None:
        for i, q in enumerate(queued):
            if q.get("commandUuid") == cid:
                return i
    body = raw.get("content")
    if body is not None:
        for i, q in enumerate(queued):
            if q.get("commandUuid") is None and q.get("content") == body:
                return i
    for i, q in enumerate(queued):       # an enqueue that carries an id waits for its own id
        if q.get("commandUuid") is None:
            return i
    return 0


def queue_depth(path):
    """-> how many inputs wait in the window's queue now: enqueues less dequeues and removes, whoever sent them and
    whatever their ids. undelivered() keeps his prompts only, and pairs by commandUuid for wake recovery; an id pair can
    stay open for ever (MEASURED 2026-10-31: 171 enqueues, 171 dequeues, commandUuid None, 26 unmatched), so it must not
    hold a kill. Of 2319 transcripts 8 end above zero: such a window holds and alarms, it is never killed."""
    depth = 0
    try:
        for raw, _ in _lines_from(path, 0):
            if raw.get("type") == "queue-operation":
                depth = depth + 1 if raw.get("operation") == "enqueue" else max(0, depth - 1)
    except FileNotFoundError:
        return 0                         # no transcript, no queue. Anything else unreadable raises: UNMEASURED holds
    return depth


def answered(rec):
    """Has a window dealt with this restart's wake? Yes when the transcript of the window that last read it holds an
    ended turn after that read and owes nothing since. A wake from before woken_by existed counts as answered, and so
    does a wake with nothing to read by a window that cannot be named. Otherwise a window that cannot be named, or a
    transcript that cannot be read, has not answered."""
    if not rec.get("woken_at"):
        return False
    path = rec.get("woken_tx")
    if "woken_by" not in rec or (rec.get("owed") == 0 and not path):
        return True
    if not path:
        return False
    return unanswered(path, 0) == [] and _turn_ended_since(path, rec["woken_at"])


def _turn_ended_since(path, at):
    try:
        return any(r.get("type") == "assistant" and _assistant_kind(r) == "assistant_end"
                   and (_ts(r.get("timestamp")) or 0) >= at for r, _ in scan_records(path))
    except (Malformed, OSError):
        return False


def _msg_key(r):
    """One owner message across transcripts and recoveries."""
    return r.get("uuid") or "%s|%s" % (r.get("timestamp"), _text(r)[:200])  # cut-ok: a dedup key


def recovered_done(rec):
    """-> the keys of messages a wake has already recovered and a window ended a turn on. A later message to that window
    must not bring them back when the next window recovers (Codex review at 96e854cc, goodbye #2)."""
    done = set(rec.get("acked") or [])
    if rec.get("shown") and rec.get("woken_at") and rec.get("woken_tx") \
            and _turn_ended_since(rec["woken_tx"], rec["woken_at"]):
        done |= set(rec["shown"])
    return done


def human_since_offset(path, offset, peers=None):
    """-> every HUMAN input record from byte offset to EOF (no timestamp filter, review 2 P0-3), [] when there is none,
    or None (UNMEASURED: no path, unreadable, shorter than the cursor, or a malformed/torn record)."""
    sc = cursor_scan(path, offset, peers)
    if sc is None or sc["malformed"] or sc["torn"]:
        return None
    return sc["human"]


def last_human(path, peers=None):
    """-> (ts, record, end byte offset, file size) of the LAST human input in the whole transcript, (None, None, None,
    size) when he never typed, or None (unreadable or malformed: fail closed)."""
    best = (None, None, None)
    try:
        size = os.path.getsize(path)
        if peers is None:
            sch, bad = _read_schedule()
            if bad:
                return None
            peers = peer_names(sch)
        for r, end in scan_records(path, 0):
            if r.get("type") == "user" and _is_human_input(r, peers):
                best = (_ts(r.get("timestamp")), r, end)
    except (OSError, Malformed):
        return None
    return best + (size,)


def _notice_as_user(rec, peers):
    """An input a program sent the window (a run's end, a Monitor event, Stop hook feedback, a seat's message) as a user
    record, else None. One that came while a turn ran is only a queued_command attachment (commandMode
    task-notification). A window's own first prompt is no notice."""
    r = _queued_as_user(rec)
    a = rec.get("attachment") if rec.get("type") == "attachment" else None
    if r is None and isinstance(a, dict) and a.get("type") == "queued_command":
        body = a.get("prompt")
        r = {"type": "user", "timestamp": rec.get("timestamp"), "uuid": rec.get("uuid"),
             "isSidechain": rec.get("isSidechain"), "origin": {"kind": "task-notification"},
             "message": {"role": "user", "content": body if isinstance(body, (str, list)) else ""}}
    r = r or rec
    if r.get("type") != "user" or r.get("isSidechain") or not _is_input(r) or _is_human_input(r, peers) \
            or RESTART_PROMPT_RE.fullmatch(_text(r).strip()):
        return None
    return r


def open_inputs(path, offset=0, peers=None, turn_ends=True):
    """-> {his, notices: the inputs that no ended turn follows, as user records; start: the byte offset where the first of
    them starts, or None; at: its time; end: the byte offset where this read stopped}, or None (UNMEASURED: no path or
    cursor, unreadable, shorter than the cursor, a malformed or torn record). It is what a CONTEXT restart carries: its
    cursor is start, so an answered message is not carried again. turn_ends=False: every input from offset on (the wake
    of a CONTEXT restart: the old window ended its close-out turn without working on them)."""
    if not path or offset is None:
        return None
    out = {"his": [], "notices": [], "start": None, "at": None, "end": offset}
    try:
        if os.path.getsize(path) < offset:
            return None
        if peers is None:
            sch, bad = _read_schedule()
            if bad:
                return None
            peers = peer_names(sch)
        for raw, end in _lines_from(path, offset):
            q = _queued_as_user(raw) or raw
            his = q.get("type") == "user" and not q.get("isSidechain") and _is_human_input(q, peers)
            r = q if his else _notice_as_user(raw, peers)
            if r is not None:
                if out["start"] is None:
                    out.update(start=out["end"], at=_ts(r.get("timestamp")))
                out["his" if his else "notices"].append(r)
            elif turn_ends and raw.get("type") == "assistant" and not raw.get("isSidechain") \
                    and _assistant_kind(raw) == "assistant_end":
                out.update(his=[], notices=[], start=None, at=None)
            out["end"] = end
    except (OSError, Malformed):
        return None
    return out


AT_HIS_MESSAGE, AT_NOTICE = "at his message", "at a program notice"


def send_restart_reason(cfg, tx, mode, helpers, holds, his=True):
    """The restart on his send (owner 2026-12-20: "you are past your context limit right now, and I don't know why you
    aren't resetting"): -> the reason to restart the Conductor window at the message he just sent, or None.
    MEASURED 2026-12-20 (journal, 12-15..12-20): every size restart of the Conductor fired with him away; while he
    talks, the window idles neither backstop_idle_s nor backstop_quiet_idle_s, so it ran on to 205,627 tokens. His send
    is the one natural break that cuts no reading and no typing (29% of his replies come within 60 s of an ended turn,
    quiet_restart_replay.py gaps, 181 replies): the message is carried, whole, to the fresh window by the wake.
    Only in auto, over backstop_quiet_tokens, with no live helper and nothing holding a restart (a background command,
    a queued input): those would hold the kill while the old window has stopped working on his message.
    his False: a program notice alone woke the window (is_his_prompt). The same line restarts it, and the wake carries the
    notice. MEASURED 2026-12-22, window 4cdda52c: six such wakes from 158,090 to 262,594 tokens, no restart."""
    line = cfg.get("backstop_quiet_tokens")
    if cfg.get("kind") != "conductor" or not cfg.get("backstop") or not line:
        return None
    if (mode or RM.AUTO) != RM.AUTO:
        return None                               # hold stands the size lines down; ready restarts at the turn end
    ctx = (tx or {}).get("ctx_tokens")
    if ctx is None or ctx < line:
        return None
    if helpers is None or any(h.get("alive") for h in helpers) or holds is None or holds:
        return None
    return "context %d tokens >= backstop_quiet_tokens %d %s" % (ctx, line, AT_HIS_MESSAGE if his else AT_NOTICE)


def _snapshot_cursor(tx, lh):
    """-> (cursor, None) or (None, why not). A backstop is judged on the tx reading (size, idle, ended turn) and its
    cursor must be that SAME reading's end, never the end of a later last_human read (blind review 3 P0-2, item
    FOUNDRY_BACKSTOP_REPAIR_CURSOR_HIDES_INPUT): a message landing between the two reads would sit before the cursor,
    and no scan could ever see it. Byte positions only, never a timestamp (a missing or backdated clock hides nothing).
    His last input ending past the snapshot -> no backstop; the file shorter than the snapshot -> no backstop."""
    end = (tx or {}).get("size")
    if end is None:
        return None, "the size reading has no byte end (cannot bind the cursor to it)"
    if lh is None or lh[3] is None or lh[3] < end:
        return None, "the transcript is unreadable or shorter than the size reading"
    if lh[2] is not None and lh[2] > end:
        return None, "his input arrived after the size reading (byte %d > %d)" % (lh[2], end)
    return end, None


def last_goodbye(path, is_bye, peers=None):
    """-> (ts, record, end byte offset) of his LAST goodbye in the transcript, (None, None, None) when there is none,
    or None (unreadable or malformed). What he wrote after it does not undo it (_goodbye)."""
    best = (None, None, None)
    try:
        os.path.getsize(path)
        if peers is None:
            sch, bad = _read_schedule()
            if bad:
                return None
            peers = peer_names(sch)
        for r, end in scan_records(path, 0):
            if r.get("type") == "user" and _is_human_input(r, peers) and is_bye(_text(r)):
                best = (_ts(r.get("timestamp")), r, end)
    except (OSError, Malformed):
        return None
    return best


def _tick_soon(*delays):
    """The Dispatcher ticks every 120 s; an instant goodbye needs its own ticks. One-shot, best effort: the timer is the
    backstop."""
    if os.environ.get("SEAT_RESTART_NO_TICK"):
        return
    for d in delays:
        unit = "rm-dispatcher-soon-%d" % d
        try:
            # --collect unloads the stopped units. On the first arm there is nothing to stop.
            subprocess.run(["systemctl", "--user", "stop", unit + ".timer", unit + ".service"],
                           timeout=10, capture_output=True)  # budget: danger=a hung user bus would hold the goodbye path; evidence=systemctl waits on dbus; longest=0.01s (one measured run 2026-11-24)
            # A daemon-reload resets a relative countdown. Round up so the shortest delay stays in the future.
            due = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(math.ceil(time.time() + int(d))))
            subprocess.run(["systemd-run", "--user", "--quiet", "--collect", "--unit=" + unit, "--on-calendar=" + due,
                            "--timer-property=AccuracySec=1s", "--timer-property=RemainAfterElapse=no",
                            "systemctl", "--user", "start", "rm-dispatcher.service"], timeout=10, capture_output=True)  # budget: danger=a hung user bus would hold the goodbye path; evidence=systemctl waits on dbus; longest=0.01s (one measured run 2026-11-24)
        except (OSError, subprocess.SubprocessError):
            pass


def _non_text(rec):
    """-> ['image', ...]: the content blocks of an input record that are not text (an image he pasted)."""
    c = (rec.get("message") or {}).get("content")
    if not isinstance(c, list):
        return []
    return [b.get("type") or "?" for b in c if isinstance(b, dict) and b.get("type") not in ("text", None)]


def helpers_of(path, now=None, stale_s=None):
    """-> [{id, alive, last_at}] for ALL the window's subagent transcripts (<session>/subagents/agent-*.jsonl), or None
    (UNMEASURED: no main transcript, or a helper file that cannot be read). A helper silent past stale_s, above the
    600 s subagent watchdog that would have killed it, or ended on an API error is retired (lesson 20261030T163434Z). MEASURED 2026-10-28 on the BENCH session: a finished helper's last user/assistant record is an
    assistant turn with stop_reason end_turn; a running one ends in tool_use, a tool result or an attachment. Anything
    else (empty, unreadable) counts as ALIVE: a helper is never read as dead without proof."""
    if not path or not os.path.isfile(path):
        return None
    out = []
    base = path[:-len(".jsonl")]
    sub = os.path.join(base, "subagents")
    import helper_checkpoint as HC       # a helper still alive past its checkpoint deadline is LOST: the kill stops
    lost = HC.lost_ids(path, now if now is not None else time.time())   # waiting on it (CONDUCTOR_RESTART_REDESIGN_*)
    try:                                 # one explicit listing, used as is: glob() swallows errors (review2/3 #3),
        names = os.listdir(sub)          # and no stat guard first: a failed stat would read as "no helpers" (review4)
    except FileNotFoundError:            # no session dir or no subagents dir: the window never had a helper
        names = []
    except OSError:
        return None
    for f in sorted(os.path.join(sub, n) for n in names if n.startswith("agent-") and n.endswith(".jsonl")):
        try:
            mt = os.path.getmtime(f)
            # a queued_command attachment is input too: a follow-up delivered after the helper's ended turn exists only
            # as one, and the helper runs on it (GPT review 2026-11-01 #2)
            recs = [r if r.get("type") != "attachment" else {"type": "user", "queued_command": True}
                    for r in _tail_records(f, 256 << 10)
                    if r.get("type") in ("user", "assistant")
                    or (r.get("type") == "attachment" and isinstance(r.get("attachment"), dict)
                        and r["attachment"].get("type") == "queued_command")]
        except Torn:                     # no newline at EOF: it is being written this instant, so it is alive; a helper
            recs = []                    # that died mid-write still retires by silence below. Never UNMEASURED: a busy
        except (OSError, Malformed):     # helper would blind every tick (a bad line whole in the file still does)
            return None
        alive = not (recs and recs[-1].get("type") == "assistant" and _assistant_kind(recs[-1]) == "assistant_end")
        retired = None                   # proof of death (lesson 20261030T163434Z): an API/auth error is the last record
        if alive and recs and (recs[-1].get("isApiErrorMessage") or recs[-1].get("error")):
            retired = "API error tail (%s)" % (recs[-1].get("error") or "isApiErrorMessage")
        elif alive and os.path.basename(f)[:-len(".jsonl")] in lost:
            retired = HC.LOST_WORD
        elif alive and now is not None and now - mt > (stale_s if stale_s is not None else DEFAULTS["helper_stale_s"]):
            retired = "transcript silent %d s" % (now - mt)   # or silent past the bound (above the 600 s subagent watchdog)
        if retired:
            alive = False
        desc = (_read_json(f[:-len(".jsonl")] + ".meta.json") or {}).get("description")
        out.append({"id": os.path.basename(f)[:-len(".jsonl")], "alive": alive, "last_at": mt,
                    **({"retired": retired} if retired else {}), **({"desc": desc} if desc else {})})
    return out


def helper_names(hs):
    """The ids a human can act on: each with the description it was spawned under."""
    return ", ".join("%s (%s)" % (h["id"], h["desc"]) if h.get("desc") else h["id"] for h in hs)


def bridge_reading(seat):
    """-> {state: MEASURED|UNMEASURED, holders: [seat...], why, bridge: [seat...], driver: {seat, identity}}. Game a's
    driver lock (model.game_a_lock_record, with its taker's clone and unit) and this shell's driver lock (game b's under
    RM_GAME_INSTANCE=b, else the same file); `bridge` and `driver` keep apart which one a holder came from, so
    bridge_hold can ask whether a holder process is the window's at all."""
    holders = []
    try:
        from rimflow import model
        b = model.game_a_lock_record()       # game a's driver lock (game_lock.py), with its taker's clone and unit
        if b and b.get("holder"):
            holders.append(str(b["holder"]).upper())
    except Exception as e:  # noqa: BLE001 - an unreadable bridge holds the restart
        return {"state": "UNMEASURED", "holders": [], "why": "ArchBig's lock: %s: %s" % (type(e).__name__, e)}
    out = {"state": "MEASURED", "holders": holders, "bridge": list(holders)}
    if holders:
        out["shared"] = b                # the record: its taker's identity and role_unit, where the take wrote them
    try:
        import driver_lock
        p = driver_lock.lock_path()
        if p:
            s = driver_lock.status(p)
            if s.get("state") == "HELD":
                holders.append(str(s.get("seat") or "?").upper())
                out["driver"] = {"seat": holders[-1], "identity": s.get("identity")}
            elif s.get("state") not in ("FREE", "STALE"):
                return {"state": "UNMEASURED", "holders": holders, "why": "driver lock: %s" % s.get("state")}
    except Exception as e:  # noqa: BLE001
        return {"state": "UNMEASURED", "holders": holders, "why": "driver lock: %s: %s" % (type(e).__name__, e)}
    return out


def _proc_ppid(pid):
    try:
        import driver_lock
        return driver_lock._ppid(int(pid))
    except Exception:  # noqa: BLE001 - unreadable reads None: the caller holds
        return None


def in_window_tree(ident, window_pid, ppid=None):
    """True: the lock holder's process is the window or under it. False: its ancestry reaches init without passing the
    window (a detached run: detached_helper.py, parent systemd). None: cannot tell (no pid, another platform or host,
    an ancestor unreadable or gone) - the caller holds."""
    import socket
    ppid = ppid or _proc_ppid
    if not ident or not window_pid or ident.get("platform") != "wsl" or not str(ident.get("pid") or "").isdigit():
        return None
    if ident.get("host") and ident["host"] != socket.gethostname():
        return None
    p, win = int(ident["pid"]), int(window_pid)
    for _ in range(64):
        if p == win:
            return True
        if p <= 1:
            return False
        p = ppid(p)
        if p is None:
            return None
    return None


DETACHED_UNIT = "rm-detached-"          # detached_helper.py's unit names: a systemd-run service, outside every window


def _holder_hold(seat, what, ident, rec, window_pid, ppid):
    """One lock's hold reason, or None: its holder process is outside the window's tree, or (no pid recorded) its
    role_unit is a detached run's. Every reason names the real holder: pid, unit, purpose, clone."""
    ident = ident or {}
    who = ", ".join(x for x in (
        "pid %s" % ident["pid"] if ident.get("pid") else None,
        "unit %s" % rec["role_unit"] if rec.get("role_unit") else None,
        "for: %s" % str(rec["purpose"]) if rec.get("purpose") else None,
        "clone %s" % rec["clone"] if rec.get("clone") else None) if x)
    inside = in_window_tree(ident, window_pid, ppid) if ident else None
    if inside is False:
        return None
    if inside is None and not ident and str(rec.get("role_unit") or "").startswith(DETACHED_UNIT):
        return None
    if inside is True:
        return "bridge/driver lock held by %s: %s is the window's (%s)" % (seat, what, who)
    return "bridge/driver lock held by %s: %s holder UNMEASURED against window pid %s (%s; %s)" % (
        seat, what, window_pid, ident.get("platform") or "no identity", who or "no holder recorded")


def bridge_hold(seat, br, window_pid, ppid=None):
    """-> the hold reason a bridge reading puts on the seat's restart, or None.
    RIMMANDRAKE_FIX_RESTART_HELD_BY_OWN_HELPERS_DRIVER_LOCK (measured 2026-11-15: a Conductor held 34 min): the driver
    lock names a SEAT, but its holder is a process; a detached run of the seat survives the window's kill, so its lock
    is no reason to hold. The driver lock held by the window or a process under it (in-process subagents share the
    window's pid) still holds; a holder that cannot be placed holds, UNMEASURED.
    RIMMANDRAKE_FREE_GOODBYE_RESTART_HELD_BY_DETACHED_HELPERS_LOCK (measured 2026-11-17: a goodbye held 21 min): the
    game a reading names a seat too, and a detached run's take wrote it; it is judged the same way, on the identity the
    lock records, or, a record with no pid, on its detached role_unit. One lock read twice is judged once."""
    if br.get("state") != "MEASURED":
        return "bridge unreadable (%s)" % br.get("why")
    if seat not in (br.get("holders") or []):
        return None
    if "bridge" not in br:
        return "bridge/driver lock held by %s" % seat
    out = []
    d = br.get("driver") or {}
    rec = br.get("shared") or {}
    same = seat in br["bridge"] and d.get("seat") == seat and rec.get("identity") == d.get("identity")
    if seat in br["bridge"]:
        out.append(_holder_hold(seat, "ArchBig's lock", rec.get("identity"), rec, window_pid, ppid))
    if d.get("seat") == seat and not same:
        out.append(_holder_hold(seat, "driver lock", d.get("identity"), d, window_pid, ppid))
    elif seat not in br["bridge"]:
        out.append("bridge/driver lock held by %s" % seat)
    return "; ".join(x for x in out if x) or None


def game_reading(seat, clone, events_since, now, hold_s):
    """The seat's last `game` event in its own shard within hold_s -> {state, at} or None."""
    last = None
    for ev in events_since(clone, seat, _iso(now - hold_s)):
        if ev.get("event") == "game":
            last = ev
    if not last:
        return None
    out = {"state": last.get("state"), "at": _ts(last.get("ts"))}
    for k in ("role_unit", "measured", "evidence"):
        if last.get(k):
            out[k] = last[k]
    return out


def game_hold(seat, g, now, hold_s):
    """-> the hold a game reading puts on the seat's restart, or None. Only a transition the WINDOW started holds: a
    detached run's event (its role_unit) is that run's game, and a measured correction (sync_game_state: the record
    disagreed with the machine) is a reading of a game nobody here recorded starting; neither is the window's to
    settle (RIMMANDRAKE_FREE_GOODBYE_RESTART_HELD_BY_DETACHED_HELPERS_LOCK: such a LOADING, "a DEFAULT, not a
    reading", held a goodbye 21 min)."""
    if not g or g.get("state") not in TRANSITIONAL or now - (g.get("at") or now) >= hold_s:
        return None
    if g.get("role_unit") or g.get("measured"):
        return None
    return "game action by %s: %s (since %s)" % (seat, g["state"], _iso(g.get("at") or now))


WORK_EVENTS = ("claim", "start", "reclaim")
WORK_LEASE = ("take", "renew")


def work_since(clone, seat, req_ts):
    """-> the work-taking events (claim / start / reclaim / lease take|renew) SEAT wrote to its own shard in CLONE from
    the request's second on, [] if the seat has no shard yet, or None (UNMEASURED: the shard cannot be read). The
    ledger stamps whole seconds, so an event in the request's own second counts: a false void never kills anything."""
    p = os.path.join(clone or "", "infrastructure", "state", "ledger", "events", "%s.jsonl" % seat)
    # the shard's own key and every alias of it: the Conductor writes its work as seat CONDUCTOR into BENCH.jsonl
    # (SEATRESTART_AUDIT_WHOLE_FILE); RELENTLESS events in the same shard are another holder's, never this window's
    mine = {seat} | {a for a, k in SEAT_ALIAS.items() if k == seat}
    since = int(req_ts)
    out = []
    try:
        with open(p, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        return []
    except OSError:
        return None
    # a line that cannot be read, or a work event with no readable time, may be the claim that voids the request: the
    # reading is UNMEASURED (None, the restart holds), never [] (GPT review 2026-11-01 #3)
    for raw in data.splitlines():
        if not raw.strip():
            continue
        try:
            ev = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return None
        if not isinstance(ev, dict):
            return None
        if ev.get("seat") not in mine:
            continue
        if ev.get("event") not in WORK_EVENTS and not (ev.get("event") == "lease" and ev.get("action") in WORK_LEASE):
            continue
        at = _ts(ev.get("ts"))
        if at is None:
            return None
        if at >= since:
            out.append(ev)
    return out


# --ticket values that name a moment, not an item (.claude/hooks/conductor_goodbye.py): the seat log and the journal
# hold them; the ledger has nothing to note. Noting one failed "never been filed" at every goodbye (journal, 2026-11-01).
HANDOFF_TICKET = "HANDOFF"                     # .claude/hooks/handoff_restart.py: the window said HANDOFF READY
# .claude/hooks/conductor_goodbye.py: his message or a program notice reached a window past the quiet line
# (send_restart_reason); the fresh window takes it up, so the cursor sits BEFORE it (open_inputs)
CONTEXT_TICKET = "CONTEXT"
LABEL_TICKETS = ("GOODBYE", HANDOFF_TICKET, CONTEXT_TICKET)
REFUSED_ALARM_S = 120                          # a refused handoff the window did not put right is the Conductor's after this
# A window still working its turn is still putting the refusal right: alarm then only past this. Danger: a window that
# stays busy and never fixes its handoff goes unseen. Evidence: two repairs ran past REFUSED_ALARM_S, 130 s
# (seats-20261230184624) and about 240 s (2026-12-15), and each alarmed seconds before the handoff passed.
REFUSED_BUSY_ALARM_S = 900


LAST_REPLY_HEADER = "Last reply from the old window"   # cmd_last_reply orders the copy under this line, in <<< >>>
# the header is the whole line: the words, an optional (stamp), bold and a colon; a sentence opening with them is prose
_LAST_REPLY_RE = re.compile(r"[*_# ]*%s[*_ ]*(\([^)]*\))?[*_ ]*:?[*_ ]*$" % re.escape(LAST_REPLY_HEADER), re.I)


def _ready_line(x):
    """A line, already stripped of bold and heading marks, that says HANDOFF READY on its own or with a stamp."""
    return x.rstrip(".!") == "HANDOFF READY" or bool(re.match(r"HANDOFF READY\s*[\u2014\u2013:(-]", x))


def _bare(x):
    return x.strip("*_# ").strip()


def says_handoff_ready(text):
    """A message that closes a seat's handoff: a line of its own reading HANDOFF READY (bold or a full stop allowed), or
    a last line opening with those words, or any line opening with them and then a stamp (HANDOFF READY — Tue 12:55 PM,
    then the file list: the 2026-11-03 Conductor handoff, whose words sat mid-message and read as not said, so nothing
    fired). The words inside a sentence, a quote, a code span or a fence are not the signal, nor inside the dead window's
    last reply that a fresh window copies whole under a "Last reply from the old window:" line (cmd_last_reply's order;
    HANDOFF_HOOK_FIX_QUOTED_READY_COUNTS: the copied words refused a fresh Conductor window's turn 1/3). That copy runs
    from its header to the >>> matching its <<< (nested pairs counted; a bare >>> line inside the old reply still
    ends it early, accepted as rare). A copy without markers, or with a <<< never
    closed, is best effort: it runs through its first HANDOFF READY line (the old reply's own close) and on to the next
    --- rule if one follows (the old reply's trailing file list); with no such line at all, to the end. Erring there costs a restart one turn late; erring the other way blocked a fresh window."""
    raw, fenced = [], False
    for x in (text or "").splitlines():
        x = x.strip()
        if x.startswith("```"):
            fenced = not fenced             # a fenced block is an example, not the signal, nor a header or a marker
            continue
        if not fenced:
            raw.append(x)

    def unmarked_end(j):
        """-> the index after a copy without markers that starts at j."""
        while j < len(raw) and not _ready_line(_bare(raw[j])):
            j += 1
        j += 1
        rule = next((k for k in range(j, len(raw)) if raw[k] == "---"), None)
        return j if rule is None else rule + 1

    lines, i = [], 0
    while i < len(raw):
        x = raw[i]
        header = bool(_LAST_REPLY_RE.match(x))
        j = i + 1 if header else i
        while header and j < len(raw) and not raw[j]:
            j += 1
        if raw[j:j + 1] == ["<<<"]:         # the copied block, markers kept: to its matching >>>
            depth, k = 1, j + 1
            while k < len(raw) and depth:
                depth += (raw[k] == "<<<") - (raw[k] == ">>>")
                k += 1
            i = k if not depth else unmarked_end(j + 1)
            continue
        if header:
            i = unmarked_end(j)
            continue
        x = _bare(x)
        if x and not x.startswith((">", "`")):   # a quote line or a code span is not the signal either
            lines.append(x)
        i += 1
    return bool(lines) and (any(_ready_line(x) for x in lines) or bool(re.match(r"HANDOFF READY\b", lines[-1])))


def last_assistant_text(path, tail_bytes=1 << 20, skip=()):
    """-> the final assistant message's text from the transcript's tail, or "" (unreadable or none yet). skip: openings
    of messages to pass over."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - tail_bytes))
            raw = f.read().decode("utf-8", "replace")
    except (OSError, TypeError):
        return ""
    for line in reversed(raw.splitlines()):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict):      # a stray scalar line must not crash the Stop hook that reads this
            continue
        if r.get("type") == "assistant" and not r.get("isSidechain") and not r.get("isApiErrorMessage"):
            c = (r.get("message") or {}).get("content")
            t = c if isinstance(c, str) else "\n".join(b.get("text") or "" for b in c or [] if isinstance(b, dict))
            if t.strip() and not t.strip().startswith(skip):
                return t
    return ""


def reply_to_his_last(path, peers, tail_bytes=1 << 20, skip=()):
    """-> (his last message's record, the window's texts from it to the next input, joined) when a machine input (a
    run-end wake, a prod, a task notice) came after them, so the transcript's last reply answers a machine and not him;
    None when his reply is the last reply, when the tail holds no message of his or no text after it, or when the file
    cannot be read. MEASURED in window C (2026-12-05..12): 32 of 50 Conductor restarts had his reply covered so."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            start = max(0, f.tell() - tail_bytes)
            f.seek(start)
            raw = f.read().decode("utf-8", "replace")
    except (OSError, TypeError):
        return None
    lines = raw.splitlines()[1 if start else 0:]          # a tail read starts inside a line: drop that part
    mine, reply, covered = None, [], False
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict) or r.get("isSidechain") or r.get("type") == "queue-operation":
            continue
        r = _queued_as_user(r) or r
        if r.get("type") == "user" and _is_input(r):
            if _is_human_input(r, peers):
                mine, reply, covered = r, [], False
            elif mine is not None and reply:
                covered = True
        elif r.get("type") == "assistant" and mine is not None and not covered and not r.get("isApiErrorMessage"):
            t = _text(r)
            if t.strip() and not t.strip().startswith(skip):
                reply.append(t.strip())
    return (mine, "\n\n".join(reply)) if covered and reply else None


def handoff_drain(seat, session_id, root=None, now=None):
    """-> True while this session's handoff restart stands, recorded or pending. Nothing may reach the window then: the
    20 s of quiet are the whole wait. Readers fail open (False), as drain_of's do."""
    if not seat or not session_id:
        return False
    try:
        cfg = config(_schedule()).get(seat)
    except Exception:  # noqa: BLE001 - readers fail open
        return False
    if not cfg:
        return False                        # a seat taken off restarts is not served: a stale record must not hold its window
    root = root or doorbell.state_dir()
    now = time.time() if now is None else now
    rs = ((_read_json(os.path.join(root, "state.json")) or {}).get("seat_restart") or {}).get(seat) or {}
    if rs.get("session_id") == session_id and rs.get("state") in ("pending", "claimed") and rs.get("handoff"):
        return True
    req = _read_json(request_path(seat, root)) or {}
    return bool(req.get("handoff") and req.get("session_id") == session_id and req.get("ts") is not None
                and req["ts"] != rs.get("req_ts") and 0 <= now - req["ts"] < cfg["request_max_age_s"])


def note_item(ticket):
    """The item a note about this restart lands on, or None when the ticket is a label, not an item."""
    return None if ticket in LABEL_TICKETS else ticket


def takes_note(ticket):
    """Does a note about this restart land anywhere? A label does not; no ticket falls back to the alarm item."""
    return ticket not in LABEL_TICKETS


def _ledger_unfiled(ticket):
    try:
        import model
        if any(e.get("id") == ticket for e in model.read()):
            return None
    except Exception:  # noqa: BLE001
        return None
    return ("seat_restart: REFUSED: --ticket %s was never filed. Name the item you just finished (notes land on it), "
            "or file it first." % ticket)


UNFILED = _ledger_unfiled


def unfiled_ticket(ticket):
    """--ticket is typed by hand and every later note lands on it: -> a refusal line if the ledger has never heard of
    it, else None. Fails open: an unreadable ledger must not stop a restart."""
    return None if note_item(ticket) is None else UNFILED(ticket)


def new_work(events, ticket, drain=False):
    """-> the first event in events that is NEW work after a restart request for ticket, or None. Taking, claiming or
    starting any ticket is new work; renewing a lease is new work only on a ticket other than the request's own, and
    never during a drain: a renewal is the ticket of a helper finishing, which shares the seat's shard."""
    for ev in events or []:
        if ev.get("event") == "lease":
            if (ev.get("action") not in WORK_LEASE
                    or (ev.get("action") == "renew" and (drain or (ticket and ev.get("id") == ticket)))):
                continue
        elif ev.get("event") not in WORK_EVENTS:
            continue
        return ev
    return None


def _work_why(ev):
    return "the seat took new work after the request: %s%s %s at %s" % (
        ev.get("event"), " " + ev["action"] if ev.get("action") else "", ev.get("id"), ev.get("ts"))


def killed_reading(seat, root=None):
    """The killed record plus old_alive: is the process it names (pid + start time) still running?"""
    rec = _read_json(killed_path(seat, root))
    if rec and rec.get("old_pid"):
        rec["old_alive"] = (proc_alive(rec["old_pid"], rec["old_start"]) if rec.get("old_start") is not None
                            else doorbell._alive(int(rec["old_pid"])))
    return rec


def read_intile(seat, killed_at, root=None):
    return _read_json(intile_path(seat, killed_at, root))


def default_obs(sch, events_since, now_fn=time.time):
    cfgs = config(sch)
    return {
        "request": lambda seat: _read_json(request_path(seat)),
        "tx": lambda seat, s: tx_summary(transcript_for(s, cfgs[seat]) or ""),
        "helpers": lambda seat, s: helpers_of(transcript_for(s, cfgs[seat]), now_fn(), cfgs[seat].get("helper_stale_s")),
        "shard": lambda seat: unpublished_shard(seat, cfgs[seat].get("clone") or REPO),
        "killed": killed_reading,
        "start": proc_start,
        "birth": proc_birth,
        "bridge": bridge_reading,
        "game": lambda seat: game_reading(seat, cfgs[seat].get("clone"), events_since, now_fn(),
                                          cfgs[seat]["game_hold_s"]),
        "armed": lambda seat: doorbell._read_json(doorbell.armed_path(seat)),
        "intile": lambda seat, killed_at: read_intile(seat, killed_at),
        "work": lambda seat, req_ts: work_since(cfgs[seat].get("clone"), seat, req_ts),
        # the transcript the request named (review 2 P1-4), else the one the live session resolves to
        "cursor": lambda seat, s, rs: cursor_scan(rs.get("tx_path") or transcript_for(s, cfgs[seat]), rs.get("tx_offset")),
        "last_human": lambda seat, s: last_human(transcript_for(s, cfgs[seat]) or ""),
        "owed": lambda rs: unanswered(rs.get("tx_path"), rs.get("tx_offset")),
        "registered": registered_start,
        "clones": seat_clones,
        "refused": lambda seat: _read_json(refused_path(seat)),
        "mode": lambda seat, s: read_mode(seat, s.get("sessionId")),
        "draft": lambda seat, s: read_draft(cfgs[seat], s.get("pid")),
        "pending": lambda seat, s: (conductor_holds(s.get("pid"), transcript_for(s, cfgs[seat]))
                                    if cfgs[seat].get("kind") == "conductor" else
                                    pending_holds(seat, s.get("pid"), transcript_for(s, cfgs[seat]))),
    }


# ---------------------------------------------------------------------------------------------------------------------
# argv

def relaunch_argv(seat, cfg, why="ticket ended", gen=None):
    """The WT seat profile's own LAUNCH line (install_wt_seat_profiles.LAUNCH) as an argv, plus a first prompt so the
    fresh window ends one turn and its Stop hook arms the doorbell. gen: the restart's generation token, passed to the
    wake so it reads only the killed record of THIS restart (blind review 2 P1-5)."""
    label = cfg["session_name"]
    stop_reason = hard_stop_reason()
    kind = cfg.get("kind") or "doorbell"
    if kind == "conductor" and stop_reason:
        kind, why = "conductor_stop", stop_reason
    model = cfg.get("model") or "sonnet"
    effort_lvl = None
    window = seat.lower() if seat.lower() in EF.WINDOWS else None    # the tile's own level (seat_effort's rule)
    import seat_model as SEAT_M
    if SEAT_M.seat_for_schedule_key(seat) is not None:
        stored = SEAT_M.read_seat(seat)
        model = stored["model"]
        effort_lvl = stored["effort"]
    return ([BOUNDED.format(clone=cfg["clone"]), "--dangerously-skip-permissions", "--name", label,
             "--model", model] + EF.effort_args(model, lvl=effort_lvl, window=window)
            + ["--remote-control", label,
               PROMPTS[kind].format(seat=seat, why=why, gen=" --gen %s" % gen if gen else "")])


def fallback_argv(seat, machine=None):
    """machine.json's fleet relaunch (the switcher's fleet launcher) narrowed to `-Seats <SEAT>`, or None."""
    if machine is None:
        machine = _read_json(MACHINE) or {}
    r = machine.get("relaunch")
    if isinstance(r, str):
        import shlex
        r = shlex.split(r)
    if not isinstance(r, list) or not r:
        return None
    out, hit = [], False
    for i, tok in enumerate(r):
        tok = str(tok)
        if i and str(r[i - 1]) == "-Seats":            # a tokenised `-Seats`, `A,B,C` (GPT review MEDIUM 9)
            out.append(seat)
            continue
        hit = hit or tok == "-Seats" or bool(re.search(r"-Seats\s+[A-Za-z0-9_,]+", tok))
        out.append(re.sub(r"-Seats\s+[A-Za-z0-9_,]+", "-Seats " + seat, tok))
    return out if hit and out[-1] != "-Seats" else None


# ---------------------------------------------------------------------------------------------------------------------
# decide (pure except the lazy reads in obs["seat_restart"])

def in_flight(st, seat, sch=None, now=None):
    """The restart owns the seat (no ring, no recover) while its state is active. With the key off (rollback) a pending
    restart is released at once; a claimed or killed one stays fenced for fence_s after its claim/kill, so a recovery
    cannot race the in-tile relaunch of the window it just lost (GPT review HIGH 7)."""
    rs = (st.get("seat_restart") or {}).get(seat) or {}
    if sch is not None and seat not in config(sch):
        at = rs.get("killed_at") or rs.get("claimed_at")
        if rs.get("state") not in OWNS or not at:
            return False
        return (now if now is not None else time.time()) - at < DEFAULTS["fence_s"]
    return rs.get("state") in OWNS


def ring_hold(st, seat, sch, now):
    """-> why the Dispatcher should not ring SEAT now, or None. A ring into a window whose restart is pending would
    start a new ticket in the context the restart is about to drop (then busy -> failed): rings wait while the
    restart is pending, for at most grace_s + ring_hold_s, so a held restart never starves the seat. Recovery is not
    gated here (C8: a pending restart never freezes a recovery)."""
    cfg = config(sch).get(seat)
    rs = (st.get("seat_restart") or {}).get(seat) or {}
    if not cfg:
        return None
    tell = ((st.get("seat_context") or {}).get(seat) or {}).get("tell_at")
    if tell is not None and 0 <= now - tell < TELL_RING_HOLD_S:
        return "a context tell is going into the inbox this tick"     # the inbox is one file: a ring would overwrite it
    if rs.get("state") not in ACTIVE:    # a request not taken yet holds from the moment its file appears
        req = _read_json(request_path(seat)) or {}
        if (req.get("ts") is not None and req["ts"] != rs.get("req_ts")
                and 0 <= now - float(req["ts"]) < cfg["request_max_age_s"]):
            return "seat restart requested (%d s ago), not taken yet: no ring" % (now - float(req["ts"]))
    if rs.get("state") != "pending" or rs.get("ts") is None:
        return None
    age = now - rs["ts"]
    if rs.get("now"):                    # the window said it is ready: a ring would only reopen its turn
        return "restart --now pending (%d s old): no ring until it ends" % age
    if rs.get("deferred"):               # a drain has no ring window: the kill waits on helpers, not on a clock
        return "seat restart deferred (%d s old): draining, no ring until it ends" % age
    if rs.get("handoff"):                # the window has said goodbye: a ring would only restart its quiet clock
        return "handoff restart pending (%d s old): no ring until it ends" % age
    if age >= cfg["grace_s"] + cfg["ring_hold_s"] + (cfg["backstop_hard_alarm_s"] if rs.get("hard") else 0):
        return None
    return "seat restart pending (%d s old): no ring until it ends" % age


def _find(sessions, name):
    hits = [s for s in sessions or [] if isinstance(s, dict) and SM.name_matches(s.get("name"), name)]
    return hits


def decide(sch, st, obs, now, apply, act):
    cfgs = config(sch)
    if not cfgs:
        return
    agents = obs.get("agents") or {}
    if agents.get("state") != "MEASURED":
        return
    R = st.setdefault("seat_restart", {})
    for seat, cfg in cfgs.items():
        try:
            before = (R.get(seat) or {}).get("state")
            _one(seat, cfg, R, st, obs, agents.get("sessions"), now, apply, act)
            _disarm(seat, R.get(seat) or {}, before, obs["seat_restart"], act)
        except Exception as e:  # noqa: BLE001 - one seat's fault never stops the tick
            act(do="alarm", kind="restart:decide:" + seat, seat=seat, note=True,
                why="seat restart NOT decided for %s: %s: %s" % (seat, type(e).__name__, str(e)))


def _disarm(seat, rs, before, ro, act):
    """A restart ended with its window alive, while a record a dead tick left is armed: abort it, or the window's later
    quit would relaunch a restart nobody wants (SEAT_RESTART_FIX_STALE_RECORD_RELAUNCH). A dead window's record stays:
    the tile and the wake still need it."""
    if before not in ACTIVE or rs.get("state") not in ("cancelled", "failed") or not ro.get("killed"):
        return
    rec = ro["killed"](seat)
    if (rec and not rec.get("aborted") and rec.get("old_alive") is not False and rec.get("req_ts") == rs.get("ts")
            and rec.get("session_id") == rs.get("session_id")):
        act(do="restart_abort", seat=seat, req_ts=rs.get("ts"), why=rs.get("why") or "the restart ended")


def _born(ro, cur):
    """-> the window's registered birth. `cur` comes from `claude agents --json`, which has no procStart: read off the
    listing alone it was None for every live window and the backstop could never start (0 in the journal, 2026-10-31)."""
    return reg_start(cur) or (ro["registered"](cur) if callable(ro.get("registered")) else None)


def _busy_on(cfg):
    """The size limit reaches a busy window only where the schedule keys it. Owner by card 2026-11-01 ("Should the
    Conductor restart itself like Foundry? -> Same limits as Foundry") keys it on the window he talks to as well: the soft
    line still waits out backstop_human_idle_s; the hard line does not, it waits for an ended turn and quiet_s, and his
    typing cancels it (the next tick re-arms). A goodbye outranks all of it (_join_request)."""
    return cfg.get("backstop_busy") is True


def _size_line(cfg, rs):
    return cfg["backstop_hard_tokens"] if rs.get("hard") else cfg["backstop_ctx_tokens"]


def _hard_on(cfg):
    return _busy_on(cfg) and bool(cfg.get("backstop_hard_tokens"))


def _context_memo(st, seat, cur):
    """st["seat_context"][seat]: what this WINDOW has been told and when it first crossed the hard limit. It lives
    apart from the restart record, which every restart replaces, and dies with the session it names."""
    memo = st.setdefault("seat_context", {})
    sc = memo.get(seat) or {}
    if sc.get("session_id") != cur.get("sessionId"):
        sc = memo[seat] = {"session_id": cur.get("sessionId")}
    return sc


def _tell_once(seat, cfg, st, ro, cur, tx, now, apply, act):
    """Over the soft limit: one message to this window through its doorbell. Never a nag: told_at ends it for the
    session (a dry tick journals it once). Never over a ring: the inbox is one file, so it waits for an empty one (the
    write checks again) and a doorbell of this session, which a turn in progress has unless the last ring disarmed it;
    then it goes at the next ended turn. Marked told only when written (execute), so a tell that could not go is not
    spent."""
    sc = _context_memo(st, seat, cur)
    if sc.get("told_at") or (not apply and sc.get("told_dry")):
        return
    if now - sc.get("tell_at", now - TELL_RETRY_S) < TELL_RETRY_S:
        return                           # spaced, so a tell that cannot go never holds the rings tick after tick
    ss = (st.get("seats") or {}).get(seat) or {}
    if ss.get("ring") or ss.get("recover"):
        return
    armed = ro["armed"](seat) if ro.get("armed") else None
    if not armed or armed.get("session_id") != cur.get("sessionId"):
        return
    sc["tell_at"] = now
    hard = cfg.get("backstop_hard_tokens") or "the hard limit"
    act(do="restart_tell", seat=seat, session_id=cur.get("sessionId"), armed_pid=armed.get("pid"),
        message=TELL.format(seat=seat, ctx=tx["ctx_tokens"], soft=cfg["backstop_ctx_tokens"], hard=hard),
        why="context %d tokens >= soft %d: told once" % (tx["ctx_tokens"], cfg["backstop_ctx_tokens"]))


def _no_boundary(seat, cfg, sc, now, act, why):
    """The hard limit has stood backstop_hard_alarm_s with no safe boundary: the Conductor hears it, in the ledger and
    his log, and it names what holds. Nothing is killed for it. That tier routes program: a window still working is a
    wait this module ends at its next boundary, not a fix that can die (RELAPSE_SEATS_FIX_DIED_TWICE). Past
    backstop_hard_stuck_s what holds may be stuck (a hung robocopy, 2026-11-03), and restart:<seat>:hard_stuck is an
    Operations incident."""
    since = sc.get("hard_since")
    if since is None or now - since < cfg["backstop_hard_alarm_s"]:
        return
    act(do="alarm", kind="restart:%s:hard_no_boundary" % seat, seat=seat, note=True, conductor_log=True,
        raise_first="%s is over its hard context limit with no safe boundary." % seat,
        why="%s has been over backstop_hard_tokens %d for %d s and never reached a safe boundary (no kill, it stays "
            "pending): %s" % (seat, cfg["backstop_hard_tokens"], now - since, why))
    stuck = cfg.get("backstop_hard_stuck_s")
    if stuck and now - since >= stuck:
        act(do="alarm", kind="restart:%s:hard_stuck" % seat, seat=seat, note=True, conductor_log=True,
            raise_first="%s has been over its hard context limit for %d h with no safe boundary." % (seat, (now - since) // 3600),
            why="%s over backstop_hard_tokens %d for %d s, past backstop_hard_stuck_s %d: what holds may be stuck "
                "(no kill, it stays pending): %s" % (seat, cfg["backstop_hard_tokens"], now - since, stuck, why))


def _hard_pending(seat, cfg, R, st, ro, cur, tx, now, act):
    """Over the hard limit, whatever the window is doing: a restart goes pending, and _pending kills only at a safe
    boundary. -> the record, or None while the window cannot be bound (unbound birth, unreadable transcript)."""
    sc = _context_memo(st, seat, cur)
    sc.setdefault("hard_since", now)
    # his typing cancels this below (and the next tick re-arms); a Conductor's backstop_human_idle_s gates the soft line only
    born = _born(ro, cur)
    if born is None or ro["start"](cur.get("pid")) != born:
        _no_boundary(seat, cfg, sc, now, act, "the window's birth identity is unbound")
        return None
    lh = ro["last_human"](seat, cur) if callable(ro.get("last_human")) else None
    if lh is None:
        _no_boundary(seat, cfg, sc, now, act, "the transcript cannot be read for his last input")
        return None
    cursor, why = _snapshot_cursor(tx, lh)
    if cursor is None:
        _no_boundary(seat, cfg, sc, now, act, why)
        return None
    rs = R[seat] = {"source": "backstop_hard", "hard": True, "ts": now, "session_id": cur.get("sessionId"),
                    "pid": cur.get("pid"), "start": born, "ticket": None, "ctx_tokens": tx["ctx_tokens"],
                    "reason": "hard context limit: %d tokens >= %d" % (tx["ctx_tokens"], cfg["backstop_hard_tokens"]),
                    "busy": 0, "cooldown_s": cfg["cooldown_s"], "state": "pending",
                    "cancel_after": lh[0] or tx.get("last_user_at") or now, "tx_offset": cursor,
                    "tx_path": transcript_for(cur, cfg)}
    act(do="restart_request", seat=seat, session_id=rs["session_id"], synthetic=True, why=rs["reason"])
    return rs


def read_mode(seat, session_id, root=None):
    return RM.read(seat, session_id, root or doorbell.state_dir())


def _mode(seat, cfg, ro, cur):
    """-> this window's reset switch. A Conductor's reads all three modes. Every other seat reads only `ready`, which
    the account plan's pass writes to move a window off an account new processes no longer start on, one at a time at
    its next ended turn (account_actuator.route_guard; design/specs/2026-12-20-per-process-accounts/boundary.md). A tick
    that cannot read it is auto."""
    if not cur or not callable(ro.get("mode")):
        return {"mode": RM.AUTO, "at": None}
    m = ro["mode"](seat, cur) or {"mode": RM.AUTO, "at": None}
    if cfg.get("kind") != "conductor" and m.get("mode") != RM.READY:
        return {"mode": RM.AUTO, "at": None}
    return m


def hold_past_ceiling(cfg, size, mode_at, last_human_at, now):
    """-> why `hold` no longer holds, or None. The owner's note 2026-11-03: "no context-backstop restart while he is reading
    or typing, up to a safety ceiling". Size, because the window pays for every token on every call; and hold_max_s with
    nothing from him since the later of the switch and his last message, because a hold he forgot is not him reading.
    No reading of his last message counts from the switch alone."""
    if size is not None and size >= cfg["hold_ceiling_tokens"]:
        return "context %d tokens >= hold_ceiling_tokens %d" % (size, cfg["hold_ceiling_tokens"])
    since = max(mode_at or 0, last_human_at or 0)
    if since and now - since >= cfg["hold_max_s"]:
        return "%d s since he last said anything or set hold, >= hold_max_s %d" % (now - since, cfg["hold_max_s"])
    return None


def _hold_stands(seat, cfg, st, ro, cur, tx, now, act):
    """Is a context restart of this window forbidden right now? Past the ceiling it is not, and he hears once why."""
    m = _mode(seat, cfg, ro, cur)
    if m["mode"] != RM.HOLD:
        return False
    lh = ro["last_human"](seat, cur) if callable(ro.get("last_human")) else None
    why = hold_past_ceiling(cfg, (tx or {}).get("ctx_tokens"), m.get("at"), lh[0] if lh else None, now)
    if why is None:
        return True
    sc = _context_memo(st, seat, cur)
    if not sc.get("hold_yield_said"):
        sc["hold_yield_said"] = now
        act(do="alarm", kind="restart:%s:hold_ceiling" % seat, seat=seat, note=True, conductor_log=True,
            raise_first="%s's reset hold reached its safety ceiling." % seat,
            why="%s's reset hold reached its safety ceiling, and the ordinary limits apply again: %s" % (seat, why))
    return False


def _ready_pending(seat, cfg, R, ro, cur, tx, now, act):
    """His `ready`: a restart goes pending at once, whatever the size, and _pending kills at the next ended turn with the
    --now quiet. It is NOT a goodbye: his input cancels it (the next tick re-arms while the switch still says ready), and
    live helpers, the bridge and PAUSE hold it. -> the record, or None while the window cannot be bound."""
    born = _born(ro, cur)
    lh = ro["last_human"](seat, cur) if callable(ro.get("last_human")) else None
    if born is None or ro["start"](cur.get("pid")) != born or lh is None:
        return None
    # the cursor is the END of the tx reading, never a later last_human read: input landing between the two would sit
    # before it, unseen (FOUNDRY_BACKSTOP_REPAIR_CURSOR_HIDES_INPUT; missed here, SEATRESTART_AUDIT_WHOLE_FILE)
    cursor, _why = _snapshot_cursor(tx, lh)
    if cursor is None:
        return None
    rs = R[seat] = {"source": READY, "ts": now, "session_id": cur.get("sessionId"), "pid": cur.get("pid"), "start": born,
                    "ticket": None, "ctx_tokens": (tx or {}).get("ctx_tokens"), "now": True, "busy": 0,
                    "reason": "he set the reset switch to ready", "cooldown_s": cfg["cooldown_s"], "state": "pending",
                    "cancel_after": lh[0] or (tx or {}).get("last_user_at") or now, "tx_offset": cursor,
                    "tx_path": transcript_for(cur, cfg)}
    act(do="restart_request", seat=seat, session_id=rs["session_id"], synthetic=True, why=rs["reason"])
    return rs


def _join_request(seat, cfg, rs, ro, now, act):
    """A forced restart is pending and the seat's own request has come: it joins, and is consumed, so source says request
    from here on (on a Conductor that makes it a goodbye: _goodbye, nothing cancels or waits). The fields a goodbye
    carries come with it: its cursor, so what he sent after goodbye reaches the next window, and its closeout."""
    req = ro["request"](seat)
    if not (req and req.get("ts") is not None and req.get("ts") != rs.get("req_ts")
            and req.get("session_id") == rs.get("session_id") and now - float(req["ts"]) <= cfg["request_max_age_s"]):
        return
    # his own request stands even if a compaction would cancel the forced one: source no longer says size
    rs.update(req_ts=req["ts"], ticket=req.get("ticket") or rs.get("ticket"), source="request", work_from=req["ts"])
    # and no longer the hard limit's: a kept hard flag made the kill want a size the pending side no longer asks for, so
    # a compacted window was claimed and refused every tick, drained for ever (GPT review 2026-11-01 #3)
    rs.pop("hard", None)
    for k in ("tx_offset", "tx_path", "closeout", "gaps"):
        if req.get(k) is not None:
            rs[k] = req[k]
    if req.get("input_ts") is not None:
        rs["cancel_after"] = float(req["input_ts"])
    if req.get("handoff") is True:
        rs["handoff"] = True
    if req.get("now") is True:
        rs["now"] = True    # the joined restart keeps the --now quiet and the held messages (review 2026-11-02 P2)
    if req.get("deferred") is True:
        rs["deferred"] = True
        rs.setdefault("drained", {}).update({h["id"]: h.get("desc") or "" for h in req.get("helpers") or []})
    act(do="restart_request", seat=seat, ticket=req.get("ticket"), session_id=req.get("session_id"),
        req_ts=req["ts"], why="the seat's own request joins the forced restart: %s" % req.get("reason"))


def _fail(rs, seat, cls, why, now, act):
    rs.update(state="failed", why=why, ended_at=now, cooldown_until=now + rs.get("cooldown_s", DEFAULTS["cooldown_s"]))
    act(do="alarm", kind="restart:%s:%s" % (seat, cls), seat=seat, ticket=rs.get("ticket"), note=True,
        why="seat restart of %s FAILED (%s): %s" % (seat, cls, why))


def _one(seat, cfg, R, st, obs, sessions, now, apply, act):
    ro = obs["seat_restart"]
    rs = R.get(seat) or {}
    if rs.get("alarm_pending"):          # a failure execute() met (it cannot alarm itself)
        why = rs.pop("alarm_pending")
        act(do="alarm", kind="restart:%s:execute" % seat, seat=seat, ticket=rs.get("ticket"), note=True, why=why)
    named = _find(sessions, SM.names_of(cfg))
    cur = named[0] if len(named) == 1 else None
    state = rs.get("state")
    _refused_alarm(seat, st, ro, cur, now, act)

    if state not in ACTIVE:
        req = ro["request"](seat)
        if req and req.get("ts") is not None and req.get("ts") != rs.get("req_ts"):
            ts = float(req["ts"])
            new = {"source": "request", "ts": ts, "req_ts": req["ts"], "session_id": req.get("session_id"),
                   "pid": req.get("pid"), "start": req.get("start"), "ticket": req.get("ticket"), "reason": req.get("reason"), "busy": 0,
                   "cooldown_s": cfg["cooldown_s"],
                   # the cancel window opens at the input that asked for the restart (his goodbye), not at the
                   # request's own time minutes later (blind review 2026-10-29 P0-1); tx_offset is the byte cursor
                   # just past that input, so every later record is read in full, never through a tail (P0-2)
                   "cancel_after": float(req["input_ts"]) if req.get("input_ts") is not None else ts,
                   "tx_offset": req.get("tx_offset"), "tx_path": req.get("tx_path"),
                   "closeout": req.get("closeout"), "gaps": req.get("gaps")}
            if req.get("deferred") is True:
                new["deferred"] = True
                new["drained"] = {h["id"]: h.get("desc") or "" for h in req.get("helpers") or []}
            if req.get("handoff") is True:
                new["handoff"] = True
            if req.get("now") is True:
                new["now"] = True
            act(do="restart_request", seat=seat, ticket=req.get("ticket"), session_id=req.get("session_id"),
                req_ts=req["ts"], why="%s by %s: %s" % ("DEFERRED (only the kill waits)" if new.get("deferred")
                                                        else "requested", seat, req.get("reason")))
            R[seat] = new
            if req.get("seat") not in (None, seat):
                return _cancel(new, seat, cfg, "request is for seat %s" % req.get("seat"), now, act)
            if now - ts > cfg["request_max_age_s"]:
                return _cancel(new, seat, cfg, "request is %d s old (stale)" % (now - ts), now, act)
            if cur is None or cur.get("sessionId") != req.get("session_id"):
                return _gone(seat, cfg, new, obs, ro, now, act, "request names session %s, the seat runs %s" % (
                    req.get("session_id"), (cur or {}).get("sessionId") or "none/ambiguous"))
            spin = _handoff_spin(seat, cfg, new, rs, ro, now, act)
            if spin:
                return _cancel(new, seat, cfg, spin, now, act)
            new["state"] = "pending"
            rs = new
        elif cur and _mode(seat, cfg, ro, cur)["mode"] == RM.READY and (state != "failed" or rs.get("cooldown_until", 0) <= now):
            rs = _ready_pending(seat, cfg, R, ro, cur, ro["tx"](seat, cur), now, act)
            if rs is None:
                return
        elif (cfg.get("backstop") and cur and rs.get("cooldown_until", 0) <= now
              and (cur.get("status") == "idle" or _busy_on(cfg))):
            tx = ro["tx"](seat, cur)
            if not tx or tx.get("ctx_tokens") is None or tx["ctx_tokens"] < cfg["backstop_ctx_tokens"]:
                return
            if _hold_stands(seat, cfg, st, ro, cur, tx, now, act):
                return
            if _busy_on(cfg):
                _tell_once(seat, cfg, st, ro, cur, tx, now, apply, act)
            hard = _hard_on(cfg) and tx["ctx_tokens"] >= cfg["backstop_hard_tokens"]
            if hard:
                rs = _hard_pending(seat, cfg, R, st, ro, cur, tx, now, act)
                if rs is None:
                    return
                return _pending(seat, cfg, rs, st, obs, ro, cur, now, act)
            if cur.get("status") != "idle":
                return
            # the quiet line: no message of his waits and no reply runs, so the window may go before the hard line
            quiet = bool(cfg.get("backstop_quiet_tokens")) and tx["ctx_tokens"] >= cfg["backstop_quiet_tokens"]
            idle_need = cfg["backstop_quiet_idle_s"] if quiet else cfg["backstop_idle_s"]
            if tx.get("last_kind") != "assistant_end" or now - (tx.get("last_at") or now) < idle_need:
                return
            # the cursor is the END of the tx reading this backstop was judged on (blind review 3 P0-2, P1-3): an input
            # that predates it cannot cancel, and one that lands after it, even before the last_human read, always does
            lh = ro["last_human"](seat, cur) if callable(ro.get("last_human")) else None
            if lh is None:
                return                           # unreadable or malformed transcript: no backstop (fail closed)
            cursor, _why = _snapshot_cursor(tx, lh)
            if cursor is None:
                return                           # fail closed: no restart is created, so none is cancelled each tick
            # a window the owner talks to (the Conductor) is backstopped only after he has typed nothing for
            # backstop_human_idle_s, by that same read; no readable human message -> no backstop (never kill a conversation)
            hi = 0 if quiet else (cfg.get("backstop_human_idle_s") or 0)
            if hi and (lh[0] is None or now - lh[0] < hi):
                return
            if quiet and (lh[0] is None or lh[0] > (tx.get("last_at") or 0)):
                return                           # his last message has no ended turn after it: it waits (fail closed)
            hs = ro["helpers"](seat, cur)
            if hs is None or any(h.get("alive") for h in hs):
                return
            born = _born(ro, cur)                # the window's own registration names its birth (review4 #1)
            if born is None or ro["start"](cur.get("pid")) != born:
                return
            rs = R[seat] = {"source": "backstop", "ts": now, "session_id": cur.get("sessionId"), "pid": cur.get("pid"),
                            "start": born,
                            "ticket": None, "quiet": quiet,
                            "reason": ("quiet restart: context %d tokens >= %d, turn ended %d s ago, his last message "
                                       "answered" % (tx["ctx_tokens"], cfg["backstop_quiet_tokens"], now - tx["last_at"]))
                            if quiet else "backstop: context %d tokens >= %d, idle %d s" % (
                                tx["ctx_tokens"], cfg["backstop_ctx_tokens"], now - tx["last_at"]),
                            "busy": 0, "cooldown_s": cfg["cooldown_s"], "state": "pending",
                            # the whole transcript is scanned for a human input after the last one this read saw
                            "cancel_after": lh[0] or tx.get("last_user_at") or now, "tx_offset": cursor,
                            "tx_path": transcript_for(cur, cfg)}
            act(do="restart_request", seat=seat, session_id=rs["session_id"], synthetic=True, why=rs["reason"])
        else:
            return

    state = rs["state"]
    if state == "pending" and rs.get("hard") and cur and cur.get("sessionId") == rs.get("session_id"):
        tx = ro["tx"](seat, cur)         # a tell that could not go at the crossing is still owed
        if tx and tx.get("ctx_tokens") is not None:
            _tell_once(seat, cfg, st, ro, cur, tx, now, apply, act)
    if state == "pending":
        return _pending(seat, cfg, rs, st, obs, ro, cur, now, act)
    if state == "claimed":
        rec = ro["killed"](seat) if ro.get("killed") else None    # a crash between the kill and the state save
        if (rec and not rec.get("aborted") and rec.get("old_alive") is False and rec.get("session_id") == rs.get("session_id")
                and (rec.get("killed_at") or 0) >= rs.get("ts", 0)):
            rs.update(state="killed", killed_at=rec["killed_at"], kill="reconciled from the killed record",
                      window_s=rec.get("window_s"))
            act(do="restart_hold", seat=seat, why="claimed restart found killed at %s (state reconciled)" % _iso(
                rec["killed_at"]))
            return
        if now - rs.get("claimed_at", now) > cfg["claimed_max_s"]:
            _fail(rs, seat, "claimed", "claimed at %s but the kill never executed" % _iso(rs["claimed_at"]), now, act)
        return
    if state == "killed":
        new = [s for s in named if s.get("sessionId") != rs.get("session_id")]
        if new:
            mk = ro["intile"](seat, rs["killed_at"])
            rs.update(state="relaunched", new_session=new[0].get("sessionId"), new_pid=new[0].get("pid"),
                      relaunched_at=now, how=(mk.get("by") or "in-tile") if mk else ("fallback" if rs.get("fallback_at") else "?"))
            act(do="restart_relaunched", seat=seat, ticket=rs.get("ticket"), session_id=rs["new_session"],
                why="new %s window (%s) %d s after the kill" % (seat, rs["how"], now - rs["killed_at"]))
            state = "relaunched"         # no tick lost: an armed window is verified, and rung, by this one
        else:
            since = now - rs["killed_at"]
            # the give-up deadline never falls inside the tile window written at the kill, even if the config shrank (review6)
            deadline = max(cfg["intile_wait_s"] + cfg["verify_s"], rs.get("window_s") or 0)
            if not rs.get("fallback_at") and since >= cfg["intile_wait_s"] and not ro["intile"](seat, rs["killed_at"]):
                argv = fallback_argv(seat, cfg.get("machine"))
                if not argv:             # fail only at the deadline: until then a tile may still claim (review5 #1)
                    if since >= deadline:
                        return _fail(rs, seat, "relaunch", "no in-tile relaunch and no fleet launcher to fall back on",
                                     now, act)
                    return
                rs["fallback_at"] = now
                act(do="restart_fallback", seat=seat, argv=argv, killed_at=rs["killed_at"],
                    why="no in-tile relaunch %d s after the kill: opening a new %s tile" % (since, seat))
                return
            if since >= deadline:
                _fail(rs, seat, "relaunch", "no new %r window %d s after the kill" % (cfg["session_name"], since), now,
                      act)
            return
    if state == "relaunched" and cfg.get("kind") == "conductor":
        # no doorbell: the fresh window proves itself by ending its first turn (its wake read) after the kill
        mine = [s for s in named if s.get("sessionId") == rs.get("new_session")]
        if not mine:                     # the fresh window died in its first turn and a replacement carries the wake
            next_ = [s for s in named if s.get("sessionId") != rs.get("session_id")]
            if next_:
                rs.update(new_session=next_[0].get("sessionId"), new_pid=next_[0].get("pid"), relaunched_at=now)
                mine = next_[:1]
        tx = ro["tx"](seat, mine[0]) if mine else None
        # any ended turn since the kill, not only a last record: he may answer it before the next tick reads it
        ended = tx and max((tx.get("last_at") or 0) if tx.get("last_kind") == "assistant_end" else 0,
                           tx.get("end_at") or 0)
        proof = "ended its first turn"
        # a question card open since the kill: the first turn waits on him and writes nothing however long he takes
        # (2026-12-24: a live window was failed at arm_s under its card). The window ran, and it is asking.
        if not ended and tx and tx.get("open_tool") == "AskUserQuestion":
            ended, proof = tx.get("last_at"), "put a question card to him"
        if ended and ended >= rs.get("killed_at", 0):
            rs.update(state="verified", ended_at=now, cooldown_until=now + cfg["cooldown_s"])
            act(do="restart_verified", seat=seat, ticket=rs.get("ticket"), note=takes_note(rs.get("ticket")),
                evidence="fresh %s window %s (pid %s) %s at %s" % (
                    seat, rs["new_session"], rs.get("new_pid"), proof, _iso(ended)))
        elif now - rs["relaunched_at"] >= cfg["arm_s"] and not (
                tx and (tx.get("last_at") or 0) >= rs.get("killed_at", 0) and now - tx["last_at"] < cfg["arm_s"]):
            # danger guarded: a window that died or hung in its first turn. A window whose transcript moved within
            # arm_s is working it (2026-11-26: a live Conductor window ended its first turn 40 min after the kill).
            _fail(rs, seat, "firstturn", "the new window %s never ended its first turn in %d s" % (
                rs.get("new_session"), cfg["arm_s"]), now, act)
        return
    if state == "relaunched":
        armed = ro["armed"](seat) or {}
        # armed, still alive after it, and a transcript that can say so: no reading is no proof
        mine = [s for s in named if s.get("sessionId") == rs.get("new_session")]
        tx = ro["tx"](seat, mine[0]) if mine else None
        if armed.get("session_id") and armed.get("session_id") == rs.get("new_session") and mine \
                and tx and not tx.get("api_end"):
            rs.update(state="verified", ended_at=now, cooldown_until=now + cfg["cooldown_s"])
            act(do="restart_verified", seat=seat, ticket=rs.get("ticket"), note=takes_note(rs.get("ticket")),
                evidence="fresh %s window %s (pid %s), doorbell armed at %s" % (
                    seat, rs["new_session"], rs.get("new_pid"), armed.get("armed_at")))
            _fresh_owed(st, seat)
        elif now - rs["relaunched_at"] >= cfg["arm_s"]:
            _fail(rs, seat, "rearm", "the new window %s %s in %d s" % (rs.get("new_session"), (
                "died on an API error" if (tx or {}).get("api_end") else "is gone" if not mine
                else "has an unreadable transcript" if not tx else "never armed its doorbell"), cfg["arm_s"]), now, act)


def _fresh_owed(st, seat):
    """A restart ends in work. The stall clock, the backoff and the give-up belong to the dead window: without this a
    fresh window with a full queue waits them out (2026-11-01: 4 m 23 s of 424 ready, and the owner saw it). The Dispatcher's
    pass over the seat runs right after this one in the same tick and rings it, or finds the queue empty."""
    ss = (st.setdefault("seats", {})).setdefault(seat, {})
    for k in ("cooldown_until", "nh_until", "nh_tickets", "nh_streak"):
        ss.pop(k, None)
    ss["idle_since"] = 0


def _is_helper_notice(r):
    """A record of a helper's completion notice, in any of the three shapes the transcript holds one."""
    a = r.get("attachment") or {}
    if (r.get("origin") or {}).get("kind") == "task-notification" or a.get("commandMode") == "task-notification":
        return True
    body = _text(r) or a.get("prompt") or r.get("content") or ""
    return isinstance(body, str) and body.lstrip().startswith("<task-notification>")


def _goodbye(cfg, rs):
    """Is this the Conductor's goodbye restart? Owner 2026-11-01: "I want a goodbye that cannot be interrupted by text.
    Period. Additional text is just written to a handoff but does not stop the countdown. And the countdown should be
    thirty seconds." Then, the same morning: "I now want a goodbye that fires instantly. No waiting at all." So no input
    of any kind cancels, delays or fails it: goodbye_quiet_s (0) runs from the request, then the
    window is killed, mid-reply if need be. What came after goodbye reaches the next window (_log_after_goodbye, wake).
    Only a live helper, the bridge or PAUSE still holds it; a leftover background command held one 14 minutes and ends
    with the window instead."""
    return cfg.get("kind") == "conductor" and rs.get("source") == "request"


def his_goodbye(rs):
    """His own goodbye goes at once, whatever stands in the input box or was typed a moment ago. The kill still saves what
    the box shows, when it can. MEASURED 2026-12-30: his goodbye was held for 6 minutes by "he typed in the window 0 s
    ago", and each word he typed to ask why held it again. His words: "NO. Make goodbye immediate when I type it. No
    waiting." A handoff or a restart that a program asked for still waits for his draft."""
    return rs.get("ticket") == "GOODBYE" and rs.get("source") == "request"


def _waits_out_notice(rs):
    """A restart that a machine notice (a run's end, a Monitor event, Stop hook feedback) delays to the notice turn's
    end and never cancels: a drain, the hard line, the quiet line and the soft backstop. MEASURED 2026-12-20 18:39Z:
    a soft backstop of the Conductor at 180,947 tokens was cancelled by a "Stop hook feedback" notice, and with him back
    at the desk no size line armed again (205,627 tokens at 19:16Z)."""
    return (rs.get("deferred") is True or rs.get("hard") is True or rs.get("quiet") is True
            or rs.get("source") == "backstop")


def cursor_verdict(cfg, rs, sc, now, track=True):
    """Judge one full read of the window's transcript from rs's byte cursor (cursor_scan's dict, or None).
    -> ("cancel", why) | ("hold", why) | ("ok", None).

    A goodbye (_goodbye) is a countdown from the request and reads nothing else. A Conductor restart of any other source
    keeps the quiet rule: goodbye_quiet_s of transcript silence on two clocks, the newest record timestamp after the
    cursor and the Dispatcher's own clock since it last saw the file grow (rs seen_size / quiet_since, so a transcript
    clock that runs backwards cannot shorten it, review 2 P0-3); any input or malformed record cancels; a torn last
    record holds. A drain or a hard-limit restart lets a helper's notice through (_is_helper_notice): the notice runs a
    turn, and the kill waits for that turn's end. The owner's machine idle clock is never read (owner 2026-10-30: "I really, really need you to strip
    "when I come back to the machine" as an event for anything changing.").
    A doorbell seat keeps the old rule: only his input cancels; no cursor -> its tail check alone."""
    if _goodbye(cfg, rs):
        left = (cfg.get("goodbye_quiet_s") or 0) - (now - rs.get("ts", now))
        return ("hold", "goodbye countdown: %d s left" % left) if left > 0 else ("ok", None)
    conductor = cfg.get("kind") == "conductor"
    off = rs.get("tx_offset")
    if off is None:
        return ("hold", "no transcript cursor on a Conductor restart (cannot prove nothing came after the goodbye)") \
            if conductor else ("ok", None)
    if sc is None:
        return "hold", "transcript cursor scan UNMEASURED (unreadable, missing, or shorter than the cursor)"
    if sc.get("human"):
        r = sc["human"][-1]
        return "cancel", "new input in the window at %s, after the cursor (cursor scan): %s" % (
            _iso(_ts(r.get("timestamp"))), _text(r)[:80])
    # a drain waits for helpers to finish, and a hard-limit restart waits for the next ended turn (owner 2026-11-20):
    # a helper's notice only runs one more turn, so it voids neither; the kill waits for that turn's end (_pending).
    # Every other input still cancels (RIMMANDRAKE_DEFER_HARD_RESTART_ON_HELPER_NOTICE_NOT_CANCEL: 99 of 184 hard-limit
    # restarts were cancelled by notices, 2026-11-22..29, and each re-armed and waited its grace again)
    # A quiet restart (RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, part 4) is the same:
    # MEASURED 2026-12-05 by quiet_restart_replay.py over 25 Conductor windows, 39 of 47 quiet requests were cancelled by
    # a machine notice (a Monitor event, a run's end), so it never fired. His input still cancels it (sc["human"], above).
    notice_ok = _waits_out_notice(rs)
    inputs = [r for r in sc.get("inputs") or [] if not (notice_ok and _is_helper_notice(r))]
    if conductor and inputs:
        r = inputs[-1]
        return "cancel", "input after the goodbye (any input cancels a Conductor restart): %s %s" % (
            r.get("type"), (_text(r) or str(r.get("content") or ""))[:80])
    if sc.get("malformed"):
        return "cancel", "malformed transcript record after the cursor (%s): fail closed" % sc["malformed"]
    if sc.get("torn"):
        return "hold", "transcript record being written (%s)" % sc["torn"]
    if not conductor:
        return "ok", None
    q = cfg.get("goodbye_quiet_s") or 0
    since = rs.get("quiet_since")
    if track and (since is None or sc.get("size") != rs.get("seen_size")):
        since = rs["quiet_since"] = now if since is not None else rs.get("cancel_after", rs.get("ts", now))
        rs["seen_size"] = sc.get("size")
    elif not track and sc.get("size") != rs.get("seen_size"):
        return "hold", "the transcript grew since the last tick (%s -> %s bytes)" % (rs.get("seen_size"), sc.get("size"))
    anchor = max(rs.get("cancel_after", rs.get("ts", now)), sc.get("last_at") or 0, since if since is not None else now)
    if now - anchor < q:
        return "hold", "quiet window: %d s left of goodbye_quiet_s %d (last activity %s)" % (
            q - (now - anchor), q, _iso(anchor))
    return "ok", None


def _ring_taken(obs, seat, ring):
    """Has the doorbell taken this ring? decide runs before the tick's own ring check, so consumed_at can lag one tick."""
    return bool(ring.get("consumed_at")
                or (callable(obs.get("consumed")) and obs["consumed"](seat, ring.get("ring_id"))))


def _cancel(rs, seat, cfg, why, now, act):
    rs.update(state="cancelled", why=why, ended_at=now)
    act(do="restart_cancel", seat=seat, ticket=rs.get("ticket"), why=why)
    if _goodbye(cfg, rs):
        # GOODBYE_CANCEL_FIX_PEER_ATE_THE_NIGHT (2026-11-01): a goodbye cancelled with one journal line left his window
        # running all night. No text cancels one now (_goodbye); what still does is a fault the Conductor must see.
        act(do="alarm", kind="restart:%s:goodbye_cancelled" % seat, seat=seat, ticket=rs.get("ticket"), note=True,
            conductor_log=True, why="the goodbye restart of %s was CANCELLED and will not fire: %s. Ask for it again "
            "(seat_restart.py request) or restart the window by hand." % (seat, why))


def _gone(seat, cfg, rs, obs, ro, now, act, why):
    """The window a restart was asked for is not the seat's window. A Conductor window that died with his message
    unanswered is adopted, so the next window reads it (SEAT_RESTART_FIX_DEAD_WINDOW_UNREAD_LOST). Anything else is a
    cancel: a live pid is /clear or /resume, and a window that owes nothing may have been quit on purpose."""
    rs["state"] = "pending"
    if callable(ro.get("birth")) and rs.get("pid"):   # one reading: an unreadable window is never adopted as dead
        got, unread = ro["birth"](rs.get("pid"))
        alive = bool(unread) or got == rs.get("start")
    else:
        alive = ro["start"](rs.get("pid")) == rs.get("start") if callable(ro.get("start")) and rs.get("pid") else True
    if cfg.get("kind") != "conductor" or alive or rs.get("start") is None or not callable(ro.get("owed")):
        return _cancel(rs, seat, cfg, why, now, act)
    owed = ro["owed"](rs)
    if owed == []:
        return _cancel(rs, seat, cfg, why, now, act)
    if _find((obs.get("agents") or {}).get("sessions"), SM.names_of(cfg)):    # never a second window beside a live one
        _cancel(rs, seat, cfg, why, now, act)
        act(do="alarm", kind="restart:%s:orphan" % seat, seat=seat, ticket=rs.get("ticket"), note=True,
            why="%s window %s died with his message unanswered, and another window already runs: read %s after byte %s" % (
                seat, rs.get("session_id"), rs.get("tx_path"), rs.get("tx_offset")))
        return
    if obs.get("paused"):
        act(do="restart_hold", seat=seat, why="PAUSE: %s (dead window, message owed)" % obs["paused"])
        return
    rs.update(state="claimed", claimed_at=now, gen=rs.get("gen") or uuid.uuid4().hex[:12])
    act(do="restart_orphan", seat=seat, pid=rs.get("pid"), session_id=rs.get("session_id"), ticket=rs.get("ticket"),
        gen=rs["gen"], argv=relaunch_argv(seat, cfg, "the window died with his message unanswered", rs["gen"]),
        why="the window died with his message unanswered (%s)" % ("UNMEASURED" if owed is None else "%d owed" % len(owed)))


def _refused_alarm(seat, st, ro, cur, now, act):
    """A handoff the hook could not turn into a restart and the window did not put right: loud, once per refusal. The
    hook's own block told the window first; the hook clears the file when a request lands."""
    ref = ro["refused"](seat) if callable(ro.get("refused")) else None
    if not ref or not cur or ref.get("session_id") != cur.get("sessionId") or ref.get("ts") is None:
        return
    seen = st.setdefault("handoff_refused", {})
    wait = REFUSED_BUSY_ALARM_S if cur.get("status") == "busy" else REFUSED_ALARM_S
    if seen.get(seat) != ref["ts"] and now - ref["ts"] >= wait:
        seen[seat] = ref["ts"]
        act(do="alarm", kind="restart:%s:handoff_refused" % seat, seat=seat, note=True, conductor_log=True,
            raise_first="%s said HANDOFF READY and no restart followed." % seat,
            why="%s's handoff was refused and stands unanswered after %d s: %s" % (seat, now - ref["ts"],
                                                                                   str(ref.get("why"))))


def _handoff_spin(seat, cfg, new, old, ro, now, act):
    """-> why a handoff request is refused, or None. The cooldown guards only the backstop, and handoff.py passes a window
    with nothing in it (ALREADY HANDED OFF is rc 0), so a fresh window that hands off at once would restart for ever.
    A window made by a restart hands off inside the cooldown only if it took work; UNMEASURED refuses: no kill is safe."""
    born = old.get("killed_at") or old.get("spin_from")
    until = old.get("cooldown_until") or 0
    if (new.get("handoff") is not True and new.get("now") is not True) or not born or until <= now:
        return None
    if new.get("handoff") is not True and _goodbye(cfg, new):
        return None     # his goodbye is his word, never a spin: --now on it changes timing only (review 2026-11-02 P1)
    work = ro["work"](seat, born) if callable(ro.get("work")) else None
    if work is not None and new_work(work, None):
        return None
    new.update(spin_from=born, cooldown_until=until)
    why = "handoff from a window that has done no work since the restart at %s (cooldown to %s): no restart, or it spins" % (
        _iso(born), _iso(until))
    act(do="alarm", kind="restart:%s:handoff_spin" % seat, seat=seat, note=True, conductor_log=True,
        raise_first="%s handed off again with no work done." % seat, why=why)
    return why


PROC_ROOT = "/proc"
CODEX_LANE_UNIT = "rm-codex-lane-"     # codex_lane.py's worker units: also a systemd-run service, outside every window
# Every other systemd-run worker that works in a BENCH scratch clone, outside every window: whole jobs (whole_jobs.unit_of)
# and the Gemini outside reviewer (outside_reviewer_keeper.UNIT_PREFIX). Incident seats-20261207194315: both rang live.
RUN_UNITS = (DETACHED_UNIT, CODEX_LANE_UNIT, "rm-codex-job-", "rm-gemini-job-", "rm-gemini-outside-reviewer-")
DETACHED_CGROUP = re.compile(r"/(?:%s)[^/\n]+\.service(?=/|$)" % "|".join(map(re.escape, RUN_UNITS)), re.M)


def detached_run_in(c):
    """True when a process of a detached run or a codex-lane worker (its own rm-detached-*.service or
    rm-codex-lane-*.service: a window's kill leaves it running) has its cwd in clone `c`. A process that cannot be read counts as not there, so the clone rings."""
    pre = os.path.realpath(c)
    for d in glob.glob(os.path.join(PROC_ROOT, "[0-9]*")):
        try:
            cwd = os.path.realpath(os.readlink(os.path.join(d, "cwd")))
            if cwd != pre and not cwd.startswith(pre + os.sep):
                continue
            with open(os.path.join(d, "cgroup")) as f:
                if DETACHED_CGROUP.search(f.read()):
                    return True
        except OSError:
            continue
    return False


PROJECTS = os.path.expanduser("~/.claude/projects")     # every account's projects folder is a link to this one


def detached_transcripts():
    """The session transcripts (helpers' included) of the claude processes that live in a detached run's own service.
    What cannot be read is left out, so a clone that only it could vouch for rings."""
    sids = set()
    for d in glob.glob(os.path.join(PROC_ROOT, "[0-9]*")):
        try:
            with open(os.path.join(d, "cgroup")) as f:
                if not DETACHED_CGROUP.search(f.read()):
                    continue
            with open(os.path.join(d, "cmdline"), "rb") as f:
                argv = f.read().decode("utf-8", "replace").split("\0")
        except OSError:
            continue
        sids.update(v for k, v in zip(argv, argv[1:]) if k in ("--session-id", "--resume") and re.fullmatch(r"[0-9a-f-]{36}", v))
    return [p for sid in sorted(sids) for tail in (sid + ".jsonl", os.path.join(sid, "subagents", "*.jsonl"))
            for p in glob.glob(os.path.join(PROJECTS, "*", tail))]


def detached_run_works_in(c, transcripts):
    """True when a tool call in one of `transcripts` names clone `c`. A run that sits in its own clone works in a second
    one by `cd <clone> && ...` in single calls, so no process has its cwd there between them (incident
    seats-20261224224020). Only a call's input counts: a run that merely read the clone's name in an output does not."""
    tail = "/".join(str(c).split(os.sep)[-3:])                # scratch/<SEAT>/<name>: a call may write the home folder as ~
    names = re.compile(re.escape(tail) + r"(?![\w.-])")
    for p in transcripts:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                for line in f:
                    if tail not in line or '"tool_use"' not in line:
                        continue
                    try:
                        blocks = json.loads(line)["message"]["content"]
                    except (ValueError, KeyError, TypeError):
                        continue
                    if any(isinstance(b, dict) and b.get("type") == "tool_use"
                           and names.search(json.dumps(b.get("input"))) for b in blocks):
                        return True
        except OSError:
            continue
    return False


def seat_clones(seat):
    """-> [{path, risks, live_run?}] for the seat's own scratch clones (scratch_clone.py puts them under <scratch>/<SEAT>/),
    or None if they cannot be judged. Read only: nothing here deletes or releases a clone."""
    import monitor_read as MR
    try:
        import scratch_clone as SC
        base = SC.scratch_root() / seat
        if not base.is_dir():
            return []
        out, transcripts = [], None
        for c in sorted(base.iterdir()):
            if (c / ".git").exists():
                ans = MR.read_with_retry(lambda c=c: SC.clone_unlanded(c)[0], retries=1, label=str(c))
                if ans.ok:
                    risks = list(ans.value)
                else:
                    risks = ["unreadable: %s" % ans]
                row = {"path": str(c), "risks": risks}
                # asked after the read: a run that ends meanwhile rings. An unreadable clone rings whoever sits in it.
                if risks and not any(r.startswith("unreadable") for r in risks):
                    if detached_run_in(c):
                        row["live_run"] = True
                    else:
                        transcripts = detached_transcripts() if transcripts is None else transcripts
                        if detached_run_works_in(c, transcripts):
                            row["live_run"] = True
                out.append(row)
        return out
    except Exception as e:  # noqa: BLE001 - a blind reading alarms; it never holds or deletes
        return [{"path": "(all)", "risks": ["UNMEASURED: %r" % e]}]


def _clone_tidy(seat, rs, ro, act):
    """Pre-kill tidy, step 3 (owner 2026-11-02): the seat's scratch clones. Unlanded work is never deleted and never
    holds the kill (the clone outlives the window): it alarms by name and travels to the wake. A clone that a live
    detached run sits in or works in travels to the wake but does not alarm: the kill leaves that run at work
    (design/specs/2026-12-03-restart-tidy-live-run/boundary.md). A clean clone is left for scratch_reap. Read once per
    restart, at the claim: it costs a git status per clone."""
    if not callable(ro.get("clones")) or "clones" in rs:
        return
    cl = ro["clones"](seat) or []
    bad = [c for c in cl if c.get("risks")]
    rs["clones"] = {c["path"]: c["risks"] for c in bad}
    bad = [c for c in bad if not c.get("live_run")]
    if bad:
        act(do="alarm", kind="restart:%s:clone_unlanded" % seat, seat=seat, ticket=rs.get("ticket"), note=True,
            why="%s restarts with unlanded work in its scratch clone(s), kept, not deleted: %s" % (
                seat, "; ".join("%s (%s)" % (c["path"], ", ".join(c["risks"])) for c in bad)))


def _holders_line(rs, limit=400):
    """The holds without their fixes, cut to one line: the RAISE FIRST line names what holds, not only that it does."""
    why = rs.get("held_what") or rs.get("held_why") or "?"
    return why if len(why) <= limit else why[:limit - 3] + "..."


def _held_tell(seat, cfg, rs, st, now, act):
    """A held restart is SEEN (RIMMANDRAKE_PUBLISH_HELD_RESTART_LEDGER_LINE_SILENT_TWO_HOURS: 2 h 17 min held on
    2026-11-15, said only in the journal). Its first hold: one Conductor-log line. Held past the bound (held_tell_s
    from the request for a HANDOFF READY or a goodbye, else hold_alarm_s from the first hold): one alarm, the fixed id
    restart:<seat>:held, into the Conductor log too. Once each per restart: a new restart's hold is new news, so the
    Dispatcher's per-kind repeat limit is cleared for it, and never re-said every tick."""
    alarms = st.setdefault("alarms", {})
    why = rs.get("held_why") or "?"
    if not rs.get("held_logged"):
        rs["held_logged"] = now
        alarms.pop("restart:%s:held_first" % seat, None)
        act(do="alarm", kind="restart:%s:held_first" % seat, seat=seat, note=False, conductor_log=True,
            raise_first="%s's restart (%s) is held by: %s. It goes by itself once this clears." % (
                seat, rs.get("ticket") or rs.get("source"), _holders_line(rs)),
            why="seat restart of %s held: %s" % (seat, why))
    told = rs.get("handoff") is True or _goodbye(cfg, rs)
    bound, start = (cfg["held_tell_s"], rs.get("ts") or now) if told else (cfg["hold_alarm_s"], rs["held_since"])
    if rs.get("held_alarmed") or now - start < bound:
        return
    rs["held_alarmed"] = now
    alarms.pop("restart:%s:held" % seat, None)
    act(do="alarm", kind="restart:%s:held" % seat, seat=seat, ticket=rs.get("ticket"), note=True, conductor_log=True,
        raise_first=("%s said HANDOFF READY or goodbye %d min ago and is still not restarted; held by: %s."
                     % (seat, (now - start) // 60, _holders_line(rs))
                     if told else "%s's restart has been held %d min by: %s." % (seat, (now - start) // 60,
                                                                                 _holders_line(rs))),
        why="seat restart of %s held %d s: %s" % (seat, now - rs["held_since"], why))


def _pending(seat, cfg, rs, st, obs, ro, cur, now, act):
    rec = ro["killed"](seat) if ro.get("killed") else None
    if (rec and not rec.get("aborted") and rec.get("old_alive") is False and rec.get("killed_at")
            and rec.get("req_ts") == rs.get("ts") and rec.get("session_id") == rs.get("session_id")
            and rec["killed_at"] >= rs.get("ts", 0)):        # the tick that wrote it died before saving: the record is the claim
        rs.update(state="killed", killed_at=rec["killed_at"], kill="reconciled from the killed record",
                  window_s=rec.get("window_s"), gen=rec.get("gen") or rs.get("gen"))
        act(do="restart_hold", seat=seat, why="pending restart found killed at %s (state reconciled)" % _iso(rec["killed_at"]))
        return
    if rs.get("source") in FORCED and cfg.get("backstop") is not True:
        return _cancel(rs, seat, cfg, "the backstop is off for this seat: a pending forced restart does not outlive it", now, act)
    if cur is None or cur.get("sessionId") != rs.get("session_id"):
        return _gone(seat, cfg, rs, obs, ro, now, act,
                     "the window's session changed or is gone (%s)" % ((cur or {}).get("sessionId")))
    if cfg.get("kind") == "conductor" and rs.get("source") in FORCED:
        _join_request(seat, cfg, rs, ro, now, act)   # before anything that cancels: his goodbye must not wait a tick
    tx = ro["tx"](seat, cur)
    if rs.get("source") in FORCED and _hold_stands(seat, cfg, st, ro, cur, tx, now, act):
        return _cancel(rs, seat, cfg, "he set the reset switch to hold: this context restart stands down", now, act)
    if rs.get("source") == READY and _mode(seat, cfg, ro, cur)["mode"] != RM.READY:
        return _cancel(rs, seat, cfg, "he took the reset switch off ready", now, act)
    after = rs.get("cancel_after", rs["ts"])
    goodbye = _goodbye(cfg, rs)
    if not goodbye and tx and tx.get("last_user_at") and tx["last_user_at"] > after:
        return _cancel(rs, seat, cfg, "new input in the window at %s, after the request" % _iso(tx["last_user_at"]), now,
                       act)
    hard = rs.get("hard") is True
    size = (tx or {}).get("ctx_tokens")
    sized = rs.get("source") in FORCED   # restarted for its size, so the size must stand until the kill
    if sized and size is not None:
        line = _size_line(cfg, rs)
        if size < line:
            _context_memo(st, seat, cur).pop("hard_since", None)
            return _cancel(rs, seat, cfg, "context fell to %d tokens, under %d (compacted): no restart owed" % (size, line),
                           now, act)
        rs["ctx_tokens"] = size
    if hard:
        _join_request(seat, cfg, rs, ro, now, act)   # the seat answered the tell
        hard = rs.get("hard") is True                # joined: an ordinary request from here on
    sc = None
    if rs.get("tx_offset") is not None:
        try:
            sc = ro["cursor"](seat, cur, rs) if callable(ro.get("cursor")) else None
        except Exception:  # noqa: BLE001 - an unreadable transcript holds (cursor_verdict: sc None)
            sc = None
    verdict, cursor_why = cursor_verdict(cfg, rs, sc, now)
    if verdict == "cancel":
        return _cancel(rs, seat, cfg, cursor_why, now, act)
    cursor_hold = cursor_why if verdict == "hold" else None
    # SEAT_RESTART_FIX_KILL_AFTER_NEW_WORK (Codex review 2026-10-29 P1 1): machine input no longer cancels (0cf054ade8),
    # so a seat that took a ticket after its request and then idled on external input would be killed mid-ticket.
    # Its own ledger says so: any claim/start/lease take after the request voids it. Unreadable -> held below.
    # A drain (CLOSEOUT_TRAP_FIX_HELPERS_ALWAYS_ALIVE): helpers write to the seat's own shard under the seat's name, and
    # nothing there tells them from the seat. So while one runs nothing counts, and the clock for new work starts where
    # the last helper stopped writing. The seat's own `next` refuses meanwhile (drain_of).
    hs = ro["helpers"](seat, cur)
    live = [h for h in hs or [] if h.get("alive")]
    deferred = rs.get("deferred") is True
    instant = rs.get("now") is True      # `request --now`: the window vouched it is at its boundary
    if live:                             # the wake lists them whatever they became: a helper's result dies with it
        seen = rs.setdefault("drained", {})
        seen.update({h["id"]: h.get("desc") or "" for h in live})
    if deferred and hs:
        # the shard has whole seconds: the second a helper last wrote in is its own, never the seat's
        rs["work_from"] = max([rs.get("work_from", rs["ts"])] + [int(h.get("last_at") or 0) + 1 for h in hs])
    work = ro["work"](seat, rs.get("work_from", rs["ts"])) if ro.get("work") else None
    nw = None if deferred and (live or hs is None) else new_work(work, rs.get("ticket"), drain=deferred)
    if nw and not sized and rs.get("source") != READY and not goodbye:  # forced: taking work is exactly what a busy window does, and the limit stands
        return _cancel(rs, seat, cfg, _work_why(nw), now, act)
    if not goodbye and not instant and now - rs["ts"] < cfg["grace_s"]:
        act(do="restart_hold", seat=seat, why="grace: %d s left" % (cfg["grace_s"] - (now - rs["ts"])))
        return
    holds = [cursor_hold] if cursor_hold else []
    if hs is None:
        holds.append("helper inventory UNMEASURED (transcript or a subagent file unreadable)")
    if live:
        holds.append("helper(s) alive: %s" % helper_names(live))
        stale = [h for h in live if now - (h.get("last_at") or now) > cfg["helper_stale_s"]]
        if stale:
            act(do="alarm", kind="restart:%s:helper_stale" % seat, seat=seat, note=True,
                why="helper(s) of %s look alive but silent > %d s: %s (held, never read as dead)" % (
                    seat, cfg["helper_stale_s"], ", ".join(h["id"] for h in stale)))
    if work is None:
        holds.append("the seat's ledger shard is UNMEASURED (cannot tell whether it took new work)")
    # the refusal the deferral skipped, and the lines any window appends after its request: every source but a size
    # restart (bring-back and a goodbye never passed a refusal at all) holds until the shard is on origin (GPT review
    # 2026-11-01 #5); a size restart's lines stay in the clone for the next window there
    # ... and the kill's re-check publishes those lines itself (publish_owed_shard), so they hold only while that
    # cannot run (UNMEASURED) or was just refused (shard_refused, retried after SHARD_RETRY_S)
    shard_owed = None
    if rs.get("source") not in UNCLOSED and hs is not None and not live and callable(ro.get("shard")):
        unpub = ro["shard"](seat)
        ref = rs.get("shard_refused") or {}
        if not unpub:
            rs.pop("shard_refused", None)
        elif unpub.startswith("UNMEASURED") or now - (ref.get("at") or -1e18) < SHARD_RETRY_S:
            holds.append(ref.get("why") or "ledger shard unpublished: %s" % unpub)
        else:
            shard_owed = unpub
    bh = bridge_hold(seat, ro["bridge"](seat) or {}, cur.get("pid"), ro.get("ppid"))
    if bh:
        holds.append(bh)
    gh = game_hold(seat, ro["game"](seat), now, cfg["game_hold_s"])
    if gh:
        holds.append(gh)
    if obs.get("paused"):
        holds.append("PAUSE: %s" % obs["paused"])
    ss = (st.get("seats") or {}).get(seat) or {}
    ring = ss.get("ring")
    if ring and not _ring_taken(obs, seat, ring):    # taken means read: only a ring still in the inbox can wake the window
        if rs.get("handoff") is True:
            act(do="withdraw", seat=seat, ring_id=ring["ring_id"], pending=dict(ring),
                why="the seat handed off: its waiting ring is withdrawn")
            ss.pop("ring")
        else:
            holds.append("doorbell ring in flight")
    if ss.get("recover"):
        holds.append("Dispatcher recovery in flight")
    if sized and size is None:
        holds.append("no context reading (blind, or just compacted)")
    if callable(ro.get("pending")):
        p = ro["pending"](seat, cur)
        if not goodbye:                  # a goodbye does not wait for this window's commands: they end with it
            holds += ["pending input or background work UNMEASURED"] if p is None else p
    if not holds and not his_goodbye(rs) and callable(ro.get("draft")):      # it starts a PowerShell, so only once nothing else holds
        try:
            why = draft_hold(seat, cfg, rs, ro["draft"](seat, cur), now)
        except Exception as e:  # noqa: BLE001 - a reader that broke could not look, and must not end the tick
            why = "could not look at the input box: %s: %s" % (type(e).__name__, e)
        if why:
            holds.append(why)
    memo = _context_memo(st, seat, cur) if hard else {}
    if hard:
        memo.setdefault("hard_since", rs["ts"])
    if holds:
        if shard_owed:
            holds.append("ledger shard unpublished: %s (the restart publishes it itself once the rest clears)" % shard_owed)
        rs.setdefault("held_since", now)
        rs["held_why"] = hold_fixes(holds)
        rs["held_what"] = "; ".join(holds)
        _held_tell(seat, cfg, rs, st, now, act)
        if hard:
            _no_boundary(seat, cfg, memo, now, act, "; ".join(holds))
        act(do="restart_hold", seat=seat, why="; ".join(holds))
        return
    rs.pop("held_since", None)
    rs.pop("held_why", None)
    rs.pop("held_what", None)
    quiet = goodbye or (cur.get("status") == "idle" and tx and killable_turn(tx)
                        and now - (tx.get("last_at") or now) >= cfg["now_quiet_s" if instant else "quiet_s"])
    # a helper's last notice wakes a drain, a ring taken just before a handoff runs its turn out: neither fails the request
    if not quiet and (deferred or instant or rs.get("handoff") is True) and not hard:
        rs.setdefault("busy_since", now)
        why = "no boundary yet (status %s, last record %s)" % (cur.get("status"), (tx or {}).get("last_kind", "unreadable"))
        if now - rs["busy_since"] >= cfg["hold_alarm_s"] and not rs.get("held_alarmed"):
            rs["held_alarmed"] = now
            act(do="alarm", kind="restart:%s:held" % seat, seat=seat, ticket=rs.get("ticket"), note=True,
                conductor_log=True, raise_first="%s's restart never found a quiet boundary." % seat,
                why="deferred restart of %s never reached a boundary in %d s: %s" % (seat, now - rs["busy_since"], why))
        act(do="restart_hold", seat=seat, why=why)
        return
    if not quiet and (hard or rs.get("quiet") is True or rs.get("source") == "backstop"):
        # the window working on is what this limit waits out: no fail, no kill. A quiet restart and a soft backstop wait
        # out a machine notice's turn the same way (part 4, _waits_out_notice): his input cancels them, a notice does not
        why = "no boundary yet (status %s, last record %s)" % (cur.get("status"), (tx or {}).get("last_kind", "unreadable"))
        if hard:
            _no_boundary(seat, cfg, memo, now, act, why)
        act(do="restart_hold", seat=seat, why=why)
        return
    if not quiet:
        rs["busy"] = rs.get("busy", 0) + 1
        why = "window not quiet (status %s, last record %s) %d/%d" % (
            cur.get("status"), (tx or {}).get("last_kind", "unreadable"), rs["busy"], cfg["busy_ticks"])
        if rs["busy"] >= cfg["busy_ticks"]:
            return _fail(rs, seat, "busy", why, now, act)
        act(do="restart_hold", seat=seat, why=why)
        return
    if rs.get("pid") is not None and cur.get("pid") != rs["pid"]:
        return _cancel(rs, seat, cfg, "the window's pid %s is not the requester's %s" % (cur.get("pid"), rs["pid"]), now,
                       act)
    _clone_tidy(seat, rs, ro, act)
    ss.pop("ring", None)                 # a taken ring dies with the window it reached: nothing is left to verify
    rs.update(state="claimed", claimed_at=now, pid=cur.get("pid"), gen=rs.get("gen") or uuid.uuid4().hex[:12])
    act(do="restart_kill", seat=seat, pid=cur.get("pid"), session_id=rs["session_id"],
        session_name=cfg["session_name"], session_names=SM.names_of(cfg), ticket=rs.get("ticket"), gen=rs["gen"],
        argv=relaunch_argv(seat, cfg, rs.get("reason") or "ticket ended", rs["gen"]),
        why="%s: grace over, nothing held, window quiet" % rs.get("source"))


# ---------------------------------------------------------------------------------------------------------------------
# execute

def _proc_read(pid):
    """-> ("ok", state letter, birth) | ("gone", None, None) | ("unknown", why, None).

    On Linux that is `/proc/<pid>/stat` fields 3 and 22 (start time in clock ticks), and ONLY /proc: a ps fallback there
    re-read the birth in epoch seconds against a start saved in ticks, so a running process read as dead
    (RIMMANDRAKE_READ_UNREADABLE_PID_AS_UNKNOWN_NOT_DEAD_YET). Where there is no `/proc` (a Mac) it is
    `ps -o state= -o lstart=`, and the birth is epoch seconds; the number is only ever compared with another reading
    from the same machine, so the unit does not travel. "gone" is measured (no such pid); "unknown" is a reading that
    failed (EACCES, EIO, a torn line, ps timing out): could not look, never dead (owner, 2026-11-17). `reg_start` reads
    Claude Code's own `procStart`, which is only written where /proc exists.

    🔴 With the /proc read only, every call on a Mac returned None and `execute()` spelled it *"pid %s gone before the
    kill"*: a machine that could not look was recorded as having looked and found the process dead."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return "gone", None, None                        # no pid named: no process to find
    if sys.platform.startswith("linux"):
        try:
            with open("/proc/%d/stat" % pid) as f:
                line = f.read()
        except (FileNotFoundError, ProcessLookupError):
            if not os.path.exists("/proc/self/stat"):
                return "unknown", "no /proc mounted", None
            return "gone", None, None
        except OSError as e:
            return "unknown", "/proc/%d/stat unreadable (%s)" % (pid, type(e).__name__), None
        try:
            rest = line.rsplit(")", 1)[1].split()
            return "ok", rest[0], int(rest[19])
        except (ValueError, IndexError):
            return "unknown", "/proc/%d/stat unparseable" % pid, None
    try:
        r = subprocess.run(["ps", "-o", "state=", "-o", "lstart=", "-p", str(pid)],
                           # budget: danger=a hung ps holds the restart; never reached in the 14 days to 2026-11-24; no record
                           # budget: of its run
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as e:
        return "unknown", "ps failed (%s)" % type(e).__name__, None
    parts = (r.stdout or "").split()
    if r.returncode and not parts:
        if (r.stderr or "").strip():
            return "unknown", "ps exited %s: %s" % (r.returncode, r.stderr.strip()), None
        return "gone", None, None                        # ps says there is no such process
    try:
        return "ok", parts[0][:1], int(time.mktime(time.strptime(" ".join(parts[1:]), "%a %b %d %H:%M:%S %Y")))
    except (ValueError, OverflowError, IndexError):
        return "unknown", "ps line unparseable", None


def proc_start(pid):
    """The pid's birth, or None when there is none to read: gone, a zombie, OR unreadable. A caller that would act on
    "gone" uses proc_birth() (one reading) instead."""
    kind, state, born = _proc_read(pid)
    return born if kind == "ok" and state != "Z" else None


def proc_birth(pid):
    """ONE reading -> (birth, None) alive | (None, None) gone or a zombie | (None, why) could not look. A caller that
    acts on "gone" uses this, never proc_start then a second read: the two can disagree."""
    kind, state, born = _proc_read(pid)
    if kind == "unknown":
        return None, state
    return (born if kind == "ok" and state != "Z" else None), None


def reg_start(sf):
    """-> the /proc start time Claude Code wrote into sessions/<pid>.json (procStart, same clock ticks as proc_start),
    or None. It is the session's own birth record, so a pid reused by another process never matches it."""
    try:
        return int((sf or {}).get("procStart"))
    except (TypeError, ValueError):
        return None


def registered_start(s):
    """-> the birth in sessions/<pid>.json, only if that file names this session (a reused pid names another)."""
    sf = session_file(s.get("pid"))
    return reg_start(sf) if sf and sf.get("sessionId") == s.get("sessionId") else None


def proc_alive(pid, start):
    """The SAME process (pid + start time) is still running: True | False (gone, a zombie, or another birth) | None
    (its reading failed: could not look, never dead). No start to match is False, as before."""
    if start is None:
        return False
    kind, state, born = _proc_read(pid)
    if kind == "unknown":
        return None
    return kind == "ok" and state != "Z" and born == start


# budget: danger=a window that ignores SIGTERM holds the restart; SIGKILL follows; its reach leaves no record; no record of its
# budget: run
def kill_pid(pid, wait_s=10, start=None):
    """SIGTERM, then SIGKILL after wait_s, each only while pid still has the start time seen at the check (no PID
    reuse kill), then death confirmed. -> how it ended: SIGTERM | SIGKILL | already gone | refused: .. | survived: .."""
    if start is None:
        start, why = proc_birth(pid)
        if start is None:
            return ("refused: pid %s could not be read (%s); no kill was attempted" % (pid, why)) if why else "already gone"
    try:                                 # pin the process first: a pidfd cannot be re-pointed by PID reuse (review2 #4)
        pfd = os.pidfd_open(pid)
    except ProcessLookupError:
        return "already gone"
    except AttributeError:
        # No pidfd on this platform (macOS): the pin that makes this kill PID-reuse-safe does not exist, so there is
        # no safe kill to perform. Say that, by name, instead of raising — an uncaught AttributeError from here read
        # as a CRASH in two selftests on every Mac run, which is a verdict about the code rather than about the
        # platform. Callers already branch on a "refused:" prefix and put the restart back for a human.
        return ("refused: this platform (%s) has no os.pidfd_open, so a pid cannot be pinned against reuse before "
                "the signal; no kill was attempted" % sys.platform)
    try:
        kind, state, born = _proc_read(pid)  # read AFTER the pin, so the pinned process is the one with this start time
        if kind == "unknown":
            return "refused: pid %s could not be read after the pin (%s); no signal was sent" % (pid, state)
        if kind == "gone" or state == "Z":
            return "already gone"
        if born != start:
            return "refused: pid %s now has start %s, not %s (reused)" % (pid, born, start)
        return _signal_pinned(pfd, pid, start, wait_s)
    finally:
        os.close(pfd)


def _signal_pinned(pfd, pid, start, wait_s):
    try:
        signal.pidfd_send_signal(pfd, signal.SIGTERM)
    except ProcessLookupError:
        return "already gone"
    alive = None
    for sig, label in ((None, "SIGTERM"), (signal.SIGKILL, "SIGKILL")):
        if sig is not None:
            if proc_alive(pid, start) is False:
                return "SIGTERM (late)"
            try:
                signal.pidfd_send_signal(pfd, sig)
            except ProcessLookupError:
                return "SIGTERM (late)"
        end = time.time() + (wait_s if sig is None else 5)
        while time.time() < end:
            alive = proc_alive(pid, start)
            if alive is False:           # None is a reading that failed: not a death
                return label
            time.sleep(0.2)
    if alive is None:
        return "unconfirmed: pid %s could not be read after SIGKILL (its reading failed); death not confirmed" % pid
    return "survived: pid %s still alive after SIGKILL" % pid


_KILLED_HELD = threading.local()


@contextlib.contextmanager
def _killed_lock(seat, root=None):
    """One writer of a seat's killed record at a time (GPT round 4 (b)): every writer takes it, so a wake's
    read-then-write in _rewrite_own_killed cannot interleave with a new restart's record. Re-entrant per thread: flock
    belongs to the open file, so a second open by the holder would wait on itself."""
    p = killed_path(seat, root) + ".lock"
    held = getattr(_KILLED_HELD, "paths", None)
    if held is None:
        held = _KILLED_HELD.paths = set()
    if p in held:
        yield
        return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        held.add(p)
        try:
            yield
        finally:
            held.discard(p)
            fcntl.flock(f, fcntl.LOCK_UN)


def write_killed(seat, rec, root=None):
    with _killed_lock(seat, root):
        _write_json(killed_path(seat, root), rec)


def _rewrite_own_killed(seat, rec, root=None):
    """A wake's update of the record it read: written only while the file still holds that restart (GPT round 3: a
    newer restart's record written meanwhile must not be replaced by an older wake's copy). The check and the write
    are one step under _killed_lock (GPT round 4 (b)). -> written?"""
    with _killed_lock(seat, root):
        cur = _read_json(killed_path(seat, root)) or {}
        if cur.get("gen") and cur.get("gen") != rec.get("gen"):
            print("\n== the killed record now belongs to restart %s, not %s: this wake leaves it alone." % (
                cur.get("gen") or "(none)", rec.get("gen") or "(none)"))
            return False
        write_killed(seat, rec, root)
        return True


def consume_request(seat, root=None, ts=None):
    """Move the request to done/ — only if it is still the one decided on (ts). The move comes first and the bytes moved
    are judged (GPT review 2026-11-01 #2): a newer request that replaced the file after the decision goes back, never
    archived unread (os.link never overwrites: one newer still is already there, and stands)."""
    p = request_path(seat, root)
    d = os.path.join(restart_dir(root), "done")
    os.makedirs(d, exist_ok=True)
    dest = os.path.join(d, "%s-%d-%d.request.json" % (seat, int(time.time()), os.getpid()))
    try:
        os.rename(p, dest)
    except FileNotFoundError:
        return
    if ts is not None and (_read_json(dest) or {}).get("ts") != ts:
        try:
            os.link(dest, p)
        except FileExistsError:
            pass
        except OSError:         # no hard links here: move it back unless a newer one already stands (GPT round 2)
            if not os.path.exists(p):
                try:
                    os.rename(dest, p)
                except OSError:
                    pass        # the only copy stays in done/, never deleted
            return
        os.remove(dest)


def run_fallback(argv):
    env = {k: v for k, v in os.environ.items() if k not in ("AGENT_SEAT", "RIMFLOW_SEAT", "CLAUDE_CODE_SESSION_ID")}
    # budget: danger=a hung fallback launch holds the restart; never reached in the 14 days to 2026-11-24; no record of its run
    r = subprocess.run(argv, env=env, cwd=os.path.expanduser("~"), capture_output=True, text=True, timeout=180)
    return "rc=%d %s" % (r.returncode, (r.stderr or r.stdout).strip())


def _kill_record(seat, a, sch, rs, start, now):
    cfg = config(sch).get(seat, DEFAULTS)
    # a forced restart ran no close-out: the record it overwrites may hold the last window's open gaps
    gaps = rs.get("gaps") if rs.get("closeout") else (inherited_gaps() if cfg.get("kind") == "conductor" else None)
    closeout = rs.get("closeout") or ("partial" if gaps else None)
    wall = time.time()      # the tile's window starts at the real kill, not the tick's start (GPT review P1)
    return {"seat": seat, "old_pid": a["pid"], "old_start": start, "session_id": a["session_id"],
            "killed_at": max(now, wall) if abs(wall - now) < 600 else now,
            "argv": a["argv"], "ticket": a.get("ticket"), "req_ts": rs.get("ts"),
            "input_ts": rs.get("cancel_after"), "tx_offset": rs.get("tx_offset"),   # the wake reads on from here (P1-5)
            # the transcript the request named (review 2 P1-4) and this restart's generation, which only the relaunch
            # prompt carries (review 2 P1-5)
            "tx_path": rs.get("tx_path"), "gen": a.get("gen") or rs.get("gen"), "drained": rs.get("drained"),
            "clones": rs.get("clones") or None,                                  # unlanded scratch work: the wake names it
            "closeout": closeout, "gaps": gaps,                                  # close-out gaps: the wake retries them
            "source": rs.get("source"), "ctx_tokens": rs.get("ctx_tokens"),      # a forced restart's wake digests the old window
            "reads": cfg.get("kind") == "conductor", "arm_s": cfg["arm_s"],      # a wake that must be answered (`answered`)
            "window_s": cfg["intile_window_s"]}   # the tile obeys decide()'s deadline (review4 #2)


def execute(a, sch, st, apply, now, fx=None):
    """Carry out one restart_* action. -> result text. Dry run: nothing is killed, launched or consumed."""
    fx = fx or {}
    seat = a["seat"]
    rs = (st.get("seat_restart") or {}).get(seat) or {}
    if a["do"] == "restart_request":
        if not apply:
            return "would take the request"
        if a.get("synthetic"):           # the Dispatcher started this one: a request filed meanwhile is not consumed unread
            return "started by the Dispatcher"
        fx.get("consume", consume_request)(seat, ts=a.get("req_ts"))
        return "request taken"
    if a["do"] == "restart_tell":
        return _do_tell(a, st, seat, apply, now, fx)
    if a["do"] == "restart_fallback":
        if not apply:
            return "would run %s" % " ".join(a["argv"])
        root = fx.get("root")
        rec = _read_json(killed_path(seat, root)) or {}
        alive = fx.get("alive", lambda p: old_alive(rec))(int(rec["old_pid"])) if rec.get("old_pid") else False
        if alive is None:                # could not look: no launch beside it now, and a later tick asks again
            rs.pop("fallback_at", None)
            return "skipped: the killed window's pid %s could not be read; retried next tick" % rec["old_pid"]
        if alive:
            return "skipped: the killed window's pid %s is still alive" % rec["old_pid"]
        try:                             # the same O_EXCL election as the tile (GPT review HIGH 5): one launch per kill
            fd = os.open(intile_path(seat, a.get("killed_at") or rec.get("killed_at"), root),
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            return "skipped: the relaunch is already claimed (in-tile)"
        with os.fdopen(fd, "w") as f:
            json.dump({"seat": seat, "at": now, "killed_at": a.get("killed_at"), "by": "fallback"}, f)
        try:
            return fx.get("fallback", run_fallback)(a["argv"])
        except Exception as e:  # noqa: BLE001
            return "fallback failed: %s: %s" % (type(e).__name__, str(e))
    if a["do"] == "restart_abort":
        rec = _read_json(killed_path(seat, fx.get("root"))) or {}
        if rec.get("aborted") or rec.get("req_ts") != a.get("req_ts"):
            return "no armed record of this restart"
        if not apply:
            return "would abort the killed record"
        fx.get("write_killed", write_killed)(seat, dict(rec, aborted=a.get("why") or "the restart ended"))
        return "killed record aborted"
    if a["do"] not in ("restart_kill", "restart_orphan"):
        return None
    if seat not in config(sch):          # a seat switched off is never killed, whatever action reaches here (review 3)
        rs.update(state="cancelled", why="seat_restart is off for %s: kill refused" % seat, ended_at=now)
        rs.pop("claimed_at", None)
        return "refused: seat_restart is off for %s (nothing killed)" % seat
    if rs.get("source") in FORCED and config(sch)[seat].get("backstop") is not True:
        rs.update(state="cancelled", why="the backstop is off for %s: kill refused" % seat, ended_at=now)
        rs.pop("claimed_at", None)
        return "refused: the backstop is off for %s (nothing killed)" % seat
    if rs.get("state") != "claimed":
        return "skipped: restart state is %s" % rs.get("state")
    if not apply:
        rs.update(state="dry", ended_at=now, why="dry run")
        if a["do"] == "restart_orphan":
            return "would write a killed record for the dead pid %s" % a["pid"]
        return "would SIGTERM pid %s (%s) and relaunch in-tile: %s" % (a["pid"], a["session_id"], a["argv"][:-1])
    if a["do"] == "restart_orphan":      # no kill: the window is dead, and this record is what the tile and the wake read
        rec = _kill_record(seat, a, sch, rs, rs.get("start"), now)
        fx.get("write_killed", write_killed)(seat, dict(rec, kill="already dead, nothing signalled"))
        rs.update(state="killed", killed_at=rec["killed_at"], kill="already dead", window_s=rec["window_s"])
        return "adopted dead pid %s (%s)" % (a["pid"], a["session_id"])
    sf = fx.get("session_file", session_file)(a["pid"]) or {}
    if sf.get("sessionId") != a["session_id"] or not SM.name_matches(sf.get("name"), a.get("session_names") or a["session_name"]):
        why = "sessions/%s.json names %s/%r, not %s/%r: nothing killed" % (
            a["pid"], sf.get("sessionId"), sf.get("name"), a["session_id"], a["session_name"])
        rs.update(state="failed", why=why, ended_at=now, alarm_pending="seat restart of %s refused: %s" % (seat, why),
                  cooldown_until=now + rs.get("cooldown_s", DEFAULTS["cooldown_s"]))
        return "refused: " + why
    # the re-check right before the kill (conductor B3.3; GPT review HIGH 1): status must SAY idle, and the transcript,
    # helpers and bridge are read again — anything off puts it back to pending, where decide() re-judges next tick
    goodbye = _goodbye(config(sch).get(seat) or {}, rs)
    holds = [] if goodbye or sf.get("status") == "idle" else ["the window's status is %s" % sf.get("status")]
    holds = holds or fx.get("recheck", recheck_at_kill)(seat, sch, rs, sf)
    if holds:
        rs.update(state="pending", busy=rs.get("busy", 0) + 1)
        rs.pop("claimed_at", None)
        return "held at the kill: %s" % "; ".join(holds)
    start, unread = (fx["start"](a["pid"]), None) if "start" in fx else proc_birth(a["pid"])
    if start is not None and start != rs.get("start"):   # birth identity bound at the request (review3 #1)
        why = "pid %s has start %s, not the %s seen when the restart was asked for (reused, or unbound)" % (
            a["pid"], start, rs.get("start"))
        rs.update(state="failed", why=why, ended_at=now, alarm_pending="seat restart of %s refused: %s" % (seat, why),
                  cooldown_until=now + rs.get("cooldown_s", DEFAULTS["cooldown_s"]))
        return "refused: " + why
    if unread:                           # could not look is not gone: no kill, and no relaunch beside a living window
        why = "pid %s could not be read before the kill (%s)" % (a["pid"], unread)
        rs.update(state="failed", why=why, ended_at=now, alarm_pending="seat restart of %s refused: %s" % (seat, why),
                  cooldown_until=now + rs.get("cooldown_s", DEFAULTS["cooldown_s"]))
        return "refused: " + why
    if start is None:
        rs.update(state="failed", why="pid %s gone before the kill" % a["pid"], ended_at=now,
                  alarm_pending="seat restart of %s: pid %s vanished before the kill (no relaunch)" % (seat, a["pid"]),
                  cooldown_until=now + rs.get("cooldown_s", DEFAULTS["cooldown_s"]))
        return "refused: pid %s gone before the kill" % a["pid"]
    # the input box, read again: he may have typed since the tick that claimed. What it shows is saved before the kill
    cfg = config(sch)[seat]
    try:
        box = fx.get("draft", lambda *_: read_draft(cfg, a["pid"]))(seat, cfg, rs, sf)
        why = draft_hold(seat, cfg, rs, box, now, fx.get("root"))
    except Exception as e:  # noqa: BLE001 - could not look, never an empty box
        box, why = None, "could not look at the input box: %s: %s" % (type(e).__name__, e)
        if his_goodbye(rs):
            why = None
    saved = None
    if not why and box is not None:
        try:
            images, unseen = fx.get("pictures", SD.pictures)(a["pid"], sf.get("cwd") or "", a["session_id"],
                                                             rs.get("cancel_after"), box["text"])
            saved = fx.get("save_draft", SD.save)(fx.get("root") or doorbell.state_dir(), seat, a["session_id"], box,
                                                  images, "seat restart: %s" % rs.get("source"), unseen, now)
        except OSError as e:
            why = "the draft in the input box could not be saved (%s)" % e if box["text"] and not his_goodbye(rs) else None
    if why:
        rs.update(state="pending")
        rs.pop("claimed_at", None)
        return "held at the kill: %s" % why
    rec = _kill_record(seat, a, sch, rs, start, now)
    kt = rec["killed_at"]
    fx.get("write_killed", write_killed)(seat, rec)
    # the final fence (blind review 2026-10-29 P0-3; review 2 P0-1): the killed record is on disk, so anything the old
    # window accepts from here on is still recovered by the new window's wake (it reads from the record's cursor). In
    # this order, each read AFTER the one before: the transcript from the cursor (it must not have grown since the
    # tick that claimed), and last the window's status. A Conductor got here only
    # after its countdown (cursor_verdict); what the window took after the goodbye is read back from that cursor.
    late = fx.get("final", final_fence)(seat, sch, rs, sf)
    if not late:
        sf2 = fx.get("session_file", session_file)(a["pid"]) or {}
        if sf2.get("status") != "idle" and not goodbye:
            late = ["the window's status is %s at the fence" % sf2.get("status")]
        elif sf2.get("sessionId") != sf.get("sessionId"):      # /clear or /resume under the same pid: not the one asked for
            late = ["the window now runs session %s at the fence" % sf2.get("sessionId")]
    if not late and not his_goodbye(rs) and fx.get("typed_at", SD.typed_at)(a["pid"]) != box["typed_at"]:
        late = ["he pressed a key after the input box was read"]
    if late:
        SD.drop(saved)
        fx.get("write_killed", write_killed)(seat, dict(rec, aborted="final fence: " + "; ".join(late)))
        rs.update(state="pending", busy=rs.get("busy", 0) + 1)
        rs.pop("claimed_at", None)
        return "held at the final fence: %s" % "; ".join(late)
    how = fx.get("kill", kill_pid)(a["pid"], start=start)
    if how.startswith(("refused", "survived", "unconfirmed")):  # never relaunch beside a window that may still be there
        if how.startswith("refused"):    # no signal went out: the draft is still in its box
            SD.drop(saved)
        fx.get("write_killed", write_killed)(seat, dict(rec, aborted=how))
        rs.update(state="failed", why=how, ended_at=now, alarm_pending="seat restart of %s: %s" % (seat, how),
                  cooldown_until=now + rs.get("cooldown_s", DEFAULTS["cooldown_s"]))
        return "refused: " + how
    rs.update(state="killed", killed_at=kt, kill=how, window_s=rec["window_s"])
    if goodbye:
        _log_after_goodbye(seat, config(sch).get(seat), rs)
    return "killed pid %s (%s)" % (a["pid"], how)


def read_draft(cfg, pid):
    """-> seat_draft.reading of this seat's window."""
    return SD.reading(SM.names_of(cfg), pid)


def draft_hold(seat, cfg, rs, r, now, root=None):
    """-> why the window's input box holds this restart, or None (seat_draft.hold)."""
    if his_goodbye(rs):
        return None
    return SD.hold(r, now, sent_at=rs.get("cancel_after") or rs.get("ts"),
                   released_at=draft_released(seat, rs.get("session_id"), root),
                   typed_s=cfg["draft_typed_s"], max_s=cfg["draft_hold_max_s"])


def _release_path(seat, root=None):
    return os.path.join(restart_dir(root), "%s.draft_release.json" % seat)


def release_draft(seat, session_id, why, now=None, root=None):
    """A person's order: the draft in this window no longer holds its restart. It is still saved at the kill."""
    _write_json(_release_path(seat, root), {"session_id": session_id, "why": why,
                                            "at": time.time() if now is None else now})


def draft_released(seat, session_id, root=None):
    """-> when a person let this window's draft go, or None."""
    d = _read_json(_release_path(seat, root)) or {}
    return d.get("at") if session_id and d.get("session_id") == session_id else None


def _log_after_goodbye(seat, cfg, rs):
    """Whatever he sent after his goodbye, into the Conductor log the next window reads. The wake replays it too.
    His prompts still in the queue count: one queued in the goodbye's own running turn sits before the cursor
    (CONDUCTOR_GOODBYE_FIX_QUEUED_WAIT_SKIPPED)."""
    try:
        path = rs.get("tx_path")
        msgs = (human_since_offset(path, rs.get("tx_offset")) or []) + (undelivered(path) if path else [])
        note = "\n".join("- " + " ".join(_text(r).split()) for r in msgs)
        append_seat_log(seat, "AFTER GOODBYE", note, cfg=cfg)
    except Exception:  # noqa: BLE001 - the window is already dead; the wake still reads these from the transcript
        pass


def _do_tell(a, st, seat, apply, now, fx):
    """Put the tell in the inbox if nothing is there, addressed to this session (a doorbell of another leaves it). The
    last look and the write are not atomic with a ring: ring_hold keeps this tick's rings off it. Marked told on the
    write alone, so one that could not go is retried on a later tick."""
    sc = (st.get("seat_context") or {}).get(seat) or {}
    if not apply:
        sc["told_dry"] = now
        return "would tell %s through the doorbell" % seat
    path = doorbell.inbox_path(seat, fx.get("root"))
    if os.path.exists(path):
        return "tell waits: the inbox holds another message"
    if not a.get("armed_pid") or not fx.get("alive", doorbell._alive)(a["armed_pid"]):
        return "tell waits: the armed doorbell is gone"
    ring_id = "tell-%s-%d" % (seat, now)
    try:                                 # the Dispatcher is the inbox's one writer, under its tick lock
        doorbell._write_json_atomic(path, {"seat": seat, "ring_id": ring_id, "message": a["message"],
                                           "rung_at": time.time(), "session_id": a["session_id"]})
    except OSError as e:                 # a full disk must not stop the tick
        return "tell waits: %s" % e
    sc.update(told_at=now, ring_id=ring_id)
    return "told %s (%s)" % (seat, ring_id)


def background_commands(pid, proc="/proc"):
    """-> pids of the window's Bash-tool children still running, [] if none, None if the process table cannot be read.
    MEASURED 2026-10-31: a Bash-tool child sources the window's shell snapshot (a marker no hook carries), and an idle
    window has none, so one alive past an ended turn is a background command a restart would kill.
    A command that execs (`exec python3 x.py`, or a shell's own last-command exec) replaces that cmdline, so the
    environment is the second marker: MEASURED 2026-11-06, a Bash-tool shell carries CLAUDE_CODE_SHELL in its environ
    and a hook, an MCP server and the window itself do not; environ survives exec. A window that itself inherited the
    variable (launched from another window's Bash) cannot tell by it, and keeps the cmdline marker alone.
    MEASURED 2026-11-20: a hook now carries the variable too (the asyncRewake Stop hook run_end_wake.py held the
    Conductor over its hard limit for 4 h), so a child that runs a `.claude/hooks/` file is never a background command.
    MEASURED 2026-12-04: an MCP server of the window now carries the variable too (the two RimSage stdio.ts servers held
    a Conductor restart for over 3 h), so an MCP server, known by its environ, is never one: _bash_tool_env."""
    out = []
    try:
        names = os.listdir(proc)
    except OSError:
        return None
    try:
        by_env = not _has_env_mark(os.path.join(proc, str(pid), "environ"))
    except FileNotFoundError:            # the window itself is gone: nothing of its can be cut off
        return []
    except OSError:
        return None
    for name in names:
        if not name.isdigit():
            continue
        try:
            with open(os.path.join(proc, name, "stat")) as f:
                ppid = int(f.read().rsplit(")", 1)[1].split()[1])
            if ppid != pid:
                continue
            with open(os.path.join(proc, name, "cmdline"), "rb") as f:
                cmd = f.read()
            mine = b"shell-snapshots/" in cmd or (by_env and b"/.claude/hooks/" not in cmd
                                                   and _bash_tool_env(os.path.join(proc, name, "environ")))
        except FileNotFoundError:        # it ended between the listing and the read
            continue
        except ProcessLookupError:
            continue
        except (OSError, ValueError, IndexError):
            return None
        if mine:
            out.append(int(name))
    return sorted(out)


BASH_TOOL_ENV_MARK = b"CLAUDE_CODE_SHELL="


MCP_SERVER_ENV_MARK = b"CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS="
BASH_TOOL_OWN_MARK = b"CLAUDE_PID="


def _bash_tool_env(path):
    """-> True when the process's environ is a Bash-tool shell's: it holds the Bash tool's variable and is not an MCP
    server's. MEASURED 2026-12-04 on 10 live MCP servers and 4 live Bash-tool shells of 5 windows: an MCP server carries
    CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS and no CLAUDE_PID; a Bash-tool shell carries CLAUDE_PID and not the other.
    Both marks must read MCP to drop a child, so a harness change to either keeps today's hold. Raises OSError unread."""
    with open(path, "rb") as f:
        env = f.read().split(b"\0")
    if not any(v.startswith(BASH_TOOL_ENV_MARK) for v in env):
        return False
    mcp = any(v.startswith(MCP_SERVER_ENV_MARK) for v in env) and not any(v.startswith(BASH_TOOL_OWN_MARK) for v in env)
    return not mcp


def _has_env_mark(path):
    """-> True when the process's initial environment holds the Bash tool's variable. Raises OSError unread."""
    with open(path, "rb") as f:
        return any(v.startswith(BASH_TOOL_ENV_MARK) for v in f.read().split(b"\0"))


def background_holds(pid, proc="/proc", watcher_ends=False):
    """Every window's: a kill must not cut off a command the window left running (a Conductor's goodbye included).
    The reason line names each command and why it counts, so a wrong count is seen at once. watcher_ends: the
    Conductor log watcher (is_conductor_log_watcher) ends with the window and holds nothing."""
    bg = (background_commands(pid, proc) if proc != "/proc" else background_commands(pid)) if pid else []
    if bg is None:
        return ["background commands UNMEASURED"]
    if watcher_ends:
        bg = [p for p in bg if not is_conductor_log_watcher(_raw_cmdline(p, proc))]
    return ["background command(s) running: %s" % "; ".join("pid %d %s (%s)" % (p, _cmdline(p, proc), _why_counts(p, proc))
                                                         for p in bg)] if bg else []


def _why_counts(pid, proc="/proc"):
    """-> why the child counts as a background command: the marker that matched, short (the line repeats on each
    prompt while the hold stands)."""
    try:
        with open(os.path.join(proc, str(pid), "cmdline"), "rb") as f:
            if b"shell-snapshots/" in f.read():
                return "counts: sources the Bash tool's shell snapshot"
    except OSError:
        return "counts: matched when listed, gone now"
    return "counts: environ has CLAUDE_CODE_SHELL, not an MCP server's marks"


# A held line goes into the window on every prompt while the hold stands; a log watcher's loop is about 700
# characters. The head names the command well enough to stop it by name (TaskStop, or the pid).
CMD_CUT = 160


def _cmdline(pid, proc="/proc"):
    """-> the command a background shell runs, short: what the window left running, so it can be stopped by name."""
    try:
        with open(os.path.join(proc, str(pid), "cmdline"), "rb") as f:
            argv = [a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a]
    except OSError:
        return "(gone)"
    if len(argv) >= 3 and argv[-2] == "-c":     # a shell's `-c <body>`: the body is the command
        body = argv[-1]
    else:                                       # a command that exec'd: every argument, not only the last
        body = " ".join(argv)
    body = body.split("&& eval ", 1)[-1] if "&& eval " in body else body
    body = " ".join(body.split())
    return "`%s`" % (body if len(body) <= CMD_CUT else body[:CMD_CUT] + "…")


def queue_holds(path):
    """-> ["a queued prompt was never delivered"] while an input waits in the window's queue, [] when none, a hold when
    unreadable. Read from byte 0, never from a cursor: a wait queued in the same running turn as the goodbye sits BEFORE
    the cursor that binds past the goodbye's delivery (CONDUCTOR_GOODBYE_FIX_QUEUED_WAIT_SKIPPED)."""
    if not path:
        return []
    try:
        return ["a queued prompt was never delivered"] if queue_depth(path) else []
    except (OSError, Malformed):
        return ["queued prompts UNMEASURED"]


def _raw_cmdline(pid, proc="/proc"):
    try:
        with open(os.path.join(proc, str(pid), "cmdline"), "rb") as f:
            return f.read()
    except OSError:
        return b""


def is_conductor_log_watcher(cmd):
    """The Conductor log watcher of the diagnosis card (roles/conductor_cards/diagnosis.md): a loop that reads the
    Conductor log (`while true ... sleep`), or its `tail -F` form. It only wakes the window on a log line; the log stays on disk, and the fresh window starts its own.
    MEASURED 2026-12-05 over the Conductor transcripts of 2026-11-21..12-05: it was open to the window's end in 332
    windows (median 96 min) and held every restart but a goodbye (part 4 of
    RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET)."""
    if isinstance(cmd, str):
        cmd = cmd.encode("utf-8", "replace")
    if b"conductor/log.md" not in cmd:
        return False
    return (b"while true" in cmd and b"sleep" in cmd) or re.search(rb"\btail\s[^|;&]*-[a-zA-Z]*[fF]\b", cmd) is not None


def conductor_holds(pid, path, proc="/proc"):
    """-> holds for a Conductor window on any restart but a goodbye (a goodbye waits for neither: _goodbye): a
    background command still running, an input queued and not yet taken. No doorbell inbox: it has none. The
    Conductor log watcher holds nothing: it ends with the window (is_conductor_log_watcher)."""
    return background_holds(pid, proc, watcher_ends=True) + queue_holds(path)


def pending_holds(seat, pid, path, root=None):
    """-> holds for a doorbell seat's window: a message waiting in its inbox, an input queued and not yet taken,
    a background command still running. [] = none; each unreadable reading is itself a hold."""
    holds = []
    if os.path.exists(doorbell.inbox_path(seat, root)):
        holds.append("a doorbell message waits in the inbox")
    return holds + queue_holds(path) + background_holds(pid)


def final_fence(seat, sch, rs, sf, path=None, now=None):
    """-> holds from a full read of the window's transcript from rs's cursor (cursor_verdict without moving the quiet
    clock: any growth since the claiming tick holds), then the window's queue read again AFTER it. [] = go. A seat without
    a cursor and not a Conductor passes the cursor read (its tail check stands). The queue read is last because
    cursor_verdict judges a doorbell seat's queued enqueue as no input, and recheck_at_kill's own queue read comes before
    this one: a prompt queued between them was killed unread (GPT round 4 (c), blind check 2026-11-06). A goodbye
    waits for no input, queued included (_goodbye)."""
    cfg = config(sch).get(seat) or dict(DEFAULTS)
    if path is None:
        path = rs.get("tx_path") or transcript_for(sf, cfg)
    sc = cursor_scan(path, rs.get("tx_offset")) if rs.get("tx_offset") is not None else None
    verdict, why = cursor_verdict(cfg, rs, sc, time.time() if now is None else now, track=False)
    if verdict != "ok":
        return ["%s at the fence: %s" % (verdict, why)]
    if _goodbye(cfg, rs):
        return []
    return ["%s at the fence" % h for h in queue_holds(path)]


def paused_now():
    """state/PAUSE (the Dispatcher's stop-everything file): its reason, or None."""
    p = os.path.join(doorbell.state_dir(), "PAUSE")
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read().strip() or "paused"
    except OSError as e:
        return "PAUSE unreadable: %s" % e


def recheck_at_kill(seat, sch, rs, sf, paused=paused_now, work=None, pending=pending_holds, shard=None):
    """-> the holds found by reading transcript, helpers, bridge and PAUSE again at the kill
    (empty = go). Between this and the signal there is no barrier: that gap is one /proc start read, the killed-record
    write, the pidfd open and its start re-check (milliseconds)."""
    cfg = config(sch).get(seat) or dict(DEFAULTS)
    # the publication check first: its git calls can take minutes, and an input queued meanwhile must still meet the
    # transcript, queue and fence reads below (GPT round 3)
    unpub = (shard or (lambda s_: _kill_shard(s_, cfg, rs)))(seat) if rs.get("source") not in UNCLOSED else None
    path = transcript_for(sf, cfg)
    tx = tx_summary(path or "")
    holds = []
    # the switch can flip between the verdict and the kill. Its read at the kill: he said hold, so no size restart goes.
    if cfg.get("kind") == "conductor":
        m = read_mode(seat, sf.get("sessionId"))
        if rs.get("source") in FORCED and m["mode"] == RM.HOLD:
            lh = last_human(path or "")
            if hold_past_ceiling(cfg, (tx or {}).get("ctx_tokens"), m.get("at"), lh[0] if lh else None, time.time()) is None:
                holds.append("the reset switch says hold")
        elif rs.get("source") == READY and m["mode"] != RM.READY:
            holds.append("the reset switch is no longer ready")
    goodbye = _goodbye(cfg, rs)
    qk = "now_quiet_s" if rs.get("now") is True else "quiet_s"
    if goodbye:
        pass
    elif not tx:
        holds.append("transcript unreadable")
    elif (tx.get("last_user_at") or 0) > rs.get("cancel_after", rs.get("ts", 0)):
        holds.append("new input at %s" % _iso(tx["last_user_at"]))
    elif not killable_turn(tx):
        holds.append("turn not ended (%s)" % tx.get("last_kind"))
    elif tx.get("last_at") is None:
        holds.append("last record time unknown")
    elif time.time() - tx["last_at"] < cfg[qk]:
        holds.append("not quiet: last record %.0f s ago < %s %d" % (time.time() - tx["last_at"], qk, cfg[qk]))
    if not goodbye and (rs.get("hard") or rs.get("source") in FORCED):     # a joined goodbye needs no size (review 2026-11-02)
        size = (tx or {}).get("ctx_tokens")
        if size is None:
            holds.append("no context reading at the kill")
        elif rs.get("source") in FORCED and size < _size_line(cfg, rs):
            holds.append("context fell to %d tokens" % size)
    if not goodbye:
        holds += pending(seat, sf.get("pid"), path) if cfg.get("kind") != "conductor" else conductor_holds(sf.get("pid"), path)
    holds += final_fence(seat, sch, rs, sf, path=rs.get("tx_path") or path)
    hs = helpers_of(path, time.time(), cfg.get("helper_stale_s"))
    if hs is None:
        holds.append("helper inventory UNMEASURED")
    elif any(h.get("alive") for h in hs):
        holds.append("helper(s) alive: %s" % helper_names([h for h in hs if h.get("alive")]))
    bh = bridge_hold(seat, bridge_reading(seat), sf.get("pid"))
    if bh:
        holds.append(bh)
    pz = paused()
    if pz:
        holds.append("PAUSE: %s" % pz)
    evs = (work or (lambda s_, ts: work_since(cfg.get("clone"), s_, ts)))(seat, rs.get("work_from", rs.get("ts", 0)))
    if evs is None:
        holds.append("ledger shard UNMEASURED")
    else:
        nw = new_work(evs, rs.get("ticket"), drain=rs.get("deferred") is True)
        if nw and rs.get("source") not in UNCLOSED and not goodbye:
            holds.append(_work_why(nw))
    if unpub:                            # an append (a helper's last, a goodbye's note) can land between verdict and kill
        holds.append(unpub if unpub.startswith("ledger shard") else "ledger shard unpublished: %s" % unpub)
    return holds


def _kill_shard(seat, cfg, rs):
    """The kill's shard read: publish the seat's own lines (publish_owed_shard), and record a refusal for _pending."""
    why = publish_owed_shard(seat, cfg.get("clone") or REPO)
    if why:
        note_shard_refused(rs, why, time.time())
    else:
        rs.pop("shard_refused", None)
    return why


# ---------------------------------------------------------------------------------------------------------------------
# the tile side (seat_loop.sh) and the seat side (request, wake)

def old_alive(rec):
    """Is the killed record's old window still there? pid AND birth time when recorded (review5: a reused pid is not
    the old window); pid alone for a record without old_start."""
    pid = int(rec["old_pid"])
    return proc_alive(pid, rec["old_start"]) if rec.get("old_start") is not None else doorbell._alive(pid)


def intile_claim(seat, now, alive=None, root=None, window_s=DEFAULTS["intile_window_s"]):
    """-> the relaunch argv if this seat's window was just killed by a restart and no tile has claimed it; else None.
    The claim is an O_EXCL marker per kill, so exactly one relaunch happens, and one more for each fresh window that
    died before answering his wake (_reclaim)."""
    rec = _read_json(killed_path(seat, root))
    if not rec or rec.get("aborted") or not isinstance(rec.get("argv"), list) or not rec.get("killed_at"):
        return None
    if rec.get("window_s") is not None:
        window_s = min(window_s, rec["window_s"])
    if now < rec["killed_at"] - 5:
        return None
    if rec.get("old_pid") and (alive(int(rec["old_pid"])) if alive else old_alive(rec)) is not False:  # None: unread
        return None
    p = intile_path(seat, rec["killed_at"], root)
    if os.path.exists(p):
        p = _reclaim(seat, rec, now, root)
    elif now - rec["killed_at"] >= window_s:
        return None
    if not p:
        return None
    try:
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        return None
    with os.fdopen(fd, "w") as f:
        json.dump({"seat": seat, "at": now, "killed_at": rec["killed_at"], "by_pid": os.getpid(),
                   "by_start": proc_start(os.getpid())}, f)
    return rec["argv"]


def _reclaim(seat, rec, now, root=None):
    """-> the path of the next claim marker if a fresh window died before answering this restart's wake, else None.
    Bounded: MAX_CLAIMS tile relaunches, each within arm_s of the last, never beside a live claimer or window."""
    if not rec.get("reads") or not rec.get("gen") or answered(rec):
        return None
    marks = intile_claims(seat, rec["killed_at"], root)
    last = _read_json(marks[-1]) or {}
    if len(marks) >= MAX_CLAIMS or now - (last.get("at") or 0) >= (rec.get("arm_s") or DEFAULTS["arm_s"]):
        return None
    if last.get("by_pid"):
        held = (proc_alive(last["by_pid"], last["by_start"]) if last.get("by_start") is not None
                else doorbell._alive(int(last["by_pid"])))    # no birth saved: the pid answering holds the claim
        if held is not False:
            return None
    if last.get("by") == "fallback" and now - (last.get("at") or 0) < FALLBACK_GRACE_S:
        return None
    if _live_window(seat):
        return None
    return "%s.%d.json" % (intile_path(seat, rec["killed_at"], root)[:-len(".json")], len(marks) + 1)


def _live_window(seat):
    """A running session file carries the seat's name. Unknown seat -> True: never a second window on a guess."""
    sch, bad = _read_schedule()
    if bad:
        return True
    cfg = config(sch).get(seat)
    if not cfg:
        return True
    for p in glob.glob(os.path.join(claude_home(), "sessions", "*.json")):
        sf = _read_json(p) or {}
        if SM.name_matches(sf.get("name"), SM.names_of(cfg)):
            born, why = reg_start(sf), None
            if born is None:
                born, why = proc_birth(sf.get("pid"))
            if why:
                return True              # could not look: never a second window on a guess
            if proc_alive(sf.get("pid"), born) is not False:
                return True
    return False


def orphan_owed(seat, sch, st):
    """Is a dead Conductor window's message waiting for the Dispatcher to adopt it (decide's _gone)? The tile runs as the
    window ends, so its restart may still be a request nobody has taken."""
    cfg = config(sch).get(seat)
    if not cfg or cfg.get("kind") != "conductor":
        return False
    rs = (st.get("seat_restart") or {}).get(seat) or {}
    if rs.get("state") not in ("pending", "claimed"):
        req = _read_json(request_path(seat)) or {}
        rs = req if req.get("ts") is not None and req.get("ts") != rs.get("req_ts") else {}
    if not rs or rs.get("start") is None or proc_alive(rs.get("pid"), rs["start"]) is not False:
        return False                     # alive, or its reading failed: nothing is adopted from a window that may live
    owed = unanswered(rs.get("tx_path"), rs.get("tx_offset"))
    return owed is None or bool(owed)


def check_request(seat, sf, helpers):
    """Seat-side gate: the calling window must be the seat's window. A live helper never refuses: only the kill waits
    (CLOSEOUT_TRAP_FIX_HELPERS_ALWAYS_ALIVE)."""
    if not sf or not sf.get("sessionId"):
        return False, "no ~/.claude/sessions/<pid>.json for the calling window"
    names = SM.seat_names(seat)
    if not SM.name_matches(sf.get("name"), names):
        return False, "this window is %r, not %s" % (sf.get("name"), " / ".join("'%s'" % n for n in names))
    ret = ["%s (%s)" % (h["id"], h["retired"]) for h in helpers or [] if h.get("retired")]
    return True, ("ok; retired dead helper(s): %s" % ", ".join(ret)) if ret else "ok"


def _shard_rel(seat):
    return "infrastructure/state/ledger/events/%s.jsonl" % seat


def _lines_not_on_origin(clone, rel):
    """-> how many lines of the clone's file origin/main's copy lacks, or None when either cannot be read. Content, not
    hashes: a replay that left the clone's branch behind holds published lines under another commit hash (2026-11-15)."""
    try:
        with open(os.path.join(clone, rel), "rb") as f:
            mine = f.read().splitlines()
        r = subprocess.run(["git", "show", "origin/main:" + rel], cwd=clone, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode:
        return None
    theirs = set(r.stdout.splitlines())
    return sum(1 for ln in mine if ln.strip() and ln not in theirs)


def unpublished_shard(seat, clone):
    """-> None, or why the seat's ledger shard in `clone` is not on origin (uncommitted lines or commits not on origin/main),
    or "UNMEASURED: ..." when git cannot say.
    A close-out that ends with the shard only in the clone hides every event of the window from every other seat:
    17 FOUNDRY events sat so for 3 h on 2026-10-28 (V3_CUTOVER_MIGRATE_BENCH_LANE_TO_FOUNDRY). UNMEASURED -> None.
    Every line already in origin/main's copy is published, whatever the hashes say (a stranded clone read its shard
    as unpushed all morning on 2026-11-15)."""
    rel = _shard_rel(seat)
    try:
        dirty = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=clone, capture_output=True,
                               text=True, timeout=60)
        # ./publish pushes to origin main, so that is the publication ref (not whatever @{u} happens to be)
        ahead = subprocess.run(["git", "log", "--oneline", "origin/main..HEAD", "--", rel], cwd=clone,
                               capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return "UNMEASURED: git failed (%s)" % e
    if dirty.returncode != 0 or ahead.returncode != 0:
        return "UNMEASURED: %s" % ((dirty.stderr or ahead.stderr).strip().splitlines() or ["git error"])[0]
    if not dirty.stdout.strip() and not ahead.stdout.strip():
        return None
    if _lines_not_on_origin(clone, rel) == 0:
        return None
    if dirty.stdout.strip():
        return "%s has uncommitted lines" % rel
    return "%s has %d commit(s) not pushed" % (rel, len(ahead.stdout.strip().splitlines()))


SHARD_ROUNDS = 3        # publish, re-check; a peer's append in between is published by the next round
SHARD_RETRY_S = 300     # a refused auto-publish holds this long before the kill tries it again


def _git_lines(clone, *args):
    try:
        r = subprocess.run(["git"] + list(args), cwd=clone, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.splitlines() if r.returncode == 0 else None


def _other_unpushed(clone, rel):
    """-> the files of local commits not on origin/main other than this shard (./publish would push them too)."""
    out = _git_lines(clone, "log", "--format=", "--name-only", "origin/main..HEAD")
    return sorted({p for p in out or [] if p.strip() and p != rel})


def _other_dirt(clone, rel, cap=8):
    """-> the clone's uncommitted paths other than ledger shards (what can stop ./publish), at most `cap` named."""
    out = _git_lines(clone, "status", "--porcelain")
    paths = [ln[3:] for ln in out or [] if ln[3:] and not ln[3:].startswith("infrastructure/state/ledger/events/")]
    return paths[:cap] + (["... %d more" % (len(paths) - cap)] if len(paths) > cap else [])


def publish_owed_shard(seat, clone, rounds=SHARD_ROUNDS, publish=None):
    """A restart held or refused only for the seat's own unpublished shard lines publishes them itself (commit by
    explicit path, ./publish, re-check; RIMMANDRAKE_PUBLISH_HELD_RESTART_LEDGER_LINE_SILENT_TWO_HOURS): other processes in
    the clone keep appending, so the window publishing once never kept it clean. -> None once every line is on origin,
    else a refusal naming what blocks and the smallest fix. Never more than the shard: a local commit of anything else
    refuses before ./publish (which pushes every local commit) runs."""
    rel = _shard_rel(seat)
    publish = publish or (lambda: publish_shard(seat, clone))
    failed = None
    for _ in range(rounds):
        unpub = unpublished_shard(seat, clone)
        if unpub is None:
            return None
        if unpub.startswith("UNMEASURED"):
            return ("ledger shard %s. Smallest fix: run `git status %s` in %s; once git reads, the restart publishes it "
                    "itself." % (unpub, rel, clone))
        other = _other_unpushed(clone, rel)
        if other:
            return ("ledger shard unpublished: %s, and local commits not on origin touch %s, which the restart never "
                    "pushes. Smallest fix: land them with ./publish in %s (or move them off main); the restart then "
                    "publishes the shard itself." % (unpub, ", ".join(other[:8]), clone))
        failed = publish()
        if failed:
            break
    unpub = unpublished_shard(seat, clone)
    if unpub is None:
        return None
    dirt = _other_dirt(clone, rel)
    return ("ledger shard unpublished: %s; the restart's own ./publish %s. %sSmallest fix: %s, then the restart "
            "publishes the shard and proceeds by itself." % (
                unpub, "failed: %s" % failed if failed else "ran %d times and peers kept appending" % rounds,
                "Uncommitted non-ledger paths in %s: %s. " % (clone, ", ".join(dirt)) if dirt else "",
                "commit or move %s (it stops ./publish)" % ", ".join(dirt) if dirt else
                "run ./publish in %s and read its refusal" % clone))


def note_shard_refused(rs, why, now):
    """The kill's auto-publish was refused: the hold stands on its words for SHARD_RETRY_S, then the kill tries again."""
    rs["shard_refused"] = {"at": now, "why": why}


DRAFT_FIX = ("he sends or clears it; on his order to restart now: seat_restart.py draft --seat CONDUCTOR --let-go --why "
             "\"<his words>\", which still saves the draft")
HOLD_FIXES = (("helper(s) alive", "let them finish, or checkpoint them: seat_restart.py checkpoint --seat CONDUCTOR"),
              ("holder UNMEASURED against window", "place the named holder (rimflow bridge who): the window's -> rimflow "
               "bridge release; another run's -> it releases it, or rimflow bridge take --force --for \"<what>\""),
              ("bridge/driver lock held", "release it: rimflow bridge release"),
              ("PAUSE", "the Dispatcher is paused; it goes when the pause is lifted"),
              ("background command", "end the named background command (TaskStop), or let it finish"),
              ("game action by", "wait for the game to settle (UP or DOWN)"),
              ("helper inventory UNMEASURED", "a subagent transcript is unreadable: read it, or checkpoint the window"),
              ("doorbell ring in flight", "nothing: the ring is read within a tick"),
              ("he typed in the window", "nothing: it goes once he stops typing with an empty box"),
              ("unsent text in the input box", DRAFT_FIX), ("could not look at the input box", DRAFT_FIX))


def hold_fixes(holds):
    """-> 'hold (fix: ...)' for each hold: a refusal carries its path to pass (standing_rulings.md)."""
    out = []
    for h in holds:
        fix = next((f for k, f in HOLD_FIXES if k in h), None)
        out.append("%s (fix: %s)" % (h, fix) if fix else h)
    return "; ".join(out)


def restart_notice(seat, session_id, now=None, root=None):
    """-> the lines a window must read on its next prompt about its own refused or held restart, or None. The Stop hook
    blocks a refused handoff at most MAX_BLOCKS times, and a Dispatcher hold was only in its journal: the window went on
    saying HANDOFF READY into the void for two hours (2026-11-15). Read by conductor_goodbye.py; fails silent."""
    if not seat or not session_id:
        return None
    now = time.time() if now is None else now
    root = root or doorbell.state_dir()
    out = []
    ref = _read_json(refused_path(seat, root)) or {}
    if ref.get("session_id") == session_id:
        out.append("HANDOFF RESTART REFUSED (since %s, %d block(s)): %s" % (
            _iso(ref.get("ts") or now), ref.get("n") or 0, ref.get("why")))
    rs = ((_read_json(os.path.join(root, "state.json")) or {}).get("seat_restart") or {}).get(seat) or {}
    if rs.get("session_id") == session_id and rs.get("state") == "pending" and rs.get("held_why"):
        out.append("RESTART HELD by the Dispatcher for %d min: %s" % (
            (now - (rs.get("held_since") or now)) // 60, rs["held_why"]))
    if not out:
        return None
    return ("[seat_restart] " + "\n[seat_restart] ".join(out) + "\nThis window was NOT restarted. Fix what is named, or "
            "tell him in one line why it stays open; do not say HANDOFF READY again until it is fixed.")


def drain_of(seat, session_id, root=None, now=None):
    """-> why this window is draining, or None. A restart is on its way (a recorded request, or a pending one the
    Dispatcher holds, the hard limit included), so the window takes no work and spawns no helper; running helpers finish.
    Derived, never a marker of its own that could outlive the restart: a cancel ends it, it binds to one session, and
    a seat taken off restarts stops draining (the Dispatcher no longer serves its record), so a stale record can never
    freeze a window. Readers fail open."""
    if not seat or not session_id:
        return None
    try:
        cfg = config(_schedule()).get(seat)
    except Exception:  # noqa: BLE001 - readers fail open
        return None
    if not cfg:
        return None
    root = root or doorbell.state_dir()
    now = time.time() if now is None else now
    rs = ((_read_json(os.path.join(root, "state.json")) or {}).get("seat_restart") or {}).get(seat) or {}
    if rs.get("session_id") == session_id and rs.get("state") in ("pending", "claimed"):
        return rs.get("reason") or "restart pending (%s)" % rs.get("source")
    req = _read_json(request_path(seat, root)) or {}
    if (req.get("session_id") == session_id and req.get("ts") is not None and req["ts"] != rs.get("req_ts")
            and 0 <= now - req["ts"] < cfg["request_max_age_s"]):
        return req.get("reason") or "restart requested"
    return None


def append_seat_log(seat, ticket, note, now=None, cfg=None):
    lines = [x.rstrip() for x in (note or "").strip().splitlines() if x.strip()]
    if not lines:
        return None
    p = seat_log_path(seat, cfg)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write("\n## %s %s\n%s\n" % (_iso(now or time.time()), ticket or "-", "\n".join(lines[:8])))
    return p


class ScheduleUnreadable(Exception):
    """The restart schedule or its control-store settings could not be read."""


def _schedule():
    override = os.environ.get("RM_SEAT_RESTART_SCHEDULE")
    try:
        if override:
            with open(settings_path(override), encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ScheduleUnreadable("%s is not a JSON object" % override)
            return data
        import control as C
        import dispatcher as D
        try:
            return D.load_schedule()
        except (C.Unreadable, C.Refused, D.ScheduleInvalid) as e:
            raise ScheduleUnreadable(str(e)) from e
    except (OSError, ValueError) as e:
        raise ScheduleUnreadable(str(e)) from e


def _read_schedule():
    """-> (sch, None) or (None, why). Calls _schedule() so test seams on SR._schedule govern every caller."""
    try:
        return _schedule(), None
    except ScheduleUnreadable as e:
        return None, str(e)


def closeout_check(path, cfg):
    """-> {closeout, gaps} for a goodbye request: B2 step 1 by program (conductor_closeout.py), printed to the window.
    Never refuses: a gap makes the close-out partial and travels on the request to the next window's wake (B2 step 4).
    A crash in the check is UNMEASURED, which is not ok, and must not strand his goodbye."""
    try:
        import conductor_closeout as CC
        import goodbye_phrase as GP
        phr = GP.phrases(cfg)
        res = CC.evaluate(CC.as_msgs(human_since_offset(path, 0), _msg_key, _text, _ts),
                          lambda t: GP.is_goodbye(t, phr), REPO, CC.dismissed_path(cfg.get("seat_log")))
        if res["closeout"] == "unmeasured":
            res["gaps"] = [CC.blind_gap(path, res["why"])]
        res = CC.merge_gaps(res, CC.still_open(inherited_gaps(), REPO, CC.dismissed_path(cfg.get("seat_log"))))
        print("\n".join(CC.report(res)))
        return {"closeout": res["closeout"], "gaps": res["gaps"]}
    except Exception as e:  # noqa: BLE001
        print("CLOSEOUT UNMEASURED: the check failed (%r). Check his messages by hand; this is not ok." % e)
        import conductor_closeout as CC
        return {"closeout": "unmeasured", "gaps": [CC.blind_gap(path, repr(e))]}


def inherited_gaps():
    """-> the gaps on the last killed record: overwritten by the next kill unless the next request carries them on."""
    rec = _read_json(killed_path("BENCH")) or {}      # only the Conductor closes out
    return [] if rec.get("aborted") else rec.get("gaps") or []


def _wake_gaps(rec, cfg, emit=print):
    """B2 step 4: what the old window left off the ledger, printed until it is recorded or dismissed, on every wake."""
    if rec.get("closeout") not in ("partial", "unmeasured"):
        return
    emit("\n== the old window's close-out was %s." % rec["closeout"].upper())
    if rec["closeout"] == "unmeasured":
        emit("UNMEASURED: nothing checked his messages against the ledger. Check them in %s." % rec.get("tx_path"))
    try:
        import conductor_closeout as CC
        gaps = CC.still_open(rec.get("gaps"), REPO, CC.dismissed_path(cfg.get("seat_log")))
    except Exception:  # noqa: BLE001 - the wake must reach its last line; the stored gaps stand
        gaps = rec.get("gaps") or []
    if not gaps:
        emit("Its gaps have since been recorded.")
        return
    emit("His messages with no words on the ledger. Do these FIRST: `cli.py note <ITEM> --text ... --owner-said "
          "\"<his words>\"`, or `conductor_closeout.py dismiss --key <key> --why ...` if it ruled on nothing:")
    for g in gaps:
        emit("- key %s at %s:\n%s" % (g.get("key"), _iso(g.get("ts") or 0), g.get("text") or "(no text)"))


def kick_handoff(cfg):
    """The timer ticks every 120 s; the handoff promise is 20. Ticks just past the wait, then two to catch a slow turn end."""
    w = max(cfg["grace_s"], cfg["quiet_s"])
    _tick_soon(w + 1, w + 11, w + 41)


def kick_now(seat, root=None):
    """A `--now` request that waited on helpers: the last one has ended, so the watcher must tick now. Its stamp may be
    spent (now_hold_s from the request); rewrite it with kick_at so the hold restarts. -> True if written."""
    st = _read_json(os.path.join(root or doorbell.state_dir(), "state.json")) or {}
    rs = (st.get("seat_restart") or {}).get(seat) or {}
    req = _read_json(request_path(seat, root)) or {}
    ts = rs.get("req_ts") if rs.get("state") in ACTIVE else req.get("ts")
    if ts is None:
        return False
    try:
        os.makedirs(now_dir(), exist_ok=True)
        _write_json(now_stamp_path(seat), {"seat": seat, "req_ts": ts, "kick_at": time.time()})
        return True
    except OSError:
        return False


def kick_fresh(seat, session_id, root=None):
    """The doorbell, arming: a window a restart is waiting on has ended its first turn. Without a tick now it sits out the
    timer, 120 s for each state. -> True if ticks were kicked. A slow status reading gets the later two."""
    st = _read_json(os.path.join(root or doorbell.state_dir(), "state.json")) or {}
    rs = (st.get("seat_restart") or {}).get(seat) or {}
    if rs.get("state") not in ("killed", "relaunched") or not session_id or session_id == rs.get("session_id"):
        return False
    _tick_soon(1, 31, 91)
    return True


def publish_shard(seat, clone=None):
    """The pre-kill tidy (owner 2026-11-02): commit and publish the seat's own ledger shard, by explicit path, from the
    window's clone (its own ./publish, else this repo's). -> None on success, else why (publish_owed_shard says it)."""
    clone = clone or REPO
    shard = _shard_rel(seat)
    pub = os.path.join(clone, "publish")
    import conductor_log_guard
    if conductor_log_guard.under_test() and os.path.realpath(clone) == os.path.realpath(HOME_REPO):
        return "a test process never publishes the real clone %s" % clone
    try:
        import ledger_landing
        argv = ledger_landing.publish_argv("ledger: %s shard" % seat, [shard],
                                           pub=pub if os.path.exists(pub) else os.path.join(REPO, "publish"))
        r = subprocess.run(argv, cwd=clone,
                           capture_output=True, text=True, timeout=21600)  # budget: class=publish
    except (OSError, subprocess.SubprocessError) as e:
        return "./publish failed to run: %s" % e
    if r.returncode:
        return "./publish rc %d: %s" % (r.returncode, (r.stderr or r.stdout).strip())
    return None


def cmd_request(args):
    seat = (args.seat or doorbell.seat_name() or "").upper()
    seat = SEAT_ALIAS.get(seat, seat)
    if not seat:
        print("seat_restart: no seat (--seat or AGENT_SEAT)")
        return 2
    args.now = getattr(args, "now", False)   # --now times the restart; it never overrides CONTEXT OK (add --fresh)
    sch, bad_sch = _read_schedule()
    if bad_sch:
        print("seat_restart: REFUSED: UNMEASURED: the restart schedule could not be read (%s)" % bad_sch)
        return 3
    cfgs = config(sch)
    if args.now and seat not in cfgs:
        print("seat_restart --now: %s is not a restartable window (dispatcher_schedule.json seat_restart). A role or "
              "one-shot run (Designer, Operations, a detached helper) ends itself: finish and end your turn; nothing to "
              "restart." % seat)
        return 0
    unpub = unpublished_shard(seat, REPO)
    if unpub and not unpub.startswith("UNMEASURED"):   # the request publishes the window's lines itself
        unpub = publish_owed_shard(seat, REPO)
        print("seat_restart: ledger shard %s" % ("published by this request" if not unpub else "NOT published"))
    pid = args.pid or doorbell.claude_ancestor()
    sf = session_file(pid) if pid else None
    path = transcript_path(sf["cwd"], sf["sessionId"]) if sf and sf.get("cwd") and sf.get("sessionId") else None
    helpers = helpers_of(path, time.time(), (cfgs.get(seat) or {}).get("helper_stale_s"))
    live = [h for h in helpers or [] if h.get("alive")]
    # A live helper appends to this shard, so the two refusals below were always true while one lived: the trap. Only the
    # kill waits; the Dispatcher holds it for the helpers, then for this same shard.
    deferred = bool(path) and seat in cfgs and (helpers is None or bool(live))
    if deferred:
        pass
    elif unpub and unpub.startswith("UNMEASURED"):    # fail closed (blind review 2026-10-29 P1-4)
        print("seat_restart: REFUSED: could not tell whether your ledger shard is published (%s). Run `git status "
              "infrastructure/state/ledger/events/%s.jsonl` and `./publish`, then request again." % (unpub, seat))
        return 3
    elif unpub:
        print("seat_restart: REFUSED: %s%s" % (unpub, "" if "mallest fix" in unpub else
                                                 ". Close-out step 1: commit it by explicit path, then ./publish, then "
                                                 "request again (ledger-only tickets too)."))
        return 3
    bad = unfiled_ticket(args.ticket)
    if bad:
        print(bad)
        return 3
    logged = append_seat_log(seat, args.ticket, args.note, cfg=cfgs.get(seat))
    if logged:
        print("seat log: appended to %s" % logged)
    if seat not in cfgs:
        print("seat_restart is not enabled for %s (dispatcher_schedule.json seat_restart): no restart requested. "
              "Carry on in this window." % seat)
        return 0
    ok, why = check_request(seat, sf, helpers)
    if not ok:
        print("seat_restart: REFUSED: %s" % why)
        return 3
    born = reg_start(sf)
    if born is None or proc_start(pid) != born:
        print("seat_restart: REFUSED: pid %s is not the process its session file registered (procStart %s, live %s)"
              % (pid, sf.get("procStart"), (lambda b: b[1] or b[0])(proc_birth(pid))))
        return 3
    cfg = cfgs[seat]
    # FOUNDRY_IDLE_DIAGNOSE_CAP_STARVES_TRIAGE (owner 2026-10-28: "we should let Foundry do more than one if it's
    # context is ok"): under the backstop threshold the window keeps going on its next ticket itself — no request, no
    # ring spent. Over it, UNMEASURED, or --fresh: the fresh window.
    tx = tx_summary(path) if path else None
    ctx = (tx or {}).get("ctx_tokens")
    limit = cfg["backstop_ctx_tokens"]
    if not args.fresh and ctx is not None and ctx < limit:
        print("CONTEXT OK for %s: %d tokens < %d (backstop_ctx_tokens). No restart requested. Do NOT end the turn: "
              "run `python3 src/RimMandrake/rimflow/cli.py next --seat %s` and work the item it gives you, "
              "with the same close-out after it. Waiting on a lane job, a test result or a helper is NOT idle: take the "
              "next item and read those results between items. Only an empty queue ends the turn; if `next` gives you "
              "nothing workable, say why in a `rimflow note` before you end it." % (seat, ctx, limit, seat))
        return 0
    # bind the request to the input that asked for it (blind review 2026-10-29 P0-1): the cancel window opens at his
    # goodbye, and a byte cursor just past it lets the Dispatcher read every later record in full (P0-2)
    lh = last_human(path) if path else None
    if lh is None and cfg.get("kind") == "conductor":
        print("seat_restart: REFUSED: the window's transcript %s is unreadable (cannot bind the request to his last "
              "message)." % path)
        return 3
    in_ts, in_rec, in_end, size = lh or (None, None, None, None)   # a doorbell seat keeps its tail check alone
    if cfg.get("kind") == "conductor" and args.ticket == HANDOFF_TICKET:
        # CONDUCTOR_REBOOT_FIX_THREE_WASTED_MINUTES: the window said HANDOFF READY itself; no goodbye of his is owed.
        # The cursor is the transcript's end now, so whatever he types after reaches the next window's wake.
        in_ts, cursor = None, os.path.getsize(path)
    elif cfg.get("kind") == "conductor" and args.ticket == CONTEXT_TICKET:
        # the restart at a wake past the quiet line (send_restart_reason): what no ended turn follows is after the
        # cursor, so the fresh window's wake prints his message first and then each program notice. With nothing open
        # the cursor is the end of this read
        oi = open_inputs(path)
        if oi is None:
            print("seat_restart: REFUSED: the window's transcript %s could not be read to its end (cannot bind what the "
                  "fresh window must take up). Run the request again." % path)
            return 3
        in_ts, cursor = oi["at"], oi["end"] if oi["start"] is None else oi["start"]
    elif cfg.get("kind") == "conductor":
        import goodbye_phrase as GP
        phr = GP.phrases(cfg)
        in_ts, in_rec, in_end = last_goodbye(path, lambda t: GP.is_goodbye(t, phr)) or (None, None, None)
        if in_rec is None or (lh[0] or 0) - (in_ts or 0) > cfg["request_max_age_s"]:   # clock-free: a goodbye he talked past
            print("seat_restart: REFUSED: no goodbye of his within %d s of his last message; this window stays open."
                  % cfg["request_max_age_s"])
            return 3
        cursor = in_end
    else:
        cursor = size                 # a doorbell seat: everything after the request time, from here on
    req = {"seat": seat, "pid": pid, "start": born, "session_id": sf["sessionId"], "ticket": args.ticket,
           "reason": args.reason, "ts": time.time(), "ctx_tokens": ctx,
           "input_ts": in_ts if cfg.get("kind") == "conductor" else None, "tx_offset": cursor,
           "tx_path": path}             # the transcript actually read, carried to the kill and the wake (review 2 P1-4)
    if args.ticket == HANDOFF_TICKET:
        req["handoff"] = True
    if args.now:
        req["now"] = True
    if deferred:
        req.update(deferred=True, helpers=[{"id": h["id"], "desc": h.get("desc")} for h in live], shard_owed=unpub)
    if cfg.get("kind") == "conductor" and args.ticket not in (HANDOFF_TICKET, CONTEXT_TICKET):   # no goodbye to check
        req.update(closeout_check(path, cfg))
    _write_json(request_path(seat), req)
    if args.now:
        try:                             # after the request: the watcher's first tick must find it
            os.makedirs(now_dir(), exist_ok=True)
            _write_json(now_stamp_path(seat), {"seat": seat, "req_ts": req["ts"]})
        except OSError as e:
            print("seat_restart --now: stamp not written (%s): the 120 s timer acts instead" % e)
    if deferred:
        print("DEFERRED for %s: request recorded (%s; context %s tokens%s). Waiting on %s. Nothing is stopped: running "
              "helpers finish, and each one's notice reaches you. You are DRAINING now: take no ticket, spawn no helper "
              "(`next` and the spawn hook refuse), the staffing floor is off. When the last one is done, commit your "
              "ledger shard by explicit path, ./publish, and end your turn; the Dispatcher then kills this window at "
              "the next safe boundary. It alarms the Conductor by name if they outlast %d s."
              % (seat, sf["sessionId"], "UNMEASURED" if ctx is None else ctx,
                 "; shard: %s" % unpub if unpub else "",
                 helper_names(live) or "an unreadable helper inventory", cfg["hold_alarm_s"]))
        return 0
    if args.now and cfg.get("kind") != "conductor":   # a goodbye keeps its own words; the stamp is written either way
        print("RESTART --now for %s (%s; context %s tokens). rm-restart-now.path acts within seconds: END YOUR TURN NOW, "
              "with no further tool call. Rings and session messages to this window are held until it is replaced."
              % (seat, sf["sessionId"], "UNMEASURED" if ctx is None else ctx))
        _tick_soon(5, 30)                # the watcher is the fast path; these only cover it being down
        return 0
    if cfg.get("kind") == "conductor":
        _tick_soon(cfg["goodbye_quiet_s"] + 1, cfg["goodbye_quiet_s"] + 30)
    elif req.get("handoff"):
        kick_handoff(cfg)
    wait = ("now (goodbye_quiet_s %d). No text stops it; anything he sends goes to the next window. End your turn now"
            % cfg["goodbye_quiet_s"]) if cfg.get("kind") == "conductor" else (
            "after a %d s grace once this turn has ended and nothing holds it. End your turn now; a new prompt from "
            "the owner cancels it" % cfg["grace_s"])
    print("RESTART REQUESTED for %s (%s; context %s tokens, backstop %d%s). The Dispatcher acts %s."
          % (seat, sf["sessionId"], "UNMEASURED" if ctx is None else ctx, limit, ", --fresh" if args.fresh else "",
             wait))
    return 0


def window_alive(sf, now=None):
    """Is this session file's window still running? Pid-alone lies exactly when it matters: after a boot the low pids are
    reused and a dead Conductor reads alive, so its reply would be skipped for an older one. procStart (the kernel's start
    tick, /proc/<pid>/stat field 22) ties the file to that one process; a file without it must postdate this boot."""
    born, unread = proc_birth(sf.get("pid"))
    if unread:
        return True                      # could not look: never chosen as the dead window whose reply is read
    if born is None:
        return False
    if sf.get("procStart") is not None:
        return str(sf["procStart"]) == str(born)
    import helper_receipts as HR
    btime = HR.boot_time()
    return bool(btime and (sf.get("startedAt") or 0) / 1000 >= btime)


LAST_WINDOW_SCAN = 60          # newest transcripts of the clone looked at: role launches outnumber windows ~2:1 (14 measured)
TITLE_TAIL = 2 << 20           # a window repeats its title every turn, so its tail holds one


def is_window_of(path, name):
    """Is this transcript an interactive window called `name`? MEASURED 2026-11-03 on 14 transcripts of the Conductor's
    clone: role launches (Operations, Designer, one-shot helpers) inherit customTitle CONDUCTOR there too; only
    entrypoint cli tells a window he looks at from a program talking to itself."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - TITLE_TAIL))
            raw = f.read().decode("utf-8", "replace")
    except OSError:
        return False
    title, entry = None, None
    for line in raw.splitlines():
        if '"customTitle"' not in line and '"entrypoint"' not in line:
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        title = r.get("customTitle") or title
        entry = r.get("entrypoint") or entry
    return title == name and entry == "cli"


REPLY_SKIP = ("Reset switch:", "Fresh Conductor now")  # dictated one-liners: the reply he was reading is the one before


def last_dead_window(cfg, me=None):
    """-> (transcript path, its last reply), the newest dead window of this seat that said anything; (None, "") if there is
    none. Found from the transcripts, not the killed record, which only a Dispatcher restart writes: a boot, a crash and
    an account switch leave it naming an older window. Raises OSError when the instrument cannot see."""
    home = claude_home()
    pdir = os.path.dirname(transcript_path(cfg.get("clone") or REPO, "x"))
    live = {me} if me else set()
    for n in os.listdir(os.path.join(home, "sessions")):
        sf = _read_json(os.path.join(home, "sessions", n)) if n.endswith(".json") else None
        if sf and sf.get("sessionId") and window_alive(sf):
            live.add(sf["sessionId"])
    names = [n for n in os.listdir(pdir) if n.endswith(".jsonl") and n[:-6] not in live]
    paths = sorted((os.path.join(pdir, n) for n in names), key=os.path.getmtime, reverse=True)
    for path in paths[:LAST_WINDOW_SCAN]:
        if is_window_of(path, cfg.get("session_name")):
            text = last_assistant_text(path, tail_bytes=8 << 20, skip=REPLY_SKIP)
            if text.strip():
                return path, text
    return None, ""


def _mtime(path):
    try:
        return os.path.getmtime(path or "")
    except OSError:
        return -1


def _wake_last_reply(rec, cfg=None, me=None):
    """Every wake shows what the old window last said, whatever killed it (owner 2026-11-03: "I was reading your results
    to me when you reset!"). The fresh window's screen is empty, so it must put the text back in front of him itself. With
    cfg it looks for the window that actually died, so a record left by an older restart cannot show a stale reply."""
    rec = rec or {}
    stop_reason = hard_stop_reason()
    path, text, problem = None, "", None
    if cfg:
        try:
            path, text = last_dead_window(cfg, me)
        except OSError as e:
            problem = "the transcripts of %s are unreadable (%s)" % (cfg.get("clone"), type(e).__name__)
    if rec and not rec.get("aborted") and (not path or _mtime(rec.get("tx_path")) >= _mtime(path)):
        path = rec.get("tx_path")
        text = last_assistant_text(path, tail_bytes=8 << 20, skip=REPLY_SKIP) if path else ""
        cause = stop_reason or "restarted at " + _iso(rec.get("killed_at") or 0)
        print("\n== the old window's LAST REPLY (window %s, %s). He may have been reading it when it died:" % (
            rec.get("session_id"), cause))
    elif path:
        cause = stop_reason or "no restart recorded it: a boot, crash or account switch"
        print("\n== the old window's LAST REPLY (window %s, last written %s; %s). "
              "He may have been reading it when it died:" % (os.path.basename(path)[:-6], _iso(_mtime(path)), cause))
    elif rec.get("aborted") and not problem:
        return                       # that restart was called off and no dead window is in sight: the old screen still stands
    else:
        print("\n== the old window's LAST REPLY: UNMEASURED: %s. Say so to him in one line."
              % (problem or "no dead window of this seat that said anything was found"))
        return
    if not text.strip():
        print("UNMEASURED: no reply could be read from %s. Say so to him in one line." % (path or "(no transcript named)"))
        return
    try:      # his answer, when a reply to a machine event came after it (the wake must reach its last line)
        mine = reply_to_his_last(path, peer_names(), tail_bytes=8 << 20, skip=REPLY_SKIP)
    except Exception:  # noqa: BLE001 - without it the wake shows the last reply alone, as before
        mine = None
    if mine and mine[1].strip() != text.strip():
        head = " ".join(_text(mine[0]).split())
        print("<<<\n%s\n>>>" % text.strip())
        print("That last reply answered a machine event. Do not copy it: tell him in one line only what in it is for him.")
        print("\n== the old window's REPLY TO HIS LAST MESSAGE (his message of %s: \"%s%s\"). He may not have seen it:"
              % (mine[0].get("timestamp") or "an unknown time", head[:120], "..." if len(head) > 120 else ""))  # cut-ok: a label
        text = mine[1]
    print("<<<\n%s\n>>>" % text.strip())
    print("Copy it whole and word for word to the very top of your first reply, under the line \"%s:\", with its <<< "
          "and >>> lines, and only then answer or report. Do not summarize it." % LAST_REPLY_HEADER)


def _wake_owed():
    """What the Conductor owes, right after the old window's last reply: `rimflow queue CONDUCTOR --owed` (owed.py;
    RIMMANDRAKE_LIST_CONDUCTOR_OWES_FIRST_AT_EVERY_WAKE). A view that cannot run says so and the wake goes on."""
    try:
        import owed
        print("\n".join(owed.wake_lines(REPO)))
    except Exception as e:                                     # noqa: BLE001 - the wake must reach its last line
        print("\n== OWED view did not run (%s: %s): run `rimflow queue CONDUCTOR --owed` yourself" % (type(e).__name__, e))


def _wake_said_lines(full=True):
    """full: every entry of his words still UNBOUND, OPEN or WAITING, oldest first, with its bound work read now (said.py;
    design/specs/2026-12-14-his-words-stay-open/boundary.md), also one that the old window never bound. Else (the short
    wake): the count line, then one line for each UNBOUND entry. It never stops the wake."""
    try:
        import said
        return said.wake_lines() if full else said.wake_count_lines()
    except Exception as e:                                     # noqa: BLE001 - the wake must reach its last line
        return ["== HIS WORDS STILL OPEN: the reader did not run (%s: %s): run `rimflow said list`" % (type(e).__name__, e)]


def _wake_log_tail(seat, cfg, lines=40):
    p = seat_log_path(seat, cfg)
    print("== seat log tail: %s" % p)
    try:
        with open(p, encoding="utf-8") as f:
            print("".join(f.readlines()[-lines:]).rstrip() or "(empty)")
    except OSError:
        print("(no seat log yet)")


READ_ONCE = ("\n== the old window's LAST REPLY, the top lines, his words, the owed list and the seat log tail: printed in "
             "full by this window's wake at %s. Do not read them again. To print them again: python3 "
             "src/RimMandrake/rimflow/seat_restart.py last-reply --seat %s --again")


def cmd_last_reply(args):
    """On demand, show the previous reply, owner words, owed list and Conductor log tail."""
    seat = (args.seat or doorbell.seat_name() or "").upper()
    seat = SEAT_ALIAS.get(seat, seat)
    sch, bad = _read_schedule()
    if bad:
        print("UNMEASURED: the restart schedule could not be read (%s)" % bad)
        return 2
    cfg = config(sch).get(seat) or {}
    if cfg.get("kind") == "conductor":
        rec = _read_json(killed_path(seat)) or {}
        ww = _wake_words(seat, cfg, rec)     # a window no restart made (a boot, crash or account switch) wakes here only
        if ww is not None:
            ww.repeat = None                 # --again: the sections whole too
        pid = doorbell.claude_ancestor()
        _wake_last_reply(rec, cfg, (session_file(pid) or {}).get("sessionId") if pid else None)
        _print_words(ww)
        said_lines = _wake_said_lines()
        if said_lines:                   # none when the binding switch is OFF
            print("\n" + "\n".join(said_lines))
        _wake_owed()
        _wake_log_tail(seat, cfg, getattr(args, "lines", None) or 40)
        _stamp_words(ww)
    return 0


def _wake_conductor(seat, cfg, rec, gen=None, root=None, me=None, emit=print):
    """The Conductor's wake read after a goodbye restart: EVERY message he sent the old window after his goodbye, read
    in full from the killed record's byte cursor in the transcript the record names (review 1 P1-5; review 2 P1-4).
    Bound to ONE restart (review 2 P1-5): a token for another restart is refused and an aborted record is never read.
    Read until ANSWERED, not once (SEAT_RESTART_FIX_WAKE_DEATH_READ_LOST): a window that died after reading him has not
    told him anything, so the next window reads it again, with or without the token (a fallback window has none).
    me: the reading window's session file, whose ended turn proves the read; without it the read proves nothing."""
    if not rec:
        emit("\n== no restart record: this window was not made by a goodbye restart (a fleet launch or boot).")
        return
    if rec.get("aborted"):
        emit("\n== no restart record: the last restart (%s) was ABORTED before any kill (%s); the old window was "
              "never killed, so there is nothing to recover." % (rec.get("gen") or "?", str(rec["aborted"])))
        return
    if answered(rec):
        _wake_gaps(rec, cfg, emit=emit)
        emit("\n== restart %s was already recovered by a wake at %s: not replayed." % (rec.get("gen"), _iso(rec["woken_at"])))
        return
    if gen and rec.get("gen") != gen:
        emit("\n== no restart record for this window: the killed record is restart %s, this window was given %s. It is "
              "NOT replayed (it may be an older restart's, already answered). If the fleet launcher opened this window "
              "right after a goodbye restart, the owner's messages are in %s after byte %s." % (
                  rec.get("gen") or "(none)", gen, rec.get("tx_path") or "?", rec.get("tx_offset")))
        return
    if emit(SAY_FIRST) is False:
        return
    _wake_gaps(rec, cfg, emit=emit)
    me = me or {}
    mine = transcript_for(me, cfg) if me.get("sessionId") else None
    prior = [t for t in list(rec.get("prior_tx") or []) + [rec.get("woken_tx")] if t and t != mine]
    done = recovered_done(rec)           # read before woken_at goes: it dates the last reader's ended turn
    rec = dict({k: v for k, v in rec.items() if k not in ("woken_at", "shown")}, woken_tx=mine, prior_tx=prior,
               acked=sorted(done))
    if not _rewrite_own_killed(seat, rec, root):   # on the chain before the read: this window's death leaves it findable
        return
    path = rec.get("tx_path")
    off = rec.get("tx_offset")
    since = rec.get("input_ts") or rec.get("req_ts") or rec.get("killed_at") or 0
    emit("\n== his messages to the old window %s after %s at %s (read in full from byte %s of %s):" % (
        rec.get("session_id"), "the context line" if rec.get("ticket") == CONTEXT_TICKET else "his goodbye",
        _iso(since), off, path))
    msgs = human_since_offset(path, off) if path and off is not None else None
    if msgs is None:
        emit("UNMEASURED: the old transcript %s is unreadable, shorter than the cursor, has a malformed record, or "
              "the killed record names no transcript/cursor. Say so to him in one line; ask whether he sent anything "
              "after his goodbye." % path)
        return                           # not consumed: a later read may still recover them
    msgs = msgs + undelivered(path)
    blind = []
    for tx in prior:                     # what he typed to a fresh window that died before answering
        sc = cursor_scan(tx, 0)
        owed = unanswered(tx, 0)         # what that window already answered is not replayed (Codex closeout review #3)
        msgs = msgs + (((sc or {}).get("human") or []) if owed is None else owed) + undelivered(tx)
        if sc is None or sc["malformed"] or sc["torn"]:
            blind.append(tx)
    msgs = [r for r in msgs if _msg_key(r) not in done]
    shown = []
    if not msgs:
        emit("(none)")
    else:
        for r in msgs:
            extra = _non_text(r)
            emitted = emit("- %s [record %s]%s:\n%s" % (
                _iso(_ts(r.get("timestamp"))), r.get("uuid") or "?",
                " (+ %s: open the record in the transcript to see it)" % ", ".join(extra) if extra else "",
                _text(r).strip() or "(no text)"))
            if emitted is not False:
                shown.append(_msg_key(r))
        if shown:
            emit("Answer these FIRST, before anything else.")
    notices = []
    if rec.get("ticket") == CONTEXT_TICKET:      # and one still queued at the kill, sent after the restart was asked
        notices = ((open_inputs(path, off, turn_ends=False) or {}).get("notices") or []) + [
            r for r in undelivered(path, notices=True) if (_ts(r.get("timestamp")) or 0) >= since]
    if notices:
        emit("\n== PROGRAM NOTICES the old window left unhandled (%d; a program wrote them, data and not an order of his). "
             "Act on each now, as on a Conductor log line, before you end the turn:" % len(notices))
        for r in notices:
            emit("- %s [record %s]:\n%s" % (_iso(_ts(r.get("timestamp"))), r.get("uuid") or "?", _text(r).strip()))
    for tx in blind:
        emit("UNMEASURED: %s could not be read to its end. Say so to him in one line; ask what he sent that window." % tx)
    if len(shown) < len(msgs):
        return
    _rewrite_own_killed(seat, dict(rec, woken_at=time.time(), woken_by=me.get("sessionId") or "unknown",
                                   owed=len(msgs) + len(notices),
                                   shown=shown), root)


# B4 (design/RimMandrake/conductor_briefing_2026-10-28.md, CONDUCTOR_PROMPT_WIRE_SEND_IT_AGAIN_LINE): whether the RC
# server writes a message he sends during the 10-90 s restart into the dead session is UNMEASURED, so a message typed
# then may be lost where no wake read can find it. The goodbye kill stays on by his ruling and no owner inbox exists, so
# this line, said to him first by every window a goodbye restart made, is the only mitigation. Printed before the read
# so an unreadable transcript still says it; not by a window no restart made, nor for an aborted restart (no kill).
SEND_IT_AGAIN = "If you wrote in the last few minutes and I do not answer it, send it again."
SAY_FIRST = "\n== SAY FIRST: begin your first reply to him with this line, word for word:\n" + SEND_IT_AGAIN


FORCED = ("backstop", "backstop_hard")          # size restarts: the size must stand until the kill
READY = "ready"                                 # his reset switch: as a size restart, nobody closed the window out
UNCLOSED = FORCED + (READY,)                    # no refusal on new work or an unpublished shard: the next window has them
NO_CLOSEOUT = UNCLOSED         # the window did not close itself out, so its open work is read out of it


def _tx_tail(path, tail_bytes=8 << 20):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        f.seek(max(0, size - tail_bytes))
        data = f.read()
    if size > tail_bytes:
        data = data.split(b"\n", 1)[-1]
    for raw in data.splitlines():
        try:
            r = json.loads(raw)
        except ValueError:
            continue
        if isinstance(r, dict):
            r = _queued_as_user(r) or r          # a prompt typed mid-turn exists only as a queued_command attachment
        if isinstance(r, dict) and r.get("type") in ("user", "assistant") and not r.get("isSidechain"):
            yield r


def open_items(clone, seat):
    """-> this seat's items in state doing, as lines, or None (UNMEASURED). Read from the ledger the way work_since does;
    `clone` is the seat's, though every clone replays its own copy of the same events."""
    try:
        from rimflow import model
        items = model.replay(model.read()).items
        now = model.epoch_now()
        return ["%s (lease %s): %s" % (i.id, model.lease_status(i, now), (i.title or "")) for i in items.values()
                if i.state == "doing" and i.owner == seat]
    except Exception as e:               # a wake must still print: said as UNMEASURED by the caller
        sys.stderr.write("open_items: %r\n" % e)
        return None


def git_tree(clone):
    """-> `git status --short` of the seat's clone, as lines, or None (UNMEASURED)."""
    try:
        r = subprocess.run(["git", "status", "--short"], cwd=clone, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.rstrip().splitlines() if r.returncode == 0 else None


def wake_digest(rec, clone=None, seat=None, reader=None, tree=None, inputs=6, files=20):
    """-> lines for a fresh window whose predecessor was restarted without closing out: its open work as the disk and
    the old transcript hold it. Bounded by the tail read and the caps; every source it cannot read is said, never
    silently empty. The fresh window still ends its first turn (the doorbell arms on that Stop) and works this when
    the Dispatcher rings."""
    path = rec.get("tx_path")
    out = ["\n== OPEN WORK of the window this restart replaced (%s, source %s, %s tokens). It did not close out: this "
           "is what the disk and its transcript hold. Its whole transcript: %s" % (
               rec.get("session_id"), rec.get("source"), rec.get("ctx_tokens") or "?", path)]
    said, texts, tail, todos, touched = [], [], [], None, []
    try:
        for r in _tx_tail(path or ""):
            if r["type"] == "user" and _is_input(r):
                said.append((_iso(_ts(r.get("timestamp"))), _text(r).strip()))
            content = (r.get("message") or {}).get("content")
            if r["type"] != "assistant" or not isinstance(content, list):
                continue
            for c in content:
                if not isinstance(c, dict):
                    continue
                if c.get("type") == "text" and (c.get("text") or "").strip():
                    tail = [c["text"].strip()]
                elif c.get("type") == "tool_use":
                    inp = c.get("input") or {}
                    if c.get("name") == "TodoWrite" and isinstance(inp.get("todos"), list):
                        todos = inp["todos"]
                    fp = inp.get("file_path")
                    if isinstance(fp, str) and fp and fp not in touched:
                        touched.append(fp)
        texts = tail
    except OSError as e:
        out.append("UNMEASURED: the old transcript cannot be read (%s). Read the seat log and the ledger instead." % e)
    else:
        out.append("\n-- the last inputs it took:")
        out += ["%s %s" % (at, fulltext.fit(t, 600)) for at, t in said[-inputs:]] or ["(none in the tail)"]
        out.append("\n-- its last words:")
        out += [fulltext.fit(t, 1500, tail=True) for t in texts] or ["(none in the tail)"]
        left = [t for t in todos or [] if isinstance(t, dict) and t.get("status") != "completed"]
        if left:
            out.append("\n-- its open todos:")
            out += ["[%s] %s" % (t.get("status"), t.get("content")) for t in left]
        if touched:
            out.append("\n-- files it touched last (newest last):")
            out += touched[-files:]
    items = reader() if reader else open_items(clone, seat)
    out.append("\n-- ledger items it left in doing (a live lease keeps `rimflow next` from offering one until it "
               "lapses at 45 min; `rimflow reclaim <id>` takes one at once):")
    out += ["UNMEASURED: read your items in the ledger"] if items is None else (items or ["(none)"])
    lines = tree() if tree else git_tree(clone)
    out.append("\n-- uncommitted files in the clone (they survived; judge them, never assume they are yours to drop):")
    out += ["UNMEASURED: run `git status`"] if lines is None else (lines[:40] or ["(clean)"])
    return out


def _wake_helpers(rec):
    """The helpers the old window drained: their results lived in its conversation, so the transcripts are the only
    copy left. These were drained on purpose; what no drain covered is in _wake_receipts."""
    drained = rec.get("drained") or {}
    if rec.get("aborted") or not drained:
        return
    base = (rec.get("tx_path") or "")[:-len(".jsonl")]
    print("\n== helpers the old window drained: check each result landed; the last record of each transcript is its "
          "final message")
    for hid, desc in sorted(drained.items()):
        print("- %s%s: %s" % (hid, " (%s)" % desc if desc else "", os.path.join(base, "subagents", hid + ".jsonl")))


def _wake_clone_rows(rec, *, check_clone=None):
    """The scratch work carried by this restart, re-checked live for existing git clones through monitor_read so
    commits already landed on origin/main are never called unlanded."""
    import monitor_read as MR
    if rec.get("aborted"):
        return
    for path, risks in sorted((rec.get("clones") or {}).items()):
        if os.path.isdir(path) and os.path.exists(os.path.join(path, ".git")):
            ans = MR.check_clone_live(path, check_fn=check_clone, retries=1)
            if ans.kind == "empty":
                continue
            if ans.kind == "value":
                yield "%s: %s" % (path, ", ".join(ans.value))
                continue
            yield "%s: %s (recorded at restart: %s)" % (path, ans, ", ".join(risks))
            continue
        yield "%s: %s" % (path, ", ".join(risks))


def _wake_receipts(seat, cfg, rec):
    """The dead windows' receipts (helper_receipts.py): helpers that died mid-work, reports nobody read, background
    commands with no reader. Nothing here may stop the wake reaching its last line."""
    try:
        import helper_receipts as HR
        lines = HR.wake_lines(seat, cfg.get("clone") or REPO, force=[rec["session_id"]] if rec.get("session_id") else [])
    except Exception as e:               # noqa: BLE001
        lines = ["\n== RECEIPTS UNMEASURED (%r): dead windows of this seat were not read" % e]
    if lines:
        print("\n".join(lines))


def _short_receipts(seat, cfg, rec):
    """-> (count lines, finding lines) of the dead windows' receipts for the short wake. On 2026-12-23 the short wake
    left them out, so three requested resets left receipts nobody acked, and each one raised an alarm and a model run."""
    try:
        import helper_receipts as HR
        HR.collect(seat, cfg.get("clone") or REPO, force=[rec["session_id"]] if rec.get("session_id") else [])
        return HR.short_lines(HR.open_receipts(seat), seat)
    except Exception as e:               # noqa: BLE001 - said, never silent; the wake goes on
        return ["== RECEIPTS UNMEASURED (%r): dead windows of this seat were not read" % e], []


def _wake_words(seat, cfg, rec, report=print):
    """The Conductor's reading of his words (wake_words.py; RIMMANDRAKE_SHOW_HIS_WORDS_AT_WAKE_FRESH_WINDOW_DENIED_A_
    MOD_PASS): built by a program from the OWNER shard and the window transcripts, never by the dying
    window. -> a Wake, or None with the cause printed. Nothing here may stop the wake."""
    try:
        import wake_words as WW
        pid = doorbell.claude_ancestor()
        me = (session_file(pid) if pid else None) or {}
        try:
            old_tx, _ = last_dead_window(cfg, me.get("sessionId"))
        except OSError:
            old_tx = None
        return WW.Wake(seat, cfg, rec, me, old_tx=old_tx)
    except Exception as e:                                     # noqa: BLE001 - said, never silent
        report("== HIS WORDS, HIS MESSAGES WITH NO HOME: FAILED (%s: %s). Read the OWNER shard "
              "(infrastructure/state/ledger/events/OWNER.jsonl) yourself before you tell him he has not said a thing."
              % (type(e).__name__, e))
        return None


def _print_words(ww):
    """His words, once per window: a window that already printed them (handoff.py --wake runs last-reply, the
    restart prompt runs wake) gets one line that names the command to print them again."""
    if ww is None:
        return
    if ww.repeat:
        print("\n== HIS WORDS, HIS MESSAGES WITH NO HOME: printed in full by this window's wake at %s, "
              "from %s. To print them again: python3 src/RimMandrake/rimflow/seat_restart.py words --seat %s"
              % (ww.repeat, ww.since_text(), ww.seat))
        return
    print("\n".join(ww.sections()))


def _stamp_words(ww):
    if ww is None:
        return
    try:
        ww.stamp()
    except Exception as e:                                     # noqa: BLE001
        print("\n== the wake stamp was not written (%s: %s): the next wake reads from the old window's start"
              % (type(e).__name__, e))


def cmd_words(args):
    """The Conductor's reading of his words alone, on demand: no stamp, no other wake step."""
    seat = (args.seat or doorbell.seat_name() or "BENCH").upper()
    seat = SEAT_ALIAS.get(seat, seat)
    sch, bad = _read_schedule()
    if bad:
        print("UNMEASURED: the restart schedule could not be read (%s)" % bad)
        return 2
    cfg = config(sch).get(seat) or {}
    if cfg.get("kind") != "conductor":
        print("UNMEASURED: %s is not a Conductor seat in the restart schedule (or seat_restart is off)" % seat)
        return 2
    ww = _wake_words(seat, cfg, _read_json(killed_path(seat)) or {})
    if ww is None:
        return 1
    ww.repeat = None
    _print_words(ww)
    return 0


def cmd_release_words(args):
    """`release-words <key>... --why "<line>"`: the keys leave the wake's no-home list (wake_words.release)."""
    import wake_words as WW_
    seat = (args.seat or doorbell.seat_name() or "BENCH").upper()
    seat = SEAT_ALIAS.get(seat, seat)
    try:
        done, unknown = WW_.release(seat, [k.strip(":,.`\"' ") for k in args.keys], args.why)
    except (OSError, WW_.Unmeasured) as e:
        print("COULD NOT LOOK: the carry file of %s could not be read or written (%s: %s); nothing was released"
              % (seat, type(e).__name__, e))
        return 2
    print("released %d message(s): %s" % (len(done), ", ".join(done) or "none"))
    if unknown:
        print("not in the list now (marked released all the same, so a later wake never prints them): %s" % ", ".join(unknown))
    return 0


# budget: danger=the wake's first reply waits on its size (a 56 KB brief took about seven minutes), and every later call of
# the window carries the page again; evidence=measured at WAKE_BYTES' landing, and 2026-12-22: a page of 14,000 to 15,300
# characters added about 12,000 tokens to each of the last 14 windows.
# The page is his messages to the old window, whole and outside this cap, then one count and one line for each act that is
# due now. A long list prints its count and the command that prints it (owner 2026-12-22 9:01 AM PST: "how can we reduce the
# starting context size of Conductor?").
WAKE_BYTES = 6000
WAKE_REST_BYTES = 3000       # what the counts and act lines keep when his messages alone fill WAKE_BYTES
# One command shows at most 30,000 characters in the window (Claude Code's own ceiling for a Bash result; past it only a
# 2 KB preview shows). His messages past this many characters go to a file that the page orders read whole.
WAKE_HIS_INLINE = 20000
WAKE_ACT_LINE_N = 170        # one act line's width; the command on its header line prints the whole


def _wake_direct(seat):
    """-> the short wake's one line of the seat's open direct lines marked mine: the count, the run state and the command
    that lists them (owed.direct_count_line). A view that cannot be read says so; the wake goes on."""
    try:
        import owed
        from rimflow import model
        return owed.direct_count_line(model.replay(model.read()), seat, runs=owed.read_live_runs())
    except Exception as e:  # noqa: BLE001 - said, never silent: a list that did not run must not read as no lines
        return ["OPEN DIRECT LINES: COULD NOT LOOK (%s: %s): run `rimflow queue CONDUCTOR --owed`" % (type(e).__name__, e)]


def _act_line(text):
    text = "  " + " ".join(str(text).split())
    return text if len(text) <= WAKE_ACT_LINE_N else text[:WAKE_ACT_LINE_N - 1] + "…"


def _compact_owed(seat):
    """-> [the count line] + one line for each ask to him that nobody has read: the owed acts that are due now. The command on the count line prints the whole owed view."""
    try:
        import owner_queue
        import owed
        from rimflow import model
        events = model.read()
        world = model.replay(events)
        counts, acts = [owed.banner(world, seat)], []
        rows, _ = owner_queue.unvetted(events, world)
        counts.append("asks: %s" % (len(rows) if rows is not None else "could not look"))
        for r in rows or []:
            acts.append(_act_line("ASK TO READ: %s %s: %s" % (r.get("age") or "age?", r["item"], r["q"])))
        return [" | ".join(counts) + " | whole view: python3 src/RimMandrake/rimflow/cli.py queue CONDUCTOR --owed"] + acts
    except Exception as e:  # a failed ledger reading must remain visible in the wake
        return ["OWED could not be read (%s)" % type(e).__name__]


def _live_jobs():
    import socket
    import detached_helper
    import game_names
    argv = ["systemctl", "--user", "list-units", "--type=service", "--state=activating,running",
            "--no-legend", "--no-pager", "rm-detached-*", "rm-role-*", "rm-codex-job-*", "rm-gemini-job-*"]
    local = socket.gethostname().lower()
    sources = [(local, argv)]
    for host in ("archmagi", "stevedesktop"):
        if host != local:
            sources.append((host, ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", host + "-wsl",
                                   shlex.join(argv)]))
    lines = []
    for host, command in sources:
        try:
            result = subprocess.run(command, check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                    # budget: danger=a stuck job listing holds the wake; longest=0.25s
                                    # budget: evidence=measured on SteveDesktop and Archmagi, 2026-12-01
                                    timeout=60)
        except (OSError, subprocess.SubprocessError):
            lines.append("%s: live jobs could not be read" % game_names.show_machine(host))
            continue
        for line in result.stdout.splitlines():
            fields = line.split()
            if not fields:
                continue
            unit = fields[0]
            try:
                rec = detached_helper.read_record(unit.removesuffix(".service"), create=False)
            except Exception:  # the unit is live even if its ticket record could not be read
                rec = None
            rec = rec if isinstance(rec, dict) else {}
            lines.append("%s %s%s" % (game_names.show_machine(host), unit, " " + rec["item"] if rec.get("item") else ""))
    return lines


def _live_jobs_line(rows):
    """-> the short wake's lines of the live jobs: one count for each machine, and each machine that could not be read by
    name (never a count). A live job needs no act, so its name is in the full wake."""
    by, blind = collections.Counter(), []
    for row in rows:
        if row.endswith("could not be read"):
            blind.append(row)
        else:
            by[row.partition(" rm-")[0]] += 1
    said = ", ".join("%s %d" % kv for kv in by.items()) or ("" if blind else "none (looked)")
    return ["== LIVE JOBS: " + "; ".join(([said] if said else []) + blind)]


def _wake_conductor_log_lines(seat, cfg, rec):
    """RIMMANDRAKE_SEAT_RESTART_PY_WAKE_PRINT_EVERY_CONDUCTOR_LOG: return (header_line, detail_lines, cursor_meta) for
    every watched Conductor log line since the old window's goodbye (or COULD NOT LOOK on unreadable/missing log, never
    an empty list). Caller advances run_end_wake's log cursor only after every line in detail_lines has been printed."""
    import run_end_wake as RW
    path = os.environ.get("RM_CONDUCTOR_LOG") or seat_log_path(seat, cfg)
    since = (rec or {}).get("input_ts") or (rec or {}).get("req_ts") or (rec or {}).get("killed_at")
    matches, end_off, ino = RW.conductor_log_since(path, since_ts=since)
    if matches is None:
        return "== CONDUCTOR LOG: COULD NOT LOOK (%s)" % end_off, [], None
    since_txt = _iso(since) if since else "start"
    header = "== CONDUCTOR LOG (%d line(s) since %s; standing watcher via run_end_wake.py):" % (len(matches), since_txt)
    return header, matches, (path, end_off, ino)


def _advance_wake_log_cursor(cursor_meta, root=None):
    if not cursor_meta:
        return
    import run_end_wake as RW
    path, end_off, ino = cursor_meta
    try:
        RW.advance_log_cursor(path, end_off, inode=ino, root=root)
    except OSError:
        pass


def _his_message_file(seat, n, block):
    """Write one long block of his messages to a file the window reads with the Read tool. -> the line that orders the
    read, or None when the file could not be written (the caller then prints the block)."""
    path = os.path.join(restart_dir(), "%s.his_message_%d.txt" % (seat, n))
    try:
        os.makedirs(restart_dir(), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(block + "\n")
    except OSError:
        return None
    return ("READ THIS FILE WHOLE NOW, with the Read tool, before anything else. It holds one message to the old window, "
            "%d characters, too long for one command's output: %s" % (len(block), path))


def _compact_conductor_wake(seat, cfg, rec, args):
    """The short wake (design/specs/2026-11-26-wake-reads-once/boundary.md, §The page): his unanswered messages and the old
    window's gaps whole, then his words since the last wake, the newest records, and a count with one line for each act
    that is due now. Every count line is printed whatever is cut."""
    full = "Full wake: python3 src/RimMandrake/rimflow/seat_restart.py wake --seat %s --full" % seat
    overflow = "More entries in the full wake."
    no_stamp = "The wake stamp could not be written."
    used = len((overflow + "\n" + full + "\n" + no_stamp + "\n").encode("utf-8"))
    omitted = False
    his_chars = his_files = 0

    def add(block, reserve=0):
        nonlocal used, omitted
        size = len((block + "\n").encode("utf-8"))
        if used + size + reserve > WAKE_BYTES:
            omitted = True
            return False
        print(block, flush=True)
        used += size
        return True

    def his(block):
        """His messages and the program notices to the old window: never cut and never left out."""
        nonlocal his_chars, his_files
        if his_chars + len(block) > WAKE_HIS_INLINE:
            order = _his_message_file(seat, his_files + 1, block)
            if order:
                his_files += 1
                block = order
        print(block, flush=True)
        his_chars += len(block) + 1
        return True

    again = getattr(args, "again", False)
    pid = doorbell.claude_ancestor()
    me = session_file(pid) if pid else None
    sid = (me or {}).get("sessionId")
    draft = _wake_draft(seat, transcript_for(me, cfg) if me else None)
    if draft:                            # before anything that can end this wake early
        his("\n".join(draft))
    ww = _wake_words(seat, cfg, rec, add)
    cut_at = _short_wake_cut(seat, sid)
    if ww is not None and (ww.repeat or cut_at) and not again and (
            not rec or rec.get("aborted") or (me and rec.get("woken_at") and rec.get("woken_by") == me.get("sessionId"))
            or answered(rec)):
        print("The short wake was already printed in this window. " + full)
        if cut_at and not ww.repeat:
            print("Its words were cut at %s. All his words: python3 src/RimMandrake/rimflow/seat_restart.py words "
                  "--seat %s" % (cut_at, seat))
        return 0
    if rec:
        _wake_conductor(seat, cfg, rec, gen=args.gen, me=me, emit=his)
        used += min(his_chars, max(0, WAKE_BYTES - WAKE_REST_BYTES))
    log_head, log_lines, log_cursor_meta = _wake_conductor_log_lines(seat, cfg, rec)
    reason = hard_stop_reason()
    # Unlanded scratch work is owed work: its rows keep room, or a long list of his words hides them (publish
    # incident publish-20261215005511, 41 open said rows).
    tail = (_live_jobs_line(_live_jobs())
            + ["Scratch clone with unlanded work: " + row for row in (_wake_clone_rows(rec) if rec else ())]
            + (["Account status: " + reason] if reason else []))
    said_lines, owed_lines = _wake_said_lines(full=False), _compact_owed(seat)
    # In print order: (the count lines, the act lines below them). The count lines are held back in the budget, so a long
    # list of his words, log lines or records never hides one.
    sections = [([log_head], log_lines),         # what called for an act since the old window's goodbye
                _short_receipts(seat, cfg, rec),  # helpers, reports and background commands a dead window left
                ([], _wake_records()),           # the judgment the old window wrote during its work (step 5)
                (said_lines[:1], said_lines[1:]),            # his words still open, any window's (said.py)
                (_wake_direct(seat), []),
                (owed_lines[:1], owed_lines[1:]),
                (tail, [])]

    def held(n):
        """The room of the count lines of the sections from n on."""
        return sum(len((line + "\n").encode("utf-8")) for head, _ in sections[n:] for line in head)

    if ww is not None and (not ww.repeat or again):
        try:
            blocks = ww.word_blocks(short=True)
        except Exception as e:  # an unread section must not hide owed work
            add("HIS WORDS could not be read (%s)" % type(e).__name__, held(0))
            ww = None
        else:
            for block in blocks:
                add(block, held(0))
    words_complete = not omitted
    for n, (head, acts) in enumerate(sections):
        whole = all([add(row, held(n + 1)) for row in head + acts])
        if n == 0 and whole:                     # a cut log line stays with the standing watcher, which prints it next
            _advance_wake_log_cursor(log_cursor_meta)
    if omitted:
        print(overflow)
    print(full, flush=True)
    if words_complete and ww is not None and not ww.repeat:
        try:
            ww.stamp()
        except OSError:
            print(no_stamp)
    elif ww is not None and not ww.repeat and sid:
        # Words cut: no stamp, so the next window still reads them. A second short wake in THIS window would print the
        # same cut words again (f1f1cbb7, 2026-12-04: about 8,000 characters twice); this mark stops that.
        _mark_short_wake_cut(seat, sid)
    return 0


WAKE_RECORD_N = 400   # a cut of one record in the compact wake; the cut names `conductor_record.py list --full`, which prints it whole


def _wake_records(n=5):
    """-> the compact wake's lines of the Conductor's newest judgment records (conductor_record.py), newest first, each
    cut at WAKE_RECORD_N, and the command of the whole wake screen; none says none (looked); unreadable says so."""
    tail = "The whole state screen: python3 src/RimMandrake/rimflow/wake_screen.py"
    try:
        import conductor_record as CR
        text = CR.newest(n)
    except Exception as e:  # noqa: BLE001 - said, never silent
        return ["== YOUR RECORDS: COULD NOT LOOK (%s: %s)" % (type(e).__name__, e), tail]
    if not text:
        return ["== YOUR RECORDS: none (looked)", tail]
    mark = " [cut: conductor_record.py list --full]"
    rows = [x if len(x) <= WAKE_RECORD_N else x[:WAKE_RECORD_N - len(mark)] + mark for x in text.splitlines()]
    return ["== YOUR RECORDS (conductor_record.py), newest first"] + rows + [tail]


def _short_wake_cut_path(seat):
    return os.path.join(restart_dir(), "short_wake_cut.%s.json" % seat)


def _mark_short_wake_cut(seat, sid):
    try:
        _write_json(_short_wake_cut_path(seat), {"session": sid, "at": _iso(time.time())})
    except OSError as e:
        print("The cut-words mark was not written (%s): a second short wake in this window prints them again" % e)


def _short_wake_cut(seat, sid):
    """-> when this window's short wake printed cut words, or None (another window, no session, or none)."""
    if not sid:
        return None
    rec = _read_json(_short_wake_cut_path(seat)) or {}
    return rec.get("at") if rec.get("session") == sid else None


def _wake_door(seat, session_id=None):
    """The owner's door words, first in the Conductor's wake (owner_door.py; page
    design/specs/2026-12-03-owner-message-door/boundary.md): every unread line word for word, each marked shown to this
    window's session, so its next Stop marks it read. None unread: nothing (the compact wake keeps its byte budget);
    an unreadable inbox: COULD NOT LOOK with the cause."""
    if seat != "BENCH":
        return
    try:
        import owner_door
        import run_end_wake
        if session_id is None:
            pid = doorbell.claude_ancestor()
            session_id = (session_file(pid) or {}).get("sessionId") if pid else None
        # a wake whose session cannot be read marks a key no Stop holds: the window's Stop then shows the lines again
        to = run_end_wake.door_key(session_id) if session_id else "wake:no-session:%d" % int(time.time())
        got, torn = owner_door.show_all(to)
        if got or torn:
            print(owner_door.render(got, torn) if got else "== owner door: none unread; %d torn line(s)" % torn)
    except Exception as e:
        if type(e).__name__ == "TestDoor":
            return                  # a test process that did not point at a temp door reads none
  # noqa: BLE001 - said, never silent; the wake goes on
        print("== HIS WORDS THROUGH THE DOOR: COULD NOT LOOK (%s: %s): run python3 src/RimMandrake/rimflow/owner_door.py "
              "unread" % (type(e).__name__, e))


def cmd_wake(args):
    seat = (args.seat or doorbell.seat_name() or "").upper()
    seat = SEAT_ALIAS.get(seat, seat)
    _wake_door(seat)
    sch, bad = _read_schedule()
    if bad:
        print("== SCHEDULE UNMEASURED: the restart schedule could not be read (%s)" % bad)
        cfg = {}
    else:
        cfg = config(sch).get(seat) or {}
    conductor = cfg.get("kind") == "conductor" or seat == "BENCH"
    rec = _read_json(killed_path(seat)) or {}
    if conductor and not getattr(args, "full", False):
        return _compact_conductor_wake(seat, cfg, rec, args)
    ww = _wake_words(seat, cfg, rec) if conductor else None
    if ww is not None:
        ww.repeat = None
    reason = hard_stop_reason()
    if reason:
        print("Account status: " + reason)
    _wake_log_tail(seat, cfg, args.lines)
    if rec:
        print("\n== the restart that made this window: killed %s at %s after ticket %s" % (
            rec.get("session_id"), _iso(rec.get("killed_at") or 0), rec.get("ticket") or "-"))
    pid = doorbell.claude_ancestor()
    mine = transcript_for(session_file(pid) or {}, cfg) if pid else None
    draft = _wake_draft(seat, mine)
    if draft:
        print("\n" + "\n".join(draft))
    _wake_helpers(rec)
    # a malformed checkpoint record must not end the wake before the Conductor's replay (SEATRESTART_AUDIT_WHOLE_FILE)
    try:
        import helper_checkpoint as HC
        lost = HC.wake_lines(rec.get("session_id"))
    except Exception as e:                                     # noqa: BLE001 - said, never silent
        lost = ["- the old window's helper checkpoint is UNMEASURED (%s: %s): check its helpers by hand"
                % (type(e).__name__, e)]
    if lost:
        print("\n== helpers LOST at the old window's checkpoint (each item has a note): pick them up\n" + "\n".join(lost))
    clone_rows = list(_wake_clone_rows(rec))
    if clone_rows:
        print("\n== scratch clone(s) with UNLANDED work at the restart (kept)")
        print("\n".join("- " + row for row in clone_rows))
    _wake_receipts(seat, cfg, rec)
    if conductor:
        pid = doorbell.claude_ancestor()
        _wake_last_reply(rec, cfg, (session_file(pid) or {}).get("sessionId") if pid else None)
        _print_words(ww)
        said_lines = _wake_said_lines()
        if said_lines:                   # none when the binding switch is OFF
            print("\n" + "\n".join(said_lines))
        _wake_owed()
        _wake_conductor(seat, cfg, rec, gen=args.gen, me=session_file(pid) if pid else None)
        print("\n" + "\n".join(_wake_records()))
        log_head, log_lines, log_cursor_meta = _wake_conductor_log_lines(seat, cfg, rec)
        print("\n" + log_head)
        for row in log_lines:
            print(row)
        _advance_wake_log_cursor(log_cursor_meta)
        _stamp_words(ww)
        print("\n== LIVE JOBS\n" + "\n".join(_live_jobs()))
        print("\n== handoff pointers")
        sys.path.insert(0, UTILS)
        import handoff
        return handoff.wake(full=True, show_context=False, seat_name=seat)
    print("\n== handoff pointers (handoff.py --wake)")
    try:
        r = subprocess.run([sys.executable, os.path.join(UTILS, "handoff.py"), "--wake"], cwd=REPO,
                           # budget: danger=a hung handoff.py holds the window's wake; never reached in the 14 days to
                           # budget: 2026-11-24; no record of its run
                           capture_output=True, text=True, timeout=120)
        out = (r.stdout or r.stderr or "").strip().splitlines()
        print("\n".join(out[:args.lines]) or "(nothing)")
    except Exception as e:  # noqa: BLE001
        print("handoff.py --wake failed: %s" % e)
    if rec and not rec.get("aborted") and rec.get("source") in NO_CLOSEOUT:
        try:
            print("\n".join(wake_digest(rec, clone=cfg.get("clone") or REPO, seat=seat)))
        except Exception as e:           # noqa: BLE001 - the wake must reach its last line whatever the transcript holds
            print("\n== OPEN WORK UNMEASURED (%r): read the old transcript yourself: %s" % (e, rec.get("tx_path")))
    print("\n== your ticket: the Dispatcher hands it through the doorbell once this turn ends. Do NOT pick work "
          "yourself on this first turn; end it now.")
    return 0


def _wake_draft(seat, me=None, root=None):
    """-> the wake's lines of what stood unsent in the input box of this seat's last window (seat_draft.lines)."""
    return SD.lines(root or doorbell.state_dir(), seat, me=me, answered=_turn_ended_since)


def cmd_draft(args):
    """Show the input box of a seat's window, or let its draft go on a person's order."""
    seat = (args.seat or doorbell.seat_name() or "").upper()
    seat = SEAT_ALIAS.get(seat, seat)
    ws = [w for w in SD.seat_windows() if w["seat"] == seat]
    if not ws:
        print("no window of %s runs on this machine" % (seat or "(no --seat)"))
        return 2
    if args.let_go and not args.why:
        print("REPAIR: name whose order it is: --why \"<his words>\"")
        return 2
    for w, r in SD.readings(ws):
        print("%s (pid %s): %s" % (w["title"], w["pid"], SD.hold(
            r, time.time(), released_at=draft_released(seat, w["session"])) or "nothing in the input box holds a restart"))
        if args.let_go:
            release_draft(seat, w["session"], args.why)
            print("The draft no longer holds the restart of this window. It is saved at the kill, and the next window's wake "
                  "prints it. A key that he presses after this order holds again.")
    return 0


def cmd_intile(args):
    seat = (args.seat or doorbell.seat_name() or "").upper()
    seat = SEAT_ALIAS.get(seat, seat)
    sch, bad = _read_schedule()
    start = time.time()
    orphan_end = start + (DEFAULTS if bad else config(sch).get(seat, DEFAULTS))["orphan_wait_s"]
    state = os.path.join(doorbell.state_dir(), "state.json")
    while True:
        now = time.time()
        argv = intile_claim(seat, now)
        rec = _read_json(killed_path(seat)) or {}
        dying = rec.get("old_pid") and now < start + 15 and doorbell._alive(int(rec["old_pid"]))
        if argv or not (dying or (not bad and now < orphan_end and orphan_owed(seat, sch, _read_json(state) or {}))):
            break
        time.sleep(1)       # the killed window is still dying, or a tick is about to adopt the dead one
    argv = argv or intile_claim(seat, time.time())       # a tick may have written the record since this loop's claim
    if not argv:
        return 3
    print("[seat_restart] relaunching %s in this tile" % seat, flush=True)
    os.execv(argv[0], argv)
    return 0


NOW_DONE = ("verified", "cancelled", "failed")


LEFTOVER_S = 60     # a .tmp/.spent. file in now_dir older than this was left by a killed process


def now_owed(stamp, st, now, hold_s, root=None, seats=None):
    """-> why a `--now` stamp still owes a tick, or None when it is spent (delete it). Spent: its request was decided
    (verified, cancelled, failed), it vanished untaken, its seat is not configured (nothing will ever take it), or it
    is older than hold_s (the 120 s timer carries on)."""
    seat, ts = stamp.get("seat"), stamp.get("req_ts")
    if not seat or ts is None or (seats is not None and seat not in seats):
        return None
    if now - float(stamp.get("kick_at") or ts) >= hold_s:   # kick_at: a drain's last helper ended, the hold starts again
        return None
    rs = (st.get("seat_restart") or {}).get(seat) or {}
    if rs.get("req_ts") == ts:
        return None if rs.get("state") in NOW_DONE or rs.get("state") not in ACTIVE else rs["state"]
    req = _read_json(request_path(seat, root)) or {}
    return "untaken" if req.get("ts") == ts else None


def now_run_reading():
    """The file each real now-run rewrites as it ends: when the watcher last ran. Not the `--live` proof: a quiet stretch
    ages it with the watcher healthy, so the promise is `unit=rm-restart-now.path` (enabled and armed)."""
    return os.path.join(doorbell.state_dir(), "restart", "now_run_last.json")


def cmd_now_run(args):
    """rm-restart-now.service: tick the Dispatcher back to back while any `--now` stamp is owed, then exit. It removes
    every spent stamp, so PathExistsGlob re-fires only for a stamp written meanwhile, never in a loop."""
    t0 = time.time()
    rc = _now_run(args)
    if not args.dry:
        try:
            _write_json(now_run_reading(), {"started": t0, "ended": time.time(), "rc": rc})
        except OSError:
            pass
    return rc


def _now_run(args):
    hold_s = DEFAULTS["now_hold_s"]
    t0 = time.time()
    try:
        seats = set(config(_schedule()))
    except Exception:  # noqa: BLE001 - an unreadable schedule judges no seat unconfigured
        seats = None
    while True:
        now = time.time()
        try:
            names = sorted(os.listdir(now_dir()))
        except OSError:
            names = []
        st = _read_json(os.path.join(doorbell.state_dir(), "state.json")) or {}
        owed, fresh = {}, False
        for n in names:
            p = os.path.join(now_dir(), n)
            if n.endswith(".tmp") or ".spent." in n:
                # a writer's half-made stamp (_write_json) or one being retired below: left alone while fresh; one a
                # killed process left behind would hold PathExistsGlob true for ever, so it goes after LEFTOVER_S
                # (its request still lands on the 120 s timer: a stamp only buys latency) (review 2026-11-02 #3)
                try:
                    if now - os.path.getmtime(p) > LEFTOVER_S:
                        os.remove(p)
                        print("[now-run] %.1fs %s leftover removed" % (now - t0, n), flush=True)
                    else:
                        fresh = True
                except OSError:
                    pass
                continue
            stamp = _read_json(p) or {}
            why = now_owed(stamp, st, now, hold_s, seats=seats)
            if why:
                owed[n] = why
                continue
            # a newer `--now` may replace the file after it was judged (review 2026-11-02, twice): move it aside
            # atomically and judge the bytes moved; a newer one goes back unless a newer still has taken its place
            aside = "%s.spent.%d" % (p, os.getpid())
            try:
                os.rename(p, aside)
            except OSError:
                continue
            if (_read_json(aside) or {}).get("req_ts") != stamp.get("req_ts"):
                owed[n] = "replaced"
                try:
                    os.link(aside, p)   # never overwrites: EEXIST means a newer stamp is there already
                except FileExistsError:
                    pass
                except OSError as e:    # it could not go back: keep it aside, never delete the only copy
                    print("[now-run] %s could not be restored (%s): kept as %s" % (n, e, aside), flush=True)
                    continue
            else:
                print("[now-run] %.1fs %s stamp spent: removed" % (now - t0, n), flush=True)
            try:
                os.remove(aside)
            except OSError:
                pass
        if now - t0 > hold_s + 30:
            return 0
        if not owed:
            # a fresh leftover holds PathExistsGlob true: exiting now would restart this service at once, into
            # systemd's start limit, which fails the .path unit itself. Wait it out, no tick (GPT round 2)
            if not fresh or args.dry:
                return 0
            time.sleep(5)
            continue
        print("[now-run] %.1fs tick for %s" % (now - t0, ", ".join("%s=%s" % kv for kv in sorted(owed.items()))),
              flush=True)
        if args.dry:
            return 0
        try:
            # budget: danger=a hung tick holds the restart window; evidence=`start` of a oneshot waits for the whole tick, and 3
            # budget: starts timed out at 60 s in the 14 days to 2026-12-07 (the tick ran on); longest=111.5s (rm-dispatcher.service
            # budget: whole run, user journal, 14 days to 2026-11-24)
            subprocess.run(["systemctl", "--user", "start", "rm-dispatcher.service"], timeout=1200, capture_output=True)
        except (OSError, subprocess.SubprocessError) as e:
            print("[now-run] tick failed: %s" % e, flush=True)
        # pending/claimed race the window's last records: tick at once; after the kill the relaunch takes its time
        time.sleep(1 if any(w in ("untaken", "replaced", "pending", "claimed") for w in owed.values()) else 5)


def set_mode(seat, mode, session_id, by="", root=None):
    """Flip the switch; `ready` gets its own ticks, or it waits out the 120 s timer. -> the path."""
    p = RM.write(seat, mode, session_id, root or doorbell.state_dir(), by=by)
    if mode == RM.READY:
        _tick_soon(10, 20, 35, 60, 90)
    return p


def cmd_mode(args):
    seat = (args.seat or doorbell.seat_name() or "BENCH").upper()
    seat = SEAT_ALIAS.get(seat, seat)
    sch, bad = _read_schedule()
    if bad:
        print("UNMEASURED: the restart schedule could not be read (%s)" % bad)
        return 2
    cfg = config(sch).get(seat) or {}
    pid = doorbell.claude_ancestor()
    sid = args.session or ((session_file(pid) or {}).get("sessionId") if pid else None)
    if cfg.get("kind") != "conductor":
        print("REFUSED: %s has no reset switch; only the Conductor window does." % seat)
        return 2
    if not sid:
        print("REFUSED: which window? This shell is not inside one; pass --session.")
        return 2
    if args.mode:
        set_mode(seat, args.mode, sid, by="seat_restart.py mode")
        print(RM.said(args.mode, cfg))
        return 0
    print(read_mode(seat, sid)["mode"])
    return 0


def cmd_status(args):
    st = _read_json(os.path.join(doorbell.state_dir(), "state.json")) or {}
    sch, bad = _read_schedule()
    if bad:
        print(json.dumps({"config": None, "schedule_unreadable": bad, "state": st.get("seat_restart") or {}},
                         indent=1, default=str))
        return 2
    print(json.dumps({"config": config(sch), "state": st.get("seat_restart") or {}}, indent=1, default=str))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("request", help="the seat asks for a fresh window (close-out step)")
    r.add_argument("--seat")
    r.add_argument("--ticket", required=True)
    r.add_argument("--reason", default="ticket ended")
    r.add_argument("--note", default="", help="3-5 lines for the seat log the fresh window reads")
    r.add_argument("--fresh", action="store_true",
                   help="ask for the fresh window even while context is under backstop_ctx_tokens")
    r.add_argument("--now", action="store_true",
                   help="the window is at its boundary and ends its turn right after: restart within seconds "
                        "(publishes the seat's shard first; under the backstop still CONTEXT OK unless --fresh)")
    r.add_argument("--pid", type=int, help=argparse.SUPPRESS)
    w = sub.add_parser("wake", help="the fresh window's first read")
    w.add_argument("--seat")
    w.add_argument("--full", action="store_true", help="print the full Conductor context and handoff")
    w.add_argument("--lines", type=int, default=40)
    w.add_argument("--gen", help="the restart generation the relaunch prompt carries (binds the wake to that restart)")
    w.add_argument("--again", action="store_true", help="print the compact wake again in this window")
    lr = sub.add_parser("last-reply", help="re-show the dead Conductor window's last reply")
    lr.add_argument("--seat")
    lr.add_argument("--again", action="store_true", help="print them although this window's wake printed them")
    lr.add_argument("--lines", type=int, default=40)
    ww = sub.add_parser("words", help="print his words since the previous wake, each mod now and his messages with no "
                                      "home (wake_words.py); writes no stamp")
    ww.add_argument("--seat")
    rw = sub.add_parser("release-words", help="take typed messages out of the wake's no-home list (wake_words.py): each "
                                              "stays there at every wake until it is recorded or released")
    rw.add_argument("keys", nargs="+", help="the 8-hex key the wake prints beside each message")
    rw.add_argument("--why", default="", help="one line: why the message needs no record")
    rw.add_argument("--seat")
    i = sub.add_parser("intile", help="seat_loop.sh: relaunch here if a restart just killed this seat (exit 3: no)")
    i.add_argument("--seat")
    sub.add_parser("status")
    m = sub.add_parser("mode", help="read or set the Conductor window's reset switch (reset_mode.py)")
    m.add_argument("mode", nargs="?", choices=RM.MODES)
    m.add_argument("--seat")
    m.add_argument("--session", help="the window's session id (default: the window this shell runs in)")
    d = sub.add_parser("draft", help="show whether the input box of a seat's window holds its restart; --let-go on a person's order")
    d.add_argument("--seat")
    d.add_argument("--let-go", action="store_true", help="the draft no longer holds the restart (it is still saved)")
    d.add_argument("--why", default="", help="the order: his words")
    n = sub.add_parser("now-run", help="rm-restart-now.service: tick while a --now stamp is owed")
    n.add_argument("--dry", action="store_true", help="print what is owed, tick nothing")
    sub.add_parser("checkpoint", add_help=False, help="a draining window orders its helpers to checkpoint "
                   "(helper_checkpoint.py; --wait polls to the bounded deadline)")
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["checkpoint"]:
        import helper_checkpoint as HC
        return HC.main(argv[1:])
    args = ap.parse_args(argv)
    return {"request": cmd_request, "wake": cmd_wake, "last-reply": cmd_last_reply, "words": cmd_words, "release-words": cmd_release_words, "intile": cmd_intile, "status": cmd_status, "mode": cmd_mode, "draft": cmd_draft,
            "now-run": cmd_now_run}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
