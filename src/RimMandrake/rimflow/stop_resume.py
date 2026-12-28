#!/usr/bin/env python3
"""stop_resume: a detached run that a fleet stop killed is brought back by itself (RIMMANDRAKE_CHECKPOINT_HARD_STOP_NOT_KILL).

An account switch (`claude-account use`, the plan's or a hand's) and the plan's hard stop (`claude-account fleet-stop`)
SIGTERM every Claude process. A detached run dies with no result JSON; its finish and return steps record the kill
and bundle the clone, and until 2026-11-17 nothing relaunched it (the 03:35 hard stop killed a 3 h 40 min Fable run;
a hand relaunched it at 05:57). Forensics: D:\\ClaudeWork\\rimmandrake\\conductor\\mass_kill_20261117_0335.md.

  scan    read-only: each killed run on a stop and what the sweep would do with it
  sweep   resume each one (the same session when its transcript is there, else its saved brief plus a note), park it
          while no account has headroom (the plan's newest pass is soft, stop or stopped), mark one already relaunched
  kick    scan, and start `sweep` as its own unit when there is work (account_actuator.check calls this every pass;
          a killed run's return step calls it for that run at once, detached_helper.kick_stop_resume)

A run is resumed when detached_helper.killed() says it was killed (a run that wrote its result never is, nor one that
`pipe stop --kill` killed: detached_helper.stop_resume_may_carry), its end
falls on a stop (or it has no end and a stop came after its launch), no later run of its item exists, its item is
still open, it is not the maturation tick's (that tick retries the runs in its own books,
RIMMANDRAKE_RETRY_RUN_KILLED_BY_ACCOUNT_SWITCH_CYCLE_KEPT) and its return step is done. A note never states spend,
a limit or what is left of one (Conductor brief 2026-11-17).

A run that a crash of this machine killed is resumed too (page design/specs/2026-12-28-crash-resume/boundary.md): its
finish is run first when it never ran, then it goes on in its own session and clone, once for each boot, when the
machine is under its load line and no hand launch waits for room.

Not seen: a bare `claude-account fleet-stop` neither the plan nor `use` logged. With the plan's HOLD set or its timer
stopped nothing kicks a sweep (run `stop_resume.py sweep` by hand).
"""
import argparse
import datetime
import fcntl
import functools
import glob
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
from pinned_py import PINNED_PY  # noqa: E402

REPO = DH.REPO
PLAN_DIR = os.environ.get("RM_SWITCH_PLAN_DIR", "/mnt/d/ClaudeWork/rimmandrake/switching_plan")   # account_actuator.OUT
ACCT_LOG = os.path.join(os.environ.get("RM_ACCOUNTS_DIR", os.path.expanduser("~/.claude-accounts")), "log.jsonl")
# a kill belongs to a stop logged up to 15 min after it: `use` logs after its stop AND the fleet relaunch, and the plan
# gives `use` 600 s (rimflow-operations skill, traps); the plan's own stop line came 2 s after the 03:35:15.9 kill
BEFORE_S = 900
AFTER_S = 120          # finish stamps `ended` once systemd has run it: after the kill, not before
# a hard stop stands until some account refills; every weekly cap refills within 7 d, so a run parked by a stop is
# still read on the first pass with headroom (32 h was the longest measured, 03:35 -> 11:59 next day)
STOP_LOOKBACK_S = 8 * 86400
LAUNCH_LOOKBACK_S = 10 * 86400   # runs launched longer ago are read only if their record was written since STOP_LOOKBACK_S
# stops before this landed were handled by hand (the 2026-11-17 morning kills were relaunched 05:57 and 06:04)
CUTOFF = datetime.datetime(2026, 11, 17, 16, 30, tzinfo=datetime.timezone.utc).timestamp()
FRESH_S = 20 * 60      # account_actuator.NOTICE_FRESH_S: an older reading means the plan's timer stopped
CLAIM_S = 900          # a claim older than this is a sweep that died mid-launch (the later-record check still holds)
MAX_TRIES = 3          # a resume refused this many times is said so, and then tried every REFUSED_WAIT_S
# the danger: a launch sent again on every pass into the same refusal (the night of 2026-11-20, REPAIR_LAUNCH_MOST)
REFUSED_WAIT_S = 3600
RETURN_GRACE_S = DH.RETURN_WAIT_S + 300     # a return not done by then is not waited for
# a run's own transcript begins within 64 s of its launch (427 runs on 2026-11-17, measured: clone sync, then claude)
SESSION_START_S = 300
# "grace": a switch is held a few minutes for the checkpoint signal (RIMMANDRAKE_CHECKPOINT_SIGNAL_BEFORE_SOFT_SWITCH):
# a run resumed then is killed again by it
NO_HEADROOM = ("soft", "stop", "stopped", "grace")
DECISIONS = ("normal", "soft", "switch", "stop", "stopped", "start", "hold", "poll", "passive", "grace")
ACTIONABLE = ("resume", "park", "mark", "refuse", "say_refused", "finish", "closed")
SWEEP_UNIT = "rm-stop-resume"
# A run that a crash killed was alive when its machine went down: its transcript was written this short before the end
# of that boot. Danger: a record left `running` for days is revived. Evidence: the two runs of 2026-12-27 were silent 12
# and 14 min at the crash, and one command of a run may last 2 h (Bash's own longest).
CRASH_QUIET_S = 7500
# the crash of 2026-12-27 11:58 PM PST is the first this program reads; each crash before it was handled by hand
CRASH_CUTOFF = datetime.datetime(2026, 12, 28, 7, 0, tzinfo=datetime.timezone.utc).timestamp()
# what a crashed run's launch said of it, kept by its resume. Not kept: despite_off and despite_load, one start's pass
CRASH_KEEPS = ("game_mods", "direct", "effort", "next_act_owner", "by_program", "continue_on_cap", "cap_continues_used",
               "why_chosen", "ordered_fix", "launch_order", "continue_root", "continue_root_item", "continue_n",
               "continue_brief_src")


