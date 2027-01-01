#!/usr/bin/env python3
"""picture_judge.py: the one door for a question about pictures (judge, grade, rank, caption). Codex is not behind it.

    python3 src/RimMandrake/Utils/picture_judge.py "Which of the two is the better sprite?" -i a.png -i b.png
    python3 src/RimMandrake/Utils/picture_judge.py --prompt-file ask.md -i sheet.png --out answer.md
    from picture_judge import ask, NotJudged        text = ask(prompt, images, name="canon grade of X")

Page: design/specs/2026-12-22-picture-judge/boundary.md. His order (S20261222T175228Z-733c, 2026-12-22 9:52 AM PST): "PleasE
ONLY use Codex for art, ok? It's really low." Codex draws; rimflow/codex_art_only.py refuses it every question.

THE ORDER OF ASKING
  Gemini  through agy, when the account plan gives it room (`./acct can-use agy`): here when agy is installed here, else over
          ssh on the host that holds it (fresh_read_gemini.agy_host). Its model is the Gemini lane's (`./pipe model
          gemini-lane`).
  Claude  `claude -p` with the Read tool only, on the plan's route account (claude_routed.sh), when Gemini has no room or
          gave no answer. Its model is the art judge's (`./pipe model rm-judge`).
  neither NotJudged, naming both causes. No verdict exists then: a caller records "did not run", never a pass.

The judge works in a new folder that holds the pictures and nothing else, named in the order given (01_..., 02_...).
Exit codes: 0 answered; 5 NOT JUDGED (no judge gave an answer); 2 a bad call (no picture file), or an answer that was
printed but could not be written to --out. The last line of stderr is always `[picture_judge] VERDICT=... exit=...`.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (str(HERE.parent / "rimflow"), str(HERE)):
    if _p not in sys.path:
        sys.path.append(_p)         # appended: shadows no module of a caller

import fulltext  # noqa: E402

EXIT_NOT_JUDGED = 5
ROOM_S = 120            # how long one reading of Gemini's room on the agy host serves this process (one reading takes seconds)
SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
PROMPT_FILE = "question.md"


class NotJudged(RuntimeError):
    """No judge gave an answer. There is no verdict: record the judge as not run."""


class Answer(str):
    """The judge's text, with who gave it: .provider (gemini | claude), .model, .seconds, .passed_over (why Gemini did
    not answer, or None)."""
    provider = model = passed_over = None
    seconds = 0.0


def _answer(text, provider, model, seconds, passed_over=None):
    a = Answer(text)
    a.provider, a.model, a.seconds, a.passed_over = provider, model, round(seconds, 1), passed_over
    return a


def room_names(images):
    """-> the file name of each picture in the judge's room, in order: 01_<name>, 02_<name>. A name keeps only plain
    characters; two pictures of one name stay two files."""
    out = []
    for n, p in enumerate(images, 1):
        p = Path(p)
        if not p.is_file():
            raise ValueError("no picture file at %s" % p)
        if p.suffix.lower() not in SUFFIXES:
            raise ValueError("%s is no picture (%s)" % (p, ", ".join(SUFFIXES)))
        out.append("%02d_%s%s" % (n, re.sub(r"[^A-Za-z0-9._-]+", "_", p.stem)[:80], p.suffix.lower()))
    return out


def whole_prompt(prompt, names, schema=None):
    """The question, plus the pictures' file names in order and the reply's JSON schema when one is given."""
    parts = [prompt.rstrip()]
    if names:
        parts.append("THE PICTURES are files in your working directory. Image 1 is the first, and so on:\n"
                     + "\n".join("%d. %s" % (n, f) for n, f in enumerate(names, 1))
                     + "\nOpen EVERY one with your file-view tool and look at it before you answer. Judge only what you see. "
                       "Open no other file, run no command, change nothing.")
    if schema:
        parts.append("Reply with one JSON object only, with no other words, of this JSON schema:\n" + json.dumps(schema))
    return "\n\n".join(parts) + "\n"


# ------------------------------------------------------------------ Gemini
_room = {}
_room_lock = threading.Lock()


def _ssh(host, script):
    return ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", host, script]


def _host_room(runner):
    """The room as the agy host's own plan reads it: this machine holds no reading of the pool when agy is not here."""
    import fresh_read_gemini as FG
    import time_budget
    host = FG.agy_host()
    if not host:
        return None, "no agy here and no host that holds it"
    r = runner(_ssh(host, "cd %s && ./acct can-use agy" % shlex.quote(FG.agy_clone())), capture_output=True, text=True,
               timeout=time_budget.CALL_S, stdin=subprocess.DEVNULL)
    line = ((r.stdout or "").strip().splitlines() or [" ".join((r.stderr or "").split())])[-1]
    return (True if line.startswith("yes") else False if line.startswith("NO") else None), line


