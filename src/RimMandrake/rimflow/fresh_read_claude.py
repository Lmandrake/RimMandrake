"""The Claude reader of a fix: the third equal of the Codex and Gemini readers of fresh_read_beside.py, asked last.

Page: design/specs/2026-12-01-fresh-read-beside-run/boundary.md (§when-codex-and-gemini-cannot-look-claude-reads,
§the-claude-reader-keeps-the-read-blind, §the-claude-reader-runs-on-the-machine-the-router-names,
§the-claude-repair-resumes-the-claude-session). Item RIMMANDRAKE_ADD_CLAUDE_AS_THE_THIRD_FRESH_READER_SO_A. The packet, the
sealed record, the repair prompt, the maker stamp and the flag checks are the ones of fresh_read_beside.py; this module only
runs `claude -p` (the Claude Code CLI, never an HTTP API).

    read_with_claude(store, packet)          -> (session id, verdict dict): one blind, tool-free turn, in an empty room
    repair_with_claude(root, store, records) -> Withdrawn | Repaired: the same session, with tools, in the clone

Where it runs: on the machine the work router names. That is this machine, or the other one through `judge_remote.py` (the
empty room and the packet on stdin go over ssh; the session's transcript comes back here, so the repair resumes it here). The
account is the one the machine is signed in with (the router names it from the account plan); this code names none.
"""
import json
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import fresh_read_beside as beside
import fresh_read_gemini as gemini
import judge_beside as judge
import time_budget

HERE = os.path.dirname(os.path.abspath(__file__))
CouldNotLook = beside.CouldNotLook
ROLE = "fresh-reader-claude"     # the reader's model and effort live in the control store: ./pipe model fresh-reader-claude
# Variables of the maker's or the caller's run that the repair session must not carry: ./publish stamps the commit with
# the first session variable it finds, and the stamp of a repair is the reader's session.
MAKER_VARS = ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "RM_WORK_BUNDLE", "CLAUDE_CODE_SESSION_ID", "CODEX_SESSION_ID",
              "CODEX_THREAD_ID", "ANTIGRAVITY_CONVERSATION_ID")


def reader_model():
    """The model of the Claude reader: the role's row in the control store, read now (role_models.py). A store with no row
    for the role is COULD NOT LOOK naming the store and the key (the row is missing until `migrate` imports its step)."""
    import role_models as RM
    try:
        return RM.model(ROLE)
    except RM.RoleUnreadable as error:
        raise CouldNotLook(str(error)) from error


def effort_args(model):
    """-> ["--effort", level] of the Claude reader on `model`."""
    import role_models as RM
    return RM.effort_args(ROLE, model)


def claude_exe():
    import detached_helper as DH
    return DH.claude_routed()


def local_machine():
    """-> the work router's name of this machine."""
    return judge._local_machine()


def launch_model(model):
    import role_launch as RL
    return RL.launch_model(model)


def title_args(intention, paths):
    import job_title as JT
    names = " ".join(os.path.basename(str(p)) for p in list(paths)[:3]) or "no files"
    return JT.title_args(intention, "blind read of " + names)


def run_claude(runner, argv, who, **kw):
    """Run one claude (or judge_remote) call; a hang past its guard or a missing program is COULD NOT LOOK with its cause."""
    try:
        return runner(argv, **kw)
    except subprocess.TimeoutExpired as error:
        raise CouldNotLook("%s did not answer within %s s" % (who, error.timeout)) from error
    except OSError as error:
        raise CouldNotLook("%s could not start: %s" % (who, error)) from error


def parse_reply(result, who="Claude reader"):
    """-> (session id, answer text) of `claude -p --output-format json`. A usage limit or a refusal is told in the reply's
    own `result` with `is_error`, beside a non-zero exit; the cause is named, never an empty one."""
    out, err = (result.stdout or "").strip(), (result.stderr or "").strip()
    try:
        data = json.loads(out)
    except ValueError:
        data = None
    failed = isinstance(data, dict) and (data.get("is_error") or data.get("subtype") not in (None, "success"))
    if result.returncode or failed:
        said = str(data.get("result") or "") if isinstance(data, dict) else ""
        raise CouldNotLook("%s exited %d: %s" % (who, result.returncode, "; ".join(
            x for x in (err, said or out[:300]) if x) or "no output"))     # cut-ok: error preview
    if not isinstance(data, dict):
        raise CouldNotLook("%s's reply is no JSON result: %s" % (who, out[:200]))   # cut-ok: error preview
    session, answer = data.get("session_id"), data.get("result")
    if not session or not isinstance(answer, str) or not answer.strip():
        raise CouldNotLook("%s returned no independent reader result" % who)
    return session, answer