def epoch(s):
    if isinstance(s, (int, float)):
        return float(s)
    try:
        return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def local(t):
    return time.strftime("%Y-%m-%d %H:%M %Z", time.localtime(t))


def jsonl(path):
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for ln in f:
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def stop_events(plan_dir=None, acct_log=None, now=None, cutoff=CUTOFF):
    """-> [{ts, kind: switch|stop, what}], oldest first: the plan's acted `use`/`fleet-stop` that returned 0 and
    claude-account's own `use` lines that changed the account (a hand switch shows only there)."""
    now = now or time.time()
    out = []
    for r in jsonl(os.path.join(plan_dir or PLAN_DIR, "log.jsonl")):
        if not r.get("acted") or r.get("dry"):
            continue
        # a failed switch off a spent account stops the fleet as its fallback; that stop is logged under `brake`
        for key, res in list((r.get("result") or {}).items()) + list((r.get("brake") or {}).items()):
            # route-stop: the route guard stopped the detached runs of one ending account (account_actuator.route_guard)
            if key in ("use", "fleet-stop", "route-stop") and isinstance(res, list) and res and res[0] == 0:
                kind = "switch" if key == "use" else "stop"
                out.append({"ts": epoch(r.get("at")), "kind": kind,
                            "what": ("%s -> %s" % (r.get("live"), r.get("to"))) if kind == "switch" else (r.get("why") or "")})
    for r in jsonl(acct_log or ACCT_LOG):
        if r.get("op") == "use" and r.get("changed"):
            out.append({"ts": epoch(r.get("ts")), "kind": "switch", "what": "%s -> %s" % (r.get("from"), r.get("to"))})
    return sorted((e for e in out if e["ts"] and cutoff <= e["ts"] <= now + 60 and e["ts"] >= now - STOP_LOOKBACK_S),
                  key=lambda e: e["ts"])


def headroom(plan_dir=None, now=None):
    """-> (bool, why): may a killed run be relaunched now? No while the plan's newest pass (<= 20 min old) is soft, stop or
    stopped, or its act failed; with no fresh pass, the notice decides (state none and fresh)."""
    now = now or time.time()
    d = plan_dir or PLAN_DIR
    passes = [r for r in jsonl(os.path.join(d, "log.jsonl")) if r.get("do") in DECISIONS and not r.get("dry")]
    last = passes[-1] if passes else None
    t = epoch((last or {}).get("at"))
    if last and t and now - t <= FRESH_S and last.get("do") != "passive":
        do = last["do"]
        if do in NO_HEADROOM:
            return False, "the plan's pass at %s reads %s" % (local(t), do)
        bad = [k for k, v in (last.get("result") or {}).items() if isinstance(v, list) and v and v[0] != 0]
        if last.get("acted") and bad:
            return False, "the plan's %s at %s failed (%s)" % (do, local(t), ", ".join(bad))
        return True, "the plan's pass at %s reads %s" % (local(t), do)
    try:
        with open(os.path.join(d, "notice.json"), encoding="utf-8") as f:
            n = json.load(f)
    except (OSError, ValueError):
        n = {}
    nt = epoch(n.get("at"))
    if n.get("state") == "none" and nt and now - nt <= FRESH_S:
        return True, "the plan's notice at %s reads none" % local(nt)
    return False, "no fresh plan reading (newest pass %s, notice %s)" % (
        local(t) if t else "none", ("%s at %s" % (n.get("state"), local(nt))) if nt else "none")


def launched_at(name):
    m = re.search(r"-(\d{9,11})$", name)
    return int(m.group(1)) if m else None


def recent_records(root, now):
    d = DH.runs_dir(root)
    try:
        names = os.listdir(d)
    except OSError:
        return []
    out = []
    for n in names:
        u = DH.record_unit(n)       # a run record by name, never another writer's file (detached_helper.RECORD_NAME)
        if not u:
            continue
        t = launched_at(u)
        if t is not None and t < now - LAUNCH_LOOKBACK_S:
            try:     # an old launch is still read while its record was written within the stop lookback (a long run
                fresh = os.stat(os.path.join(d, n)).st_mtime >= now - STOP_LOOKBACK_S    # that died lately, or a parked one)
            except OSError:
                fresh = False
            if not fresh:
                continue
        rec = DH.read_record(u, root)
        if DH.is_record(rec, u) and rec.get("item"):
            out.append(rec)
    return out


TICK_BOOKS = ("ingame_auto", "blind_auto")    # the books whose killed runs the tick retries (maturation_dispatch.retriable)


def tick_book_units():
    """-> the units of the Maturation tick's books on this machine (<state>/maturation/state.json, maturation_dispatch.
    sdir), each entry's unit and the kills it carries; none when the file is absent or unreadable (the tick then
    retries nothing of this machine's here, and stop_resume carries the run on)."""
    d = os.environ.get("RM_MATURATION_DISPATCH_DIR") or os.path.join(DH.state_dir(), "maturation")
    try:
        with open(os.path.join(d, "state.json"), encoding="utf-8") as f:
            st = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for m in (st.get("mods") or {}).values() if isinstance(st, dict) else ():
        for book in TICK_BOOKS:
            for e in (m.get(book) or []) if isinstance(m, dict) else ():
                if isinstance(e, dict):
                    out += [u for u in [e.get("unit")] + list(e.get("killed_before") or []) if isinstance(u, str) and u]
    return out


