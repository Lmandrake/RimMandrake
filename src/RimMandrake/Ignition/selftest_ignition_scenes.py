#!/usr/bin/env python3
"""selftest_ignition_scenes.py -- the 19 live scenes of Ignition 0.1.0, proven offline before any game runs them.

A live check that has only run on a good game proves nothing. For each scene module in scenes/ (one per scenes.json entry):
  form      it names BAR, SCENE, FEATURE, contract(), collect(), decide(), GOOD and at least one PLANT; contract() builds
            through the scene library offline (scene.contract makes no bridge call)
  wiring    collect() runs against a recording fake session: every reading that decide() needs is read live (no row can
            stay "never read"), every map or comp path is on the runtime surface, every staged def is vanilla (verified
            in RimSage, VANILLA below) or a def/fixture the surface promises
  green     decide(GOOD): every row PASS (a game with the behaviour passes)
  absent    decide(every reading absent): the verdict is FAIL (the mod loaded with its behaviour missing is red)
  blind     decide(every reading unread): no row PASS and no row FAIL (a game that could not look decides nothing)
  plants    decide(GOOD + each PLANT): the verdict is FAIL (each named wrong game is caught)
  page      every name of surface.py is on design/concepts/Ignition/version/runtime_surface.md
Exit 0 PASS, 1 FAIL. Each line prints the scene, the check, the rows read and the worst case.

    python3 src/RimMandrake/Ignition/selftest_ignition_scenes.py [--only sc_turning_wind,...]
"""
import argparse
import glob
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES_DIR = os.path.join(HERE, "scenes")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SCENES_JSON = os.path.join(REPO, "design", "concepts", "Ignition", "scenes.json")
PAGE = os.path.join(REPO, "design", "concepts", "Ignition", "version", "runtime_surface.md")
sys.path.insert(0, SCENES_DIR)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import common as K  # noqa: E402
import surface as S  # noqa: E402

# vanilla and DLC defs a scene stages (a scene adds its own in VANILLA_VERIFIED). Add a def only after reading it in RimSage (mcp__rimsage__search_defs or
# get_def_details); never from memory. Verified 2026-12-02.
VANILLA = {"Campfire", "WindTurbine", "Plant_Grass", "ElectricSmelter"}


def load(path):
    spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(path))[0], path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _V(object):
    def __init__(self, v):
        self.state, self.v, self.detail = "ok", v, ""


class _Act(object):
    def __init__(self, sess):
        self.sess = sess

    def __getattr__(self, verb):
        def do(*a, **k):
            self.sess.acts.append((verb, a, k))
            if verb in ("place",) and a:
                self.sess.defs.add(a[0])
            return _V(True)
        return do

    def batch(self):
        sess = self

        class _B(object):
            effects = []

            def __enter__(self):
                return sess

            def __exit__(self, *x):
                return False
        return _B()


class FakeSession(object):
    """Records what collect() stages and reads; every read answers ok 0.0 (the decision is not tested here)."""

    def __init__(self):
        self.reads, self.defs, self.acts, self.runs, self.shots = [], set(), [], 0, 0
        self.act = _Act(self)
        self.run_dir = None

    def stage(self, station=None, cast=None, things=None, terrain=None):
        for spec in (things or {}).values():
            self.defs.add(spec.get("thing"))
            if spec.get("stuff"):
                self.defs.add(spec["stuff"])
        for spec in (cast or {}).values():
            if spec.get("kind"):
                self.defs.add(spec["kind"])
        for spec in (terrain or {}).values():
            self.defs.add(spec.get("terrain"))
        return {}

    def read(self, target, path):
        self.reads.append((target, path))
        return _V(0.0)

    def read_many(self, reads=None, rect=None, path=None):
        self.reads.extend(reads or [])
        return [_V(0.0) for _ in (reads or [])]

    def run(self, until=None, limit=None, **k):
        self.runs += 1
        return _V(None)

    def shot(self, rect=None, name=None, zoom=None):
        self.shots += 1
        v = _V(None)
        v.path = "fake.png"
        return v


