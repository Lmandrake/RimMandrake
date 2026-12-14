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


if __name__ == '__main__':
    unittest.main()
