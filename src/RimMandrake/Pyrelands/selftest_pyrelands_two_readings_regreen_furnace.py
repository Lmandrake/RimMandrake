#!/usr/bin/env python3
"""selftest_pyrelands_two_readings_regreen_furnace: sc_grass_regreens (the day-3 share, validation.regreen_day3_verdict) and
P_furnace_room (validation.room_heat_verdict) decide by two readings (src/RimMandrake/Utils/two_readings.py), not by one bare
number. Owner 2026-12-10: "0.51 should never fail a 0.5-oriented limit, because the impact is roughly the same."

Each check's readings come from its own run: the regrow cohort's start and day-7 share, the furnace room's matched control
(the planted cold run reads +0.0 C over it). Pure, offline, WSL python3. Line:
RIMMANDRAKE_FIX_PYRELANDS_REGREEN_FURNACE_CHECKS_TWO_READINGS.

  python3 <this file>     exit 0 = every check PASS, 1 = any FAIL
"""
import os
import sys
from contextlib import nullcontext
from unittest.mock import patch

H = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [H, os.path.join(H, "..", "Utils"), os.path.join(H, "..", "Utils", "modcheck")]
import validation as V  # noqa: E402
from modcheck.suite import TestContext  # noqa: E402

NAME = "selftest_pyrelands_two_readings_regreen_furnace"
BAD = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("PASS" if cond else "FAIL", name, ("" if cond else detail)))
    if not cond:
        BAD.append(name)


def test_callers_record_undecided():
    """Run both verdict paths against fake game readings and grade the actual components."""
    class SceneContext(TestContext):
        def clear_area(self, size):
            pass

        def screenshot(self, **kwargs):
            pass

        def bridge_call(self, tool, **kwargs):
            if tool == "jawa/room_get":
                return {"roomsFound": 1}
            if tool == "jawa/cell_temperature":
                return {"temperature": 83.5 if kwargs["cell"] == beast_cell else 50.0}
            return {"success": True}

    beast_at = (V.PAD_ROOMS[0] - 6, V.PAD_ROOMS[1])
    beast_cell = "%d,%d" % beast_at
    plant_reads = iter([
        [{"id": "original-%d" % i} for i in range(256)],
        [],
        [{"id": "new-%d" % i} for i in range(3)],
        [{"id": "new-%d" % i} for i in range(131)],
        [{"id": "new-%d" % i} for i in range(209)],
    ])

    def noop(*args, **kwargs):
        pass

    # Stub game setup and unrelated rows, keeping the callers, verdict helpers and component recording real.
    bypass = (
        "_on_site", "_r6_log_calls", "_vitals", "_isolate", "_firebreak", "_plants", "_fire",
        "_wait", "_extinguish", "_ten_embergrass_regrow", "_r6_embergrass_regrow",
        "_open_ground", "_set", "_tear_down",
    )
    with patch.multiple(
        V, **dict.fromkeys(bypass, noop),
        _heat_guarded=lambda t: False,
        _wildlife_shield=lambda t: nullcontext(),
        _things=lambda *args, **kwargs: next(plant_reads),
        _spawn_wild=lambda *args: "beast",
        _pawn_row=lambda t, pid: dict(zip(("x", "z"), beast_at)),
    ), patch.dict(os.environ, {V.PLANT_FURNACE_COLD_ENV: "0"}):
        for chain, name in (
            (V.embergrass_regrow, "embergrass_regrows"),
            (V.furnace_room, "furnacebeast_heats_room"),
        ):
            t = SceneContext(object())
            chain(t)
            rows = [(c.name, c.verdict, c.detail) for c in t.components]
            check("%s records the undecided reading as UNMEASURED" % name,
                  any(row == name and verdict == "UNMEASURED" and "judge" in detail
                      for row, verdict, detail in rows), rows)


