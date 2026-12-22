#!/usr/bin/env python3
"""A mod's saved test maps stand until a reason of a closed list changes them.

  range_saves.py saves                          each mod under development: its standing saves, or NONE and the REPAIR
  range_saves.py show <Mod>                     the manifest (design/concepts/<Mod>/version/range_saves.json)
  range_saves.py adopt <Mod> --file <rws> --game <Game> --why "<what made it>" [--bay NAME] [--who W]
                     [--native <the path on the game's machine, when --file is a local copy>]
  range_saves.py adopt-sitting <Mod> --game <Game> --why "<the staging run>"   adopt and scan every START sitting save
  range_saves.py restage <Mod> --file <rws> --game <Game> --evidence "<how it was staged again>" [--native <path>]
                     a pending save staged again: its reason of the closed list is the change, the new scan decides
  range_saves.py copy <Mod>                     keep each standing save in the mod folder (a committed gzip), its
                                                durable home and ArchBig's saves
  range_saves.py scan <Mod> [--save NAME] [--record] | scan --file <rws>   the quiet scan (save_scan.py)
  range_saves.py reason <Mod> --save NAME --reason <load_failed|interferer|placement|mod_list> --evidence "<seen>"

The user's order of 2026-12-14 (3:25 PM PST): "Maps should ONLY be modified after creation when there's a reason to do
so". Page: design/specs/2026-12-10-quiet-range/boundary.md, Standing saves. The manifest is the one record of which save
stands for a mod; a rehearsal record (range_live.py) is the record of one run.
His words of 2026-12-21 (1:07 PM PST): "You're keeping all these prepared savegames with the mods themselves so that if
we return to them we start from here, right?" Every adopt keeps a committed gzip of the save in the mod folder
(<version>/range_saves/<save>.rws.gz), unless the gzip is over COMMIT_LIMIT.
"""
import argparse
import datetime
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / 'rimflow'))

SCHEMA = 1
# The closed list: a standing save is rebuilt or changed for one of these and for nothing else.
REASONS = {
    'load_failed': 'the save fails to load or logs a load error',
    'interferer': 'its null run or quiet scan names an interferer',
    'placement': 'a change moves the placement of a bay that exists (the bay is named), or a new bay has no room on the '
                 'saved map',
    'mod_list': 'the mod list of the range changed so that the save cannot load (a mod the save records is not loaded)',
}
# The changes that are no rebuild: the save is made, adopted, or a bay is staged into it.
CHANGES = {'first_make', 'adopted', 'bay_added', 'bay_restaged'}
COMMIT_LIMIT = 50 * 1000 * 1000     # danger: GitHub warns at 50 MB and refuses at 100 MB; a blob stays in every clone
STAGES_DONE = ('passed',)


class SaveFault(ValueError):
    pass


def now():
    return datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(timespec='seconds')


def manifest_path(root, mod):
    return Path(root) / 'design' / 'concepts' / mod / 'version' / 'range_saves.json'


def durable_dir(root, mod):
    return Path(root) / 'design' / 'concepts' / mod / 'version' / 'range_saves'


def read(root, mod):
    """-> the manifest; an empty one when the mod has none. A malformed manifest raises SaveFault (never NONE)."""
    path = manifest_path(root, mod)
    if not path.exists():
        return dict(schema=SCHEMA, mod=mod, saves=[])
    try:
        doc = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as exc:
        raise SaveFault('%s unreadable: %s' % (path, exc)) from exc
    if not isinstance(doc, dict) or doc.get('schema') != SCHEMA or not isinstance(doc.get('saves'), list):
        raise SaveFault('%s is not a schema %d manifest' % (path, SCHEMA))
    return doc


def write(root, mod, doc):
    path = manifest_path(root, mod)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp.%d' % os.getpid())
    tmp.write_text(json.dumps(doc, indent=2) + '\n', encoding='utf-8')
    os.replace(tmp, path)


def entry(doc, save):
    return next((row for row in doc['saves'] if row.get('save') == save), None)


def standing(root, mod):
    """-> the entries that stand: every entry with no pending reason of the closed list."""
    return [row for row in read(root, mod)['saves'] if not row.get('pending')]


def rebuild_reason(facts):
    """-> (reason, evidence) of the closed list, or None. facts may carry: load_error (text), interferers (list),
    placement (list), missing_mods (list). Every other fact (a fingerprint, a def census, a plan, an offline stage check
    fault, a scene code change) is no reason and is ignored."""
    if facts.get('load_error'):
        return 'load_failed', str(facts['load_error'])
    if facts.get('interferers'):
        return 'interferer', '; '.join(map(str, facts['interferers']))
    if facts.get('placement'):
        return 'placement', '; '.join(map(str, facts['placement']))
    if facts.get('missing_mods'):
        return 'mod_list', 'loaded list lacks what the save records: ' + ', '.join(sorted(facts['missing_mods']))
    return None


