#!/usr/bin/env python3
"""Live range regression: pins, a saved/reloaded range, and the reload-opening-front plant.

  python3 src/RimMandrake/Utils/prove_quiet_range.py --game Steve1 --mod Ignition --out <file>

A site proof, never a mod-acceptance verdict. Requires the named mod already loaded.
The stage builder supplies the green room, empty stone map and a disposable save.
"""
import argparse
import json
from pathlib import Path

import scene
import scene_range as R
from range_live import LibraryDriver
import stage_map


class ProofDriver(LibraryDriver):
    def stage(self, scene, bay):
        x, z, w, h = bay['rect']
        at = [x + w // 2, z + h // 2]
        self.call('jawa/spawn_batch', ops='WoodLog:%d,%d,75' % tuple(at))
        return {'at': at}

    def read(self, scene, staged):
        lit = self.call('jawa/map_fire', action='start', rect='%d,%d,1,1' % tuple(staged['at']), fireSize=1.0)
        fires = self.snapshot()['fires']
        return {'opening_front': {'value': 'PASS' if lit.get('firesStarted') == 1 and fires else 'FAIL',
                                  'evidence': {'start': lit, 'fires': fires}}}


def prove(game, mod, make=True):
    spec = dict(mod=mod, null_ticks=120, defs=['ThingDef/WoodLog'], scenes=[
        dict(name='opening_front', bars=['opening_front'], disturbs=['fire'],
             interferers=['fire', 'hostile', 'downed'], size=[24, 24])])
    save = 'RM_Range_' + mod + '_SITE_PROOF'
    if make and stage_map.outer(['make', game, '--kind', 'settlement', '--size', '100', '--save', save + '_EMPTY']):
        raise R.RangeFault('proof stage could not be made')
    with scene.open(game, needs={'mods': [mod], 'map': save + '_EMPTY'}) as session:
        driver = ProofDriver(session, spec)
        report = dict(game=game, mod=mod, checks={})
        try:
            current = R.fingerprint([], spec)
            report['rehearsal'] = R.rehearse(driver, spec, current, save=save)
            if report['rehearsal']['state'] != 'COMPLETE':
                raise R.RangeFault('site rehearsal incomplete: ' + str(report['rehearsal']))
            opening_front = report['rehearsal']['scenes']['opening_front']['readings']['opening_front']
            report['checks']['fire_scene_rehearsed_and_saved'] = opening_front['value'] == 'PASS'
            report['null'] = report['rehearsal']['null']
            clock0 = driver.call('jawa/time_clock')
            temperature0 = driver.call('jawa/cell_temperature', cell='20,20')
            driver.advance(120)
            clock1 = driver.call('jawa/time_clock')
            temperature1 = driver.call('jawa/cell_temperature', cell='20,20')
            report['checks']['time_pinned_while_ticks_run'] = clock0['ticksAbs'] == clock1['ticksAbs'] and clock1['ticksGame'] > clock0['ticksGame']
            report['checks']['temperature_pinned'] = temperature0.get('outdoorTemp') == temperature1.get('outdoorTemp') == 21
            report['clock'] = [clock0, clock1]
            report['temperature'] = [temperature0, temperature1]
            pins_save = save + '_PINS'
            report['saved'] = driver.save(pins_save)
            driver.load(pins_save)
            driver.quiet()
            report['null_after_load'] = R.null_run(driver, 120)
            report['checks']['saved_range_reloads_quiet'] = report['null_after_load']['state'] == 'PASS'
            # A plant matching the site fault: a front already lit before the first scene act.
            driver.call('jawa/spawn_batch', ops='WoodLog:20,20,75')
            lit = driver.call('jawa/map_fire', action='start', rect='20,20,1,1', fireSize=1.0)
            if lit.get('firesStarted') != 1:
                raise R.RangeFault('the planted opening fire did not start: ' + str(lit))
            report['planted_null'] = R.null_run(driver, 120)
            report['checks']['opening_front_is_named_site'] = (
                report['planted_null']['state'] == 'SITE' and
                any('fire' in x for x in report['planted_null']['interferers']))
            original_pins = driver.call('jawa/range_environment', action='read')
            driver.load(pins_save)
            reloaded_pins = driver.call('jawa/range_environment', action='read')
            reloaded_clock0 = driver.call('jawa/time_clock')
            driver.advance(120)
            reloaded_clock1 = driver.call('jawa/time_clock')
            report['checks']['pins_do_not_cross_game_reload'] = (
                original_pins.get('timePinned') is True and original_pins.get('temperaturePinned') is True
                and reloaded_pins.get('timePinned') is False and reloaded_pins.get('temperaturePinned') is False
                and reloaded_clock1['ticksAbs'] > reloaded_clock0['ticksAbs'])
            report['reloaded_pins'] = reloaded_pins
            report['reloaded_clock'] = [reloaded_clock0, reloaded_clock1]
            driver.quiet(dict(disturbs=['time', 'temperature', 'weather']))
            pins = driver.call('jawa/range_environment', action='read')
            report['checks']['declared_disturbance_unpins'] = not pins['timePinned'] and not pins['temperaturePinned']
            weather = driver.call('jawa/weather_get')
            report['checks']['saved_range_has_no_forced_weather'] = not any(
                row.get('def') == 'WeatherController' for row in weather.get('conditions', []))
            report['state'] = 'PASS' if all(report['checks'].values()) else 'FAIL'
        finally:
            driver.close()
        return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--game', required=True)
    ap.add_argument('--mod', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--reuse-stage', action='store_true', help='reuse the empty proof stage saved by a prior attempt')
    args = ap.parse_args()
    try:
        report = prove(args.game, args.mod, make=not args.reuse_stage)
    except Exception as exc:
        report = dict(state='UNRUN', why=type(exc).__name__ + ': ' + str(exc))
    R.atomic_record(Path(args.out), report)
    print(json.dumps(report, indent=2))
    return 0 if report['state'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
