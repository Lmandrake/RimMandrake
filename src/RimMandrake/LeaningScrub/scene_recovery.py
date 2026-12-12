"""Save before scene preflight; restore actual settings and independently check identity.

Bridge shapes read in JawaBenchModSettingsFieldTools, JawaBenchMapInfoTools and
JawaBenchTerrainTools (list_things), 2026-12-12. No game is contacted on import.
"""
import hashlib
import json
import time

SETTINGS = 'RimMandrake.LeaningScrub.RM_LeaningScrubSettings'
ATTRIBUTE = '_lscrub_recovery'


class RecoveryError(RuntimeError):
    pass


def _must(value, what):
    if not isinstance(value, dict) or value.get('success') is False:
        raise RecoveryError('%s failed: %r' % (what, value))
    return value


def _settings(session, settings_type):
    value = _must(session.call('jawa/mod_settings_field', typeName=settings_type, action='list'), 'read actual settings')
    rows = value.get('fields')
    if not isinstance(rows, list) or not rows:
        raise RecoveryError('actual settings census is absent or empty')
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not row.get('name') or row.get('value') is None:
            raise RecoveryError('actual setting cannot be restored: %r' % row)
        if row.get('type') not in ('Boolean', 'Int32', 'Single', 'Double', 'String'):
            raise RecoveryError('actual setting has unsupported restoration type: %r' % row)
        name = row['name']
        if name in result:
            raise RecoveryError('duplicate actual setting: %s' % name)
        result[name] = str(row['value'])
    return result


def _tick(session):
    tick = _must(session.call('rimworld/get_game_info'), 'read tick').get('ticksGame')
    if not isinstance(tick, int):
        raise RecoveryError('tick is unreadable')
    return tick


def _digest(session):
    tick = _tick(session)
    info = _must(session.call('jawa/map_info'), 'read map identity')
    keys = ('mapId', 'tile', 'sizeX', 'sizeZ')
    if any(k not in info for k in keys):
        raise RecoveryError('map identity is incomplete')
    census = _must(session.call('jawa/list_things', includePawns=True, limit=1), 'count actual identities')
    count = census.get('countMatched')
    if not isinstance(count, int) or count < 0:
        raise RecoveryError('actual identity count is unreadable')
    value = _must(session.call('jawa/list_things', includePawns=True, limit=max(1, count)), 'read actual identities')
    rows = value.get('things')
    if value.get('isCompleteList') is not True or value.get('countMatched') != count or not isinstance(rows, list) or len(rows) != count:
        raise RecoveryError('actual identity census is truncated or changed')
    ids = [row.get('id') for row in rows]
    if any(not i for i in ids) or len(set(ids)) != len(ids):
        raise RecoveryError('actual identities are absent or duplicated')
    if _tick(session) != tick:
        raise RecoveryError('game tick moved during recovery snapshot')
    # Only gameplay identity/state fields from ThingListRow. UI labels,
    # selection and future render metadata may differ without costing a thing.
    fields = ('id', 'def', 'x', 'z', 'spawned', 'rot', 'stackCount', 'hitPoints', 'faction', 'stuff', 'quality')
    identities = [{k: row.get(k) for k in fields} for row in rows]
    payload = {'tick': tick, 'map': {k: info[k] for k in keys}, 'things': sorted(identities, key=lambda row: row['id'])}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _paused(session):
    value = _must(session.call('rimbridge/get_bridge_status'), 'read pause state')
    paused = value.get('state', {}).get('paused')
    if not isinstance(paused, bool):
        raise RecoveryError('pause state is unreadable')
    return paused


