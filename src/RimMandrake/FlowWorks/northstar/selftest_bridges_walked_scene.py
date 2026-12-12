"""Offline selftest of scene_bridges_walked (concept_scenes.py) against a fake bridge: no game.

Danger guarded: the walk-across scene reads a fallen deck as held (his walk 2026-12-12, station 58: one colonist brought a
steel jetty down) or never reaches a crossing. Case held: every bridge reads its decks unchanged -> 21 BW_ rows PASS, each
with three crossings. Case fell (can-fail): the jetties lose their decks under the first colonist -> those rows FAIL after one
crossing and the bridges still PASS. Run: python3 selftest_bridges_walked_scene.py
"""
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import concept_scenes as cs  # noqa: E402
import validation_core as V  # noqa: E402


class Fake:
    def __init__(self, jetty_falls):
        self.n, self.jetty_falls, self.kind, self.walked = 0, jetty_falls, None, False

    def call(self, tool, **kw):
        if tool == 'jawa/spawn_pawn':
            self.n += 1
            return {'pawns': [{'id': 'P%d' % self.n}]}
        if tool == 'jawa/static_call':
            m = kw['method']
            if m in ('ProofBuild', 'ProofJetty'):
                self.kind, self.walked = ('jetty' if m == 'ProofJetty' else 'bridge'), False
                return {'result': 'BUILD ok=True records=1'}
            if m == 'ProofSpan':
                if self.walked and self.jetty_falls and self.kind == 'jetty':
                    return {'result': 'SPAN none'}
                return {'result': 'SPAN tier=steel load=70.0 rating=500 state=Ok decks=4 railings=True line=Load 70 / 500 kg'}
            return {'result': 'OK'}
        if tool == 'jawa/order_pawn':
            self.walked = True
            return {'pawns': [{'arrived': True}]}
        if tool == 'jawa/list_things':
            return {'things': [{'id': 'T1'}, {'id': 'T2'}]}
        return {'success': True}

    def ticks(self, n):
        pass


def run(jetty_falls):
    V.tap_start = lambda B: types.SimpleNamespace(since=lambda: [], lost=0)
    r = {}
    S = cs._Stage(Fake(jetty_falls), r, 'scene_bridges_walked')
    S.aim = types.SimpleNamespace(seen=lambda *a: None, before_clock=lambda c: None)
    cs._bridges_walked(S)
    return r


def main():
    fails = []
    r = run(False)
    bw = [x for x in r['rows'] if x['id'].startswith('BW_') and x['id'] != 'BW_no_new_error_line']
    if len(bw) != 21 or any(x['status'] != 'PASS' for x in bw):
        fails.append('held: want 21 PASS rows, got %s' % [(x['id'], x['status']) for x in bw])
    if any(len(t['walks']) != 3 for t in r['bridges_walked']):
        fails.append('held: a bridge did not take all three crossings')
    r = run(True)
    jet = [x for x in r['rows'] if '_jetty_' in x['id']]
    br = [x for x in r['rows'] if x['id'].startswith('BW_') and '_jetty_' not in x['id'] and x['id'] != 'BW_no_new_error_line']
    if len(jet) != 8 or any(x['status'] != 'FAIL' for x in jet):
        fails.append('fell: want 8 jetty FAIL rows, got %s' % [(x['id'], x['status']) for x in jet])
    if any(x['status'] != 'PASS' for x in br):
        fails.append('fell: a bridge that held read FAIL')
    if any(len(t['walks']) != 1 for t in r['bridges_walked'] if t['kind'] == 'jetty'):
        fails.append('fell: a fallen jetty was walked again')
    print('FAIL: ' + '; '.join(fails) if fails else 'PASS: scene_bridges_walked reads 21 held, and 8 fallen jetties as FAIL')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
