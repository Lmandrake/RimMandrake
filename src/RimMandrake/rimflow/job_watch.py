#!/usr/bin/env python3
"""job_watch.py: sees waste after a job has started, repairs the simple cases, and wakes the Conductor for the rest.
A long wait of a run that holds a game wakes the Conductor only when it plays more game days than a review needs or when it hangs; else it is a quiet row.

Page: design/specs/2026-12-25-job-watcher/boundary.md. Tests: selftest_job_watch.py. No model call.
The user's cards of 2026-12-25: "Watcher first, then the router"; "Fix simple things, tell me the rest".

    job_watch.py tick                 one look at both machines (rm-job-watch.timer, Archmagi, every 5 minutes)
    job_watch.py look                 the same look; it changes nothing and tells nobody
    job_watch.py runs [--act]         this machine's runs only, as JSON; --act ends a long sleep (the tick calls it on Guardian)
    job_watch.py right CASE yes|no [--why "..."]     was the watcher right in this case? CASE is a part of its name
    job_watch.py show                 the last reading and the path of the record

OFF SWITCH: ./pipe off family:job_watch --why "..." --until "..."
RECORD: D:\\ClaudeWork\\rimmandrake\\job_watch\\cases.md, for a person; cases.jsonl and hand_starts.jsonl are its rows.
A HanSolo run that starves while a game is free on the other machine is moved there by `shared_queue.py move`, in a unit of its
own. Apart from that move it never stops, restarts or moves a run; it starts no job, touches no game, lifts no stop, and never
writes to the user. It never reaches
Monolith: security attacked that machine on 2026-12-25, and its claims are read from the git records on Archmagi only.
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import glob
import hashlib
import json
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
for _p in (HERE, os.path.join(os.path.dirname(HERE), "Utils")):
    if _p not in sys.path:
        sys.path.append(_p)
HANSOLO = os.path.expanduser("~/hansolo")
MACHINES = ("archmagi", "stevedesktop")           # the only machines a look may reach; the second is Guardian
DATA = "/mnt/d/ClaudeWork/rimmandrake"
ROOT = os.path.join(DATA, "job_watch")
LOCAL = os.path.expanduser("~/.local/state/rimmandrake/job_watch")      # per machine: the sleeps ended there
FAMILY = "job_watch"
FEEDER, DAEMON = "rm-artpipe-idle-fill.timer", "rm-artpiped.service"
AWAY = "rm-art-away.service"                      # Guardian's part of the drawing (artpipe/awaydraw.py)
SHARED = ("artpipe/registry.jsonl", "artpipe/throughput.jsonl", "artpipe/collected.jsonl", "metronome/shadow/beats.jsonl",
          "dispatcher/journal.jsonl", "dispatcher/handoffs.jsonl", "dispatcher/run_end_classes.jsonl", "said/spool.jsonl",
          "conductor/records.jsonl", "wrapup/runs.jsonl", "cards/cards.jsonl", "ops_watch/told.jsonl")     # several programs append to each
BEHIND = 60              # danger: a slow hour on Guardian is named; it draws at least one picture of each four when it draws

# Each number names waste; it ends no work except the one sleep of a command (page, LIMITS).
QUEUE_S = 600            # danger: a queue that is only between two batches is named; a batch is filled in seconds
STEP_S = 1800            # danger: a step that its own program takes at its next tick is named; that tick runs each 5 min
CLAIM_S = 3 * 3600       # danger: a fix pass by hand that still goes on is named; it takes one to three hours
# budget: danger=one lost ssh call wakes the Conductor; ends no work: six ticks in a row must fail before he is told
BLIND_S = 1800
FILED_S = 1200           # danger: a ticket filed for a start by hand counts as one that a program could have started
# budget: danger=a wait that is only slow wakes the Conductor; ends no work: a silent step of a live test took up to 18 min (2026-12-26), and its game's count moved
HANG_S = 900
# danger: a hung loop reads as work, and its game is held for nobody; or a worker reads as hung. The floor, in cores, of the processor time
# that the processes of a command which stood at the last look used themselves since. Readings of 2026-12-31, Archmagi, 300 s apart:
#   pollers: grep loop 0.0000 to 0.0004; a python that reads 2 MB each 5 s 0.0023; loops of ./game, game_lock.py, python.exe, ssh
#   and tail 0.0004 at most; a real wait_lock.sh 0.0082 and 0.0111 (LOCK_WAIT, never read).
#   workers that write files: a deploy to a 9p drive 0.10 (48 s), a python that copies files there 0.097, a real deploy test 0.088;
#   the slowest, the copy of a launch of a game to Nomad, 0.028 (told as a hang at 12:41; the game's log began at 12:59).
# Not their sum with the reaped children: a loop of ./game took 0.19 of a core so counted, more than a deploy.
WORK_CORE = 0.01
PLAY_DAYS = 3.5          # danger: a run plays on past what its test needs, and nobody sees it below long_wait.py's refusal at 10 days. The brief of a review orders 2 to 3 days; half a day stages them
SPEED = 600              # game ticks a second; the fastest measured play is 520 (2026-12-27). A clock that runs faster was loaded; a slower load adds 3 days at most in one look
TICK_S = 300             # danger: a command that its own limit ends before the next look is told; this is the timer's step
SCRATCH = re.compile(r"tmp[._]?\w{6,12}")      # mktemp's and tempfile's names: rb.sh makes one at each call, so a loop that hangs would look alive
SHELL_AGE_S = 120        # danger: another command's sleep is ended; a call's shell starts seconds after the call
SSH_S = 300              # danger: a hung ssh holds each later tick; longest measured look 1.3 s (2026-12-25)
MOVE_CHECK_S = 1200      # danger: a moved run that still gets no game is named; a game is kept for it, so it needs a few minutes


def pacific(t):
    from zoneinfo import ZoneInfo
    return dt.datetime.fromtimestamp(t, ZoneInfo("America/Los_Angeles")).strftime("%b %-d %-I:%M %p PST")


def epoch(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def long_wait():
    """The harness's own reading of what a long wait is. ImportError: this machine's ~/hansolo does not hold it yet."""
    for p in (os.path.join(HANSOLO, "harness"), os.path.join(HANSOLO, "harness", "hooks")):
        if p not in sys.path:
            sys.path.append(p)
    import long_wait as LW
    return LW


def run_cmd(argv, runner=subprocess.run, timeout=SSH_S):
    r = runner(argv, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise OSError("%s exited %d: %s" % (" ".join(argv)[:80], r.returncode, (r.stderr or r.stdout or "").strip()[-200:]))      # cut-ok: a reason; the cause ends it
    return r.stdout


# ------------------------------------------------------------------------------------------------ a run that waits

def open_calls(path, now):
    """-> [(id, start, command, its own limit in seconds or None)] of the Bash calls that have no answer yet in this transcript.
    A later message of the same thread closes a call too: the model writes it only after each call of its last message has its
    answer (8,480 calls of 120 transcripts, no exception), and a full disk lost the answer of an ended call on 2026-12-27."""
    open_, asked = {}, {}           # asked: {call: (its thread, the id of its message)}
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            if '"tool_' not in ln and '"assistant"' not in ln:
                continue
            try:
                d = json.loads(ln)
                t = epoch(d.get("timestamp") or d["written_at"])
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
            if d.get("type") not in ("assistant", "user") or t > now or not isinstance(d.get("message"), dict):
                continue
            body = d["message"].get("content")
            here = (d.get("parent_tool_use_id") or d.get("agentId"), d["message"].get("id"))
            if d["type"] == "assistant" and here[1]:
                for k in [k for k, (thread, mid) in asked.items() if thread == here[0] and mid and mid != here[1]]:
                    del asked[k]
                    open_.pop(k, None)
            for c in body if isinstance(body, list) else []:
                if c.get("type") == "tool_use" and c.get("name") == "Bash" and not c["input"].get("run_in_background"):
                    limit = c["input"].get("timeout")
                    asked[c["id"]] = here
                    open_[c["id"]] = (c["id"], t, str(c["input"].get("command")), limit / 1000 if isinstance(limit, (int, float)) else None)
                elif c.get("type") == "tool_result":
                    open_.pop(c.get("tool_use_id"), None)
    return list(open_.values())


def waited(s, now):
    """long_wait.waited over this run's transcript, wherever it lies: that function reads RUN/metrics/<tag>_sNNN.jsonl."""
    with tempfile.TemporaryDirectory(prefix="job_watch_") as d:
        os.mkdir(os.path.join(d, "metrics"))
        os.symlink(os.path.abspath(s["path"]), os.path.join(d, "metrics", "run_s001.jsonl"))
        return long_wait().waited(d, now)


