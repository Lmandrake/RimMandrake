#!/usr/bin/env python3
"""timers_guard: alarm when enabled rm-*/testq-* user timers are INACTIVE (stopped, not failed), plus the pause helper
(TIMERS_DIAGNOSE_SILENT_MASS_STOP).

2026-10-28 05:04 a remote `systemctl --user stop $(... rm-*/testq-*.timer)` stopped every timer, deadman and ops_watch
included, for 4.6 h with no alarm: ops_watch only counts failed/overdue timers and a stopped timer has no next elapse.
So this guard (a) runs from a unit named OUTSIDE the rm-*/testq-* glob (timer-guard.timer; a glob stop cannot take it),
(b) judges by ActiveState of every ENABLED watched timer, (c) files ONE ledger alarm the way deadman does
(ops_watch.real_filer), edge-triggered. A pause that armed its own restart (pause below, unit timer-resume-*; or a transient
timer armed by hand, hand_armed) is tolerated while that restart is pending; if the restart is gone and timers are still
inactive, that is the alarm.

    timers_guard.py run [--file-alarms]
    timers_guard.py pause --hours H [--why "..."] TIMER...  arm restart (systemd-run --on-calendar) THEN stop, one step
    timers_guard.py pause --hours H --all                every enabled watched timer
    timers_guard.py hold --until COND --per-ruling ID --why "..." TIMER...   an indefinite planned stop: record it THEN
                                                         stop; each `run` starts them again once COND no longer waits
                                                         (COND: finished-mod, or stop:<kind>:<name>, a control-store stop)

A hold (timers_held.json beside the pauses) is a stop with no due time, tied to a ruling and a condition in CONDITIONS:
covered while the condition waits, started again by `run` the pass after it stops waiting (finished-mod: the nightly and
what feeds on it, until a mod's Design Version has passed; owner by card 2026-11-15, nightly_scope.py). A hold whose
condition is unknown or cannot be read covers nothing: an outage stays an outage.

A held timer is DISABLED, not only stopped: a reboot starts each enabled timer again (2026-12-25 6:53 PM PST: four timers
held on 2026-12-20 ran for two days under a guard that still printed them as held). Each `run` also puts back a held timer
that something enabled or started.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))

WATCH_RE = re.compile(r"^(rm|testq)-[A-Za-z0-9_.@-]+\.timer$")
GUARD_NAME = "timer-guard"
RESUME_PREFIX = "timer-resume-"


def ops_dir():
    return Path(os.environ.get("RM_OPS_WATCH_DIR", "/mnt/d/ClaudeWork/rimmandrake/ops_watch"))


def state_file():
    return ops_dir() / "timers_guard.json"


def reading_file():
    """Touched at the end of a completed pass: `unit=timer-guard.timer` alone proves the timer fired, not that the pass
    survived (OPS_TIMER_REPAIR_PRXC: the guard crashed at each alarm while its timer stayed active)."""
    return Path(os.environ.get("RM_TIMER_GUARD_READING", "/home/mandrake/rm/runs/store/timer_guard_reading"))


def pauses_file():
    return ops_dir() / "timers_pauses.json"


def held_file():
    return ops_dir() / "timers_held.json"


def _finished_mod_waits():
    import nightly_scope
    return nightly_scope.held()


CONDITIONS = {"finished-mod": _finished_mod_waits}   # name -> () -> True while the hold still waits
# A hold may also wait on a switch of the control store: `stop:<kind>:<name>` (kind family, mod, role, item) waits
# while `control.blocked({kind: name})` names a stop, and ends when that stop is lifted, so a timer of a stopped family
# starts again by itself when he turns it back on (RIMMANDRAKE_RETUNE_CONDUCTOR_AND_MACHINERY_FOR_SOLO_RUNS, his words
# of 2026-12-20: "ensure we're not wasting tokens or time on unnecessary checks"). An unreadable store covers nothing.
STOP_KINDS = ("family", "mod", "role", "item")


def _stop_spec(until):
    """'stop:family:quiet_scan' -> {'family': 'quiet_scan'}, or None for any other form."""
    parts = (until or "").split(":", 2)
    if len(parts) != 3 or parts[0] != "stop" or parts[1] not in STOP_KINDS or not parts[2].strip():
        return None
    return {parts[1]: parts[2].strip()}


def _stop_waits(spec, blocked=None):
    if blocked is None:
        sys.path.insert(0, str(HERE.parent / "rimflow"))
        import control
        blocked = control.blocked
    return blocked(spec) is not None


def _condition(until, conds):
    """-> () -> bool for this hold's condition, or None when it names none."""
    f = conds.get(until)
    if f is not None:
        return f
    spec = _stop_spec(until)
    if spec is None:
        return None
    stop = conds.get("stop:")         # a test's seam for control.blocked
    return lambda: _stop_waits(spec, stop)


