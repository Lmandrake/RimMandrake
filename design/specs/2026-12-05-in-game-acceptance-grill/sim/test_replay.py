#!/usr/bin/env python3
"""Selftest of the replay (Part 1): under the present keying, the real change relation, read on git history, sends back
the checks that the Ignition visit records name as run again. Standard library only; reads the repository's git.

  python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/test_replay.py [--planted all|own_scene]

--planted swaps the present keying for a wrong one, so the test is seen red: `all` sends every check back on every
commit; `own_scene` sends a check back only when its own scene file sc_<id>.py changed.

What the records say (each expectation names its source):
  E1 visit_2/SUMMARY.md: `build_match.py check --mod Ignition` (3:15 PM PST 2026-12-04) read 17 of 17 checks to run,
     the rows of visit 1 (mod_sha 0cff8e86) against the commit then (c3c3acdd).
  E2 visit_1/SUMMARY.md and visit_1/rows.jsonl: after the check repair 0cff8e86 (sc_breathing), dn_calm_air alone ran
     again ("dn_calm_air (after the check repair)"). The stage's own rule (maturation.ingame_to_run) runs a check whose
     last row is not a PASS: sc_breathing's last row was the APPARATUS FAULT row of rows.jsonl.
  E3 visit_2/rows.jsonl: after the SITE repair 4032ad37 (sc_whole_fire) dn_turn_north alone ran again; sc_whole_fire's
     last row was the FAIL row of rows.jsonl.
  F1 (INFO, counted only with --strict; finding F1 of simulation.md): 0cff8e86 changed sc_breathing's own decision
     (decide() reads firstWarnedTick), so the keying alone, with no help from the row's verdict, must send sc_breathing
     back. The present relation reads it "changed only in parts it does not reach": a check edit keeps its old PASS.
  M  (--medians AFTER_JSON, INFO) the median, sum and count of checks sent back per commit that sends any back: the
     grill's frozen reading (experiments/relation_replay_reading.json, the relation before 2026-12-05) beside a reading
     of the present relation (`replay.py --only present --out AFTER_JSON`).
  E5 the item's note (2026-12-05T06:52:02Z): "after one smoke fix the build match reads 17 of 17 checks to run again":
     visit 2's carried rows against the smoke fix 7621b0cb.
"""
import argparse
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import replay as R  # noqa: E402

ALL17 = 17


def planted(name):
    def all_back(ctx, old, new):
        return {t: "planted: every check" for t in ctx.tests_at(new)}

    def own_scene(ctx, old, new):
        ch = ctx.changed(old, new)
        return {t: "planted: own scene" for t in ctx.tests_at(new)
                if "src/RimMandrake/Ignition/scenes/%s.py" % t in ch}
    return {"all": all_back, "own_scene": own_scene}[name]


def _size(r):
    """The checks one row of the grill's reading names: touched, unreadable and untouched together."""
    return sum(r[k] if isinstance(r[k], int) else len(r[k]) for k in ("touched", "unreadable", "untouched"))


def medians(after_json):
    """INFO: per-commit send-back counts before (the grill's frozen reading) and after (a present-relation replay)."""
    before = json.load(open(os.path.join(HERE, "..", "experiments", "relation_replay_reading.json"), encoding="utf-8"))
    after = json.load(open(after_json, encoding="utf-8"))
    same = {r["commit"][:10] for r in before}
    for name, ns in (("before", [r["touched"] if isinstance(r["touched"], int) else len(r["touched"]) for r in before]),
                     ("after", [r["present"]["n"] for r in after if r["present"]["n"] is not None]),
                     ("after, the before's commits only",
                      [r["present"]["n"] for r in after if r["present"]["n"] is not None and r["sha"][:10] in same])):
        nz = [n for n in ns if n]
        print("INFO M %s: %d commits read, %d send any back, median %s of those, sum %d, worst %d (the table held %s checks)"
              % (name, len(ns), len(nz), statistics.median(nz) if nz else "-", sum(ns), max(ns + [0]),
                 "%d to %d" % (min(_size(r) for r in before), max(_size(r) for r in before)) if name == "before" else "%d to %d" % (min(r["n_tests"] for r in after), max(r["n_tests"] for r in after))))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--planted", choices=("all", "own_scene"))
    ap.add_argument("--medians", metavar="AFTER_JSON", help="print the before/after send-back medians (INFO)")
    ap.add_argument("--strict", action="store_true", help="count F1 (fails while the relation reads a scene's decide() edit untouched)")
    a = ap.parse_args(argv)
    ctx = R.Context(R.REPO, "Ignition")
    key = planted(a.planted) if a.planted else R.present
    fails = []

    def expect(name, got, want, src):
        ok = got == want
        print("%s %s: got %s, want %s (%s)" % ("PASS" if ok else "FAIL", name, got, want, src))
        if not ok:
            fails.append(name)

    def expect_all(name, sha, back, src):
        expected = set(ctx.tests_at(sha))
        actual = set(back)
        expect(name, (len(actual), sorted(expected - actual), sorted(actual - expected)),
               (ALL17, [], []), src + " (count, missing IDs, unexpected IDs)")

    e1_sha = "c3c3acddd83"
    e1 = key(ctx, "0cff8e8624a", e1_sha)
    expect_all("E1", e1_sha, e1, "visit_2/SUMMARY.md: 17 of 17 to run at 3:15 PM PST")
    for name, sha, not_pass, scen in (("E2", "0cff8e8624a", {"sc_breathing"}, {"dn_calm_air"}),
                                      ("E3", "4032ad37109", {"sc_whole_fire"}, {"dn_turn_north"})):
        back = R.stage_to_run(ctx, key, ctx.parent(sha), sha, not_pass)
        expect(name, sorted(ctx.scenarios_of(sha, back)), sorted(scen), "the visit's rows after %s" % sha[:8])
    f1 = key(ctx, ctx.parent("0cff8e8624a"), "0cff8e8624a")
    if a.strict:
        expect("F1", "sc_breathing" in f1, True, "0cff8e86 edits sc_breathing's decide(); the keying alone sends it back")
    else:
        print("INFO F1: the keying alone sends back %s for 0cff8e86 (%s)" % (sorted(f1), "agrees" if "sc_breathing" in f1
              else "DISAGREES: finding F1, an edit of a scene's own decide() reads untouched; --strict counts it"))
    if a.medians:
        medians(a.medians)
    e5_sha = "7621b0cb0d5"
    e5 = R.keyed_from_rows(ctx, key, R.carried_visit_rows(ctx, 2), e5_sha)
    expect_all("E5", e5_sha, e5, "the item's note: 17 of 17 after the smoke fix")
    print("selftest: %s (%d of %d fail)%s" % ("PASS" if not fails else "FAIL", len(fails), 5 if a.strict else 4,
                                             " planted=%s" % a.planted if a.planted else ""))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
