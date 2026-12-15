#!/usr/bin/env python3
"""Tests of scene_speed.py (which scenes play at the fastest speed) and of the range driver's use of its record.

Promises: (1) a scene AGREEs only when every claim reads the same at both speeds in at least five runs of each; (2) a claim the two
speeds read differently is named, with both readings, and DIFFERs the scene; (3) a claim that reads both ways at one speed, or
too few runs, is UNDECIDED, never AGREE; (4) a scene plays at the fastest speed while its record says AGREE, whatever the record's
key (the key is provenance only), until the record is set aside by recorded evidence; (5) only a speed that came from such a record
sets the receipt's `compared` mark, so an explicit --speed run counts for no bar; (6) `set-aside` needs its evidence in words, and a
later COMPLETE fast visit of a declared scene that reads a measured claim otherwise than speed 1 read it sets the record aside by
itself, with that reading as its evidence; (7) a claim the record never measured is named UNMEASURED for that claim only: the scene
still plays at the fast speed; (8) `compare` of one scene keeps the other scenes' records.
Items RIMMANDRAKE_COMPARE_LIVE_SCENES_AT_SPEED_1_AND_AT_THE, RIMMANDRAKE_A_SCENE_SPEED_COMPARISON_STANDS_UNTIL_CONCRETE."""
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene_speed as SS  # noqa: E402


def runs(slow, fast, n=5, claim="c1"):
    """n runs at each speed; slow and fast: the reading of `claim` (a list of n readings or one reading for all)."""
    out = []
    for speed, vals in (("Normal", slow), ("Ultrafast", fast)):
        vals = vals if isinstance(vals, list) else [vals] * n
        for i, v in enumerate(vals):
            out.append(dict(speed=speed, claims={claim: v, "c2": "PASS"}, wall_s=100.0 if speed == "Normal" else 10.0, ticks=3000))
    return out


class Decide(unittest.TestCase):
    def test_same_reading_everywhere_agrees(self):
        d = SS.decide(runs("PASS", "PASS"))
        self.assertEqual(d["verdict"], SS.AGREE)

    def test_a_claim_that_reads_otherwise_at_the_fast_speed_differs_and_is_named(self):
        d = SS.decide(runs("PASS", "FAIL"))
        self.assertEqual(d["verdict"], SS.DIFFER)
        self.assertEqual(d["claims"]["c1"]["slow"], ["PASS"])
        self.assertEqual(d["claims"]["c1"]["fast"], ["FAIL"])
        self.assertIn("c1", d["why"])
        self.assertEqual(d["claims"]["c2"]["verdict"], SS.AGREE)

    def test_unread_at_the_fast_speed_differs_from_pass(self):
        d = SS.decide(runs("PASS", "UNMEASURED"))
        self.assertEqual(d["verdict"], SS.DIFFER)

    def test_a_claim_that_reads_both_ways_at_one_speed_is_undecided(self):
        d = SS.decide(runs(["PASS", "FAIL", "PASS", "PASS", "PASS"], "PASS"))
        self.assertEqual(d["verdict"], SS.UNDECIDED)
        d = SS.decide(runs("PASS", ["PASS", "PASS", "FAIL", "PASS", "PASS"]))
        self.assertEqual(d["verdict"], SS.UNDECIDED)

    def test_fewer_than_five_runs_of_a_speed_is_undecided_not_agree(self):
        d = SS.decide(runs("PASS", "PASS", n=4))
        self.assertEqual(d["verdict"], SS.UNDECIDED)
        self.assertIn("4 runs", d["why"])

    def test_a_differing_claim_beats_a_short_run_count_only_when_enough_runs_looked(self):
        self.assertEqual(SS.decide(runs("PASS", "FAIL", n=3))["verdict"], SS.UNDECIDED)

    def test_no_claim_read_is_undecided(self):
        self.assertEqual(SS.decide([])["verdict"], SS.UNDECIDED)
        self.assertEqual(SS.decide([dict(speed="Normal", claims={})] * 5 + [dict(speed="Ultrafast", claims={})] * 5)["verdict"], SS.UNDECIDED)

    def test_a_claim_read_at_one_speed_only_is_undecided(self):
        rs = runs("PASS", "PASS")
        for r in rs:
            if r["speed"] == "Ultrafast":
                del r["claims"]["c1"]
        d = SS.decide(rs)
        self.assertEqual(d["claims"]["c1"]["verdict"], SS.UNDECIDED)
        self.assertEqual(d["verdict"], SS.UNDECIDED)

    def test_unmeasured_at_both_speeds_in_every_run_agrees(self):
        self.assertEqual(SS.decide(runs("UNMEASURED", "UNMEASURED"))["claims"]["c1"]["verdict"], SS.AGREE)


