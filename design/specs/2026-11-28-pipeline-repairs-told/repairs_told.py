#!/usr/bin/env python3
"""repairs_told.py: the outcome check of RIMMANDRAKE_ALERT_HIM_WHEN_PIPELINE_REPAIRS_END_HE_ASKED.

The need (owner, 2026-11-28 05:50Z): "Alert me when the pipeline repairs are complete." The need is met when he was
told, so each part holds only on the Conductor's record that he was told, after the condition was measured to hold.
The pager is for critical faults only (pager.py), so the line goes to him through the Conductor: when a part is owed,
this check writes one `NEEDS CONDUCTOR (repairs_told)` line in the Conductor log, the line that the Conductor's watcher
reads. The Conductor tells him, then writes the record that this check reads (the command is in the line).

    repairs_told.py first     holds when a `TOLD HIM: repairs complete` note on the item is not older than the first
                              reading that the repairs were complete. Complete: REPAIR_TICKETS are all done, and the
                              last applied lane tick (list_dispatch reading.json, at most MAX_AGE_MIN old) shows no
                              pipeline or machine ticket that is live, ready or stopped (counts()).
    repairs_told.py second    holds when a `TOLD HIM: bundle median` note is not older than the day's reading: the
                              first full Pacific day from FIRST_DAY on in which a Workshop bundle ended, and the first
                              part told. The figure is the Maturation Pipeline page's (maturation_nonmod.bundle_size).
Exit 0 holds, 1 fails, 2 could not look. The lane runs this on Archmagi (the dispatch clone), where the reading, the
bundle store and the Conductor log are. Another host without the reading runs the same script there over Tailscale SSH.
"""
import datetime as _dt
import fcntl
import json
import os
import subprocess
import sys
import time

ITEM = "RIMMANDRAKE_ALERT_HIM_WHEN_PIPELINE_REPAIRS_END_HE_ASKED"
REPAIR_TICKETS = ("RIMMANDRAKE_SWITCH_OFF_LANE_GAME_TICKETS_CROWN_SHADOW_RAN",
                  "RIMMANDRAKE_FILL_BUNDLES_BY_HOME_HOLD_MEDIAN_ONE_TODAY", "OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY")
TOLD = {"first": "TOLD HIM: repairs complete", "second": "TOLD HIM: bundle median"}
# FIRST_DAY: the bundle fix closed 2026-11-28T07:10Z (11:10 PM PST Nov 27), after the other two repair tickets, so
# Nov 28 is the first full Pacific day of the repaired lane.
FIRST_DAY = _dt.date(2026, 11, 28)
PACIFIC = "America/Los_Angeles"
# A lane row in one of these states waits on something named (a date, a block, a route, a mod's own pipeline) or is
# closed: it is not live, ready or stopped. Any other word counts, an unknown word included, so a new state of the lane
# can only delay the line, never send it early. `off` is not in the list: an open pipeline or machine ticket behind an
# off switch is a repair that waits. 2026-12-12 5:12 PM PST: with the whole lane off (family:list_dispatch) every open
# ticket read `off` and the line 'pipeline repairs complete' was raised with 13 such tickets open.
SETTLED = ("waiting", "blocked", "waits_on", "routed", "reshape", "close", "closed_by_check", "mod_work", "walk_wait",
           "held")
NOT_PIPELINE_KINDS = ("mod", "game", "fix")       # list_home.KINDS that are not pipeline or machine
CLOSED = ("done", "dropped", "superseded")
# MAX_AGE_MIN: a lane reading older than this says nothing about now. Danger: a frozen lane (rm-list-dispatch.timer
# beats every 10 min) reads "nothing live" for hours. The same line as pager_triggers.MAX_AGE_MIN.
MAX_AGE_MIN = 45
# RERAISE_H: a raised line that no record answered is raised again. Danger: a blind watcher misses the line (measured
# 2026-11-27: one NEEDS CONDUCTOR line missed in 90 minutes), and he is never told.
RERAISE_H = 12
HOST = "mandrake@archmagi-wsl"
REMOTE_REPO = "~/rm/dispatch"
# SSH_DEADLINE_S: a hang guard. The remote run reads the ledger (about 4 s measured 2026-11-28) and one small file;
# 300 s is over 10 times that.
SSH_DEADLINE_S = 300

REPO = os.environ.get("RM_REPAIRS_TOLD_REPO") or os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
for _p in ("src/RimMandrake/rimflow", "src/RimMandrake/Utils"):
    if os.path.join(REPO, _p) not in sys.path:
        sys.path.insert(0, os.path.join(REPO, _p))


def _state_root():
    return os.environ.get("RM_DISPATCHER_STATE") or "/mnt/d/ClaudeWork/rimmandrake/dispatcher"


def reading_path():
    return os.path.join(os.environ.get("RM_LIST_DISPATCH_DIR") or os.path.join(_state_root(), "list_dispatch"),
                        "reading.json")


