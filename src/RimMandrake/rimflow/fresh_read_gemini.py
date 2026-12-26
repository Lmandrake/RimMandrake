"""The Gemini (agy) reader of a fix: an equal of the Codex reader of fresh_read_beside.py.

Page: design/specs/2026-12-01-fresh-read-beside-run/boundary.md (§Provider). Item
RIMMANDRAKE_EXTEND_FRESH_READER_TO_GEMINI_EQUAL_TO_CODEX. The packet, the sealed record, the repair prompt, the maker
stamp and the flag checks are the ones of fresh_read_beside.py; this module only runs agy.

    read_with_gemini(store, packet)          -> (conversation id, verdict dict): one blind turn, in an empty room
    repair_with_gemini(root, store, records) -> Withdrawn | Repaired: the same conversation, with tools, in the clone

Where agy runs: on the machine that the router names when that is the other one of Archmagi and Guardian (`carried_host`;
the sealed record names it, so the repair resumes the conversation there); else here when `agy` is installed here
(`local_agy`), else on the host that holds it, over ssh
(`agy_host`: RM_FRESH_READER_AGY_HOST, else the Archmagi target of live_line.HOSTS). The remote read sends the packet
on stdin into a throwaway room. The repair edits a clone: where agy is local it works in the caller's clone and publishes;
otherwise it works in a throwaway checkout of the sealed sha on the agy host and hands the repair back as a patch,
which the caller applies and publishes under the reader's conversation id (`patch_back`).
"""
import contextlib
import functools
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

import fresh_read_beside as beside
import job_title as JT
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


from agy_transport import (PROMPT_FILE, agy_args, command_env, local_agy, prompt_file_instruction, prompt_fits,
                           remote_command_env)
# A resumed agy conversation runs its commands in the directory where it began, and fails when that directory is gone
# (measured on Archmagi 2026-12-19: "Command failed to run: /tmp/rmtest-A: no such directory" until the path existed
# again; a repair of 9f98120f9d82 ended so, RIMMANDRAKE_FIX_GEMINI_REPAIR_RESUME_LOST_ITS_ROOM). So the read's room has
# a path the repair can make again: it is named by the sealed packet's digest (the record's packet_sha256).
ROOM_BASE = "/tmp"                                   # on the agy host, for the read and the repair over ssh
# Guardian's /tmp is on its slow hard disk, and a repair checks a whole tree out in its room (skills/using-stevedesktop).
# rm-scratch-reap clears this folder.
GUARDIAN_ROOM_BASE = "/home/mandrake/rmbig/scratch"


def room_path(base, packet_digest):
    """-> the read room of the packet with this digest under `base`; the repair makes the same path again."""
    return "%s/rm-gemini-room-%s" % (str(base).rstrip("/"), packet_digest[:32])
# The caller's run and session variables a repair drops, so the reader is stamped as its own maker.
CALLER_VARS = ("RM_ROLE_UNIT", "RM_DETACHED_UNIT", "RM_WORK_BUNDLE", "CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID",
               "CODEX_SESSION_ID", "CODEX_THREAD_ID")

def agy_host():
    """-> the ssh target of the host that holds agy: RM_FRESH_READER_AGY_HOST, else live_line.HOSTS' Archmagi."""
    named = (os.environ.get("RM_FRESH_READER_AGY_HOST") or "").strip()
    if named:
        return named
    import live_line
    return live_line.HOSTS["archmagi"][1]


def carried_host(machine):
    """-> the ssh target of `machine` when it is the other one of Archmagi and Guardian, else None (the call runs here, or
    on agy_host: a route on the Work Desktop, an unknown name and no name)."""
    import machine_route as MR
    name = MR.canonical_machine(machine) if machine else None
    return MR.PROBE_TARGET[name] if name in MR.PROBE_TARGET and name != MR.this_machine() else None


def room_base(host):
    """-> the folder of the rooms on the ssh target `host`."""
    import machine_route as MR
    return GUARDIAN_ROOM_BASE if host == MR.PROBE_TARGET[MR.STEVE] else ROOM_BASE