class Row(unittest.TestCase):
    def test_one_unread_fast_visit_keeps_speed_one(self):
        rs = runs("PASS", "PASS")
        rs[-1]["claims"].clear()
        row = SS.scene_row(rs, "key1")
        self.assertEqual(row["verdict"], SS.UNDECIDED)
        self.assertEqual(row["speed"], SS.SLOW)

    def test_one_missing_claim_leaves_other_claims_decidable(self):
        rs = runs("PASS", "PASS")
        del rs[0]["claims"]["c1"]
        decision = SS.decide(rs)
        self.assertEqual(decision["claims"]["c1"]["verdict"], SS.UNDECIDED)
        self.assertEqual(decision["claims"]["c2"]["verdict"], SS.AGREE)

    def test_seconds_saved_and_the_declared_speed(self):
        row = SS.scene_row(runs("PASS", "PASS"), "key1")
        self.assertEqual(row["verdict"], SS.AGREE)
        self.assertEqual(row["speed"], "Ultrafast")
        self.assertEqual(row["seconds"], dict(slow=100.0, fast=10.0, saved_per_visit=90.0))

    def test_a_scene_that_does_not_agree_stays_at_speed_one(self):
        self.assertEqual(SS.scene_row(runs("PASS", "FAIL"), "k")["speed"], "Normal")
        self.assertEqual(SS.scene_row(runs("PASS", "PASS", n=2), "k")["speed"], "Normal")

    def test_a_missing_time_is_none_never_zero(self):
        rs = [dict(r, wall_s=None) for r in runs("PASS", "PASS")]
        s = SS.scene_row(rs, "k")["seconds"]
        self.assertEqual(s, dict(slow=None, fast=None, saved_per_visit=None))

    def test_read_run_takes_claims_ticks_and_wall(self):
        out = dict(state="COMPLETE", scenes=dict(yard=dict(readings=dict(a=dict(value="PASS"), b=dict(value="FAIL"), z="odd"),
                                                          wall_seconds=12.34, runs=[dict(speed="Ultrafast", ticks=500), dict(ticks=None)])))
        r = SS.read_run(out, "Ultrafast", 20.04)
        self.assertEqual(r["claims"], {"yard.a": "PASS", "yard.b": "FAIL", "yard.z": "UNREAD"})
        self.assertEqual((r["ticks"], r["wall_s"], r["scene_wall_s"]), (500, 20.0, 12.3))
        self.assertEqual(SS.read_run(None, "Normal", 1.0)["claims"], {})


