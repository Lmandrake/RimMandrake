#!/usr/bin/env python3
"""Build/rehearse a mod's saved quiet range on a named free game.

  range_live.py rehearse UtilityCreatures --game Steve1
  range_live.py check UtilityCreatures
  range_live.py unrun UtilityCreatures --why 'game has another mod list'
  range_live.py plant-fire Ignition --game Steve1

Scene modules expose stage(session, bay) and read(session, staged), with separate
readings for every bar. Live-gate authorizes rehearsal after the offline cards
and plan; visits additionally require every current original saved fixture and scenario attempt.
No mod verdict is written by rehearsal.
"""
import argparse
import copy
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

import scene_range as R
import range_maps as M
from range_map_driver import MapSlotsMixin

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / 'rimflow'))


def config(root, mod):
    import re
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', mod):
        raise R.RangeFault('invalid mod name: ' + mod)
    path = Path(root) / 'design' / 'concepts' / mod / 'version' / 'range.json'
    return R.validate(json.loads(path.read_text(encoding='utf-8')))


def range_mods(root, mod, spec):
    """The mod folders the range loads: the mod's own folder, or, for a mod built inside other mods' folders
    (design/concepts/<Mod>/code_home.json), the folder of each home; then each scene's needs_mods. A homed mod has no
    package of its own, and scene.open resolves only mod folders (DirectSun, 2026-12-12: MOD_NOT_LOADED: DirectSun)."""
    import rerun_relation
    homes = None if (Path(root) / 'src' / 'RimMandrake' / mod).is_dir() else rerun_relation.code_homes(mod, str(root))
    own = [h['folder'].rstrip('/').rsplit('/', 1)[-1] for h in homes] if homes else [mod]
    return own + sorted({name for row in spec['scenes'] for name in row.get('needs_mods', [])} - set(own))


def local_mod_dirs(root, mod, spec):
    """Source folders of the local mods a range loads: the mod, its small list's tier and `also`, and each scene's needs_mods."""
    import xml.etree.ElementTree as ET
    import modset_builder
    root = Path(root)
    small = json.loads((root / 'design' / 'concepts' / mod / 'version' / 'small_list.json').read_text(encoding='utf-8'))
    want = set(small.get('also') or {})
    tier = modset_builder.tier_def(small.get('tier')) if small.get('tier') else None
    want |= set((tier or {}).get('want') or [])
    want |= {p for row in spec.get('scenes', []) for p in row.get('needs_mods', [])}
    # A mods__ tier read without the installed list keeps its tokens (dots as underscores): match both spellings.
    want = {modset_builder.mods_token(str(p)) for p in want}
    folders = {root / 'src' / tier_dir / mod for tier_dir in ('RimMandrake', 'RimStarWars', 'RimUtinni')
               if (root / 'src' / tier_dir / mod).is_dir()}
    for about in sorted(root.glob('src/*/*/About/About.xml')):
        pid = (ET.parse(about).getroot().findtext('packageId') or '').strip()
        if pid and modset_builder.mods_token(pid) in want:
            folders.add(about.parent.parent)
    return sorted(folders)


def preparation_paths(root,spec):
    """Exact optional source preparation inputs, before importing its module."""
    prep=spec.get('preparation')
    if prep is None:return []
    if not isinstance(prep,dict) or set(prep)!={'module','inputs'} or not isinstance(prep['inputs'],list):
        raise R.RangeFault('preparation names its module and explicit repository inputs')
    root=Path(root).resolve();out=[]
    for rel in [prep['module'],*prep['inputs']]:
        if not isinstance(rel,str) or not rel or Path(rel).is_absolute() or '..' in Path(rel).parts:
            raise R.RangeFault('preparation input must stay in the repository: '+str(rel))
        path=root/rel
        try:path.resolve().relative_to(root)
        except ValueError:raise R.RangeFault('preparation input leaves the repository: '+rel)
        if not path.is_file():raise R.RangeFault('preparation input is absent: '+rel)
        out.append(path)
    if out[0].suffix!='.py':raise R.RangeFault('preparation module must be a Python file')
    return out


def shared_paths(root):
    root = Path(root)
    utils = root / 'src/RimMandrake/Utils'
    bridge = root / 'src/RimMandrake/bridgetools/JawaBench.BridgeTools'
    return ([utils / name for name in ('scene_range.py','range_live.py','range_maps.py','range_map_driver.py',
                                      'scene.py','scene_names.py','scene_world.py','stage_map.py','scene_stations.py')]
            + [bridge / name for name in ('JawaBenchRangeTools.cs','JawaBenchSocietyTools.cs','JawaBenchMapTools.cs',
                                         'JawaBenchMapInfoTools.cs','JawaBenchCalmProfile.cs','JawaBenchRangeMapCore.cs')])


def scene_fingerprints(root, mod, spec):
    return {row['name']: input_hash(root, mod, spec, scene_name=row['name']) for row in spec['scenes']}


