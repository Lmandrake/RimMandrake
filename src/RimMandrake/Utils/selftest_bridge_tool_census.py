"""selftest_bridge_tool_census.py - each bridge session row counts its calls per tool, and the census reads them.

Bridge code review 2026-12-13, fable/REPORT.md candidate 1 (RIMMANDRAKE_COUNT_CALLS_PER_TOOL_SESSION_LOG_KEEPS_TOTALS_ONLY):
the session row carried one total, so no record said which tools anyone calls by hand, and a tool with no Python caller
could not be told from a tool nobody uses. The promises tested here:
  - a closed session's row carries {"tools": {tool: calls}} that sums to its "calls";
  - a session the process never closed still writes its row at exit, marked "unclosed";
  - bridge_tool_census lists the companion tools with zero calls since a date, from the rows that carry counts, and
    says PARTIAL (exit 2) when a row since then carries no per-tool counts, and UNMEASURED (exit 2) when none does.
Offline: no socket (RimBridge._request is replaced), temporary logs.
"""
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp(prefix="st_tool_census_")
SESS = os.path.join(tmp, "bridge_sessions.jsonl")
os.environ["RIMBRIDGE_SESSION_LOG"] = SESS
os.environ["RIMBRIDGE_EVIDENCE_LOG"] = os.path.join(tmp, "bridge_calls.jsonl")
os.environ["RIMFLOW_DRIVER_LOCK"] = os.path.join(tmp, "no_driver_lock.json")
os.environ["RM_BRIDGE_SPLIT"] = "0"
sys.path.insert(0, HERE)
import rimbridge_client as C  # noqa: E402

bad = []


def case(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  " + str(detail)[:300]))
    if not ok:
        bad.append(name)


def rows():
    try:
        with open(SESS, encoding="utf-8") as fh:
            return [json.loads(l) for l in fh if l.strip()]
    except OSError:
        return []


def fake():
    b = C.RimBridge(token="t")
    b._request = lambda method, params=None: {"content": [{"type": "text", "text": "{\"success\": true}"}]}
    begin = getattr(b, "_session_begin", None)
    if begin is None:
        b._session_started = __import__("time").time()
    else:
        begin()
    return b


# a closed session counts per tool
b = fake()
for t in ("jawa/map_info", "jawa/map_info", "rimworld/get_game_info"):
    b.call(t, check=False)
b.close()
r = rows()[-1] if rows() else {}
case("a closed session's row counts each tool", r.get("tools") == {"jawa/map_info": 2, "rimworld/get_game_info": 1}, r)
case("the per-tool counts sum to the total", sum((r.get("tools") or {}).values()) == r.get("calls"), r)

# a session the process never closed still writes its row at exit
child = """
import os, sys, time
sys.path.insert(0, %r)
import rimbridge_client as C
b = C.RimBridge(token="t")
b._request = lambda method, params=None: {"success": True}
begin = getattr(b, "_session_begin", None)
(begin() if begin else setattr(b, "_session_started", time.time()))
b.call("jawa/map_info", check=False)
""" % HERE
n0 = len(rows())
p = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True, timeout=120, env=os.environ)
new = rows()[n0:]
import scene_telemetry as ST  # noqa: E402
case("an unclosed session writes its row at exit, marked unclosed",
     len(new) == 1 and new[0].get("unclosed") is True and {t: n for t, n in (new[0].get("tools") or {}).items()
                                                             if t != ST.MODS_TOOL} == {"jawa/map_info": 1},     # scene telemetry reads the mod list once a run
     (p.returncode, new and new[0].get("tools"), p.stderr[-300:], new))

# the census
try:
    import bridge_tool_census as T
except ImportError as e:
    case("bridge_tool_census imports", False, e)
    T = None
