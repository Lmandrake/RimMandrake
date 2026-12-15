#!/usr/bin/env python3
"""Where a live run's wall time goes: split each run's transcript into buckets, per mod and for all.

  python3 time_split.py RUNS.json [--json OUT] [--md OUT]

RUNS.json maps a mod name to a list of runs, each {"unit", "path"} (a Claude Code transcript .jsonl); the waste scan of
2026-12-14 wrote one (`per_mod.json`), and `runs.json` beside this file is the list this page read.

How a run's wall is split (MEASURED from the transcript's own timestamps; the buckets add up to the wall):
- The run's timeline is cut at every transcript line. A slice in which a tool call is open goes to that call's bucket
  (the oldest open call when several are open). A slice with no open call is the agent's own thinking, or `idle` when
  it is longer than IDLE_S: the session ended and a later run resumed it. That slice is reported apart and is not
  in any run's wall. A transcript file that several runs resumed is read once (the first run that names it).
- A Bash call is put in a bucket by its command (KINDS, first match). A `waitalive.py attach NAME` call takes the bucket
  of the job that `waitalive.py run --name NAME -- CMD` started.
- A live call (scenes, proofs, rehearsals) is split again by what its output prints: each `[bridge split]` line gives
  load, clock advance, bridge reads, other bridge calls (staging writes) and calls outside the bridge of one bridge
  client process; an `offline gate: ... (N s)` line gives the offline gate inside a proof. What the call took beyond
  those lines is `live, no split printed` (the harness ran with no split line in the output the agent saw).
- A call of 30 s or more whose command or output names a held game (HELD, NO FREE, take_first_free) is a wait for a game.
Every number this prints is MEASURED from the transcripts it read; a run whose transcript is missing is counted as
`missing` and adds nothing.
"""
import argparse
import collections
import datetime
import json
import os
import re
import sys

IDLE_S = 900          # a slice with no open tool call longer than this is not thinking (no run thinks 15 min)
BETWEEN = "between runs (session resumed later)"   # kept apart: it is not a run's wall time

BUCKETS = ["wait for a game", "game start, load and stop", "mod-list swap", "deploy", "build (C#)",
           "offline gate before the game", "staging (bridge writes)", "clock advance", "bridge reads",
           "game load inside a scene", "calls outside the bridge", "live, no split printed", "judge looks",
           "landing (publish, sync)", "fresh reads", "selftests and offline checks", "records (rimflow, ledger, results)",
           "reading and editing files", "other commands", "subagents", "agent thinking"]

HELD = re.compile(r"take_first_free|wait_game|HELD:|NO FREE|no free game|held by another|game_lock\.py\s+wait")
KINDS = [
    ("judge looks", r"judge_beside"),
    ("fresh reads", r"fresh_reader"),
    ("landing (publish, sync)", r"(^|[\s;&|(])\./publish\b|land\.sh|\./tweak\b|\./sync\b|seat_sync"),
    ("build (C#)", r"winbuild|dotnet\b|msbuild|mod_built\.py"),
    ("deploy", r"deploy_custom_mods|game-repair|--deploy\b|deploy_companion|companion.*build\.py"),
    ("mod-list swap", r"modset_builder|modlist_swap|small_list\.py\s+.*apply"),
    ("game start, load and stop", r"game_instance\.py|(^|[\s;&|(])\./game\b|test_site_saves\.py\s+load|load_game"),
    ("wait for a game", r"take_first_free|wait_game|game_lock\.py\s+(wait|claim)|rimflow.*bridge\s+take"),
    ("selftests and offline checks", r"selftest|run_selftests|validate_patch|report_cards|live_plan\.py|build_match|"
                                     r"code_review_status|pytest|--offline\b|bar_rule|rerun_relation"),
    ("live", r"scene\.py|range_live|scene_range|validation[\w]*\.py|proof_all|walk_stage|walk_save|walk_build|"
             r"walk_twins|live_[\w]+\.py|scene_[\w]+\.py|stage_map|northstar|gravship_scene|rimbridge_client|probe\.py|"
             r"stage_keeper|walk_check|testq|python\.exe|\b[gap]x?\.sh\b|runner\.sh|close_\d+_stations|station_\d+"),
    ("records (rimflow, ledger, results)", r"cli\.py|rimflow|maturation|job_result|lessons\.py|modledger|"
                                           r"conductor_assert|\./pipe\b|\./acct\b|detached_helper|guiding_prose"),
    ("wait", r"^\s*(sleep|until\b|while\b)|\bsleep\s+\d"),
    ("reading and editing files", r"^\s*(cat|sed|head|tail|grep|rg|ls|find|wc|jq|awk|diff|git|python3 -c|echo|cd)\b"),
]
SPLIT = re.compile(r"\[bridge split\]\s+([\d.]+) s wall: load ([\d.]+) / ticks ([\d.]+) / reads ([\d.]+) / other "
                   r"([\d.]+) / outside calls ([\d.]+)")
