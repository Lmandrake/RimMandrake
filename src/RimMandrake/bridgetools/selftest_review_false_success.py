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

    def test_rect_off_map_counts_the_clipped_strip(self):
        from selftest_review_companion import run_csharp

        helpers = source('MapTools').split('private static long InMapArea(', 1)[1].split(
            '// ================================================================', 1)[0]
        run_csharp("""
using System;
class Map { public (int x, int z) Size = (10, 10); }
class Program {
    private static long InMapArea(""" + helpers + """
    static void Main() {
        if (RectOffMap("8,4,3,2", new Map()) != 2)
            throw new Exception("two cells of the requested rectangle lie outside the map");
    }
}
""")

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


class ContainerFill(unittest.TestCase):
    """container-fill-success-after-every-entry-failed: parse before clearing; success only when no entry failed."""

    def test_every_entry_parses_before_the_clear(self):
        body = tool('jawa/container_fill', 'ExportTools')
        self.assertLess(body.index('var plans = new List<'), body.index('owned.ClearAndDestroyContents()'))
        self.assertRegex(body, r'if \(clear && failed\.Count > 0\)\s*return Fail\(')

    def test_success_is_no_failed_entry(self):
        body = tool('jawa/container_fill', 'ExportTools')
        self.assertIn('success = failed.Count == 0,', body)


class ResearchReset(unittest.TestCase):
    """research-reset-ungated-no-opt-in: a reset of every research project needs confirm=true and is refused in CAMPAIGN."""

    def test_reset_needs_confirm(self):
        body = tool('jawa/research_reinvented_reset', 'KcsgTools')
        self.assertIn('bool confirm = false', body)
        self.assertLess(body.index('if (!confirm)'), body.index('try { Find.ResearchManager.ResetAllProgress(); }'))

    def test_reset_is_campaign_denied(self):
        self.assertRegex(source('SafetyCore'), r'\["jawa/research_reinvented_reset"\] = FTestOnly')


class TextureExport(unittest.TestCase):
    """texture-export-overwrites-any-path: an existing file is refused unless overwrite=true; only a .png is written."""

    def test_existing_file_and_non_png_are_refused(self):
        body = tool('jawa/texture_export', 'TextureExportTools')
        self.assertIn('bool overwrite = false', body)
        write = body.index('File.WriteAllBytes(outPath')
        self.assertLess(body.index('File.Exists(outPath) && !overwrite'), write)
        self.assertLess(body.index('EndsWith(".png", StringComparison.OrdinalIgnoreCase)'), write)


class EngineRefusalIsNotSuccess(unittest.TestCase):
    """family-engine-refusal-bool-not-in-success: pawn_resurrect, pawn_force_incapacitate, pawn_force_mental_break and
    pawn_mental report the engine's own refusal as success:false."""

    def test_resurrect(self):
        self.assertIn('success = resurrected && !target.Dead,', tool('jawa/pawn_resurrect', 'NeedsTools'))

    def test_force_incapacitate_success_is_the_wanted_state(self):
        self.assertIn('success = A == "downed" ? (p.Downed && !p.Dead) : p.Dead,', tool('jawa/pawn_force_incapacitate', 'NeedsTools'))

    def test_force_mental_break(self):
        self.assertIn('success = started,', tool('jawa/pawn_force_mental_break', 'NeedsTools'))

    def test_pawn_mental_start(self):
        self.assertIn('success = A != "start" || started == true,', tool('jawa/pawn_mental', 'PawnTools'))


class UnknownStuffRefused(unittest.TestCase):
    """build-check-unknown-stuff-becomes-default, pawn-gear-unknown-stuff-becomes-default: a named stuff that is no
    ThingDef is refused, never replaced by the default stuff."""

    def test_named_stuff_must_resolve(self):
        for name, file in (('jawa/build_check', 'MapTools'), ('jawa/pawn_gear', 'PawnTools')):
            with self.subTest(tool=name):
                self.assertRegex(tool(name, file), r'if \(!string\.IsNullOrEmpty\(stuff\)\)\s*\{\s*sd = DefDatabase<ThingDef>\.GetNamedSilentFail\(stuff\.Trim\(\)\);\s*if \(sd == null\) return Fail\(')