def maturation_units(repo):
    """-> the text of every maturation book: a unit named in one is the maturation tick's to retry. The tick's books are
    its state.json (tick_book_units); the stage records' runs are read too (the books of before)."""
    texts = list(tick_book_units())
    for p in glob.glob(os.path.join(repo, "design", "concepts", "*", "version", "stage_record.json")):
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                texts.append(f.read())
        except OSError:
            continue
    return "\n".join(texts)


def item_closed(repo, item):
    items = os.path.join(repo, "infrastructure", "state", "items")
    if os.path.isfile(os.path.join(items, item + ".md")) or not os.path.isfile(os.path.join(items, "closed", item + ".md")):
        return False
    # A broken live reading can reopen an item without moving its prose.
    import model
    ledger = os.path.join(repo, "infrastructure", "state", "ledger", "events.jsonl")
    entry = model.replay_clone(ledger).items.get(item)
    return entry is None or entry.state in model.TERMINAL


def first_ts(path, lines=60):
    return opening(path, lines)[0]


def opening(path, lines=60):
    """-> (first timestamp, entrypoint, first user prompt) of a transcript, each None when its first `lines` lines lack
    it (the prompt is within them in 436 of 436 runs' own transcripts, measured)."""
    t = ep = prompt = None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for _ in range(lines):
                ln = f.readline()
                if not ln:
                    break
                try:
                    d = json.loads(ln)
                    t = t or epoch(d.get("timestamp"))
                    ep = ep or d.get("entrypoint")
                    if prompt is None and d.get("type") == "user":
                        c = (d.get("message") or {}).get("content")
                        if isinstance(c, list):
                            c = " ".join(str(x.get("text") or "") for x in c if isinstance(x, dict))
                        prompt = c if isinstance(c, str) else ""
                except (ValueError, AttributeError):
                    continue
                if t and ep and prompt is not None:
                    break
    except OSError:
        pass
    return t, ep, prompt


def brief_head(rec, n=200):
    """-> the opening of the brief the run was launched with, or None (runs launched before brief_src landed)."""
    try:
        with open(rec.get("brief_src") or "/nonexistent", encoding="utf-8", errors="replace") as f:
            return " ".join(f.read(4 * n).split())[:n] or None
    except OSError:
        return None


def session_of(rec, projects=None):
    """-> the run's session id whose transcript exists, or None: the record's own resume_session, else the transcript in
    its clone's project folder that began at its launch and whose first prompt is this run's: it names the run's item
    (the launch footer does; 436 of 436 runs' own transcripts did, and the 3 other sessions begun at a launch did not,
    measured 2026-11-17) and, where the brief was saved, opens with its brief. The earliest such."""
    sid = rec.get("resume_session")
    if sid and DH.find_transcript(sid, projects):
        return sid
    if rec.get("shared_start"):     # named at launch (detached_helper.shared_start_plan); its prompt names no item
        sid = rec.get("session")
        if sid:
            return sid if DH.find_transcript(sid, projects) else None
        # a finish before 2026-12-28 wrote None over the session of a killed run: its prompt is the shared one
        item, head = "", " ".join(DH.SHARED_PROMPT.split())
    else:
        item, head = rec.get("item") or "", brief_head(rec)
    at = rec.get("at") or 0
    best = None
    for p in glob.glob(os.path.join(DH.project_dir(rec.get("clone") or "/nonexistent", projects), "*.jsonl")):
        stem = os.path.basename(p)[:-6]
        t, ep, prompt = opening(p)
        if not DH.SESSION_RE.match(stem) or t is None or not (at - 2 <= t <= at + SESSION_START_S):
            continue
        if ep == "cli":  # an interactive window's session; a detached run's is "sdk-cli" (427 of 427 found, measured)
            continue
        flat = " ".join((prompt or "").split())
        if item not in flat or (head and head not in flat):
            continue     # another session begun in the clone at the launch (a hand's, a hook test's, another run's)
        if best is None or t < best[0]:
            best = (t, stem)
    return best[1] if best else None


def on_stop(rec, stops):
    """-> the stop that killed the run, or None."""
    end, at = rec.get("ended"), rec.get("at") or 0
    for s in stops:
        if end:
            if s["ts"] - BEFORE_S <= end <= s["ts"] + AFTER_S:
                return s
        elif s["ts"] > at:
            return s
    return None


def own_stop(rec):
    """-> the stop that a run's own result names, or None: the account end's write-now stop that escalated to a kill
    (control.kill_words). That stop is logged on no machine's plan or switcher log, and the switch it waits for can come
    more than BEFORE_S after the kill: SteveDesktop 2026-12-14, killed at 10:22 AM PST, switch asked at 10:25 failed,
    the next ask 30 min later (RIMMANDRAKE_AFTER_AN_ACCOUNT_SWITCH_THE_OTHER_MACHINE_AND_AN)."""
    import control as C
    res = str(rec.get("result") or "")
    if C.ACCOUNT_END_KILL in res and rec.get("ended"):
        return {"ts": rec["ended"], "kind": "stop", "what": res}
    return None


def last_sign(rec, before, projects=None):
    """-> the last time before `before` that the run gave a sign of life: its launch, or a write to a transcript of its
    clone's project folder (its subagents' too)."""
    signs = [rec.get("at") or 0]
    d = DH.project_dir(rec.get("clone") or "/nonexistent", projects)
    for p in glob.glob(os.path.join(glob.escape(d), "**", "*.jsonl"), recursive=True):
        try:
            m = os.path.getmtime(p)
        except OSError:
            continue
        if m < before:
            signs.append(m)
    return max(signs)


