"""End-to-end offline native-plus-phase join tests over temporary FixtureMod trees.

Synthetic PASS/REFUSE seals live only in disposable temp directories for FixtureMod,
never in LeaningScrub evidence. No live game or model is launched.
"""
import contextlib
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for folder in (HERE, HERE.parent / 'Utils', HERE.parent / 'rimflow'):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import judge_beside as J
import saved_family_hooks as H
import saved_range as R
import selftest_saved_family_hooks as TH

COMMIT = 'b' * 40
BUILD = 'fixture-build-v1'
MOD_LIST = 'fixture-mod-list-v1'
MOD = 'JoinFixtureMod'


def _make_phase_doc(root, producer_path, source_bytes, *, groups_spec):
    """Build a committed judge_look_scenes.json and test_table.json for JoinFixtureMod."""
    sha = hashlib.sha256(source_bytes).hexdigest()
    phase_groups = {}
    all_checks = []
    all_bars = []
    for key, spec in groups_spec.items():
        checks = list(spec['checks'])
        bars = list(spec['bars'])
        support_only = bool(spec.get('support_only', False))
        if not support_only:
            for c in checks:
                if c not in all_checks:
                    all_checks.append(c)
            for b in bars:
                if b not in all_bars:
                    all_bars.append(b)
        phase_groups[key] = dict(
            id=key,
            family='fixture_family',
            module=spec.get('module', 'fixture_producer'),
            target=spec.get('target', 'run_phase'),
            checks=checks,
            bars=bars,
            clauses={b: ['Original locked clause for ' + b + '.'] for b in bars},
            regimes=list(spec.get('regimes', ['active', 'off'])),
            select=dict(spec.get('select', {})),
            session=list(spec.get('session', ['session'])),
            maps=spec.get('maps', 'primary'),
            look=bool(spec.get('look', True)),
            explicit=bool(spec.get('explicit', True)),
            support_only=support_only,
            states=['before', 'after'],
            observation='Inspect only the original before/after native states of ' + key + '.',
            producer=dict(file=producer_path, target=spec.get('target', 'run_phase'), sha256=sha),
        )
    frame = dict(
        bars=sorted(all_bars),
        capture_with='screen',
        saved_family=dict(
            schema=1,
            checks=sorted(all_checks),
            range_scene='fixture_family',
            settings_types=['Fixture.Settings'],
            stations={'original_scene': dict(
                map_path=['look', 'map'],
                rect_path=['look', 'rect'],
                subjects={'anchor': ['look', 'anchor']},
            )},
            states=dict(
                before=dict(stations=['original_scene'], allow_absent=[]),
                after=dict(stations=['original_scene'], allow_absent=['original_scene:anchor']),
            ),
            phase_groups=phase_groups,
        ),
        saved_family_hook=dict(
            schema=1,
            numerical_checks=[],
            numerical_only=False,
            capture_scale='native_current',
            originals='native census plus retained manifest paths',
        ),
    )
    all_table_checks = sorted({c for g in phase_groups.values() for c in g['checks']})
    all_table_bars = sorted({b for g in phase_groups.values() for b in g['bars']})
    tests = {}
    for c in all_table_checks:
        sc = 'other_family' if any(
            g['support_only'] and c in g['checks'] for g in phase_groups.values()
        ) and c not in all_checks else 'fixture_family'
        tests[c] = dict(
            id=c,
            stage='6',
            range_scene=sc,
            file='src/RimMandrake/' + MOD + '/saved_range.py',
            entry='read',
            command='python3 src/RimMandrake/Utils/range_live.py visit ' + MOD + ' --game <free-game> --scene ' + sc,
        )
    bars_rows = [
        dict(
            id=b,
            scope=None,
            decides=[c for c in all_table_checks if any(b in g['bars'] and c in g['checks'] for g in phase_groups.values())],
        )
        for b in all_table_bars
    ]
    table = dict(mod=MOD, version='0.1.0', tests=tests, bars=bars_rows)
    words = {b: 'Original locked clause for ' + b + '. Full bar text.' for b in all_table_bars}
    doc = dict(mod=MOD, scenes={'saved_family_fixture_family': frame})
    return doc, table, words, phase_groups


