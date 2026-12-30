#!/usr/bin/env python3
"""selftest_unsent_draft.py: no automatic path ends a seat window while its input box holds text that he typed and did
not send, or he typed there a moment ago (RIMMANDRAKE_HOLD_SEAT_RESTART_WHILE_HE_HAS_UNSENT_TEXT; on 2026-12-29 the soft
backstop ended the Conductor window 30 minutes into a message he was typing). Page:
design/specs/2026-12-29-unsent-draft/boundary.md; each check names its promise. Simulated windows through the real
decide() and execute(); no process is signalled and no real window is read.
"""
import base64
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_seat_restart as T  # noqa: E402  (sets RM_DISPATCHER_STATE to its temp dir before dispatcher loads)
from selftest_seat_restart import SR, T0, TMP, check, dos, fresh, obs, req, run, sched  # noqa: E402
import reset_mode as RM  # noqa: E402
import seat_draft as SD  # noqa: E402

NOW = T0 + 5000
HARD, QUIET, SOFT = 400_000, 250_000, 110_000


def box(kind="empty", text="", typed=NOW - 1840, **kw):
    return dict({"box": kind, "text": text, "grey": False, "why": None, "typed_at": typed}, **kw)


DRAFT = box("text", "a long message he has not sent")
UNREAD = box("unread", why="the screen reader did not answer in 30 s")


def conductor(**kw):
    return sched(**dict({"kind": "conductor", "backstop_busy": True, "backstop_ctx_tokens": SOFT,
                         "backstop_hard_tokens": HARD, "backstop_human_idle_s": 1200, "grace_s": 20, "quiet_s": 20,
                         "hold_ceiling_tokens": 600_000, "backstop_idle_s": 1800, "backstop_quiet_tokens": QUIET,
                         "backstop_quiet_idle_s": 600}, **kw))


def window(ctx, draft, mode=None, request=None):
    o = obs(tx={"ctx_tokens": ctx, "last_kind": "assistant_end", "last_at": NOW - 1840, "last_user_at": NOW - 4000,
                "size": 0}, last_human=(NOW - 4000, None, None, 0), request=request)
    o["seat_restart"]["draft"] = lambda seat, s: draft
    if mode:
        o["seat_restart"]["mode"] = lambda seat, s: {"mode": mode, "at": NOW - 60}
    return o


GOODBYE = dict(req(NOW - 5), input_ts=NOW - 4000, tx_offset=0)
PATHS = (("the soft backstop", dict(ctx=SOFT + 1)), ("the quiet restart", dict(ctx=QUIET + 1)),
         ("the hard line", dict(ctx=HARD + 1)), ("his ready", dict(ctx=5000, mode=RM.READY)),
         ("a request that is not his goodbye", dict(ctx=5000, request=GOODBYE)),
         ("a HANDOFF READY", dict(ctx=5000, request=dict(GOODBYE, handoff=True, ticket="HANDOFF"))))


def through(draft, sch=None, **kw):
    """The restart comes due at NOW and is looked at again 60 s later -> (every action, the restart's record)."""
    st, sch = fresh(), sch or conductor()
    a = run(sch, st, window(draft=draft, **kw), NOW)
    a += run(sch, st, window(draft=draft, **kw), NOW + 60)
    return a, (st.get("seat_restart") or {}).get("FOUNDRY") or {}


def t_unsent_text_holds_every_automatic_restart():
    for name, kw in PATHS:
        a, rs = through(DRAFT, **kw)
        check("restart_request" in dos(a) and "restart_kill" not in dos(a) and rs.get("state") == "pending",
              "unsent-text-holds-every-automatic-restart: %s, idle by his sent messages: due, not killed (%s)" % (name, dos(a)))
        check("unsent text" in (rs.get("held_what") or "") and DRAFT["text"] not in json.dumps(a),
              "unsent-text-holds-every-automatic-restart: %s: the hold says why and tells no word of the draft (%s)" % (
                  name, rs.get("held_what")))
    a, _ = through(DRAFT, sch=sched(), ctx=5000, request=req(NOW - 200))
    check("restart_request" in dos(a) and "restart_kill" not in dos(a),
          "unsent-text-holds-every-automatic-restart: a doorbell seat's own request too (%s)" % dos(a))


