#!/usr/bin/env python3
"""judge_calibration_watch.py - keep each judge's earned authority, start the run that renews it, ring when it cannot be
renewed. Page: design/specs/2026-12-07-keep-judge-authority/boundary.md (item
RIMMANDRAKE_KEEP_JUDGE_AUTHORITY_WHEN_A_NEARBY_FILE_CHANGES).

The tick calls `tick()` once a pass. For each model family on the registry:
  - its brief changed since the run that earned its status (`refusal_contract.stale`), or it reads UNTESTED: start one
    calibration unit for that family at that brief hash (a program; the row keeps its status until the unit ends);
  - a family reads FAILED, or UNTESTED for more than ALARM_AFTER_S, or stale with no run finished for more than
    ALARM_AFTER_S: ring the one alarm (`refusal_contract.alarm`, id REFUSAL_NOTHING_COULD_EVER_PASS, subject
    `calibration:<family>`); a family that reads CALIBRATED at its current brief closes its row;
  - a stale or UNTESTED family whose renewal unit a stop refuses (`control.blocked`, e.g. the user's Temporary Stop on
    family:look_cal) is held, not refused: no unit, no ring, its open row closes, and its day counts from the lift.
    A FAILED family rings under a stop too: its words need repair, and no run renews them.
The book is <RM_REFUSAL_DIR>/calibration_watch.json. Each family keeps its alarm state, active brief hash,
and the launch history for each brief hash.

    python3 src/RimMandrake/rimflow/judge_calibration_watch.py status             one line per family; writes nothing
    python3 src/RimMandrake/rimflow/judge_calibration_watch.py refund <fam,...>   reset tries at current brief hash
"""
import calendar
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import probe_result  # noqa: E402
import refusal_contract as RC  # noqa: E402

TRIES = 2               # calibration units at one brief hash. Danger: a calibration that cannot end, paid every tick
RETRY_S = 6 * 3600      # the gap between two units at one brief hash. Evidence: LOOK_CAL_TRIES 2 (2026-12-06)
ALARM_AFTER_S = 86400   # the Conductor's line (2026-12-07): FAILED, or UNTESTED for more than a day


def book_path():
    return os.path.join(RC.state_dir(), "calibration_watch.json")


def _book():
    """-> the book; none yet reads {}. A book that exists and cannot be read raises: an empty book would start a unit that
    the real one already counts."""
    return RC._read(book_path())


def key_of(family):
    """-> the brief hash that a calibration of `family` would run at now."""
    row = RC.load_calibration()["families"].get(family) or {}
    return RC.brief_hash(row.get("brief") or [], RC.calibration_root())


def readings():
    """-> [{family, status, stale, key, free}] for every row. A free family's status is made where it is read."""
    out, keys, root = [], {}, RC.calibration_root()
    for fam, row in sorted(RC.load_calibration()["families"].items()):
        free = RC.generated(row)
        brief = tuple(row.get("brief") or [])
        if brief not in keys:       # one hash per distinct brief: families share briefs, and each hash reads its files
            keys[brief] = RC.brief_hash(list(brief), root)
        out.append({"family": fam, "free": free, "status": RC.status(fam), "stale": RC.stale(fam, row, key=keys[brief]),
                    "key": keys[brief], "row": row})
    return out


def _alive_default(unit):
    """-> True, False, or a could-not-look answer (not False: the unit counts as alive, so nothing doubles)."""
    try:
        import maturation_dispatch as MD
        got = MD.unit_active(unit)
        return got if got is not None else probe_result.could_not_look("systemd could not say whether %s runs" % unit)
    except Exception as e:      # noqa: BLE001
        return probe_result.could_not_look("%s: %s" % (type(e).__name__, e))


def _result_default(family):
    """-> the last watch unit's result for `family` (look_cal_worker writes it), or None."""
    import maturation_dispatch as MD
    path = os.path.join(MD.watch_cal_dir(), "%s.json" % family)
    return RC._read(path) if os.path.isfile(path) else None      # none yet reads None; a bad file raises


def _spent_try(got, unit):
    """-> True when `got` is a completed calibration attempt of `unit` that should spend a try.
    A unit killed with no result, a key_mismatch, or a setup error before `calibrate` ran (error set, no 'out')
    spends no try (CLAUDE.md: a system failure spends no trial)."""
    if not (isinstance(got, dict) and got.get("unit") == unit):
        return False
    if got.get("key_mismatch"):
        return False
    if got.get("error") and "out" not in got:
        return False
    return True