def state_path():
    return os.environ.get("RM_REPAIRS_TOLD_STATE") or os.path.join(_state_root(), "repairs_told", "state.json")


# ------------------------------------------------------------------ pure parts

def counts(rows, items):
    """-> [(id, decision)] of the lane rows that are a pipeline or machine ticket and live, ready or stopped. rows: the
    reading's items {id: {"decision"}}; items: the ledger's {id: Item}. A pipeline or machine ticket: its home kind is
    pipeline or machine, or it has no home (the lane reads mod work as mod_work, which is settled). An owed act (kind owed: a line owed to him, this
    item among them), a ticket the ledger has closed since the tick, and the onboarding row are not repairs."""
    out = []
    for iid, r in sorted(rows.items()):
        dec = (r or {}).get("decision")
        if iid.startswith("-") or dec in SETTLED:
            continue
        it = items.get(iid)
        if it is not None and (getattr(it, "state", None) in CLOSED or getattr(it, "kind", None) == "owed"):
            continue
        home = ((getattr(it, "home", None) or {}).get("home") or "") if it is not None else ""
        kind = home.split(":", 1)[0] if home and home != "unplaced" else ""
        if kind in NOT_PIPELINE_KINDS:
            continue
        out.append((iid, dec))
    return out


def repairs(items, reading, now):
    """-> (True | False | None, line). None: could not look (a repair ticket or the reading cannot be read)."""
    missing = [t for t in REPAIR_TICKETS if t not in items]
    if missing:
        return None, "the ledger holds no item %s" % ", ".join(missing)
    open_ = ["%s (%s)" % (t, items[t].state) for t in REPAIR_TICKETS if items[t].state != "done"]
    if not isinstance(reading, dict) or not isinstance(reading.get("items"), dict) or not reading.get("apply"):
        return None, "the lane reading holds no applied tick"
    if reading.get("partial"):     # a run-now (--only) tick with no full tick under it (list_dispatch.run_now_reading)
        return None, "the lane reading holds only a run-now tick of %s, not the whole lane" % ", ".join(
            (reading.get("run_now") or {}).get("items") or ["-"])
    at = reading.get("at")
    if isinstance(at, bool) or not isinstance(at, (int, float)):
        return None, "the lane reading has no time"
    age = (now - at) / 60.0
    if age > MAX_AGE_MIN:
        return None, "the lane reading is %d min old (limit %d)" % (age, MAX_AGE_MIN)
    left = counts(reading["items"], items)
    if open_ or left:
        return False, "repair tickets not done: %s; pipeline or machine tickets live, ready or stopped at the tick of " \
                      "%s: %s" % (", ".join(open_) or "none", reading.get("at_pac") or "-",
                                  ", ".join("%s %s" % x for x in left) or "none")
    return True, "the three repair tickets of 2026-11-27 are done, and the lane tick of %s shows no pipeline or " \
                 "machine ticket live, ready or stopped" % (reading.get("at_pac") or "-")


def told_at(events, part):
    """-> the epoch of the newest `TOLD HIM` note of this part on the item, or None."""
    best = None
    for ev in events:
        if ev.get("verb") == "note" and ev.get("id") == ITEM and str(ev.get("text") or "").startswith(TOLD[part]):
            t = _epoch(ev.get("ts"))
            if t is not None and (best is None or t > best):
                best = t
    return best


def day_bounds(day):
    from zoneinfo import ZoneInfo
    z = ZoneInfo(PACIFIC)
    a = _dt.datetime(day.year, day.month, day.day, tzinfo=z)
    b = a + _dt.timedelta(days=1)
    return a.timestamp(), _dt.datetime(b.year, b.month, b.day, tzinfo=z).timestamp()


def first_day_median(bundles, now, bundle_size, bundle_end):
    """-> (day, figures) of the first full Pacific day from FIRST_DAY on, ended before now, in which a Workshop bundle
    ended; (None, None) when no such day has ended yet. figures: maturation_nonmod.bundle_size of that day's bundles."""
    day = FIRST_DAY
    while True:
        a, b = day_bounds(day)
        if b > now:
            return None, None
        sub = {k: r for k, r in bundles.items() if (lambda e: e is not None and a <= e < b)(bundle_end(r))}
        f = bundle_size(sub, b)
        if f.get("ended"):
            return day, f
        day += _dt.timedelta(days=1)


def _epoch(s):
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        return float(s)
    try:
        d = _dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.timestamp() if d.tzinfo else None


def _pac(t):
    from zoneinfo import ZoneInfo
    return _dt.datetime.fromtimestamp(t, ZoneInfo(PACIFIC)).strftime("%Y-%m-%d %-I:%M %p %Z")


def note_cmd(part, what):
    return ("python3 src/RimMandrake/rimflow/cli.py note %s --text \"%s: %s; told him at <time>\" --seat BENCH --why "
            "\"told him\" --publish" % (ITEM, TOLD[part], what))