class Declared(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, "design", "concepts", "M", "version"))

    def write(self, scenes):
        with open(SS.path(self.root, "M"), "w") as f:
            json.dump(dict(scenes=scenes), f)

    def read(self):
        with open(SS.path(self.root, "M")) as f:
            return json.load(f)

    def test_an_agree_record_declares_its_speed_whatever_its_key(self):
        # His ruling of 2026-12-15: a valid measurement stands; "something changed somewhere" (a new key) does not set it aside.
        self.write(dict(a=dict(verdict="AGREE", speed="Ultrafast", key="k1"), b=dict(verdict="AGREE", speed="Ultrafast", key="old"),
                        c=dict(verdict="DIFFER", speed="Normal", key="k3"), d=dict(verdict="UNDECIDED", speed="Ultrafast", key="k4"),
                        e=dict(verdict="AGREE", speed="Normal", key="k5"), f=dict(verdict="AGREE", speed="Ultrafast")))
        self.assertEqual(SS.declared_speeds(self.root, "M"), dict(a="Ultrafast", b="Ultrafast", f="Ultrafast"))

    def test_a_record_set_aside_declares_nothing(self):
        self.write(dict(a=dict(verdict="AGREE", speed="Ultrafast", key="k1", set_aside=dict(evidence="x", at=1)),
                        b=dict(verdict="AGREE", speed="Ultrafast", key="k2")))
        self.assertEqual(SS.declared_speeds(self.root, "M"), dict(b="Ultrafast"))

    def test_set_aside_needs_evidence_in_words_and_a_recorded_scene(self):
        self.write(dict(a=dict(verdict="AGREE", speed="Ultrafast", key="k1")))
        for empty in ("", "   ", None):
            with self.assertRaises(SS.Refused):
                SS.set_aside(self.root, "M", "a", empty)
        with self.assertRaises(SS.Refused):
            SS.set_aside(self.root, "M", "nope", "a later speed-1 visit read a FAIL")
        self.assertEqual(SS.declared_speeds(self.root, "M"), dict(a="Ultrafast"))
        SS.set_aside(self.root, "M", "a", "a later speed-1 visit read a FAIL", now=lambda: 5.0)
        self.assertEqual(self.read()["scenes"]["a"]["set_aside"], dict(evidence="a later speed-1 visit read a FAIL", at=5.0, by="set-aside"))
        self.assertEqual(SS.declared_speeds(self.root, "M"), {})

    def agree_row(self):
        return dict(verdict="AGREE", speed="Ultrafast", key="k1",
                    claims={"a.x": dict(verdict="AGREE", slow=["PASS"], fast=["PASS"]),
                            "a.y": dict(verdict="AGREE", slow=["FAIL"], fast=["FAIL"])})

    def visit(self, x="PASS", y="FAIL", state="COMPLETE", **more):
        readings = dict(x=dict(value=x), y=dict(value=y))
        readings.update({k: dict(value=v) for k, v in more.items()})
        return dict(state=state, scenes=dict(a=dict(readings=readings)))

    def test_a_fast_visit_that_reads_a_claim_otherwise_sets_the_record_aside(self):
        self.write(dict(a=self.agree_row()))
        notes = SS.after_visit(self.root, "M", self.visit(x="FAIL"), dict(a="Ultrafast"), now=lambda: 7.0)
        aside = self.read()["scenes"]["a"]["set_aside"]
        self.assertEqual(aside["by"], "a fast visit")
        self.assertIn("a.x", aside["evidence"])
        self.assertIn("FAIL", aside["evidence"])
        self.assertTrue(any("SET ASIDE" in n for n in notes))
        self.assertEqual(SS.declared_speeds(self.root, "M"), {})

    def test_a_fast_visit_that_unreads_a_measured_claim_sets_the_record_aside(self):
        self.write(dict(a=self.agree_row()))
        SS.after_visit(self.root, "M", self.visit(x="UNMEASURED"), dict(a="Ultrafast"))
        self.assertEqual(SS.declared_speeds(self.root, "M"), {})

    def test_a_fast_visit_that_agrees_or_is_no_real_run_leaves_the_record_standing(self):
        self.write(dict(a=self.agree_row()))
        SS.after_visit(self.root, "M", self.visit(), dict(a="Ultrafast"))                      # same readings
        SS.after_visit(self.root, "M", self.visit(x="FAIL", state="SITE"), dict(a="Ultrafast"))  # not a COMPLETE visit
        SS.after_visit(self.root, "M", self.visit(x="FAIL"), {})                               # the scene was not played fast
        rd = self.visit()
        rd["scenes"]["a"]["readings"]["x"] = dict(note="no value")                            # no reading is no evidence
        SS.after_visit(self.root, "M", rd, dict(a="Ultrafast"))
        self.assertEqual(SS.declared_speeds(self.root, "M"), dict(a="Ultrafast"))
        self.assertNotIn("set_aside", self.read()["scenes"]["a"])

    def test_a_claim_the_record_never_measured_is_unmeasured_for_that_claim_only(self):
        # Decision: the scene still plays at the fast speed; only the new claim is named UNMEASURED (compare --scene measures it).
        self.write(dict(a=self.agree_row()))
        self.assertEqual(SS.unmeasured(self.root, "M", dict(scenes=[dict(name="a", bars=["x", "y", "z"]), dict(name="q", bars=["w"])])),
                         dict(a=["a.z"]))
        notes = SS.after_visit(self.root, "M", self.visit(z="FAIL"), dict(a="Ultrafast"))
        self.assertEqual(SS.declared_speeds(self.root, "M"), dict(a="Ultrafast"))
        self.assertTrue(any("a.z" in n and "UNMEASURED" in n for n in notes))

    def test_no_record_no_speed(self):
        self.assertEqual(SS.declared_speeds(self.root, "M"), {})
        self.assertEqual(SS.declared_speeds(self.root, "Nope"), {})
        with open(SS.path(self.root, "M"), "w") as f:
            f.write("{not json")
        self.assertEqual(SS.declared_speeds(self.root, "M"), {})