def _make_phase_seal(root, phase_groups, group_key, *, verdict='PASS', original_map=None,
                     commit=COMMIT, build=BUILD, mod_list=MOD_LIST, scene='saved_family_fixture_family',
                     void=False, write_ledger=True, corrupt_seal=False, refusals=None, passed=None):
    """Create a real (or deliberately faulty) sealed phase_observation verdict in temp FixtureMod root."""
    g = phase_groups[group_key]
    matrix_sha = hashlib.sha256(
        json.dumps(phase_groups, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    ).hexdigest()
    omap = copy.deepcopy(original_map or TH.OWNED[0])
    descriptor = dict(
        schema=1,
        group=group_key,
        matrix_sha256=matrix_sha,
        checks=copy.deepcopy(g['checks']),
        bars=copy.deepcopy(g['bars']),
        clauses=copy.deepcopy(g['clauses']),
        states=['before', 'after'],
        original_map=omap,
        producer=copy.deepcopy(g['producer']),
        regimes=copy.deepcopy(g['regimes']),
        observation=g['observation'],
        support_only=bool(g.get('support_only', False)),
        bar_acceptance=False,
    )
    row = dict(
        look_id='fixture-' + group_key + '-' + verdict.lower() + '-' + hashlib.sha256(
            json.dumps([group_key, verdict, omap, build, mod_list, void], sort_keys=True).encode()
        ).hexdigest()[:8],
        kind='phase_observation',
        phase_only=True,
        bar_acceptance=False,
        starts_fix=False,
        holds_card=False,
        phase_observation=descriptor,
        mod=MOD,
        commit=commit,
        game='FixtureGame',
        scene=scene,
        scene_input='fixture-input-' + group_key,
        loaded_build=build,
        mod_list_hash=mod_list,
        tick_start=15,
        tick_end=15,
        scope=list(g['bars']),
        verdict=verdict,
        void=void,
    )
    if verdict == 'REFUSE':
        row['refusals'] = refusals if refusals is not None else [
            dict(clause=b, observed='original fixture defect observed on ' + b) for b in g['bars']
        ]
        row['passed'] = []
    elif verdict == 'PASS':
        row['refusals'] = []
        row['passed'] = passed if passed is not None else [dict(clause=b) for b in g['bars']]
    if write_ledger:
        sealed = J.seal_verdict(str(root), MOD, row)
        if corrupt_seal:
            sealed = copy.deepcopy(sealed)
            sealed['seal_sha256'] = '0' * 64
        return sealed
    row['sealed'] = False
    return row


class FakePhaseLook:
    """Offline look factory that seals real phase_observation records in temp FixtureMod root."""

    def __init__(self, s, root, mod, sha, game, scene, normalized, folder, *, phase_group=None):
        self.s = s
        self.root = str(root)
        self.mod = mod
        self.commit = sha
        self.game = game
        self.scene = scene
        self.normalized = copy.deepcopy(normalized)
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.phase_group = phase_group
        self.captures = []

    def capture(self, state, raw, files=()):
        self.captures.append((state, copy.deepcopy(raw)))
        self.s.events.append(('capture', state, self.phase_group))
        return {}

    def seal(self):
        self.s.events.append(('judge', self.phase_group))
        plan = getattr(self.s, 'seal_plan', {})
        cfg = copy.deepcopy(plan.get(self.phase_group, plan.get('*', dict(verdict='PASS'))))
        verdict = cfg.pop('verdict', 'PASS')
        phase_groups = self.s.phase_groups
        omap = cfg.pop('original_map', self.normalized['look']['map'])
        if self.phase_group is not None and self.phase_group in phase_groups:
            sealed = _make_phase_seal(self.root, phase_groups, self.phase_group, verdict=verdict, original_map=omap, **cfg)
        else:
            # Legacy whole-family seal (e.g. before phase_group support exists on origin/main)
            bars = self.s.frame_bars
            row = dict(
                look_id='fixture-legacy-' + verdict.lower(),
                kind='live_game',
                mod=self.mod,
                commit=self.commit,
                game=self.game,
                scene=self.scene,
                loaded_build=BUILD,
                mod_list_hash=MOD_LIST,
                tick_start=15,
                tick_end=15,
                scope=list(bars),
                verdict=verdict,
                refusals=[dict(clause=b, observed='fixture refusal') for b in bars] if verdict == 'REFUSE' else [],
                passed=[dict(clause=b) for b in bars] if verdict == 'PASS' else [],
                void=False,
            )
            sealed = J.seal_verdict(self.root, self.mod, row)
        ledger = str(Path(self.root) / 'design/concepts' / self.mod / 'version/judge_looks/verdicts.jsonl')
        return dict(
            observed=sealed,
            reused=False,
            bar_acceptance=False,
            verdict_path=ledger,
            evidence_dir=str(self.folder),
        )

    def before_handoff(self, reason):
        self.s.events.append(('sealed_boundary', reason, self.phase_group))


@contextlib.contextmanager
def join_harness(groups_spec, *, seal_plan=None):
    with tempfile.TemporaryDirectory(prefix='saved-look-join-') as tmp:
        root = Path(tmp)
        source_bytes = b'def run_phase(session, staged):\n    return staged\n'
        producer_rel = 'src/RimMandrake/' + MOD + '/fixture_producer.py'
        (root / producer_rel).parent.mkdir(parents=True, exist_ok=True)
        (root / producer_rel).write_bytes(source_bytes)
        doc, table, words, phase_groups = _make_phase_doc(root, producer_rel, source_bytes, groups_spec=groups_spec)
        s = TH.NativeSession(root)
        s.run_dir = str(root / 'run')
        s.game = 'FixtureGame'
        s.phase_groups = phase_groups
        s.frame_bars = list(doc['scenes']['saved_family_fixture_family']['bars'])
        s.seal_plan = dict(seal_plan or {})
        staged = dict(TH.STAGED, scene='fixture_family', original_map=TH.OWNED[0])

        def commit_json(r, sha, path):
            if path.endswith('judge_look_scenes.json'):
                return copy.deepcopy(doc)
            if path.endswith('test_table.json'):
                return copy.deepcopy(table)
            raise FileNotFoundError(path)

        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(J, 'published_commit', return_value=COMMIT))
            stack.enter_context(patch.object(J, '_commit_json', side_effect=commit_json))
            stack.enter_context(patch.object(J, 'git_show_bytes', return_value=source_bytes))
            stack.enter_context(patch.object(J, '_bar_words', return_value=words))
            stack.enter_context(patch.object(H.SavedFamilyHooks, 'camera_capture', lambda *a, **kw: None))
            hook = H.SavedFamilyHooks(
                s, root, MOD, COMMIT, 'FixtureGame', 'fixture_family', staged,
                root / 'looks', TH.OWNED,
                look_factory=FakePhaseLook,
                stop_check=lambda: '',
                flight_check=lambda session, *a, **kw: session.events.append(('flight_checked',)),
            )
            hook.expected_identity = (BUILD, MOD_LIST)
            yield SimpleNamespace(root=root, session=s, hook=hook, staged=staged, doc=doc, table=table, phase_groups=phase_groups)


