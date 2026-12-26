#!/usr/bin/env python3
"""run_alive.py: a detached run's sign of life and its mod lease come from the running process, not from the agent's hand
(RIMMANDRAKE_TIE_LIFE_SIGN_TO_PROCESS_484_HAND_NOTES; page design/specs/2026-11-23-run-alive/boundary.md).

    run_alive.py beat            one look at every live run (rm-run-alive.timer, every 5 min). exit 0 looked, 1 could not;
                                 then the lane look: each `codex_lane.py work` job of this machine (WORKS, UNDECIDED,
                                 NO SIGN OF WORK or FROZEN, with its evidence)
    run_alive.py beat --dry      decide and print; renew nothing, end nothing, write nothing
    run_alive.py show            the last reading
    run_alive.py lanes           this machine's lane looks of the last hour, one JSON line: what another host's beat
                                 relays (relay_host_lanes; Guardian holds a local log.md that no Conductor window reads)

Its look at a detached run launches nothing, stops nothing, files nothing and writes no rimflow note. The lane look's only
acts are one NEEDS CONDUCTOR line per hung job (with its hand-off record, writer run_alive) and the end of a Windows
child that never ran; worker hosts suppress local lane-look log writes, and Archmagi's lane relay writes that one line
in Archmagi's Conductor log (page §PROMISES). It renews a live run's mod lease with the
run's own writer and token, in the run's own clone, and keeps `<unit>.alive.json` beside the run record.
"""
import argparse
import base64
import glob
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import detached_helper as DH  # noqa: E402
import game_names as GN  # noqa: E402
import modledger  # noqa: E402
import spend_talk  # noqa: E402

BEAT_S = 1200       # the page's LIMITS name each number's danger
# budget: danger=a hung run keeps its lease; ends no work: the silence bound of a progress guard, above the longest call that
# budget: the harness allows (7200 s): the lease is not renewed
SILENCE_S = 7500
# budget: danger=a brief with no renewal lines while no program renews; ends no work: the reading says that the timer is not
# budget: live
LIVE_S = 3600
# budget: danger=a young run reads as gone; ends no work: the run reads blind, not gone
START_S = 120
CMD_S = 300  # budget: class=rimflow
TAIL = 1 << 20      # the last message is looked for in the last MB first, then in the whole file: speed, not a cut
SHELL_MARK = "/shell-snapshots/"
DEAD = DH.DEAD_STATES
ENDED = {"argv": [], "ppid": 0}     # a process that ended, reaped or not, has no command line


class CouldNotLook(Exception):
    """A fact could not be read; its text is the cause."""


# ---- the decision ------------------------------------------------------------------------------------------------

def decide(f, beat_s=BEAT_S, silence_s=SILENCE_S):
    """-> {"act": "renew"|"wait"|"lapse"|"blind", "why"}. The facts are the acceptance script's contract. Pure."""
    def out(act, why):
        return {"act": act, "why": why}
    st = f.get("unit_state")
    if st == "remote":
        return out("blind", "could not look: it runs on %s, not on this machine" % GN.show_machine(f.get("host")))
    if st == "inactive":
        return out("lapse", "gone: its unit is not running")
    if st != "active":
        return out("blind", "could not look: the unit's state could not be read (%s)" % st)
    if f.get("proc_alive") is None:
        return out("blind", "could not look: the run's process could not be read")
    if not f["proc_alive"]:
        return out("lapse", "gone: its unit is up and its claude process is not")
    silent = f.get("silent_s")
    if silent is None:
        return out("blind", "could not look: its transcript could not be read")
    said = "alive: its transcript grew %d s ago" % silent
    if silent > silence_s:
        if f.get("child_running") is None:
            return out("blind", "could not look: silent %d s, and whether it runs a command could not be read" % silent)
        if not f["child_running"]:
            return out("lapse", "hung: silent %d s (past %d s) with no command running" % (silent, silence_s))
        said = "alive: silent %d s, and its command runs (a long wait)" % silent
    since = f.get("since_beat_s")
    if since is not None and since < beat_s:
        return out("wait", "%s; the last beat was %d s ago" % (said, since))
    return out("renew", said)


# ---- the line ----------------------------------------------------------------------------------------------------

def _flat(text):
    return " ".join(spend_talk.strip(text).split())


def line(unit, last_text, commits, now):
    """-> "ALIVE: ..." from the run's own last message ("" = looked, none; None = could not look) and its commits (a list
    of "<sha> <subject>"; None = could not look). The run's words, less any spend sentence; no judgement of its own."""
    if last_text is None:
        msg = "its last message: could not look"
    elif not last_text.strip():
        msg = "no message yet (looked)"
    else:
        msg = _flat(last_text)
        msg = 'its last message: "%s"' % msg if msg else "its last message held only words this line does not carry"
    if commits is None:
        com = "its commits: could not look"
    elif not commits:
        com = "its commits: none (looked)"
    else:
        com = "its commits: " + "; ".join(_flat(c) or c.split(" ")[0] for c in commits)
    return "ALIVE: %s at %s. %s. %s" % (unit, time.strftime("%Y-%m-%d %-I:%M %p %Z", time.localtime(now)), msg, com)


# ---- the lease ---------------------------------------------------------------------------------------------------

def lease_env(rec):
    env = rec.get("env") if isinstance(rec.get("env"), dict) else {}
    w, t = env.get("RM_MODLEDGER_WRITER") or "", env.get("RM_MODLEDGER_TOKEN") or ""
    return (w, t) if w.startswith("HOLDER.") and t else (None, None)


def mod_of(rec):
    """-> the mod of the run's lease: RM_CONTROL_MOD, else the one mod of its clone whose DISPATCH shard grants the lease;
    None when no shard or more than one does."""
    env = rec.get("env") if isinstance(rec.get("env"), dict) else {}
    if env.get("RM_CONTROL_MOD"):
        return env["RM_CONTROL_MOD"]
    w, _ = lease_env(rec)
    hits = set()
    for p in glob.glob(os.path.join(rec.get("clone") or "", "design", "concepts", "*", "ledger", "DISPATCH.jsonl")):
        with open(p, encoding="utf-8", errors="replace") as fh:
            for e in _events(fh.read()):
                if e.get("kind") == "lease.grant" and "HOLDER.%s" % (e.get("body") or {}).get("lease") == w:
                    hits.add(e.get("mod"))
    return hits.pop() if w and len(hits) == 1 else None


def renew(rec, append):
    """-> "renewed" | "no lease" | "refused: <why>". append(mod, writer, token) is called once, for a run with a lease."""
    w, t = lease_env(rec)
    if not w:
        return "no lease"
    try:
        mod = mod_of(rec)
        if not mod:
            return "refused: the run's env names a lease and no mod, and no one shard of its clone grants %s" % w
        append(mod, w, t)
    except Exception as e:  # noqa: BLE001  any raise is a refusal with its cause, never a renewal
        return "refused: %s" % (str(e).strip() or type(e).__name__)
    return "renewed"


def _events(text):
    out = []
    for ln in (text or "").splitlines():
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if isinstance(e, dict):
            out.append(e)
    return out