def gemini_room(runner=subprocess.run):
    """-> (True | False | None, one line): has Gemini room by the account plan? None: it could not be read, which refuses
    nothing (the rule of every Gemini caller, fresh_reader.route_fresh_read)."""
    if os.environ.get("RM_UNDER_SELFTEST") and not os.environ.get("RM_ACCOUNT_PLAN_DIR") and runner is subprocess.run:
        return None, "selftest child: the live account plan is not read"
    with _room_lock:
        if _room and time.monotonic() - _room["at"] < ROOM_S:
            return _room["said"]
        import account_plan as AP
        from agy_transport import local_agy
        try:
            rc, line = AP.meter_answer(AP.AGY)
            said = ({AP.OK: True, AP.NO: False}.get(rc), line)
            if said[0] is None and not local_agy():
                said = _host_room(runner)
        except Exception as e:  # noqa: BLE001 - a plan that broke is could not look, by name
            said = (None, "COULD NOT LOOK: %s: %s" % (type(e).__name__, e))
        _room.update(at=time.monotonic(), said=said)
        return said


def ask_gemini(prompt, images, *, name, model=None, schema=None, runner=subprocess.run, title="Picture check, judging"):
    """One question to Gemini with the pictures (none for a consult) in an empty room. -> Answer. Raises RuntimeError with the cause."""
    import fresh_read_gemini as FG
    import gemini_lane as GL
    import job_title as JT
    import judge_beside
    import time_budget
    from agy_transport import (agy_args, command_env, local_agy, parse_reply, prompt_file_instruction, prompt_fits,
                               remote_command_env)
    names = room_names(images)
    model = model or GL.DEFAULT_MODEL
    # the title names the pictures, never `name`: a caller's job name can say what a blind judge must not know
    text = JT.titled(whole_prompt(prompt, names, schema), title, JT.files_detail(names))
    env = dict(judge_beside.clean_env(), AUGUR_JOB_NAME=JT.title("Picture judge" if images else title, name))
    spill = not prompt_fits(text)
    t0 = time.monotonic()
    exe = local_agy()
    if exe:
        with tempfile.TemporaryDirectory(prefix="rm-picture-judge-") as room:
            for p, f in zip(images, names):
                Path(room, f).write_bytes(Path(p).read_bytes())
            result = runner([exe, *agy_args(text, model, folder=room)], cwd=room, env=command_env(env), stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=time_budget.JUDGE_S)
    else:
        host = FG.agy_host()
        if not host:
            raise RuntimeError("no agy here and no host that holds it (set RM_FRESH_READER_AGY_HOST to its ssh target)")
        room = "%s/rm-picture-judge-%s" % (FG.ROOM_BASE, uuid.uuid4().hex)
        tar = io.BytesIO()
        with tarfile.open(fileobj=tar, mode="w") as t:
            for p, f in zip(images, names):
                _add(t, f, Path(p).read_bytes())
            if spill:
                _add(t, PROMPT_FILE, text.encode("utf-8"))
        said = prompt_file_instruction(room + "/" + PROMPT_FILE, text) if spill else text
        script = ('d=%s; mkdir -m 700 "$d" || exit 97; trap \'rm -rf "$d"\' EXIT; cd "$d" && tar xf - && '
                  'AUGUR_JOB_NAME=%s PATH="$HOME/.local/bin:$PATH" %s agy %s'
                  % (shlex.quote(room), shlex.quote(env["AUGUR_JOB_NAME"]), remote_command_env(FG.agy_clone()),
                     " ".join(shlex.quote(a) for a in agy_args(said, model))))
        r = runner(_ssh(host, script), input=tar.getvalue(), capture_output=True, timeout=time_budget.JUDGE_S)
        result = subprocess.CompletedProcess(r.args, r.returncode, _text(r.stdout), _text(r.stderr))
        if result.returncode == 255:
            raise RuntimeError("ssh to the agy host %s failed: %s"
                               % (host, fulltext.fit(result.stderr.strip(), 300, tail=True)))
    _session, answer = parse_reply(result, "Gemini (agy)")
    if not answer.strip():
        raise RuntimeError("Gemini (agy) returned an empty answer")
    return _answer(answer.strip(), "gemini", model, time.monotonic() - t0)


def _text(b):
    return b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or "")


def _add(tar, name, data):
    info = tarfile.TarInfo(name)
    info.size, info.mode = len(data), 0o600
    tar.addfile(info, io.BytesIO(data))