def reason_of_stop(why):
    """-> the closed-list reason that a run's stop names (scene_range.prepare's 'SITE: load_failed:' and 'SITE:
    interferer:'), or None."""
    text = str(why or '')
    for reason in ('load_failed', 'interferer', 'placement'):
        if text.startswith('SITE: %s:' % reason):
            return reason
    return None


def change(row, reason, evidence, what, who, revision=None):
    if reason not in REASONS and reason not in CHANGES:
        raise SaveFault('a change names a reason of the closed list or a change of %s, not %r' % (sorted(CHANGES), reason))
    if not str(evidence or '').strip() or not str(what or '').strip() or not str(who or '').strip():
        raise SaveFault('a change records its evidence, what changed and who')
    row.setdefault('changes', []).append(dict(revision=revision if revision is not None else row.get('revision'),
                                              reason=reason, evidence=str(evidence), what=str(what), who=str(who), at=now()))


def note_reason(root, mod, save, reason, evidence, who):
    """Record a reason of the closed list against a standing save: the next run rebuilds it, and the gate names it."""
    if reason not in REASONS:
        raise SaveFault('not a reason of the closed list: %r (the list: %s)' % (reason, ', '.join(sorted(REASONS))))
    doc = read(root, mod)
    row = entry(doc, save)
    if row is None:
        raise SaveFault('%s has no save %s in its manifest' % (mod, save))
    row['pending'] = dict(reason=reason, evidence=str(evidence), who=str(who), at=now())
    write(root, mod, doc)
    return row


def compass(cx, cz, size):
    if not size:
        return 'map size unread'
    ns = 'north' if cz > size[1] * 2 / 3 else 'south' if cz < size[1] / 3 else ''
    ew = 'east' if cx > size[0] * 2 / 3 else 'west' if cx < size[0] / 3 else ''
    return (ns + ('-' if ns and ew else '') + ew) or 'centre'


def bay_place(bay, size=None):
    """-> (place name, landmark) of a range bay: where a person finds it on the saved map."""
    x, z, w, h = bay['rect']
    where = bay.get('map') or 'the range map'
    place = 'bay %s: %s, cells x %d-%d, z %d-%d' % (bay['name'], where, x, x + w - 1, z, z + h - 1)
    landmark = 'a granite-block wall ring %dx%d in the %s part of the map%s' % (
        w, h, compass(x + w / 2, z + h / 2, size),
        ', with a %d-cell bare-stone firebreak' % bay['firebreak'] if bay.get('firebreak') else '')
    return place, landmark


def file_sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def build_id(root):
    try:
        return subprocess.run(['git', '-C', str(root), 'rev-parse', '--short=12', 'HEAD'], capture_output=True,
                              text=True, timeout=60).stdout.strip() or 'UNMEASURED'
    except (OSError, subprocess.SubprocessError):
        return 'UNMEASURED'


