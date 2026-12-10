#!/usr/bin/env python3
"""selftest_coldstorage_scenes.py -- offline verification of Cold Storage's twelve scene-library acceptance scenes.

Checks:
  1. Entry points: every scene in design/concepts/ColdStorage/scenes.json has a top-level `def scene_<id>` in
     src/RimStarWars/ColdStorage/coldstorage_scenes.py and is registered in SCENES.
  2. Clean imports: `scene.scene_imports` finds zero old-layer imports (IMPORTS_OLD_LAYER guard).
  3. Contracts: every scene's `scene.contract` builds offline with zero bridge calls.
  4. Wiring: every scene's `collect(s, rd)` runs cleanly against a strict recording FakeSession (enforcing
     scene_names.CAST_KEYS / THING_KEYS / TERRAIN_KEYS, alias rules, and station bounds) and populates every key
     that `decide(readings)` reads (no dead or misspelled key).
  5. Verdicts: for every scene, `decide(GOOD)` is PASS, `decide(all absent)` is FAIL, `decide(all unread)` is
     UNMEASURED (never PASS or FAIL), and every named mutant plant in PLANTS turns the verdict FAIL.
  6. Settings restore: every scene that toggles Mod Settings restores every modified field in its `finally` block,
     even when an error interrupts the scene mid-run.
  7. Probe retired & bridge hands wired: `Source/RM_ColdStorageProof.cs` is absent, and `JawaBenchHands.cs` /
     `JawaBenchGravshipTools.cs` declare the generic readers (`ambientTemp`, `inspectString`, `room`) and
     `jawa/gravship_relocate_same_map`.

Usage:
  python3 src/RimStarWars/ColdStorage/selftest_coldstorage_scenes.py
"""
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
SCENES_JSON = os.path.join(REPO, "design", "concepts", "ColdStorage", "scenes.json")
SCENES_PY = os.path.join(HERE, "coldstorage_scenes.py")
for p in (HERE, UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)

import scene  # noqa: E402
import scene_names as NAMES  # noqa: E402
import coldstorage_scenes as CS  # noqa: E402

ORIGIN = (100, 60)
ALIAS_RE = re.compile(r"^[A-Za-z_]\w*$")


class _Val(object):
    def __init__(self, v, state="ok", detail=""):
        self.state, self.v, self.detail = state, v, detail


class _Made(object):
    def __init__(self, cell):
        self.cell, self.state = cell, "ok"


class _Act(object):
    def __init__(self, sess):
        self.sess = sess

    def __getattr__(self, verb):
        def do(*a, **k):
            self.sess.acts.append((verb, a, k))
            if verb == "place":
                at = k.get("at", a[1] if len(a) > 1 else None)
                self.sess.inside("act.place", at)
            if verb == "job" and k.get("cell") is not None:
                self.sess.inside("act.job", k["cell"])
            return _Val(True)
        return do