class SavedLookJoinTests(unittest.TestCase):
    def test_native_pass_joined_to_relevant_sealed_refusal_does_not_accept_bar(self):
        """ACCEPTANCE TEST: native PASS joined to a relevant sealed refusal does not accept the bar."""
        groups_spec = {
            'fixture.main': dict(checks=['fixture_check'], bars=['fixture_bar'], look=True, explicit=True),
        }
        with join_harness(groups_spec, seal_plan={'fixture.main': dict(verdict='REFUSE'), '*': dict(verdict='REFUSE')}) as h:
            def native_read(session, staged):
                group_fn = getattr(getattr(session, '_saved_family_hook_owner', None), 'group', None)
                ctx = group_fn('fixture.main') if callable(group_fn) else contextlib.nullcontext()
                with ctx:
                    session.run(until=5, limit=5)
                return {'fixture_bar': dict(value='PASS', evidence={'native': 'original_pass'})}

            with patch.object(R, 'family_hooks', return_value=h.hook), \
                 patch.object(R, '_module', return_value=SimpleNamespace(read=native_read)), \
                 patch.object(R, '_scene', return_value=dict(bars=['fixture_bar'])), \
                 patch.object(R, 'deferred_readings', return_value={}), \
                 patch.object(R, 'owner_flight_readings', side_effect=lambda sc, bs, rows: rows):
                out = R.read(h.session, h.staged)

            self.assertNotEqual(out['fixture_bar']['value'], 'PASS',
                                'native PASS joined to a relevant sealed refusal must never accept the bar')
            self.assertEqual(out['fixture_bar']['value'], 'FAIL')
            ev = out['fixture_bar']['evidence']
            self.assertEqual(ev['native'], {'native': 'original_pass'})
            join_info = ev['phase_join']
            self.assertTrue(join_info['refusals'])
            self.assertTrue(Path(join_info['refusals'][0]['verdict_path']).is_file())
            self.assertTrue(join_info['refusals'][0]['look_id'])
            self.assertTrue(join_info['refusals'][0]['seal_sha256'])

        # Unrelated bar in another group stays PASS when only fixture.bad is refused
        two_bars = {
            'fixture.bad': dict(checks=['c_bad'], bars=['bar_bad'], look=True, explicit=True),
            'fixture.good': dict(checks=['c_good'], bars=['bar_good'], look=True, explicit=True),
        }
        with join_harness(two_bars, seal_plan={'fixture.bad': dict(verdict='REFUSE'), 'fixture.good': dict(verdict='PASS')}) as h:
            def native_read_two(session, staged):
                from saved_phase_runtime import phase
                with phase(session, 'fixture.bad'):
                    session.run(until=5, limit=5)
                with phase(session, 'fixture.good'):
                    session.run(until=5, limit=5)
                return {
                    'bar_bad': dict(value='PASS', evidence={'native': 'bad_native_pass'}),
                    'bar_good': dict(value='PASS', evidence={'native': 'good_native_pass'}),
                }

            with patch.object(R, 'family_hooks', return_value=h.hook), \
                 patch.object(R, '_module', return_value=SimpleNamespace(read=native_read_two)), \
                 patch.object(R, '_scene', return_value=dict(bars=['bar_bad', 'bar_good'])), \
                 patch.object(R, 'deferred_readings', return_value={}), \
                 patch.object(R, 'owner_flight_readings', side_effect=lambda sc, bs, rows: rows):
                out = R.read(h.session, h.staged)
            self.assertEqual(out['bar_bad']['value'], 'FAIL')
            self.assertEqual(out['bar_good']['value'], 'PASS')

    def test_complete_native_and_final_exit_phase_seals_accept_and_numeric_skips_look(self):
        """Complete native PASS/CAPTURED + all required groups (including final-exit seal + look=False) -> PASS."""
        groups_spec = {
            'fixture.visual': dict(checks=['check_visual'], bars=['bar_visual'], look=True, explicit=True),
            'fixture.numeric': dict(checks=['check_numeric'], bars=['bar_numeric'], look=False, explicit=True),
        }
        with join_harness(groups_spec, seal_plan={'fixture.visual': dict(verdict='PASS')}) as h:
            def native_read(session, staged):
                from saved_phase_runtime import phase
                with phase(session, 'fixture.numeric'):
                    session.run(until=5, limit=5)
                with phase(session, 'fixture.visual'):
                    session.run(until=5, limit=5)
                # Notice: no explicit teardown after fixture.visual; final seal occurs at group/hook exit!
                return {
                    'bar_numeric': dict(value='PASS', evidence={'native': 'numeric_ok'}),
                    'bar_visual': dict(value='CAPTURED', evidence={'native': 'visual_captured'}),
                }

            with patch.object(R, 'family_hooks', return_value=h.hook), \
                 patch.object(R, '_module', return_value=SimpleNamespace(read=native_read)), \
                 patch.object(R, '_scene', return_value=dict(bars=['bar_numeric', 'bar_visual'])), \
                 patch.object(R, 'deferred_readings', return_value={}), \
                 patch.object(R, 'owner_flight_readings', side_effect=lambda sc, bs, rows: rows):
                out = R.read(h.session, h.staged)

            self.assertEqual(out['bar_numeric']['value'], 'PASS')
            self.assertEqual(out['bar_visual']['value'], 'PASS')
            # Numerical-only group created NO judge launch
            judged_groups = [e[1] for e in h.session.events if e[0] == 'judge']
            self.assertEqual(judged_groups, ['fixture.visual'])
            # Exact ledger and artifact paths retained
            self.assertEqual(out['bar_visual']['evidence']['native'], {'native': 'visual_captured'})
            self.assertTrue(Path(out['bar_visual']['evidence']['phase_join']['seals'][0]['verdict_path']).is_file())
            self.assertTrue(Path(out['bar_visual']['evidence']['phase_join']['seals'][0]['evidence_dir']).is_dir())

    def test_matrix_wrapper_and_nested_group_keep_own_map_scope(self):
        """Non-explicit matrix producer wrappers bind by signature/selector and nested groups keep original-map scope."""
        import types
        mod_name = '_fixture_matrix_producer_mod'
        fake_mod = types.ModuleType(mod_name)

        def run_envelope(session, mode):
            fake_mod.run_arm(session, mode=mode, arm='inner')
            return {'bar_nested': dict(value='PASS', evidence={'native': 'nested_ok'})}

        def run_arm(session, mode, arm):
            session._look('jawa/set_current_map', mapId=2)
            session.run(until=5, limit=5)
            session._look('jawa/set_current_map', mapId=1)

        fake_mod.run_envelope = run_envelope
        fake_mod.run_arm = run_arm
        sys.modules[mod_name] = fake_mod
        try:
            groups_spec = {
                'nested.envelope': dict(
                    checks=['check_nested'], bars=['bar_nested'], look=False, explicit=False,
                    module=mod_name, target='run_envelope', select={'mode': 'alpha'}, session=['session'],
                ),
                'nested.arm': dict(
                    checks=['check_nested'], bars=['bar_nested'], look=True, explicit=False,
                    module=mod_name, target='run_arm', select={'mode': 'alpha', 'arm': 'inner'}, session=['session'],
                ),
            }
            with join_harness(groups_spec, seal_plan={'nested.arm': dict(verdict='PASS')}) as h:
                def native_read(session, staged):
                    return fake_mod.run_envelope(session, mode='alpha')

                with patch.object(R, 'family_hooks', return_value=h.hook), \
                     patch.object(R, '_module', return_value=SimpleNamespace(read=native_read)), \
                     patch.object(R, '_scene', return_value=dict(bars=['bar_nested'])), \
                     patch.object(R, 'deferred_readings', return_value={}), \
                     patch.object(R, 'owner_flight_readings', side_effect=lambda sc, bs, rows: rows):
                    out = R.read(h.session, h.staged)

                # Inner arm ran on map 2; its seal must record map 2 (TH.OWNED[1])!
                self.assertEqual(out['bar_nested']['value'], 'PASS')
                seals = out['bar_nested']['evidence']['phase_join']['seals']
                self.assertEqual(len(seals), 1)
                self.assertEqual(seals[0]['group'], 'nested.arm')
                self.assertEqual(seals[0]['original_map']['mapId'], 2)
                # Wrapper must be restored cleanly after context exit
                self.assertIs(fake_mod.run_envelope, run_envelope)
                self.assertIs(fake_mod.run_arm, run_arm)
        finally:
            sys.modules.pop(mod_name, None)

    def test_partial_missing_stale_unsealed_wrong_map_native_fail_and_support_cannot_pass(self):
        """Missing/dropped, unsealed, stale build/list/commit, wrong-map, void, stopped, native FAIL, and support-only never PASS."""
        # 1) Partial scene: bar requires two groups, only one ran -> UNMEASURED (never PASS)
        two_groups = {
            'fixture.part_a': dict(checks=['c1'], bars=['bar_two'], look=True, explicit=True),
            'fixture.part_b': dict(checks=['c1'], bars=['bar_two'], look=True, explicit=True),
        }
        with join_harness(two_groups, seal_plan={'fixture.part_a': dict(verdict='PASS')}) as h:
            def native_read(session, staged):
                from saved_phase_runtime import phase
                with phase(session, 'fixture.part_a'):
                    session.run(until=5, limit=5)
                return {'bar_two': dict(value='PASS', evidence={'native': 'partial'})}

            with patch.object(R, 'family_hooks', return_value=h.hook), \
                 patch.object(R, '_module', return_value=SimpleNamespace(read=native_read)), \
                 patch.object(R, '_scene', return_value=dict(bars=['bar_two'])), \
                 patch.object(R, 'deferred_readings', return_value={}), \
                 patch.object(R, 'owner_flight_readings', side_effect=lambda sc, bs, rows: rows):
                out = R.read(h.session, h.staged)
            self.assertEqual(out['bar_two']['value'], 'UNMEASURED')
            self.assertIn('fixture.part_b', out['bar_two']['evidence']['phase_join']['missing_groups'])

        # 2) Faulty seal variants: unsealed, corrupted seal, wrong build, wrong mod_list, wrong commit, wrong map, void
        one_group = {'fixture.one': dict(checks=['c1'], bars=['bar_one'], look=True, explicit=True)}
        fault_plans = [
            ('unsealed', dict(verdict='PASS', write_ledger=False)),
            ('corrupt_seal', dict(verdict='PASS', corrupt_seal=True)),
            ('wrong_build', dict(verdict='PASS', build='other-build')),
            ('wrong_list', dict(verdict='PASS', mod_list='other-list')),
            ('wrong_commit', dict(verdict='PASS', commit='c' * 40)),
            ('wrong_map', dict(verdict='PASS', original_map=dict(mapId=99, tile=99, size=[250, 250], biome='Other'))),
            ('void_seal', dict(verdict='PASS', void=True)),
        ]
        for label, plan in fault_plans:
            with self.subTest(fault=label), join_harness(one_group, seal_plan={'fixture.one': plan}) as h:
                def native_read(session, staged):
                    from saved_phase_runtime import phase
                    with phase(session, 'fixture.one'):
                        session.run(until=5, limit=5)
                    return {'bar_one': dict(value='PASS', evidence={'native': 'ok'})}

                with patch.object(R, 'family_hooks', return_value=h.hook), \
                     patch.object(R, '_module', return_value=SimpleNamespace(read=native_read)), \
                     patch.object(R, '_scene', return_value=dict(bars=['bar_one'])), \
                     patch.object(R, 'deferred_readings', return_value={}), \
                     patch.object(R, 'owner_flight_readings', side_effect=lambda sc, bs, rows: rows):
                    out = R.read(h.session, h.staged)
                self.assertEqual(out['bar_one']['value'], 'UNMEASURED', label + ' must not accept bar')

        # 3) Native FAIL dominates even when phase seal is PASS; native UNMEASURED dominates even when phase seal is PASS
        for native_val, expected_val in [('FAIL', 'FAIL'), ('UNMEASURED', 'UNMEASURED')]:
            with self.subTest(native=native_val), join_harness(one_group, seal_plan={'fixture.one': dict(verdict='PASS')}) as h:
                def native_read(session, staged):
                    from saved_phase_runtime import phase
                    with phase(session, 'fixture.one'):
                        session.run(until=5, limit=5)
                    return {'bar_one': dict(value=native_val, evidence={'native': native_val})}

                with patch.object(R, 'family_hooks', return_value=h.hook), \
                     patch.object(R, '_module', return_value=SimpleNamespace(read=native_read)), \
                     patch.object(R, '_scene', return_value=dict(bars=['bar_one'])), \
                     patch.object(R, 'deferred_readings', return_value={}), \
                     patch.object(R, 'owner_flight_readings', side_effect=lambda sc, bs, rows: rows):
                    out = R.read(h.session, h.staged)
                self.assertEqual(out['bar_one']['value'], expected_val)

        # 4) Support-only group (e.g. stall.smother_claim in runway_ecology) NEVER accepts a bar
        support_groups = {
            'fixture.real': dict(checks=['c_real'], bars=['bar_real'], look=True, explicit=True),
            'fixture.support': dict(checks=['c_foreign'], bars=['bar_support'], look=True, explicit=True, support_only=True),
        }
        with join_harness(support_groups, seal_plan={'fixture.real': dict(verdict='PASS'), 'fixture.support': dict(verdict='PASS')}) as h:
            def native_read(session, staged):
                from saved_phase_runtime import phase
                with phase(session, 'fixture.real'):
                    session.run(until=5, limit=5)
                with phase(session, 'fixture.support'):
                    session.run(until=5, limit=5)
                return {
                    'bar_real': dict(value='PASS', evidence={'native': 'ok'}),
                    'bar_support': dict(value='PASS', evidence={'native': 'support_only'}),
                }

            with patch.object(R, 'family_hooks', return_value=h.hook), \
                 patch.object(R, '_module', return_value=SimpleNamespace(read=native_read)), \
                 patch.object(R, '_scene', return_value=dict(bars=['bar_real', 'bar_support'])), \
                 patch.object(R, 'deferred_readings', return_value={}), \
                 patch.object(R, 'owner_flight_readings', side_effect=lambda sc, bs, rows: rows):
                out = R.read(h.session, h.staged)
            self.assertEqual(out['bar_real']['value'], 'PASS')
            self.assertEqual(out['bar_support']['value'], 'UNMEASURED')
            self.assertTrue(out['bar_support']['evidence']['phase_join']['support_only'])

        # 5) Owner-flight bars stay UNMEASURED even when hooks record seals
        with join_harness(one_group, seal_plan={'fixture.one': dict(verdict='PASS')}) as h:
            def native_read(session, staged):
                from saved_phase_runtime import phase
                with phase(session, 'fixture.one'):
                    session.run(until=5, limit=5)
                return {
                    'bar_one': dict(value='PASS', evidence={'native': 'ok'}),
                    'bloom': dict(value='PASS', evidence={'grounded': 'ok'}),
                }

            with patch.object(R, 'family_hooks', return_value=h.hook), \
                 patch.object(R, '_module', return_value=SimpleNamespace(read=native_read)), \
                 patch.object(R, '_scene', return_value=dict(bars=['bar_one', 'bloom'])), \
                 patch.object(R, 'deferred_readings', return_value={}):
                out = R.read(h.session, h.staged)
            self.assertEqual(out['bloom']['value'], 'UNMEASURED')

    def test_loaded_floors_project_independently_without_hiding_behind_colony_walk(self):
        """Typed payload/runtime/visual/recovery floors stay independent of an unrelated colony-walk PASS."""
        observations = {
            k: dict(outcome='PASS', faults=[], original=k)
            for k in ('native_cast', 'cuts', 'settings', 'hatch', 'acoustic', 'persistence', 'runtime', 'visual', 'recovery', 'payload')
        }
        payload = dict(value='PASS', evidence=dict(observations=observations))
        walk = dict(value='PASS', evidence=dict(original='actual forty-worker walk'))

        # Runtime UNMEASURED or FAIL must prevent colony_walk from reading PASS
        observations['runtime']['outcome'] = 'UNMEASURED'
        rows = R.loaded_readings(payload, walk)
        self.assertEqual(rows['colony_walk']['value'], 'UNMEASURED')
        self.assertEqual(rows['gale_turbines']['value'], 'PASS')  # unaffected walk bar stays PASS

        observations['runtime']['outcome'] = 'PASS'
        observations['runtime']['faults'] = ['idle mean tick regression']
        rows = R.loaded_readings(payload, walk)
        self.assertEqual(rows['colony_walk']['value'], 'FAIL')
        observations['runtime']['faults'] = []

        # Recovery FAIL affects cuts without failing native_cast
        observations['recovery']['faults'] = ['state did not restore']
        rows = R.loaded_readings(payload, walk)
        self.assertEqual(rows['cuts']['value'], 'FAIL')
        self.assertEqual(rows['native_cast']['value'], 'PASS')
        observations['recovery']['faults'] = []

        # Payload UNMEASURED affects cuts and native_cast without hiding behind colony_walk
        observations['payload']['outcome'] = 'UNMEASURED'
        rows = R.loaded_readings(payload, walk)
        self.assertEqual(rows['cuts']['value'], 'UNMEASURED')
        self.assertEqual(rows['native_cast']['value'], 'UNMEASURED')
        self.assertEqual(rows['colony_walk']['value'], 'PASS')
        observations['payload']['outcome'] = 'PASS'

        # Visual floor stays explicitly typed in loaded_payload floor projections (missing stays UNMEASURED)
        observations['visual']['outcome'] = 'UNMEASURED'
        rows = R.loaded_readings(payload, walk)
        self.assertEqual(rows['colony_walk']['evidence']['floors']['floor_visual']['value'], 'UNMEASURED')
        self.assertEqual(rows['colony_walk']['evidence']['floors']['floor_runtime']['value'], 'PASS')