def _could_not_look(row, since=None):
    """-> True when the row's last attempt gave no verdict only because no judge could look: every case that did not
    run reads "could not look" (the launch was refused: no free run slot, a closed machine, a load line), so no judge
    was asked. Such a unit spends no try. blind_round, 2026-12-12: both Claude run slots were held for hours, both
    renewal units ended this way, and after TRIES the watch started no more and rang. An attempt from before `since`
    (the unit's launch) is another unit's and decides nothing."""
    la = row.get("last_attempt") if isinstance(row, dict) else None
    if not isinstance(la, dict) or not str(la.get("cases") or "").startswith("did not run"):
        return False
    if since is not None:
        try:
            at = calendar.timegm(time.strptime(str(la.get("at")), "%Y-%m-%dT%H:%M:%SZ"))
        except ValueError:
            return False
        if at < since:
            return False
    missed = [line for line in str(la.get("out") or "").splitlines() if "DID NOT RUN" in line]
    return bool(missed) and all("could not look" in line for line in missed)


def _ensure_family_book(book, fam):
    family_book = book.get(fam) if isinstance(book.get(fam), dict) else {}
    if "briefs" not in family_book:
        # Carry forward the last launch from the old single-hash book.
        old_key = family_book.pop("key", None)
        old_run = {field: family_book.pop(field) for field in ("tries", "at", "unit", "refunded") if field in family_book}
        old_run.setdefault("tries", 0)
        family_book["briefs"] = {old_key: old_run} if old_key is not None else {}
        family_book["active_key"] = old_key if old_run.get("unit") else None
    book[fam] = family_book
    return family_book


def _held_default():
    """-> why a stop refuses every watch unit now, or None. A store that cannot be read reads None (could not look: the
    watch rings as before, so a broken store hides no alarm)."""
    try:
        import control as C
        return C.blocked({"family": "look_cal", "work": "pipeline", "unit": "rm-judge-cal-0"})
    except Exception:       # noqa: BLE001
        return None


def tick(now=None, launcher=None, alive=None, result=None, held=None):
    """One pass. -> {"launched": [family], "rang": [family], "cleared": [family], "waiting": {family: why}}.
    launcher(family, key) -> (rc, text, unit); alive(unit) -> True, False or None (could not look: counts as alive);
    result(family) -> the last unit's result dict or None; held() -> why a stop refuses every watch unit, or None (default:
    the control store when the launcher is the real one, else never held). At most one watch unit runs at a time across all families
    (all watch units share the one calibration pool clone). A unit that ended with no result of its own (a system kill),
    a key_mismatch, or a setup error before calibrate ran spends no try (CLAUDE.md, a system failure spends no trial)."""
    now = time.time() if now is None else now
    if held is None:
        held = _held_default if launcher is None else (lambda: None)
    launcher = launcher or default_launcher
    alive = alive or _alive_default
    result = result or _result_default
    book = _book()
    res = {"launched": [], "rang": [], "cleared": [], "waiting": {}}
    rows = [r for r in readings() if not r["free"]]
    hold = held()       # one store read a pass
    open_subjects = None    # the open alarm rows, read once and only when a family is held

    # Pass 1: settle finished units across all families and check whether any watch unit is currently live.
    live_units = {}
    busy_unit = None
    for r in rows:
        fam = r["family"]
        family_book = _ensure_family_book(book, fam)
        # One unit per family owns the family's result file. Settle its result
        # before a unit for another brief can overwrite it.
        active = family_book["briefs"].get(family_book.get("active_key"), {})
        unit = active.get("unit")
        live = bool(unit) and alive(unit) is not False
        if unit and not live:
            if active.pop("refunded", None) != unit:
                got = result(fam)
                if not _spent_try(got, unit) or _could_not_look(r["row"], active.get("at")):
                    active["tries"] = max(0, active["tries"] - 1)
            active.pop("unit")
            family_book["active_key"] = None
        elif live:
            live_units[fam] = unit
            if busy_unit is None:
                busy_unit = unit

    # Pass 2: clear alarms for renewed rows, launch at most one stale/untested family at a time, and ring alarms.
    for r in rows:
        fam = r["family"]
        family_book = book[fam]
        ok = r["status"] == "CALIBRATED" and not r["stale"]
        if ok:
            family_book.pop("state", None)
            family_book.pop("since", None)
            if RC.clear("calibration:%s" % fam, "reads CALIBRATED at its current brief", now=now, by="judge_calibration_watch"):
                res["cleared"].append(fam)
            continue
        state = "FAILED" if r["status"] == "FAILED" and not r["stale"] else (
            "UNTESTED" if r["status"] == "UNTESTED" else "STALE")
        if family_book.get("state") != state:
            family_book.update(state=state, since=now)
        b = family_book["briefs"].setdefault(r["key"], {"tries": 0})
        own_unit = live_units.get(fam)
        if state != "FAILED" and hold and not own_unit:
            family_book["since"] = now      # the day counts from the lift
            res["waiting"][fam] = "held by a stop: %s" % hold
            if open_subjects is None:
                open_subjects = {r.get("subject") for r in RC.open_alarms()}
            if "calibration:%s" % fam in open_subjects and RC.clear("calibration:%s" % fam, "held by a stop, not a refusal: %s" % hold, now=now,
                                by="judge_calibration_watch"):
                res["cleared"].append(fam)
            continue
        if state != "FAILED":       # the same words that FAILED would fail the same way: no run
            if own_unit:
                res["waiting"][fam] = "unit %s is calibrating it" % own_unit
            elif busy_unit:
                res["waiting"][fam] = "waiting on calibration unit %s" % busy_unit
            elif b["tries"] >= TRIES:
                res["waiting"][fam] = "%d units ran at this brief and gave no verdict" % b["tries"]
            elif b.get("at") and now - b["at"] < RETRY_S:
                res["waiting"][fam] = "the retry gap has not passed"
            else:
                try:
                    rc, text, unit = launcher(fam, r["key"])
                except Exception as e:      # noqa: BLE001  a launch that raised is a launch that failed
                    rc, text, unit = 1, "%s: %s" % (type(e).__name__, e), None
                if rc == 0 and unit:
                    b.update(tries=b["tries"] + 1, at=now, unit=unit)
                    family_book["active_key"] = r["key"]
                    busy_unit = unit
                    res["launched"].append(fam)
                else:
                    res["waiting"][fam] = "no unit started: %s" % text
        age = now - float(family_book.get("since") or now)
        why = None
        if state == "FAILED":
            why = "FAILED its calibration at its current words (%s): its refusals bind nobody until the words or the cases are repaired" % (
                (r["row"].get("last_run") or {}).get("cases") or "no reading")
        elif age > ALARM_AFTER_S:
            why = ("UNTESTED for more than a day: no run of its calibration gave a verdict" if state == "UNTESTED" else
                   "its words changed more than a day ago and the calibration run to renew it has not ended (%s)" % (
                       res["waiting"].get(fam) or "unit started"))
        if why:
            RC.alarm("calibration:%s" % fam, "%s %s" % (fam, why), now=now, family=fam)
            res["rang"].append(fam)
    RC._write(book_path(), book)
    return res


