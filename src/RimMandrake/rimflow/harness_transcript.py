"""harness_transcript.py: read the transcript of the run that is calling, whichever harness runs it. One door,
`find(env)` and `entries(path, until)`, one small reader for each harness (Claude Code, Codex, agy). Items
RIMMANDRAKE_MAKE_PIPELINE_JOINTS_WORK_FOR_ANY_PROVIDER, RIMMANDRAKE_GIVE_THE_SET_DOWN_JUDGE_A_READER_FOR_AGY;
pages design/specs/2026-11-24-filing-gate/boundary.md, design/specs/2026-12-07-any-provider/census.md.

Why: the set-down judge read only Claude Code's transcripts and answered "could not judge: off: no CLAUDECODE" to every
Codex run (32 results in the judge log by 2026-12-07), and later answered "could not judge" to every Gemini (`agy`) run
because `agy` had no reader. Each reader returns the same thing: a list of one-line entries (a tool call `$ cmd`, its
output indented, the run's own words `»`), cut at the filing time.
"""
import glob
import json
import os
import re
import sqlite3
import urllib.parse
from datetime import datetime, timezone

CLAUDE, CODEX, AGY, UNKNOWN = "claude", "codex", "agy", "unknown"
CMD_CHARS, OUT_CHARS, SAY_CHARS = 400, 240, 300     # each entry's cut: a digest line is a pointer, not the output
SESSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z-]{7,63}$")
CODEX_WINDOW_S = 6 * 3600       # the cwd fallback takes only a rollout written in this window


def one_line(text, n):
    t = re.sub(r"\s+", " ", text or "").strip()
    return t if len(t) <= n else t[:n] + "…"


CLAUDE_MARKS = ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_EXECPATH")
CODEX_MARKS = ("CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_CI")
AGY_MARKS = ("ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_AGENT", "ANTIGRAVITY_AGENTAPI_EXE")
RUN_MARKS = ("RM_ROLE_UNIT", "RM_DETACHED_UNIT")    # a run of the pipeline, harness unknown (a lost variable)


def harness_of(env):
    """Identify the harness from the job unit or environment. An explicit rm-gemini-job- unit is agy; otherwise
    Claude Code wins over Codex and Codex over agy when marks collide. "unknown" means a pipeline run with no harness
    mark. None means a bare shell."""
    if (env.get("RM_ROLE_UNIT") or "").startswith("rm-gemini-job-"):
        return AGY
    if any(env.get(k) for k in CLAUDE_MARKS):
        return CLAUDE
    if any(env.get(k) for k in CODEX_MARKS):
        return CODEX
    if any(env.get(k) for k in AGY_MARKS):
        return AGY
    if any(env.get(k) for k in RUN_MARKS):
        return UNKNOWN
    return None


def codex_home(env):
    return env.get("CODEX_HOME") or os.path.expanduser("~/.codex")


def agy_home(env):
    return (env.get("ANTIGRAVITY_APP_DATA_DIR") or "").strip() or os.path.expanduser("~/.gemini/antigravity-cli")


def find(env):
    """-> (kind, path, why). kind is the harness (or None); path is the transcript of this process's run, or None with
    `why` naming what could not be found. Never raises."""
    kind = harness_of(env)
    if kind is None:
        return None, None, ("no harness is named in the environment "
                            "(no CLAUDECODE, no CODEX_THREAD_ID, no ANTIGRAVITY_CONVERSATION_ID)")
    try:
        if kind == UNKNOWN:      # no mark names the harness: the newest recent transcript of this folder, any kind
            hits = []
            for k, finder in ((CLAUDE, _find_claude), (CODEX, _find_codex), (AGY, _find_agy)):
                p, _ = finder(env)
                if p:
                    try:
                        hits.append((os.path.getmtime(p), k, p))
                    except OSError:
                        hits.append((0, k, p))
            if hits:
                _, k, p = max(hits)
                return k, p, ""
            return kind, None, ("no harness mark in the environment, and no recent Claude, Codex or agy transcript "
                                "of folder %s" % os.getcwd())
        finder = {CLAUDE: _find_claude, CODEX: _find_codex, AGY: _find_agy}[kind]
        return (kind,) + finder(env)
    except Exception as e:  # noqa: BLE001 - could not look: the judge cannot read the run, and says so
        return kind, None, "the transcript could not be looked for: %s: %s" % (type(e).__name__, e)


def _find_claude(env):
    import detached_helper as DH
    sid = (env.get("CLAUDE_CODE_SESSION_ID") or env.get("CLAUDE_SESSION_ID") or "").strip()
    if sid:
        p = DH.find_transcript(sid)
        return (p, "") if p else (None, "no transcript of session %s was found" % sid)
    # No session id: a helper has its own clone, so the newest recent transcript of its project folder is its run.
    import time
    hits = [h for h in glob.glob(os.path.join(DH.project_dir(os.getcwd()), "*.jsonl"))
            if time.time() - os.path.getmtime(h) <= CODEX_WINDOW_S]
    if hits:
        return max(hits, key=os.path.getmtime), ""
    return None, "the filing process names no session (no CLAUDE_CODE_SESSION_ID) and its folder holds no recent transcript"


