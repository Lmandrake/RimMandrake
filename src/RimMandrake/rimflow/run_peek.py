#!/usr/bin/env python3
"""run_peek.py: what each live mod run spends its time on; a run with over an hour on one check is paused, and the
Conductor decides.

Item RIMMANDRAKE_PEEK_AT_LIVE_MOD_RUNS_HE_SAID_IT_IS_THE_CONDUCTORS_JOB. The owner, 2026-11-24: "If they're spending a lot
of time on one or two tests, PLEASE let's ask if it's even sensible to try that, if it needs to be deferred, re-examined,
replaced with a simpler test, or needs to be raised with me". Page: design/specs/2026-11-25-run-peek/boundary.md; tests:
selftest_run_peek.py. No model, no tokens.

    run_peek.py show [--json]     every live mod run: its checks by time, its last PROGRESS note, its last message
    run_peek.py live              exit 0 the applied tick wrote a fresh peek; 1 it did not; 2 could not look
    run_peek.py paused            the pauses of this machine's tick and their decisions
    run_peek.py decide <unit>:<check> go-on|defer|cheaper-test|end --why "..." [--per-ruling ID] [--owner-said "..."]

The applied tick (maturation_dispatch._tick) calls observe(): a run with LONG_S on one check gets ONE `LONG ON ONE
CHECK:` line in the Conductor log and one Needs Conductor line, once per run and check, and in the same pass the run is
PAUSED: a stop order at an easy spot (control.stop, the function of `pipe stop --at-easy-spot`) and a standing hold on
its item (`item:<ID>`), so no launcher starts its work again until `decide` (line
RIMMANDRAKE_LONG_ON_ONE_CHECK_PAUSES_THE_RUN_AT_AN; on 2026-12-16 an alarm that only asked let a run go on 3 more
hours). A check's time stops at its row (early_rows.jsonl or a visit's rows.jsonl in the run's clone); a run with no
check running reads `WAITS <n> min after <check>`, never long. It launches nothing itself and writes no rimflow note.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import game_names  # noqa: E402

ITEM = "RIMMANDRAKE_PEEK_AT_LIVE_MOD_RUNS_HE_SAID_IT_IS_THE_CONDUCTORS_JOB"
LINE = "RIMMANDRAKE_LONG_ON_ONE_CHECK_PAUSES_THE_RUN_AT_AN"     # the per_ruling of the pause's control acts
# The page's LIMITS name each number's reason and measurement.
# LONG_S: the point at which a run pauses for the Conductor's decision (the item: "a program that names a run with over
# an hour on one check"); it ends no work: the run stops at an easy spot and goes on at the decision.
# danger=a run spends hours on one check that a cheaper test could decide, and nobody decides; evidence=2026-12-16 4:14 PM
# PST, 3 more hours on sc_band_takes_heat_and_light after the alarm, until the owner ordered the run shut down;
# 2026-12-11, sc_burn_line_walks run 7 times at about 40 min while an offline model decided it in under 2 min; 4 runs
# past it in the 3 days to 2026-11-25, the largest sc_barrage_perf at 349 min (the page's LIMITS)
LONG_S = 3600
LAPSE_CALLS = 10    # calls with no check named before the focus clears (the page: 79 min against 30 min, measured)
# budget: danger=a tick that no longer calls the peek still reads as live; ends no work: the age bound of a reading,
# budget: 15 ticks; longest=60s (rm-maturation-dispatch.timer OnUnitActiveSec)
FRESH_S = 900       # the tick runs each 60 s; an older peek block means the tick does not run it
CLAIM = re.compile(r"cli\.py\s+(claim|start)\s")
PROGRESS = re.compile(r"PROGRESS:(?:[^\"\\]|\\[^\"])*")   # in the call's JSON text: up to the note's closing quote
HEAD = "LONG ON ONE CHECK"
PAUSE_RULE = ("LONG ON ONE CHECK: a run paused at an hour on one check waits for the Conductor's decision "
              "(run_peek.py decide); nothing lifts it by itself")
DECISIONS = ("go-on", "defer", "cheaper-test", "end")
# what each decision orders the run that carries the work on (a live run as a warn order; a continuation's first lines)
ORDER = {
    "go-on": "GO ON: carry on with %(check)s as before. Another hour on it pauses you again.",
    "defer": "DEFER %(check)s: do not run it again in this run. Write a note on your item that %(check)s is deferred and "
             "why (the reason below), then carry on with the rest of your work.",
    "cheaper-test": "A CHEAPER TEST for %(check)s: do not run %(check)s as it stands again. Write the cheaper test that "
                    "decides the same bar and run that instead; if no cheaper test can decide it, write why in the "
                    "check's `cheaper_why` in the test table and say so on your item.",
    "end": "END: this work ends here; no run carries it on. Do not start %(check)s again.",
}


class CouldNotLook(Exception):
    """A fact could not be read; its text is the cause."""


def ep(s):
    """ISO time -> epoch. ValueError when it is not one."""
    d = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).timestamp()


def pst(t):
    return time.strftime("%Y-%m-%d %-I:%M %p %Z", time.localtime(t))


# ---- the facts ---------------------------------------------------------------------------------------------------

def check_ids(clone, mod, repo=REPO):
    """-> the check ids of the mod's test table, from the run's clone, else this repo. CouldNotLook when neither reads."""
    import monitor_read as MR
    why = []
    for root in [r for r in (clone, repo) if r]:
        p = os.path.join(root, "design", "concepts", mod, "version", "test_table.json")
        if not os.path.isfile(p):
            why.append("%s: absent" % p)
            continue
        ans = MR.read_json(p, retries=1, missing="could_not_look", expect=dict)
        if not ans.ok:
            why.append("%s: %s" % (p, ans))
            continue
        tests = ans.value.get("tests")
        if isinstance(tests, dict) and tests:
            return set(tests)
        why.append("%s: no tests" % p)
    raise CouldNotLook("no test table of %s: %s" % (mod, "; ".join(why) or "no clone"))


def _scan_transcript(path):
    """-> ([(epoch, input text)] of the run's own tool calls, oldest first, undated count, last assistant text or '').
    CouldNotLook when the file cannot be read. Reads one line at a time so the transcript is never held whole."""
    import monitor_read as MR

    def _scan():                            # line by line: a transcript held whole peaked at 443 MB for 49 MB
        out, undated, last_msg = [], 0, ""
        with open(path, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                has_use = '"tool_use"' in ln
                has_txt = '"text"' in ln and '"assistant"' in ln
                if not has_use and not has_txt:
                    continue
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if not isinstance(r, dict) or r.get("type") != "assistant" or r.get("isSidechain"):
                    continue
                content = (r.get("message") or {}).get("content")
                if not isinstance(content, list):
                    continue
                if has_use:
                    uses = [c for c in content if isinstance(c, dict) and c.get("type") == "tool_use"]
                    if uses:
                        try:
                            t = ep(r.get("timestamp"))
                        except ValueError:
                            undated += len(uses)
                        else:
                            out += [(t, json.dumps(c.get("input"), ensure_ascii=False)) for c in uses]
                if has_txt:
                    parts = [c["text"] for c in content
                             if isinstance(c, dict) and c.get("type") == "text" and c.get("text")]
                    if parts:
                        last_msg = "\n".join(parts)
        return MR.value((out, undated, last_msg))
    ans = MR.read_with_retry(_scan, retries=1, label=str(path))
    if not ans.ok:
        raise CouldNotLook("transcript: %s" % ans)
    out, undated, last_msg = ans.value
    out.sort(key=lambda x: x[0])
    return out, undated, last_msg


def calls(path):
    """-> ([(epoch, input text)] of the run's own tool calls, oldest first, the count of calls with no readable time).
    CouldNotLook when the file cannot be read."""
    out, undated, _ = _scan_transcript(path)
    return out, undated


def row_ends(clone, mod, unit, since):
    """-> ({check: [epoch of each of this run's rows, sorted]}, blind cause or None). The page's §How time is put on a
    check: a row of `design/concepts/<mod>/version/in_game/early_rows.jsonl` or `in_game/visit_<n>/rows.jsonl` in the
    run's clone, stamped at or after `since` (the run's launch), whose `unit` is the run's when it names one. A missing
    file holds no rows; an unreadable one is the cause, and the rows that were read still count."""
    import monitor_read as MR
    if not clone or not mod:
        return {}, None
    base = os.path.join(clone, "design", "concepts", mod, "version", "in_game")
    paths = [os.path.join(base, "early_rows.jsonl")]
    try:
        paths += sorted(os.path.join(base, d, "rows.jsonl") for d in os.listdir(base) if re.match(r"visit_\d+$", d))
    except FileNotFoundError:
        return {}, None
    except OSError as e:
        return {}, "%s: %s" % (base, e)
    ends, why = {}, []
    for p in paths:
        ans = MR.read_text(p, retries=1, missing="empty", encoding="utf-8", errors="replace")
        if ans.kind == "empty":
            continue
        if not ans.ok:
            why.append("%s: %s" % (p, ans))
            continue
        for ln in ans.value.splitlines():
            try:
                r = json.loads(ln)
                t = ep(r.get("at"))
            except (ValueError, TypeError, AttributeError):
                continue                    # a line with no readable row or time ends nothing
            if not isinstance(r.get("test"), str) or t < (since or 0) or (r.get("unit") and r.get("unit") != unit):
                continue
            ends.setdefault(r["test"], []).append(t)
    for v in ends.values():
        v.sort()
    return ends, ("; ".join(why) or None)


def dwell(evs, ids, end, lapse=LAPSE_CALLS, ends=None, out=None):
    """-> ({check: seconds}, the focus at the end as a sorted list). The page's §How time is put on a check. Pure.
    ends: {check: [row epochs]}; a check in focus stops at its first row at or after the call that last named it.
    out: a dict that gets "stopped": {"check", "at", "by": row|lapse|bookkeeping} of the last check whose time stopped."""
    if not ids:
        return {}, []
    ends = ends or {}
    pat = re.compile(r"(?<![A-Za-z0-9_])(%s)(?![A-Za-z0-9_])" % "|".join(
        sorted(map(re.escape, ids), key=len, reverse=True)))
    tot, focus, quiet, named, stopped = {}, frozenset(), 0, {}, None

    def later(cur, ks, at, by):
        """-> the later of the stop so far and the stop of checks `ks` at `at`."""
        k = min(ks, default=None)
        return {"check": k, "at": at, "by": by} if k is not None and (cur is None or at >= cur["at"]) else cur
    for i, (t, text) in enumerate(evs):
        hits = set(pat.findall(text))
        if CLAIM.search(text) or len(hits) > 2:
            stopped = later(stopped, focus, t, "bookkeeping")
            focus, quiet = frozenset(), 0
        elif hits:
            focus, quiet = frozenset(hits), 0
            for k in hits:
                named[k] = t
        else:
            quiet += 1
            if quiet >= lapse:
                stopped = later(stopped, focus, t, "lapse")
                focus = frozenset()
        nxt = evs[i + 1][0] if i + 1 < len(evs) else end
        still = set()
        for k in focus:
            row = next((e for e in ends.get(k) or () if e >= named.get(k, t)), None)
            upto = nxt if row is None else min(nxt, row)
            tot[k] = tot.get(k, 0.0) + max(0.0, upto - t)
            if row is not None and row <= nxt:
                stopped = later(stopped, [k], row, "row")
            else:
                still.add(k)
        focus = frozenset(still)
    if out is not None:
        out["stopped"] = stopped
    return tot, sorted(focus)


def last_progress(evs):
    """-> the text of the newest PROGRESS: note among the calls, or None."""
    for _, text in reversed(evs):
        m = list(PROGRESS.finditer(text))
        if m:
            try:
                return json.loads('"%s"' % m[-1].group(0))
            except ValueError:
                return m[-1].group(0)
    return None


# ---- one run -----------------------------------------------------------------------------------------------------

def peek_run(rec, now, projects=None, repo=REPO, mod=None):
    """-> one row: {unit, mod, item, at, checks: [[id, s], ...] longest first, long: [ids], focus, progress, message}, or
    {"blind": cause} in it."""
    import run_alive as RA
    import run_host
    import socket
    row = {"unit": rec.get("unit"), "mod": mod or RA.mod_of(rec), "item": rec.get("item"), "at": rec.get("at")}
    door = run_host.door(rec.get("host"))
    if door and run_host._norm(rec.get("host")) != socket.gethostname().strip().lower():
        row["blind"] = "could not look: it runs on %s; its transcript is there" % game_names.show_machine(rec.get("host"))
        return row
    try:
        ids = check_ids(rec.get("clone"), row["mod"], repo)
        path = RA.transcript(rec, projects)
        evs, undated, last_msg = _scan_transcript(path)
        evs = [e for e in evs if e[0] >= (rec.get("at") or 0)]   # a resumed session's older calls are not this run's
    except (CouldNotLook, RA.CouldNotLook) as e:
        row["blind"] = "could not look: %s" % e
        return row
    ends, rows_blind = row_ends(rec.get("clone"), row["mod"], rec.get("unit"), rec.get("at"))
    if rows_blind:
        row["rows_blind"] = rows_blind      # those rows end no check; said, never read as "no row"
    info = {}
    tot, focus = dwell(evs, ids, now, ends=ends, out=info)
    row["checks"] = [[k, round(v)] for k, v in sorted(tot.items(), key=lambda kv: (-kv[1], kv[0]))]
    row["long"] = [k for k, v in row["checks"] if v >= LONG_S]
    row["focus"] = focus
    st = info.get("stopped")
    if not focus and st:
        row["waits"] = {"after": st["check"], "by": st["by"], "since": st["at"], "min": int(max(0, now - st["at"]) // 60)}
    row["calls"] = len(evs)
    if undated:
        row["undated_calls"] = undated      # counted in no check's time; said, never dropped
    row["progress"] = last_progress(evs)
    row["message"] = RA._flat(last_msg)
    return row


def live_mod_runs(root=None, records=None):
    import detached_helper as DH
    import run_alive as RA
    recs = (records or DH.all_records)(root)
    return [r for r in recs if r.get("status") in ("launching", "running") and RA.mod_of(r)]


def peek(now=None, root=None, records=None, projects=None, repo=REPO, units=None):
    """-> rows for every live mod run, or for `units` ({unit: mod}, the tick's own placement of its live runs). One run's
    surprise never stops the others."""
    import detached_helper as DH
    now = now or time.time()
    if units is None:
        recs = [(r, None) for r in live_mod_runs(root, records)]
    else:
        recs = []
        for u, mod in sorted(units.items()):
            try:
                rec = DH.read_record(u, root)
            except Exception as e:  # noqa: BLE001
                rec, why = None, "%s: %s" % (type(e).__name__, e)
            else:
                why = "no run record of it could be read"
            recs.append((rec, mod) if rec else ({"unit": u, "blind": "could not look: " + why}, mod))
    rows = []
    for rec, mod in recs:
        if rec.get("blind"):
            rows.append({"unit": rec["unit"], "mod": mod, "blind": rec["blind"]})
            continue
        try:
            rows.append(peek_run(rec, now, projects, repo, mod))
        except Exception as e:  # noqa: BLE001
            rows.append({"unit": rec.get("unit"), "mod": mod, "item": rec.get("item"),
                         "blind": "could not look: %s: %s" % (type(e).__name__, e)})
    return rows


def tick_units(facts):
    """-> {unit: mod} of the live runs that the tick placed on each mod (facts[mod]['live_units']; an UNMEASURED list
    places none)."""
    out = {}
    for mod, f in (facts or {}).items():
        lu = (f or {}).get("live_units") if isinstance(f, dict) else None
        for u in lu if isinstance(lu, list) else []:
            out.setdefault(u, mod)
    return out


# ---- the tick's pass ---------------------------------------------------------------------------------------------

def seen_path(tick_dir=None):
    """The (run, check) pairs already asked, beside the tick's own reading (a test tick's folder is its own)."""
    if tick_dir is None:
        import maturation_dispatch as MD
        tick_dir = MD.sdir()
    return os.path.join(tick_dir, "run_peek_seen.json")   # a flat file: the tick's folder holds files only


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=0)
    os.replace(tmp, path)


def paused_path(tick_dir=None):
    """The pauses and their decisions, beside the seen pairs: {"<unit>:<check>": {unit, item, mod, check, secs, state,
    ...}}; state paused | pause_failed | one of DECISIONS."""
    return os.path.join(os.path.dirname(seen_path(tick_dir)), "run_peek_paused.json")


def read_paused(tick_dir=None):
    """-> the pauses ({} when none was written). Raises CouldNotLook when the file is there and unreadable."""
    try:
        with open(paused_path(tick_dir), encoding="utf-8") as fh:
            got = json.load(fh)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise CouldNotLook("the pauses %s: %s" % (paused_path(tick_dir), e))
    return got if isinstance(got, dict) else {}


def decide_cmd(alarm):
    return ("python3 src/RimMandrake/rimflow/run_peek.py decide %s go-on|defer|cheaper-test|end --why \"...\""
            % alarm)


def pause(row, check, secs, now, p=None, done=None):
    """The alarm's pause of one run: a stop order at an easy spot (control.stop, `pipe stop --at-easy-spot`'s function)
    and a standing hold on its item. `done`: the pause record so far; a part already written is not written again.
    -> the pause record {unit, item, mod, check, secs, at, state: paused | pause_failed, stop_act, hold_act, said}."""
    import control as C
    alarm = "%s:%s" % (row["unit"], check)
    out = dict(done or {}, unit=row["unit"], item=row.get("item"), mod=row.get("mod"), check=check,
               secs=max(int(secs), int((done or {}).get("secs") or 0)), at=(done or {}).get("at") or now)
    why = "%s: %d min on check %s; paused until the Conductor decides: %s" % (HEAD, secs // 60, check, decide_cmd(alarm))
    causes = []
    if not out.get("stop_act"):
        try:
            r = C.stop("unit:" + row["unit"], "at_easy_spot", why, per_ruling=LINE, p=p, now=now)
            units = r.get("units") or []
            if r.get("act") and all(u.get("ok") for u in units):
                out["stop_act"] = r["act"]["id"]
                out["stop_said"] = "; ".join(u.get("said") or "" for u in units) or "no live run of it: none to order"
            else:
                causes.append("no stop order: %s" % ("; ".join(u.get("said") or "" for u in units) if r.get("act") else
                                                     "this machine's control store holds no run of %s" % row["unit"]))
        except Exception as e:  # noqa: BLE001  said on the line; the next tick tries again
            causes.append("the stop order failed: %s: %s" % (type(e).__name__, e))
    if not out.get("hold_act") and not out.get("no_item"):
        if not row.get("item"):
            out["no_item"] = "its run record names no item: no hold"
        else:
            try:
                r = C.switch("item:" + row["item"], True, why, per_ruling=LINE, p=p, now=now,
                             extra={"standing": {"rule": PAUSE_RULE}, "long_check": {"unit": row["unit"],
                                                                                    "check": check}})
                out["hold_act"] = (r.get("act") or {}).get("id") or "standing"
            except Exception as e:  # noqa: BLE001
                causes.append("the hold on item:%s failed: %s: %s" % (row["item"], type(e).__name__, e))
    import socket
    out["host"] = socket.gethostname()     # decide reads this machine's pause file: it runs here
    ok = out.get("stop_act") and (out.get("hold_act") or out.get("no_item"))
    out["state"] = "paused" if ok else "pause_failed"
    out["said"] = "; ".join(causes) if causes else out.get("no_item") or ""
    return out


def pause_text(pz):
    alarm = "%s:%s" % (pz["unit"], pz["check"])
    where = " on %s" % game_names.show_machine(pz["host"]) if pz.get("host") else ""
    if pz.get("state") == "paused":
        return ("PAUSED: the run has a stop order at an easy spot (act %s) and %s; no launcher starts this work again "
                "until you decide%s: `%s`" % (pz.get("stop_act"), "its item %s is held (act %s)" % (
                    pz["item"], pz.get("hold_act")) if not pz.get("no_item") else pz["no_item"], where,
                                               decide_cmd(alarm)))
    return ("NOT PAUSED (%s): the tick tries the pause again each minute. Decide%s with `%s`" % (
        pz.get("said") or "cause not read", where, decide_cmd(alarm)))


def ask_line(row, check, secs, pz=None):
    return ("%s: %s (%s, item %s) has spent %d min on check %s. Its last PROGRESS: %s. Its last message: %s. Ask: is "
            "the test sensible? Defer it, re-examine it, replace it with a cheaper test (cheaper_why), or raise it with "
            "him. `python3 src/RimMandrake/rimflow/run_peek.py show`%s" % (
                HEAD, row["unit"], row.get("mod"), row.get("item"), secs // 60, check,
                row.get("progress") or "none (looked)",
                '"%s"' % row["message"] if row.get("message") else ("none (looked)" if row.get("message") == ""
                                                                    else "could not look"),
                (" " + pause_text(pz)) if pz else ""))


def observe(now, rd, fx=None, tick_dir=None, facts=None):
    """The applied tick's pass over the live runs it placed on its mods. -> rd with rd['peek']; each new (run, check)
    past LONG_S gets its Conductor line once and is paused (pause); a pause that failed is tried again each tick. After
    a decision other than end, the same run and check alarm again once LONG_S more is spent on it."""
    import detached_helper as DH
    fx = fx or {}
    sp = fx.get("seen") or seen_path(tick_dir)
    units = tick_units(facts)
    rows = fx["peek"](now, units) if "peek" in fx else peek(now, units=units)
    try:
        with open(sp, encoding="utf-8") as fh:
            seen = set(json.load(fh))
    except FileNotFoundError:
        seen = set()
    pp = os.path.join(os.path.dirname(sp), os.path.basename(paused_path(tick_dir)))
    try:
        with open(pp, encoding="utf-8") as fh:
            paused = json.load(fh)
    except FileNotFoundError:
        paused = {}
    told = []
    for row in rows:
        for check in row.get("long") or []:
            key = "%s|%s" % (row["unit"], check)
            alarm = "%s:%s" % (row["unit"], check)
            secs = dict((k, v) for k, v in row["checks"]).get(check, 0)
            pz = paused.get(alarm)
            if key in seen:
                if pz and pz.get("state") == "pause_failed":
                    paused[alarm] = pause(row, check, secs, now, fx.get("store"), pz)
                continue
            if pz and pz.get("state") in DECISIONS and secs < int(pz.get("rearm_secs") or 0):
                continue        # decided: the next alarm comes after LONG_S more on it
            if not pz or pz.get("state") not in ("paused", "pause_failed"):
                pz = None       # a new alarm (or one after a decision): a new pause
            pz = paused[alarm] = pause(row, check, secs, now, fx.get("store"), pz)
            line = ask_line(row, check, secs, pz)
            import handoff_record as HR
            rec, _ = HR.shadow_write({"writer": "maturation_dispatch", "ticket": row.get("item") or "none",
                                      "about": "run:" + (row.get("unit") or "run_peek"),
                                      "kind": "a run long on one check", "outcome": "alarm", "reason": "-",
                                      "evidence": "run:" + (row.get("unit") or "run_peek"), "text": line}, now=now)
            try:
                if HR.old_line_owed(rec):     # a live writer whose record a program takes writes no line (§7 step 3)
                    (fx.get("log") or (lambda text: DH.conductor_line(text[len(HEAD) + 2:], now, head=HEAD)))(line)
                said = "logged"
            except Exception as e:  # noqa: BLE001  an unwritten log line is tried again at the next tick
                said = "conductor log failed: %s" % e
            if said == "logged":
                seen.add(key)
            rd.setdefault("needs_conductor", []).append(line)
            told.append({"unit": row["unit"], "check": check, "min": secs // 60, "log": said, "paused": pz["state"]})
    _write(sp, sorted(seen))
    _write(pp, paused)
    rd["peek"] = {"at": now, "runs": len(rows), "told": told,
                  "checks": {r["unit"]: (r.get("checks") or [])[:3] for r in rows if not r.get("blind")},
                  "long": {r["unit"]: r["long"] for r in rows if r.get("long")},
                  "waits": {r["unit"]: r["waits"] for r in rows if r.get("waits")},
                  "blind": {r["unit"]: r["blind"] for r in rows if r.get("blind")}}
    return rd


def order_text(dec):
    """-> the decision's order to the run that carries the work on (a live run's warn order, a continuation's lead)."""
    return ("THE CONDUCTOR'S DECISION on the alarm %s (run_peek.py decide, %s): check %s had %d min when the alarm paused "
            "the run. %s Reason: %s" % (HEAD, pst(dec["at"]), dec["check"], int(dec.get("secs") or 0) // 60,
                                         ORDER[dec["decision"]] % {"check": dec["check"]}, dec["why"]))


def _kick_waiting():
    import left_open_continue as LOC     # the account plan's timed pass calls the same step
    return LOC.kick_waiting()


def decide(alarm, decision, why, tick_dir=None, root=None, p=None, kicker=None, now=None, owner_said=None,
           per_ruling=None):
    """The Conductor's decision on one paused alarm (the page's each-decision-does-what-it-says). -> {ok, said: [...]}.
    go-on, defer, cheaper-test: the run's unobeyed stop order is withdrawn, the decision is put on its run record (the
    continuation's first lines, left_open_continue.decision_lead) and, for defer and cheaper-test, sent to a live run as
    a warn order; the hold lifts and the waiting continuation is kicked. end: the run is voided by hand (no stop carries
    it on), its waiting continuation is dropped, and the hold lifts. Every act is in the control store, and one
    Conductor record (conductor_record.add) says the decision."""
    import control as C
    import detached_helper as DH
    now = time.time() if now is None else now
    if decision not in DECISIONS:
        return {"ok": False, "said": ["no decision %r (%s)" % (decision, ", ".join(DECISIONS))]}
    if not (why or "").strip():
        return {"ok": False, "said": ["a decision carries --why"]}
    try:
        paused = read_paused(tick_dir)
    except CouldNotLook as e:
        return {"ok": False, "said": ["COULD NOT LOOK: %s" % e]}
    pz = paused.get(alarm)
    if not pz:
        return {"ok": False, "said": ["no pause of %s is recorded in %s; its pauses: %s" % (
            alarm, paused_path(tick_dir), ", ".join("%s (%s)" % (k, v.get("state")) for k, v in sorted(paused.items()))
            or "none")]}
    unit, check, item = pz["unit"], pz["check"], pz.get("item")
    act_why = "%s %s: %s" % (decision, alarm, why.strip())
    kw = {"owner_said": owner_said, "per_ruling": per_ruling or LINE, "p": p, "now": now}
    dec = {"decision": decision, "alarm": alarm, "check": check, "secs": pz.get("secs"), "why": why.strip(), "at": now}
    said, ok = [], True
    rec = DH.read_record(unit, root)
    if isinstance(rec, dict):
        rec["long_check_decision"] = dec
        if decision == "end" and rec.get("continue_waits"):
            rec["continue_skipped"] = {"at": now, "why": "the Conductor decided end on %s" % alarm}
            rec.pop("continue_waits")
            said.append("its waiting continuation is dropped")
        DH.write_record(rec, root)
        said.append("the decision is on its run record")
    else:
        said.append("no run record of %s could be read: no continuation carries the decision" % unit)
    try:
        if decision == "end":
            v = C.void(unit, act_why, mod=pz.get("mod"), **kw)
            said.append("the run is void (act %s): no stop carries it on" % v["act"]["id"])
            said.append(C.void_books(unit, v.get("mod"), act_why, owner_said, v["act"]["id"], p,
                                     per_ruling=kw["per_ruling"]).lstrip("; ") or "dispatch books: not this store's")
        else:
            w = C.switch("unit:" + unit, False, act_why, **kw)
            said.append("its unobeyed stop order withdrawn (%s)" % len(w.get("withdrawn") or [])
                        if w.get("withdrawn") else "no unobeyed stop order of it was left")
        if decision != "go-on":
            C.order_runs([unit], "warn", order_text(dec), p=p, now=now, kind="stop", scope="unit:" + unit)
            said.append("the order is sent to the run (a warn order; an ended run never reads it)")
        if item and not pz.get("no_item"):
            h = C.switch("item:" + item, False, act_why, **kw)
            said.append("the hold on item:%s is lifted%s" % (item, "" if h.get("had") else " (none stood)"))
            if h.get("still"):
                said.append("item:%s is still held by: %s" % (item, "; ".join(map(str, h["still"]))))
    except Exception as e:  # noqa: BLE001  said whole: the pause record keeps its state, so the decision can be given again
        return {"ok": False, "said": said + ["the control store refused: %s: %s" % (type(e).__name__, e)]}
    pz.update(state=decision, decided_at=now, why=why.strip(), rearm_secs=int(pz.get("secs") or 0) + LONG_S)
    paused[alarm] = pz
    _write(paused_path(tick_dir), paused)
    if decision != "end":
        sp = seen_path(tick_dir)
        try:
            with open(sp, encoding="utf-8") as fh:
                seen = set(json.load(fh))
        except FileNotFoundError:
            seen = set()
        seen.discard("%s|%s" % (unit, check))
        _write(sp, sorted(seen))
        try:
            said.append((kicker or _kick_waiting)())
        except Exception as e:  # noqa: BLE001  the account plan's timed pass kicks it later
            said.append("the kick failed (%s: %s); the account plan's timed pass kicks the waiting continuation"
                        % (type(e).__name__, e))
    try:
        import conductor_record as CR
        CR.add("%s %s: %s" % (HEAD, alarm, decision), why, item=item or "", next_act=ORDER[decision] % {"check": check})
        said.append("Conductor record written")
    except Exception as e:  # noqa: BLE001
        ok = False
        said.append("the Conductor record could not be written: %s: %s" % (type(e).__name__, e))
    return {"ok": ok, "said": said}


def paused_text(paused):
    if not paused:
        return "no pause recorded (looked at %s)" % paused_path()
    out = []
    for k, v in sorted(paused.items(), key=lambda kv: kv[1].get("at") or 0):
        out.append("- %s  %s  item %s  %d min  at %s%s" % (k, v.get("state"), v.get("item"), int(v.get("secs") or 0) // 60,
                                                           pst(v.get("at") or 0), "  why: %s" % v["why"] if v.get("why")
                                                           else ("  " + v["said"]) if v.get("said") else ""))
    return "\n".join(out)


def live(now=None, reading=None):
    """-> (exit code, text): 0 the tick's reading holds a fresh peek with no peek_error; 1 it does not; 2 unreadable."""
    import monitor_read as MR
    now = now or time.time()
    if reading is None:
        import maturation_dispatch as MD
        reading = os.path.join(MD.sdir(), "reading.json")
    ans = MR.read_json(reading, retries=1, missing="could_not_look", expect=dict)
    if not ans.ok:
        return 2, str(ans)
    rd = ans.value
    if rd.get("peek_error"):
        return 1, "FAILS: the tick's peek raised: %s" % rd["peek_error"]
    pk = rd.get("peek")
    if not isinstance(pk, dict) or not isinstance(pk.get("at"), (int, float)):
        return 1, "FAILS: the tick's reading holds no peek block (%s)" % reading
    age = now - pk["at"]
    if age > FRESH_S:
        return 1, "FAILS: the tick's peek is %d s old (over %d s)" % (age, FRESH_S)
    return 0, "HOLDS: the tick peeked %d s ago at %d live mod runs; long: %s; blind: %d" % (
        age, pk.get("runs", 0), json.dumps(pk.get("long") or {}), len(pk.get("blind") or {}))


def show_text(rows, now):
    if not rows:
        return "no live mod run (looked at %s)" % pst(now)
    out = ["live mod runs at %s: %d" % (pst(now), len(rows))]
    for r in rows:
        age = int((now - (r.get("at") or now)) / 60)
        out.append("- %s  %s  item %s  (%d min old)" % (r.get("unit"), r.get("mod"), r.get("item"), age))
        if r.get("blind"):
            out.append("    %s" % r["blind"])
            continue
        top = ", ".join("%s %d min" % (k, v // 60) for k, v in (r.get("checks") or [])[:5]) or "none named (looked)"
        out.append("    checks by time: %s" % top)
        if r.get("long"):
            out.append("    LONG ON ONE CHECK: %s. Ask: is it sensible; defer, re-examine, replace with a cheaper test, "
                       "or raise with him." % ", ".join(r["long"]))
        w = r.get("waits")
        if w:
            out.append("    WAITS %d min after %s (%s at %s); no check running" % (
                w["min"], w["after"], {"row": "its row", "lapse": "last named", "bookkeeping": "cleared by bookkeeping"}
                .get(w["by"], w["by"]), pst(w["since"])))
        else:
            out.append("    now on: %s" % (", ".join(r.get("focus") or []) or "no one check"))
        if r.get("rows_blind"):
            out.append("    rows could not be read (they end no check): %s" % r["rows_blind"])
        out.append("    last PROGRESS: %s" % (r.get("progress") or "none (looked)"))
        msg = r.get("message")
        out.append("    last message: %s" % ('"%s"' % msg if msg else "none (looked)" if msg == "" else
                                             "could not look: %s" % r.get("message_blind")))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("--json", action="store_true")
    sub.add_parser("live")
    sub.add_parser("paused")
    d = sub.add_parser("decide")
    d.add_argument("alarm", help="<unit>:<check>, as the LONG ON ONE CHECK line prints it")
    d.add_argument("decision", choices=DECISIONS)
    d.add_argument("--why", required=True)
    d.add_argument("--per-ruling")
    d.add_argument("--owner-said")
    a = ap.parse_args(argv)
    now = time.time()
    if a.cmd == "live":
        rc, text = live(now)
        print(text)
        return rc
    if a.cmd == "paused":
        try:
            print(paused_text(read_paused()))
        except CouldNotLook as e:
            print("COULD NOT LOOK: %s" % e)
            return 2
        return 0
    if a.cmd == "decide":
        r = decide(a.alarm, a.decision, a.why, now=now, owner_said=a.owner_said, per_ruling=a.per_ruling)
        print(("DECIDED %s %s" % (a.alarm, a.decision) if r["ok"] else "NOT DONE: %s %s" % (a.alarm, a.decision)))
        for x in r["said"]:
            print("  " + str(x))
        return 0 if r["ok"] else 1
    try:
        rows = peek(now)
    except OSError as e:
        print("COULD NOT LOOK: the run records could not be listed: %s" % e)
        return 2
    print(json.dumps(rows, indent=1) if a.json else show_text(rows, now))
    return 0


if __name__ == "__main__":
    sys.exit(main())
