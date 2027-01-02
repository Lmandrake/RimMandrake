#!/usr/bin/env python3
"""The tip check: the checks of the range from the last-verified pointer to origin/main, run after landing, inside a
budget of TIP_BUDGET_S; a green pass moves the pointer; a new red's breaking commit is ejected (reverted on origin/main),
or, when it cannot be, the red holds the pointer, raises the alarm, files the one fix ticket and offers the revert.

Page: design/specs/2026-12-04-test-time-budgets/boundary.md (tip_check_moves_the_pointer_on_green,
tip_check_red_holds_the_pointer, tip_check_does_not_reopen_for_stale_tip, tip_check_starts_the_pointer,
tip_check_fits_its_budget, tip_check_drains_a_large_cut_set_in_budget, tip_check_waits_for_code,
tip_check_moves_the_pointer_to_the_commit_before_a_break, tip_check_discards_a_fallback_without_held_reds,
tip_check_rescues_a_held_pointer_at_once, tip_check_holds_the_pointer_on_a_check_that_could_not_look,
tip_check_confirms_every_red_of_a_pass, tip_check_holds_no_pointer_for_a_red_with_no_break,
tip_check_reads_a_landed_fix_first, tip_check_ejects_a_break, tip_check_ejects_only_a_clean_green_revert,
tip_check_never_reverts_its_own_revert, tip_check_ejects_a_commit_once_a_day; the ejection's parts are in tip_eject.py).
Items
RIMMANDRAKE_BUILD_TEST_TIME_BUDGETS_DOOR_120_SECONDS_NIGHTLY_ONE_HOUR and
RIMMANDRAKE_FIT_PUBLISH_DOOR_TO_BUDGET_WHEN_POINTER_STALE. Unit: rm-tip-check.{service,timer}.

    tip_check.py run [--top DIR]     one run (the timer runs it from the runner clone)
    tip_check.py show                the last reading

A pass is one tip: its checks are the door's own selection of the range pointer..tip, in record order (test_budget.py).
A run takes what fits the budget; a pass that the budget cuts goes on at the next run on the same tip, while that tip is
on origin/main. A check red on the tip is run again alone in the same run; red again, it is a red of main. A red that was
not red on main before (tip check state `reds_on_main`, or the refresh's reds) is read at the pointer's own commit: red
there too, it is red on main with the cause class no-break and holds nothing; green there, it is NEW: its breaking commit
is searched and ejected (a tested revert landed on origin/main, its item reopened); a red not ejected holds the pointer,
and the alarm, the ticket and the revert offer follow. A held red that a later commit touches is read on the newest tip
first. A red already red on main does not hold the pointer. A new red's break is then searched, and
the pointer moves to the commit before the earliest break when every check it owes reads green there (state
`fallback`); while a new red holds the pointer, every run starts its fix run at once and writes a Conductor log line.
It shares one verifier lock with the door read refresh (rm-verifier.slice); finding it held, it waits up to
door_reads_refresh.TIP_WAIT_S, and the refresh gives it the lock after its batch (door_reads_refresh.give_way). With no pointer yet, the first finished
pass sets it, and its reds are recorded as red on main.
Reading: <RM_ROOT>/tip-check/reading.json; record: <RM_ROOT>/tip-check/record.jsonl; state: <RM_ROOT>/tip-check/state.json.
Exit: 0 a run that looked (green, cut by the budget, or red with its alarm recorded); 1 a new red whose alarm could not
be recorded; 3 could not look.
"""
import argparse
from contextlib import ExitStack
import datetime
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import door_reads_refresh as DRR   # noqa: E402
import publish as P                # noqa: E402
import test_budget as TB           # noqa: E402
import tip_eject as TE             # noqa: E402
import verified_pointer as VP      # noqa: E402
import unmeasured_exit as UE       # noqa: E402

STATE_REL = "tip-check"
TIP_LANE = P.CHECKTREE_PREFIX + "tip"
FIX_PREFIX = "RIMMANDRAKE_FIX_TIP_CHECK_RED_"
VERIFIER_LOCK = DRR.VERIFIER_LOCK
VERIFIER_MAX_WORKERS = DRR.VERIFIER_MAX_WORKERS


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def fix_item(test):
    """The one fix ticket of a check: a fixed name per check, so a repeat red notes the same item."""
    return FIX_PREFIX + hashlib.sha1(test.encode()).hexdigest()[:8].upper()


def red_text(out):
    """-> the reason of a red check, one line: its FAIL lines (publish.red_reading), or, when it prints none (a guard
    that says REFUSED, a crash), "no FAIL line; it ended: " and its last non-empty lines, so the alarm and the fix
    ticket still say why (tip_check_alarm_carries_a_reason_without_fail_lines)."""
    fails = P.red_reading(out or "")
    if fails:
        return " | ".join(fails)
    tail = [ln.strip()[:P.REASON_CHARS] for ln in (out or "").splitlines() if ln.strip()][-P.REASON_LINES:]
    return "no FAIL line; it ended: " + " | ".join(tail) if tail else "no FAIL line; no output"


def _touched_paths(tree, row, changed):
    """The changed paths that are the check, its imports or its declared inputs."""
    import fnmatch
    test = row["test"]
    try:
        inputs = P.door_inputs(tree, test) | {test}
    except (OSError, SyntaxError, ValueError):
        inputs = {test}
    globs = [g for g in (row.get("inputs") or ()) if isinstance(g, str)]
    return sorted(p for p in (changed or ()) if p in inputs or any(fnmatch.fnmatchcase(p, g) for g in globs))


def revert_offer(tree, base, tip, row, changed):
    """-> (the touching commits newest first as a revert command, or None; touched paths for the reason line)."""
    touched = _touched_paths(tree, row, changed)
    rng = "%s..%s" % (base, tip) if base else tip
    r = P.run(tree, "log", "--format=%H", rng, *(["--"] + touched if touched else []), check=False)
    shas = [x for x in (r.stdout or "").split() if x]
    if not shas:
        return None, touched or ["(the whole range)"]
    return "git revert --no-edit " + " ".join(s[:12] for s in shas), touched or ["(the whole range)"]


class TicketNotFiled(RuntimeError):
    """The fix ticket of a red check could not be filed; the next run files it again."""


def ticket(top, test, text, say=print, tip=None, record=None, close_checked=False):
    """The one fix ticket of a red check, a fixed name per check: spawn it, or note the red on it when it exists
    (a closed one is reopened first, unless `tip` strictly predates its closing fix commit). The alarm of a NEW red
    calls it, and so does a red already red on main (tip_check_red_on_main_files_its_fix_ticket), so that no window has
    to notice a red for its repair to start.
    -> True when the ticket was filed or noted, False when skipped as stale, this is a selftest or not the door's clone;
    raises TicketNotFiled when the filing failed (the next run files it again)."""
    if os.environ.get("RM_UNDER_SELFTEST") or not P.holds_the_door(top) or P.kept_root(top) is None:
        return False
    sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
    item = fix_item(test)
    cli = os.path.join(top, "src", "RimMandrake", "rimflow", "cli.py")
    env = dict(os.environ, RIMFLOW_SEAT="RUNNER", RM_FILING_PROGRAM="tip_check")

    def run_cli(*argv):
        r = subprocess.run([sys.executable, cli] + list(argv), cwd=top, env=env, capture_output=True, text=True,
                           timeout=P.GIT_TIMEOUT_S)
        return r.returncode, r.stdout + r.stderr
    try:
        st, csha = (record or item_record)(item)
        with open(os.path.join(top, "src", "RimMandrake", "Utils", "ops_watch_rules.json")) as fh:
            parent = json.load(fh)["alarm"]["parent"]
        return file_fix(run_cli, item, test, text, parent, state=lambda _iid: st, say=say,
                        tip=tip, closed_sha=csha,
                        is_ancestor=None if close_checked else lambda a, b: _strict_ancestor(top, a, b))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as e:
        say("tip_check: the ticket %s could not be filed: %s" % (item, e))
        raise TicketNotFiled(str(e)) from e


def alarm(top, test, why, revert, say=print, tip=None):
    """incident.signal tip:red:<test>, which names the one fix ticket, then that ticket (spawn, or a note on it when it
    exists). When `tip` strictly predates the closing fix commit of that check's closed ticket
    (tip_check_does_not_reopen_for_stale_tip), skip the incident and the reopen so a stale pinned pass never charges a
    landed fix a false death. -> why the alarm could not be recorded, or None."""
    if os.environ.get("RM_UNDER_SELFTEST") or not P.holds_the_door(top) or P.kept_root(top) is None:
        return None
    item = fix_item(test)
    records = _snapshot_records([item])
    csha, rwhy = _predates_close(top, item, tip, record=records)
    if rwhy:
        say("tip_check: %s; proceeding with alarm" % rwhy)
    elif csha:
        say("tip_check: skipped alarm and reopen of %s: red at %s predates closing fix %s"
            % (item, str(tip)[:12], str(csha)[:12]))
        return None
    sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
    import incident
    text = "%s; offered revert: %s" % (why, revert or "none found (no commit of the range touches the check)")
    try:
        incident.signal({"incident": {"enabled": True}}, "tip:red:" + test, text, time.time(), item=item)
    except (OSError, RuntimeError, ValueError) as e:
        return "could not record the tip check incident for %s: %s" % (test, e)
    try:
        ticket(top, test, text, say=say, tip=tip, record=records, close_checked=not rwhy)
    except TicketNotFiled:
        pass        # said by ticket(); the incident is recorded, and the check stays alarmed for the next run
    return None