def contract_lines(answer):
    """agy's `response` holds the text of the whole turn, narration between its tool calls included (the Codex reader's
    answer is its last message only). The repair's contract lines are a full sha and `WITHDRAWN <path>: <why>`: keep
    those; with none, the answer stands whole, so a refusal or a block is read as the reader wrote it."""
    keep = [ln.strip() for ln in (answer or "").splitlines() if re.fullmatch(r"[0-9a-f]{40}", ln.strip())
            or ln.strip().startswith("WITHDRAWN")]
    return "\n".join(keep) if keep else (answer or "")


def parse_reply(result, who="Gemini reader (agy)"):
    from agy_transport import parse_reply as parse
    return parse(result, who, error_cls=CouldNotLook)


def verdict_of(text, who="the Gemini reader"):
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
    raise CouldNotLook("%s's answer is no JSON verdict: %s" % (who, text[:200]))  # cut-ok: error preview


def run_agy(runner, argv, who, **kw):
    """Run one agy (or ssh) call; a hang past its guard or a missing program is COULD NOT LOOK with its cause."""
    try:
        return runner(argv, **kw)
    except subprocess.TimeoutExpired as error:
        raise CouldNotLook("%s did not answer within %s s" % (who, error.timeout)) from error
    except OSError as error:
        raise CouldNotLook("%s could not start: %s" % (who, error)) from error


@contextlib.contextmanager
def _room(path):
    """An empty room at `path` (a blind read must find nothing in it), removed when the block ends."""
    import shutil
    shutil.rmtree(path, ignore_errors=True)
    os.makedirs(path, mode=0o700)
    try:
        yield str(path)
    finally:
        shutil.rmtree(path, ignore_errors=True)


def read_with_gemini(store, packet, *, brief=None, name=None, model=None, runner=subprocess.run, machine=None):
    """One blind turn on Gemini. The prompt is the reader brief and one rule; the packet is the one file of an empty
    room (an agy argument cannot hold a packet of a megabyte, and agy reads no prompt from stdin). `machine`: the router's
    machine for the read (carried_host)."""
    model = model or reader_model()
    titled = functools.partial(JT.titled, intention=beside.READ_TITLE, detail=JT.files_detail(packet.get("requested") or ()))
    prompt = titled((brief or beside.BRIEF) + "\n" + READ_RULE)
    if prompt_fits(prompt):
        body = json.dumps(packet)
    else:
        # Keep the blind room to one file even when the brief cannot ride in argv.
        body = json.dumps({"brief": prompt, "packet": packet})
        prompt = titled(f"Read {PACKET_FILE} whole and nothing else. Its brief field contains your complete instructions. "
                        "Follow those instructions using the packet field as the blind packet.")
    env = judge.clean_env()
    env["AUGUR_JOB_NAME"] = name or "Fresh reader: Gemini call"
    carried = carried_host(machine)
    exe = None if carried else local_agy()
    digest = beside.digest(packet)
    if exe:
        store.mkdir(mode=0o700, parents=True, exist_ok=True)
        with _room(room_path(store, digest)) as room:
            Path(room, PACKET_FILE).write_text(body, encoding="utf-8")
            result = run_agy(runner, [exe, *agy_args(prompt, model)], "Gemini reader (agy)", cwd=room, env=command_env(env),
                             stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=time_budget.JUDGE_S)
    else:
        host = carried or agy_host()
        if not host:
            raise CouldNotLook("no agy here and no host that holds it (set RM_FRESH_READER_AGY_HOST to its ssh target)")
        # the room starts empty (a blind read), and goes when the read ends
        script = ('d=%s; rm -rf "$d" && mkdir -m 700 "$d" || exit 97; trap \'rm -rf "$d"\' EXIT; cd "$d" && cat > %s && '
                  'PATH="$HOME/.local/bin:$PATH" %s agy %s' % (shlex.quote(room_path(room_base(host), digest)), PACKET_FILE,
                                                            remote_command_env(agy_clone()),
                                                            " ".join(shlex.quote(a) for a in agy_args(prompt, model))))
        result = run_agy(runner, ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", host, script],
                         "Gemini reader (agy over ssh to %s)" % host, input=body, capture_output=True, text=True,
                         timeout=time_budget.JUDGE_S)
        if result.returncode == 255:
            raise CouldNotLook("ssh to the agy host %s failed: %s" % (host, (result.stderr or "").strip()))
    session, answer = parse_reply(result)
    return session, verdict_of(answer)


