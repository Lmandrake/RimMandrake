#!/usr/bin/env python3
"""Offline checks of the companion fixes from the Bridge code review of 2026-12-13
(infrastructure/agents/outside_review/bridge_code_review_2026-12-13/), the companion part: tools whose reply said
success when the game did not do the work, or did only part of it. No game is needed.

These read the C# source, because each tool body runs only inside RimWorld. A source check proves the shape of the
decision (which count reaches `success`, what is refused before a write), never what the game does; the live reading
of each tool is UNRUN until a game runs it. Each test class names the finding it guards."""
import os
import re
import unittest
from pathlib import Path


SOURCE = Path(os.environ.get('RM_COMPANION_TEST_SOURCE', Path(__file__).with_name('JawaBench.BridgeTools')))


def source(name):
    return (SOURCE / f'JawaBench{name}.cs').read_text(encoding='utf-8-sig')


def tool(name, file):
    """The text of one [Tool] method: from its tool name to the next [Tool( or the end of the file."""
    text = source(file)
    start = text.index(f'"{name}"')
    end = text.find('[Tool(', start)
    return text[start:end if end > 0 else len(text)]


def tools_of(file):
    """[(tool name, body)] of every [Tool] method of one file."""
    parts = re.split(r'(?=\[Tool\()', source(file))
    out = []
    for p in parts[1:]:
        m = re.search(r'"((?:jawa|deepfire)/[a-z_0-9]+)"', p)
        out.append((m.group(1), p))
    return out


RECT_FILES = ('DebugGems1', 'EventTools', 'ExportTools', 'GenTools2', 'KcsgTools', 'MapTools', 'PaintTools', 'WorldEdit2')


class TryRectClip(unittest.TestCase):
    """tryrect-clips-rect-silently: a clipped rect must be visible in the reply, and a sizeless rect is refused."""

    def test_tryrect_refuses_a_sizeless_or_wholly_off_map_rect(self):
        body = source('MapTools').split('private static bool TryRect(', 1)[1].split('\n        }', 1)[0]
        self.assertNotIn('if (w < 1) w = 1;', body)
        self.assertRegex(body, r'if \(w < 1 \|\| h < 1\)')
        self.assertIn('InMapArea(x, z, w, h, map) == 0', body)

    def test_every_rect_tool_reply_carries_cells_off_map(self):
        missing = []
        for f in RECT_FILES:
            for name, body in tools_of(f):
                if 'TryRect(rect' not in body:
                    continue
                if 'cellsOffMap = RectOffMap(' not in body:
                    missing.append(name)
        self.assertEqual(missing, [], 'rect tools whose reply hides the clipped cells')

    def test_clear_area_dry_run_and_write_report_clipping(self):
        body = tool('jawa/clear_area', 'DebugGems1')
        replies = re.findall(r'return new\s*\{\s*success\s*=\s*[^,]+,\s*(cellsOffMap\s*=\s*(?:RectOffMap\(rect, map\)|\d+))', body)
        self.assertEqual(replies, ['cellsOffMap = RectOffMap(rect, map)'] * 2)



class CellTemperature(unittest.TestCase):
    """cell-temperature-fallback-reads-as-a-number: an unread cell must not read as 21 C."""

    def test_temperature_is_null_when_not_ok(self):
        body = tool('jawa/cell_temperature', 'SimTools')
        self.assertIn('temperature = ok ? (float?)temp : null,', body)


    def test_explosivegrowth_site_check_does_not_pass_an_unread_centre(self):
        import importlib, sys
        here = Path(__file__).resolve().parent.parent
        for d in (here / 'ExplosiveGrowth', here / 'Utils'):
            if str(d) not in sys.path:
                sys.path.insert(0, str(d))
        ns = importlib.import_module('northstar_site')

        class S:
            def call(self, tool, **a):
                if tool == 'jawa/map_info':
                    return {'sizeX': 250, 'sizeZ': 250}
                if tool == 'jawa/cell_temperature':      # an older companion: ok false and the 21 C default
                    return {'success': True, 'ok': False, 'temperature': 21.0}
                return {}
        bad = [b for b in ns.preflight(S()) if b.startswith('temperature')]
        self.assertTrue(bad and 'no reading' in bad[0], bad)


class MapGenerate(unittest.TestCase):
    """map-generate-success-ignores-failed-finalize: a failed finalize step is not success."""

    def test_success_counts_the_failed_finalize_steps(self):
        body = tool('jawa/world_tile_map_generate', 'SocietyTools')
        self.assertIn('success = finalizeFailed == 0,', body)
        self.assertIn('mapFinalize = new { failedSteps = finalizeFailed', body)


class SetForbidden(unittest.TestCase):
    """set-forbidden-release-allows-what-was-forbidden: the close must allow only what the take forbade."""

    def test_reply_names_the_things_it_flipped(self):
        body = tool('jawa/set_forbidden', 'SetForbiddenTool')
        self.assertRegex(body, r'bool was = comp\.Forbidden;')
        self.assertRegex(body, r'if \(was != forbidden\) flipped\.Add\(t\.thingIDNumber\);')
        self.assertIn('flipped', body.split('return new', 1)[1])

    def test_ids_limit_the_write(self):
        body = tool('jawa/set_forbidden', 'SetForbiddenTool')
        self.assertIn('string ids = null', body)
        self.assertRegex(body, r'wanted != null && !wanted\.Contains\(t\.thingIDNumber\)')


