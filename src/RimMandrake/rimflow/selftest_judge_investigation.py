#!/usr/bin/env python3
"""Offline promises of design/specs/2026-12-15-judge-investigation/boundary.md.

Danger: a judge confined to builder-selected evidence cannot test a contrary hypothesis; widening access must
not expose builder reasoning or let a judge change the scene. Real run_look, fake judge/game, isolated stores.
"""
import json
import os
from pathlib import Path
import shutil
import tempfile

from selftest_report_cards import (JB, MOD, _TMP, _make_mod_repo, _pass_of, FakeBridge, FakeGameLock,
                                   _write_transcript, _tool_entry)


class Game(FakeBridge):
    def __init__(self, folder):
        super().__init__()
        self.folder = Path(folder)
        self.calls = []

    def call(self, tool, **args):
        self.calls.append((tool, args))
        if args.get('defName') == 'large':
            return {'value': 'x' * (2 * JB.PACKET_MAX_CHARS)}
        if args.get('defName') == 'absent':
            raise JB.CouldNotLook('the requested thing is absent')
        return {'success': True, 'things': [{'id': 'lamp1', 'lit': False}]}

    def read_state(self, name):
        if name == 'map':
            return {'map_id': 'fixture-map-17'}
        return super().read_state(name)

    def take_capture(self, name, rect=None):
        self.calls.append(('capture', rect or name))
        path = self.folder / (name + '.png')
        path.write_bytes(b'exact game pixels')
        return {'path': str(path)}

    def scene_telemetry(self):
        return {'match': 'scene', 'builder_reasoning': 'BUILDER_SECRET',
                'record': {'scene': 'fixture', 'reading': {'verdict': 'NO TEST FAULT SEEN'},
                           'builder_reasoning': 'BUILDER_SECRET'}}


def run_case(answers, *, kind='live_game', on_sealed=None):
    root, sha, table = _make_mod_repo()
    room = tempfile.mkdtemp(dir=_TMP)
    evidence = tempfile.mkdtemp(dir=_TMP)
    game, lock = Game(evidence), FakeGameLock()
    calls = []

    def ask(packet, launch, attempt, retry_errors):
        calls.append(json.loads(json.dumps(packet)))
        assert lock.holder('ArchBig').startswith('LOOK-') if kind == 'live_game' else True
        answer = answers(len(calls), packet, game, room)
        answer, extra = answer if isinstance(answer, tuple) else (answer, {})
        return dict({'verdict_obj': answer, 'session_id': 'judge-%d' % len(calls),
                     'usage': {'input_tokens': 100, 'output_tokens': 20}}, **extra)

    result = JB.run_look(root, {'mod': MOD, 'kind': kind, 'sha': sha, 'game': 'ArchBig'}, room, ['B1'],
                         'judge.md', {'B1': 'works'}, ask, test_table=table,
                         bridge=game, game_lock=lock, scene_contract={'captures': {}, 'state_reads': []},
                         deployed_build='b1', evidence_roots=[evidence], launch_model='opus', on_sealed=on_sealed)
    assert lock.holder('ArchBig') == 'builder-1'
    return root, room, game, calls, result


def request(op, **kw):
    return {'op': op, 'hypothesis': 'the unselected lamp is dark', **kw}


def t_judge_chooses_evidence():
    wanted = [request('read', tool='jawa/thing_read', args={'rect': '9,9,2,2', 'members': 'Lit'}),
              request('capture', rect=[9, 9, 2, 2]), request('state', name='map'), request('telemetry'),
              request('read', tool='jawa/list_things', args={'defName': 'absent'})]

    def answer(n, packet, game, room):
        if n == 1:
            return {'investigate': wanted}
        rows = packet['evidence']['investigation']
        assert [r['request'] for r in rows[:5]] == wanted
        assert rows[0]['data']['things'][0]['lit'] is False
        assert rows[2]['data'] == {'map_id': 'fixture-map-17'}
        assert rows[4]['error'] == 'the requested thing is absent'
        assert all(r['build'] == 'b1' and r['tick'] == 100 and r['game'] == 'ArchBig'
                   and r['judge_session'] == 'judge-1' for r in rows[:5])
        assert ('capture', [9, 9, 2, 2]) in game.calls
        # A second hypothesis is chosen only after the first observations.
        if n == 2:
            return {'investigate': [request('state', name='map')]}
        assert rows[5]['request'] == wanted[2]
        assert rows[5]['data'] == {'map_id': 'fixture-map-17'}
        return _pass_of(packet)

    _, _, game, calls, result = run_case(answer)
    assert result['verdict'] == 'PASS' and len(calls) == 3
    assert len(result['investigation']) == 6
    assert game.calls[0][0] == 'jawa/thing_read'

    def large(n, packet, game, room):
        if n == 1:
            return {'investigate': [request('read', tool='jawa/thing_read', args={'defName': 'large'})]}
        JB.bound_packet(packet, room=room)
        ref = packet['evidence']['investigation'][0]['data']['by_reference']
        assert len(json.loads(Path(room, ref).read_text())['value']) == 2 * JB.PACKET_MAX_CHARS
        return _pass_of(packet)
    result = run_case(large)[-1]
    assert len(result['investigation'][0]['data']['value']) == 2 * JB.PACKET_MAX_CHARS