class Compare(unittest.TestCase):
    def test_compare_of_one_scene_keeps_the_other_scenes_records(self):
        import range_live
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "design", "concepts", "M", "version"))
        with open(SS.path(root, "M"), "w") as f:
            json.dump(dict(scenes=dict(other=dict(verdict="AGREE", speed="Ultrafast", key="k0"))), f)
        old = (SS.ROOT, range_live.config, range_live.scene_fingerprints)
        try:
            SS.ROOT = root
            range_live.config = lambda r, m: dict(scenes=[dict(name="a"), dict(name="other")])
            range_live.scene_fingerprints = lambda r, m, spec: dict(a="ka", other="kb")
            visit = lambda mod, game, name, speed: dict(speed=speed, claims={"a.x": "PASS"}, wall_s=1.0, state="COMPLETE")
            SS.compare("M", "G", ["a"], 5, visit=visit, now=lambda: 9.0)
        finally:
            SS.ROOT, range_live.config, range_live.scene_fingerprints = old
        with open(SS.path(root, "M")) as f:
            rec = json.load(f)
        self.assertEqual(rec["scenes"]["other"], dict(verdict="AGREE", speed="Ultrafast", key="k0"))
        self.assertEqual((rec["scenes"]["a"]["verdict"], rec["scenes"]["a"]["at"], rec["scenes"]["a"]["game"]), ("AGREE", 9.0, "G"))
        self.assertEqual(SS.declared_speeds(root, "M"), dict(a="Ultrafast", other="Ultrafast"))


class Driver(unittest.TestCase):
    """range_live's driver plays a scene at the declared speed, and only that speed's receipt is marked compared."""

    def session(self):
        spoken = []

        class S(object):
            _aliases = {}
            compared_arms = None

            def run(self, **kw):
                spoken.append((kw.get("speed"), SimpleNamespace(**{}) if False else None))
                return SimpleNamespace(why="hit", tick_from=10, tick=kw["until"] + 10)

        s = S()
        s.spoken = spoken
        return s

    def read(self, driver, name="yard"):
        seen = {}

        def scene_read(s, _state):
            r = s.run(until=100)
            seen["compared"] = s.compared_arms
            return r
        driver.module = lambda row: SimpleNamespace(read=scene_read)
        driver.read(dict(name=name), dict(aliases={}, data={}))
        return seen

    def test_declared_speed_plays_and_marks_compared_then_is_put_back(self):
        import range_live
        s = self.session()
        d = range_live.LibraryDriver(s, {}, declared_speeds=dict(yard="Ultrafast"))
        seen = self.read(d)
        self.assertEqual(s.spoken[0][0], "Ultrafast")
        self.assertEqual(seen["compared"], {"ultrafast"})
        self.assertIsNone(s.compared_arms)
        self.assertEqual(d.run_log, [dict(speed="Ultrafast", tick_from=10, tick_to=110)])

    def test_a_scene_without_a_declaration_plays_at_its_own_speed_unmarked(self):
        import range_live
        s = self.session()
        d = range_live.LibraryDriver(s, {}, declared_speeds=dict(other="Ultrafast"))
        seen = self.read(d)
        self.assertIsNone(s.spoken[0][0])
        self.assertIsNone(seen["compared"])
        self.assertEqual(d.run_log[0]["speed"], "Normal")

    def test_an_explicit_speed_wins_and_is_never_marked_compared(self):
        import range_live
        s = self.session()
        d = range_live.LibraryDriver(s, {}, rehearsal_speed="Ultrafast", declared_speeds=dict(yard="Superfast"))
        seen = self.read(d)
        self.assertEqual(s.spoken[0][0], "Ultrafast")
        self.assertIsNone(seen["compared"])

    def test_explicit_speed_matching_the_declaration_is_unmarked(self):
        import range_live
        s = self.session()
        d = range_live.LibraryDriver(s, {}, rehearsal_speed="Ultrafast", declared_speeds=dict(yard="Ultrafast"))
        seen = self.read(d)
        self.assertEqual(s.spoken[0][0], "Ultrafast")
        self.assertIsNone(seen["compared"])

    def test_marks_carry_compared_only_for_a_compared_arm(self):
        import scene
        sess = scene.Session.__new__(scene.Session)
        sess._deviation, sess._release, sess._map_kind = None, None, None
        self.assertEqual(sess._marks("Ultrafast"), dict(arm="ultrafast"))
        sess.compared_arms = {"ultrafast"}
        self.assertEqual(sess._marks("Ultrafast"), dict(arm="ultrafast", compared=True))
        self.assertEqual(sess._marks("Normal"), dict(arm="reference"))
        self.assertEqual(sess._marks("Superfast"), dict(arm="superfast"))


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=1).result
    if result.wasSuccessful():
        print("PASS scene speed comparison and declared speeds")
    sys.exit(0 if result.wasSuccessful() else 1)