class SealedRegressions(unittest.TestCase):
    def test_spawn_fill_requires_all_cells(self):
        body = tool("jawa/spawn_fill_area", "DebugGems1")
        self.assertIn("success = filled == r.Area,", body)

    def test_container_rejects_quality_on_steel_before_inserting(self):
        body = tool("jawa/container_fill", "ExportTools")
        self.assertRegex(body, r"if \(!td\.HasComp\(typeof\(CompQuality\)\)\)\s*\{\s*failed\.Add\([^\n]+\);\s*continue;")
        self.assertLess(body.index("!td.HasComp"), body.index("owned.TryAdd"))

    def test_pit_cap_refuses_partial_lip(self):
        body = tool("jawa/flowworks_pit_report", "FlowWorksPulseTools")
        self.assertRegex(body, r'if \(q\.Count > 0\)\s*return Fail\("Pit traversal incomplete')
        self.assertLess(body.index('return Fail("Pit traversal incomplete'), body.index("lipCells ="))

    def test_structure_checks_resized_footprint_before_cleaning(self):
        body = tool("jawa/kcsg_place", "KcsgTools")
        guard = "if (!r.Min.InBounds(map) || !r.Max.InBounds(map))"
        self.assertIn(guard, body)
        self.assertLess(body.index("r = CellRect.CenteredOn"), body.index(guard))
        self.assertLess(body.index(guard), body.index("cleanRect.Invoke"))

    def test_paint_cells_count_off_map_entries(self):
        body = tool("jawa/paint_building", "PaintTools")
        self.assertRegex(body, r"if \(c\.InBounds\(map\)\) targets\.Add\(c\);\s*else cellsOutsideList\+\+;")
        self.assertEqual(body.count("cellsOffMap = RectOffMap(rect, map) + cellsOutsideList,"), 2)

    def test_compound_room_clears_and_verifies_pollution(self):
        import importlib.util
        root = Path(__file__).resolve().parent.parent
        spec = importlib.util.spec_from_file_location("warcasket_validation", root / "Warcasket/validation.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        class Room:
            session = object()
            upstream_failed = False

            def __init__(self, polluted, refused=False):
                self.polluted = polluted
                self.refused = refused

            def bridge_call(self, tool, **args):
                if tool == "jawa/set_pollution":
                    if not self.refused:
                        self.polluted = args["polluted"]
                    return dict(success=True, cellsRequested=121, cellsEverPollutable=121,
                                cellsMatching=121 if self.polluted == args["polluted"] else 0,
                                cellsOffMap=0)
                return {"success": True}

        control = Room(True)
        mod._build_room(control, (20, 20, 13, 13), pollute=False)
        self.assertFalse(control.polluted)
        hazard = Room(False)
        mod._build_room(hazard, (20, 20, 13, 13), pollute=True)
        self.assertTrue(hazard.polluted)
        with self.assertRaises(mod.ExpectationFailed):
            mod._build_room(Room(True, refused=True), (20, 20, 13, 13), pollute=False)
        body = tool("jawa/set_pollution", "WorldEdit2")
        self.assertIn("if (after == polluted) matching++;", body)
        self.assertIn("cellsMatching = matching,", body)


class WorldObjects(unittest.TestCase):
    """objects-add-drops-name-for-other-defs and tile-validate-unchecked-reads-zero-percent."""

    def test_a_name_reaches_every_def_or_the_reply_says_so(self):
        body = tool('jawa/world_objects_add', 'WorldTools')
        self.assertIn('SetGenericWorldObjectName(wo, name)', body)
        self.assertIn('success = nameApplied', body)

    def test_validate_with_no_compared_row_is_not_success(self):
        body = tool('jawa/world_tile_validate', 'WorldTools')
        self.assertIn('success = checkedRows > 0', body)
        self.assertIn('(double?)Math.Round(100.0 * matched / checkedRows, 2) : null', body)

    def test_first_light_names_an_uncompared_csv(self):
        text = (SOURCE.parent.parent / 'Utils' / 'first_light.py').read_text(encoding='utf-8')
        self.assertIn('tiles: nothing compared', text)


class Deepfire(unittest.TestCase):
    """deepfire-success-without-readback: the coat count and the designation, the paint and the job are read back."""

    def test_add_coat_counts(self):
        self.assertIn('success = after > before', tool('deepfire/add_coat', 'DeepfireTools'))

    def test_remove_coats_counts(self):
        self.assertIn('success = after == 0', tool('deepfire/remove_coats', 'DeepfireTools'))

    def test_designate_reads_back(self):
        self.assertIn('bool designated = map.designationManager.DesignationOn(t, def) != null;', tool('deepfire/designate', 'DeepfireTools'))

    def test_paint_reads_back(self):
        self.assertIn('success = building.PaintColorDef == cd', tool('deepfire/paint_building', 'DeepfireTools'))

    def test_job_reads_back(self):
        self.assertIn('success = p.CurJob == job', tool('deepfire/force_apply_job', 'DeepfireTools'))


if __name__ == '__main__':
    unittest.main()
