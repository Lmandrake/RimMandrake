#!/usr/bin/env python3
"""judge_calibration_watch.py - keep each judge's earned authority, start the run that renews it, ring when it cannot be
renewed. Page: design/specs/2026-12-07-keep-judge-authority/boundary.md (item
RIMMANDRAKE_KEEP_JUDGE_AUTHORITY_WHEN_A_NEARBY_FILE_CHANGES).

The tick calls `tick()` once a pass. For each model family on the registry:
  - its brief changed since the run that earned its status (`refusal_contract.stale`), or it reads UNTESTED: start one
    calibration unit for that family at that brief hash (a program; the row keeps its status until the unit ends);
  - a family reads FAILED, or UNTESTED for more than ALARM_AFTER_S, or stale with no run finished for more than
    ALARM_AFTER_S: ring the one alarm (`refusal_contract.alarm`, id REFUSAL_NOTHING_COULD_EVER_PASS, subject
    `calibration:<family>`); a family that reads CALIBRATED at its current brief closes its row.
The book is <RM_REFUSAL_DIR>/calibration_watch.json: {family: {key, tries, at, unit, since, why}}.

    python3 src/RimMandrake/rimflow/judge_calibration_watch.py status    one line per family; writes nothing
"""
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
MODEL_ROWS = "model"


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
    out = []
    for fam, row in sorted(RC.load_calibration()["families"].items()):
        free = RC.generated(row)
        out.append({"family": fam, "free": free, "status": RC.status(fam), "stale": RC.stale(fam, row),
                    "key": RC.brief_hash(row.get("brief") or [], RC.calibration_root()), "row": row})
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


def tick(now=None, launcher=None, alive=None, result=None):
    """One pass. -> {"launched": [family], "rang": [family], "cleared": [family], "waiting": {family: why}}.
    launcher(family, key) -> (rc, text, unit); alive(unit) -> True, False or None (could not look: counts as alive);
    result(family) -> the last unit's result dict or None. A unit that ended with no result of its own (a system kill) or
    with a key_mismatch spends no try: it is given back once (CLAUDE.md, a system failure spends no trial)."""
    now = time.time() if now is None else now
    launcher = launcher or default_launcher
    alive = alive or _alive_default
    result = result or _result_default
    book = _book()
    res = {"launched": [], "rang": [], "cleared": [], "waiting": {}}
    for r in readings():
        fam = r["family"]
        if r["free"]:
            continue       # a free family's status is made where it is read; only the alarm reads it
        b = book.get(fam) if isinstance(book.get(fam), dict) else {}
        ok = r["status"] == "CALIBRATED" and not r["stale"]
        if ok:
            if b:
                book.pop(fam, None)
            if RC.clear("calibration:%s" % fam, "reads CALIBRATED at its current brief", now=now, by="judge_calibration_watch"):
                res["cleared"].append(fam)
            continue
        state = "FAILED" if r["status"] == "FAILED" and not r["stale"] else (
            "UNTESTED" if r["status"] == "UNTESTED" else "STALE")
        if b.get("state") != state:
            b = {"state": state, "since": now, "key": b.get("key"), "tries": b.get("tries", 0) if b.get("key") == r["key"] else 0,
                 "at": b.get("at"), "unit": b.get("unit")}
        if b.get("key") != r["key"]:
            b.update(key=r["key"], tries=0, at=None, unit=None)       # new words: their own tries
        # a unit of this key that has ended without moving the status leaves tries and `at` as they were
        live = bool(b.get("unit")) and alive(b["unit"]) is not False
        if b.get("unit") and not live and b.get("refunded") != b["unit"]:
            got = result(fam)
            if not (isinstance(got, dict) and got.get("unit") == b["unit"] and not got.get("key_mismatch")):
                b["tries"] = max(0, int(b.get("tries") or 0) - 1)      # killed before its result, or the unit's own fault
                b["refunded"] = b["unit"]
        if state != "FAILED":       # the same words that FAILED would fail the same way: no run
            if live:
                res["waiting"][fam] = "unit %s is calibrating it" % b["unit"]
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
                    res["launched"].append(fam)
                else:
                    res["waiting"][fam] = "no unit started: %s" % text
        age = now - float(b.get("since") or now)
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
        book[fam] = b
    RC._write(book_path(), book)
    return res


def default_launcher(family, key):
    """Start `maturation_dispatch.py look-cal <family> --watch` as its own transient user unit. -> (rc, text, unit)."""
    import maturation_dispatch as MD
    return MD.look_cal_unit([family], "%s:%s" % (family, key), watch=True)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] != ["status"]:
        print(__doc__)
        return 2
    book = _book()
    for r in readings():
        b = book.get(r["family"]) or {}
        print("%-26s %-10s %s%s" % (r["family"], r["status"], "free (generated where read)" if r["free"] else (
            "stale: a calibration is due" if r["stale"] else "at its brief"),
            "; tries %s, unit %s" % (b.get("tries"), b.get("unit")) if b else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
