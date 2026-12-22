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
import picture_judge as PJ  # noqa: E402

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


def done(argv, rc=0, out="", err=""):
    return subprocess.CompletedProcess(argv, rc, out, err)


GOOD = json.dumps({"conversation_id": "c", "status": "SUCCESS", "response": "KEEP\n"})
YES, NO, BLIND = (lambda: (True, "yes")), (lambda: (False, "NO: at its line")), (lambda: (None, "COULD NOT LOOK"))

# the order of asking
a = PJ.ask("q", [A], room=YES, gemini=answers("G"), claude=boom)
check("gemini-first: Gemini with room answers and Claude is not asked", a == "G" and a.provider == "gemini", a)
a = PJ.ask("q", [A], room=NO, gemini=boom, claude=answers("C", "claude"))
check("claude-when-no-room: Gemini at its line is not asked, Claude answers, and the record says why",
      a == "C" and a.provider == "claude" and "at its line" in a.passed_over, (a, a.passed_over))
a = PJ.ask("q", [A], room=BLIND, gemini=answers("G"), claude=boom)
check("claude-when-no-room: a room that could not be read refuses nothing", a == "G")
a = PJ.ask("q", [A], room=YES, gemini=fails("quota"), claude=answers("C", "claude"))
check("claude-when-gemini-fails: a Gemini call with no answer goes to Claude", a == "C" and "quota" in a.passed_over)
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
for bad in ([TMP / "absent.png"], [Path(__file__)]):
    try:
        PJ.ask("q", bad, room=YES, gemini=boom, claude=boom)
        check("a-missing-picture-asks-nobody", False, bad)
    except ValueError:
        check("a-missing-picture-asks-nobody: %s" % bad[0].name, True)

# the room of each judge: the pictures, in order, and nothing else
seen = {}


def local(argv, **kw):
    seen.update(argv=argv, files={p.name: p.read_bytes() for p in Path(kw["cwd"]).iterdir()}, input=kw.get("input"))
    return done(argv, out=GOOD)


with mock.patch.object(agy_transport, "local_agy", return_value="/x/agy"):
    a = PJ.ask_gemini("which?", [A, B], name="n", model="gem", runner=local, schema={"type": "object"})
said = next(x for x in seen["argv"] if x.startswith("--print="))
check("pictures-in-order: the room holds the pictures and nothing else, numbered in the order given",
      seen["files"] == {"01_a_b.png": b"AAA", "02_b.webp": b"BBB"}, seen["files"])
check("pictures-in-order: the question names each file in order and carries the reply's schema",
      said.index("01_a_b.png") < said.index("02_b.webp") and '{"type": "object"}' in said and a == "KEEP", said)


def remote(argv, **kw):
    with tarfile.open(fileobj=io.BytesIO(kw["input"])) as t:
        seen.update(argv=argv, files={m.name: t.extractfile(m).read() for m in t.getmembers()})
    return done(argv, out=GOOD.encode(), err=b"")


with mock.patch.object(agy_transport, "local_agy", return_value=None), \
        mock.patch.dict(os.environ, {"RM_FRESH_READER_AGY_HOST": "u@agyhost"}):
    a = PJ.ask_gemini("which?", [A, B], name="n", model="gem", runner=remote)
    check("gemini-over-ssh: with no agy here the same room is made on the agy host and removed after",
          a == "KEEP" and "u@agyhost" in seen["argv"] and seen["files"] == {"01_a_b.png": b"AAA", "02_b.webp": b"BBB"}
          and "trap 'rm -rf" in seen["argv"][-1], seen["argv"])
    PJ.ask_gemini("w" * 200_000, [A], name="n", model="gem", runner=remote)
    check("gemini-over-ssh: a question too long for one argument goes as a file",
          seen["files"].get(PJ.PROMPT_FILE, b"").startswith(b"www") and len(seen["argv"][-1]) < 5000, len(seen["argv"][-1]))
    try:
        PJ.ask_gemini("q", [A], name="n", model="gem", runner=lambda argv, **k: done(argv, rc=255, out=b"", err=b"no route"))
        check("gemini-over-ssh: an ssh that fails is a cause", False)
    except RuntimeError as e:
        check("gemini-over-ssh: an ssh that fails is a cause", "no route" in str(e), str(e))
    lines = {"yes: agy has 89% left": True, "NO: agy is under its line": False, "COULD NOT LOOK: x": None}
    for line, want in lines.items():
        got = PJ._host_room(lambda argv, line=line, **k: done(argv, out=line + "\n"))
        check("room-from-the-agy-host: %r reads %s" % (line, want), got[0] is want, got)


def claude(argv, **kw):
    seen.update(argv=argv, files=sorted(p.name for p in Path(kw["cwd"]).iterdir()), input=kw["input"])
    return done(argv, out=json.dumps({"result": "KEEP", "modelUsage": {"claude-x": {}}}))


a = PJ.ask_claude("which?", [A, B], name="n", model="opus", runner=claude)
check("pictures-in-order: Claude's room holds the same files, with the Read tool only", a == "KEEP" and a.model == "claude-x"
      and seen["files"] == ["01_a_b.png", "02_b.webp"] and seen["argv"][seen["argv"].index("--allowed-tools") + 1] == "Read", seen)
for reply in (json.dumps({"is_error": True, "result": "You've hit your session limit"}), "", json.dumps({"result": ""}), "[]"):
    try:
        PJ.ask_claude("q", [A], name="n", model="opus", runner=lambda argv, reply=reply, **k: done(argv, out=reply))
        check("no-judge-is-no-verdict: Claude's error text is no answer", False, reply)
    except RuntimeError:
        check("no-judge-is-no-verdict: Claude's reply %r is no answer" % reply[:30], True)

# never Codex
src = (HERE / "picture_judge.py").read_text()
check("never-codex: the judge loads no Codex door", not any(w in src for w in ("dispatch_door", "gpt_consult", "gpt_door")))

# the command line
out = TMP / "o.md"
out.write_text("an old answer")
err = io.StringIO()
with mock.patch.object(PJ, "ask", side_effect=PJ.NotJudged("both down")), contextlib.redirect_stderr(err):
    rc = PJ.main(["q", "-i", str(A), "--out", str(out)])
check("no-judge-is-no-verdict: the command exits 5 and leaves no older answer in --out", rc == 5 and not out.exists()
      and "VERDICT=NOT_JUDGED" in err.getvalue(), (rc, err.getvalue()))

# the callers: a judge that did not run is recorded as not run
import canon_check  # noqa: E402
import runner  # noqa: E402

spec = {"kind": "owner", "slug": None, "lines": ["Pale body."], "images": [], "owner_note": [], "facing": "south", "prompt": "p",
        "brief": "", "engine_limits": "", "na_marks": [], "na_reason": ""}
good = PJ._answer(json.dumps({"lines": [{"n": 1, "verdict": "pass", "reason": "r"}], "summary": "s"}), "gemini", "gem-1", 1)
with mock.patch.object(PJ, "ask", return_value=good):
    v = canon_check.grade(A, spec)
check("the-record-names-its-judge: a canon grade", (v["verdict"], v["judge"], v["model"]) == ("PASS", "gemini", "gem-1"), v)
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
with mock.patch.object(PJ, "ask", return_value=good):
    text, meta = runner.Reviewers().gpt("p", [A], work)
check("the-record-names-its-judge: the art-eval second look", meta["provider"] == "gemini" and meta["model_reported"] == "gem-1"
      and type(text) is str, meta)

print("%s: selftest_picture_judge (%d failing)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
sys.exit(1 if FAILS else 0)