def _find_codex(env):
    home = codex_home(env)
    tid = (env.get("CODEX_THREAD_ID") or env.get("CODEX_SESSION_ID") or "").strip()
    if tid and SESSION_RE.match(tid):
        hits = glob.glob(os.path.join(home, "sessions", "*", "*", "*", "rollout-*-%s.jsonl" % tid))
        if hits:
            return max(hits, key=os.path.getmtime), ""
    # The thread id is not in the environment (or names no rollout): the newest recent rollout of this folder.
    import time
    cwd, now, best = os.path.realpath(os.getcwd()), time.time(), None
    for p in glob.glob(os.path.join(home, "sessions", "*", "*", "*", "rollout-*.jsonl")):
        try:
            m = os.path.getmtime(p)
            if now - m > CODEX_WINDOW_S or (best and m <= best[0]):
                continue
            with open(p, encoding="utf-8", errors="replace") as f:
                meta = json.loads(f.readline())
        except (OSError, ValueError):
            continue
        if os.path.realpath(str((meta.get("payload") or {}).get("cwd") or "")) == cwd:
            best = (m, p)
    if best:
        return best[1], ""
    return None, "no Codex rollout of thread %r (or of folder %s) was found under %s" % (tid, cwd, home)


def _agy_tx_path(home, cid):
    logs = os.path.join(home, "brain", cid, ".system_generated", "logs")
    for name in ("transcript.jsonl", "transcript_full.jsonl"):
        p = os.path.join(logs, name)
        if os.path.isfile(p):
            return p
    return None


def _uri_realpath(uri):
    if not isinstance(uri, str) or not uri:
        return ""
    path = urllib.parse.unquote(urllib.parse.urlparse(uri).path) if uri.startswith("file://") else uri
    return os.path.realpath(path) if path else ""


def _find_agy(env):
    home = agy_home(env)
    cid = (env.get("ANTIGRAVITY_CONVERSATION_ID") or "").strip()
    if cid and SESSION_RE.match(cid):
        p = _agy_tx_path(home, cid)
        if p:
            return p, ""
    # No conversation id (or it names no transcript): the newest recent agy transcript of this folder via summaries db.
    import time
    cwd, now, best = os.path.realpath(os.getcwd()), time.time(), None
    dbp = os.path.join(home, "conversation_summaries.db")
    if os.path.isfile(dbp):
        try:
            con = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(dbp, safe="/"), uri=True, timeout=2.0)
            try:
                rows = con.execute("SELECT conversation_id, workspace_uris FROM conversation_summaries").fetchall()
            finally:
                con.close()
        except (sqlite3.Error, OSError):
            rows = ()
        for conv_id, raw_uris in rows:
            if not isinstance(conv_id, str) or not SESSION_RE.match(conv_id):
                continue
            try:
                uris = json.loads(raw_uris) if raw_uris else []
            except ValueError:
                continue
            if not isinstance(uris, list) or not any(_uri_realpath(u) == cwd for u in uris):
                continue
            p = _agy_tx_path(home, conv_id)
            if not p:
                continue
            try:
                m = os.path.getmtime(p)
            except OSError:
                continue
            if now - m <= CODEX_WINDOW_S and (best is None or m > best[0]):
                best = (m, p)
    if best:
        return best[1], ""
    return None, "no agy transcript of conversation %r (or of folder %s) was found under %s" % (cid, cwd, home)


def entries(path, until=None):
    """-> the one-line entries of the run in `path` up to `until` (an ISO time). The format is read from the file's own
    first record, not from the caller's guess. Raises OSError when the file cannot be read."""
    with open(path, encoding="utf-8", errors="replace") as f:
        first = f.readline()
    try:
        head = json.loads(first)
    except ValueError:
        head = {}
    if isinstance(head, dict) and head.get("type") == "session_meta":
        return _codex_entries(path, until)
    if isinstance(head, dict) and "step_index" in head and "created_at" in head:
        return _agy_entries(path, until)
    return _claude_entries(path, until)


def _text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(str(c.get("text") or "") for c in content if isinstance(c, dict))
    return ""


def _claude_call(c):
    name, inp = c.get("name") or "?", c.get("input") or {}
    if name == "Bash":
        return "$ " + one_line(str(inp.get("command") or ""), CMD_CHARS)
    for k in ("file_path", "path", "pattern", "description", "query", "url"):
        if inp.get(k):
            return "%s %s" % (name, one_line(str(inp[k]), CMD_CHARS))
    return "%s %s" % (name, one_line(json.dumps(inp)[:CMD_CHARS], CMD_CHARS))


