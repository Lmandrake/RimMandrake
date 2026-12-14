#!/usr/bin/env python3
"""bridge_tool_census.py - which companion tools nobody called since a date, from the bridge session rows.

    python3 src/RimMandrake/Utils/bridge_tool_census.py --since 2026-12-14 \
        --remote mandrake@archmagi-wsl=/mnt/d/ClaudeWork/rimmandrake/scratch/bridge_sessions.jsonl
    [--log PATH ...]   more local session logs (this box's own are always read: its data root's and the
                       agent-storage fallback's, see own_logs)
    [--all]            also print every tool's call count

Every RimBridge session (rimbridge_client.py, and scene.py through it) appends one row to its box's session log, with
its calls per tool in "tools" (bridge review 2026-12-13, fable/REPORT.md candidate 1). This census sums the rows that
ended on or after --since across the logs it is given (one per game box: --log for this box's other logs, --remote
HOST=PATH for another box's, read over ssh), and lists the companion's tools (every [Tool("jawa/...")] and
deepfire/ method in JawaBench.BridgeTools) that no counted session called. Retiring a tool rests on this list.

Exit 0 = every session row since the date carries per-tool counts and every log was read: the zero list is complete.
Exit 2 = it is not: PARTIAL (some rows since the date carry only a total, written by a client from before the counts),
COULD NOT READ (a log or its location), or UNMEASURED (no row carries counts). The zero list is then printed but is not proof of disuse.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.join(HERE, "..", "bridgetools")


def companion_tools():
    """{tool: params} of every companion tool, from the C# source (the parser of the caller-args census)."""
    sys.path.insert(0, TOOLS_DIR)
    import selftest_bridge_caller_args as CA
    return CA.tool_params()


def own_logs():
    """Return this box's session log paths and any fallback discovery error. Read the log this process's data root names (rimbridge_client.SESSION_LOG), and the one under
    the agent-storage fallback that rmpaths takes for a process with RM_DATA_ROOT unset, when that file exists and is
    another file. SteveDesktop, 2026-12-14: 9606 rows under D:\\RimTest\\data and 22 under D:\\ClaudeWork\\rimmandrake."""
    os.environ.setdefault("RM_BRIDGE_SPLIT", "0")
    sys.path.insert(0, HERE)
    import rimbridge_client
    import rmpaths
    logs = [rimbridge_client.SESSION_LOG] if rimbridge_client.SESSION_LOG else []
    try:
        p = subprocess.run([sys.executable or "python3", rmpaths.AGENT_STORAGE, rmpaths.PROJECT], capture_output=True,
                           text=True, timeout=60)   # the helper answers in well under a second; the limit guards a hang
    except (OSError, subprocess.SubprocessError) as e:
        return logs, "agent-storage fallback (%s: %s)" % (type(e).__name__, e)
    root = p.stdout.strip()
    if p.returncode != 0:
        return logs, "agent-storage fallback (helper exited %d)" % p.returncode
    if not root:
        return logs, "agent-storage fallback (helper returned no path)"
    fallback = os.path.join(root, "scratch", "bridge_sessions.jsonl")
    if os.path.isfile(fallback) and not any(os.path.samefile(fallback, x) for x in logs if os.path.exists(x)):
        logs.append(fallback)
    return logs, None


def read_rows(src):
    """-> (rows, None) or (None, why). src is a local path or (host, path)."""
    try:
        if isinstance(src, tuple):
            host, path = src
            p = subprocess.run(["ssh", "-o", "BatchMode=yes", host, "cat", path], capture_output=True, text=True,
                               timeout=600)   # a 4 MB log reads in seconds; the limit guards a hung ssh
            if p.returncode != 0:
                return None, "ssh %s cat %s exited %d: %s" % (host, path, p.returncode, p.stderr.strip()[:200])  # cut-ok: a one-line reason printed to a person
            text = p.stdout
        else:
            with open(src, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
    except (OSError, subprocess.SubprocessError) as e:
        return None, "%s: %s" % (type(e).__name__, e)
    out = []
    for line in text.splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out, None


def main(argv=None, catalog=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--since", required=True, help="YYYY-MM-DD (UTC): sessions that ended on or after it")
    ap.add_argument("--log", action="append", default=[], help="another local session log")
    ap.add_argument("--remote", action="append", default=[], help="HOST=PATH: a session log on another box, over ssh")
    ap.add_argument("--all", action="store_true", help="also print every companion tool's call count")
    a = ap.parse_args(argv)
    since = dt.datetime.strptime(a.since, "%Y-%m-%d").strftime("%Y-%m-%dT00:00:00Z")
    srcs = list(a.log)
    blind = []
    if catalog is None:          # a test passes its own catalog and logs; a run reads this box's own log too
        local_logs, discovery_error = own_logs()
        if discovery_error:
            blind.append(discovery_error)
        srcs = [x for x in local_logs if x not in srcs] + srcs
        catalog = companion_tools()
    for r in a.remote:
        host, _, path = r.partition("=")
        srcs.append((host, path))
    if not catalog:
        print("UNMEASURED: no companion tool parsed from %s" % TOOLS_DIR)
        return 2
    calls, counted, uncounted, first = {}, 0, 0, None
    for src in srcs:
        name = "%s:%s" % src if isinstance(src, tuple) else src
        rows, why = read_rows(src)
        if rows is None:
            blind.append("%s (%s)" % (name, why))
            continue
        n_c = n_u = 0
        for r in rows:
            if str(r.get("finished", "")) < since:
                continue
            tools = r.get("tools")
            if not isinstance(tools, dict):
                n_u += 1
                continue
            n_c += 1
            first = min(first or r.get("started", ""), r.get("started", ""))
            for t, n in tools.items():
                calls[t] = calls.get(t, 0) + (n if isinstance(n, int) else 0)
        counted += n_c
        uncounted += n_u
        print("read %s: %d session(s) since %s, %d with per-tool counts" % (name, n_c + n_u, a.since, n_c))
    for b in blind:
        print("COULD NOT READ %s" % b)
    zero = sorted(t for t in catalog if not calls.get(t))
    if a.all:
        for t in sorted(catalog, key=lambda t: (-calls.get(t, 0), t)):
            print("%7d  %s" % (calls.get(t, 0), t))
    print("companion tools with zero calls since %s: %d of %d" % (a.since, len(zero), len(catalog)))
    for t in zero:
        print("  %s" % t)
    if not counted:
        print("UNMEASURED: no session row since %s carries per-tool counts; the zero list above proves nothing" % a.since)
        return 2
    if uncounted or blind:
        print("PARTIAL: %d of %d session(s) since %s carry per-tool counts (first counted session %s)%s; a tool in the "
              "zero list may have been called in the others" % (
                  counted, counted + uncounted, a.since, first, "; %d log(s) not read" % len(blind) if blind else ""))
        return 2
    print("COMPLETE: all %d session(s) since %s carry per-tool counts, on %d log(s)" % (counted, a.since, len(srcs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