def crash_stop(rec, boot, projects=None, cutoff=CRASH_CUTOFF):
    """-> (the crash of this machine that killed the run, as a stop, or None; why not, or ""). boot: DH.boot_facts' dict.
    detached_helper.restart_kill says that the process died with the machine (or did at the run's finish: the record
    keeps it, so a second boot does not lose a run that waits). The crash is the end of the boot that held the run's
    last sign of life, and the sign lies at most CRASH_QUIET_S before it. With no journal, this boot is that end."""
    why, unread = DH.restart_kill(rec, boot)
    if not why and str(rec.get("result") or "").startswith("killed"):
        why = rec.get("restart_kill")
    if not why:
        old = isinstance(rec.get("ended"), (int, float)) and rec["ended"] < cutoff
        return None, ("could not look for a crash: %s" % unread) if unread and not old else ""
    now_boot = boot.get("boot")
    if not isinstance(now_boot, (int, float)):
        return None, "could not look for a crash: %s" % (boot.get("why") or "the boot time could not be read")
    last = last_sign(rec, now_boot, projects)
    # the boot is found by its start: a crash loses the journal's newest lines, so a transcript can be newer than its end
    held = [e for first, e in sorted(boot.get("boots") or []) if first <= last and e < now_boot]
    end = max(held[-1], last) if held else now_boot
    if end < cutoff:
        return None, ""
    if end - last > CRASH_QUIET_S:
        return None, ("its last sign of life was at %s, %d min before the machine went down at %s%s: nothing shows that it "
                      "was at work then" % (local(last), (end - last) // 60, local(end),
                                            (" (%s)" % boot["why"]) if boot.get("why") else ""))
    return {"ts": end, "kind": "crash", "what": why, "boot": now_boot}, ""


def crash_line(rec, boot, projects=None, world=None):
    """What detached_helper.finish says of a run that a machine restart killed. -> (stop_resume resumes it, the line)."""
    if (rec.get("env") or {}).get("RM_WORK_BUNDLE"):
        return False, ""        # work_bundle.py decides, and says so itself
    if rec["unit"] in maturation_units(REPO):
        return False, "The Maturation tick retries it (named in its books)"
    stop, why = crash_stop(rec, boot, projects)
    if stop:
        world = world or crash_world(REPO)
        gate, no = world["gate"](rec, rec["item"])
        why = no if gate == "voided" else "%s is closed" % rec["item"] if world["closed"](rec["item"]) else ""
    if stop and not why:
        return True, ("stop_resume.py resumes it by itself, once, in its own session and clone with its first model, "
                      "at a pass of the account plan when the machine has room. Do not relaunch it by hand")
    return False, "It is not resumed by itself: %s" % (why or "the crash came before stop_resume.py read crashes")


def load_figures():
    """-> (the load one started run adds, the seconds until the load average shows it): the lane's own two settings."""
    import control_settings as CS
    return CS.setting("ticket_lane.load_per_run"), CS.setting("ticket_lane.load_lag_s")


def crash_world(repo, crash=None):
    """The readings and acts of a crash resume; `crash` holds a test's stand-ins by name."""
    import hand_queue as HQ
    import left_open_continue as LOC
    import machine_line as ML

    def closed(item):       # a direct line and an ops alarm have no item file: the ledger alone says that it is closed
        import model
        entry = model.replay_clone(os.path.join(repo, "infrastructure", "state", "ledger", "events.jsonl")).items.get(item)
        return entry is not None and entry.state in model.TERMINAL
    w = {"boot": DH.boot_facts, "load": ML.read_local, "line": ML.line_of, "queue": HQ.entries, "closed": closed,
         "gate": lambda rec, item: LOC.gate_why(rec, item, None), "busy": DH.clone_busy, "finish": DH.finish_dead,
         "cutoff": CRASH_CUTOFF}
    w.update(crash or {})
    return w


def machine_here():
    """-> this machine's key, as hand_queue.pinned names the machine of a launch."""
    import game_names
    import machine_route as MR
    return game_names.machine_key(MR.this_machine())


def queue_wait(rec, sid, entries):
    """-> why a crash resume waits for the hand queue, or None: the queue holds this very run's launch, or a launch that
    waits for room on this machine and came first."""
    import hand_queue as HQ
    here = machine_here()
    for e in entries:
        argv = [str(a) for a in e.get("argv") or []]
        if e.get("item") == rec["item"] or (sid and any(sid in a for a in argv)):
            return "the hand queue holds a launch of it (%s)" % e.get("id")
        if HQ.pinned(argv) in (None, here):
            return "the hand queue's launch %s (%s) waits for room and goes first" % (e.get("id"), e.get("key"))
    return None


def load_wait(world, recs, now, since):
    """-> why the machine has no room for one more run now, or None. The runs started since `since` within the lag are not
    in the load average yet, so each counts. A load that cannot be read holds nothing, as for a hand launch."""
    r = world["load"]()
    line = None if "could_not_look" in r else world["line"](r.get("cores"))[0]
    if line is None:
        return None
    try:
        per, lag = load_figures()
    except Exception as e:  # noqa: BLE001  the other runs of the sweep go on
        return "the lane's load settings could not be read (%s: %s)" % (type(e).__name__, e)
    recent = sum(1 for x in recs if (x.get("at") or 0) >= max(since, now - lag) and
                 x.get("status") not in ("launch_failed", "refused") and not x.get("host"))
    load = max(r["load1"], r["load5"])
    if load + per * recent < line:
        return None
    return "the load is %.1f and %d run(s) started just now, and the machine's line is %g" % (load, recent, line)