def load_held():
    """{timer: {"until", "per_ruling", "why", "at"}} as recorded by hold(); {} when absent or unreadable."""
    try:
        d = json.loads(held_file().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _waits(rec, conds):
    """True / False / None (unknown condition, or it could not be read)."""
    f = _condition(rec.get("until"), conds) if isinstance(rec, dict) else None
    if f is None:
        return None
    try:
        return bool(f())
    except Exception:  # noqa: BLE001
        return None


def held_covered(conds=None):
    """-> timers a recorded hold still covers (its condition still waits)."""
    conds = CONDITIONS if conds is None else conds
    return {t for t, r in load_held().items() if _waits(r, conds) is True}


def hold_waits(until, conds=None):
    """True while a recorded hold on UNTIL still waits: what the gates read (ops_watch, red_dispatch, nightly_catchup),
    so they follow the one record the timers follow, and a test's own ops dir holds nothing."""
    conds = CONDITIONS if conds is None else conds
    return any(isinstance(r, dict) and r.get("until") == until and _waits(r, conds) is True for r in load_held().values())


def hold(names, until, per_ruling, why, runner=subprocess.run, conds=None):
    """Record the hold FIRST, then stop. -> {"names", "until"}."""
    conds = CONDITIONS if conds is None else conds
    names = list(names)
    if not names or not all(WATCH_RE.match(n) for n in names):
        raise ValueError("hold takes rm-*/testq-* .timer names, got %r" % names)
    if _condition(until, conds) is None:
        raise ValueError("hold --until must be one of %s or stop:<%s>:<name>, got %r"
                         % (sorted(k for k in conds if k != "stop:"), "|".join(STOP_KINDS), until))
    if not (per_ruling or "").strip() or not (why or "").strip():
        raise ValueError("a hold names its ruling (--per-ruling) and says why (--why)")
    from cause_book import locked
    with locked(held_file()):
        if _waits({"until": until}, conds) is not True:
            raise ValueError("%s no longer waits: nothing to hold for" % until)
        from ops_watch import atomic_json
        rec = load_held()
        for n in names:
            rec[n] = {"until": until, "per_ruling": per_ruling, "why": why, "at": iso(time.time())}
        atomic_json(held_file(), rec)
        r = runner(["systemctl", "--user", "disable", "--now"] + names, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
        if r.returncode:
            raise RuntimeError("stop failed (the hold stays recorded): %s" % (r.stderr or ""))
    return {"names": names, "until": until}


def _unit_state(name, runner=subprocess.run):
    """-> (LoadState, UnitFileState, ActiveState) of a timer; raises when systemctl gives no answer."""
    r = _sc(["show", name, "-p", "LoadState", "-p", "UnitFileState", "-p", "ActiveState"], runner)
    kv = dict(ln.split("=", 1) for ln in (r.stdout or "").splitlines() if "=" in ln)
    if r.returncode or "ActiveState" not in kv:
        raise RuntimeError("systemctl show %s gave no answer: %s" % (name, r.stderr or ""))
    return kv.get("LoadState", ""), kv.get("UnitFileState", ""), kv["ActiveState"]


def keep_held(runner=subprocess.run, conds=None):
    """Every held timer whose condition still waits is off. -> [timers put back]. One that this machine lacks is left out."""
    conds = CONDITIONS if conds is None else conds
    back = []
    for t, h in sorted(load_held().items()):
        if _waits(h, conds) is not True:
            continue
        load, enabled, active = _unit_state(t, runner)
        if load != "loaded":
            continue
        if not enabled.startswith("enabled") and active != "active":
            continue
        hold([t], h["until"], h["per_ruling"], h["why"], runner=runner, conds=conds)
        back.append(t)
    return back


def resume_due(runner=subprocess.run, conds=None):
    """Holds whose condition no longer waits: start their timers, then drop the records. -> [timers started]."""
    conds = CONDITIONS if conds is None else conds
    from cause_book import locked
    with locked(held_file()):
        rec = load_held()
        due = sorted(t for t, r in rec.items() if _waits(r, conds) is False)
        if not due:
            return []
        r = _sc(["enable", "--now"] + due, runner)
        if r.returncode:
            raise RuntimeError("could not start held timers %s: %s" % (due, (r.stderr or "")))
        from ops_watch import atomic_json
        atomic_json(held_file(), {t: v for t, v in rec.items() if t not in due})
    return due


def load_pauses():
    """{resume_unit.timer: [covered timers]} as recorded by pause(); {} when absent or unreadable (=> nothing tolerated)."""
    try:
        d = json.loads(pauses_file().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _sc(args, runner=subprocess.run):
    return runner(["systemctl", "--user"] + args, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)


def enabled_from_listing(text):
    """Pure. `list-unit-files --no-legend` text -> enabled watched timers."""
    out = []
    for ln in text.splitlines():
        p = ln.split()
        if len(p) >= 2 and WATCH_RE.match(p[0]) and p[1] in ("enabled", "enabled-runtime"):
            out.append(p[0])
    return sorted(out)


HARMLESS_FLAGS = {"--user", "--no-block", "--quiet", "-q", "--no-pager", "--no-ask-password"}
FAR_WORDS = ("day", "week", "month", "year")     # a LEFT column in these is no short stop: over a day goes through pause()


def still_pending(row):
    """Pure. A `list-timers` row split on spaces -> a timer that will still elapse (list-timers also lists a fired one, its
    NEXT reading - or n/a)."""
    return len(row) >= 2 and row[0] not in ("-", "n/a")


def first_elapse_soon(row):
    """Pure. A row due within a day that has never fired: NEXT(4 words) LEFT(words) LAST PASSED UNIT ACTIVATES, LAST and
    PASSED reading - -. One that fired and is listed again is a restart that keeps failing, not a pause about to end."""
    left = row[4:-4]
    return (len(row) >= 9 and still_pending(row) and row[-4:-2] == ["-", "-"] and left != ["-"]
            and not any(w in word for word in left for w in FAR_WORDS))


def started_by(exec_start):
    """Pure. A unit's ExecStart property -> the timers it runs `systemctl --user start|restart` on. A command that only
    mentions one (an echo, a shell line, --system, --dry-run, any flag not named here) starts nothing we can vouch for."""
    out = set()
    for argv in re.findall(r"argv\[\]=(.*?) ; ignore_errors=", exec_start or ""):
        words = argv.split()
        if not words or os.path.basename(words[0]) != "systemctl":
            continue
        flags = {w for w in words[1:] if w.startswith("-")}
        rest = [w for w in words[1:] if not w.startswith("-")]
        if "--user" in flags and flags <= HARMLESS_FLAGS and rest and rest[0] in ("start", "restart"):
            out |= {w for w in rest[1:] if w.endswith(".timer")}
    return out


def hand_armed(listing, runner=subprocess.run):
    """`list-timers` text -> the timers a pending TRANSIENT timer will start: a restart armed without pause() (2026-11-06:
    rm-relentless-resume-after-switch), which is a pause all the same. A shipped service proves no one meant a stop, so
    only systemd-run's count. Unreadable -> nothing: an outage stays an outage (PROOF_TIERS_WIDEN_SMALL_LIST_FIRST_ALWAYS)."""
    services = sorted({p[-1] for p in (ln.split() for ln in (listing or "").splitlines())
                       if first_elapse_soon(p) and p[-2].endswith(".timer") and p[-1].endswith(".service")})
    if not services:
        return set()
    try:
        r = _sc(["show", "-p", "Transient", "-p", "ExecStart"] + services, runner)
    except (OSError, subprocess.SubprocessError, ValueError):   # ValueError: output that does not decode
        return set()
    if r.returncode:
        return set()
    out = set()
    for block in (r.stdout or "").split("\n\n"):
        if "Transient=yes" in block.splitlines():
            out |= {t for ln in block.splitlines() if ln.startswith("ExecStart=") for t in started_by(ln)}
    return out


def read_states(runner=subprocess.run):
    """-> ({timer: ActiveState}, covered). covered = timers with a PENDING restart: a pause() recorded it, or a transient
    timer will start them (hand_armed). Raises RuntimeError when systemctl cannot be read (never 'all fine')."""
    r = _sc(["list-unit-files", "--type=timer", "--no-legend", "--no-pager"], runner)
    if r.returncode:
        raise RuntimeError("list-unit-files failed: %s" % (r.stderr or ""))
    names = enabled_from_listing(r.stdout)
    states = {}
    for n in names:
        s = _sc(["is-active", n], runner)
        states[n] = (s.stdout or "").strip()
        if not states[n]:
            raise RuntimeError("is-active %s gave no answer (exit %s): %s" % (n, s.returncode, (s.stderr or "")))
    t = _sc(["list-timers", "--no-legend", "--no-pager"], runner)
    if t.returncode:
        raise RuntimeError("list-timers failed: %s" % (t.stderr or ""))
    pending = {w for ln in (t.stdout or "").splitlines() if still_pending(ln.split()) for w in ln.split()
               if w.startswith(RESUME_PREFIX) and w.endswith(".timer")}
    rec = load_pauses()
    covered = {n for u in pending if isinstance(rec.get(u), list) for n in rec[u]}
    return states, covered | hand_armed(t.stdout, runner) | held_covered()


def judge(states, covered=()):
    """Pure. -> {timer: reason} for enabled timers that are inactive and NOT covered by a pending restart.
    failed belongs to ops_watch. (A bool is accepted for old callers: True covers everything.)"""
    if covered is True:
        covered = set(states)
    elif not covered:
        covered = ()
    return {n: "inactive (stopped, not failed)" for n, s in states.items() if s == "inactive" and n not in covered}


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def check(now, filer, ids=None, states=None, resume_armed=None):
    """One pass. -> state dict ({} when quiet).
    resume_armed: set of covered timers (or bool, see judge). filer(todo, conf) -> {name: None|error}; None files nothing."""
    import ops_watch as OW
    if states is None:
        states, resume_armed = read_states()
    bad = judge(states, resume_armed)
    tolerated = any(s == "inactive" for s in states.values())
    p = state_file()
    try:
        st = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (OSError, ValueError):
        st = None
    if not isinstance(st, dict):
        return {"_state": "UNREADABLE: %s; filing held" % p}
    conf = OW.alarm_conf(OW.load_rules())
    if not bad:
        ep = st.get("timers") or []
        still_down = any(states.get(t) == "inactive" for t in ep) if ep else tolerated
        if st and still_down:
            return st      # episode's timer still inactive under a pending restart: neither recovery nor a new alarm
        if st:
            if st.get("item") and filer:
                filer([{"note_only": True, "item": st["item"], "name": "note:timers",
                        "text": "timers_guard: watched timers are active again (%s)" % iso(now)}], conf)
            OW.atomic_json(p, {})
        return {}
    names = sorted(bad)
    if st.get("state") == "OPEN":
        st["last_seen"] = iso(now)
        st["timers"] = names
        OW.atomic_json(p, st)
        return st
    if not st:
        st = {"state": "PENDING", "since": iso(now), "tries": 0}
    ids_ = ids if ids is not None else __import__("deadman_check").known_ids()
    if st.get("name") in ids_:
        st.update(state="OPEN", item=st["name"])
        OW.atomic_json(p, st)
        return st
    if not st.get("name"):
        st["name"] = OW.mint_name("timers", set(ids_), "OPS_TIMERS_REVIVE")
    st["timers"] = names
    st["title"] = ("Timers stopped: %d enabled rm-/testq- timers inactive (%s)" % (len(names), ", ".join(names[:4])))
    OW.atomic_json(p, st)
    if filer:
        try:
            err = filer([{"aid": "timers", "name": st["name"], "title": st["title"]}], conf).get(st["name"])
        except Exception as e:  # noqa: BLE001
            err = "filer raised %s: %s" % (type(e).__name__, str(e))
        st["tries"] = st.get("tries", 0) + 1
        if err is None:
            st.update(state="OPEN", item=st["name"], error=None, filed=iso(now))
        else:
            st["error"] = err
    else:
        st["error"] = "filing off (run without --file-alarms)"
    OW.atomic_json(p, st)
    return st


def pause(names, hours, runner=subprocess.run, why=""):
    """why: kept as the description of the unit that ends the pause (job_watch.py shows it). Arm the restart FIRST (a transient timer-resume-* unit, outside the watched glob), then stop. -> {"unit","names"}."""
    names = list(names)
    if not names or not all(WATCH_RE.match(n) for n in names):
        raise ValueError("pause takes rm-*/testq-* .timer names, got %r" % names)
    if not (hours > 0 and hours < 24 * 366):
        raise ValueError("pause --hours must be > 0 and finite, got %r" % hours)
    secs = max(5, int(hours * 3600))   # a due time already past when systemd reads it would never elapse
    unit = RESUME_PREFIX + time.strftime("%Y%m%d-%H%M%S")
    # A wall-clock due time, never --on-active: every daemon-reload restarts an OnActiveSec count (measured 2026-11-06,
    # OPS_TIMERS_REVIVE_115F), so at this host's reload rate a pause of more than minutes would never come back.
    due = datetime.fromtimestamp(time.time() + secs, timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    r = runner(["systemd-run", "--user", "--on-calendar=" + due, "--timer-property=AccuracySec=1s", "--unit=" + unit,
                "--collect"] + (["--description=paused: " + why] if why else []) + ["systemctl", "--user", "start"] + names,
               capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError("could not arm the restart, NOTHING stopped: %s" % (r.stderr or ""))
    from ops_watch import atomic_json
    rec = load_pauses()
    rec[unit + ".timer"] = names
    atomic_json(pauses_file(), rec)
    r = runner(["systemctl", "--user", "stop"] + names, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError("stop failed (restart %s stays armed): %s" % (unit, (r.stderr or "")))
    return {"unit": unit + ".timer", "names": names, "resume_in_s": secs}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--file-alarms", action="store_true")
    pp = sub.add_parser("pause")
    pp.add_argument("--hours", type=float, required=True)
    pp.add_argument("--why", default="", help="the reason, for whoever finds the timer stopped")
    pp.add_argument("--all", action="store_true")
    pp.add_argument("timers", nargs="*")
    hh = sub.add_parser("hold")
    hh.add_argument("--until", required=True,
                    help="one of %s, or stop:<%s>:<name> (waits while the control store stops it)"
                         % (", ".join(sorted(CONDITIONS)), "|".join(STOP_KINDS)))
    hh.add_argument("--per-ruling", required=True)
    hh.add_argument("--why", required=True)
    hh.add_argument("timers", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "hold":
        res = hold(a.timers, a.until, a.per_ruling, a.why)
        print("held %d timers until %s (%s); `run` starts them again when it no longer waits"
              % (len(res["names"]), res["until"], ", ".join(res["names"])))
        return 0
    if a.cmd == "pause":
        names = a.timers or []
        if a.all:
            names = sorted(read_states()[0])
        res = pause(names, a.hours, why=a.why)
        print("paused %d timers; restart armed as %s in %ds" % (len(res["names"]), res["unit"], res["resume_in_s"]))
        return 0
    import ops_watch as OW
    try:
        for t in resume_due():
            print("timers_guard: hold lifted, started %s" % t)
    except RuntimeError as e:
        print("timers_guard: %s" % e)
    try:
        for t in keep_held():
            print("timers_guard: held timer %s was on: held again" % t)
    except (OSError, ValueError, KeyError, RuntimeError) as e:
        print("timers_guard: the held timers were not checked: %s: %s" % (type(e).__name__, e))
    st = check(time.time(), OW.real_filer if a.file_alarms else None)
    held = sorted(held_covered())
    print("timers_guard: %s%s" % ("no watched timer stopped without a pending restart or hold" if not st
                                   else json.dumps(st, sort_keys=True), "; held: %s" % ", ".join(held) if held else ""))
    if "_state" in st:
        return 1                          # an unreadable state file must fail the unit, not hide as success
    OW.atomic_json(reading_file(), {"at": iso(time.time()), "state": st.get("state") or "clear"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