def t_a_failed_read_holds():
    for name, kw in PATHS:
        a, rs = through(UNREAD, **kw)
        check("restart_kill" not in dos(a) and "could not look at the input box" in (rs.get("held_what") or ""),
              "a-failed-read-holds: %s (%s; %s)" % (name, dos(a), rs.get("held_what")))
    st, o = fresh(), window(SOFT + 1, None)
    o["seat_restart"]["draft"] = lambda seat, s: 1 / 0
    run(conductor(), st, o, NOW)
    a = run(conductor(), st, o, NOW + 60)
    check("restart_kill" not in dos(a), "a-failed-read-holds: a reader that raises holds, and the tick goes on (%s)" % dos(a))


def t_his_goodbye_goes_at_once():
    bye = dict(GOODBYE, ticket="GOODBYE")
    for label, d in (("unsent text", DRAFT), ("a failed read", UNREAD), ("a key at this moment", box(typed=NOW))):
        a, rs = through(d, ctx=5000, request=bye)
        check("restart_kill" in dos(a), "his-goodbye-goes-at-once: %s (%s; %s)" % (label, dos(a), rs.get("held_what")))
        st, k = claimed_bye(bye)
        killed, saves = [], []
        said = SR.execute(k, conductor(), st, True, NOW + 61, kill_fx(d, killed, [], NOW + 70, save_draft=lambda *x: saves.append(x)))
        check(killed == [4242], "his-goodbye-goes-at-once: %s, and keys until the signal (%s)" % (label, said))
        check(len(saves) == 1, "his-goodbye-goes-at-once: %s: what the box showed is saved first" % label)

    def broken(*_a):
        raise ValueError("no screen")
    st, k = claimed_bye(bye)
    killed = []
    said = SR.execute(k, conductor(), st, True, NOW + 61, dict(kill_fx(box(), killed, []), draft=broken))
    check(killed == [4242], "his-goodbye-goes-at-once: a reader that raises (%s)" % said)


def claimed_bye(bye):
    st = fresh()
    a = run(conductor(), st, window(5000, DRAFT, request=bye), NOW) + run(conductor(), st, window(5000, DRAFT, request=bye), NOW + 60)
    return st, [x for x in a if x["do"] == "restart_kill"][0]


def t_no_age_lets_an_unread_box_go():
    old = dict(UNREAD, typed_at=NOW - SD.HOLD_MAX_S - 10)
    check("could not look" in (SD.hold(old, NOW) or ""), "a-failed-read-holds: a last key of a day ago does not let it go")


def t_an_empty_box_changes_nothing():
    for name, kw in PATHS:
        for label, d in (("an empty box", box()), ("a grey suggestion", box(text="commit this", grey=True))):
            a, _ = through(d, **kw)
            check("restart_kill" in dos(a), "an-empty-box-changes-nothing: %s, %s: killed as before (%s)" % (name, label, dos(a)))


def t_keys_a_moment_ago_hold():
    a, rs = through(box(typed=NOW + 10), ctx=SOFT + 1)
    check("restart_kill" not in dos(a) and "he typed" in (rs.get("held_what") or ""),
          "keys-a-moment-ago-hold: the box is empty and he typed 50 s ago (%s)" % rs.get("held_what"))
    check(SD.hold(box(typed=NOW - 5), NOW, sent_at=NOW - 4) is None,
          "keys-a-moment-ago-hold: the keys of the message that he sent are no draft, so a goodbye goes at once")
    check(SD.hold(box(typed=NOW - 5), NOW, sent_at=NOW - 10),
          "keys-a-moment-ago-hold: a measured key 5 s after the send holds an empty box")
    check(SD.hold(box(typed=None), NOW) is None, "keys-a-moment-ago-hold: no key time and an empty box: no hold")


def kill_fx(draft, killed, records, typed=None, **kw):
    sf = {"pid": 4242, "sessionId": "sid-old", "name": "AGENT FOUNDRY", "status": "idle"}
    return dict({"session_file": lambda pid: sf, "recheck": lambda *a: [], "final": lambda *a: [], "start": lambda pid: 77,
                 "kill": lambda pid, start=None: killed.append(pid) or "SIGTERM",
                 "write_killed": lambda s, r: records.append(r), "draft": lambda *a: draft,
                 "typed_at": lambda pid: draft["typed_at"] if typed is None else typed,
                 "pictures": lambda *a: ([], None), "root": TMP}, **kw)