def t_refusal_blocks_native_pass():
    SavedLookJoinTests().test_native_pass_joined_to_relevant_sealed_refusal_does_not_accept_bar()


def t_complete_phase_join_and_final_exit_capture():
    t = SavedLookJoinTests()
    t.test_complete_native_and_final_exit_phase_seals_accept_and_numeric_skips_look()
    t.test_matrix_wrapper_and_nested_group_keep_own_map_scope()


def t_incomplete_stale_unsealed_wrong_map_cannot_pass():
    SavedLookJoinTests().test_partial_missing_stale_unsealed_wrong_map_native_fail_and_support_cannot_pass()


def t_typed_loaded_floors_independent():
    SavedLookJoinTests().test_loaded_floors_project_independently_without_hiding_behind_colony_walk()


def main():
    cases = len(unittest.defaultTestLoader.getTestCaseNames(SavedLookJoinTests))
    try:
        for test in (
            t_refusal_blocks_native_pass,
            t_complete_phase_join_and_final_exit_capture,
            t_incomplete_stale_unsealed_wrong_map_cannot_pass,
            t_typed_loaded_floors_independent,
        ):
            test()
    except BaseException:
        import traceback
        traceback.print_exc()
        print('saved look join worst=1 faults; limit=0; cases=' + str(cases))
        return 1
    print('saved look join worst=0 faults; limit=0; cases=' + str(cases))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
