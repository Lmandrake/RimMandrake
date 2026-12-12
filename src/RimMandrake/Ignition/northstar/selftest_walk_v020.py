#!/usr/bin/env python3
"""selftest_walk_v020.py - the Ignition 0.2.0 walk members (walk_v020.py, wk_*.py) on the offline FakeSession.

Danger guarded: the walk save is kept at +600 (walk_turn_north.EARLY_LOOK); an act a member places after that tick never
reaches the save, and a walk station then shows nothing of its bar (the 0.1.0 walk of 2026-12-11 showed nothing of 0.2.0).
A member's own wind fixture would take the map's one wind from the whole-fire station's turn north (Source/Game/Wind.cs:
the latest forcing wins). Cases:
  every walk member runs with no error and stages inside its station;
  every place or job act of a wk_ member comes before the save tick;
  no wk_ member places a wind fixture, except wk_incoming_fire's TurnNorth (the walk's own schedule);
  wk_incoming_fire keeps sc_incoming_fire_upwind's size and place in the member order (every 0.1.0 station stays put);
  every fixture a wk_ member places is a generated fixture def (make_fixture_defs.F);
  a planted member that places a batched trigger after the save is caught.
Exit 0 all PASS, 1 a FAIL.
"""
from contextlib import contextmanager
import importlib
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
IGN = os.path.dirname(HERE)
for d in (HERE, os.path.join(IGN, "scenes"), IGN):
    if d not in sys.path:
        sys.path.insert(0, d)

import dense  # noqa: E402
import selftest_ignition_scenes as T  # noqa: E402
import walk_turn_north as W  # noqa: E402
import walk_v020 as V  # noqa: E402

RESULTS = []


def case(name, ok, detail=""):
    RESULTS.append((name, ok))
    print("%-4s %-70s %s" % ("PASS" if ok else "FAIL", name, "" if ok else str(detail)[:600]))


class TimedSession(T.FakeSession):
    """FakeSession that stamps each act with the walk clock (the ticks the clock has played)."""

    def __init__(self):
        super().__init__()
        self.now, self.timed = 0, []
        sess = self

        class Acts(object):
            def __init__(self, under):
                self.under = under

            def __getattr__(self, verb):
                fn = getattr(self.under, verb)

                def do(*a, **k):
                    sess.timed.append((sess.now, verb, a, k))
                    return fn(*a, **k)
                return do

            @contextmanager
            def batch(self):
                with self.under.batch() as batch:
                    yield Acts(batch)

        self.act = Acts(self.act)

    def play(self, gap):
        self.now += int(gap)


def run(members):
    fs = TimedSession()
    got, _clock = dense.collect_all(fs, members, real_run=fs.play, margin=W.MARGIN)
    return fs, got


def wk_acts(fs):
    """-> [(tick, verb, what)] of the acts whose alias or target belongs to a wk_ member."""
    out = []
    for tick, verb, a, k in fs.timed:
        names = [str(x) for x in list(a) + list(k.values()) if isinstance(x, str)]
        if verb == "place":
            out.append((tick, verb, a[0] if a else k.get("thing")))
        elif any(n.startswith("wk_") for n in names):
            out.append((tick, verb, names[0] if names else ""))
    return out


def main():
    members = [importlib.import_module(n) for n in W.MEMBERS]
    fs, got = run(members)
    errs = {m.SCENE: got[m.SCENE][2] for m in members if got[m.SCENE][2]}
    case("every walk member runs with no error", not errs, errs)
    wk = [m for m in members if m.SCENE.startswith("wk_")]
    outside = []
    for m in wk:      # the fake knows one station at a time, so each member is run alone
        one, _ = run([m])
        outside += ["%s: %s" % (m.SCENE, f) for f in one.faults]
    case("no wk_ member stages, reads or acts outside its station", not outside, outside[:3])
    late = []
    for m in wk:
        one, _ = run([m])
        late += ["%s %s %s at +%d" % (m.SCENE, v, w, t) for t, v, w in wk_acts(one) if t >= V.SAVE_AT]
    case("every place or job act of a wk_ member comes before the save tick", not late, late)

    winds = []
    for m in wk:
        one, _ = run([m])
        for _spec_alias, (group, spec) in one.specs.items():
            if group == "things" and "WindScript" in str(spec.get("thing")) and m.SCENE != "wk_incoming_fire":
                winds.append((m.SCENE, spec["thing"]))
        winds += [(m.SCENE, w) for _t, v, w in wk_acts(one) if v == "place" and "WindScript" in str(w)]
    case("no wk_ member places a wind of its own (wk_incoming_fire keeps the walk's TurnNorth)", not winds, winds)

    import sc_incoming_fire_upwind as SI
    import dn_turn_north as D
    i_old, i_new = D.MEMBERS.index("sc_incoming_fire_upwind"), W.MEMBERS.index("wk_incoming_fire")
    import wk_incoming_fire as WI
    case("wk_incoming_fire keeps sc_incoming_fire_upwind's size and place in the order",
         WI.STATION == SI.STATION and i_old == i_new and W.MEMBERS[:i_new] == D.MEMBERS[:i_old],
         (WI.STATION, SI.STATION, i_old, i_new))

    import make_fixture_defs as F
    unknown = sorted({w for m in wk for _t, v, w in wk_acts(run([m])[0])
                      if v == "place" and str(w).startswith("RM_IgnitionFixture_") and w not in F.F})
    case("every fixture a wk_ member places is a generated fixture def", not unknown, unknown)

    def late_collect(s, rd):
        import common as K
        K.stage(s, rd, station=dict(size=(6, 6), margin=4), things={"g": dict(thing="Plant_Grass", at=(1, 1))})
        V.Clock(K, s).to(V.SAVE_AT + 10)
        with s.act.batch() as b:
            b.place("RM_IgnitionFixture_DeclaredIgniter", rd.at((0, 1)))
    planted = types.SimpleNamespace(SCENE="wk_planted_late", collect=late_collect, decide=lambda r: [],
                                    contract=lambda: None, STATION=dict(size=(6, 6), margin=4))
    one, _ = run([planted])
    caught = [x for x in wk_acts(one) if x[0] >= V.SAVE_AT]
    case("a planted member that places a batched trigger after the save is caught", bool(caught), wk_acts(one))

    bad = [n for n, ok in RESULTS if not ok]
    print("selftest_walk_v020: %s (%d of %d)" % ("FAIL" if bad else "PASS", len(RESULTS) - len(bad), len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