def input_hash(root, mod, spec, *, scene_name=None):
    """Hash repository inputs, including patches and assemblies of small-list local mods."""
    import scene
    root = Path(root)
    base = root / 'design' / 'concepts' / mod / 'version'
    paths = {base / name for name in ('range.json', 'live_plan.md', 'locked_bars.json')}
    prep_paths=preparation_paths(root,spec)
    paths.update(prep_paths)
    if prep_paths:
        imports=scene.scene_imports(str(prep_paths[0]),str(root))
        if imports[2]:raise R.RangeFault('preparation imports unread: '+'; '.join(imports[2]))
        paths.update(Path(p) for p in imports[0])
    small = base / 'small_list.json'
    paths.add(small)
    # Def XML and source stamps of the local mods the range loads: a loaded local mod can patch a held def or its
    # policy. A mod the range never loads cannot (2026-12-11: Leaning Scrub XML made Utility Creatures' range stale).
    for folder in local_mod_dirs(root, mod, spec):
        paths.update(folder.rglob('*.xml'))
        paths.update(folder.rglob('*.srchash'))
    for row in spec['scenes']:
        if scene_name is not None and row['name'] != scene_name:
            continue
        for relative in [row['module'], *row.get('scene_inputs', [])]:
            module = root / relative
            paths.add(module)
            imports = scene.scene_imports(str(module), str(root))
            paths.update(Path(p) for p in imports[0])
            if imports[2]:
                raise R.RangeFault('scene imports unread: ' + '; '.join(imports[2]))
    paths.update(shared_paths(root))
    if mod == 'Ignition':
        paths.add(root / 'src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_blast_show.py')
    # Stable logical names, so two clones read the same fingerprint.
    import hashlib
    h = hashlib.sha256()
    if spec.get('maps'):
        try:h.update(json.dumps(M.configuration(spec),sort_keys=True,separators=(',',':')).encode())
        except ValueError as ex:raise R.RangeFault(str(ex)) from ex
    for path in sorted(paths):
        h.update(path.relative_to(root).as_posix().encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def mod_list_stamp(status):
    rows = status.get('activeMods') or []
    if (status.get('success') is not True or status.get('restartRequired') is not False
            or status.get('loadedSessionMatchesActive') is not True
            or not isinstance(status.get('loadedSessionHash'), str)
            or not status['loadedSessionHash'] or len(rows) != status.get('activeModCount') or not rows
            or any(not row.get('packageId') or row.get('loadedInSession') is not True
                   or type(row.get('activeLoadOrder')) is not int for row in rows)):
        raise R.RangeFault('loaded mod list unread or differs from configured list')
    ordered = sorted(rows, key=lambda row: row['activeLoadOrder'])
    if [row['activeLoadOrder'] for row in ordered] != list(range(len(rows))):
        raise R.RangeFault('loaded mod order unread')
    packages = [row['packageId'].lower() for row in ordered]
    return dict(hash=R.fingerprint([], packages), packages=packages, loaded_session_hash=status['loadedSessionHash'])


def runtime_mod_list(game):
    import scene
    _, _, letter = scene._game_key(game)
    import scene_world
    world = scene.WORLD or scene_world.RealWorld()
    client = world.connect(letter)
    try:
        return mod_list_stamp(client.call('rimworld/get_mod_configuration_status', {}))
    finally:
        client.close()


def put_back_standalone_settings(game):
    """Before the range's session opens: settings written outside a session (a chain run by hand, a probe) leave entries
    in the game's deviation record, and the record then belongs to 'standalone settings': every settings write of the
    range's session is refused NOT_THE_DRIVER, so each foil of the scenes reads UNMEASURED (measured 2026-12-12 on
    ArchSmall: five foils of a 17-minute diagnostic rehearsal; ArchBig the same morning). The entries are put back
    (jawa/mod_settings_field action=revert: each field returns to its value before the standalone write), and the
    record must then read empty. A record that cannot be read is left to the session, which names it."""
    import scene
    _, _, letter = scene._game_key(game)
    import scene_world
    world = scene.WORLD or scene_world.RealWorld()
    client = world.connect(letter)
    try:
        out = client.call('jawa/mod_settings_field', {'action': 'deviations'})
        if not isinstance(out, dict) or out.get('success') is not True:
            return
        entries = (out.get('deviation') or {}).get('entries') or []
        if not entries:
            return
        back = client.call('jawa/mod_settings_field', {'action': 'revert'})
        left = (back.get('deviation') or {}).get('entries') if isinstance(back, dict) else None
        if not isinstance(back, dict) or back.get('success') is not True or left != []:
            raise R.RangeFault('standalone settings writes stand in the deviation record and could not be put back: '
                               + json.dumps(back, default=str)[:300])  # cut-ok: a message that a person reads
        print('NOTE put back %d standalone settings write(s) before the range opened: %s' % (
            len(entries), ', '.join(sorted({str(e.get('target')) for e in entries}))[:300]), flush=True)  # cut-ok: a note that a person reads
    finally:
        client.close()


def def_census(call, spec):
    names = sorted(set(spec.get('defs', [])) | {'TerrainDef/Granite_Rough', 'ThingDef/Wall', 'ThingDef/BlocksGranite'})
    values = []
    for at in range(0, len(names), 100):
        out = call('jawa/get_defs', defs=';'.join(names[at:at+100]), deep=True, limit=100)
        if out.get('notFound') or len(out.get('defs', [])) != len(names[at:at+100]) or any(row.get('found') is not True for row in out.get('defs', [])):
            raise R.RangeFault('held range defs could not be read: ' + str(out.get('notFound')))
        values.extend(out['defs'])
    return R.fingerprint([], values)



def runtime_defs(game, spec):
    import scene
    import scene_world
    _, _, letter = scene._game_key(game)
    world = scene.WORLD or scene_world.RealWorld()
    client = world.connect(letter)
    try:
        return def_census(lambda tool, **args: client.call(tool, args), spec)
    finally:
        client.close()


def bay_fingerprints(root, mod, spec):
    """-> {scene: hash of the scene's own inputs}: its range.json row, its module and scene_inputs, and their repository
    imports that lie outside the shared harness (Utils, bridgetools). A change here restages that bay into the standing
    save; a change of the shared harness, a def or the plan restages none (Standing saves on the page)."""
    import hashlib
    import scene
    root = Path(root)
    shared = (root / 'src/RimMandrake/Utils', root / 'src/RimMandrake/bridgetools')
    out = {}
    for row in spec['scenes']:
        h = hashlib.sha256(json.dumps(row, sort_keys=True, separators=(',', ':')).encode())
        paths = set()
        for relative in [x for x in [row.get('module'), *row.get('scene_inputs', [])] if x]:
            module = root / relative
            paths.add(module)
            imports = scene.scene_imports(str(module), str(root))
            if imports[2]:
                raise R.RangeFault('scene imports unread: ' + '; '.join(imports[2]))
            paths.update(Path(p) for p in imports[0])
        for path in sorted(paths):
            if any(str(path).startswith(str(s) + os.sep) for s in shared):
                continue
            h.update(path.relative_to(root).as_posix().encode())
            h.update(path.read_bytes())
        out[row['name']] = h.hexdigest()
    return out


def map_sizes(spec, save):
    """-> {map slot name or None: (width, height)} of the saved range: the slots' declared sizes, or the size its save's
    stage record names (scene_stations, written at each range save). An unread size is left out."""
    if spec.get('maps'):
        return {slot['name']: tuple(slot['size']) for slot in spec['maps']}
    try:
        import rmpaths
        meta = json.loads(Path((rmpaths.rm_win if os.name == 'nt' else rmpaths.rm_str)(
            'scratch', 'scene_stages', 'made', str(save) + '.json')).read_text())
        return {None: tuple(meta['size'])}
    except (OSError, ValueError, KeyError, TypeError, ImportError):
        return {}


def standing_reason(root, mod, spec, previous, game, loaded, sizes, asked=None):
    """-> (reason, evidence) of the closed list that takes the standing save, or None: the save stands. Puts the save
    in `game`'s saves folder when it stands in another game of this machine. Refuses (RangeFault) a save whose bytes
    differ from its record or that is gone: a change with no record, which a person names with --rebuild."""
    import range_saves
    import shutil
    if asked:
        return asked
    doc = range_saves.read(root, mod)
    row = range_saves.entry(doc, previous['save'])
    if row and row.get('pending'):
        return row['pending']['reason'], row['pending'].get('evidence') or ''
    saved = previous['saved']
    here = range_saves.game_saves_dir(game)
    if here is None:
        raise R.RangeFault('%s is a game of the other machine; rehearse there' % game)
    local = here / (previous['save'] + '.rws')
    if previous.get('game') != game and not local.is_file():
        source = range_saves.game_saves_dir(previous['game']) if previous.get('game') else None
        if source is None or not (source / local.name).is_file():
            raise R.RangeFault('the standing save %s stands in %s, which this machine cannot reach; rehearse on %s, or '
                               'rehearse here with --rebuild <reason> --evidence "<seen>"' % (local.name, previous.get('game'),
                                                                                             previous.get('game')))
        shutil.copyfile(source / local.name, str(local) + '.part')
        os.replace(str(local) + '.part', local)
    if not local.is_file():
        raise R.RangeFault('the standing save %s is gone from %s\'s saves: a change with no record. REPAIR: put it back '
                           '(range_saves.py show %s names its copies), or rehearse with --rebuild <reason> --evidence '
                           '"<seen>"' % (local.name, game, mod))
    if range_saves.file_sha(local) != saved.get('sha256'):
        raise R.RangeFault('the standing save %s differs from its record: a change with no record. REPAIR: rehearse with '
                           '--rebuild <reason of the closed list> --evidence "<seen>", or put the recorded save back'
                           % local)
    recorded = save_mod_ids(local)
    missing = sorted(set(recorded or []) - {str(x).lower() for x in loaded.get('packages') or []})
    placement = R.stable_layout(spec, R.saved_bays(spec, previous), sizes)[1]
    return range_saves.rebuild_reason(dict(missing_mods=missing, placement=placement))


def needs_rebuild(previous, current, loaded, *, provenance_only=False):
    return (not previous or (not provenance_only and previous.get('fingerprint') != current)
            or not previous.get('saved', {}).get('confirmed') or previous.get('loaded_mods') != loaded)


def save_mod_ids(save):
    """-> the package ids a RimWorld save records in its header (lower case), or None when the header holds no list."""
    import re
    with open(save, 'rb') as f:
        head = f.read(262144).decode('utf-8', 'replace')
    block = re.search(r'<modIds>(.*?)</modIds>', head, re.S)
    if not block:
        return None
    return [x.strip().lower() for x in re.findall(r'<li>([^<]*)</li>', block.group(1))]


def stage_has_room(meta, save, size, active=None):
    """The empty stage save can be reused: it exists, its record has room and the proof of a storm-free tile, and, when
    `active` (the loaded list's package ids) is given, every mod that the save records is loaded. The stage record is one for the machine and each game keeps
    its own Saves, so a save made under another list passes the record: its load is then refused (measured 2026-12-12,
    ArchSmall, RM_Range_DirectSun_EMPTY: '10 mod(s) recorded by the save are not currently active')."""
    try:
        import scene_stations
        import stage_map
        stage = json.loads(Path(meta).read_text())
        if not (Path(save).is_file() and stage.get('schema') == scene_stations.SCHEMA and stage.get('kind') == 'settlement'
                and len(stage.get('size', [])) == 2 and all(type(n) is int and n >= size for n in stage['size'])):
            return False
        # The make writes the proof of its site rules (stage_map.stage_proof: the storm classes its tile was checked
        # against, the settled clear sky). A record without a part of it may stand under a lightning storm that never
        # ends, or may have been saved under rain: it is made again (measured 2026-12-13, ArchSmall, tiles 90022 and
        # 24694: the null run read SITE on such a stage, and the next rehearsal loaded the second one again).
        if any(stage.get(key) != value for key, value in stage_map.stage_proof().items()):
            return False
        if active is None:
            return True
        recorded = save_mod_ids(save)
        return recorded is not None and set(recorded) <= {str(x).lower() for x in active}
    except (OSError, ValueError, TypeError):
        return False


def empty_stage_reusable(game, save, size, active=None):
    import game_instance
    import game_paths
    import rmpaths
    letter = game_instance.check_name(game)
    config_path = game_instance.mods_config(letter)
    native = config_path if os.name == 'nt' else game_paths.win_to_wsl(config_path)
    fixture = Path(native).parent.parent / 'Saves' / (save + '.rws')
    root = rmpaths.rm_win if os.name == 'nt' else rmpaths.rm_str
    meta = Path(root('scratch', 'scene_stages', 'made', save + '.json'))
    return stage_has_room(meta, fixture, size, active=active)


def record_path(mod):
    return R.record_dir(mod) / 'rehearsal.json'


def probes_path(record):
    return Path(record).with_name('probes.jsonl')


def log_probe(record, scene, out):
    """Append one `--scene` rehearsal (a probe of one scene on the game) to the probe log beside the main record."""
    row = dict(scene=scene, at=out.get('at'), state=out.get('state'), faults=list(out.get('faults') or []),
               game=out.get('game'))
    with open(probes_path(record), 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, sort_keys=True) + '\n')


def read_probes(record):
    try:
        with open(probes_path(record), encoding='utf-8') as f:
            return [json.loads(line) for line in f if line.strip()]
    except (OSError, ValueError):
        return []


def unprobed(last, probes):
    """Rule 3 of fast diagnosis (design/specs/2026-12-15-scene-telemetry/boundary.md): a fix is proven on the game by a
    probe of its scene before the next full pass. -> one line per scene of the last full record's fault list that has
    no clean `--scene` probe since that record (empty: the full pass may run). Danger: a fix proven only by the next
    full pass took 185 to 440 minutes on LeaningScrub (2026-12-13/14), against about 10 for a probe."""
    at = (last or {}).get('at')
    out = []
    for scene in sorted({row.get('scene') for row in (last or {}).get('fault_list') or [] if row.get('scene')}):
        mine = [p for p in probes if p.get('scene') == scene and isinstance(p.get('at'), (int, float))
                and isinstance(at, (int, float)) and p['at'] > at]
        if not mine:
            out.append('%s: no probe of the scene since the pass that faulted it' % scene)
            continue
        newest = max(mine, key=lambda p: p['at'])
        if newest.get('state') != 'PARTIAL' or newest.get('faults'):
            out.append('%s: its newest probe still faults (%s): %s' % (scene, newest.get('state'),
                                                                      '; '.join(newest.get('faults') or [])[:300]))  # cut-ok: a refusal line read once; probes.jsonl keeps the faults whole
    return out