class OwnCountsReachSuccess(unittest.TestCase):
    """family-own-failure-count-ignored-by-success: the tool's own skip or refusal count reaches success."""

    def test_thing_props_all_skipped(self):
        self.assertIn('success = changed.Count > 0,', tool('jawa/set_thing_props', 'StorytellerTools2'))

    def test_player_settings_refusal(self):
        body = tool('jawa/set_player_settings', 'JobTools')
        self.assertIn('success = !refused,', body)
        self.assertEqual(body.count('refused = true;'), 2)

    def test_set_plants_planting_nothing(self):
        self.assertIn('success = errors.Count == 0 && (planted > 0 || (!plantAsked && cleared > 0)),',
                      tool('jawa/set_plants', 'TerrainTools'))


class RoomAndClear(unittest.TestCase):
    """make-empty-room-success-ignores-unplaced-walls, clear-area-live-result-is-the-prediction,
    make-empty-room-floors-the-edge."""

    def test_unplaced_walls_are_refused_cells(self):
        body = tool('jawa/make_empty_room', 'DebugGems1')
        self.assertIn('else refusedCells.Add(', body)
        self.assertIn('success = refusedCells.Count == 0,', body)
        self.assertIn('roof + floor every cell of the rect, the wall cells included', body)

    def test_room_floor_covers_wall_cells(self):
        from selftest_review_companion import run_csharp

        body = tool("jawa/make_empty_room", "DebugGems1")
        floor = body.split("int floored = 0;", 1)[1].split("return new", 1)[0]
        run_csharp("""
using System;
using System.Collections.Generic;
class Grid {
    public readonly HashSet<(int x, int z)> Cells = new();
    public void SetTerrain((int x, int z) c, object def) => Cells.Add(c);
    public void SetRoof((int x, int z) c, object def) {}
}
class Program {
    static void Main() {
        var r = new List<(int x, int z)>();
        for (int x = 0; x < 3; x++)
            for (int z = 0; z < 3; z++) r.Add((x, z));
        var map = (roofGrid: new Grid(), terrainGrid: new Grid());
        object rDef = null, fDef = null;
        int floored = 0;
""" + floor + """
        if (!map.terrainGrid.Cells.SetEquals(r))
            throw new Exception("the room floor must include all eight wall-edge cells");
    }
}
""")

    def test_clear_area_reads_back_what_is_gone(self):
        body = tool('jawa/clear_area', 'DebugGems1')
        self.assertIn('.Where(t => t.Destroyed)', body)
        self.assertIn('success = notDestroyed.Count == 0,', body)


class PawnRotation(unittest.TestCase):
    """set-pawn-rotation-laying-pawn-reports-turned: a laying or downed pawn's turn does not show, so it is not applied."""

    def test_applied_needs_visible(self):
        self.assertIn('var ok = unlock || (after.AsInt == want.AsInt && visible);', tool('jawa/set_pawn_rotation', 'TerrainTools'))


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


class ProcessorDryRun(unittest.TestCase):
    """processor-dryrun-still-adds: a dry run adds no process."""

    def test_dry_run_returns_before_add_process(self):
        body = tool('jawa/processor_fill', 'WreckTools')
        before_add = body.split('addM.Invoke(stack', 1)[0].split('if (pd == null)', 1)[1]
        self.assertRegex(before_add, r'if \(dryRun\)\s*return \(object\)new\s*\{[^}]*wouldAdd\s*=')


