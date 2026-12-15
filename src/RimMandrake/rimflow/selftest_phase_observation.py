"""Temporary FixtureMod phase protocols; no real mod PASS, game or model."""
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import judge_beside as J
import overmeasure as O


class Phase(unittest.TestCase):
    def setup_case(self, root):
        import phase_observation as P
        mod = 'PhaseFixtureMod'
        source = b'def run(session, original):\n return original\n'
        producer = dict(
            file='src/RimMandrake/' + mod + '/producer.py',
            target='run',
            sha256=hashlib.sha256(source).hexdigest(),
        )
        group = dict(
            checks=['fixture_check'],
            bars=['fixture_bar'],
            clauses={'fixture_bar': ['The original plant visibly opens.']},
            states=['before', 'after'],
            maps='primary',
            producer=producer,
            regimes=['active', 'off'],
            support_only=False,
            observation='Inspect the original plant before and after this actual declared regime; other phases are not claimed.',
        )
        support_group = dict(
            checks=['foreign_check'],
            bars=['foreign_bar'],
            clauses={'foreign_bar': ['The original smother blanket holds.']},
            states=['before', 'after'],
            maps='stall',
            producer=producer,
            regimes=['default'],
            support_only=True,
            observation='Support-only observation of cross-family smother claim; never accepts a bar.',
        )
        groups = {'plant.active': group, 'stall.smother': support_group}
        frame = dict(
            bars=['fixture_bar'],
            saved_family=dict(checks=['fixture_check'], phase_groups=groups, range_scene='fixture_range'),
        )
        contract = dict(
            bars=['fixture_bar'],
            captures={'original': [1, 1, 4, 4]},
            state_reads=['map', 'original'],
            states={'before': dict(captures=['original'], state_reads=['map', 'original'])},
            phase_observation=dict(
                schema=1,
                group='plant.active',
                matrix_sha256=P.digest(groups),
                current_state='after',
                original_map=dict(mapId=3, tile=7, size=[250, 250], biome='FixtureBiome'),
            ),
        )
        table = dict(
            mod=mod,
            version='0.1.0',
            tests={
                'fixture_check': dict(file='src/RimMandrake/' + mod + '/saved_range.py', entry='read', range_scene='fixture_range'),
                'foreign_check': dict(file='src/RimMandrake/' + mod + '/saved_range.py', entry='read', range_scene='other_range'),
            },
            bars=[
                dict(id='fixture_bar', source='record', decides=['fixture_check']),
                dict(id='foreign_bar', source='record', decides=['foreign_check']),
            ],
        )
        docs = {
            'design/concepts/' + mod + '/version/judge_look_scenes.json': dict(scenes={'saved_family_fixture_range': frame}),
            'design/concepts/' + mod + '/version/test_table.json': table,
        }
        return P, mod, source, producer, group, groups, frame, contract, table, docs

    def test_scope_is_committed_literal_and_source_hashed(self):
        with tempfile.TemporaryDirectory() as tmp:
            P, mod, source, producer, g, groups, frame, c, t, docs = self.setup_case(Path(tmp))
            bar_words = {
                'fixture_bar': 'The original plant visibly opens. It closes again.',
                'foreign_bar': 'The original smother blanket holds. Full bar text.',
            }
            with patch.object(J, '_commit_json', side_effect=lambda r, s, p: copy.deepcopy(docs[p])), \
                 patch.object(J, 'git_show_bytes', return_value=source), \
                 patch.object(J, '_bar_words', side_effect=lambda r, m, s, tb, bs: {b: bar_words[b] for b in bs}):
                result = P.contract(str(tmp), mod, 'a' * 40, 'saved_family_fixture_range', c)
                self.assertEqual(result['group'], 'plant.active')
                self.assertFalse(result['bar_acceptance'])
                self.assertFalse(result['support_only'])
                self.assertIn('phase only', P.criteria(result)['fixture_bar'].lower())

                # Support-only cross-family group validates honestly without remapping its check
                sup_c = copy.deepcopy(c)
                sup_c['bars'] = ['foreign_bar']
                sup_c['phase_observation']['group'] = 'stall.smother'
                sup_result = P.contract(str(tmp), mod, 'a' * 40, 'saved_family_fixture_range', sup_c)
                self.assertTrue(sup_result['support_only'])
                self.assertFalse(sup_result['bar_acceptance'])
                self.assertEqual(sup_result['checks'], ['foreign_check'])

                for fault in (
                    'matrix', 'group', 'state', 'scope', 'source', 'clause', 'check',
                    'map', 'target_missing', 'target_class', 'non_support_bar', 'non_support_range_scene',
                ):
                    bad = copy.deepcopy(c)
                    bad_source = source
                    if fault == 'matrix':
                        bad['phase_observation']['matrix_sha256'] = 'bad'
                    elif fault == 'group':
                        bad['phase_observation']['group'] = 'unknown'
                    elif fault == 'state':
                        bad['states'] = {}
                    elif fault == 'scope':
                        bad['bars'] = ['foreign']
                    elif fault == 'source':
                        docs['design/concepts/' + mod + '/version/judge_look_scenes.json']['scenes']['saved_family_fixture_range']['saved_family']['phase_groups']['plant.active']['producer']['sha256'] = 'bad'
                    elif fault == 'clause':
                        docs['design/concepts/' + mod + '/version/judge_look_scenes.json']['scenes']['saved_family_fixture_range']['saved_family']['phase_groups']['plant.active']['clauses'] = {'fixture_bar': ['Invented weaker bar.']}
                    elif fault == 'map':
                        bad['phase_observation']['original_map']['biome'] = ''
                    elif fault == 'target_missing':
                        pg = docs['design/concepts/' + mod + '/version/judge_look_scenes.json']['scenes']['saved_family_fixture_range']['saved_family']['phase_groups']
                        pg['plant.active']['producer']['target'] = 'missing_fn'
                        bad['phase_observation']['matrix_sha256'] = P.digest(pg)
                    elif fault == 'target_class':
                        bad_source = b'class Box:\n pass\n'
                        pg = docs['design/concepts/' + mod + '/version/judge_look_scenes.json']['scenes']['saved_family_fixture_range']['saved_family']['phase_groups']
                        pg['plant.active']['producer']['target'] = 'Box'
                        pg['plant.active']['producer']['sha256'] = hashlib.sha256(bad_source).hexdigest()
                        bad['phase_observation']['matrix_sha256'] = P.digest(pg)
                    elif fault == 'non_support_bar':
                        pg = docs['design/concepts/' + mod + '/version/judge_look_scenes.json']['scenes']['saved_family_fixture_range']['saved_family']['phase_groups']
                        pg['stall.smother']['support_only'] = False
                        bad['bars'] = ['foreign_bar']
                        bad['phase_observation']['group'] = 'stall.smother'
                        bad['phase_observation']['matrix_sha256'] = P.digest(pg)
                    elif fault == 'non_support_range_scene':
                        docs['design/concepts/' + mod + '/version/test_table.json']['tests']['fixture_check']['range_scene'] = 'other_range'
                    else:
                        docs['design/concepts/' + mod + '/version/test_table.json']['tests'].clear()
                    with patch.object(J, 'git_show_bytes', return_value=bad_source):
                        with self.assertRaises((ValueError, J.Refused, J.CouldNotLook), msg=fault):
                            P.contract(str(tmp), mod, 'a' * 40, 'saved_family_fixture_range', bad)
                    docs['design/concepts/' + mod + '/version/judge_look_scenes.json']['scenes']['saved_family_fixture_range'] = copy.deepcopy(frame)
                    docs['design/concepts/' + mod + '/version/test_table.json'] = copy.deepcopy(t)

    def test_phase_pass_cannot_count_as_bar_card_or_overmeasure(self):
        record = dict(
            verdict='PASS',
            phase_only=True,
            bar_acceptance=False,
            kind='phase_observation',
            sealed=True,
            scope=['fixture_bar'],
            loaded_build='build',
            mod_list_hash='list',
            commit='a' * 40,
        )
        self.assertFalse(J.picture_look_valid(record, 'build', 'list'))
        self.assertFalse(J.card_looks_complete(['fixture_bar'], [record], 'a' * 40, kind=None, current_build='build', mod_list_hash='list')[0])
        prior = {}
        O._apply_verdict_to_prior(prior, record)
        self.assertEqual(prior, {})

    def test_run_look_seals_phase_observation_nonaccepting_without_fix_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            P, mod, source, producer, g, groups, frame, c, t, docs = self.setup_case(root)
            bar_words = {'fixture_bar': 'The original plant visibly opens. It closes again.'}
            (root / 'design/concepts' / mod / 'version').mkdir(parents=True, exist_ok=True)
            img = root / 'orig.png'
            from PIL import Image
            Image.new('RGB', (8, 8), (20, 40, 60)).save(img)

            class FakeBridge:
                def read_tick(self):
                    return 42

                def scene_fingerprint(self):
                    return 'fp-42'

                def loaded_build(self):
                    return 'build-1'

                def look_input_context(self):
                    return dict(schema=1, scene='saved_family_fixture_range', tick=42)

                def capture(self, name):
                    return dict(path=str(img))

                def read_state(self, name):
                    return dict(name=name, tick=42)

                def pause(self):
                    pass

            class FakeLock:
                def holder(self, game):
                    return 'builder-1'

                def acquire_for_look(self, game, look_id):
                    pass

                def restore_builder(self, game, prev, look_id):
                    pass

            seen_packets = []
            exchange_calls = []

            def fake_runner(packet, launch, attempt, retry_errors=None):
                import refusal_contract as RCON
                seen_packets.append(copy.deepcopy(packet))
                # Return a concrete schema-valid refusal to verify starts_fix and holds_card stay False!
                return dict(
                    verdict_obj=dict(
                        item=mod,
                        family='live_game',
                        sha='a' * 40,
                        verdict='REFUSE',
                        refusals=[dict(
                            clause='fixture_bar',
                            criterion_hash=RCON.criterion_hash(packet['bars']['fixture_bar']),
                            key=dict(line_item='fixture_bar', target_id='plant_1', fault_class='missing_open'),
                            evidence=['orig.png'],
                            observed='The original plant remained closed in the after capture at orig.png',
                            would_pass='The original plant visibly opens between before and after captures',
                            smallest_fix=dict(what='open the original plant graphic in the active regime', attainable='yes', cost='edit'),
                            criterion_verdict='sound',
                            criterion_why='the phase clause matches the locked bar wording',
                            new_since=None,
                        )],
                        passed=[],
                        could_not_look=[],
                        bar_flawed=[],
                        to_his_eye=[],
                    ),
                    usage=dict(input_tokens=10, output_tokens=5, cache_creation_input_tokens=0, cache_read_input_tokens=0),
                )

            room = root / 'room'
            room.mkdir()
            (room / 'orig.png').write_bytes(img.read_bytes())
            with patch.object(J, '_commit_json', side_effect=lambda r, s, p: copy.deepcopy(docs[p])), \
                 patch.object(J, 'git_show_bytes', return_value=source), \
                 patch.object(J, '_bar_words', return_value=bar_words), \
                 patch.object(J, 'gather_live_evidence', return_value=dict(
                     tick_start=42, scene_fp_start='fp-42',
                     captures=[dict(name='original', path=str(room / 'orig.png'), sha256=J.sha256_file(str(room / 'orig.png')))],
                     state_reads=[dict(name='map', data={'tick': 42})],
                 )), \
                 patch.object(J, 'build_room', return_value=dict(files=['orig.png'], room=str(room))), \
                 patch.object(J, 'eye_context', return_value={}), \
                 patch.object(J, 'bound_packet', side_effect=lambda pkt, mod=None, **_: pkt):
                descriptor = P.contract(str(root), mod, 'a' * 40, 'saved_family_fixture_range', c)
                criteria = P.criteria(descriptor)
                role = root / 'role.md'
                role.write_text('judge role\n')
                sealed = J.run_look(
                    str(root),
                    req=dict(mod=mod, kind='live_game', sha='a' * 40, game='FixtureGame', scene='saved_family_fixture_range'),
                    room=str(room),
                    computed_scope=['fixture_bar'],
                    role_file=str(role),
                    bars=criteria,
                    judge_runner=fake_runner,
                    test_table=t,
                    calibration_status='CALIBRATED',
                    bridge=FakeBridge(),
                    game_lock=FakeLock(),
                    scene_contract=c,
                    deployed_build='build-1',
                    mod_list_hash='list-1',
                    scene_input='input-sha-1',
                    on_exchange=lambda rec: exchange_calls.append(rec),
                )
            self.assertEqual(sealed['kind'], 'phase_observation')
            self.assertTrue(sealed['phase_only'])
            self.assertFalse(sealed['bar_acceptance'])
            self.assertFalse(sealed['starts_fix'])
            self.assertFalse(sealed['holds_card'])
            self.assertEqual(sealed['phase_observation'], descriptor)
            self.assertEqual(exchange_calls, [], 'phase observation refusal must not start a full-bar fix cycle')
            self.assertTrue(seen_packets and seen_packets[0].get('phase_only') is True and seen_packets[0].get('bar_acceptance') is False)
            self.assertFalse(J.picture_look_valid(sealed, 'build-1', 'list-1'))

            # run_look must refuse tampered/non-committed phase criteria or wrong scope
            with patch.object(J, '_commit_json', side_effect=lambda r, s, p: copy.deepcopy(docs[p])), \
                 patch.object(J, 'git_show_bytes', return_value=source), \
                 patch.object(J, '_bar_words', return_value=bar_words):
                with self.assertRaises(J.Refused):
                    J.run_look(
                        str(root),
                        req=dict(mod=mod, kind='live_game', sha='a' * 40, game='FixtureGame', scene='saved_family_fixture_range'),
                        room=str(room),
                        computed_scope=['fixture_bar'],
                        role_file=str(role),
                        bars={'fixture_bar': 'Invented custom criteria'},
                        judge_runner=fake_runner,
                        test_table=t,
                        calibration_status='CALIBRATED',
                        bridge=FakeBridge(),
                        game_lock=FakeLock(),
                        scene_contract=c,
                        deployed_build='build-1',
                        mod_list_hash='list-1',
                        scene_input='input-sha-1',
                    )

            # Room-rebuild after COULD NOT LOOK must retain phase_only/bar_acceptance/phase_observation,
            # and a run_look-sealed PASS phase observation still never counts as bar/card/repaired/overmeasure acceptance.
            rebuilt_packets = []

            def repair_then_pass_runner(packet, launch, attempt, retry_errors=None):
                rebuilt_packets.append(copy.deepcopy(packet))
                if len(rebuilt_packets) == 1:
                    return dict(
                        verdict_obj=dict(
                            item=mod,
                            family='live_game',
                            sha='a' * 40,
                            verdict='COULD NOT LOOK',
                            refusals=[],
                            passed=[],
                            could_not_look=[dict(
                                clause='fixture_bar',
                                missing=['src/RimMandrake/' + mod + '/producer.py'],
                                why='missing producer file in room',
                            )],
                            bar_flawed=[],
                            to_his_eye=[],
                        ),
                        usage=dict(input_tokens=10, output_tokens=5, cache_creation_input_tokens=0, cache_read_input_tokens=0),
                    )
                return dict(
                    verdict_obj=dict(
                        item=mod,
                        family='live_game',
                        sha='a' * 40,
                        verdict='PASS',
                        refusals=[],
                        passed=[dict(clause='fixture_bar', evidence=['orig.png'])],
                        could_not_look=[],
                        bar_flawed=[],
                        to_his_eye=[],
                    ),
                    usage=dict(input_tokens=10, output_tokens=5, cache_creation_input_tokens=0, cache_read_input_tokens=0),
                )

            with patch.object(J, '_commit_json', side_effect=lambda r, s, p: copy.deepcopy(docs[p])), \
                 patch.object(J, 'git_show_bytes', return_value=source), \
                 patch.object(J, '_bar_words', return_value=bar_words), \
                 patch.object(J, 'gather_live_evidence', return_value=dict(
                     tick_start=42, scene_fp_start='fp-42',
                     captures=[dict(name='original', path=str(room / 'orig.png'), sha256=J.sha256_file(str(room / 'orig.png')))],
                     state_reads=[dict(name='map', data={'tick': 42})],
                 )), \
                 patch.object(J, 'build_room', return_value=dict(files=['orig.png'], room=str(room))), \
                 patch.object(J, 'repair_room', return_value=dict(added=['producer.py'], skipped=[])), \
                 patch.object(J, 'eye_context', return_value={}), \
                 patch.object(J, 'bound_packet', side_effect=lambda pkt, mod=None, **_: pkt):
                sealed_pass = J.run_look(
                    str(root),
                    req=dict(mod=mod, kind='live_game', sha='a' * 40, game='FixtureGame', scene='saved_family_fixture_range'),
                    room=str(room),
                    computed_scope=['fixture_bar'],
                    role_file=str(role),
                    bars=criteria,
                    judge_runner=repair_then_pass_runner,
                    test_table=t,
                    calibration_status='CALIBRATED',
                    bridge=FakeBridge(),
                    game_lock=FakeLock(),
                    scene_contract=c,
                    deployed_build='build-1',
                    mod_list_hash='list-1',
                    scene_input='input-sha-2',
                )
            self.assertEqual(len(rebuilt_packets), 2)
            self.assertTrue(rebuilt_packets[1].get('phase_only') is True)
            self.assertTrue(rebuilt_packets[1].get('bar_acceptance') is False)
            self.assertEqual(rebuilt_packets[1].get('phase_observation'), descriptor)
            self.assertEqual(sealed_pass['verdict'], 'PASS')
            self.assertEqual(sealed_pass['kind'], 'phase_observation')
            self.assertTrue(sealed_pass['phase_only'])
            self.assertFalse(sealed_pass['bar_acceptance'])
            self.assertFalse(sealed_pass['starts_fix'])
            self.assertFalse(sealed_pass['holds_card'])
            self.assertFalse(J.picture_look_valid(sealed_pass, 'build-1', 'list-1'))
            self.assertFalse(J.card_looks_complete(['fixture_bar'], [sealed_pass], 'a' * 40, kind=None, current_build='build-1', mod_list_hash='list-1')[0])
            self.assertFalse(J.repaired_check_row_counts({'check': 'fixture_bar', 'builder_repaired': True}, [dict(sealed_pass, both_readings_shown=True)])[0])
            prior = {}
            O._apply_verdict_to_prior(prior, sealed_pass)
            self.assertEqual(prior, {})

    def test_reuse_preserves_original_seal_and_refusal_blocks_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            P, mod, source, producer, g, groups, frame, c, t, docs = self.setup_case(Path(tmp))
            bar_words = {'fixture_bar': 'The original plant visibly opens. It closes again.'}
            descriptor = dict(
                group='plant.active',
                matrix_sha256='matrix',
                checks=['fixture_check'],
                bars=['fixture_bar'],
                clauses={'fixture_bar': ['literal']},
                states=['before', 'after'],
                original_map=dict(mapId=3, tile=7, size=[250, 250], biome='FixtureBiome'),
                support_only=False,
                bar_acceptance=False,
            )
            record = J.seal_verdict(
                tmp, mod,
                dict(
                    kind='phase_observation',
                    phase_only=True,
                    bar_acceptance=False,
                    phase_observation=descriptor,
                    look_id='fixture-pass',
                    scene='saved_family_fixture_range',
                    scene_input='context-A',
                    scope=['fixture_bar'],
                    verdict='PASS',
                    loaded_build='build',
                    mod_list_hash='list',
                    commit='a' * 40,
                ),
            )
            self.assertEqual(P.reuse(tmp, mod, descriptor, 'saved_family_fixture_range', 'context-A', 'build', 'list'), record)
            for field, value in [('stamp', 'context-B'), ('build', 'changed'), ('list', 'changed')]:
                args = ['context-A', 'build', 'list']
                args[{'stamp': 0, 'build': 1, 'list': 2}[field]] = value
                self.assertIsNone(P.reuse(tmp, mod, descriptor, 'saved_family_fixture_range', *args))

            # Different scene, group, original_map, or scope must never reuse
            self.assertIsNone(P.reuse(tmp, mod, descriptor, 'other_scene', 'context-A', 'build', 'list'))
            other_group = dict(descriptor, group='other.group')
            self.assertIsNone(P.reuse(tmp, mod, other_group, 'saved_family_fixture_range', 'context-A', 'build', 'list'))
            other_map = dict(descriptor, original_map=dict(mapId=9, tile=7, size=[250, 250], biome='FixtureBiome'))
            self.assertIsNone(P.reuse(tmp, mod, other_map, 'saved_family_fixture_range', 'context-A', 'build', 'list'))
            other_scope = dict(descriptor, bars=['fixture_bar', 'extra_bar'])
            self.assertIsNone(P.reuse(tmp, mod, other_scope, 'saved_family_fixture_range', 'context-A', 'build', 'list'))

            # Voided or tampered seals must never be reused
            void_record = J.seal_verdict(
                tmp, mod,
                dict(record, look_id='fixture-void', scene_input='context-void', void=True),
            )
            self.assertIsNone(P.reuse(tmp, mod, descriptor, 'saved_family_fixture_range', 'context-void', 'build', 'list'))
            ledger = Path(tmp) / 'design/concepts' / mod / 'version/judge_looks/verdicts.jsonl'
            tampered = dict(record, look_id='fixture-tampered', scene_input='context-tampered', seal_sha256='0' * 64)
            with ledger.open('a', encoding='utf-8') as fh:
                fh.write(json.dumps(tampered) + '\n')
            self.assertIsNone(P.reuse(tmp, mod, descriptor, 'saved_family_fixture_range', 'context-tampered', 'build', 'list'))
            self.assertEqual(void_record['void'], True)

            J.seal_verdict(tmp, mod, dict(record, look_id='fixture-refusal', verdict='REFUSE', refusals=[{'clause': 'fixture_bar'}]))
            self.assertIsNone(P.reuse(tmp, mod, descriptor, 'saved_family_fixture_range', 'context-A', 'build', 'list'))

            # reusable_live_look reuses a matching phase observation, while whole-bar reuse never accepts a phase seal
            import look_input_identity as LI

            class ContextBridge:
                def look_input_context(self):
                    return dict(schema=1, scene='saved_family_fixture_range', tick=42)

            with patch.object(J, '_commit_json', side_effect=lambda r, s, p: copy.deepcopy(docs[p])), \
                 patch.object(J, 'git_show_bytes', return_value=source), \
                 patch.object(J, '_bar_words', side_effect=lambda r, m, s, tb, bs: {b: bar_words[b] for b in bs}):
                full_desc = P.contract(tmp, mod, 'a' * 40, 'saved_family_fixture_range', c)
                stamp = LI.identity('saved_family_fixture_range', c, ContextBridge().look_input_context(), criteria=P.criteria(full_desc))
                sealed_via_ctx = J.seal_verdict(
                    tmp, mod,
                    dict(
                        kind='phase_observation',
                        phase_only=True,
                        bar_acceptance=False,
                        phase_observation=full_desc,
                        look_id='fixture-reuse-via-j',
                        scene='saved_family_fixture_range',
                        scene_input=stamp,
                        scope=['fixture_bar'],
                        passed=[dict(clause='fixture_bar')],
                        verdict='PASS',
                        loaded_build='build',
                        mod_list_hash='list',
                        commit='a' * 40,
                    ),
                )
                reused = J.reusable_live_look(
                    tmp, mod, 'a' * 40,
                    scene='saved_family_fixture_range',
                    bridge=ContextBridge(),
                    scene_contract=c,
                    current_build='build',
                    mod_list_hash='list',
                )
                self.assertEqual(reused, sealed_via_ctx)
                whole_bar_contract = copy.deepcopy(c)
                whole_bar_contract.pop('phase_observation')
                whole_bar_reused = J.reusable_live_look(
                    tmp, mod, 'a' * 40,
                    scene='saved_family_fixture_range',
                    bridge=ContextBridge(),
                    scene_contract=whole_bar_contract,
                    current_build='build',
                    mod_list_hash='list',
                )
                self.assertIsNone(whole_bar_reused)


def t_committed_phase_scope():
    Phase().test_scope_is_committed_literal_and_source_hashed()


def t_canonical_nonacceptance():
    t = Phase()
    t.test_phase_pass_cannot_count_as_bar_card_or_overmeasure()
    t.test_run_look_seals_phase_observation_nonaccepting_without_fix_cycle()


def t_matching_official_reuse():
    Phase().test_reuse_preserves_original_seal_and_refusal_blocks_it()


def main():
    try:
        for test in (t_committed_phase_scope, t_canonical_nonacceptance, t_matching_official_reuse):
            test()
    except BaseException:
        import traceback
        traceback.print_exc()
        print('phase observations worst=1 protocol faults limit=0 cases=4')
        return 1
    print('phase observations worst=0 protocol faults limit=0 cases=4')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
