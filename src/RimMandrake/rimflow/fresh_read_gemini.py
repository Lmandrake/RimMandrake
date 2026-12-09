"""The Gemini (agy) reader of a fix: an equal of the Codex reader of fresh_read_beside.py.

Page: design/specs/2026-12-01-fresh-read-beside-run/boundary.md (§Provider). Item
RIMMANDRAKE_EXTEND_FRESH_READER_TO_GEMINI_EQUAL_TO_CODEX. The packet, the sealed record, the repair prompt, the maker
stamp and the flag checks are the ones of fresh_read_beside.py; this module only runs agy.

    read_with_gemini(store, packet)          -> (conversation id, verdict dict): one blind turn, in an empty room
    repair_with_gemini(root, store, records) -> Withdrawn | Repaired: the same conversation, with tools, in the clone

Where agy runs: here when `agy` is installed here (`local_agy`), else on the host that holds it, over ssh
(`agy_host`: RM_FRESH_READER_AGY_HOST, else the Archmagi target of live_line.HOSTS). The remote read sends the packet
on stdin into a throwaway room; the repair needs the caller's clone, so it runs only where agy is local.
"""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

import fresh_read_beside as beside
import judge_beside as judge
import time_budget

CouldNotLook = beside.CouldNotLook
PACKET_FILE = "packet.json"
READ_RULE = ("The blind packet is the JSON file `%s` in your working directory. Read that one file whole and nothing "
             "else: open no other file, run no command, search no history. Reply with only the JSON verdict of your brief."
             % PACKET_FILE)


def reader_model():
    """The agy model of the reader: FRESH_READER_GEMINI_MODEL, else the Gemini lane's default."""
    import gemini_lane as GL
    return (os.environ.get("FRESH_READER_GEMINI_MODEL") or "").strip() or GL.DEFAULT_MODEL


def local_agy():
    return shutil.which("agy") or next((p for p in [os.path.expanduser("~/.local/bin/agy")] if os.path.exists(p)), None)


def agy_host():
    """-> the ssh target of the host that holds agy: RM_FRESH_READER_AGY_HOST, else live_line.HOSTS' Archmagi."""
    named = (os.environ.get("RM_FRESH_READER_AGY_HOST") or "").strip()
    if named:
        return named
    import live_line
    return live_line.HOSTS["archmagi"][1]


def agy_args(prompt, model, resume=None):
    args = ["--print=" + prompt, "--model", model, "--output-format", "json", "--dangerously-skip-permissions"]
    return args + (["--conversation", resume] if resume else [])


def parse_reply(result, who="Gemini reader (agy)"):
    """-> (conversation id, response text) of one `agy --print --output-format json` call, or CouldNotLook with its cause."""
    out, err = (result.stdout or "").strip(), (result.stderr or "").strip()
    reply = None
    for line in reversed(out.splitlines()):
        try:
            reply = json.loads(line)
            break
        except ValueError:
            continue
    refused = reply.get("response") if isinstance(reply, dict) and reply.get("status") != "SUCCESS" else None
    if refused is not None and not isinstance(refused, str):
        refused = json.dumps(refused)           # an error object, whatever its shape
    said = "; ".join(x for x in (err, refused) if x)
    if result.returncode or not isinstance(reply, dict):
        raise CouldNotLook("%s exited %s: %s" % (who, result.returncode, said or out[-300:] or "no output"))  # cut-ok: error tail
    if reply.get("status") != "SUCCESS" or not reply.get("conversation_id") or not isinstance(reply.get("response"), str):
        raise CouldNotLook("%s returned no result (status %s): %s" % (who, reply.get("status"), said or out[-300:]))  # cut-ok: error tail
    return reply["conversation_id"], reply["response"]


def verdict_of(text):
    """-> the JSON object of the reader's answer: bare, in a code fence, or the one object inside other words."""
    text = (text or "").strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.partition("\n")[2][:-3].strip()
    for candidate in (text, text[text.find("{"):text.rfind("}") + 1] if "{" in text else ""):
        try:
            value = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    raise CouldNotLook("the Gemini reader's answer is no JSON verdict: " + text[:200])  # cut-ok: error preview


