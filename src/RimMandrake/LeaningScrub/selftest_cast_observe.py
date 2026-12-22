"""cast_observe.observe on a scripted bridge: a whole phase, a predicate stop, and the ends that must raise."""
import json
import pathlib
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'Utils'))
import cast_observe as C  # noqa: E402
import scene  # noqa: E402

LIMIT = 6000


class Bridge:
    def __init__(self, why='limit', stage='closed', stuck_close=False):
        self.why, self.stage, self.stuck_close, self.calls = why, stage, stuck_close, []

    def call(self, tool, **args):
        self.calls.append((tool, args))
        if tool == 'jawa/session':
            if args['action'] == 'open':
                return dict(success=True, recordDir='dir', writerSession='writer')
            return dict(success=True, stage='open' if self.stuck_close else 'closed')
        if args['action'] == 'cancel':
            self.stage = 'closed'
        return dict(success=True, stage=self.stage, why=self.why, run='run', tick=LIMIT, tickFrom=0)

    def did(self, tool, action):
        return [a for t, a in self.calls if t == tool and a['action'] == action]


ROWS = [dict(rec='open'), dict(rec='close')]


class Observe(unittest.TestCase):
    def test_a_whole_phase_returns_its_rows_and_closes_the_session(self):
        b, asked = Bridge(), []
        got = C.observe(b.call, 'Animal1', 'driver', lambda *a: asked.append(a) or ROWS, limit=LIMIT)
        self.assertEqual(got, (ROWS, 0, LIMIT))
        self.assertEqual(asked, [('dir', 'writer', 'run')])
        self.assertEqual(json.loads(b.did('jawa/session', 'bind')[0]['bindings']), {'animal': 'Animal1'})
        start = b.did('jawa/run_until', 'start')[0]
        self.assertEqual((start['limit'], json.loads(start['until'])), (LIMIT, {'cmp': [{'p': 'game.tick'}, '==', -1]}))
        self.assertEqual(len(b.did('jawa/session', 'close')), 1)

    def test_a_predicate_is_passed_through_and_must_hit(self):
        want = {'cmp': ['x', '==', 1]}
        b = Bridge(why='hit')
        C.observe(b.call, 'Animal1', 'driver', lambda *a: ROWS, limit=5, until=want, expected_end='hit')
        self.assertEqual(json.loads(b.did('jawa/run_until', 'start')[0]['until']), want)
        with self.assertRaisesRegex(RuntimeError, 'autonomous phase ended'):
            C.observe(Bridge(why='limit').call, 'Animal1', 'driver', lambda *a: ROWS, limit=5, until=want, expected_end='hit')

    def test_a_stopped_clock_raises_and_the_run_is_cancelled(self):
        b = Bridge(stage='running')
        with patch.object(scene, 'STALL_S', 0), patch.object(scene, 'POLL_S', 0):
            with self.assertRaisesRegex(RuntimeError, 'stopped progressing'):
                C.observe(b.call, 'Animal1', 'driver', lambda *a: ROWS, limit=LIMIT)
        self.assertEqual(len(b.did('jawa/run_until', 'cancel')), 1)
        self.assertEqual(len(b.did('jawa/session', 'close')), 1)

    def test_an_unreadable_reply_or_an_unclosed_session_raises(self):
        with self.assertRaisesRegex(RuntimeError, 'session open unreadable'):
            C.observe(lambda *a, **k: None, 'Animal1', 'driver', lambda *a: ROWS, limit=LIMIT)
        with self.assertRaisesRegex(RuntimeError, 'did not close'):
            C.observe(Bridge(stuck_close=True).call, 'Animal1', 'driver', lambda *a: ROWS, limit=LIMIT)

    def test_an_incomplete_trace_without_close_record_raises(self):
        b = Bridge()
        with patch.object(scene, 'CLOSE_RECORD_S', 0), patch.object(scene, 'POLL_S', 0):
            with self.assertRaisesRegex(RuntimeError, 'closing scene trace record is unreadable'):
                C.observe(b.call, 'Animal1', 'driver', lambda *a: [dict(rec='open')], limit=LIMIT)
        self.assertEqual(len(b.did('jawa/session', 'close')), 1)

    def test_an_advancing_multi_poll_run_resets_stall_timer_and_completes(self):
        steps = iter([
            ('running', 0),
            ('running', 100),
            ('running', 200),
            ('running', 200),
            ('closed', LIMIT),
        ])

        class AdvancingBridge(Bridge):
            def call(self, tool, **args):
                self.calls.append((tool, args))
                if tool == 'jawa/session':
                    if args['action'] == 'open':
                        return dict(success=True, recordDir='dir', writerSession='writer')
                    return dict(success=True, stage='closed')
                if args['action'] in ('start', 'status'):
                    stage, tick = next(steps, ('closed', LIMIT))
                    return dict(success=True, stage=stage, why='limit', run='run', tick=tick, tickFrom=0)
                return dict(success=True, stage='closed')

        import itertools
        clocks = itertools.count(0.0, 0.6)
        b = AdvancingBridge()
        with patch.object(scene, 'STALL_S', 1.0), patch.object(scene, 'POLL_S', 0), \
             patch.object(C.time, 'monotonic', side_effect=lambda: next(clocks)):
            got = C.observe(b.call, 'Animal1', 'driver', lambda *a: ROWS, limit=LIMIT)
        self.assertEqual(got, (ROWS, 0, LIMIT))
        self.assertEqual(len(b.did('jawa/run_until', 'cancel')), 0)
        self.assertEqual(len(b.did('jawa/session', 'close')), 1)


if __name__ == '__main__':
    unittest.main()