def clear_dead_locks(clone, before):
    """Remove the git lock files that a process of the boot before left in the clone: its owner died with the machine, and
    git refuses every commit while one stands. -> their paths."""
    out = []
    for p in glob.glob(os.path.join(glob.escape(clone), ".git", "**", "*.lock"), recursive=True):
        try:
            if os.path.isfile(p) and os.path.getmtime(p) < before:
                os.remove(p)
                out.append(p)
        except OSError:
            continue
    return out


def crash_clone(rec):
    """-> the crashed run's own clone when it still stands and can carry the run on, or None. A clone that was given back
    is another run's by now; one whose files the crash broke is left as it stands, and the note names it."""
    c = rec.get("clone")
    gone = rec.get("returned") and DH.owns_clone(rec) and rec.get("handed_over") != c
    if not c or gone or not os.path.isdir(c) or not DH.clone_can_start(c):
        return None
    try:
        r = subprocess.run(["git", "-C", c, "status", "--porcelain"], capture_output=True, text=True, timeout=600,
                           stdin=subprocess.DEVNULL)    # budget: class=git
    except (OSError, subprocess.SubprocessError):
        return None
    return c if r.returncode == 0 else None


def relaunch_of(rec, stop, siblings, victim=lambda x: False):
    """-> the unit of a run of the same item launched after this one died (a hand or sweep relaunch), or None. A run
    launched before the death is a second run that may have died at the same stop, a run `victim` says this stop
    killed too is a twin, never a relaunch, and one resumed from another stopped run is that run's relaunch."""
    # a crashed run's finish runs after the boot: its record's end is not its death
    died = stop["ts"] if stop["kind"] == "crash" else rec.get("ended") or (stop["ts"] - BEFORE_S)
    later = sorted((x for x in siblings if x["unit"] != rec["unit"] and (x.get("at") or 0) > max(rec.get("at") or 0, died - 60)
                    and x.get("status") not in ("launch_failed", "refused") and x.get("resumed_from") in (None, rec["unit"])
                    and not victim(x)),
                   key=lambda x: x.get("at") or 0)
    return later[0]["unit"] if later else None


def classify(rec, stops, siblings, ctx, now):
    """-> None (nothing to do with it) or {unit, item, act, why, stop?}."""
    unit, item = rec["unit"], rec["item"]
    base = {"unit": unit, "item": item}
    if rec.get("resumed_by") or rec.get("resume_gave_up") or rec.get("resume_refused") or rec.get("resume_closed"):
        return None
    st = rec.get("status")
    if st == "finished" and not DH.stop_resume_may_carry(rec.get("result")):
        return None     # it ended, or `pipe stop --kill` killed it: his or the Conductor's kill is never carried on
    if st not in ("finished", "running", "launching"):
        return None
    world = ctx["crash"]
    stop, unread = crash_stop(rec, ctx["boot"](), ctx["projects"], world["cutoff"])
    stop = stop or on_stop(rec, stops) or own_stop(rec)
    if not (stop or unread) or not DH.killed(rec, ctx["runner"], now):
        return None
    if not stop:
        return {**base, "act": "skip", "why": unread}
    base["stop"] = stop
    crash = stop["kind"] == "crash"
    sid = session_of(rec, ctx["projects"])
    if crash:       # a hand may resume the session under another item's name
        hand = [y["unit"] for y in ctx["all"] if y["unit"] != unit and sid and y.get("resume_session") == sid and
                (y.get("at") or 0) > stop["ts"] and y.get("status") not in ("launch_failed", "refused")]
        by = rec.get("continued_by") or (hand[0] if hand else None)
        if by:
            return {**base, "act": "mark", "why": "already relaunched as %s" % by, "by": by}
    claims = [y["resume_claim"] for y in siblings if y["unit"] != unit and y.get("resume_claim") and not y.get("resumed_by")]
    taken = {y.get("resumed_by") for y in siblings if y["unit"] != unit}

    def victim(x):  # launched before this stop, killed by it: a twin that needs its own resume; or another stopped
        # run's relaunch: named as its successor, or launched after its claim that never got the successor's name (a
        # sweep that died mid-launch, before it could write resumed_from)
        if x["unit"] in taken or (not x.get("resumed_from") and any(c <= (x.get("at") or 0) for c in claims)):
            return True
        return ((x.get("at") or 0) < stop["ts"] and on_stop(x, [stop]) is stop and not x.get("resumed_from")
                and DH.killed(x, ctx["runner"], now))
    later = relaunch_of(rec, stop, siblings, victim)
    if later:
        return {**base, "act": "mark", "why": "already relaunched as %s" % later, "by": later}
    if unit in ctx["books"]:
        return {**base, "act": "skip", "why": "the maturation tick retries it (named in its books)"}
    if item_closed(ctx["repo"], item):
        return {**base, "act": "skip", "why": "%s is closed" % item}
    if crash:
        if (rec.get("env") or {}).get("RM_WORK_BUNDLE"):
            return {**base, "act": "skip", "why": "its work bundle decides (work_bundle.py)"}
        gate, no = world["gate"](rec, item)
        if no:
            return {**base, "act": "skip" if gate == "voided" else "wait", "why": no}
        c = rec.get("clone") or ""
        if os.path.isdir(c) and not rec.get("returned") and world["busy"](c):
            return {**base, "act": "wait", "why": "a process works in its clone %s" % c}
    elif st == "finished" and not rec.get("returned") and now - (rec.get("ended") or now) < RETURN_GRACE_S:
        return {**base, "act": "wait", "why": "its return step is not done yet"}
    claim = rec.get("resume_claim")
    if claim and now - claim < CLAIM_S:
        return {**base, "act": "wait", "why": "another sweep claimed it at %s" % local(claim)}
    n, last = int(rec.get("resume_attempts") or 0), str(rec.get("resume_last_refusal") or "")
    if n >= MAX_TRIES:
        why = "refused %d times (last: %s)" % (n, last)
        # a launch that never started spends no resume (failure_class): it is said once, then tried every REFUSED_WAIT_S
        if not rec.get("resume_refused_said"):
            return {**base, "act": "say_refused", "why": why}
        due = (rec.get("resume_refused_at") or 0) + REFUSED_WAIT_S
        if now < due:
            return {**base, "act": "wait", "why": "%s; the next try from %s" % (why, local(due))}
    if world["closed"](item):       # kept on the record: the reading replays the ledger, about 6 s at each pass
        return {**base, "act": "closed", "why": "%s is closed" % item}
    brief = None
    if not sid:
        try:
            with open(rec.get("brief_src") or "/nonexistent", encoding="utf-8") as f:
                brief = f.read()
        except OSError:
            brief = None
        if not (brief or "").strip():
            return {**base, "act": "refuse", "why": "no transcript and no saved brief: it cannot be relaunched by "
                                                   "itself; relaunch it by hand"}
    full = crash and (queue_wait(rec, sid, world["queue"]()) or load_wait(world, ctx["all"], now, stop["ts"]))
    if full:
        return {**base, "act": "wait", "why": full}
    if not ctx["headroom"][0]:
        if rec.get("parked"):
            return {**base, "act": "parked", "why": ctx["headroom"][1]}
        return {**base, "act": "park", "why": ctx["headroom"][1]}
    if st != "finished":        # a launch is refused while a dead run holds the clone
        return {**base, "act": "finish", "why": "its finish never ran: it is finished as killed, then resumed"}
    return {**base, "act": "resume", "session": sid, "brief": brief,
            "why": ("the same session %s" % sid) if sid else "its saved brief (no transcript)"}