REOPEN_STATES = ("done", "built", "validated")     # a closed fix: a red on it again reopens it (overmeasure's rule)


def _snapshot_records(wanted):
    """One lazy ledger observation, retaining only requested (state, fix_sha) pairs across external effects."""
    wanted = set(wanted)
    records = None

    def record(iid):
        nonlocal records
        sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
        import model
        if records is None:
            items = model.replay(model.read()).items
            records = {}
            for key in wanted:
                it = items.get(key)
                records[key] = (getattr(it, "state", None), model.current_sha(it)) if it else (None, None)
        return records.get(iid, (None, None))

    return record


def item_record(iid):
    """-> (state, fix_sha) of an item in a fresh ledger observation, or (None, None) when not filed."""
    return _snapshot_records([iid])(iid)


def item_state(iid):
    """-> the ledger state of an item, or None when it is not filed."""
    return item_record(iid)[0]


def _strict_ancestor(top, older, newer):
    """-> True only when both commits resolve in `top`, differ, and `older` is an ancestor of `newer`."""
    if not (top and older and newer):
        return False
    r1 = P.run(top, "rev-parse", "--verify", str(older) + "^{commit}", check=False)
    r2 = P.run(top, "rev-parse", "--verify", str(newer) + "^{commit}", check=False)
    s1, s2 = (r1.stdout or "").strip(), (r2.stdout or "").strip()
    if r1.returncode or r2.returncode or not s1 or not s2 or s1 == s2:
        return False
    return P.run(top, "merge-base", "--is-ancestor", s1, s2, check=False).returncode == 0


def _predates_close(top, item, tip, record=item_record, is_ancestor=None):
    """-> (closing_sha, None) when `item` is closed (REOPEN_STATES) at a commit strictly after `tip`,
    (None, None) when it does not predate a closing fix, or (None, why) when the ledger could not be read."""
    if not tip:
        return None, None
    try:
        st, csha = record(item)
    except (OSError, ValueError) as e:
        return None, "the ledger record of %s could not be read: %s" % (item, e)
    if st not in REOPEN_STATES or not csha:
        return None, None
    anc = is_ancestor or (lambda a, b: _strict_ancestor(top, a, b))
    return (csha, None) if anc(tip, csha) else (None, None)


def file_fix(cli, item, test, text, parent, state=item_state, say=print, *,
             tip=None, closed_sha=None, is_ancestor=None):
    """The one fix ticket of a red check: spawn it; when it exists, note the red on it, and when it is closed, reopen it
    first (`rimflow live --result broken`), because a note on a done item reaches no worker. When `tip` strictly predates
    the closing fix commit of a closed ticket, skip the reopen and note so a stale pinned pass never charges a landed fix
    a false death. cli(*argv) -> (rc, out). -> True when filed or noted, False when skipped as stale."""
    st = state(item)
    if st in REOPEN_STATES and tip and closed_sha is not None:
        csha = closed_sha(item) if callable(closed_sha) else closed_sha
        if csha and is_ancestor is not None and is_ancestor(tip, csha):
            say("tip_check: skipped reopen of %s: red at %s predates closing fix %s"
                % (item, str(tip)[:12], str(csha)[:12]))
            return False
    rc, out = cli("spawn", "--from", parent, "--name", item, "--for", "BENCH", "--kind", "alarm", "--needs", "offline",
                  "--title", "Tip check red on main: %s" % test, "--why", text[:1500],   # cut-ok: the alarm's reason line
                  "--publish")
    if rc and ("already" in out or "exists" in out):
        if st in REOPEN_STATES:
            rc, out = cli("live", item, "--result", "broken",
                          "--detail", ("red again on the tip check: " + text)[:300])    # cut-ok: a detail line
            if rc:
                say("tip_check: reopen of %s failed: %s" % (item, out.strip()))
                raise TicketNotFiled("reopen of %s exited %d" % (item, rc))
            say("tip_check: reopened %s: %s" % (item, (out.strip().splitlines() or ["(no output)"])[-1]))
        note = "red again on the tip check: " + text[:1500]     # cut-ok: the alarm's reason line
        rc, out = cli("note", item, "--text", note, "--publish")
    say("tip_check: ticket %s: %s" % (item, (out.strip().splitlines() or ["(no output)"])[-1]))
    if rc:
        raise TicketNotFiled("ticket %s exited %d" % (item, rc))
    return True


CLEARED_PREFIX = "ops_watch: cleared at"     # rimflow model.CLEARED_NOTE: a RUNNER note with it is the alarm's clear reading


def clear(top, test, why, say=print):
    """The check of an open fix ticket read green: a RUNNER note on the ticket that rimflow reads as the alarm's clear
    reading, so the ticket can close --ring-class true-reading. -> why it could not be written, or None."""
    if os.environ.get("RM_UNDER_SELFTEST") or not P.holds_the_door(top) or P.kept_root(top) is None:
        return None
    item = fix_item(test)
    cli = os.path.join(top, "src", "RimMandrake", "rimflow", "cli.py")
    env = dict(os.environ, RIMFLOW_SEAT="RUNNER", RM_FILING_PROGRAM="tip_check")
    try:
        r = subprocess.run([sys.executable, cli, "note", item, "--text", "%s %s: %s" % (CLEARED_PREFIX, _now(), why),
                            "--publish"], cwd=top, env=env, capture_output=True, text=True, timeout=P.GIT_TIMEOUT_S)
    except (OSError, subprocess.SubprocessError) as e:
        return "the clear of %s could not be written: %s" % (item, e)
    say("tip_check: cleared %s: %s" % (item, ((r.stdout + r.stderr).strip().splitlines() or ["(no output)"])[-1]))
    return None if r.returncode == 0 else "the clear of %s exited %d" % (item, r.returncode)


def _run(tree, checks, what, timeout_s, deadline, estimate=None, max_workers=None):
    """-> (reds {test: output}, unmeasured set, timings [{test, s, rc}]). estimate: None, or test -> its recorded
    seconds; with a deadline, a check that cannot finish by it does not start (it reads unmeasured)."""
    import door_timing as DT
    rec = DT.begin(tree)
    unmeasured = set()
    reds = {}
    kw = {"max_workers": max_workers} if max_workers is not None else {}
    try:
        P._run_tree_checks(tree, {"checks": checks, "timeout_s": timeout_s}, what=what, base=None, committed=True,
                           unmeasured=unmeasured, deadline=deadline, estimate=estimate, **kw)
    except P.Refuse as e:
        if e.reds is None:
            raise
        reds = {t: e.outputs.get(t, str(e)) for t in e.reds}
    finally:
        if rec in DT._STACK:
            DT._STACK.remove(rec)
    return reds, unmeasured, [{"test": c["test"], "s": c["s"], "rc": c["rc"]} for c in rec["checks"]]


def _append_record(root, line):
    path = os.path.join(root, TB.TIP_RECORD_REL)
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, sort_keys=True) + "\n")
    except OSError as e:
        print("WARNING: the tip check record was not written (%s)" % e)


# ---- tip_check_rescues_a_held_pointer_at_once -------------------------------------------------------------------

# budget: danger=a launcher that hangs holds the tip check; its reach is a "not started" line in the Conductor log; no record of its run
RESCUE_LAUNCH_S = 1800
RESCUE_DANGER = ("danger: the dispatcher and the runner clones run the pointer's code, so every repair that needs a "
                 "later commit (a mod's owed build, a settings change) waits until the pointer passes it")