def summary_path(root, mod):
    return Path(root) / 'design' / 'concepts' / mod / 'version' / 'range_rehearsal.json'


def gate_summary(record):
    """The fields live-gate reads, small enough to commit: the full record (up to 9 MB) stays on the game's machine."""
    keep = ('schema', 'mod', 'fingerprint', 'state', 'at', 'written', 'game', 'command', 'rehearsal_speed',
            'selected_scene', 'why','time_scope', 'fault_list', 'stopped', 'scene_fingerprints', 'cast_fixture')
    out = {k: record[k] for k in keep if k in record}
    if isinstance(record.get('loaded_mods'), dict):
        out['loaded_mods'] = {'hash': record['loaded_mods'].get('hash')}
    if isinstance(record.get('saved'), dict):
        out['saved'] = {k: record['saved'][k] for k in ('save', 'confirmed', 'sha256', 'defs', 'path','maps','time_scope') if k in record['saved']}
    for k in ('null', 'null_before_save', 'null_before_first_scene', 'null_after_final_load'):
        if isinstance(record.get(k), dict):
            out[k] = {field:record[k][field] for field in ('state','map_ids','interferers','positions') if field in record[k]}
    scenes = {}
    for name, row in (record.get('scenes') or {}).items():
        row = row if isinstance(row, dict) else {}
        # The gate reads only that evidence exists; the whole evidence stays in the game machine's full record.
        readings = {bar: {'value': r.get('value'), 'evidence': str(r.get('evidence') or '')[:200]}  # cut-ok: gate summary
                    for bar, r in (row.get('readings') or {}).items() if isinstance(r, dict)}
        scenes[name] = {k: v for k, v in (('state', row.get('state')), ('wall_seconds', row.get('wall_seconds')),
                                          ('null_after_load', {key:value for key,value in (row.get('null_after_load') or {}).items() if key in ('state','map_ids','interferers','positions')}),
                                          ('readings', readings)) if v is not None}
    out['scenes'] = scenes
    if isinstance(record.get('staged'), dict):
        out['staged'] = {name: {} for name in record['staged']}
    return out


def fault_lines(record):
    """-> the rehearsal's whole fault list, one line each, for the run that repairs them all at once."""
    rows = record.get('fault_list') or []
    out = ['%d fault(s) in one pass%s' % (len(rows), '; STOPPED (%s): %s' % (
        'poisoned' if (record.get('stopped') or {}).get('poisoned') else 'stop', record['stopped']['why'])
        if record.get('stopped') else '')]
    for row in rows:
        out.append('  #%d %-7s %-16s %-24s %s%s' % (row['id'], row['class'], row['phase'], row.get('scene') or '-',
                                                   'independent' if row['independent'] else 'after #' + ',#'.join(map(str, row['after'])),
                                                   ': ' + str(row['why'])[:400]))  # cut-ok: a line that a person reads; the record keeps the whole text
    return '\n'.join(out)


def write_record(root, mod, path, record):
    """Write the game machine's full record and the committed summary beside the mod's range.json."""
    record = dict(record, written=time.time())
    R.atomic_record(path, record)
    R.atomic_record(summary_path(root, mod), gate_summary(record))


def newest_record(root, mod):
    """The newer of this machine's full record and the repo summary; FileNotFoundError when neither exists."""
    rows = []
    for path in (record_path(mod), summary_path(root, mod)):
        try:
            rows.append(json.loads(Path(path).read_text(encoding='utf-8')))
        except FileNotFoundError:
            pass
    if not rows:
        raise FileNotFoundError(2, 'no rehearsal record here or in the repo', str(summary_path(root, mod)))
    return max(rows, key=lambda r: float(r.get('written') or r.get('at') or 0) if isinstance(r, dict) else 0)


def saved_file_matches(saved):
    import hashlib
    import game_paths

    path = saved.get('path')
    digest = saved.get('sha256')
    if not path or not digest:
        return False
    native = path if os.name == 'nt' else game_paths.win_to_wsl(path)
    return hashlib.sha256(Path(native).read_bytes()).hexdigest() == digest


def port_path(mod):
    return ('port the live plan to the range: write design/concepts/%s/version/range.json and the adapter module it '
            'names (src/RimMandrake/rimflow/roles/builder.md, the range and the rehearsal), then '
            'python3 src/RimMandrake/Utils/range_live.py rehearse %s --game <free-game>' % (mod, mod))


def read_gate(root, mod, plan=None, *, check=None, purpose='acceptance', scene_name=None):
    command = 'python3 src/RimMandrake/Utils/range_live.py rehearse %s --game <free-game>' % mod
    try:
        if purpose not in ('acceptance','visit') or (purpose=='visit' and check is not None):
            return dict(state='REFUSED',why=['unknown or incompatible range reading purpose'],path=command)
        try:
            spec = config(root, mod)
        except FileNotFoundError as exc:
            if Path(str(exc.filename)).name != 'range.json':
                raise
            return dict(state='REFUSED', why=['no range.json: the live plan is not ported to the range'],
                        path=port_path(mod))
        missing = sorted({s['module'] for s in spec['scenes'] if s.get('module')
                          and not (Path(root) / s['module']).exists()})
        if missing:
            return dict(state='REFUSED', why=['adapter module absent: ' + ', '.join(missing)], path=port_path(mod))
        import live_plan
        scenarios = live_plan.parse((Path(root) / 'design' / 'concepts' / mod / 'version' / 'live_plan.md').read_text(encoding='utf-8'))['scenarios']
        actual = {row['name']: set(row['bars']) for row in scenarios}
        declared = {row['name']: set(row['bars']) for row in spec['scenes']}
        if actual != declared:
            return dict(state='REFUSED', why=['range scene bars differ from the live plan'], path=command)
        if plan is not None:
            names = set((plan.get('runs') or {}).values())
            if names != {s['name'] for s in spec['scenes']}:
                return dict(state='REFUSED', why=['range scenes differ from the live plan'], path=command)
        selection=None
        if check is not None:
            registered={name for scene in scenarios for name in scene.get('runs',[])}
            table=json.loads((Path(root)/'design'/'concepts'/mod/'version'/'test_table.json').read_text(encoding='utf-8'))
            if check not in registered or check not in table.get('tests',{}):
                return dict(state='REFUSED',why=['check is absent from the landed live plan or actual table: '+str(check)],path=command)
            bars={row['id'] for row in table.get('bars',[]) if check in row.get('decides',[])}
            selection={scene['name']:[bar for bar in scene['bars'] if bar in bars] for scene in spec['scenes']}
            selection={name:values for name,values in selection.items() if values}
            if not bars or {bar for values in selection.values() for bar in values}!=bars:
                return dict(state='REFUSED',why=['check has no complete declared bar scope: '+str(check)],path=command)
        current = input_hash(root, mod, spec)
        record = newest_record(root, mod)
        reading = R.record_reading(record, spec, current, selection=selection, purpose=purpose, scene_name=scene_name,
                                   scene_fingerprints=scene_fingerprints(root, mod, spec) if record.get('scene_fingerprints') else None)
        if not record.get('loaded_mods', {}).get('hash'):
            return dict(state='REFUSED', why=['no measured loaded mod list; rehearse again'], path=command)
        if reading['state'] in ('OK','FIXTURE_READY'):
            try:
                matches = saved_file_matches(record['saved'])
            except FileNotFoundError:
                if purpose=='visit':
                    return dict(state='REFUSED',why=['original save bytes unavailable here; run the visit on the game host'],path=command)
                # Acceptance may read the summary on another machine; an actual visit verifies its local save.
                matches = True
                reading['save_check'] = 'the save is on %s\'s machine; the visit checks its hash' % record.get('game')
            if not matches:
                return dict(state='REFUSED', why=['the range save changed; rehearse again'], path=command)
        reading['path'] = command
        return reading
    except FileNotFoundError as exc:
        return dict(state='REFUSED', why=['range or rehearsal absent: ' + str(exc)], path=command)
    except (OSError, ValueError, TypeError, AttributeError, R.RangeFault) as exc:
        return dict(state='COULD NOT LOOK', why=['range could not be read: ' + str(exc)], path=command)


def _log_rows(messages):
    return [(row.get('type', ''), row.get('text', ''), row.get('repeats', 1)) for row in messages]


def _new_log_rows(old, new):
    """The rows of the game's log window `new` that were not in `old`. The window keeps its last rows and counts a
    repeat only when a message follows itself, so the same error logged again later is a new row: rows are told apart
    by place, never by text. `new` is `old` with some oldest rows dropped, its last row's repeats perhaps raised, and new
    rows after; the longest such overlap is taken. With no overlap the whole window is new."""
    for k in range(min(len(old), len(new)), 0, -1):
        tail, head = old[len(old) - k:], new[:k]
        if tail[:-1] == head[:-1] and tail[-1][:2] == head[-1][:2] and head[-1][2] >= tail[-1][2]:
            return ([head[-1]] if head[-1][2] > tail[-1][2] else []) + new[k:]
    return list(new)