class FakeSession(object):
    """Strict offline fake of scene.Session enforcing stage keys, alias grammar, station bounds, and setting writes."""

    def __init__(self, fail_on_run=None):
        self.id = "fake_session_1"
        self.act = _Act(self)
        self.rect = None
        self.where = {}
        self.reads = []
        self.raws = []
        self.acts = []
        self.runs = 0
        self.shots = 0
        self.faults = []
        self.settings = {
            "chillEnabled": True,
            "stasisEnabled": True,
            "stasisFlickerEnabled": True,
            "sealAgingEnabled": True,
            "unitsActAsHoppers": True,
            "wallUnitsBlockLight": False,
            "wallUnitsAirtight": True,
            "agingTimeMultiplier": 1.0,
            "sealFailureMultiplier": 1.0,
            "methodSandDry": False,
            "methodBrine": False,
            "methodSaltCrust": False,
            "methodEvaporativeCrock": False,
            "disabledUnits": [CS.UNIT_DRINKS],
        }
        self._fail_on_run = fail_on_run

    def inside(self, what, cell):
        if self.rect is None or cell is None:
            return
        x, z = int(cell[0]), int(cell[1])
        rx, rz, w, h = self.rect
        if not (rx <= x < rx + w and rz <= z < rz + h):
            self.faults.append("%s %s outside station %s" % (what, (x, z), self.rect))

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
        for gname, group, keys in (("cast", cast, NAMES.CAST_KEYS),
                                   ("things", things, NAMES.THING_KEYS),
                                   ("terrain", terrain, NAMES.TERRAIN_KEYS)):
            for alias, spec in (group or {}).items():
                if not ALIAS_RE.match(alias):
                    self.faults.append("bad alias %r" % (alias,))
                odd = sorted(set(spec) - keys)
                if odd:
                    self.faults.append("%s.%s has unknown keys %s" % (gname, alias, odd))
                at = spec.get("at")
                if isinstance(at, tuple):
                    cell = (o[0] + at[0], o[1] + at[1])
                    self.inside("%s.%s" % (gname, alias), cell)
                    got[alias] = _Made(cell)
                    self.where[alias] = cell
                elif isinstance(at, list):
                    made = []
                    for i, c0 in enumerate(at):
                        cell = (o[0] + c0[0], o[1] + c0[1])
                        self.inside("%s.%s[%d]" % (gname, alias, i), cell)
                        made.append(_Made(cell))
                        self.where["%s[%d]" % (alias, i)] = cell
                    got[alias] = made
        return got

    def read(self, target, path):
        self.reads.append((target, path))
        if target == "static:" + CS.SETTINGS:
            return _Val(self.settings.get(path, False))
        if path == "positionInt" and target in self.where:
            x, z = self.where[target]
            return _Val("%d,0,%d" % (x, z))
        if path == "inspectString":
            return _Val("Chill: -5 C (set -5 C)")
        if path == "ambientTemp":
            return _Val(25.0)
        if path.startswith("room."):
            return _Val(False if path.endswith("outdoors") else 25.0)
        if path == "modContentPack.PackageId":
            return _Val(CS.PACKAGE_ID)
        if path.endswith("ingredients"):
            return _Val(["Meat_Cow"])
        if path == "comp<CompStorageClimate>.currentTemp" and target == "locker_wrecked":
            return _Val(None, state="error", detail="step 'comp<CompStorageClimate>': no comp of class 'CompStorageClimate'")
        return _Val(0.0)

    def raw(self, tool, **args):
        self.raws.append((tool, args))
        if tool == "jawa/mod_settings_field" and args.get("action") == "set":
            field = args["field"]
            raw_v = args["value"]
            if raw_v in ("true", "True"):
                val = True
            elif raw_v in ("false", "False"):
                val = False
            else:
                try:
                    val = float(raw_v)
                except ValueError:
                    val = raw_v
            self.settings[field] = val
            return {"success": True, "valueAfter": raw_v}
        if tool == "jawa/running_mods":
            return {"success": True, "packageIds": [CS.PACKAGE_ID, CS.CUISINE_PACKAGE_ID]}
        if tool == "jawa/gravship_relocate_same_map":
            return {"success": True, "placed": True, "despawnedInFlight": True}
        if tool == "jawa/thing_minify":
            return {"success": True}
        return {"success": True, "things": [], "rows": [], "logs": [], "defs": [], "bills": []}

    def run(self, until=None, limit=None, **k):
        self.runs += 1
        if self._fail_on_run is not None and self.runs == self._fail_on_run:
            raise RuntimeError("injected mid-scene failure")
        return _Val(None)

    def shot(self, rect=None, name=None, zoom=None):
        self.shots += 1
        v = _Val(None)
        v.path = "fake_%s.png" % (name or "shot")
        return v