def _age_text(seconds):
    if seconds is None:
        return "age unknown"
    m = int(max(0, seconds) // 60)
    return "%dh%02dm" % (m // 60, m % 60)


def rescue(top, root, test, item, pointer, first, say=print):
    """A new red holds the pointer: start its fix run now (start_rescue). A selftest, or a clone that does not hold the
    door, starts nothing and writes nothing."""
    if os.environ.get("RM_UNDER_SELFTEST") or not P.holds_the_door(top) or P.kept_root(top) is None:
        return None
    return start_rescue(top, root, test, item, pointer, first, say=say)


def rescue_brief(test, pointer, top):
    """-> the brief of the one run that repairs a red that holds the verified pointer. The command in it is the one that
    was red: a check whose row in publish_tree_checks.json has arguments reads red without them, also on a green main."""
    cfg = P._committed(top, P.TREE_CHECKS) or {}
    args = next((c["args"] for c in cfg.get("checks", []) if c["test"] == test and c.get("args")), None)
    command = ("python3 %s %s" % (test, " ".join(map(str, args))) if args
               else "python3 src/RimMandrake/Utils/run_selftests.py --only %s" % test)
    return ("The check %s is red on origin/main and holds the verified pointer at %s: the timers' programs run older code "
            "until it is green. Run it (`%s`), find the landing "
            "that made it red, and repair the code or the check, test first. Land the repair with ./publish and close "
            "the ticket with its sha." % (test, (pointer or "none")[:12], command))


def start_rescue(top, root, test, item, pointer, first, run=None, log_path=None, say=print):
    """The one fix run of a red that holds the pointer: a detached run on the ticket, at the first reading of this red on
    this pointer only. A later pass starts nothing: a run that left the red standing is the Conductor's to read, and a
    start each pass would launch runs without end. Then one Conductor log line with the pointer's age and the danger it
    guards. -> what the start did (one line), or None."""
    if not first:
        return None
    argv = [sys.executable, os.path.join(top, "src", "RimMandrake", "rimflow", "detached_helper.py"), "launch", "--seat",
            "BENCH", "--item", item, "--by-program", "tip_check", "--model", "opus", "--budget-usd", "0", "--brief",
            rescue_brief(test, pointer, top)]
    try:
        r = (run or subprocess.run)(argv, cwd=top, capture_output=True, text=True, timeout=RESCUE_LAUNCH_S)
        last = ((r.stdout or r.stderr or "").strip().splitlines() or ["no output"])[-1]
        did = ("started: %s" if r.returncode == 0 else "not started (exit %d): %%s" % r.returncode) % last[:300]   # cut-ok: one line
    except (OSError, subprocess.SubprocessError) as e:
        did = "not started: %s" % e
    doc, _why = VP.read(root)
    age = _age_text(VP._age_s(doc.get("at")) if doc.get("sha") == pointer else None)
    line = ("%s — TIP CHECK RESCUE: the verified pointer %s is %s old and held by the new red %s; fix ticket %s: %s. %s"
            % (_now().replace("+00:00", "Z"), (pointer or "none")[:12], age, test, item, did, RESCUE_DANGER))
    sys.path.insert(0, os.path.join(HERE, "..", "rimflow"))
    try:
        import conductor_log_guard as CLG
        path = log_path or os.environ.get("RM_CONDUCTOR_LOG") or CLG.LIVE
        CLG.append(path, "\n" + line + "\n")
    except OSError as e:
        say("tip_check: the rescue line could not be written: %s" % e)
    say("tip_check: RESCUE %s: %s" % (item, did))
    return did


def _rescue_held(top, root, state, newest, say, rescue_fn, tip=None):
    """Every new red that holds the pointer starts its one fix run; an entry ends when its check is no
    longer alarmed, is red on main, or the pointer reached the tip. A red measured on a stale pinned tip that strictly
    predates the ticket's closing fix commit starts no rescue."""
    pointer = VP.sha(root)
    held = state.setdefault("rescue", {})
    for t in (state.get("new_reds") or {}):
        if (held.get(t) or {}).get("pointer") != pointer:
            held[t] = {"pointer": pointer, "since": _now(), "first": True}
    alarmed, on_main = state.get("alarmed") or {}, state.get("reds_on_main") or {}
    check_stale = bool(tip and not os.environ.get("RM_UNDER_SELFTEST")
                       and P.holds_the_door(top) and P.kept_root(top) is not None)
    records = _snapshot_records(fix_item(t) for t in held)
    for t in list(held):
        if (pointer == newest or t not in alarmed or t in on_main
                or (tip and ((state.get("ejected") or {}).get(t) or {}).get("tip") == tip)):
            held.pop(t)
            continue
        if check_stale:
            csha, rwhy = _predates_close(top, fix_item(t), tip, record=records)
            if rwhy:
                say("tip_check: %s; proceeding with rescue" % rwhy)
            elif csha:
                continue
        first = bool(held[t].pop("first", False))
        try:
            rescue_fn(top, root, t, fix_item(t), pointer, first, say=say)
        except (OSError, RuntimeError, ValueError) as e:
            say("tip_check: the rescue of %s failed: %s" % (t, e))


# ---- tip_check_moves_the_pointer_to_the_commit_before_a_break -----------------------------------------------------

def _fallback_room(deadline):
    """-> the seconds left for the target's checks."""
    return max(0.0, deadline - time.monotonic())


def _suspects(tree, base, tip, row, changed, touched=None):
    """-> the commits of base..tip (first parent) that touch the check, its imports or its declared inputs, oldest
    first (the revert offer's commits; every commit of the range when none touches them)."""
    paths = (_touched_paths(tree, row, changed) if touched is None
             else [p for p in touched if not p.startswith("(")])
    r = P.run(tree, "log", "--first-parent", "--reverse", "--format=%H", "%s..%s" % (base, tip),
              *(["--"] + paths if paths else []), check=False)
    return [x for x in (r.stdout or "").split() if x]


def _red_at(top, rev, test, row, say):
    """-> True red, False green (or the check is not in that commit), None could not tell: the check alone at rev."""
    with P.full_head_tree(top, rev=rev, what="a suspect of the break", lands=True, lane=TIP_LANE) as tree:
        if not os.path.exists(os.path.join(tree, test)):
            return False
        what, c = row
        reds, um, _tm = _run(tree, [c], what, P.CHECK_CAP_S, None, None, max_workers=1)
    if test in um:
        return None
    return test in reds


def _parent(top, sha_):
    """-> (the first parent of sha_, None), or (None, why it could not be read)."""
    r = P.run(top, "rev-parse", "--verify", sha_ + "~1", check=False)
    got = (r.stdout or "").strip()
    if r.returncode or not got:
        return None, "the parent of %s could not be read: %s" % (sha_[:12], " ".join((r.stderr or "no output").split()))
    return got, None


def _find_break(top, base, suspects, test, row, say, fb):
    """Binary search for the first suspect at which the check reads red. -> its sha, or None (fb['why'] says why)."""
    lo, hi = 0, len(suspects)
    while lo < hi:
        mid = (lo + hi) // 2
        fb["probes"] = fb.get("probes", 0) + 1
        red = _red_at(top, suspects[mid], test, row, say)
        if red is None:
            fb["why"] = "%s could not be read at %s" % (test, suspects[mid][:12])
            return None
        if red:
            hi = mid
        else:
            lo = mid + 1
    if lo >= len(suspects):
        fb["why"] = "no suspect of %s reads red (%d commit(s) touch it)" % (test, len(suspects))
        return None
    return suspects[lo]


def _selected(tree, changed, lo):
    cfg, pcfg = P._committed(tree, P.TREE_CHECKS), P.pipeline_cfg(tree)
    rows = {}
    for c in (P._tree_selected(tree, changed, cfg, (lo, None), committed=True, bypass=False) if cfg else []):
        rows.setdefault(c["test"], ("tree check", c))
    for c in (P.selected_pipeline(tree, changed, pcfg, (lo, None), "HEAD") if pcfg else []):
        rows.setdefault(c["test"], ("pipeline check", c))
    return rows, cfg, pcfg


def _range_selected(tree, changed, base, tip, state, rec, root, *, extra=(), keep=(), reading=None, say=print):
    """The same landing selection for a pass and its fallback, with held checks kept and deferrals recorded."""
    rows, cfg, pcfg = _selected(tree, changed, base)
    always = set(state.get("alarmed") or {}) | set(state.get("ejected") or {}) | set(extra)
    for what, listed in (("tree check", (cfg or {}).get("checks") or []),
                         ("pipeline check", (pcfg or {}).get("tests") or [])):
        for c in listed:
            if c["test"] in always:
                rows.setdefault(c["test"], (what, c))
    selected = len(rows)
    unearned = []
    if TB.setting(root)[0]:
        kept, _why, unearned = TB.landing_selection(
            rows, rec, changed, always | set(keep) | set(state.get("new_reds") or {})
            | set(state.get("deadline_cut") or ()))
        rows = {t: rows[t] for t in kept}
        if unearned:
            say("tip_check: %d of %d selected check(s) earn a place at this landing (ever red or cheap); %d not run"
                % (len(rows), selected, len(unearned)))
    if reading is not None:
        reading["read_rule_selected"] = selected
        reading["unearned"] = sorted(unearned)
    return rows, cfg, pcfg


def _diff(tree, a, b):
    d = P.run(tree, "diff", "--name-only", "--no-renames", "-z", a, b, check=False)
    return None if d.returncode else sorted(x for x in d.stdout.split("\0") if x)


def _fix_landed_for_fallback(top, state, reading, held_reds, tip, fetch, say, checked=None):
    """Re-fetch origin/main and run _read_fix_first before starting or stepping back a fallback.
    -> (newest, fresh) when every held red in `held_reds` now reads green on a newer origin/main tip,
    else (None, set()). Tracks `checked` tips so an unchanged newest tip is not re-checked in the same run,
    and updates `reading` only when the fallback actually ends for that exact newest tip."""
    if not held_reds or not tip:
        return None, set()
    if fetch:
        r = DRR._fetch(top)
        if r.returncode:
            say("tip_check: re-fetch before fallback failed: %s" % (r.stderr or "").strip())
            return None, set()
    r = P.run(top, "rev-parse", "--verify", "refs/remotes/%s/%s" % (P.REMOTE, P.BRANCH), check=False)
    newest = (r.stdout or "").strip()
    if r.returncode or not newest or newest == tip or (checked is not None and newest in checked):
        return None, set()
    if checked is not None:
        checked.add(newest)
    try:
        fresh = _read_fix_first(top, state, tip, newest, say)
    except (P.Refuse, OSError) as e:
        say("tip_check: the newest tip could not be read before fallback: %s" % e)
        return None, set()
    if not fresh or not (set(held_reds) <= fresh):
        return None, set()
    reading["newest"] = newest
    reading["fix_read_first"] = sorted(fresh)
    say("tip_check: %s read green on the newest tip %s: ending fallback on %s"
        % (", ".join(sorted(fresh)), newest[:12], tip[:12]))
    return newest, fresh


def _clear_fixed_reds(top, state, newest, fixed, say):
    """Clear held reds already proven green on `newest` so a skipped fallback leaves no stale alarm or rescue."""
    on_main = state.setdefault("reds_on_main", {})
    for t in sorted(fixed):
        (state.get("new_reds") or {}).pop(t, None)
        on_main.pop(t, None)
        (state.get("ejected") or {}).pop(t, None)
        if t in state.get("alarmed", {}) and \
                not clear(top, t, "%s read green on the tip check at origin/main %s" % (t, newest[:12]), say):
            state["alarmed"].pop(t, None)
    if not state.get("new_reds"):
        state["finished"] = True


def _fallback(top, root, state, reading, deadline, known, say, first_in_run, rec=None, fetch=False,
              checked=None, fix_out=None):
    """Verify the target of state['fallback'] (the parent of the earliest break) and move the pointer there when every
    check it owes reads green or red on main. A new red at the target steps the target back to the commit before its
    break. -> True when the pointer moved."""
    fb = state["fallback"]
    out = reading.setdefault("fallback", {})
    out.update(target=fb.get("target"), breaks=fb.get("breaks"), probes=fb.get("probes", 0), moved=False, waits=False)
    base = fb["base"]
    on_main = state.get("reds_on_main") or {}
    alarmed = state.get("alarmed") or {}
    while fb.get("target"):
        target = fb["target"]
        if target == base:
            fb.update(target=None, why="the break is the first commit after the pointer")
            break
        room = _fallback_room(deadline)
        if room <= 0.0 and not first_in_run:
            fb["waits"] = True
            break
        with P.full_head_tree(top, rev=target, what="the commit before the break", lands=True, lane=TIP_LANE) as tree:
            if rec is None:
                rec = TB.record(top, root)
            rows, cfg, pcfg = _range_selected(tree, _diff(tree, base, target), base, target, state, rec, root,
                                               extra=fb["reds"], say=say)
            carried = set()
            for rev, greens in fb.get("proofs", []):
                touched = set(_selected(tree, _diff(tree, target, rev), target)[0])
                carried |= {t for t in greens if t not in touched}
            carried -= set(alarmed) | set(fb["reds"]) | set(on_main)
            done = set(fb.get("done", ()))
            todo = [t for t in rows if t not in carried and t not in done and os.path.exists(os.path.join(tree, t))]
            typical = rec.typical_s()
            kept, left = (TB.fit(todo, rec, room, workers=min(TB.workers_now()[0], VERIFIER_MAX_WORKERS))
                          if todo else ([], []))
            alone = False
            if todo and not kept:
                if not first_in_run:
                    fb["waits"] = True
                    break
                ranked = TB.order(todo, rec)
                kept, left = ranked[:1], ranked[1:]
                alone = True
            first_in_run = False
            reds, um = {}, set()
            for what in ("tree check", "pipeline check"):
                part = [rows[t][1] for t in kept if rows[t][0] == what]
                if part:
                    r_, u_, _tm = _run(tree, part, what, P.CHECK_CAP_S, None if alone else deadline,
                                       None if alone else (lambda x: rec.median_s(x, typical)),
                                       max_workers=min(TB.workers_now()[0], VERIFIER_MAX_WORKERS))
                    reds.update(r_)
                    um |= u_
            new_red = None
            greens = set(fb.get("greens", ()))
            for t in kept:
                if t in um:
                    continue
                if t in reds:
                    again, u2, _tm = _run(tree, [rows[t][1]], rows[t][0], P.CHECK_CAP_S, None, None, max_workers=1)
                    if t in u2:
                        um.add(t)           # not read alone: it is owed again, never counted green
                        continue
                    if t in again and t not in known:
                        new_red = new_red or t
                        continue
                    if t in again and t in known:
                        done.add(t)
                        continue
                done.add(t)
                greens.add(t)
            fb.update(done=sorted(done), greens=sorted(greens))
            if new_red is None and (left or (set(kept) & um)):
                fb["waits"] = True
                break
        if new_red is not None:
            fb_tip = fb.get("tip") or state.get("tip")
            newest, fixed = _fix_landed_for_fallback(top, state, reading, set(fb.get("reds") or ()), fb_tip, fetch, say,
                                                     checked=checked)
            if newest:
                state.pop("fallback", None)
                if fix_out is not None:
                    fix_out.update(newest=newest, fixed=set(fixed))
                out.update(target=None, breaks=fb.get("breaks"), probes=fb.get("probes", 0), moved=False, waits=False,
                           why="a fix for %s landed on %s" % (", ".join(sorted(fixed)), newest[:12]))
                return False
            # a check red at the target and green at the pointer: the target steps back to the commit before its break
            with P.full_head_tree(top, rev=target, what="the commit before the break", lands=True,
                                  lane=TIP_LANE) as tree:
                sus = _suspects(tree, base, target, rows[new_red][1], _diff(tree, base, target))
            brk = _find_break(top, base, sus, new_red, rows[new_red], say, fb)
            if brk is None:
                fb.update(target=None, why="%s is red at %s and %s" % (new_red, target[:12], fb.get("why")))
                break
            fb.setdefault("breaks", {})[new_red] = brk
            fb.setdefault("proofs", []).append([target, sorted(greens)])
            parent, why = _parent(top, brk)
            fb.update(target=parent, done=[], greens=[])
            if why:
                fb["why"] = why
            continue
        VP.write(target, root, why="tip check: the commit before the break of %s; every selected check of %s..%s green "
                 "or red on main before" % (", ".join("%s at %s" % (t, b[:12]) for t, b in
                                                     sorted((fb.get("breaks") or {}).items())), base[:12], target[:12]))
        say("tip_check: pointer MOVED to %s, the commit before the break (%s)" % (target[:12], fb.get("breaks")))
        out.update(target=target, breaks=fb.get("breaks"), probes=fb.get("probes", 0), moved=True, waits=False,
                   why=None)
        # settled: the same reds from the new pointer break at its first commit, so they are not searched again
        state["fallback"] = {"key": [target, list(fb["reds"])], "base": target, "target": None, "reds": fb["reds"],
                             "breaks": fb.get("breaks"), "why": "moved to the commit before the break"}
        state["base"] = target
        reading["pointer"] = target
        return True
    out.update(target=fb.get("target"), breaks=fb.get("breaks"), probes=fb.get("probes", 0),
               moved=False, waits=bool(fb.get("waits")), why=fb.get("why"))
    if not fb.get("waits"):
        fb.pop("waits", None)
    return False


def _plan_fallback(top, root, state, reading, base, tip, new_rows, suspects, say, found=None):
    """Search the break of each new red and set state['fallback'] on the parent of the earliest one."""
    key = [base, sorted(new_rows)]
    if (state.get("fallback") or {}).get("key") == key:
        return False
    fb = {"key": key, "base": base, "tip": tip, "reds": sorted(new_rows), "breaks": {}, "probes": 0,
          "proofs": [[tip, sorted(set(state.get("green_at") or ()))]], "done": [], "greens": []}
    state["fallback"] = fb
    order = {s: i for i, s in enumerate(P.run(top, "rev-list", "--first-parent", "--reverse", "%s..%s" % (base, tip),
                                              check=False).stdout.split())}
    for t in sorted(new_rows):
        brk = (found or {}).get(t) or _find_break(top, base, suspects.get(t) or [], t, new_rows[t], say, fb)
        if brk is None:
            fb["target"] = None
            reading["fallback"] = {"target": None, "moved": False, "probes": fb["probes"], "why": fb.get("why"),
                                   "breaks": fb["breaks"]}
            return False
        fb["breaks"][t] = brk
    earliest = min(fb["breaks"].values(), key=lambda s: order.get(s, len(order)))
    fb["target"], why = _parent(top, earliest)
    if why:
        fb["why"] = why
    say("tip_check: the break of %s: target %s" % (", ".join("%s at %s" % (t, b[:12]) for t, b in fb["breaks"].items()),
                                                    (fb["target"] or "none")[:12]))
    return True


# ---- tip_check_holds_no_pointer_for_a_red_with_no_break, tip_check_reads_a_landed_fix_first -------------------------

NO_BREAK = "no-break"      # the cause class of a red that reads red at the pointer's own commit too


def _settle_new_reds(top, root, state, reading, pending, rows, pointer, tip, say, alarm_fn, ticket_fn, *, base=None,
                     suspects=None, known=(), breaks=None, hooks=None):
    """Each new red of this run (pending: {test: {out, revert, why}}) is read alone at the pointer's own commit. Red there
    too: no commit of the range caused it (the test, the machine or an outside state). It is recorded as red on main with
    the cause class NO_BREAK, its fix ticket is filed, and it holds no pointer. Green there, or not readable: the alarm of
    a new red: the tip check ejects its breaking commit (_eject_new_reds), and a red it does not eject raises the alarm
    and holds the pointer, as before. -> the tests that stay new reds (ejected or held)."""
    new = []
    on_main = state.setdefault("reds_on_main", {})
    for t in sorted(pending):
        p = pending[t]
        at_pointer = None
        if pointer and t in rows:
            try:
                at_pointer = _red_at(top, pointer, t, rows[t], say)
            except (P.Refuse, OSError) as e:
                say("tip_check: %s could not be read at the pointer %s: %s" % (t, pointer[:12], e))
        if at_pointer:
            (state.get("new_reds") or {}).pop(t, None)
            on_main[t] = p["out"]
            state.setdefault("no_break", {})[t] = {"pointer": pointer, "tip": tip, "at": _now()}
            reading["red_on_main"].append(t)
            reading.setdefault("no_break", []).append(t)
            say("tip_check: %s is red at the pointer's own commit %s too: cause class %s, the pointer is not held"
                % (t, pointer[:12], NO_BREAK))
            if t not in state.setdefault("alarmed", {}):
                try:
                    if ticket_fn(top, t, "cause class %s: red on the tip check at origin/main %s and red at the "
                                 "pointer's own commit %s too, so no commit of the range caused it (the test, the "
                                 "machine or an outside state): %s"
                                 % (NO_BREAK, tip[:12], pointer[:12],
                                    red_text(p["out"])), say=say, tip=tip):
                        state["alarmed"][t] = fix_item(t)
                except TicketNotFiled:
                    reading["unrecorded"].append(t)
            continue
        new.append(t)
    stale = set()
    records = _snapshot_records(fix_item(t) for t in new)
    if (tip and not os.environ.get("RM_UNDER_SELFTEST")
            and P.holds_the_door(top) and P.kept_root(top) is not None):
        for t in new:
            csha, rwhy = _predates_close(top, fix_item(t), tip, record=records)
            if rwhy:
                say("tip_check: %s; proceeding with settlement" % rwhy)
            elif csha:
                stale.add(t)
                state.setdefault("alarmed", {}).pop(t, None)
                say("tip_check: skipped ejection and alarm of %s: red at %s predates closing fix %s"
                    % (fix_item(t), tip[:12], str(csha)[:12]))
    active = [t for t in new if t not in stale]
    ejected = _eject_new_reds(top, root, state, reading, {t: pending[t] for t in active}, rows, base, tip, suspects or {},
                              known, breaks if breaks is not None else {}, say, ticket_fn, hooks or {}) \
        if (pointer and active) else set()
    for t in new:
        if t in ejected or t in stale:
            continue
        p = pending[t]
        reading["revert"][t] = p["revert"]
        why = alarm_fn(top, t, p["why"] + ("; not ejected: %s" % reading["not_ejected"][t]
                                           if t in (reading.get("not_ejected") or {}) else ""),
                       p["revert"], say=say, tip=tip)
        if why:
            reading["unrecorded"].append(t)
        else:
            state.setdefault("alarmed", {})[t] = fix_item(t)
    return new


# ---- tip_check_ejects_a_break --------------------------------------------------------------------------------------

def _eject_new_reds(top, root, state, reading, pending, rows, base, tip, suspects, known, breaks, say, ticket_fn,
                    hooks):
    """Each new red that the pointer's commit reads green: search its break (the first commit of pointer..tip at which
    it reads red, its parent green), and eject that commit: one revert, tested, landed, its item reopened, one Conductor
    log line. Reds with the same break are ejected by one revert. A red that is not ejected falls back to the hold;
    reading['not_ejected'] says why. -> the tests ejected."""
    on, why = (hooks.get("setting") or TE.setting)(root)
    reading["eject"] = "on" if on else why
    if not on:
        for t in pending:
            reading.setdefault("not_ejected", {})[t] = "the ejection setting is off (%s)" % why
        return set()
    groups, ejected = {}, set()
    for t in sorted(pending):
        fb = {"probes": 0}
        sus = list(suspects.get(t) or [])
        since = ((state.get("ejected") or {}).get(t) or {}).get("revert")
        if since and _strict_ancestor(top, since, tip) and _strict_ancestor(top, base, since):
            # a revert of this check's earlier break is in the range: the check reads green there, so its new break
            # is searched after it (the search needs one change from green to red)
            after = set(P.run(top, "rev-list", "%s..%s" % (since, tip), check=False).stdout.split())
            sus = [x for x in sus if x in after]
        brk = _find_break(top, base, sus, t, rows[t], say, fb) if t in rows else None
        reading.setdefault("eject_probes", {})[t] = fb["probes"]
        if brk is None:
            reading.setdefault("not_ejected", {})[t] = "the search finds no single break: %s" % (
                fb.get("why") or "the check has no row on the tip")
            continue
        breaks[t] = brk
        groups.setdefault(brk, []).append(t)
    for brk, tests in groups.items():
        rec, why = _eject(top, root, state, reading, brk, tests, pending, rows, tip, known, say, ticket_fn, hooks)
        for t in tests:
            if rec:
                ejected.add(t)
                state.setdefault("ejected", {})[t] = rec
                reading.setdefault("ejected", {})[t] = rec
            else:
                reading.setdefault("not_ejected", {})[t] = why
    return ejected


def _eject(top, root, state, reading, brk, tests, pending, rows, tip, known, say, ticket_fn, hooks):
    """Eject one breaking commit for its red checks `tests`. -> (the ejection record, None), or (None, why it falls back
    to the hold)."""
    log = hooks.get("log") or TE.log_line
    if TE.made_by_tip_check(top, brk):
        return None, "the break %s is a revert that the tip check made: there is no revert of a revert" % brk[:12]
    pid = TE.patch_id(top, brk)
    for t in tests:
        before = TE.ejected_before(root, t, brk, pid)
        if before:
            log("TIP CHECK EJECT REFUSED: %s is red again at %s, the same change as %s that the tip check ejected at %s "
                "(revert %s, item %s); the pointer is held, not ejected a second time inside 24 hours. Danger guarded: a "
                "worker that lands the same break again in a loop." % (t, brk[:12], str(before.get("commit"))[:12],
                                                                     before.get("at"), str(before.get("revert"))[:12],
                                                                     before.get("item") or "none"))
            return None, "%s was ejected for %s at %s; a second red inside 24 hours holds the pointer" % (
                str(before.get("commit"))[:12], t, before.get("at"))
    try:
        item, how = (hooks.get("item_of") or TE.item_of)(top, brk)
    except (OSError, ValueError, KeyError) as e:
        item, how = None, "the ledger could not be read: %s" % e
    red_line = (P.red_reading(pending[tests[0]]["out"]) or [red_text(pending[tests[0]]["out"])])[0]
    msg = TE.message(top, brk, ", ".join(tests), red_line, item or fix_item(tests[0]))
    revert, why = TE.build(top, brk, tip, msg)
    if why:
        return None, why
    green, why = _revert_is_green(top, revert, tip, tests, rows, known | set(state.get("new_reds") or {}) - set(tests),
                                  say)
    if not green:
        return None, why
    landed, why = (hooks.get("land") or TE.land)(top, revert, tip, say)
    if why:
        return None, "the revert did not land: %s" % why
    rec = {"at": _now(), "commit": brk, "patch_id": pid, "checks": sorted(tests), "revert": landed, "tip": tip,
           "item": item, "item_how": how}
    for t in tests:
        TE.record(root, dict(rec, check=t))
    out = pending[tests[0]]["out"]
    text = ("the tip check ejected %s: %s read red on origin/main %s and green at the commit before it. Revert: %s. "
            "Red output: %s. The way back: revert the revert, repair, publish."
            % (brk[:12], ", ".join(tests), tip[:12], landed[:12], red_text(out)))
    if item:
        try:
            st = (hooks.get("item_state") or item_state)(item)
        except (OSError, ValueError) as e:
            st = None
            say("tip_check: the state of %s could not be read: %s" % (item, e))
        why = (hooks.get("reopen") or TE.reopen)(top, item, st, text, say=say)
        if why:
            say("tip_check: %s" % why)
    else:
        for t in tests:                     # no item of the commit: the fix ticket of the check, as today
            try:
                if ticket_fn(top, t, text, say=say, tip=tip):
                    state.setdefault("alarmed", {})[t] = fix_item(t)
            except TicketNotFiled:
                reading["unrecorded"].append(t)
    log("TIP CHECK EJECT: ejected %s (item %s, %s) for %s; revert %s on origin/main. The way back: revert the revert, "
        "repair, publish." % (brk[:12], item or "none: the fix ticket of the check", how, ", ".join(tests), landed[:12]))
    say("tip_check: EJECTED %s for %s: revert %s landed" % (brk[:12], ", ".join(tests), landed[:12]))
    return rec, None


def _revert_is_green(top, revert, tip, tests, tip_rows, allowed, say):
    """The reverted tree: the red checks, and each check that the reverted paths select (the door's own selection),
    run with no deadline. -> (True, None) when each reads green, or red only where `allowed` (red on main before, or
    red on the tip for another break); else (False, why)."""
    with P.full_head_tree(top, rev=revert, what="the reverted tree", lands=True, lane=TIP_LANE) as tree:
        changed = _diff(tree, tip, revert)
        if changed is None:
            return False, "the reverted tree's paths could not be read"
        rows = _selected(tree, changed, tip)[0]
        for t in tests:
            if t in tip_rows:
                rows.setdefault(t, tip_rows[t])
        todo = [t for t in rows if os.path.exists(os.path.join(tree, t))]
        workers = max(1, min(TB.workers_now()[0], VERIFIER_MAX_WORKERS))
        reds, um = {}, set()
        for what in ("tree check", "pipeline check"):
            part = [rows[t][1] for t in todo if rows[t][0] == what]
            if part:
                r_, u_, _tm = _run(tree, part, what, P.CHECK_CAP_S, None, None, max_workers=workers)
                reds.update(r_)
                um |= u_
        if um:
            return False, "the reverted tree could not read %s" % ", ".join(sorted(um))
        bad = []
        for t in sorted(reds):
            if t not in tests and t in allowed:
                continue
            again, u2, _tm = _run(tree, [rows[t][1]], rows[t][0], P.CHECK_CAP_S, None, None, max_workers=1)
            if t in again or t in u2:
                bad.append(t)
    say("tip_check: the reverted tree %s: %d check(s) run, %s" % (revert[:12], len(todo),
                                                                  "red: " + ", ".join(bad) if bad else "green"))
    if bad:
        return False, "the reverted tree is not green: %s red" % ", ".join(bad)
    return True, None


def _read_fix_first(top, state, tip, newest, say):
    """Read the newest tip first for selected held reds, or cut checks whose own file changed.
    -> the held checks that read green there. Broad input traffic alone leaves a cut pass pinned."""
    # A partial fix can promote a pass and clear new_reds before the other alarmed checks run again.
    reds = set(state.get("new_reds") or {}) | (set(state.get("alarmed") or {}) - set(state.get("reds_on_main") or {}))
    cut = set(state.get("deadline_cut") or ())
    green = set()
    if not (reds or cut) or not tip or tip == newest:
        return green
    changed = _diff(top, tip, newest)
    if not changed:
        return green
    held = sorted(reds | (cut & set(changed)))
    if not held:
        return green
    with P.full_head_tree(top, rev=newest, what="the newest tip (a fix may have landed)", lands=True,
                          lane=TIP_LANE) as tree:
        rows = _selected(tree, changed, tip)[0]
        for t in held:
            if t not in rows or not os.path.exists(os.path.join(tree, t)):
                continue
            reds, um, _tm = _run(tree, [rows[t][1]], rows[t][0], P.CHECK_CAP_S, None, None, max_workers=1)
            if t in um:
                say("tip_check: %s could not be read on the newest tip %s" % (t, newest[:12]))
            elif t in reds:
                say("tip_check: %s is still red on the newest tip %s" % (t, newest[:12]))
            else:
                green.add(t)
    return green


def check(top, *, root=None, fetch=True, budget_s=None, say=print, alarm_fn=None, ticket_fn=None, rescue_fn=None,
          eject_hooks=None):
    """One run. -> the reading (also written to reading.json). eject_hooks: a test's stand-ins for the ejection's
    setting, land, reopen, log and item_of (tip_eject.py)."""
    root = root or P.RM_ROOT
    state_dir = os.path.join(root, STATE_REL)
    os.makedirs(state_dir, exist_ok=True)
    alarm_fn = alarm_fn or alarm
    ticket_fn = ticket_fn or ticket
    rescue_fn = rescue_fn or rescue
    budget_s = TB.TIP_BUDGET_S if budget_s is None else budget_s
    t0 = time.monotonic()
    reading = {"at": _now(), "tip": None, "pointer": VP.sha(root), "newest": None, "selected": 0, "ran": [],
               "green": [], "red_on_main": [], "new_reds": [], "unmeasured": [], "left": 0, "moved": False,
               "could_not_look": None, "stopped": None, "revert": {}, "unrecorded": []}
    lock = os.open(os.path.join(state_dir, "tip.lock"), os.O_CREAT | os.O_RDWR, 0o644)
    vlock = None
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            reading["stopped"] = "another tip check holds the lock"
            say("tip_check: another tip check holds the lock; nothing done")
            return reading
        vlock = os.open(os.path.join(root, VERIFIER_LOCK), os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(vlock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            say("tip_check: another verifier holds the lock; waiting for the refresh to give it away after its batch")
            took, waited = DRR.wait_for_verifier(vlock, root)
            reading["waited_s"] = round(waited, 1)
            if not took:
                reading["stopped"] = "another verifier holds the lock"
                say("tip_check: %s after %.0f s of waiting; nothing done" % (reading["stopped"], waited))
                return reading
            say("tip_check: took the verifier lock after %.0f s of waiting" % waited)
        deadline = time.monotonic() + budget_s     # the budget is the run's own: the wait for the lock is not in it
        state_path = os.path.join(state_dir, "state.json")
        state, _why = DRR._read_json(state_path)
        _pass(top, root, state, state_path, reading, deadline, fetch, say, alarm_fn, ticket_fn, eject_hooks or {})
        if not reading["could_not_look"] and reading["newest"]:
            _rescue_held(top, root, state, reading["newest"], say, rescue_fn, tip=reading.get("tip"))   # tip_check_rescues_a_held_pointer_at_once
        DRR._write_json(state_path, state)
        reading["seconds"] = round(time.monotonic() - t0, 1)
        DRR._write_json(os.path.join(state_dir, "reading.json"), reading)
        say("tip_check: tip %s, pointer %s: %d selected, ran %d, %d green, %d red on main, %d NEW red (%d ejected), "
            "%d unmeasured, %d left for the next run; pointer %s%s%s in %.0f s"
            % ((reading["tip"] or "?")[:12], (reading["pointer"] or "none")[:12], reading["selected"],
               len(reading["ran"]), len(reading["green"]), len(reading["red_on_main"]), len(reading["new_reds"]),
               len(reading.get("ejected") or {}), len(reading["unmeasured"]), reading["left"], "MOVED" if reading["moved"] else "stays",
               "; COULD NOT LOOK: %s" % reading["could_not_look"] if reading["could_not_look"] else "",
               "; read rule %d, %d not run" % (reading["read_rule_selected"], len(reading["unearned"]))
               if reading.get("read_rule_selected") is not None else "",
               reading["seconds"]))
        return reading
    finally:
        if vlock is not None:
            os.close(vlock)
        os.close(lock)


RECORDS = "infrastructure/state/"      # the ledger, the items, the lessons and the facts: no code


def _only_records(top, pointer, newest):
    """tip_check_waits_for_code: -> how many paths differ between the pointer and the newest tip when every one is a
    record (RECORDS), else 0. The pointer stays, so the pass of the next code commit still reads these commits: no
    check is lost. 338 of 488 passes were for records alone (2026-12-26 to 12-27, Archmagi)."""
    if not pointer or pointer == newest:
        return 0
    d = P.run(top, "diff", "--name-only", "--no-renames", "-z", pointer, newest, check=False)
    paths = [p for p in (d.stdout or "").split("\0") if p] if not d.returncode else []
    return len(paths) if paths and all(p.startswith(RECORDS) for p in paths) else 0


def _pass(top, root, state, state_path, reading, deadline, fetch, say, alarm_fn, ticket_fn=None, hooks=None):
    ticket_fn = ticket_fn or ticket
    if fetch:
        r = DRR._fetch(top)
        if r.returncode:
            reading["could_not_look"] = "git fetch: %s" % (r.stderr or "").strip()
            return
    r = P.run(top, "rev-parse", "--verify", "refs/remotes/%s/%s" % (P.REMOTE, P.BRANCH), check=False)
    newest = (r.stdout or "").strip()
    if r.returncode or not newest:
        reading["could_not_look"] = "no %s/%s in %s" % (P.REMOTE, P.BRANCH, top)
        return
    reading["newest"] = newest
    pointer = VP.sha(root)
    only_records = _only_records(top, pointer, newest)
    if only_records:
        reading["tip"] = newest
        reading["waits_for_code"] = "%d path(s) changed since the pointer, all under %s" % (only_records, RECORDS)
        say("tip_check: %s: no check runs, and the pointer waits for the next code commit" % reading["waits_for_code"])
        return
    pinned = state.get("tip")
    tip = pinned if (pinned and pinned != newest and not state.get("finished", True) and
                     P.run(top, "merge-base", "--is-ancestor", pinned, newest, check=False).returncode == 0) else newest
    fresh = set()
    checked_newest = set()
    if pinned and pinned != newest and pointer and (tip != newest or (state.get("fallback") or {}).get("target")) and (
            state.get("new_reds") or state.get("alarmed") or state.get("deadline_cut")):
        # A finished red pass can also leave a fallback target; read its landed fix before that old work too.
        checked_newest.add(newest)
        try:
            fresh = _read_fix_first(top, state, pinned, newest, say)
        except (P.Refuse, OSError) as e:
            say("tip_check: the newest tip could not be read first: %s" % e)
        if fresh:
            say("tip_check: %s read green on the newest tip %s: the pinned pass on %s ends, the pass takes the newest tip"
                % (", ".join(sorted(fresh)), newest[:12], pinned[:12]))
            tip = newest
            reading["fix_read_first"] = sorted(fresh)
    reading["tip"] = tip
    known = set(state.get("reds_on_main") or {})
    try:
        known |= set(P.refresh_reds())
    except P.Refuse:
        pass        # the refresh's reds could not be read: only the tip check's own count as red on main
    rec = TB.record(top, root) if pointer != tip else None
    fb = state.get("fallback")
    if fb and fb.get("base") != pointer:
        state.pop("fallback", None)         # the pointer moved past it: a new search may follow
    elif fb and not (set(fb.get("reds") or ()) & (set(state.get("new_reds") or ()) - fresh - known)):
        # No red of this fallback still holds the pointer (including fixes read first above). A partly repaired
        # fallback still verifies a safe prefix, so keep its progress while any of its reds remains held.
        state.pop("fallback", None)         # tip_check_discards_a_fallback_without_held_reds
    elif fb and fb.get("target") and pointer != tip:
        # tip_check_moves_the_pointer_to_the_commit_before_a_break: a target that waited runs first
        fb_fix = {}
        try:
            if _fallback(top, root, state, reading, deadline, known, say, first_in_run=True, rec=rec, fetch=fetch,
                         checked=checked_newest, fix_out=fb_fix):
                pointer = VP.sha(root)
        except (P.Refuse, OSError) as e:
            reading.setdefault("fallback", {})["why"] = "the target could not be checked out: %s" % e
        if fb_fix.get("newest"):
            tip = fb_fix["newest"]
            reading["tip"] = tip
            fresh = set(fb_fix["fixed"])
    if pointer == tip:
        state.update(tip=tip, base=tip, finished=True, done=[], green_at=[], deadline_cut=[])
        return
    prev_tip = state.get("tip")
    prev_base = state.get("base")
    prev_green = set(state.get("green_at") or ())
    prev_new_reds = set(state.get("new_reds") or ())
    moved_tip = prev_tip != tip
    if moved_tip:
        state.update(tip=tip, done=[], green_at=[], new_reds={}, deadline_cut=[])
    state["finished"] = False
    done = set(state.get("done", ()))
    green_at = set(state.get("green_at", ()))
    on_main = state.setdefault("reds_on_main", {})
    for t in sorted(fresh):             # read green on this tip already (_read_fix_first)
        done.add(t)
        green_at.add(t)
        on_main.pop(t, None)
        (state.get("ejected") or {}).pop(t, None)
        reading["green"].append(t)
        if t in state.get("alarmed", {}) and \
                not clear(top, t, "%s read green on the tip check at origin/main %s" % (t, tip[:12]), say):
            state["alarmed"].pop(t, None)
    base = pointer
    if not base:
        pr = P.run(top, "rev-parse", "--verify", tip + "~1", check=False)
        base = (pr.stdout or "").strip() if pr.returncode == 0 else None
    state["base"] = base
    d = P.run(top, "diff", "--name-only", "--no-renames", "-z", base, tip, check=False) if base else None
    changed = None if (d is None or d.returncode) else sorted(x for x in d.stdout.split("\0") if x)
    known |= set(on_main)
    new_rows, suspects = {}, {}
    with ExitStack() as stack:
        try:
            tree = stack.enter_context(P.full_head_tree(top, rev=tip, what="origin/main", lands=True, lane=TIP_LANE))
        except (P.Refuse, OSError) as e:
            reading["could_not_look"] = "origin/main checkout: %s" % e
            return
        rows, cfg, pcfg = _range_selected(tree, changed, base, tip, state, rec, root,
                                           keep=prev_new_reds | fresh, reading=reading, say=say)
        alarmed = state.get("alarmed", {})
        # When a red held the pointer, carry forward checks that already passed on prev_tip and are untouched by
        # prev_tip..tip (never carrying alarmed, prev_new_reds, or reds_on_main), so a single red does not re-run
        # ~328 already-green checks on every unrelated commit.
        if moved_tip and prev_tip and prev_green and prev_base == base and prev_tip != tip and \
                P.run(tree, "merge-base", "--is-ancestor", prev_tip, tip, check=False).returncode == 0:
            idiff = P.run(tree, "diff", "--name-only", "--no-renames", "-z", prev_tip, tip, check=False)
            if idiff.returncode == 0:
                inc_changed = sorted(x for x in (idiff.stdout or "").split("\0") if x)
                inc_tree = ({c["test"] for c in P._tree_selected(tree, inc_changed, cfg, (prev_tip, None),
                                                                 committed=True, bypass=False)} if cfg else set())
                inc_pipe = ({c["test"] for c in P.selected_pipeline(tree, inc_changed, pcfg, (prev_tip, None), "HEAD")}
                            if pcfg else set())
                inc_touched = inc_tree | inc_pipe
                carried = {t for t in prev_green if t in rows and t not in inc_touched
                           and t not in alarmed and t not in prev_new_reds and t not in on_main}
                if carried:
                    done |= carried
                    green_at |= carried
                    say("tip_check: carried %d green check(s) from %s (untouched by %s..%s)"
                        % (len(carried), prev_tip[:12], prev_tip[:12], tip[:12]))
        reading["selected"] = len(rows)
        todo = [t for t in rows if t not in done]
        typical = rec.typical_s()
        first = [t for t in todo if t in set(changed or ())]
        retry = set(state.get("deadline_cut", ())) & set(todo)
        timings, pending = [], {}
        blind = set()       # checks that said they could not look (unmeasured_exit.py): never done, never red

        def mark_green(t):
            done.add(t)
            green_at.add(t)
            on_main.pop(t, None)
            (state.get("new_reds") or {}).pop(t, None)
            (state.get("ejected") or {}).pop(t, None)
            reading["green"].append(t)
            if t in state.get("alarmed", {}):
                if not clear(top, t, "%s read green on the tip check at origin/main %s" % (t, tip[:12]), say):
                    state["alarmed"].pop(t, None)

        def run_batch(kept, alone, run_workers):
            fails, unmeasured, batch_tm = {}, set(), []
            for what in ("tree check", "pipeline check"):
                part = [rows[t][1] for t in kept if rows[t][0] == what]
                if not part:
                    continue
                timeout_s = (cfg if what == "tree check" else pcfg).get("timeout_s", P.CHECK_CAP_S)
                reds, um, tm = _run(tree, part, what, timeout_s, None if alone else deadline,
                                    None if alone else (lambda t: rec.median_s(t, typical)), max_workers=run_workers)
                fails.update(reds)
                unmeasured |= um
                batch_tm += tm
            timings.extend(batch_tm)
            ran_now = [t for t in kept if t not in unmeasured]
            # Only checks that started and timed out at the deadline (present in door_timing with rc=None) join
            # deadline_cut; checks deferred before starting never join it (tip_check_drains_a_large_cut_set_in_budget).
            started_cut = {c["test"] for c in batch_tm if c.get("rc") is None} & unmeasured
            blind.update({c["test"] for c in batch_tm if c.get("rc") == UE.UNMEASURED_RC} & unmeasured)
            if alone:
                retry.difference_update(kept)
            else:
                retry.difference_update(ran_now)
                if time.monotonic() >= deadline:
                    retry.update(started_cut)
            state["deadline_cut"] = sorted(retry)
            reading["ran"].extend(ran_now)
            reading["unmeasured"] = sorted(set(reading["unmeasured"]) | unmeasured)
            for t in kept:
                if t in unmeasured:
                    continue
                if t not in fails:
                    mark_green(t)
                    continue
                # tip_check_confirms_every_red_of_a_pass: a red is confirmed alone in the same run, past the budget as the
                # alarm is (a confirmation bound by the deadline declared one new red per run: three reds on one tip took
                # three runs, 2026-12-09 7:49 PM to 8:53 PM PST)
                again, um, tm = _run(tree, [rows[t][1]], rows[t][0], P.CHECK_CAP_S, None, None, max_workers=1)
                timings.extend(tm)
                if t in um:
                    reading["unmeasured"] = sorted(set(reading["unmeasured"]) | {t})
                    if not alone:
                        retry.add(t)
                        state["deadline_cut"] = sorted(retry)
                    continue
                if t not in again:
                    mark_green(t)
                    say("tip_check: FLAKY %s: red with the others, green alone" % t)
                    continue
                out = again[t].replace(tree.rstrip("/") + "/", "")
                done.add(t)
                if t in known or not pointer:
                    on_main[t] = out
                    reading["red_on_main"].append(t)
                    if t not in state.setdefault("alarmed", {}):
                        # tip_check_red_on_main_files_its_fix_ticket: a red already red on main holds no pointer and offers
                        # no revert, but its repair still starts here (selftest_start_check sat red on main from 2026-12-08
                        # 03:37Z with no ticket: nobody noticed). The ticket stays until the check reads green (the clear).
                        try:
                            if ticket_fn(top, t, "red on the tip check at origin/main %s, already red on main: %s"
                                         % (tip[:12], red_text(out)), say=say,
                                         tip=tip):
                                state["alarmed"][t] = fix_item(t)
                        except TicketNotFiled:
                            reading["unrecorded"].append(t)     # the check stays out of state.alarmed: the next run files it
                    continue
                # a new red holds the pointer from here; its alarm waits until the tree is given back and the check has
                # been read at the pointer's own commit (_settle_new_reds)
                state.setdefault("new_reds", {})[t] = out
                revert, touched = revert_offer(tree, base, tip, rows[t][1], changed)
                fails_line = red_text(out)
                pending[t] = {"out": out, "revert": revert, "touched": touched,
                              "why": "red on the tip check at origin/main %s (range %s..%s, inputs %s): %s"
                                     % (tip[:12], (base or "")[:12], tip[:12], ", ".join(touched[:4]), fails_line)}

        ran_alone = False
        if retry:
            # One check that started and was cut by an earlier deadline gets a full attempt alone; the other open
            # checks then fit into the rest of the run's budget (tip_check_drains_a_large_cut_set_in_budget).
            lone = TB.order(retry, rec, first)[:1]
            run_batch(lone, True, 1)
            todo = [t for t in todo if t not in set(lone)]
            ran_alone = True
        left = []
        if todo:
            left_s = max(0.0, deadline - time.monotonic())
            if ran_alone and left_s <= 0.0:
                left = list(todo)
            else:
                workers, wwhy = TB.workers_now()
                run_workers = max(1, min(workers, VERIFIER_MAX_WORKERS))
                say("tip_check: %d s left, fit on %d check(s) at once (%s; verifier cap %d)"
                    % (left_s, run_workers, wwhy, VERIFIER_MAX_WORKERS))
                rem_first = [t for t in todo if t in set(changed or ())]
                kept, left = TB.fit(todo, rec, left_s, first=rem_first, workers=run_workers)
                alone = not kept and not ran_alone
                if alone:
                    ranked = TB.order(todo, rec, rem_first)
                    kept, left = ranked[:1], ranked[1:]
                    run_workers = 1
                if kept:
                    run_batch(kept, alone, run_workers)
        reading["left"] = len(left)
        state["deadline_cut"] = sorted(retry)
        state["done"] = sorted(done)
        state["green_at"] = sorted(green_at)
        if pointer and state.get("new_reds"):
            for t in state["new_reds"]:
                if t in rows and ((state.get("ejected") or {}).get(t) or {}).get("tip") != tip:
                    suspects[t] = _suspects(tree, base, tip, rows[t][1], changed,
                                            touched=(pending.get(t) or {}).get("touched"))
    # the tip lane's tree is given back: a new red is read at the pointer's own commit, then alarmed
    breaks = {}
    new = _settle_new_reds(top, root, state, reading, pending, rows, pointer, tip, say, alarm_fn, ticket_fn, base=base,
                           suspects=suspects, known=known, breaks=breaks, hooks=hooks)
    reading["new_reds"] = new
    _append_record(root, {"at": reading["at"], "tip": tip, "checks": timings, "new_reds": new})
    if all(t in done for t in rows) and not state.get("new_reds"):
        VP.write(tip, root, why="tip check: every selected check of %s..%s green or red on main before"
                 % ((base or "")[:12], tip[:12]))
        reading["moved"] = True
        reading["pointer"] = tip
        state.update(finished=True, green_at=[], base=tip)
        return
    if all(t in done or t in blind for t in rows):
        # a finished pass with a new red, or with checks that could not look: the next run takes the newest tip; the
        # pointer waits for a reading of each (tip_check_holds_the_pointer_on_a_check_that_could_not_look)
        state.update(finished=True)
    held = sorted(t for t in (state.get("new_reds") or {})
                  if ((state.get("ejected") or {}).get(t) or {}).get("tip") != tip)     # an ejected red: its revert
    if pointer and held and (state.get("fallback") or {}).get("key") != [base, held]:      # moves the pointer next
        for t in held:
            if t in rows and t in suspects:
                new_rows[t] = rows[t]
    # tip_check_moves_the_pointer_to_the_commit_before_a_break: the search and the target take the tip lane's tree
    # after the pass has given it back
    if new_rows and len(new_rows) == len(held):
        newest, fixed = _fix_landed_for_fallback(top, state, reading, held, tip, fetch, say, checked=checked_newest)
        if newest:
            state.pop("fallback", None)
            _clear_fixed_reds(top, state, newest, fixed, say)
        else:
            try:
                if _plan_fallback(top, root, state, reading, base, tip, new_rows, suspects, say, found=breaks):
                    if (state.get("fallback") or {}).get("probes", 0) > 0:
                        newest, fixed = _fix_landed_for_fallback(top, state, reading, held, tip, fetch, say,
                                                                 checked=checked_newest)
                        if newest:
                            state.pop("fallback", None)
                            _clear_fixed_reds(top, state, newest, fixed, say)
                            return
                    # _append_record wrote this pass's timings: the fallback needs a fresh observation.
                    fb_fix = {}
                    _fallback(top, root, state, reading, deadline, known, say, first_in_run=False, fetch=fetch,
                              checked=checked_newest, fix_out=fb_fix)
                    if fb_fix.get("newest"):
                        _clear_fixed_reds(top, state, fb_fix["newest"], fb_fix["fixed"], say)
            except (P.Refuse, OSError) as e:
                reading.setdefault("fallback", {})["why"] = "the break could not be searched: %s" % e


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--top", default=None)
    sub.add_parser("show")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(line_buffering=True)
    if a.cmd == "show":
        doc, why = DRR._read_json(os.path.join(P.RM_ROOT, STATE_REL, "reading.json"))
        print(json.dumps(doc, indent=1, sort_keys=True) if doc else "no reading: %s" % why)
        return 0 if doc else 3
    P.install_term_handlers()
    for k in P.SKIP_VARS:       # the door's bypass is the door's: the tip check runs what the door skipped
        os.environ.pop(k, None)
    on, why = TB.setting()
    if not on:
        print("tip_check: the test budgets are off (%s); the tip check still runs and keeps the pointer" % why)
    top = a.top or P.toplevel(HERE)
    try:
        reading = check(top)
    except (P.Refuse, OSError, RuntimeError) as e:
        print("tip_check: COULD NOT LOOK: %s" % e)
        return 3
    if reading["unrecorded"]:
        return 1
    return 3 if reading["could_not_look"] else 0


if __name__ == "__main__":
    sys.exit(main())
