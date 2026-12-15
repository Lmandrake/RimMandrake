#!/usr/bin/env python3
"""scene_sitting.py: run ANY live scene script unchanged, and keep what it staged for a person to look at.

    python.exe src/RimMandrake/Utils/scene_sitting.py --name SITTING_FlowWorks_1_pits_sc_x --shots D:/.../showings/dir \
        --report D:/.../sitting.jsonl -- <scene script> [its own args]

Danger it guards: a scene is stage-then-check in one process, so a person never sees the staged place, only a verdict.
What it does: it runs the scene script as __main__ with the bridge client wrapped. At the scene's FIRST clock advance
(step_game_ticks, safe_advance, flowworks_pulse, set_time_speed to a running speed) it pauses the game, clears the UI,
takes one screenshot, saves the game under --name, and lets the call go on, so the checks run as the pipeline runs them.
It changes no scene, no test and no mod file. It writes one JSON line to --report: wall time, the time to the hold point,
the cost of the hold itself, and the bridge time split by kind of call (load / clock advance / other bridge call), the
remainder being work outside the bridge. A scene that never advances the clock reads triggered=false: nothing was saved.
Run under Windows python.exe (the bridge binds Windows loopback). Changes no pipeline file; reads the same env as the scene.
"""
import argparse
import json
import os
import runpy
import shutil
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'modcheck'))
import rimbridge_client as rb  # noqa: E402
import test_camera  # noqa: E402

CLOCK = ('rimworld/step_game_ticks', 'jawa/safe_advance', 'jawa/run_until', 'jawa/flowworks_pulse', 'jawa/time_set_ticks')
LOADERS = ('load_game', 'load_session', 'start_quicktest', 'quicktest', 'colony_found', 'map_commit', 'world_tile_map_generate')
PAUSED = (None, 0, '0', 'Paused', 'paused', 'pause', False)


# cleanup and ambience tools name a wide rect that is not the place the scene builds: leave them out of the aim
NOT_THE_SITE = ('jawa/destroy_batch', 'jawa/set_fog', 'jawa/set_plants', 'jawa/set_roof_batch', 'jawa/set_terrain_batch')


class SiteAim(test_camera.Aim):
    def seen(self, tool, args):
        if tool in NOT_THE_SITE:
            return
        super().seen(tool, args)