GATE = re.compile(r"offline gate:[^\n]*?\(([\d.]+)\s*s\)")


def ts(s):
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:  # noqa: BLE001 - a line with no time is skipped
        return None


def kind_of_bash(cmd, jobs):
    m = re.search(r"waitalive\.py\s+attach\s+(\S+)", cmd)
    if m and m.group(1) in jobs:
        return jobs[m.group(1)]
    body = cmd
    m = re.search(r"waitalive\.py\s+run\b.*?\s--\s(.*)", cmd, re.S)
    if m:
        body = m.group(1)
    for k, rx in KINDS:
        if re.search(rx, body, re.M):
            return k
    return "other commands"


def result_text(block):
    c = block.get("content")
    if isinstance(c, list):
        return "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
    return c if isinstance(c, str) else ""


def live_split(seconds, text):
    """-> {bucket: seconds} for one live call of `seconds` whose output is `text`."""
    out = collections.Counter()
    used = 0.0
    for g in GATE.finditer(text):
        s = min(float(g.group(1)), seconds - used)
        out["offline gate before the game"] += s
        used += s
    for m in SPLIT.finditer(text):
        wall, load, ticks, reads, other, outside = (float(x) for x in m.groups())
        room = seconds - used
        if room <= 0:
            break
        # Printed categories round independently. Scale their shares to the time credited here.
        credited = min(room, wall)
        used += credited
        total = load + ticks + reads + other + outside
        if not total:
            out["live, no split printed"] += credited
            continue
        f = credited / total
        out["game load inside a scene"] += load * f
        out["clock advance"] += ticks * f
        out["bridge reads"] += reads * f
        out["staging (bridge writes)"] += other * f
        out["calls outside the bridge"] += outside * f
    if seconds - used > 0:
        out["live, no split printed"] += seconds - used
    return out


