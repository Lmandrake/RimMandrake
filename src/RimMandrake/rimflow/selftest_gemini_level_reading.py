#!/usr/bin/env python3
"""Offline promises of the Gemini (agy) level reading: gemini_lane.read_augur_pools and account_plan.agy_reading.
Page: design/RimMandrake/gemini_level_reading_diagnosis_2026-12-11.md.

- A meter gap shorter than gemini_lane.AGY_READING_MAX_AGE_S keeps the level; a reading past it is STALE, and still
  shows its last level and its age.
- A snapshot with no Gemini block (Augur's {"unknown": "warming_up"}) holds the last recorded reading, its level, its
  reset and its age, and says so; past the limit it is STALE, but the reset time is still known.
- Each new reading is recorded once in the history file, and the history gives a burn rate (points of the week an
  hour): the net fall inside one week, so the two sources' different rounding does not add up as burn.
Fake snapshots and a temporary history file only; nothing live is read or written."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
_TMP = tempfile.mkdtemp(prefix="selftest_gemini_level_reading_")

import account_plan as AP  # noqa: E402
import agy_level_census as census  # noqa: E402
import gemini_lane as GL  # noqa: E402

NOW = 1797049800.0
RESET = NOW + 75000.0


def _snap(path, rows=None, unknown=None, now=NOW):
    block = {"unknown": unknown} if unknown else {"observed_at": now - 5, "rows": rows}
    Path(path).write_text(json.dumps({"written_at": now - 1, "valid_until": now + 10,
                                      "fleet": {"antigravity": block}}), encoding="utf-8")


def _rows(left, measured_at, src="agy-usage", reset=RESET):
    return [{"pool": "Gemini Models", "window": "Weekly", "left_pct": left, "resets_at": reset,
             "measured_at": measured_at, "source": src},
            {"pool": "Gemini Models", "window": "Five Hour", "left_pct": 90.0, "resets_at": NOW + 9000,
             "measured_at": measured_at, "source": src}]


def _paths(name):
    d = Path(_TMP, name)
    d.mkdir()
    return d / "snapshot.json", d / "agy_readings.jsonl"


def t_a_meter_gap_under_the_limit_keeps_the_level():
    snap, hist = _paths("gap")
    age = 1299.0 + 60          # the longest gap measured 2026-12-06..11 (1299 s), and the snapshot's lag after it
    _snap(snap, _rows(17.0, NOW - age))
    row = GL.read_augur_pools(NOW, snapshot_path=snap, history_path=hist)[GL.POOL]
    r = AP.reading(row, NOW)
    assert not row["stale"] and r["ok"] and r["left"] == 17.0, (row, r)
    assert r["age_min"] == round(age / 60, 1), r


def t_a_reading_past_the_limit_is_stale_and_keeps_its_last_level_and_age():
    snap, hist = _paths("old")
    age = GL.AGY_READING_MAX_AGE_S + 60
    _snap(snap, _rows(17.0, NOW - age))
    row = GL.read_augur_pools(NOW, snapshot_path=snap, history_path=hist)[GL.POOL]
    r = AP.reading(row, NOW)
    assert row["stale"] and not r["ok"] and r["left"] is None and r["state"] == "STALE", (row, r)
    assert r["last_left"] == 17.0 and r["age_min"] == round(age / 60, 1) and r["reset"] == RESET, r


def t_a_missing_block_holds_the_last_reading_with_its_age():
    snap, hist = _paths("hold")
    _snap(snap, _rows(19.0, NOW - 200))
    GL.read_augur_pools(NOW, snapshot_path=snap, history_path=hist)
    _snap(snap, unknown="warming_up", now=NOW + 180)
    row = GL.read_augur_pools(NOW + 180, snapshot_path=snap, history_path=hist).get(GL.POOL)
    assert row is not None, "the last reading must hold through a missing block"
    r = AP.reading(row, NOW + 180)
    assert r["ok"] and r["left"] == 19.0 and r["reset"] == RESET and r["age_min"] == round(380 / 60, 1), (row, r)
    assert "warming_up" in row["why"] and "holds" in row["why"], row["why"]
    assert row["session_pct_left"] == 90.0, row
    # past the limit the held reading is STALE, and its reset time is still known (the line schedule can be placed)
    # The measurement expires 200 s before it would if aged from the history write.
    late = NOW + GL.AGY_READING_MAX_AGE_S - 100
    _snap(snap, unknown="warming_up", now=late)
    row = GL.read_augur_pools(late, snapshot_path=snap, history_path=hist)[GL.POOL]
    r = AP.reading(row, late)
    assert row["stale"] and r["left"] is None and r["reset"] == RESET and r["last_left"] == 19.0, (row, r)
    # a missing snapshot file holds the same way
    os.unlink(snap)
    row = GL.read_augur_pools(NOW + 180, snapshot_path=snap, history_path=hist)[GL.POOL]
    assert AP.reading(row, NOW + 180)["left"] == 19.0 and "no snapshot" in row["why"], row


def t_each_reading_is_recorded_once():
    snap, hist = _paths("once")
    other = {"pool": "Claude and GPT models", "window": "Weekly", "left_pct": 100.0, "resets_at": NOW + 600000,
             "measured_at": NOW - 100, "source": "agy-usage"}
    _snap(snap, _rows(30.0, NOW - 100) + [other])
    for _ in range(3):              # two pools: the file's first line must be read too (found live 2026-12-11)
        GL.read_augur_pools(NOW, snapshot_path=snap, history_path=hist)
    _snap(snap, _rows(29.0, NOW - 10, src="statusline") + [other])
    GL.read_augur_pools(NOW, snapshot_path=snap, history_path=hist)
    lines = [json.loads(x) for x in hist.read_text().splitlines()]
    assert [(x["pool"], x["week"], x["via"]) for x in lines] == [
        (GL.POOL, 30.0, "agy-usage"), (GL.CLAUDE_POOL, 100.0, "agy-usage"), (GL.POOL, 29.0, "statusline")], lines


def t_the_history_gives_a_burn_rate():
    hist = Path(_TMP, "burn.jsonl")
    t0 = NOW - 5 * 3600        # the old week's readings end an hour before the new week's
    pts = [(0, 40.0, "statusline"), (1800, 39.2, "statusline"), (2400, 38.0, "agy-usage"),     # floor rounding
           (3000, 38.7, "statusline"), (3600, 38.0, "agy-usage"), (4 * 3600, 32.0, "agy-usage")]
    hist.write_text("".join(json.dumps({"pool": GL.POOL, "at": t0 + dt, "week": left, "week_resets_at": RESET,
                                        "via": via}) + "\n" for dt, left, via in pts))
    burn = GL.history_burn(GL.POOL, NOW, 24, history_path=hist)
    assert burn is not None and abs(burn - 2.0) < 1e-6, burn          # 8 points in 4 hours, not the sawtooth's sum
    # a reset inside the window: the fall of each week counts, the refill does not
    with hist.open("a") as f:
        f.write(json.dumps({"pool": GL.POOL, "at": NOW - 600, "week": 100.0, "week_resets_at": RESET + AP.WEEK,
                            "via": "agy-usage"}) + "\n")
        f.write(json.dumps({"pool": GL.POOL, "at": NOW - 60, "week": 99.0, "week_resets_at": RESET + AP.WEEK,
                            "via": "agy-usage"}) + "\n")
    burn = GL.history_burn(GL.POOL, NOW, 24, history_path=hist)
    assert abs(burn - 9.0 / ((NOW - 60 - t0) / 3600)) < 1e-6, burn
    # under an hour of history is no burn rate
    assert GL.history_burn(GL.POOL, NOW, 24, history_path=Path(_TMP, "none.jsonl")) is None
    short = Path(_TMP, "short.jsonl")
    short.write_text(json.dumps({"pool": GL.POOL, "at": NOW - 1200, "week": 40.0, "week_resets_at": RESET}) + "\n"
                     + json.dumps({"pool": GL.POOL, "at": NOW - 60, "week": 39.0, "week_resets_at": RESET}) + "\n")
    assert GL.history_burn(GL.POOL, NOW, 24, history_path=short) is None


def t_the_plan_reading_carries_the_burn_rate():
    snap, hist = _paths("plan")
    t0 = NOW - 3 * 3600
    hist.write_text("".join(json.dumps({"pool": GL.POOL, "at": t0 + i * 3600, "week": 30.0 - 1.5 * i,
                                        "week_resets_at": RESET, "via": "agy-usage"}) + "\n" for i in range(3)))
    _snap(snap, _rows(25.5, NOW - 60))
    r = AP.agy_reading(NOW, window_h=24, snapshot_path=snap, history_path=hist)
    assert r["ok"] and r["left"] == 25.5 and abs(r["burn_h"] - 4.5 / ((NOW - 60 - t0) / 3600)) < 1e-6, r


def t_the_demand_line_reads_each_agy_pools_burn_from_the_history():
    d = Path(_TMP, "plan_dir")
    d.mkdir()
    t0 = NOW - 2 * 3600
    (d / GL.HISTORY_NAME).write_text("".join(
        json.dumps({"pool": GL.CLAUDE_POOL, "at": t0 + i * 3600, "week": 60.0 - 3.0 * i, "week_resets_at": RESET})
        + "\n" for i in range(3)))
    old = os.environ.get("RM_ACCOUNT_PLAN_DIR")
    os.environ["RM_ACCOUNT_PLAN_DIR"] = str(d)
    try:
        import demand_line as DL
        snap = {"accounts": {GL.CLAUDE_POOL: {"state": "MEASURED", "left": 54.0, "reset": RESET, "age_min": 1.0,
                                              "provider": "agy"}}}
        rd = DL._account_readings({"accounts": {}}, {"now": NOW}, snap, NOW)
    finally:
        if old is None:
            os.environ.pop("RM_ACCOUNT_PLAN_DIR", None)
        else:
            os.environ["RM_ACCOUNT_PLAN_DIR"] = old
    assert rd[GL.CLAUDE_POOL]["burn_h"] == 3.0, rd


def t_an_unused_pools_week_has_not_started_and_nothing_expires():
    """2026-12-08..11: the agy claude+gpt pool read 100% with its reset 168.0 h after each reading (445 readings), and
    the Gemini pool did the same until its first use began its week (2026-12-05 17:23): the reset moves with the clock."""
    import demand_line as DL
    snap = {"at": NOW, "accounts": {
        GL.CLAUDE_POOL: {"state": "MEASURED", "left": 100.0, "reset": NOW - 120 + AP.WEEK, "age_min": 2.0,
                         "burn_h": 0.5, "provider": "agy"},
        GL.POOL: {"state": "MEASURED", "left": 100.0, "reset": NOW + 40 * 3600, "age_min": 2.0, "burn_h": 0.5,
                  "provider": "agy"}}, "offers": [], "waits": []}
    accts = DL.build_demand_line({"accounts": {}}, {"now": NOW}, snap, now=NOW)["accounts"]
    unused = accts[GL.CLAUDE_POOL]
    assert unused["expiring_status"] == "MEASURED" and unused["expiring_unused_pts"] == 0.0, unused
    assert "not started" in unused["expiring_why"], unused
    started = accts[GL.POOL]      # a started week at 100% still expires what its burn will not use
    assert started["expiring_unused_pts"] == 80.0, started


def t_the_history_file_stays_bounded():
    snap, hist = _paths("bound")
    old = NOW - 30 * 86400
    hist.write_text("".join(json.dumps({"pool": GL.POOL, "at": old + i, "week": 50.0, "week_resets_at": RESET,
                                        "pad": "x" * 400}) + "\n" for i in range(GL.HISTORY_MAX_BYTES // 400 + 10)))
    _snap(snap, _rows(20.0, NOW - 30))
    GL.read_augur_pools(NOW, snapshot_path=snap, history_path=hist)
    assert hist.stat().st_size < GL.HISTORY_MAX_BYTES, hist.stat().st_size
    lines = [json.loads(x) for x in hist.read_text().splitlines()]
    assert lines and lines[-1]["week"] == 20.0 and all(x["at"] >= NOW - GL.HISTORY_KEEP_S for x in lines), lines[:2]


def _census(name, blocks, step=60):
    d = Path(_TMP, name)
    d.mkdir()
    (d / "snap-2026-12-11.jsonl").write_text("".join(
        json.dumps({"written_at": NOW + i * step, "fleet": {"antigravity": block}}) + "\n"
        for i, block in enumerate(blocks)), encoding="utf-8")
    output = io.StringIO()
    with redirect_stdout(output):
        assert census.main(["--samples", str(d)]) == 0
    return output.getvalue()


def t_the_census_counts_a_window_with_no_weekly_rows():
    out = _census("census_unknown", [{"unknown": "warming_up"}] * 2)
    assert "no Gemini weekly row: 2 minutes" in out, out
    assert (f"no usable level, new rules ({GL.AGY_READING_MAX_AGE_S} s, the last reading held): 2 minutes"
            in out), out


def t_the_census_reports_one_measurement_without_a_gap():
    out = _census("census_one", [{"rows": _rows(40.0, NOW - 30)}] * 2)
    assert "distinct measurements: 1" in out and "gap between them unavailable" in out, out


def t_the_census_finds_the_biggest_fall_from_any_reading_in_the_window():
    blocks = [{"rows": _rows(level, NOW + i * 300 - 30)} for i, level in enumerate((40.0, 42.0, 35.0))]
    out = _census("census_fall", blocks, step=300)
    assert "fastest fall of the weekly level inside 900 s: 7.0 points" in out, out


def main():
    tests = (t_a_meter_gap_under_the_limit_keeps_the_level,
             t_a_reading_past_the_limit_is_stale_and_keeps_its_last_level_and_age,
             t_a_missing_block_holds_the_last_reading_with_its_age, t_each_reading_is_recorded_once,
             t_the_history_gives_a_burn_rate, t_the_plan_reading_carries_the_burn_rate,
             t_the_demand_line_reads_each_agy_pools_burn_from_the_history,
             t_an_unused_pools_week_has_not_started_and_nothing_expires,
             t_the_history_file_stays_bounded,
             t_the_census_counts_a_window_with_no_weekly_rows,
             t_the_census_reports_one_measurement_without_a_gap,
             t_the_census_finds_the_biggest_fall_from_any_reading_in_the_window)
    failed = 0
    try:
        for test in tests:
            try:
                test()
                print("PASS", test.__name__)
            except Exception as e:  # noqa: BLE001  each promise reports on its own
                failed += 1
                print("FAIL", test.__name__, "%s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
