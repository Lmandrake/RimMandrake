#!/usr/bin/env python3
"""selftest_stage_check.py - the promises of the offline stage check and the fixed cast
(design/specs/2026-12-13-offline-stage-check/boundary.md). Each rule is shown red on a planted scene that holds the
LeaningScrub visit 1 fault it was made from, and green on the repaired scene. No game; the def answers are planted."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from collections import namedtuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage_check as S  # noqa: E402
import scene_cast  # noqa: E402

Answer = namedtuple('Answer', 'verdict why')
DEFS = {('ThingDef', 'Cat'): 'CUT', ('PawnKindDef', 'Cat'): 'IN_GAME', ('ThingDef', 'Gun_HuntingRifle'): 'ABSENT',
        ('ThingDef', 'Apparel_PowerArmor'): 'CUT', ('ThingDef', 'Bow_Recurve'): 'IN_GAME',
        ('PawnKindDef', 'Muffalo'): 'IN_GAME', ('ThingDef', 'Muffalo'): 'IN_GAME', ('PawnKindDef', 'Colonist'): 'IN_GAME',
        ('ThingDef', 'Human'): 'IN_GAME', ('ThingDef', 'RM_Grellspine'): 'IN_GAME', ('ThingDef', 'RM_Grellbush'): 'IN_GAME',
        ('TerrainDef', 'Soil'): 'IN_GAME', ('TerrainDef', 'Sand'): 'IN_GAME', ('ThingDef', 'Plant_Grass'): 'RETIRED',
        ('ThingDef', 'Wall'): 'IN_GAME'}
FACTS = dict(fields={'ThingDef': ['defName', 'saveCompressible', 'plant']},
             plants={'RM_Grellspine': dict(pollution='PollutedOnly', fertilityMin=0.0),
                     'RM_Grellbush': dict(pollution='Any', fertilityMin=0.7)},
             terrain={'Soil': 1.0, 'Sand': 0.1, 'Granite_Rough': 0.0},
             races={'Human': dict(intelligence='Humanlike'), 'Muffalo': dict(intelligence='Animal'),
                    'Cat': dict(intelligence='Animal')},
             kinds={'Colonist': 'Human', 'Muffalo': 'Muffalo', 'Cat': 'Cat'},
             backstories={'UrbworldUrchin61': dict(workDisables='None', disabled=[]),
                          'Colonist97': dict(workDisables='None', disabled=[])})
CATALOGUE = {'jawa/pen_pin': dict(params={'pawns': 'string', 'ticks': 'int'}, ranges={'ticks': (1, 600000)}),
             'jawa/tps_report': dict(params={'last': 'int'}, ranges={}),
             'jawa/get_defs': dict(params={'defs': 'string', 'fields': 'string', 'limit': 'int'}, ranges={}),
             'jawa/set_plants': dict(params={'ops': 'string', 'growth': 'float'}, ranges={}),
             'jawa/set_terrain_batch': dict(params={'ops': 'string'}, ranges={}),
             'jawa/set_pollution': dict(params={'rect': 'string', 'polluted': 'bool'}, ranges={}),
             'jawa/spawn_pawn': dict(params={'kindDef': 'string', 'x': 'int', 'z': 'int'}, ranges={}),
             'jawa/pawn_gear': dict(params={'pawn': 'string', 'action': 'string', 'def': 'string'}, ranges={}),
             'jawa/set_pawn_backstory': dict(params={'pawn': 'string', 'childhood': 'string', 'adulthood': 'string'}, ranges={}),
             'rimworld/get_game_info': dict(params={}, ranges={})}


class Defs(object):
    """Planted def answers in the shape of game_defs.GameDefs."""
    def ask(self, t, n, reuse_source=False):
        return Answer(DEFS.get((t, n), 'ABSENT'), 'planted')

    def cuts(self):
        return object()

    def index(self):
        rows = {}
        for (t, n), _v in DEFS.items():
            rows.setdefault(n, []).append((t, 'pkg', 'X'))
        return {}, rows

    def ours(self):
        return {}, set()


def check(code):
    """-> the faults of one planted scene source."""
    root = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(root, 'src', 'RimMandrake', 'Example'))
        rel = 'src/RimMandrake/Example/scene_range.py'
        with open(os.path.join(root, rel), 'w') as fh:
            fh.write(textwrap.dedent(code))
        c = S.Check(root, FACTS, CATALOGUE, Defs())
        faults = c.run([rel])
        return [f for f in faults if f['file'] == rel], c.notes
    finally:
        shutil.rmtree(root)


def rules(code):
    return sorted({f['rule'] for f in check(code)[0]})


class Rules(unittest.TestCase):
    def test_def_in_game_names_a_cut_or_absent_def_and_a_kind_whose_race_is_cut(self):
        self.assertEqual(rules("p.call('jawa/pawn_gear', pawn=a, action='equip', **{'def': 'Gun_HuntingRifle'})"), ['def_in_game'])
        self.assertEqual(rules("session.stage(cast={'c': dict(kind='Cat', at=(1, 1))})"), ['def_in_game'])
        self.assertEqual(rules("p.call('jawa/pawn_gear', pawn=a, action='wear', **{'def': 'Apparel_PowerArmor'})"), ['def_in_game'])
        self.assertEqual(rules("p.call('jawa/pawn_gear', pawn=a, action='equip', **{'def': 'Bow_Recurve'})\n"
                               "session.stage(cast={'m': dict(kind='Muffalo', at=(1, 1), faction='none')})"), [])

    def test_def_cut_literal_names_a_cut_kind_in_any_text(self):
        self.assertEqual(rules("KINDS = ('Muffalo', 'Cat')"), ['def_cut_literal'])
        self.assertEqual(rules("KINDS = ('Muffalo', 'Hare_not_a_def')"), [])

    def test_a_retired_def_is_a_fault(self):
        # RETIRED: only a mod off the full list defines it (the def index rebuilt 2026-12-13 holds Core's own rows).
        self.assertEqual(rules("p.call('jawa/set_plants', ops='Plant_Grass:1,1,1,1')"), ['def_in_game'])

    def test_tool_rules(self):
        self.assertEqual(rules("p.call('jawa/get_game_info')"), ['tool_unknown'])
        self.assertEqual(rules("p.call('rimworld/get_game_info')"), [])
        self.assertEqual(rules("p.call('jawa/tps_report', lastN=6)"), ['tool_arg_unknown'])
        self.assertEqual(rules("p.call('jawa/tps_report', last=6, _rimBridgeTimeoutMs=9)"), [])
        self.assertEqual(rules("p.call('jawa/pen_pin', pawns=ids, ticks=2000000)"), ['tool_arg_range'])
        self.assertEqual(rules("TICKS = 600000\np.call('jawa/pen_pin', pawns=ids, ticks=TICKS)"), [])

    def test_def_field_unknown(self):
        self.assertEqual(rules("p.call('jawa/get_defs', defs='ThingDef/Human', fields='hidden')"), ['def_field_unknown'])
        self.assertEqual(rules("p.call('jawa/get_defs', defs='ThingDef/Human', fields='saveCompressible')"), [])
        self.assertEqual(rules("p.call('jawa/get_defs', defs=ROSTER, fields='exemptPlantsNowhere')"), ['def_field_unknown'])

    def test_stage_args_refuses_a_list_cell_and_an_alias_built_from_a_negative_number(self):
        self.assertEqual(rules("""
            def stage(session, x, z):
                session.stage(things={f'cage_{dx}_{dz}': dict(thing='Wall', at=(x+dx, z+dz)) for dx in (-1, 0, 1) for dz in (0, 1)})
            """), ['stage_args'])
        self.assertEqual(rules("""
            def stage(session, x, z):
                session.stage(things={f'cage_{dx}_{dz}': dict(thing='Wall', at=(x+dx-1, z+dz)) for dx in (0, 1, 2) for dz in (0, 1)})
            """), [])
        # The visit's own form (stall_forms_range before 297f228386): a + chain of str() parts over offsets -1..1.
        self.assertEqual(rules('''
            def stage(session, prefix):
                cage = {prefix+'cage_'+str(dx)+'_'+str(dz): dict(thing='Wall', at=(dx, dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
                session.stage(things=cage)
            '''), ['stage_args'])
        self.assertEqual(rules('''
            def stage(session, prefix):
                cage = {prefix+'cage_'+str(dx+1)+'_'+str(dz+1): dict(thing='Wall', at=(dx, dz)) for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
                session.stage(things=cage)
            '''), [])
        self.assertEqual(rules("session.stage(cast={'a': dict(kind='Colonist', at=[20, 24])})"), ['stage_args'])
        self.assertEqual(rules("session.stage(cast={'a.b': dict(kind='Colonist', at=(20, 24))})"), ['stage_args'])

    def test_a_list_bound_once_then_appended_is_not_the_empty_literal(self):
        # Ignition sc_fire_start_mark.py:118 (2026-12-15): grass = [] then grass.append(...) read as at=[] and shut the gate
        self.assertEqual(rules("""
            def stage(session):
                grass = []
                for x in range(3):
                    grass.append((x, 1))
                session.stage(things={'grass': dict(thing='Wall', at=grass)})
            """), [])
        self.assertEqual(rules("""
            def stage(session):
                grass = []
                grass += [(1, 1)]
                session.stage(things={'grass': dict(thing='Wall', at=grass)})
            """), [])
        # a list that nothing changes after its binding is still read, and an empty one still refused
        self.assertEqual(rules("""
            def stage(session):
                grass = []
                session.stage(things={'grass': dict(thing='Wall', at=grass)})
            """), ['stage_args'])

    def test_plant_ground(self):
        self.assertEqual(rules("p.call('jawa/set_plants', ops='RM_Grellspine:1,1,3,3')"), ['plant_ground'])
        self.assertEqual(rules("p.call('jawa/set_terrain_batch', ops='Soil:1,1,3,3')\n"
                               "p.call('jawa/set_pollution', rect='1,1,3,3', polluted=True)\n"
                               "p.call('jawa/set_plants', ops='RM_Grellspine:1,1,3,3')"), [])
        self.assertEqual(rules("p.call('jawa/set_terrain_batch', ops='Sand:1,1,3,3')\n"
                               "p.call('jawa/set_plants', ops=f'RM_Grellbush:{rect}')"), ['plant_ground'])
        self.assertEqual(rules("session.stage(terrain=dict(soil=dict(terrain='Soil', rect=(1, 1, 3, 3))))\n"
                               "p.call('jawa/set_plants', ops=f'RM_Grellbush:{rect}')"), [])
        # ground named at run time: the check cannot read it, and says so in a note
        faults, notes = check("p.call('jawa/set_terrain_batch', ops='%s:1,1,3,3' % name)\n"
                              "p.call('jawa/set_plants', ops='RM_Grellbush:1,1,3,3')")
        self.assertEqual(faults, [])
        self.assertTrue(any('named at run time' in n for n in notes))

    def test_cast_random(self):
        self.assertEqual(rules("""
            def keeper(p):
                return p.call('jawa/spawn_pawn', kindDef='Colonist', x=1, z=1)
            """), ['cast_random'])
        self.assertEqual(rules("""
            import scene_cast
            def keeper(p):
                made = p.call('jawa/spawn_pawn', kindDef='Colonist', x=1, z=1)
                scene_cast.fix(p.call, made['pawns'][0]['id'])
            """), [])
        self.assertEqual(rules("p.call('jawa/spawn_pawn', kindDef='Muffalo', x=1, z=1)"), [])

    def test_a_word_of_the_tool_is_no_def_and_kinds_are_read_through_a_loop(self):
        self.assertEqual(rules("p.call('jawa/set_plants', ops='CLEAR:1,1,3,3')"), [])
        # jawa/thing_set_sample's kind= is the tool's mode (list | thingSetMaker | trader), not a PawnKindDef: WreckedMachines'
        # _generators read RED 'reads PawnKindDef list' (2026-12-13); the same word under another tool is still read as a def
        self.assertNotIn('def_in_game', rules("p.call('jawa/thing_set_sample', kind='list')"))
        self.assertIn('def_in_game', rules("p.call('jawa/spawn_pawn', kind='list', x=1, z=1)"))
        herd = '''
            def probe(p):
                HERDS = ('Muffalo', %s)
                for kind in HERDS:
                    p.call('jawa/spawn_pawn', kindDef=kind, x=1, z=1)
            '''
        self.assertEqual(rules(herd % "'Muffalo'"), [])
        self.assertEqual(rules(herd % "'Colonist'"), ['cast_random'])

    def test_a_waiver_names_its_why_and_turns_the_fault_into_a_note(self):
        faults, notes = check("p.call('jawa/get_defs', defs='ThingDef/Human', fields='hidden')  "
                              "# stage-check-ok: a negative control asks for a field no def has")
        self.assertEqual(faults, [])
        self.assertTrue(any('negative control' in n for n in notes))


class FixedCast(unittest.TestCase):
    def test_the_fixed_backstories_disable_no_work_in_the_committed_facts(self):
        facts = S.load_facts(S.REPO)
        for name in scene_cast.KNOWN_GOOD.values():
            row = facts['backstories'][name]
            self.assertEqual((row['workDisables'], row['disabled']), ('None', []), name)

    def test_fix_reads_back_and_removes_traits_while_work_stays_disabled(self):
        calls = []
        traits = ['Pyromaniac']

        def call(tool, **a):
            calls.append((tool, a))
            if tool == 'jawa/set_pawn_backstory':
                return dict(success=True, disabledWorkTypes=['Firefighter'] if traits else [])
            if tool == 'jawa/pawn_traits' and a['action'] == 'list':
                return dict(success=True, traits=[dict(def_=t, **{'def': t}) for t in traits])
            if tool == 'jawa/pawn_traits' and a['action'] == 'remove':
                traits.remove(a['trait'])
            return dict(success=True)
        out = scene_cast.fix(call, 'Human7')
        self.assertEqual(out['traits_removed'], ['Pyromaniac'])
        self.assertEqual([c[0] for c in calls][:2], ['jawa/set_pawn_backstory', 'jawa/set_pawn_age'])
        self.assertEqual(calls[1][1]['biologicalYears'], 30.0)

        def stuck(tool, **a):       # a gene keeps Hauling disabled: no trait to remove
            if tool == 'jawa/set_pawn_backstory':
                return dict(success=True, disabledWorkTypes=['Hauling'])
            if tool == 'jawa/pawn_traits':
                return dict(success=True, traits=[])
            return dict(success=True)
        with self.assertRaisesRegex(scene_cast.CastFault, 'Hauling'):
            scene_cast.fix(stuck, 'Human8')
        with self.assertRaisesRegex(scene_cast.CastFault, 'refused'):
            scene_cast.fix(lambda tool, **a: dict(success=False, message='no story tracker'), 'Muffalo1')

        # A trait that keeps coming back must not leave staging stuck.
        removals = []

        def recurring(tool, **a):
            if tool == 'jawa/set_pawn_backstory':
                return dict(success=True, disabledWorkTypes=['Hauling'])
            if tool == 'jawa/pawn_traits':
                if a['action'] == 'list':
                    return dict(success=True, traits=[{'def': 'Pyromaniac'}])
                if a['action'] == 'remove':
                    removals.append(a['trait'])
                    self.assertLessEqual(len(removals), 8, 'attempted a ninth trait removal')
            return dict(success=True)

        with self.assertRaisesRegex(scene_cast.CastFault, 'Hauling'):
            scene_cast.fix(recurring, 'Human9')
        self.assertEqual(removals, ['Pyromaniac'] * 8)

    def test_fix_refuses_unread_disabled_work_types(self):
        for reply in (dict(success=True),
                      dict(success=True, disabledWorkTypes='Hauling'),
                      dict(success=True, disabledWorkTypes=[], disabledWorkTypesError='work scan failed')):
            for after_removal in (False, True):
                with self.subTest(reply=reply, after_removal=after_removal):
                    stories = iter([dict(success=True, disabledWorkTypes=['Hauling']), reply]
                                   if after_removal else [reply])

                    def call(tool, **args):
                        if tool == 'jawa/set_pawn_backstory':
                            return next(stories, reply)
                        return dict(success=True, traits=[{'def': 'Pyromaniac'}])

                    with self.assertRaisesRegex(scene_cast.CastFault, 'disabled work types'):
                        scene_cast.fix(call, 'Human9')

    def test_humanlike_reads_the_facts(self):
        self.assertIs(scene_cast.humanlike('Colonist'), True)
        self.assertIs(scene_cast.humanlike('Muffalo'), False)
        self.assertIsNone(scene_cast.humanlike('NoSuchKind_Planted'))


class Catalogue(unittest.TestCase):
    def test_the_csharp_catalogue_reads_parameters_through_descriptions_and_ranges(self):
        cat = S.tool_catalogue(S.REPO)
        self.assertIn('typeName', cat['jawa/mod_settings_field']['params'])    # a description holds commas and brackets
        self.assertIn('last', cat['jawa/tps_report']['params'])                # a method that is not static
        self.assertIn('drafted', cat['jawa/set_draft']['params'])              # a nullable bool? parameter
        self.assertEqual(cat['jawa/pen_pin']['ranges']['ticks'], (1, 600000))


class Record(unittest.TestCase):
    """The gate's reading: GREEN only on the build of now."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        for rel in (S.PROGRAM, 'src/RimMandrake/Utils/scene_cast.py', 'src/RimMandrake/Utils/scene_names.py',
                    'src/RimMandrake/Utils/game_defs.py', S.FACTS, S.DEF_INDEX, S.SHIP, S.TOOL_SCHEMAS):
            dst = os.path.join(self.root, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy(os.path.join(S.REPO, rel), dst)
        os.makedirs(os.path.join(self.root, S.TOOL_DIR))
        shutil.copy(os.path.join(S.REPO, S.TOOL_DIR, 'JawaBenchPenTools.cs'), os.path.join(self.root, S.TOOL_DIR))
        base = os.path.join(self.root, 'design', 'concepts', 'Example', 'version')
        os.makedirs(base)
        os.makedirs(os.path.join(self.root, 'src', 'RimMandrake', 'Example'))
        with open(os.path.join(base, 'test_table.json'), 'w') as fh:
            json.dump({'tests': {'sc_one': {'stage': '6', 'command': 'bridge: src/RimMandrake/Example/live_one.py stage'}}}, fh)
        self.scene = os.path.join(self.root, 'src', 'RimMandrake', 'Example', 'live_one.py')
        with open(self.scene, 'w') as fh:
            fh.write("def stage(p):\n    p.call('jawa/pen_pin', pawns='a', ticks=600000)\n")
        self.cat = S.tool_catalogue(self.root)

    def tearDown(self):
        shutil.rmtree(self.root)

    def write(self, rec):
        with open(S.record_path(self.root, 'Example'), 'w') as fh:
            json.dump(rec, fh)

    def test_never_run_then_green_then_stale_then_red(self):
        no_run = lambda: S.read(self.root, 'Example', run_now=False)['state']
        self.assertEqual(no_run(), S.NOT_RUN)
        rec = S.run(self.root, 'Example', facts=FACTS, catalogue=self.cat, defs=Defs())
        self.assertEqual((rec['state'], rec['sources']), (S.GREEN, ['src/RimMandrake/Example/live_one.py']))
        self.write(rec)
        self.assertEqual(no_run(), S.GREEN)
        # A bridge range change can invalidate the same scene on the next visit.
        pen = os.path.join(self.root, S.TOOL_DIR, 'JawaBenchPenTools.cs')
        with open(pen, 'rb') as fh:
            original = fh.read()
        with open(pen, 'wb') as fh:
            fh.write(original.replace(b'ticks > 600000', b'ticks > 599999'))
        self.assertEqual(no_run(), S.STALE)
        with open(pen, 'wb') as fh:
            fh.write(original)
        self.assertEqual(no_run(), S.GREEN)
        with open(self.scene, 'a') as fh:
            fh.write("    p.call('jawa/pen_pin', pawns='a', ticks=2000000)\n")
        self.assertEqual(no_run(), S.STALE)
        rec = S.run(self.root, 'Example', facts=FACTS, catalogue=self.cat, defs=Defs())
        self.assertEqual([f['rule'] for f in rec['faults']], ['tool_arg_range'])
        self.write(rec)
        out = S.read(self.root, 'Example', run_now=False)
        self.assertEqual(out['state'], S.RED)
        self.assertIn('ticks=2000000', out['why'])

    def test_a_record_of_another_build_runs_the_check_now_and_keeps_it(self):
        """The gate never refuses for a stale record: the check of the build of now runs (seconds) and is kept outside
        the repo for the next read. A red build reads RED; a repaired build reads GREEN."""
        kept = os.path.join(self.root, 'kept.json')
        runs = []
        real_run = S.run

        def counted(root, mod, *a, **k):
            runs.append(mod)
            return real_run(root, mod, facts=FACTS, catalogue=self.cat, defs=Defs())
        from unittest import mock
        with mock.patch.object(S, 'cache_path', lambda mod: kept), mock.patch.object(S, 'run', counted):
            self.assertEqual(S.read(self.root, 'Example')['state'], S.GREEN)
            self.assertEqual(S.read(self.root, 'Example')['state'], S.GREEN)
            self.assertEqual(len(runs), 1, 'the second read used the kept record')
            with open(self.scene, 'a') as fh:
                fh.write("    p.call('jawa/pen_pin', pawns='a', ticks=2000000)\n")
            out = S.read(self.root, 'Example')
            self.assertEqual((out['state'], len(runs)), (S.RED, 2))
            self.assertIn('run now', out['why'])

    def test_a_waiver_file_beside_the_mod_turns_a_matched_fault_into_a_note(self):
        with open(self.scene, 'a') as fh:
            fh.write("    p.call('jawa/pen_pin', pawns='a', ticks=2000000)\n")
        path = os.path.join(self.root, 'design', 'concepts', 'Example', 'version', S.WAIVERS)
        with open(path, 'w') as fh:
            json.dump([dict(file='src/RimMandrake/Example/live_one.py', rule='tool_arg_range', match='ticks=2000000',
                            why='planted: passed live as it stands')], fh)
        rec = S.run(self.root, 'Example', facts=FACTS, catalogue=self.cat, defs=Defs())
        self.assertEqual((rec['state'], rec['faults']), (S.GREEN, []))
        self.assertTrue(any('passed live as it stands' in n for n in rec['notes']))
        with open(path, 'w') as fh:
            json.dump([dict(file='src/RimMandrake/Example/live_one.py', rule='tool_arg_range', match='ticks=9')], fh)
        self.assertEqual(S.run(self.root, 'Example', facts=FACTS, catalogue=self.cat, defs=Defs())['state'], S.CNL)

    def test_a_missing_declared_scene_could_not_look(self):
        base = os.path.dirname(S.record_path(self.root, 'Example'))
        missing = 'src/RimMandrake/Example/missing.py'
        for entry in ('range', 'preparation', 'script', 'plan'):
            with self.subTest(entry=entry):
                spec = dict(scenes=[dict(module=missing)]) if entry == 'range' else {}
                if entry == 'preparation':
                    spec['preparation'] = dict(module=missing)
                with open(os.path.join(base, 'range.json'), 'w') as fh:
                    json.dump(spec, fh)
                command = 'bridge: src/RimMandrake/Example/live_one.py stage'
                if entry == 'script':
                    extra = 'python3 ' + missing
                elif entry == 'plan':
                    extra = command + ' --plan ' + missing
                else:
                    extra = command
                with open(os.path.join(base, 'test_table.json'), 'w') as fh:
                    json.dump(dict(tests=[dict(stage=6, command=c) for c in (command, extra)]), fh)
                rec = S.run(self.root, 'Example', facts=FACTS, catalogue=self.cat, defs=Defs())
                self.assertEqual(rec['state'], S.CNL)
                self.assertIn(missing, rec['why'])
                self.assertEqual(S.read(self.root, 'Example', run_now=False)['state'], S.CNL)

    def test_a_mod_with_no_scene_could_not_look(self):
        os.remove(os.path.join(self.root, 'design', 'concepts', 'Example', 'version', 'test_table.json'))
        rec = S.run(self.root, 'Example', facts=FACTS, catalogue=self.cat, defs=Defs())
        self.assertEqual(rec['state'], S.CNL)


class RealMods(unittest.TestCase):
    def test_a_range_mod_reads_its_range_modules_and_their_imports(self):
        sources, _notes = S.scene_sources(S.REPO, 'LeaningScrub')
        self.assertIn('src/RimMandrake/LeaningScrub/saved_range.py', sources)
        self.assertIn('src/RimMandrake/LeaningScrub/ecology_range.py', sources)
        self.assertFalse([s for s in sources if s.startswith(S.LIBRARY_DIRS) or '/selftest_' in s])


def _case(cls, name):
    """Run the unittest case cls.name; a failure raises."""
    result = unittest.TextTestRunner(verbosity=0).run(cls(name))
    if not result.wasSuccessful():
        raise AssertionError('%s.%s failed' % (cls.__name__, name))


def t_test_never_run_then_green_then_stale_then_red():
    _case(Record, 'test_never_run_then_green_then_stale_then_red')


def t_test_a_record_of_another_build_runs_the_check_now_and_keeps_it():
    _case(Record, 'test_a_record_of_another_build_runs_the_check_now_and_keeps_it')


def t_test_a_missing_declared_scene_could_not_look():
    _case(Record, 'test_a_missing_declared_scene_could_not_look')


def t_test_fix_refuses_unread_disabled_work_types():
    _case(FixedCast, 'test_fix_refuses_unread_disabled_work_types')


def t_test_a_mod_with_no_scene_could_not_look():
    _case(Record, 'test_a_mod_with_no_scene_could_not_look')


def t_test_a_waiver_file_beside_the_mod_turns_a_matched_fault_into_a_note():
    _case(Record, 'test_a_waiver_file_beside_the_mod_turns_a_matched_fault_into_a_note')


def t_test_a_range_mod_reads_its_range_modules_and_their_imports():
    _case(RealMods, 'test_a_range_mod_reads_its_range_modules_and_their_imports')


def t_test_def_in_game_names_a_cut_or_absent_def_and_a_kind_whose_race_is_cut():
    _case(Rules, 'test_def_in_game_names_a_cut_or_absent_def_and_a_kind_whose_race_is_cut')


def t_test_def_cut_literal_names_a_cut_kind_in_any_text():
    _case(Rules, 'test_def_cut_literal_names_a_cut_kind_in_any_text')


def t_test_a_retired_def_is_a_fault():
    _case(Rules, 'test_a_retired_def_is_a_fault')


def t_test_tool_rules():
    _case(Rules, 'test_tool_rules')


def t_test_the_csharp_catalogue_reads_parameters_through_descriptions_and_ranges():
    _case(Catalogue, 'test_the_csharp_catalogue_reads_parameters_through_descriptions_and_ranges')


def t_test_def_field_unknown():
    _case(Rules, 'test_def_field_unknown')


def t_test_stage_args_refuses_a_list_cell_and_an_alias_built_from_a_negative_number():
    _case(Rules, 'test_stage_args_refuses_a_list_cell_and_an_alias_built_from_a_negative_number')


def t_test_plant_ground():
    _case(Rules, 'test_plant_ground')


def t_test_cast_random():
    _case(Rules, 'test_cast_random')


def t_test_a_word_of_the_tool_is_no_def_and_kinds_are_read_through_a_loop():
    _case(Rules, 'test_a_word_of_the_tool_is_no_def_and_kinds_are_read_through_a_loop')


def t_test_a_waiver_names_its_why_and_turns_the_fault_into_a_note():
    _case(Rules, 'test_a_waiver_names_its_why_and_turns_the_fault_into_a_note')


def t_test_the_fixed_backstories_disable_no_work_in_the_committed_facts():
    _case(FixedCast, 'test_the_fixed_backstories_disable_no_work_in_the_committed_facts')


def t_test_humanlike_reads_the_facts():
    _case(FixedCast, 'test_humanlike_reads_the_facts')


def t_test_fix_reads_back_and_removes_traits_while_work_stays_disabled():
    _case(FixedCast, 'test_fix_reads_back_and_removes_traits_while_work_stays_disabled')

def t_a_humanlike_cast_is_the_fixed_cast():
    import selftest_scene_library as L
    L.t_a_humanlike_cast_is_the_fixed_cast()


def t_the_offline_stage_check_holds_the_offline_card_and_the_live_gate():
    sys.path.insert(0, os.path.join(HERE, '..', 'rimflow'))
    import selftest_report_cards as RCT
    if not RCT.t_the_offline_stage_check_holds_the_offline_card_and_the_live_gate():
        raise AssertionError('the offline stage check does not hold the offline card or the live gate')


def main():
    tests = [
        t_test_never_run_then_green_then_stale_then_red,
        t_test_a_record_of_another_build_runs_the_check_now_and_keeps_it,
        t_test_a_mod_with_no_scene_could_not_look,
        t_test_a_missing_declared_scene_could_not_look,
        t_test_a_waiver_file_beside_the_mod_turns_a_matched_fault_into_a_note,
        t_test_a_range_mod_reads_its_range_modules_and_their_imports,
        t_test_def_in_game_names_a_cut_or_absent_def_and_a_kind_whose_race_is_cut,
        t_test_def_cut_literal_names_a_cut_kind_in_any_text,
        t_test_a_retired_def_is_a_fault,
        t_test_tool_rules,
        t_test_the_csharp_catalogue_reads_parameters_through_descriptions_and_ranges,
        t_test_def_field_unknown,
        t_test_stage_args_refuses_a_list_cell_and_an_alias_built_from_a_negative_number,
        t_test_plant_ground,
        t_test_cast_random,
        t_test_a_word_of_the_tool_is_no_def_and_kinds_are_read_through_a_loop,
        t_test_a_waiver_names_its_why_and_turns_the_fault_into_a_note,
        t_test_the_fixed_backstories_disable_no_work_in_the_committed_facts,
        t_test_humanlike_reads_the_facts,
        t_test_fix_reads_back_and_removes_traits_while_work_stays_disabled,
        t_test_fix_refuses_unread_disabled_work_types,
        t_a_humanlike_cast_is_the_fixed_cast,
        t_the_offline_stage_check_holds_the_offline_card_and_the_live_gate,
    ]
    failed = []
    for test in tests:
        try:
            test()
        except Exception as e:      # noqa: BLE001 - each failure is named
            failed.append('%s: %s' % (test.__name__, e))
    for line in failed:
        print('FAIL', line)
    print('offline stage check: %d of %d promises held' % (len(tests) - len(failed), len(tests)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