def claimed(sch):
    st = fresh()
    st["seat_restart"] = {}
    a = run(sch, st, window(SOFT + 1, box()), NOW) + run(sch, st, window(SOFT + 1, box()), NOW + 60)
    k = [x for x in a if x["do"] == "restart_kill"]
    check(len(k) == 1, "setup: an empty box is claimed for the kill (%s)" % dos(a))
    return st, k[0]


def t_text_after_the_claim_stops_the_kill():
    sch = conductor()
    for label, draft, typed in (("text", DRAFT, None), ("a failed read", UNREAD, None),
                                ("a key after the box was read", box(), NOW + 70)):
        st, k = claimed(sch)
        killed, records = [], []
        said = SR.execute(k, sch, st, True, NOW + 61, kill_fx(draft, killed, records, typed))
        rs = st["seat_restart"]["FOUNDRY"]
        check(killed == [] and rs["state"] == "pending" and (not records or records[-1].get("aborted")),
              "text-after-the-claim-stops-the-kill: %s between the claim and the signal (%s)" % (label, said))
    def broken(*_a):
        raise ValueError("no screen")
    st, k = claimed(sch)
    killed = []
    said = SR.execute(k, sch, st, True, NOW + 61, dict(kill_fx(box(), killed, []), draft=broken))
    check(killed == [] and "could not look" in said, "text-after-the-claim-stops-the-kill: a reader that raises holds (%s)" % said)
    st, k = claimed(sch)
    folder = os.path.join(TMP, "saved-then-held")
    os.makedirs(folder)
    SR.execute(k, sch, st, True, NOW + 61, kill_fx(box(), killed, [], NOW + 70, save_draft=lambda *a: folder))
    check(killed == [] and not os.path.exists(folder), "text-after-the-claim-stops-the-kill: a kill held at the end keeps no save")
    st, k = claimed(sch)
    killed, records = [], []
    said = SR.execute(k, sch, st, True, NOW + 61, kill_fx(box(), killed, records))
    check(killed == [4242] and not records[-1].get("aborted"), "text-after-the-claim-stops-the-kill: an empty box is killed (%s)" % said)


