#!/usr/bin/env python3
"""selftest_vanilla_hold.py: while art:vanilla is held, nothing that repaints the base game's art is drawn, and all else is.

Page: design/specs/2026-12-31-vanilla-hold/boundary.md. A temporary queue, a control store of its own and the mock painter; the doors have their
part in repaint/selftest_vanilla_repaint.py and repaint/selftest_looks.py.

    python3 src/RimMandrake/Utils/artpipe/selftest_vanilla_hold.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import selftest_artpipe as S  # noqa: E402  its queue and its mock painter
import vanilla_hold as H  # noqa: E402  (it also puts rimflow on the path)
import control  # noqa: E402

artpiped = S.artpiped
PIPE = [sys.executable, str(HERE.parents[1] / "rimflow/control.py")]
OWN = ("wish_lamp", "clothes_robe_v1", "bblamp")
HELD = ("bbl_modern_bed_r2", "vrp_0850_ui_paint", "vrp_0851_bench_ban1", "clothes_airwire_v2")


def pipe(*args) -> subprocess.CompletedProcess:
    return subprocess.run([*PIPE, *args], capture_output=True, text=True, timeout=600)


def hold(on: bool) -> None:
    r = pipe("off", H.SCOPE, "--standing", "until the talk about art styles", "--why", "a test") if on else pipe("on", H.SCOPE, "--why", "the talk was held")
    assert r.returncode == 0, r.stdout + r.stderr


def queue(td: str) -> S.Queue:
    q = S.Queue(Path(td))
    for n, name in enumerate(HELD + OWN):
        f = S.make_job(q.pending, name, q.reference, priority=n)           # the held ones come first in the queue
        if name.startswith("clothes_"):
            f.write_text(json.dumps(dict(json.loads(f.read_text()), rimflow_item_id=H.GARMENT_ITEM if name in HELD else "RIMMANDRAKE_MAKE_OUR_OWN_GARMENTS")))
    return q


def names(folder: Path) -> list[str]:
    return sorted(p.stem for p in folder.glob("*.json") if not p.name.endswith(".manifest.json"))


def t_one_command_holds_and_one_lifts():
    S.ok("nothing is held at first", H.why() is None and "nothing stops" in pipe("why", H.SCOPE).stdout)
    hold(True)
    S.ok("the hold says its reason, and a person can read it", "a test" in (H.why() or "") and "until the talk about art styles" in pipe("show").stdout and "BLOCKED" in pipe("why", H.SCOPE).stdout, str(H.why()))
    S.ok("it never ages out", [r["until"] for r in control.switches() if r["scope"] == H.SCOPE] == [None])
    hold(False)
    S.ok("the lift takes it away", H.why() is None)
    S.ok("an unknown kind of drawing is refused by name", "vanilla" in (r := pipe("off", "art:vanila", "--why", "x")).stdout + r.stderr and r.returncode == control.REFUSED)


def t_a_held_job_is_not_drawn_and_an_own_job_is():
    with tempfile.TemporaryDirectory() as td:
        q = queue(td)
        hold(True)
        r = q.run({}, "--once", "--workers", "2", timeout=600)
        S.ok("our own jobs are drawn", names(q.done) == sorted(OWN), "%s\n%s" % (names(q.done), r.stdout[-1500:] + r.stderr[-1500:]))
        S.ok("the held jobs lie where they were", names(q.pending) == sorted(HELD) and not names(q.active) and not names(q.failed), str(names(q.pending)))
        S.ok("the daemon says how to lift it", H.LIFT in r.stderr and r.stderr.count("HELD") == 1, r.stderr[-1500:])
        dry = subprocess.run(q.daemon_args("--dry-run"), capture_output=True, text=True, timeout=600)
        S.ok("a dry run claims none of them", "would claim" not in dry.stdout, dry.stdout)
        hold(False)
        q.run({}, "--once", "--workers", "2", timeout=600)
        S.ok("the lift frees them", names(q.done) == sorted(OWN + HELD) and not names(q.pending), str(names(q.pending)))


def t_a_running_daemon_obeys_the_next_word():
    """One process: the hold and the lift count at the next claim, with no restart."""
    with tempfile.TemporaryDirectory() as td:
        q, readings = queue(td), artpiped.QueueReadings()
        claim = lambda: (p := artpiped.claim_next(q.pending, q.active, readings=readings)) and p.stem
        S.ok("no hold: the first of the queue is claimed", claim() == HELD[0])
        hold(True)
        S.ok("held: the next claim is our own", [claim() for _ in range(4)] == [*OWN, None])
        hold(False)
        S.ok("lifted: the rest is claimed", claim() == HELD[1])


def t_a_store_that_cannot_be_read_holds_the_repaints_alone():
    was = os.environ["RM_CONTROL_DB"]
    with tempfile.TemporaryDirectory() as td:
        q = queue(td)
        os.environ["RM_CONTROL_DB"] = str(Path(td) / "none.db")
        try:
            S.ok("no store: our own is claimed, no repaint", (p := artpiped.claim_next(q.pending, q.active)) and p.stem == OWN[0], str(p))
            S.ok("the reason says that nobody could look", "could not look" in H.why())
        finally:
            os.environ["RM_CONTROL_DB"] = was


def t_held_jobs_do_not_fill_the_queue():
    import idle_fill
    with tempfile.TemporaryDirectory() as td:
        q = queue(td)
        full = idle_fill.depth(q.root)
        hold(True)
        sys.path.append(str(HERE.parent / "art"))
        import donor_regen_jobs as D
        S.ok("the feeder of the owed pictures counts so too", D.in_flight(q.root) == len(OWN), str(D.in_flight(q.root)))
        S.ok("the idle feeder counts only what can be drawn", (full, idle_fill.depth(q.root)) == (len(HELD + OWN), len(OWN)), str(idle_fill.depth(q.root)))
        (q.pending / (HELD[0] + ".json")).rename(q.active / (HELD[0] + ".json"))
        S.ok("a repaint already with a painter still counts as in flight", (H.in_flight(q.root), idle_fill.depth(q.root), D.in_flight(q.root)) == (len(OWN) + 1,) * 3, str(H.in_flight(q.root)))
        hold(False)


def main() -> int:
    control.db_path()                   # a store of this test's own, before the first child
    for fn in (t_one_command_holds_and_one_lifts, t_a_held_job_is_not_drawn_and_an_own_job_is, t_a_running_daemon_obeys_the_next_word,
               t_a_store_that_cannot_be_read_holds_the_repaints_alone, t_held_jobs_do_not_fill_the_queue):
        print("--- %s ---" % fn.__name__)
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - a raised exception is a failed test
            S.ok("%s raised %s: %s" % (fn.__name__, type(e).__name__, e), False)
        if H.why() and "a test" in H.why():
            hold(False)
    print("%d FAILED" % len(S.FAILED) if S.FAILED else "all checks passed")
    return 1 if S.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
