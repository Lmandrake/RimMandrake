#!/usr/bin/env python3
"""The native stall-forms observation never refuses a new capture for one left on a discarded game.

Danger: RM_StallFormsObservation.Active is a static. A flow that reloads a save while a capture runs (sweetline's
baseline restore, a held look that stops a run) leaves Active on the old game's map component; Stop() works on the
current map's component, so it never clears that Active, and every later Begin in the game process refused with
"FAIL observation already active" (Steve3 2026-12-15, runway_ecology run 2 after sweetline_economy run 3).
"""
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / 'Source' / 'RM_StallFormsObservation.cs'


def body(text, head):
    i = text.find(head)
    assert i >= 0, 'no ' + head
    j = text.index('{', i)
    depth = 0
    for k in range(j, len(text)):
        depth += {'{': 1, '}': -1}.get(text[k], 0)
        if depth == 0:
            return text[i:k + 1]
    raise AssertionError('unbalanced body: ' + head)


def t_begin_refuses_only_a_live_observation(text):
    begin = body(text, 'public string Begin(string request)')
    assert 'already active' in begin, 'Begin lost its refusal'
    assert 'RM_StallFormsObservation.Active?.Core.Active==true' not in begin, 'Begin refuses on a stale Active'
    assert 'RM_StallFormsObservation.Live()' in begin, 'Begin does not ask Live()'


def t_live_drops_an_active_of_a_map_not_in_this_game(text):
    live = body(text, 'public static bool Live()')
    assert re.search(r'Find\.Maps[^;]*Contains\(Active\.ObservedMap\)', live), 'Live() does not check the map is in this game'
    assert re.search(r'Active\s*=\s*null', live), 'Live() does not drop the stale Active'


def t_stop_drops_a_stale_active(text):
    stop = body(text, 'public static string Stop()')
    assert 'Live()' in stop, 'Stop() leaves a stale Active from a discarded game'


def main():
    text = SRC.read_text()
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('t_') and callable(fn):
            try:
                fn(text)
                print('PASS', name)
            except AssertionError as e:
                fails += 1
                print('FAIL', name, '-', e)
    print('selftest_stall_observation_stale_active: %s' % ('FAIL %d' % fails if fails else 'PASS'))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