def t_a_draft_left_for_a_day_is_saved_and_let_go():
    old = dict(DRAFT, typed_at=NOW - SD.HOLD_MAX_S - 10)
    a, _ = through(old, ctx=SOFT + 1)
    check("restart_kill" in dos(a), "a-draft-left-for-a-day-is-saved-and-let-go: past the limit the restart goes (%s)" % dos(a))
    young = dict(DRAFT, typed_at=NOW - SD.HOLD_MAX_S + 600)
    a, _ = through(young, ctx=SOFT + 1)
    check("restart_kill" not in dos(a), "a-draft-left-for-a-day-is-saved-and-let-go: 10 minutes under it holds (%s)" % dos(a))
    check(SD.hold(dict(DRAFT, typed_at=None), NOW + 10 ** 7) is not None,
          "a-draft-left-for-a-day-is-saved-and-let-go: with no key time nothing proves the day, so it holds")
    sch = conductor()
    st, k = claimed(sch)
    pic = os.path.join(TMP, "5.gif")
    with open(pic, "wb") as f:
        f.write(b"GIF")
    killed, records = [], []
    SR.execute(k, sch, st, True, NOW + 61, kill_fx(old, killed, records, pictures=lambda *a: ([pic], None)))
    wake = io.StringIO()
    with patch.dict(os.environ, RM_DISPATCHER_STATE=TMP), patch.object(SR.time, "time", return_value=NOW + 100), \
            patch.object(SR, "_read_schedule", return_value=(sch, None)), \
            patch.object(SR.doorbell, "claude_ancestor", return_value=None), \
            patch.object(SR.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")), \
            contextlib.redirect_stdout(wake):
        rc = SR.main(["wake", "--seat", "FOUNDRY"])
    out = wake.getvalue()
    folder = os.path.join(SD.drafts_dir(TMP), "FOUNDRY.sid-old")
    check(rc == 0 and old["text"] in out.splitlines() and os.path.join(folder, "draft.txt") in out
          and "Picture that he pasted: " + os.path.join(folder, "5.gif") in out,
          "the normal wake prints the exact draft, its file and its copied picture")
    check(killed == [4242] and old["text"] in out and "HIS UNSENT DRAFT" in out and "5.gif" in out,
          "a-draft-left-for-a-day-is-saved-and-let-go: the wake prints the text and names the picture (%r)" % out[:200])
    copies = [x.split(": ", 1)[1] for x in out.splitlines() if x.startswith("Picture")]
    os.remove(pic)
    check(len(copies) == 1 and os.path.exists(copies[0]), "a-draft-left-for-a-day-is-saved-and-let-go: the picture is a copy")

    def full(*a):
        raise OSError("no space left")
    st, k = claimed(sch)
    killed, records = [], []
    said = SR.execute(k, sch, st, True, NOW + 61, kill_fx(old, killed, records, save_draft=full))
    check(killed == [] and "could not be saved" in said, "a-draft-left-for-a-day-is-saved-and-let-go: unsaved text is not killed (%s)" % said)


def t_every_kill_saves_what_the_box_showed():
    for label, d, want in (("a grey suggestion", box(text="commit this", grey=True), "commit this"),
                           ("an unread box", dict(UNREAD, typed_at=NOW - SD.HOLD_MAX_S - 10), "could not look")):
        root = os.path.join(TMP, label.replace(" ", "_"))
        SD.save(root, "BENCH", "s1", d, now=NOW)
        out = "\n".join(SD.lines(root, "BENCH", now=NOW + 5))
        check(want in out, "every-kill-saves-what-the-box-showed: %s (%r)" % (label, out[:120]))
    root = os.path.join(TMP, "nothing")
    check(SD.save(root, "BENCH", "s1", DRAFT, now=NOW) and SD.save(root, "BENCH", "s1", box(), now=NOW) is None
          and SD.lines(root, "BENCH", now=NOW + 5) == [],
          "every-kill-saves-what-the-box-showed: an empty box saves nothing and an older save of the session goes")


def t_the_wake_prints_a_draft_until_a_window_told_him():
    root = os.path.join(TMP, "wake")
    SD.save(root, "BENCH", "old", DRAFT, now=NOW)
    first = SD.lines(root, "BENCH", me="/tx/one", answered=lambda tx, at: False, now=NOW + 10)
    died = SD.lines(root, "BENCH", me="/tx/two", answered=lambda tx, at: False, now=NOW + 20)
    again = SD.lines(root, "BENCH", me="/tx/two", answered=lambda tx, at: True, now=NOW + 30)
    done = SD.lines(root, "BENCH", me="/tx/three", answered=lambda tx, at: True, now=NOW + 40)
    check(DRAFT["text"] in first and DRAFT["text"] in died and DRAFT["text"] in again and done == [],
          "the-wake-prints-a-draft-until-a-window-told-him: again after a window that died, not after one that answered")
    check(SD.lines(root, "FOUNDRY", now=NOW) == [], "the-wake-prints-a-draft-until-a-window-told-him: another seat reads none")
    os.makedirs(os.path.join(SD.drafts_dir(root), "BENCH.torn"))
    with open(os.path.join(SD.drafts_dir(root), "BENCH.torn", "draft.json"), "w") as f:
        f.write("{")
    check(any("could not be read" in x for x in SD.lines(root, "BENCH", me="/tx/three", answered=lambda *a: True, now=NOW)),
          "the-wake-prints-a-draft-until-a-window-told-him: a torn save is said")


def t_a_persons_word_lets_the_draft_go():
    for d in (DRAFT, UNREAD, box(typed=NOW - 5)):
        check(SD.hold(d, NOW) and SD.hold(d, NOW, released_at=NOW - 1) is None,
              "a-persons-word-lets-the-draft-go: %s" % d["box"])
    check(SD.hold(dict(DRAFT, typed_at=NOW + 300), NOW + 1000, released_at=NOW),
          "a-persons-word-lets-the-draft-go: text that he types after it holds again")
    word = os.path.join(TMP, "word")
    SR.release_draft("FOUNDRY", "sid-old", "his word: kill it", now=NOW, root=word)
    check(SR.draft_released("FOUNDRY", "sid-old", root=word) == NOW and SR.draft_released("FOUNDRY", "sid-new", root=word) is None,
          "a-persons-word-lets-the-draft-go: the word is for one window")


RULE_NAMED = "─" * 60 + " CONDUCTOR ─"
SCREEN = "\r\n".join(["● Done.", "─" * 3 + " a line of my reply", "", RULE_NAMED, "%s", "─" * 74, "   BENCH  148k/1.00M  ",
                      "  ⏵⏵ bypass permissions on (shift+tab to cycle)"])


def t_the_box_is_what_stands_between_the_last_two_rules():
    for body, want in (("❯ " + " " * 60, ""), ("❯\xa0", ""), ("❯ one two", "one two"),
                       ("❯ one\r\n  two ─── ❯ odd\r\n\r\n    four", "one\ntwo ─── ❯ odd\n\n  four"),
                       ("! git status", "! git status")):
        check(SD.box_of(SCREEN % body) == want, "the-box-is-what-stands-between-the-last-two-rules: %r -> %r" % (body, SD.box_of(SCREEN % body)))
    for text in ("", None, "mandrake@Archmagi ~dev %", RULE_NAMED + "\n❯ cut off", " ❯ No, exit\n   Yes, I trust this folder"):
        check(SD.box_of(text) is None, "the-box-is-what-stands-between-the-last-two-rules: no box in %r" % text)


def t_a_reading_says_which_of_the_answers_it_gives():
    def r(*wins, why=None):
        return SD.reading(["CONDUCTOR ▶ SOME_ITEM"], 1, lambda t: (None, why) if why else (list(wins), None), lambda p: NOW)

    def w(body, bright=None, **kw):
        return dict({"name": "CONDUCTOR", "text": SCREEN % body, "bright": bright, "error": None}, **kw)
    got = [r(why="powershell is not there"), r(), r(w("❯")), r(w("❯ typed", True)), r(w("❯ typed")), r(w("❯ grey one", False)),
           r(w("❯"), w("❯ typed", True)), r(w("❯"), w("", text=None, error="gone")), r(w("", text="a dead tile %"), w("❯"))]
    check([x["box"] for x in got] == ["unread", "unread", "empty", "text", "text", "empty", "text", "unread", "unread"],
          "a-reading-says-which-of-the-answers-it-gives: %s" % [x["box"] for x in got])
    check(got[5]["grey"] and got[5]["text"] == "grey one" and got[0]["why"] == "powershell is not there" and "title" in got[1]["why"],
          "a-reading-says-which-of-the-answers-it-gives: a suggestion keeps its words, and an unread box its cause")


def t_a_matching_window_without_controls_is_unread():
    powershell = shutil.which("powershell.exe") or shutil.which("pwsh")
    if not powershell:
        print("UNMEASURED, not a pass or a fail — the screen reader fixture needs PowerShell")
        return
    # Replace only UI Automation discovery. No desktop window is read, even on Windows.
    with open(SD.SCREENS, encoding="utf-8") as f:
        source = f.read()
    setup_start = source.index("Add-Type")
    setup_end = source.index("function Get-Bright", setup_start)
    fixture = """
$Want = 'CONDUCTOR'
$empty = [pscustomobject]@{ Current = @{ Name = 'CONDUCTOR' } }
$empty | Add-Member ScriptMethod FindAll { @() }
$readable = [pscustomobject]@{ Current = @{ Name = 'CONDUCTOR' } }
$readable | Add-Member ScriptMethod FindAll {
    $control = [pscustomobject]@{}
    $control | Add-Member ScriptMethod GetCurrentPattern {
        $doc = [pscustomobject]@{}
        $doc | Add-Member ScriptMethod GetText { '%s' }
        @{ DocumentRange = $doc }
    }
    $control
}
""" % (SCREEN % "❯")
    source = source[:setup_start] + fixture + source[setup_end:]
    start = source.index("$isWt =")
    end = source.index("$out = @()", start)
    source = source[:start] + source[end:]
    source = source.replace("$A::RootElement.FindAll('Children', $isWt)", "@($readable, $empty)")
    source = source.replace("$TP::Pattern", "$null")
    command = base64.b64encode(source.encode("utf-16-le")).decode("ascii")
    result = subprocess.run([powershell, "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
                            capture_output=True, check=True, timeout=SD.READ_S)
    rows = json.loads(result.stdout)["windows"]
    r = SD.reading(["CONDUCTOR"], 1, lambda _: (rows, None), lambda _: NOW - 1840)
    check(len(rows) == 2 and rows[1]["error"] and r["box"] == "unread" and SD.hold(r, NOW),
          "a same-title window with no terminal controls is unread and holds (%s)" % r["box"])


def t_a_stop_of_all_windows_keeps_the_one_with_a_draft():
    ws = [{"seat": s, "pid": p, "title": s, "session": s, "cwd": "/x", "named": n}
          for s, p, n in (("CONDUCTOR", 1, True), ("HESTIA", 2, False), ("TMUX", 3, False), ("GONE", 4, True))]
    shown = [{"name": "CONDUCTOR", "text": SCREEN % "❯ typed", "bright": True}, {"name": "HESTIA", "text": SCREEN % "❯", "bright": None}]
    got = SD.to_keep(NOW, ws, lambda t: (shown, None), lambda p: NOW - 1840)
    check([w["pid"] for w, _ in got] == [1, 4], "a-stop-of-all-windows-keeps-the-one-with-a-draft: the draft and the seat "
          "window that cannot be read; not the empty box, not a session with no window (%s)" % [(w["title"], y) for w, y in got])
    got = SD.to_keep(NOW, ws, lambda t: (None, "no powershell"), lambda p: NOW - 1840)
    check(len(got) == 4, "a-stop-of-all-windows-keeps-the-one-with-a-draft: a failed read keeps all (%d)" % len(got))


def t_pictures_since_his_last_message():
    tmp = os.path.join(TMP, "seat-tmp")
    d = os.path.join(tmp, "claude-%d" % os.getuid(), "-home-x-rm-bench", "sid", "images")
    os.makedirs(d)
    for n, at in (("1.png", NOW - 900), ("2.gif", NOW - 300), ("3.gif", NOW - 30)):
        with open(os.path.join(d, n), "w") as f:
            f.write(n)
        os.utime(os.path.join(d, n), (at, at))
    env = {"CLAUDE_CODE_TMPDIR": tmp}
    names = lambda *a, **k: [os.path.basename(p) for p in SD.pictures(1, "/home/x/rm/bench", "sid", *a, environ=env, **k)[0]]  # noqa: E731
    check(names(NOW - 600) == ["2.gif", "3.gif"], "pictures-since-his-last-message: the two newer ones (%s)" % names(NOW - 600))
    check(names(NOW, "see [Image #1]") == ["1.png"], "pictures-since-his-last-message: one that the text names (%s)" % names(NOW, "see [Image #1]"))
    check(SD.pictures(1, "/none", "sid", environ=env) == ([], None), "pictures-since-his-last-message: no folder, none pasted")
    check(SD.pictures(-1, "/none", "sid")[1] is None or "could not" in SD.pictures(-1, "/none", "sid")[1],
          "pictures-since-his-last-message: a window that is gone raises nothing")


def t_a_test_never_writes_the_live_restart_state():
    n = "a-test-never-writes-the-live-restart-state"
    live = os.path.join(SR.doorbell.DEFAULT_STATE, "restart", "NO_SUCH_SEAT.selftest.json")
    try:
        SR._write_json(live, {})
        got = "written"
        os.remove(live)
    except OSError as e:
        got = type(e).__name__
    check(got == "TestLiveEffect" and not os.path.exists(live), n + ": refused by name (%s)" % got)


def main():
    for fn in (t_unsent_text_holds_every_automatic_restart, t_a_failed_read_holds, t_no_age_lets_an_unread_box_go,
               t_an_empty_box_changes_nothing, t_keys_a_moment_ago_hold,
               t_text_after_the_claim_stops_the_kill, t_a_draft_left_for_a_day_is_saved_and_let_go,
               t_every_kill_saves_what_the_box_showed, t_the_wake_prints_a_draft_until_a_window_told_him,
               t_a_persons_word_lets_the_draft_go, t_the_box_is_what_stands_between_the_last_two_rules,
               t_a_reading_says_which_of_the_answers_it_gives, t_a_matching_window_without_controls_is_unread,
               t_a_stop_of_all_windows_keeps_the_one_with_a_draft, t_pictures_since_his_last_message,
               t_a_test_never_writes_the_live_restart_state, t_his_goodbye_goes_at_once):
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - one broken case must not hide the others
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("%d FAILED" % len(T.FAILS) if T.FAILS else "all passed")
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    t0 = time.time()
    rc = main()
    print("%.1f s" % (time.time() - t0))
    sys.exit(rc)