# ------------------------------------------------------------------ the decision with its one side effect

def decide(part, items, events, reading, bundles, now, state, raise_line, bundle_size=None, bundle_end=None):
    """-> (exit, line). state: this check's own record {part: {"held_at", "raised_at"}}, changed in place. raise_line(
    text): writes one NEEDS CONDUCTOR line. A part holds when its told note is not older than its held_at."""
    st = state.setdefault(part, {})
    told = told_at(events, part)
    if part == "first":
        ok, why = repairs(items, reading, now)
        what = "pipeline repairs complete (%s)" % why
    else:
        if told_at(events, "first") is None:
            return 1, "FAILS: the first line (repairs complete) is not told yet"
        if bundles is None:
            return 2, "UNMEASURED: the work bundle store could not be read"
        day, f = first_day_median(bundles, now, bundle_size, bundle_end)
        ok = day is not None
        why = ("no full day from %s on has ended with a Workshop bundle" % FIRST_DAY) if not ok else (
            "%s: %d Workshop bundles ended, members per bundle median %g, %d singles" % (
                day, f["ended"], f["median"], f["singles"]))
        what = "bundle median of the first full day (%s)" % why
    if ok and not st.get("held_at"):
        st["held_at"] = now
    if st.get("held_at") and told is not None and told >= st["held_at"]:
        return 0, "HOLDS: told him at %s; %s" % (_pac(told), what)
    if ok is None:
        return 2, "UNMEASURED: %s" % why
    if not ok:
        return 1, "FAILS: %s" % why
    if not st.get("raised_at") or now - st["raised_at"] >= RERAISE_H * 3600:
        raise_line("tell him in one line: %s. Then record it: %s" % (what, note_cmd(part, what)))
        st["raised_at"] = now
    return 1, "FAILS: he is owed the line, raised in the Conductor log at %s: %s" % (_pac(st["raised_at"]), what)


# ------------------------------------------------------------------ the readers

def _read_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def raise_line(text):
    import detached_helper as DH
    import conductor_log_guard
    path = DH.conductor_log_path()
    conductor_log_guard.refuse_if_test(path)
    now = time.time()
    import handoff_record as HR
    rec, _ = HR.shadow_write({"writer": "repairs_told", "ticket": ITEM, "about": "run:repairs_told",
                              "kind": "tell him a line", "outcome": "info", "reason": "-",
                              "evidence": "repairs_told", "text": "NEEDS CONDUCTOR (repairs_told): " + text}, now=now)
    if HR.old_line_owed(rec):         # a live writer whose record a program takes writes no line (§7 step 3)
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n%s — NEEDS CONDUCTOR (repairs_told): %s\n" % (DH.iso(now), text))


def run_remote(part):
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        src = f.read()
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", HOST,
                        "cd %s && RM_REPAIRS_TOLD_REPO=$PWD python3 - %s" % (REMOTE_REPO, part)],
                       input=src, capture_output=True, text=True, timeout=SSH_DEADLINE_S)
    out = (r.stdout.strip() or r.stderr.strip()[-300:])
    if r.returncode not in (0, 1, 2):
        print("UNMEASURED: the run on %s ended rc=%d: %s" % (HOST, r.returncode, out))
        return 2
    print("%s (read on %s)" % (out, HOST))
    return r.returncode


def main(argv):
    part = (argv[1:] or [""])[0]
    if part not in TOLD:
        print("usage: repairs_told.py first|second")
        return 2
    if not os.path.exists(reading_path()) and not os.environ.get("RM_REPAIRS_TOLD_REPO"):
        try:
            return run_remote(part)
        except (OSError, subprocess.TimeoutExpired) as e:
            print("UNMEASURED: no lane reading here (%s), and %s could not be read: %s" % (reading_path(), HOST, e))
            return 2
    import model
    events = model.read()
    items = model.replay(events).items
    try:
        reading = _read_json(reading_path())
    except (OSError, ValueError) as e:
        reading = None
        print("note: the lane reading could not be read: %s" % e)
    bundles = None
    if part == "second":
        try:
            import work_bundle
            bundles = work_bundle.all_bundles()
        except Exception:
            bundles = None
    import maturation_nonmod as MNM
    sp = state_path()
    os.makedirs(os.path.dirname(sp), exist_ok=True)
    # Both checks share this state. Lock a separate file so replacement keeps the lock valid.
    with open(sp + ".lock", "a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            state = _read_json(sp)
        except OSError:
            state = {}
        except ValueError as e:
            print("UNMEASURED: this check's state %s cannot be read: %s" % (sp, e))
            return 2
        rc, line = decide(part, items, events, reading, bundles, time.time(), state, raise_line,
                          bundle_size=MNM.bundle_size, bundle_end=MNM._bundle_end)
        with open(sp + ".tmp", "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1)
        os.replace(sp + ".tmp", sp)
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
