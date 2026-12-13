#!/usr/bin/env python3
"""Class C: capture the card's installed looks. State reads guard staging; a fresh reader judges the pictures.
Run on FlowWorks' small list with the game's driver lock held. No ticking or user-window focus.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'src/RimMandrake/Utils'))
from rimbridge_client import RimBridge, resolve_endpoint

SIDES = [('south', 2), ('east', 1), ('north', 0), ('west', 3)]
LOOKS = ['Scrapper', 'Industrial', 'Modern', 'Futuristic']
SUSP = 'RimMandrake.FlowWorks.Pits.RM_SuspensionProofs'
WORKS = 'RimMandrake.FlowWorks.Machinery.GenStep_RM_LiquidWorksScatter'


def windows(path):
    return subprocess.check_output(['wslpath', '-w', str(path)], text=True).strip() if sys.platform != 'win32' else str(path)


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    record = {'kind': 'C', 'criteria': 'selected art beside colonists; true facings; refinery feet on each marked 2x4 footprint', 'calls': [], 'captures': []}
    def save():
        (out / 'readings.json').write_text(json.dumps(record, indent=2))
    with RimBridge(*resolve_endpoint(), timeout=350) as rb:
        def call(tool, **args):
            result = rb.call(tool, args) or {}
            record['calls'].append({'tool': tool, 'args': args, 'result': result})
            save()
            if result.get('success') is False:
                raise RuntimeError(tool + ': ' + str(result))
            return result
        def sc(typ, method, args):
            text = str(call('jawa/static_call', type=typ, method=method, args=args).get('result', ''))
            if text.startswith('REFUSED'):
                raise RuntimeError(text)
            return text
        def stage(rect, ops=None, ground=True):
            reset = sc('RimMandrake.FlowWorks.RM_NorthstarProofs', 'ProofResetRect', ';'.join(map(str, rect)))
            if not reset.endswith('left=0'):
                raise RuntimeError('staging rect did not reset: ' + reset)
            return call('jawa/artboard_stage', phase='all' if ops else 'ground', clearRect=','.join(map(str, rect)),
                        ground='Sand' if ground else '', ops='\n'.join(ops or []), killHostiles=False, pause=True)
        def pawns(points):
            ops = '\n'.join('id=colonist%d|kind=pawn|def=Colonist|faction=player|x=%d|z=%d|rot=2' % (i, x, z) for i, (x, z) in enumerate(points))
            return call('jawa/artboard_stage', phase='subjects', ops=ops, killHostiles=False, pause=True)
        def shot(name, rect, caption):
            path = out / (name + '.png')
            call('jawa/map_commit')
            result = call('jawa/artboard_capture', x=rect[0], z=rect[1], w=rect[2], h=rect[3], ppc=128,
                          path=windows(path), frames=4)
            if not path.is_file() or not result.get('fileSizeBytes'):
                raise RuntimeError('capture missing: ' + str(path))
            record['captures'].append({'file': str(path), 'caption': caption, 'rect': rect})
            save()
            print('CAPTURE ' + str(path), flush=True)
        info = call('rimworld/get_game_info')
        if info.get('state', {}).get('programState') != 'Playing':
            call('rimworld/start_debug_game_ready', readiness='playable', pauseIfNeeded=True, timeoutMs=280000)
        call('rimworld/pause_game', pause=True)
        call('rimworld/set_god_mode', enabled=True)
        call('jawa/weather_set', weather='Clear', lockWeather=True)
        call('jawa/incident_queue_clear')
        boards = [('Wrecks', [('RM_PumpingStation_Wrecked', 2), ('RM_DetoxWorks_Wrecked', 2)])]
        for kind in ['DesalPlant', 'TarRefinery']:
            for level in ['Wrecked', 'Kludged', 'Repaired']:
                boards.append((kind + '_' + level, [('RM_' + kind + '_' + level, rot) for _, rot in SIDES]))
        for row, (name, subjects) in enumerate(boards):
            z = 130 if name == 'TarRefinery_Repaired' else 25 + row * 11
            rect = (22, z - 4, 38, 10)
            stage(rect)
            positions = [(28 + i * 8, z) for i in range(len(subjects))]
            ops = ';'.join('%s:%d,%d,%d' % (d, x, pz, rot) for (d, rot), (x, pz) in zip(subjects, positions))
            result = call('jawa/build_batch', ops=ops, faction='player', wipeExisting=False)
            if result.get('placed') != len(subjects):
                raise RuntimeError('build cardinality: ' + str(result))
            footprint = sc(WORKS, 'ProofWorksFootprint', '-')
            record[name + '_footprints'] = footprint
            marks = []
            for (definition, rot), (x, pz) in zip(subjects, positions):
                candidates = [line for line in footprint.split('|') if ' x=%d z=%d rot=%d ' % (x, pz, rot) in line]
                if len(candidates) != 1:
                    raise RuntimeError('no unique actual footprint for ' + definition)
                dims = {k: int(v) for k, v in re.findall(r'(minX|minZ|w|h|specW|specH)=(-?\d+)', candidates[0])}
                if definition.startswith('RM_TarRefinery'):
                    want = (2, 4) if rot % 2 else (4, 2)
                    if (dims['w'], dims['h']) != want or (dims['specW'], dims['specH']) != (4, 2):
                        raise AssertionError('tar footprint differs: ' + candidates[0])
                marks.append('Concrete:%d,%d,%d,%d' % (dims['minX'], dims['minZ'], dims['w'], dims['h']))
            call('jawa/set_terrain_batch', ops=';'.join(marks), clearOverlays=True)
            pawns([(x + 3, pz - 1) for x, pz in positions])
            art = call('jawa/thing_graphic', rect=','.join(map(str, rect)), defs=','.join(sorted({d for d, _ in subjects})))
            if art.get('count') != len(subjects) or any(t.get('badTex') for t in art.get('things', art.get('rows', []))):
                raise AssertionError('unreadable or missing graphics: ' + str(art))
            shot(name, rect, 'left to right: ' + (', '.join(s for s, _ in SIDES) if len(subjects) == 4 else 'pumping station, detox works') + '; concrete marks actual occupied cells')
        # The rail and jetty are built through their Architect designator proofs.
        for i, look in enumerate(LOOKS):
            x, z = 85 + i * 10, 30
            rect = (x - 2, z - 4, 10, 16)
            stage(rect)
            pit = ['id=p%d|kind=pit|x=%d|z=%d|w=4|h=3|depth=4|waterM=0' % (i, x + 1, z - 1)]
            call('jawa/artboard_stage', phase='subjects', ops='\n'.join(pit), killHostiles=False, pause=True)
            built = sc(SUSP, 'ProofBuild', '%d,%d;%d,%d;timber;god' % (x, z, x + 5, z))
            if 'decks=4' not in built:
                raise RuntimeError('timber build: ' + built)
            sc(SUSP, 'ProofBridgeLook', '%d,%d;%s' % (x + 1, z, look))
            sc(SUSP, 'ProofRails', '%d,%d;on' % (x + 1, z))
            # A north/south span beside the horizontal one makes the outward lean legible.
            call('jawa/artboard_stage', phase='subjects', ops='id=ns|kind=pit|x=%d|z=%d|w=3|h=4|depth=4|waterM=0' % (x + 1, z + 5), killHostiles=False, pause=True)
            sc(SUSP, 'ProofBuild', '%d,%d;%d,%d;timber;god' % (x + 2, z + 4, x + 2, z + 9))
            sc(SUSP, 'ProofBridgeLook', '%d,%d;%s' % (x + 2, z + 5, look))
            sc(SUSP, 'ProofRails', '%d,%d;on' % (x + 2, z + 5))
            pawns([(x - 1, z), (x, z + 4)])
            shot('Timber_' + look, rect, look + ' outward posts on east/west and north/south spans; colonists for scale')
        # Selected steel jetty at its legal one- and two-cell reaches: solo, root and tip.
        rect = (80, 70, 21, 12)
        stage(rect)
        for j, length in enumerate([1, 2]):
            x, z = 83 + j * 10, 75
            call('jawa/artboard_stage', phase='subjects', ops='id=jetty|kind=pit|x=%d|z=%d|w=5|h=3|depth=4|waterM=0' % (x + 1, z - 1), killHostiles=False, pause=True)
            built = sc(SUSP, 'ProofJetty', '%d,%d;%d,%d;steel;god;Scrapper' % (x, z, x + length, z))
            if not built.startswith('JETTY ok=True ') or int(re.search(r' decks=(\d+)', built)[1]) != length:
                raise RuntimeError('jetty build: ' + built)
            pawns([(x - 1, z)])
        shot('Steel_jetty', rect, 'selected riveted Scrapper deck; legal one-cell solo and two-cell root/tip join')
        # The real per-build style picker places each reel, with a surface pipe behind its body.
        rect = (80, 95, 47, 12)
        stage(rect)
        for i, look in enumerate(LOOKS):
            x, z = 84 + i * 11, 100
            text = sc('RimMandrake.FlowWorks.Hose.HoseProbe', 'Now', 'place:RM_HoseReel:%s:%d,%d:2:god' % (look, x, z))
            if json.loads(text).get('success') is not True:
                raise RuntimeError(text)
            call('jawa/build_batch', ops='RM_UniversalPipe:%d,%d;RM_UniversalPipe:%d,%d' % (x - 1, z, x - 2, z), faction='player', wipeExisting=False)
            pawns([(x + 3, z)])
        sc('RimMandrake.FlowWorks.Hose.HoseProbe', 'Now', 'census')
        shot('Reel_feeds', rect, 'Scrapper, Industrial, Modern, Futuristic; pipe feed continues beneath the body toward its base centre')
        record['outcome'] = 'CAPTURED; visual verdict is owed from a fresh judge'
        save()
        print('PASS: installed pieces captured beside colonists; twelve refinery footprint reads match all rotations')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    try:
        run(args.out.resolve())
    except AssertionError as exc:
        print('FAIL: ' + str(exc))
        raise SystemExit(1)
    except Exception as exc:
        print('UNMEASURED: ' + str(exc))
        raise SystemExit(2)