def origin_dispatch(mod, runner=subprocess.run, repo=REPO):
    """-> the DISPATCH events of `mod` on origin/main (fetched first; an unreachable origin leaves the last fetch).
    CouldNotLook when git cannot give them."""
    rel = "design/concepts/%s/ledger/DISPATCH.jsonl" % mod
    try:
        runner(["git", "-C", repo, "fetch", "-q", "origin", "main"], capture_output=True, text=True, timeout=CMD_S,
               stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        r = runner(["git", "-C", repo, "show", "origin/main:" + rel], capture_output=True, text=True, timeout=CMD_S,
                   stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("could not read origin's leases of %s: %s" % (mod, e))
    if r.returncode:
        raise CouldNotLook("could not read origin's leases of %s: %s" % (mod, (r.stderr or "").strip()))
    return _events(r.stdout)


def fence_check(origin_events, clone_events, writer, token):
    """Raise when another lease stands above this one, or DISPATCH revoked it, on origin/main or in the clone. Pure."""
    lease = modledger.writer_suffix(writer)
    seen, evs = set(), []
    for e in list(clone_events) + list(origin_events):
        k = e.get("id") or json.dumps(e, sort_keys=True, default=str)
        if k not in seen:
            seen.add(k)
            evs.append(e)
    by, cur = modledger.leases(evs)
    g = by.get(lease)
    if g is None:
        raise modledger.ModLedgerError("lease %r was never granted (looked on origin/main and in the clone)" % lease)
    if str(g["token"]) != str(token):
        raise modledger.ModLedgerError("stale token %s: lease %r holds token %d" % (token, lease, g["token"]))
    if cur != lease:
        raise modledger.ModLedgerError("stale token %s: lease %r has fenced lease %r" % (token, cur, lease))
    if g["released"]:
        raise modledger.ModLedgerError("lease %r was released" % lease)


def clone_append(rec, runner=subprocess.run, repo=REPO):
    """-> append(mod, writer, token): the run's own clone's `modledger.py append`, as its agent ran it by hand, after the
    fence on origin/main is read. Raises with the cause when it did not write."""
    def go(mod, writer, token):
        clone = rec.get("clone") or ""
        tool = os.path.join(clone, "src", "RimMandrake", "rimflow", "modledger.py")
        if not os.path.isfile(tool):
            raise CouldNotLook("the run's clone holds no modledger.py: %s" % clone)
        fence_check(origin_dispatch(mod, runner, repo), modledger.read(clone, mod), writer, token)
        env = dict({k: v for k, v in os.environ.items() if k != "RM_MODLEDGER_ROOT"}, RM_MODLEDGER_WRITER=writer)
        r = runner([sys.executable or "python3", tool, "append", "--mod", mod, "--writer", writer, "--token", str(token),
                    "--kind", "lease.renew", "--subject", "lease"], cwd=clone, env=env, capture_output=True, text=True,
                   timeout=CMD_S, stdin=subprocess.DEVNULL)
        if r.returncode:
            raise modledger.ModLedgerError("%s" % (((r.stderr or "") + (r.stdout or "")).strip() or
                                                   "modledger append exit %d" % r.returncode))
    return go


# ---- the facts ---------------------------------------------------------------------------------------------------

def unit_fact(state):
    """systemd's ActiveState -> the contract's word. An ending unit is read by its process."""
    if state in DEAD:
        return "inactive"
    return "active" if state in ("active", "activating", "reloading", "deactivating") else "unknown"


def cgroup_pids(unit, runner=subprocess.run, fs="/sys/fs/cgroup"):
    """-> the pids in the unit's control group and the groups below it; [] when it has none. CouldNotLook when systemd or
    the folder cannot be read."""
    try:
        r = runner(["systemctl", "--user", "show", "-p", "ControlGroup", "--value", unit], capture_output=True, text=True,
                   timeout=CMD_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("systemctl show %s: %s" % (unit, e))
    if r.returncode:
        raise CouldNotLook("systemctl show %s: %s" % (unit, (r.stderr or "").strip()))
    cg = (r.stdout or "").strip()
    if not cg:
        return []
    if not os.path.isdir(fs):
        raise CouldNotLook("control group root %s is absent" % fs)
    out = []

    def bad(e):
        if not isinstance(e, FileNotFoundError):    # a group that ended while it was read holds no process
            raise CouldNotLook("control group of %s: %s" % (unit, e))
    for d, _, names in os.walk(fs + cg, onerror=bad):
        if "cgroup.procs" not in names:
            continue
        try:
            with open(os.path.join(d, "cgroup.procs"), encoding="ascii") as fh:
                out += [int(x) for x in fh.read().split()]
        except FileNotFoundError:
            continue
        except ValueError as e:
            raise CouldNotLook("control group of %s: %s" % (unit, e))
        except OSError as e:
            if e.errno == 19:       # ENODEV: the group was removed under the read
                continue
            raise CouldNotLook("control group of %s: %s" % (unit, e))
    return out


def read_proc(pid, proc="/proc"):
    """-> {"argv", "ppid"}; ENDED when the process ended. CouldNotLook when it cannot be read."""
    try:
        with open("%s/%d/cmdline" % (proc, pid), "rb") as fh:
            argv = [a.decode("utf-8", "replace") for a in fh.read().split(b"\0") if a]
        with open("%s/%d/stat" % (proc, pid), encoding="utf-8", errors="replace") as fh:
            rest = fh.read().rsplit(")", 1)[1].split()
        return {"argv": argv, "ppid": int(rest[1])}
    except (FileNotFoundError, ProcessLookupError):
        if not os.path.isdir(proc):
            raise CouldNotLook("process table %s is absent" % proc)
        return ENDED
    except (OSError, ValueError, IndexError) as e:
        raise CouldNotLook("process %d: %s" % (pid, e))


def process_facts(procs):
    """{pid: read_proc's dict} of the run's groups -> (proc_alive, child_running). The run's claude is the one that has no
    claude above it; its command is a descendant shell that names a Claude shell snapshot. A process that ended unreaped has no command line. Pure."""
    def above(p):
        seen = set()
        p = procs[p]["ppid"]
        while p in procs and p not in seen:
            seen.add(p)
            yield p
            p = procs[p]["ppid"]
    claudes = {p for p, d in procs.items() if d["argv"] and os.path.basename(d["argv"][0]) == "claude"}
    tops = {p for p in claudes if not claudes.intersection(above(p))}
    if not tops:
        return False, None
    child = any(any(SHELL_MARK in a for a in d["argv"]) and tops.intersection(above(p)) for p, d in procs.items())
    return True, child


def transcript(rec, projects=None):
    """-> the run's own session transcript: the session it resumes when that one was written in this run, else the first
    one begun in its clone's project folder since the launch. CouldNotLook when there is none."""
    d = DH.project_dir(rec.get("clone") or "", projects)
    at = rec.get("at") or 0
    hits = []
    for p in glob.glob(os.path.join(d, "*.jsonl")):
        try:
            if os.path.getmtime(p) >= at:
                hits.append(p)
        except OSError:
            continue
    if not hits:
        raise CouldNotLook("no transcript in %s written since the launch" % d)
    for p in hits:
        if rec.get("resume_session") and os.path.basename(p) == rec["resume_session"] + ".jsonl":
            return p
    return min(hits, key=lambda p: (_begun(p), p))


def _begun(path):
    """The ISO time of the transcript's first dated line, as text; one with none sorts last."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for i, ln in enumerate(fh):
                m = re.search(r'"timestamp"\s*:\s*"([^"]+)"', ln)
                if m:
                    return m.group(1)
                if i > 200:
                    break
    except OSError:
        pass
    return "~"


def silence(path, now):
    """-> seconds since the transcript, or a subagent's transcript under its session folder, grew."""
    try:
        times = [os.path.getmtime(path)]
    except OSError as e:
        raise CouldNotLook("transcript: %s" % e)
    for p in glob.glob(os.path.join(path[:-len(".jsonl")], "**", "*.jsonl"), recursive=True):
        try:
            times.append(os.path.getmtime(p))
        except OSError:
            continue
    return max(0.0, now - max(times))


def _last_in(text):
    for ln in reversed(text.splitlines()):
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if not isinstance(r, dict) or r.get("type") != "assistant" or r.get("isSidechain"):
            continue
        content = (r.get("message") or {}).get("content")
        parts = [c["text"] for c in content or [] if isinstance(c, dict) and c.get("type") == "text" and c.get("text")] \
            if isinstance(content, list) else []
        if parts:
            return "\n".join(parts)
    return None


def last_message(path):
    """-> the run's last message; "" when the transcript was read and holds none. CouldNotLook when it cannot be read."""
    try:
        with open(path, "rb") as fh:
            size = os.fstat(fh.fileno()).st_size
            fh.seek(max(0, size - TAIL))
            got = _last_in(fh.read().decode("utf-8", "replace"))
            if got is None and size > TAIL:
                fh.seek(0)
                got = _last_in(fh.read().decode("utf-8", "replace"))
    except OSError as e:
        raise CouldNotLook("transcript: %s" % e)
    return got or ""


def commits_of(rec, runner=subprocess.run):
    """-> ["<sha> <subject>", ...] the commits since the launch, in the run's clone, that name its item, newest first; the
    ledger's own lines (`ledger: ...`) are left out. CouldNotLook when git cannot say."""
    try:
        r = runner(["git", "-C", rec.get("clone") or "", "log", "HEAD", "origin/main", "--since=@%d" % int(rec.get("at") or 0),
                    "--format=%h %s", "--fixed-strings", "--grep=" + rec["item"]], capture_output=True, text=True,
                   timeout=CMD_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("git log: %s" % e)
    if r.returncode:
        raise CouldNotLook("git log: %s" % (r.stderr or "").strip())
    return [ln for ln in (r.stdout or "").splitlines() if ln.strip() and not ln.split(" ", 1)[-1].startswith("ledger:")]


def _try(fn, *a):
    """-> (value, None), or (None, cause) when it could not look."""
    try:
        return fn(*a), None
    except CouldNotLook as e:
        return None, str(e)


def facts(rec, now, prev=None, runner=subprocess.run, projects=None):
    """-> (decide()'s facts, {fact: why it could not be read}, the transcript's path or None)."""
    import role_launch as RL
    import run_host
    import socket
    door = run_host.door(rec.get("host"))
    if door and run_host._norm(rec.get("host")) != socket.gethostname().strip().lower():    # its unit, its /proc and its transcript are that machine's; this machine's systemd says inactive for it
        f = {"unit_state": "remote", "host": rec["host"], "proc_alive": None, "silent_s": None, "child_running": None,
             "since_beat_s": None}
        return f, {"host": "read it there: ssh %s 'cd ~/rm/bench && python3 src/RimMandrake/rimflow/detached_helper.py "
                           "status'" % door}, None
    blind = {}
    f = {"unit_state": unit_fact(RL.unit_state(rec["unit"], runner=runner)), "proc_alive": None, "silent_s": None,
         "child_running": None, "since_beat_s": None}
    if f["unit_state"] == "unknown":
        blind["unit"] = "systemd could not be read"

    def procs():
        pids = cgroup_pids(rec["unit"], runner) + cgroup_pids(DH.scope_name(rec["seat"], rec["unit"]), runner)
        return process_facts({p: read_proc(p) for p in pids})
    if f["unit_state"] == "active":
        got, why = _try(procs)
        if why:
            blind["process"] = why
        elif not got[0] and now - (rec.get("at") or 0) < START_S:
            blind["process"] = "the run is %d s old and its claude is not up yet" % (now - (rec.get("at") or 0))
        else:
            f["proc_alive"], f["child_running"] = got
    path, why = _try(transcript, rec, projects)
    if path:
        f["silent_s"], why = _try(silence, path, now)
    if why:
        blind["transcript"] = why
    if isinstance((prev or {}).get("beat_at"), (int, float)):
        f["since_beat_s"] = now - prev["beat_at"]
    return f, blind, path


def run_line(rec, now, runner=subprocess.run, projects=None):
    """-> the ALIVE: line of this run now, read from its transcript and its clone."""
    path, _ = _try(transcript, rec, projects)
    text = _try(last_message, path)[0] if path else None
    return line(rec["unit"], text, _try(commits_of, rec, runner)[0], now)


# ---- the beat ----------------------------------------------------------------------------------------------------

def alive_path(unit, root=None):
    return os.path.join(DH.runs_dir(root), unit + ".alive.json")


def read_alive(unit, root=None):
    """-> the last look, or None when none is on file. CouldNotLook when the file cannot be read."""
    if not os.path.lexists(alive_path(unit, root)):
        return None
    try:
        with open(alive_path(unit, root), encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s: %s" % (alive_path(unit, root), e))
    if not isinstance(got, dict):
        raise CouldNotLook("%s: not an object" % alive_path(unit, root))
    return got


def _write(path, obj):
    tmp = "%s.%d.%d.tmp" % (path, os.getpid(), time.monotonic_ns())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1)
    os.replace(tmp, path)


def look(rec, now, root=None, runner=subprocess.run, projects=None, appender=clone_append, dry=False):
    """One run's look. -> what it wrote. Its keys are never a run record's (`unit`, `status`, `item`): the readers of the
    run records must not take it for one."""
    prev, why = _try(read_alive, rec["unit"], root)
    prev = prev or {}
    f, blind, _ = facts(rec, now, prev, runner, projects)
    d = decide(f)
    if d["act"] == "blind" and blind:
        d["why"] += " (%s)" % "; ".join("%s: %s" % kv for kv in sorted(blind.items()))
    out = {"of": rec["unit"], "looked_at": now, "act": d["act"], "why": d["why"], "facts": f, "blind": blind,
           "beat_at": prev.get("beat_at"), "renewal": prev.get("renewal"), "line": prev.get("line")}
    if why:
        out["earlier_look"] = "could not look: " + why
    if d["act"] == "renew":
        out["renewal"] = "dry: not called" if dry else renew(rec, appender(rec))
        if not out["renewal"].startswith("refused"):
            out["beat_at"] = now        # a refused renewal is tried again at the next look
    elif d["act"] == "lapse":
        out["renewal"] = "not renewed: " + d["why"] if lease_env(rec)[0] else "no lease"
    if d["act"] in ("renew", "lapse"):
        out["line"] = run_line(rec, now, runner, projects)
    if not dry:
        _write(alive_path(rec["unit"], root), out)
    return out


def reading_path(root=None):
    return os.path.join(root or DH.state_dir(), "run_alive", "reading.json")


def beat(now=None, root=None, runner=subprocess.run, projects=None, appender=clone_append, dry=False, records=None):
    """-> (exit code, text). 0: every live run was looked at (a blind one says so); 1: the records could not be listed, and
    the old reading stands."""
    now = now or time.time()
    try:
        recs = [r for r in (records or DH.all_records)(root) if r.get("status") in ("launching", "running")]
    except OSError as e:
        return 1, "COULD NOT LOOK: the run records could not be listed: %s" % e
    rows = []
    for rec in recs:
        try:
            rows.append(look(rec, now, root, runner, projects, appender, dry))
        except Exception as e:  # noqa: BLE001  one run's surprise never stops the look at the others
            rows.append({"of": rec.get("unit"), "act": "blind", "why": "could not look: %s: %s" % (type(e).__name__, e),
                         "renewal": None})
    counts = {a: sum(r["act"] == a for r in rows) for a in ("renew", "wait", "lapse", "blind")}
    got = {"at": now, "looked": len(rows), "acts": counts,
           "refused": {r["of"]: r["renewal"] for r in rows if str(r.get("renewal") or "").startswith("refused")},
           "blind": {r["of"]: r["why"] for r in rows if r["act"] == "blind"},
           "lapsed": {r["of"]: r["why"] for r in rows if r["act"] == "lapse"}}
    if not dry:
        os.makedirs(os.path.dirname(reading_path(root)), exist_ok=True)
        _write(reading_path(root), got)
    text = "looked at %d live runs: %s" % (len(rows), ", ".join("%s %d" % kv for kv in counts.items()))
    return 0, "\n".join([text] + ["  %s  %s  %s  lease: %s" % (r["of"], r["act"], r["why"], r.get("renewal") or "-")
                                  for r in rows])


def reading_age(now, root=None):
    """-> seconds since the timer's reading was written. CouldNotLook when it is absent or cannot be read."""
    try:
        with open(reading_path(root), encoding="utf-8") as fh:
            return now - float(json.load(fh)["at"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise CouldNotLook("%s: %s: %s" % (reading_path(root), type(e).__name__, e))


def timer_live(now=None, root=None):
    """-> True only when the timer's reading was written in the last LIVE_S. One that cannot be read proves no timer: the
    brief then keeps asking, which costs a turn; the other way round costs a lease."""
    age, why = _try(reading_age, now or time.time(), root)
    return why is None and -START_S <= age <= LIVE_S


def status_text(unit, now=None, root=None):
    """-> the words `detached_helper.py status` adds to a live run."""
    got, why = _try(read_alive, unit, root)
    if why:
        return "sign of life: could not look: " + why
    if got is None:
        return "sign of life: no look on file"
    age = max(0, int(((now or time.time()) - (got.get("looked_at") or 0)) / 60))
    return "sign of life, %d min ago: %s; lease: %s; %s" % (age, got.get("why"), got.get("renewal") or "not called",
                                                         got.get("line") or "no ALIVE: line yet")


def relay_host_ends(runner=subprocess.run, me=None, dry=False):
    """Each beat on this machine also writes, for each other host, the DETACHED RUN ENDED line of each run that ended
    there (run_host.relay_ends; not --dry) and the NEEDS CONDUCTOR line of each lane job that hangs there
    (relay_host_lanes): that host's own look cannot reach this machine's Conductor log. -> its lines. Never raises: a host
    that cannot be read is said, and the beat's own exit code stands."""
    import socket
    import run_host
    me = (me or os.environ.get("RM_HOST") or socket.gethostname()).strip().lower()
    out = []
    for host in sorted(run_host.HOSTS):
        if host == me:
            continue
        if not dry:
            try:
                out.append(run_host.relay_ends(host, runner=runner)[1])
            except Exception as e:  # noqa: BLE001
                out.append("relay ends: %s FAILED: %s: %s" % (GN.show_machine(host), type(e).__name__, e))
        try:
            out.append(relay_host_lanes(host, runner=runner, dry=dry))
        except Exception as e:  # noqa: BLE001
            out.append("relay lanes: %s: could not relay: %s: %s" % (GN.show_machine(host), type(e).__name__, e))
    return "\n".join(out)


# ---- the lane look ------------------------------------------------------------------------------------------------
# A codex_lane job (`codex_lane.py work` in a unit rm-codex-job-* or rm-gemini-job-*, an agent CLI below it) has no Claude
# transcript, and until 2026-12-14 nothing read whether it worked: the tick read its record `sent` as live. FlowWorks' fix
# run waited 4 h 19 min on a dotnet.exe that never ran (RIMMANDRAKE_A_LANE_JOB_THAT_HANGS_ON_A_DEAD_CHILD; page
# design/specs/2026-11-23-run-alive/boundary.md, version 0.2.0, whose LIMITS name each number's danger and evidence).

_UTILS = os.path.join(os.path.dirname(HERE), "Utils")
if _UTILS not in sys.path:
    sys.path.append(_UTILS)
import two_readings as TR  # noqa: E402
import fulltext  # noqa: E402

WORKS, UNDECIDED, NO_SIGN, FROZEN = "WORKS", "UNDECIDED", "NO SIGN OF WORK", "FROZEN"
FROZEN_STATES = ("frozen", "freezing", "frozen-by-parent", "thawing")
LANE_UNITS = ("rm-codex-job-*", "rm-gemini-job-*")
LANE_UNIT_RX = re.compile(r"\brm-(?:codex|gemini)-job-[A-Za-z0-9_.-]*[A-Za-z0-9]")
AGENT_NAMES = ("agy", "codex", "gemini", "claude")
# budget: danger=a working job read as hung (set below a working job's measured silence); ends no work: the reading of a
# budget: working job (a walk staging that loads a game, 996 s), one end of the two readings; nothing ends at it
LANE_WORKS_SILENT_S = 996
# budget: danger=a working job's Windows child ended (the low side) or a hung job holding its mod for hours (the high
# budget: side); evidence=the FlowWorks dotnet.exe of 2026-12-13, 4 h 19 min at Windows CPU 0 s; longest=996s (a walk
# budget: staging that loads a game, Archmagi Claude transcripts of the week to 2026-12-14)
LANE_HANG_SILENT_S = 15548
# The age from which a Windows child with never-ran CPU is ended: the longest measured working command (a walk staging
# that loads a game). A Windows exe that works read 0.31 s CPU or more a few seconds after its start; one that reads
# 0 s and 3 MB at this age never started. The danger on the low side is the end of an exe that Windows had not yet
# started on a loaded machine; no start slower than seconds is measured.
NEVER_RAN_AGE_S = LANE_WORKS_SILENT_S
WIN_RAN_CPU_S = 0.31            # a Windows exe that ran: the least of three powershell.exe Start-Sleep readings
WIN_HUNG_CPU_S = 0.0            # the Windows exe that never ran: 0 s, 3 MB
CPU_SIGN_S = 0.05               # the least CPU gain that is work, not a waiting process's stray tick
CLOCK_SLACK_S = 2               # /proc/stat btime is whole seconds
JOB_ROOT = os.path.join(os.path.expanduser("~"), "rm", "runs", "conductor_jobs")
POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
TASKKILL = "/mnt/c/Windows/System32/taskkill.exe"
LANE_LOOK = ("the job's own transcript and the process tree of its unit, read by a person (run_alive.py show; "
             "systemctl --user status <unit>)")


def lane_path(unit, root=None):
    return os.path.join(root or DH.state_dir(), "run_alive", "lanes", unit + ".json")


def read_lane(unit, root=None):
    """-> the last lane look of `unit`, or None when none is on file. CouldNotLook when the file cannot be read."""
    p = lane_path(unit, root)
    if not os.path.lexists(p):
        return None
    try:
        with open(p, encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s: %s" % (p, e))
    if not isinstance(got, dict):
        raise CouldNotLook("%s: not an object" % p)
    return got


def _ago(s):
    s = int(max(0, s))
    return "%d h %d min" % (s // 3600, s % 3600 // 60) if s >= 3600 else "%d min" % (s // 60) if s >= 60 else "%d s" % s


def _pac(t):
    return time.strftime("%-I:%M %p", time.localtime(t))


def _short(argv, n=90):
    s = " ".join(argv)
    return s if len(s) <= n else s[:n - 3] + "..."


def is_interop(argv):
    """A process WSL runs for a Windows exe: argv `/init <path>.exe ...`."""
    return len(argv) >= 2 and argv[0] == "/init" and argv[1].lower().endswith(".exe")


def match_win(proc, wins):
    """-> the Windows process of an interop command `proc` ({"argv", "start"}) among `wins` (each {"pid", "name",
    "created", "cpu_s", "ws", "cmd"}): the same image, every argument after the program in its command line, started at or
    after the Linux process (CLOCK_SLACK_S); of several, the one that started nearest. None when none does. Pure."""
    argv = proc["argv"]
    image = os.path.basename(argv[1].replace("\\", "/")).lower()
    args = argv[3:]
    hits = [w for w in wins if str(w.get("name") or "").lower() == image
            and isinstance(w.get("created"), (int, float)) and w["created"] >= proc["start"] - CLOCK_SLACK_S
            and all(a in str(w.get("cmd") or "") for a in args)]
    return min(hits, key=lambda w: abs(w["created"] - proc["start"])) if hits else None


def _frozen_why(owners, owner_errors, frozen_since, now, evidence):
    """-> (why_text, unowned_freeze). Pure. Formats a FROZEN reading from its freeze-record owners or read errors."""
    dur = "%s since %s" % (_ago(now - frozen_since), _pac(frozen_since))
    if owners:
        parts = []
        for o in owners:
            src = o.get("source") or "freeze record"
            at = o.get("at")
            parts.append("%s (since %s)" % (src, _pac(at)) if isinstance(at, (int, float)) else src)
        detail = "frozen by %s (seen frozen %s)" % (", ".join(parts), dur)
        unowned = False
    elif owner_errors:
        detail = "frozen; freeze records could not be read (%s) (seen frozen %s)" % ("; ".join(owner_errors), dur)
        unowned = False
    else:
        detail = "frozen, no freeze record names it (seen frozen %s)" % dur
        unowned = True
    why = "%s: %s. Evidence: %s" % (FROZEN, detail, evidence) if evidence else "%s: %s" % (FROZEN, detail)
    return why, unowned


def lane_decide(f, prev, now):
    """One lane job's reading. f: {"unit", "started", "unit_cpu_s", "newest_at", "newest_path", "procs": {pid: {"argv",
    "ppid", "cpu_s", "start", "win": {...}|None, "win_why"}}, "main_pid", "freezer", "freezer_why", "freeze_owner",
    "freeze_owner_errors"}; prev: the last look's file or None.
    -> {"reading", "why", "silence_s", "last_work_at", "last_work_why", "commands", "ends", "evidence",
        "frozen_since", "freeze_owner", "unowned_freeze"}. Pure."""
    freezer = f.get("freezer")
    if freezer not in ("running", "frozen"):
        cause = f.get("freezer_why") or "freezer state was absent"
        return {"reading": "blind", "why": "could not look: could not read the freezer state (%s)" % cause,
                "silence_s": (prev or {}).get("silence_s"), "last_work_at": (prev or {}).get("last_work_at"),
                "last_work_why": (prev or {}).get("last_work_why"), "commands": (prev or {}).get("commands") or {},
                "ends": [], "evidence": "", "frozen_since": (prev or {}).get("frozen_since"),
                "freeze_owner": (prev or {}).get("freeze_owner") or [], "unowned_freeze": False}
    procs, main = f["procs"], f.get("main_pid")

    def above(p):
        seen = set()
        p = procs[p]["ppid"]
        while p in procs and p not in seen:
            seen.add(p)
            yield p
            p = procs[p]["ppid"]

    def named(d):
        a = d["argv"]
        return bool(a) and any(os.path.basename(x) in AGENT_NAMES for x in a[:2])
    agents = [p for p in procs if p != main and named(procs[p])]
    tops = [p for p in agents if not set(agents).intersection(above(p))]
    agent = min(tops) if tops else None
    root = agent if agent is not None else main
    # a named agent below the top one (codex.js spawning its native `codex` on an older Node) is the agent, not a command
    cmds = sorted(p for p in procs if p != main and p not in agents and procs[p]["argv"] and root in set(above(p)))
    pc = (prev or {}).get("commands") or {}
    key = lambda p: "%d@%d" % (p, int(procs[p]["start"]))   # noqa: E731  a pid reused by a new process is a new key
    marks = [(f.get("started") or 0, "its start"), (f.get("newest_at") or 0, "a file written in its clone (%s)" %
                                                     f.get("newest_path"))]
    blind = []
    if prev and isinstance(prev.get("last_work_at"), (int, float)):
        marks.append((prev["last_work_at"], prev.get("last_work_why") or "the last look's sign"))
    else:
        marks.append((now, "no earlier look on file: its CPU then is unknown, so this look counts as a sign"))
    if freezer == "running" and prev and isinstance(prev.get("frozen_since"), (int, float)):
        marks.append((now, "thawed since the last look (was frozen since %s)" % _pac(prev["frozen_since"])))
    rows, ends = {}, []
    for p in cmds:
        d, k = procs[p], key(p)
        was = pc.get(k)
        marks.append((d["start"], "command %d started (%s)" % (p, _short(d["argv"], 60))))
        if was is None and prev and d["cpu_s"] > CPU_SIGN_S:
            marks.append((now, "command %d used %.2f s CPU, new since the last look" % (p, d["cpu_s"])))
        elif was is not None and d["cpu_s"] - (was.get("cpu_s") or 0) > CPU_SIGN_S:
            marks.append((now, "command %d gained %.2f s CPU since the last look" % (p, d["cpu_s"] - was["cpu_s"])))
        w = d.get("win")
        if is_interop(d["argv"]) and freezer == "running":
            if not w:
                blind.append("the Windows side of interop command %d could not be read (%s)" % (
                    p, d.get("win_why") or "no Windows process matched it"))
            elif was is not None and isinstance(was.get("win_cpu_s"), (int, float)):
                if w["cpu_s"] - was["win_cpu_s"] > CPU_SIGN_S:
                    marks.append((now, "Windows pid %d of command %d gained %.2f s CPU since the last look" % (
                        w["pid"], p, w["cpu_s"] - was["win_cpu_s"])))
            elif w["cpu_s"] > CPU_SIGN_S:
                marks.append((now, "Windows pid %d of command %d used %.2f s CPU, first read now" % (w["pid"], p,
                                                                                                   w["cpu_s"])))
        win_pid = w["pid"] if w else (was.get("win_pid") if freezer == "frozen" and was else None)
        win_cpu = w["cpu_s"] if w else (was.get("win_cpu_s") if freezer == "frozen" and was else None)
        win_mb = int((w.get("ws") or 0) / (1 << 20)) if w else (was.get("win_mb") if freezer == "frozen" and was else None)
        rows[k] = {"pid": p, "argv": _short(d["argv"]), "start": d["start"], "cpu_s": d["cpu_s"],
                   "interop": is_interop(d["argv"]), "win_pid": win_pid,
                   "win_cpu_s": win_cpu, "win_mb": win_mb}
    ev = ["unit CPU %.1f s at %s, %.1f s now" % (
        (prev or {}).get("first_unit_cpu_s", f.get("unit_cpu_s") or 0.0), _pac((prev or {}).get("first_looked_at", now)),
        f.get("unit_cpu_s") or 0.0),
          "newest file in its clone at %s (%s ago)" % (_pac(f["newest_at"]), _ago(now - f["newest_at"]))
          if f.get("newest_at") else "newest file in its clone: none read",
          "agent %s pid %d CPU %.1f s" % (os.path.basename(procs[agent]["argv"][0]), agent, procs[agent]["cpu_s"])
          if agent is not None else "agent: none found"]
    for r in rows.values():
        s = "command pid %d `%s` age %s CPU %.2f s" % (r["pid"], r["argv"], _ago(now - r["start"]), r["cpu_s"])
        if r["interop"]:
            s += ", Windows pid %d CPU %.2f s %d MB" % (r["win_pid"], r["win_cpu_s"], r["win_mb"]) if r["win_pid"] \
                else ", Windows side not read"
        ev.append(s)
    evidence = "; ".join(ev)
    if freezer == "frozen":
        frozen_since = (prev or {}).get("frozen_since")
        if not isinstance(frozen_since, (int, float)):
            frozen_since = now
        owners = list(f.get("freeze_owner") or [])
        owner_errors = list(f.get("freeze_owner_errors") or [])
        why, unowned = _frozen_why(owners, owner_errors, frozen_since, now, evidence)
        last_at = (prev or {}).get("last_work_at") if prev and isinstance(prev.get("last_work_at"), (int, float)) else (
            f.get("started") or now)
        last_why = (prev or {}).get("last_work_why") or "before freeze"
        return {"reading": FROZEN, "why": why, "silence_s": 0.0, "last_work_at": last_at, "last_work_why": last_why,
                "commands": rows, "ends": [], "evidence": evidence, "frozen_since": frozen_since,
                "freeze_owner": owners, "unowned_freeze": unowned}
    last_at, last_why = max(marks, key=lambda m: m[0])
    last_at = min(last_at, now)
    silence = now - last_at
    if not cmds:
        reading, why = WORKS, "no command runs: the agent is between commands"
        last_at, last_why, silence = now, why, 0.0
    else:
        v, said = TR.decide(silence, LANE_WORKS_SILENT_S, LANE_HANG_SILENT_S, LANE_LOOK, "silence (s)")
        reading = {TR.PASS: WORKS, TR.FAIL: NO_SIGN}.get(v, UNDECIDED)
        if reading == NO_SIGN and blind:
            reading = UNDECIDED
        why = "silent %s since %s (%s); %s" % (_ago(silence), _pac(last_at), last_why, said)
        if blind:
            why += "; " + "; ".join(blind)
        # A Windows child that never ran is ended by its own readings: Windows CPU on the never-ran side, an age past
        # NEVER_RAN_AGE_S, and no sign of work of the job for as long. A job with a fresher sign of work keeps it. The job's silence reading alone held the end back
        # to about 2 h 58 min (GimmeSomeSlack's fix run, 2026-12-14: dotnet.exe Windows pid 26124 created 4:20 AM PST
        # read CPU 0.00 s and 3 MB at 7:15 AM, the job read UNDECIDED, and a hand ended it after 2 h 55 min).
        for k, r in rows.items():
            if not (r["interop"] and r["win_pid"]):
                continue
            ran, _ = TR.decide(r["win_cpu_s"], WIN_RAN_CPU_S, WIN_HUNG_CPU_S, LANE_LOOK, "Windows CPU (s)")
            if ran == TR.FAIL and min(silence, now - r["start"]) >= NEVER_RAN_AGE_S:
                ends.append(dict(r, key=k))
    return {"reading": reading, "why": "%s: %s. Evidence: %s" % (reading, why, evidence), "silence_s": silence,
            "last_work_at": last_at, "last_work_why": last_why, "commands": rows, "ends": ends, "evidence": evidence,
            "frozen_since": None, "freeze_owner": [], "unowned_freeze": False}


# -- the lane facts, each read from this machine --

def cgroup_frozen(cg, fs="/sys/fs/cgroup"):
    """-> ("frozen"|"running", None), or (None, cause) when cgroup.events cannot be read."""
    if not cg:
        return None, "ControlGroup is absent"
    if not os.path.isdir(fs):
        return None, "control group root %s is absent" % fs
    p = os.path.join(fs + cg, "cgroup.events")
    try:
        with open(p, encoding="ascii") as fh:
            for ln in fh:
                parts = ln.split()
                if len(parts) == 2 and parts[0] == "frozen" and parts[1] in ("0", "1"):
                    return ("frozen" if parts[1] == "1" else "running"), None
    except OSError as e:
        return None, "cgroup.events of %s: %s" % (cg, e)
    return None, "cgroup.events of %s has no frozen field" % cg


def parse_freezer(state, cg="", fs="/sys/fs/cgroup"):
    """systemd FreezerState (with cgroup.events fallback when absent) -> ("running"|"frozen", None) or (None, cause).
    Never guesses "running" when the state cannot be read."""
    s = (state or "").strip()
    if s == "running":
        return "running", None
    if s in FROZEN_STATES:
        return "frozen", None
    if not s:
        got, why = cgroup_frozen(cg, fs=fs)
        if got is not None:
            return got, None
        return None, "FreezerState is absent and %s" % why
    return None, "unexpected FreezerState=%r" % s


def read_freeze_owners(root=None, me=None):
    """-> ({unit: [owner_dict, ...]}, [error_str, ...]) from codex_lane.line_frozen (list_dispatch/state.json) and
    waiting_starts.json frozen. On a remote worker host (root is None and me in run_host.HOSTS), reports that freeze
    records are held on Archmagi rather than misreading stale local files."""
    if root is None:
        import run_host
        import socket
        host = (me or os.environ.get("RM_HOST") or socket.gethostname()).strip().lower()
        if host in run_host.HOSTS:
            return {}, ["freeze records are held on Archmagi (not %s)" % GN.show_machine(host)]
    base = root if root is not None else DH.state_dir()
    owners, errors = {}, []

    def add(unit, rec):
        owners.setdefault(str(unit).removesuffix(".service"), []).append(rec)

    ld_path = os.path.join(base, "list_dispatch", "state.json")
    try:
        with open(ld_path, encoding="utf-8") as fh:
            ld = json.load(fh)
    except FileNotFoundError:
        ld = None
    except (OSError, ValueError) as e:
        errors.append("list_dispatch/state.json: %s" % e)
        ld = None
    if ld is not None:
        if not isinstance(ld, dict):
            errors.append("list_dispatch/state.json: not an object")
        else:
            cl = ld.get("codex_lane")
            if cl is not None and not isinstance(cl, dict):
                errors.append("list_dispatch/state.json: codex_lane is not an object")
            else:
                lf = (cl or {}).get("line_frozen")
                if lf is not None and not isinstance(lf, dict):
                    errors.append("list_dispatch/state.json: codex_lane.line_frozen is not an object")
                else:
                    for u, rec in (lf or {}).items():
                        if isinstance(rec, dict) and rec.get("ok") is False:
                            continue
                        add(u, {"source": "codex_lane.line_frozen",
                                "at": rec.get("at") if isinstance(rec, dict) else None,
                                "machine": rec.get("machine") if isinstance(rec, dict) else None,
                                "ok": rec.get("ok") if isinstance(rec, dict) else None})

    ws_path = os.path.join(root, "waiting_starts.json") if root is not None else (
        os.environ.get("RM_WAITING_STARTS_STATE") or os.path.join(base, "waiting_starts.json"))
    try:
        with open(ws_path, encoding="utf-8") as fh:
            ws = json.load(fh)
    except FileNotFoundError:
        ws = None
    except (OSError, ValueError) as e:
        errors.append("waiting_starts.json: %s" % e)
        ws = None
    if ws is not None:
        if not isinstance(ws, dict):
            errors.append("waiting_starts.json: not an object")
        else:
            fr = ws.get("frozen")
            if fr is not None and not isinstance(fr, dict):
                errors.append("waiting_starts.json: frozen is not an object")
            else:
                for u, rec in (fr or {}).items():
                    if isinstance(rec, dict) and rec.get("ok") is False:
                        continue
                    add(u, {"source": "waiting_starts.frozen",
                            "at": rec.get("at") if isinstance(rec, dict) else None,
                            "machine": rec.get("machine") if isinstance(rec, dict) else None,
                            "ok": rec.get("ok") if isinstance(rec, dict) else None,
                            "why": rec.get("why") if isinstance(rec, dict) else None})
    return owners, errors


def lane_units(runner=subprocess.run, fs="/sys/fs/cgroup"):
    """-> {unit: {"main_pid", "cpu_s", "started", "job", "clone", "freezer", "freezer_state", "freezer_why"}} of each
    active lane unit of this machine. CouldNotLook when systemd cannot say."""
    try:
        r = runner(["systemctl", "--user", "show"] + list(LANE_UNITS) + [
            "--timestamp=unix", "-p",
            "Id,ActiveState,FreezerState,ControlGroup,MainPID,CPUUsageNSec,ExecMainStartTimestamp,ExecStart",
            "--no-pager"], capture_output=True, text=True, timeout=CMD_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("systemctl show %s: %s" % (" ".join(LANE_UNITS), e))
    if r.returncode:
        raise CouldNotLook("systemctl show %s: %s" % (" ".join(LANE_UNITS), (r.stderr or "").strip()))
    out = {}
    for sec in (r.stdout or "").strip().split("\n\n"):
        props = dict(ln.split("=", 1) for ln in sec.splitlines() if "=" in ln)
        unit = (props.get("Id") or "").removesuffix(".service")
        if not LANE_UNIT_RX.fullmatch(unit) or props.get("ActiveState") != "active":
            continue
        m = re.search(r"--job (/\S+)", props.get("ExecStart", ""))
        st = props.get("ExecMainStartTimestamp", "")
        cpu = props.get("CPUUsageNSec", "")
        freezer, freezer_why = parse_freezer(props.get("FreezerState"), props.get("ControlGroup", ""), fs=fs)
        out[unit] = {"main_pid": int(props.get("MainPID") or 0) or None,
                     "cpu_s": int(cpu) / 1e9 if cpu.isdigit() else None,
                     "started": float(st[1:]) if st.startswith("@") else None, "job": m.group(1) if m else None,
                     "freezer": freezer, "freezer_state": (props.get("FreezerState") or "").strip() or None,
                     "freezer_why": freezer_why}
        out[unit]["clone"] = lane_clone(unit, out[unit]["job"])
    return out


def lane_clone(unit, job):
    """-> the job's clone: the first line of clone.txt in its conductor_jobs folder or its --job folder; None if neither."""
    for d in (os.path.join(JOB_ROOT, unit.rsplit("-", 1)[-1]), job):
        try:
            with open(os.path.join(d or "", "clone.txt"), encoding="utf-8") as fh:
                c = fh.readline().strip()
            if c:
                return c
        except OSError:
            continue
    return None


def newest_file(unit, info):
    """-> (mtime, path) of the newest file of the job's clone (its .git left out) and its conductor_jobs folder.
    CouldNotLook when the clone is not known or not there. About 2 s for a 55,000-file clone (Archmagi, 2026-12-14)."""
    clone = info.get("clone")
    if not clone or not os.path.isdir(clone):
        raise CouldNotLook("the job's clone is not known or not there: %r" % clone)
    best = (0.0, None)
    for top in (clone, os.path.join(JOB_ROOT, unit.rsplit("-", 1)[-1])):
        for d, dirs, files in os.walk(top):
            if ".git" in dirs:
                dirs.remove(".git")
            for n in files:
                p = os.path.join(d, n)
                try:
                    m = os.lstat(p).st_mtime
                except OSError:
                    continue
                if m > best[0]:
                    best = (m, p)
    return best


def _btime(proc="/proc"):
    with open(proc + "/stat", encoding="ascii") as fh:
        for ln in fh:
            if ln.startswith("btime "):
                return float(ln.split()[1])
    raise CouldNotLook("no btime in %s/stat" % proc)


def read_proc_cpu(pid, proc="/proc"):
    """-> {"argv", "ppid", "cpu_s", "start"} of a process (start: epoch seconds); ENDED-like when it ended."""
    try:
        with open("%s/%d/cmdline" % (proc, pid), "rb") as fh:
            argv = [a.decode("utf-8", "replace") for a in fh.read().split(b"\0") if a]
        with open("%s/%d/stat" % (proc, pid), encoding="utf-8", errors="replace") as fh:
            rest = fh.read().rsplit(")", 1)[1].split()
    except (FileNotFoundError, ProcessLookupError):
        return {"argv": [], "ppid": 0, "cpu_s": 0.0, "start": 0.0}
    except (OSError, ValueError, IndexError) as e:
        raise CouldNotLook("process %d: %s" % (pid, e))
    hz = os.sysconf("SC_CLK_TCK")
    return {"argv": argv, "ppid": int(rest[1]), "cpu_s": (int(rest[11]) + int(rest[12])) / hz,
            "start": _btime(proc) + int(rest[19]) / hz}


def win_procs(images, runner=subprocess.run):
    """-> [{"pid", "name", "created", "cpu_s", "ws", "cmd"}] of every Windows process of the given image names.
    CouldNotLook when Windows cannot be read."""
    flt = " or ".join("Name='%s'" % n.replace("'", "''") for n in sorted(images))
    script = ('$ErrorActionPreference="Stop"; ConvertTo-Json -Compress -InputObject @(Get-CimInstance Win32_Process '
              '-Filter "%s" | ForEach-Object { [pscustomobject]@{pid=$_.ProcessId; name=$_.Name; created=('
              '[DateTimeOffset]$_.CreationDate).ToUnixTimeMilliseconds() / 1000.0; cpu_s=($_.KernelModeTime + '
              '$_.UserModeTime) / 1e7; ws=$_.WorkingSetSize; cmd=$_.CommandLine} })' % flt)
    enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        r = runner([POWERSHELL, "-NoProfile", "-NonInteractive", "-EncodedCommand", enc], capture_output=True, text=True,
                   timeout=CMD_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("powershell.exe: %s" % e)
    if r.returncode:
        raise CouldNotLook("powershell.exe: exit %d: %s" % (r.returncode, fulltext.fit((r.stderr or r.stdout or "").strip(),
                                                                                     300)))
    try:
        got = json.loads((r.stdout or "").strip() or "[]")
    except ValueError as e:
        raise CouldNotLook("powershell.exe: not JSON: %s" % e)
    return [w for w in (got if isinstance(got, list) else [got]) if isinstance(w, dict)]


def win_kill(wpid, runner=subprocess.run):
    """-> (ended, text): taskkill.exe /PID <wpid> /F. Never raises."""
    try:
        r = runner([TASKKILL, "/PID", str(int(wpid)), "/F"], capture_output=True, text=True, timeout=CMD_S,
                   stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return False, "taskkill.exe: %s" % e
    return r.returncode == 0, " ".join(((r.stdout or "") + (r.stderr or "")).split())


def _lane_log_path(me=None):
    """-> the Conductor log path for local lane-look lines, or None on a worker host in run_host.HOSTS (Guardian holds a
    local D:\\ClaudeWork\\rimmandrake\\conductor\\log.md that no Conductor window reads, so worker hosts suppress local
    lane-look log writes and Archmagi's relay_host_lanes writes the single line without duplication)."""
    import run_host
    import socket
    host = (me or os.environ.get("RM_HOST") or socket.gethostname()).strip().lower()
    if run_host._norm(host) in run_host.HOSTS:
        return None
    import publish_watchdog as PW
    return PW.conductor_log_path()


def lane_fx(runner=subprocess.run, me=None):
    """The real readers and acts of the lane look."""
    return {"units": lambda: lane_units(runner), "pids": lambda unit: cgroup_pids(unit + ".service", runner),
            "proc": read_proc_cpu, "newest": newest_file, "win": lambda images: win_procs(images, runner),
            "kill": lambda wpid: win_kill(wpid, runner), "log": _lane_log_path(me=me)}


def _tell(text, now, log, head="NEEDS CONDUCTOR", owed=True):
    """One line (head NEEDS CONDUCTOR), where this machine writes local lane-look lines. -> what happened, in words."""
    if not log:
        return "not written: worker host relays lane-look lines to Archmagi's Conductor log"
    if not os.path.isdir(os.path.dirname(log)):
        return "not written: Conductor log directory is absent (%s)" % log
    try:
        DH.conductor_line(text, now, log, head=head, owed=owed)
    except Exception as e:  # noqa: BLE001  a log that cannot be written never stops the look
        return "not written: %s: %s" % (type(e).__name__, e)
    return "written %s" % log


LANE_WRITER = "run_alive"            # the lane look's writer in handoff_routes.json
LANE_KIND = {NO_SIGN: "lane job: no sign of work", FROZEN: "lane job: frozen, no freeze record names it"}


def _tell_lane(text, now, log, reading, unit, evidence):
    """One lane-look NEEDS CONDUCTOR line with its hand-off record (writer run_alive; page §PROMISES
    a-lane-line-has-its-own-handoff-record): the record first, carrying the line's own text so the census matches it,
    then the line while handoff_record.old_line_owed. A record that cannot be written never stops the line. -> as _tell."""
    if not log:
        return "not written: worker host relays lane-look lines to Archmagi's Conductor log"
    if not os.path.isdir(os.path.dirname(log)):
        return "not written: Conductor log directory is absent (%s)" % log
    rec = None
    try:
        import handoff_record as HR
        rec, _ = HR.shadow_write({"writer": LANE_WRITER, "ticket": "none", "about": "run:" + unit.removesuffix(".service"),
                                  "kind": LANE_KIND[reading], "outcome": "alarm", "reason": "-", "evidence": evidence,
                                  "text": ("NEEDS CONDUCTOR: %s" % text).split("\n\n")[0]}, now=now)
        owed = HR.old_line_owed(rec)
    except Exception:  # noqa: BLE001  the line is the delivery
        owed = True
    return _tell(text, now, log, owed=owed)


_BLIND_KEEP = ("last_work_at", "last_work_why", "commands", "first_looked_at", "first_unit_cpu_s", "told",
               "told_frozen", "ended", "frozen_since", "freeze_owner")


def lane_look(unit, info, now, root=None, fx=None, dry=False, freeze_owners=None):
    """One lane job's look. -> what it wrote (or, dry, would write)."""
    fx = fx or lane_fx()
    prev, why = _try(read_lane, unit, root)
    freezer = info.get("freezer")
    out = {"of": unit, "looked_at": now, "unit_cpu_s": info.get("cpu_s"), "clone": info.get("clone"),
           "freezer": freezer}
    if why:
        out["earlier_look"] = "could not look: " + why
    if freezer not in ("running", "frozen"):
        cause = info.get("freezer_why") or "freezer state was absent"
        out.update(reading="blind", why="could not look: could not read the freezer state (%s)" % cause)
        if prev:
            for k in _BLIND_KEEP:
                if k in prev:
                    out[k] = prev[k]
        if not dry:
            os.makedirs(os.path.dirname(lane_path(unit, root)), exist_ok=True)
            _write(lane_path(unit, root), out)
        return out
    if freezer == "frozen":
        procs = {}
        pids, _ = _try(fx["pids"], unit)
        for p in pids or []:
            d, _ = _try(fx["proc"], p)
            if d and d.get("argv"):
                procs[p] = d
        newest, _ = _try(fx["newest"], unit, info)
        newest_at, newest_path = newest if newest else (None, None)
        if freeze_owners is not None:
            owners_map, owner_errors = freeze_owners
        elif "freeze_owners" in fx:
            owners_map, owner_errors = fx["freeze_owners"]()
        else:
            owners_map, owner_errors = read_freeze_owners(root)
        unit_owners = owners_map.get(unit.removesuffix(".service")) or []
    else:
        try:
            procs = {}
            for p in fx["pids"](unit):
                d = fx["proc"](p)
                if d["argv"]:
                    procs[p] = d
            newest_at, newest_path = fx["newest"](unit, info)
            inter = [p for p, d in procs.items() if is_interop(d["argv"])]
            if inter:
                images = {os.path.basename(procs[p]["argv"][1].replace("\\", "/")).lower() for p in inter}
                wins, wwhy = _try(fx["win"], images)
                for p in inter:
                    procs[p]["win"] = match_win(procs[p], wins) if wins is not None else None
                    procs[p]["win_why"] = wwhy or ("no Windows process of its image and arguments started after it"
                                                   if procs[p]["win"] is None else None)
        except CouldNotLook as e:
            out.update(reading="blind", why="could not look: %s" % e)
            if prev:
                for k in _BLIND_KEEP:
                    if k in prev:
                        out[k] = prev[k]
            if not dry:
                os.makedirs(os.path.dirname(lane_path(unit, root)), exist_ok=True)
                _write(lane_path(unit, root), out)
            return out
        unit_owners, owner_errors = [], []
    f = {"unit": unit, "started": info.get("started"), "unit_cpu_s": info.get("cpu_s"), "newest_at": newest_at,
         "newest_path": newest_path, "procs": procs, "main_pid": info.get("main_pid"), "freezer": freezer,
         "freezer_why": info.get("freezer_why"), "freeze_owner": unit_owners, "freeze_owner_errors": owner_errors}
    d = lane_decide(f, prev, now)
    prev = prev or {}
    told_frozen = prev.get("told_frozen") if (
        d["reading"] == FROZEN and prev.get("frozen_since") == d["frozen_since"]) else None
    out.update(reading=d["reading"], why=d["why"], silence_s=d["silence_s"], last_work_at=d["last_work_at"],
               last_work_why=d["last_work_why"], commands=d["commands"], evidence=d["evidence"],
               frozen_since=d["frozen_since"], freeze_owner=d["freeze_owner"], unowned_freeze=d["unowned_freeze"],
               first_looked_at=prev.get("first_looked_at", now),
               first_unit_cpu_s=prev.get("first_unit_cpu_s", info.get("cpu_s")),
               told=prev.get("told"), told_frozen=told_frozen, ended=list(prev.get("ended") or []))
    done, said = {e.get("key") for e in out["ended"]}, []
    for e in d["ends"]:
        if e["key"] in done:
            continue
        ok, text = (True, "dry: not called") if dry else fx["kill"](e["win_pid"])
        out["ended"].append({"key": e["key"], "pid": e["pid"], "win_pid": e["win_pid"], "at": now, "ok": ok,
                             "text": text})
        said.append("%s Windows pid %d (interop command %d `%s`, age %s, Windows CPU %.2f s, %d MB): it never ran, so "
                    "the job's command returns with an error and the job goes on; taskkill: %s" % (
                        "ended" if ok else "could NOT end", e["win_pid"], e["pid"], e["argv"], _ago(now - e["start"]),
                        e["win_cpu_s"], e["win_mb"], text))
    if d["reading"] == NO_SIGN and not prev.get("told"):
        text = "%s (lane job %s): %s%s" % (unit, info.get("job") or "?", d["why"],
                                            "".join(". " + s for s in said))
        out["told"] = {"at": now, "how": "dry: not written" if dry else _tell_lane(
            text, now, fx.get("log"), NO_SIGN, unit, "run_alive lane look of %s" % unit)}
    elif d["reading"] == FROZEN and d["unowned_freeze"] and not told_frozen:
        text = "%s (lane job %s): %s" % (unit, info.get("job") or "?", d["why"])
        out["told_frozen"] = {"at": now, "how": "dry: not written" if dry else _tell_lane(
            text, now, fx.get("log"), FROZEN, unit, "run_alive lane look of %s" % unit)}
    elif said and not dry:          # a child ended after the run's one line: its end is said once, on its own line
        _tell("%s: %s" % (unit, ". ".join(said)), now, fx.get("log"), head="RUN ALIVE")
    if not dry:
        os.makedirs(os.path.dirname(lane_path(unit, root)), exist_ok=True)
        _write(lane_path(unit, root), out)
    return out


def lane_beat(now=None, root=None, fx=None, dry=False):
    """-> (exit code, {unit: look}, text). 0: every active lane job was looked at; 1: the units could not be listed."""
    now = now or time.time()
    fx = fx or lane_fx()
    try:
        units = fx["units"]()
    except CouldNotLook as e:
        return 1, {}, "LANE LOOK: COULD NOT LOOK: %s" % e
    cached_owners = None
    if any(info.get("freezer") == "frozen" for info in units.values()):
        cached_owners = fx["freeze_owners"]() if "freeze_owners" in fx else read_freeze_owners(root)
    rows = {}
    for unit, info in sorted(units.items()):
        try:
            rows[unit] = lane_look(unit, info, now, root, fx, dry, freeze_owners=cached_owners)
        except Exception as e:  # noqa: BLE001  one job's surprise never stops the look at the others
            rows[unit] = {"of": unit, "reading": "blind", "why": "could not look: %s: %s" % (type(e).__name__, e)}
    text = "lane look: %d active lane jobs" % len(rows)
    return 0, rows, "\n".join([text] + ["  %s  %s" % (u, r["why"]) for u, r in rows.items()])


def _lane_note(got, now):
    r = got.get("reading")
    if r == WORKS:
        return "works: last sign %s ago, %s" % (_ago(now - (got.get("last_work_at") or now)), got.get("last_work_why"))
    if r in (NO_SIGN, UNDECIDED, FROZEN):
        return "%s" % got.get("why")
    return "lane look: %s" % got.get("why")


def _fresh(got, now, key="looked_at"):
    return isinstance(got, dict) and isinstance(got.get(key), (int, float)) and 0 <= now - got[key] <= LIVE_S


def with_lane_notes(text, now=None, root=None):
    """The tick's "waiting on" text with each lane unit's reading of the last LIVE_S after its name: this machine's own
    look, else a look relayed from another host, else "could not look" with each host's last relay (a missing note reads
    as a healthy job). Never raises."""
    try:
        now = now or time.time()
        out = text
        for unit in dict.fromkeys(LANE_UNIT_RX.findall(text or "")):
            got, why = _try(read_lane, unit, root)
            if _fresh(got, now):
                note = "[%s]" % _lane_note(got, now)
            else:
                rel, rwhy = _try(read_relayed, unit, root)
                if _fresh(rel, now) and _fresh(rel, now, "relayed_at"):
                    note = "[on %s, relayed %s ago: %s]" % (GN.show_machine(rel.get("host")), _ago(now - rel["relayed_at"]),
                                                           _lane_note(rel, now))
                else:
                    seen = []
                    if why or rwhy:
                        seen.append("its look file could not be read")
                    seen.append("no lane look of it on this machine in the last hour")
                    for h in relay_hosts(root):
                        if not _fresh(h, now):
                            seen.append("%s: no relay in the last hour" % GN.show_machine(h.get("host")))
                        elif h.get("ok"):
                            seen.append("%s: none among its relayed jobs" % GN.show_machine(h.get("host")))
                        else:
                            seen.append("%s: could not relay (%s)" % (GN.show_machine(h.get("host")), h.get("why")))
                    note = "[could not look: %s]" % "; ".join(seen)
            out = out.replace(unit, "%s %s" % (unit, note), 1)
        return out
    except Exception:  # noqa: BLE001  a note is never worth a tick
        return text


# ---- the lane relay -----------------------------------------------------------------------------------------------
# Guardian (old name SteveDesktop) holds its own local D:\ClaudeWork\rimmandrake\conductor\log.md, but no Conductor
# window reads it, so the Conductor on Archmagi never learned of a hang there
# (RIMMANDRAKE_A_LANE_JOB_THAT_HANGS_ON_STEVEDESKTOP_WRITES_ITS). Worker hosts suppress local lane-look log writes
# (_lane_log_path -> None) so no duplicate line is written there, and Archmagi reads the host's looks through its ssh
# door, as run_host.relay_ends reads its run ends.

# budget: danger=a relayed file kept for every lane job ever relayed (growth with no bound); ends no work: a hung job is
# budget: relayed again at each beat, so its file is never older than one beat, and a file a day old is of a job the host
# budget: no longer reports (its own look file is an hour stale by then)
RELAY_KEEP_S = 86400


def lane_looks(now=None, root=None):
    """-> {unit: look} of this machine's lane looks of the last LIVE_S. A file that cannot be read is skipped (its look
    reads blind on this machine). Pure but for the reads."""
    now = now or time.time()
    out = {}
    for p in sorted(glob.glob(os.path.join(root or DH.state_dir(), "run_alive", "lanes", "*.json"))):
        got, _ = _try(read_lane, os.path.basename(p)[:-5], root)
        if _fresh(got, now):
            out[os.path.basename(p)[:-5]] = got
    return out


def relayed_path(unit, root=None):
    return os.path.join(root or DH.state_dir(), "run_alive", "relayed_lanes", unit + ".json")


def _host_path(host, root=None):
    return relayed_path("host." + host, root)


def read_relayed(unit, root=None):
    """-> the last relayed look of `unit` (from another host), or None. CouldNotLook when the file cannot be read."""
    p = relayed_path(unit, root)
    if not os.path.lexists(p):
        return None
    try:
        with open(p, encoding="utf-8") as fh:
            got = json.load(fh)
    except (OSError, ValueError) as e:
        raise CouldNotLook("%s: %s" % (p, e))
    if not isinstance(got, dict):
        raise CouldNotLook("%s: not an object" % p)
    return got


def relay_hosts(root=None):
    """-> each host's last relay record here ({"host", "looked_at", "ok", "why"}); one that cannot be read is skipped."""
    out = []
    for p in sorted(glob.glob(relayed_path("host.*", root))):
        got, _ = _try(read_relayed, os.path.basename(p)[:-5], root)
        if got:
            out.append(got)
    return out


def host_lane_looks(host, runner=subprocess.run):
    """-> {unit: look} of `host`'s lane looks of the last LIVE_S, read on the host (`run_alive.py lanes` in its seat
    clone). CouldNotLook with the cause when the host cannot be read."""
    import run_host
    target = run_host.door(host)
    if not target:
        raise CouldNotLook("no ssh door to host %r (run_host.HOSTS)" % GN.show_machine(host))
    argv = run_host._ssh(target, "cd %s && python3 src/RimMandrake/rimflow/run_alive.py lanes" % run_host.BENCH)
    try:
        r = runner(argv, capture_output=True, text=True, timeout=CMD_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise CouldNotLook("ssh %s: %s" % (target, e))
    if r.returncode:
        err = " ".join((r.stderr or r.stdout or "").split())
        raise CouldNotLook("ssh %s exited %d: %s" % (target, r.returncode, err[-300:]))  # cut-ok: a reason; the cause ends it
    last = ((r.stdout or "").strip().splitlines() or [""])[-1]
    try:
        got = json.loads(last)
    except ValueError:
        got = None
    if not isinstance(got, dict) or not all(isinstance(v, dict) for v in got.values()):
        raise CouldNotLook("ssh %s gave no lane reading: %r" % (target, last[:200]))  # cut-ok: a reason, not a record
    return got


def relay_host_lanes(host, now=None, runner=subprocess.run, log=None, root=None, dry=False, freeze_owners=None):
    """`host`'s lane looks of the last LIVE_S, read here: each kept in relayed_lanes/ for the tick, and one NEEDS
    CONDUCTOR line in this machine's Conductor log for each job that reads NO SIGN OF WORK or FROZEN with no owning
    freeze record, marked relayed from `host`, once per job/freeze. --dry reads and writes nothing. Changes nothing on
    the host. -> its words; a failure reads "could not relay" with its cause. Never raises."""
    import run_host
    now = now or time.time()
    name = run_host.NAMES.get(host.strip().lower(), host)
    shown = GN.show_machine(name)
    head = "relay lanes: %s:" % shown
    hp = _host_path(name, root)
    if not dry:
        os.makedirs(os.path.dirname(hp), exist_ok=True)
    try:
        looks = host_lane_looks(host, runner)
    except CouldNotLook as e:
        if not dry:
            _write(hp, {"host": name, "looked_at": now, "ok": False, "why": str(e)})
        return "%s could not relay: %s" % (head, e)
    if log is None:
        import publish_watchdog as PW
        log = PW.conductor_log_path()
    owners_by_unit, owner_errors = (
        (freeze_owners() if freeze_owners is not None else read_freeze_owners(root))
        if any(l.get("reading") == FROZEN for l in looks.values()) else ({}, []))
    wrote, said, relayed = 0, [], {}
    for unit, look in sorted(looks.items()):
        prev, _ = _try(read_relayed, unit, root)
        same_job = (prev or {}).get("first_looked_at") == look.get("first_looked_at")
        told = (prev or {}).get("told") if same_job else None
        told_frozen = (prev or {}).get("told_frozen") if (
            same_job and look.get("reading") == FROZEN
            and (prev or {}).get("frozen_since") == look.get("frozen_since")) else None
        rec = dict(look, host=name, relayed_at=now, told=told, told_frozen=told_frozen, host_told=look.get("told"))
        if look.get("reading") == FROZEN:
            owners = list(owners_by_unit.get(unit.removesuffix(".service")) or [])
            if not owners and look.get("freeze_owner"):
                owners = list(look["freeze_owner"])
            frozen_since = look.get("frozen_since") if isinstance(look.get("frozen_since"), (int, float)) else (
                look.get("looked_at") or now)
            why, unowned = _frozen_why(owners, owner_errors, frozen_since, now, look.get("evidence") or "")
            rec["freeze_owner"] = owners
            rec["unowned_freeze"] = unowned
            rec["why"] = why
            if unowned and not told_frozen:
                text = "%s (relayed from %s; lane job, clone %s): %s" % (unit, shown, look.get("clone") or "?", why)
                if dry:
                    said.append("  %s: would write one NEEDS CONDUCTOR line" % unit)
                else:
                    how = _tell_lane(text, now, log, FROZEN, unit, "run_alive lane look of %s, relayed from %s" % (unit, shown))
                    if how.startswith("written"):
                        rec["told_frozen"] = {"at": now, "how": how}
                        wrote += 1
                    else:
                        rec["relay_failed"] = how
                        said.append("  %s: could not relay its NEEDS CONDUCTOR line: %s" % (unit, how))
        elif look.get("reading") == NO_SIGN and not told:
            text = "%s (relayed from %s; lane job, clone %s): %s" % (unit, shown, look.get("clone") or "?", look.get("why"))
            if dry:
                said.append("  %s: would write one NEEDS CONDUCTOR line" % unit)
            else:
                how = _tell_lane(text, now, log, NO_SIGN, unit, "run_alive lane look of %s, relayed from %s" % (unit, shown))
                if how.startswith("written"):
                    rec["told"] = {"at": now, "how": how}
                    wrote += 1
                else:
                    rec["relay_failed"] = how
                    said.append("  %s: could not relay its NEEDS CONDUCTOR line: %s" % (unit, how))
        relayed[unit] = rec
        if not dry:
            _write(relayed_path(unit, root), rec)
    if not dry:
        _write(hp, {"host": name, "looked_at": now, "ok": True, "why": None, "units": sorted(looks)})
        for p in glob.glob(relayed_path("rm-*", root)):       # a job the host no longer reports: its file goes
            got, _ = _try(read_relayed, os.path.basename(p)[:-5], root)
            if got and got.get("host") == name and now - (got.get("relayed_at") or now) > RELAY_KEEP_S:
                os.remove(p)
    return "\n".join(["%s %d lane job(s) looked at in the last hour, %d new NEEDS CONDUCTOR line(s)%s" % (
        head, len(looks), wrote, (" in %s" % log) if wrote else "")] + said
        + ["  %s  %s" % (u, l.get("why")) for u, l in sorted(relayed.items())])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("beat")
    b.add_argument("--dry", action="store_true")
    sub.add_parser("show")
    sub.add_parser("lanes", help="this machine's lane looks of the last hour, one JSON line (the relay reads it)")
    a = ap.parse_args(argv)
    if a.cmd == "lanes":
        print(json.dumps(lane_looks()))
        return 0
    if a.cmd == "beat":
        rc, text = beat(dry=a.dry)
        print(text)
        print(relay_host_ends(dry=a.dry))
        lrc, _, ltext = lane_beat(dry=a.dry)
        print(ltext)
        return rc or lrc
    try:
        with open(reading_path(), encoding="utf-8") as fh:
            print(fh.read())
        return 0
    except OSError as e:
        print("COULD NOT LOOK: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