def clock_of(port, calls):
    """-> [tick, time] of the newest bridge call that read this game's clock, or None. scene_telemetry.py writes one record for each
    process that calls a game, so a script that plays by the game's speed and steps nothing leaves its trace here."""
    with contextlib.suppress(OSError):                            # no call was ever recorded for this game
        folder = os.path.join(calls, "port_%d" % port)
        for name in sorted((n for n in os.listdir(folder) if n.endswith(".json")), reverse=True)[:5]:      # one that a call without a clock wrote is passed over
            with contextlib.suppress(OSError, ValueError, KeyError, TypeError), open(os.path.join(folder, name), encoding="utf-8") as fh:
                d = json.load(fh)
                return [int(d["ticks"]["last"]), float(d["ended"])]
    return None


def facts(s, counts=None, log_of=None, calls=None):
    """What stands of the wait of run `s`: {tally: {game: [from, to, ticks, time written] or None}, clock: {game: clock_of()}, files: {path: [size, time]},
    output: were the command's output and each game's log found, work: {process: seconds of processor time it used itself} of the command's
    processes, or None with `unread` saying why it could not be read}. tally is long_wait.py's own count of the steps of a game."""
    import game_instance as GI
    import game_paths as GP
    import rmpaths
    counts, calls = counts or rmpaths.rm_str("scratch", "long_wait"), calls or rmpaths.rm_str("scratch", "scene_telemetry")
    log_of = log_of or (lambda g: GP.PLAYER_LOG if g == GI.DEFAULT else GP.player_log_in(GI.data_dir(g)))
    tally, files, found = {}, {}, bool(s["games"])
    clock = {g: c for g in s["games"] for c in [clock_of(GI.port(g), calls)] if c}
    for g in s["games"]:
        p = os.path.join(counts, "%d.json" % GI.port(g))
        try:
            with open(p, encoding="utf-8") as fh:
                d = json.load(fh)
            tally[g] = [d["from"], d["to"], d["ticks"], os.path.getmtime(p)]
        except (OSError, ValueError, KeyError, TypeError):        # no count, or one that is being written: this look has no reading
            tally[g] = None
        found = stat_of(log_of(g), files) and found
    procs, seen, work, unread = table(), False, {}, None
    for pid in procs:
        above, p = [], pid
        while p in procs and p not in above:
            above.append(p)
            p = procs[p][0]
        in_run = [i for i, x in enumerate(above) if x in s["roots"]]
        shells = [p for p in above[:in_run[-1] + 1] if "shell-snapshots" in procs[p][2]] if in_run else []      # as in find_sleep
        if not shells or any(long_wait().LOCK_WAIT.search(procs[p][2]) for p in shells):
            continue
        try:
            got = cpu_of(pid)
            if got:
                work[got[0]] = got[1]
        except (OSError, ValueError, IndexError) as e:
            unread = "/proc/%d/stat: %s" % (pid, e)
        for fd in glob.glob("/proc/%d/fd/*" % pid):
            with contextlib.suppress(OSError, AttributeError, ValueError):      # the process ended
                with open(fd.replace("/fd/", "/fdinfo/")) as fh:
                    writes = int(re.search(r"flags:\s*(\d+)", fh.read()).group(1), 8) & (os.O_WRONLY | os.O_RDWR)
                if writes and os.path.isfile(fd) and not SCRATCH.fullmatch(os.path.basename(os.readlink(fd))):
                    seen = stat_of(os.readlink(fd), files) or seen
    if not (work or unread):
        unread = "no process of the command was found"
    return {"tally": tally, "clock": clock, "files": files, "output": found and seen, "work": None if unread else work, "unread": unread}