def guard_load_tick(session, rows):
    """Hold the range's settings over the tick that a load runs. Game.LoadGame calls TickManager.DoSingleTick() before it
    pauses when Prefs.PauseOnLoad is on, and a load closes the session, which puts a session-scoped hold back: on Steve1
    (rehearsals 51b-53, 2026-12-14) every load let the vines scratch and lash the vine-room cast under shipped settings,
    and the saved range held a downed resident. With no session open, the hold is written standalone before a load of a
    save and reverted when the game has settled paused (selftest_range_load_tick_hold.py). Both the driver's loads and a
    scene's own reloads (scene_modcheck.RangeBridge.reload) go through session._load and session._settle."""
    rows = list(rows or [])
    if not rows or getattr(session, '_load_tick_guarded', False):
        return
    load, settle = session._load, session._settle

    def end_hold():
        if getattr(session, '_load_tick_hold', False):
            session._load_tick_hold = False
            out = session._call('jawa/mod_settings_field', action='revert')
            if not (isinstance(out, dict) and out.get('success') is True):
                raise R.RangeFault('SITE: the load-tick hold was not reverted: ' + str(out)[:300])  # cut-ok: error message

    def held_load(p, where, rec):
        if where and not str(where).startswith('fresh:'):
            session._load_tick_hold = True
            try:
                for row in rows:
                    out = session._call('jawa/mod_settings_field', typeName=row['type'], action='set', field=row['field'],
                                        value=str(row['value']))
                    if not (isinstance(out, dict) and out.get('success') is True):
                        raise R.RangeFault('SITE: the load-tick hold of %s.%s was refused: %s'
                                           % (row['type'], row['field'], str(out)[:300]))  # cut-ok: error message
            except BaseException:
                end_hold()
                raise
        try:
            return load(p, where, rec)
        except BaseException:
            end_hold()
            raise

    def held_settle(p, where):
        try:
            return settle(p, where)
        finally:
            end_hold()

    session._load, session._settle = held_load, held_settle
    session._load_tick_guarded = True


def pair_probes(pawn_ids):
    """The tracks of a speed pair's recorded run: each given pawn's cell (x, z) and job def, written on each tick one changes."""
    import scene_cond
    out = []
    for pid in pawn_ids:
        pid = str(pid)
        pid = pid[6:] if pid.startswith('thing:') else pid
        for field, probe, arg in (('x', 'pawn.pos', 'x'), ('z', 'pawn.pos', 'z'), ('job', 'pawn.job', 'def')):
            out.append(scene_cond.ProbeTrack('%s/%s' % (pid, field), {'p': probe, 'pawn': pid, 'f': arg}))
    return out


def read_pair_rands(path):
    """-> the random states (decimal strings) a --pair-rands file lists, in order; [] when no file is named (a visit that writes none back)."""
    if not path:
        return []
    with open(path, encoding='utf-8') as f:
        return [str(x) for x in json.load(f)]


def open_rand(trace):
    """-> the random state (decimal string) that the open record of a run's trace holds, None when the trace cannot be read."""
    try:
        with open(trace, encoding='utf-8') as f:
            for line in f:
                row = json.loads(line)
                if row.get('rec') == 'open':
                    return str(row['rand']) if row.get('rand') is not None else None
    except (OSError, TypeError, ValueError):
        pass
    return None