PATCH_LAND = ("""This checkout is a throwaway copy of the fix. Do not run ./publish and do not commit: leave the repair, its tests and its
flags (code_review_status.py flag) as changes of this checkout; the caller lands them as your repair. Do not start or file
another reader. In the lines below, `the full published sha` means the word PATCHED.""",
              "Return the word PATCHED after tests pass, with no other words than the lines below.")
REMOTE_REPAIR = r"""d=%(room)s; rm -rf "$d"; mkdir -m 700 "$d" || exit 97; trap 'rm -rf "$d"' EXIT
mkdir "$d/tmp" && export TMPDIR="$d/tmp" || exit 97
src=%(src)s; url=$(git -C "$src" remote get-url origin) || exit 98
key=$(git -C "$src" config core.sshCommand)
git clone -q --shared --no-checkout "$src" "$d/r" && cd "$d/r" && git remote set-url origin "$url" \
  && { [ -z "$key" ] || git config core.sshCommand "$key"; } && git fetch -q origin main && git checkout -q %(sha)s || exit 99
%(spill)sPATH="$HOME/.local/bin:$PATH" %(env)s agy %(args)s > "$d/reply.json" 2> "$d/err.txt"; rc=$?
git add -A >/dev/null 2>&1
printf '\n===REPLY===\n'; cat "$d/reply.json"; printf '\n===ERR===\n'; cat "$d/err.txt"; printf '\n===RC %%s===\n===PATCH===\n' "$rc"
git diff --cached --binary %(sha)s
"""


def agy_clone():
    """-> the path of a clone on the agy host to copy the sealed sha from: RM_FRESH_READER_AGY_CLONE, else the repo root
    of the Gemini door's script (gemini_worker.DEFAULT_DOOR_CMD names it)."""
    named = (os.environ.get("RM_FRESH_READER_AGY_CLONE") or "").strip()
    if named:
        return named
    import gemini_worker as GW
    return str(Path(GW.DEFAULT_DOOR_CMD[-1]).parents[3])


def split_remote(text):
    """-> (reply json text, stderr text, rc, patch text) of the output of REMOTE_REPAIR; CouldNotLook when a part is missing."""
    m_reply = re.search(r"(?m)^===REPLY===$", text)
    m_err = re.search(r"(?m)^===ERR===$", text[m_reply.end():]) if m_reply else None
    err_start = m_reply.end() + m_err.start() if m_err else -1
    err_end = m_reply.end() + m_err.end() if m_err else -1
    m_rc = re.search(r"(?m)^===RC ([^\n=]+)===\n===PATCH===$", text[err_end:]) if m_err else None
    if not (m_reply and m_err and m_rc):
        raise CouldNotLook("the Gemini repair on the agy host printed no reply and patch: " + text[-300:].strip())  # cut-ok: error tail
    rc_start = err_end + m_rc.start()
    patch_start = err_end + m_rc.end()
    return (text[m_reply.end():err_start].strip("\n"), text[err_end:rc_start].strip("\n"),
            m_rc.group(1).strip(), text[patch_start:].lstrip("\n"))


def patch_paths(patch, root, runner=subprocess.run):
    """-> the repo-relative paths touched by `patch`, from `git apply --numstat -z -` (never the caller's own dirty files)."""
    paths = []
    for extra in ([], ["-R"]):
        stat = run_agy(runner, ["git", "apply", *extra, "--numstat", "-z", "-"], "git apply --numstat",
                       cwd=str(root), input=patch, capture_output=True, text=True, timeout=time_budget.CALL_S)
        if stat.returncode:
            raise CouldNotLook("the Gemini reader's patch could not be read in %s: %s"
                               % (root, (stat.stderr or "").strip()))
        for tok in stat.stdout.split("\0"):
            parts = tok.split("\t", 2)
            if len(parts) == 3 and parts[2]:
                paths.append(parts[2])
    return list(dict.fromkeys(paths))


def _git_run(runner, root, args, who):
    return run_agy(runner, ["git", *args], who, cwd=str(root), capture_output=True, text=True,
                   timeout=time_budget.CALL_S)


def restore_paths(root, paths, runner=subprocess.run):
    """Put `paths` back to HEAD in index and tree (a path HEAD lacks is removed): the undo of a 3-way landing, which a
    reverse apply cannot undo. Only called on paths that were clean before the landing, so no caller work is lost."""
    _git_run(runner, root, ["reset", "-q", "--", *paths], "git reset of the Gemini repair")
    for rel in paths:
        if _git_run(runner, root, ["cat-file", "-e", "HEAD:" + rel], "git cat-file").returncode == 0:
            _git_run(runner, root, ["checkout", "-q", "--", rel], "git checkout of the Gemini repair")
        else:
            with contextlib.suppress(FileNotFoundError):
                (Path(root) / rel).unlink()