# ------------------------------------------------------------------ Claude
def ask_claude(prompt, images, *, name, model=None, schema=None, runner=subprocess.run):
    """One question to Claude with the Read tool only. -> Answer. Raises RuntimeError with the cause."""
    import effort
    import job_title as JT
    import role_models
    import time_budget
    names = room_names(images)
    model = model or role_models.model("rm-judge")
    t0 = time.monotonic()
    # Claude Code makes a folder for each session under CLAUDE_CODE_TMPDIR. This call's is its own and goes with it: in
    # the seat's folder they stayed, about 1,400 a day, for the reaper to judge one at a time (2027-01-01).
    with tempfile.TemporaryDirectory(prefix="rm-picture-judge-") as room, \
            tempfile.TemporaryDirectory(prefix="rm-picture-judge-cc-") as own:
        for p, f in zip(images, names):
            Path(room, f).write_bytes(Path(p).read_bytes())
        cmd = [str(HERE / "claude_routed.sh"), "-p", "--output-format", "json", "--model", model,
               "--dangerously-skip-permissions", *effort.effort_args(model), *JT.title_args("Picture judge", name),
               # --tools takes every other built-in tool away and --strict-mcp-config every MCP server; --allowed-tools
               # only pre-approves, and the skip flag above approves whatever is left
               "--tools", "Read", "--strict-mcp-config", "--allowed-tools", "Read"]
        r = runner(cmd, input=whole_prompt(prompt, names, schema), cwd=room, capture_output=True, text=True,
                   env=dict(os.environ, CLAUDE_CODE_TMPDIR=own), timeout=time_budget.JUDGE_S)
    try:
        reply = json.loads(r.stdout)
    except ValueError:
        reply = None
    if not isinstance(reply, dict) or reply.get("is_error") or r.returncode:
        said = (reply or {}).get("result") if isinstance(reply, dict) else None
        raise RuntimeError("Claude gave no answer (exit %s): %s"
                           % (r.returncode, fulltext.fit(str(said or r.stderr or r.stdout or "no output").strip(), 300, tail=True)))
    text = str(reply.get("result") or "").strip()
    if not text:
        raise RuntimeError("Claude returned an empty answer")
    return _answer(text, "claude", "+".join(sorted(reply.get("modelUsage") or {})) or model, time.monotonic() - t0)


# ------------------------------------------------------------------ the one entry
def ask(prompt, images, *, name="pictures", schema=None, gemini=None, claude=None, room=None):
    """-> Answer of the first judge that answers: Gemini, then Claude. Raises NotJudged when none does. A missing picture
    is the caller's fault (ValueError), asked of nobody. gemini/claude/room are the tests' stand-ins."""
    images = [Path(p) for p in images]
    room_names(images)
    has, line = (room or gemini_room)()
    if has is False:
        first = "Gemini has no room: " + line
    else:
        try:
            return (gemini or ask_gemini)(prompt, images, name=name, schema=schema)
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
            first = "Gemini did not answer: %s: %s" % (type(e).__name__, _cause(e))
    try:
        a = (claude or ask_claude)(prompt, images, name=name, schema=schema)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
        raise NotJudged("%s; Claude did not answer: %s: %s" % (first, type(e).__name__, _cause(e))) from e
    a.passed_over = first
    return a


def _cause(e):
    if isinstance(e, subprocess.TimeoutExpired):
        return "no answer in %s s" % e.timeout         # its str holds the whole command, the prompt included
    return fulltext.fit(str(e), 400, tail=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Ask Gemini, then Claude, a question about pictures. Codex is never asked.")
    ap.add_argument("question", nargs="?")
    ap.add_argument("--prompt-file")
    ap.add_argument("-i", "--image", action="append", default=[], required=True, help="a picture; repeat, order counts")
    ap.add_argument("--name", default="pictures", help="what is judged, for the job's title")
    ap.add_argument("--out", help="also write the answer here")
    a = ap.parse_args(argv)
    if bool(a.question) == bool(a.prompt_file):
        ap.error("give a question or --prompt-file")
    if a.out:
        Path(a.out).unlink(missing_ok=True)     # an answer of an earlier call is never read as this one's
    try:
        text = ask(a.question or Path(a.prompt_file).read_text(encoding="utf-8"), a.image, name=a.name)
    except NotJudged as e:
        print("NOT JUDGED: %s" % e, file=sys.stderr)
        print("[picture_judge] VERDICT=NOT_JUDGED exit=%d" % EXIT_NOT_JUDGED, file=sys.stderr)
        return EXIT_NOT_JUDGED
    except (ValueError, OSError) as e:
        print("[picture_judge] %s\n[picture_judge] VERDICT=BAD_CALL exit=2" % e, file=sys.stderr)
        return 2
    print(text)             # before --out: an answer already paid for is never lost to a file that cannot be written
    if text.passed_over:
        print("[picture_judge] %s" % text.passed_over, file=sys.stderr)
    if a.out:
        try:
            Path(a.out).write_text(text + "\n", encoding="utf-8")
        except OSError as e:
            print("[picture_judge] --out not written: %s\n[picture_judge] VERDICT=OUT_NOT_WRITTEN exit=2" % e, file=sys.stderr)
            return 2
    print("[picture_judge] VERDICT=ANSWERED by %s model %s in %.0fs exit=0" % (text.provider, text.model, text.seconds),
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
