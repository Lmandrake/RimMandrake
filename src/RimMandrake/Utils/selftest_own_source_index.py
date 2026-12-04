#!/usr/bin/env python3
"""Selftest: our own RimSage servers for RimWorld 1.6 and 1.7 answer, each for its own build.

Item RIMMANDRAKE_BUILD_OWN_SOURCE_INDEX_ONE_SIX_AND_ONE_SEVEN. The repo's .mcp.json names two stdio servers,
`rimsage16` and `rimsage17` (src/RimMandrake/Utils/source_index/README.md). For each one this test starts the
server exactly as .mcp.json says, speaks MCP over stdio, and asks:

  symbol   read_csharp_symbol(Pawn, Kill)              -> the C# of Pawn.Kill
  def      get_def_details(Steel)                      -> the ThingDef Steel
  build    read_csharp_symbol(MaterialDef)             -> found on 1.7 only (a type that 1.7 added)
           search_defs(VacuumOverlayTransition, MaterialDef) -> found on 1.7 only (a def of 1.7's MaterialDefs)

The build checks catch two servers that hold the same index, which would answer the first two checks.

Each line reads PASS, FAIL or COULD NOT LOOK. Exit 0: every check passed. 1: a check failed (a server is missing
from .mcp.json, gave a wrong answer, or holds the wrong build). 2: a server could not be asked (it did not start
or did not answer in time); nothing is said about its index then.
"""
import json
import os
import re
import select
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
MCP_JSON = os.path.join(ROOT, ".mcp.json")

# budget: danger=a server that starts but never answers holds this test with no end; evidence=none of a hang;
# longest=2.1s (a cold start and four calls of rimsage17 on Archmagi, 2026-12-03, one measured run). 10x and more.
ANSWER_S = 60

SERVERS = {
    # name: whether the server must hold 1.7-only content
    "rimsage16": False,
    "rimsage17": True,
}


def expand(s):
    """Expand ${VAR} and ${VAR:-default} as Claude Code does in .mcp.json."""
    def one(m):
        name, _, default = m.group(1).partition(":-")
        return os.environ.get(name, default)
    return re.sub(r"\$\{([^}]+)\}", one, s)


class CouldNotLook(Exception):
    pass


class Server:
    def __init__(self, entry):
        cmd = [expand(entry["command"])] + [expand(a) for a in entry.get("args", [])]
        env = dict(os.environ, **{k: expand(v) for k, v in entry.get("env", {}).items()})
        try:
            self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      env=env)
        except OSError as e:
            raise CouldNotLook(f"could not start {cmd[0]}: {e}")
        self.n = 0
        self.stdout_buffer = bytearray()

    def request(self, method, params):
        self.n += 1
        msg = {"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}
        try:
            self.p.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
            self.p.stdin.flush()
        except (BrokenPipeError, OSError) as e:
            raise CouldNotLook(f"the server closed its input: {e}")
        end = time.monotonic() + ANSWER_S
        while True:
            left = end - time.monotonic()
            if left <= 0:
                raise CouldNotLook(f"no answer to {method} in {ANSWER_S} s")
            newline = self.stdout_buffer.find(b"\n")
            if newline < 0:
                ready, _, _ = select.select([self.p.stdout], [], [], left)
                if not ready:
                    continue
                chunk = os.read(self.p.stdout.fileno(), 65536)
                if not chunk:
                    raise CouldNotLook(f"the server ended before it answered {method} (exit {self.p.poll()})")
                self.stdout_buffer.extend(chunk)
                continue
            line = self.stdout_buffer[:newline]
            del self.stdout_buffer[:newline + 1]
            try:
                reply = json.loads(line)
            except ValueError:
                continue
            if reply.get("id") == self.n:
                if "error" in reply:
                    raise CouldNotLook(f"{method} returned an error: {reply['error']}")
                return reply["result"]

    def notify(self, method):
        msg = {"jsonrpc": "2.0", "method": method}
        self.p.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        self.p.stdin.flush()

    def call(self, tool, args):
        res = self.request("tools/call", {"name": tool, "arguments": args})
        text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        return bool(res.get("isError")), text

    def close(self):
        try:
            self.p.stdin.close()
            self.p.terminate()
            self.p.wait(timeout=10)
        except Exception:
            self.p.kill()


def check_server(name, entry, has_17):
    """-> list of (label, verdict, detail). Verdict PASS, FAIL or COULD NOT LOOK."""
    out = []
    try:
        s = Server(entry)
    except CouldNotLook as e:
        return [(f"{name} start", "COULD NOT LOOK", str(e))]
    try:
        s.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "selftest_own_source_index", "version": "1"}})
        s.notify("notifications/initialized")

        err, text = s.call("read_csharp_symbol", {"typeName": "Pawn", "memberName": "Kill"})
        ok = not err and re.search(r"\bvoid Kill\(", text) is not None
        out.append((f"{name} symbol Pawn.Kill", "PASS" if ok else "FAIL", text[:120].replace("\n", " ")))

        err, text = s.call("get_def_details", {"defName": "Steel"})
        ok = not err and "Steel" in text and "ThingDef" in text
        out.append((f"{name} def Steel", "PASS" if ok else "FAIL", text[:120].replace("\n", " ")))

        err, text = s.call("read_csharp_symbol", {"typeName": "MaterialDef"})
        found = not err and re.search(r"\bclass MaterialDef\b", text) is not None
        out.append((f"{name} build: MaterialDef {'present' if has_17 else 'absent'}",
                    "PASS" if found == has_17 else "FAIL", text[:120].replace("\n", " ")))

        err, text = s.call("search_defs", {"query": "VacuumOverlayTransition", "defType": "MaterialDef"})
        found = not err and "VacuumOverlayTransition" in text
        out.append((f"{name} build: def VacuumOverlayTransition {'present' if has_17 else 'absent'}",
                    "PASS" if found == has_17 else "FAIL", text[:120].replace("\n", " ")))
    except CouldNotLook as e:
        out.append((f"{name} ask", "COULD NOT LOOK", str(e)))
    finally:
        s.close()
    return out


def main():
    try:
        with open(MCP_JSON) as f:
            servers = json.load(f).get("mcpServers", {})
    except (OSError, ValueError) as e:
        print(f"COULD NOT LOOK  .mcp.json: {e}")
        return 2
    rows = []
    for name, has_17 in SERVERS.items():
        entry = servers.get(name)
        if entry is None:
            rows.append((f"{name} in .mcp.json", "FAIL", "no entry"))
            continue
        if "command" not in entry:
            rows.append((f"{name} in .mcp.json", "FAIL", "not a stdio entry (no command)"))
            continue
        rows.extend(check_server(name, entry, has_17))
    for label, verdict, detail in rows:
        print(f"{verdict:<15} {label}  [{detail}]")
    verdicts = {v for _, v, _ in rows}
    if "FAIL" in verdicts:
        print("RESULT: FAIL")
        return 1
    if "COULD NOT LOOK" in verdicts:
        print("RESULT: COULD NOT LOOK")
        return 2
    print(f"RESULT: PASS ({len(rows)} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
