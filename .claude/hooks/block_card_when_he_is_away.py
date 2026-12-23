#!/usr/bin/env python3
"""PreToolUse/AskUserQuestion hook - in the Conductor window, hold back a card when the owner is away.

Item RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, part 1. On 2026-12-05 a card opened at
2:27 AM PST, 72 minutes after his last act, and held the whole window until he answered it at 9:58 AM PST: no machine
event, no restart and no ring was taken for seven and a half hours. A card waits for his click; a question in the reply
text does not.

WHAT. When the Conductor window (AGENT_SEAT BENCH, no RM_ROLE_UNIT: a launched run is never checked) opens a card, the
hook reads the window's transcript (the payload's transcript_path) for the time of his last act: a message that he
typed (a message queued while a turn ran included) or a card that he answered. Machine input (a task notification, a
ring, a seat peer, an sdk prompt) is not his act (seat_restart._is_human_input, the one rule).
A RESTARTED WINDOW. When this window's transcript holds no act of his, the hook reads his last act from the transcript
of the window that this one replaced, and applies the same away line to that time. Which window that is comes from the
seat restart's own killed record, never from a file date: the record counts only when this window's wake stamped it
(woken_tx), and its tx_path (with prior_tx, a fresh window that died before it answered) names the transcript read.
Danger: on 2026-12-23 he typed "reset context then question card" at 2:34 PM PST, and the hook held the fresh window's
card at 2:36 PM as if he had typed nothing.
When that act is older than the away line, or neither window holds one, or a transcript, the restart record or the line
cannot be read, the card is held back (exit 2) and the window gets the repair text: act on the obvious answer and log it delegated, or put the
question in the reply text and end the turn. Only this one card is held back: the hook stops no other work.

LIMIT. The away line is the control store's slot_allocator.presence.afk_min (20 min on 2026-12-11), read at each card:
`./pipe settings slot_allocator.presence.afk_min`; a set there moves this hook too (item
RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK: the hook held its own 1200 s until 2026-12-11). Owner 2026-12-07:
"I already answered that 20-minutes should be the new norm everywhere for AFK, everywhere."
Earlier card:
"Up to 20 mins no response means away again. But the assumption should be stated: "No response for 20 mins, assuming AFK" For all things. Remove the rest."
Danger: a card that opens while he is away holds the window for hours (2026-12-05: 7.5 h).
MEASURED 2026-12-05 over 166 answered Conductor cards of 2026-11-14 to 2026-12-05: of the 24 that opened 5 minutes or
more after his last act, 7 waited over 30 minutes for his answer; of the 142 that opened sooner, 7. A held-back card
costs one question written as text. The line was 300 s until 2026-12-07. Page: design/specs/2026-12-05-conductor-finish/boundary_card_away.md.

    python3 .claude/hooks/selftest_block_card_when_he_is_away.py
"""
import json
import os
import sys
import time

RIMFLOW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src", "RimMandrake", "rimflow")
sys.path.append(RIMFLOW)  # appended: shadows nothing

SEAT = "BENCH"
AWAY_SETTING = "slot_allocator.presence.afk_min"


def away_s():
    """The away line in seconds, read afresh from the control store. Raises when the store cannot be read: the caller
    holds the card back (no default line stands in for the store's)."""
    import control_settings as CS
    return int(CS.setting(AWAY_SETTING)) * 60


def is_conductor_window(env):
    return (env.get("AGENT_SEAT") or "").strip().upper() == SEAT and not (env.get("RM_ROLE_UNIT") or "").strip()


def _content_blocks(rec):
    msg = rec.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    return (block for block in content if isinstance(block, dict)) if isinstance(content, list) else ()


def _answered_card(rec, card_ids):
    """Count answers attached to a preceding AskUserQuestion call."""
    tur = rec.get("toolUseResult")
    return (
        rec.get("type") == "user"
        and isinstance(tur, dict)
        and bool(tur.get("answers"))
        and any(
            block.get("type") == "tool_result"
            and isinstance(block.get("tool_use_id"), str)
            and block["tool_use_id"] in card_ids
            for block in _content_blocks(rec)
        )
    )


def last_act(path, peers):
    """-> (epoch of his last act or None, how many lines did not parse). Raises OSError when the file cannot be read."""
    import seat_restart as SR
    best, bad = None, 0
    card_ids = set()
    with open(path, "rb") as f:
        for raw in f:
            if b'"user"' not in raw and b"queued_command" not in raw and b'"AskUserQuestion"' not in raw:
                continue                    # skip lines without a prompt, result, or card call
            try:
                r = json.loads(raw)
            except ValueError:
                bad += 1                    # a torn or malformed line hides nothing that is on another line
                continue
            if not isinstance(r, dict) or r.get("isSidechain"):
                continue
            if r.get("type") == "assistant":
                for block in _content_blocks(r):
                    if (block.get("type") == "tool_use" and block.get("name") == "AskUserQuestion"
                            and isinstance(block.get("id"), str)):
                        card_ids.add(block["id"])
                continue
            u = SR._queued_as_user(r) or (r if r.get("type") == "user" else None)
            if (u and SR._is_human_input(u, peers)) or _answered_card(r, card_ids):
                t = SR._ts((u or r).get("timestamp"))
                if t is not None and (best is None or t > best):
                    best = t
    return best, bad