class Checkpoint:
    def __init__(self, t, scene, concept, record, settings_type, hold):
        self.t, self.session = t, t.session
        self.scene, self.concept, self.record = scene, concept, record
        self.settings_type, self.hold = settings_type, hold
        self.error = None
        self.log_guard = None
        self.observation_finished = False
        self.review_saved = False
        self.name = 'lscrub_recovery_%s_%d' % (scene, time.time_ns())
        self.anchor = getattr(t, 'anchor', None)
        self.base_present = hasattr(t, '_base')
        self.base = getattr(t, '_base', None)
        self.was_paused = _paused(self.session)
        _must(self.session.call('rimworld/pause_game', pause=True), 'pause recovery snapshot')
        if not _paused(self.session):
            raise RecoveryError('game did not pause for recovery snapshot')
        self.settings = _settings(self.session, settings_type)
        self.digest = _digest(self.session)
        _must(self.session.call('rimworld/save_game', saveName=self.name), 'save preflight recovery')
        if _digest(self.session) != self.digest:
            raise RecoveryError('identity changed while saving recovery')
        # The stage record carries actual values as well as the save name, so an
        # interrupted process leaves a reproducible recovery instead of DEFAULTS.
        self.record('scene-begin', concept, '--scene', scene, '--recovery',
                    'rimworld/load_game_ready saveName=%s; actual settings %s; identity sha256=%s'
                    % (self.name, json.dumps(self.settings, sort_keys=True), self.digest))
        if hasattr(t, '_record'):
            t._record('preflight recovery checkpoint', {'save': self.name, 'settings': self.settings, 'identity_sha256': self.digest})

    def capture_review(self):
        if self.hold == 'owner_review' and not self.review_saved:
            _must(self.session.call('rimworld/save_game', saveName=self.name + '_review'), 'save staged owner review')
            self.review_saved = True

    def finish_observation(self):
        if self.observation_finished:
            return
        self.observation_finished = True
        if self.log_guard is not None:
            self.log_guard.finish()
        self.capture_review()

    def restore(self):
        failures = []
        try:
            _must(self.session.call('rimworld/pause_game', pause=True), 'pause before restoration')
            if not _paused(self.session):
                raise RecoveryError('game did not pause for restoration')
        except BaseException as error:
            failures.append(str(error))
        if self.hold == 'owner_review':
            try:
                self.capture_review()
            except BaseException as error:
                failures.append(str(error))
        # Static Mod Settings are outside the save. Put actual values back before
        # reload, so load-time gates see the configuration the checkpoint had.
        for field, value in self.settings.items():
            try:
                _must(self.session.call('jawa/mod_settings_field', typeName=self.settings_type,
                                        action='set', field=field, value=value), 'restore setting ' + field)
            except BaseException as error:
                failures.append(str(error))
        try:
            _must(self.session.call('rimworld/load_game_ready', saveName=self.name, timeoutMs=240000), 'load preflight recovery')
            _must(self.session.call('rimworld/pause_game', pause=True), 'pause restored save')
            if _settings(self.session, self.settings_type) != self.settings:
                failures.append('actual settings differ after restoration')
            if _digest(self.session) != self.digest:
                failures.append('actual identity digest differs after restoration')
        except BaseException as error:
            failures.append(str(error))
        if failures:
            self.error = '; '.join(failures)
            return False
        if self.anchor is not None:
            self.t.anchor = self.anchor
        if self.base_present:
            self.t._base = self.base
        elif hasattr(self.t, '_base'):
            del self.t._base
        try:
            if not self.was_paused:
                _must(self.session.call('rimworld/pause_game', pause=False), 'restore prior pause state')
                if _paused(self.session):
                    raise RecoveryError('prior running state did not return')
            if self.hold == 'owner_review':
                self.record('scene-hold', self.concept, '--scene', self.scene,
                            '--until', 'the owner has looked at save ' + self.name + '_review')
            else:
                self.record('scene-end', self.concept, '--scene', self.scene)
        except BaseException as error:
            self.error = str(error)
            return False
        return True


def protect(t, fn, *, scene, concept, record, settings_type=SETTINGS, hold='immediate'):
    """Invoke fn only after the whole-scene checkpoint, borrowing nested recovery.

    A scene's inner _scene may read t._lscrub_recovery and set its hold. The outer
    wrapper owns the one save/restore pair, including any preflight mutation.
    """
    if t.session is None:
        return fn()
    existing = getattr(t, ATTRIBUTE, None)
    if existing is not None:
        if existing.error:
            raise RecoveryError('previous scene recovery remains open: ' + existing.error)
        return fn()
    checkpoint = Checkpoint(t, scene, concept, record, settings_type, hold)
    setattr(t, ATTRIBUTE, checkpoint)
    original = None
    result = None
    try:
        from scene_log_guard import Guard
        checkpoint.log_guard = Guard(t, scene)
        result = fn()
    except BaseException as error:
        original = error
    try:
        checkpoint.finish_observation()
    except BaseException as error:
        if original is None:
            original = error
        elif hasattr(original, 'add_note'):
            original.add_note('whole-scene observation failed: ' + str(error))
    restored = checkpoint.restore()
    if restored:
        delattr(t, ATTRIBUTE)
    if original is not None:
        if not restored and hasattr(original, 'add_note'):
            original.add_note('recovery remains open: ' + checkpoint.error)
        raise original.with_traceback(original.__traceback__)
    if not restored:
        raise RecoveryError('recovery remains open: ' + checkpoint.error)
    return result