def scan(now=None, root=None, plan_dir=None, acct_log=None, repo=None, projects=None, runner=subprocess.run,
         cutoff=CUTOFF, only=None, crash=None):
    """-> [{unit, item, act, why, ...}] for every recent run a stop killed (or the one named `only`). Reads only."""
    now = now or time.time()
    stops = stop_events(plan_dir, acct_log, now, cutoff)
    recs = recent_records(root, now)
    by_item = {}
    for r in recs:
        by_item.setdefault(r["item"], []).append(r)
    ctx = {"runner": runner, "repo": repo or REPO, "projects": projects, "books": maturation_units(repo or REPO),
           "headroom": headroom(plan_dir, now), "all": sorted(recs, key=lambda x: x.get("at") or 0),
           "crash": crash_world(repo or REPO, crash)}
    ctx["boot"] = functools.lru_cache(maxsize=None)(ctx["crash"]["boot"])      # read once, and only when a run was killed
    out = []
    for r in sorted(recs, key=lambda x: x.get("at") or 0):
        if only and r["unit"] != only:
            continue
        x = classify(r, stops, by_item[r["item"]], ctx, now)
        if x:
            out.append(x)
    return out


def how_stopped(stop):
    if stop["kind"] == "crash":
        return "a crash of the machine"
    if stop["kind"] == "switch":
        return "an account switch (%s)" % stop["what"]
    return "a hard stop of the whole fleet (no account had headroom)"


def given_clone(rec):
    """-> the clone the stopped run was handed (`--clone`, kept by its return), or None: a pool clone is synced afresh."""
    c = rec.get("clone")
    return c if str(rec.get("clone_how") or "").startswith("given ") and c and os.path.isdir(c) else None


def note(rec, x, now):
    """The resume prompt (same session) or the head of the relaunch brief. Never a word on spend or its limit."""
    stop = x["stop"]
    parked = rec.get("parked")
    crash = stop["kind"] == "crash"
    lines = ["RESUMED AFTER %s (stop_resume.py, %s)." % ("A CRASH OF THE MACHINE" if crash else "A FLEET STOP", local(now)),
             "Your run %s on %s was stopped at %s by %s%s. That was not your doing, and nothing is wrong with the work."
             % (rec["unit"], rec["item"], local(stop["ts"]), how_stopped(stop),
                (", and parked until an account had headroom again") if parked else "")]
    if x.get("clone"):
        where = ("You are back in your own clone, %s, as it stood when the machine went down, with your unpublished work. "
                 "Read `git status` first: a file that you were writing at that moment can be cut short." % x["clone"])
    elif not crash and given_clone(rec):
        where = "You are back in the clone you were given, %s, as it stood when you stopped." % rec["clone"]
    else:
        where = "Your clone now stands on origin/main: what you had not published is not in it."
    if x.get("session"):
        lines.append("This is the same session, resumed: everything above is your own earlier work. " + where)
    else:
        lines.append("This is a fresh session with no memory of the stopped one: its brief follows below this note, "
                     "unchanged. " + where)
    if rec.get("bundle"):
        lines.append("What the stopped run had not published was saved in %s: HEAD (the commit it stood on), "
                     "diff.patch (apply it with `git apply`), untracked.tar (`tar -xf` it in the clone) and deleted "
                     "(the paths it had removed). Restore what is still wanted." % rec["bundle"])
    elif x.get("clone"):
        pass
    elif rec.get("status") in ("running", "launching") or not rec.get("returned"):
        lines.append("Its return step never ran: its old clone may still stand at %s with unpublished work in it."
                     % rec.get("clone"))
    else:
        lines.append("Its return step saved no unpublished work.")
    if crash:
        lines.append("Every command, subagent and game call of yours that was running died with the machine: look at what "
                     "each one left before you start it again.")
    lines.append("First read `git log --oneline -15` and `python3 src/RimMandrake/rimflow/cli.py show %s`; do not redo "
                 "work that is already published. Then carry on with %s from where it stopped." % (rec["item"], rec["item"]))
    text = "\n".join(lines) + "\n"
    if x.get("brief"):
        text += "\n---- the stopped run's brief ----\n" + x["brief"].rstrip() + "\n"
    return text


