#!/usr/bin/env python3
"""mcp_start_check: every stdio server of .mcp.json starts on each machine where runs start, by a real MCP exchange
(initialize, tools/list, one search_source when offered). Page: design/specs/2026-12-23-mcp-servers-start/boundary.md.
rm-deadman runs it as the arm `mcp_servers`; the far machine gets this file over ssh, so `probe` is stdlib only.

    python3 src/RimMandrake/Utils/mcp_start_check.py            both machines, one line each; exit 1 fault, 3 unread
    python3 - probe '<config json>' < mcp_start_check.py        this machine only, one JSON line
"""
import argparse
import json
import os
import queue
import re
import shlex
import subprocess
import sys
import tempfile
import threading
import time

MACHINES = ("archmagi", "stevedesktop")
QUERY = "class CompProperties_Gravship"
# danger: a server that never answers holds the whole deadman pass. Longest measured answer: 11.8 s (search_source on
# Archmagi's drvfs checkout, 2026-12-23).
ANSWER_S = 180


def _expand(text, env):
    return re.sub(r"\$\{(\w+)(?::-([^}]*))?\}", lambda m: env.get(m.group(1)) or m.group(2) or "", text)


def _start_one(spec, env):
    """-> None (it works) | the reason it does not."""
    argv = [_expand(a, env) for a in [spec.get("command", ""), *spec.get("args", [])]]
    with tempfile.TemporaryFile("w+") as err:
        def said():
            err.seek(0)
            return " ".join(err.read().split())[-200:]     # cut-ok: the tail of a crash text, in a one-line reason
        try:
            p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True,
                                 env=dict(env, **{k: _expand(v, env) for k, v in (spec.get("env") or {}).items()}))
        except OSError as e:
            return "cannot start %s: %s" % (argv[0], e.strerror or e)
        lines = queue.Queue()

        def read():
            for line in p.stdout:
                lines.put(line)
            lines.put(None)
        threading.Thread(target=read, daemon=True).start()

        def send(msg):
            p.stdin.write(json.dumps(dict(msg, jsonrpc="2.0")) + "\n")
            p.stdin.flush()

        def call(i, method, params):
            send({"id": i, "method": method, "params": params})
            end = time.monotonic() + ANSWER_S
            while True:
                try:
                    line = lines.get(timeout=max(0.0, end - time.monotonic()))
                except queue.Empty:
                    raise RuntimeError("no answer to %s in %d s" % (method, ANSWER_S))
                if line is None:
                    p.wait()
                    raise RuntimeError("exit %s before it answered %s: %s" % (p.returncode, method, said()))
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("id") == i:
                    if "error" in d:
                        raise RuntimeError("%s refused: %s" % (method, str(d["error"])[:200]))     # cut-ok: a one-line reason
                    return d.get("result") or {}
        try:
            call(1, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                   "clientInfo": {"name": "mcp_start_check", "version": "1"}})
            send({"method": "notifications/initialized"})
            tools = [t.get("name") for t in call(2, "tools/list", {}).get("tools") or []]
            if not tools:
                return "it offers no tool"
            if "search_source" in tools:
                r = call(3, "tools/call", {"name": "search_source", "arguments": {"query": QUERY}})
                text = " ".join(c.get("text", "") for c in r.get("content") or [])
                if r.get("isError") or not text.strip() or text.startswith("No results"):
                    return "search_source %r: %s" % (QUERY, " ".join(text.split())[:200] or "empty")     # cut-ok: a one-line reason
        except (RuntimeError, OSError) as e:
            return str(e) if isinstance(e, RuntimeError) else "the pipe broke: %s: %s" % (e, said())
        finally:
            p.kill()
            p.wait()
    return None