def apply_patch(root, patch, paths, runner=subprocess.run):
    """Apply the reader's patch in the caller's clone. -> True when it went in by a 3-way merge. The patch is cut at the
    sealed sha and main has moved on since (LIVE 2026-12-09: 7 flags appended to the union file UNSEATED.jsonl made the
    plain apply fail), so a failed plain apply is tried again 3-way, which honours merge=union; that try runs only when
    the patch's paths are clean here, so a conflict is undone by `restore_paths` without touching caller work."""
    apply = run_agy(runner, ["git", "apply", "--binary", "--whitespace=nowarn", "-"], "git apply of the Gemini repair",
                    cwd=str(root), input=patch, capture_output=True, text=True, timeout=time_budget.CALL_S)
    if not apply.returncode:
        return False
    plain = (apply.stderr or "").strip()
    dirty = _git_run(runner, root, ["status", "--porcelain", "--", *paths], "git status").stdout.strip()
    if dirty:
        raise CouldNotLook("the Gemini reader's patch does not apply in %s: %s (no 3-way try: the clone has edits on "
                           "its paths: %s)" % (root, plain, dirty.replace("\n", "; ")))
    merged = run_agy(runner, ["git", "apply", "--3way", "--binary", "--whitespace=nowarn", "-"],
                     "git apply --3way of the Gemini repair", cwd=str(root), input=patch, capture_output=True,
                     text=True, timeout=time_budget.CALL_S)
    if merged.returncode:
        restore_paths(root, paths, runner=runner)
        raise CouldNotLook("the Gemini reader's patch does not apply in %s: %s; 3-way: %s"
                           % (root, plain, (merged.stderr or "").strip()))
    return True


def land_patch(root, patch, session, msg, runner=subprocess.run):
    """Apply the reader's patch in the caller's clone and ./publish it as the reader. -> the published sha."""
    paths = patch_paths(patch, root, runner=runner)
    if not paths:
        raise CouldNotLook("the Gemini reader's patch changed no file")
    three_way = apply_patch(root, patch, paths, runner=runner)
    env = dict(os.environ, RM_INLINE_READER_REPAIR="1", ANTIGRAVITY_CONVERSATION_ID=session)
    for var in CALLER_VARS:
        env.pop(var, None)
    try:
        done = run_agy(runner, ["./publish", "-m", msg, *paths], "./publish of the Gemini repair", cwd=str(root),
                       env=env, capture_output=True, text=True, timeout=time_budget.PUBLISH_S)
        printed = re.findall(r"PUBLISHED\s+([0-9a-f]{40})", (done.stdout or "") + (done.stderr or ""))
        if done.returncode or not printed:
            raise CouldNotLook("./publish of the Gemini repair did not land: %s"
                               % ((done.stderr or done.stdout or "")[-400:].strip()))  # cut-ok: error tail
    except BaseException:
        try:
            if three_way:
                restore_paths(root, paths, runner=runner)
            else:
                runner(["git", "apply", "-R", "--binary", "--whitespace=nowarn", "-"], cwd=str(root), input=patch,
                       capture_output=True, text=True, timeout=time_budget.CALL_S)
        except (OSError, subprocess.TimeoutExpired, CouldNotLook):
            pass
        raise
    return printed[-1]