def cpu_of(pid):
    """-> ("pid:start", seconds of processor time that this process used itself, no child of it), or None when it has ended.
    OSError: it could not be read, which is not "no work"."""
    try:
        with open("/proc/%d/stat" % pid) as fh:
            stat = fh.read()
    except (FileNotFoundError, ProcessLookupError):
        return None
    f = stat[stat.rindex(")") + 2:].split()
    return "%d:%s" % (pid, f[19]), (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")


def stat_of(path, files):
    """Put [size, time] of the file into `files`. False when it cannot be read."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    files[path] = [st.st_size, st.st_mtime]
    return True


def follow(s, now, mem, read=facts):
    """What each open command of run `s` did since the watcher first saw it. `mem` holds it between the looks.
    -> {call: {ticks: the longest stretch of game time in it, None when no step was counted and no clock read; silent: seconds with no sign of work,
    None when that could not be read; why: a look that failed}}."""
    calls = {"%s %s" % (s["run"], c[0]): c for c in open_calls(s["path"], now)}
    for k in [k for k in mem if k.startswith(s["run"] + " ") and k not in calls]:
        del mem[k]
    out = {}
    try:
        f = read(s) if calls else {}
    except Exception as e:  # noqa: BLE001  the wait stays in the quiet record, with the cause
        return {c[0]: {"ticks": None, "silent": None, "why": "%s: %s" % (type(e).__name__, e)} for c in calls.values()}
    for k, (cid, began, _cmd, _limit) in calls.items():
        m = mem.setdefault(k, {"games": {}, "files": f["files"], "sign": max([began] + [t for _, t in f["files"].values()])})
        moved = [t for p, (n, t) in f["files"].items() if m["files"].get(p) != [n, t]]
        for g, now_ in f["tally"].items():
            if not now_ or now_[3] < began:
                continue
            _, to, ticks, wrote = now_
            start = to - ticks                       # the same number for the whole of one stretch
            was = m["games"].get(g)
            if not was:                              # what of this stretch came before the command is not known: count from here
                was = m["games"][g] = {"start": start, "ticks": ticks, "base": ticks, "longest": 0}
            elif was["start"] != start or ticks < was["ticks"]:
                was.update(start=start, base=0)
            was.update(ticks=ticks, longest=max(was["longest"], ticks - was["base"]))
            moved.append(wrote)
        work = f.get("work")                         # None: not read; a recorded reading of the replay holds none
        if work:
            was = m.get("work")
            if not was:                              # one reading compares with nothing: the silence is counted from it
                moved.append(now)
            elif sum(t - was[1][p] for p, t in work.items() if p in was[1]) >= WORK_CORE * (now - was[0]) > 0:
                moved.append(now)
            m["work"] = [now, work]
        for g, (tick, at) in f.get("clock", {}).items():
            was = m.setdefault("clock", {}).get(g)
            if at < began:
                continue
            if was and tick != was["tick"]:              # the game moves, and a script of the run still asks it: a dead script or a frozen game does neither
                moved.append(at)
            if not was or not 0 <= tick - was["tick"] <= SPEED * (at - was["at"]):       # another save or a new map
                was = m["clock"][g] = {"start": tick, "longest": was["longest"] if was else 0}
            was.update(tick=tick, at=at, longest=max(was["longest"], tick - was["start"]))
        m["sign"], m["files"] = min(now, max([m["sign"]] + moved)), f["files"]
        unread = f["unread"] if f["output"] and f.get("work", {}) is None else None      # the output or the log goes first: it says more
        out[cid] = {"ticks": max((g["longest"] for g in {**m.get("clock", {}), **m["games"]}.values()), default=None),      # a counted step goes before the clock
                    "silent": now - m["sign"] if f["output"] and not unread else None, "unread": unread, "why": None}
    return out


def wait_cases(s, now, ended, seen=None):
    """The cases of one live run `s` {run, kind, path, holds}. `ended`: {key: same} of the sleeps ended before.
    `seen`: follow()'s answer, what each open command did; without it the game time of a wait reads as not read."""
    LW, out, sits = long_wait(), [], []
    for cid, t, cmd, limit in open_calls(s["path"], now):
        if now - t < LW.BLIND_SLEEP_S or LW.LOCK_WAIT.search(cmd):
            continue
        if LW.sleeps(cmd) < LW.BLIND_SLEEP_S:
            sits.append((cid, t, limit, "for %d min now in `%s`" % ((now - t) // 60, " ".join(cmd.split())[-160:])))      # cut-ok: a display; the end says what it waits for
            continue
        same = "%s %s" % (s["run"], hashlib.sha1(cmd.encode()).hexdigest()[:8])
        c = {"run": s["run"], "since": t + LW.BLIND_SLEEP_S, "began": t, "cmd": cmd, "same": same, "act": "TOLD"}
        short = " ".join(cmd[max(cmd.find("sleep "), 0):].split())[:110]                 # cut-ok: a display; the transcript holds the command
        if "SLEEP %s %s" % (s["run"], cid) in ended:         # this very call: its sleep is over, its next part works
            continue
        if same in ended.values():
            c.update(kind="SLEEP AGAIN", key="SLEEP AGAIN " + same, text="%s started the same long sleep again after the "
                     "watcher ended it once; it was left alone: `%s`" % (s["run"], short))
        else:
            c.update(kind="SLEEP", key="SLEEP %s %s" % (s["run"], cid), text="%s sat in one sleep for %d min: `%s`"
                     % (s["run"], (now - t) // 60, short))
        out.append(c)
    w = waited(s, now) if s["holds"] and sits else None
    if w and w["seconds"] > LW.HOUR_S / 2 and not w["lock"] and not w["on"].startswith("nothing"):      # "nothing": its turn had ended
        found = [wait_case(s, now, w, (seen or {}).get(x[0]) or {}, *x) for x in sits]
        out.append(next((c for c in found if c["act"] == "TOLD"), found[-1]))
    return out


def wait_case(s, now, w, did, cid, began, limit, where):
    """One long command of a run that holds a game: told when game days pass or when it hangs, else a line of the quiet record."""
    session = "%s %s" % (s["run"], os.path.basename(s["path"])[:-6])
    c = {"run": s["run"], "since": now, "act": "TOLD"}
    ticks, silent = did.get("ticks"), did.get("silent")
    days = None if ticks is None else ticks / long_wait().DAY
    if days is not None and days > PLAY_DAYS:
        return dict(c, kind="GAME DAYS", key="GAME DAYS " + session, text="%s holds a game and let %.1f game days pass in one "
                    "stretch of one command, %s. A review plays two or three days; tell it to project the rest from what it has measured" % (s["run"], days, where))
    if silent is not None and silent >= HANG_S and not (limit and now < began + limit <= now + TICK_S):
        return dict(c, kind="WAIT HANGS", key="WAIT HANGS %s %s" % (s["run"], cid), text="%s holds a game, and its command shows no sign "
                    "of work: its output, the game's log, the count of game steps and the game's clock have not changed for %d min, no process of the "
                    "command that lasts from one look to the next has worked, and the run has not acted, %s" % (s["run"], silent // 60, where))
    said = "its game time could not be read (no step was counted and no call read the clock since the command began)" if days is None else "%.1f game days in its longest stretch" % days
    if silent is not None:
        said += ", last sign of work %d min ago" % (silent // 60)
    elif did.get("unread"):
        said += ", the processor time of its command could not be read (%s)" % did["unread"]
    else:
        said += ", its output could not be read"
    said += " (%s)" % did["why"] if did.get("why") else ""
    return dict(c, kind="WAIT", act="NOTED", key="WAIT " + session, note=said, text="%s holds a game and waited %d of its last 60 min on its own "
                "work, %s: %s" % (s["run"], w["seconds"] // 60, where, said))


def table():
    """{pid: (ppid, age in seconds, argv text)} of this machine."""
    out = {}
    for ln in run_cmd(["ps", "-eo", "pid=,ppid=,etimes=,args="]).splitlines():
        p = ln.split(None, 3)
        if len(p) == 4:
            out[int(p[0])] = (int(p[1]), int(p[2]), p[3])
    return out


def find_sleep(procs, roots, age, cmd):
    """-> the pids of the sleeps that this command runs: below the run's process, in a Claude shell as old as the call."""
    hits, floor = [], long_wait().BLIND_SLEEP_S
    units = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}
    for pid, (ppid, _age, args) in procs.items():
        m = re.fullmatch(r"(?:\S*/)?sleep (\d[\d.]*)([smhd]?)", args)
        if not m or float(m.group(1)) * units[m.group(2)] < floor:
            continue
        if not re.search(r"\bsleep\s+%s(?![\d.smhd])" % re.escape(m.group(1) + m.group(2)), cmd):
            continue
        above, p = [], ppid
        while p in procs and p not in above:
            above.append(p)
            p = procs[p][0]
        in_run = [i for i, x in enumerate(above) if x in roots]
        if not in_run:
            continue
        shells = [p for p in above[:in_run[-1] + 1] if "shell-snapshots" in procs[p][2]]
        if not shells or abs(procs[shells[-1]][1] - age) > SHELL_AGE_S:
            continue
        if not any("game_lock.py run" in procs[p][2] for p in above[:above.index(shells[-1])]):    # else this sleep holds a game
            hits.append(pid)
    return hits


def say_in_output(pid, text):
    """Write `text` where the sleep's own output goes: the run reads it as the answer of its command. True when written."""
    try:
        with open("/proc/%d/fdinfo/1" % pid) as fh:
            flags = int(re.search(r"flags:\s*(\d+)", fh.read()).group(1), 8)
        if not flags & os.O_APPEND:          # another open file of the same place would be written over
            return False
        with open("/proc/%d/fd/1" % pid, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
        return True
    except (OSError, AttributeError, ValueError):
        return False


def end_sleep(s, c, now, procs=table):
    """End the sleep of case `c` and leave the run alive. -> the case with what was done; None when the sleep is over."""
    note = ("JOB WATCHER ended this long sleep (`%s`). Your run goes on. Do not start the sleep again: measure for a short "
            "time and project the number, or wait with a loop that ends when your script ends."
            % " ".join(c["cmd"].split())[:200])             # cut-ok: a display; the run knows its command
    ended, in_output, stop = [], False, time.time() + 30
    while time.time() < stop:
        hits = [p for p in find_sleep(procs(), s["roots"], time.time() - c["began"], c["cmd"]) if p not in ended]
        if len(hits) != 1:
            break
        if not ended:
            in_output = say_in_output(hits[0], note)
        with contextlib.suppress(ProcessLookupError):
            os.kill(hits[0], signal.SIGTERM)
        ended.append(hits[0])
        time.sleep(1)                        # the command's next part starts; it may be the next long sleep
    if not ended and not hits and time.time() - c["began"] >= long_wait().sleeps(c["cmd"]):
        return None                          # the command's next part works now
    if not ended:
        return dict(c, act="TOLD", text=c["text"] + ". The watcher ended nothing: it found %d matching processes" % len(hits))
    inbox = os.path.join(s["folder"] or "", "inbox")
    if s["folder"] and os.path.isdir(inbox):
        name = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(now)) + "_job_watch_ended_a_sleep.md"
        with open(os.path.join(inbox, name), "w", encoding="utf-8") as fh:
            fh.write(note + "\n")
    elif not in_output:
        c = dict(c, text=c["text"] + ". The run could not be told why")
    return dict(c, act="ENDED")


def held_games(runner=subprocess.run):
    """The holders of this machine's games: [{game, purpose, role_unit}]."""
    d = json.loads(run_cmd([sys.executable, os.path.join(HERE, "game_lock.py"), "query", "all", "--json"], runner))
    return [g for g in d["games"] + d.get("headless", []) if g.get("state") == "HELD"]


def sessions(now, runner=subprocess.run):
    """-> (the live runs of this machine, [what could not be read])."""
    out, blind, held, LW = [], [], held_games(runner), long_wait()
    for meta in glob.glob(os.path.join(HANSOLO, "runs", "*", "metrics", "loop.json")):
        folder = os.path.dirname(os.path.dirname(meta))
        paths = sorted(p for p in glob.glob(folder + "/metrics/*.jsonl") if re.search(r"_s\d+\.jsonl$", p))
        if not LW.live(folder) or not paths:
            continue
        try:
            with open(os.path.join(folder, "LABEL"), encoding="utf-8") as fh:
                label = fh.read().strip()
            with open(meta, encoding="utf-8") as fh:
                pid = json.load(fh).get("pid")
        except (OSError, ValueError) as e:
            blind.append("%s: %s" % (os.path.basename(folder), e))
            continue
        mine = re.compile(re.escape(label) + r"(?!\w)")
        games = [g["game"] for g in held if mine.match(str(g.get("purpose")))]
        out.append({"run": os.path.basename(folder), "kind": "HanSolo", "path": paths[-1], "folder": folder,
                    "roots": {pid} - {None}, "holds": bool(games), "games": games})
    import detached_helper as DH
    import run_alive as RA
    units = run_cmd(["systemctl", "--user", "list-units", "--plain", "--no-legend", "--state=active,activating", "rm-detached-*.service"], runner)
    for unit in re.findall(r"^(\S+)\.service", units, re.M):
        try:
            rec, pids = DH.read_record(unit), RA.cgroup_pids(unit, runner)
            if rec and pids:
                games = [g["game"] for g in held if g.get("role_unit") == unit]
                out.append({"run": unit, "kind": "detached", "path": str(RA.transcript(rec)), "folder": None,
                            "roots": set(pids), "holds": bool(games), "games": games})
        except Exception as e:  # noqa: BLE001  one unreadable run never hides the others
            blind.append("%s: %s" % (unit, e))
    return out, blind


def runs_here(now, act=False, runner=subprocess.run):
    """This machine's cases. With act, long sleeps are ended; the ended ones of the last day come again, in case an answer was lost."""
    os.makedirs(LOCAL, exist_ok=True)
    path = os.path.join(LOCAL, "ended.json")
    with open(path + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        kept = [c for c in read_json(path, []) if now - c["since"] < 86400]
        found, mem_path = [], os.path.join(LOCAL, "waits.json")
        live, blind = sessions(now, runner)
        mem = {k: m for k, m in read_json(mem_path, {}).items() if any(k.startswith(s["run"] + " ") for s in live if s["holds"])}
        for s in live:
            try:
                for c in wait_cases(s, now, {k["key"]: k["same"] for k in kept}, follow(s, now, mem) if s["holds"] else None):
                    if act and c["kind"] == "SLEEP":
                        c = end_sleep(s, c, now)
                        if c is None:
                            continue
                        if c["act"] == "ENDED":
                            kept.append(c)
                            write_json(path, kept)
                            continue
                    found.append(c)
            except Exception as e:  # noqa: BLE001  one unreadable run never hides the others
                blind.append("%s: %s: %s" % (s["run"], type(e).__name__, e))
        if act:
            write_json(mem_path, mem)
    if blind:
        found.append({"kind": "BLIND", "run": "-", "key": "", "text": "; ".join(blind), "since": now, "act": "TOLD"})
    return found + kept


# --------------------------------------------------------------------------------- queues, accounts, steps and claims

def aged(seen, key, true, now, need):
    """True when `true` has held at each look for `need` seconds. `seen` keeps the first time."""
    if not true:
        seen.pop(key, None)
        return False
    return now - seen.setdefault(key, now) >= need


def art_cases(f, seen, now):
    """f: {pending, active, feeder, back, daemon, covered}, the art queue as it stands."""
    out = []
    empty = f["pending"] + f["active"] == 0 and f["feeder"] != "active"
    if aged(seen, "art empty", empty, now, QUEUE_S):
        t = seen["art empty"]
        out.append({"kind": "ART QUEUE EMPTY", "run": "art queue", "key": "ART QUEUE EMPTY %d" % t, "since": t + QUEUE_S, "act": "TOLD",
                    "text": "the art queue has been empty since %s, and its feeder %s is stopped (%s). The drawing allowance is "
                    "not used. Fill the queue, or start the feeder: systemctl --user start %s" % (pacific(t), FEEDER, f["back"], FEEDER)})
    dead = f["pending"] > 0 and f["daemon"] in ("inactive", "failed") and not f["covered"]
    if aged(seen, "art stopped", dead, now, QUEUE_S):
        t = seen["art stopped"]
        c = {"kind": "ART QUEUE STOPPED", "run": "art queue", "key": "ART QUEUE STOPPED %d" % t, "since": t + QUEUE_S, "act": "TOLD",
             "text": "%d pictures waited and the drawing service %s was %s since %s" % (f["pending"], DAEMON, f["daemon"], pacific(t))}
        if now - t < 2 * QUEUE_S:
            c["start"] = DAEMON
        else:
            c.update(key=c["key"] + " still", text=c["text"] + "; the watcher's start did not help")
        out.append(c)
    return out


def torn_cases(paths, seen, now):
    """A torn line in a file that several programs append to: a record was covered by another one, and is lost."""
    import shared_append
    out = []
    for p in paths:
        if not os.path.exists(p):
            continue
        name = os.path.relpath(p, DATA) if p.startswith(DATA) else os.path.basename(p)
        was = seen.get("torn " + name) or {"at": 0, "n": 0, "since": 0}
        new, at, start = shared_append.torn_since(p, was["at"])
        n = new + (was["n"] if start else 0)
        seen["torn " + name] = is_ = {"at": at, "n": n, "since": now if n > was["n"] else was["since"]}
        if n:
            restore = "python3 src/RimMandrake/Utils/artpipe/artreg.py restore --apply; then " if name.endswith("registry.jsonl") else ""
            out.append({"kind": "TORN RECORDS", "run": name, "key": "TORN RECORDS %s %d" % (name, is_["since"]), "since": is_["since"],
                        "act": "TOLD", "text": "%s holds %d torn line%s: each marks a lost record. Find the program that writes it without "
                        "shared_append.py. Repair: %spython3 src/RimMandrake/Utils/shared_append.py drop-torn %s" % (
                            name, n, "s" if n > 1 else "", restore, p)})
    return out


def behind(log):
    """How many pictures were drawn on Archmagi since the last one from Guardian, in the end of the daemon's record."""
    with open(log, "rb") as fh:
        fh.seek(max(0, os.path.getsize(log) - 400000))
        rows = fh.read().decode(errors="replace").splitlines()[::-1]
    n = 0
    for ln in rows:
        try:
            r = json.loads(ln)
            if r["status"] == "ok" and r["channel"] == "codex":
                if r.get("drawn_on"):
                    break
                n += 1
        except (ValueError, KeyError, TypeError):
            continue
    return n


def away_cases(f, seen, now):
    """f: {pending, daemon, away, covered, behind}: Guardian's part of the drawing."""
    if not f["pending"] or f["covered"]:
        f = dict(f, away="", behind=0)
    out, kind = [], "GUARDIAN DRAWS NOTHING"
    if aged(seen, "art guardian", f["away"] in ("inactive", "failed"), now, QUEUE_S):
        t = seen["art guardian"]
        c = {"kind": kind, "run": "art queue", "key": "%s %d" % (kind, t), "since": t + QUEUE_S, "act": "TOLD",
             "text": "%d pictures waited and Guardian's drawing service %s was %s since %s" % (f["pending"], AWAY, f["away"], pacific(t))}
        if now - t < 2 * QUEUE_S:
            c["start"] = AWAY
        else:
            c.update(key=c["key"] + " still", text=c["text"] + "; the watcher's start did not help")
        out.append(c)
    idle = f["away"] == "active" and f["daemon"] == "active" and f["behind"] >= BEHIND
    if aged(seen, "art guardian idle", idle, now, QUEUE_S):
        t = seen["art guardian idle"]
        out.append({"kind": kind, "run": "art queue", "key": "%s idle %d" % (kind, t), "since": t + QUEUE_S, "act": "TOLD",
                    "text": "%s runs on Guardian, but Archmagi drew the last %d pictures alone. Ask it why, on Archmagi: python3 "
                    "src/RimMandrake/Utils/artpipe/awaydraw.py ready stevedesktop-wsl" % (AWAY, f["behind"])})
    return out


def account_cases(accounts, now):
    """accounts: the burn state of the account plan (`./acct burn-mode`); `on` means that its reset would erase points."""
    out = []
    for name, a in sorted(accounts.items()):
        if a["state"] == "on":
            reset = epoch(a["ends"])
            out.append({"kind": "ACCOUNT", "run": name, "key": "ACCOUNT %s %s" % (name, pacific(round(reset / 3600) * 3600)),
                        "since": now, "act": "TOLD", "text": "account %s resets %s, and about %d points of its week would end unused. "
                        "Give it work that fits it" % (name, pacific(reset), a["at_risk_pts"])})
    return out


# shared_queue.py's words when another job took the game between the look and the move
GAME_TAKEN = ("REFUSED: %s is no free game offered to ", "NOT MOVED: %s could not be kept: not free for a move now")


def move_said(log):
    """-> the line of a move's output that says how it ended, else its last line; "" when it wrote nothing."""
    try:
        with open(log, encoding="utf-8", errors="replace") as fh:
            lines = [ln.strip() for ln in fh if ln.strip()]
    except FileNotFoundError:
        return ""
    ends = ("MOVED:", "NOT MOVED:", "REFUSED:", "UNKNOWN:")          # shared_queue.py's own words
    return next((ln for ln in reversed(lines) if ln.startswith(ends)), lines[-1] if lines else "")


def game_moves(view, now, root, fx, known, would=None):
    """Start the move of each starved run into a free game, and judge the moves that were started before. -> the cases.
    `view`: shared_queue.look's {starved, waiters}; it alone says which game is free (not his OWNER hold, not a ./pipe stop),
    and its `move` asks again before it acts. `known`: the keys of the cases already in the record. `would`: a dict makes
    this a look that starts and writes nothing; it takes {run: game}.
    moves.json holds one record for a run, from the start of its move until the wait that caused it is over."""
    path = os.path.join(root, "moves.json")
    moves = read_json(path, {})
    for m in moves.values():
        if m["ended"] is None and not fx["under_way"](m["unit"]):
            said = move_said(m["log"])
            m.update(ended=now, said=said or "it wrote nothing")
    waits = {w["run"]: w["since"] for w in view["waiters"] if w.get("run") and w.get("why_not") != "it holds a game"}
    for run, m in list(moves.items()):
        if m["ended"] is None or now - m["ended"] < MOVE_CHECK_S or waits.get(run) == m["since"]:
            continue
        said = "MOVED" if m["said"].startswith("MOVED:") else "MOVE FAILED"
        if "%s %s %d" % (said, run, m["at"]) in known:      # a line that could not be written stays owed
            del moves[run]
    busy = {m["to"] for m in moves.values() if m["ended"] is None}
    for w in view["starved"]:
        game = next((t["game"] for t in w["targets"] if t["game"] not in busy), None)
        if w["run"] in moves or not game:
            continue
        busy.add(game)
        if would is not None:
            would[w["run"]] = game
            continue
        unit = "rm-job-watch-move-%s-%d" % (w["run"], now)
        m = moves[w["run"]] = {"to": game, "since": w["since"], "waited_min": w["waited_s"] // 60, "at": now, "unit": unit,
                               "log": os.path.join(root, "moves", unit + ".log"), "ended": None}
        os.makedirs(os.path.dirname(m["log"]), exist_ok=True)
        write_json(path, moves)         # before the start: a tick that dies here never starts this move a second time
        try:
            fx["move"](w["run"], game, unit, m["log"])
        except Exception as e:  # noqa: BLE001  a move that cannot start is a failed move, with its cause
            m.update(ended=now, said="it did not start: %s: %s" % (type(e).__name__, e))
    out = []
    for run, m in list(moves.items()):
        if m["ended"] is None:
            continue
        name = "%s %d" % (run, m["at"])
        still = waits.get(run) == m["since"]        # the same wait: a moved run's kept place carries its `since`
        case = {"run": run, "since": m["ended"], "act": "TOLD"}
        if m["said"].startswith("MOVED:"):
            out.append(dict(case, kind="MOVED", act="MOVED", key="MOVED " + name, text="%s had waited %d min for a game; "
                            "the watcher moved it to %s" % (run, m["waited_min"], m["to"])))
            if still and now - m["ended"] >= MOVE_CHECK_S:
                out.append(dict(case, kind="STILL STARVED", key="STILL STARVED " + name, text="%s still waits for a game %d min "
                                "after the watcher moved it to %s. Look: python3 ~/hansolo/harness/shared_queue.py look"
                                % (run, (now - m["ended"]) // 60, m["to"])))
        elif not still and m["said"].startswith("REFUSED:"):        # refused before any act, and the wait is over
            out.append(dict(case, kind="MOVE NOT NEEDED", act="REFUSED", key="MOVE NOT NEEDED " + name, text="%s waits no more "
                            "for the game it waited for, and its move to %s did nothing: %s" % (run, m["to"], m["said"])))
            del moves[run]
        elif m["said"].startswith(tuple(x % m["to"] for x in GAME_TAKEN)):      # the run was not touched: the next free game is a new try
            out.append(dict(case, kind="GAME TAKEN", act="REFUSED", key="GAME TAKEN " + name, text="%s was taken before %s could be "
                            "moved to it. The run waits on, and the next free game is tried: %s" % (m["to"], run, m["said"])))
            del moves[run]
        else:
            out.append(dict(case, kind="MOVE FAILED", key="MOVE FAILED " + name, text="the watcher's move of %s to %s failed: "
                            "%s. It does not try this wait again. Its output: %s" % (run, m["to"], m["said"][:400], m["log"])))      # cut-ok: a display; the named file holds it whole
    if would is None:
        write_json(path, moves)
    return out


def step_cases(rows, sign, now):
    """rows: next_step.py's own; it drops the mods that are not active. sign(builder, since) -> the last commit with work."""
    out = []
    for r in rows:
        who = "%s (%s)" % (r["mod"], r["step"])
        if r["state"] in ("person", "later", "blind") and r.get("due") and now - r["due"] >= STEP_S:
            out.append({"kind": "STEP NOT TAKEN", "run": r["builder"], "key": "STEP NOT TAKEN %s %s" % (r["builder"], r["key"]),
                        "since": r["due"] + STEP_S, "act": "TOLD",
                        "text": "the next step of %s has been due since %s and did not start: %s" % (who, pacific(r["due"]), r["why"])})
        elif r["state"] == "claimed" and r.get("claimed_at") and now - r["claimed_at"] >= CLAIM_S:
            last = sign(r["builder"], r["claimed_at"])
            if now - (last or r["claimed_at"]) >= CLAIM_S:
                out.append({"kind": "CLAIM SILENT", "run": r["builder"], "since": (last or r["claimed_at"]) + CLAIM_S, "act": "TOLD",
                            "key": "CLAIM SILENT %s %d" % (r["builder"], r["claimed_at"]),
                            "text": "the step of %s is claimed since %s, and there is no sign in the shared records since %s (work that "
                            "nobody has landed does not show there): %s" % (who, pacific(r["claimed_at"]), pacific(last or r["claimed_at"]), r["why"])})
    return out


def last_sign(builder, since, repo=HANSOLO):
    """The time of the last commit after `since` that touched the builder's folder outside its inbox, or None."""
    s = run_cmd(["git", "-C", repo, "log", "-1", "--format=%ct", "--since=@%d" % since, "--", "runs/%s" % builder,
                 ":(exclude)runs/%s/inbox" % builder]).strip()
    return int(s) if s else None


def hand_row(row, filed):
    """One start by hand. `filed`: when the ledger first held its ticket, or None."""
    t = epoch(row["started_at"])
    early = filed is not None and t - filed >= FILED_S
    return {"at": t, "job": row["job"], "machine": row["machine"], "unit": row["unit"], "router": "yes" if early else "no",
            "why": "its ticket stood in the ledger %s before the start" % ("%.1f h" % ((t - filed) / 3600)) if early
            else "its ticket was made for this start" if filed is not None else "it had no ticket"}


# ------------------------------------------------------------------------------------------------- the looks and acts

def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, ValueError):     # a damaged file is a missing one: the count of its waits starts again
        return default


def write_json(path, obj):
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1)
        fh.flush()
        os.fsync(fh.fileno())       # Archmagi's Linux stopped on 2026-12-25 and left seen.json as two zero bytes
    os.replace(path + ".tmp", path)


def real_fx(runner=subprocess.run, act=True):
    def off():
        import control
        return control.blocked({"family": FAMILY})

    def far(now):
        out = guardian("cd ~/rm/dispatch && python3 src/RimMandrake/rimflow/job_watch.py runs" + (" --act" if act else ""))
        return json.loads(out[out.index("["):])

    def state(unit, field="ActiveState"):
        r = runner(["systemctl", "--user", "show", "-p", field, "--value", unit], capture_output=True, text=True, timeout=SSH_S)
        if r.returncode or not r.stdout.strip():
            raise OSError("systemctl show %s: %s" % (unit, r.stderr))
        return r.stdout.strip()

    def count(d):
        sys.path.append(os.path.join(REPO, "src/RimMandrake/Utils/artpipe"))
        import vanilla_hold         # a repaint that art:vanilla holds waits for no painter
        from pathlib import Path
        return len(vanilla_hold.drawable(p for p in Path(DATA, "artpipe", d).iterdir() if p.name.endswith(".json")))

    def guardian(cmd):
        import run_host
        return run_cmd(run_host._ssh(run_host.HOSTS[MACHINES[1]], cmd), runner)

    def away():
        import control
        return {"pending": count("pending"), "daemon": state(DAEMON), "covered": control.blocked({"unit": AWAY}),
                "away": guardian("systemctl --user show -p ActiveState --value " + AWAY).split()[-1],
                "behind": behind(os.path.join(DATA, "artpipe", "throughput.jsonl"))}

    def start(unit):
        return guardian("systemctl --user start " + unit) if unit == AWAY else run_cmd(["systemctl", "--user", "start", unit], runner)

    def art():
        import control
        import timers_guard as TG
        pauses, held = TG.load_pauses(), TG.load_held()
        back = [u for u, names in pauses.items() if FEEDER in names and state(u) == "active"]
        why = state(back[0], "Description") if back else ""
        hold = held.get(FEEDER)
        covered = (control.blocked({"unit": DAEMON}) or held.get(DAEMON)
                   or next((u for u, names in pauses.items() if DAEMON in names and state(u) == "active"), None))
        return {"pending": count("pending"), "active": count("active"), "feeder": state(FEEDER), "daemon": state(DAEMON),
                "covered": covered, "back": "held until %s: %s" % (hold["until"], hold["why"]) if hold else
                "%s starts it again; %s" % (back[0], why if why.startswith("paused: ") else "no reason was recorded") if back else "nothing will start it again"}

    def accounts():
        return json.loads(run_cmd([os.path.join(REPO, "acct"), "burn-mode"], runner))["accounts"]

    def queue():
        long_wait()
        import shared_queue as SQ
        view = SQ.look([m for m in SQ.load_machines() if m["name"] in MACHINES])
        bad = ["%s: %s" % (n, m.get("why")) for n, m in view["machines"].items() if m.get("blind")]
        if bad:
            raise OSError("; ".join(bad))
        return view

    def move(run, game, unit, log):
        """One move in a unit of its own: it takes minutes, and shared_queue.py asks for no timeout in front of it."""
        import control
        argv = ["--user", "--quiet", "--collect",
                "-p", "KillMode=process",       # start_run.sh may start the tmux server: it must outlive this unit
                "-p", "UnsetEnvironment=GIT_AUTHOR_NAME GIT_AUTHOR_EMAIL GIT_COMMITTER_NAME GIT_COMMITTER_EMAIL",     # the rm- units' commit author is not the moved run's
                "--setenv", "PATH=%s:/usr/local/bin:/usr/bin:/bin" % os.path.expanduser("~/.local/bin"),
                "-p", "StandardOutput=append:" + log, "-p", "StandardError=inherit",
                "--", sys.executable, os.path.join(HANSOLO, "harness", "shared_queue.py"), "move", run, "--to", game, "--apply"]
        r = control.launch_unit(argv, {"family": FAMILY, "unit": unit}, runner=runner, capture_output=True, text=True, timeout=SSH_S)
        if r.returncode:
            raise OSError("%s: %s" % (unit, (getattr(r, "why", None) or r.stderr or "exit %d" % r.returncode).strip()[-200:]))      # cut-ok: a reason; the cause ends it

    def under_way(unit):
        return state(unit) in ("active", "activating", "deactivating", "reloading")

    def steps(now):
        d = read_json(os.path.join(HANSOLO, "state", "next_step.json"), None)
        if d is None or now - d["at"] > d["stale_s"]:
            raise OSError("next_step.py has made no tick since %s" % (pacific(d["at"]) if d else "ever"))
        return step_cases([] if d["off"] else d["rows"], last_sign, now)

    def hands(now):
        done = {r["unit"] for r in read_rows(os.path.join(ROOT, "hand_starts.jsonl"))}
        out = []
        import detached_helper as DH
        for rec in DH.all_records():
            if rec.get("by_program") or rec.get("unit") in done or not 0 <= now - float(rec.get("at") or 0) < 3 * 86400:
                continue
            r = {"job": rec["item"], "unit": rec["unit"], "machine": rec.get("host") or "Archmagi",
                 "started_at": dt.datetime.fromtimestamp(rec["at"], dt.timezone.utc).isoformat()}
            got = runner(["grep", "-rhF", '"id":"%s"' % r["job"], os.path.join(REPO, "infrastructure/state/ledger/events")],
                         capture_output=True, text=True, timeout=SSH_S)
            times = [epoch(json.loads(ln)["ts"]) for ln in got.stdout.splitlines()]
            out.append(hand_row(r, min(times, default=None)))
        return out

    def tell(text, now):
        import detached_helper as DH
        DH.conductor_line(text, now, head="NEEDS CONDUCTOR")      # the tag that run_end_wake.py wakes the window on
    return {"off": off, "here": lambda now: runs_here(now, act, runner), "far": far, "art": art, "away": away, "accounts": accounts, "queue": queue,
            "steps": steps, "torn": lambda: [os.path.join(DATA, p) for p in SHARED], "hands": hands, "tell": tell, "start": start,
            "move": move, "under_way": under_way}


# ------------------------------------------------------------------------------------------------- the record and tick

def read_rows(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            with contextlib.suppress(ValueError):       # a row that a crash cut short, or an empty line
                out.append(json.loads(ln))
    return out


def add_row(path, row):
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def cases(root=ROOT):
    """The record: one row for each case, with the last answer to "was it right"."""
    out = {}
    for r in read_rows(os.path.join(root, "cases.jsonl")):
        if "right" in r and r["key"] in out:
            out[r["key"]]["right"] = r["right"]
        elif "right" not in r:
            out.setdefault(r["key"], r)
    return list(out.values())


def page(root):
    cell = lambda s: str(s).replace("|", "/").replace("\n", " ")  # noqa: E731
    rows, hands = cases(root), read_rows(os.path.join(root, "hand_starts.jsonl"))
    yes = sum(h["router"] == "yes" for h in hands)
    ln = ["# Job watcher: its cases", "",
          "%d cases. ENDED: the watcher ended a sleep. STARTED: it started a stopped service. MOVED: it moved a starved run. "
          "REFUSED: a move did nothing: the run waits no more, or another job took the game. TOLD: it told the Conductor. "
          "NOTED: a wait that is right as it is, or that could not be measured; nobody was woken. "
          "\"Right?\" stays empty until somebody has judged the case." % len(rows), "",
          "| time (Pacific) | run or queue | kind | done | what | right? |", "|---|---|---|---|---|---|"]
    ln += ["| %s | %s | %s | %s | %s | %s |" % tuple(cell(x) for x in (
        pacific(r["at"]), r["run"], r["kind"], r["act"], r["text"], r.get("right", ""))) for r in reversed(rows)]
    ln += ["", "# Starts by hand", "", "%d starts. A program could have made %d: their tickets stood in the ledger for 20 minutes "
           "or more." % (len(hands), yes), "", "| time (Pacific) | job | machine | could a program? | why |", "|---|---|---|---|---|"]
    ln += ["| %s | %s | %s | %s | %s |" % (pacific(h["at"]), cell(h["job"]), h["machine"], h["router"], h["why"])
           for h in sorted(hands, key=lambda h: -h["at"])]
    with open(os.path.join(root, "cases.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(ln) + "\n")


def tick(now, fx, root=ROOT, dry=False):
    """One look. -> the reading, which is also written to root/reading.json."""
    os.makedirs(root, exist_ok=True)
    off = fx["off"]()
    if off:
        reading = {"at": now, "off": off}
        if not dry:
            write_json(os.path.join(root, "reading.json"), reading)
            write_json(os.path.join(root, "ok.json"), {"at": now, "off": off})      # switched off by order is not broken
        return reading
    seen, found, blind = read_json(os.path.join(root, "seen.json"), {}), [], {}
    book = os.path.join(root, "cases.jsonl")
    known, would = {c["key"] for c in cases(root)}, {} if dry else None

    def look(name, fn):
        try:
            got = fn()
            unread = [c["text"] for c in got if c["kind"] == "BLIND"]
            found.extend(c for c in got if c["kind"] != "BLIND")
        except Exception as e:  # noqa: BLE001  each look stands alone; the cause is said
            unread = ["%s: %s" % (type(e).__name__, e)]
        if unread:
            blind[name] = "COULD NOT LOOK: " + unread[0]
        if aged(seen, "blind " + name, bool(unread), now, BLIND_S):
            found.append({"kind": "BLIND", "run": name, "key": "BLIND %s %d" % (name, seen["blind " + name]), "since": now, "act": "TOLD",
                          "text": "the watcher has not seen %s since %s. %s" % (name, pacific(seen["blind " + name]), blind[name])})
    look("the runs of Archmagi", lambda: fx["here"](now))
    look("the runs of Guardian", lambda: fx["far"](now))
    look("the art queue", lambda: art_cases(fx["art"](), seen, now))
    look("the drawing on Guardian", lambda: away_cases(fx["away"](), seen, now))
    look("the accounts", lambda: account_cases(fx["accounts"](), now))
    look("the game queue", lambda: game_moves(fx["queue"](), now, root, fx, known, would))
    look("the next steps", lambda: fx["steps"](now))
    look("the shared records", lambda: torn_cases(fx["torn"](), seen, now))
    new = []
    for c in found:
        if c["key"] in known or known.add(c["key"]):
            continue
        new.append(c)
        if dry:
            continue
        try:
            if c.get("start"):
                fx["start"](c["start"])
                c["act"] = "STARTED"
            elif c["act"] == "TOLD":
                fx["tell"]("JOB WATCHER, %s: %s" % (c["kind"], c["text"]), now)
        except Exception as e:  # noqa: BLE001  the case is not in the record, so the next tick does it again
            blind["the act on " + c["key"]] = "FAILED: %s: %s" % (type(e).__name__, e)
            continue
        add_row(book, {k: c[k] for k in ("kind", "run", "key", "since", "act", "text", "same") if k in c} | {"at": now})
        if c["kind"] == "SLEEP AGAIN":
            for old in cases(root):
                if old["kind"] == "SLEEP" and old.get("same") == c["same"]:
                    add_row(book, {"key": old["key"], "right": "no: the run started the same sleep again", "at": now})
    reading = {"at": now, "off": None, "blind": blind, "open": [c["key"] for c in found], "new": [c["key"] for c in new],
               "quiet": {c["run"]: c["note"] for c in found if c["act"] == "NOTED"}}      # wake_screen.py shows them
    if dry:
        return dict(reading, text=[c["text"] for c in new], would_move=would)
    try:
        for h in fx["hands"](now):
            if h["unit"] not in {r["unit"] for r in read_rows(os.path.join(root, "hand_starts.jsonl"))}:
                add_row(os.path.join(root, "hand_starts.jsonl"), h)
    except Exception as e:  # noqa: BLE001
        blind["the starts by hand"] = "COULD NOT LOOK: %s: %s" % (type(e).__name__, e)
    write_json(os.path.join(root, "seen.json"), seen)
    write_json(os.path.join(root, "reading.json"), reading)
    if not blind:
        write_json(os.path.join(root, "ok.json"), {"at": now})      # the live promise reads its age
    page(root)
    return reading


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    for v in ("tick", "look", "show"):
        sub.add_parser(v)
    sub.add_parser("runs").add_argument("--act", action="store_true")
    p = sub.add_parser("right")
    p.add_argument("case")
    p.add_argument("answer", choices=("yes", "no"))
    p.add_argument("--why", default="")
    a = ap.parse_args(argv)
    now = time.time()
    if a.verb == "runs":
        print(json.dumps(runs_here(now, a.act)))
        return 0
    if a.verb == "show":
        print(json.dumps(read_json(os.path.join(root, "reading.json"), "no tick yet"), indent=1))
        print(os.path.join(root, "cases.md"))
        return 0
    if a.verb == "right":
        hits = [c["key"] for c in cases(root) if a.case in c["key"]]
        if len(hits) != 1:
            print("%d cases carry %r in their name; name one:\n%s" % (len(hits), a.case, "\n".join(hits or [c["key"] for c in cases(root)])))
            return 1
        add_row(os.path.join(root, "cases.jsonl"), {"key": hits[0], "right": a.answer + (": " + a.why if a.why else ""), "at": now})
        page(root)
        return 0
    if a.verb == "tick" and socket.gethostname().lower() != MACHINES[0]:
        print("the tick runs on Archmagi only; this machine answers `runs`")
        return 2
    r = tick(now, real_fx(act=a.verb == "tick"), root, dry=a.verb == "look")
    print(json.dumps(r, indent=1))
    return 1 if r.get("blind") else 0


if __name__ == "__main__":
    sys.exit(main())