def with_card_text(item, text, repo):
    """A by-card item's brief must carry the picked option's words (detached_helper.card_refusal): add any missing."""
    try:
        import card_capture
        cards = card_capture.item_cards(item, events_dir=os.path.join(repo, DH.EVENTS_REL))
        missing = card_capture.brief_missing(text, cards)
    except Exception:  # noqa: BLE001  the launch's own gate still decides
        return text
    if missing:
        text += "\nWhat the card said:\n" + "\n".join("- " + m for m in missing) + "\n"
    return text


def say(text, now, path=None):
    try:
        DH.conductor_line(text, now, path=path, head="STOP RESUME")
    except Exception as e:  # noqa: BLE001  a log that cannot be written never stops a resume
        print("conductor log not written: %s" % e, file=sys.stderr)


def journal(root, row):
    try:
        with open(os.path.join(DH.runs_dir(root), "stop_resume.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError:
        pass


def resume(rec, x, now, root, repo, projects, launch_fn, log_path):
    unit = rec["unit"]
    crash = x["stop"]["kind"] == "crash"
    rec["resume_claim"] = now
    clone = crash_clone(rec) if crash else given_clone(rec)
    owned = crash and clone and DH.owns_clone(rec)
    steps = rec.get("return_steps")
    if crash:
        rec["session"] = rec.get("session") or x.get("session")     # a resume by hand finds the run and its cap by it
        x = dict(x, clone=clone)
    if owned:       # the clone goes to the resumed run as it stands: no return step bundles or deletes it from here on
        rec.update(returned=now, handed_over=clone, return_steps=["the clone goes to the run that resumes this one"])
    DH.write_record(rec, root)
    brief = with_card_text(rec["item"], note(rec, x, now), repo)
    max_s = rec.get("max_s") or "none"
    # the mods a hand launch recorded (detached_helper.hand_game_mods) go with it: control's one read (the one-mod rule,
    # holds, OFF switches) decides the relaunch as it decided the launch; the env carries RM_CONTROL_MOD and its work
    kw = {"extra": {"game_mods": list(rec["game_mods"])}} if rec.get("game_mods") else {}
    if crash:
        kw = {"extra": dict({k: rec[k] for k in CRASH_KEEPS if rec.get(k)}, crash_resume_of=unit)}
    # the pick named the account of the launch, which the stop ended: the resume runs on the account that is live now
    # (2026-12-12, SteveDesktop: each resume was refused "live account steven is not the picked account system")
    env = {k: v for k, v in (rec.get("env") or {}).items() if k != "RM_PICKED_ACCOUNT"}
    try:
        code, text = launch_fn(rec.get("seat"), rec["item"], brief, rec.get("model"), max_s,
                               rec.get("budget_usd") or 0.0, now=now, env=env or None,
                               resume_session=x.get("session"), projects=projects, clone=clone,
                               skip_launch_checks="resume of %s after %s: the same run, whose launch checks already ran"
                                                  % (unit, "a crash" if crash else "a fleet stop"), **kw)
    except Exception as e:  # noqa: BLE001
        code, text = 1, "%s: %s" % (type(e).__name__, e)
    rec = DH.read_record(unit, root) or rec
    rec.pop("resume_claim", None)
    m = re.match(r"DETACHED (\S+)", text or "")
    if code == 0 and m:
        new = m.group(1)
        rec.update({"resumed_by": new, "resumed_at": now, "resume_how": "session" if x.get("session") else "brief"})
        DH.write_record(rec, root)
        nr = DH.read_record(new, root)
        if nr:
            nr["resumed_from"] = unit
            if owned and DH.same_path(nr.get("clone"), clone):      # the pool's clone: this run's return gives it back
                nr["clone_how"] = "reused %s, handed over by %s" % (clone, unit)
            DH.write_record(nr, root)
        say("resumed %s (%s, stopped %s by %s) as %s, %s" % (unit, rec["item"], local(x["stop"]["ts"]),
                                                         how_stopped(x["stop"]), new, x["why"]), now, log_path)
        return {**x, "act": "resumed", "new": new}
    if owned:
        for k in ("returned", "handed_over", "return_steps"):
            rec.pop(k, None)
        if steps:
            rec["return_steps"] = steps
    return refused(rec, x, text, now, root)


def refused(rec, x, text, now, root):
    """A try that did not start the run, kept on the record: classify counts them (MAX_TRIES, REFUSED_WAIT_S)."""
    rec["resume_attempts"] = int(rec.get("resume_attempts") or 0) + 1
    rec["resume_last_refusal"] = str(text)
    rec["resume_refused_at"] = now
    DH.write_record(rec, root)
    return {**x, "act": "refused_launch", "why": str(text)}


def finish_first(rec, x, world, now, root):
    """Run the finish that never ran. -> None when the record is finished, else the refused row."""
    if x["stop"]["kind"] == "crash":
        clear_dead_locks(rec.get("clone") or "/nonexistent", x["stop"]["boot"])
    try:
        _, text = world["finish"](rec["unit"])
    except Exception as e:  # noqa: BLE001  the sweep goes on to the other runs
        text = "%s: %s" % (type(e).__name__, e)
    rec = DH.read_record(rec["unit"], root) or rec
    if rec.get("status") == "finished" and x["stop"]["kind"] != "crash":
        rec["ended"] = x["stop"]["ts"]      # it died at the stop; the time of this late finish is on no stop (on_stop)
        DH.write_record(rec, root)
    return None if rec.get("status") == "finished" else refused(rec, x, "its finish did not finish it (%s)" % text, now, root)


def sweep(now=None, root=None, plan_dir=None, acct_log=None, repo=None, projects=None, launch_fn=None,
          runner=subprocess.run, cutoff=CUTOFF, log_path=None, dry=False, clock=None, crash=None):
    """-> [{unit, act, why, ...}]: what each killed run got. One sweep at a time (a lock in the runs dir). `clock`
    gives the time of each per-run decision (the wall clock in a real sweep; a given `now` stands still in a test)."""
    clock = clock or ((lambda: now) if now else time.time)
    now = now or time.time()
    repo = repo or REPO
    launch_fn = launch_fn or DH.launch
    os.makedirs(DH.runs_dir(root), exist_ok=True)
    with open(os.path.join(DH.runs_dir(root), "stop_resume.lock"), "a") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return [{"unit": "-", "act": "busy", "why": "another sweep holds the lock"}]
        found = scan(now, root, plan_dir, acct_log, repo, projects, runner, cutoff, crash=crash)
        if dry:
            return found
        out = []
        for x in found:
            # decided afresh just before acting: a resume before it may have taken minutes, in which a hand relaunch
            # can appear or the plan can stop the fleet (one scan for the whole sweep would act on both stale)
            now = clock()  # a pass that has aged out since the sweep began is no headroom
            fresh = scan(now, root, plan_dir, acct_log, repo, projects, runner, cutoff, only=x["unit"], crash=crash)
            rec = DH.read_record(x["unit"], root)
            if rec and fresh and fresh[0]["act"] == "finish":
                failed = finish_first(rec, fresh[0], crash_world(repo, crash), now, root)
                now = clock()
                fresh = [failed] if failed else scan(now, root, plan_dir, acct_log, repo, projects, runner, cutoff,
                                                     only=x["unit"], crash=crash)
                rec = DH.read_record(x["unit"], root)
            if not rec or not fresh:
                continue
            x = fresh[0]
            act = x["act"]
            if act == "mark":
                rec["resumed_by"] = x["by"]
                DH.write_record(rec, root)
            elif act == "closed":
                rec["resume_closed"] = {"at": now, "why": x["why"]}
                DH.write_record(rec, root)
            elif act == "park":
                rec["parked"] = {"at": now, "why": x["why"]}
                DH.write_record(rec, root)
                say("parked %s (%s), stopped %s by %s: %s; resumed by the first plan pass with headroom"
                    % (x["unit"], x["item"], local(x["stop"]["ts"]), how_stopped(x["stop"]), x["why"]), now, log_path)
            elif act == "refuse":
                rec["resume_refused"] = {"at": now, "why": x["why"]}
                DH.write_record(rec, root)
                say("NOT resumed %s (%s), stopped %s by %s: %s" % (x["unit"], x["item"], local(x["stop"]["ts"]),
                                                                   how_stopped(x["stop"]), x["why"]), now, log_path)
                x = {**x, "act": "refused"}
            elif act == "say_refused":
                rec["resume_refused_said"] = {"at": now, "why": x["why"]}
                DH.write_record(rec, root)
                say("resume of %s (%s) %s; it is tried again every %d min until the cause clears" % (
                    x["unit"], x["item"], x["why"], REFUSED_WAIT_S // 60), now, log_path)
            elif act == "resume":
                if x["stop"]["kind"] == "crash":
                    clear_dead_locks(rec.get("clone") or "/nonexistent", x["stop"]["boot"])
                x = resume(rec, x, now, root, repo, projects, launch_fn, log_path)
            out.append(x)
            if x["act"] not in ("wait", "parked", "skip"):
                journal(root, {"at": DH.iso(now), **{k: v for k, v in x.items() if k != "brief"}})
        return out


def kick(now=None, runner=subprocess.run, **kw):
    """-> one line: scan, and start the sweep as its own transient unit when something is owed (the plan's pass stays
    short: a resume takes a clone, minutes). The fixed unit name keeps it to one at a time."""
    found = [x for x in scan(now=now, runner=runner, **kw) if x["act"] in ACTIONABLE]
    if not found:
        return "stop_resume: nothing owed"
    # the sweep relaunches each run with machine_setenv() of its own environment: it carries the machine's settings
    argv = ["--user", "--quiet", "--collect", "-p", "RuntimeMaxSec=10800", *DH.machine_setenv(),
            "--", PINNED_PY, os.path.abspath(__file__), "sweep"]
    import control as C     # the one admission point (control.py)
    r = C.launch_unit(argv, {"family": "stop_resume", "unit": SWEEP_UNIT, "reuse_name": True}, runner=runner, capture_output=True, text=True,
                      timeout=60, stdin=subprocess.DEVNULL)
    return "stop_resume: %d owed (%s); sweep unit %s" % (
        len(found), ", ".join("%s %s" % (x["act"], x["unit"]) for x in found[:6]),
        "started" if r.returncode == 0 else "not started (%s)" % ((r.stderr or r.stdout or "").strip()[:200]))  # cut-ok: terminal display


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("scan", "sweep", "kick"))
    ap.add_argument("--dry-run", action="store_true", help="sweep: say what it would do, change nothing")
    a = ap.parse_args(argv)
    if a.cmd == "kick":
        print(kick())
        return 0
    rows = scan() if a.cmd == "scan" else sweep(dry=a.dry_run)
    stops = stop_events()
    print("stops read: %d (newest %s); headroom: %s" % (len(stops), local(stops[-1]["ts"]) if stops else "none",
                                                        "%s, %s" % headroom()))
    for x in rows:
        print("%-12s %s  %s  %s" % (x["act"], x["unit"], x.get("item", ""), x.get("why", "")))
    print("%d run(s)" % len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