def main():
    # ---- sc_grass_regreens: the day-3 share of the burned cohort, between its start and its own day-7 share
    rg = V.regreen_day3_verdict
    start, d3, d7 = 3 / 256.0, 0.4921875, 0.81640625      # run_regrow_1.log: afterBurn 3 of 256, day 3, day 7
    v = rg(start, d3, d7)
    check("regreen: the newest reading (day 3 at 0.492, start 0.012, day 7 0.816) is a PASS", v[0] is True, v)
    check("regreen: a clear PASS names where the reading stands", "of the way" in v[1], v)
    v = rg(0.01, 0.78, 0.85)
    check("regreen: a scar already at its week's share on day 3 is a FAIL (too fast)", v[0] is False and "too fast" in v[1], v)
    v = rg(0.01, 0.02, 0.80)
    check("regreen: a scar with nothing back on day 3 is a FAIL (not visibly re-greening)",
          v[0] is False and "not visibly" in v[1], v)
    v = rg(0.01, 0.0, 0.80)
    check("regreen: no plant back at all on day 3 is a FAIL", v[0] is False, v)
    # the owner's words: a reading just past an old limit is neither pass nor fail
    v = rg(start, 0.56, d7)    # the old ceiling REGROW_FIRST_DAYS_MAX 0.55 failed 0.56 (map q: 56% two days after a burn)
    check("regreen: 0.56 on day 3 (the old ceiling's 0.55 failed it) is UNDECIDED, not a FAIL",
          v[0] == V.UNDECIDED and v[1].startswith("UNDECIDED") and "judge" in v[1], v)
    v = rg(start, 0.51, d7)
    check("regreen: 0.51 on day 3 is UNDECIDED, never a FAIL by itself", v[0] == V.UNDECIDED, v)
    v = rg(start, 0.24, d7)
    check("regreen: 0.24 on day 3 (the old floor's 0.25 failed it) is UNDECIDED, not a FAIL", v[0] == V.UNDECIDED, v)
    v = rg(start, 0.20, d7)
    check("regreen: 0.20 on day 3 is UNDECIDED, not a FAIL and not a PASS by itself", v[0] == V.UNDECIDED, v)
    check("regreen: an UNDECIDED reading names the look that decides it (day-3 and day-7 captures to a fresh judge)",
          "captures" in v[1] and "fresh judge" in v[1], v)
    check("regreen: a day-7 share that is unread is not judged", rg(start, d3, None)[0] is None)
    check("regreen: a day-3 share that is unread is not judged", rg(start, None, d7)[0] is None)
    check("regreen: a week share no higher than the start is not judged (no regrowth to tell the day from)",
          rg(0.2, 0.2, 0.2)[0] is None and rg(0.2, 0.3, 0.1)[0] is None)
    check("regreen: the old bare-number constants are gone",
          not hasattr(V, "REGROW_FIRST_DAYS_FRAC") and not hasattr(V, "REGROW_FIRST_DAYS_MAX"))

    # ---- P_furnace_room: the beast room's heat over its matched control (the control reads 0 over itself)
    rh = V.room_heat_verdict
    v = rh((82.8, 57.2))                                  # run_froom_r2.log: room 82.8 C, control 57.2 C (+25.6)
    check("furnace: the newest reading (+25.6 C over the control) is a PASS", v[0] is True, v)
    v = rh((57.1, 56.6))
    check("furnace: the planted cold run (+0.5 C over the control) is a FAIL", v[0] is False and "not clearly hotter" in v[1], v)
    v = rh((54.6311569, 54.6311531))
    check("furnace: +0.0 C over the control (the 0.2.0 planted cold run) is a FAIL", v[0] is False, v)
    check("furnace: +5 C over the control is a FAIL (the room barely differs from the control)", rh((55.0, 50.0))[0] is False)
    v = rh((59.5, 50.0))
    check("furnace: +9.5 C (the old floor's +10 failed it) is UNDECIDED, not a FAIL",
          v[0] == V.UNDECIDED and v[1].startswith("UNDECIDED") and "judge" in v[1], v)
    check("furnace: +12 C over the control is UNDECIDED, not a PASS by itself", rh((62.0, 50.0))[0] == V.UNDECIDED)
    check("furnace: +17 C over the control is a PASS", rh((67.0, 50.0))[0] is True)
    check("furnace: +33 C over the control (the ceiling plus its slack) is still a PASS", rh((83.0, 50.0))[0] is True)
    v = rh((83.5, 50.0))
    check("furnace: +33.5 C (the old limit's 33.0 failed it) is UNDECIDED, not a FAIL",
          v[0] == V.UNDECIDED and "ceiling" in v[1], v)
    v = rh((110.0, 50.0))
    check("furnace: +60 C has no reading in this run of what the room reads with no ceiling: UNDECIDED, never a FAIL",
          v[0] == V.UNDECIDED and "no reading" in v[1] and "judge" in v[1], v)
    check("furnace: an unread room is not judged", rh((None, 50.0))[0] is None and rh(None)[0] is None and rh(())[0] is None)

    test_callers_record_undecided()

    print("%s: %s" % (NAME, "FAIL" if BAD else "PASS"))
    return 1 if BAD else 0


if __name__ == "__main__":
    sys.exit(main())