def keep_durable(root, mod, save, native):
    """Commit-ready copy of the save: <version>/range_saves/<save>.rws.gz when the gzip is under COMMIT_LIMIT. -> the
    repo path, or a line that says why none was kept."""
    out = durable_dir(root, mod) / (save + '.rws.gz')
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix('.part')
    with open(native, 'rb') as src, gzip.open(tmp, 'wb', compresslevel=6) as dst:
        shutil.copyfileobj(src, dst, 1 << 20)
    size = tmp.stat().st_size
    if size >= COMMIT_LIMIT:
        tmp.unlink()
        return None, 'not committed: the gzip is %.1f MB, over the %d MB limit' % (size / 1e6, COMMIT_LIMIT // 1000000)
    os.replace(tmp, out)
    return str(out.relative_to(root)), 'committed gzip, %.1f MB' % (size / 1e6)


def game_row(game):
    """-> (name, bridge key, machine, letter) of a game typed by its name."""
    import game_names
    key = game_names.key(game)
    return next(row for row in game_names.GAMES if row[1] == key)


def game_saves_dir(game):
    """-> the native folder of a game's saves on this machine (None for a game of the other machine)."""
    import game_instance
    import game_paths
    name, _key, mach, letter = game_row(game)
    if mach != machine_of_here():
        return None
    if letter == 'a':
        return Path(game_instance.a_saves_dir())
    cfg = game_instance.mods_config(name)
    native = cfg if os.name == 'nt' or cfg.startswith('/') else game_paths.win_to_wsl(cfg)
    return Path(native).parent.parent / 'Saves'


def machine_of(game):
    return game_row(game)[2]


def record_rehearsal(root, mod, out, *, who, rebuild=None, sizes=None):
    """After a rehearsal: a confirmed save whose null before the save read PASS stands; its entry gets the save's
    identity, bays with place and landmark, the save revision that last staged each bay, the last null and one change
    per kind of change. A run stopped by a reason of the closed list notes that reason. -> the entry, or None."""
    save = out.get('save')
    reason = reason_of_stop((out.get('stopped') or {}).get('why'))
    doc = read(root, mod)
    row = entry(doc, save) if save else None
    if reason and row is not None:
        row['pending'] = dict(reason=reason, evidence=str(out['stopped']['why'])[:2000], who=who, at=now())  # cut-ok: a record that a person reads; the run record keeps the whole text
        write(root, mod, doc)
        return row
    saved = out.get('saved') or {}
    if not (saved.get('confirmed') is True and (out.get('null_before_save') or {}).get('state') == 'PASS'):
        return None
    first = row is None
    if first:
        row = dict(save=save)
        doc['saves'].append(row)
    size = (sizes or {}).get(None)
    bays = []
    for bay in out.get('bays') or []:
        place, landmark = bay_place(bay, (sizes or {}).get(bay.get('map')) or size)
        slot = (saved.get('maps') or {}).get(bay.get('map'), {})
        bays.append(dict(name=bay['name'], place=place, landmark=landmark, rect=bay['rect'],
                         map=bay.get('map'), map_id=slot.get('mapId'),
                         revision=(out.get('bay_revisions') or {}).get(bay['name'])))
    row.update(path=saved.get('path'), sha256=saved.get('sha256'), game=out.get('game'),
               machine=machine_of(out['game']) if out.get('game') else None, build=build_id(root),
               revision=out.get('revision'), bays=bays, made=row.get('made') or now(), updated=now(),
               last_null=dict(state=(out.get('null_after_final_load') or {}).get('state') or 'UNREAD',
                              interferers=(out.get('null_after_final_load') or {}).get('interferers') or [],
                              at=now()),
               kind='range')
    row.pop('pending', None)
    changes = out.get('bay_changes') or {}
    if rebuild:
        change(row, rebuild[0], rebuild[1], 'the map was built again and every bay staged', who, out.get('revision'))
    elif first:
        change(row, 'first_make', 'no standing save of this mod', 'the map was built and every bay staged', who,
               out.get('revision'))
    else:
        for kind, label in (('restaged', 'bay_restaged'), ('added', 'bay_added')):
            if changes.get(kind):
                change(row, label, 'the bay fingerprint of %s changed or the save lacked it' % ', '.join(changes[kind]),
                       '%s staged into the loaded save' % ', '.join(changes[kind]), who, out.get('revision'))
    write(root, mod, doc)
    return row


def adopt(root, mod, file, game, why, who, bays=(), durable=True, camera=None, native_path=None):
    """Adopt a save made outside the range (a sitting's keeper save) as a standing save of the mod. native_path is the
    save's path on its game's machine when file is a local copy of it (a save on Archmagi read on SteveDesktop)."""
    native = Path(file)
    if not native.is_file():
        raise SaveFault('no save file at %s' % native)
    save = native.stem
    doc = read(root, mod)
    row = entry(doc, save)
    first = row is None
    if first:
        row = dict(save=save)
        doc['saves'].append(row)
    digest = file_sha(native)
    if not first and row.get('sha256') == digest:
        if durable and not row.get('durable_note'):      # adopted before the copy was the default: keep it now
            row['durable'], row['durable_note'] = keep_durable(root, mod, save, native)
            write(root, mod, doc)
        return row
    import game_paths
    row.update(path=native_path or game_paths.wsl_to_win(str(native)),
               sha256=digest, bytes=native.stat().st_size, game=game, machine=machine_of(game), build=build_id(root),
               revision=int(row.get('revision') or 0) + 1, made=row.get('made') or now(), updated=now(), kind='sitting',
               last_null=row.get('last_null') or dict(state='UNRUN', interferers=[], at=None,
                                                    command='python3 src/RimMandrake/Utils/range_saves.py scan %s --save '
                                                            '%s --record' % (mod, save)),
               bays=[dict(name=b, place='the scene %s, staged on this save\'s map' % b,
                          landmark=camera or 'the camera position the save keeps', revision=int(row.get('revision') or 0) + 1)
                     for b in (bays or [save])])
    if durable:
        row['durable'], row['durable_note'] = keep_durable(root, mod, save, native)
    change(row, 'adopted', why, 'the save %s (%d bytes) is adopted as standing' % (save, row['bytes']), who,
           row['revision'])
    write(root, mod, doc)
    return row


def record_scan(root, mod, save, rep):
    """Write a scan into the save's manifest row (last_scan). A save whose bytes match the manifest and that holds an
    interferer is marked pending with the reason interferer, unless a reason is already pending."""
    doc = read(root, mod)
    target = entry(doc, save)
    target['last_scan'] = dict(state=rep['state'], total=rep.get('total'), interferers=rep.get('interferers'),
                               counts=rep.get('counts'), at=now(), sha256=rep.get('sha256'))
    if (rep['state'] == 'READ' and rep['sha256'] == target.get('sha256')
            and rep['interferers'] and not target.get('pending')):
        finding = next(f for f in rep['findings'] if not f['held'])
        evidence = '%s at %s' % (finding['what'], finding['place'])
        target['pending'] = dict(reason='interferer', evidence=evidence, who='save_scan', at=now())
    write(root, mod, doc)
    return target


def sitting_scene(mod, save):
    """-> the scene of a sitting save named SITTING_<Mod>_<n>_<scenario>__<scene> or ..._sc_<scene>; else the name
    after SITTING_<Mod>_."""
    rest = save[len('SITTING_%s_' % mod):]
    if '__' in rest:
        return rest.rsplit('__', 1)[1]
    if '_sc_' in rest:
        return 'sc_' + rest.split('_sc_', 1)[1]
    return rest


def adopt_sitting(root, mod, game, why, who, scan=None):
    """Adopt every START save that a sitting staged for the mod in the game's saves folder (SITTING_<Mod>_*.rws, not
    _AFTER), each with its scene as its bay, and record a quiet scan of each. -> one line per save."""
    folder = game_saves_dir(game)
    if folder is None:
        raise SaveFault('%s is a game of the other machine: run adopt-sitting there' % game)
    if scan is None:
        import save_scan
        scan = save_scan.scan
    out = []
    for f in sorted(Path(folder).glob('SITTING_%s_*.rws' % mod)):
        if f.stem.endswith('_AFTER'):
            continue
        row = adopt(root, mod, f, game, why, who, bays=[sitting_scene(mod, f.stem)],
                    camera='the camera the sitting save keeps, framed on its scene')
        rep = scan(f, bays=row['bays'])
        target = record_scan(root, mod, f.stem, rep)
        out.append('%s: %s, %s interferer(s)%s' % (f.stem, rep['state'], rep.get('interferers'),
                                                  '; PENDING ' + target['pending']['reason'] if target.get('pending') else ''))
    return out


def restage(root, mod, file, game, evidence, who, native_path=None, scan=None):
    """A save pending for a reason of the closed list was staged again (the same name, new bytes): record the reason as
    the change, take the new identity, lift the pending mark, and record a quiet scan of the new file; a dirty scan marks
    it pending again. Refuses a save with no pending reason, a missing file, and a file with the bytes on record."""
    native = Path(file)
    if not native.is_file():
        raise SaveFault('no save file at %s' % native)
    doc = read(root, mod)
    row = entry(doc, native.stem)
    if row is None:
        raise SaveFault('%s has no save %s in its manifest: adopt it first' % (mod, native.stem))
    pending = row.get('pending') or {}
    if pending.get('reason') not in REASONS:
        raise SaveFault('%s has no reason of the closed list against it: a standing save is not staged again' % native.stem)
    digest = file_sha(native)
    if digest == row.get('sha256'):
        raise SaveFault('%s holds the bytes on record (%s): nothing was staged again' % (native, digest[:12]))
    import game_paths
    rev = int(row.get('revision') or 0) + 1
    row.update(path=native_path or game_paths.wsl_to_win(str(native)), sha256=digest, bytes=native.stat().st_size,
               game=game, machine=machine_of(game), build=build_id(root), revision=rev, updated=now(),
               bays=[dict(b, revision=rev) for b in row.get('bays') or []])
    row['durable'], row['durable_note'] = keep_durable(root, mod, native.stem, native)
    change(row, pending['reason'], '%s; then: %s' % (pending.get('evidence'), evidence),
           'the save %s (%d bytes) was staged again' % (native.stem, row['bytes']), who, rev)
    row.pop('pending', None)
    write(root, mod, doc)
    if scan is None:
        import save_scan
        scan = save_scan.scan
    return record_scan(root, mod, native.stem, scan(native, bays=row['bays']))


# The classes a bay may declare as its own cast: the ones save_scan places on a cell (a held class needs no declaration).
CAST_CLASSES = ('fire', 'hostile', 'downed', 'manhunter', 'predator', 'wild_animal')


def declare_cast(root, mod, save, file, rect, cast, evidence, who, bay=None, scan=None):
    """A scene save holds its scene's own cast (the fire its blast lit, the enemy or creatures it stages): give its bay the
    scene's rect and the cast, each class with its why, record the change under the pending reason (or bay_restaged),
    and scan the bytes on record again; the scan alone decides whether it stands. `file` is a local copy whose sha must
    be the manifest's."""
    for c in cast or []:
        if not isinstance(c, dict) or c.get('klass') not in CAST_CLASSES or not str(c.get('why') or '').strip():
            raise SaveFault('a cast entry is {klass, why} with klass one of %s: %r' % (', '.join(CAST_CLASSES), c))
    if not cast or len(rect or ()) != 4:
        raise SaveFault('a cast declaration names a rect (x, z, w, h) and at least one class')
    native = Path(file)
    doc = read(root, mod)
    row = entry(doc, save)
    if row is None:
        raise SaveFault('%s has no save %s in its manifest' % (mod, save))
    if not native.is_file() or file_sha(native) != row.get('sha256'):
        raise SaveFault('%s is not the bytes on record for %s: a cast is declared on the save that stands' % (native, save))
    bays = row.get('bays') or []
    named = [b for b in bays if bay is None or b.get('name') == bay]
    if len(named) != 1:
        raise SaveFault('%s has %d bay(s) matching %r: name one with --bay' % (save, len(named), bay))
    named[0].update(rect=[int(v) for v in rect], cast=[dict(klass=c['klass'], why=str(c['why'])) for c in cast])
    pending = row.pop('pending', None) or {}
    change(row, pending.get('reason') or 'bay_restaged',
           '%s; then: %s' % (pending['evidence'], evidence) if pending.get('evidence') else evidence,
           'bay %s declares its own cast %s in rect %s' % (named[0]['name'], ', '.join(c['klass'] for c in cast),
                                                         named[0]['rect']), who)
    write(root, mod, doc)
    if scan is None:
        import save_scan
        scan = save_scan.scan
    return record_scan(root, mod, save, scan(native, bays=row['bays']))


def under_development(root):
    """-> the mods under development: a live plan, and a stage record whose stage is not passed (nightly_scope's reading
    of a passed version)."""
    out = []
    for vdir in sorted(Path(root).glob('design/concepts/*/version')):
        try:
            stage = json.loads((vdir / 'stage_record.json').read_text(encoding='utf-8')).get('stage')
        except (OSError, ValueError):
            continue
        if (vdir / 'live_plan.md').is_file() and stage not in STAGES_DONE:
            out.append(vdir.parent.name)
    return out


def repair(root, mod):
    """-> the command that makes the mod's first standing save."""
    if (Path(root) / 'design' / 'concepts' / mod / 'version' / 'range.json').is_file():
        return 'python3 src/RimMandrake/Utils/range_live.py rehearse %s --game <free-game>' % mod
    return ('stage each live scene of %s on a free game and save it, then python3 src/RimMandrake/Utils/range_saves.py '
            'adopt %s --file <the .rws> --game <Game> --why "<what staged it>" --bay <scene>' % (mod, mod))


def gate(root, mod):
    """-> None when the mod may read a live scene (not under development, or a save stands), else (why, REPAIR)."""
    if mod not in under_development(root):
        return None
    try:
        doc = read(root, mod)
    except SaveFault as exc:
        return 'its standing-save manifest could not be read: %s' % exc, 'repair %s' % manifest_path(root, mod)
    rows = doc['saves']
    if not rows:
        return ('%s is under development and has no standing save: a live scene read would build a fresh map'
                % mod, repair(root, mod))
    if all(row.get('pending') for row in rows):
        p = rows[0]['pending']
        return ('every standing save of %s has a reason of the closed list against it: %s (%s)'
                % (mod, p.get('reason'), str(p.get('evidence'))[:300]),  # cut-ok: a line that a person reads
                'python3 src/RimMandrake/Utils/range_live.py rehearse %s --game <free-game>' % mod)
    return None


def saves_lines(root):
    lines = []
    for mod in under_development(root):
        try:
            rows = read(root, mod)['saves']
        except SaveFault as exc:
            lines.append('%-20s COULD NOT LOOK: %s' % (mod, exc))
            continue
        if not rows:
            lines.append('%-20s NONE   REPAIR: %s' % (mod, repair(root, mod)))
            continue
        for row in rows:
            scan = row.get('last_scan') or {}
            lines.append('%-20s %s  (%s, %s, rev %s, %s bay(s), null %s, scan %s%s)' % (
                mod, row['save'], row.get('game'), row.get('kind'), row.get('revision'), len(row.get('bays') or []),
                (row.get('last_null') or {}).get('state'), scan.get('total', 'UNRUN'),
                '; PENDING %s' % row['pending']['reason'] if row.get('pending') else ''))
    return lines


def native_of(row):
    import game_paths
    path = row.get('path') or ''
    return Path(path if os.name == 'nt' or path.startswith('/') else game_paths.win_to_wsl(path))


ARCHMAGI = 'mandrake@archmagi-wsl'


def _ssh(command, stdin=None, timeout=3600, stdout=None):
    """Run a command on Archmagi; -> its output, or '' when stdout is a file the output is written to."""
    out = subprocess.run(['ssh', ARCHMAGI, command], stdin=stdin, stdout=stdout or subprocess.PIPE,
                         stderr=subprocess.PIPE, timeout=timeout)
    if out.returncode != 0:
        raise SaveFault('Archmagi refused %r: %s' % (command[:120], out.stderr[-300:].decode('utf-8', 'replace')))  # cut-ok: error text
    return '' if stdout else out.stdout.decode('utf-8', 'replace')


def _src_on_archmagi(row):
    import game_paths
    return game_paths.win_to_wsl(row['path']) if not str(row['path']).startswith('/') else row['path']


def archmagi_dirs(mod):
    """-> (ArchBig's saves folder, the mod's durable home) on Archmagi, read there (game_instance, rmpaths)."""
    py = ('import sys; sys.path.insert(0, \\"src/RimMandrake/Utils\\"); import game_instance, rmpaths; '
          'print(game_instance.a_saves_dir()); print(rmpaths.rm_str(\\"range_saves\\", \\"%s\\"))' % mod)
    lines = [x for x in _ssh('cd ~/rm/bench && python3 -c "%s"' % py, timeout=600).splitlines() if x.startswith('/')]
    if len(lines) != 2:
        raise SaveFault('ArchBig\'s saves folder and the durable home could not be read on Archmagi: %s' % lines)
    return lines[0], lines[1]


def _place(row, src_local, dst):
    """Put the save at dst on Archmagi from this machine's copy (ssh stdin) or Archmagi's own file; -> the sha read back."""
    folder = dst.rsplit('/', 1)[0]
    if src_local is not None:
        with open(src_local, 'rb') as f:
            _ssh('mkdir -p "%s" && cat > "%s.part"' % (folder, dst), stdin=f)
    else:
        _ssh('mkdir -p "%s" && cp "%s" "%s.part"' % (folder, _src_on_archmagi(row), dst))
    got = _ssh('mv "%s.part" "%s" && sha256sum "%s"' % (dst, dst, dst)).split()[0]
    if got != row['sha256']:
        raise SaveFault('the copy at %s reads %s, not the save\'s %s' % (dst, got[:12], row['sha256'][:12]))
    return got


def _committed(root, row):
    """True when the mod folder holds the gzip of exactly this save (its bytes read back to the manifest hash)."""
    if not row.get('durable'):
        return False
    path = Path(root) / row['durable']
    if not path.is_file():
        return False
    h = hashlib.sha256()
    with gzip.open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest() == row.get('sha256')


def _keep_committed(root, mod, row, local):
    """Keep the committed gzip of a standing save: from this machine's file, or fetched from Archmagi over ssh into
    the agent storage root and checked against the manifest hash first."""
    if local is not None:
        row['durable'], row['durable_note'] = keep_durable(root, mod, row['save'], local)
        return
    src = _src_on_archmagi(row)
    import rmpaths
    scratch = Path(rmpaths.rm_str('scratch', 'range_saves_fetch'))
    scratch.mkdir(parents=True, exist_ok=True)
    tmp = scratch / (row['save'] + '.rws')
    try:
        with open(tmp, 'wb') as f:
            _ssh('cat "%s"' % src, stdout=f)
        if file_sha(tmp) != row['sha256']:
            raise SaveFault('the file at archmagi:%s does not match its manifest hash' % src)
        row['durable'], row['durable_note'] = keep_durable(root, mod, row['save'], tmp)
    finally:
        tmp.unlink(missing_ok=True)


def copy_to(root, mod, who):
    """Keep each standing save of the mod for people: one copy in the mod's durable home on Archmagi (the agent storage
    root's range_saves/<Mod>/, outside every clone) and one in ArchBig's saves folder, where the user loads it. A save of
    another name already in ArchBig's folder is never overwritten: the copy is named <save>_STANDING."""
    doc = read(root, mod)
    saves_dir, home = archmagi_dirs(mod)
    import game_names
    done = []
    for row in doc['saves']:
        if row.get('pending'):
            continue
        local = None
        if row.get('machine') == machine_of_here():
            local = native_of(row)
            if not local.is_file() or file_sha(local) != row.get('sha256'):
                done.append('%s: SKIPPED, the file at %s does not match its manifest hash' % (row['save'], local))
                continue
        elif row.get('machine') != 'archmagi':
            done.append('%s: SKIPPED, made on %s' % (row['save'], game_names.show_machine(row.get('machine'))))
            continue
        else:       # read the source's hash on Archmagi before anything is placed: a rewritten file is not the save
            src = _src_on_archmagi(row)
            there = _ssh('test -f "%s" && sha256sum "%s" || true' % (src, src)).split()
            if not there or there[0] != row.get('sha256'):
                done.append('%s: SKIPPED, the file at archmagi:%s %s' % (
                    row['save'], src, 'reads %s, not its manifest hash %s' % (there[0][:12], str(row.get('sha256'))[:12])
                    if there else 'is missing'))
                continue
        if not _committed(root, row):
            try:
                _keep_committed(root, mod, row, local)
            except SaveFault as exc:
                row['durable'], row['durable_note'] = None, 'not committed: %s' % exc
        name = row['save'] + '.rws'
        kept = []
        for folder, label in ((home, 'home'), (saves_dir, 'ArchBig')):
            dst = folder + '/' + name
            there = _ssh('test -f "%s" && sha256sum "%s" || true' % (dst, dst)).split()
            if label == 'ArchBig' and there and there[0] != row['sha256']:
                dst = folder + '/' + row['save'] + '_STANDING.rws'
                there = _ssh('test -f "%s" && sha256sum "%s" || true' % (dst, dst)).split()
            if not (there and there[0] == row['sha256']):
                _place(row, local, dst)        # a file already there with the save's hash is the save; no copy
            kept.append((label, dst))
        row['home'] = 'archmagi:' + dict(kept)['home']
        row['copies'] = [c for c in row.get('copies') or [] if c.get('game') != 'ArchBig'] + [
            dict(game='ArchBig', path='archmagi:' + dict(kept)['ArchBig'], sha256=row['sha256'], at=now(), who=who)]
        done.append('%s -> %s; mod folder: %s' % (row['save'], ', '.join('%s %s' % kv for kv in kept),
                                                  row.get('durable') or row.get('durable_note')))
    write(root, mod, doc)
    return done


def machine_of_here():
    import game_names
    return game_names.machine()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('saves')
    sh = sub.add_parser('show')
    sh.add_argument('mod')
    ad = sub.add_parser('adopt')
    ad.add_argument('mod')
    ad.add_argument('--file', required=True)
    ad.add_argument('--game', required=True)
    ad.add_argument('--why', required=True)
    ad.add_argument('--who', default=os.environ.get('RM_SEAT') or 'BENCH')
    ad.add_argument('--bay', action='append', default=[])
    ad.add_argument('--camera')
    ad.add_argument('--durable', action='store_true', help='kept for old callers: every adopt keeps the gzip copy now')
    ad.add_argument('--native', help="the save's path on its game's machine, when --file is a local copy of it")
    cp = sub.add_parser('copy')
    cp.add_argument('mod')
    cp.add_argument('--who', default=os.environ.get('RM_SEAT') or 'BENCH')
    sc = sub.add_parser('scan')
    sc.add_argument('mod', nargs='?')
    sc.add_argument('--save')
    sc.add_argument('--file')
    sc.add_argument('--record', action='store_true')
    sc.add_argument('--json', action='store_true')
    asit = sub.add_parser('adopt-sitting')
    asit.add_argument('mod')
    asit.add_argument('--game', required=True)
    asit.add_argument('--why', required=True)
    asit.add_argument('--who', default=os.environ.get('RM_SEAT') or 'BENCH')
    rst = sub.add_parser('restage')
    rst.add_argument('mod')
    rst.add_argument('--file', required=True)
    rst.add_argument('--game', required=True)
    rst.add_argument('--evidence', required=True)
    rst.add_argument('--native', help="the save's path on its game's machine, when --file is a local copy of it")
    rst.add_argument('--who', default=os.environ.get('RM_SEAT') or 'BENCH')
    cs = sub.add_parser('cast', help="declare a bay's own cast (class=why) inside its rect, then scan the bytes on record")
    cs.add_argument('mod')
    cs.add_argument('--save', required=True)
    cs.add_argument('--file', required=True, help='the save on record, or a local copy of it (its sha is checked)')
    cs.add_argument('--rect', required=True, help='x,z,w,h of the scene in the bay')
    cs.add_argument('--cast', action='append', required=True, help='klass=why, once per class')
    cs.add_argument('--bay')
    cs.add_argument('--evidence', required=True)
    cs.add_argument('--who', default=os.environ.get('RM_SEAT') or 'BENCH')
    rs = sub.add_parser('reason')
    rs.add_argument('mod')
    rs.add_argument('--save', required=True)
    rs.add_argument('--reason', required=True, choices=sorted(REASONS))
    rs.add_argument('--evidence', required=True)
    rs.add_argument('--who', default=os.environ.get('RM_SEAT') or 'BENCH')
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'saves':
            print('\n'.join(saves_lines(ROOT)))
            return 0
        if a.cmd == 'show':
            print(json.dumps(read(ROOT, a.mod), indent=2))
            return 0
        if a.cmd == 'adopt':
            row = adopt(ROOT, a.mod, a.file, a.game, a.why, a.who, a.bay, True, a.camera, a.native)
            print('ADOPTED %s for %s, rev %s, %s' % (row['save'], a.mod, row['revision'], row.get('durable_note', '')))
            return 0
        if a.cmd == 'copy':
            print('\n'.join(copy_to(ROOT, a.mod, a.who)) or 'nothing to copy')
            return 0
        if a.cmd == 'reason':
            note_reason(ROOT, a.mod, a.save, a.reason, a.evidence, a.who)
            print('PENDING %s on %s: the next rehearsal rebuilds it' % (a.reason, a.save))
            return 0
        if a.cmd == 'restage':
            row = restage(ROOT, a.mod, a.file, a.game, a.evidence, a.who, a.native)
            scan = row.get('last_scan') or {}
            print('RESTAGED %s rev %s: scan %s, %s interferer(s)%s' % (
                row['save'], row['revision'], scan.get('state'), scan.get('interferers'),
                '; PENDING ' + row['pending']['reason'] if row.get('pending') else '; it stands'))
            return 0 if not row.get('pending') else 1
        if a.cmd == 'cast':
            cast = [dict(zip(('klass', 'why'), c.split('=', 1))) for c in a.cast]
            row = declare_cast(ROOT, a.mod, a.save, a.file, [int(v) for v in a.rect.split(',')], cast, a.evidence, a.who,
                               bay=a.bay)
            scan = row.get('last_scan') or {}
            print('CAST %s: scan %s, %s interferer(s)%s' % (row['save'], scan.get('state'), scan.get('interferers'),
                  '; PENDING ' + row['pending']['reason'] if row.get('pending') else '; it stands'))
            return 0 if not row.get('pending') else 1
        if a.cmd == 'adopt-sitting':
            print('\n'.join(adopt_sitting(ROOT, a.mod, a.game, a.why, a.who)) or 'NONE: no SITTING_%s_ save in %s' % (a.mod, a.game))
            return 0
        if a.cmd == 'scan':
            import save_scan
            if a.file:      # a file of its own, or (with <Mod> --save) a local copy of a standing save on the other machine
                files = [(entry(read(ROOT, a.mod), a.save) if a.mod and a.save else None, Path(a.file))]
            else:
                if not a.mod:
                    ap.error('scan names a mod or --file')
                rows = [r for r in read(ROOT, a.mod)['saves'] if not a.save or r['save'] == a.save]
                if not rows:
                    print('NONE: %s has no standing save%s' % (a.mod, ' named ' + a.save if a.save else ''))
                    return 1
                files = [(r, native_of(r)) for r in rows]
            code = 0
            for row, path in files:
                bays = (row or {}).get('bays') or []
                rep = save_scan.scan(path, bays=bays)
                print(json.dumps(rep, indent=2) if a.json else save_scan.lines(rep))
                if rep['state'] != 'READ':
                    code = 2
                if a.record and row is not None:
                    record_scan(ROOT, a.mod, row['save'], rep)
            return code
    except SaveFault as exc:
        print('REFUSED: %s' % exc)
        return 1
    return 2


if __name__ == '__main__':
    sys.exit(main())