class _SingleMapDriver:
    def __init__(self, session, spec, rehearsal_speed="Normal", declared_speeds=None):
        self.s, self.spec = session, spec
        # declared_speeds: {scene name: speed} from scene_speed.declared_speeds (an AGREE record not set aside). It applies only
        # while rehearsal_speed is Normal (an explicit --speed, Normal included, is the caller's order and wins).
        self.declared_speeds = dict(declared_speeds or {})
        self.run_log = []       # one row per s.run of the scene being read: speed, tick_from, tick_to (a visit reports it)
        if session is not None:
            session.range_spec = spec
        self.rehearsal_speed = rehearsal_speed
        self.modules = {}
        self.generated_cast = set()
        self._capture_cast = False
        self.loaded_defs = None
        self.log_seen = []
        self.expected_pins = None
        self.pinned_maps = None
        if session is not None:     # scene_modcheck.RangeBridge.reload hands a re-arm back here
            session.range_pins_rearmed = self._pins_rearmed
            guard_load_tick(session, spec.get('hold_settings'))
        self.active_scene = None
        self._renew_before = 0.0
        self.control_renewals = 0
        self.shipped_settings = {}  # (type, field) -> the value before the range's hold, given back by lift_settings
        self.holding = None  # the rows of the hold while it is on; advance writes them again (a session close puts them back)
        self.bays = {b['name']: b for b in R.layout(spec['scenes'])} if spec.get('scenes') else {}

    def call(self, tool, **args):
        end = time.monotonic() + self.ENTER_WAIT_S
        while True:
            out = self.s._look(tool, **args)
            # a refused call did not run, so it is asked again once the game is entered (ENTER_WAIT_S)
            if not (isinstance(out, dict) and out.get('refused') and 'has not entered this game' in str(out.get('error'))
                    and time.monotonic() < end):
                break
            time.sleep(self.ENTER_POLL_S)
        if not isinstance(out, dict) or out.get('success') is False or out.get('error'):
            raise R.RangeFault('%s%s: %s' % (tool, ' action=%s' % args['action'] if 'action' in args else '', out))
        return out

    # The bridge refuses a quiet-world control until its lifecycle has entered the loaded game; right after a scene's
    # reload one arm was refused so and the whole diagnostic was lost, while minutes later the same game read profile
    # standard/1 (Steve1 2026-12-12). The limit guards a run that waits for ever on a game that never enters; the wait
    # was not measured shorter than about five minutes, so the limit is ten minutes.
    ENTER_WAIT_S = 600.0
    ENTER_POLL_S = 2.0

    def arm_calm(self, spec):
        return self.call('jawa/calm_profile', action='arm', driver=self.s.id, spec=spec)

    def _baseline_errors(self):
        log = self.call('jawa/drain_log', errorsOnly=True, limit=1000)
        if not isinstance(log.get('messages'), list):
            raise R.RangeFault('baseline error census unread')
        self.log_seen = _log_rows(log['messages'])

    def daylight(self):
        """Set the disposable map's real clock to local noon, with no time pin armed (a pin answers the hour of its arm):
        once on the bare map before staging, and once before the range save, so that every load starts at noon. The jump
        simulates nothing; the saved cast is pinned in Wait jobs far longer than a day."""
        def hour():
            out = self.call('jawa/cond_eval', tree=json.dumps({'cmp': [{'p': 'game.hour'}, '>=', 0]}))
            values = out.get('values', [])
            value = values[0].get('pv') if values else None
            if out.get('status') != 'ok' or not isinstance(value, (int, float)):
                raise R.RangeFault('local map hour unread: ' + str(out))
            return value
        before = hour()
        if not 10 <= before < 14:
            clock = self.call('jawa/time_clock')
            ticks = int(clock['ticksGame']) + int(((12 - before) % 24) * 2500)
            out = self.call('jawa/time_set_ticks', ticks=ticks, timeException=True,
                            why='disposable quiet range daylight setup before staging; nothing simulated')
            if out.get('ticksGameAfter') != ticks or not 10 <= hour() < 14:
                raise R.RangeFault('local map hour did not read back daylight')

    def build(self, bays):
        self._baseline_errors()
        import stage_map
        info = self.call('jawa/map_info')
        width, height = int(info['sizeX']), int(info['sizeZ'])
        if any(b['rect'][0] + b['rect'][2] + b['firebreak'] >= width or
               b['rect'][1] + b['rect'][3] + b['firebreak'] >= height for b in bays):
            raise R.RangeFault('range bays do not fit %sx%s; make a larger test map' % (width, height))
        # This is the disposable current test map, held by scene.open. Canonical saves are refused there.
        stage_map.empty_map(self._stage_client(), width, height, lambda line: None)
        for z in range(0, height, 100):
            for x in range(0, width, 100):
                self.call('jawa/set_roof_batch', ops='none:%d,%d,%d,%d' %
                          (x, z, min(100, width-x), min(100, height-z)))
        self.daylight()
        for bay in bays:
            self._walls(bay)
        self.call('jawa/map_commit')
        self.loaded_defs = self.defs()

    def _stage_client(self):
        """The stage_map client for a map held by this driver's open scene session. The companion refuses
        jawa/safe_advance while a session is open (JawaBenchSceneTick.MakeStep: 'a session is open: its driver runs
        jawa/run_until'); stage_map.empty_map runs 2 ticks through it to expire an ended weather condition (05e294865f),
        and that refusal stopped every fresh range in prepare (DirectSun, ArchSmall 2026-12-16). Here those ticks run on
        the session clock; a run that stops short raises, as stage_map._run does."""
        driver = self

        class Client:
            def call(_self, tool, args, check=False):
                if tool == 'jawa/safe_advance' and (args.get('action') or 'start') == 'start':
                    ticks = int(args['ticks'])
                    out = driver.s.run(until=ticks, limit=ticks + 60, speed='Normal')
                    done = out.tick - out.tick_from
                    if out.why != 'hit' or done != ticks:
                        raise R.RangeFault('SITE: the stage clock stopped after %d of %d tick(s): %s' % (done, ticks, out))
                    return {'success': True, 'executed': done}
                return driver.call(tool, **args)
        return Client()

    def _walls(self, bay):
        cells = R.wall_cells(bay)
        # The staging read-back lists at most 50 rows. Every perimeter cell is verified.
        for offset in range(0, len(cells), 50):
            part = cells[offset:offset+50]
            out = self.call('jawa/build_batch', ops=';'.join('Wall:%d,%d' % cell for cell in part),
                            stuff=bay['wall'], faction='none', wipeExisting=False)
            back = out.get('readBack', {})
            made = {(row.get('x'), row.get('z')) for row in back.get('made', [])}
            if back.get('ok') is not True or back.get('rows') != len(part) or made != set(part):
                raise R.RangeFault('bay wall did not read back closed: ' + bay['name'])

    def _clear_rect(self, x, z, w, h):
        """Vanish the pawns and clear the things of a rect of the loaded save, then lay bare stone and lift its roof."""
        import stage_map
        rect = '%d,%d,%d,%d' % (x, z, w, h)
        pawns = self.call('jawa/list_pawns', rect=rect, limit=100000).get('pawns')
        if not isinstance(pawns, list):
            raise R.RangeFault('the pawns of the bay could not be read: ' + rect)
        for pawn in pawns:
            self.call('jawa/pawn_force_incapacitate', pawn=pawn['id'], action='vanish')
        stage_map._clear_band(self._stage_client(), x, z, w, h)
        for cz in range(z, z + h, 100):
            for cx in range(x, x + w, 100):
                self.call('jawa/set_roof_batch', ops='none:%d,%d,%d,%d' % (cx, cz, min(100, x + w - cx), min(100, z + h - cz)))

    def clear_bay(self, scene, bay):
        """A changed scene's bay in the standing save: its inside is emptied, its wall stands, and the scene stages again."""
        self.select_scene(scene) if hasattr(self, 'select_scene') else None
        x, z, w, h = bay['rect']
        self._clear_rect(x + 1, z + 1, w - 2, h - 2)
        self.call('jawa/map_commit')

    def add_bay(self, scene, bay):
        """A new scene's bay in the standing save: its room and firebreak are cleared to bare stone and its wall built;
        no saved bay is touched (scene_range.stable_layout keeps their rooms apart)."""
        self.select_scene(scene) if hasattr(self, 'select_scene') else None
        x, z, w, h = bay['rect']
        ring = bay['firebreak']
        self._clear_rect(x - ring, z - ring, w + 2 * ring, h + 2 * ring)
        self._walls(bay)
        self.call('jawa/map_commit')

    def defs(self):
        return def_census(self.call, self.spec)

    def load(self, save):
        # Rehearsal refreshes the census on the standing save even when definitions changed.
        self._baseline_errors()
        if self.s._insession:
            self.s._end_hand('close', self.s.id)
            self.s._insession = False
        self.s._load({'did': []}, save, self.s._receipt('range.load'))
        self.s._settle({'did': []}, save)
        self.s._arm({'did': []}, self.s.contract, self.s._receipt('range.rearm'))
        self.loaded_defs = self.defs()

    def quiet(self, scene=None):
        self.active_scene = scene
        self.s.range_quiet_down = None  # this arm takes the profile up; a mark left by a broken scene reload ends here
        disturbances = set((scene or {}).get('disturbs', []))
        out = self.call('jawa/range_environment', action='arm', driver=self.s.id, time='time' not in disturbances,
                        temperature='temperature' not in disturbances)
        self._arm_pins(out, ('time' not in disturbances, 'temperature' not in disturbances))
        # a scene's own reload (scene_modcheck.RangeBridge.reload) re-arms these same pins and this quiet profile
        self.s.range_quiet = dict(time=self.expected_pins[0], temperature=self.expected_pins[1],
                                  **({'except': 'weather'} if 'weather' in disturbances else {}))
        ps = self.call('jawa/list_pawns', limit=10000).get('pawns')
        if not isinstance(ps, list):
            raise R.RangeFault('cast needs census unread')
        spec = dict(profile='standard', version=1, clear=False, weather='Clear')
        if 'weather' in disturbances:
            spec['except'] = 'weather'
        held = ps
        if (scene or {}).get('reads_needs'):
            bay = self.bays[scene['name']]
            x, z, w, h = bay['rect']
            if any(not isinstance(p.get('x'), (int, float)) or not isinstance(p.get('z'), (int, float)) for p in ps):
                raise R.RangeFault('cast position unread while releasing the active bay needs')
            held = [p for p in ps if not (x < p['x'] < x+w-1 and z < p['z'] < z+h-1)]
        spec['holdNeeds'] = ','.join(str(p['id']) for p in held)
        calm = self.arm_calm(json.dumps(spec))
        try:M.verify_calm(calm,bool(held),'weather' not in disturbances)
        except ValueError as ex:raise R.RangeFault(str(ex)) from ex

    @staticmethod
    def _armed_maps(out):
        ids = out.get('mapIds')
        if not (isinstance(ids, list) and ids and all(isinstance(i, int) for i in ids)):
            raise R.RangeFault('SITE: range environment armed map ids unread: %s' % str(ids)[:200])  # cut-ok: error message of a raised fault
        return sorted(ids)

    def _arm_pins(self, out, expected):
        """Record the pins an arm read back: expected (time, temperature) and the range maps they were armed on."""
        self.expected_pins, self.pinned_maps = expected, self._armed_maps(out)
        self._pin_renewal_deadline(out)
        if self._pins(out) != expected:
            raise R.RangeFault('range environment pins did not read back')

    def _pins_rearmed(self, out):
        """A scene's own load re-armed the pins (scene_modcheck.RangeBridge.reload): from now on they are read on the maps that
        arm named, which for a save of play are not the range's. The renewal deadline stays as it was: a renewal that fell due
        during the reload still runs at the next call."""
        if self.expected_pins is None:
            return
        self.pinned_maps = self._armed_maps(out)
        if self._pins(out) != self.expected_pins:
            raise R.RangeFault("SITE: range environment pins did not read back after the scene's reload")

    def _pins(self, status):
        """-> (time pinned, temperature pinned on every range map armed). jawa/range_environment's temperaturePinned is of
        the CURRENT map: a scene run that settles a map of its own and stands on it (WreckedMachines' wrecks_in_the_world,
        ArchBig 2026-12-13) read False there while the range map's pin stood, so the pin is read by the armed map ids."""
        held = status.get('temperaturePinnedMapIds')
        if not isinstance(held, list):
            raise R.RangeFault('SITE: range environment pinned map ids unread: %s' % str(held)[:200])  # cut-ok: error message of a raised fault
        return status.get('timePinned'), bool(self.pinned_maps) and set(self.pinned_maps) <= set(held)

    def _pin_renewal_deadline(self, status):
        from datetime import datetime
        try:
            expiry = datetime.fromisoformat(status['expiresUtc'].replace('Z', '+00:00')).timestamp()
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise R.RangeFault('SITE: range environment lease unread') from exc
        remaining = expiry - time.time()
        if remaining <= 0:
            raise R.RangeFault('SITE: range environment pins expired')
        # Renew halfway through the lease the bridge actually granted, rather than
        # guessing another presence timeout. A lost driver still loses its pins.
        self._renew_before = time.monotonic() + remaining / 2

    def refresh_environment(self):
        now = time.monotonic()
        # the gap since the driver's previous call and since the last renewal name an expiry (rehearsal 53, Steve1
        # 2026-12-14: weather_plain read 43 min and stopped 'pins expired during the scene' with no cause named)
        gap, self._last_call_at = now - getattr(self, '_last_call_at', now), now
        if self.expected_pins is None or now < self._renew_before:
            return
        if getattr(self.s, 'range_quiet_down', None):
            # The scene's adapter holds the profile down between the scene's own save and the end of its reload
            # (scene_modcheck.RangeBridge), and the reload arms the pins and the profile again. The renewal stays due
            # and runs at the first call after that. read() refuses a scene that ends with the mark still up.
            return
        before = self.call('jawa/range_environment', action='read')
        if self._pins(before) != self.expected_pins:
            raise R.RangeFault('SITE: range environment pins expired during the scene (%.0f s since the previous driver '
                               'call, %.0f s since the last renewal; %d renewals)'
                               % (gap, now - getattr(self, '_renewed_at', now), self.control_renewals))
        calm = self.call('jawa/calm_profile', action='read')
        if calm.get('armed') is not True:
            raise R.RangeFault('SITE: quiet profile expired during the scene: %s' % json.dumps(
                {k: v for k, v in calm.items() if k not in ('controls', 'notUndone', 'entries')})[:600])  # cut-ok: error message of a raised fault
        after = self.call('jawa/range_environment', action='renew', driver=self.s.id)
        if (self._pins(after) != self.expected_pins
                or self.expected_pins[0] and after.get('absoluteTick') != before.get('absoluteTick')
                or self.expected_pins[1] and after.get('outdoorTemperature') != before.get('outdoorTemperature')):
            raise R.RangeFault('SITE: range environment renewal changed its pins')
        renewed = self.call('jawa/calm_profile', action='renew', driver=self.s.id)
        if renewed.get('armed') is not True:
            raise R.RangeFault('SITE: quiet profile renewal unread')
        self._pin_renewal_deadline(after)
        self.control_renewals += 1
        self._renewed_at = time.monotonic()

    def snapshot(self):
        if self.expected_pins is not None:
            pins = self.call('jawa/range_environment', action='read')
            if self._pins(pins) != self.expected_pins:
                raise R.RangeFault('SITE: range environment pin expired or failed')
        things = self.call('jawa/list_things', limit=100000)
        if things.get('isCompleteList') is not True:
            raise R.RangeFault('range thing census truncated')
        pawns = self.call('jawa/list_pawns', limit=10000)
        hostile = self.call('jawa/list_pawns', faction='hostile', limit=10000)
        weather = self.call('jawa/weather_get')
        log = self.call('jawa/drain_log', errorsOnly=True, limit=1000)
        if not isinstance(pawns.get('pawns'), list) or not isinstance(log.get('messages'), list):
            raise R.RangeFault('range pawn or error census unread')
        rows = _log_rows(log['messages'])
        errors = [kind + ':' + text for kind, text, _ in _new_log_rows(self.log_seen, rows)
                  if kind in ('Error', 'Exception')]
        self.log_seen = rows
        current_weather = weather.get('currentWeather') or weather.get('weather')
        if isinstance(current_weather, dict):
            current_weather = current_weather.get('current')
        if weather.get('readErrors'):
            raise R.RangeFault('weather read errors: ' + str(weather['readErrors']))
        if not isinstance(current_weather, str):
            raise R.RangeFault('range weather unread: ' + str(weather))
        churn = {}
        for group in sorted({row['group'] for row in self.spec.get('churn', [])}):
            out = self.call('jawa/list_things', group=group, limit=100000)
            if out.get('isCompleteList') is not True or not isinstance(out.get('things'), list):
                raise R.RangeFault('range churn census of %s truncated or unread' % group)
            churn[group] = [t['id'] for t in out['things']]
        everywhere = {row['group'] for row in self.spec.get('churn', []) if row['maps'] == 'all'}
        return dict(fires=[t['id'] for t in things['things'] if t.get('def') == 'Fire'],
                    things=[t['id'] for t in things['things']], hostiles=[p['id'] for p in hostile['pawns']],
                    downed=[p['id'] for p in pawns['pawns'] if p.get('downed')], errors=errors, weather=current_weather,
                    churn=churn, churn_ids=sorted(i for g in everywhere for i in churn[g]),
                    positions={row['id']: [row['x'], row['z']] for row in things['things'] + pawns['pawns']
                               if type(row.get('x')) is int and type(row.get('z')) is int})

    def hold_settings(self, rows):
        """Write each held setting and read it back; the first hold of a field keeps its value from before the hold."""
        for row in rows:
            key = (row['type'], row['field'])
            if key not in self.shipped_settings:
                got = self.call('jawa/mod_settings_field', typeName=row['type'], action='get', field=row['field'])
                if 'value' not in got:
                    raise R.RangeFault('held setting %s.%s unread' % key)
                self.shipped_settings[key] = got['value']
            self._write_setting(key, row['value'])
        self.holding = list(rows)

    def lift_settings(self):
        self.holding = None
        for key, value in self.shipped_settings.items():
            self._write_setting(key, value)

    def _write_setting(self, key, value):
        # A write without the session's driver is a standalone write, which the bridge refuses (NOT_THE_DRIVER, Steve1
        # 2026-12-13, rehearsal 47 attempt 7) and whose deviation record would refuse each later write of the session.
        self.call('jawa/mod_settings_field', typeName=key[0], action='set', field=key[1], value=str(value), driver=self.s.id)
        back = self.call('jawa/mod_settings_field', typeName=key[0], action='get', field=key[1]).get('value')
        if str(back).lower() != str(value).lower():
            raise R.RangeFault('SITE: setting %s.%s read back %r, not %r' % (key[0], key[1], back, value))

    def advance(self, ticks):
        # A session close puts the driver's settings back, and the multi-map driver closes the session on each map
        # switch (range_map_driver._select): write the hold again just before the null ticks (rehearsal 48, Steve1).
        for row in self.holding or ():
            self._write_setting((row['type'], row['field']), row['value'])
        out = self.s.run(until=ticks, limit=ticks + 60, speed='Normal')
        if out.why != 'hit' or out.tick - out.tick_from != ticks:
            raise R.RangeFault('SITE: null interval stopped: ' + str(out))

    def save(self, save):
        self.call('rimworld/pause_game', pause=True)
        # A forced-weather condition is scribed into the map. Leave it out of the fixture.
        self.call('jawa/calm_profile', action='leave', driver=self.s.id)
        # Staging runs the real clock past the pinned noon (30000 ticks in WreckedMachines' range: it loaded at 00:12 and
        # its colonists slept). The pins answer the hour of their arm, so they come off before the real hour is read.
        self.call('jawa/range_environment', action='release')
        try:
            self.daylight()
            # A research project that a mod cut from the database stays another's prerequisite, and each CanStartNow (the
            # research alerts, every frame) writes it back into the knowledge table: the saved range then logs 'Could not
            # load reference' at every load (AdvancedPsychicRituals, rehearsal 11). The bridge drops such entries now and
            # again inside the save itself.
            dropped = self.call('jawa/research_bulk', mode='drop_missing')
            if dropped.get('success') is not True or dropped.get('armedAtSave') is not True:
                raise R.RangeFault('SITE: research entries of missing defs not dropped before the save '
                                   '(deploy the bridge companion with research_bulk drop_missing): ' + str(dropped))
            # At 4.3 game days with no name on the player faction, Faction.FactionTick opens the naming dialog: the camera
            # jumps to the green room's map and the game pauses, so each later read lists the wrong map (WreckedMachines,
            # 2026-12-12: tick 258200, staged smelters read gone, the clock stood still). Named, the dialog never opens.
            named = self.call('jawa/name_colony', factionName='Quiet Range', settlementName='Quiet Range')
            rows = named.get('settlements') if isinstance(named, dict) else None
            if named.get('success') is not True or not named.get('factionName') or not rows \
                    or not all(row.get('namedByPlayer') is True for row in rows):
                raise R.RangeFault('SITE: the player faction and settlements were not named before the save: ' + str(named))
            self.call('rimworld/save_game', saveName=save)
        finally:
            self.quiet(self.active_scene)
        import scene_stations
        info = self.call('jawa/map_info')
        stage = scene_stations.Stage(save, 'settlement', (int(info['sizeX']), int(info['sizeZ'])))
        self.s.W.stage_made(save, stage.to_json())
        digest, why = self.s._fixture_sha(save)
        if not digest:
            raise R.RangeFault('saved range not readable: ' + str(why))
        return dict(save=save, confirmed=True, sha256=digest, defs=self.loaded_defs, path=str(Path(self.s._saves) / (save + '.rws')))

    def module(self, scene):
        name = scene['name']
        if name not in self.modules:
            path = ROOT / scene['module']
            module_spec = importlib.util.spec_from_file_location('range_scene_' + name, path)
            module = importlib.util.module_from_spec(module_spec)
            module_spec.loader.exec_module(module)
            self.modules[name] = module
        return self.modules[name]

    def bay_things(self, rect):
        out = self.call('jawa/list_things', rect=','.join(map(str, rect)), limit=100000)
        if out.get('isCompleteList') is not True:
            raise R.RangeFault('range bay thing census truncated')
        return out['things']

    def _renewing_call(self):
        """Wrap the session's call so that each call renews the range pins when they are due. -> the original."""
        original_call = getattr(self.s, '_call', None)
        if original_call is None:
            return None

        def observed_call(tool, **args):
            if tool not in ('jawa/range_environment', 'jawa/calm_profile'):
                self.refresh_environment()
            result = original_call(tool, **args)
            if self._capture_cast and tool == 'jawa/spawn_pawn':
                made = result.get('readBack', {}).get('made') if isinstance(result, dict) else None
                if not isinstance(made, list):
                    raise R.RangeFault('generated cast identity unread')
                for row in made:
                    pawn = row.get('id')
                    if pawn:
                        healed = original_call('jawa/pawn_health', pawn=pawn, action='healAll', confirmDestructive=True)
                        if not isinstance(healed, dict) or healed.get('success') is not True:
                            raise R.RangeFault('cast pawn heal refused: ' + str(pawn))
                        self.generated_cast.add(pawn)
            return result
        self.s._call = observed_call
        return original_call

    def stage(self, scene, bay):
        before = set(self.s._aliases)
        # A range of many bays stages for longer than the pin lease: the stage renews as the read does.
        self._capture_cast = True
        original_call = self._renewing_call()
        try:
            data = self.module(scene).stage(self.s, bay)
        finally:
            self._capture_cast = False
            if original_call is not None:
                self.s._call = original_call
        aliases = {name: value for name, value in self.s._aliases.items() if name not in before}
        rect = bay['rect']
        ids = {value for alias in aliases.values() for value in (alias if isinstance(alias, list) else [alias])}
        things = {row['id']: row for row in self.bay_things(rect) if row['spawned'] and row['id'] in ids} if ids else {}
        defs = sorted({'ThingDef/' + row['def'] for row in things.values()})
        compressible = set()
        for at in range(0, len(defs), 100):
            batch = defs[at:at+100]
            out = self.call('jawa/get_defs', defs=';'.join(batch), fields='saveCompressible', limit=100)
            if (len(out.get('defs', [])) != len(batch)
                    or any(row.get('found') is not True or type(row.get('fields', {}).get('saveCompressible')) is not bool
                           for row in out.get('defs', []))):
                raise R.RangeFault('range save compression flags unread for ' + ', '.join(batch))
            compressible.update(row['defName'] for row in out['defs'] if row['fields']['saveCompressible'])
        locators = {id_: [row['def'], row['x'], row['z']] for id_, row in things.items() if row['def'] in compressible}
        return dict(data=data, aliases=aliases, rect=rect, compressed=locators)

    def clear_hidden(self):
        """Before the range is saved: on every map, the hostiles that map generation hid (in fog, dormant, or held in a
        container such as an ancient cryptosleep casket) and its sleeping or fogged threat structures vanish
        (jawa/kill_hostiles hiddenOnly), and a census of every map then reads none. A scene's own cast stands awake in its cleared bay, so it is never hidden. -> [ids removed]"""
        def hidden(row):
            return bool(row.get('fogged') or row.get('dormant') or row.get('held'))
        removed = []
        for row in self.call('jawa/site_census').get('maps') or []:
            # a threat structure (an insect hive cave on a generated map) goes too when it sleeps or stands in fog
            if any(hidden(h) for h in row.get('hostiles') or []) or row.get('threats'):
                out = self.call('jawa/kill_hostiles', mapId=row['id'], hiddenOnly=True)
                removed += [p.get('id') for p in out.get('killedPawns') or []]
                removed += [b.get('id') for b in out.get('structuresRemoved') or []]
        left = [h.get('id') for row in self.call('jawa/site_census').get('maps') or []
                for h in (row.get('hostiles') or []) + (row.get('threats') or []) if hidden(h)]
        if left:
            raise R.RangeFault('SITE: hidden hostiles stand after the clear, so the range would be saved with them: %s'
                               % ', '.join(map(str, left[:8])))
        return removed

    def settle_cast(self, staged):
        """Lock the staged apparel and clear uncast wildlife on every original range map.

        Generation is healed immediately, before scenes add deliberate wounds or conditions.
        Those authored conditions survive this settling pass and the saved fixture.
        """
        cast = set(self.generated_cast)
        for row in staged.values():
            for value in row.get('aliases', {}).values():
                cast.update(value if isinstance(value, list) else [value])
        removed, locked = [], []
        maps = list(getattr(self, 'slot_maps', {}).values()) or [None]
        active = getattr(self, '_active_map', None)
        try:
            for record in maps:
                if record is not None:
                    self._select(record)
                pawns = self.call('jawa/list_pawns', limit=2147483647).get('pawns')
                if not isinstance(pawns, list):
                    raise R.RangeFault('cast fixture pawn census unread')
                wild = self.call('jawa/destroy_bulk', filter='factionlessAnimals', dryRun=True)
                candidates = wild.get('destroyed')
                if (wild.get('dryRun') is not True or not isinstance(candidates, list)
                        or len(candidates) != wild.get('matchedCount')):
                    raise R.RangeFault('cast fixture wildlife census unread')
                for pawn in candidates:
                    identity = pawn.get('thingId') if isinstance(pawn, dict) else None
                    if not isinstance(identity, str) or not identity:
                        raise R.RangeFault('cast fixture wildlife identity unread: ' + str(pawn))
                    if identity not in cast:
                        self.call('jawa/pawn_force_incapacitate', pawn=identity, action='vanish')
                        removed.append(identity)
                for pawn in pawns:
                    if pawn['id'] not in cast:
                        continue
                    if pawn.get('isMechanoid') is True or pawn.get('intelligence') not in (None, 'Humanlike'):
                        continue
                    try:
                        result = self.call('jawa/lock_apparel', pawn=pawn['id'], all=True, locked=True)
                    except R.RangeFault as exc:
                        if 'has no Pawn_ApparelTracker' in str(exc) or 'wears nothing to lock' in str(exc):
                            continue
                        raise
                    items = result.get('items')
                    if not isinstance(items, list) or any(item.get('isLockedNow') is not True for item in items):
                        raise R.RangeFault('cast fixture apparel lock unread: ' + pawn['id'])
                    locked.append(pawn['id'])
        finally:
            if active is not None:
                self._select(self.slot_maps[active])
        return dict(healed=sorted(self.generated_cast), apparel_locked=locked, wildlife_removed=removed)

    def bind_saved_aliases(self, staged):
        import scene_names

        aliases = dict(staged['aliases'])
        locators = staged.get('compressed', {})
        if locators:
            by_cell = {}
            for thing in self.bay_things(staged['rect']):
                if thing['spawned']:
                    by_cell.setdefault((thing['def'], thing['x'], thing['z']), []).append(thing['id'])

            def resolve(alias, original):
                if original not in locators:
                    return original
                locator = locators[original]
                matches = by_cell.get(tuple(locator), [])
                if len(matches) != 1:
                    raise R.RangeFault(f'{alias}: expected one save-compressed thing at {locator}, found {len(matches)}')
                return matches[0]

            aliases = {name: [resolve(name, id_) for id_ in value] if isinstance(value, list) else resolve(name, value)
                       for name, value in aliases.items()}
        self.s._aliases = aliases
        if aliases:
            scene_names._bind(self.s, self.s._receipt('range.bind'), list(aliases))

    def read(self, scene, staged):
        self.bind_saved_aliases(staged)
        original = self.s.run
        original_call = getattr(self.s, '_call', None)
        hand = getattr(self.s, 'hand', None)
        hand_call = getattr(hand, 'call', None)

        speed = self.rehearsal_speed if self.rehearsal_speed != 'Normal' else self.declared_speeds.get(scene.get('name'), 'Normal')
        self.run_log = []

        # A speed pair (scene_speed_pair.py): record each cast pawn's cell and job on every tick it changes, keep each run's
        # trace path and random state in run_log, and write back the random states of an earlier run, in order, one per run.
        pair = getattr(self, 'pair', None)
        probes = pair_probes((staged.get('data') or {}).get('bay_pawns') or []) if pair else []
        rands = list((pair or {}).get('rands') or [])

        def rehearsal_run(*args, **kwargs):
            if speed != 'Normal':      # at Normal a scene's own speed argument stands
                kwargs['speed'] = speed
            if probes and kwargs.get('record') is None:
                kwargs['record'] = probes
            if rands and kwargs.get('rand') is None:
                kwargs['rand'] = rands.pop(0)
            res = original(*args, **kwargs)
            row = dict(speed=kwargs.get('speed', 'Normal'), tick_from=getattr(res, 'tick_from', None), tick_to=getattr(res, 'tick', None))
            if pair:
                row.update(trace=getattr(res, 'trace', None), rand_written=kwargs.get('rand'), rand_start=open_rand(getattr(res, 'trace', None)))
            self.run_log.append(row)
            return res

        def watch(call):
            def observed_call(tool, **args):
                if tool not in ('jawa/range_environment', 'jawa/calm_profile'):
                    self.refresh_environment()
                return call(tool, **args)
            return observed_call

        compared_before = getattr(self.s, 'compared_arms', None)
        if speed != 'Normal' and self.rehearsal_speed == 'Normal':
            # the speed came from a scene's AGREE record (scene_speed.py): its receipts then carry compared=True
            self.s.compared_arms = {speed.lower()}
        self.s.run = rehearsal_run
        session_call = watch(original_call) if original_call is not None else None
        if session_call is not None:
            self.s._call = session_call
        # RunUntil captures its call at arm time. Its own status polls are the
        # only driver calls during one long uninterrupted clock interval.
        if hand_call is not None:
            hand.call = watch(hand_call)
        try:
            # Readers may annotate nested proof without changing the saved manifest.
            result = self.module(scene).read(self.s, copy.deepcopy(staged['data']))
            down = getattr(self.s, 'range_quiet_down', None)
            if down:
                raise R.RangeFault("SITE: the scene's own save %s was never loaded back: the quiet profile stayed down" % down)
            self.refresh_environment()
            return result
        finally:
            self.s.run = original
            self.s.compared_arms = compared_before
            if session_call is not None:
                self.s._call = original_call
            if hand_call is not None:
                hand.call = hand_call
            current_hand = getattr(self.s, 'hand', None)
            if session_call is not None and getattr(current_hand, 'call', None) is session_call:
                current_hand.call = original_call  # An overlay rearmed the hand during this read.

    def close(self):
        try:
            try: self.lift_settings()  # the shipped values come back even when the run broke mid-scene
            finally: self.call('jawa/range_environment', action='release')
        finally:
            status = self.call('jawa/calm_profile', action='read')
            if status.get('armed') or status.get('awaitingGame'):
                self.call('jawa/calm_profile', action='leave', driver=self.s.id)