class FreshReadRegressions(unittest.TestCase):
    def test_campaign_audit_refusals_reach_report_and_headline(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import sys
        import tempfile
        from unittest.mock import MagicMock, patch

        utils = Path(__file__).resolve().parents[1] / 'Utils'
        with patch.object(sys, 'path', [str(utils), *sys.path]):
            import first_light

        audits = {
            'jawa/pawnkind_audit': 'Pawn kind audit refused',
            'jawa/texture_audit': 'Texture audit refused',
            'jawa/world_lint': 'World lint refused',
        }

        def reply(name, args):
            if name in audits:
                return {'success': False, 'message': audits[name]}
            if name == 'rimworld/get_game_info':
                return {'status': 'game_loaded'}
            return {}

        bridge = MagicMock()
        bridge.__enter__.return_value = bridge
        bridge.call.side_effect = reply
        bridge._request.return_value = {
            'tools': [{'name': f'jawa/tool_{i}'} for i in range(first_light.EXPECT_JAWA_AT_LEAST)]
        }
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'report.md'
            player_log = Path(directory) / 'Player.log'
            player_log.touch()
            stdout = StringIO()
            with patch.multiple(first_light, PLAYER_LOG=player_log, TILES_CSV=report,
                                RimBridge=MagicMock(return_value=bridge),
                                resolve_endpoint=lambda: ('localhost', 1, 'token')), \
                    patch.object(sys, 'argv', ['first_light', '--report', str(report)]), redirect_stdout(stdout):
                self.assertEqual(first_light.main(), 0)
            for message in audits.values():
                self.assertIn(message, report.read_text(encoding='utf-8'))
                self.assertIn(message, stdout.getvalue())
            self.assertNotIn('nothing flagged', stdout.getvalue())

    def test_existing_deepfire_designation_is_reported(self):
        body = tool('deepfire/designate', 'DeepfireTools')
        self.assertRegex(body, r'alreadyDesignated = true, designated = true')

    def test_queued_bill_cannot_succeed_with_previous_bill_running(self):
        body = source('JobTools').split('Task<object> DoBillNow(', 1)[1].split('[Tool(', 1)[0]
        self.assertIn('issuedJobId = job.loadID;', body)
        self.assertIn('currentJob?.loadID == issuedJobId', body)
        self.assertIn('success = accepted && nowRunningRequested && billOnJob != null && afterJobBillRecipe == billOnJob,', body)

    def test_appearance_validates_skin_before_hair_write(self):
        body = tool('jawa/set_pawn_appearance', 'PawnTools')
        self.assertLess(body.index('return Fail("skinColor must'), body.index('p.story.hairDef ='))

    def test_thing_props_validates_style_before_hp_write(self):
        body = tool('jawa/set_thing_props', 'StorytellerTools2')
        self.assertLess(body.index('return Fail("No ThingStyleDef'), body.index('t.HitPoints ='))

    def test_tap_entry_points_read_ticks_safely_at_menu(self):
        for name in ('jawa/scene_gate', 'jawa/tap_fixture'):
            with self.subTest(tool=name):
                self.assertIn('long t = TicksGameSafe();', tool(name, 'TapFixtureTools'))

    def test_order_pawn_checks_speed_writes(self):
        body = tool('jawa/order_pawn', 'TerrainTools')
        self.assertRegex(body, r'tm\.CurTimeSpeed = TimeSpeed\.Normal;\s*speedChanged = tm\.CurTimeSpeed == TimeSpeed\.Normal;')
        self.assertRegex(body, r'tm\.CurTimeSpeed = speedBefore;\s*speedRestored = tm\.CurTimeSpeed == speedBefore;')


class TapFixtureOwners(unittest.TestCase):
    """tap-fixture-refuses-most-of-our-owners: every Harmony owner of the companion is ours; no other owner is."""

    def test_unpatch_refuses_foreign_owner_before_mutating(self):
        body = tool('jawa/tap_fixture', 'TapFixtureTools').split('if (a == "unpatch")', 1)[1]
        guard = re.search(
            r'if \(string\.IsNullOrEmpty\(owner\) \|\| !OurOwnerPrefixes\.Any\(pre => '
            r'owner\.StartsWith\(pre, StringComparison\.Ordinal\)\)\)\s*return Fail\(', body)
        self.assertIsNotNone(guard)
        self.assertLess(guard.end(), body.index('h.Unpatch('))

    def test_every_companion_owner_prefix_is_accepted(self):
        text = source('TapFixtureTools')
        allsrc = '\n'.join(p.read_text(encoding='utf-8-sig') for p in SOURCE.glob('*.cs'))
        owners = set(re.findall(r'new Harmony\("([^".]+\.[^"]+)"\)', allsrc))
        owners |= set(re.findall(r'\b\w*(?:HarmonyId|CounterOwner)\s*=\s*"([^"]+)"', allsrc))
        self.assertTrue(owners)
        m = re.search(r'OurOwnerPrefixes = \{([^}]*)\}', text)
        self.assertIsNotNone(m)
        prefixes = re.findall(r'"([^"]+)"', m.group(1))
        for o in owners:
            self.assertTrue(any(o.startswith(p) for p in prefixes), o)
        self.assertFalse(any('rimmandrake.'.startswith(p) or p == '' for p in prefixes))


class BehaviourBatch(unittest.TestCase):
    """Batch 3: the behaviour Problems of units cs01 to cs18 in tools with a caller, and the two caller errors."""

    def test_precept_exact_defname_wins(self):  # precept-edit-exact-name-refused-as-ambiguous
        self.assertIn('if (exact.Count == 1) matches = exact;', tool('jawa/ideo_precept_edit', 'SocietyTools'))

    def test_spawn_flood_is_test_only(self):  # spawn-flood-test-only-not-gated
        self.assertIn('["jawa/flowworks_spawn_flood"] = FTestOnly', source('SafetyCore'))

    def test_effect_refusal_stops_before_the_wait(self):  # effect-mode-false-still-runs-the-wait
        body = tool('jawa/pawn_use_ability', 'AbilityTools')
        after = body.split('accepted = castAbility.Activate(target, LocalTargetInfo.Invalid);', 1)[1].split('else if (M == "verb")', 1)[0]
        self.assertRegex(after, r'if \(!accepted\)\s*refusedBy =')

    def test_refused_effect_never_starts_ticking(self):
        body = tool('jawa/pawn_use_ability', 'AbilityTools')
        cast = body.index('accepted = castAbility.Activate(')
        unpause = body.index('tm.CurTimeSpeed = TimeSpeed.Normal;')
        self.assertLess(cast, unpause)
        self.assertRegex(body, r'if \(accepted && unpause && waitTicks > 0')

    def test_cast_setup_and_refusal_share_uncancelled_cleanup(self):
        for name in ('jawa/pawn_use_ability', 'jawa/pawn_use_verb'):
            with self.subTest(tool=name):
                body = tool(name, 'AbilityTools')
                self.assertRegex(body, r'try\s*\{\s*var setup = await SetupCast\(')
                self.assertIn('ctx.OnMainEvenIfCancelled(', body.rsplit('finally', 1)[1])   # the restore takes no token

    def test_depth_fill_fence_is_owned_before_crossing(self):
        body = source('FlowWorksPlaytestScenes').split('ScnDepthFill(', 1)[1].split('ScnFire(', 1)[0]
        spawn = body.index('GenSpawn.Spawn(wall')
        crossing = body.index('yield return w;', spawn)
        self.assertIn('c.Keep(wall)', body[spawn:crossing])

    def test_settings_dialog_and_tab_have_abort_cleanup(self):
        body = source('GssPlaytest').split('object tab0 = tabF.GetValue(null);', 1)[1]
        self.assertRegex(body, r'finally\s*\{\s*dlg.Close\(false\);')
        self.assertRegex(body, r'finally\s*\{\s*tabF.SetValue\(null, tab0\);')

    def test_yielder_budget_is_checked_before_another_hop_in_the_same_type(self):
        body = tool('jawa/debug_action_yielders', 'DebugActionTools')
        before_hop = body.split('for (int m =', 1)[1].split('var hop =', 1)[0]
        self.assertIn('sw.ElapsedMilliseconds >= maxMillis', before_hop)
        self.assertIn('resumeFromMethod', body)

    def test_save_sidecar_requires_a_changed_save_file(self):
        body = source('ReviewLabels').split('private static void SavePostfix(', 1)[1].split('private static void LoadPrefix', 1)[0]
        self.assertLess(body.index('if (!saved.Exists || saved.LastWriteTimeUtc == __state)'),
                        body.index('WriteSidecar(fileName'))

    def test_wipe_rejects_off_map_footprint_before_grid_read(self):
        body = tool('jawa/wipe_cell', 'WorldEdit2')
        self.assertLess(body.index('if (!rect.Min.InBounds(map) || !rect.Max.InBounds(map))'),
                        body.index('map.thingGrid.ThingsAt(c)'))

    def test_collect_requires_all_planned_scenario_records(self):
        body = source('FlowWorksPlaytest').split('internal static string PlaytestVerdict(', 1)[1]
        verdict = body.split('private static string PlaytestEnsureDriver', 1)[0]
        self.assertIn('planned < 1 || scen.Count != planned', verdict)

    def test_hooks_runner_reports_stale_sink_failure(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import selftest_test_hooks as hooks

        def result(unit):
            return 'FAIL stale sink was erased' if unit == 'a_sink_left_set_is_counted_stale_at_arm' else 'ok'

        with patch.object(hooks, 'unit', side_effect=result):
            with redirect_stdout(StringIO()):
                self.assertEqual(hooks.main(['--no-plants']), 1)

    def test_settings_flip_changes_each_field_and_names_the_rest(self):  # settings-flip-check-cannot-fail-for-unchanged-fields
        text = source('GssPlaytest')
        self.assertIn('if (Equals(now, was)) now = (int)was + 1;', text)
        self.assertIn('notRead.Add(', text)
        # the detail is a PD dictionary, which the journal writes as JSON; an anonymous object was written by ToString as
        # "{ flips = System.Collections.Generic.List`1[System.String], ... }" and named nothing (Steve2, 2026-12-14)
        self.assertIn('PD("flips", flips, "notRead", notRead)', text)
        self.assertNotIn('new { flips, notRead }', text)

    def test_aborted_scene_is_disposed(self):  # aborted-scene-iterator-never-disposed
        text = source('GssPlaytest')
        abort = text.split('public void Abort(string why)', 1)[1].split('private void WriteEnd', 1)[0]
        self.assertIn('it?.Dispose()', abort)
        self.assertLess(abort.index('it?.Dispose()'), abort.index('GssCleanup(cur)'))

    def test_hose_end_word_is_checked(self):  # gss-stage-end-typo-becomes-open
        self.assertIn('else return "unknown hose end', source('GssPlaytest'))

    def test_sheet_water_moves_each_pulse(self):  # flowworks-pulse-moves-sheet-water-once-per-call
        body = tool('jawa/flowworks_pulse', 'FlowWorksPulseTools')
        self.assertRegex(body, r'sheetPulsedFor\?\.SetValue\(comp, int\.MaxValue\);\s*doPulse\.Invoke')

    def test_artboard_all_counts_the_ground(self):  # artboard-stage-all-success-ignores-ground
        self.assertIn('success = refused == 0 && groundRefused == 0,', tool('jawa/artboard_stage', 'ArtboardTools'))

    def test_get_defs_names_an_object_field(self):  # get-defs-names-existing-object-field-as-absent
        self.assertIn('pass deep=true)', source('TerrainTools').split('private static Dictionary<string, object> Scalars(', 1)[1].split('CompScalars', 1)[0])

    def test_yielder_keeps_every_row_of_a_type(self):  # yielder-limit-drops-rows-past-resume
        body = tool('jawa/debug_action_yielders', 'DebugActionTools')
        loop = body.split('foreach (var row in produced)', 1)[1][:200]
        self.assertNotIn('matches.Count >= limit', loop)

    def test_find_pawn_refuses_a_shared_name(self):  # find-pawn-ambiguous-name-first-wins
        self.assertIn('match more than one pawn', source('PawnTools'))

    def test_sluice_fail_is_a_plain_fail(self):  # sluice-scene-still-expected-fail
        self.assertNotIn('QSetExpectedFail', source('FlowWorksPlaytestScenes'))

    def test_empty_label_set_removes_the_sidecar(self):  # review-label-stale-sidecar-on-empty-resave
        body = source('ReviewLabels').split('internal static int WriteSidecar(', 1)[1].split('internal static int ReadSidecar', 1)[0]
        self.assertRegex(body, r'if \(mine\.Count == 0\)\s*\{[^}]*File\.Delete\(SidecarPath\(saveName\)\)')

    def test_battery_value_is_required(self):  # battery-set-omitted-value-empties-battery
        body = tool('jawa/battery_set', 'WorldEdit2')
        self.assertIn('float? value = null', body)
        self.assertIn('if (value == null) return Fail(', body)

    def test_roof_op_must_name_its_roof(self):  # set-roof-batch-unnamed-op-removes-roof
        body = tool('jawa/set_roof_batch', 'TerrainTools')
        self.assertIn('TryParseOps(ops, roofDef, out parsed, parseErrors)', body)


class DescriptionsSayWhatIsReturned(unittest.TestCase):
    """Step 5: description mismatches in the files this part changed. Each test reads the text a caller reads."""

    def test_hot_reload_says_retired(self):  # hot-reload-description-sells-retired-tool
        self.assertIn('"RETIRED by the owner 2026-09-03', tool('jawa/hot_reload_defs', 'DebugGems1'))

    def test_gathering_names_no_started_field(self):  # gathering-start-result-description-names-started-not-returned
        self.assertNotIn('"success, started,', tool('jawa/social_gathering_start', 'EventTools'))

    def test_raid_preview_names_its_strategy_lists(self):  # raid-preview-result-description-names-strategies-not-returned
        body = tool('jawa/raid_preview', 'EventTools')
        self.assertIn('usableStrategies[]', body)
        self.assertIn('allStrategies[]', body)

    def test_raid_preview_keeps_the_rng(self):  # read-only-raid-preview-advances-verse-rand
        body = tool('jawa/raid_preview', 'EventTools')
        self.assertRegex(body, r'Rand\.PushState\(\);[^\n]*\s*try\s*\{[^}]*RandomElementWithFallback')

    def test_weather_names_lock_weather(self):  # weather-set-description-names-a-missing-parameter
        self.assertNotIn(' lock=true', source('EventTools'))

    def test_work_priority_refuses_before_writing(self):  # work-priority-initializes-before-refusal
        body = tool('jawa/set_work_priority', 'JobTools')
        self.assertLess(body.index('if (priority != 0 && disabled)'), body.index('EnableAndInitializeIfNotAlreadyInitialized()'))

    def test_prefab_place_names_placed_at(self):  # prefab-place-result-description-names-placed-not-returned
        self.assertIn('placedAt', tool('jawa/prefab_place', 'MapTools').split('public static', 1)[0])

    def test_substructure_note_follows_mark_dirty(self):  # substructure-markdirty-note-unconditional
        self.assertIn('markedDirty ?', source('MapTools'))

    def test_vitals_names_its_counters(self):  # vitals-result-description-names-counters-not-returned
        head = tool('jawa/vitals', 'VitalsTools').split('public static', 1)[0]
        self.assertNotIn('driver, counters;', head)
        self.assertIn('tickHookCalls', head)

    def test_mutator_conflicts_count_tiles(self):  # mutator-conflict-count-unit
        self.assertIn('conflictedTile', tool('jawa/world_mutators_set', 'WorldTools'))

    def test_mutator_histogram_is_whole(self):  # mutator-histogram-capped-at-sixty
        self.assertNotIn('.Take(60)', tool('jawa/world_mutators_audit', 'WorldTools'))

class DeadCodeAndRemovedTools(unittest.TestCase):
    """Step 4: the two tools that said they were removed, and the dead members of the merged report (Candidate 2)."""

    def test_removed_tools_are_gone(self):
        allsrc = '\n'.join(p.read_text(encoding='utf-8-sig') for p in SOURCE.glob('*.cs'))
        self.assertNotIn('"jawa/canal_dig"', allsrc)
        self.assertNotIn('"jawa/bill_add_legacy"', allsrc)

    def test_dead_members_are_gone(self):
        gone = {'CastCore': 'IList<object> Reconciled', 'CalmProfileCore': 'internal long OfKind(', 'PenTools': 'releasedTick',
                'CompanionSafety': 'LockRefusals', 'StallDump': 'Write(double quiet, int episodeDump) =>',
                'TpsStages': 'internal long Count(int c)', 'TpsProfiler': 'MainThreadId', 'Vitals': 'internal TimeSpeed PrevSpeed;',
                'VitalsTools': 'if (waited < 0) return null;', 'PawnRenderTools': 'refused = (string)null',
                'GssPlaytest': '"; one runner at a time."', 'SafetyCore': 'ExpiresUtc', 'FlowWorksPlaytest': 'colonistsSeenWithJob',
                'FlowWorksPulseTools': 'getterDisagreements'}
        for f, text in gone.items():
            self.assertNotIn(text, source(f), f)
        self.assertNotIn('"present at arm: " :', source('Vitals'))


class DescriptionsSayWhatIsDone(unittest.TestCase):
    """Step 5, second group: the text a caller reads matches what the tool does."""

    def test_damage_rail_names_player_faction(self):  # damage-skips-all-player-faction
        self.assertIn('any PLAYER-FACTION pawn', tool('jawa/damage', 'TerrainTools'))

    def test_hair_colour_ok_is_the_write(self):  # set-pawn-style-haircolor-always-ok
        self.assertIn('except hairColor', tool('jawa/set_pawn_style', 'TerrainTools'))

    def test_spawn_batch_per_def_is_whole(self):  # spawn-batch-per-def-top-12
        self.assertNotIn('.Take(12)', tool('jawa/spawn_batch', 'TerrainTools'))

    def test_severity_says_when_it_skips_the_state_check(self):  # severity-state-check-claim-overstated
        self.assertIn('REMOVES the hediff returns removed=true without that call', source('SocietyTools'))


class SealedCompanionRepairs(unittest.TestCase):
    def test_root_finalizer_reports_throws_before_returning(self):
        finalizer = source('TpsSampler').split('private static void RootFinalizerCore(', 1)[1]
        finalizer = finalizer.split('private static void LePrefix', 1)[0]
        self.assertRegex(finalizer, r'WD\.FrameEnded\(__exception != null\);\s*if \(__exception != null\)')

    def test_handshake_is_counted_as_a_read(self):
        body = tool('jawa/companion_handshake', 'CompanionSafety').split('public static', 1)[1]
        self.assertIn('JawaBenchSceneTick.LockHolder()?.Lock.Read();', body)

    def test_excavation_body_is_read_after_fill(self):
        body = tool('jawa/flowworks_excavation_drive', 'FlowWorksTools')
        self.assertRegex(body, r'fillInMethod\.Invoke[\s\S]*bodyReport\.Invoke[\s\S]*bodyCells,')

    def test_render_path_is_labelled_as_a_current_estimate(self):
        body = tool('jawa/pawn_render_nodes', 'PawnRenderTools')
        self.assertIn('drawPath is an estimate at the current camera', body)
        self.assertIn('requests are from the last frame', body)

    def test_release_leaves_a_think_tree_wait_alone(self):
        body = tool('jawa/pen_release', 'PenTools')
        self.assertIn('!IsPenPin(p)', body.split('ClearQueuedJobs', 1)[0])
        self.assertRegex(source('PenTools'), r'IsPenPin\(Pawn p\).*p\.CurJob\?\.jobGiver == null')

    def test_cpu_baseline_changes_only_after_successful_move(self):
        body = source('StallDump')
        write = body.split('internal static string Write(', 1)[1].split('internal static string Compose(', 1)[0]
        self.assertRegex(write, r'File\.Move\(tmp, path\);\s*if \(warm\) return path;\s*_prevMainCpu = mainCpu;')
        self.assertNotIn('_prevMainCpu = mainCpu', body.split('internal static string ThreadsFields(', 1)[1])

    def test_scene_epoch_is_seen_before_advance_aborts(self):
        body = source('Vitals')
        frame = body.split('internal static void Frame()', 1)[1].split('internal static string EnsureTickHook', 1)[0]
        self.assertLess(frame.index('JawaBenchSceneTick.Frame();'), frame.index('JawaBenchSafeAdvance.Frame();'))
        advance = body.split('internal static class JawaBenchSafeAdvance', 1)[1]
        self.assertRegex(advance, r'if \(gone != null\)[\s\S]{0,220}EndedByScene\(r, gone\)')

    def test_sample_truncation_uses_the_limit_used_to_return_rows(self):
        body = tool('jawa/vitals', 'VitalsTools')
        self.assertRegex(body, r'pawns = PawnList\(ps, (\w+)\), truncated = Math.Max\(0, ps.Count - \1\)')


if __name__ == '__main__':
    unittest.main()
