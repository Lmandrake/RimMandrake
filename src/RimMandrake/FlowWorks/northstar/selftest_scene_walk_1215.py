"""selftest_scene_walk_1215.py - offline checks of the FlowWorks live-test repairs of the scene walk of 2026-12-15
(design/RimMandrake/scene_walk_FlowWorks_2026-12-15.md). Each case names the planted fault it turns red on.

    python3 src/RimMandrake/FlowWorks/northstar/selftest_scene_walk_1215.py

Cases:
  works_approved_one_source  sc_works_rebuild_turn reads the approved footprints from RM_WorksFootprintMath.ApprovedSpecs,
                             and they equal the <size> of every grade's def. Planted: the scene's old copy (tar refinery
                             2x4) disagrees with the defs, so the case goes red on it.
  raid_scene_stops_on_pause  sc_raid_finds_its_way loads nothing while raid tests are paused: raid_paused_why gives the
                             pause's words for the raid scene, None for a scene with no raid and None when the pause is
                             lifted. Planted: a refusal that always answers None turns the case red.
  film_canal_inside_reach    sc_canal_film_crops fills its 4-notch canal so that, after a day's draw (930 dL a square
                             measured, 0.1 notch; taken as 0.2), the water still stands within one notch of the ground,
                             the film's reach line (RM_FilmMath.MaxDryWallDl, read from the C# source). Red on the old
                             fill of 1.5 m, which started exactly on the line.
  b4_access_alone            live_session --b4 access runs only B4's access generator (sc_ways_out); no flag runs all seven
                             with the dehydration ride; an unknown name refuses. Red on the live_session.py of before
                             2026-12-15 (no b4_wanted).
  v2_phases_alone            validation_v2 --phases X runs the preflight, the site paint and phase X only (sc_canal_fire's
                             claim X10), in suite order; no flag runs every phase; an unknown phase refuses. Red on the
                             validation_v2.py of before 2026-12-15 (no phases_to_run).
  table_commands_run         every stage-6 command of the test table normalises to an argv (sitting_step), carries no
                             shell $(...) (the runners pass argv, so the text reached argparse whole: rc 2 on nine checks),
                             and sc_river names its verb and scene. Red on the table of before 2026-12-15.
  checks_load_their_map      every stage-6 check run by a script that stages on fixed squares or a site names the saved
                             map it loads (--site-save / --site / --save): the current map held earlier runs' pawns (sc_hung_bridge
                             UNMEASURED 4 in 4) or a walk save (the sluice trench was dug among its stations). Red on the
                             table of before 2026-12-15.
  walk_save_closes_dialogs   walk_save.load loads with the mod header ignored, closes each stacked new-faction dialog and
                             stops; a failed load and a close that never empties are problems. Planted: a close that
                             always reports one closed must end as a problem, not loop.
  hung_bridge_b_drafted      sc_hung_bridge drafts pawn b before a's 900-tick order (b wandered off undrafted: UNMEASURED 3 in
                             3 on the calm site). Red on the suspension_bridge_proof.py of before 2026-12-15.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import concept_scenes as C  # noqa: E402

DEFS = HERE.parent / 'Defs/Machinery'
OLD_TABLE = {'RM_PumpingStation': (3, 3), 'RM_DetoxWorks': (3, 3), 'RM_DesalPlant': (4, 3), 'RM_TarRefinery': (2, 4)}


def def_sizes(folder=DEFS):
    """{defName: (w, h)} of every ThingDef under FOLDER, a <size> inherited through Name/ParentName when not its own."""
    import xml.etree.ElementTree as ET
    by_name, defs = {}, []
    for f in sorted(Path(folder).glob('*.xml')):
        for el in ET.parse(f).getroot().iter('ThingDef'):
            sz = el.findtext('size')
            rec = {'parent': el.get('ParentName'), 'size': sz.strip() if sz else None, 'defName': el.findtext('defName')}
            if el.get('Name'):
                by_name[el.get('Name')] = rec
            if rec['defName']:
                defs.append(rec)
    out = {}
    for rec in defs:
        r, seen = rec, 0
        while r and not r['size'] and seen < 10:
            r, seen = by_name.get(r['parent']), seen + 1
        if r and r['size']:
            w, h = re.findall(r'\d+', r['size'])[:2]
            out[rec['defName']] = (int(w), int(h))
    return out


def approved_mismatches(table, sizes):
    """Every (defName, approved, def size) where a graded def of a work disagrees with TABLE."""
    bad = []
    for base, want in table.items():
        for grade in C.WRT_GRADES:
            got = sizes.get('%s_%s' % (base, grade))
            if got != want:
                bad.append(('%s_%s' % (base, grade), want, got))
    return bad


def case_works_approved_one_source():
    sizes = def_sizes()
    real = approved_mismatches(C.WRT_APPROVED, sizes)
    planted = approved_mismatches(OLD_TABLE, sizes)
    ok = not real and len(C.WRT_APPROVED) == 4 and planted
    return ok, 'real build: %d mismatch(es) %s; planted old table: %d mismatch(es)' % (len(real), real[:2], len(planted))


def case_raid_scene_stops_on_pause():
    paused = lambda t, p: 'PAUSED: raid tests wait for the tools'   # noqa: E731
    lifted = lambda t, p: None                                         # noqa: E731
    a = C.raid_paused_why('scene_raid_finds_its_way', refusal=paused)
    b = C.raid_paused_why('scene_fill_front', refusal=paused)
    c = C.raid_paused_why('scene_raid_finds_its_way', refusal=lifted)
    rows = C.RAID_SCENES.get('scene_raid_finds_its_way') or ()
    ok = bool(a) and b is None and c is None and len(rows) == 3
    planted = C.raid_paused_why('scene_raid_finds_its_way', refusal=lifted)   # a pause reader that never sees the pause
    return ok and not planted, 'paused->%r, no-raid scene->%r, lifted->%r, rows=%s' % (a, b, c, rows)


def case_v2_phases_alone():
    import validation_v2 as V2
    one = V2.phases_to_run('X')
    every = V2.phases_to_run(None)
    try:
        V2.phases_to_run('Q')
        refused = False
    except SystemExit:
        refused = True
    ok = one == ('L', 'site', 'X') and every == V2.PHASES and refused
    return ok, 'X->%s, none->%d phases, unknown refused=%s' % (one, len(every), refused)


def film_fill_ok(fill_m, notches=4, draw_notches=0.2):
    src = (HERE.parent / 'Source/RM_FilmMath.cs').read_text(encoding='utf-8')
    rule = re.search(r'MaxDryWallDl\s*=\s*RM_Volume\.UnitsPerLevel', src)
    if not rule:
        raise AssertionError('MaxDryWallDl is no longer one notch: re-read RM_FilmMath.ReachFor')
    below = notches - fill_m / 0.5 + draw_notches          # notches of dry wall at the day's end
    return below <= 1.0 and fill_m <= notches * 0.5


def case_film_canal_inside_reach():
    ok = film_fill_ok(C.FILM_CANAL_FILL_M) and not film_fill_ok(1.5)
    return ok, 'fill %.2f m: inside reach %s; old 1.5 m: %s' % (C.FILM_CANAL_FILL_M, film_fill_ok(C.FILM_CANAL_FILL_M),
                                                                 film_fill_ok(1.5))


def case_b4_access_alone():
    import live_session as LS
    one, every = LS.b4_wanted('access'), LS.b4_wanted('')
    try:
        LS.b4_wanted('acess')
        refused = False
    except SystemExit:
        refused = True
    ok = one == {'access'} and every is None and refused and {n for n, _ in LS.SHARED_GENS} >= {'access'}
    return ok, 'access->%s, none->%s, unknown refused=%s' % (one, every, refused)


TABLE = HERE.parents[3] / 'design/concepts/FlowWorks/version/test_table.json'
MAP_SCRIPTS = {'extension_proof.py': '--site-save', 'suspension_bridge_proof.py': '--site-save', 'live_session.py': '--site',
               'live_sluice_panel_seal.py': '--site-save', 'river_scenes_walk.py': '--site-save',
               'pit_look_1114_live.py': '--save', 'water_one_surface_live.py': '--save'}


def stage6(table=None):
    t = table if table is not None else json.loads(TABLE.read_text(encoding='utf-8'))
    return {k: v for k, v in t['tests'].items() if str(v.get('stage')) == '6'}


def table_problems(rows):
    sys.path.insert(0, str(HERE.parents[1] / 'Utils'))
    import sitting_step as SS
    bad = []
    for k, v in rows.items():
        cmd = v.get('command') or ''
        if '$(' in cmd:
            bad.append((k, 'shell $( in the command'))
            continue
        argv, note = SS.normalize_command(cmd, 'ArchBig', entry=v.get('entry'), out_dir='D:/x/out', out_base='D:/x/o')
        if not argv:
            bad.append((k, 'no argv: %s' % note))
        elif 'river_scenes_walk.py' in cmd and 'go' not in argv:
            bad.append((k, 'river walk with no verb'))
    return bad


def case_table_commands_run():
    rows = stage6()
    bad = table_problems(rows)
    planted = dict(rows)
    k = next(iter(planted))
    planted[k] = dict(planted[k], command='python.exe x.py --out D:/a/b_$(date +%Y%m%dT%H%M%S).json')
    return not bad and table_problems(planted), '%d stage-6 commands, problems %s' % (len(rows), bad[:3])


def map_problems(rows):
    bad = []
    for k, v in rows.items():
        cmd = v.get('command') or ''
        for script, flag in MAP_SCRIPTS.items():
            if script in cmd and (flag + ' ') not in cmd:
                bad.append((k, script, flag))
    return bad


def case_checks_load_their_map():
    rows = stage6()
    bad = map_problems(rows)
    seen = sorted({s for v in rows.values() for s in MAP_SCRIPTS if s in (v.get('command') or '')})
    planted = {'x': {'command': 'python.exe src/RimMandrake/FlowWorks/northstar/suspension_bridge_proof.py --only posts,under'}}
    return not bad and len(seen) == len(MAP_SCRIPTS) and map_problems(planted), 'scripts %s, problems %s' % (seen, bad[:3])


def case_walk_save_closes_dialogs():
    import walk_save as WS
    def game(load_ok, dialogs):
        left = [dialogs]
        def call(tool, a):
            if tool == 'rimworld/load_game_ready':
                return {'success': load_ok and a.get('ignoreModCompatibility') is True}
            if left[0] is None:
                return {'closedCount': 1}
            n = 1 if left[0] > 0 else 0
            left[0] -= n
            return {'closedCount': n}
        return call
    good = WS.load(game(True, 3), 'S')
    failed = WS.load(game(False, 0), 'S')
    stuck = WS.load(game(True, None), 'S', max_dialogs=5)
    ok = (good['loaded'] and good['dialogsClosed'] == 3 and not good['problem'] and failed['problem']
          and not failed['loaded'] and stuck['problem'] and stuck['dialogsClosed'] == 5)
    return ok, 'good %s, failed %s, stuck %s' % (good['dialogsClosed'], failed['problem'], stuck['problem'])


def case_hung_bridge_b_drafted():
    src = (HERE / 'suspension_bridge_proof.py').read_text(encoding='utf-8')
    body = src[src.index('with V.scope("UND_both"):'):]
    d = body.find('"jawa/set_draft", pawnId=b_, drafted=True')
    o = body.find('"jawa/order_pawn", pawnId=a_')
    return 0 <= d < o, 'set_draft b at %d, order a at %d' % (d, o)


CASES = [case_table_commands_run, case_checks_load_their_map, case_walk_save_closes_dialogs, case_hung_bridge_b_drafted,
         case_works_approved_one_source, case_b4_access_alone, case_film_canal_inside_reach, case_raid_scene_stops_on_pause, case_v2_phases_alone]


def main():
    fails = 0
    for f in CASES:
        try:
            ok, why = f()
        except Exception as e:  # noqa: BLE001
            ok, why = False, 'raised %r' % e
        print('%s %s: %s' % ('PASS' if ok else 'FAIL', f.__name__[5:], why))
        fails += not ok
    print('%d/%d PASS' % (len(CASES) - fails, len(CASES)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