def run_agy(runner, argv, who, **kw):
    """Run one agy (or ssh) call; a hang past its guard or a missing program is COULD NOT LOOK with its cause."""
    try:
        return runner(argv, **kw)
    except subprocess.TimeoutExpired as error:
        raise CouldNotLook("%s did not answer within %s s" % (who, error.timeout)) from error
    except OSError as error:
        raise CouldNotLook("%s could not start: %s" % (who, error)) from error


def read_with_gemini(store, packet, *, brief=None, name=None, model=None, runner=subprocess.run):
    """One blind turn on Gemini. The prompt is the reader brief and one rule; the packet is the one file of an empty
    room (an agy argument cannot hold a packet of a megabyte, and agy reads no prompt from stdin)."""
    model = model or reader_model()
    prompt = (brief or beside.BRIEF) + "\n" + READ_RULE
    body = json.dumps(packet)
    env = judge.clean_env()
    env["AUGUR_JOB_NAME"] = name or "Fresh reader: Gemini call"
    exe = local_agy()
    if exe:
        store.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="gemini-room-", dir=str(store)) as room:
            Path(room, PACKET_FILE).write_text(body, encoding="utf-8")
            result = run_agy(runner, [exe, *agy_args(prompt, model)], "Gemini reader (agy)", cwd=room, env=env,
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=time_budget.JUDGE_S)
    else:
        host = agy_host()
        if not host:
            raise CouldNotLook("no agy here and no host that holds it (set RM_FRESH_READER_AGY_HOST to its ssh target)")
        script = ('d=$(mktemp -d) && trap \'rm -rf "$d"\' EXIT && cd "$d" && cat > %s && '
                  'PATH="$HOME/.local/bin:$PATH" agy %s' % (PACKET_FILE, " ".join(shlex.quote(a) for a in agy_args(prompt, model))))
        result = run_agy(runner, ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", host, script],
                         "Gemini reader (agy over ssh to %s)" % host, input=body, capture_output=True, text=True,
                         timeout=time_budget.JUDGE_S)
        if result.returncode == 255:
            raise CouldNotLook("ssh to the agy host %s failed: %s" % (host, (result.stderr or "").strip()))
    session, answer = parse_reply(result)
    return session, verdict_of(answer)


def repair_with_gemini(root, store, records, hand=None, runner=subprocess.run):
    """Continue the sealed reader conversation with tools, in the caller's clone: the repair prompt, the stamp check and
    the flag checks are those of the Codex repair (beside.repair_prompt, beside.finish_repair)."""
    record, = records
    findings = beside.repair_findings(record)
    sha = record["commit"]
    stops = beside.check_stops(findings, hand=hand)
    exe = local_agy()
    if not exe:
        raise CouldNotLook("the Gemini repair needs agy in this clone's host: the sealed finding waits for a host with agy "
                           "(rerun `fresh_reader.py read` there), and the read of Codex's reader is the other way")
    prompt = beside.repair_prompt(root, sha, findings, stops)
    branch, head = beside.git(root, "rev-parse", "--abbrev-ref", "HEAD"), beside.git(root, "rev-parse", "HEAD")
    model = (record.get("reader") or {}).get("model") or reader_model()
    env = dict(os.environ, RM_INLINE_READER_REPAIR="1", ANTIGRAVITY_CONVERSATION_ID=record["session"],
               AUGUR_JOB_NAME=beside.job_name("Fresh read repair", findings, sha))
    for var in ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "RM_WORK_BUNDLE", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID",
                "CODEX_SESSION_ID", "CODEX_THREAD_ID"):
        env.pop(var, None)
    result = run_agy(runner, [exe, *agy_args(prompt, model, resume=record["session"])], "Gemini repair (agy)",
                     cwd=str(root), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                     timeout=time_budget.PUBLISH_S)
    session, answer = parse_reply(result, "Gemini repair (agy)")
    return beside.finish_repair(root, branch, head, record, session, answer)