def read_with_claude(store, packet, *, brief=None, name=None, model=None, runner=subprocess.run, machine=None):
    """One blind turn on Claude. No tool at all (the packet is the whole input, on stdin), an empty room, a new session, no
    project or user settings, no MCP server, no memory and no git instructions, and the clean environment of the judges. The
    maker's variables never reach the call. `machine`: the router's machine; when it is not this one the call goes through
    judge_remote.py, which carries the room, runs claude there and carries the transcript back."""
    model = model or reader_model()
    prompt = ((brief or beside.BRIEF) + "\nRead the following snapshot. Return only the JSON verdict requested in your brief.\n"
              + json.dumps(packet))
    env = judge.clean_env()
    env.update(AUGUR_JOB_NAME=name or beside.job_name("Fresh read", packet.get("requested") or ()),
               CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS="1")
    argv = [claude_exe(), "-p", "--model", launch_model(model), "--tools", "", "--session-id", str(uuid.uuid4()),
            "--output-format", "json", "--setting-sources", "", "--strict-mcp-config", "--mcp-config",
            '{"mcpServers":{}}', "--disable-slash-commands", *title_args("Fresh reader", packet.get("requested") or ()),
            *effort_args(model)]
    store = Path(store)
    store.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="claude-room-", dir=str(store)) as room:
        if machine and machine != local_machine():
            argv[0] = "claude"        # the other machine's own claude, on its login PATH
            call = [sys.executable, os.path.join(HERE, "judge_remote.py"), "--machine", machine, "--room", room,
                    "--store", str(store), "--kind", "fresh_read", "--", *argv]
            who = "Claude reader (claude over judge_remote to %s)" % machine
        else:
            call, who = argv, "Claude reader (claude)"
        result = run_claude(runner, call, who, cwd=room, env=env, input=prompt, capture_output=True, text=True,
                            timeout=time_budget.JUDGE_S)
    session, answer = parse_reply(result, who)
    return session, gemini.verdict_of(answer, "the Claude reader")


def repair_with_claude(root, store, records, hand=None, runner=subprocess.run):
    """Continue the sealed reader session with tools, in the caller's clone, which the reader publishes from. The sealed
    transcript is carried into the clone's session folder first (`claude --resume` finds a session by its working folder).
    The repair prompt, the stamp check and the flag checks are those of the other repairs (beside.repair_prompt,
    beside.finish_repair); `claude -p --resume` keeps the session id, so the repair is the sealed session's."""
    record, = records
    findings = beside.repair_findings(record)
    sha = record["commit"]
    stops = beside.check_stops(findings, hand=hand)
    prompt = beside.repair_prompt(root, sha, findings, stops)
    branch, head = beside.git(root, "rev-parse", "--abbrev-ref", "HEAD"), beside.git(root, "rev-parse", "HEAD")
    import detached_helper as DH
    transcript = DH.carry_session(record["session"], str(root))
    if not transcript:
        raise CouldNotLook("the transcript of the sealed Claude reader session %s is not on this machine, so its repair "
                           "cannot resume it; the finding stays sealed" % record["session"])
    model = (record.get("reader") or {}).get("model") or reader_model()
    env = dict(os.environ, RM_INLINE_READER_REPAIR="1", CLAUDE_SESSION_ID=record["session"],
               AUGUR_JOB_NAME=beside.job_name("Fresh read repair", findings, sha))
    for var in MAKER_VARS:
        env.pop(var, None)
    import account_route            # Utils: a resume runs on the account the sealed session ran on
    env = account_route.resume_env(env, transcript)
    argv = [claude_exe(), "-p", "--resume", record["session"], "--model", launch_model(model),
            "--dangerously-skip-permissions", "--output-format", "json", *title_args("Fresh read repair", findings),
            *effort_args(model)]
    result = run_claude(runner, argv, "Claude repair (claude)", cwd=str(root), env=env, input=prompt,
                        capture_output=True, text=True, timeout=time_budget.PUBLISH_S)
    session, answer = parse_reply(result, "Claude repair (claude)")
    return beside.finish_repair(root, branch, head, record, session, gemini.contract_lines(answer))