def patch_back(root, store, record, findings, sha, stops, runner=subprocess.run):
    """The repair of a read that ran on another machine: agy resumes the sealed conversation in a throwaway checkout of `sha` on the
    agy host; its patch comes back, and the caller applies and publishes it as the reader. -> (session, answer): the
    answer is the published sha (and any `WITHDRAWN <path>:` lines), as the Codex repair's answer is."""
    host = carried_host((record.get("reader") or {}).get("machine")) or agy_host()
    if not host:
        raise CouldNotLook("no agy here and no host that holds it (set RM_FRESH_READER_AGY_HOST to its ssh target)")
    model = (record.get("reader") or {}).get("model") or reader_model()
    # the conversation's commands run in the read's room: make it again and check the sealed sha out inside it. A record
    # with no packet digest (none is known) gets a new room, as before, and its commands cannot run.
    room = room_path(room_base(host), record["packet_sha256"]) if record.get("packet_sha256") else None
    prompt = beside.repair_prompt(room + "/r" if room else root, sha, findings, stops, land=PATCH_LAND)
    spill = ""
    stdin = {}
    if not prompt_fits(prompt):
        spill = 'cat > "$d/%s" || exit 97\n' % PROMPT_FILE
        stdin["input"] = prompt
        prompt = prompt_file_instruction(room + "/" + PROMPT_FILE if room else "../" + PROMPT_FILE, prompt)
    args = " ".join(shlex.quote(a) for a in agy_args(prompt, model, resume=record["session"]))
    script = REMOTE_REPAIR % {"src": shlex.quote(agy_clone()), "sha": shlex.quote(sha), "args": args, "spill": spill,
                              "env": remote_command_env(agy_clone()),
                              "room": shlex.quote(room) if room else "$(mktemp -d)"}
    result = run_agy(runner, ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", host, script],
                     "Gemini repair (agy over ssh to %s)" % host, capture_output=True, text=True,
                     timeout=time_budget.PUBLISH_S, **stdin)
    if result.returncode:
        raise CouldNotLook("Gemini repair (agy over ssh to %s) exited %s: %s" % (
            host, result.returncode, (result.stderr or "").strip() or "no output"))
    reply, err, rc, patch = split_remote(result.stdout or "")
    session, raw_answer = parse_reply(subprocess.CompletedProcess([], int(rc) if rc.isdigit() else 1, reply, err),
                                      "Gemini repair (agy on %s)" % host)
    answer = contract_lines(raw_answer)
    patched = any(ln.strip() == "PATCHED" for ln in (raw_answer or "").splitlines())
    if not patch.strip() or not patched:
        return session, answer              # nothing to land: the reader withdrew its findings, or said why not
    sha_landed = land_patch(root, patch, session, "fresh read repair of %s by the Gemini reader" % sha[:12], runner=runner)
    rest = [ln for ln in answer.splitlines() if ln.strip().startswith("WITHDRAWN")]
    return session, "\n".join([sha_landed, *rest])


def repair_with_gemini(root, store, records, hand=None, runner=subprocess.run):
    """Continue the sealed reader conversation with tools. With agy local, in the caller's clone, which the reader
    publishes from; with none, or when the read ran on the other machine (the record's `machine`), on that host in a
    throwaway checkout, its patch landed by the caller (`patch_back`).
    The repair prompt, the stamp check and the flag checks are those of the Codex repair (beside.repair_prompt,
    beside.finish_repair)."""
    record, = records
    findings = beside.repair_findings(record)
    sha = record["commit"]
    stops = beside.check_stops(findings, hand=hand)
    exe = None if carried_host((record.get("reader") or {}).get("machine")) else local_agy()
    branch, head = beside.git(root, "rev-parse", "--abbrev-ref", "HEAD"), beside.git(root, "rev-parse", "HEAD")
    if not exe:
        session, answer = patch_back(root, store, record, findings, sha, stops, runner=runner)
        return beside.finish_repair(root, branch, head, record, session, answer)
    prompt = beside.repair_prompt(root, sha, findings, stops)
    model = (record.get("reader") or {}).get("model") or reader_model()
    env = dict(os.environ, RM_INLINE_READER_REPAIR="1", ANTIGRAVITY_CONVERSATION_ID=record["session"],
               AUGUR_JOB_NAME=beside.job_name("Fresh read repair", findings, sha))
    for var in CALLER_VARS:
        env.pop(var, None)
    room = room_path(store, record["packet_sha256"]) if record.get("packet_sha256") else None
    with tempfile.TemporaryDirectory(prefix="gemini-repair-") as folder, \
            (_room(room) if room else contextlib.nullcontext()):   # the conversation's commands run in the read's room
        result = run_agy(runner, [exe, *agy_args(prompt, model, resume=record["session"], folder=folder)],
                         "Gemini repair (agy)", cwd=str(root), env=command_env(env),
                         stdin=subprocess.DEVNULL,
                         capture_output=True, text=True, timeout=time_budget.PUBLISH_S)
    session, answer = parse_reply(result, "Gemini repair (agy)")
    return beside.finish_repair(root, branch, head, record, session, contract_lines(answer))