def refund(families=None, alive=None):
    """Give each named family (or all stale/untested non-free families when None) its tries back at its current brief
    hash in calibration_watch.json, skipping any family with a live unit. -> list of refunded family names."""
    alive = alive or _alive_default
    book = _book()
    rows = {r["family"]: r for r in readings() if not r["free"]}
    targets = list(families) if families is not None else [
        fam for fam, r in rows.items() if r["status"] != "CALIBRATED" or r["stale"]
    ]
    done = []
    for fam in targets:
        r = rows.get(fam)
        if not r:
            continue
        family_book = _ensure_family_book(book, fam)
        active = family_book["briefs"].get(family_book.get("active_key"), {})
        if active.get("unit") and alive(active["unit"]) is not False:
            continue
        b = family_book["briefs"].setdefault(r["key"], {"tries": 0})
        b["tries"] = 0
        b.pop("at", None)
        b.pop("unit", None)
        if family_book.get("active_key") == r["key"]:
            family_book["active_key"] = None
        done.append(fam)
    if done:
        RC._write(book_path(), book)
    return done


def default_launcher(family, key):
    """Start `maturation_dispatch.py look-cal <family> --watch` as its own transient user unit. -> (rc, text, unit).
    Respects list_dispatch `claude_pause` for Claude-only calibration families so no Claude run starts while paused."""
    if family != "code_review":
        import list_dispatch as LD
        pause = LD.claude_pause_reason(LD.load_cfg())
        if pause:
            return 1, pause, None
    import maturation_dispatch as MD
    return MD.look_cal_unit([family], "%s:%s" % (family, key), watch=True)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["refund"]:
        fams = None if (len(argv) == 2 and argv[1] == "--all-stale") else [
            f.strip() for arg in argv[1:] for f in arg.split(",") if f.strip()
        ]
        if fams is not None and not fams:
            print(__doc__)
            return 2
        done = refund(fams)
        print("refunded: %s" % (", ".join(done) if done else "none"))
        return 0
    if argv[:1] != ["status"]:
        print(__doc__)
        return 2
    book = _book()
    for r in readings():
        b = book.get(r["family"]) or {}
        run = b.get("briefs", {}).get(r["key"]) if "briefs" in b else b
        print("%-26s %-10s %s%s" % (r["family"], r["status"], "free (generated where read)" if r["free"] else (
            "stale: a calibration is due" if r["stale"] else "at its brief"),
            "; tries %s, unit %s" % (run.get("tries"), run.get("unit")) if run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
