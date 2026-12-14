#!/usr/bin/env python3
"""visit_feed.py - an open in-game visit's testq checks go to the SteveDesktop lane ahead of filler
(RIMMANDRAKE_ROUTE_VISIT_TESTQ_CHECKS_AHEAD_OF_FILLER; page design/specs/2026-11-22-steve-idle-takeable/boundary.md;
tests src/RimMandrake/Utils/selftest_steve_visit_feed.py).

The failure (measured 2026-11-22): the lane ran filler for 5.5 h, and 10.5 h by 03:30Z, while 28 Pyrelands and 6
FlowWorks checks of open in-game visits carried a testq block. Nothing sent them: the filler ranks evidence gaps per
wired mod and never reads a visit.

`step()` runs at the start of every testq tick (testq.cmd_tick, before admission, so its job is admitted in the same
tick). It reads the dispatch tick's `ingame_testq` block (maturation_dispatch.ingame_testq: per in-game mod, the visit,
its opening and `scripts`, the checks it runs whose testq block goes by its own script on a tier, less those with a row
in the visit's folder), and queues ONE checks job on the SteveDesktop lane for the visit that waits: its waiting script
checks of one tier and build (testq/stage6_checks.py runs them on that tier's list, so their rows count in the visit),
requested by BENCH.visit at priority 40 (the filler's is 20), so the next admission takes it and fill_plan reads the lane
busy while it waits. A check is drained by a DONE checks job since the opening whose row for it reads PASS or FAIL.
Nothing is queued when the lane is stopped or paused, a visit job is already pending or running, the mod is held (the
reading's flag, and `testq.py submit`'s own hold refusal), the visit is blocked or its exit is met, or the check's job
waits on the owner's gate. A reading that could not be read sends nothing and says why (state `unmeasured`).

A check whose testq block names only modcheck chains is not sent here: a chain job runs on modcheck's own mod list,
which is no tier's list, so each row it writes into a visit reads COULD NOT LOOK (testq/visit_rows.py; 111 such rows,
2026-12-06..12, design/RimMandrake/could_not_look_census_2026-12-13.md), and testq/schema.py refuses a visit job whose
selector is not `checks`. Those checks are the visit driver's (the reading's `bridge_checks`).

    testq.py visit-feed [--dry]     the same step by hand; --dry says what it would queue
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

BY = "BENCH.visit"
PRIORITY = 40               # above the filler's 20; under a hand commission's 50 (testq.py submit's default priority)
# The dispatch tick writes its reading every 60 s; one older than this is a dead step (the same line as
# ops_watch.MATURATION_READING_MAX_AGE_S), and a check read from it may have run already.
# budget: danger=a check is read from a dead dispatch step, and may have run already; ends no work: the feed says that the
# budget: reading is old
READING_MAX_AGE_S = 1800
# A check whose jobs failed by their own fault (failure_class: BAD REQUEST, the same job is refused again) this many
# times since the visit opened is not sent again: sending it every tick spins the lane (the filler brake's evidence: two
# filler jobs in a row not DONE; 20 h of lane lost 2026-10-25). It is named in the step's `spent` until the visit reopens.
FAILS_TO_STOP = 2
# A run that held the lane and whose outcome is not the check's own (killed, INVALID, no verdict read, or nobody can
# class it) spends nothing (RIMMANDRAKE_SHARE_ONE_FAILURE_CLASSIFIER_EVERY_COUNTER_ROLLED_ITS_OWN): the check waits
# BOUNCE_BACKOFF_S, doubled for each such run, this long at most, and is named in `faults`.
# budget: danger=a check is sent again every tick into the same fault (20 h of lane lost, 2026-10-25); ends no work: the longest
# budget: wait before the check is sent again
FAULT_BACKOFF_MAX_S = 7200
# A run the lane refused before the check ran (REFUSED for a cause in testq.ARCH_BOUNCE - deploy, load, the guard's
# hold - or SYNC, the runner's pull) measured nothing about the check and is not one of those failures: live 2026-11-23,
# four FlowWorks visit jobs refused LOAD on Steve2 (its game was up) spent six checks, and the feed read `quiet` for six
# hours with the checks never run. A check just refused so waits this long before it is sent again, so the feed does not
# resend into the same refusal every tick: longer than the 1-4 min one refusal cycle took on Steve2 that day (done
# records), under the 30 min line of the lane's idle alarm (ops_watch_rules.json steve.idle_with_takeable_min).
LANE_REFUSALS = {"SYNC"}       # with testq.ARCH_BOUNCE
BOUNCE_BACKOFF_S = 600


def _T():
    import testq
    return testq


def _failure_class():
    rf = os.path.join(HERE, "..", "..", "rimflow")
    if rf not in sys.path:
        sys.path.append(rf)
    import failure_class
    return failure_class


def _parse(ts):
    """ISO time -> epoch, or None. A visit's opening carries its offset ('2026-11-22T08:54:05-08:00'); testq's own
    stamps end in Z. schema.parse_ts reads only the Z form, and with it the live visits read as no opening at all."""
    if isinstance(ts, (int, float)) and not isinstance(ts, bool):
        return float(ts)
    import datetime
    try:
        return datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError, OverflowError):
        return None


LIVE_QUEUE = "/mnt/d/ClaudeWork/rimmandrake/testq"     # testq.QHOME's default


def foreign_queue():
    """-> why this queue may not read the live dispatch reading, or None. A queue other than the live one (a selftest's
    temp TESTQ_QUEUE) reads only a dispatch reading named for it (RM_MATURATION_DISPATCH_DIR): selftest_testq.py's tick
    on a temp queue read the live reading and queued a live Pyrelands visit job into its fixture."""
    qh = os.environ.get("TESTQ_QUEUE")
    if qh and os.path.realpath(qh) != os.path.realpath(LIVE_QUEUE) and not os.environ.get("RM_MATURATION_DISPATCH_DIR"):
        return "the queue %s is not the live one and names no dispatch reading (RM_MATURATION_DISPATCH_DIR)" % qh
    return None


def reading(now):
    """-> (the ingame_testq block, None), or (None, why it could not be read)."""
    why = foreign_queue()
    if why:
        return None, why
    rf = os.path.join(HERE, "..", "..", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    try:
        import maturation_dispatch as MD
        p = os.path.join(MD.sdir(), "reading.json")
    except Exception as e:  # noqa: BLE001 - no reading place: could not look
        return None, "the dispatch reading's folder is unknown (%s: %s)" % (type(e).__name__, e)
    rd = _T().read_json(p)
    if not isinstance(rd, dict):
        return None, "the dispatch reading %s is missing or unreadable" % p
    at = rd.get("at")
    at = at if isinstance(at, (int, float)) else _parse(at)
    if at is None or now - at > READING_MAX_AGE_S or at > now + 300:
        return None, "the dispatch reading %s is %s old (the dispatch step is not ticking)" % (
            p, "of unknown age" if at is None else "%d min" % ((now - at) / 60))
    blk = rd.get("ingame_testq")
    if not isinstance(blk, dict):
        return None, "no ingame_testq block in %s (%s)" % (p, rd.get("ingame_testq_error") or "not written")
    return blk, None


_GUARD = []


def guard():
    """-> testq's repeat_guard module, one instance (testq._own_repeat_guard: never rimflow's namesake)."""
    if not _GUARD:
        _GUARD.append(_T()._own_repeat_guard())
    return _GUARD[0]


def unchanged_since(mod, job, memo):
    """-> why the check of JOB waits, when nothing MOD's checks read changed between JOB's source sha and origin/main
    (repeat_guard.relevant(mod, None): the mod's folders and walk and the test harness; its DONE_READS: the companion), else
    None: the filler's rule (repeat_guard.done_hold). Not the mod's version folder: each run writes its rows there, so it
    changed between all 246 reruns of 2026-12-06..12 and held none; without it 95 of them are held. A sha this checkout
    cannot read, or a git error, holds nothing (blind): a hold nobody can explain would be a silent stop."""
    RG = guard()
    since = job.get("source_sha")
    if since not in memo:
        try:
            paths = RG.relevant(mod, None, _T().REPO) + list(RG.DONE_READS)
            memo[since] = RG.changed(since, paths, RG.git)
        except Exception as e:  # noqa: BLE001 - blind: holds nothing
            memo[since] = (None, "%s: %s" % (type(e).__name__, e))
    diff, _ = memo[since]
    if diff is None or diff:
        return None
    return ("its last run %s ended DONE and could not look, and nothing it reads changed since %s; it runs again after a "
            "commit to the mod, the test harness or the companion, or by a submit" % (
                job.get("id"), since))


def runs_per_job():
    """How many script runs one visit job holds (stage6_checks.py runs each once). Guards a lane job that dies late: its
    unread runs are lost, and 94 of 248 asked jobs were killed by a setup fault in 21 days (study, 2026-11-23)."""
    return int(os.environ.get("TESTQ_VISIT_RUNS", "10"))


def waiting_scripts(now, blk, recs, faults=None):
    """-> ({mod: {"opened", "visit", "groups": {(tier, build): [check ids]}}}, spent, backoff) for the checks of open visits
    that go by their own script (the reading's `scripts`). Drained: a DONE checks job since the opening read PASS or FAIL.
    A job that could not look holds its checks back BOUNCE_BACKOFF_S, doubled for each in a row. A DONE job that could not
    look holds its check (named in `spent` with why) until something it reads changes (unchanged_since): 203 of 308 lane
    COULD NOT LOOK rows of 2026-12-06..12 were the same check run again on the same mod_sha, while the filler held such a
    chain since 2026-11-29 (repeat_guard.done_hold). A job refused for its own form (failure_class: it counts)
    FAILS_TO_STOP times spends the check. A check whose pending job waits on the owner's gate is not sent again. An
    opening that cannot be read is named in spent["unread"], never quiet. FAULTS, when given, is filled {mod: {check:
    {word: n}}}: the runs of a waiting check that held the lane and did not count against it (failure_class), the lane's
    own refusals (LANE_REFUSALS) left out."""
    T, FC = _T(), _failure_class()
    out, spent, backoff, unread = {}, {}, {}, {}
    lane = set(getattr(T, "ARCH_BOUNCE", ())) | LANE_REFUSALS
    gated = {}
    for p in T.records("pending"):
        j = T.job_of(p)
        if j.get("owner_gate") and isinstance(j.get("selector"), dict):
            gated.setdefault(j.get("mod"), set()).update(j["selector"].get("checks") or [])
    for mod, e in sorted(blk.items()):
        if not isinstance(e, dict) or e.get("error") or e.get("hold_unreadable") or e.get("held") \
                or e.get("blocked") or e.get("owed") in ("exit met", "exit not met") or not isinstance(e.get("scripts"), dict):
            continue
        t0 = _parse(e.get("opened"))
        if t0 is None and e["scripts"]:
            unread[mod] = "visit opening %r unreadable" % e.get("opened")
        if t0 is None or not e["scripts"]:
            continue
        ends, last, memo, rds = {}, {}, {}, {}
        for rec in recs:
            j, res = T.job_of(rec), rec.get("result") or {}
            sel = j.get("selector") if isinstance(j.get("selector"), dict) else {}
            if j.get("mod") != mod or rec.get("cancelled") or not sel.get("checks"):
                continue
            fin = _parse(rec.get("finished") or res.get("finished"))
            if fin is None or fin < t0:
                continue
            v = {r.get("row"): r.get("verdict") for r in res.get("rows") or [] if isinstance(r, dict)}
            for k in sel["checks"]:
                ok = res.get("outcome") == "DONE" and v.get(k) in ("PASS", "FAIL") and not (
                    (rec.get("ingested") or {}).get("visit") or {}).get("no_look")     # its rows count nothing
                rd = None if ok else FC.of_testq(dict(rec, result=dict(res, rows=[
                    r for r in res.get("rows") or [] if isinstance(r, dict) and r.get("row") == k])))
                if rd is not None and not (res.get("outcome") == "REFUSED" and res.get("cause") in lane):
                    rds.setdefault(k, []).append(rd)
                ends.setdefault(k, []).append((fin, ok, not ok and rd.counts and res.get("outcome") != "DONE"))
                if fin >= last.get(k, (0, None))[0]:      # the latest run: a DONE one that could not look, or not
                    last[k] = (fin, j if res.get("outcome") == "DONE" and v.get(k) not in ("PASS", "FAIL") else None)
        groups = {}
        for k, s in sorted(e["scripts"].items()):
            runs = sorted(ends.get(k, []))
            if any(ok for _, ok, _ in runs):
                continue
            if k in gated.get(mod, ()):        # its job waits on the owner's gate: never sent beside it
                continue
            left = FC.count(rds.get(k, []))[1]
            if left and faults is not None:
                faults.setdefault(mod, {})[k] = left
            why = unchanged_since(mod, last[k][1], memo) if (last.get(k) or (0, None))[1] else None
            if why:
                spent.setdefault(mod, {})[k] = why
                continue
            bad = sum(1 for _, _, own in runs if own)
            if bad >= FAILS_TO_STOP:
                spent.setdefault(mod, {})[k] = bad
                continue
            if runs:
                due = runs[-1][0] + min(FAULT_BACKOFF_MAX_S, BOUNCE_BACKOFF_S * 2 ** min(len(runs) - 1, 20))
                if due > now:
                    backoff.setdefault(mod, {})[k] = int(due - now)
                    continue
            groups.setdefault((s.get("tier"), s.get("build") or "release"), []).append(k)
        if groups:
            out[mod] = {"opened": t0, "visit": e.get("visit"), "groups": groups}
    if unread:
        spent["unread"] = unread
    return out, spent, backoff


def pick_checks(mod, groups, root, n):
    """-> the checks of one job: one tier and build, at most N runs (checks of one run go together)."""
    import stage6_checks as SC
    with open(os.path.join(root, "design", "concepts", mod, "version", "test_table.json"), encoding="utf-8") as f:
        tests = json.load(f).get("tests") or {}
    for tier in sorted(groups):
        keys, out = {}, []
        for k in groups[tier]:
            r, _ = SC.route(mod, k, tests.get(k) or {}, root)
            if r is None or r["tier"] != tier[0] or (r.get("build") or "release") != tier[1] \
                    or (k in tests and SC.not_the_lanes(tests[k], mod=mod, tid=k, root=root)):
                continue            # this checkout's table no longer sends it: never a job refused every tick
            if r["key"] not in keys and len(keys) >= n:
                continue
            keys[r["key"]] = True
            out.append(k)
        if out:
            return out
    return []


def facts_gate(ws, now, root):
    """Take out of WS what the host cannot run at its kept facts (host_facts.py) -> {mod: {check: why}}. Each why says
    `absent` (looked, not there) or `could not look` (stale facts, or a part that was not read)."""
    import host_facts as HF
    out, kept, asked = {}, HF.read(_T().q("host_facts.json"), now), {}

    def why(mod, tier):
        if (mod, tier) not in asked:
            try:
                asked[mod, tier] = HF.unmet(mod, tier, kept, HF.need_of(mod, tier, root))
            except Exception as e:  # noqa: BLE001 - the need itself could not be read
                asked[mod, tier] = "could not look: what it needs cannot be read (%s: %s)" % (type(e).__name__, e)
        return asked[mod, tier]
    for mod in list(ws):
        for key in list(ws[mod]["groups"]):
            no = why(mod, key[0])
            if no:
                out.setdefault(mod, {}).update({k: no for k in ws[mod]["groups"].pop(key)})
        if not ws[mod]["groups"]:
            del ws[mod]
    return out


def _order(w, recs):
    """The earliest-opened visit first; after that, the mod whose last visit job was submitted longest ago."""
    T = _T()
    last = {}
    for st in ("done", "cancelled"):
        for rec in (recs if st == "done" and recs is not None else T.records(st)):
            j = T.job_of(rec)
            if j.get("requested_by") == BY and j.get("mod") in w:
                last[j["mod"]] = max(last.get(j["mod"], 0), _parse(j.get("submitted")) or 0)
    return sorted(w, key=lambda m: (last.get(m, 0), w[m]["opened"], m))


def in_flight(T):
    """-> (the visit job that makes the feed busy, or None; the mods whose visit job is in flight). Busy while a visit job
    is pending, or while as many run as there are live Steve games (T.steve_lanes(): Steve2 too when switched on); a
    free second game takes a visit job of another mod (design/specs/2026-11-23-steve-two-games-lane/boundary.md)."""
    pend = [j for j in T.records("pending") if j.get("requested_by") == BY]
    run = [T.job_of(r) for r in T.records("running") if T.job_of(r).get("requested_by") == BY]
    lanes = T.steve_lanes() if hasattr(T, "steve_lanes") else [T.STEVE]
    busy = pend[0] if pend else (run[0] if len(run) >= len(lanes) else None)
    return busy, sorted({j.get("mod") for j in run})


def step(now=None, dry=False):
    """One tick's feed step -> a record: state `queued` (job), `busy`, `stopped`, `quiet` (nothing waits), `backoff`
    (what waits was refused by the lane, or could not look, just now), `refused` (every waiting mod refused at submit,
    each named) or `unmeasured` (why)."""
    T = _T()
    now = time.time() if now is None else now
    T.ensure_dirs()
    if os.path.exists(T.q("fill.stop")):
        return {"state": "stopped", "why": "%s exists" % T.q("fill.stop")}
    if T.paused():
        return {"state": "stopped", "why": "the lane is paused"}
    busy, inflight = in_flight(T)
    if busy:
        return {"state": "busy", "job": busy.get("id"), "mod": busy.get("mod")}
    blk, why = reading(now)
    if blk is None:
        return {"state": "unmeasured", "why": why}
    recs, faults = T.records("done"), {}
    ws, spent, backoff = waiting_scripts(now, blk, recs, faults)
    lacking = facts_gate(ws, now, T.REPO)
    if lacking and not ws:
        blind = any(x.startswith("could not look") for v in lacking.values() for x in v.values())
        T.log("visit feed: the host facts hold %s" % json.dumps(lacking)[:400])
        return {"state": "unmeasured" if blind else "refused", "why": "the host facts hold every waiting check",
                "facts": lacking, "refused": {} if blind else {m: "; ".join(sorted(set(v.values()))) for m, v in lacking.items()},
                "spent": spent, "backoff": backoff, "faults": faults}
    if not ws:
        if spent.get("unread"):
            return {"state": "unmeasured", "why": "nothing readable waits, but not read: %s" % spent["unread"]}
        if backoff:     # {mod: {check: seconds left}}: refused by the lane, or could not look, just now; never `quiet`
            return {"state": "backoff", "backoff": backoff, "spent": spent, "faults": faults}
        return {"state": "quiet", "spent": spent}
    out = _send(T, ws, inflight, recs, dry, spent, backoff, faults)
    return dict(out, facts=lacking) if lacking else out


def _send(T, ws, inflight, recs, dry, spent, backoff, faults):
    """Queue one job of what waits -> the step's record."""
    r = subprocess.run(["git", "-C", T.REPO, "rev-parse", "--short", "origin/main"], capture_output=True, text=True,
                       timeout=60)
    if r.returncode != 0:
        return {"state": "unmeasured", "why": "no origin/main in %s: %s" % (T.REPO, r.stderr.strip()[-200:])}
    sha = r.stdout.strip()
    refused, passed = {}, []
    for mod in _order(ws, recs):
        if mod in inflight:     # its job runs on the other game: never a second job for one mod
            passed.append(mod)
            continue
        got = _send_scripts(T, mod, ws[mod], sha, dry, refused)
        if got:
            return dict(got, spent=spent, backoff=backoff, faults=faults,
                        waiting={m: sum(len(v) for v in e["groups"].values()) for m, e in ws.items()})
    if not refused:             # what waits belongs to mods whose job runs now: busy, never "refused" with no refusal
        return {"state": "busy", "mod": ",".join(passed), "why": "each waiting mod's visit job runs now", "spent": spent}
    T.log("visit feed: every waiting mod refused: %s" % json.dumps(refused)[:400])
    return {"state": "refused", "refused": refused, "spent": spent}


def _send_scripts(T, mod, e, sha, dry, refused):
    """Queue ONE checks job of MOD -> the step's record, or None (REFUSED carries why)."""
    try:
        ids = pick_checks(mod, e["groups"], T.REPO, runs_per_job())
    except (OSError, ValueError) as x:
        refused[mod] = "the test table cannot be read: %s" % x
        return None
    if not ids:
        return None
    if dry:
        return {"state": "would_queue", "mod": mod, "checks": ids, "visit": e["visit"]}
    rc, text = _submit(T, mod, ids, sha, e)
    if rc != 0:
        refused[mod] = text.strip()[-300:]
        return None
    try:
        job = json.loads(text.strip().splitlines()[-1]).get("job")
    except (ValueError, IndexError, AttributeError):
        job = None
    T.log("visit feed: %s visit %s checks %s -> %s" % (mod, e["visit"], ",".join(ids), job))
    return {"state": "queued", "job": job, "mod": mod, "checks": ids, "visit": e["visit"]}


def _submit(T, mod, checks, sha, e):
    """testq.py submit for MOD's waiting CHECKS -> (exit code, its printed text)."""
    import contextlib
    import io
    sub = argparse.Namespace(
        mod=mod, chains=None, checks=",".join(checks),
        visit=e["visit"], proof_build=None, rows=None, item=None, full=False, purpose="commission", by=BY, sha=sha,
        for_item=None, profile=None, proofs=None, priority=PRIORITY, not_before=None, supersedes=None,
        owner_gate=None, lane="stevedesktop", gate=None, deploy=None, timeout=21600, no_canary=False,  # budget: danger=a hung run holds one game of the lane with no end; longest=2554s of 430 runs with this bound (testq done records, phase_s, 14 days to 2026-11-24); stays=a worker at an older commit refuses a job over 21600 s before it syncs; raise it when every lane's worker runs schema.py of 2026-11-24
        no_validity=False, situational=False, no_sha_check=False, row_item=[],
        retest_why="in-game visit %s of %s (opened %s) owes these checks; sent by the visit feed "
                   "(RIMMANDRAKE_ROUTE_VISIT_TESTQ_CHECKS_AHEAD_OF_FILLER)" % (
                       e["visit"], mod, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(e["opened"]))))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = T.cmd_submit(sub)
    return rc, buf.getvalue()


def cmd_visit_feed(a):
    out = step(dry=a.dry)
    print(json.dumps(out, sort_keys=True))
    return 0 if out.get("state") != "unmeasured" else 2