def probe(config):
    """-> {server: None | reason} for the stdio servers of CONFIG, started on this machine."""
    env = dict(os.environ)
    home = env.get("HOME", "")
    # a run's PATH holds ~/.local/bin (Archmagi's rg is there); a unit's or an ssh command's PATH may not
    env["PATH"] = os.pathsep.join([os.path.join(home, ".local/bin"), env.get("PATH") or os.defpath])
    return {name: _start_one(spec, env) for name, spec in (config.get("mcpServers") or {}).items()
            if spec.get("command")}


def _far(machine, config, runner):
    """-> {server: None | reason} from MACHINE over ssh. OSError when it could not be asked."""
    import live_line
    target = live_line.HOSTS[machine][1]
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        source = f.read()
    r = runner(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", target,
                shlex.join(["python3", "-I", "-", "probe", json.dumps(config)])],
               input=source, capture_output=True, text=True, timeout=ANSWER_S * 4)
    try:
        got = json.loads((r.stdout or "").strip().splitlines()[-1])
        if r.returncode or not isinstance(got, dict):
            raise ValueError
    except (ValueError, IndexError):
        raise OSError("ssh %s: exit %s: %s" % (target, r.returncode, " ".join((r.stderr or "").split())[-200:]))     # cut-ok: a one-line reason
    return got


def read_machines(config, runner=subprocess.run, here=None):
    """-> {machine: {server: None | reason} | "UNREAD: why"}."""
    import live_line
    here = here or live_line._here()
    out = {}
    for m in MACHINES:
        try:
            out[m] = probe(config) if live_line.HOSTS[m][0] == here else _far(m, config, runner)
        except (OSError, subprocess.SubprocessError) as e:
            out[m] = "UNREAD: %s" % e
    return out


def _write_reading(payload):
    from pathlib import Path
    try:
        import deadman_check as DM
        reading = DM.ops_dir() / "mcp_servers.json"
        reading.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(str(reading) + ".tmp")
        tmp.write_text(json.dumps(payload, indent=1), encoding="utf-8")
        os.replace(tmp, reading)
    except OSError:
        pass          # the reading is a witness; the alarm does not depend on it


def arm(path=None, runner=subprocess.run, here=None, now=None):
    """The deadman arm: {"mcp_servers": reason} on a fault, {"mcp_servers": None} when every server of every machine
    answered, {} when a machine was unread and none failed (no ticket is closed on an unread machine)."""
    from pathlib import Path
    here_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(here_dir.parent / "rimflow"))
    path = Path(path or here_dir.parents[2] / ".mcp.json")
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        reason = "cannot read %s: %s" % (path, e)
        _write_reading({"t": now or time.time(), "machines": {}, "error": reason, "status": "alarm"})
        return {"mcp_servers": reason}
    machines = read_machines(config, runner, here)
    faults = ["%s %s: %s" % (m, s, why) for m, got in machines.items() if isinstance(got, dict)
              for s, why in got.items() if why]
    unread = any(not isinstance(got, dict) for got in machines.values())
    _write_reading({"t": now or time.time(), "machines": machines,
                    "status": "alarm" if faults else "unread" if unread else "ok"})
    if faults:
        return {"mcp_servers": "MCP server(s) cannot start: %s" % "; ".join(faults)}
    return {} if unread else {"mcp_servers": None}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", nargs="?", choices=["probe"], help="start the servers of CONFIG on this machine only")
    ap.add_argument("config", nargs="?", help="the text of a .mcp.json (with probe)")
    a = ap.parse_args(argv)
    if a.command == "probe":
        print(json.dumps(probe(json.loads(a.config))))
        return 0
    got = arm()
    import deadman_check as DM
    try:
        machines = json.loads((DM.ops_dir() / "mcp_servers.json").read_text(encoding="utf-8")).get("machines") or {}
    except (OSError, ValueError):
        machines = {}
    if machines:
        for m, answer in machines.items():
            print("%s: %s" % (m, answer if isinstance(answer, str) else
                              ", ".join("%s %s" % (s, w or "ok") for s, w in answer.items())))
    elif got.get("mcp_servers"):
        print(got["mcp_servers"])
    return 1 if got.get("mcp_servers") else 3 if not got else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