def _lines(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if isinstance(ev, dict):
                yield ev


def _iso_time(stamp):
    when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def _after_filing(ev, cutoff):
    stamp = ev.get("timestamp") or ev.get("created_at")
    if cutoff is None or not isinstance(stamp, str):
        return False
    try:
        return _iso_time(stamp) > cutoff
    except ValueError:
        return False


def _claude_entries(path, until):
    cutoff = _iso_time(until) if until else None
    out = []
    for ev in _lines(path):
        if ev.get("isSidechain") or ev.get("type") not in ("assistant", "user"):
            continue
        if _after_filing(ev, cutoff):
            break
        content = (ev.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for c in content:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use":
                out.append(_claude_call(c))
            elif c.get("type") == "tool_result":
                o = one_line(_text_of(c.get("content")), OUT_CHARS)
                if o:
                    out.append("  " + o)
            elif c.get("type") == "text" and ev.get("type") == "assistant":
                out.append("» " + one_line(c.get("text"), SAY_CHARS))
    return out


_CMD = re.compile(r'\bcmd\s*:\s*("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|`[^`]*`)')


def _codex_call(p):
    """A Codex act is a JavaScript cell (`exec`, with `tools.exec_command({cmd: "..."})` inside) or a plain function."""
    name = p.get("name") or "?"
    raw = p.get("input") if p.get("type") == "custom_tool_call" else p.get("arguments")
    raw = raw if isinstance(raw, str) else json.dumps(raw)
    cmds = []
    for m in _CMD.finditer(raw):
        s = m.group(1)
        try:
            cmds.append(json.loads(s) if s[0] == '"' else s[1:-1])
        except ValueError:
            cmds.append(s[1:-1])
    if cmds:
        return "$ " + one_line(" ; ".join(cmds), CMD_CHARS)
    return "%s %s" % (name, one_line(raw, CMD_CHARS))


def _codex_output(p):
    o = p.get("output")
    if isinstance(o, list):        # [{"type": "input_text", "text": "Script completed..."}, {"text": the output}]
        parts = [str(c.get("text") or "") for c in o if isinstance(c, dict)]
        o = parts[-1] if parts else ""
    return one_line(str(o or ""), OUT_CHARS)


def _codex_entries(path, until):
    cutoff = _iso_time(until) if until else None
    out = []
    for ev in _lines(path):
        if _after_filing(ev, cutoff):
            break
        if ev.get("type") != "response_item":
            continue
        p = ev.get("payload") or {}
        t = p.get("type")
        if t in ("custom_tool_call", "function_call"):
            out.append(_codex_call(p))
        elif t in ("custom_tool_call_output", "function_call_output"):
            o = _codex_output(p)
            if o:
                out.append("  " + o)
        elif t == "message" and p.get("role") == "assistant":
            say = one_line(_text_of(p.get("content")), SAY_CHARS)
            if say:
                out.append("» " + say)
    return out


_AGY_HDR = re.compile(r"^(?:(?:Created|Completed) At:[^\n]*\r?\n)+")
_AGY_PREVIEW = "Here is a preview with the middle of the output truncated:"
_AGY_ARG_KEYS = ("Path", "path", "file_path", "Query", "query", "Url", "url",
                 "Pattern", "pattern", "Description", "description", "TaskId", "Action", "Role", "Prompt")


def _agy_arg(args, key):
    v = args.get(key)
    if v is None:
        return ""
    if isinstance(v, str):
        try:
            parsed = json.loads(v)
            if isinstance(parsed, str):
                return parsed
        except ValueError:
            pass
        return v
    return str(v)


def _agy_call(tc):
    name = tc.get("name") or "?"
    args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
    if name == "run_command" or "CommandLine" in args:
        cmd = _agy_arg(args, "CommandLine") or _agy_arg(args, "command")
        return "$ " + one_line(cmd, CMD_CHARS)
    for k in _AGY_ARG_KEYS:
        val = _agy_arg(args, k)
        if val:
            return "%s %s" % (name, one_line(val, CMD_CHARS))
    return "%s %s" % (name, one_line(json.dumps(args)[:CMD_CHARS], CMD_CHARS))


def _agy_output(ev):
    raw = _AGY_HDR.sub("", str(ev.get("content") or ""))
    if _AGY_PREVIEW in raw:
        raw = raw.split(_AGY_PREVIEW, 1)[1]
    if not raw.strip() and ev.get("error"):
        raw = str(ev.get("error"))
    return one_line(raw, OUT_CHARS)


def _agy_entries(path, until):
    cutoff = _iso_time(until) if until else None
    out = []
    for ev in _lines(path):
        if _after_filing(ev, cutoff):
            break
        t = ev.get("type")
        if t == "PLANNER_RESPONSE":
            say = one_line(ev.get("content"), SAY_CHARS)
            if say:
                out.append("» " + say)
            for tc in ev.get("tool_calls") or ():
                if isinstance(tc, dict):
                    out.append(_agy_call(tc))
        elif t == "GENERIC":
            o = _agy_output(ev)
            if o:
                out.append("  " + o)
    return out
