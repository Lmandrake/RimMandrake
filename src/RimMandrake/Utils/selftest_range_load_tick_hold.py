#!/usr/bin/env python3
"""selftest_range_load_tick_hold - the range's held settings stand over the tick that every load runs.

Danger: RimWorld's Game.LoadGame runs Find.TickManager.DoSingleTick() before it pauses when Prefs.PauseOnLoad is on
(Game.cs, measured 2026-12-14). A session-scoped hold is put back when the load closes the session, so that tick ran
under the shipped vine settings: on Steve1 (rehearsals 51b to 53, 2026-12-14) every vine-room resident took one contact
scratch and one twitcher lash at each load, and a resident went down in the saved range (SITE at every restore).
range_live.guard_load_tick writes the hold standalone before the load and reverts it once the game has settled."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import range_live as L  # noqa: E402
import scene_range as R  # noqa: E402

ROWS = [dict(type='T', field='contactVenomEnabled', value='False'), dict(type='T', field='sleeperEnabled', value='False')]
fails = []


def check(name, ok, detail=''):
    print('%s  %s%s' % ('PASS' if ok else 'FAIL', name, ('  [%s]' % detail) if detail else ''))
    if not ok:
        fails.append(name)


class Session:
    def __init__(self, load_fault=None, set_reply=None, revert_reply=None):
        self.log = []
        self.load_fault, self.set_reply, self.revert_reply = load_fault, set_reply, revert_reply

    def _call(self, tool, **args):
        self.log.append(('call', tool, args.get('action'), args.get('field'), 'driver' in args, args.get('value')))
        if args.get('action') == 'set':
            return self.set_reply or dict(success=True)
        if args.get('action') == 'revert':
            return self.revert_reply or dict(success=True)
        return dict(success=True)

    def _load(self, p, where, rec):
        self.log.append(('load', where))
        if self.load_fault:
            raise self.load_fault

    def _settle(self, p, where):
        self.log.append(('settle', where))


def main():
    s = Session()
    L.guard_load_tick(s, ROWS)
    L.guard_load_tick(s, ROWS)          # a second install does not wrap twice
    s._load({}, 'RM_Range_X', None)
    s._settle({}, 'RM_Range_X')
    kinds = [e[0] if e[0] != 'call' else e[2] for e in s.log]
    check('hold written before the load, reverted after the settle', kinds == ['set', 'set', 'load', 'settle', 'revert'], kinds)
    check('the hold is standalone (no session driver)', not any(e[0] == 'call' and e[4] for e in s.log), s.log)
    writes = [(e[3], e[5]) for e in s.log if e[0] == 'call' and e[2] == 'set']
    check('both held fields disabled for the load tick',
          writes == [('contactVenomEnabled', 'False'), ('sleeperEnabled', 'False')], writes)

    s = Session()
    L.guard_load_tick(s, ROWS)
    s._load({}, 'fresh:quicktest', None)
    s._settle({}, 'fresh:quicktest')
    check('a fresh map holds nothing (no range state to protect)', [e[0] for e in s.log] == ['load', 'settle'], s.log)

    s = Session(load_fault=RuntimeError('load failed'))
    L.guard_load_tick(s, ROWS)
    try:
        s._load({}, 'RM_Range_X', None)
        check('a failed load raises', False)
    except RuntimeError:
        pass
    check('a failed load still reverts the standalone hold', s.log[-1][2] == 'revert', s.log)

    s = Session(set_reply=dict(success=False, error='NOT_THE_DRIVER'))
    L.guard_load_tick(s, ROWS)
    try:
        s._load({}, 'RM_Range_X', None)
        check('a refused hold write is a SITE fault', False)
    except R.RangeFault as e:
        check('a refused hold write is a SITE fault', 'SITE' in str(e) and 'contactVenomEnabled' in str(e), str(e))
    check('a refused hold write never loads', not any(e[0] == 'load' for e in s.log), s.log)

    s = Session(revert_reply=dict(success=False, error='x'))
    L.guard_load_tick(s, ROWS)
    s._load({}, 'RM_Range_X', None)
    try:
        s._settle({}, 'RM_Range_X')
        check('an unreverted hold is a SITE fault', False)
    except R.RangeFault as e:
        check('an unreverted hold is a SITE fault', 'not reverted' in str(e), str(e))

    s = Session()
    L.guard_load_tick(s, [])
    s._load({}, 'RM_Range_X', None)
    check('a range with no hold changes nothing', [e[0] for e in s.log] == ['load'], s.log)
    print('FAILURES: %d' % len(fails) if fails else 'ALL PASS')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
