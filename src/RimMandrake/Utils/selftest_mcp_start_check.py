#!/usr/bin/env python3
"""selftest for mcp_start_check.py (page design/specs/2026-12-23-mcp-servers-start/boundary.md). Fixture servers only;
no ssh, no RimSage.

    python3 src/RimMandrake/Utils/selftest_mcp_start_check.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="selftest_mcp_start_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
import mcp_start_check as M  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


SERVER = '''
import json, sys
mode = sys.argv[1]
if mode == "dies":
    sys.exit("no index.db")
for line in sys.stdin:
    d = json.loads(line)
    if "id" not in d:
        continue
    if d["method"] == "initialize":
        r = {"serverInfo": {"name": "fake"}}
    elif d["method"] == "tools/list":
        r = {"tools": [{"name": "search_source"}]}
    elif mode == "no-rg":
        r = {"isError": True, "content": [{"type": "text", "text": "Executable not found: rg"}]}
    elif mode == "no-source":
        r = {"content": [{"type": "text", "text": "No results found."}]}
    else:
        r = {"content": [{"type": "text", "text": "./Source/x.cs"}]}
    print(json.dumps({"jsonrpc": "2.0", "id": d["id"], "result": r}), flush=True)
'''
(TMP / "server.py").write_text(SERVER)


def spec(mode, command=sys.executable):
    return {"type": "stdio", "command": command, "args": ["${FAKE_DIR}/server.py", mode]}


def config(**servers):
    return {"mcpServers": dict(servers, web={"type": "http", "url": "https://example.invalid/mcp"})}


def far(answer, rc=0):
    def run(argv, **kw):
        check(argv[0] == "ssh" and "def probe" in kw.get("input", ""), "the far machine is sent this program over ssh")
        return subprocess.CompletedProcess(argv, rc, answer, "unreachable" if rc else "")
    return run


def arm(runner, path=None):
    cfg = TMP / ".mcp.json"
    cfg.write_text(json.dumps(config(good=spec("good"))))
    return M.arm(runner=runner, path=path or cfg, here="archmagi", now=1.0)


def t_a_server_that_cannot_start_is_named():
    got = M.probe(config(a=spec("good", "${FAKE_DIR}/no/bun"), b=spec("dies"), c=spec("no-rg"), d=spec("no-source")))
    check(sorted(got) == ["a", "b", "c", "d"] and all(got.values()) and "no/bun" in got["a"] and "no index.db" in got["b"]
          and "rg" in got["c"] and "No results" in got["d"], "a server that cannot start is named: %r" % got)
    bad = arm(far('{"rimsage17": "cannot start: no bun"}\n'))
    check("stevedesktop rimsage17: cannot start: no bun" in (bad.get("mcp_servers") or ""),
          "it is named with its machine: %r" % bad)
    gone = arm(far("{}"), path=TMP / "absent.json")
    check("cannot read" in (gone.get("mcp_servers") or ""), "a config that cannot be read is a fault: %r" % gone)


def t_a_working_server_is_no_fault():
    got = M.probe(config(good=spec("good")))
    check(got == {"good": None}, "a working server is no fault (the http server is not started): %r" % got)
    ok = arm(far('{"good": null}\n'))
    check(ok == {"mcp_servers": None}, "working on both machines reads kept: %r" % ok)


def t_an_unread_machine_is_neither():
    check(arm(far("", 255)) == {}, "an unreachable machine: the arm is left out")
    check(arm(far("Traceback\n", 1)) == {}, "a far probe that printed no answer: the arm is left out")


def t_the_reading_is_written():
    arm(far("", 255))
    reading = json.loads((TMP / "ops/mcp_servers.json").read_text())
    check(reading["status"] == "unread" and reading["machines"]["archmagi"] == {"good": None}
          and "UNREAD" in str(reading["machines"]["stevedesktop"]), "one answer for each machine: %r" % reading)


def t_a_down_source_search_rings_no_phone():
    import deadman_check as DM
    check(not DM.phone_worthy({"item": "LIVE_RESTORE_MCP_SERVERS", "line": None, "arm": "mcp_servers", "why": "x"})
          and DM.phone_worthy({"item": "LIVE_RESTORE_DISPATCHER", "line": None, "arm": "dispatcher", "why": "x"}),
          "a source search that is down does not ring the phone; a dead arm still does")


def main():
    os.environ["FAKE_DIR"] = str(TMP)
    for t in (t_a_server_that_cannot_start_is_named, t_a_working_server_is_no_fault, t_an_unread_machine_is_neither,
              t_the_reading_is_written, t_a_down_source_search_rings_no_phone):
        t()
    print("FAIL %d" % len(FAILS) if FAILS else "PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
