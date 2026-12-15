#!/usr/bin/env python3
"""Tests of scene_speed_pair.py (one scene at speed 1 and at the fastest speed, compared run by run and reading by reading).

Promises: (1) a pair AGREES only when every reading is equal in verdict and every run's trace is EQUAL on the same plan of runs;
(2) a reading whose verdict differs, or a trace that diverges, DIFFERS the pair and names the reading or the tick; (3) a difference
of evidence text alone (same verdicts, same traces) is named and does not decide; (4) no reading, or a trace that cannot be read,
is COULD NOT LOOK, never AGREES; (5) the fast visit is given the speed 1 visit's random states, in order, and the extra visits
that tell the speed from the scene's own spread are given the same states, each pair of visits is compared, and two visits of one
speed that diverge count as the scene's own spread; (6) range_live's `--pair` records the cast's cell and job and keeps
each run's trace path and random state; (7) `record --scene` writes only the named scenes, each of which must AGREE, keeps the
other rows, leaves a scene with no row at speed 1, and carries the speed-1 readings that after_visit holds a later fast visit to.
Item RIMMANDRAKE_COMPARE_UTILITYCREATURES_LIVE_SCENES_AT_SPEED_1."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene_speed_pair as P  # noqa: E402
import selftest_scene_compare as T  # noqa: E402


def row(readings, runs=None, wall=5.0):
    return dict(readings=readings, runs=runs or [], wall_seconds=wall)


def rd(**evidence):
    return {"value": "PASS", "evidence": {k: v for k, v in evidence.items()}}


def run(i, trace, ticks=5):
    return dict(speed="Normal", ticks=ticks, tick_from=T.T0 + i * 100, trace=trace)


class Readings(unittest.TestCase):
    def test_equal_readings_have_no_difference(self):
        a = row({"b": rd(s={"verdict": "PASS", "evidence": "n=3"})})
        c = P.compare_readings(a, a)
        self.assertEqual((c["n"], c["verdict_diffs"], c["detail_diffs"]), (1, [], []))

    def test_a_verdict_that_differs_is_named_with_both_readings(self):
        a = row({"b": rd(s={"verdict": "PASS", "evidence": "n=3"})})
        f = row({"b": rd(s={"verdict": "FAIL", "evidence": "n=3"})})
        c = P.compare_readings(a, f)
        self.assertEqual([d["key"] for d in c["verdict_diffs"]], ["b.s"])
        self.assertIn("PASS", c["verdict_diffs"][0]["slow"])
        self.assertIn("FAIL", c["verdict_diffs"][0]["fast"])

    def test_evidence_that_is_the_text_of_a_dict_is_read_selector_by_selector(self):
        a = row({"b": {"value": "PASS", "evidence": str({"x.s": {"verdict": "PASS", "evidence": "n=3"}})}})
        f = row({"b": {"value": "PASS", "evidence": str({"x.s": {"verdict": "FAIL", "evidence": "n=3"}})}})
        self.assertEqual([d["key"] for d in P.compare_readings(a, f)["verdict_diffs"]], ["b.x.s"])

    def test_other_evidence_under_one_verdict_is_a_detail_difference(self):
        a = row({"b": rd(s={"verdict": "PASS", "evidence": "n=3"})})
        f = row({"b": rd(s={"verdict": "PASS", "evidence": "n=4"})})
        c = P.compare_readings(a, f)
        self.assertEqual((len(c["verdict_diffs"]), len(c["detail_diffs"])), (0, 1))


class Pair(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def trace(self, name, **kw):
        path = os.path.join(self.dir.name, name)
        with open(path, "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in T.trace(**kw)))
        return path

    def test_equal_traces_and_readings_agree(self):
        r = [run(0, self.trace("a"))]
        rows = row({"b": rd(s={"verdict": "PASS"})}, r)
        runs = P.compare_runs(r, [run(0, self.trace("b"))])
        v, why = P.classify(P.compare_readings(rows, rows), runs)
        self.assertEqual(v, P.AGREES, why)

    def test_a_diverging_trace_differs_and_names_the_tick(self):
        r = [run(0, self.trace("a"))]
        runs = P.compare_runs(r, [run(0, self.trace("b", hp=(100, 100, 100, 90, 70, 70)))])
        rows = row({"b": rd(s={"verdict": "PASS"})}, r)
        v, why = P.classify(P.compare_readings(rows, rows), runs)
        self.assertEqual(v, P.DIFFERS)
        self.assertIn("tick offset 4", why)

    def test_only_the_second_run_diverges(self):
        start = T.T0 + 100
        slow = [run(0, self.trace("a1")), run(1, self.trace("a2", start=start))]
        fast = [run(0, self.trace("b1")), run(1, self.trace("b2", start=start, hp=(100, 100, 100, 90, 70, 70)))]
        readings = {"b": rd(s={"verdict": "PASS"})}
        compared = P.compare_readings(row(readings, slow), row(readings, fast))
        verdict, why = P.classify(compared, P.compare_runs(slow, fast))
        self.assertEqual(verdict, P.DIFFERS, why)
        self.assertIn("run 2, tick offset 4", why)

    def test_a_verdict_difference_differs_even_when_traces_agree(self):
        r = [run(0, self.trace("a"))]
        runs = P.compare_runs(r, [run(0, self.trace("b"))])
        v, why = P.classify(P.compare_readings(row({"b": rd(s={"verdict": "PASS"})}), row({"b": rd(s={"verdict": "FAIL"})})), runs)
        self.assertEqual(v, P.DIFFERS)
        self.assertIn("b.s", why)

    def test_the_first_run_whose_plan_differs_is_named(self):
        a = [run(0, self.trace("a")), run(1, self.trace("a2"))]
        b = [run(0, self.trace("b")), dict(run(1, self.trace("b2")), ticks=9)]
        self.assertEqual(P.compare_runs(a, b)["first_plan_difference"], 2)
        self.assertIsNone(P.compare_runs(a, a)["first_plan_difference"])
        self.assertEqual(P.compare_runs(a, b[:1])["first_plan_difference"], 2)

    def test_a_different_plan_of_runs_differs(self):
        a = [run(0, self.trace("a")), run(1, self.trace("a2"))]
        runs = P.compare_runs(a, [run(0, self.trace("b"))])
        rows = row({"b": rd(s={"verdict": "PASS"})})
        self.assertEqual(P.classify(P.compare_readings(rows, rows), runs)[0], P.DIFFERS)

    def test_no_reading_or_a_missing_trace_is_could_not_look(self):
        self.assertEqual(P.classify(P.compare_readings(row({}), row({})), P.compare_runs([], []))[0], P.COULD_NOT)
        r = [run(0, os.path.join(self.dir.name, "gone"))]
        rows = row({"b": rd(s={"verdict": "PASS"})}, r)
        self.assertEqual(P.classify(P.compare_readings(rows, rows), P.compare_runs(r, r))[0], P.COULD_NOT)


class Visits(unittest.TestCase):
    def test_the_fast_visit_gets_the_slow_visits_states_and_the_extra_visits_get_none(self):
        calls = []

        def visit(mod, game, scene, speed, out_dir, tag, rands=None):
            calls.append((speed, tag, None if rands is None else json.load(open(rands))))
            n = 2
            runs = [dict(speed=speed, ticks=5, tick_from=1000 + 100 * i, trace=None, rand_start=str(111 + i)) for i in range(n)]
            verdict = "PASS" if speed == "Normal" or tag != "pair" else "FAIL"
            return {"state": "COMPLETE", "scenes": {"sc": row({"b": rd(s={"verdict": verdict})}, runs)}}, 3.0, ""

        with tempfile.TemporaryDirectory() as d:
            rec = P.run_pair("M", "G", "sc", "Ultrafast", d, extra=1, visit=visit)
        self.assertEqual(calls[0], ("Normal", "pair", []))
        self.assertEqual(calls[1], ("Ultrafast", "pair", ["111", "112"]))
        self.assertTrue(all(c[2] == ["111", "112"] for c in calls[2:]))
        self.assertEqual(len(calls), 4)
        self.assertEqual(rec["verdict"], P.DIFFERS)
        self.assertEqual(rec["pinned_runs"], 2)
        self.assertIn("spread", rec)
        self.assertEqual(len(rec["spread"]["matrix"]["pairs"]), 6)

    def test_a_visit_with_no_reading_is_could_not_look(self):
        with tempfile.TemporaryDirectory() as d:
            rec = P.run_pair("M", "G", "sc", "Ultrafast", d, visit=lambda *a, **k: (None, 1.0, "boom"))
        self.assertEqual(rec["verdict"], P.COULD_NOT)


class Matrix(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def visit(self, name, **kw):
        path = os.path.join(self.dir.name, name)
        with open(path, "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in T.trace(**kw)))
        return row({"b": rd(s={"verdict": "PASS", "evidence": name})}, [run(0, path)])

    def test_one_speed_that_diverges_within_itself_is_the_scenes_own_spread(self):
        quiet, other = (100, 100, 100, 90, 90, 80), (100, 100, 100, 90, 70, 70)
        items = [("a", "Normal", self.visit("a1", hp=quiet)), ("b", "Normal", self.visit("a2", hp=other)),
                 ("c", "Ultra", self.visit("c1", hp=quiet)), ("d", "Ultra", self.visit("c2", hp=other))]
        m = P.matrix(items)
        self.assertEqual(len(m["pairs"]), 6)
        self.assertEqual((m["summary"]["same_speed"]["pairs"], m["summary"]["same_speed"]["diverging"]), (2, 2))
        self.assertEqual((m["summary"]["cross_speed"]["pairs"], m["summary"]["cross_speed"]["diverging"]), (4, 2))
        self.assertEqual(m["summary"]["same_speed"]["with_verdict_diff"], 0)

    def test_the_evidence_that_differs_is_listed_per_visit(self):
        items = [("a", "Normal", self.visit("a1")), ("b", "Ultra", self.visit("b1"))]
        ev = P.evidence_values(items)
        self.assertEqual(ev["b.s"], {"a": "a1", "b": "b1"})


class Analyze(unittest.TestCase):
    def write(self, d, tag, speed, hp, verdict="PASS", run_count=1):
        trace = os.path.join(d, "t_%s_%s.jsonl" % (tag, speed))
        with open(trace, "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in T.trace(hp=hp)))
        runs = [run(i, trace) for i in range(run_count)]
        out = {"state": "COMPLETE", "scenes": {"sc": row({"b": rd(s={"verdict": verdict, "evidence": "x"})}, runs)}}
        with open(os.path.join(d, "sc_%s_%s.out" % (tag, speed)), "w") as f:
            f.write(json.dumps(out, indent=2) + "\n--- stderr ---\n")

    def test_an_extra_run_only_at_the_fast_speed_keeps_the_pair_different(self):
        quiet = (100, 100, 100, 90, 90, 80)
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "pair", "Normal", quiet)
            self.write(d, "ctl", "Normal", quiet)
            self.write(d, "pair", "Ultrafast", quiet, run_count=2)
            rec = P.analyze("sc", d)
            self.assertEqual(rec["raw"]["verdict"], P.DIFFERS)
            self.assertEqual(rec["final"][0], P.DIFFERS, rec["final"])

    def test_a_pair_that_diverges_as_much_within_one_speed_is_agrees_by_spread_and_a_speed_only_divergence_differs(self):
        quiet, other = (100, 100, 100, 90, 90, 80), (100, 100, 100, 90, 70, 70)
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "pair", "Normal", quiet)
            self.write(d, "pair", "Ultrafast", other)
            self.write(d, "ctl", "Normal", other)
            json.dump(dict(verdict="DIFFERS", why="raw"), open(os.path.join(d, "sc_pair.json"), "w"))
            rec = P.analyze("sc", d)
            self.assertEqual(rec["final"][0], "AGREES", rec["final"])
            os.remove(os.path.join(d, "sc_ctl_Normal.out"))
            self.write(d, "ctl", "Normal", quiet)
            rec = P.analyze("sc", d)
            self.assertEqual(rec["final"][0], "DIFFERS", rec["final"])
            self.assertEqual(rec["matrix"]["summary"]["same_speed"]["diverging"], 0)

    def test_a_claim_that_reads_otherwise_at_the_fast_speed_differs_whatever_the_traces_say(self):
        quiet = (100, 100, 100, 90, 90, 80)
        with tempfile.TemporaryDirectory() as d:
            self.write(d, "pair", "Normal", quiet)
            self.write(d, "pair", "Ultrafast", quiet, verdict="FAIL")
            json.dump(dict(verdict="DIFFERS", why="raw"), open(os.path.join(d, "sc_pair.json"), "w"))
            self.assertEqual(P.analyze("sc", d)["final"][0], "DIFFERS")


class Final(unittest.TestCase):
    def rec(self, same, cross, claims=None, verdict="DIFFERS", rates=None):
        part = lambda runs, vd=0: dict(pairs=max(1, len(runs)), diverging=len(runs), with_verdict_diff=vd, first_runs=runs)
        summary = dict(same_speed=part(same), cross_speed=part(cross))
        return dict(verdict=verdict, why="w", spread=dict(matrix=dict(summary=summary, pairs=[]), claims=dict(why="c", not_agreeing=claims or {}, rates=rates or {})))

    def test_a_raw_agree_or_a_difference_with_no_spread_stands(self):
        self.assertEqual(P.final_verdict(dict(verdict="AGREES", why="x")), ("AGREES", "x"))
        self.assertEqual(P.final_verdict(dict(verdict="DIFFERS", why="x"))[0], "DIFFERS")

    def test_one_speed_that_diverges_as_early_as_the_two_speeds_is_the_scenes_own_spread(self):
        self.assertEqual(P.final_verdict(self.rec([2], [2, 4]))[0], "AGREES")

    def test_the_speeds_diverging_where_one_speed_does_not_is_the_speed(self):
        v, why = P.final_verdict(self.rec([], [2, 4]))
        self.assertEqual(v, "DIFFERS")

    def test_a_claim_that_reads_otherwise_at_the_fast_speed_is_the_speed(self):
        claims = {"c": dict(verdict="DIFFER", slow=["PASS"], fast=["FAIL"], why="w")}
        self.assertEqual(P.final_verdict(self.rec([2], [2], claims))[0], "DIFFERS")

    def test_a_claim_that_reads_both_ways_at_one_speed_is_not_a_difference_of_speed(self):
        claims = {"c": dict(verdict="UNDECIDED", slow=["FAIL", "PASS"], fast=["PASS"], why="w")}
        self.assertEqual(P.final_verdict(self.rec([2], [2], claims))[0], "AGREES")


    def test_a_claim_that_fails_more_often_at_the_fast_speed_keeps_speed_1_even_when_speed_1_fails_it_too(self):
        claims = {"c": dict(verdict="UNDECIDED", slow=["FAIL", "PASS"], fast=["FAIL"], why="w")}
        worse = {"c": {"slow": [1, 3], "fast": [3, 3]}}
        v, why = P.final_verdict(self.rec([2], [2], claims, rates=worse))
        self.assertEqual(v, "DIFFERS")
        self.assertIn("3 of 3 fastest-speed visits and 1 of 3 speed-1 visits", why)

    def test_a_claim_that_fails_as_often_at_both_speeds_is_the_scenes_own_flake(self):
        claims = {"c": dict(verdict="UNDECIDED", slow=["FAIL", "PASS"], fast=["FAIL", "PASS"], why="w")}
        same = {"c": {"slow": [1, 3], "fast": [1, 3]}}
        self.assertEqual(P.final_verdict(self.rec([2], [2], claims, rates=same))[0], "AGREES")
        self.assertEqual(P.rates([dict(speed="Normal", claims={"c": "FAIL", "d": "PASS"}), dict(speed="Ultrafast", claims={"c": "PASS", "d": "PASS"})]),
                         {"c": {"slow": [1, 1], "fast": [0, 1]}})


class Record(unittest.TestCase):
    def rec(self, verdict="AGREES"):
        return dict(verdict=verdict, why="w", slow_visit=dict(scene_wall_s=100.0), fast_visit=dict(scene_wall_s=30.0))

    def test_all_scenes_agreeing_write_a_record_that_declares_the_fast_speed_on_the_key_now(self):
        import scene_speed
        out = P.speeds_record("M", {"a": self.rec(), "b": self.rec()}, {"a": "ka", "b": "kb"}, "Ultrafast")
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "design", "concepts", "M", "version"))
            with open(scene_speed.path(d, "M"), "w") as f:
                json.dump(out, f)
            self.assertEqual(scene_speed.declared_speeds(d, "M"), {"a": "Ultrafast", "b": "Ultrafast"})
        self.assertEqual(out["scenes"]["a"]["seconds"]["saved_per_visit"], 70.0)

    def test_one_scene_that_does_not_agree_or_is_missing_writes_nothing(self):
        keys = {"a": "ka", "b": "kb"}
        self.assertIsNone(P.speeds_record("M", {"a": self.rec(), "b": self.rec("DIFFERS")}, keys, "Ultrafast"))
        self.assertIsNone(P.speeds_record("M", {"a": self.rec()}, keys, "Ultrafast"))
        self.assertIsNone(P.speeds_record("M", {}, keys, "Ultrafast"))


class RecordSubset(unittest.TestCase):
    """`record --scene S ...`: only the named scenes are written, each must AGREE, a scene not named keeps speed 1, and the row
    carries the speed-1 readings of every visit so that a later fast visit that reads otherwise sets it aside (after_visit)."""
    def rec(self, verdict="AGREES"):
        return dict(verdict=verdict, why="w", slow_visit=dict(scene_wall_s=100.0), fast_visit=dict(scene_wall_s=30.0))

    def root(self, d, prior=None):
        import scene_speed
        os.makedirs(os.path.join(d, "design", "concepts", "M", "version"), exist_ok=True)
        if prior is not None:
            with open(scene_speed.path(d, "M"), "w") as f:
                json.dump(prior, f)
        return d

    def test_a_subset_writes_only_the_named_scenes_and_a_scene_not_named_plays_at_speed_1(self):
        import scene_speed
        keys = {"a": "ka", "b": "kb", "c": "kc"}
        out = P.speeds_record("M", {"a": self.rec(), "b": self.rec(), "c": self.rec("DIFFERS")}, keys, "Ultrafast", names=["a", "b"])
        self.assertEqual(sorted(out["scenes"]), ["a", "b"])
        with tempfile.TemporaryDirectory() as d:
            self.root(d, out)
            self.assertEqual(scene_speed.declared_speeds(d, "M"), {"a": "Ultrafast", "b": "Ultrafast"})

    def test_a_subset_refuses_a_named_scene_that_does_not_agree_has_no_record_or_is_not_in_the_range(self):
        keys = {"a": "ka", "b": "kb", "c": "kc"}
        recs = {"a": self.rec(), "c": self.rec("DIFFERS")}
        self.assertIsNone(P.speeds_record("M", recs, keys, "Ultrafast", names=["a", "c"]))
        self.assertIsNone(P.speeds_record("M", recs, keys, "Ultrafast", names=["a", "b"]))
        self.assertIsNone(P.speeds_record("M", recs, keys, "Ultrafast", names=["a", "zz"]))
        self.assertIsNone(P.speeds_record("M", recs, keys, "Ultrafast", names=[]))

    def test_the_rows_of_scenes_not_named_stand_and_a_named_row_is_replaced(self):
        prior = dict(schema=1, mod="M", scenes={"d": dict(verdict="AGREE", speed="Ultrafast", why="old"),
                                                 "a": dict(verdict="AGREE", speed="Superfast", why="old")})
        out = P.speeds_record("M", {"a": self.rec()}, {"a": "ka", "d": "kd"}, "Ultrafast", names=["a"], prior=prior)
        self.assertEqual(out["scenes"]["d"], prior["scenes"]["d"])
        self.assertEqual((out["scenes"]["a"]["speed"], out["scenes"]["a"]["why"]), ("Ultrafast", "w"))

    def write_out(self, d, scene, tag, speed, value):
        out = {"state": "COMPLETE", "scenes": {scene: row({"bar1": {"value": value, "evidence": "x"}, "bar2": {"value": "PASS"}})}}
        with open(os.path.join(d, "%s_%s_%s.out" % (scene, tag, speed)), "w") as f:
            f.write("load lines\n" + json.dumps(out, indent=2) + "\n--- stderr ---\n")

    def test_record_from_the_saved_visits_writes_the_named_rows_and_their_speed_1_readings_guard_a_later_fast_visit(self):
        import scene_speed
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as out_dir:
            self.root(root)
            for scene, final in (("a", "AGREES"), ("c", "DIFFERS")):
                with open(os.path.join(out_dir, "%s_pair.json" % scene), "w") as f:
                    json.dump(dict(self.rec("DIFFERS"), game="G"), f)
                with open(os.path.join(out_dir, "%s_final.json" % scene), "w") as f:
                    json.dump(dict(final=[final, "read over every visit"]), f)
                for tag in ("pair", "extra1"):
                    self.write_out(out_dir, scene, tag, "Normal", "PASS")
                    self.write_out(out_dir, scene, tag, "Ultrafast", "PASS")
            keys = {"a": "ka", "c": "kc"}
            rec, msg = P.record(root, "M", keys, out_dir, "Ultrafast", names=["c"])
            self.assertIsNone(rec, msg)
            self.assertFalse(os.path.exists(scene_speed.path(root, "M")))
            rec, msg = P.record(root, "M", keys, out_dir, "Ultrafast", names=["a"])
            self.assertIsNotNone(rec, msg)
            self.assertEqual(scene_speed.declared_speeds(root, "M"), {"a": "Ultrafast"})
            claims = rec["scenes"]["a"]["claims"]
            self.assertEqual(claims["a.bar1"]["slow"], ["PASS"])
            self.assertEqual(scene_speed.unmeasured(root, "M", {"scenes": [{"name": "a", "bars": ["bar1", "bar2"]}]}), {})
            fast = {"state": "COMPLETE", "scenes": {"a": {"readings": {"bar1": {"value": "FAIL"}, "bar2": {"value": "PASS"}}}}}
            notes = scene_speed.after_visit(root, "M", fast, {"a": "Ultrafast"})
            self.assertTrue(any("SET ASIDE" in n for n in notes), notes)
            self.assertEqual(scene_speed.declared_speeds(root, "M"), {})

    def test_the_whole_mod_form_still_needs_every_scene(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as out_dir:
            self.root(root)
            with open(os.path.join(out_dir, "a_pair.json"), "w") as f:
                json.dump(self.rec(), f)
            rec, msg = P.record(root, "M", {"a": "ka", "b": "kb"}, out_dir, "Ultrafast")
            self.assertIsNone(rec)
            self.assertIn("NOT WRITTEN", msg)


class RangeLive(unittest.TestCase):
    def test_pair_visit_keeps_each_runs_trace_and_random_start_in_order(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        import range_live
        import scene_range

        def read(session, data):
            session.run(until=5, limit=5)
            session.run(until=5, limit=5)
            return {"b": rd(s={"verdict": "PASS"})}

        with tempfile.TemporaryDirectory() as d:
            expected = [(os.path.join(d, "first.jsonl"), "111"), (os.path.join(d, "second.jsonl"), "222")]
            results = []
            for path, rand in expected:
                with open(path, "w") as f:
                    for event in T.trace(rand=rand):
                        f.write(json.dumps(event) + "\n")
                results.append(SimpleNamespace(trace=path))

            driver = range_live.LibraryDriver(SimpleNamespace(run=Mock(side_effect=results)), {})
            driver.pair = {"rands": []}
            driver.modules["sc"] = SimpleNamespace(read=read)
            driver.quiet = lambda scene: None
            driver.refresh_environment = lambda: None
            spec = dict(scenes=[dict(name="sc", bars=["b"])], null_ticks=1)
            record = dict(save="test", saved={}, staged={"sc": dict(aliases={}, data={})})
            with patch.object(scene_range, "record_reading", return_value={"state": "FIXTURE_READY"}), \
                    patch.object(scene_range, "restore_range", return_value={"state": "PASS"}):
                out = scene_range.visit(driver, spec, "same", record)
            runs = out["scenes"]["sc"]["runs"]
            self.assertEqual([(r.get("trace"), r.get("rand_start")) for r in runs], expected)

    def test_pair_probes_record_cell_and_job_per_pawn(self):
        import range_live
        t = range_live.pair_probes(["thing:12", "34"])
        self.assertEqual([x.name for x in t], ["12/x", "12/z", "12/job", "34/x", "34/z", "34/job"])
        self.assertEqual(t[2].probe, {"p": "pawn.job", "pawn": "12", "f": "def"})

    def test_a_pair_visit_with_no_rands_file_writes_none_back_and_a_file_lists_them_in_order(self):
        import range_live
        self.assertEqual(range_live.read_pair_rands(None), [])
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.json")
            with open(p, "w") as f:
                json.dump(["5", 6], f)
            self.assertEqual(range_live.read_pair_rands(p), ["5", "6"])

    def test_open_rand_reads_the_open_record_and_says_none_for_an_unreadable_trace(self):
        import range_live
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.jsonl")
            open(p, "w").write("".join(json.dumps(r) + "\n" for r in T.trace(rand="777")))
            self.assertEqual(range_live.open_rand(p), "777")
            self.assertIsNone(range_live.open_rand(os.path.join(d, "none")))


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=1).result
    if result.wasSuccessful():
        print("PASS scene speed pair")
    sys.exit(0 if result.wasSuccessful() else 1)
