"""Rebuild walk stations 1-8, then add labelled four-grade by four-facing peripheral grids.

Offline: python3 stage_rotations.py --plan rotation_plan.json
Live on an authorized held game with the mod's small list:
  python.exe stage_rotations.py --out <folder> --save WRECKEDMACHINES_REDRAW_20261213
The offline command drives no game. This tool never launches, focuses or fullscreen-switches a game.
"""
import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = HERE.parents[1]
REPO = MOD.parents[2]
GRADES = ('wrecked', 'kludged', 'refurbished', 'original')
FACINGS = ('south', 'east', 'north', 'west')


def lines():
    rows, graphics = {}, {}
    for path in sorted((MOD / 'Defs').rglob('*.xml')):
        root = ET.parse(path).getroot()
        for d in root.iter('ThingDef'):
            if d.findtext('defName'):
                graphics[d.findtext('defName')] = d.findtext('graphicData/graphicClass')
        for row in root.iter('RimMandrake.WreckedMachines.RM_MachineLineDef'):
            rows[row.findtext('key')] = {g: row.findtext(g) for g in GRADES}
    return {k: v for k, v in rows.items() if graphics.get(v['wrecked']) == 'Graphic_Multi'}


def plan(width, height):
    """Reserve seven-cell art envelopes, eight cells apart, outside the original walk."""
    grids = []
    strips = (12, 48, height - 66, height - 30)
    for i, (key, row) in enumerate(sorted(lines().items())):
        if i // 6 >= len(strips):
            raise ValueError('the perimeter cannot hold every machine grid')
        x, z = 16 + (i % 6) * 36, strips[i // 6]
        rect = [x - 4, z - 4, 32, 32]
        if min(rect[:2]) < 0 or rect[0] + 32 > width or rect[1] + 32 > height:
            raise ValueError('rotation grid outside map: ' + key)
        if not (rect[1] + 32 <= height // 2 - 40 or rect[1] >= height // 2 + 50):
            raise ValueError('rotation grid overlaps original stations: ' + key)
        cells = [{'def': row[g], 'grade': g, 'rotation': f, 'x': x + c * 8, 'z': z + r * 8}
                 for r, f in enumerate(FACINGS) for c, g in enumerate(GRADES)]
        grids.append({'line': key, 'key': 'R%d' % (i + 1), 'rect': rect, 'cells': cells})
    return grids


def stage(out, save):
    for path in (MOD, REPO / 'src/RimMandrake/Utils', REPO / 'src/RimMandrake/Utils/modcheck'):
        sys.path.insert(0, str(path))
    import walk_build as W
    import reviewmap
    import validation as V
    out.mkdir(parents=True, exist_ok=True)
    base = save + '_BASE'
    rc = W.main([str(out / 'main_walk'), '--save', base, '--record-as', base])
    if rc:
        return rc
    bridge = reviewmap.LiveBridge()
    bridge.call('rimworld/pause_game', pause=True)
    info = bridge.call('jawa/map_info')
    width, height = int(info['sizeX']), int(info['sizeZ'])
    grids = plan(width, height)
    t = W._Stage(bridge, (width // 2, height // 2))
    machines = V._machines(t)
    signs, reads = [], []
    for grid in grids:
        key = grid['line']
        if key not in machines or any(machines[key].get(g) != grid['cells'][c]['def']
                                      for c, g in enumerate(GRADES)):
            raise RuntimeError('runtime line differs from rotation plan: ' + key)
        x, z, w, h = grid['rect']
        rect = '%d,%d,%d,%d' % (x, z, w, h)
        bridge.call('jawa/destroy_batch', rects=rect, categories='Plant,Item,Filth,Building')
        bridge.call('jawa/set_roof_batch', ops='None:' + rect)
        V._floor(t, V.FACTORY_FLOOR, x, z, w, h)
        for cell in grid['cells']:
            cell['thingId'] = V._build(t, cell['def'], cell['x'], cell['z'], rot=cell['rotation'])
        signs.append(reviewmap.sign_book(x, z, grid['key'], key + ' rotations',
                     look='Columns west to east: Wrecked, Kludged, Refurbished, Original. '
                          'Rows south to north: south, east, north, west facing.',
                     do='Compare each facing and grade; original stations remain in the middle.',
                     decide='Broken wreck; barely working kludge; competent wrong-technology repair; new Original.'))
        human = bridge.call('jawa/spawn_pawn', kindDef='Colonist', x=x, z=z + h - 1, count=1, faction='player')
        if not human.get('success'):
            raise RuntimeError('no human scale reference at ' + key + ': ' + str(human))
        reads.append({'line': key, 'things': bridge.call('jawa/list_things', rect=rect), 'human': human})
        print('STAGED', grid['key'], key, flush=True)
    # Add directly: reviewmap.place_signs would erase the original eight station books.
    sign_result = bridge.call('jawa/review_sign', action='place', ops='\n'.join(signs))
    if sign_result.get('refused') or sign_result.get('success') is False:
        raise RuntimeError('rotation labels refused: ' + str(sign_result))
    bridge.call('rimworld/pause_game', pause=True)
    saved = reviewmap.save_keeper(bridge, save)
    if not saved.get('ok'):
        raise RuntimeError('rotation walk save was not verified: ' + str(saved))
    record = {'save': saved, 'map': info, 'grids': grids, 'reads': reads, 'signs': sign_result,
              'original_walk': str(out / 'main_walk/walk_build.json')}
    (out / 'rotation_walk.json').write_text(json.dumps(record, indent=2) + '\n')
    print('BUILT', save, 'with', len(grids), 'rotation grids and original stations 1-8')
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', type=Path, help='write the offline 250x250 plan; drive no game')
    p.add_argument('--out', type=Path, help='live evidence folder; requires authorized game control')
    p.add_argument('--save', default='WRECKEDMACHINES_REDRAW_20261213')
    a = p.parse_args()
    if a.plan:
        a.plan.parent.mkdir(parents=True, exist_ok=True)
        a.plan.write_text(json.dumps(plan(250, 250), indent=2) + '\n')
        print('PLANNED 19 rotation grids; no game driven')
        return 0
    if not a.out:
        p.error('give --plan or --out')
    return stage(a.out, a.save)


if __name__ == '__main__':
    raise SystemExit(main())
