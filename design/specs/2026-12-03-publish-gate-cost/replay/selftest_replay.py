#!/usr/bin/env python3
"""Tests of replay.py: the queue rules on small fixtures with known answers, and the study's own check (the replay
reproduces the past within the error that answer.md states, and goes red on a planted wrong slot count).

    python3 design/specs/2026-12-03-publish-gate-cost/replay/selftest_replay.py
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay as R  # noqa: E402

A, S = "Archmagi", "SteveDesktop"


def pub(i, m, t, hold=0.0, wide=True, checks=(), run="r"):
    return {"id": i, "m": m, "t0": t, "request": t, "hold": hold, "wide": wide, "wait": 0.0, "measured": True,
            "noop": False, "run": run, "checks": list(checks), "check_wait": 0.0}


def one(m, t, p=None):
    return 1


class Queue(unittest.TestCase):
    def test_makespan_six_workers_in_order(self):
        self.assertEqual(R.makespan([10] * 7), 20)
        self.assertEqual(R.makespan([30, 1, 1, 1, 1, 1, 1]), 30)
        self.assertEqual(R.makespan([]), 0.0)

    def test_fifo_one_slot(self):
        ps = [pub(0, S, 0, 10), pub(1, S, 1, 10), pub(2, S, 2, 10)]
        got, _p, _w = R.replay(ps, one)
        self.assertEqual([got[i]["wait"] for i in range(3)], [0, 9, 18])

    def test_reach_rule_a_wider_waiter_takes_the_new_slot(self):
        slots = lambda m, t, p=None: 1 if t < 5 else 2
        ps = [pub(0, S, 0, 100), pub(1, S, 1, 10), pub(2, S, 6, 10)]
        got, _p, _w = R.replay(ps, slots)
        self.assertEqual(got[1]["wait"], 99)       # began under one slot: keeps slot 0 in its order
        self.assertEqual(got[2]["wait"], 0)        # began under two: takes slot 1 at once

    def test_seed_holds_the_slot_until_the_first_take(self):
        got, _p, _w = R.replay([pub(0, S, 0, 10)], one, seed={S: [50]})
        self.assertEqual(got[0]["wait"], 50)

    def test_a_waiter_that_leaves_holds_nothing(self):
        ps = [pub(0, S, 0, 100), pub(1, S, 1, 100), pub(2, S, 2, 10)]
        got, _p, _w = R.replay(ps, one, leave={1: 30})
        self.assertTrue(got[1]["left"])
        self.assertEqual(got[1]["wait"], 29)
        self.assertEqual(got[2]["wait"], 98)

    def test_free_slot_routing_sends_a_waiter_to_the_free_machine(self):
        slots = lambda m, t, p=None: 1
        ps = [pub(0, S, 0, 100), pub(1, S, 1, 100)]
        got, _p, _w = R.replay(ps, slots, route=R.route_free_slot(slots))
        self.assertEqual(got[1]["m"], A)
        self.assertEqual(got[1]["wait"], 0)

    def test_level2_holders_share_the_machine_check_slots(self):
        chk = [("pipeline check", "t%d" % i, 10.0) for i in range(6)]
        ps = [pub(0, A, 0, wide=True, checks=chk), pub(1, A, 0, wide=True, checks=chk)]
        old = dict(R.CHECK_SLOTS)
        R.CHECK_SLOTS[A] = 6
        try:
            got, peak, wanted = R.replay(ps, lambda m, t, p=None: 2, checks=True)
        finally:
            R.CHECK_SLOTS.clear()
            R.CHECK_SLOTS.update(old)
        holds = sorted(got[i]["release"] - got[i]["acquire"] for i in range(2))
        self.assertEqual(holds, [10, 20])          # six check slots, twelve checks wanted
        self.assertEqual((peak[A], wanted[A]), (6, 12))


class ThePast(unittest.TestCase):
    """The study's own check: the bound named in answer.md. It reads the committed records.json.gz."""
    @classmethod
    def setUpClass(cls):
        cls.recs = R.load()

    def rows(self):
        pubs, _gap = R.prepare(self.recs)
        got, _p, _w = R.replay(pubs, R.real_slots, seed=R.seeds(pubs))
        return {m: R.errors(pubs, got, m) for m in R.MACHINES}

    def test_reproduces_the_measured_wait_hours(self):
        e = self.rows()
        self.assertLess(abs(e[S]["rel"]), 0.10, e[S])   # SteveDesktop: total wait hours within 10 percent
        self.assertLess(abs(e[A]["rel"]), 0.30, e[A])   # Archmagi: within 30 percent

    def test_red_on_a_planted_wrong_slot_count(self):
        real = R.real_slots
        R.real_slots = lambda m, t, p=None: 2      # planted: SteveDesktop had two slots all day
        try:
            e = self.rows()
        finally:
            R.real_slots = real
        self.assertGreater(abs(e[S]["rel"]), 0.10, e[S])


if __name__ == "__main__":
    unittest.main(verbosity=1)