if T is not None:
    log = os.path.join(tmp, "census.jsonl")
    catalog = {"jawa/a": set(), "jawa/b": set(), "jawa/c": set()}

    def write(rs):
        with open(log, "w", encoding="utf-8") as fh:
            fh.write("\n".join(json.dumps(x) for x in rs) + "\n")

    def run(since, logs):
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["--since", since] + sum((["--log", x] for x in logs), []), catalog=catalog)
        return code, out.getvalue()

    old = {"started": "2026-12-01T00:00:00Z", "finished": "2026-12-01T00:01:00Z", "calls": 5, "client": "x"}
    new1 = {"started": "2026-12-15T00:00:00Z", "finished": "2026-12-15T00:01:00Z", "calls": 3, "client": "x",
            "tools": {"jawa/a": 2, "rimworld/ping": 1}}
    write([old, dict(old, calls=1, tools={"jawa/b": 1}), new1])
    code, out = run("2026-12-14", [log])
    zero = [l.strip() for l in out.split("zero calls")[-1].splitlines()[1:] if l.startswith("  ")]
    case("census lists exactly the tools with zero calls, exit 0", code == 0 and zero == ["jawa/b", "jawa/c"], (code, out))
    write([old, dict(old, started="2026-12-16T00:00:00Z", finished="2026-12-16T00:01:00Z"), new1])
    code, out = run("2026-12-14", [log])
    case("a row since the date with no per-tool counts reads PARTIAL, exit 2", code == 2 and "PARTIAL" in out, (code, out))
    write([old])
    code, out = run("2026-12-14", [log])
    case("no row with per-tool counts reads UNMEASURED, exit 2", code == 2 and "UNMEASURED" in out, (code, out))
    code, out = run("2026-12-14", [os.path.join(tmp, "no_such.jsonl")])
    case("an unreadable log reads COULD NOT READ, exit 2", code == 2 and "COULD NOT READ" in out, (code, out))

    write([new1])
    code, out = run("2026-12-14", [log, os.path.join(tmp, "no_such.jsonl")])
    case("an unreadable log alongside a counted log reads PARTIAL, exit 2",
         code == 2 and "COULD NOT READ" in out and "PARTIAL" in out, (code, out))

    out = io.StringIO()
    with patch.object(C, "SESSION_LOG", log), patch.object(T, "companion_tools", return_value=catalog), \
         patch.object(T.subprocess, "run", side_effect=subprocess.TimeoutExpired("agent_storage.py", 60)), \
         redirect_stdout(out):
        code = T.main(["--since", "2026-12-14"])
    case("fallback log discovery timeout alongside a counted log reads PARTIAL, exit 2",
         code == 2 and "1 with per-tool counts" in out.getvalue() and "COULD NOT READ" in out.getvalue()
         and "PARTIAL" in out.getvalue(), (code, out.getvalue()))

    # a box's own logs: the data root of this process, and the agent-storage fallback that rmpaths takes when a process
    # runs with RM_DATA_ROOT unset (SteveDesktop, 2026-12-14: rows under both D:\RimTest\data and D:\ClaudeWork\rimmandrake)
    fallback = os.path.join(tmp, "storage", "rimmandrake")
    os.makedirs(os.path.join(fallback, "scratch"))
    open(os.path.join(fallback, "scratch", "bridge_sessions.jsonl"), "w").close()
    import types
    real_run = T.subprocess.run
    T.subprocess.run = lambda *a, **k: types.SimpleNamespace(returncode=0, stdout=fallback + "\n", stderr="")
    try:
        logs, discovery_error = T.own_logs()
    finally:
        T.subprocess.run = real_run
    case("own logs: this process's session log and the agent-storage fallback's",
         discovery_error is None and logs == [SESS, os.path.join(fallback, "scratch", "bridge_sessions.jsonl")],
         (logs, discovery_error))

# the size bound of the session log (RIMMANDRAKE_GIVE_THE_BRIDGE_CLIENT_S_SESSION_LOG_A_SIZE)
blog = os.path.join(tmp, "bounded.jsonl")
with patch.object(C, "SESSION_LOG", blog), patch.object(C, "SESSION_MAX_BYTES", 600, create=True):
    for i in range(12):
        C._log_session(1.0 * i + 1, i, "x", {"jawa/a": 1})
    sizes = [os.path.getsize(x) for x in (blog, blog + ".1") if os.path.exists(x)]
    case("the session log is bounded: past the limit it moves to .1", len(sizes) == 2 and max(sizes) < 900, sizes)
    with open(blog, encoding="utf-8") as fh:
        last = [json.loads(l) for l in fh][-1]
    case("the newest session row is in the live file", last["calls"] == 11, last)
    with patch.object(C, "SESSION_LOG", tmp):          # a folder: no row can be written
        try:
            C._log_session(1.0, 1, "x")
            case("a session log that cannot be written never raises", True)
        except Exception as e:  # noqa: BLE001
            case("a session log that cannot be written never raises", False, e)

if T is not None:
    catalog = {"jawa/a": set(), "jawa/b": set(), "jawa/c": set()}

    def row_at(day, tool):
        return json.dumps({"started": day + "T00:00:00Z", "finished": day + "T00:01:00Z", "calls": 1, "tools": {tool: 1}})

    part = os.path.join(tmp, "parts.jsonl")
    with open(part + ".1", "w", encoding="utf-8") as fh:
        fh.write(row_at("2026-12-15", "jawa/a") + "\n")
    with open(part, "w", encoding="utf-8") as fh:
        fh.write(row_at("2026-12-20", "jawa/b") + "\n")

    def census(*args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["--since", "2026-12-14"] + list(args), catalog=catalog)
        text = out.getvalue()
        return code, [l.strip() for l in text.split("zero calls")[-1].splitlines()[1:] if l.startswith("  ")], text

    fake_bin = os.path.join(tmp, "bin")
    os.makedirs(fake_bin)
    with open(os.path.join(fake_bin, "ssh"), "w") as fh:          # "ssh ... host command" runs the command here
        fh.write('#!/bin/sh\nfor last; do :; done\nexec sh -c "$last"\n')
    os.chmod(os.path.join(fake_bin, "ssh"), 0o755)
    for way, args in (("local", ["--log", part]), ("over ssh", ["--remote", "box=" + part])):
        with patch.dict(os.environ, PATH=fake_bin + os.pathsep + os.environ["PATH"]):
            if os.path.exists(part + ".trimmed"):
                os.remove(part + ".trimmed")
            code, zero, text = census(*args)
            case("census reads .1 and the live file, %s" % way, code == 0 and zero == ["jawa/c"], (code, text))
            with open(part + ".trimmed", "w") as fh:
                fh.write("2026-12-13T00:00:00Z\n")
            code, zero, text = census(*args)
            case("rows dropped before --since keep the census COMPLETE, %s" % way, code == 0, (code, text))
            with open(part + ".trimmed", "w") as fh:
                fh.write("2026-12-14T12:00:00Z\n")
            code, zero, text = census(*args)
            case("rows dropped since --since read PARTIAL, exit 2, %s" % way,
                 code == 2 and "PARTIAL" in text and "2026-12-14T12:00:00Z" in text, (code, text))

print("selftest_bridge_tool_census: %s" % ("PASS" if not bad else "FAIL"))
sys.exit(1 if bad else 0)
