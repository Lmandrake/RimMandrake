#!/usr/bin/env python3
"""Selftest for block_card_when_he_is_away.py (RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET,
part 1). Each promise of design/specs/2026-12-05-conductor-finish/boundary_card_away.md is one check of the same name.

The fixture (block_card_when_he_is_away_fixture.jsonl) is five real records of the Conductor transcript a8332525 of
2026-12-05, long text cut: his queued "Card" at 1:13 AM PST, the card he answered at 1:15 AM, a task notification at
2:25 AM, and the card of 2:27 AM PST that then held the window until 9:58 AM.

    python3 .claude/hooks/selftest_block_card_when_he_is_away.py
"""
import contextlib
from datetime import datetime
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "src", "RimMandrake", "Utils"))
import time_budget  # noqa: E402
sys.path.insert(0, os.path.join(HERE, "..", "..", "src", "RimMandrake", "rimflow"))
import control as C  # noqa: E402
import control_settings as S  # noqa: E402
C.db_path()   # this test's own seeded store; RM_CONTROL_DB then carries it to each hook run (never the live store)
AFK = "slot_allocator.presence.afk_min"
HOOK = os.path.join(HERE, "block_card_when_he_is_away.py")
FIXTURE = os.path.join(HERE, "block_card_when_he_is_away_fixture.jsonl")
TMP = tempfile.mkdtemp(prefix="selftest_card_away_")
# this test's own restart records and transcripts: no run of the hook here reads the live ones
os.environ["RM_DISPATCHER_STATE"] = STATE = os.path.join(TMP, "dispatcher")
os.environ["CLAUDE_CONFIG_DIR"] = os.path.join(TMP, "claude")
CLONE = os.path.join(TMP, "bench")
import seat_restart as SR  # noqa: E402
FAILS = []
NOW = time.time()


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  -- " + detail) if not ok and detail else ""))
    if not ok:
        FAILS.append(name)


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + ".000Z"


def typed(t, text="what now?", source="typed"):
    return {"type": "user", "timestamp": iso(t), "origin": {"kind": "human"}, "promptSource": source,
            "message": {"role": "user", "content": text}}


def queued(t, text="wait"):
    return {"type": "attachment", "timestamp": iso(t), "attachment": {
        "type": "queued_command", "commandMode": "prompt", "origin": {"kind": "human"}, "prompt": text}}


def ring(t):
    return {"type": "user", "timestamp": iso(t), "origin": {"kind": "task-notification"}, "promptSource": "system",
            "message": {"role": "user", "content": "<task-notification>\n<summary>run ended</summary>"}}


def tool_call(t, name):
    return {"type": "assistant", "timestamp": iso(t), "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "toolu_x", "name": name, "input": {}}]}}


def card_answer(t):
    return {"type": "user", "timestamp": iso(t), "toolUseResult": {"questions": [{"question": "Q?"}],
                                                                   "answers": {"Q?": "A"}},
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_x",
                                                     "content": "The user answered: \"Q?\"=\"A\""}]}}


def refused_card(t):
    """A card that a hook refused: its tool_result is an error and carries no answers."""
    return {"type": "user", "timestamp": iso(t), "toolUseResult": "Error: PreToolUse:AskUserQuestion hook error",
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_x", "is_error": True,
                                                     "content": "PreToolUse:AskUserQuestion hook error: Blocked"}]}}


