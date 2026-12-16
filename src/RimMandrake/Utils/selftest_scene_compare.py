#!/usr/bin/env python3
"""Offline acceptance of scene_compare (RIMMANDRAKE_MEASURE_PLAY_AGAINST_PAUSED_STEP_NEVER_COMPARED). Traces are hand-made in schema
scene_trace_v1 (design/specs/2026-11-23-bridge-v2/boundary.md §THE TRACE). No game.

Planted faults that must turn this red (seen 2026-11-24, recorded on the item): a comparison that ignores taps
(t_track_or_tap_difference_names_tick_and_value); "could not compare" reported as equal (t_missing_tick_range_is_could_not_compare)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import scene_compare as SC  # noqa: E402

T0 = 1000
SAVE = {"name": "fixture_carrier", "sha256": "ab" * 32}
RAND = "12345678901234567890"
ORIGIN = {"save": SAVE, "tick": T0, "rand": RAND}


def trace(run="s1_r1", hp=(100, 100, 100, 90, 90, 80), end=("hit", 5), rand=RAND, taps=(), wall=0.0, start=T0):
    """One whole run: a track `hp` sampled from offset 0 (first) to the end, an act at offset 2, the end and the close."""
    rows = [{"rec": "open", "tick": start, "phase": "first", "mode": "PLAY", "speed": "Normal", "rand": rand, "schema": "scene_trace_v1"}]
    last = None
    for off, v in enumerate(hp):
        if off > end[1]:
            break
        if v != last or off == 0:
            rows.append({"rec": "track", "tick": start + off, "phase": "first" if off == 0 else "end_of_tick", "name": "hp", "st": "ok", "v": v})
            last = v
        if off == 2:
            rows.append({"rec": "act", "tick": start + off, "phase": "end_of_tick", "name": "hurt", "ok": True, "detail": "jawa/damage", "ms": 0.4 + wall})
        for t in taps:
            if t[0] == off:
                rows.append({"rec": "tap", "tick": start + off, "phase": "end_of_tick", "tap": "error", "text": t[1]})
    rows.append({"rec": "track", "tick": start + end[1], "phase": "last", "name": "hp", "st": "ok", "v": last})
    rows.append({"rec": "end", "tick": start + end[1], "phase": "end_of_tick", "state": end[0], "hitTick": start + end[1] if end[0] == "hit" else None,
                 "executed": end[1], "cost": 1.5 + wall, "costliest": {"node": "n1", "msMax": 0.1 + wall}})
    rows.append({"rec": "close", "tick": start + end[1], "phase": "last", "drained": True, "dropped": 0, "alloc": 24 + int(wall * 1000)})
    for i, r in enumerate(rows, 1):
        r.update(n=i, run=run, seq=5000 + i + int(wall * 100))
    rows[-1]["rows"] = len(rows) - 1
    return rows


def sample(arm="play1", rows=None, **kw):
    s = {"arm": arm, "rows": rows if rows is not None else trace(), "save": dict(SAVE), "rand_want": RAND, "wall_s": 10.0, "ticks": 5}
    s.update(kw)
    return s


def t_equal_traces_compare_equal():
    c = SC.compare(trace(run="s1_r1"), trace(run="s9_r3"))
    assert c["verdict"] == SC.EQUAL, c


def t_track_or_tap_difference_names_tick_and_value():
    c = SC.compare(trace(), trace(hp=(100, 100, 100, 95, 90, 80)))
    assert c["verdict"] == SC.DIVERGED and c["tick"] == 3 and c["what"] == "track hp", c
    assert c["ref"] == ("ok", 90) and c["arm"] == ("ok", 95), c
    c = SC.compare(trace(), trace(taps=[(4, "NullReferenceException in CompX")]))
    assert c["verdict"] == SC.DIVERGED and c["tick"] == 4 and c["what"] == "event", c
    assert c["ref"] is None and "NullReferenceException" in c["arm"], c
    c = SC.compare(trace(taps=[(4, "A")]), trace(taps=[(4, "B")]))
    assert c["verdict"] == SC.DIVERGED and c["tick"] == 4, c


def t_act_result_names_tick_and_both_values():
    arm = trace(run="s2_r1")
    next(r for r in arm if r["rec"] == "act")["ok"] = False
    c = SC.compare(trace(), arm)
    assert c["verdict"] == SC.DIVERGED and c["tick"] == 2 and c["what"] == "event", c
    assert json.loads(c["ref"]) == {"rec": "act", "name": "hurt", "ok": True}, c
    assert json.loads(c["arm"]) == {"rec": "act", "name": "hurt", "ok": False}, c


def t_valid_comparison_stands_until_a_divergence():
    key = SC.key("plan1", {}, "c", "l", "step")
    store = {}

    def rerun(step, n=1):
        summary = SC.judge_arms([sample(), step], ORIGIN, n)["step"]
        SC.record(store, key, summary)
        return summary

    equal = sample("step", trace(run="s2_r1"))
    assert rerun(equal)["counts"]
    previous = dict(store[key["id"]])
    refused = sample("step", failed="lock refused")
    cut = sample("step", trace(run="s3_r1", end=("cancelled", 3)))
    for step, n in ((refused, 1), (equal, 2), (cut, 1)):
        attempt = rerun(step, n)
        assert not attempt["counts"] and attempt["line"] != previous["line"], attempt
        assert store[key["id"]] == previous, store
    rerun(sample("step", trace(run="s4_r1", taps=[(4, "error")])))
    assert store[key["id"]]["counts"] is False, store


def t_wall_time_only_is_no_difference():
    a, b = trace(), trace(run="s2_r1", wall=7.25)
    assert a != b
    c = SC.compare(a, b)
    assert c["verdict"] == SC.EQUAL, c


def t_missing_tick_range_is_could_not_compare():
    full = trace(hp=(100,) * 21, end=("hit", 20))
    cut = trace(run="s2_r1", hp=(100,) * 21, end=("cancelled", 5))
    c = SC.compare(full, cut)
    assert c["verdict"] == SC.COULD_NOT and "6..20" in c["why"], c
    gap = trace()
    del gap[2]
    c = SC.compare(trace(), gap)
    assert c["verdict"] == SC.COULD_NOT and "not whole" in c["why"], c
    j = SC.judge_arms([sample(rows=full), sample(arm="step", rows=cut)], ORIGIN, 1)
    assert j["step"]["counts"] is False and "could not compare" in j["step"]["line"], j
    no_end = [r for r in trace() if r.get("rec") not in ("end", "close")]
    j_no_end = SC.judge_arms([sample(rows=no_end), sample(arm="step", rows=trace(run="s2_r1"))], ORIGIN, 1)
    assert j_no_end[SC.REFERENCE]["counts"] is False and j_no_end["step"]["counts"] is False, j_no_end
    j_skip_gap = SC.judge_arms([sample(rows=gap), sample(rows=trace(run="s1_r2")), sample(arm="step", rows=trace(run="s2_r1"))],
                               ORIGIN, 1)
    assert j_skip_gap["step"]["counts"] is True, j_skip_gap


def t_render_handles_missing_ticks_and_zero_n_never_counts():
    keys = {a: SC.key("plan1", {}, "c", "l", a) for a, _ in SC.ARMS}
    page = SC.render({"path": "p.py", "sha": "abcd", "game": "ArchSmall", "mod_list": "fp"}, ORIGIN,
                     [sample(ticks=None, wall_s=1.5)], {}, keys, "none")
    assert "| 1.5 |  |" in page, page
    j0 = SC.judge_arms([sample(arm="step", failed="lock refused")], ORIGIN, 0)
    assert j0["step"]["counts"] is False, j0
    assert SC.main(["--plan", "p.py", "--n", "0"]) == 3


def t_replay_is_never_a_sample():
    s = sample(replayed=True)
    assert SC.refuse(s, ORIGIN)[0] == "REPLAY"
    j = SC.judge_arms([sample(rows=trace(run="s0_r1")), sample(arm="step"), sample(arm="step", rows=trace()),
                       sample(arm="step", replayed=True, rows=trace(run="s3_r1"))], ORIGIN, 2)
    assert j["step"]["runs"] == 1 and j["step"]["refused"] == 2 and j["step"]["counts"] is False, j
    assert "only 1 counted runs of 2" in j["step"]["line"], j


def t_runs_not_from_one_save_are_refused():
    other = dict(SAVE, sha256="cd" * 32)
    assert SC.refuse(sample(save=other), ORIGIN)[0] == "NOT_ONE_SAVE"
    assert SC.refuse(sample(save={"name": SAVE["name"], "sha256": None}), ORIGIN)[0] == "NOT_ONE_SAVE"
    assert SC.refuse(sample(rows=trace(start=T0 + 60)), ORIGIN)[0] == "NOT_ONE_SAVE"
    assert SC.refuse(sample(), ORIGIN) is None


def t_run_whose_rand_was_not_written_back_is_refused():
    assert SC.refuse(sample(rows=trace(rand="999")), ORIGIN)[0] == "RAND_NOT_WRITTEN"
    assert SC.refuse(sample(rand_want=None), ORIGIN)[0] == "RAND_NOT_WRITTEN"
    assert SC.refuse(sample(), dict(ORIGIN, rand=None))[0] == "RAND_NOT_WRITTEN"


def t_save_identity_is_the_sessions_one_reading():
    """The run's save sha256 is the one that scene.open read when it loaded the fixture (Session.fixture), not a second
    whole-file hash by other code: the old second reading opened the save folder's Windows path as is, so on a POSIX driver it
    gave None where scene.py's own reading (game_paths.win_to_wsl) gives the sha. A fixture that could not be read stays None."""
    import builtins
    class S:
        _saves = "D:\\Steam\\Saves"
        fixture = {"name": "fixture_carrier", "sha256": "ab" * 32}
        def _has_save(self, name):
            raise AssertionError("a second bridge listing of the saves")
    opened = []
    real = builtins.open
    def counting(f, *a, **k):
        opened.append(f)
        return real(f, *a, **k)
    builtins.open = counting
    try:
        got = SC._save_sha(S(), "fixture_carrier")
        none = S()
        none.fixture = {"name": "fixture_carrier", "sha256": None, "could_not_look": "no file"}
        got_none = SC._save_sha(none, "fixture_carrier")
    finally:
        builtins.open = real
    assert got == "ab" * 32, got
    assert got_none is None, got_none
    assert opened == [], opened


def main():
    checks = (t_equal_traces_compare_equal, t_track_or_tap_difference_names_tick_and_value, t_wall_time_only_is_no_difference,
              t_act_result_names_tick_and_both_values, t_valid_comparison_stands_until_a_divergence,
              t_missing_tick_range_is_could_not_compare, t_render_handles_missing_ticks_and_zero_n_never_counts,
              t_replay_is_never_a_sample, t_runs_not_from_one_save_are_refused,
              t_run_whose_rand_was_not_written_back_is_refused, t_save_identity_is_the_sessions_one_reading)
    passed = 0
    for check in checks:
        try:
            check()
        except Exception as e:  # noqa: BLE001 - a crash of a check is its failure, named
            print("FAIL %s: %s: %s" % (check.__name__, type(e).__name__, e))
        else:
            passed += 1
            print("PASS %s" % check.__name__)
    print("selftest_scene_compare: %d checks passed" % passed)
    return int(passed != len(checks))


if __name__ == "__main__":
    raise SystemExit(main())
