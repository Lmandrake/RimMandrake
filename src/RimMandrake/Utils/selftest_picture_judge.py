#!/usr/bin/env python3
"""selftest_picture_judge.py: picture_judge.py asks Gemini, then Claude, never Codex, and a judge that did not run is no
verdict. Page: design/specs/2026-12-22-picture-judge/boundary.md. Each check names its promise. No live model is asked: every
runner is a stand-in.

    python3 src/RimMandrake/Utils/selftest_picture_judge.py
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
os.environ["RM_UNDER_SELFTEST"] = "1"
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow"), str(HERE / "art_eval"), str(HERE / "artpipe")]
import agy_transport  # noqa: E402
import canon_check  # noqa: E402
import codex_art_only as CAO  # noqa: E402
import control  # noqa: E402
import picture_judge as PJ  # noqa: E402
import runner  # noqa: E402

FAILS = []
TMP = Path(tempfile.mkdtemp(prefix="selftest-picture-judge-"))
A, B = TMP / "a b.png", TMP / "b.webp"
A.write_bytes(b"AAA")
B.write_bytes(b"BBB")


def check(name, ok, got=None):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok or got is None else "  got %r" % (got,)))
    if not ok:
        FAILS.append(name)


def answers(text, who="gemini"):
    return lambda prompt, images, **kw: PJ._answer(text, who, "model-" + who, 1.0)


def fails(why):
    def f(*a, **k):
        raise RuntimeError(why)
    return f


def boom(*a, **k):
    raise AssertionError("asked")


def _check_gemini_room():
    import account_plan as AP
    with mock.patch.object(agy_transport, "local_agy", return_value=None), \
            mock.patch.dict(os.environ, {"RM_FRESH_READER_AGY_HOST": "u@agyhost"}):
        lines = {"yes: agy has 89% left": True, "NO: agy is under its line": False, "COULD NOT LOOK: x": None}
        try:
            for rc, text, want in ((AP.OK, "yes: local ok", True), (AP.NO, "NO: local line", False)):
                PJ._room.clear()
                with mock.patch.object(AP, "meter_answer", return_value=(rc, text)):
                    got = PJ.gemini_room(runner=boom)
                check("room-from-the-agy-host: gemini_room maps local %s to %s without ssh" % (rc, want),
                      got == (want, text), got)
            for line, want in lines.items():
                PJ._room.clear()
                called = []

                def host_runner(argv, line=line, **k):
                    called.append(argv)
                    return subprocess.CompletedProcess(argv, 0, line + "\n", "")

                with mock.patch.object(AP, "meter_answer", return_value=(AP.COULD_NOT_LOOK, "COULD NOT LOOK: no local")):
                    got = PJ.gemini_room(runner=host_runner)
                check("room-from-the-agy-host: gemini_room falls back to ssh when local_agy is absent (%r -> %s)"
                      % (line, want),
                      got[0] is want and len(called) == 1 and "u@agyhost" in called[0]
                      and "./acct can-use agy" in called[0][-1], (got, called))
            PJ._room.clear()
            with mock.patch.object(agy_transport, "local_agy", return_value="/x/agy"), \
                    mock.patch.object(AP, "meter_answer", return_value=(AP.COULD_NOT_LOOK, "COULD NOT LOOK: local")):
                got = PJ.gemini_room(runner=boom)
            check("room-from-the-agy-host: gemini_room does not ssh when local_agy is present",
                  got == (None, "COULD NOT LOOK: local"), got)
        finally:
            PJ._room.clear()


_check_gemini_room()


def done(argv, rc=0, out="", err=""):
    return subprocess.CompletedProcess(argv, rc, out, err)


GOOD = json.dumps({"conversation_id": "c", "status": "SUCCESS", "response": "KEEP\n"})
YES, NO, BLIND = (lambda: (True, "yes")), (lambda: (False, "NO: at its line")), (lambda: (None, "COULD NOT LOOK"))
seen = {}


def local(argv, **kw):
    seen.update(argv=argv, files={p.name: p.read_bytes() for p in Path(kw["cwd"]).iterdir()}, input=kw.get("input"))
    return done(argv, out=GOOD)


def remote(argv, **kw):
    with tarfile.open(fileobj=io.BytesIO(kw["input"])) as t:
        seen.update(argv=argv, files={m.name: t.extractfile(m).read() for m in t.getmembers()})
    return done(argv, out=GOOD.encode(), err=b"")


def claude(argv, **kw):
    seen.update(argv=argv, files=sorted(p.name for p in Path(kw["cwd"]).iterdir()), input=kw["input"])
    return done(argv, out=json.dumps({"result": "KEEP", "modelUsage": {"claude-x": {}}}))


spec = {"kind": "owner", "slug": None, "lines": ["Pale body."], "images": [], "owner_note": [], "facing": "south", "prompt": "p",
        "brief": "", "engine_limits": "", "na_marks": [], "na_reason": ""}
good = PJ._answer(json.dumps({"lines": [{"n": 1, "verdict": "pass", "reason": "r"}], "summary": "s"}), "gemini", "gem-1", 1)


def stopped(row):
    """The stand-in for the control store: `row` is the stop on Codex, None, or an error of the store."""
    return mock.patch.object(CAO, "stop_row", **({"side_effect": row} if isinstance(row, Exception) else {"return_value": row}))


ART_ONLY = {"act": "ct_1", "why": "art only", "said": "", "until": None, "except_kind": ["art"]}


def t_the_door_decides():
    with stopped(ART_ONLY):
        for kind in ("art", "other", None):
            check("the-door-decides: a question of kind %s is refused" % kind, CAO.refusal(kind) is not None)
            check("the-door-decides: a drawing of kind %s goes" % kind, CAO.refusal(kind, door="image") is None)
        check("the-door-decides: the refusal names the judges' door", "picture_judge.py" in CAO.refusal("art"))
    with stopped(None):
        check("the-door-decides: with no stop a question goes", CAO.refusal("art") is None)


def t_each_provider_reads_its_own_stop():
    rows = lambda provider: [{"act": "ct_1", "why": "planted", "until": None, "layer": "control", "said": None,
                              "extra": json.dumps({"provider": provider, "except_kind": ["audio"]})}]
    for held, free in (("codex", "gemini"), ("gemini", "codex")):
        with mock.patch.object(control, "read", lambda *a, **k: mock.Mock()), mock.patch.object(control, "blocking", lambda *a, **k: rows(held)):
            check("each-provider-reads-its-own-stop: a stop of %s holds its question" % held, CAO.refusal("other", provider=held) is not None)
            check("each-provider-reads-its-own-stop: and none of %s" % free, CAO.refusal("other", provider=free) is None)
            check("each-provider-reads-its-own-stop: a job through the sound door is audio and goes", CAO.refusal("other", door="listen", provider=held) is None)
            check("each-provider-reads-its-own-stop: a question named audio is held", CAO.refusal("audio", provider=held) is not None)


def t_a_judging_title_is_no_drawing():
    row = {"extra": json.dumps({"provider": "codex", "except_kind": ["art"]})}
    for item, goes in (("RIMMANDRAKE_GRADE_THE_TANK_SPRITES", False), ("Judge the tank sprites", False),
                       ("RIMMANDRAKE_REDRAW_THE_TANK_SPRITES", True), ("Judge and redraw the tank sprites", True),
                       ("RIMMANDRAKE_REGRADE_THE_TANK_SPRITES", False), ("Re-grade the tank sprites", False),
                       ("Rescore the tank sprites", False), ("Regrade and redraw the tank sprites", True)):
        got = control.except_kind_passes(row, {"kind": "art", "item": item})
        check("a-judging-title-is-no-drawing: %s %s" % (item, "goes" if goes else "is refused"), got is goes, got)


def t_an_unread_stop_refuses_a_question():
    with stopped(OSError("no store")):
        check("an-unread-stop-refuses-a-question: a question", "COULD NOT LOOK" in (CAO.refusal("art") or ""))
        check("an-unread-stop-refuses-a-question: a drawing goes", CAO.refusal("art", door="image") is None)


def t_gemini_first():
    a = PJ.ask("q", [A], room=YES, gemini=answers("G"), claude=boom)
    check("gemini-first: Gemini with room answers and Claude is not asked", a == "G" and a.provider == "gemini", a)



def t_claude_when_no_room():
    a = PJ.ask("q", [A], room=NO, gemini=boom, claude=answers("C", "claude"))
    check("claude-when-no-room: Gemini at its line is not asked, Claude answers, and the record says why",
          a == "C" and a.provider == "claude" and "at its line" in a.passed_over, (a, a.passed_over))
    a = PJ.ask("q", [A], room=BLIND, gemini=answers("G"), claude=boom)
    check("claude-when-no-room: a room that could not be read refuses nothing", a == "G")



def t_claude_when_gemini_fails():
    a = PJ.ask("q", [A], room=YES, gemini=fails("quota"), claude=answers("C", "claude"))
    check("claude-when-gemini-fails: a Gemini call with no answer goes to Claude", a == "C" and "quota" in a.passed_over)



def t_no_judge_is_no_verdict():
    try:
        PJ.ask("q", [A], room=YES, gemini=fails("g down"), claude=fails("c down"))
        check("no-judge-is-no-verdict: neither answers -> NotJudged", False)
    except PJ.NotJudged as e:
        check("no-judge-is-no-verdict: neither answers -> NotJudged naming both causes", "g down" in str(e) and "c down" in str(e), str(e))
    hung = subprocess.TimeoutExpired(["agy", "--print=" + "p" * 5000], 9)
    try:
        PJ.ask("q", [A], room=YES, gemini=mock.Mock(side_effect=hung), claude=mock.Mock(side_effect=hung))
    except PJ.NotJudged as e:
        check("no-judge-is-no-verdict: a hung judge is named by its limit, not by its whole prompt", "no answer in 9 s" in str(e)
              and "ppp" not in str(e), str(e)[:200])
    for reply in (json.dumps({"is_error": True, "result": "You've hit your session limit"}), "", json.dumps({"result": ""}), "[]"):
        try:
            PJ.ask_claude("q", [A], name="n", model="opus", runner=lambda argv, reply=reply, **k: done(argv, out=reply))
            check("no-judge-is-no-verdict: Claude's error text is no answer", False, reply)
        except RuntimeError:
            check("no-judge-is-no-verdict: Claude's reply %r is no answer" % reply[:30], True)

    out = TMP / "o.md"
    out.write_text("an old answer")
    err = io.StringIO()
    with mock.patch.object(PJ, "ask", side_effect=PJ.NotJudged("both down")), contextlib.redirect_stderr(err):
        rc = PJ.main(["q", "-i", str(A), "--out", str(out)])
    check("no-judge-is-no-verdict: the command exits 5 and leaves no older answer in --out", rc == 5 and not out.exists()
          and "VERDICT=NOT_JUDGED" in err.getvalue(), (rc, err.getvalue()))



def t_an_unwritable_out_keeps_the_answer():
    out, std, err = TMP / "no-such-dir" / "answer.md", io.StringIO(), io.StringIO()
    rc = None
    with mock.patch.object(PJ, "ask", return_value=good), contextlib.redirect_stdout(std), contextlib.redirect_stderr(err):
        try:
            rc = PJ.main(["q", "-i", str(A), "--out", str(out)])
        except OSError as e:
            rc = repr(e)
    check("an --out that cannot be written: the answer is still printed, the exit is 2 and the last line says so",
          rc == 2 and std.getvalue() == good + "\n" and err.getvalue().splitlines()[-1:] ==
          ["[picture_judge] VERDICT=OUT_NOT_WRITTEN exit=2"], (rc, std.getvalue(), err.getvalue()))



def t_a_missing_picture_asks_nobody():
    for bad in ([TMP / "absent.png"], [Path(__file__)]):
        try:
            PJ.ask("q", bad, room=YES, gemini=boom, claude=boom)
            check("a-missing-picture-asks-nobody", False, bad)
        except ValueError:
            check("a-missing-picture-asks-nobody: %s" % bad[0].name, True)



def t_claude_leaves_no_session_folder():
    """Claude Code makes a folder for each session under CLAUDE_CODE_TMPDIR. In the seat's folder they stayed:
    2,501 stood in ~/.seat-tmp/BENCH on 2027-01-01, about 1,400 a day, each judged by the reaper before it went."""
    made = []

    def leaves(argv, **kw):
        own = Path((kw.get("env") or os.environ)["CLAUDE_CODE_TMPDIR"])
        inside = own / "claude-1000" / "project" / "session"
        inside.mkdir(parents=True)
        made.append((own, Path(kw["cwd"])))
        return done(argv, out=json.dumps({"result": "KEEP", "modelUsage": {"claude-x": {}}}))

    with mock.patch.dict(os.environ, {"CLAUDE_CODE_TMPDIR": str(TMP / "seat")}):
        PJ.ask_claude("q", [A], name="n", model="opus", runner=leaves)
    own, room = made[0]
    check("claude-leaves-nothing: the session's folder is the call's own, outside the seat's and outside the room",
          own != TMP / "seat" and room not in own.parents and own != room, (own, room))
    check("claude-leaves-nothing: and it is gone when the call returns", not own.exists(), own)



def t_pictures_in_order():
    with mock.patch.object(agy_transport, "local_agy", return_value="/x/agy"):
        a = PJ.ask_gemini("which?", [A, B], name="SECRET round 2", model="gem", runner=local, schema={"type": "object"})
    said = next(x for x in seen["argv"] if x.startswith("--print="))
    check("pictures-in-order: the room holds the pictures and nothing else, numbered in the order given",
          seen["files"] == {"01_a_b.png": b"AAA", "02_b.webp": b"BBB"}, seen["files"])
    check("pictures-in-order: the question names each file in order and carries the reply's schema",
          said.index("1. 01_a_b.png") < said.index("02_b.webp") and '{"type": "object"}' in said and a == "KEEP", said)


    check("pictures-in-order: the question begins with a title that names the pictures and never the caller's job name",
          said.splitlines()[0] == "--print=Picture check, judging: 01_a_b.png and 1 more" and "SECRET" not in said, said)

    a = PJ.ask_claude("which?", [A, B], name="n", model="opus", runner=claude)
    check("pictures-in-order: Claude's room holds the same files, with the Read tool only", a == "KEEP" and a.model == "claude-x"
          and seen["files"] == ["01_a_b.png", "02_b.webp"] and seen["argv"][seen["argv"].index("--allowed-tools") + 1] == "Read", seen)
    # --allowed-tools only pre-approves, and the skip flag approves the rest: --tools is what takes the others away
    argv = seen["argv"]
    has = argv[argv.index("--tools") + 1:] if "--tools" in argv else []
    check("pictures-in-order: Claude has no tool but Read, and no MCP server",
          has[:1] == ["Read"] and all(x.startswith("--") for x in has[1:2]) and "--strict-mcp-config" in argv, argv)



def t_gemini_over_ssh():
    with mock.patch.object(agy_transport, "local_agy", return_value=None), \
            mock.patch.dict(os.environ, {"RM_FRESH_READER_AGY_HOST": "u@agyhost"}):
        a = PJ.ask_gemini("which?", [A, B], name="n", model="gem", runner=remote)
        check("gemini-over-ssh: with no agy here the same room is made on the agy host and removed after",
              a == "KEEP" and "u@agyhost" in seen["argv"] and seen["files"] == {"01_a_b.png": b"AAA", "02_b.webp": b"BBB"}
              and "trap 'rm -rf" in seen["argv"][-1], seen["argv"])
        PJ.ask_gemini("w" * 200_000, [A], name="n", model="gem", runner=remote)
        check("gemini-over-ssh: a question too long for one argument goes as a file",
              seen["files"].get(PJ.PROMPT_FILE, b"").startswith(b"Picture check, judging: 01_a_b.png\nwww")
              and "Picture check, judging: 01_a_b.png\nYour whole brief" in seen["argv"][-1] and len(seen["argv"][-1]) < 5000, len(seen["argv"][-1]))
        try:
            PJ.ask_gemini("q", [A], name="n", model="gem", runner=lambda argv, **k: done(argv, rc=255, out=b"", err=b"no route"))
            check("gemini-over-ssh: an ssh that fails is a cause", False)
        except RuntimeError as e:
            check("gemini-over-ssh: an ssh that fails is a cause", "no route" in str(e), str(e))



def t_room_from_the_agy_host():
    with mock.patch.object(agy_transport, "local_agy", return_value=None), \
            mock.patch.dict(os.environ, {"RM_FRESH_READER_AGY_HOST": "u@agyhost"}):
        lines = {"yes: agy has 89% left": True, "NO: agy is under its line": False, "COULD NOT LOOK: x": None}
        for line, want in lines.items():
            got = PJ._host_room(lambda argv, line=line, **k: done(argv, out=line + "\n"))
            check("room-from-the-agy-host: %r reads %s" % (line, want), got[0] is want, got)



def t_never_codex():
    src = (HERE / "picture_judge.py").read_text()
    check("never-codex: the judge loads no Codex door", not any(w in src for w in ("dispatch_door", "gpt_consult", "gpt_door")))



def t_the_record_names_its_judge():
    with mock.patch.object(PJ, "ask", return_value=good):
        v = canon_check.grade(A, spec)
    check("the-record-names-its-judge: a canon grade", (v["verdict"], v["judge"], v["model"]) == ("PASS", "gemini", "gem-1"), v)
    work = TMP / "gpt2"
    work.mkdir()
    with mock.patch.object(PJ, "ask", return_value=good):
        text, meta = runner.Reviewers().gpt("p", [A], work)
    check("the-record-names-its-judge: the art-eval second look", meta["provider"] == "gemini" and meta["model_reported"] == "gem-1"
          and type(text) is str, meta)



def t_callers_record_not_run():
    with mock.patch.object(PJ, "ask", side_effect=PJ.NotJudged("both down")):
        try:
            v = canon_check.grade(A, spec)
            check("callers-record-not-run: canon_check gives no verdict", False, v)
        except canon_check.CanonCheckError as e:
            check("callers-record-not-run: canon_check gives no verdict", "no judge ran" in str(e), str(e))
        work = TMP / "gpt"
        work.mkdir()
        text, meta = runner.Reviewers().gpt("p", [A], work)
        check("callers-record-not-run: the art-eval second look is an error, which HOLDs the picture", text == "" and meta.get("error"), meta)



def main():
    for test in (t_the_door_decides, t_each_provider_reads_its_own_stop,
                 t_a_judging_title_is_no_drawing,
                 t_an_unread_stop_refuses_a_question,
                 t_gemini_first,
                 t_claude_when_no_room,
                 t_claude_when_gemini_fails,
                 t_no_judge_is_no_verdict,
                 t_an_unwritable_out_keeps_the_answer,
                 t_a_missing_picture_asks_nobody,
                 t_claude_leaves_no_session_folder,
                 t_pictures_in_order,
                 t_gemini_over_ssh,
                 t_room_from_the_agy_host,
                 t_never_codex,
                 t_the_record_names_its_judge,
                 t_callers_record_not_run):
        test()
    print("%s: selftest_picture_judge (%d failing)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
