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
COULD NOT READ (a log or its location, or rows since the date that the log's size bound dropped), or UNMEASURED (no row carries counts). The zero list is then printed but is not proof of disuse.
"""
import argparse
import datetime as dt
import json
import os
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS_DIR = os.path.join(HERE, "..", "bridgetools")
sys.path.insert(0, HERE)
import shared_append  # noqa: E402  (a session log is rolled: parts() and dropped_before())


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


def read_rows(src, take):
    """Give take() every row of one session log, the live file and then `.1`. src is a local path or (host, path).
    -> (why it could not be read, or None; the time up to which the log's size bound dropped rows, or None)"""
    def rows(lines):
        for line in lines:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict):
                take(r)
    try:
        if not isinstance(src, tuple):
            for part in shared_append.parts(src) or [src]:       # no part at all: the open below says why
                with open(part, encoding="utf-8", errors="replace") as fh:
                    rows(fh)
            return None, shared_append.dropped_before(src)
        host, path = src
        script = ('p=%s; cat -- "$p" || exit 3; if [ -f "$p.1" ]; then cat -- "$p.1" || exit 3; fi; '
                  'if [ -f "$p.trimmed" ]; then cat -- "$p.trimmed" >&2; fi') % shlex.quote(path)      # the live file first
        with tempfile.TemporaryFile() as out:     # the log can be a gigabyte: it is read line by line, not held
            # budget: danger=a hung ssh; ends one box's read, which then says COULD NOT READ (1.3 GB at 1 MB/s is 22 min)
            p = subprocess.run(["ssh", "-C", "-o", "BatchMode=yes", host, script], stdout=out, stderr=subprocess.PIPE,
                               timeout=3600)
            err = p.stderr.decode("utf-8", "replace").strip()
            if p.returncode != 0:
                return "ssh %s exited %d: %s" % (host, p.returncode, err[:200]), None  # cut-ok: a one-line reason printed to a person
            out.seek(0)
            rows(line.decode("utf-8", "replace") for line in out)
        mark = [l for l in err.splitlines() if len(l) == 20 and l[10:11] == "T" and l.endswith("Z")]
        return None, mark[-1] if mark else None
    except (OSError, subprocess.SubprocessError) as e:
        return "%s: %s" % (type(e).__name__, e), None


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
        n_c = n_u = 0

        def take(r):
            nonlocal n_c, n_u, first
            if str(r.get("finished", "")) < since:
                return
            tools = r.get("tools")
            if not isinstance(tools, dict):
                n_u += 1
                return
            n_c += 1
            first = min(first or r.get("started", ""), r.get("started", ""))
            for t, n in tools.items():
                calls[t] = calls.get(t, 0) + (n if isinstance(n, int) else 0)

        why, dropped = read_rows(src, take)
        if why:                          # what it did give stays counted: a tool it names was called
            blind.append("%s (%s)" % (name, why))
        if dropped and dropped >= since:
            blind.append("%s (its size bound dropped the rows that ended up to %s)" % (name, dropped))
        if why and not n_c + n_u:
            continue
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
                  counted, counted + uncounted, a.since, first, "; %d log(s) not read whole" % len(blind) if blind else ""))
        return 2
    print("COMPLETE: all %d session(s) since %s carry per-tool counts, on %d log(s)" % (counted, a.since, len(srcs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
