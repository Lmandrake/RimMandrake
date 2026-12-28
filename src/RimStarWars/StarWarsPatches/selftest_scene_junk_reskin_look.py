"""Exercise the junk look's exit codes with the scene bridge replaced."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().with_name("scene_junk_reskin_look.py")
ROSTER = json.loads((SCRIPT.parents[3] / "design/Jawa/worldbuilding/junk/junk_roster.json").read_text())


class Bridge:
    opened = "test scene"
    run_dir = "test run"

    def __init__(self, steps="ok", site="clean"):
        self.steps = steps
        self.site = site
        self.spawned = False
        self.map_id = 1

    def read(self, target, path):
        values = {"size.x": 1, "size.z": 1, "rotatable": False,
                  "drawn.path": "Things/RSW_Junk/Test"}
        if target == "thing:bad":
            return SimpleNamespace(state="ok", v="Things/Vanilla/Crate")
        if path == "label":
            d = target.rsplit("/", 1)[1]
            values[path] = ROSTER["reskins"][d].get("label") or ROSTER["text"].get(d, {}).get("label")
        return SimpleNamespace(state="ok", v=values.get(path, target.rsplit("/", 1)[-1]))

    def stage(self, **_kwargs):
        pass

    def raw(self, method, **kwargs):
        if method == "jawa/list_things":
            things = []
            if self.map_id == 2 and self.site == "wrong":
                things.append({"id": "bad", "def": kwargs["defName"].split(",")[0]})
            return {"success": True, "things": things}
        if method == "jawa/run_genstep":
            if self.steps == "raises":
                raise RuntimeError("step failed")
            return {"success": self.steps == "ok"}
        if method == "jawa/world_objects_get":
            site = {"id": 10, "tile": 33, "layer": "Surface"}
            objects = [site] if self.spawned else []
            return {"success": True, "objects": objects, "count": len(objects)}
        if method == "jawa/fire_quest":
            if self.site == "absent":
                return {"success": False, "message": "No QuestScriptDef named 'OpportunitySite_AncientComplex'."}
            self.spawned = True
            return {"success": True, "accepted": True}
        if method == "jawa/world_tile_map_generate":
            return {"success": self.site != "map failed", "mapId": 2,
                    "parentCreated": False, "mapParentDef": "Site"}
        if method == "jawa/set_current_map":
            self.map_id = kwargs["mapId"]
            return {"success": True, "mapId": self.map_id}
        if method == "jawa/map_info":
            return {"success": True, "mapId": self.map_id}
        raise AssertionError(method)


class JunkLookTest(unittest.TestCase):
    def run_scene(self, **kwargs):
        bridge = Bridge(**kwargs)
        scene = SimpleNamespace(open=lambda *_args, **_kwargs: contextlib.nullcontext(bridge))
        output = io.StringIO()
        with patch.dict(sys.modules, {"scene": scene}), patch.object(sys, "argv", [str(SCRIPT), "TestH"]), \
                patch.object(sys, "path", sys.path[:]), contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as result:
                runpy.run_path(str(SCRIPT), run_name="__main__")
        return result.exception.code, output.getvalue()

    def test_failed_steps_cannot_pass(self):
        for failure in ("raises", "refused"):
            with self.subTest(failure=failure):
                code, output = self.run_scene(steps=failure)
                self.assertEqual(code, 2, output)

    def test_wrong_graphic_on_complex_fails(self):
        code, output = self.run_scene(site="wrong")
        self.assertEqual(code, 1, output)
        self.assertIn("FAIL  the ancient complex", output)

    def test_complex_map_failure_cannot_pass(self):
        code, output = self.run_scene(site="map failed")
        self.assertEqual(code, 2, output)

    def test_clean_and_missing_complex(self):
        for site in ("clean", "absent"):
            with self.subTest(site=site):
                code, output = self.run_scene(site=site)
                self.assertEqual(code, 0, output)


if __name__ == "__main__":
    unittest.main()