def analyze(path):
    """-> (Counter bucket -> seconds, wall seconds) of one transcript."""
    events = []           # (t, kind, payload)
    for line in open(path, errors="replace"):
        try:
            d = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        t = ts(d.get("timestamp") or "")
        if t is None:
            continue
        m = d.get("message")
        c = m.get("content") if isinstance(m, dict) else None
        events.append((t, d.get("type"), c if isinstance(c, list) else []))
    events.sort(key=lambda e: e[0])
    jobs, pend, calls = {}, {}, {}          # waitalive name -> kind; tool id -> (t0, kind, cmd)
    open_at = []                            # ordered open tool ids
    out = collections.Counter()
    prev_t = events[0][0] if events else None
    for t, typ, content in events:
        # attribute the slice [prev_t, t]
        gap = t - prev_t
        if gap > 0:
            if open_at:
                calls.setdefault(open_at[0], 0.0)
                calls[open_at[0]] += gap
            else:
                out[BETWEEN if gap > IDLE_S else "agent thinking"] += gap
        prev_t = t
        for b in content:
            if not isinstance(b, dict):
                continue
            if typ == "assistant" and b.get("type") == "tool_use":
                name = b.get("name") or ""
                inp = b.get("input") or {}
                if name == "Bash":
                    cmd = inp.get("command", "")
                    k = kind_of_bash(cmd, jobs)
                    m = re.search(r"waitalive\.py\s+run\b.*?--name\s+(\S+)", cmd)
                    if m:
                        jobs[m.group(1)] = k
                    if inp.get("run_in_background"):
                        continue                      # returns at once; its job is waited on by a later call
                elif name in ("Read", "Grep", "Glob", "Edit", "Write", "NotebookEdit"):
                    k, cmd = "reading and editing files", ""
                elif name in ("Agent", "Task"):
                    k, cmd = "subagents", ""
                elif name in ("Monitor", "ScheduleWakeup"):
                    k, cmd = "wait", ""
                else:
                    k, cmd = "other commands", ""
                pend[b.get("id")] = (t, k, cmd)
                open_at.append(b.get("id"))
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in pend:
                tid = b["tool_use_id"]
                t0, k, cmd = pend.pop(tid)
                open_at.remove(tid)
                spent = calls.pop(tid, 0.0)
                text = result_text(b)
                if spent >= 30 and k not in ("live", "judge looks") and (HELD.search(cmd) or HELD.search(text[-3000:])):
                    k = "wait for a game"
                if k == "live":
                    out.update(live_split(spent, text))
                elif k == "wait":
                    out["wait for a game" if HELD.search(cmd + text[-2000:]) else "other commands"] += spent
                else:
                    out[k] += spent
    for tid in open_at:                       # calls never answered (the run ended inside them)
        out[pend[tid][1] if pend[tid][1] in BUCKETS else "other commands"] += calls.get(tid, 0.0)
    wall = (events[-1][0] - events[0][0]) if events else 0.0
    return out, wall


def table(rows, title):
    tot = sum(v for k, v in rows.items() if k != BETWEEN)
    lines = ["| bucket (%s) | hours | share |" % title, "|---|---|---|"]
    for k in BUCKETS:
        v = rows.get(k, 0.0)
        if v >= 1:
            lines.append("| %s | %.2f | %.0f%% |" % (k, v / 3600, 100 * v / tot if tot else 0))
    lines.append("| **all** | **%.2f** | 100%% |" % (tot / 3600))
    if rows.get(BETWEEN):
        lines.append("| (%s, not in the total) | %.2f | |" % (BETWEEN, rows[BETWEEN] / 3600))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs")
    ap.add_argument("--json")
    ap.add_argument("--md")
    a = ap.parse_args()
    runs = json.load(open(a.runs))
    res, allc, missing, seen = {}, collections.Counter(), [], set()
    for mod, lst in sorted(runs.items()):
        mc = collections.Counter()
        n = 0
        for r in lst:
            p = r.get("local_path") or r.get("path")
            if p in seen:
                continue
            seen.add(p)
            if not p or not os.path.exists(p):
                missing.append(r.get("unit"))
                continue
            c, _ = analyze(p)
            mc.update(c)
            n += 1
        res[mod] = {"runs": n, "buckets": dict(mc)}
        allc.update(mc)
    res["_all"] = {"runs": sum(v["runs"] for v in res.values()), "buckets": dict(allc)}
    res["_missing"] = missing
    if a.json:
        json.dump(res, open(a.json, "w"), indent=1)
    md = []
    for mod in sorted(k for k in res if not k.startswith("_")) + ["_all"]:
        md.append("### %s (%d runs)\n\n%s\n" % ("All mods" if mod == "_all" else mod, res[mod]["runs"],
                                                 table(collections.Counter(res[mod]["buckets"]), mod.strip("_"))))
    md.append("Transcripts missing (counted as nothing): %d" % len(missing))
    text = "\n".join(md)
    if a.md:
        open(a.md, "w").write(text)
    print(text)


if __name__ == "__main__":
    sys.exit(main())