class LibraryDriver(MapSlotsMixin,_SingleMapDriver):
    """Keep the original one-map path; opt into explicit saved map slots."""
    def prepare_source(self):
        """Run the plan's optional source preparation and keep its proof for the stages. A map build runs it first; a bay
        staged in place in a standing save (clear_bay, add_bay) builds no map, so it runs it before the bay is staged."""
        prep=self.spec.get('preparation')
        if prep is not None:
            preparation_paths(ROOT,self.spec)
            try:
                module=self.module(dict(name='source_preparation',module=prep['module']))
                proof=module.prepare(self.s,self.spec)
                if not isinstance(proof,dict) or not proof:raise ValueError('source preparation returned no native proof')
                json.dumps(proof,allow_nan=False)
                self.s.range_preparation=proof
            except Exception as exc:
                raise R.RangeFault('source preparation failed before map build: '+type(exc).__name__+': '+str(exc)) from exc

    def build(self,bays):
        self.prepare_source()
        return super().build(bays)

    def clear_bay(self,scene,bay):
        self.prepare_source()
        return super().clear_bay(scene,bay)

    def add_bay(self,scene,bay):
        self.prepare_source()
        return super().add_bay(scene,bay)



def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('verb', choices=['rehearse', 'visit', 'check', 'unrun', 'plant-fire'])
    ap.add_argument('mod')
    ap.add_argument('--game')
    ap.add_argument('--why')
    ap.add_argument('--scene', help='visit this scenario, or rehearse it in a separate diagnostic save')
    ap.add_argument('--rebuild', choices=['load_failed', 'interferer', 'placement', 'mod_list'],
                    help='rebuild the standing save for this reason of the closed list (with --evidence)')
    ap.add_argument('--evidence', help='what was seen that is the --rebuild reason')
    ap.add_argument('--who', default=os.environ.get('RM_SEAT') or 'BENCH', help='who rehearses, for the save\'s change record')
    ap.add_argument('--unprobed-ok', metavar='WHY',
                    help='run a full rehearsal although a scene that faulted in the last full pass has no clean probe '
                         '(--scene) since; the why is recorded')
    ap.add_argument('--speed', choices=['Normal', 'Fast', 'Superfast', 'Ultrafast', 'Step'], default=None,
                    help='the clock of the scenes (rehearse and visit): absent, each scene plays at the speed its scene_speeds.json '
                         'record declares while that record says AGREE and was not set aside, else Normal; given, every scene plays at '
                         'it (a receipt at a speed no record agreed carries no compared mark, so it counts for no bar)')
    ap.add_argument('--pair', action='store_true',
                    help='a speed pair (scene_speed_pair.py; visit): record each cast pawn\'s cell and job on every tick it changes, and put '
                         'each run\'s trace path and random state in the output')
    ap.add_argument('--pair-rands', help='a JSON list of decimal random states (an earlier --pair visit\'s rand_start of each run, in order): '
                                         'written back at the start of the same-numbered run')
    args = ap.parse_args(argv)
    if args.pair_rands and not args.pair:
        ap.error('--pair-rands needs --pair')
    if args.rebuild and not (args.evidence or '').strip():
        ap.error('--rebuild names its --evidence')
    verb = args.verb if args.verb in ('rehearse', 'visit', 'plant-fire') else 'rehearse'
    command = 'python3 src/RimMandrake/Utils/range_live.py %s %s --game %s' % (verb, args.mod, args.game or '<free-game>')
    if args.speed:
        command += ' --speed ' + args.speed
    selected = args.scene if args.verb == 'rehearse' else None
    if args.verb in ('visit', 'rehearse') and args.scene is not None:
        command += ' --scene ' + args.scene
    path = record_path(args.mod)
    standing_path = path.with_name('standing.json')
    read_path = path.with_name('diagnostic.json') if selected is not None else path
    write_path = path.with_name('visit.json') if args.verb == 'visit' else read_path

    def put(target, record):
        # The main record also lands as the repo summary; diagnostic and visit records stay on this machine.
        if target == path:
            write_record(ROOT, args.mod, target, record)
        else:
            R.atomic_record(target, record)
    if args.verb == 'rehearse' and selected is None and path.exists():
        try:
            last = json.loads(path.read_text())
        except ValueError:
            last = None
        owed = unprobed(last, read_probes(path))
        if owed and not (args.unprobed_ok or '').strip():
            # refused before any game call, and the record that names the faults is left as it is
            print(json.dumps(dict(state='REFUSED', command=command, why='PROBE FIRST: ' + '; '.join(owed),
                                  path_to_pass=['python3 src/RimMandrake/Utils/range_live.py rehearse %s --game %s --scene %s'
                                                % (args.mod, args.game or '<free-game>', line.split(':', 1)[0]) for line in owed]
                                  + ['or --unprobed-ok "<why the full pass is the probe>"']), indent=2))
            return 3
        if owed:
            say_owed = 'unprobed faults passed by --unprobed-ok: %s (%s)' % ('; '.join(owed), args.unprobed_ok)
            R.say(say_owed)
    try:
        if args.verb == 'check':
            out = read_gate(ROOT, args.mod)
            print(json.dumps(out, indent=2))
            return 0 if out['state'] == 'OK' else 1
        spec = config(ROOT, args.mod)
        if selected is not None and selected not in {row['name'] for row in spec['scenes']}:
            print(json.dumps(dict(state='UNRUN', command=command, why='unknown range scene: ' + selected), indent=2))
            return 2
        current = input_hash(ROOT, args.mod, spec)
        if args.verb == 'unrun':
            out = dict(state='UNRUN', command=command, why=args.why or 'no rehearsal was run', fingerprint=current,
                       scenes={s['name']: dict(state='UNRUN', command=command, bars=s['bars']) for s in spec['scenes']})
            write_record(ROOT, args.mod, path, out)
            print(json.dumps(out, indent=2))
            return 0
        if not args.game:
            ap.error('--game names the free game')
        if args.speed and args.verb not in ('rehearse', 'visit'):
            ap.error('--speed is for rehearsal and visits only')
        if args.verb in ('rehearse', 'visit', 'plant-fire'):
            import report_cards
            # rehearse makes the standing save, and plant-fire probes the range itself: neither is refused for its absence
            gate = report_cards.live_gate(str(ROOT), args.mod, makes_save=args.verb in ('rehearse', 'plant-fire'))
            if gate['state'] != report_cards.GATE_OPEN:
                raise R.RangeFault('live gate: ' + '; '.join(gate['why']))
            if args.verb == 'visit':
                saved = read_gate(ROOT, args.mod, purpose='visit', scene_name=args.scene)
                if saved['state'] != 'FIXTURE_READY':
                    raise R.RangeFault('saved range: ' + '; '.join(saved.get('why') or ['not complete'])
                                       + '; path to pass: ' + str(saved.get('path') or port_path(args.mod)))
        fingerprints = scene_fingerprints(ROOT, args.mod, spec)
        if selected is not None:
            spec = R.selected_spec(spec, selected)
        import scene
        previous = json.loads(read_path.read_text()) if read_path.exists() else None
        loaded = runtime_mod_list(args.game)
        if args.verb in ('rehearse', 'visit', 'plant-fire'):
            put_back_standalone_settings(args.game)
        rebuild, sizes, bay_fps = None, None, bay_fingerprints(ROOT, args.mod, spec)
        production = args.verb == 'rehearse' and selected is None
        if production:
            # The standing save (Standing saves on the page): it is loaded whatever changed, unless a reason of the
            # closed list takes it. An UNRUN or broken run record never takes it.
            held = json.loads(standing_path.read_text()) if standing_path.exists() else None
            previous = held if R.standing(held) else previous if R.standing(previous) else None
            if previous is not None:
                sizes = map_sizes(spec, previous['save'])
                rebuild = standing_reason(ROOT, args.mod, spec, previous, args.game, loaded, sizes,
                                          (args.rebuild, args.evidence) if args.rebuild else None)
            fresh = previous is None or rebuild is not None
        else:
            fresh = needs_rebuild(previous, current, loaded, provenance_only=args.verb == 'visit') or previous.get('game') != args.game
            if selected is not None and previous and previous.get('selected_scene') != selected:
                fresh = True
            if not fresh:
                try:
                    fresh = not saved_file_matches(previous['saved'])
                except FileNotFoundError:
                    fresh = True
        empty_save = 'RM_Range_' + args.mod + '_EMPTY'
        if fresh:
            previous = None
        if fresh and args.verb == 'visit':
            raise R.RangeFault('saved range is stale or absent; rehearse before visiting')
        if args.verb == 'visit' and runtime_defs(args.game, spec) != previous['saved'].get('defs'):
            print(json.dumps(dict(state='UNRUN', command=command,
                                  why='native definitions changed; rehearse before visiting'), indent=2))
            return 2
        if fresh:
            import stage_map
            bays = M.layout(spec)
            size = max(max(slot['size']) for slot in spec['maps']) if spec.get('maps') else max(
                max(b['rect'][0]+b['rect'][2]+b['firebreak'],b['rect'][1]+b['rect'][3]+b['firebreak']) for b in bays)+R.FIREBREAK
            if not empty_stage_reusable(args.game, empty_save, size, active=loaded.get('packages')) and stage_map.outer(
                    ['make', args.game, '--kind', 'settlement', '--size', str(size), '--save', empty_save]):
                raise R.RangeFault('the empty stage map could not be made')
        base = empty_save if fresh else previous['save']
        # Open without a destructive calm: a pre-existing fault remains observable.
        required = range_mods(ROOT, args.mod, spec)
        with scene.open(args.game, needs={'mods': required, 'map': base}) as session:
            import scene_speed
            declared = {} if args.speed else scene_speed.declared_speeds(ROOT, args.mod)
            driver = LibraryDriver(session, spec, rehearsal_speed=args.speed or 'Normal', declared_speeds=declared)
            if args.pair:
                driver.pair = dict(rands=read_pair_rands(args.pair_rands))
            # Invalidate the old complete record before any live action.
            if args.verb != 'visit':
                starting = dict(state='INCOMPLETE', command=command, fingerprint=current)
                if selected is not None:
                    starting['selected_scene'] = selected
                put(write_path, starting)
            try:
                if args.verb == 'visit':
                    driver.loaded_defs = previous['saved'].get('defs')
                    out = R.visit(driver, spec, current, previous, args.scene, scene_fingerprints=fingerprints if previous.get('scene_fingerprints') else None)
                    # a fast visit that reads a measured claim otherwise than speed 1 sets the scene's speed record aside (scene_speed.py)
                    speed_notes = scene_speed.after_visit(ROOT, args.mod, out, {k: v for k, v in declared.items() if k in (out.get('scenes') or {})})
                    if speed_notes:
                        out['speed_record'] = speed_notes
                elif args.verb == 'plant-fire':
                    R.prepare(driver, spec, None, current)
                    bay = M.layout(spec)[0]['rect']
                    driver.call('jawa/map_fire', action='start', rect='%d,%d,1,1' % (bay[0]+2, bay[1]+2), fireSize=1.0)
                    out = R.null_run(driver, spec['null_ticks'])
                elif selected is not None:
                    out = R.rehearse(driver, spec, current, previous, scene_name=selected)
                else:
                    out = R.rehearse(driver, spec, current, previous, bay_fingerprints=bay_fps, sizes=sizes)
                out.update(game=args.game, command=command, loaded_mods=loaded, scene_fingerprints=fingerprints)
                if args.unprobed_ok:
                    out['unprobed_ok'] = args.unprobed_ok
                if selected is not None and args.verb == 'rehearse':
                    log_probe(path, selected, out)
                if production:
                    import range_saves
                    row = range_saves.record_rehearsal(ROOT, args.mod, out, who=args.who, rebuild=rebuild,
                                                       sizes=sizes or map_sizes(spec, out.get('save')))
                    if row is not None and not row.get('pending'):
                        R.atomic_record(standing_path, dict(out, written=time.time()))
                    out['standing'] = dict(save=out.get('save'), manifest=str(range_saves.manifest_path(ROOT, args.mod)),
                                           pending=(row or {}).get('pending'), rebuild=rebuild)
                if args.verb in ('rehearse', 'visit'):
                    out['rehearsal_speed'] = args.speed or ('per scene: %s' % json.dumps(declared, sort_keys=True) if declared else 'Normal')
                    if isinstance(driver.control_renewals, int):
                        out['control_renewals'] = driver.control_renewals
                put(write_path, out)
                print(json.dumps(out, indent=2))
                print(fault_lines(out), flush=True)
                success = 'PARTIAL' if selected is not None else 'COMPLETE'
                return 0 if out['state'] == success or (args.verb == 'plant-fire' and out['state'] == 'SITE') else 1
            finally:
                driver.close()
    except Exception as exc:
        # A bridge or missing tool is UNRUN, never a fabricated null success.
        out = dict(state='UNRUN', command=command, why=type(exc).__name__ + ': ' + str(exc),
                   scenes={row['name']: dict(state='UNRUN', command=command, bars=row['bars'])
                           for row in (locals().get('spec') or {}).get('scenes', [])})
        if selected is not None:
            out['selected_scene'] = selected
            out['scenes'] = {name: row for name, row in out['scenes'].items() if name == selected}
        put(write_path, out)
        print(json.dumps(out, indent=2))
        return 2


if __name__ == '__main__':
    sys.exit(main())
