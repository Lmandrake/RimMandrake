#!/usr/bin/env python3
"""selftest_ignition_scenes.py -- the 19 live scenes of Ignition 0.1.0, proven offline before any game runs them.

A live check that has only run on a good game proves nothing. For each scene module in scenes/ (one per scenes.json entry):
  form      it names BAR, SCENE, FEATURE, contract(), collect(), decide(), GOOD and at least one PLANT; contract() builds
            through the scene library offline (scene.contract makes no bridge call)
  wiring    collect() runs against a recording fake session: every reading that decide() needs is read live (no row can
            stay "never read"), every map or comp path is on the runtime surface, every staged def is vanilla (verified
            in RimSage, VANILLA below) or a def/fixture the surface promises
            and no Wear order targets an apparel that the SHIP Cherry Picker list cuts (Cherry Picker skips that Wear)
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
import importlib
import importlib.util
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCENES_DIR = os.path.join(HERE, "scenes")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SCENES_JSON = os.path.join(REPO, "design", "concepts", "Ignition", "scenes.json")
TEST_TABLE = os.path.join(os.path.dirname(SCENES_JSON), "version", "test_table.json")
PAGE = os.path.join(REPO, "design", "concepts", "Ignition", "version", "runtime_surface.md")
# Every test tier loads Cherry Picker with the SHIP cut list (modset_builder.CHERRY). Cherry Picker 1.6 patches
# Pawn_ApparelTracker.Wear (Patch_Wear) and skips the Wear of a cut apparel, with no log line: a scene that orders a cut
# apparel worn waits for a thing the game refuses (RIMMANDRAKE_FIND_MASK_WEAR_SILENTLY_FAILS_ON_IGNITION_SMALL_LIST: the
# placed Apparel_GasMask was never worn). A cut gun or building still equips and places, so only the Wear is checked.
CHERRY_SHIP = os.path.join(REPO, "infrastructure", "state", "cherrypicker", "CherryPicker.SHIP.xml")
sys.path.insert(0, SCENES_DIR)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import common as K  # noqa: E402
import surface as S  # noqa: E402
import whole_reads as W  # noqa: E402
import scene_names as NAMES  # noqa: E402  the stage's own spec keys, so this fake refuses what the library refuses

# vanilla and DLC defs a scene stages (a scene adds its own in VANILLA_VERIFIED). Add a def only after reading it in RimSage (mcp__rimsage__search_defs or
# get_def_details); never from memory. Verified 2026-12-02.
VANILLA = {"Campfire", "WindTurbine", "Plant_Grass", "ElectricSmelter",
           # read in RimSage by the parent builder run on 2026-12-02, every one found
           "Apparel_GasMask", "BlocksGranite", "Colonist", "ComponentIndustrial", "Door", "ElectricStove", "Fire",
           "FirefoamPopper", "Flame", "Goto", "Gravel", "Gun_Revolver", "Hay", "MealSurvivalPack", "Mech_Militor", "Muffalo",
           "Plant_Bush", "Plant_Potato", "Plasteel", "PowerConduit", "Soil", "Steel", "Turret_MiniTurret",
           "VanometricPowerCell", "Villager", "Wait", "Wall", "WaterShallow", "WoodLog", "Wear", "Equip", "AttackStatic",
           "ClearSnow"}


_CUT = None


def cut_defs():
    """The def names that the SHIP Cherry Picker list cuts (its keys are `<DefType>/<defName>`)."""
    global _CUT
    if _CUT is None:
        import xml.etree.ElementTree as ET
        keys = ET.parse(CHERRY_SHIP).getroot().find("./ModSettings/keys")
        if keys is None:
            raise RuntimeError("%s holds no ModSettings/keys: the cut list cannot be read" % CHERRY_SHIP)
        _CUT = frozenset(li.text.split("/", 1)[1] for li in keys.findall("li") if li.text and "/" in li.text)
    return _CUT


def staged_cut_defs(sess):
    """The thing and pawn-kind defs a scene stages or places that the SHIP Cherry Picker list cuts: the shipped game has no
    such thing (2026-12-03: sc_cover staged the cut Turret_MiniTurret and Gun_Revolver; Conductor's order of 1:00 PM PST)."""
    import xml.etree.ElementTree as ET
    keys = ET.parse(CHERRY_SHIP).getroot().find("./ModSettings/keys")
    cut = frozenset(li.text for li in keys.findall("li") if li.text) if keys is not None else frozenset()
    named = set(x for x in sess.defs if x) | {a[0] for verb, a, k in sess.acts if verb == "place" and a}
    return sorted(d for d in named if "ThingDef/%s" % d in cut or "PawnKindDef/%s" % d in cut)


def worn_cut_defs(sess):
    """The cut defs that a scene orders worn: a Wear job whose target is a placed thing of a def on the cut list."""
    bound = {k.get("bind"): a[0] for verb, a, k in sess.acts if verb == "place" and a and k.get("bind")}
    out = []
    for verb, a, k in sess.acts:
        job = a[1] if len(a) > 1 else k.get("job")
        if verb == "job" and job == "Wear":
            d = bound.get(k.get("target"))
            if d in cut_defs() and d not in out:
                out.append(d)
    return out


def load(path):
    spec = importlib.util.spec_from_file_location(os.path.splitext(os.path.basename(path))[0], path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _V(object):
    def __init__(self, v):
        self.state, self.v, self.detail = "ok", v, ""


class _Made(object):
    def __init__(self, cell):
        self.cell, self.state = cell, "ok"


ORIGIN = (100, 60)          # the fake allocator's station corner: never (0, 0), so a scene that skips the frame is caught
ALIAS = re.compile(r"^[A-Za-z_]\w*$")          # scene_names.ALIAS: the stage refuses any other alias
CELL_STEP = re.compile(r"\[(-?\d+),(-?\d+)\]")
COMP_PATH = re.compile(r"comp<([\w.]+)>\.(\w+)(\[-?\d+,-?\d+\])?")
VANILLA_COMP_FIELDS = {"CompRefuelable": {"fuel"}, "CompPowerTrader": {"powerOnInt"}, "CompForbiddable": {"forbiddenInt"}}


class _Act(object):
    def __init__(self, sess):
        self.sess = sess

    def __getattr__(self, verb):
        def do(*a, **k):
            self.sess.acts.append((verb, a, k))
            if verb == "place":
                if a:
                    self.sess.defs.add(a[0])
                self.sess.inside("act place at", k.get("at", a[1] if len(a) > 1 else None))
            if verb == "job" and k.get("cell") is not None:
                self.sess.inside("act job cell", k["cell"])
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
    """Records what collect() stages, reads and acts on; stages at map corner ORIGIN; every value read answers ok 0.0,
    except the settings stove power and a staged thing's positionInt (its map cell).
    Any map cell outside the staged station is a frame fault."""

    def __init__(self):
        self.reads, self.defs, self.acts, self.runs, self.shots = [], set(), [], 0, 0
        self.act = _Act(self)
        self.run_dir = None
        self.rect, self.where, self.faults = None, {}, []
        self.specs = {}                 # alias -> (group, spec) of every thing, pawn and terrain staged

    def inside(self, what, cell):
        if self.rect is None or cell is None:
            return
        x, z = int(cell[0]), int(cell[1])
        rx, rz, w, h = self.rect
        if not (rx <= x < rx + w and rz <= z < rz + h):
            self.faults.append("%s %s is outside the station %s (map cells): a station cell was used as a map cell"
                               % (what, (x, z), self.rect))

    def stage(self, station=None, cast=None, things=None, terrain=None):
        if isinstance(station, dict) and station.get("size"):
            o = ORIGIN
            self.rect = (o[0], o[1], station["size"][0], station["size"][1])
        elif isinstance(station, (tuple, list)) and len(station) == 4:
            o = (station[0], station[1])
            self.rect = tuple(station)
        else:
            o = (0, 0)
        got = {}
        for gname, group, keys in (("cast", cast, NAMES.CAST_KEYS), ("things", things, NAMES.THING_KEYS),
                                   ("terrain", terrain, NAMES.TERRAIN_KEYS)):
            for alias, spec in (group or {}).items():
                self.specs[alias] = (gname, dict(spec))
                odd = sorted(set(spec) - keys)
                if odd:
                    self.faults.append("%s.%s takes no %s: the stage refuses it BAD_ARGS (scene_names.%s_KEYS)" % (
                        gname, alias, ", ".join(odd), "CAST" if gname == "cast" else gname.upper()))
                if gname == "things" and "faction" in spec and not (isinstance(spec["faction"], str) and spec["faction"]):
                    self.faults.append("things.%s faction %r: the stage refuses it BAD_ARGS" % (alias, spec["faction"]))
        for group in (cast or {}, things or {}, terrain or {}):
            for alias, spec in group.items():
                if not ALIAS.match(alias):
                    self.faults.append("alias %r is refused by the stage (letters, digits and _ only)" % alias)
                at = spec.get("at")
                if isinstance(at, tuple):
                    got[alias] = _Made((o[0] + at[0], o[1] + at[1]))
                    self.where[alias] = got[alias].cell
                elif isinstance(at, list):
                    got[alias] = [_Made((o[0] + c[0], o[1] + c[1])) for c in at]
                    for i, m in enumerate(got[alias]):
                        self.where["%s[%d]" % (alias, i)] = m.cell
        for spec in (things or {}).values():
            self.defs.add(spec.get("thing"))
            if spec.get("stuff"):
                self.defs.add(spec["stuff"])
        for spec in (cast or {}).values():
            if spec.get("kind"):
                self.defs.add(spec["kind"])
        for spec in (terrain or {}).values():
            self.defs.add(spec.get("terrain"))
        return got

    def _answer(self, target, path):
        self.reads.append((target, path))
        for m in CELL_STEP.finditer(str(path)):
            self.inside("read %s" % path, (int(m.group(1)), int(m.group(2))))
        if (target, path) == ("stove", "comp<CompPowerTrader>.powerOnInt"):
            return _V(True)
        if str(path) == "depthProvider":
            return _V(S.ASH_PROVIDER)
        if str(path) == "contentIds":
            return _V(["Steel1"])
        if str(path) == "positionInt" and target in self.where:
            c = self.where[target]
            return _V("%d,0,%d" % c)
        return _V(0.0)

    def read(self, target, path):
        return self._answer(target, path)

    def read_many(self, reads=None, rect=None, path=None):
        if rect is not None:
            self.inside("read_many rect corner", rect[:2])
            self.reads.append(("rectangle", path))
            if path == "def.defName":
                # Exercise the live provider and payload reads that only run when a cache is found.
                mound = _V(S.DUNES_CACHE)
                mound.of = "thing:RM_Dunes_BuriedCache1"
                return [mound]
        return [self._answer(t, p) for t, p in (reads or [])]

    def run(self, until=None, limit=None, **k):
        self.runs += 1
        return _V(None)

    def shot(self, rect=None, name=None, zoom=None, screen=False):
        self.shots += 1
        self.shot_names = getattr(self, "shot_names", []) + [(name, screen)]
        if isinstance(rect, (tuple, list)) and len(rect) == 4 and self.rect is not None:
            rx, rz, w, h = self.rect
            if rect[0] + rect[2] <= rx or rect[0] >= rx + w or rect[1] + rect[3] <= rz or rect[1] >= rz + h:
                self.faults.append("shot %s does not overlap the station %s (map cells)" % (tuple(rect), self.rect))
        v = _V(None)
        v.path = "fake.png"
        return v


class FixtureKindTests(unittest.TestCase):
    """A fixture whose kind has no case in Fixtures.cs does nothing in game, and a row that needs it passes on nothing or
    stages nothing (found 2026-12-03 after live pass 1: Rain, WetFuel and EmberLand had no case)."""

    def test_every_fixture_kind_has_a_case(self):
        spec = importlib.util.spec_from_file_location("ign_fixture_defs", os.path.join(HERE, "make_fixture_defs.py"))
        D = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(D)
        cs = open(os.path.join(HERE, "Source", "Game", "Fixtures.cs"), encoding="utf-8").read()
        cases = set(re.findall(r'case "([A-Za-z]+)":', cs))
        missing = sorted({d.get("kind") for n, d in D.F.items() if n not in D.COMPS_EXTRA} - cases)
        self.assertEqual(missing, [], "fixture kinds with no Fixtures.cs case (the fixture does nothing): %s" % missing)


    def test_sand_cache_skips_off_map_north_cell(self):
        from pathlib import Path

        cs = (Path(HERE) / "Source" / "Game" / "Fixtures.cs").read_text(encoding="utf-8")
        body = cs.split('case "SandCache":', 1)[1].split('case "BlastReplay":', 1)[0]
        self.assertRegex(body, r"(?s)if \(north\.InBounds\(parent\.Map\)\)\s*\{[^}]*"
                               r"north\.GetThingList\(parent\.Map\)[^}]*RM_DunesAdapter\.Bury\(north")


class AshPayloadOutsideHomeTests(unittest.TestCase):
    """Ash keeps Moving Dunes' sand eligibility (plan.md §Scope): no item in the home area is buried. A scene whose
    payload (PAY) stands outside every RM_IgnitionFixture_OutsideHome rect stages a stack that the mod rightly leaves
    loose, and its burial row reads FAIL for the site (sc_whole_fire, in-game visit 2, 2026-12-04: PAY (35, 17) beside
    OutsideHome (14, 11), which covers x -6..34)."""

    def test_every_payload_cell_is_out_of_the_home_area(self):
        spec = importlib.util.spec_from_file_location("ign_fixture_defs", os.path.join(HERE, "make_fixture_defs.py"))
        D = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(D)
        f = D.F["RM_IgnitionFixture_OutsideHome"]
        hw, hh = f["w"] // 2, f["h"] // 2                    # centred: 41 x 41 covers centre +-20
        seen, home = 0, []
        for path in sorted(glob.glob(os.path.join(HERE, "scenes", "sc_*.py"))):
            m = load(path)
            pay = getattr(m, "PAY", None)
            if pay is None:
                continue
            cells = [c for _d, c in pay.values()] if isinstance(pay, dict) else [pay]
            centres = getattr(m, "HOME_CLEAR", None) or []
            centres = [centres] if isinstance(centres, tuple) else list(centres)
            for c in cells:
                seen += 1
                if not any(abs(c[0] - x) <= hw and abs(c[1] - z) <= hh for x, z in centres):
                    home.append("%s PAY %s (OutsideHome at %s)" % (m.SCENE, c, centres))
        self.assertGreater(seen, 0, "no scene stages a PAY: the test reads nothing")
        self.assertEqual(home, [], "payload cells left in the home area (ash rightly buries none): %s" % home)


class ReadingRegressions(unittest.TestCase):
    def test_only_refuses_unknown_scene_ids(self):
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        unknown = "sc_turning_wid"
        for selection in (unknown, "sc_turning_wind," + unknown):
            with self.subTest(selection=selection):
                stdout, stderr = StringIO(), StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    # Skip shared checks because they include this regression.
                    with patch.object(unittest.TextTestRunner, "run", return_value=unittest.TestResult()):
                        with self.assertRaises(SystemExit) as stopped:
                            main(["--only", selection])
                self.assertNotEqual(stopped.exception.code, 0)
                self.assertIn(unknown, stderr.getvalue())

    def test_breathing_comparison_and_retreat_have_separate_clocks(self):
        import sc_breathing as breathing

        class Session(FakeSession):
            def __init__(self, warning):
                super().__init__()
                self.tick, self.walk, self.retreat = 0, None, None
                self.warning = warning
                self.walk_orders = []
                self.comparisons, self.retreat_reads = [], []
                record_job = self.act.job

                def job(pawn, order, **kwargs):
                    if (pawn, order) == ("u", "Goto"):
                        self.walk_orders.append(kwargs["cell"])
                        if self.walk is None:
                            self.walk = self.tick
                    if (pawn, order) == ("r", "Goto") and self.walk is not None and self.retreat is None:
                        if kwargs["cell"] == (ORIGIN[0] + breathing.REFUGE_X, ORIGIN[1] + breathing.WALK["r"][1]):
                            self.retreat = self.tick
                    return record_job(pawn, order, **kwargs)

                self.act.job = job

            def run(self, until=None, limit=None, **kwargs):
                if isinstance(until, int):
                    self.tick += until
                return super().run(until, limit, **kwargs)

            def _answer(self, target, path):
                value = super()._answer(target, path)
                if target == "u" and self.walk_orders:
                    x, z = self.walk_orders[0]
                    if path == "positionInt":
                        # An idle wander takes u off its cell until a corrective Goto arrives.
                        value.v = "%d,0,%d" % (x + (len(self.walk_orders) == 1), z)
                    if path == "jobs.curJob.def.defName" and len(self.walk_orders) == 1:
                        value.v = "GotoWander"
                if (target, path) == ("r", S.comp(S.BREATH, "warnedTick")):
                    tick = self.tick - self.walk
                    value.v = self.warning if tick >= self.warning else -1
                if path == S.comp(S.BREATH, "dose") and self.walk is not None:
                    # cu's dose is read after the walk-in only by the comparison (gu's is also read by the lethality
                    # polls for gas_distress since 2026-12-04)
                    if target == "cu":
                        self.comparisons.append(self.tick - self.walk)
                    if target == "r":
                        self.retreat_reads.append(self.tick - self.retreat)
                return value

        for warning in (450, 9300):
            with self.subTest(warning=warning):
                session = Session(warning)
                breathing.collect(session, K.Reader(session))
                x, z = breathing.WALK["u"]
                walk_cell = (ORIGIN[0] + x, ORIGIN[1] + z)
                self.assertIn(walk_cell, session.walk_orders[1:], "u needs a corrective Goto after wandering")
                self.assertEqual(session.comparisons, [1500])
                self.assertEqual(session.retreat - session.walk, warning)
                # Later diagnostics may also read r.dose.
                self.assertEqual(session.retreat_reads[:2], [0, 1200])

    def test_breathing_a_rewarning_after_collapse_keeps_the_first_warning(self):
        """Ignition visit 1 (2026-12-04, ArchSmall): gu was warned at 2220, collapsed at 7440, recovered and was warned
        again at 9900. warnedTick then read 9900, and warn_before_collapse_gas read FAIL on a warning that came first."""
        import sc_breathing as breathing

        def row(readings, rid):
            return next(r["verdict"] for r in breathing.decide(readings) if r["id"] == rid)
        rewarned = dict(breathing.GOOD, **{"gu.warnedTick": 9900, "gu.collapseTick": 7440, "gu.firstWarnedTick": 2220})
        self.assertEqual(row(rewarned, "warn_before_collapse_gas"), "PASS")
        late = dict(breathing.GOOD, **{"gu.warnedTick": 9900, "gu.collapseTick": 7440, "gu.firstWarnedTick": 9900})
        self.assertEqual(row(late, "warn_before_collapse_gas"), "FAIL")

        class Reader(object):
            def __init__(self, seq):
                self.seq, self.r = seq, {}

            def read(self, key, target, path):
                f = path.rsplit(".", 1)[-1]
                vals = self.seq.get(target, {}).get(f)
                got = {"state": "ok", "v": vals.pop(0) if vals else 0, "detail": ""}
                self.r[key] = got
                return got

            def put(self, key, reading):
                self.r[key] = reading
                return reading
        rd = Reader({"u": {"warnedTick": [-1, 900, -1], "collapseTick": [-1, -1, -1]},
                     "gu": {"warnedTick": [2220, -1, 9900], "collapseTick": [-1, 7440, 7440]}})
        for _ in range(3):
            breathing._lethal(rd)
        self.assertEqual(rd.r["gu.firstWarnedTick"]["v"], 2220)
        self.assertEqual(rd.r["u.firstWarnedTick"]["v"], 900)
        self.assertEqual(rd.r["gu.warnedTick"]["v"], 9900)

    def test_ash_a_refused_order_is_no_sweep(self):
        """Fresh read of 169c559a2d7 (2026-12-04): a refused K3 sweep order leaves the sweeper on his Wait, the first poll
        reads 'not RM_SweepAsh', and staged_sweep_ended_K3 read true, so the sand-only cache passed its sweep control with
        no sweep. Each order's job is read at once after the order (TryTakeOrderedJob starts an ordered job on an
        interruptible pawn in the same call); a job that is not the order makes its staged row INVALID, never a PASS."""
        import sc_ash as ash
        self.assertEqual(K.verdict_of(ash.decide(dict(ash.GOOD))), "PASS")
        for ph, staged in (("K1", "staged_sweep_started_K1"), ("K2", "staged_sweep_started_K2"),
                           ("K3", "staged_sweep_started_K3"), ("K4", "staged_clear_started")):
            with self.subTest(order=ph):
                r = dict(ash.GOOD)
                r[ph + ".job_started"] = "Wait_MaintainPosture"
                rows = ash.decide(r)
                row = next((x for x in rows if x["id"].split(":")[-1] == staged), None)
                self.assertIsNotNone(row, "no staged row %s: a refused %s order reads as a sweep that ran" % (staged, ph))
                self.assertEqual(row["verdict"], "INVALID")
                self.assertNotEqual(K.verdict_of(rows), "PASS")

    def test_whole_fire_refused_sweep_cannot_claim_recovery(self):
        import sc_whole_fire as whole

        self.assertEqual(K.verdict_of(whole.decide(dict(whole.GOOD))), "PASS")
        # Ash can reveal the original stack while the lighter stays on Wait.
        revealed = dict(whole.GOOD, **{"SW.job_started": "Wait_MaintainPosture"})
        self.assertEqual(K.verdict_of(whole.decide(revealed)), "INVALID")

    def test_ash_shallow_sand_only_excuses_a_normal_reveal(self):
        import sc_ash as ash

        for phase in ("K3",):   # K5's rain row was removed after live pass 5 (polish.md record)
            prefix = phase + ".S1."
            revealed = dict(ash.GOOD)
            revealed.update({prefix + "cache": [], prefix + "sand": 0.20,
                             prefix + "loose": ["thing:MealSurvivalPack105"]})
            for overrides, expected in (
                ({}, "INVALID"),
                ({prefix + "cache": ash.GOOD[prefix + "cache"],
                  prefix + "loose": ["thing:MealSurvivalPack777"]}, "FAIL"),
                ({prefix + "loose": []}, "FAIL"),
                ({prefix + "loose": ["thing:MealSurvivalPack777"]}, "FAIL"),
                ({prefix + "count": 1}, "FAIL"),
            ):
                with self.subTest(phase=phase, overrides=overrides):
                    rows = ash.decide(dict(revealed, **overrides))
                    row = next(r for r in rows if r["id"] == "no_sand_payload_" + phase)
                    self.assertEqual(row["verdict"], expected)

    def test_fan_gas_already_through_the_exhaust_still_moved_toward_it(self):
        """Ignition range, ArchSmall 2026-12-15 (rehearse4) and Steve1 2026-12-14: at +600 the powered corridor had blown its
        BlindSmoke out (far 0.055, outside 0.255) while the unpowered one still held 0.122 at the far cell and none
        outside. The bar asks that each kind 'moves toward and through the open exhaust'; the far cell alone read a race
        the faster gas had already won. A fan that moves nothing toward the exhaust still fails."""
        import sc_fan as fan

        def verdict(r):
            return next(x["verdict"] for x in fan.decide(r) if x["id"] == "toward_exhaust_blind")

        live = dict(fan.GOOD)
        live.update({"blind_on_open.t1.far": 0.0549, "blind_on_open.t1.out": 0.2549,
                     "blind_on_open.t1.outkind.BlindSmoke": 0.2549,
                     "blind_off_open.t1.far": 0.1216, "blind_off_open.t1.out": 0.0,
                     "blind_off_open.t1.outkind.BlindSmoke": 0.0})
        self.assertEqual(verdict(live), "PASS")
        dead = dict(live, **{"blind_on_open.t1.far": 0.1216, "blind_on_open.t1.out": 0.0,
                             "blind_on_open.t1.outkind.BlindSmoke": 0.0})
        self.assertEqual(verdict(dead), "FAIL")

    def test_each_effect_once_bomb_cannot_kill_its_colonist_in_one_hit(self):
        """Ignition range, ArchSmall 2026-12-15 (scene_speed compare, Ultrafast run 1 of dn_each_effect_once): the colonist
        was dead when its hediffs were read ("gone (dead)"), so one_pawn_soot read UNMEASURED in 1 of 10 runs. The fixture
        bomb's damage 12 exceeds a vanilla brain's 10 hit points (Data/Core/Defs/Bodies/BodyParts_General.xml, read on
        Archmagi 2026-12-15), the only vital part one such hit can destroy (Heart 15, Neck 25, Head 25). Ignition's blast
        soot follows the blast's reach, never its damage, so a hit under 10 keeps every reading."""
        import xml.etree.ElementTree as ET
        brain_hp = 10
        root = ET.parse(os.path.join(HERE, "Defs", "Fixtures", "RM_IgnitionFixtures.xml")).getroot()
        amount = next(float(td.find(".//amount").text) for td in root.iter("ThingDef")
                      if td.findtext("defName") == "RM_IgnitionFixture_VanillaBomb")
        self.assertLess(amount, brain_hp)
        self.assertGreater(amount, 0)

    def test_embers_hearth_pictures_read_whether_the_campfire_stands(self):
        """Ignition range, ArchSmall 2026-12-15 (rehearse5): the calm and the gale hearth pictures showed no campfire on the
        hearth cell (8,56), while campfires drew in the shelter pictures of the same run and the hearth rows passed. The
        scene now reads the campfire's cell beside each hearth picture: a campfire gone or moved voids the hearth arm."""
        import sc_embers as em

        def verdict(r):
            return next(x["verdict"] for x in em.decide(r) if x["id"] == "staged_hearth")

        self.assertEqual(verdict(dict(em.GOOD)), "PASS")
        self.assertEqual(verdict(dict(em.GOOD, **{"hearth.gale": [9, 56]})), "INVALID")
        gone = dict(em.GOOD)
        gone["hearth.gale"] = {"state": "unread", "v": None, "detail": "alias hearth: no thing of that id (gone)"}
        self.assertEqual(verdict(gone), "UNMEASURED")

    def test_embers_hearth_pictures_have_a_play_zoom_twin(self):
        """Ignition range, ArchSmall 2026-12-15: the off-screen captures of the hearth showed a dark square and no campfire
        on the cell where staged_hearth read the campfire standing; the fresh judge refused the picture (GROUNDS PLAYER).
        Each hearth picture gets a twin from the game's on-screen frame at play zoom, so the judge sees what a player sees."""
        import sc_embers as em
        session = FakeSession()
        em.collect(session, K.Reader(session))
        shots = getattr(session, "shot_names", [])
        for off, on in (("embers_calm_hearth", "embers_calm_hearth_screen"), ("embers_gale_hearth", "embers_gale_hearth_screen")):
            with self.subTest(picture=off):
                self.assertIn((off, False), shots)
                self.assertIn((on, True), shots)

    def test_fan_sealed_decay_is_read_from_the_peak_not_from_plus_60(self):
        """Ignition range, ArchSmall 2026-12-15 (rehearse after the night fixes): the powered sealed BlindSmoke corridor
        summed 1.333 at +60, 2.529 at +600 and 1.702 at +1800; rehearse5 and rehearse4 summed about 3.83 at +60 and 2.47
        at +600. How much of the puff has reached the gas grid by +60 varies by run, so "less at +1800 than at +60" read a
        race. Decay is read from the larger of the +60 and +600 sums; a gas that never decays still fails."""
        import sc_fan as fan

        def verdict(r):
            return next(x["verdict"] for x in fan.decide(r) if x["id"] == "native_decay_blind")

        def mass(total):
            return [0.0] * 12 + [total / 4.0, total / 4.0, total / 4.0, total / 4.0]

        live = dict(fan.GOOD)
        live.update({"blind_on_sealed.t0.mass": mass(1.333), "blind_on_sealed.t1.mass": mass(2.529),
                     "blind_on_sealed.t2.mass": mass(1.702), "blind_off_sealed.t0.mass": mass(1.333),
                     "blind_off_sealed.t1.mass": mass(1.627), "blind_off_sealed.t2.mass": mass(0.514)})
        self.assertEqual(verdict(live), "PASS")
        kept = dict(live, **{"blind_on_sealed.t2.mass": mass(2.529)})
        self.assertEqual(verdict(kept), "FAIL")

    def test_fire_sense_a_meal_still_being_eaten_is_not_read_as_no_meal(self):
        """Ignition range, ArchSmall 2026-12-15 (rehearse4): the hungry colonist was on Ingest with the home fire burning
        when the 600-tick watch closed, food 0.080 -> 0.076; nutrition lands only when the 500-tick meal ends (vanilla
        IngestibleProperties.baseIngestTicks). The watch waits for the meal to end; the control rows still read at +600,
        and no tick is played past the later of the meal and +600. Fire duty first still reads no meal first."""
        import sc_fire_sense as fs
        from unittest import mock

        def run(first_job_at, eat_from, eat_done):
            clock = {"t": 0}
            got = {}

            def play(_s, n):
                clock["t"] += n

            class Rd(object):
                def read(self, key, who, path):
                    t = clock["t"]
                    if path == fs.FOOD:
                        v = 0.95 if t >= eat_done else 0.08 - t / 150000.0
                    else:
                        v = first_job_at[1] if first_job_at[0] <= t < eat_from else ("Ingest" if t >= eat_from else "Wait")
                    got[key] = {"state": K.OK, "v": v}
                    return got[key]

                def map_field(self, key, field, at=None):
                    got[key] = {"state": K.OK, "v": True}
                    return got[key]

                def put(self, key, reading):
                    got[key] = reading

            rd = Rd()
            with mock.patch.object(fs.K, "play", play):
                fs._watch_fire_duty(None, rd, rd.read("t0.food", "hungry", fs.FOOD))
            return got, clock["t"]

        got, played = run((10 ** 9, "Wait"), 150, 700)
        self.assertIs(got["hungry.ate_before_duty"]["v"], True)
        self.assertGreater(got["S1.food"]["v"], 0.5)
        self.assertLessEqual(played, 700 + fs.DUTY_POLL)
        got, played = run((100, "BeatFire"), 400, 900)
        self.assertIs(got["hungry.ate_before_duty"]["v"], False)
        self.assertGreaterEqual(played, 600)

    def test_fire_edge_ember_does_not_excuse_spread_across_the_bare_break(self):
        import sc_fire_edge as fe

        readings = dict(fe.GOOD)
        spread = [-1] * 4 + [4010] + [-1] * 3
        ember = [-1] * 3 + [4000] + [-1] * 4
        readings.update({"beyond.bare.spread": spread, "beyond.bare.ember": ember,
                         "beyond.bare.lit": [max(a, b) for a, b in zip(spread, ember)],
                         "beyond.bare.source_x": [-1] * 4 + [ORIGIN[0] + 31] + [-1] * 3,
                         "station.origin_x": ORIGIN[0]})

        def verdict():
            return next(r["verdict"] for r in fe.decide(readings) if r["id"] == "bare_holds")

        self.assertEqual(verdict(), "FAIL")
        # A local spread from the ember-seeded far bank is allowed.
        readings["beyond.bare.source_x"][4] = ORIGIN[0] + 35
        self.assertEqual(verdict(), "PASS")

    def test_fire_edge_each_two_wide_break_is_probed_on_both_rows(self):
        import sc_fire_edge as fe

        session = FakeSession()
        fe.collect(session, K.Reader(session))
        reads = set(session.reads)
        for lane, z in fe.LANES2.items():
            first_x = 43 if lane == "foam" else 34
            for field in ("spreadLitTick", "emberLitTick", "litTick"):
                with self.subTest(lane=lane, field=field):
                    for row in (z, z + 1):
                        for x in range(first_x, first_x + 4):
                            cell = (ORIGIN[0] + x, ORIGIN[1] + row)
                            self.assertTrue(("map", S.mp(field, cell)) in reads, "missing %s at %s" % (field, cell))

    def test_breathing_lane_walls_are_staged_unowned(self):
        """A lane wall the player owns is a roof holder: vanilla's AutoBuildRoofAreaSetter marks the closed room it bounds for
        roofing and free colonists roof it (live pass 3 dn_calm_air, 2026-12-03: lane 0 became one sealed room near +2820 and
        its refuge read harm 8.6). Every Granite wall sc_breathing stages is unowned (faction "none")."""
        import sc_breathing as breathing
        session = FakeSession()
        breathing.collect(session, K.Reader(session))
        walls = {a: sp for a, (g, sp) in session.specs.items() if g == "things" and sp.get("thing") == "Granite"}
        owned = sorted(a for a, sp in walls.items() if sp.get("faction") != "none")
        self.assertGreater(len(walls), 0, "sc_breathing staged no Granite wall")
        self.assertEqual(owned, [], "%d of %d lane walls staged owned (limit 0), first %s" % (len(owned), len(walls), owned[:3]))
        self.assertEqual(session.faults, [])

    def test_the_fake_stage_refuses_what_the_library_refuses(self):
        """This fake stands in for scene_names.stage, so a spec key the library refuses BAD_ARGS is a fault here too."""
        session = FakeSession()
        session.stage(station=dict(size=(5, 5)), things={"a": dict(thing="Granite", at=(1, 1), faction="none"),
                                                         "b": dict(thing="Granite", at=(2, 1), owner="none"),
                                                         "c": dict(thing="Granite", at=(3, 1), faction=None)},
                      cast={"p": dict(kind="Colonist", at=(1, 2), faction="player")})
        self.assertEqual(len(session.faults), 2, session.faults)
        self.assertTrue(any("things.b takes no owner" in f for f in session.faults), session.faults)
        self.assertTrue(any("things.c faction None" in f for f in session.faults), session.faults)

    def test_uncollected_decision_key_is_a_wiring_failure(self):
        import types
        import sc_cover

        def decide(readings):
            fallback = K.unread("no clear reading") if readings["tick.order"] == K.unread("planted: could not look") else 1
            rows = K.Rows(dict(readings, fallback=readings.get("misspelled", fallback)))
            rows.check("extra", "live measurement", lambda value: value == 1, "fallback")
            return sc_cover.decide(readings) + rows.rows

        scene = types.SimpleNamespace(**dict(vars(sc_cover), decide=decide))
        faults = check_module(scene, "", [])
        self.assertTrue(any("never reads" in fault and "misspelled" in fault for fault in faults), faults)

    def test_breath_death_attribution_uses_the_lethal_health_entry(self):
        import re

        patches = open(os.path.join(HERE, "Source", "Game", "Patches.cs"), encoding="utf-8").read()
        kill = patches.split("class Patch_Pawn_Kill", 1)[1].split("[HarmonyPatch", 1)[0]
        self.assertRegex(kill, r"NoteDeath\([^;]*, exactCulprit, __state.inToxGas\)")
        breathing = open(os.path.join(HERE, "Source", "Game", "Breathing.cs"), encoding="utf-8").read()
        note = re.search(r"public void NoteDeath\([^}]+", breathing).group()
        self.assertIn('culprit.def.defName == "RM_SmokeInhalation"', note)
        self.assertIn('culprit.def.defName == "ToxGasExposure"', note)
        self.assertIn("inToxGas && culprit.def == HediffDefOf.ToxicBuildup", note)
        self.assertIn("if (!smoke && !gas) return", note)

    def test_timeout_is_unread(self):
        detail = "bridge timed out reading RM_CompGasFan"

        class Session:
            def read(self, target, path):
                value = _V(None)
                value.state, value.detail = "error", detail
                return value

        class RaisingSession:
            def read(self, target, path):
                raise RuntimeError(detail)

        for session in (Session(), RaisingSession()):
            with self.subTest(session=type(session).__name__):
                rd = K.Reader(session)
                rd.read("payload", "fan", S.comp(S.FAN, "pushing"))
                row = K.Rows(rd.r).check("payload", "payload read", bool, "payload")
                self.assertEqual(row["verdict"], "UNMEASURED")

    def test_each_effect_once_smoke_timeout_cannot_pass(self):
        import sc_each_effect_once as effects

        class SmokeRead(FakeSession):
            detail = "bridge timed out"

            def _answer(self, target, path):
                value = super()._answer(target, path)
                if (target, path) == ("static:" + effects.SHOW, "smokeInWindow"):
                    value.state, value.detail = "error", self.detail
                return value

        for detail, expected in (("bridge timed out", "UNMEASURED"),
                                 ("no type '%s' is loaded" % effects.SHOW, "PASS")):
            with self.subTest(detail=detail):
                session = SmokeRead()
                session.detail = detail
                rd = K.Reader(session)
                effects.collect(session, rd)
                readings = dict(effects.GOOD, **{"t2.ek_smoke": rd.r["t2.ek_smoke"]})
                row = next(r for r in effects.decide(readings) if r["id"] == "one_blast_smoke")
                self.assertEqual(row["verdict"], expected)

    def test_each_effect_once_guard_loads_without_fcntl(self):
        """The live scene runs under Windows python.exe, which has no fcntl; Explosive Knockback's guard module imports
        it at its top. Ignition visit 1 (2026-12-11): one_blast_smoke read ModuleNotFoundError. The guard must load and
        its gone() must run with fcntl unavailable, and the stand-in must not stay in sys.modules."""
        import sc_each_effect_once as effects
        saved = sys.modules.get("fcntl", "absent")
        sys.modules["fcntl"] = None          # a None entry makes `import fcntl` raise ImportError, as on Windows
        try:
            guard = effects._load_handoff_guard()
            self.assertIs(sys.modules.get("fcntl"), None)
            rows = {}
            guard.line = lambda ok, ident, *a: rows.__setitem__(ident, ok)
            guard.gone()
            self.assertTrue({"G_CODE_GONE", "G_PLANTED_VANILLA_SMOKE", "G_DEFS_GONE", "G_ART_GONE"} <= rows.keys())
        finally:
            if saved == "absent":
                sys.modules.pop("fcntl", None)
            else:
                sys.modules["fcntl"] = saved

    def test_blast_detects_wall_soot_leaking_within_radius(self):
        import sc_blast as blast

        session = FakeSession()
        rd = K.Reader(session)
        blast.collect(session, rd)
        # The planted fault paints every shielded wall in the blast radius.
        dx, dz = blast.WALL_FAR[0] - blast.B[0], blast.WALL_FAR[1] - blast.B[1]
        soot = 1 if dx * dx + dz * dz <= 36 else 0
        self.assertIn(("map", S.mp("sootLevel", rd.at(blast.WALL_FAR))), session.reads)
        readings = dict(blast.GOOD, **{"first.sootlevel.wall_far": soot})
        self.assertEqual(K.verdict_of(blast.decide(readings)), "FAIL")

    def test_ash_storm_detects_shallow_ash_under_roofed_stack(self):
        import sc_ash_storm as storm

        class RoofLeak(FakeSession):
            def _answer(self, target, path):
                value = super()._answer(target, path)
                if path == S.mp("ashDepth", tuple(a + b for a, b in zip(ORIGIN, storm.PAY["R"][1]))):
                    value.v = 0.20
                return value

        session = RoofLeak()
        rd = K.Reader(session)
        storm.collect(session, rd)
        readings = dict(storm.GOOD, **{"S2.roof": rd.r["S2.roof"]})
        self.assertEqual(K.verdict_of(storm.decide(readings)), "FAIL")

    def test_missing_surface_name_is_absent(self):
        for detail in (
            "step 'comp<RM_CompGasFan>': no comp of class 'RM_CompGasFan'; it has: ",
            "step 'pushing': no field 'pushing' on RimMandrake.Ignition.RM_CompGasFan; it has: parent",
        ):
            with self.subTest(detail=detail):
                self.assertEqual(K.classify("error", None, detail)["state"], K.ABSENT)

    def test_gone_thing_makes_rectangle_unread(self):
        class Session:
            values = []

            def read_many(self, **kwargs):
                return self.values

        session = Session()
        rd = K.Reader(session)
        rd.origin = ORIGIN
        gone = _V(None)
        gone.state, gone.detail = "gone", "destroyed"
        session.values = [gone]
        self.assertEqual(W.things(session, rd, "mounds", (0, 0), S.DUNES_CACHE)["state"], K.UNREAD)
        session.values = [_V("Steel")]
        self.assertEqual(W.things(session, rd, "mounds", (0, 0), S.DUNES_CACHE), K.ok([]))


class DenseTests(unittest.TestCase):
    """scenes/dense.py promises P1-P4 on every dense scenario module (dn_*.py), against FakeSession."""

    @staticmethod
    def _dense():
        import dense
        mods = [importlib.import_module(os.path.splitext(os.path.basename(p))[0])
                for p in sorted(glob.glob(os.path.join(SCENES_DIR, "dn_*.py")))]
        return dense, mods

    def test_the_settings_scene_waits_for_the_stove_before_the_flame(self):
        """In a freshly loaded game the stove's power net connected later than +60 and +120 (live pass 7, 2026-12-04:
        staged_stove read [false, false], late read true), so the staging row read INVALID. The scene waits for the
        stove's power, in steps, before it lights anything, and keeps how long it waited."""
        import sc_settings
        fs = FakeSession()
        seen = {"n": 0, "fire_before_power": False}
        plain = fs._answer

        def answer(target, path):
            if target == "stove" and "powerOnInt" in str(path):
                seen["n"] += 1
                fs.reads.append((target, path))
                return _V(seen["n"] > 3)
            return plain(target, path)
        fs._answer = answer
        place = fs.act.place

        def placed(thing, *a, **k):
            if thing == "Fire" and seen["n"] <= 3:
                seen["fire_before_power"] = True
            return place(thing, *a, **k)
        fs.act.place = placed
        rd = K.Reader(fs)
        sc_settings.collect(fs, rd)
        self.assertEqual(rd.r["pre.stove_on"]["v"], True, "pre.stove_on reads %r" % (rd.r["pre.stove_on"],))
        self.assertEqual(rd.r["pre.stove_wait"]["v"], 3 * sc_settings.POWER_STEP)
        self.assertFalse(seen["fire_before_power"], "a flame was placed before the stove read powered")

    def test_settings_power_timeout_stops_before_ignition(self):
        import sc_settings

        class UnpoweredSession(FakeSession):
            def _answer(self, target, path):
                value = super()._answer(target, path)
                if (target, path) == ("stove", "comp<CompPowerTrader>.powerOnInt"):
                    value.v = False
                return value

        session = UnpoweredSession()
        rd = K.Reader(session)
        sc_settings.collect(session, rd)
        for verb, args, kwargs in session.acts:
            self.assertFalse(verb == "damage" and kwargs.get("kind") == "Flame",
                             "applied Flame damage after the stove power wait timed out")
            self.assertFalse(verb == "place" and args[0] == "Fire",
                             "placed Fire after the stove power wait timed out")
        self.assertEqual(rd.r["pre.stove_on"]["v"], False)
        self.assertEqual(rd.r["pre.stove_wait"]["v"], sc_settings.POWER_WAIT)
        self.assertEqual(K.verdict_of(sc_settings.decide(rd.r)), "INVALID")

    def test_no_scenario_saves_an_early_look_that_is_kept(self):
        """The early-look save is a changing raw call (rimworld/save_game): it stamps the game process EXPLORED, so that
        scenario and every later run in the process count for no bar (scene_verdicts.bar_refusal; live passes 1-6, every
        dn_turn_north run and its successors). Once version/early_look.json holds the keeper save, no scenario saves it again."""
        with open(os.path.join(REPO, "design", "concepts", "Ignition", "version", "early_look.json"), encoding="utf-8") as f:
            kept = json.load(f).get("save")
        _, mods = self._dense()
        again = [m.SCENARIO for m in mods if getattr(m, "EARLY_LOOK", None)]
        self.assertFalse(kept and again, "the early look %s is kept, and %s save it again" % (kept, again))

    def test_every_scenario_passes_the_accept_import_check(self):
        """A scene imports scene only (scene.prepare_accept, IMPORTS_OLD_LAYER): live pass 2 was refused in 2 s on every
        scenario because dense.py imported scene_names, which reaches clockgate through conds_dsl."""
        import scene
        names = sorted(f for f in os.listdir(os.path.join(HERE, "scenes")) if f.startswith(("dn_", "sc_")) and f.endswith(".py"))
        bad = {}
        for f in names:
            _, old, _ = scene.scene_imports(os.path.join(HERE, "scenes", f), REPO)
            if old:
                bad[f] = old
        self.assertEqual({}, bad)

    def test_every_scene_is_in_one_scenario(self):
        dense, mods = self._dense()
        spec = json.load(open(SCENES_JSON, encoding="utf-8"))
        members = [m for d in mods for m in d.MEMBERS]
        self.assertEqual(len(members), len(set(members)), "a scene in two scenarios")
        missing = sorted({s["id"] for s in spec["scenes"]} - set(members) - {"sc_settings"})
        self.assertEqual(missing, [], "scenes no dense scenario runs (sc_settings runs alone: its session overlay)")

    def test_p1_each_member_reads_what_it_reads_alone(self):
        dense, mods = self._dense()
        for d in mods:
            ms = [importlib.import_module(n) for n in d.MEMBERS]
            solo = {}
            for m in ms:
                got, _ = dense.collect_all(FakeSession(), [m], real_run=lambda gap: None)
                solo[m.SCENE] = got[m.SCENE][1].reads_at
            ticks = []
            got, clock = dense.collect_all(FakeSession(), ms, real_run=lambda gap: ticks.append(gap), margin=d.MARGIN)
            for m in ms:
                with self.subTest(scenario=d.SCENARIO, member=m.SCENE):
                    self.assertIsNone(got[m.SCENE][2])
                    self.assertEqual(got[m.SCENE][1].reads_at, solo[m.SCENE], "P1: same reads at the same local ticks")
            self.assertTrue(all(g > 0 for g in ticks), "the clock only moves forward")

    def test_p2_aliases_are_namespaced(self):
        dense, mods = self._dense()
        for d in mods:
            ms = [importlib.import_module(n) for n in d.MEMBERS]
            fs = FakeSession()
            dense.collect_all(fs, ms, real_run=lambda gap: None)
            tags = tuple(dense.tag_of(m) + "_" for m in ms)
            bad = [a for a in fs.where if not a.split("[")[0].startswith(tags)]
            self.assertEqual(bad, [], "P2: %s staged un-namespaced aliases" % d.SCENARIO)
            read_targets = {tg for tg, _ in fs.reads if tg not in ("map", "rectangle") and not str(tg).startswith(("static:", "thing:"))}
            self.assertEqual(sorted(x for x in read_targets if not str(x).startswith(tags)), [], "P2: reads name only own aliases")

    def test_p2_member_cannot_read_another_members_qualified_alias(self):
        dense, _ = self._dense()
        import types

        def owner(s, rd):
            s.stage(cast={"pawn": dict(kind="Colonist", at=(1, 1))})

        def neighbor(s, rd):
            s.stage()
            s.read("a_pawn", "positionInt")

        members = [types.SimpleNamespace(SCENE="sc_a", collect=owner),
                   types.SimpleNamespace(SCENE="sc_b", collect=neighbor)]
        session = FakeSession()
        got, _ = dense.collect_all(session, members, real_run=lambda gap: None)
        self.assertIsNone(got["sc_a"][2])
        self.assertNotIn(("a_pawn", "positionInt"), session.reads)
        self.assertIn("a_pawn", got["sc_b"][2])

    def test_p2_tags_that_could_share_an_alias_are_refused(self):
        dense, _ = self._dense()
        import types
        a = types.SimpleNamespace(SCENE="sc_a", collect=lambda s, rd: None, decide=lambda r: [])
        ab = types.SimpleNamespace(SCENE="sc_a_b", collect=lambda s, rd: None, decide=lambda r: [])
        with self.assertRaises(ValueError):
            dense.collect_all(FakeSession(), [a, ab], real_run=lambda gap: None)

    def test_p3_a_member_that_raises_is_its_own(self):
        dense, _ = self._dense()
        import types
        good = importlib.import_module("sc_plumes")
        bad = types.SimpleNamespace(SCENE="sc_broken", BAR="x", STATION=dict(size=(4, 4)),
                                    collect=lambda s, rd: (_ for _ in ()).throw(RuntimeError("planted")),
                                    decide=lambda r: [])
        got, _ = dense.collect_all(FakeSession(), [bad, good], real_run=lambda gap: None)
        self.assertIn("planted", got["sc_broken"][2])
        self.assertIsNone(got["sc_plumes"][2])
        rows = dense.decide_all([bad], got)["sc_broken"]
        self.assertEqual([r["verdict"] for r in rows], ["UNMEASURED"])

    def test_p3_a_batch_that_cannot_open_frees_the_lock(self):
        dense, _ = self._dense()
        import threading
        import types

        class BadBatch(object):
            def __enter__(self):
                raise RuntimeError("planted batch fault")

            def __exit__(self, *x):
                return False

        fs = FakeSession()
        fs.act.batch = lambda: BadBatch()

        def broken(s, rd):
            K.stage(s, rd, station=dict(size=(4, 4)), things={"x": dict(thing="Steel", at=(1, 1))})
            with s.act.batch() as b:
                b.place("Steel", (1, 1))
        bad = types.SimpleNamespace(SCENE="sc_badbatch", BAR="x", STATION=dict(size=(4, 4)), collect=broken, decide=lambda r: [])
        good = importlib.import_module("sc_fan")
        done = {}

        def go():
            done["got"] = dense.collect_all(fs, [bad, good], real_run=lambda gap: None)[0]
        th = threading.Thread(target=go, daemon=True)
        th.start()
        th.join(20)
        self.assertFalse(th.is_alive(), "P3: a member whose batch failed to open kept the lock (deadlock)")
        self.assertIn("planted batch fault", done["got"]["sc_badbatch"][2])
        self.assertIsNone(done["got"]["sc_fan"][2])

    def test_the_early_look_hook_runs_between_calls(self):
        dense, _ = self._dense()
        ms = [importlib.import_module(n) for n in ("sc_plumes", "sc_ash")]
        seen, state = [], {}
        orig = dense.Clock.__init__

        def spy(self_, real_run, lk, at_tick=None):
            orig(self_, real_run, lk, at_tick)
            state["clock"] = self_

        def hook(now):
            seen.append((now, any(v == "running" for v in state["clock"].state.values())))
        dense.Clock.__init__ = spy
        try:
            dense.collect_all(FakeSession(), ms, real_run=lambda gap: None, at_tick=hook)
        finally:
            dense.Clock.__init__ = orig
        self.assertTrue(seen and all(not running for _, running in seen), "the hook ran while a member was mid-call")
        self.assertEqual([n for n, _ in seen], sorted(n for n, _ in seen), "the hook sees the clock move forward")

    def test_the_judged_run_follows_a_settle_run(self):
        # pass 1 (2026-12-03): pawns that died in the last clock step opened the judged run's trace with corpse links the
        # judge cannot prove; one settle run after the members takes those links, and the judged run starts clean
        dense, _ = self._dense()
        runs = []

        class S(object):
            def run(self, until=None, limit=None, **k):
                runs.append(until)
        dense.finish(S(), type("C", (), {"end": 60, "limit": 120})())
        self.assertEqual(runs, [dense.SETTLE_TICKS, 60], "a settle run, then the judged run")

    def test_p4_the_game_runs_only_while_every_member_waits(self):
        dense, _ = self._dense()
        ms = [importlib.import_module(n) for n in ("sc_fan", "sc_blast")]
        state = {}

        def run(gap):
            clock = state["clock"]
            self.assertFalse(any(v == "running" for v in clock.state.values()), "P4: a member was mid-call")
        lock = __import__("threading").RLock()
        orig = dense.Clock.__init__

        def spy(self_, real_run, lk, at_tick=None):
            orig(self_, real_run, lk, at_tick)
            state["clock"] = self_
        dense.Clock.__init__ = spy
        try:
            dense.collect_all(FakeSession(), ms, lock=lock, real_run=run)
        finally:
            dense.Clock.__init__ = orig


    def test_p5_a_member_that_neither_asks_nor_ends_stops_the_clock_with_its_name(self):
        """Live pass 3 (2026-12-03): dn_calm_air's first member stayed inside its staging for 64 min, the game paused, and
        the clock waited with no end and no line. A member that neither asks for ticks nor ends within the clock's stall
        limit stops the drive with an error that names it; a member that asks in time is never stopped."""
        dense, _ = self._dense()
        import threading
        import time
        clock = dense.Clock(lambda gap: None, threading.RLock())
        clock.stall_s = 0.3
        clock.join("stuck")
        clock.join("quick")
        hold = threading.Event()

        def quick():
            clock.ask("quick", 10)
            clock.leave("quick")
        threading.Thread(target=quick, daemon=True).start()
        threading.Thread(target=lambda: hold.wait(10), daemon=True).start()   # "stuck" never asks nor leaves
        got = {}

        def drive():
            try:
                clock.drive()
            except Exception as e:
                got["e"] = e
        t = threading.Thread(target=drive, daemon=True)
        t0 = time.monotonic()
        t.start()
        t.join(5)
        hold.set()
        self.assertFalse(t.is_alive(), "P5: the clock waited on a stuck member with no end")
        self.assertIn("stuck", str(got.get("e")), "P5: the stop names the member that did not move")
        self.assertNotIn("quick", str(got.get("e")).split("did not")[0], "P5: a member that asked in time is not named")
        self.assertLess(time.monotonic() - t0, 5)

    def _run_dense_with_real_checks_check(self, members, *, scenario="wk_test", early=None):
        """Exercise dense.run(module) with a fake scene.open and real scene_judge.checks_check."""
        dense, _ = self._dense()
        import contextlib
        import io
        import tempfile
        import types
        from unittest.mock import patch
        rimflow = os.path.join(REPO, "src", "RimMandrake", "rimflow")
        if rimflow not in sys.path:
            sys.path.insert(0, rimflow)
        import scene_judge

        seen = {"checks": [], "judged_dir": None}
        with tempfile.TemporaryDirectory() as td:
            class RunFakeSession(FakeSession):
                def __init__(self):
                    super().__init__()
                    self.run_dir = td

                def raw(self, tool, **kw):
                    return {"success": True}

            @contextlib.contextmanager
            def fake_open(game, contract=None, needs=None):
                yield RunFakeSession()

            def fake_judge(folder, rejudge=False, checks=None):
                seen["judged_dir"] = folder
                seen["checks"].append(checks)
                if checks is not None:
                    scene_judge.checks_check(checks)
                verdicts = [r["verdict"] for r in (checks or ())]
                if "FAIL" in verdicts:
                    out = "MOD FAILURE"
                elif "INVALID" in verdicts:
                    out = "APPARATUS FAULT"
                elif "UNMEASURED" in verdicts:
                    out = "COULD NOT LOOK"
                else:
                    out = "SUCCESS"
                return types.SimpleNamespace(outcome=out)

            fake_scene = types.SimpleNamespace(
                LAUNCH={"game": "ArchBig"},
                plant=lambda: None,
                open=fake_open,
                judge=fake_judge,
                Refused=scene_judge.Refused,
                names=NAMES,
            )
            mod = types.SimpleNamespace(
                SCENARIO=scenario,
                MEMBERS=tuple(m.SCENE for m in members),
                BIG_MAP=True,
                MARGIN=8,
                EARLY_LOOK=early,
            )
            prev_progress = dense.PROGRESS
            try:
                with contextlib.redirect_stdout(io.StringIO()), \
                     patch.dict(sys.modules, {"scene": fake_scene}), \
                     patch.object(dense, "member_modules", return_value=members), \
                     patch.object(K, "standard_contract", return_value=types.SimpleNamespace(end=60, limit=120)):
                    try:
                        dense.run(mod)
                        rc = 0
                    except SystemExit as e:
                        rc = e.code
            finally:
                dense.PROGRESS = prev_progress
            readings_exists = os.path.isfile(os.path.join(td, "readings.json"))
        return rc, seen, readings_exists

    def test_run_passes_checks_none_when_all_walk_members_decide_no_rows(self):
        """Walk-look Run 14 (2026-12-16): once walk_turn_north swapped its last sc_* member to wk_plumes, every
        member's decide() returned [] and dense.run called scene.judge(folder, checks=[]), which scene_judge.checks_check
        refuses with BAD_CHECKS. Walk-only runs with zero errors must pass checks=None."""
        import types
        m1 = types.SimpleNamespace(
            SCENE="wk_one", BAR="plumes", STATION=dict(size=(6, 6)),
            contract=lambda: K.standard_contract("wk one", []),
            collect=lambda s, rd: (K.stage(s, rd, station=dict(size=(6, 6)), things={"a": dict(thing="Steel", at=(1, 1))}), K.play(s, 10)),
            decide=lambda r: [],
        )
        m2 = types.SimpleNamespace(
            SCENE="wk_two", BAR="ash", STATION=dict(size=(6, 6)),
            contract=lambda: K.standard_contract("wk two", []),
            collect=lambda s, rd: (K.stage(s, rd, station=dict(size=(6, 6)), things={"b": dict(thing="Steel", at=(1, 1))}), K.play(s, 10)),
            decide=lambda r: [],
        )
        rc, seen, has_readings = self._run_dense_with_real_checks_check([m1, m2])
        self.assertEqual(rc, 0)
        self.assertEqual(seen["checks"], [None])
        self.assertTrue(has_readings)

    def test_run_passes_member_error_row_when_walk_member_raises(self):
        """Guard: a walk-only member that raises in collect() still produces a non-empty UNMEASURED member_ran row
        passed to scene.judge, so the run never reads SUCCESS."""
        import types
        broken = types.SimpleNamespace(
            SCENE="wk_broken", BAR="plumes", STATION=dict(size=(6, 6)),
            contract=lambda: K.standard_contract("wk broken", []),
            collect=lambda s, rd: (_ for _ in ()).throw(RuntimeError("planted walk fault")),
            decide=lambda r: [],
        )
        rc, seen, _ = self._run_dense_with_real_checks_check([broken])
        self.assertEqual(rc, 1)
        self.assertEqual(len(seen["checks"]), 1)
        rows = seen["checks"][0]
        self.assertIsInstance(rows, list)
        self.assertEqual([(r["id"], r["verdict"]) for r in rows], [("wk_broken:member_ran", "UNMEASURED")])

    def test_run_still_passes_nonempty_check_rows_to_judge(self):
        """Guard: a scenario whose member returns check rows still passes those rows to scene.judge."""
        import types
        bar_mod = types.SimpleNamespace(
            SCENE="sc_bar", BAR="plumes", STATION=dict(size=(6, 6)),
            contract=lambda: K.standard_contract("bar check", []),
            collect=lambda s, rd: (K.stage(s, rd, station=dict(size=(6, 6)), things={"a": dict(thing="Steel", at=(1, 1))}), K.play(s, 10)),
            decide=lambda r: [{"id": "r1", "verdict": "FAIL", "text": "planted bar failure"}],
        )
        rc, seen, _ = self._run_dense_with_real_checks_check([bar_mod])
        self.assertEqual(rc, 1)
        self.assertEqual(seen["checks"], [[{"id": "sc_bar:r1", "verdict": "FAIL", "text": "planted bar failure"}]])

class SoundDefTests(unittest.TestCase):
    """The fire's crackle-to-roar mix (Defs/SoundDefs/RM_Ignition_Sounds.xml; fresh read of 9f5cb473: a test gap)."""

    def test_roar_mix_resolves_and_responds(self):
        import xml.etree.ElementTree as ET
        root = ET.parse(os.path.join(HERE, "Defs", "SoundDefs", "RM_Ignition_Sounds.xml")).getroot()
        sd = [d for d in root.findall("SoundDef") if d.findtext("defName") == "RM_IgnitionFireRoar"]
        self.assertEqual(len(sd), 1, "one RM_IgnitionFireRoar")
        self.assertEqual(sd[0].findtext("sustain"), "True", "a sustainer")
        subs = {li.findtext("name"): li for li in sd[0].find("subSounds")}
        self.assertEqual(sorted(subs), ["crackle", "roar"])

        def curve(li):
            pm = li.find("paramMappings").find("li")
            self.assertEqual(pm.find("inParam").findtext("inParamName"), "IgnitionRoar")
            self.assertTrue(pm.find("outParam").get("Class").endswith("SoundParamTarget_Volume"))
            return [tuple(float(x) for x in p.text.strip("() ").split(",")) for p in pm.find("curve").find("points")]
        for name, li in subs.items():
            # the clip vanilla's own FireBurning plays (RimSage: SoundDef FireBurning, AudioGrain_Clip Misc/Fire/BurningLoop)
            self.assertEqual(li.find("grains").find("li").findtext("clipPath"), "Misc/Fire/BurningLoop", name)
        crackle, roar = curve(subs["crackle"]), curve(subs["roar"])
        self.assertGreater(crackle[0][1], crackle[-1][1], "the crackle falls as the roar rises")
        self.assertEqual(roar[0], (0.0, 0.0), "no roar at IgnitionRoar 0")
        self.assertEqual(roar[-1], (1.0, 1.0), "full roar at IgnitionRoar 1")


def component_path_allowed(target, path):
    if not path.startswith("comp<"):
        return True
    match = COMP_PATH.fullmatch(path)
    if not match:
        return False
    cls, field, cell = match.groups()
    if "comp<%s>" % cls == S.MAPCOMP:
        return target == "map" and field in S.MAP_FIELDS and (
            cell is None or "map-sized" in S.MAP_FIELDS[field])
    fields = S.COMPS.get(cls, VANILLA_COMP_FIELDS.get(cls, {}))
    return target != "map" and field in fields and cell is None


class DecisionReadings(dict):
    def __init__(self, readings):
        super().__init__(readings)
        self.accessed = set()

    def get(self, key, default=None):
        self.accessed.add(key)
        return super().get(key, default)

    def __getitem__(self, key):
        self.accessed.add(key)
        return super().__getitem__(key)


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
    good = DecisionReadings(m.GOOD)
    green = m.decide(good)
    need = set(m.GOOD) | good.accessed
    missing = sorted(need - set(rd.r))
    if missing:
        bad.append("wiring: decide reads %d values collect never reads: %s" % (len(missing), ", ".join(missing[:6])))
    for d in sorted(x for x in sess.defs if x):
        if d not in VANILLA | set(getattr(m, "VANILLA_VERIFIED", ())) and d not in S.DEFS and d not in S.FIXTURES:
            bad.append("wiring: staged def %s is neither verified vanilla nor promised by the surface" % d)
    for d in staged_cut_defs(sess):
        bad.append("wiring: the scene stages or places %s, which the SHIP Cherry Picker list cuts; every test tier loads that "
                   "list and the shipped game has no %s: stage a def the list keeps" % (d, d))
    for d in worn_cut_defs(sess):
        bad.append("wiring: a Wear order targets %s, which the SHIP Cherry Picker list cuts; every test tier loads that "
                   "list, and Cherry Picker skips the Wear: stage an apparel the shipped game keeps" % d)
    for target, path in sess.reads:
        if not component_path_allowed(target, str(path)):
            problem = "wiring: component path %s on %s is outside the runtime surface" % (path, target)
            if problem not in bad:
                bad.append(problem)
    bad += ["frame: %s" % f for f in sorted(set(sess.faults))[:6]]
    raw_pos = sorted({p for _t, p in sess.reads if str(p).split(".")[0] in ("Position", "positionInt")} - {"positionInt"})
    if raw_pos:
        bad.append("frame: reads %s; read a position with rd.pos (a station cell), never its parts" % ", ".join(raw_pos))
    src = open(m.__file__, encoding="utf-8").read()
    if re.search(r"(?<![\w.])s\.stage\(", src):
        bad.append("frame: calls s.stage directly; stage with K.stage(s, rd, ...) so the station corner is known")
    if sess.runs < 1:
        bad.append("wiring: collect() plays no run (the judge needs the session's last run)")
    # decisions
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
    if a.only is not None:
        selected = set(a.only.split(","))
        unknown = sorted(selected - set(want))
        if unknown:
            ap.error("unknown scene IDs: %s" % ", ".join(repr(sid) for sid in unknown))
        want = [w for w in want if w in selected]
    problems, out = [], []
    if not a.only:
        with open(TEST_TABLE, encoding="utf-8") as f:
            table = json.load(f)
        live = {row["id"] for row in table["tests"].values() if row["kind"] == "live_minimal"}
        problems.extend("%s: live test in test_table.json has no scenes.json entry" % sid for sid in sorted(live - set(want)))
    checks = unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(FixtureKindTests),
                                 unittest.defaultTestLoader.loadTestsFromTestCase(AshPayloadOutsideHomeTests),
                                 unittest.defaultTestLoader.loadTestsFromTestCase(ReadingRegressions),
                                 unittest.defaultTestLoader.loadTestsFromTestCase(DenseTests),
                                 unittest.defaultTestLoader.loadTestsFromTestCase(SoundDefTests)])
    result = unittest.TextTestRunner(stream=sys.stdout).run(checks)
    if not result.wasSuccessful():
        problems.append("shared reading regressions failed")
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