class ColdStorageScenesTests(unittest.TestCase):

    def test_all_twelve_scenes_json_entry_points_exist(self):
        with open(SCENES_JSON, encoding="utf-8") as fh:
            spec = json.load(fh)
        with open(SCENES_PY, encoding="utf-8") as fh:
            text = fh.read()
        self.assertEqual(len(spec["scenes"]), 12)
        for row in spec["scenes"]:
            path, fn = row["entry_point"].split("::")
            self.assertEqual(path, "src/RimStarWars/ColdStorage/coldstorage_scenes.py")
            self.assertRegex(text, r"(?m)^def %s\b" % fn)
            self.assertIn(row["id"], CS.SCENES)
            self.assertTrue(callable(getattr(CS, fn)))

    def test_imports_no_old_driver_layer(self):
        _, old, unreadable = scene.scene_imports(SCENES_PY, REPO)
        self.assertEqual(unreadable, [], "unreadable imports: %s" % unreadable)
        self.assertEqual(old, [], "IMPORTS_OLD_LAYER: %s" % old)

    def test_every_contract_builds_offline_without_bridge(self):
        for sid, entry in CS.SCENES.items():
            with self.subTest(scene=sid):
                con = entry["contract"]()
                self.assertIsInstance(con, scene.Contract)
                self.assertTrue(con.hash)
                self.assertIsNotNone(con.exposure)
                self.assertIsNotNone(con.success)

    def test_wiring_every_decide_key_is_collected_and_stage_is_valid(self):
        for sid, entry in CS.SCENES.items():
            with self.subTest(scene=sid):
                fs = FakeSession()
                rd = CS.Reader(fs)
                entry["collect"](fs, rd)
                self.assertEqual(fs.faults, [], "%s stage/frame faults: %s" % (sid, fs.faults))
                self.assertGreater(fs.runs, 0, "%s never called s.run" % sid)
                rows = entry["decide"](rd.r)
                never = [r["text"] for r in rows if "never read:" in r["text"]]
                self.assertEqual(never, [], "%s decide() read uncollected keys: %s" % (sid, never))

    def test_verdicts_good_absent_unread_and_plants(self):
        for sid, entry in CS.SCENES.items():
            with self.subTest(scene=sid):
                good = dict(entry["good"])
                rows_good = entry["decide"](good)
                self.assertEqual(CS.verdict_of(rows_good), "PASS",
                                 "%s GOOD failed: %s" % (sid, [r for r in rows_good if r["verdict"] != "PASS"]))
                # All readings absent -> FAIL
                abs_map = {k: CS.absent("missing") for k in good}
                rows_abs = entry["decide"](abs_map)
                self.assertEqual(CS.verdict_of(rows_abs), "FAIL", "%s all-absent was not FAIL" % sid)
                # All readings unread -> UNMEASURED (never PASS or FAIL)
                unr_map = {k: CS.unread("timeout") for k in good}
                rows_unr = entry["decide"](unr_map)
                self.assertEqual(CS.verdict_of(rows_unr), "UNMEASURED",
                                 "%s all-unread gave %s" % (sid, [r for r in rows_unr if r["verdict"] != "UNMEASURED"]))
                # Every named mutant plant must turn verdict FAIL
                self.assertGreaterEqual(len(entry["plants"]), 3, "%s needs at least 3 mutant plants" % sid)
                for pname, patch in entry["plants"].items():
                    mutated = dict(good, **patch)
                    v = CS.verdict_of(entry["decide"](mutated))
                    self.assertEqual(v, "FAIL", "%s plant %s judged %s, want FAIL" % (sid, pname, v))

    def test_settings_restored_on_normal_run_and_on_mid_scene_error(self):
        settings_scenes = ("hot_pantry", "locker_grades", "seal_to_amber", "wall_cell",
                           "paste_and_stacks", "settings_consumers", "extras_off_by_default")
        for sid in settings_scenes:
            with self.subTest(scene=sid):
                fs = FakeSession()
                before = dict(fs.settings)
                CS.SCENES[sid]["collect"](fs, CS.Reader(fs))
                self.assertEqual(fs.settings, before, "%s leaked setting change after normal run" % sid)
                # Also verify restore when an exception fires mid-run
                fs_err = FakeSession(fail_on_run=2)
                before_err = dict(fs_err.settings)
                try:
                    CS.SCENES[sid]["collect"](fs_err, CS.Reader(fs_err))
                except RuntimeError:
                    pass
                self.assertEqual(fs_err.settings, before_err, "%s leaked setting change after error" % sid)

    def test_probe_removed_and_bridge_hands_present(self):
        probe = os.path.join(HERE, "Source", "RM_ColdStorageProof.cs")
        self.assertFalse(os.path.exists(probe), "RM_ColdStorageProof.cs must be removed from ColdStorage Source/")
        with open(os.path.join(REPO, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools", "JawaBenchHands.cs"),
                  encoding="utf-8") as fh:
            hands = fh.read()
        for reader in ('name == "ambientTemp"', 'name == "inspectString"', 'name == "room"'):
            self.assertIn(reader, hands)
        with open(os.path.join(REPO, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools", "JawaBenchGravshipTools.cs"),
                  encoding="utf-8") as fh:
            grav = fh.read()
        self.assertIn('"jawa/gravship_relocate_same_map"', grav)

    def test_every_rsw_def_constant_exists_in_mod_xml(self):
        import xml.etree.ElementTree as ET
        defs_dir = os.path.join(HERE, "Defs")
        defined = set()
        for root_dir, _dirs, files in os.walk(defs_dir):
            for fname in files:
                if fname.endswith(".xml"):
                    for el in ET.parse(os.path.join(root_dir, fname)).getroot():
                        name = el.findtext("defName")
                        if name:
                            defined.add(name.strip())
        self.assertGreater(len(defined), 30, "Defs XML parse read too few defNames")
        checked = 0
        for attr, val in vars(CS).items():
            if attr.isupper() and isinstance(val, str) and val.startswith("RSW_"):
                checked += 1
                self.assertIn(val, defined, "coldstorage_scenes.%s = %r not found in Defs XML" % (attr, val))
        self.assertGreaterEqual(checked, 25, "expected at least 25 RSW_ def constants checked")


if __name__ == "__main__":
    unittest.main(verbosity=2)