def _kind(tool):
    if tool in CLOCK or tool == 'rimworld/set_time_speed' or 'advance' in tool:
        return 'clock'
    if any(w in tool for w in LOADERS) or tool.endswith('save_game') or tool.endswith('load_game_ready'):
        return 'load'
    return 'other'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', required=True)
    ap.add_argument('--shots', required=True)
    ap.add_argument('--report', required=True)
    ap.add_argument('--result-file', help='attempt result filename relative to --shots')
    ap.add_argument('--label', default='')
    ap.add_argument('--hold-on', default='', help='comma list of tool names that also count as the hold point (a read-only scene that never advances the clock)')
    ap.add_argument('--skip-clock', type=int, default=0, help='the first N clock calls do not count as the hold point (a preflight that advances before it stages)')
    ap.add_argument('--hold-at-end', action='store_true', help='a scene that never advances the clock: hold when its script ends (the zero-tick scene stands as staged)')
    ap.add_argument('--hold-match', default='', help='a text: the first call whose arguments contain it is the hold point (a scene inside a long suite)')
    ap.add_argument('--stop-after-hold', action='store_true', help='end the script right after the keeper is made (its results were measured by an earlier full run)')
    ap.add_argument('--aim', default='', help='x,z: put the camera here before the capture (the scene stages a place the generic aim does not see)')
    ap.add_argument('--no-hold', action='store_true', help='measure only; no pause, capture or save')
    ap.add_argument('rest', nargs=argparse.REMAINDER)
    a = ap.parse_args()
    rest = a.rest[1:] if a.rest and a.rest[0] == '--' else a.rest
    script, sargs = rest[0], rest[1:]
    os.makedirs(a.shots, exist_ok=True)

    st = {'t0': time.time(), 'triggered': False, 'hold': {}, 'by_kind': {'load': 0.0, 'clock': 0.0, 'other': 0.0},
          'n': {'load': 0, 'clock': 0, 'other': 0}, 'busy': False, 'refused': [], 'seq': [], 'clock_seen': 0, 'clock_calls': []}
    orig = rb.RimBridge.call
    aim = SiteAim()

    def hold(self, tool, params):
        h = st['hold']
        h['trigger_tool'] = tool
        h['trigger_params'] = {k: params[k] for k in list(params or {})[:6]} if isinstance(params, dict) else None
        h['at_s'] = round(time.time() - st['t0'], 2)
        t = time.time()
        st['busy'] = True
        try:
            try:
                note = aim.before_clock(lambda tool, **kw: orig(self, tool, kw, check=False))
                h['camera'] = note if note else 'aim: no jump (%s)' % ('no site cells seen' if not aim.cells and not aim.prior else 'already on site')
            except Exception as ex:  # noqa: BLE001
                h['camera_error'] = repr(ex)[:200]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
            if a.aim:
                try:
                    ax, az = [int(v) for v in a.aim.split(',')]
                    orig(self, 'rimworld/jump_camera_to_cell', {'x': ax, 'z': az}, check=False)
                    h['camera'] = 'camera on %d,%d (--aim)' % (ax, az)
                except Exception as ex:  # noqa: BLE001
                    h['aim_error'] = repr(ex)[:200]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
            for name, args in (('pause', ('rimworld/pause_game', {})), ('clear_ui', ('jawa/clear_ui', {}))):
                try:
                    orig(self, *args, check=False)
                except Exception as ex:  # noqa: BLE001
                    h[name + '_error'] = repr(ex)[:200]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
            try:
                r = orig(self, 'rimworld/take_screenshot', {'fileName': a.name, 'suppressMessage': True}, check=False)
                d = rb._reply_dict(r)[0] if hasattr(rb, '_reply_dict') else r
                p = (d or {}).get('path') if isinstance(d, dict) else None
                h['shot_reply'] = {k: d.get(k) for k in ('success', 'path', 'message')} if isinstance(d, dict) else str(d)[:200]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
                if p and os.path.exists(p):
                    dst = os.path.join(a.shots, a.name + os.path.splitext(p)[1])
                    shutil.copy2(p, dst)
                    h['capture'] = dst
            except Exception as ex:  # noqa: BLE001
                h['shot_error'] = repr(ex)[:300]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
            try:
                for fac in ('hostile',):
                    r = orig(self, 'jawa/list_pawns', {'faction': fac, 'limit': 200}, check=False)
                    d = rb._reply_dict(r)[0] if hasattr(rb, '_reply_dict') else r
                    ps = [x for x in ((d or {}).get('pawns') or []) if not x.get('dead')] if isinstance(d, dict) else None
                    h['hostiles_alive'] = None if ps is None else len(ps)
                    h['hostile_kinds'] = sorted({str(x.get('kindDef') or x.get('kind') or x.get('def')) for x in ps})[:8] if ps else []
                r = orig(self, 'jawa/time_clock', {}, check=False)
                d = rb._reply_dict(r)[0] if hasattr(rb, '_reply_dict') else r
                h['clock'] = {k: d.get(k) for k in list(d)[:8]} if isinstance(d, dict) else str(d)[:120]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
            except Exception as ex:  # noqa: BLE001
                h['census_error'] = repr(ex)[:200]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
            try:
                import game_paths
                saves = game_paths.SAVES
                before = set(os.listdir(saves))
                path = os.path.join(saves, a.name + '.rws')
                previous = os.stat(path) if os.path.isfile(path) else None
                r = orig(self, 'rimworld/save_game', {'saveName': a.name}, check=False)
                h['save_reply'] = str(r)[:200]  # cut-ok: diagnostic text in the scene log
                end = time.time() + 180
                while time.time() < end:
                    if os.path.isfile(path):
                        current = os.stat(path)
                        if current.st_size and (previous is None or current.st_mtime_ns != previous.st_mtime_ns):
                            time.sleep(2.0)
                            if os.stat(path).st_size == current.st_size:
                                h['save'] = path
                                h['save_bytes'] = current.st_size
                                break
                    time.sleep(0.5)
                else:
                    h['save_error'] = 'No fresh nonempty keeper within 180 seconds'
                h['new_files'] = sorted(set(os.listdir(saves)) - before)
            except Exception as ex:  # noqa: BLE001
                h['save_error'] = repr(ex)[:300]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
        finally:
            st['busy'] = False
            h['cost_s'] = round(time.time() - t, 2)
            st['hold_cost'] = h['cost_s']
            st['triggered'] = True

    def wrapped(self, tool, params=None, check=True):
        if st['busy']:
            return orig(self, tool, params, check=check)
        k = _kind(tool)
        if not st['busy'] and k == 'clock' and len(st['clock_calls']) < 120:
            pp = params if isinstance(params, dict) else {}
            st['clock_calls'].append([tool.split('/')[-1], pp.get('ticks', pp.get('count', pp.get('speed')))])
        if not st['busy']:
            seq = st['seq']
            if seq and seq[-1][0] == tool:
                seq[-1][1] += 1
            elif len(seq) < 400:
                seq.append([tool, 1])
        if isinstance(params, dict):
            aim.seen(tool, params)
        if not st['triggered'] and not a.no_hold:
            p = params if isinstance(params, dict) else {}
            hit = a.hold_match and a.hold_match in json.dumps(p, default=str)
            if hit or (not a.hold_match and tool in CLOCK) or tool in a.hold_on.split(',') or (tool == 'rimworld/set_time_speed' and p.get('speed') not in PAUSED):
                st['clock_seen'] += 1
                if st['clock_seen'] > a.skip_clock or hit:
                    hold(self, tool, params)
                    if a.stop_after_hold:
                        st['stopped_after_hold'] = True
                        raise SystemExit(0)
        t = time.time()
        try:
            return orig(self, tool, params, check=check)
        finally:
            dt = time.time() - t
            st['by_kind'][k] += dt
            st['n'][k] += 1

    rb.RimBridge.call = wrapped
    err = None
    sys.argv = [script] + sargs
    sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
    st['t_script'] = time.time()
    try:
        runpy.run_path(script, run_name='__main__')
    except SystemExit as e:
        st['exit'] = e.code
    except BaseException as e:  # noqa: BLE001
        err = ''.join(traceback.format_exception_only(type(e), e)).strip()[:500]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
    if a.hold_at_end and not st['triggered'] and not a.no_hold:
        try:
            c = rb.RimBridge(*rb.resolve_endpoint())
            c.connect()
            hold(c, 'script-end', {})
            st['hold']['note'] = 'held at the end of the script (it never advanced the clock)'
        except Exception as ex:  # noqa: BLE001
            st['hold']['end_error'] = repr(ex)[:300]  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
    t1 = time.time()
    wall = t1 - st['t0']
    bridge = sum(st['by_kind'].values())
    row = {'name': a.name, 'label': a.label, 'script': script, 'args': sargs, 'started': time.strftime('%H:%M:%S', time.localtime(st['t0'])),
           'ended': time.strftime('%H:%M:%S', time.localtime(t1)), 'wall_s': round(wall, 1),
           'wall_without_hold_s': round(wall - st.get('hold_cost', 0.0), 1), 'hold_cost_s': st.get('hold_cost'),
           'triggered': st['triggered'], 'hold': st['hold'], 'exit': st.get('exit'), 'stopped_after_hold': st.get('stopped_after_hold', False), 'error': err,
           'split_s': {'load': round(st['by_kind']['load'], 1), 'clock': round(st['by_kind']['clock'], 1),
                       'bridge_other': round(st['by_kind']['other'], 1),
                       'outside_bridge': round(wall - (st.get('hold_cost') or 0.0) - bridge, 1)},
           'calls': st['n'], 'clock_calls': st['clock_calls'], 'tool_seq': [x[0] + ('x%d' % x[1] if x[1] > 1 else '') for x in st['seq']][:150]}  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
    if a.result_file:
        row['result_file'] = a.result_file
    with open(a.report, 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, default=str) + '\n')
    print(json.dumps(row, default=str))
    return 1 if err else (st.get('exit') or 0)


if __name__ == '__main__':
    sys.exit(main())
