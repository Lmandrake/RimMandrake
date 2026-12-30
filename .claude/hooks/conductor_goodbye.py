#!/usr/bin/env python3
"""Conductor goodbye — UserPromptSubmit (CONDUCTOR_GOODBYE_DESIGN_FRESH_EACH_TIME).

WHY THIS EXISTS. The Conductor window (seat key BENCH, session CONDUCTOR) is meant to be fresh each time he comes
back (design/RimMandrake/conductor_briefing_2026-10-28.md B2/B3). When his WHOLE message is a goodbye, this hook puts
the light close-out into that window's context on that turn: each promised act left unfinished in the sitting as one
direct line marked mine (`rimflow direct open mine`; a finished act needs none), his rulings onto the ledger, 3-5 lines to the Conductor log, then `seat_restart.py request --seat BENCH --fresh --now`, and the Dispatcher
relaunches a fresh CONDUCTOR window at once, and no sent text can stop it (seat_restart.py, kind "conductor", goodbye_quiet_s);
unsent text in the input box is saved and never holds his goodbye (seat_restart.his_goodbye, 2026-12-30).
The hook asks for that restart itself (fire), so his goodbye waits for no turn; the steps above are the fallback.
The kill is his accepted risk (owner 2026-10-29: "Leave the goodbye kill on. If I'm typing at the same time it's an
acceptable risk."); the context backstop for this window is on with Foundry's limits (seat_restart.seats.BENCH._why_backstop).

Only a whole-message goodbye fires: src/RimMandrake/rimflow/goodbye_phrase.py (case-folded, apostrophes dropped,
every run of non-word characters read as one space; letters of any script stay) compared WHOLE against
seat_restart.seats.BENCH.goodbye_phrases. "goodbye to the old pipe system" and "goodbye 取消" never fire. Only the
Conductor window fires: AGENT_SEAT BENCH and a session name the BENCH seat answers to (CONDUCTOR if the schedule is
unreadable). A window whose session file cannot be read gets one diagnostic line, never the close-out.
A launched run (RM_ROLE_UNIT set: a Dispatcher role run or a detached helper) prints nothing at all, OWED line included.

His whole message can also be the reset switch (src/RimMandrake/rimflow/reset_mode.py: hold / ready / auto,
CONDUCTOR_RESET_FIX_KILLED_MID_READ): the same identity gate, then the switch is written by this hook, not left to the window.

On an ordinary prompt it prints this window's own refused or held restart, if any (restart_notice), so a window
whose HANDOFF READY was refused or held stops saying it into the void, and the owed view's first line, `OWED n …`
(owed_line; rimflow/owed.py, RIMMANDRAKE_LIST_CONDUCTOR_OWES_FIRST_AT_EVERY_WAKE), so the oldest debt is in front of every
turn. On an ordinary prompt, the last reply's uncovered promises are advisory only (untracked_lines;
rimflow/promise_scan.py). The owner's principle of 2026-12-05 ("Known work is done directly") makes work finished in the
same sitting need no item, so only the goodbye asks for a mark for unfinished work.
Unreadable input must never block his message (exit 0 always).
On his goodbye it starts the restart request (fire); the Dispatcher acts on it, and only a live helper, the bridge or PAUSE
holds it.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RIMFLOW = ROOT / "src" / "RimMandrake" / "rimflow"
SCHEDULE = Path(os.environ.get("CONDUCTOR_GOODBYE_SCHEDULE") or RIMFLOW / "dispatcher_schedule.json")  # seam: tests
SEAT = "BENCH"
FIXED_NAME = "CONDUCTOR"         # the Conductor window's name when the schedule cannot be read (P2-8)
UNREADABLE_SEAM = "__UNREADABLE__"
sys.path.insert(0, str(RIMFLOW))
try:
    import goodbye_phrase as GP  # the one shared rule (seat_restart.py request applies it too)
except Exception:  # noqa: BLE001 - unloadable rule: the hook stays silent (main), never blocks his message
    GP = None


def norm(text):
    return GP.norm(text)


def RESET_WORDS(prompt):
    import reset_mode
    return reset_mode.mode_of_words(GP.norm(prompt))


def _bench_restart(sch):
    return (((sch or {}).get("seat_restart") or {}).get("seats") or {}).get(SEAT)


def phrases(sch):
    return GP.phrases(_bench_restart(sch), default=())


def is_goodbye(prompt, phr):
    return GP.is_goodbye(prompt, phr)


def _names(sch):
    if not sch:
        return [FIXED_NAME]
    base = ((sch or {}).get("seats") or {}).get(SEAT) or {}
    out = []
    for n in [base.get("session_name")] + list(base.get("session_aliases") or []):
        if isinstance(n, str) and n and n not in out:
            out.append(n)
    return out


def is_conductor(env, sf, sch):
    """-> (ok, why). The Conductor window: AGENT_SEAT BENCH and a session name BENCH answers to (exact, or name +
    the title separator). An unreadable session file is NOT the Conductor (blind review 2026-10-29 P1-7: the close-out
    files and publishes the BENCH shard, so an unidentified window must not run it)."""
    seat = (env.get("AGENT_SEAT") or "").strip().upper()
    if seat != SEAT:
        return False, "AGENT_SEAT is %r, not %s" % (seat or None, SEAT)
    names = _names(sch)
    if not names:
        return False, "no session names for seat %s in dispatcher_schedule.json" % SEAT
    if sf is None:
        return False, "session name UNMEASURED (session file unreadable)"
    name = sf.get("name")
    sys.path.insert(0, str(RIMFLOW))
    try:
        import session_match as SM
        ok = SM.name_matches(name, names)
    except Exception:  # noqa: BLE001 - fall back to the same rule inline
        ok = isinstance(name, str) and any(name == n or name.startswith(n + " \u25b6 ") for n in names)
    return (True, "session %r" % name) if ok else (False, "session %r is not one of %s" % (name, names))


CLOSE_OUT = """GOODBYE (conductor_goodbye.py): his message was a goodbye, and it fires instantly (owner 2026-11-01: "I now \
want a goodbye that fires instantly. No waiting at all."; window: {why}). Do only this, in as few calls as you can:
{promises}1. If infrastructure/state/ledger/events/BENCH.jsonl or OWNER.jsonl is dirty, commit them by explicit path, then `./publish`.
2. {restart}
3. Reply to him in ONE line: "{tail}" Then end the turn. Do not start new work. His unrecorded words travel with the \
request (`conductor_closeout.py` gaps, read by the next wake)."""

PROMISES = """0. Each act you promised in this sitting and did not finish: one line marked mine, \
`python3 src/RimMandrake/rimflow/cli.py direct open mine "<the act>"`. A finished act needs no line.
"""

RESTART = """3-5 lines for the next window go in via the request itself (they land in {log}): \
`python3 src/RimMandrake/rimflow/seat_restart.py request --seat BENCH --ticket GOODBYE --reason goodbye --fresh --now \
--note "<3-5 lines: what is open, what needs him, what you promised>"`. If it prints REFUSED (helpers still alive, \
unpublished shard, wrong window), fix what it names and run it again once; if it still refuses, tell him in your one \
line that this window stays open and why."""

NO_RESTART = """{reason}: NO restart. Write the 3-5 lines yourself: append them under a `## <UTC time> GOODBYE` \
heading to {log}. This window stays open."""


FIRED = """GOODBYE (conductor_goodbye.py): his message was a goodbye. This hook has already asked for the restart, by \
program: this window ends within seconds, whatever you do. Reply to him in ONE line, exactly: "Fresh Conductor now; \
nothing you send is lost." Run no command, start no work, end the turn. (The request's own output: {log})"""
REQUEST_LOG = "/tmp/conductor_goodbye_request.log"
REQUEST_DELAY_S = 2     # danger=the request binds to his last message, which Claude Code writes to the transcript only after this hook


def restart_is_on(sch):
    sr, c = (sch or {}).get("seat_restart") or {}, _bench_restart(sch)
    return sr.get("enabled") is True and isinstance(c, dict) and c.get("enabled") is not False


def fire(sch, pid, spawn=subprocess.Popen):
    """Ask for the restart now, by program, so that his goodbye waits for no turn of the model. -> True when it started.
    His words, 2026-12-30: "NO. Make goodbye immediate when I type it. No waiting." """
    if not pid or not restart_is_on(sch):
        return False
    argv = [sys.executable, str(RIMFLOW / "seat_restart.py"), "request", "--seat", SEAT, "--ticket", "GOODBYE",
            "--reason", "goodbye", "--fresh", "--now", "--pid", str(int(pid)),
            "--note", "His goodbye, asked for by the hook. Open acts: the newest handoff and conductor_record.py list."]
    try:
        with open(REQUEST_LOG, "w") as out:
            spawn(["bash", "-c", 'sleep %d; exec "$@"' % REQUEST_DELAY_S, "goodbye"] + argv, stdin=subprocess.DEVNULL,
                  stdout=out, stderr=subprocess.STDOUT, start_new_session=True, cwd=str(ROOT))
        return True
    except OSError:
        return False


def _window_pid():
    """The Claude process of this window, or None. A test names its window by an environment seam and never gets a pid."""
    if any(k.startswith("CONDUCTOR_GOODBYE_") for k in os.environ):
        return None
    try:
        import doorbell
        return doorbell.claude_ancestor()
    except Exception:  # noqa: BLE001 - the window asks for itself then (CLOSE_OUT)
        return None


def message(sch, ok_why="", promises=()):
    """The close-out. promises: untracked_lines() of the last reply, listed under step 0 (advisory)."""
    c = _bench_restart(sch)
    log = (c or {}).get("seat_log") or ((sch or {}).get("no_handoff") or {}).get("conductor_log") \
        or "/mnt/d/ClaudeWork/rimmandrake/conductor/log.md"
    sr = (sch or {}).get("seat_restart") or {}
    if not sch:
        reason = "dispatcher_schedule.json UNREADABLE"
    elif sr.get("enabled") is not True:
        reason = "seat_restart is off in dispatcher_schedule.json"
    elif not isinstance(c, dict) or c.get("enabled") is False:
        reason = "seat_restart is off for BENCH in dispatcher_schedule.json"
    else:
        reason = None
    if reason:
        step4 = NO_RESTART.format(reason=reason, log=log)
        tail = "This window stays open (%s)." % reason
    else:
        step4 = RESTART.format(log=log)
        tail = "Fresh Conductor now; nothing you send is lost."
    pre = PROMISES + "".join("   %s\n" % ln for ln in promises)
    return CLOSE_OUT.format(why=ok_why or "-", restart=step4, tail=tail, promises=pre)


def set_reset_mode(mode, session_id, sch):
    """His whole message flipped the switch. -> what the window is told, so he hears it in his own window (phone too)."""
    import seat_restart as SR
    try:
        SR.set_mode(SEAT, mode, session_id, by="his whole message")
    except (OSError, ValueError) as e:
        return ("RESET SWITCH (conductor_goodbye.py): his message asked for %s but it could not be set (%s). Tell him that in "
                "one line and end the turn." % (mode, e))
    cfg = SR.config(sch).get(SEAT) or {}
    return ("RESET SWITCH (conductor_goodbye.py): his whole message set this window's reset switch. It is done. Reply to him "
            "in ONE line, exactly: \"%s\" Then end the turn. Do not start new work." % SR.RM.said(mode, cfg))


NOTICE_RESTART = """CONTEXT RESTART (conductor_goodbye.py): {why}. A program notice alone woke this window, so a restart \
costs least now. The fresh window's wake carries the notice whole and acts on it. Do NOT work on the notice. Do only this:
1. `python3 src/RimMandrake/rimflow/seat_restart.py request --seat BENCH --ticket CONTEXT --reason "{reason}" --fresh \
--now --note "<1-3 lines: what is open, what you promised>"`
2. If it printed RESTART REQUESTED: reply in ONE line, exactly "Fresh Conductor now ({ctx} tokens); it takes up this \
notice." and end the turn. If it printed REFUSED or DEFERRED, act on the notice here as usual."""

SEND_RESTART = """CONTEXT RESTART (conductor_goodbye.py): {why}. His message is the natural break: a fresh window answers \
it, carried whole by its wake (owner 2026-12-20: "you are past your context limit right now, and I don't know why you \
aren't resetting"). Do NOT work on his message. Do only this:
1. `python3 src/RimMandrake/rimflow/seat_restart.py request --seat BENCH --ticket CONTEXT --reason "{reason}" --fresh \
--now --note "<1-3 lines: what is open, what you promised>"`
2. If it printed RESTART REQUESTED: reply in ONE line, exactly "Fresh Conductor now ({ctx} tokens); it answers this \
message." and end the turn. If it printed REFUSED or DEFERRED, answer his message here as usual."""


def send_restart(data, sch, sf=None, reading=None):
    """-> the CONTEXT RESTART text when his message or a program notice reaches the Conductor window past the quiet line
    with nothing holding a restart (seat_restart.send_restart_reason), else None. seat_restart.is_his_prompt says which of
    the two texts it gets. Never blocks his message; any fault is None.
    reading: a test seam {tx, mode, helpers, holds}."""
    try:
        import seat_restart as SR
        cfg = SR.config(sch).get(SEAT) or {}
        if reading is None:
            sf = sf if sf is not None else _session_file()
            ok, _why = is_conductor(os.environ, sf, sch)
            path = data.get("transcript_path")
            if not ok or not path:
                return None
            reading = {"tx": SR.tx_summary(path),
                       "mode": SR.read_mode(SEAT, data.get("session_id") or sf.get("sessionId")).get("mode"),
                       "helpers": SR.helpers_of(path, None, cfg.get("helper_stale_s")),
                       "holds": SR.conductor_holds(sf.get("pid"), path) if sf.get("pid") else None}
        his = SR.is_his_prompt(data.get("prompt"), SR.peer_names(sch))
        reason = SR.send_restart_reason(cfg, reading["tx"], reading["mode"], reading["helpers"], reading["holds"], his)
    except Exception:  # noqa: BLE001 - never block his message
        return None
    if not reason:
        return None
    ctx = reading["tx"]["ctx_tokens"]
    return (SEND_RESTART if his else NOTICE_RESTART).format(
        why=reason, reason="context %d %s" % (ctx, SR.AT_HIS_MESSAGE if his else SR.AT_NOTICE), ctx="{:,}".format(ctx))


def restart_notice(session_id):
    """This window's own refused or held restart, put on his next prompt (seat_restart.restart_notice;
    RIMMANDRAKE_PUBLISH_HELD_RESTART_LEDGER_LINE_SILENT_TWO_HOURS). Keyed on the session id, so no other window hears it."""
    try:
        import seat_restart as SR
        return SR.restart_notice(SEAT, session_id)
    except Exception:  # noqa: BLE001 - never block his message
        return None


def owed_line():
    """The owed view's first line (`OWED n (actionable a, waiting w), oldest <age> <ID>`), or its `did not run` line."""
    return owed_reading()[0]


def owed_reading():
    """-> (the owed view's first line, {open owed id: (title, caused_by)} or None): one ledger replay for both."""
    try:
        import owed
        return owed.safe_banner_and_items(SEAT)
    except Exception as e:  # noqa: BLE001 - never block his message
        return "OWED view did not run (%s): run `rimflow queue CONDUCTOR --owed`" % type(e).__name__, None


UNTRACKED_MAX = 5


def untracked_lines(transcript, owed_ids, *, close_out=False):
    """The last reply's untracked promises (rimflow/promise_scan.py; RIMMANDRAKE_SHOW_UNTRACKED_PROMISES_NEXT_PROMPT_FILE_
    AT_KILL), advisory: nothing blocks. [] when there are none; one UNMEASURED line when it could not look."""
    try:
        import promise_scan
        import seat_restart as SR
        if owed_ids is None:
            return ["UNTRACKED promises: UNMEASURED (the owed ids could not be read)"]
        text = SR.last_assistant_text(transcript, tail_bytes=8 << 20, skip=SR.REPLY_SKIP) if transcript else ""
        if not text.strip():
            return []                # no reply yet (a fresh window) is no promise
        hits = promise_scan.scan(text, owed_items=owed_ids if isinstance(owed_ids, dict) else None,
                                 owed_ids=() if isinstance(owed_ids, dict) else owed_ids)
    except Exception as e:  # noqa: BLE001 - never block his message
        return ["UNTRACKED promises: UNMEASURED (%s)" % type(e).__name__]
    if not hits:
        return []
    summary = ("NOTE, nothing blocked: %d sentence(s) in your last reply read as an act no open owed item covers."
               % len(hits))
    if close_out:
        summary += (" If one is a real act still unfinished, it gets its one direct line (step 0); "
                    "if it is done or not an act, ignore this note.")
    out = [summary]
    out += ["  - %s" % (" ".join(h.split())[:220]) for h in hits[:UNTRACKED_MAX]]
    if len(hits) > UNTRACKED_MAX:
        out.append("  … %d more" % (len(hits) - UNTRACKED_MAX))
    return out


def _load_schedule():
    try:
        if not os.environ.get("CONDUCTOR_GOODBYE_SCHEDULE") and SCHEDULE.resolve() == (RIMFLOW / "dispatcher_schedule.json").resolve():
            import dispatcher as D
            return D.load_schedule()
        with open(SCHEDULE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001 - unreadable schedule/store stays empty so message() reports UNREADABLE
        return {}


def _session_file():
    seam = os.environ.get("CONDUCTOR_GOODBYE_SESSION_NAME")
    if seam:
        return None if seam == UNREADABLE_SEAM else {"name": seam}
    sys.path.insert(0, str(RIMFLOW))
    try:
        import doorbell
        import seat_restart as SR
        pid = doorbell.claude_ancestor()
        return SR.session_file(pid) if pid else None
    except Exception:  # noqa: BLE001
        return None


def main():
    try:
        data = json.loads(sys.stdin.read() or "")
    except ValueError:
        return 0
    prompt = data.get("prompt") if isinstance(data, dict) else None
    if not isinstance(prompt, str):
        return 0
    if GP is None or (os.environ.get("AGENT_SEAT") or "").strip().upper() != SEAT:
        return 0
    if os.environ.get("RM_ROLE_UNIT"):
        # a launched run (Dispatcher role run or detached helper) is never the Conductor window: no OWED line, no
        # close-out (RIMMANDRAKE_SLIM_OPERATIONS_START_PACKAGE_HALF_IS_UNRELATED: the per-run OWED line broke the cache)
        return 0
    sch = _load_schedule()
    phr = phrases(sch) or GP.phrases({})
    bye = is_goodbye(prompt, phr)
    mode = None if bye else RESET_WORDS(prompt)
    if not bye and not mode:
        context = send_restart(data, sch)
        if context:
            print(context)
            return 0
        notice = restart_notice(data.get("session_id"))
        if notice:
            print(notice)
        banner, owed_ids = owed_reading()
        print(banner)
        for line in untracked_lines(data.get("transcript_path"), owed_ids):
            print(line)
        return 0
    sf = _session_file()
    ok, why = is_conductor(os.environ, sf, sch)
    if ok and mode:
        print(set_reset_mode(mode, data.get("session_id") or (sf or {}).get("sessionId"), sch))
        return 0
    if not ok:
        if mode:
            return 0
        if sf is None:
            print("GOODBYE seen (conductor_goodbye.py) but this window's identity is UNMEASURED (its session file "
                  "cannot be read): do NOT close out or restart. Tell him in one line that this window could not "
                  "confirm it is the Conductor, so it stays open.")
        return 0
    if fire(sch, _window_pid()):
        print(FIRED.format(log=REQUEST_LOG))
        return 0
    promises = untracked_lines(data.get("transcript_path"), owed_reading()[1], close_out=True)
    print(message(sch, ok_why=why, promises=promises))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # noqa: BLE001 - never block his message
        sys.exit(0)