def replaced_transcripts(path):
    """-> the transcripts that the window at `path` replaced, as the seat restart's killed record names them; [] when
    there is no record or the record is not this window's. Raises OSError or ValueError when the record cannot be read."""
    import seat_restart as SR
    try:
        with open(SR.killed_path(SEAT), encoding="utf-8") as f:
            rec = json.load(f)
    except FileNotFoundError:
        return []
    if not isinstance(rec, dict):
        raise ValueError("the record is not a JSON object")
    # by file name (the session id): the wake and the hook need not spell the account's home the same way
    if os.path.basename(rec.get("woken_tx") or "") != os.path.basename(path):
        return []
    return [rec.get("tx_path")] + list(rec.get("prior_tx") or [])


def pst(t):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    return datetime.fromtimestamp(t, ZoneInfo("America/Los_Angeles")).strftime("%-I:%M %p %Z")


REPAIR = ("Do one of these now, and go on with the work: (a) if the answer is obvious and is not one of his acts, "
          "act on it and log it `--per-ruling RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME --why "
          "\"delegated: evidence-for-ask: <the call and why>\"`; (b) else put the question in your reply text, with "
          "its options and your recommendation, and end the turn: he answers by typing, and the window stays free. "
          "Only this card was held back: nothing else is stopped.")


def message(why):
    return ("Card held back (block_card_when_he_is_away.py): %s. A card waits for his click and holds this whole window "
            "until he returns: on 2026-12-05 a card held it 7.5 hours. %s" % (why, REPAIR))


def verdict(payload, env, now):
    """-> None (the card passes) or the repair text (the card is held back)."""
    if not isinstance(payload, dict) or (payload.get("tool_name") or "AskUserQuestion") != "AskUserQuestion":
        return None
    if not is_conductor_window(env):
        return None
    path = payload.get("transcript_path")
    if not path:
        return message("COULD NOT LOOK: the hook input names no transcript, so his last act is not known")
    try:
        import seat_restart as SR
        peers = SR.peer_names()
    except Exception as e:  # noqa: BLE001 - the peer list is a refinement; a typed message is still read
        peers = []
        sys.stderr.write("block_card_when_he_is_away: seat peer names not read (%s)\n" % type(e).__name__)
    try:
        t, _bad = last_act(path, peers)
    except OSError as e:
        return message("COULD NOT LOOK: the transcript %s cannot be read (%s), so his last act is not known"
                       % (path, type(e).__name__))
    if t is None:
        try:
            old = replaced_transcripts(path)
        except (OSError, ValueError) as e:
            return message("COULD NOT LOOK: this window holds no act of his, and the restart record %s cannot be read "
                           "(%s), so the window it replaced is not known" % (SR.killed_path(SEAT), type(e).__name__))
        for tx in old:
            if not tx:
                return message("COULD NOT LOOK: this window holds no act of his, and the restart record names no "
                               "transcript of the window it replaced")
            try:
                got, _bad = last_act(tx, peers)
            except OSError as e:
                return message("COULD NOT LOOK: the transcript %s of the window this one replaced cannot be read (%s), "
                               "so his last act is not known" % (tx, type(e).__name__))
            if got is not None and (t is None or got > t):
                t = got
        if t is None:
            return message("this window%s holds no typed message or card answer of his (looked), so he may not be at "
                           "the desk; no typed message means no card" % (" and the window it replaced" if old else ""))
    age = now - t
    line = away_s()
    if age <= line:
        return None
    return message("No response for %d mins, assuming AFK: his last typed message or card answer was at %s, "
                   "%d min ago" % (line // 60, pst(t), int(age // 60)))


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    now = float(os.environ.get("RM_CARD_AWAY_NOW") or time.time())   # seam: the selftest's replay of a real card
    try:
        out = verdict(payload, os.environ, now)
    except Exception as e:  # noqa: BLE001 - a hook that cannot decide holds the card back; an exit 1 would pass it
        out = message("COULD NOT LOOK: the away line %s or another input cannot be read (%s: %s), so the card is "
                      "held back" % (AWAY_SETTING, type(e).__name__, str(e)[:200]))
    if out:
        sys.stderr.write(out + "\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