def t_investigation_cannot_drive_the_game():
    bad = [request('read', tool='jawa/spawn_pawn', args={}), request('read', tool='jawa/pawn_need', args={'action': 'set'}),
           request('read', tool='jawa/thing_read', args={'path': '/builder/PROGRESS.md'}),
           request('capture', rect=[1, 2, 3, 4], path='/tmp/chosen.png'), request('capture', rect=[0, 0, -1, 4]),
           request('state', name='../PROGRESS.md'), request('load', path='/builder/save'), 'not an object', {'op': []}]

    def answer(n, packet, game, room):
        if n == 1:
            return {'investigate': bad}
        assert all(r.get('error') for r in packet['evidence']['investigation'])
        assert game.calls == []
        return _pass_of(packet)

    assert run_case(answer)[-1]['verdict'] == 'PASS'


def t_builder_reasoning_stays_out():
    def answer(n, packet, game, room):
        text = json.dumps(packet) + ''.join(p.read_text(errors='replace') for p in Path(room).rglob('*') if p.is_file())
        assert 'BUILDER_SECRET' not in text and 'earlier verdict' not in text and 'REFUSED B1' not in text
        assert 'secret_builder_note' not in text
        assert not any(p.name in ('PROGRESS.md', 'polish.md', 'journal.md', '.git') for p in Path(room).rglob('*'))
        return {'investigate': [request('telemetry')]} if n == 1 else _pass_of(packet)
    assert run_case(answer)[-1]['verdict'] == 'PASS'


def t_own_evidence_is_sealed():
    def answer(n, packet, game, room):
        return {'investigate': [request('capture', rect=[1, 2, 3, 4])]} if n == 1 else _pass_of(packet)
    root, room, _, _, result = run_case(answer)
    shutil.rmtree(room)
    assert JB.valid_seal(result)
    files = result['investigation_files']
    assert len(files) == 2
    for f in files:
        path = Path(root, f['path'])
        assert path.is_file() and JB.sha256_file(path) == f['sha256']
    capture = next(f for f in files if f['path'].endswith('.png'))
    assert Path(root, capture['path']).read_bytes() == b'exact game pixels'
    result['investigation'][0]['request']['hypothesis'] = 'changed'
    assert not JB.valid_seal(result)


def t_investigation_preserves_blindness_and_scene():
    def answer(n, packet, game, room):
        if n == 1:
            game._tick = 101
            return {'investigate': [request('read', tool='jawa/thing_read', args={})]}
        assert game.calls == []
        return _pass_of(packet)
    result = run_case(answer)[-1]
    assert result['attempts'] == 2 and result['void_reasons'] and result['verdict'] == 'PASS'

    def offroom(n, packet, game, room):
        if n == 1:
            transcript = _write_transcript(os.path.join(room, 'bad.jsonl'),
                [_tool_entry('Read', {'file_path': '/builder/PROGRESS.md'})])
            return {'investigate': [request('read', tool='jawa/thing_read', args={})]}, {'transcript': transcript}
        assert game.calls == []
        return _pass_of(packet)
    result = run_case(offroom)[-1]
    assert result['attempts'] == 2 and 'read outside room' in result['void_reasons'][0]


def t_verdict_without_investigation():
    for kind in ('live_game', 'code_fix'):
        _, _, game, calls, result = run_case(lambda n, p, g, r: _pass_of(p), kind=kind)
        assert result['verdict'] == 'PASS' and len(calls) == 1 and game.calls == []
    def offline(n, p, g, r):
        assert g.calls == [] and 'investigation' not in p['evidence']
        return {'investigate': [request('telemetry')]} if n == 1 else _pass_of(p)
    assert run_case(offline, kind='code_fix')[-1]['verdict'] == 'PASS'
    _, _, _, _, investigated = run_case(lambda n, p, g, r: {'investigate': [request('telemetry')]} if n == 1 else _pass_of(p))
    _, _, _, _, plain = run_case(lambda n, p, g, r: _pass_of(p))
    assert investigated['spend_tokens'] == 2 * plain['spend_tokens']


def main():
    tests = [t_judge_chooses_evidence, t_investigation_cannot_drive_the_game, t_builder_reasoning_stays_out,
             t_own_evidence_is_sealed, t_investigation_preserves_blindness_and_scene, t_verdict_without_investigation]
    failures = 0
    for test in tests:
        try:
            test()
            print('PASS', test.__name__)
        except Exception as exc:
            failures += 1
            print('FAIL', test.__name__, type(exc).__name__, str(exc))
    return bool(failures)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    finally:
        shutil.rmtree(_TMP, ignore_errors=True)