def check_module(m, page_text, out):
    bad = []
    name = getattr(m, "SCENE", "?")
    for attr in ("BAR", "SCENE", "FEATURE", "contract", "collect", "decide", "GOOD", "PLANTS"):
        if not hasattr(m, attr):
            bad.append("form: no %s" % attr)
    if bad:
        return bad
    if not m.PLANTS:
        bad.append("form: no planted wrong game")
    if m.FEATURE is not None and m.FEATURE not in _settings_fields():
        bad.append("form: FEATURE %s is not a settings field" % m.FEATURE)
    try:
        m.contract()
    except Exception as e:
        bad.append("form: contract() raised %s: %s" % (type(e).__name__, e))
    # wiring
    sess = FakeSession()
    rd = K.Reader(sess)
    try:
        m.collect(sess, rd)
    except Exception as e:
        bad.append("wiring: collect() raised %s: %s" % (type(e).__name__, e))
    need = set(m.GOOD)
    missing = sorted(need - set(rd.r))
    if missing:
        bad.append("wiring: decide reads %d values collect never reads: %s" % (len(missing), ", ".join(missing[:6])))
    for d in sorted(x for x in sess.defs if x):
        if d not in VANILLA | set(getattr(m, "VANILLA_VERIFIED", ())) and d not in S.DEFS and d not in S.FIXTURES:
            bad.append("wiring: staged def %s is neither verified vanilla nor promised by the surface" % d)
    if sess.runs < 1:
        bad.append("wiring: collect() plays no run (the judge needs the session's last run)")
    # decisions
    green = m.decide(dict(m.GOOD))
    not_pass = [r for r in green if r["verdict"] != "PASS"]
    if not green:
        bad.append("green: decide(GOOD) wrote no row")
    if not_pass:
        bad.append("green: %d of %d rows not PASS, first %s %s: %s" % (len(not_pass), len(green), not_pass[0]["id"],
                                                                       not_pass[0]["verdict"], not_pass[0]["text"]))
    ab = m.decide({k: K.absent("planted: not in the runtime") for k in m.GOOD})
    if K.verdict_of(ab) != "FAIL":
        bad.append("absent: verdict %s, not FAIL" % K.verdict_of(ab))
    bl = m.decide({k: K.unread("planted: could not look") for k in m.GOOD})
    if any(r["verdict"] in ("PASS", "FAIL") for r in bl):
        bad.append("blind: a row decided on unread values: %s" % next(r["id"] for r in bl if r["verdict"] in ("PASS", "FAIL")))
    for pname, over in sorted(m.PLANTS.items()):
        r = dict(m.GOOD)
        r.update(over)
        unknown = sorted(set(over) - set(m.GOOD))
        if unknown:
            bad.append("plant %s: overrides values GOOD does not hold: %s" % (pname, ", ".join(unknown)))
        v = K.verdict_of(m.decide(r))
        if v != "FAIL":
            bad.append("plant %s: verdict %s, not FAIL" % (pname, v))
    out.append("%-22s rows=%d plants=%d reads=%d shots=%d %s" % (name, len(green), len(m.PLANTS), len(sess.reads), sess.shots,
                                                               "PASS" if not bad else "FAIL"))
    return bad


_SET = None


def _settings_fields():
    global _SET
    if _SET is None:
        import re
        txt = open(os.path.join(HERE, "Source", "RM_IgnitionSettings.cs"), encoding="utf-8").read()
        _SET = set(re.findall(r"public\s+static\s+(?:bool|float|int)\s+(\w+)\s*=", txt))
    return _SET


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated scene ids")
    a = ap.parse_args(argv)
    spec = json.load(open(SCENES_JSON, encoding="utf-8"))
    want = [s["id"] for s in spec["scenes"]]
    if a.only:
        want = [w for w in want if w in a.only.split(",")]
    problems, out = [], []
    page = open(PAGE, encoding="utf-8").read() if os.path.isfile(PAGE) else ""
    if not page:
        problems.append("page: %s is missing" % PAGE)
    else:
        off = sorted(n for n in S.all_names() if n not in page)
        if off:
            problems.append("page: %d surface names not on runtime_surface.md: %s" % (len(off), ", ".join(off[:8])))
    for sid in want:
        path = os.path.join(SCENES_DIR, sid + ".py")
        if not os.path.isfile(path):
            problems.append("%s: no scene module %s" % (sid, os.path.relpath(path, REPO)))
            continue
        try:
            m = load(path)
        except Exception as e:
            problems.append("%s: import raised %s: %s" % (sid, type(e).__name__, e))
            continue
        if getattr(m, "SCENE", None) != sid:
            problems.append("%s: module names SCENE %r" % (sid, getattr(m, "SCENE", None)))
        problems += ["%s: %s" % (sid, b) for b in check_module(m, page, out)]
    extra = sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(SCENES_DIR, "sc_*.py")))
    if not a.only:
        problems += ["%s: a scene module with no scenes.json entry" % x for x in extra if x not in want]
    for line in out:
        print(line)
    for p in problems:
        print("FAIL  " + p)
    print("SCENES: %s (%d scenes read, %d problems)" % ("PASS" if not problems else "FAIL", len(want), len(problems)))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