def transcript(name, recs, tail=""):
    p = os.path.join(TMP, name)
    with open(p, "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
        f.write(tail)
    return p


def payload(path):
    return {"tool_name": "AskUserQuestion", "transcript_path": path, "tool_input": {"questions": [
        {"header": "Pick", "question": "Which one?", "multiSelect": False,
         "options": [{"label": "A", "description": "one"}, {"label": "B", "description": "two"}]}]}}


def hook(pay, env_extra=None, now=None, drop=("RM_ROLE_UNIT",)):
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env["AGENT_SEAT"] = "BENCH"
    if now is not None:
        env["RM_CARD_AWAY_NOW"] = str(now)
    env.update(env_extra or {})
    data = pay if isinstance(pay, str) else json.dumps(pay)
    r = subprocess.run([sys.executable, HOOK], input=data, capture_output=True, text=True, env=env,
                       timeout=time_budget.CALL_S)
    return r.returncode, r.stderr


def peer_msg(t, name="AGENT BENCH", text="status update"):
    return {"type": "user", "timestamp": iso(t), "origin": {"kind": "peer", "name": name},
            "message": {"role": "user", "content": '<cross-session-message from-name="%s">%s</cross-session-message>' % (name, text)}}


def pst_str(t):
    return datetime.fromtimestamp(t, ZoneInfo("America/Los_Angeles")).strftime("%-I:%M %p %Z")


def t_card_stopped_when_he_is_away():
    acted = NOW - 1500
    rc, err = hook(payload(transcript("away.jsonl", [typed(acted), ring(NOW - 20)])), now=NOW)
    check("card-stopped-when-he-is-away", rc == 2 and "25 min" in err and pst_str(acted) in err
          and "No response for 20 mins, assuming AFK" in err and "reply text" in err, "rc=%s %s" % (rc, err))


def t_refusal_names_both_ways_on():
    rc, err = hook(payload(transcript("away_b.jsonl", [typed(NOW - 1500)])))
    check("refusal-names-both-ways-on", rc == 2 and "delegated" in err and "end the turn" in err, err)


def t_card_passes_when_he_is_here():
    rc, err = hook(payload(transcript("here.jsonl", [typed(NOW - 30)])))
    check("card-passes-when-he-is-here", rc == 0 and not err.strip(), "rc=%s %s" % (rc, err))


def t_card_answer_counts_as_his_act():
    rc, _ = hook(payload(transcript("answered.jsonl", [typed(NOW - 7200), tool_call(NOW - 50, "AskUserQuestion"), card_answer(NOW - 40)])))
    check("card-answer-counts-as-his-act", rc == 0, "rc=%s" % rc)


def t_other_tool_answers_are_not_his_act():
    result = card_answer(NOW - 40)
    result["toolUseResult"] = {"answers": {"status": "ready"}}
    result["message"]["content"][0]["content"] = '{"answers":{"status":"ready"}}'
    p = transcript("other_tool.jsonl", [typed(NOW - 1500), tool_call(NOW - 50, "mcp__example__get_status"), result])
    rc, _ = hook(payload(p))
    check("other-tool-answers-are-not-his-act", rc == 2, "rc=%s" % rc)


def t_refused_card_is_not_his_act():
    rc, _ = hook(payload(transcript("refused.jsonl", [typed(NOW - 7200), tool_call(NOW - 50, "AskUserQuestion"), refused_card(NOW - 40)])))
    check("refused-card-is-not-his-act", rc == 2, "rc=%s" % rc)


def t_queued_message_counts_as_his_act():
    rc, _ = hook(payload(transcript("queued.jsonl", [typed(NOW - 7200), queued(NOW - 45)])))
    check("queued-message-counts-as-his-act", rc == 0, "rc=%s" % rc)


def t_machine_input_is_not_his():
    rc, _ = hook(payload(transcript("machine.jsonl", [typed(NOW - 1500), ring(NOW - 10)])))
    sdk = typed(NOW - 10, text="Continue the queued work.", source="sdk")
    rc_sdk, _ = hook(payload(transcript("sdk.jsonl", [typed(NOW - 1500), sdk])))
    rc_peer, _ = hook(payload(transcript("peer.jsonl", [typed(NOW - 1500), peer_msg(NOW - 10)])))
    check("machine-input-is-not-his", rc == 2 and rc_sdk == 2 and rc_peer == 2,
          "notification rc=%s sdk rc=%s peer rc=%s" % (rc, rc_sdk, rc_peer))


def t_no_message_of_his_is_away():
    rc, err = hook(payload(transcript("none.jsonl", [ring(NOW - 10)])))
    check("no-message-of-his-is-away", rc == 2 and "no typed message" in err, "rc=%s %s" % (rc, err))


def t_unreadable_transcript_says_could_not_look():
    rc, err = hook(payload(os.path.join(TMP, "missing.jsonl")))
    pay = payload("x")
    del pay["transcript_path"]
    rc2, err2 = hook(pay)
    check("unreadable-transcript-says-could-not-look", rc == 2 and "COULD NOT LOOK" in err
          and rc2 == 2 and "COULD NOT LOOK" in err2, "rc=%s %s rc2=%s %s" % (rc, err, rc2, err2))


def t_malformed_line_is_skipped():
    rc, _ = hook(payload(transcript("torn.jsonl", [typed(NOW - 30)], tail='{"type": "user", "timest')))
    p = transcript("mid.jsonl", [typed(NOW - 1500)])
    with open(p, "a") as f:
        f.write("not json \"user\"\n")
        f.write(json.dumps(typed(NOW - 30)) + "\n")
    rc2, _ = hook(payload(p))
    check("malformed-line-is-skipped", rc == 0 and rc2 == 0, "rc=%s rc2=%s" % (rc, rc2))


def t_only_the_conductor_window():
    away = transcript("away2.jsonl", [typed(NOW - 3600)])
    rc, _ = hook(payload(away), env_extra={"RM_ROLE_UNIT": "rm-detached-x"}, drop=())
    rc2, _ = hook(payload(away), env_extra={"AGENT_SEAT": "FOUNDRY"})
    rc3, _ = hook(payload(away))
    check("only-the-conductor-window", rc == 0 and rc2 == 0 and rc3 == 2, "rc=%s rc2=%s rc3=%s" % (rc, rc2, rc3))


def t_other_tools_and_bad_input_pass():
    away = transcript("away3.jsonl", [typed(NOW - 3600)])
    rc, _ = hook({"tool_name": "Bash", "transcript_path": away, "tool_input": {"command": "ls"}})
    rc2, _ = hook("not json")
    check("other-tools-and-bad-input-pass", rc == 0 and rc2 == 0, "rc=%s rc2=%s" % (rc, rc2))


def restarted(old_recs, new_recs=None, old_path=None, wake=True):
    """One Conductor restart, through the real writer and the real wake of seat_restart: -> (the old window's
    transcript, the fresh window's). wake=False: the fresh window never ran its wake. No record of an earlier case stays."""
    shutil.rmtree(STATE, ignore_errors=True)
    old_sid, new_sid = str(uuid.uuid4()), str(uuid.uuid4())
    old, new = SR.transcript_path(CLONE, old_sid), SR.transcript_path(CLONE, new_sid)
    os.makedirs(os.path.dirname(old), exist_ok=True)
    old = transcript(old, old_recs) if old_path is None else old_path
    gen = uuid.uuid4().hex[:12]
    prompt = typed(NOW - 60, text=SR.CONDUCTOR_PROMPT.format(seat="BENCH", why="a selftest", gen=" --gen %s" % gen))
    new = transcript(new, [prompt] + (new_recs or []))
    rec = {"seat": "BENCH", "session_id": old_sid, "killed_at": NOW - 70, "tx_path": old, "tx_offset": 0, "gen": gen,
           "reads": True, "arm_s": 900}
    SR.write_killed("BENCH", rec)
    if wake:
        with contextlib.redirect_stdout(io.StringIO()):
            SR._wake_conductor("BENCH", {}, rec, gen=gen, me={"sessionId": new_sid, "cwd": CLONE},
                               emit=lambda _block: True)
    return old, new


def t_act_in_the_replaced_window_passes_the_card():
    """2026-12-23 2:36 PM PST: he typed "reset context then question card" at 2:34, the fresh window's card was held."""
    _old, new = restarted([typed(NOW - 120, text="reset context then question card")], [ring(NOW - 10)])
    rc, err = hook(payload(new))
    check("act-in-the-replaced-window-passes-the-card", rc == 0 and not err.strip(), "rc=%s %s" % (rc, err))


def t_old_act_in_the_replaced_window_holds_the_card():
    acted = NOW - 1500
    _old, new = restarted([typed(acted)])
    rc, err = hook(payload(new), now=NOW)
    check("old-act-in-the-replaced-window-holds-the-card", rc == 2 and "No response for 20 mins" in err
          and pst_str(acted) in err and "25 min" in err, "rc=%s %s" % (rc, err))


def t_no_act_in_either_window_holds_the_card():
    _old, new = restarted([ring(NOW - 100)])
    rc, err = hook(payload(new))
    check("no-act-in-either-window-holds-the-card", rc == 2 and "no typed message" in err
          and "the window it replaced" in err, "rc=%s %s" % (rc, err))


def t_unreadable_replaced_transcript_says_could_not_look():
    _old, new = restarted([], old_path=os.path.join(TMP, "gone.jsonl"))
    rc, err = hook(payload(new))
    check("unreadable-replaced-transcript-says-could-not-look", rc == 2 and "COULD NOT LOOK" in err
          and "gone.jsonl" in err, "rc=%s %s" % (rc, err))


def t_unreadable_restart_record_says_could_not_look():
    _old, new = restarted([typed(NOW - 30)])
    with open(SR.killed_path("BENCH"), "w") as f:
        f.write('{"seat": "BEN')
    rc, err = hook(payload(new))
    check("unreadable-restart-record-says-could-not-look", rc == 2 and "COULD NOT LOOK" in err
          and "BENCH.killed.json" in err, "rc=%s %s" % (rc, err))


def t_record_of_another_window_is_not_read():
    """A window that no restart made (a boot, a fleet launch) beside an older restart's record."""
    restarted([typed(NOW - 30)])
    rc, err = hook(payload(transcript("booted.jsonl", [ring(NOW - 10)])))
    _old, unwoken = restarted([typed(NOW - 30)], wake=False)
    rc2, err2 = hook(payload(unwoken))
    check("record-of-another-window-is-not-read", rc == 2 and "no typed message" in err
          and rc2 == 2 and "no typed message" in err2, "rc=%s %s rc2=%s %s" % (rc, err, rc2, err2))


def t_dead_fresh_window_act_counts():
    """He typed to a fresh window that died before it answered: the record names it in prior_tx."""
    old, first = restarted([typed(NOW - 3600)], [typed(NOW - 40)])
    sid = str(uuid.uuid4())
    third = transcript(SR.transcript_path(CLONE, sid), [ring(NOW - 5)])
    rec = json.load(open(SR.killed_path("BENCH")))
    with contextlib.redirect_stdout(io.StringIO()):
        SR._wake_conductor("BENCH", {}, rec, me={"sessionId": sid, "cwd": CLONE}, emit=lambda _block: True)
    rc, err = hook(payload(third))
    check("dead-fresh-window-act-counts", rc == 0 and not err.strip(), "rc=%s %s" % (rc, err))


CARD_AT = 1796466454.063     # 2026-12-05T10:27:34.063Z, the card's record in the fixture
HIS_ANSWER = 1796462133.062  # 2026-12-05T09:15:33.062Z, his card answer in the fixture


def t_real_card_of_2026_12_05_is_stopped():
    rc, err = hook(payload(FIXTURE), now=CARD_AT)
    check("real-card-of-2026-12-05-is-stopped", rc == 2 and "72 min" in err and "1:15 AM PST" in err, "rc=%s %s" % (rc, err))


def t_real_transcript_passes_30s_after_his_answer():
    rc, err = hook(payload(FIXTURE), now=HIS_ANSWER + 30)
    check("real-transcript-passes-30s-after-his-answer", rc == 0, "rc=%s %s" % (rc, err))


def t_line_is_twenty_minutes():
    rc, _ = hook(payload(transcript("edge19.jsonl", [typed(NOW - 1140)])))
    rc2, _ = hook(payload(transcript("edge21.jsonl", [typed(NOW - 1260)])))
    check("line-is-twenty-minutes", rc == 0 and rc2 == 2, "rc19=%s rc21=%s" % (rc, rc2))


def t_line_is_the_stores_afk_min():
    """A set of slot_allocator.presence.afk_min moves the hook's line (it held its own 1200 s until 2026-12-11)."""
    before = S.setting(AFK)
    try:
        S.set_values({AFK: 5}, "selftest: the card hook reads the store's away line")
        rc, err = hook(payload(transcript("store6.jsonl", [typed(NOW - 360)])))
        rc4, _ = hook(payload(transcript("store4.jsonl", [typed(NOW - 240)])))
    finally:
        S.set_values({AFK: before}, "selftest: put the away line back")
    check("line-is-the-stores-afk-min", rc == 2 and "No response for 5 mins" in err and rc4 == 0,
          "rc6=%s rc4=%s %s" % (rc, rc4, err))


def t_unreadable_store_holds_the_card():
    bad = os.path.join(TMP, "not_a_store.db")
    with open(bad, "w") as f:
        f.write("not sqlite")
    rc, err = hook(payload(transcript("store_bad.jsonl", [typed(NOW - 30)])), env_extra={"RM_CONTROL_DB": bad})
    check("unreadable-store-holds-the-card", rc == 2 and "COULD NOT LOOK" in err and AFK in err, "rc=%s %s" % (rc, err))


def main():
    for fn in (t_card_stopped_when_he_is_away, t_refusal_names_both_ways_on, t_card_passes_when_he_is_here,
               t_card_answer_counts_as_his_act,
               t_other_tool_answers_are_not_his_act, t_refused_card_is_not_his_act, t_queued_message_counts_as_his_act,
               t_machine_input_is_not_his, t_no_message_of_his_is_away, t_unreadable_transcript_says_could_not_look,
               t_malformed_line_is_skipped, t_only_the_conductor_window, t_other_tools_and_bad_input_pass,
               t_real_card_of_2026_12_05_is_stopped, t_real_transcript_passes_30s_after_his_answer,
               t_line_is_twenty_minutes, t_line_is_the_stores_afk_min, t_unreadable_store_holds_the_card,
               t_act_in_the_replaced_window_passes_the_card, t_old_act_in_the_replaced_window_holds_the_card,
               t_no_act_in_either_window_holds_the_card, t_unreadable_replaced_transcript_says_could_not_look,
               t_unreadable_restart_record_says_could_not_look, t_record_of_another_window_is_not_read,
               t_dead_fresh_window_act_counts):
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - a crash is a failure with its cause
            check(fn.__name__, False, "raised %s: %s" % (type(e).__name__, e))
    shutil.rmtree(TMP, ignore_errors=True)
    print("\n%d FAIL" % len(FAILS) if FAILS else "\nALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
