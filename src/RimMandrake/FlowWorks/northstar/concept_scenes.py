#!/usr/bin/env python3
"""Bedless prison acceptance. Load an existing disposable calm save: NEVER worldgen.

python.exe <this clone>/src/RimMandrake/FlowWorks/northstar/concept_scenes.py --out <json>

A whole-game scene-begin save is the snapshot: reload it in finally, then compare
terrain/underterrain/roof, exact liquid and things in the scene rectangle. Settings
are statics, so separately read every changed value and restore the prior value.
D4 is the historical absolute-rule pit; the second run uses the shipped relative
geometry and its 3 m minimum. Neither depth/height rule is relaxed in production.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (ROOT / 'src/RimMandrake/Utils', ROOT / 'src/RimMandrake/Utils/modcheck'):
    sys.path.insert(0, str(p))
import clockgate as CG
import test_camera

PROOF = 'RimMandrake.FlowWorks.RM_PitPrisonProof'
ROOMS = 'RimMandrake.FlowWorks.RM_PitRooms'
SETTINGS = 'RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings'
RECT = '30,30,24,18'
PIT = [(38, z) for z in range(35, 41)]
PRISON_HOLD_TICKS, PRISON_HOLD_STEP = 5000, 2500    # the hold after capture, feeding and the awake meal; read each step


def kv(s):
    return dict(x.split('=', 1) for x in str(s).split() if '=' in x)


def require(ok, why):
    if not ok:
        raise AssertionError(why)


def scene_hole_prison(B, snapshot, reload_snapshot, receipt, *, relative=True, abort=False,
                      save_occupied=None, load_occupied=None, expected_sha256=None):
    """Run with an injected bridge/save transport; receipts retain every raw readout.

    Capture jobs use the player job, care jobs come from registered vanilla work
    givers. Only initial hunger is written. Every subsequent food gain is ingestion.
    The hold uses real ticks, never time_set_ticks. Finally runs even on an assertion.
    The hold is PRISON_HOLD_TICKS, not a day (RIMMANDRAKE_SHRINK_FLOWWORKS_SCENES_HUNG_BRIDGE_RAN_27_TIMES, table.md
    section 1: a day adds only other ways to spoil it); each read asks held (RM_SuperdeepTrap.IsHeld: no way out of
    the hole), and the ground-bed prisoner of the last phase is its foil (held False).
    """
    prior = {}
    prior_debug = {}
    fixtures = []
    fixture_baseline = set(CG.FIXTURE_IDS)
    stops_begin = len(CG.BENIGN_STOPS)
    receipt['fixture_declarations'] = fixtures
    calls = receipt.setdefault('calls', [])

    def call(tool, allow_refusal=False, **kw):
        r = B.call(tool, **kw)
        calls.append({'tool': tool, 'args': kw, 'result': r})
        if isinstance(r, dict):
            require(allow_refusal or r.get('success') is not False, '%s refused: %s' % (tool, r))
        return r

    def sc(method, arg='', typ=PROOF):
        r = call('jawa/static_call', type=typ, method=method, args=arg)
        require('result' in r, 'no static result: %s' % r)
        return str(r['result'])

    def setting(name, value):
        if name not in prior:
            r = call('jawa/mod_settings_field', typeName=SETTINGS, field=name, action='get')
            require('value' in r, 'unreadable prior setting '+name)
            prior[name] = r['value']
        call('jawa/mod_settings_field', typeName=SETTINGS, field=name, action='set', value=str(value))
        got = call('jawa/mod_settings_field', typeName=SETTINGS, field=name, action='get')['value']
        require(str(got).lower() == str(value).lower(), 'setting did not stick: '+name)

    def quiet_controls():
        # The existing isolated-mechanism profile's debug flags; preserve their
        # pre-run values across reloads. No needs, damage or governor stop is bypassed.
        fields = ('enableStoryteller', 'enableRandomMentalStates', 'enableRandomDiseases')
        receipt['isolation_controls'] = list(fields)
        for name in fields:
            if name not in prior_debug:
                values = {x['name']: x['value'] for x in call('jawa/debug_settings', action='list').get('fields', [])}
                require(name in values, 'unreadable prior debug field '+name)
                prior_debug[name] = values[name]
            r = call('jawa/debug_settings', action='set', field=name, value=False)
            require(r.get('valueAfter') is False, 'quiet debug field did not stick: '+name)

    def state(pid):
        return kv(sc('State', pid))

    def step(n):
        before = clock()
        B.ticks(n)
        after = clock()
        require(after-before == n, 'real tick delta %s != %s' % (after-before, n))

    def clock():
        r = call('jawa/site_state')
        require(r.get('ticksGame') is not None, 'site_state has no tick clock')
        return int(r['ticksGame'])

    def spawn(kind, at, faction):
        r = call('jawa/spawn_pawn', kindDef=kind, x=at[0], z=at[1], faction=faction, count=1,
                 xenotype='Baseliner')
        ids = [p['id'] for p in r.get('pawns', [])]
        require(len(ids) == 1, 'spawn failed: %s' % r)
        if faction == 'hostile':
            # Only the arrival of these exact staged subjects is expected.
            # Injury, death, a real raid and every other governor stop remain active.
            number = CG.declare_fixture(ids[0])
            if number not in fixture_baseline:
                fixtures.append(ids[0])
        return ids[0]

    def care(worker, pid, mode, start=False):
        if start:
            call('jawa/stop_job', pawnId=worker, mode='stopall')
        r = kv(sc('Care', ';'.join((worker, pid, mode, 'start' if start else 'ask'))))
        if start and r.get('job') != 'none':
            require(r.get('ordered') == 'True', 'care job was not accepted: '+str(r))
            require(state(worker).get('job') == r['job'], 'care job was queued rather than started: '+str(r))
        return r

    receipt['relative'] = relative
    # static_call treats an empty args string as ZERO parameters, not one empty string.
    receipt['identity'] = sc('Identity', 'probe')
    if expected_sha256 is not None:
        require(kv(receipt['identity']).get('sha256') == expected_sha256, 'loaded DLL differs from this clone')
        receipt['expected_sha256'] = expected_sha256
    saved = False
    try:
        receipt['snapshot'] = snapshot()
        saved = True
        reload_snapshot()
        receipt['before'] = sc('Rect', RECT)
        quiet_controls()
        # Every map/setting change follows the snapshot. A failure anywhere restores it.
        for name, value in [('superdeepRoomsEnabled', True), ('captureDownEnabled', True),
                            ('wardenFromLipEnabled', True), ('superdeepCaptureEnabled', True),
                            ('pitRelativeClimbEnabled', relative), ('maxDigDepth', 8),
                            ('rainFillsExcavationsEnabled', False)]:
            setting(name, value)
        call('jawa/destroy_batch', rects=RECT, categories='All')
        sc('ProofResetRect', '30;30;24;18', 'RimMandrake.FlowWorks.RM_NorthstarProofs')
        call('jawa/set_terrain_batch', ops='Soil:'+RECT)
        depth = 6 if relative else 4
        for x, z in PIT:
            call('jawa/flowworks_excavation_drive', x=x, z=z, deepenLevels=depth, setBodyWaterM=0.0)
        sc('RebuildAllMaps', typ=ROOMS)
        call('jawa/map_commit')
        # Read each cell's real D/F; no bed anywhere in the scene until the remote-bed phase.
        receipt['start_rect'] = sc('Rect', RECT)
        require(kv(receipt['start_rect'])['beds'] == '0', 'a hidden bed exists in the scene')
        receipt['depth'] = depth
        receipt['cells'] = [call('jawa/flowworks_excavation_report', x=x, z=z) for x, z in PIT]
        require(all(c.get('depth') == depth and c.get('waterDl') == 0 and c.get('isExcavated') is True
                    for c in receipt['cells']), 'pit is not dug and drained at the asserted depth')
        original_pawns = [p['id'] for p in call('jawa/list_pawns', limit=1000)['pawns']]
        raiders = [spawn('Pirate', PIT[i], 'hostile') for i in (1, 4)]
        # SITE: generated backstories can disable Warden/Doctor. Prove capability
        # before accepting a fixture, without rewriting a pawn's life history.
        receipt['worker_candidates'] = []
        wardens = []
        for z in (36, 39):
            for _ in range(6):
                w = spawn('Colonist', (35, z), 'player')
                call('jawa/set_draft', pawnId=w, drafted=True)
                checks = []
                for wt in ('Warden', 'Doctor', 'Patient', 'PatientBedRest'):
                    r = call('jawa/set_work_priority', allow_refusal=True,
                             pawnId=w, workType=wt, priority=1)
                    require(r.get('success') is True or
                            'disabledWorkTypes' in (r.get('details') or {}),
                            'work capability probe failed: '+str(r))
                    checks.append({'workType': wt, 'result': r})
                receipt['worker_candidates'].append({'pawn': w, 'checks': checks})
                if all(c['result'].get('success') is True and
                       int(c['result'].get('readBack', 0)) > 0 for c in checks):
                    wardens.append(w)
                    break
                call('jawa/pawn_force_incapacitate', pawn=w, action='vanish')
            else:
                raise AssertionError('UNMEASURED SITE: no capable warden/doctor in six generated candidates')
        for p in original_pawns:
            call('jawa/pawn_force_incapacitate', pawn=p, action='vanish')
        for w in wardens:
            call('jawa/set_draft', pawnId=w, drafted=True)
            for wt in ('Warden', 'Doctor', 'Patient', 'PatientBedRest'):
                call('jawa/set_work_priority', pawnId=w, workType=wt, priority=1)
        for p in raiders:
            call('jawa/pawn_gear', pawn=p, action='clear')
            call('jawa/pawn_force_incapacitate', pawn=p, action='downed', allowBleedingWounds=False)
            require(state(p)['downed'] == 'True', 'raider not downed')
            call('jawa/pawn_need', pawn=p, action='need', need='Food', level=0.1)
        # Ready-to-eat food outside the hole, selected by ordinary work givers.
        call('jawa/spawn_batch', ops=';'.join('MealSurvivalPack:34,%d,10' % z for z in (34, 35, 36)))
        receipt['food_supply'] = call('jawa/list_things', defName='MealSurvivalPack', rect=RECT, limit=1000)
        require(sum(int(t.get('stackCount', 0)) for t in receipt['food_supply'].get('things', [])) >= 24,
                'UNMEASURED SITE: insufficient read-back meal supply')
        receipt['starting'] = [state(p) for p in raiders]
        receipt['disabled'] = []
        setting('superdeepRoomsEnabled', False)
        sc('RebuildAllMaps', typ=ROOMS)
        for w, p in zip(wardens, raiders):
            v = sc('ProofCaptureDown', p, 'RimMandrake.FlowWorks.RM_NorthstarProofs')
            require(v.startswith('VERDICT SettingOff'), 'bedless OFF accepted: '+v)
            order = call('jawa/ordered_job', allow_refusal=True, pawnId=w, jobDef='RM_CaptureDown', targetAId=p,
                         targetBX=37, targetBZ=int(state(p)['z']))
            require(order.get('accepted') is True and order.get('requestedJobDef') == 'RM_CaptureDown',
                    'OFF control never attempted the requested capture: '+str(order))
        step(300)
        receipt['disabled'] = [state(p) for p in raiders]
        require(all(s['prisoner'] == 'False' for s in receipt['disabled']), 'OFF job captured a raider')
        setting('superdeepRoomsEnabled', True)
        sc('RebuildAllMaps', typ=ROOMS)
        # First capture: zero beds. Second: remote bed exists, so it cannot mask a relocation.
        for i, (w, p) in enumerate(zip(wardens, raiders)):
            if i:
                walls = [(x, z) for x in range(47, 52) for z in range(37, 42)
                         if x in (47, 51) or z in (37, 41)]
                ops = ';'.join(('Door' if (x, z) == (47, 39) else 'Wall')+':%d,%d' % (x, z)
                               for x, z in walls)
                call('jawa/build_batch', ops=ops+';Bed:49,39,0', stuff='WoodLog', faction='player')
                beds = call('jawa/list_things', defName='Bed', rect=RECT, limit=20)['things']
                require(len(beds) == 1, 'remote bed census differs')
                call('jawa/set_bed_owner_type', thing=beds[0]['id'], ownerType='Prisoner')
                sc('RebuildAllMaps', typ=ROOMS)
            verdict = sc('ProofCaptureDown', p, 'RimMandrake.FlowWorks.RM_NorthstarProofs')
            require(verdict.startswith('VERDICT Allowed'), 'ON capture refused: '+verdict)
            call('jawa/ordered_job', pawnId=w, jobDef='RM_CaptureDown', targetAId=p,
                 targetBX=37, targetBZ=int(state(p)['z']))
            step(900)
            s = state(p)
            require(s['prisoner'] == 'True' and s['kept'] == 'True', 'capture did not keep pawn in pit: '+str(s))
            require((int(state(w)['x']), int(state(w)['z'])) not in PIT, 'captor entered pit')
        receipt['captured'] = [state(p) for p in raiders]
        if abort:
            raise RuntimeError('injected abort after capture, before care')
        receipt['feeding'] = []
        for w, p in zip(wardens, raiders):
            # An available remote bed must not induce an ordinary warden transfer.
            require(care(w, p, 'bed')['job'] == 'none', 'warden wants to carry pit prisoner out')
            s0 = state(p)
            mode = 'feed' if s0['downed'] == 'True' else 'deliver'
            job = care(w, p, mode, True)
            require(job['job'] in ('FeedPatient', 'DeliverFood'), 'ordinary food work giver refused: '+str(job))
            step(2400)
            s1 = state(p)
            if mode == 'feed' and s1['downed'] != 'True' and float(s1['food']) <= float(s0['food']) + 0.2:
                # The scene downs the raiders by force (pawn_force_incapacitate, no bleeding), and that can wear off in the
                # wait: FeedPatient ends on a patient who stands, and the drafted warden takes no new work by itself. A
                # standing prisoner's ordinary giver is DeliverFood, read here as for one who started standing (the scene
                # walk of 2026-12-15 on ArchBig: 1 run of 6 had the second prisoner stand up and eat nothing; 5 PASS).
                receipt.setdefault('stood_up_during_feed', []).append({'prisoner': p, 'after_feed': s1})
                job = care(w, p, 'deliver', True)
                require(job['job'] == 'DeliverFood', 'ordinary food work giver refused a prisoner who stood up: '+str(job))
                step(2400)
                s1 = state(p)
            # recorded before the check, so a failing pair leaves its readings (visit 1 of 0.2.0: the second pair failed and
            # left none, and the run could not be classed)
            receipt['feeding'].append({'before': s0, 'workgiver': job, 'after': s1, 'worker': state(w)})
            require(float(s1['food']) > float(s0['food']) + 0.2, 'no ingestion after ordinary feeding')
        receipt['tending'] = []
        for w, p in zip(wardens, raiders):
            s0 = state(p)
            if s0['downed'] == 'True' and int(s0.get('tendable', 0)) > 0:
                job = care(w, p, 'tend', True)
                require(job['job'] == 'TendPatient', 'ordinary doctor refuses bedless tending')
                step(3000)
                s1 = state(p)
                require(int(s1['tended']) > int(s0['tended']), 'no wound tended by doctor')
                receipt['tending'].append({'before': s0, 'after': s1, 'workgiver': job})
        for w in wardens:
            call('jawa/set_draft', pawnId=w, drafted=False)
        # BROADEN (Opus): recomputed room/guest state after a save while occupied.
        if save_occupied is not None:
            receipt['occupied_save'] = save_occupied()
            receipt['occupied_load'] = load_occupied()
            quiet_controls()
            step(2500)
            receipt['occupied_reload'] = [state(p) for p in raiders]
            require(all(s['kept'] == 'True' for s in receipt['occupied_reload']),
                    'occupied save reload lost the bedless prison')
            require(all(care(w, p, 'bed')['job'] == 'none' for w,p in zip(wardens,raiders)),
                    'reload offers a remote bed transfer')
        # BROADEN (Opus): a prison must also work once its inmate can stand. If the
        # captured injuries have not healed in a day, heal ONE fixture for this
        # separate transition probe; do not count that as natural recovery.
        # RULED OUT: delivery path failure. The meal reached the pit in both
        # diagnostic arms; a rested inmate ate, while an exhausted inmate slept
        # beside it. Run this awake probe BEFORE the day, with no Rest refill.
        awake = raiders[0]
        receipt['awake_transition'] = {'before': state(awake), 'fixture_healed': False}
        if state(awake)['downed'] == 'True':
            call('jawa/pawn_health', pawn=awake, action='healAll', confirmDestructive=True)
            receipt['awake_transition']['fixture_healed'] = True
        # Hungry again ONCE at the start of this distinct self-feeding probe.
        for w in wardens:
            call('jawa/set_draft', pawnId=w, drafted=True)
        for x,z in PIT:
            call('jawa/destroy_batch', rects='%d,%d,1,1' % (x,z), categories='Item')
        call('jawa/pawn_need', pawn=awake, action='need', need='Food', level=0.1)
        require(state(awake)['downed'] == 'False', 'awake probe never stood up')
        require(float(state(awake)['rest']) > 0.3, 'UNMEASURED SITE: upright-feeding subject is exhausted')
        job = care(wardens[0], awake, 'deliver', True)
        require(job['job'] == 'DeliverFood', 'awake prisoner gets no ordinary meal delivery')
        step(3000)
        s = state(awake)
        require(float(s['food']) > 0.3 and s['kept'] == 'True', 'awake prisoner failed to eat delivered meal')
        require(care(wardens[0], awake, 'bed')['job'] == 'none', 'awake prisoner gets remote bed transfer')
        receipt['awake_transition'].update({'after': s, 'workgiver': job})
        for w in wardens:
            call('jawa/set_draft', pawnId=w, drafted=False)
        # The hold: normal work, observed at intervals, no need refills or healing; every read asks for the way out.
        start = clock()
        receipt['day'] = []
        for _ in range(PRISON_HOLD_TICKS // PRISON_HOLD_STEP):
            step(PRISON_HOLD_STEP)
            states = [state(p) for p in raiders]
            for s in states:
                require(s['kept'] == 'True' and s['dead'] == 'False', 'prisoner escaped or died: '+str(s))
                require((int(s['x']), int(s['z'])) in PIT, 'prisoner moved out of hole')
                require(s.get('held') == 'True', 'the hole does not hold the prisoner (an escape route): '+str(s))
                require(float(s['food']) > 0, 'prisoner starved')
            receipt['day'].append({'tick': clock(), 'prisoners': states})
        receipt['day_ticks'] = clock()-start
        require(receipt['day_ticks'] >= PRISON_HOLD_TICKS, 'the hold was cut short')
        # Ordinary bed prison still functions with pit rooms OFF (remote ground bed).
        setting('superdeepRoomsEnabled', False)
        sc('RebuildAllMaps', typ=ROOMS)
        ordinary = spawn('Pirate', (46, 39), 'hostile')
        call('jawa/pawn_gear', pawn=ordinary, action='clear')
        call('jawa/pawn_force_incapacitate', pawn=ordinary, action='downed', allowBleedingWounds=False)
        call('jawa/ordered_job', pawnId=wardens[0], jobDef='Capture', targetAId=ordinary,
             targetBId=beds[0]['id'])
        step(2400)
        receipt['ordinary_off'] = state(ordinary)
        require(receipt['ordinary_off']['prisoner'] == 'True' and receipt['ordinary_off']['inBed'] == 'True',
                'ordinary bed capture broken with pit rooms OFF')
        require(receipt['ordinary_off'].get('held') == 'False',
                'the held read calls a prisoner in a ground bed held: it cannot see a way out (foil)')
        receipt['behavior'] = 'PASS'
    finally:
        receipt['restore'] = {'settings': {}, 'errors': []}
        errors = receipt['restore']['errors']
        if saved:
            try:
                reload_snapshot()
                receipt['restore']['rect'] = sc('Rect', RECT)
                require(receipt['restore']['rect'] == receipt.get('before'),
                        'snapshot terrain/liquid/things differ after reload')
            except Exception as e:
                errors.append(repr(e))
        # A failed reload/fingerprint must NEVER skip the remaining static restores.
        for name, value in prior.items():
            try:
                call('jawa/mod_settings_field', typeName=SETTINGS, field=name, action='set', value=str(value))
                got = call('jawa/mod_settings_field', typeName=SETTINGS, field=name, action='get')['value']
                receipt['restore']['settings'][name] = {'before': value, 'after': got}
                require(str(got).lower() == str(value).lower(), 'setting not restored: '+name)
            except Exception as e:
                errors.append(repr(e))
        receipt['restore']['debug'] = {}
        for name, value in prior_debug.items():
            try:
                r = call('jawa/debug_settings', action='set', field=name, value=value)
                receipt['restore']['debug'][name] = {'before': value, 'after': r.get('valueAfter')}
                require(r.get('valueAfter') is value, 'debug field not restored: '+name)
            except Exception as e:
                errors.append(repr(e))
        try:
            sc('RebuildAllMaps', typ=ROOMS)
        except Exception as e:
            errors.append(repr(e))
        receipt['governor_resumes'] = list(CG.BENIGN_STOPS[stops_begin:])
        for pid in fixtures:
            CG.withdraw_fixture(pid)
        receipt['restore']['status'] = 'FAIL' if errors else 'PASS'
        require(not errors, 'restore failed: '+str(errors))



# =====================================================================================================================
# Stage 3 scene entries (FlowWorks 0.1.0 Maturation Stage 3 "reconcile", 2026-11-14). One function per in-game test of
# design/concepts/FlowWorks/version/test_table.json, from the scene's start / action / expect / control in
# design/concepts/FlowWorks/scenes.json (sc_geyser_tub and sc_coating_wash from the two bars his card added 2026-11-14).
# Status: WRITTEN, IMPORT-CHECKED AND LINT-CHECKED (every bridge call literal and in the tool schema), NEVER RUN. They run
# in Stage 6:  python.exe concept_scenes.py --scene <scene_name> --out <json>   (bridge held; minimal list + FlowWorks,
# except scene_walk_moat_season, which is the full list). Stage 6 owns the coordinates (one dense prepared map) and the
# first-run harness repairs. A row reads PASS, FAIL (MOD), or UNMEASURED (HARNESS: a read came back without the field);
# a hook the mod does not have yet (wetting probe, toss-flame order, raider fetch, coating condition) is a FAIL by design:
# those scenes are red until their behaviour is built. UNVERIFIED argument shapes, for Stage 6's first run to settle:
# list_things / list_pawns / inspect_string `rect` strings, set_plants `ops`, set_terrain_batch `ops`, and the verbs after
# ';' passed to ProofCover and ProofDrainGate (their read forms are documented in the C#; the verbs are not).
# =====================================================================================================================
EXC = 'RimMandrake.FlowWorks.RM_PromotionProofs'
NSP = 'RimMandrake.FlowWorks.RM_NorthstarProofs'
FLUIDID = 'RimMandrake.FlowWorks.RM_FluidIdentityProof'
HPROBE = 'RimMandrake.FlowWorks.Hose.HoseProbe'
WATER, TAR, FUEL, OIL = 'RM_Fluid_Water', 'RM_Fluid_Tar', 'RM_Fluid_Chemfuel', 'RM_Fluid_Oil'
O = (60, 60)  # scene origin on the prepared map; Stage 6 moves it to the dense map's free block


class _Stage:
    """The shared half of every Stage 3 scene: recorded calls, settings restored, real ticks, rows, restore in finally."""

    def __init__(self, B, receipt, name):
        self.B, self.r, self.prior = B, receipt, {}
        receipt.update({'scene': name, 'rows': [], 'calls': receipt.get('calls', [])})
        self.reload = None
        # the camera on the cells this scene stages, before each clock (owner 2026-12-07: "point the camera where the tests
        # are"); a courtesy, its notes go to receipt['camera'] and never to a row (test_camera.py)
        self.aim = test_camera.Aim()
        self.save_mid = self.load_mid = None   # a second, mid-way save (scene_walk_moat_season); main passes them

    def again(self):
        """Back to the scene-begin snapshot for the control case (settings stay as poked; restored at the end)."""
        self.reload()

    # an order the game may refuse is a reading (the row decides), not a staging fault
    SOFT = ('jawa/order_pawn', 'jawa/flowworks_job_probe', 'jawa/ordered_job')

    def call(self, tool, **kw):
        r = self.B.call(tool, **kw)
        self.r['calls'].append({'tool': tool, 'args': kw, 'result': r})
        self.aim.seen(tool, kw)
        if isinstance(r, dict):
            require(tool in self.SOFT or r.get('success') is not False, '%s refused: %s' % (tool, r))
        return r

    def sc(self, typ, method, arg=''):
        r = self.B.call('jawa/static_call', type=typ, method=method, args=arg)
        self.r['calls'].append({'tool': 'jawa/static_call', 'args': [typ, method, arg], 'result': r})
        return str((r or {}).get('result', 'REFUSED: no result %s' % r))

    def hp(self, cmd):
        """One HoseProbe verb (census | lay: | pump: | tank: ...), recorded; a reply that never came is {'success': False}."""
        r = self.B.probe_of(HPROBE, cmd, 20.0, 0.3)
        r = r if isinstance(r, dict) else {'success': False, 'raw': r}
        self.r['calls'].append({'tool': 'hose_probe', 'args': cmd, 'result': r})
        return r

    def setting(self, name, value, typ=SETTINGS):
        if (typ, name) not in self.prior:
            self.prior[(typ, name)] = self.B.call('jawa/mod_settings_field', typeName=typ, field=name, action='get').get('value')
        self.B.call('jawa/mod_settings_field', typeName=typ, field=name, action='set', value=str(value))

    def restore_settings(self):
        for (typ, name), v in self.prior.items():
            self.B.call('jawa/mod_settings_field', typeName=typ, field=name, action='set', value=str(v))

    def ticks(self, n):
        note = self.aim.before_clock(self.B.call)
        if note:
            self.r.setdefault('camera', []).append(note)
        # governed chunks (jawa/safe_advance, many ticks a frame); step_game_ticks ran one tick a frame (Stage 6 visit 1)
        self.B.ticks(n)

    def after_load(self, load):
        """`load` (a snapshot or a mid-way save reload), then the camera is aimed again at the next clock: a load puts it
        back on the save's own place."""
        if load is None:
            return None

        def loaded(*a, **kw):
            try:
                return load(*a, **kw)
            finally:
                self.aim.loaded()
        return loaded

    def ticks_fed(self, n, chunk=2500):
        """n ticks in chunks, every colonist's Food topped up between them: the calm site's colonists starve inside one
        game day and the governor stops the advance (sc_canal_film_crops, visit 1 2026-12-07: 'starving' at tick 480)."""
        while n > 0:
            for p in self.call('jawa/list_pawns', faction='player').get('pawns') or []:
                if p.get('id') and not p.get('dead'):
                    self.B.call('jawa/pawn_need', pawn=p['id'], action='need', need='Food', level=1.0)
            self.ticks(min(chunk, n))
            n -= chunk

    def pulse(self, n):
        self.B.call('jawa/flowworks_pulse', count=n, x=0, z=0, w=0, h=0, includeBodies=False)

    def dig(self, cells, levels, water_m=-1):
        for c in cells:
            self.call('jawa/flowworks_excavation_drive', x=c[0], z=c[1], deepenLevels=levels, setBodyWaterM=water_m)

    def fill(self, cells, metres, fluid):
        for c in cells:
            txt = self.sc(FLUIDID, 'ProofFillWithFluid', '%d,%d,%g,%s' % (c[0], c[1], metres, fluid))
            require(txt.startswith('FILLED'), 'fill %s with %s: %s' % (c, fluid, txt))

    def cells(self, cells):
        xs, zs = [c[0] for c in cells], [c[1] for c in cells]
        r = self.call('jawa/flowworks_excavation_rect', x=min(xs), z=min(zs), w=max(xs) - min(xs) + 1, h=max(zs) - min(zs) + 1)
        m = {(q['x'], q['z']): q for q in r.get('rows') or []}
        return [m.get(c, {}) for c in cells]

    def dl(self, cells):
        return [q.get('dl') for q in self.cells(cells)]

    def pawn(self, kind, at, faction, xeno=True):
        kw = {'xenotype': 'Baseliner'} if xeno else {}             # an animal has no xenotype
        r = self.call('jawa/spawn_pawn', kindDef=kind, x=at[0], z=at[1], faction=faction, count=1, **kw)
        ids = [p['id'] for p in r.get('pawns', [])]
        require(len(ids) == 1, 'spawn failed: %s' % r)
        return ids[0]

    def kill(self, pid):
        """A corpse where the pawn stood: spawn_pawn takes no kill flag; pawn_force_incapacitate kills by id."""
        self.call('jawa/pawn_force_incapacitate', pawn=pid, action='kill')
        return pid

    def clear(self, rect, categories):
        """destroy_batch on rect (it never removes pawns), then every living pawn in rect vanishes by id."""
        x, z, w, h = (int(v) for v in rect.split(','))
        for p in self.call('jawa/list_pawns', rect=rect, limit=500).get('pawns') or []:
            if p.get('id') and not p.get('dead'):
                self.call('jawa/pawn_force_incapacitate', pawn=p['id'], action='vanish')
        return self.call('jawa/destroy_batch', rects=rect, categories=categories)

    def walk(self, pid, at, wait=1500):
        return self.call('jawa/order_pawn', pawnId=pid, x=at[0], z=at[1], waitTicks=wait, draft=True)

    def shot(self, tag, at, w=12, h=12):
        self.B.call('rimworld/screenshot_cell_rect', x=at[0], z=at[1], width=w, height=h, fileName='%s_%s' % (self.r['scene'], tag),
                    suppressMessage=True)

    def row(self, rid, ok, detail, unmeasured=False):
        self.r['rows'].append({'id': rid, 'status': 'UNMEASURED' if unmeasured else ('PASS' if ok else 'FAIL'),
                               'kind': 'HARNESS' if unmeasured else 'MOD', 'detail': str(detail)[:400]})

    def done(self):
        self.r['status'] = 'PASS' if self.r['rows'] and all(x['status'] == 'PASS' for x in self.r['rows']) else 'FAIL'
        return self.r


def _line(x, z, n, dx=1, dz=0):
    return [(x + i * dx, z + i * dz) for i in range(n)]


def _run(name, body):
    """Every scene: snapshot, body(stage), restore (settings, then the snapshot reload) even on an assertion."""
    def scene(B, snapshot, reload_snapshot, receipt, save_mid=None, load_mid=None):
        S = _Stage(B, receipt, name)
        S.reload, S.save_mid, S.load_mid = S.after_load(reload_snapshot), save_mid, S.after_load(load_mid)
        snapshot()
        try:
            body(S)
        except AssertionError as e:
            S.row(name + '_staging', False, repr(e), unmeasured=True)
        finally:
            S.restore_settings()
            reload_snapshot()
        return S.done()
    scene.__name__ = name
    return scene


def _fill_front(S):
    a, b = _line(O[0], O[1], 12), _line(O[0], O[1] + 4, 12)
    S.dig(a + b, 4)                                            # D2 = four half-metre notches
    S.row('FF_start_dry', all(v in (0, None) for v in S.dl(a + b)) and None not in S.dl(a + b), S.dl(a + b))
    seen = []
    S.dig([(O[0] - 1, O[1]), (O[0] - 1, O[1] + 4)], 4)          # the head cell is dug too: a fill needs an excavated cell
    S.fill([(O[0] - 1, O[1])], 2.0, WATER); S.fill([(O[0] - 1, O[1] + 4)], 2.0, TAR)
    for _ in range(12):
        S.pulse(1); seen.append((S.dl(a), S.dl(b)))
    front = [sum(1 for v in w if v) for w, _ in seen], [sum(1 for v in t if v) for _, t in seen]
    S.row('FF_front_cell_by_cell', all(y - x <= 2 for x, y in zip(front[0], front[0][1:])) and front[0][-1] == 12, front[0])
    S.row('FF_tar_behind_water', all(t <= w for w, t in zip(*front)), front)
    banks = S.dl(_line(O[0], O[1] + 1, 12) + _line(O[0], O[1] + 3, 12))
    S.row('FF_banks_dry', all(not v for v in banks), banks)
    S.shot('front', O, 14, 6)


def _one_surface(S):
    canal = _line(O[0], O[1], 10)
    pit = [(O[0] + 10 + i, O[1] + j) for i in range(3) for j in range(-1, 2)]
    S.dig(canal, 2); S.dig(pit, 8)
    # Stage 6 visit 1: one head cell of 1.5 m drained whole into the 4 m pit and left the canal dry, so the canal and the
    # pit are filled at two different heights instead and must settle to ONE surface. ProofLevelSurface prints
    # "OK <bodies> worst <gap> m;x,z:squares:gap:min:max;..." (it never printed spread=/ok=, which the draft parsed).
    S.fill(canal, 0.8, WATER); S.fill(pit, 3.0, WATER)
    S.pulse(30); S.ticks(5000)                                 # two game hours
    lv = S.sc(NSP, 'ProofLevelSurface', '%d,%d,%d,%d' % (O[0], O[1] - 1, 13, 3))
    head = lv.split(';')[0].split()
    body = (lv.split(';') + ['', ''])[1].split(':')
    one = len(head) >= 4 and head[0] == 'OK' and head[1] == '1' and float(head[3]) <= 0.01
    S.row('ONE_level_every_cell', one and len(body) >= 2 and body[1].isdigit() and int(body[1]) >= len(canal) + len(pit), lv)
    plot1 = S.cells(canal + pit)
    # rot 1 (East): a shut sluice seals the one edge its panel faces (RM_PitTrapMath.PanelSealsStep); spawn_batch's default
    # rot 0 faced the north bank, and the canal runs along x, so the gate sealed nothing in it (run sc_one_surface_OLDDLL_
    # 20261128T172342: both sides 10859 dL, the gate shut and sealing)
    S.call('jawa/spawn_batch', ops='RM_Sluice:%d,%d' % (O[0] + 5, O[1]), rot=1)
    gate0 = S.sc(DOORS, 'ProofLiquid', 'current|%d,%d' % (O[0] + 5, O[1]))   # the sluice as spawned: open? sealing?
    # a shut sluice seals the ONE edge its panel faces (Rot4, RM_FlowDoorRules.SealPanel): read which edge that is
    rot = [t.get('rot') for t in (S.call('jawa/list_things', defName='RM_Sluice', rect='%d,%d,1,1' % (O[0] + 5, O[1]))
                                       .get('things') or [])]
    S.fill(canal[:4], 1.0, WATER)
    S.pulse(30)
    gate1 = S.sc(DOORS, 'ProofLiquid', 'current|%d,%d' % (O[0] + 5, O[1]))
    S.row('ONE_control_sluice_splits', len(set(S.dl(canal[:4]) + S.dl(canal[6:]))) > 1,
          (S.dl(canal[:4]), S.dl(canal[6:]), gate0, gate1, 'rotation %s' % rot))
    # plot 1 at the bar's own step: the same settled squares, read as whole dL (ProofLevelSurface's F4 metres cannot)
    S.row('ONE_level_every_cell_dl', *_one_dl_verdict(plot1, len(canal) + len(pit)))
    _one_pond_canal(S)


# The bar one_still_surface (tree.json): "one surface level, within one decilitre-step, after it settles". ProofLevelSurface
# prints metres at F4: 1e-4 m = 2 dL (1 dL in one square = 0.5 m / 10000 = 5e-5 m), so it cannot resolve the step and its
# 1 cm row (owner R9, level_surface_bar.TOLERANCE_M) passed the 172 dL (0.86 cm) the kernel fix 464e69c624 removed. The dL
# rows judge the exact integers instead: a dug square stands at dl - d * ONE_U (excavation_rect, whole dL; dry squares carry
# no surface), a one-square pond at stockDl - capacity * ONE_U (RM_LevelSolve.PondSurfaceHeight over its one floor). The F4 read
# stays the cross-check of that arithmetic: a disagreement reads UNMEASURED, never PASS.
ONE_U = 10000                    # RM_LevelSolve.U: decilitres per notch per square
ONE_STEP_DL = 1                  # the bar: within one decilitre-step
ONE_M_PER_DL = 0.5 / ONE_U       # RM_Volume.MetresPerNotch / U
ONE_F4_HALF = 0.5e-4 + 1e-9      # ProofLevelSurface rounds to 4 places: an exact value lies within half of 1e-4 m of it
# Plot 2 is the fault's own regime (LevelExactChecks Exact_long_canal_off_a_small_pond_rests_within_one_decilitre): a dry,
# long dug run off a one-square limited pond. Measured on the twin (scratch wb2141/live2 sweep_old/new, sweep2_old/new:
# level_water.py at 464e69c624^ and at HEAD, 96 + 36 shapes: lines, snakes and blocks of 50..400 squares, pond 1x1/2x2,
# bed 2/4, D 1..3, dry or prefilled): the old kernel's worst rest was a 20 x 20 block at 2 notches beside a deep 1x1
# pond, 204 dL apart; the new kernel's worst anywhere is 1 dL, the integer floor (a total 401 squares cannot split evenly).
DOORS = 'RimMandrake.FlowWorks.RM_FlowDoorRules'   # ProofLiquid: "DOOR RM_Sluice open=.. seals=.. | depth d water w dL"
ONE_BLOCK, ONE_BLOCK_D = 20, 2   # the twin's worst shape (above)
ONE_SETTLE_STEP, ONE_SETTLE_CAP = 20, 600   # pulses; the old twin rested in 40, the new in < 60. Past the cap: UNMEASURED
# The read is one pulse at a time: rest is ONE_SETTLE_STEP equal reads in a row; a state that comes back with the same period
# ONE_CYCLE_SEEN times over is water that never settles, a FAIL of the bar's "after it settles" (MEASURED 2026-11-28 on
# 464e69c624, scratch wb2141/live2/pondtrace_new.json: a 9-pulse cycle, the pond 49..445 dL, its neighbour square dry 8 of 9
# pulses; one phase of it reads a 1 dL gap, so a single read at a chance moment could pass it).
ONE_CYCLE_SEEN = 3


def _one_surfaces(rows):
    """The exact surface (dL from ground) of every WET dug square in excavation_rect rows."""
    return [q['dl'] - q['d'] * ONE_U for q in rows if q.get('dl')]


def _one_dl_verdict(rows, need, extra=()):
    """(ok, detail): every one of `need` squares wet and every surface (theirs and `extra`) within ONE_STEP_DL."""
    s = _one_surfaces(rows) + list(extra)
    wet = sum(1 for q in rows if q.get('dl'))
    gap = max(s) - min(s) if s else None
    return (gap is not None and wet >= need and gap <= ONE_STEP_DL,
            'worst %s dL limit %d wet %d/%d read %d' % (gap, ONE_STEP_DL, wet, need, len(s)))


def _one_settle(keys, rest=None, seen=None):
    """keys: one read per pulse. -> ('rest', i) when the last `rest` reads are equal (i = the first of them); ('cycle', p)
    when the last p * `seen` + 1 reads repeat with period p >= 2 (and are not all one state); else None."""
    rest = ONE_SETTLE_STEP if rest is None else rest
    seen = ONE_CYCLE_SEEN if seen is None else seen
    if len(keys) >= rest and all(k == keys[-1] for k in keys[-rest:]):
        return ('rest', len(keys) - rest)
    for p in range(2, len(keys) // seen + 1):
        w = keys[-(p * seen + 1):]
        if len(w) == p * seen + 1 and all(w[i] == w[i + p] for i in range(len(w) - p)) and len(set(w)) > 1:
            return ('cycle', p)
    return None


def _one_f4_body(lv, need):
    """The ProofLevelSurface body of at least `need` squares -> (min_m, max_m), else None."""
    for part in lv.split(';')[1:]:
        f = part.split(':')
        if len(f) >= 5 and f[1].isdigit() and int(f[1]) >= need:
            try:
                return float(f[3]), float(f[4])
            except ValueError:
                return None
    return None


def _one_pond_canal(S):
    """Plot 2: a deep 1x1 pond, painted and classified fresh, beside a dry ONE_BLOCK square block dug ONE_BLOCK_D notches;
    refill and rain pinned off so the water is closed and still; read every pulse until it rests (_one_settle); one surface
    within 1 dL at rest. Water that cycles instead is a FAIL judged over every phase; no verdict by the cap is UNMEASURED."""
    px, pz = O[0], O[1] + 17                       # (60,77): clear of plot 1 (z 59..61) and its sluice
    block = [(px + 1 + i, pz - ONE_BLOCK // 2 + 1 + j) for i in range(ONE_BLOCK) for j in range(ONE_BLOCK)]
    S.setting('refillEnabled', False); S.setting('rainFillsExcavationsEnabled', False)
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,%d,%d' % (px - 1, pz - ONE_BLOCK // 2, ONE_BLOCK + 3, ONE_BLOCK + 2))
    S.call('jawa/set_terrain_batch', ops='WaterDeep:%d,%d,1,1' % (px, pz))
    b0 = S.call('jawa/flowworks_body_report', x=px, z=pz, classify=True)
    body0 = b0.get('body') or {}
    require(b0.get('formedByThisCall') and body0.get('limitless') is False and body0.get('cellCount') == 1,
            'the pond at (%d,%d) is not a fresh limited one-square body: %s' % (px, pz, b0))
    stock0 = round(body0['stock'] * ONE_U)
    S.dig(block, ONE_BLOCK_D)
    S.pulse(60); S.ticks(5000)                      # the bar's two game hours, after the forced pulses
    floor = round(body0['capacity'] * ONE_U)      # why the capacity: below
    require(stock0 == floor, 'the fresh pond is not full at classification (stock %d dL, capacity %d dL)' % (stock0, floor))
    keys, reads, n = [], [], 60
    while True:
        rows = S.cells(block)
        b = (S.call('jawa/flowworks_body_report', x=px, z=pz, classify=False).get('body') or {})
        keys.append((tuple(q.get('dl') for q in rows), b.get('stock')))
        reads.append((rows, b))
        got = _one_settle(keys)
        if got and got[0] == 'cycle':  # every phase of one period judged; the worst phase is the reading
            p = got[1]
            pond = [round(q['stock'] * ONE_U) for _, q in reads[-p:]]
            gaps = [(lambda v: max(v) - min(v))(_one_surfaces(r) + [d - floor]) for (r, _), d in zip(reads[-p:], pond)]
            wet = [sum(1 for q in r if q.get('dl')) for r, _ in reads[-p:]]
            S.row('ONE_pond_canal_one_surface_dl', False, 'never settles: a %d-pulse cycle seen %d times by pulse %d; worst '
                  '%d dL limit %d over the cycle; pond %d..%d dL; per phase gap dL %s, wet squares %s of %d' % (
                      p, ONE_CYCLE_SEEN, n, max(gaps), ONE_STEP_DL, min(pond), max(pond), gaps, wet, len(block)))
            S.shot('pond_canal', (px, block[0][1]), ONE_BLOCK + 2, ONE_BLOCK)
            return
        if got:
            break
        if n >= ONE_SETTLE_CAP:   # name what still moves: how many squares, by how much, and the gap at the cap
            moved = [k - j for k, j in zip(keys[-1][0], keys[-2][0])] if len(keys) > 1 else []
            S.row('ONE_pond_canal_one_surface_dl', False, 'never rested in %d pulses: the last pulse moved %d squares by '
                  '%s..%s dL, pond stock %s; at the cap %s' % (
                      n, sum(1 for v in moved if v), min(moved or [0]), max(moved or [0]), keys[-1][1],
                      _one_dl_verdict(rows, len(block), extra=(round(keys[-1][1] * ONE_U) - floor,))[1]), unmeasured=True)
            return
        S.pulse(1); n += 1
    # A one-square pond is full at its brim (surface 0), so its floor lies its capacity below it. MEASURED (visit of
    # 2026-11-28, sc_one_surface_OLDDLL_20261128T172058.json): a painted 1x1 WaterDeep classifies with capacity 2.0, not
    # the deep bed of 4 notches; a bed of 4 read the pond 2 m low and the F4 cross-check refused it. Hence the capacity.
    pond_dl = round(b['stock'] * ONE_U)
    pond_s = pond_dl - floor
    ok, why = _one_dl_verdict(rows, len(block), extra=(pond_s,))
    lv = S.sc(NSP, 'ProofLevelSurface', '%d,%d,%d,%d' % (px, block[0][1], ONE_BLOCK + 1, ONE_BLOCK))
    f4 = _one_f4_body(lv, len(block))
    s = _one_surfaces(rows) + [pond_s]
    agree = f4 is not None and abs(f4[0] - min(s) * ONE_M_PER_DL) <= ONE_F4_HALF and abs(f4[1] - max(s) * ONE_M_PER_DL) <= ONE_F4_HALF
    books = pond_dl + sum(q.get('dl') or 0 for q in rows)
    detail = '%s; pond %d dL (surface %d) canal %s..%s; books %d of %d; pulses %d; f4 %s' % (
        why, pond_dl, pond_s, min(s), max(s), books, stock0, n, lv[:160])
    S.row('ONE_pond_canal_one_surface_dl', ok, detail, unmeasured=not agree)
    S.shot('pond_canal', (px, block[0][1]), ONE_BLOCK + 2, ONE_BLOCK)


# sc_source_pays. Visit 1 (2026-11-15) read every row on 'OK -': the draft assumed a natural pond and an edge lake the calm
# site does not have, never dug the pond, dug its moat two rows short of it, and passed SRC_flow_stops_when_empty on twenty
# undug zeros (RIMMANDRAKE_REBUILD_FLOWWORKS_SOURCE_PAYS_SCENE_POND_NEVER_THERE). Now the pond is dug and filled brim-full
# (a 20 x 10 basin: a 0.5 m shelf ring of 40 squares round a 2 m core, one surface; the litres are asserted), a dry 3 m moat
# joined to its east side draws it, a sink at tap 0 is the control, an unlimited sink empties it, locked rain refills it
# (read three times: some, not instant, rising). The bar (tree.json source_pays_and_refills, no_full_source_after_draw): the
# pond's litres AND its wet-square count fall, an emptied pond stops paying, rain refills it with visible progress, an
# edge body reads Endless and never drops. The calm site has no limitless body: that row reads UNMEASURED with its reason
# (the read is owed on the river site), never a faked endless source. A vacuous read (REFUSED, all-zero, an event that never
# happened: no draw, no rain) is UNMEASURED, never PASS. Offline half: selftest_source_pays_scene.py.
SRC_MAPCTL = 'RimMandrake.FlowWorks.MapControls.RM_MapControls'
SRC_CORE_LV, SRC_SHELF_LV, SRC_MOAT_LV, SRC_MOAT_N = 4, 1, 6, 60      # notches (0.5 m): core 2 m, shelf 0.5 m, moat 3 m
SRC_LAKE_PROBES = ((105, 135), (100, 130), (38, 5))   # river site cells that read Endless (visit_1 sc_river__endless_read)
# The bound on following the film to 0 L. Danger: a sink whose draw never ends (an endless pond, a creeping film) holds the
# bridge forever. Evidence (visit_2/evidence/exp/source_pays_long.json): under the wet line the sink drew 2.98 notches in 50
# pulses with ~17 notches of film left (53 L at the probe, 160 core squares), so a draw that falls with the film needs about
# ln(17 / 0.0002) / (2.98 / 50 / 17) ~ 3,200 pulses to the last dL. Past the bound the row reads UNMEASURED, never PASS.
SRC_FILM_PULSES = 4000


def _src_wet(dls, wet_dl):
    """How many squares stand wetter than wet_dl; None when the vector cannot carry a verdict (absent or all zero)."""
    return None if _vacuous(tuple(dls)) or any(v is None for v in dls) else sum(1 for v in dls if v > wet_dl)


def _src_drained(S, tid):
    """The sink's own drained total from Report(); None when the report or its line is missing."""
    import re
    rep = S.sc(SRC_MAPCTL, 'Report')
    m = re.search(r'sink %s\b[^\n]*?drained=([\d.]+)' % re.escape(tid), rep) if tid else None
    return float(m.group(1)) if m else None


def _src_sink(S, at, rate):
    """Place an RM_FlowSink (rate < 0 = unlimited); its ThingID, or None with the reply when the game refused."""
    rep = S.sc(SRC_MAPCTL, 'PlaceSink', '%d,%d|any|%g' % (at[0], at[1], rate))
    parts = rep.split()
    return (parts[2] if rep.startswith('OK sink ') and len(parts) > 2 else None), rep


def _src_rain(S):
    r = S.call('jawa/weather_get')
    return ((r or {}).get('weather') or {}).get('rainRate')


def _src_lake(S):
    """SRC_lake_reads_endless: only on a map with a limitless body; the calm site has none, so it reads UNMEASURED."""
    r = S.call('jawa/flowworks_pulse', count=1, x=0, z=0, w=0, h=0, includeBodies=True)
    pulses = (r or {}).get('pulses') or []
    bodies = (pulses[-1].get('bodies') if pulses else None)
    if bodies is None:
        return S.row('SRC_lake_reads_endless', False, 'no body census came back: %s' % str(r)[:200], unmeasured=True)
    endless = [b for b in bodies if b.get('limitless')]
    if not endless:
        return S.row('SRC_lake_reads_endless', False, 'this map has no limitless body (%d bodies, none limitless): the calm site '
                     'has no edge lake or river, so the Endless read is owed on the river site (visit_1/evidence/'
                     'sc_river__endless_read.txt); never faked' % len(bodies), unmeasured=True)
    reads = [(c, S.sc(NSP, 'ProofReadout', '%d,%d' % c)) for c in SRC_LAKE_PROBES]
    hit = next((c for c, t in reads if 'ndless' in t), None)
    if hit is None:
        return S.row('SRC_lake_reads_endless', False, ('limitless bodies %s but no probe cell reads Endless' %
                                                       [b.get('id') for b in endless], reads), unmeasured=True)
    stock0 = {b.get('id'): b.get('stock') for b in endless}
    moat = _line(hit[0] + 1, hit[1], 10)
    S.dig(moat, 2)
    r = S.call('jawa/flowworks_pulse', count=60, x=0, z=0, w=0, h=0, includeBodies=True)
    pulses = (r or {}).get('pulses') or []
    stock1 = {b.get('id'): b.get('stock') for b in (pulses[-1].get('bodies') or [] if pulses else [])}
    took = S.dl(moat)
    if _vacuous(tuple(took)):
        return S.row('SRC_lake_reads_endless', False, ('the moat beside the Endless body took nothing: no draw to judge', took),
                     unmeasured=True)
    S.row('SRC_lake_reads_endless', all(stock1.get(k) is not None and stock1[k] >= v for k, v in stock0.items()),
          (hit, stock0, stock1, sum(took)))


def _src_lake_site(S):
    """SRC_lake_reads_endless needs an edge body, which the calm site has not: read it on the scene's own map when that map
    has a limitless body, else on the river site (test_site_saves 'river', RM_TestSite_river_v3, built on the fw_gss_sitting
    tier), loaded here; the scene's finally reloads its calm snapshot after. HARNESS (visit 4, 2026-11-21): the row read
    UNMEASURED on every run since visit 1 because nothing ever took it to the river site. A river site that does not load
    verified is UNMEASURED (SITE), never a pass."""
    r = S.call('jawa/flowworks_pulse', count=1, x=0, z=0, w=0, h=0, includeBodies=True)
    pulses = (r or {}).get('pulses') or []
    bodies = pulses[-1].get('bodies') if pulses else None
    if bodies is not None and any(b.get('limitless') for b in bodies):
        return _src_lake(S)
    import test_site_saves as T
    loaded = T.load_site(S.B.call, 'river')
    S.aim.loaded()
    S.r['lake_site'] = {k: loaded.get(k) for k in ('site', 'save', 'verified', 'problems')}
    if not loaded.get('verified'):
        return S.row('SRC_lake_reads_endless', False, 'the river site did not load verified (it is built on the fw_gss_sitting '
                     'tier): %s' % str(loaded.get('problems'))[:240], unmeasured=True)
    return _src_lake(S)


def _src_pond(S):
    """The pond every source scene stages: a 20 x 10 basin dug and filled brim-full (a 0.5 m shelf ring round a 2 m core,
    one surface), clear weather locked so no rain falls while draws are read. -> P: the cells, the probe read and the
    full pond's readings (full litres, its squares' dL, the wet line, the wet-square count)."""
    import types
    P = types.SimpleNamespace()
    P.core = [(O[0] + i, O[1] + j) for i in range(20) for j in range(1, 9)]
    P.shelf = [(O[0] + i, O[1] + j) for i in range(20) for j in (0, 9)]
    P.pond = P.shelf + P.core
    P.probe = (O[0] + 10, O[1] + 5)
    P.moat = _line(O[0] + 20, O[1] + 5, SRC_MOAT_N)        # joined to the core square (O+19, O+5)
    P.sink_at = (O[0] - 1, O[1] + 5)                       # undug, beside the core square (O, O+5): the sink reaches it
    P.read = lambda: _litres(S.sc(NSP, 'ProofReadout', '%d,%d' % P.probe))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)   # no rain while the draws are read
    S.dig(P.shelf, SRC_SHELF_LV); S.dig(P.core, SRC_CORE_LV)
    S.fill(P.shelf, SRC_SHELF_LV * 0.5, WATER); S.fill(P.core, SRC_CORE_LV * 0.5, WATER)
    S.pulse(5)
    P.full, P.d0 = P.read(), S.dl(P.pond)
    require(P.full is None or P.full > 0, 'the filled pond reads no water at %s: %s' % (P.probe, P.full))
    P.wet_dl = ((max(v for v in P.d0 if v is not None) / (SRC_CORE_LV * 10.0))
                if not _vacuous(tuple(P.d0)) and None not in P.d0 else 0)
    P.wet0 = _src_wet(P.d0, P.wet_dl)
    P.blind = P.wet0 is None                               # the filled pond's own squares read empty: the rect is blind
    return P


def _src_draw_rows(S, P):
    """SRC_pond_drops, SRC_shore_recedes (a dry 3 m moat joined to the pond draws it: litres AND wet squares fall) and
    SRC_control_tap_zero (a sink at tap 0 takes nothing). -> the litres after the moat's draw."""
    full, wet_dl, wet0, read = P.full, P.wet_dl, P.wet0, P.read
    S.dig(P.moat, SRC_MOAT_LV); S.pulse(200)
    drawn, d1, took = read(), S.dl(P.pond), S.dl(P.moat)
    wet1 = _src_wet(d1, wet_dl)
    paid = not _vacuous(tuple(took)) and None not in took
    if full is None or drawn is None or P.blind:
        S.row('SRC_pond_drops', False, ('the readout carried no litres or the pond squares read empty', full, drawn, P.d0[:4]),
              unmeasured=True)
    else:
        S.row('SRC_pond_drops', paid and drawn < full, ('litres', full, drawn, 'moat took', sum(v or 0 for v in took)))
    if wet0 is None or wet1 is None:
        S.row('SRC_shore_recedes', False, ('the wet-square vector was empty or all zero', P.d0[:4], d1[:4]), unmeasured=True)
    else:   # the bar's no_full_source_after_draw: fewer wet squares after the draw than before, not just a smaller number
        S.row('SRC_shore_recedes', paid and wet1 < wet0, ('wet squares', wet0, wet1))
    tid, rep = _src_sink(S, P.sink_at, 0)
    if tid is None:
        S.row('SRC_control_tap_zero', False, ('the tap-0 sink was not placed', rep), unmeasured=True)
    else:
        S.pulse(60)
        held, dz = read(), _src_drained(S, tid)
        if held is None or dz is None or drawn is None:
            S.row('SRC_control_tap_zero', False, ('no litres or no drained total', drawn, held, dz), unmeasured=True)
        else:   # scenes.json control: the Sink tap set to zero -> the pond does not drop beyond the moat's take
            S.row('SRC_control_tap_zero', dz == 0 and held >= drawn * 0.98, ('litres', drawn, held, 'drained', dz))
        S.sc(SRC_MAPCTL, 'Remove', tid)
    return drawn


def _src_empty_rows(S, P):
    """SRC_flow_stops_when_empty: an unlimited sink draws the pond to its wet line, then follows the film to 0 L and 0 dL;
    PASS only on a pond at 0 L and 0 dL whose drained total then stands still."""
    read, wet_dl, pond, blind = P.read, P.wet_dl, P.pond, P.blind
    tid, rep = _src_sink(S, P.sink_at, -1)
    if tid is None:
        S.row('SRC_flow_stops_when_empty', False, ('the unlimited sink was not placed', rep), unmeasured=True)
        return
    # Draw to the wet line first, followed while the sink still drains (visit 3, 2026-11-21: after a flat 500 pulses the
    # pond held 208 L and the sink was still drawing, 502.6 -> 514.3, so the row read a pond not yet empty as one that
    # never stops: HARNESS). Same bound as the film follow: a pond not dry by then never empties (FAIL, the endless_pond case).
    wet_pulses = 0
    while wet_pulses < SRC_FILM_PULSES:
        before = _src_drained(S, tid)
        S.pulse(100); wet_pulses += 100
        if all(v is not None and v <= wet_dl for v in S.dl(pond)) or before is None or _src_drained(S, tid) == before:
            break
    dry = all(v is not None and v <= wet_dl for v in S.dl(pond))
    # His ruling POND_PUMP_FIX_LAST_DROP_COUNTS ('ponds pump to last dL'): under the wet line the sink still draws the
    # film, slowly, so the draw is followed to 0 L and 0 dL, not stopped at the wet line
    # (RIMMANDRAKE_REPIN_SOURCE_PAYS_FILM_IS_NOT_A_LEAK). A chunk that draws nothing ends the follow (stuck film).
    film = 0
    while dry and film < SRC_FILM_PULSES:
        left = read()
        if left is None or (left <= 0 and not any(S.dl(pond))):
            break
        before = _src_drained(S, tid)
        S.pulse(100); film += 100
        if before is None or _src_drained(S, tid) == before:
            break
    dr1, dp = _src_drained(S, tid), S.dl(pond)
    S.pulse(50)
    dr2, empty = _src_drained(S, tid), read()
    why = ('pond dry', dry, 'drained', dr1, dr2, 'litres', empty, 'max dL', max(dp) if None not in dp else dp,
           'film pulses', film, 'wet-line pulses', wet_pulses)
    if dr1 is None or dr2 is None or not dr1 > 0 or blind or empty is None or None in dp:
        S.row('SRC_flow_stops_when_empty', False, ('no drained total, no litres, the sink drained nothing (the draw never '
                                                   'happened) or the pond squares read empty when full', rep, why, blind),
              unmeasured=True)
    elif dry and (empty > 0 or any(dp)) and dr2 > dr1 and film >= SRC_FILM_PULSES:
        S.row('SRC_flow_stops_when_empty', False, ('the film was still draining after %d pulses: the last dL was not '
                                                   'reached in the bound' % film,) + why, unmeasured=True)
    else:   # PASS only on a pond at 0 L and 0 dL whose drained total then stands still
        S.row('SRC_flow_stops_when_empty', dry and empty == 0 and not any(dp) and dr2 == dr1, why)
    rm = S.sc(SRC_MAPCTL, 'Remove', tid)
    require(rm.startswith('OK removed'), 'the sink would not come off before the rain: %s' % rm)


def _src_refill_long(S, P):
    """sc_source_pays' rain: 14,000 ticks of locked rain on the emptied pond, read three times (some, not instant, rising)."""
    read, full = P.read, P.full
    S.setting('rainFillPerPulse', SRC_RAIN_FILL)
    S.call('jawa/weather_set', unlock=True)
    S.call('jawa/weather_set', weather='Rain', lockWeather=True)
    start = read()
    S.ticks(4000)
    rain, s1 = _src_rain(S), read()
    S.ticks(5000); s2 = read()
    S.ticks(5000); s3 = read()
    S.call('jawa/weather_set', unlock=True)
    series = (start, s1, s2, s3)
    if not rain:
        S.row('SRC_refill_visible', False, ('no rain fell (rainRate %s): the refill was never asked' % rain, series),
              unmeasured=True)
    elif None in series or full is None:
        S.row('SRC_refill_visible', False, ('the readout carried no litres', series), unmeasured=True)
    else:   # some water came back, not all at once (false_pass: refill is instant), and it kept rising
        S.row('SRC_refill_visible', s3 > start and s1 < full and s1 <= s2 <= s3 and s3 > s1, ('litres', series, 'full', full))


def _source_pays(S):
    """sc_source_pays, the composite (his look; it decides no bar since the split, RIMMANDRAKE_SHRINK_FLOWWORKS_SCENES_
    HUNG_BRIDGE_RAN_27_TIMES): sc_source_draws, the empty-pond follow, sc_source_refills' long form and sc_lake_endless
    on one run."""
    P = _src_pond(S)
    _src_draw_rows(S, P)
    _src_empty_rows(S, P)
    _src_refill_long(S, P)
    _src_lake_site(S)


# sc_source_pays split in three (RIMMANDRAKE_SHRINK_FLOWWORKS_SCENES_HUNG_BRIDGE_RAN_27_TIMES, design/specs/2026-11-24-
# oversized-scenes/table.md section 1: about eight claims, two mod lists, up to 8,000 pulses and 14,000 ticks; 13 runs, 10 not
# passed). sc_source_draws: one draw and the tap-0 control. sc_source_refills: rain on an emptied pond, two reads 1,000 ticks
# apart once the rain reaches it. sc_lake_endless: the edge body on the river site (its own tier, fw_gss_sitting).
SRC_RAIN_STEP = 500       # ticks between reads, before the first water and while waiting for the next rise
# The bound on waiting for the rain to reach the pond. Danger: a pond the rain never reaches holds the bridge forever.
# Measured need: visit 12 (2026-11-24, sc_source_pays_20261124T231728) read the emptied pond 0 L 4,000 ticks into locked
# rain and 2,327 L at 9,000; this is ten times 9,000. Past it the row reads FAIL (the rain fell, the pond never refilled).
# The same bound holds the wait for the next rise after the first water: rain lands in lumps more than 1,000 ticks apart
# (live 2026-11-25, bundle_shrink_20261125: 0 L until 4,500 ticks, then 1,250 L, and 1,250 L again 1,000 ticks later).
SRC_RAIN_ONSET_MAX = 90000
# The refill claim is "visible, not instant, rising", not a rate: both refill reads run rain at 0.1 notch a pulse, the rate
# the bound above and the 14,000-tick long form were measured at. The shipped 0.01 (5 cm a rain-hour,
# RIMMANDRAKE_SLOW_RAIN_FILL_PIT_BRIMS_IN_ONE_NIGHT) lands no notch in the long form's window. Restored by the scene's end.
SRC_RAIN_FILL = 0.1


def _source_draws(S):
    """sc_source_draws: a moat drawing a full pond lowers its litres and pulls its shore back; a sink at tap 0 takes
    nothing (the control: no hidden draw). The emptied pond's stop is decided offline (T_STOCK, PY_PUMP_DRAW_CONSERVES)."""
    P = _src_pond(S)
    _src_draw_rows(S, P)
    S.call('jawa/weather_set', unlock=True)


def _src_brim(hole_txt, wet_txt):
    """The brim litres of the probe cell: the hole's depth (from its empty readout 'OK Hole 2 m') times the readout's own
    litres per metre (from a wet readout 'Water 0.40 m (800 L)'); None when either line cannot say."""
    import re
    h = re.match(r'OK Hole ([\d.]+) m', str(hole_txt or ''))
    w = re.search(r'Water\s+([\d.]+)\s*m\s*\(([\d,.]+)\s*L\)', str(wet_txt or ''))
    if not h or not w or float(w.group(1)) <= 0:
        return None
    return float(h.group(1)) * float(w.group(2).replace(',', '')) / float(w.group(1))


def _source_refills(S):
    """sc_source_refills: rain refills an emptied pond with visible progress. The pond is dug and left empty, rain is
    locked on, and once the probe first reads water it reads more again later (the next lump of rain), and the first read
    is below the hole's brim (false pass: the refill is instant)."""
    core = [(O[0] + i, O[1] + j) for i in range(20) for j in range(1, 9)]
    shelf = [(O[0] + i, O[1] + j) for i in range(20) for j in (0, 9)]
    probe = '%d,%d' % (O[0] + 10, O[1] + 5)
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)
    S.dig(shelf, SRC_SHELF_LV); S.dig(core, SRC_CORE_LV)
    S.pulse(2)
    hole = S.sc(NSP, 'ProofReadout', probe)
    start = _litres(hole)
    S.setting('rainFillPerPulse', SRC_RAIN_FILL)
    S.call('jawa/weather_set', unlock=True)
    S.call('jawa/weather_set', weather='Rain', lockWeather=True)
    # fed between steps: the calm site's colonists starve inside a game day and the governor stops the advance (visit 1
    # 2026-12-07, the planted refill_rain_stops reading: 'starving' before its 90,000-tick bound), as sc_canal_film_crops
    waited, first_txt, first = 0, None, None
    while waited < SRC_RAIN_ONSET_MAX:
        S.ticks_fed(SRC_RAIN_STEP); waited += SRC_RAIN_STEP
        first_txt = S.sc(NSP, 'ProofReadout', probe)
        first = _litres(first_txt)
        if first is None or first > 0:
            break
    rain = _src_rain(S)
    import scene_plants as SP
    if SP.on('refill_rain_stops') and first:       # planted: the rain stops once the pond first reads water
        S.call('jawa/weather_set', unlock=True)
        S.call('jawa/weather_set', weather='Clear', lockWeather=True)
    rose, second = 0, first
    # wait for the next RISE, not any change: the 0.2.0 canal film wets the banks from a wet dug square, so between two
    # lumps of rain the pond reads a litre or two lower (visit 1 2026-12-07 on ArchBig: 1250 L then 1249 L 500 ticks later,
    # and the old `!=` read that debit as the next read and FAILED). A fall is not the refill's progress, and it is no rise.
    while first and rose < SRC_RAIN_ONSET_MAX:
        S.ticks_fed(SRC_RAIN_STEP); rose += SRC_RAIN_STEP
        second = _litres(S.sc(NSP, 'ProofReadout', probe))
        if second is None or second > first:
            break
    S.call('jawa/weather_set', unlock=True)
    brim = _src_brim(hole, first_txt)
    why = {'litres': (start, first, second), 'brim': brim, 'onset_ticks': waited, 'rise_ticks': rose, 'rainRate': rain,
           'hole': hole[:60]}
    if not rain:
        S.row('SRC_refill_visible', False, ('no rain fell: the refill was never asked', why), unmeasured=True)
    elif start != 0:
        S.row('SRC_refill_visible', False, ('the dug pond did not read empty before the rain', why), unmeasured=True)
    elif first == 0:
        S.row('SRC_refill_visible', False, ('the rain fell for %d ticks and the pond never refilled' % waited, why))
    elif None in (first, second, brim):
        S.row('SRC_refill_visible', False, ('the readout carried no litres or no depth', why), unmeasured=True)
    else:   # some water came back, not all at once, and it kept rising
        S.row('SRC_refill_visible', 0 < first < brim and second > first, why)


# sc_pawn_height. Visit 1 (2026-11-15) dug each pad ONE row tall, so the shipped lip clamp (pitSinkClampEnabled, on) held the
# colonist at sink 0 on every pad: its feet sat on the south lip (RM_PitDrawMath.ClampSinkToLip, room 0), and 17 zeros PASSED
# because a flat vector is sorted. The swim row read ProofReadout (a cell readout, no swim state) on a staircase whose water
# had run to the deep end, and the control read the pawn still down in the flooded pit (RIMMANDRAKE_REBUILD_FLOWWORKS_PAWN_
# HEIGHT_SCENE_ZEROS_PASSED). Now each pad is a PH_ROWS-tall column walked on its north row (room PH_ROWS - 1 cells: the
# shipped clamp never binds, no setting is poked), every read is checked against the pad it claims, the swim is a separate
# 4 m pool held at 2 m and read by RM_Swim.ProofSwim (deepCell, exhaustion), and a vacuous read is UNMEASURED, never PASS.
# RIMMANDRAKE_SHRINK_FLOWWORKS_SCENES_HUNG_BRIDGE_RAN_27_TIMES (table.md section 1: 46 orders of one cell each, 11 runs and 5
# not passed, 351 s in visit 12): ONE order over five pads (D0..D4) and ONE order back, the sink read every tick. Walls on the
# rows beside the pad block keep the path on the pads (a path round them would never descend). The mod draws a walking pawn's
# sink between the two cells of its step (RM_Patch_PitDepthDrawOffset.SinkOf), so on a line that deepens cell by cell the
# sink rises with time: the lowest read on each depth on the way out and the highest on the way back are that depth's sink.
PH_PADS, PH_ROWS, PH_WAIT, PH_SWIM_M, PH_SWIM_TICKS = 5, 3, 400, 2.0, 1500
PH_STEP = 1             # the offset is read every tick of both orders
PH_SETTLE = 60          # ticks standing at the end of an order before its still read (the tween catches up)
PH_AGREE = 0.01         # m: the way-out and way-back reads of one depth agree within this (one tick of a step's tween)
# The bound on one order. Danger: a pawn that never arrives (a refused path, a stuck pawn) holds the bridge forever.
# Measured need: none yet for one order over seven cells; a colonist crosses a cell in about 13 ticks, so a leg needs about
# 100; ten times that. Past it the row reads UNMEASURED (the pad was never reached), never PASS.
PH_LEG_TICKS = 1000


def _ph_read(S, pid):
    """ProofPawnSink as a dict (cell as an (x, z) tuple, sink/drawDz as floats); None for a reply that cannot carry a verdict."""
    txt = S.sc(EXC, 'ProofPawnSink', pid)
    d = kv(txt)
    if not txt.startswith('SINK ') or d.get('id') != pid:
        return None
    try:
        return {'cell': tuple(int(v) for v in d['cell'].split(',')), 'depth': int(d['depth']), 'sink': float(d['sink']),
                'drawDz': float(d['drawDz']), 'enabled': d.get('enabled'), 'moving': d.get('moving')}
    except (KeyError, ValueError):
        return None


def _ph_walk(S, pid, cells, miss=None):
    """Walk pid to each cell in turn; the read there, or None when it did not arrive or the read is vacuous. Each None's
    target and actual read go on `miss` when given, so a row can say where the pawn really stood."""
    out = []
    for c in cells:
        S.walk(pid, c, PH_WAIT)
        r = _ph_read(S, pid)
        ok = r and r['cell'] == tuple(c)
        out.append(r if ok else None)
        if not ok and miss is not None:
            miss.append({'to': tuple(c), 'read': r})
    return out


def _ph_swim(S, pid, pool):
    """(ProofSwim kv, raw) for pid wherever it is in the pool; (None, why) when it is not there or the read is not its own."""
    r = _ph_read(S, pid)
    if not r or r['cell'] not in pool:
        return None, 'not in the pool: %s' % ((r and r['cell']),)
    txt = S.sc(SWIMP, 'ProofSwim', '%d,%d' % r['cell'])
    return (kv(txt) if txt.startswith('SWIM ' + pid + ' ') else None), txt


def _ph_leg(S, pid, to):
    """One order to `to`, the sink read every tick until the pawn stands there, then PH_SETTLE ticks still. -> (the reads
    of the walk (None for a vacuous read), the still read at the end or None when it never arrived)."""
    S.call('jawa/order_pawn', pawnId=pid, x=to[0], z=to[1], waitTicks=0, draft=True)
    reads, t = [], 0
    while t < PH_LEG_TICKS:
        S.ticks(PH_STEP); t += PH_STEP
        r = _ph_read(S, pid)
        reads.append(r)
        if r and r['cell'] == tuple(to) and r.get('moving') != 'True':
            S.ticks(PH_SETTLE)
            end = _ph_read(S, pid)
            return reads, (end if end and end['cell'] == tuple(to) else None)
    return reads, None


def _ph_by_depth(reads, pick):
    """{depth: pick(sinks read standing on that depth)} over the reads that carry a verdict."""
    out = {}
    for r in reads:
        if r is not None:
            out.setdefault(r['depth'], []).append(r['sink'])
    return {d: pick(v) for d, v in out.items()}


def _ph_monotone(reads, up):
    v = [r['sink'] for r in reads if r is not None]
    return all((b >= a - 1e-4) if up else (b <= a + 1e-4) for a, b in zip(v, v[1:]))


def _pawn_height(S):
    x0, z0 = O
    walk_z = z0 + PH_ROWS - 1
    start, far = (x0 - 2, walk_z), (x0 + PH_PADS - 1, walk_z)
    # The calm site's Drago tree stands at (64,57) (probed 2026-11-20): clear plants and items off the whole staging block.
    cleared = S.call('jawa/destroy_batch', rects='%d,%d,%d,%d' % (x0 - 3, z0 - 1, PH_PADS + 4, PH_ROWS + 2),
                     categories='Plant,Item')
    for i in range(PH_PADS):
        S.dig([(x0 + i, z0 + j) for j in range(PH_ROWS)], i)       # pad i: D=i half-metre levels (D0 is undug ground)
    # walls on the row north of the pads and the row south of them, from behind the start to past the far pad
    S.call('jawa/build_batch', ops=';'.join('Wall:%d,%d' % (x, z) for x in range(x0 - 3, x0 + PH_PADS + 1)
                                           for z in (z0 - 1, z0 + PH_ROWS)), stuff='Steel', faction='player',
           wipeExisting=False)
    col = S.pawn('Colonist', start, 'player')
    S.call('jawa/set_draft', pawnId=col, drafted=True)             # drafted: it stands where it was put until ordered
    S.ticks(PH_SETTLE)
    still0 = _ph_read(S, col)
    out, end_far = _ph_leg(S, col, far)
    back, end_home = _ph_leg(S, col, start)
    lo_out = _ph_by_depth(out, min)
    hi_back = _ph_by_depth(back, max)
    depths = list(range(PH_PADS))
    detail = {'out': [None if r is None else (r['cell'][0] - x0, r['depth'], r['sink']) for r in out],
              'back': [None if r is None else (r['cell'][0] - x0, r['depth'], r['sink']) for r in back],
              'lowest_out': lo_out, 'highest_back': hi_back, 'end_far': end_far and end_far['sink'],
              'end_home': end_home and end_home['sink']}
    seen = [r for r in out + back if r is not None]
    unreached = end_far is None or end_home is None or any(d not in lo_out or d not in hi_back for d in depths)
    flat = bool(seen) and all(abs(r['sink']) < 1e-3 for r in seen)
    ok = (not unreached and _ph_monotone(out, True) and _ph_monotone(back, False)
          and abs(lo_out[0]) < 1e-3 and lo_out[1] > 1e-3
          and all(lo_out[d + 1] > lo_out[d] + 1e-3 and hi_back[d + 1] > hi_back[d] + 1e-3 for d in depths[:-1])
          and all(abs(lo_out[d] - hi_back[d]) <= PH_AGREE for d in depths)
          and abs(end_far['sink'] - hi_back[PH_PADS - 1]) <= PH_AGREE and abs(end_home['sink']) < 1e-3
          and all(abs(r['drawDz'] + r['sink']) < 0.05 for r in (end_far, end_home)))
    if unreached:
        detail['unreached'] = 'the pawn did not stand on every pad both ways, or an order never arrived'
    if flat:
        detail['why'] = 'every sink read 0: the instrument has not shown it can see a sink'
    S.row('PH_offset_follows_depth', ok, detail, unmeasured=unreached or flat)

    # the control: the same orders cross two undug cells before the pads (x0 - 2, x0 - 1) and end on one; a sink applied
    # by the walking step, not the cell's depth, shows there. No swim on undug ground.
    ground = [r for r in out + back if r is not None and r['cell'][0] < x0]
    sw = S.sc(SWIMP, 'ProofSwim', '%d,%d' % start)
    dry = kv(sw).get('deepCell') == 'False' if sw.startswith('SWIM ' + col + ' ') else None
    S.row('PH_control_undug_no_offset', bool(ground) and all(abs(r['sink']) < 1e-3 and r['depth'] == 0 for r in ground)
          and bool(still0) and abs(still0['sink']) < 1e-3 and bool(dry),
          {'ground_sinks': [r['sink'] for r in ground], 'still0': still0 and still0['sink'], 'swim': sw,
           'cleared': {k: cleared.get(k) for k in ('success', 'destroyed')} if isinstance(cleared, dict) else cleared},
          unmeasured=not ground or dry is None or flat or not seen or still0 is None)

    pool = [(x0 + 4 + i, z0 + PH_ROWS + 3 + j) for i in range(3) for j in range(3)]
    S.dig(pool, 8)                                                     # 4 m: room for 2 m of water and nothing to stand on
    S.fill(pool, PH_SWIM_M, WATER)
    S.pulse(5)
    lv = S.sc(NSP, 'ProofReadout', '%d,%d' % pool[4])
    import re
    m = re.search(r'Water\s+([\d.]+)\s*m', lv)
    water = float(m.group(1)) if m else None
    swimmer = S.pawn('Colonist', pool[4], 'player')
    k0, t0 = _ph_swim(S, swimmer, pool)
    S.ticks(PH_SWIM_TICKS)
    k1, t1 = _ph_swim(S, swimmer, pool)
    try:
        e0, e1 = float(k0['exhaustion']), float(k1['exhaustion'])
    except (TypeError, KeyError, ValueError):
        e0 = e1 = None
    swam = bool(k0 and k1) and k0.get('deepCell') == 'True' and k1.get('deepCell') == 'True'
    S.row('PH_swims_and_tires_at_2m', swam and e1 > e0 if e0 is not None else False,
          {'water': water, 'readout': lv, 'before': t0, 'after': t1},
          unmeasured=water is None or abs(water - PH_SWIM_M) > 0.2 or e0 is None)


# sc_hose_look, staged from proof_hose.py's realflow plot (scene 0, measured live): a 3-cell channel dug 2 and filled 1 m, the
# pump on its north bank, a charged battery, the reel north of the pump facing a tank 14 cells east, the hose laid to the
# tank's west neighbour. Visit 1 (2026-11-15) spawned a bare pump and reel side by side: no source, no power, no laid hose,
# so the pump never ran and "flat" passed on a hose that was never there (RIMMANDRAKE_REBUILD_FLOWWORKS_HOSE_SCENE_PUMP_HAD_
# NO_SOURCE). Every row reads the hose census (state, tintLiquid) and the far tank, and a read that cannot carry a verdict
# (no hose in the census, an unpowered pump in the flowing case) is UNMEASURED, never PASS.
HOSE_LIQUID = 'RM_Liquid_FreshWater'
HOSE_PLUMP_BOUND, HOSE_FLAT_BOUND, HOSE_CONTROL_WAIT = 300, 915, 600   # realflow: plump <= 300 ticks; flat <= 1.5 x 250 + 530
HOSE_CYCLE = 250


def _hose_plot(S, battery=True):
    import validation_core as V
    ox, oz = O
    P = {'channel': [(ox + 2 + k, oz + 6) for k in range(3)], 'pump': (ox + 3, oz + 7), 'battery': (ox + 6, oz + 6),
         'reel': (ox + 3, oz + 8), 'end': (ox + 16, oz + 9), 'tank': (ox + 17, oz + 9)}
    S.call('jawa/destroy_batch', rects='%d,%d,32,14' % (ox - 6, oz), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,32,14' % (ox - 6, oz))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,32,14' % (ox - 6, oz))
    S.dig(P['channel'], 2)
    S.dig(P['channel'], 0, water_m=1.0)
    ops = ['RM_LiquidPump:%d,%d' % P['pump'], V.reel_toward(P['reel'], P['end']), 'RM_LiquidTank:%d,%d' % P['tank']]
    ops += ['Battery:%d,%d' % P['battery']] if battery else []
    b = S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    require(int(b.get('survived') or 0) >= len(ops), 'build_batch built less than asked: %s' % b)   # survived, never placed
    S.ticks(2)
    if battery:
        bid = ((S.call('jawa/list_things', defName='Battery', rect='%d,%d,1,2' % P['battery'], limit=2).get('things') or [{}])[0]).get('id')
        require(bid is not None, 'no battery at %s' % (P['battery'],))
        S.call('jawa/battery_set', thing=bid, mode='setPct', value=1.0)
    P['powered'] = _poll_ticks(S, lambda: S.hp('pump:%d,%d' % P['pump']).get('powered'), 400 if battery else 0)
    lay = S.hp('lay:%d,%d,%d,%d' % (P['reel'] + P['end']))
    require(lay.get('success') and lay.get('layOk'), 'the hose would not lay: %s' % lay)
    P['at_reel'] = lambda pos: V.reel_at(pos, P['reel'])
    return P


def _poll_ticks(S, fn, bound, step=10):
    """Ticks until fn() is truthy (None if never within bound)."""
    waited = 0
    while not fn():
        if waited >= bound:
            return None
        S.ticks(step)
        waited += step
    return waited


def _hose_of(S, P):
    for h in S.hp('census').get('hoses') or []:
        if P['at_reel'](h.get('reel')):
            return h
    return {}


def _tank_units(S, cell):
    r = S.hp('tank:%d,%d' % cell)
    return r.get('units') if r.get('success') else None


def _hose_look(S):
    P = _hose_plot(S)
    require(P['powered'] is not None, 'the pump never read powered with a charged battery beside it')
    u0 = _tank_units(S, P['tank'])
    plump = _poll_ticks(S, lambda: _hose_of(S, P).get('state') == 'Plump', HOSE_PLUMP_BOUND)
    h = _hose_of(S, P)
    # the far tank gains by the next pump cycle (250 ticks at the pump's own phase), not at the plump tick
    _poll_ticks(S, lambda: u0 is None or (_tank_units(S, P['tank']) or 0) > u0, HOSE_CYCLE + 10)
    u1 = _tank_units(S, P['tank'])
    S.shot('flowing', P['reel'], 18, 8)
    seen = bool(h.get('state')) and u0 is not None and u1 is not None
    S.row('HOSE_plump_when_flowing', seen and plump is not None and u1 > u0,
          {'plumpAfterTicks': plump, 'state': h.get('state'), 'tank': [u0, u1], 'netLink': h.get('netLink')}, unmeasured=not seen)
    S.row('HOSE_tinted_carried_liquid', h.get('tintLiquid') == HOSE_LIQUID, {'tintLiquid': h.get('tintLiquid'), 'want': HOSE_LIQUID},
          unmeasured=not h.get('state') or plump is None)
    cut = S.call('jawa/destroy_batch', rects='%d,%d,1,2' % P['battery'], categories='Building')
    require(int(cut.get('destroyed') or 0) >= 1, 'battery not destroyed: %s' % cut)
    flat = _poll_ticks(S, lambda: _hose_of(S, P).get('state') == 'Flat', HOSE_FLAT_BOUND)
    a = _tank_units(S, P['tank'])
    S.ticks(300)
    b = _tank_units(S, P['tank'])
    S.shot('stopped', P['reel'], 18, 8)
    S.row('HOSE_flat_when_not', flat is not None and a is not None and a == b,
          {'flatAfterCut': flat, 'bound': HOSE_FLAT_BOUND, 'tankAfterCut': [a, b], 'state': _hose_of(S, P).get('state')},
          unmeasured=plump is None or a is None)
    # control: the same plot with no battery -- a laid reel alone must not plump (rules out the look keyed to the lay)
    S.again()
    C = _hose_plot(S, battery=False)
    states = []
    for _ in range(HOSE_CONTROL_WAIT // 30):
        S.ticks(30)
        states.append(_hose_of(S, C).get('state'))
    S.shot('control_unpowered', C['reel'], 18, 8)
    S.row('HOSE_control_unpowered_stays_flat', all(x == 'Flat' for x in states),
          {'states': sorted(set(map(str, states))), 'pumpPowered': C['powered'] is not None},
          unmeasured=not states or None in states or C['powered'] is not None)


# sc_reel_deployed (FlowWorks 0.2.0 bar deployed_reel_hides_feed, live decider of T_REEL_PORT_OFFLINE): "A deployed hose
# leaves its reel at the outlet, and the reel's feed pipe is hidden under its base, in every reel look." Walk 5 saw the
# Modern reel show its feed pipe when deployed. One reel of each look (HoseProbe place:, god mode, the look picked on the
# Architect designator as validation_style_hose R1 does), facing north, a universal pipe run feeding its south (back) side,
# its hose laid north to the west port of an empty 2x2 tank. Rows read HoseProbe "joints" (HoseJointProbe, the joint_check
# measurement): feed_port_end (the pipe is the reel's port), feed_under_reel (the link's end is hidden across its whole
# width by the deployed picture; Source/Hose/ReelCoverGrid.cs, the same rule the offline cases sweep) and reel_end (the laid
# hose leaves at the deployed nozzle); the census says the reel is laid and draws its look's deployed picture. A read that
# cannot carry a verdict (no reel, no row, no drawn pose, a blind log tap) is UNMEASURED, never PASS. A capture per look is
# the picture a human reads: the reel at its outlet, no feed pipe beside the base.
REEL_LOOKS = ('Scrapper', 'Industrial', 'Modern', 'Futuristic')   # ReelIntakeGeometry.Looks / validation_style_hose LOOKS
REEL_HS = 'RimMandrake.FlowWorks.Hose.RM_HoseSettings'
REEL_DX = 9                      # columns 9 cells apart: a 2x2 reel, its tank 2 east, and a clear cell between plots
REEL_RUN = 10                    # hose run north: past validation_core.REEL_LEAD_ROOM (6) and inside the default length


def _reel_plot(S):
    import validation_core as V
    ox, oz = O
    S.call('jawa/destroy_batch', rects='%d,%d,%d,%d' % (ox - 1, oz, REEL_DX * 4 + 2, REEL_RUN + 8),
           categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,%d,%d' % (ox - 1, oz, REEL_DX * 4 + 2, REEL_RUN + 8))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,%d,%d' % (ox - 1, oz, REEL_DX * 4 + 2, REEL_RUN + 8))
    plots = []
    for i, look in enumerate(REEL_LOOKS):
        cx = ox + REEL_DX * i
        c = (cx, oz + 4)                                       # footprint corner: cells cx..cx+1, oz+4..oz+5
        end = (cx + 1, oz + 4 + REEL_RUN)                     # the tank's west neighbour
        tank = (cx + 2, oz + 4 + REEL_RUN)                    # 2x2: cx+2..cx+3; its west flange faces `end`
        rot = V.reel_facing(c, end)
        plots.append({'look': look, 'c': c, 'rot': rot, 'end': end, 'tank': tank, 'pipe': _line(cx, oz + 1, 3, 0, 1)})
    ops = ['RM_UniversalPipe:%d,%d' % q for P in plots for q in P['pipe']] + ['RM_LiquidTank:%d,%d' % P['tank'] for P in plots]
    b = S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    require(int(b.get('survived') or 0) >= len(ops), 'build_batch (pipes, tanks) built less than asked: %s' % b)
    for P in plots:
        pos = V.reel_pos(P['c'], P['rot'])
        r = S.hp('place:RM_HoseReel:%s:%d,%d:%d:god' % (P['look'], pos[0], pos[1], P['rot']))
        made = r.get('made') or {}
        require(r.get('success') and made.get('kind') == 'building' and made.get('rawStyle') == 'RM_HoseReel_' + P['look'],
                'the %s reel was not placed as a building of its look: %s' % (P['look'], r))
    S.ticks(2)
    for P in plots:
        lay = S.hp('lay:%d,%d,%d,%d' % (P['c'] + P['end']))
        P['layOk'] = bool(lay.get('success') and lay.get('layOk'))
    return plots


def _reel_rows_of(rows, P):
    import validation_core as V
    return [r for r in rows if r.get('look') == P['look'] and V.reel_at(r.get('at'), P['c'])]


def _reel_deployed(S):
    import validation_core as V
    tap = V.LogTap(S.B)
    S.setting('reelFeedHidesUnderArt', True, REEL_HS)          # the shipped default (Mod Settings > Hoses, on)
    plots = _reel_plot(S)
    units0 = [_tank_units(S, P['tank']) for P in plots]
    S.ticks(5)
    census = V.settle_census(lambda: S.hp('census'), lambda h: True)
    S.shot('all', (O[0] - 1, O[1]), REEL_DX * 4 + 2, REEL_RUN + 6)
    for P in plots:
        S.shot(P['look'].lower(), (P['c'][0] - 2, P['c'][1] - 3), 6, 6)   # the base, its feed side and the nozzle
    # the reel's nozzle pose and the feed's cut are recorded in a draw frame: every reel on screen a moment before the probe
    # reads (validation_hose.drawn_joints, the same 2 s)
    S.call('jawa/clear_ui', all=True)
    S.call('rimworld/frame_cell_rect', x=O[0] - 1, z=O[1], width=REEL_DX * 4 + 2, height=REEL_RUN + 6, paddingCells=1)
    time.sleep(2.0)
    joints = S.hp('joints')
    rows = joints.get('joints') or []                         # HoseJointProbe lists its rows under "joints" (joint_check.judge)
    for P in plots:
        L = P['look']
        h = next((x for x in census.get('hoses') or [] if V.reel_at(x.get('reel'), P['c'])), {})
        laid = (bool(h) and h.get('laid') is True and h.get('layOk') is True and not h.get('layUnsettled')
                and h.get('reelState') == 'deployed' and h.get('look') == L)
        S.row('RD_%s_deployed_to_outlet' % L, laid,
              {'layOk': P['layOk'], 'laid': h.get('laid'), 'censusLayOk': h.get('layOk'), 'reelState': h.get('reelState'),
               'look': h.get('look'), 'unsettled': h.get('layUnsettled'), 'end': P['end']}, unmeasured=not h)
        mine = _reel_rows_of(rows, P)
        kinds = {}
        for r in mine:
            kinds.setdefault(r.get('kind'), []).append(r)
        port = kinds.get('feed_port_end') or []
        S.row('RD_%s_pipe_is_the_port' % L, bool(port) and all(r.get('ok') is True for r in port),
              port or 'no feed_port_end row: the reel found no port beside its base', unmeasured=not mine)
        feed = kinds.get('feed_under_reel') or []
        shared = kinds.get('feed_nozzle_shared') or []
        S.row('RD_%s_feed_hidden_under_base' % L, bool(feed) and not shared and all(r.get('ok') is True for r in feed),
              feed + shared or 'no feed row', unmeasured=not port or not (feed or shared))
        end = kinds.get('reel_end') or []
        pose = kinds.get('pose') or []
        S.row('RD_%s_hose_leaves_at_nozzle' % L, bool(end) and all(r.get('ok') is True for r in end),
              end + pose or 'no reel_end row',
              unmeasured=not end or (not any(r.get('ok') is False for r in end)
                                     and (not laid or any(r.get('ok') is None for r in end + pose))))
    units1 = [_tank_units(S, P['tank']) for P in plots]
    S.row('RD_no_liquid_made_or_lost', units0 == units1 and all(u == 0 for u in units1),
          {'tankUnitsBefore': units0, 'tankUnitsAfter': units1, 'want': 'every empty tank stays 0 (no pump, no source)'},
          unmeasured=None in units0 + units1)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('RD_no_new_error_line', not errs,
          {'errors': [str(e.get('Message', ''))[:160] for e in errs[:5]], 'count': len(errs), 'lostEntries': tap.lost},
          unmeasured=tap.lost > 0)


# sc_one_network (RIMMANDRAKE_MEASURE_FLOWWORKS_ONE_NETWORK_LITRES_LIVE): the litre ledger of one network, in dL (tank units).
# The row read only a tank's inspect text before (extensions.py machinery_pipes), so bars one_liquid_network and
# no_impossible_plumbing had no live decider that measures litres. Three legs on one plot, each read through HoseProbe:
#   pipe: a powered pump on a 3-square water channel feeds tank A through 5 universal-pipe squares (machinery_pipes'
#         layout). Each `moved` step of the pump adds its lastMovedUnits (RM_LiquidPump moves one level a cycle); the sum
#         must equal tank A's gain, exactly.
#   hose: the pump flicked off, tank A topped up and set to Job Empty, a reel on tank A's south side lays a hose to tank B.
#         Tank A's loss must equal tank B's gain plus what the hose took to fill (CompHoseReel.heldUnits), exactly
#         (proof_hose.py _rf_scene6's read).
#   dropped: the hose staged dropped (settrail ...=dropped, _rf_scene1's read); both tanks unchanged for ONE_DROP_TICKS.
# Red: the scene_plants plant one_network_hose_laid leaves the hose laid where the scene drops it, so tank A keeps
# emptying into tank B and ONE_dropped_hose_moves_nothing reads FAIL.
# A leg whose staging gives nothing to measure (an unpowered pump, a pump that moved nothing, a tank that never read, a hose
# that never linked) is UNMEASURED, never PASS.
ONE_POLL, ONE_PIPE_BOUND, ONE_PIPE_CYCLES = 10, 1300, 3     # 3 pump cycles of 250 ticks, at the pump's own phase
ONE_HOSE_TICKS, ONE_DROP_TICKS = 520, 520                     # 520 ticks hold 2 or 3 tank settles (proof_hose scene 6)
ONE_TOPUP = 120000                                            # 12 kL of a 16 kL 2x2 tank (proof_hose FILL_UNITS)


def _one_net_plot():
    ox, oz = O
    return {'channel': _line(ox + 2, oz + 6, 3), 'pump': (ox + 3, oz + 7), 'battery': (ox + 1, oz + 8),
            'pipe': _line(ox + 4, oz + 7, 5), 'tankA': (ox + 9, oz + 7), 'reel': (ox + 9, oz + 5),
            'end': (ox + 20, oz + 5), 'tankB': (ox + 21, oz + 5)}


def _one_held(S, hid):
    """CompHoseReel.heldUnits of hose `hid`; None when it never read (a fault of the read, never a 0)."""
    r = S.B.call('jawa/comp_read', thing='RM_HoseReel%d' % hid, comp='CompHoseReel', members='heldUnits') or {}
    S.r['calls'].append({'tool': 'jawa/comp_read', 'args': hid, 'result': r})
    try:
        return int((r.get('values') or {}).get('heldUnits'))
    except (TypeError, ValueError):
        return None


def _one_tank_job(S, cell, job, max_clicks=4):
    """Cycle the tank's "Job:" gizmo to `job` (proof_hose._set_tank_job: a Store tank, the default, sends nothing)."""
    out = {'clicks': 0, 'ok': False, 'want': 'Job: ' + job}
    S.B.call('rimworld/set_god_mode', enabled=True)
    try:
        S.B.call('rimworld/clear_selection', _answer=True)
        S.B.call('rimworld/click_cell', x=cell[0], z=cell[1])
        for _ in range(max_clicks + 1):
            gz = (S.B.call('rimworld/list_selected_gizmos') or {}).get('gizmos') or []
            g = next((q for q in gz if str(q.get('label') or '').startswith('Job:')), None)
            if g is None:
                out['labels'] = [q.get('label') for q in gz][:20]
                return out
            out['label'] = g.get('label')
            if g.get('label') == out['want']:
                out['ok'] = True
                return out
            S.B.call('rimworld/execute_gizmo', gizmoId=g.get('gizmoId') or g.get('id'))
            out['clicks'] += 1
        return out
    finally:
        S.B.call('rimworld/set_god_mode', enabled=False, _answer=True)
        S.B.call('rimworld/clear_selection', _answer=True)
        S.r.setdefault('tank_jobs', []).append(out)


def _one_network(S):
    import validation_core as V
    import scene_plants as SP
    P = _one_net_plot()
    ox, oz = O
    S.call('jawa/destroy_batch', rects='%d,%d,32,14' % (ox - 6, oz), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,32,14' % (ox - 6, oz))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,32,14' % (ox - 6, oz))
    S.dig(P['channel'], 2)
    S.dig(P['channel'], 0, water_m=1.0)
    ops = ['RM_LiquidPump:%d,%d' % P['pump'], 'RM_LiquidTank:%d,%d' % P['tankA'], 'Battery:%d,%d' % P['battery']] + \
          ['RM_UniversalPipe:%d,%d' % c for c in P['pipe']]
    b = S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    require(int(b.get('survived') or 0) >= len(ops), 'build_batch built less than asked: %s' % b)
    S.ticks(2)
    bid = ((S.call('jawa/list_things', defName='Battery', rect='%d,%d,1,2' % P['battery'], limit=2).get('things') or [{}])[0]).get('id')
    require(bid is not None, 'no battery at %s' % (P['battery'],))
    S.call('jawa/battery_set', thing=bid, mode='setPct', value=1.0)
    a_start = _tank_units(S, P['tankA'])
    require(a_start == 0, 'tank A is not empty at the start: %r' % a_start)
    powered = _poll_ticks(S, lambda: S.hp('pump:%d,%d' % P['pump']).get('powered'), 400)

    # ---- pipe leg: the pump's moved units against tank A's gain
    pr = S.hp('pump:%d,%d' % P['pump'])
    m_prev, moved, cycles, waited, lost_step = pr.get('moved'), 0, 0, 0, False
    a0 = _tank_units(S, P['tankA'])
    while cycles < ONE_PIPE_CYCLES and waited < ONE_PIPE_BOUND and m_prev is not None:
        S.ticks(ONE_POLL)
        waited += ONE_POLL
        pr = S.hp('pump:%d,%d' % P['pump'])
        m = pr.get('moved')
        if m is None:
            m_prev = None
            break
        if m - m_prev == 1:
            moved += int(pr.get('lastMovedUnits') or 0)
            cycles += 1
        elif m - m_prev > 1:
            lost_step = True                                  # two moves in one poll: one lastMovedUnits is unread
        m_prev = m
    a1 = _tank_units(S, P['tankA'])
    seen = powered is not None and m_prev is not None and not lost_step and cycles > 0 and None not in (a0, a1)
    S.row('ONE_pipe_pump_moved_equals_tank_gain', seen and moved > 0 and a1 - a0 == moved,
          {'pumpMovedDl': moved, 'cycles': cycles, 'tankA': [a0, a1], 'gainDl': None if None in (a0, a1) else a1 - a0,
           'waited': waited, 'poweredAfter': powered, 'twoMovesInOnePoll': lost_step, 'channelDl': S.dl(P['channel'])},
          unmeasured=not seen)

    # ---- hose leg: tank A (Job Empty, pump off) against tank B plus the hose's held units
    fl = S.hp('flick:%d,%d=off' % P['pump'])
    require(fl.get('success') and fl.get('on') is False, 'the pump would not flick off: %s' % fl)
    liquid = S.hp('tank:%d,%d' % P['tankA']).get('liquid') or HOSE_LIQUID
    fill = S.hp('filltank:%d,%d=%s,%d' % (P['tankA'] + (liquid, ONE_TOPUP)))
    require(fill.get('success') and fill.get('units') == ONE_TOPUP, 'tank A top-up refused: %s' % fill)
    ops = [V.reel_toward(P['reel'], P['end']), 'RM_LiquidTank:%d,%d' % P['tankB']]
    b = S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    require(int(b.get('survived') or 0) >= len(ops), 'build_batch (reel, tank B) built less than asked: %s' % b)
    S.ticks(2)
    require(_tank_units(S, P['tankB']) == 0, 'tank B is not empty at the start')
    lay = S.hp('lay:%d,%d,%d,%d' % (P['reel'] + P['end']))
    require(lay.get('success') and lay.get('layOk'), 'the hose would not lay: %s' % lay)
    job = _one_tank_job(S, P['tankA'], 'Empty')
    require(job.get('ok'), 'tank A job Empty: %s' % job)
    at_reel = lambda pos: V.reel_at(pos, P['reel'])  # noqa: E731
    hose = lambda: next((h for h in S.hp('census').get('hoses') or [] if at_reel(h.get('reel'))), {})  # noqa: E731
    hid = hose().get('id')
    require(hid is not None, 'the laid hose is not in the census')
    a0, b0, q0 = _tank_units(S, P['tankA']), _tank_units(S, P['tankB']), _one_held(S, hid)
    S.ticks(ONE_HOSE_TICKS)
    a1, b1, q1 = _tank_units(S, P['tankA']), _tank_units(S, P['tankB']), _one_held(S, hid)
    h = hose()
    seen = None not in (a0, b0, q0, a1, b1, q1)
    loss = gain = took = None
    if seen:
        loss, gain, took = a0 - a1, b1 - b0, q1 - q0
    S.row('ONE_hose_tank_loss_equals_gain_plus_held', seen and loss > 0 and gain > 0 and loss == gain + took,
          {'tankA': [a0, a1], 'tankB': [b0, b1], 'held': [q0, q1], 'lossDl': loss, 'gainDl': gain, 'hoseTookDl': took,
           'netLink': h.get('netLink'), 'job': job, 'fill': fill}, unmeasured=not seen or not loss)

    # ---- dropped: nothing moves through a dropped hose
    if SP.on('one_network_hose_laid'):
        print('one_network: PLANTED one_network_hose_laid: the hose stays laid where the scene drops it', flush=True)
        st = {'planted': 'one_network_hose_laid'}
    else:
        r0 = P['reel']
        trail = ';'.join('%d,%d' % c for c in [r0] + [(r0[0] + k, r0[1] + 1) for k in range(1, P['end'][0] - r0[0])] + [P['end']])
        st = S.hp('settrail:%d,%d=dropped;%s' % (r0 + (trail,)))
        require(st.get('success'), 'settrail dropped refused: %s' % st)
    d0, e0 = _tank_units(S, P['tankA']), _tank_units(S, P['tankB'])
    S.ticks(ONE_DROP_TICKS)
    d1, e1 = _tank_units(S, P['tankA']), _tank_units(S, P['tankB'])
    h = hose()
    seen = None not in (d0, e0, d1, e1) and d0 > 0
    # the verdict reads the game (the census's carry and link, both tanks), never the staging reply
    S.row('ONE_dropped_hose_moves_nothing', seen and d0 == d1 and e0 == e1 and not h.get('netLink'),
          {'staged': st, 'carry': h.get('carry'), 'tankA': [d0, d1], 'tankB': [e0, e1], 'netLink': h.get('netLink'),
           'ticks': ONE_DROP_TICKS},
          unmeasured=not seen)


# RIMMANDRAKE_REBUILD_FLOWWORKS_TRENCH_SCENE_READ_LID_PROOF (visit 1, 2026-11-15): the draft read ProofCover, the pit-LID
# probe (covered=True is a lid over a pit), so TR_trench_pawn_covered FAILED on a mod whose combat cover trench_cover_proof.py
# read PASS the same day, and TR_no_raider_shelters_in_pit PASSED on an empty 2x2 rect while all 11 raiders stood elsewhere.
# Now cover is combat cover, read the way trench_cover_proof.py reads it (RM_TrenchCover.ProofTrenchCover "target;shooter",
# its parse / trench_bar / near_verdict / hit_falls_verdict / dug_to): square-on from a player gunner 10 squares off, against
# a twin colonist on open ground with its own gunner at the same offset. Then the scene fires a raid placed south of the
# trench and the cage pit beside it, runs every tick of it on RAID_STOP_ON (the moat and pit-trap waiver) and watches where
# raiders stand. A REFUSED read, a read with no shot (hitNoTrench <= 0.05: the all-zero vector) or a raid that never came
# within TR_NEAR squares of the trench or pit reads UNMEASURED, never PASS.
#   trench: x O0..O0+10 at z O1, 2 notches (1 m, trench_bar's wall); target (O0+5, O1), gunner (O0+5, O1+10)
#   pit: x O0+12..+13, z O1..O1+1, 8 notches (4 m: a cage); open-ground twin (O0+18, O1), gunner (O0+18, O1+10)
#   raid: placed at (O0+6, O1-14), ImmediateAttack on the colonists north of the line
TR_LEN, TR_NOTCHES, TR_PIT_NOTCHES = 11, 2, 8
TR_SHOOTER = 'Mercenary_Gunner'                          # trench_cover_proof.SHOOTER_KIND: a ranged player pawn, nobody fights
TR_SETTINGS = (('trenchCoverEnabled', True), ('trenchCoverStrength', 1.0), ('trenchCoverCap', 0.9))
TR_RAID_POINTS, TR_RAID_AT = 400, (O[0] + 6, O[1] - 14)
# 6,000 ticks at most; 1,800 more once a raider is at the line. 60-tick polls: a pawn at vanilla's 4.6 squares/s covers
# under 5 squares a poll, so it cannot cross the 7-square band TR_NEAR makes unread; at 300 ticks (23 squares a poll) visit
# 2's raid ran past the trench unseen ("never came within 3 squares", its raiders 12-90 squares north of it at the end).
TR_POLL, TR_POLLS, TR_NEAR, TR_AFTER = 60, 100, 3, 30
# RIMMANDRAKE_STAGE_FLOWWORKS_PIT_TRAP_RAID_NONE_FELL: the raid worker chose the faction, so each run met a different raid
# (live game b 2026-11-21: PirateYttakin and TribeSavageImpid walked in, PirateWaster was refused, Empire and
# OutlanderRoughPig sent 0 pawns to the controls). Every scene raid now names its faction: the world's hostile humanlike
# factions in a fixed order (Pirate kinds first, as _isl_hostile_faction picks; this calm site's world holds no base
# 'Pirate'), the first that sends pawns, walking in at the scene's own spawn centre (EdgeWalkIn keeps a valid spawnCenter;
# its pawns land within 8 squares). The faction used goes on S.r['raidFaction'] and so into the scene record.
RAID_ARRIVAL = 'EdgeWalkIn'


def _raid_factions(S):
    """The world's hostile humanlike faction defs, Pirate kinds first, each group sorted (spawn_pawn's refusal of '?')."""
    probe = S.B.call('jawa/spawn_pawn', _answer=True, kindDef='Colonist', x=0, z=0, faction='?', count=1) or {}
    avail = (probe.get('details') or {}).get('available') or []
    hostile = sorted({f.get('def') for f in avail if f.get('hostile') and f.get('def')
                      and f.get('def') not in ('Entities', 'Mechanoid', 'Insect')})
    return [f for f in hostile if str(f).startswith('Pirate')] + [f for f in hostile if not str(f).startswith('Pirate')]


def _fire_raid(S, points, at):
    """One scene raid: a named hostile faction, ImmediateAttack, walking in around `at`. Nobody sent is a staging fault."""
    tried = []
    for fac in _raid_factions(S):
        kw = dict(points=points, dryRun=False, faction=fac, strategy='ImmediateAttack', arrivalMode=RAID_ARRIVAL,
                  spawnCenter='%d,%d' % tuple(at))
        r = S.B.call('jawa/fire_raid', _answer=True, **kw) or {}
        S.r['calls'].append({'tool': 'jawa/fire_raid', 'args': kw, 'result': r})
        n = r.get('pawnsArrivedTotal')
        tried.append((fac, r.get('success'), n))
        if r.get('success') and r.get('executed') is not False and (n is None or n > 0):
            S.r['raidFaction'] = {'faction': fac, 'arrived': n, 'tried': tried}
            return r
    require(False, 'no hostile faction sent a raid: %s' % tried)


def _tc():
    """trench_cover_proof.py's pure readers: one cover bar for both drivers."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import trench_cover_proof
    return trench_cover_proof


def _tr_dig(S, TC, cells, n):
    """Dig and read the depth back (success alone is no dig: trench_cover_proof.dug_to)."""
    bad = [c for c in cells if not TC.dug_to(S.call('jawa/flowworks_excavation_drive', x=c[0], z=c[1], deepenLevels=n,
                                                    setBodyWaterM=-1) or {}, n)]
    require(not bad, 'excavation_drive did not reach %d notches at %s' % (n, bad[:4]))


def _tr_read(S, TC, tid, sid):
    """One ProofTrenchCover read -> (kv | None, reply). None: no TRENCH reply (REFUSED), no trench field, or no shot to cover
    (hitNoTrench missing or <= 0.05, the all-zero vector): a read no row may judge."""
    txt = S.sc(TC.PROOF_TYPE, 'ProofTrenchCover', '%s;%s' % (tid, sid))
    d = TC.parse(txt) if txt.startswith('TRENCH') else {}
    h0 = TC.num(d, 'hitNoTrench')
    return (d if h0 is not None and h0 > 0.05 and TC.num(d, 'trench') is not None else None), txt


def _tr_watch(S, trench, pit):
    """The raid in TR_POLL chunks (the caller narrowed the governor): where every live hostile stands each poll.
    -> {reached, inPit {id: cell}, inTrench, raiders, polls, last}; reached: one came within TR_NEAR of the trench or pit."""
    near = list(trench) + list(pit)
    seen = {'reached': False, 'inPit': {}, 'inTrench': set(), 'raiders': 0, 'polls': 0, 'last': []}
    at_line = None
    for _ in range(TR_POLLS):
        S.ticks(TR_POLL)
        seen['polls'] += 1
        live = [p for p in S.call('jawa/list_pawns', faction='hostile').get('pawns') or []
                if not p.get('dead') and p.get('x') is not None]
        seen['raiders'] = max(seen['raiders'], len(live))
        seen['last'] = [(p.get('id'), p.get('x'), p.get('z')) for p in live][:8]
        for p in live:
            at = (p['x'], p['z'])
            if min(_cheb(at, c) for c in near) <= TR_NEAR:
                seen['reached'] = True
            if at in pit:
                seen['inPit'][p.get('id')] = at
            if at in trench:
                seen['inTrench'].add(p.get('id'))
        if seen['reached']:
            at_line = seen['polls'] if at_line is None else at_line
            if seen['polls'] - at_line >= TR_AFTER:
                break
    if seen['inPit']:
        seen['reached'] = True
    return seen


def _trench_cover(S, raid=True):
    """sc_trench_cover. raid False (sc_trench_cover_pawns, the cheaper test: owner, 2026-11-23, no raid in a test unless the mod's
    own function is about raiders) stops after the two placed shooters' cover reads; only the shelter row asks for raiders."""
    TC = _tc()
    for k, v in TR_SETTINGS:
        S.setting(k, v)
    trench = _line(O[0], O[1], TR_LEN)
    pit = [(O[0] + 12 + i, O[1] + j) for i in range(2) for j in range(2)]
    _tr_dig(S, TC, trench, TR_NOTCHES)
    _tr_dig(S, TC, pit, TR_PIT_NOTCHES)
    S.ticks(TC.SETTLE)
    tgt, twin = (O[0] + 5, O[1]), (O[0] + 18, O[1])
    col, gun = S.pawn('Colonist', tgt, 'player'), S.pawn(TR_SHOOTER, (tgt[0], tgt[1] + 10), 'player')
    ctl, cgun = S.pawn('Colonist', twin, 'player'), S.pawn(TR_SHOOTER, (twin[0], twin[1] + 10), 'player')
    d, txt = _tr_read(S, TC, col, gun)
    bar = TC.trench_bar((d or {}).get('size'))
    bar_from = 'size=%s' % (d or {}).get('size') if bar is not None else 'size unread: adult bar 0.441'
    bar = 0.441 if bar is None else bar
    S.row('TR_trench_pawn_covered', d is not None and TC.near_verdict(d, 'trench', bar, 0.02) == 'PASS',
          {'bar': round(bar, 3), 'barFrom': bar_from, 'reply': txt}, unmeasured=d is None)
    S.row('TR_trench_hit_falls', d is not None and TC.hit_falls_verdict(d, bar) == 'PASS',
          {'bar': round(bar, 3), 'hit': (d or {}).get('hit'), 'hitNoTrench': (d or {}).get('hitNoTrench'), 'reply': txt},
          unmeasured=d is None)
    S.shot('trench_cover', (O[0], O[1] - 3), 20, 14)
    c, ctxt = _tr_read(S, TC, ctl, cgun)
    S.row('TR_control_open_ground_no_cover', c is not None and TC.near_verdict(c, 'trench', 0.0, 1e-3) == 'PASS',
          {'reply': ctxt}, unmeasured=c is None)
    if not raid:
        return
    _fire_raid(S, TR_RAID_POINTS, TR_RAID_AT)
    prior, S.B.stop_on = S.B.stop_on, RAID_STOP_ON  # the raid this scene fired is waived for every tick of it
    try:
        seen = _tr_watch(S, trench, pit)
    finally:
        S.B.stop_on = prior
    S.row('TR_no_raider_shelters_in_pit', not seen['inPit'],
          {'inPit': seen['inPit'], 'inTrench': sorted(seen['inTrench']), 'raidersSeen': seen['raiders'], 'polls': seen['polls'],
           'last': seen['last']} if seen['reached'] else
          'the raid never came within %d squares of the trench or pit (raiders seen %d, last %s)' % (
              TR_NEAR, seen['raiders'], seen['last']), unmeasured=not seen['reached'])


# RIMMANDRAKE_REBUILD_FLOWWORKS_ICE_SCENE_BASIN_NEVER_FROZE (visit 1, 2026-11-15): the draft passed '60,60,5,5;freeze' to
# ProofStageBasin, a dig-and-fill stager whose contract is x;z;w;h;levels;waterM;FluidDef, which refused it, so the pond never
# froze; its "cut" was flowworks_job_probe, which designates and orders nothing, so no cut ever happened; and
# ICE_melts_back_into_pond read the fill's own 20,000 dL and PASSED. Now the pond freezes the way vanilla freezes water
# (FreezeManager lays ThinIce on the temp grid; set_terrain_batch routes a temporary def to SetTempTerrain), read back square by
# square; the cut is designated and ordered (gravel_live.cut_once's idiom) and the cut square must still read ThinIce at the
# last poll before it lands; the melt is judged on the melt ledger (RM_IceMelter.ProofMeltLedger) once the site is above 0 C.
# The control is an unfrozen twin pond, cut first.
# RIMMANDRAKE_STAGE_FLOWWORKS_ICE_CUT_SHOVEL_KEEP_FROZEN (visit 2, 2026-11-20): no cut ever landed. The colonist had no shovel
# (SHOVELS_BUILD_NO_DIGGING_BARE_HANDED: no job, designation kept); the probe re-ran the designator on the square the scene had
# just designated and read its 'Already being dug.' as a refusal; the cut costs WorkToCut(3) = 9,600 work x digLabourMultiplier
# 4.0 (shipped) = 38,400 work, about 22,600 ticks at mining speed 1 (1.7 work a tick), against a 6,000-tick wait; and the 13.9 C
# calm site melts painted ThinIce within that wait (iceAtLastPoll 0). Now: a shovel in the pack, Mining 10, a parka (the cold
# below must not frostbite the colonist: the governor raises on a hurt with no pawn source), labour 0.25 (the rows judge the
# yield, not the cut's time), the designator read BEFORE the scene designates, and the frozen pond is cut under ColdSnap +
# DeepFreeze (sheet_overflow_proof's cold) once the cut square reads below 0 C; the conditions end before the melt is judged.
# Both ponds sit on staged Soil (the ground read before is in the rows): a slumping original ground (sand, mud) makes the
# work giver delete a deepening order on a dug square (RM_DigSpoil.DigRefusal, PIT_DIG_FIX_SAND_SLIDES_BACK_IN).
ICE_TEMP, CRUSHED, MELT_DL = 'ThinIce', 'RM_CrushedIce', 10000   # one notch melts to 1,000 L (ICE_YIELD_DECIDE_ONE_CUT_FOUR_NOTCHES)
MELTER = 'RimMandrake.FlowWorks.RM_IceMelter'
ICE_COLD = ('ColdSnap', 'DeepFreeze')   # sheet_overflow_proof COLD: measured 7.5 -> -2.4 C in 4,500 ticks (r5K, 2026-11-01)
ICE_COLD_TICKS = 20000   # 13.9 C at that ~1.4 C per 500 ticks is ~5,000 ticks to 0 C; four times that before UNMEASURED
ICE_CUT_TICKS = 6000     # 9,600 x 0.25 = 2,400 work; Mining 10 (speed ~1.2) x 1.7 work a tick is ~1,200 ticks; five times that
ICE_WARM_TICKS = 20000   # after the cold ends, the same budget back above 0 C
MELT_TICKS_PER_UNIT = 10000   # RM_CrushedIce.xml: a stack melts one crushed ice per 4 hours (10,000 ticks) above 0 C
ICE_LABOUR = 0.25        # RM_DigDepthMath.MinLabourMultiplier, as droid_dig_live stages it
ICE_GROUND = 'Soil'


def _ice_squares(S, x, z, w, h):
    """ThinIce squares in the rect from get_terrain_batch's ops text ('ThinIce:x,z[,w,h];...'); None when the read came back empty."""
    import re
    ops = S.call('jawa/get_terrain_batch', rects='%d,%d,%d,%d' % (x, z, w, h)).get('ops')
    if not ops:
        return None
    return sum(int(m.group(1) or 1) * int(m.group(2) or 1)
               for m in re.finditer(r'(?<![A-Za-z_])%s:-?\d+,-?\d+(?:,(\d+),(\d+))?' % ICE_TEMP, ops))


def _crushed_near(S, c, r=3):
    rows = S.call('jawa/list_things', defName=CRUSHED, rect='%d,%d,%d,%d' % (c[0] - r, c[1] - r, 2 * r + 1, 2 * r + 1)).get('things')
    return None if rows is None else sum(int(t.get('stackCount') or 1) for t in rows if t.get('def', CRUSHED) == CRUSHED)


def _melt_ledger(S):
    """spilled + into water + nearby, dL (the three places a thawed pile's water goes); None when unreadable."""
    try:
        return sum(int(v) for v in S.sc(MELTER, 'ProofMeltLedger').split(';')[:3])
    except ValueError:
        return None


def _soft(S, tool, **kw):
    """One recorded bridge call whose refusal is a reading (the caller decides), never a staging raise."""
    r = S.B.call(tool, **kw)
    S.r['calls'].append({'tool': tool, 'args': kw, 'result': r})
    return r if isinstance(r, dict) else {'success': False, 'raw': r}


def _why(det, why, **more):
    """The row's reason and its newest readings first: S.row keeps 400 characters of the detail."""
    out = dict(why=why, **more)
    out.update((k, v) for k, v in det.items() if k not in out)
    return out


def _below_zero(t):
    """sheet_overflow_proof.below_zero: strictly below 0 C on the kernel's 1/16 C grid (D10); None is not below anything."""
    return isinstance(t, (int, float)) and int(t * 16) < 0


def _ice_cut(S, pid, c, frozen):
    """Designate and order one cut at c; tick until its depth changes. -> (verdict_kind, detail): 'landed' | 'mod' (the mod's
    designator or work giver refused the square) | 'site' (a pawn-side gate, or the ice gone before the cut landed) | 'harness'.
    The designator is read on the square BEFORE the scene designates it: read after, it answers 'Already being dug.' about the
    scene's own order (visit 2)."""
    d0 = S.cells([c])[0].get('d')
    pre = S.call('jawa/flowworks_job_probe', pawnId=pid, kind='dig', x=c[0], z=c[1])
    S.call('jawa/designate_batch', action='add', designation='RM_DigCanal', rect='%d,%d,1,1' % c)
    pr = S.call('jawa/flowworks_job_probe', pawnId=pid, kind='dig', x=c[0], z=c[1])
    wg, pw, dz = pr.get('workGiver') or {}, pr.get('pawn') or {}, pre.get('designator') or {}
    det = {'d0': d0, 'terrain': pr.get('terrain'), 'designator': dz, 'workGiver': wg}
    if not pre.get('success') or not pr.get('success') or d0 is None:
        return 'harness', _why(det, 'job probe or depth read unavailable: %s' % str(pr.get('message') or pr)[:160])
    if pw.get('workTypeDisabled') or pw.get('missingCapacity') or pw.get('canReach') is False:
        return 'site', _why(det, 'the colonist cannot do the cut: %s' % pw)
    if not dz.get('accepted'):
        return 'mod', _why(det, 'the dig designator refused the square: %s' % dz)
    if wg.get('hasJobOnCell') is not True or wg.get('jobDef') != 'RM_DigCanalJob':
        return 'mod', _why(det, 'the work giver hands no RM_DigCanalJob here (shouldSkip=%s failReason=%s deleted=%s)' % (
            wg.get('shouldSkip'), wg.get('failReason'), wg.get('designationDeletedByWorkGiver')))
    od = S.call('jawa/ordered_job', pawnId=pid, jobDef='RM_DigCanalJob', targetAX=c[0], targetAZ=c[1], waitTicks=0)
    if od.get('success') is False or od.get('accepted') is False:
        return 'harness', _why(det, 'ordered_job refused: %s' % str(od)[:160])
    iced, t, temps = None, 0, []
    while t < ICE_CUT_TICKS:
        if frozen:
            iced = _ice_squares(S, c[0], c[1], 1, 1)
            temps.append(S.call('jawa/cell_temperature', cell='%d,%d' % c).get('temperature'))
        S.ticks(250)
        t += 250
        d = S.cells([c])[0].get('d')
        if d not in (None, d0):
            det.update(d1=d, cutAt=t, iceAtLastPoll=iced, cutTempsC=temps[-3:])
            if frozen and not iced:
                return 'site', _why(det, 'the cut square no longer read ThinIce before the cut landed (%s)' % iced)
            return 'landed', det
    return 'harness', _why(det, 'the ordered cut did not land in %d ticks' % ICE_CUT_TICKS, iceAtLastPoll=iced,
                           cutTempsC=temps[-3:])


ICE_CUTTER_TRIES = 5          # spawns tried for a cutter whose Mining is not disabled
ICE_ROWS = ('ICE_control_unfrozen_cut_no_crushed_ice', 'ICE_cut_leaves_crushed_ice', 'ICE_melts_back_into_pond')


def _ice(S):
    import shovel_stage
    pond, twin = (O[0], O[1]), (O[0] + 12, O[1])                  # two 5x5 ponds, 7 squares of dry ground between
    ground = {}
    for p in (pond, twin):
        ground[p] = S.call('jawa/get_terrain_batch', rects='%d,%d,5,5' % p).get('ops')
        S.call('jawa/set_terrain_batch', ops='%s:%d,%d,5,5' % ((ICE_GROUND,) + p))
        sq = [(p[0] + i, p[1] + j) for i in range(5) for j in range(5)]
        S.dig(sq, 2); S.fill(sq, 1.0, WATER)
    S.setting('iceDigEnabled', True)
    S.setting('digRockWorkMultiplier', 1.0)                        # the rows judge the yield, not the cut's time
    S.setting('digLabourMultiplier', ICE_LABOUR)
    cut, twin_cut = (pond[0], pond[1] + 2), (twin[0], twin[1] + 2)  # west-edge middles, reachable from the bank
    # a backstory can disable Mining outright (live ArchSmall 2026-11-23, visit 9: set_pawn_skill refused, "TOTALLY DISABLED";
    # the suspension bridge proof's repair b1cc65afe2): such a colonist leaves the map and another is spawned
    for k in range(ICE_CUTTER_TRIES):
        col = S.pawn('Colonist', (pond[0] - 2, pond[1] + 2), 'player')
        sk = _soft(S, 'jawa/set_pawn_skill', pawn=col, skill='Mining', level=10)
        if sk.get('success') is not False:
            break
        if k + 1 < ICE_CUTTER_TRIES:
            S.call('jawa/pawn_force_incapacitate', pawn=col, action='vanish')
    staged = [shovel_stage.give_shovel(lambda tool, **kw: _soft(S, tool, **kw), col)]
    staged.append((sk.get('success') is not False, 'Mining 10: %s' % str(sk)[:120]))
    pk = _soft(S, 'jawa/pawn_gear', pawn=col, action='wear', **{'def': 'Apparel_Parka'})
    staged.append((pk.get('success') is not False, 'parka: %s' % str(pk)[:120]))
    if not all(ok for ok, _ in staged):
        for rid in ICE_ROWS:
            S.row(rid, False, 'the cutter was not staged: %s' % [w for ok, w in staged if not ok], unmeasured=True)
        return

    # control first, on the unfrozen twin: a cut through open water leaves no crushed ice
    n0 = _crushed_near(S, twin_cut)
    kind, det = _ice_cut(S, col, twin_cut, frozen=False)
    n1 = _crushed_near(S, twin_cut)
    S.row(ICE_ROWS[0], kind == 'landed' and n1 == n0, _why(det, det.get('why', kind), crushed=(n0, n1),
                                                          groundBefore=str(ground[twin])[:60]),
          unmeasured=kind not in ('landed', 'mod') or (kind == 'landed' and None in (n0, n1)))   # a refusal is the mod's
    S.call('jawa/destroy_batch', rects='%d,%d,7,7' % (twin_cut[0] - 3, twin_cut[1] - 3), categories='Item')  # no pile of
    # the twin's may thaw into the melt ledger the frozen pond's row reads

    # the cold, then the frozen pond (asserted ice), then the cut while the conditions still hold
    gcs = [_soft(S, 'jawa/game_condition', action='start', condition=n, durationTicks=ICE_COLD_TICKS + ICE_CUT_TICKS)
           for n in ICE_COLD]
    try:
        temps, t = [], 0
        while t < ICE_COLD_TICKS:
            temps.append(S.call('jawa/cell_temperature', cell='%d,%d' % cut).get('temperature'))
            if _below_zero(temps[-1]):
                break
            S.ticks(500)
            t += 500
        cold = {'conditions': [g.get('success') for g in gcs], 'cooledTicks': t, 'tempsC': temps[-3:]}
        if not _below_zero(temps[-1]):
            S.row(ICE_ROWS[1], False, _why(cold, 'the cut square never read below 0 C'), unmeasured=True)
            S.row(ICE_ROWS[2], False, 'no frozen pond, so no cut and no melt', unmeasured=True)
            return
        S.call('jawa/set_terrain_batch', ops='%s:%d,%d,5,5' % ((ICE_TEMP,) + pond))
        iced = _ice_squares(S, pond[0], pond[1], 5, 5)
        if iced != 25:
            S.row(ICE_ROWS[1], False, _why(cold, 'the pond did not read frozen: %s/25 ThinIce squares' % iced),
                  unmeasured=True)
            S.row(ICE_ROWS[2], False, 'no frozen pond, so no cut and no melt', unmeasured=True)
            return
        c0 = _crushed_near(S, cut)
        kind, det = _ice_cut(S, col, cut, frozen=True)
        c1 = _crushed_near(S, cut)
    finally:
        for n in ICE_COLD:
            _soft(S, 'jawa/game_condition', action='end', condition=n)
    made = (c1 - c0) if None not in (c0, c1) else None
    det = _why(det, det.get('why', kind), crushed=(c0, c1), cold=cold, groundBefore=str(ground[pond])[:60])
    if kind in ('landed', 'mod'):
        S.row(ICE_ROWS[1], kind == 'landed' and bool(made and made >= 1), det, unmeasured=made is None)
    else:
        S.row(ICE_ROWS[1], False, det, unmeasured=True)
    if not made or made < 1:
        S.row(ICE_ROWS[2], False, 'no crushed ice from the cut, so nothing to melt (%s)' % det.get('why', made), unmeasured=True)
        return

    # warm: back above 0 C, then every pile melts into the water its cut removed, and the world takes exactly that much
    lg0, t, warm = _melt_ledger(S), 0, []
    while t < ICE_WARM_TICKS:
        warm.append(S.call('jawa/cell_temperature', cell='%d,%d' % cut).get('temperature'))
        if isinstance(warm[-1], (int, float)) and warm[-1] > 0:
            break
        S.ticks(500)
        t += 500
    t_warm, left, budget = t, c1, made * MELT_TICKS_PER_UNIT + 2000   # one poll step past the last unit's melt
    while t - t_warm < budget and left:
        S.ticks(2000)
        t += 2000
        left = _crushed_near(S, cut)
        warm.append(S.call('jawa/cell_temperature', cell='%d,%d' % cut).get('temperature'))
    lg1 = _melt_ledger(S)
    mdet = {'crushedLeft': left, 'ticks': t, 'warmAfterTicks': t_warm, 'budget': budget, 'ledger': (lg0, lg1),
            'want': made * MELT_DL, 'tempsC': warm[-4:]}
    known = [w for w in warm if isinstance(w, (int, float))]
    if None in (lg0, lg1, left):
        S.row(ICE_ROWS[2], False, _why(mdet, 'a melt-ledger or crushed-ice read came back empty'), unmeasured=True)
    elif left and (not known or max(known) <= 0):
        S.row(ICE_ROWS[2], False, _why(mdet, 'the site never got above 0 C: no thaw to judge'), unmeasured=True)
    else:
        S.row(ICE_ROWS[2], not left and lg1 - lg0 == made * MELT_DL, mdet)


# RIMMANDRAKE_REBUILD_FLOWWORKS_MOAT_SCENE_PASSED_ON_REFUSED (visit 1, 2026-11-15): the draft dug a 20-square ditch anyone
# walks round, fired an unplaced map-edge raid (refused once: no Pirate faction in the world), spawned a bare drawbridge gate
# and a sluice beyond the ditch's end, "opened" it with ProofDrainGate (a read of the edge-sink gate: no verb), staged 400
# tank units (one pump level is 10,000) with no pump and no power, and read the tank with a one-part arg ProofTank refuses,
# so MOAT_chemfuel_pumped PASSED on "REFUSED: arg must be ...". Now the moat is a closed ring round the colony plot, the
# leaf is a real drawbridge (ProofMakeDrawbridge, read back, raised by ProofDevSet), the sluice is a player-built flow door
# lifted with RM_FlowDoorRules.ProofSetGate onto a drain pit deep enough to take the whole moat, six melee raiders stand on
# the south bank under an assault lord (the governor narrowed for them), swimming is RM_Swim.ProofSwim's deepCell and
# exhaustion, the capture is the RM_CaptureDown order from the lip, and the chemfuel is a powered pump pouring a Dump
# tank's two levels into the drained moat, read on the moat's own cells. Each row needs its event: no raider read, no
# swimmer, nothing drained, no chemfuel cell reads UNMEASURED, never PASS.
#   ring: 16 x 16 at O, four squares wide, dug 4 m, 3 m of water (a metre of wall above it); plot 8 x 8 inside, x/z +4..+11
#   leaf: x O0+8 from z O1-1 (raider bank) to O1+4 (colony bank; winch at O1+5, in the plot); sluice (O0+16, O1+7)
#   drain pit x +17..+23, z +4..+10, 20 m; in the plot: pump (O0+4, O1+7) beside the moat, tank (2x2) at (O0+5, O1+7),
#   battery (O0+6, O1+9); raiders z O1-6
# RIMMANDRAKE_TRACE_FLOWWORKS_MOAT_SWIMMERS_ONLY_IN_THE_CONTROL (Test Pilot sitting 2026-11-21, game b): the ring was dug 8
# notches and filled 2 m, so 2 m of wall stood above the water. The mod judges a dug swim square at its water surface
# (RM_MapComponent_Excavation.ClimbDepthAt), a half-full pit keeps its wall, and no raider could reach the colony: all six
# took AttackMelee, then Wait, on their spawn squares (RM_WallReach.ProofReachPair canReach: 2.0 m False, 2.5 m False,
# 3.0 m True, 4.0 m True; at 4.0 m all six swam and tired). Staging reads every square's depth and water back. The moat is
# over 3 m deep: a drained 2 m moat held the raiders (IsHeld) but ProofCaptureDown read NotHeld, because a pit room holds a
# person only from pitRoomMinDepthMetres (3 m) down (RM_PitRooms.HoldsBySize). RM_Swim adds exhaustion every 250 ticks, so a
# read at the first swim is 0.000: the swimmers are read on through the drain. The control ran its whole 3,000 ticks; once the
# colonist was down the raiders smashed the winch and the leaf's anchors from the deck, the leaf fell and two swam (2026-11-19,
# tick 1445). The control now ends at the crossing and counts a swimmer only while the leaf reads lowered.
# RIMMANDRAKE_DECIDE_MOAT_RAID_BAR_TEXT_SAYS_D4_SCENE_NEEDS_SIX (2026-11-23; map: design/concepts/FlowWorks/version/moat_geometry/):
# the ring was 2 wide, brim-full 3 m, and drained by bare flow pulses: 2,000 ticks of draining in no game time, the raiders
# frozen in the water. Played in game time a brim-full moat holds nobody until its level fell 1 m (4 pulses, 1,000 ticks) and a
# raider swims 2 squares in about 130, so two were held in 0-2 raids of 100. Now the water stands a metre below the rim, the most
# a person climbs: raiders swim in and out, and the first fall of the level holds whoever is in the water. Four squares is the
# longest timber leaf and the widest ring whose every square is within capture reach of the inner rim. The moat drains in game
# time while the raid goes on. At 3 m exactly the raiders can enter, and stay able to while the canal film draws a few
# millimetres (RM_SwimMath.SurfaceToleranceDl, 4 cm); 5 cm less and they cannot.
MOAT_PLOT, MOAT_W, MOAT_DEEP, MOAT_WATER_M = 8, 4, 8, 3.0
MOAT_N = MOAT_PLOT + 2 * MOAT_W
MOAT_PIT_DEEP = 40                                   # 16 m below the moat floor x 49 squares holds the ring's 192 x 3 m
MOAT_KIND, MOAT_RAIDERS = 'Mercenary_Slasher', 6     # melee: they must cross to reach the colonist
MOAT_POLL, MOAT_POLLS = 60, 50                       # 3,000 ticks a watch
MOAT_DRAIN_TICKS, MOAT_CAPTURE_TICKS = 6000, 900     # a drain that never ends holds the bridge for ever; the kernel twin says 2,000
MOAT_TANK_UNITS = 20000                              # two pump levels (RM_PumpMath.TankUnitsPerLevel = 10,000)
SWIMP = 'RimMandrake.FlowWorks.Swimming.RM_Swim'
SWIMSET = 'RimMandrake.FlowWorks.Swimming.RM_SwimSettings'
DOORS = 'RimMandrake.FlowWorks.RM_FlowDoorRules'
WALLREACH = 'RimMandrake.FlowWorks.RM_WallReach'


def _moat_geom():
    x0, z0 = O
    W, n = MOAT_W, MOAT_N
    ring = [(x0 + i, z0 + j) for i in range(n) for j in range(n) if i < W or i >= n - W or j < W or j >= n - W]
    return {'ring': ring, 'leaf': ((x0 + W + 4, z0 - 1), (x0 + W + 4, z0 + W)), 'deck': (x0 + W + 4, z0),
            'winch': (x0 + W + 4, z0 + W + 1), 'sluice': (x0 + n, z0 + W + 3),
            'pit': [(x0 + n + 1 + i, z0 + W + j) for i in range(7) for j in range(7)],
            'pump': (x0 + W, z0 + W + 3), 'tank': (x0 + W + 1, z0 + W + 3), 'battery': (x0 + W + 2, z0 + W + 5),
            'col': (x0 + W + 5, z0 + W + 4), 'raiders_at': [(x0 + W + 1 + k, z0 - 6) for k in range(MOAT_RAIDERS)]}


def _moat_send(S, G, spots):
    """Raiders of the moat raid at these spots, under an assault lord."""
    new = []
    for at in spots:
        r = S.call('jawa/spawn_pawn', kindDef=MOAT_KIND, x=at[0], z=at[1], faction=G['faction'], count=1)
        pid = ((r.get('pawns') or [{}])[0]).get('id')
        require(pid, 'raider not spawned at %s: %s' % (at, r))
        new.append(pid)
    S.call('jawa/lord_assault_spawn', pawns=','.join(new), sappers=False)
    G['raiders'] += new


def _moat_stage(S, raised=True, raiders=True):
    """raiders False (sc_moat_walkers) stages the same map and spawns no hostile. Ring, drain pit, shut sluice, drawbridge (raised or lowered, read back), the west-bank pump plant, one colonist in the
    plot and six raiders on the south bank under an assault lord; over the LOWERED leaf they come one at a time (the first now,
    the rest in G['later'], sent by _moat_watch as each one before has crossed): a raider on the deck costs the one behind him
    175 in vanilla's path (PathFinderJob.Cost_Blocked), a swim square beside him 60, so six at once swim round each other, which
    the control does not ask about (version/moat_geometry/control_crowd.py). -> the staged state."""
    G = _moat_geom()
    for k in ('deepSwimEnabled',):
        S.setting(k, True, typ=SWIMSET)
    for k in ('captureDownEnabled', 'superdeepRoomsEnabled', 'liquidPumpEnabled', 'tossFlameOrderEnabled'):
        S.setting(k, True)
    S.dig(G['ring'] + [G['sluice']], MOAT_DEEP)
    S.dig(G['pit'], MOAT_PIT_DEEP)
    b = S.call('jawa/build_batch', ops='RM_Sluice:%d,%d' % G['sluice'], stuff='WoodLog', faction='player', wipeExisting=False)
    require(int(b.get('survived') or 0) >= 1, 'the sluice was not built: %s' % b)
    shut = S.sc(DOORS, 'ProofSetGate', 'current|%d,%d|false' % G['sluice'])
    require('lifted=False' in shut, 'the sluice does not read lowered: %s' % shut)
    # RIMMANDRAKE_SEAL_SLUICE_AT_ITS_PANEL_NOT_ITS_SQUARE: the shut gate (turned East between the ring and the pit) seals its
    # east edge only, so its square is a square of the moat: filled with the ring, or the pulse levels the ring down into it
    S.fill(G['ring'] + [G['sluice']], MOAT_WATER_M, WATER)
    # site: with more than a metre of wall above its water a moat is a pit no raider enters (the 2026-11-21 sitting); read
    # every square's depth and water back
    q = S.cells(G['ring'])
    off = [(c, r.get('d'), r.get('dl')) for c, r in zip(G['ring'], q)
           if r.get('d') != MOAT_DEEP or (r.get('dl') or 0) < round(MOAT_WATER_M * 20000)]
    require(not off, 'the moat is not dug %s notches with %s m of water (more than 1 m of wall above the water: raiders cannot '
            'enter it): %s' % (MOAT_DEEP, MOAT_WATER_M, off[:4]))
    pit = [(c, r.get('d')) for c, r in zip(G['pit'], S.cells(G['pit'])) if r.get('d') != MOAT_PIT_DEEP]
    require(not pit, 'the drain pit is not dug %s notches: %s' % (MOAT_PIT_DEEP, pit[:4]))
    txt = S.sc(DPROOF, 'ProofMakeDrawbridge', '%d,%d;%d,%d;timber;B;winch' % (G['leaf'][0] + G['leaf'][1]))
    d = kv(txt)
    require(d.get('ok') == 'True' and d.get('leaves') == '1', 'the drawbridge was not built as one leaf: %s' % txt)
    require(d.get('winchAt') == '%d,%d' % G['winch'], 'the winch is not in the plot at %s: %s' % (G['winch'], txt))
    leaf = _moat_leaf(S, G)
    require(leaf.get('progress') == '0' and leaf.get('winch') == 'True', 'the drawbridge does not read lowered: %s' % leaf)
    if raised:
        txt = S.sc(DPROOF, 'ProofDevSet', '%d,%d;raise;instant' % G['deck'])
        require(kv(txt).get('target') == 'raised' and kv(txt).get('progress', '0') != '0', 'the leaf did not go up: %s' % txt)
    # site: the plot keeps its grass (live ArchSmall 2026-11-23, visit 9: grass on the tank and battery squares refused the
    # build_batch, wipeExisting=False, and the scene read UNMEASURED)
    S.call('jawa/destroy_batch', rects='%d,%d,%d,%d' % (O[0] + MOAT_W, O[1] + MOAT_W, MOAT_PLOT, MOAT_PLOT),
           categories='Plant,Item,Filth')
    ops = ['RM_LiquidPump:%d,%d' % G['pump'], 'RM_LiquidTank:%d,%d' % G['tank'], 'Battery:%d,%d' % G['battery']]
    b = S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    require(int(b.get('survived') or 0) >= len(ops), 'build_batch built less than asked: %s' % b)
    tank = S.sc(NSP, 'ProofTank', '%d,%d;Dump;RM_Liquid_Chemfuel;%d' % (G['tank'] + (MOAT_TANK_UNITS,)))
    require(tank.startswith('TANK') and kv(tank).get('units') == str(MOAT_TANK_UNITS), 'the tank was not staged: %s' % tank)
    S.ticks(2)
    bid = ((S.call('jawa/list_things', defName='Battery', rect='%d,%d,1,2' % G['battery'], limit=2).get('things') or [{}])[0]).get('id')
    require(bid is not None, 'no battery at %s' % (G['battery'],))
    S.call('jawa/battery_set', thing=bid, mode='setPct', value=1.0)
    G['colonist'] = S.pawn('Colonist', G['col'], 'player')
    G['later'], G['raiders'] = [], []
    if not raiders:
        return G
    G['faction'] = _isl_hostile_faction(S)
    first = len(G['raiders_at']) if raised else 1
    _moat_send(S, G, G['raiders_at'][:first])
    G['later'] = list(G['raiders_at'][first:])
    return G


def _moat_leaf(S, G):
    txt = S.sc(DPROOF, 'ProofLeaf', '%d,%d' % G['deck'])
    d = kv(txt)
    require('winch' in d and 'progress' in d, 'leaf unreadable: %s' % txt)
    return d


def _moat_live(S, G):
    """Our raiders alive on the map: [(id, x, z)]."""
    mine = set(G['raiders'])
    return [(p['id'], p['x'], p['z']) for p in S.call('jawa/list_pawns', faction='hostile').get('pawns') or []
            if p.get('id') in mine and not p.get('dead') and p.get('x') is not None]


def _moat_read(S, G, seen):
    """One read of every live raider of ours into `seen`. -> how many are in a swim square of the ring now."""
    ring, live, now = set(G['ring']), _moat_live(S, G), 0
    seen['last'] = live
    for pid, x, z in live:
        if O[0] <= x < O[0] + MOAT_N and O[1] <= z < O[1] + MOAT_N:
            seen['reached'].add(pid)
            if (x, z) not in ring:
                seen['crossed'].add(pid)
        txt = S.sc(SWIMP, 'ProofSwim', '%d,%d' % (x, z))
        if not txt.startswith('SWIM ' + pid + ' '):
            seen['refused'] += 1
            continue
        seen['read'].add(pid)
        d = kv(txt)
        wet = d.get('deepCell') == 'True' and (x, z) in ring
        now += wet
        if wet or pid in seen['swam']:       # exhaustion outlasts the swim: a swimmer is read again once ashore
            try:
                ex = float(d.get('exhaustion'))
            except (TypeError, ValueError):
                ex = None                    # a swim square with no exhaustion field: swum, tiredness unread
            had = seen['swam'].get(pid)
            seen['swam'][pid] = ex if had is None else (had if ex is None else max(had, ex))
    return now


def _moat_watch(S, G, polls=MOAT_POLLS, until_swimmers=2, until_crossed=0):
    """MOAT_POLL chunks (the caller narrowed the governor). Each poll reads RM_Swim.ProofSwim under every live raider of ours: who read
    deepCell=True (a swim square) and the most exhaustion each reached; who stood inside the ring's outer box (got there);
    who stood in the plot (crossed). The watch ends once until_swimmers are in the water at once. until_crossed (the
    bridge-down control): the leaf is read each poll, the watch ends once that many have crossed, and it ends unjudged the
    moment the leaf no longer reads lowered ('leafDown' False), since a raider on a deck that fell swims for a reason the
    control does not ask about."""
    seen = {'polls': 0, 'read': set(), 'swam': {}, 'reached': set(), 'crossed': set(), 'last': [], 'refused': 0, 'leafDown': None}
    for _ in range(polls):
        S.ticks(MOAT_POLL)
        seen['polls'] += 1
        if until_crossed:
            leaf = kv(S.sc(DPROOF, 'ProofLeaf', '%d,%d' % G['deck']))
            seen['leafDown'] = leaf.get('progress') == '0' and leaf.get('target') == 'lowered'
            if not seen['leafDown']:
                break
        now = _moat_read(S, G, seen)
        if until_swimmers and now >= until_swimmers:
            break
        if until_crossed:
            S.r.setdefault('moatControlTrace', []).append(_raid_trace_line(S, G, seen['polls']))
            if len(seen['crossed']) >= until_crossed:
                break
            if G.get('later') and set(G['raiders']) <= seen['crossed']:      # the deck is free: the next one comes
                _moat_send(S, G, [G['later'].pop(0)])
    return seen


def _raid_trace_line(S, G, poll):
    """One poll of the bridge-down control: each raider and the colonist as id@x,z:job (a swimmer names who stood where)."""
    mine = set(G['raiders']) | {G['colonist']}
    return 'poll %d ' % poll + ' '.join('%s@%s,%s:%s' % (p['id'], p.get('x'), p.get('z'), p.get('job')) for p in
                                        (S.B.call('jawa/site_state') or {}).get('pawns') or [] if p.get('id') in mine)


def _moat_in_ring(S, G):
    """Our live raiders standing on ring squares: [(id, (x, z), ProofCaptureDown's verdict)]."""
    ring = set(G['ring'])
    return [(pid, (x, z), S.sc(NSP, 'ProofCaptureDown', pid)) for pid, x, z in _moat_live(S, G) if (x, z) in ring]


def _moat_drain(S, G, seen):
    """The sluice is open and the raid goes on, in game ticks (never bare flow pulses: they drain in no game time and the
    raiders stand still). Swim reads go on into `seen`. The moment the moat holds a raider, the raiders it did not catch
    leave the map (the pit-trap idiom) and so does the colonist they came for; ends when every ring square reads dry."""
    d = {'heldAfterTicks': None, 'dryAfterTicks': None, 'dl': None, 'gone': [], 'bait': None, 'trace': []}
    for k in range(1, MOAT_DRAIN_TICKS // MOAT_POLL + 1):
        S.ticks(MOAT_POLL)
        _moat_read(S, G, seen)
        # visit 9 (2026-11-23, run T161018): a raider read held=True stood on the plot 1,200 ticks later, the water under 1 m and
        # the wall over 3 m, and cut a warden; no read said how he got out. Each poll now keeps every raider's square and job.
        d['trace'].append(_capture_trace_line(S, [{'warden': r, 'pawn': r} for r in G['raiders']]))
        if d['heldAfterTicks'] is None:
            inside = _moat_in_ring(S, G)
            if any('held=True' in v for _, _, v in inside):
                d['heldAfterTicks'] = k * MOAT_POLL
                d['gone'] = _raid_driven_off(S, {i[0] for i in inside})
                d['bait'] = _moat_bait_off(S, G)
        if k % 4 == 0:                          # a flow pulse is 250 ticks: the level is read about once a pulse
            d['dl'] = S.dl(G['ring'])
            if None not in d['dl'] and not any(d['dl']):
                d['dryAfterTicks'] = k * MOAT_POLL
                break
    return d


def _moat_bait_off(S, G):
    """The colonist the raid came for leaves the map, so no held raider has him to fight. -> what he was doing, or None."""
    bait = next((q for q in S.call('jawa/site_state').get('pawns') or [] if q.get('id') == G['colonist']), None)
    if bait:
        S.call('jawa/pawn_force_incapacitate', pawn=G['colonist'], action='vanish')
    return bait and (bait.get('job') or 'no job')


def _moat_lip(G, at):
    """An undug square of the plot or the bank beside the raider at `at` (the warden's stand), nearest first."""
    dug = set(G['ring']) | set(G['pit']) | {G['sluice']}
    near = [(at[0] + dx, at[1] + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dz) != (0, 0)]
    near = [c for c in near if c not in dug] + [(at[0] + dx, at[1] + dz) for dx in (-2, 2) for dz in (-2, 0, 2)
                                               if (at[0] + dx, at[1] + dz) not in dug]
    return near[0] if near else None


def _capture_trace_line(S, caught):
    """One poll of a capture window, one short string: the tick, then each warden and captive as id@x,z:job>target.
    A stalled capture names its own cause from this (who stopped doing what, when). Read past the receipt (S.B.call):
    a 30-tick trace recorded call by call would be most of the evidence file."""
    r = S.B.call('jawa/site_state') or {}
    ids = {c['warden'] for c in caught} | {c['pawn'] for c in caught}
    out = []
    for p in r.get('pawns') or []:
        if p.get('id') in ids:
            t = p.get('targetA') or {}
            out.append('%s@%s,%s:%s>%s' % (p['id'], p.get('x'), p.get('z'), p.get('job'),
                                         t.get('id') or t.get('thingId') or ('%s,%s' % (t.get('x'), t.get('z')) if t else '-')))
    seen = {s.split('@')[0] for s in out}
    return 't=%s %s%s' % ((r.get('state') or {}).get('tick'), ' '.join(sorted(out)),
                         ''.join(' %s:gone' % i for i in sorted(ids - seen)))


def _hits_on(S, pid):
    """Who hurt pawn pid, from the bridge's damage recorder: ['tick instigator damageDef', ...] (the last 12)."""
    r = S.B.call('jawa/damage_log', thingId=str(pid), limit=12) or {}
    if not r.get('success'):
        return 'damage recorder refused: %s' % str(r)[:80]
    return ['%s %s %s' % (e.get('tick'), e.get('instigatorId') or 'no instigator', e.get('damageDef')) for e in r.get('events') or []]


def _rim_stabs(hits_by_warden, raiders):
    """The hits a held raider landed on each warden: {warden: ['tick instigator damageDef', ...]}. A warden's own punches
    (the recorder lists a pawn's events as instigator too) and a recorder that refused (a string) are not stabs."""
    return {w: [h for h in hits if len(h.split()) >= 2 and h.split()[1] in raiders] if isinstance(hits, list) else []
            for w, hits in hits_by_warden.items()}


def _moat_plot_lip(at):
    """The plot square nearest the raider at `at` (the undug square inside the ring)."""
    plot = [(O[0] + MOAT_W + i, O[1] + MOAT_W + j) for i in range(MOAT_PLOT) for j in range(MOAT_PLOT)]
    return min(plot, key=lambda c: (c[0] - at[0]) ** 2 + (c[1] - at[1]) ** 2)


# ── anti-guessing notes: the moat capture (test pilot sitting 2026-11-23, RIMMANDRAKE_HOLD_FLOWWORKS_PIT_PRISONERS_THREE_CAPTURE_FAULTS)
# CAUSE (measured, fixed 1c053b325bc5): (a) a held raider on a moat square that no rim square the warden can walk to touches
#   (the outer column of this 2-wide ring, seen from the plot) made the warden wait at the nearest rim square until
#   CaptureRepathLimit x CaptureRepathPauseTicks ran out (about 330 ticks), then the job ended with no prisoner and no message:
#   the "prisoner flag backslides" and "held raider read free" readings. (b) any held raider that is not pinned stabbed any
#   colonist on a rim square and walked the moat floor to reach one: the downed wardens. The check for (a) is the C# case
#   PitCapture_takes_from_the_rim_without_touching; for (b) the row MOAT_rim_wardens_not_stabbed and PitRoomReach_*.
# RULED OUT: a third raider's hit ends the warden's capture job. A stab (with stun spores) landed 90 ticks into the hold and
#   the capture still finished at 180 ticks.
# RULED OUT: the first finished capture ends the others (the pit becoming a prison). Two captures 60 ticks apart both finished.
# RULED OUT: a raider on the outer column alone stalls it. An awake raider walks in to attack, is pinned and taken; the stall
#   needs him to stay out of touch past the repath budget (downed, dormant for 330 ticks after the drive-off, or busy).
# RULED OUT: a new-build regression on 6b52871479. The failing runs differ from the passing ones only in where the held
#   raiders stood when the order was given.
# HARNESS traps met: a row's detail is cut short in the evidence file, so the trace lives in S.r['moatCaptureTrace']; raiders
#   sit in job Wait for about 330 ticks after the free ones are driven off, and Wait still auto-attacks the 8 squares around;
#   jawa/damage_log keeps events across a save reload within one game session (same ids, earlier ticks); a .cs file that is
#   not on the csproj Compile list builds clean and never reaches the game (read jawa/harmony_patches, type RimWorld.Pawn_MeleeVerbs).
# NOT this fault, filed apart: MOAT_raiders_swim misses a crossing that falls between two 250-tick exhaustion checks
#   (RIMMANDRAKE_FIX_FLOWWORKS_MOAT_SWIM_ROW_MISSES_SHORT_CROSSING); a swimmer beside the lowered leaf
#   (RIMMANDRAKE_TRACE_FLOWWORKS_MOAT_SWIMMER_PAST_LOWERED_LEAF_AGAIN: every swim is on the column next to the 1-wide deck).
def _moat_raid(S):
    G = _moat_stage(S, raised=True)                 # its raiders spawn after its last tick
    prior, S.B.stop_on = S.B.stop_on, RAID_STOP_ON  # a raid hurts, downs and kills by design: narrowed for every tick of it
    try:
        _moat_rows(S, G)
    finally:
        S.B.stop_on = prior


def _moat_rows(S, G):
    w = _moat_watch(S, G)
    reach = S.sc(WALLREACH, 'ProofReachPair', '%s;%d,%d' % ((G['raiders'][0].replace('Human', ''),) + G['col'])) if not w['swam'] else '-'
    early = [i for i in _moat_in_ring(S, G) if 'held=True' in i[2]]
    require(not early, 'a raider reads held before the sluice opened (the moat holds on its own): %s' % early[:2])
    # open the sluice onto the dry pit while they swim: every ring square must read dry within MOAT_DRAIN_TICKS
    up = S.sc(DOORS, 'ProofSetGate', 'current|%d,%d|true' % G['sluice'])
    require('lifted=True' in up, 'the sluice did not lift: %s' % up)
    drain = _moat_drain(S, G, w)
    S.r['moatDrainTrace'] = drain['trace']
    dry_at, dl = drain['dryAfterTicks'], drain['dl']
    swimmers = sorted(w['swam'])
    tired = [p for p in swimmers if (w['swam'][p] or 0) > 0]
    S.row('MOAT_raiders_swim', bool(tired),
          {'swimmers': swimmers, 'exhaustion': w['swam'], 'polls': w['polls'], 'read': sorted(w['read']), 'last': w['last'],
           'reachWhenNobodySwam': reach},
          unmeasured=not w['read'] or (bool(swimmers) and all(w['swam'][p] is None for p in swimmers)))
    S.row('MOAT_drains_fast', dry_at is not None, {'dryAfterTicks': dry_at, 'heldAfterTicks': drain['heldAfterTicks'],
                                                   'bound': MOAT_DRAIN_TICKS,
                                                   'wetSquares': None if dl is None else sum(1 for v in dl if v)},
          unmeasured=dl is None or None in dl)
    # the drained ring holds the swimmers; capture two from the lip, by the pit-trap scene's idiom (_pit_trap_raid): the
    # raiders the drain did not catch left the map when it first held one, and each captive gets a fresh warden on a plot
    # square, all ordered at once. The 2026-11-21 sitting on game b: the one unarmed colonist the raid came for was
    # FleeAndCower, then downed, once in the drained moat itself among the held raiders, and never finished a capture; healed,
    # he made one prisoner and was gone before the second order. He is taken off the map too, so no held raider has him to fight.
    S.ticks(60)
    inside = _moat_in_ring(S, G)
    held = [i for i in inside if 'held=True' in i[2]]
    loose = [i for i in inside if 'held=False' in i[2]] if dry_at is not None else []
    gone, bait = drain['gone'], drain['bait']
    if held and drain['heldAfterTicks'] is None:
        gone, bait = _raid_driven_off(S, {i[0] for i in inside}), _moat_bait_off(S, G)
    caught = []
    for pid, at, v in held:                         # every held raider gets a warden; the row asks for two prisoners
        lip = _moat_plot_lip(at)                    # in the plot: the drained moat cuts a warden off from the outer bank
        c = {'pawn': pid, 'verdict': v.split()[1] if len(v.split()) > 1 else v, 'lip': lip, 'after': v,
             'warden': S.pawn('Colonist', lip, 'player')}
        c['accepted'] = S.call('jawa/ordered_job', pawnId=c['warden'], jobDef='RM_CaptureDown', targetAId=pid,
                               targetBX=lip[0], targetBZ=lip[1]).get('accepted')
        caught.append(c)
    trace = [_capture_trace_line(S, caught)]
    for _ in range(MOAT_CAPTURE_TICKS // 60):
        waiting = [c for c in caught if 'prisoner=True' not in c['after']]
        if len(caught) - len(waiting) >= 2 or not waiting:   # nobody left to wait for (one held raider): do not tick 900 for nothing
            break
        for _half in (0, 1):                        # the trace reads every 30 ticks; the verdict every 60, as before
            S.ticks(30)
            trace.append(_capture_trace_line(S, caught))
        for c in waiting:
            c['after'] = S.sc(NSP, 'ProofCaptureDown', c['pawn'])
    S.r['moatCaptureTrace'] = trace                 # beside the rows: a row's detail is cut short in the evidence file
    for c in caught:
        c['wardenAbleAfter'] = _able(S, c['warden'])
    S.r['moatWardenHits'] = {c['warden']: _hits_on(S, c['warden']) for c in caught}
    # Fewer than two prisoners where every unfinished capture lost its warden (downed) or its captive (no longer read)
    # did not ask the mod: UNMEASURED, never FAIL. A held raider beside the lip can down the warden before the capture
    # pins it (RIMMANDRAKE_PROBE_FLOWWORKS_WARDEN_DOWNED_BESIDE_HELD_RAIDER); 'wardensDowned' counts them on the row.
    made = [c for c in caught if 'prisoner=True' in c['after']]
    lost = [c for c in caught if c not in made and (c['wardenAbleAfter'] is False or not c['after'].startswith('VERDICT'))]
    S.row('MOAT_two_held_and_captured', len(made) >= 2,
          {'held': [h[0] for h in held], 'prisoners': [c['pawn'] for c in made], 'wardensDowned': len([c for c in caught if c['wardenAbleAfter'] is False]),
           'captured': caught, 'freeRaidersDrivenOff': len(gone), 'baitColonist': bait or 'not on the map',
           'standingLooseInTheDrainedMoat': loose},
          unmeasured=not swimmers or dry_at is None or (len(held) < 2 and (bool(held) or not loose))
          or (bool(held) and len(made) < 2 and len(made) + len(lost) == len(caught)))
    # RIMMANDRAKE_HOLD_FLOWWORKS_PIT_PRISONERS_THREE_CAPTURE_FAULTS: a held raider who cannot climb out cannot reach a warden on the rim (RM_PitReach: melee reach is the climb criterion)
    # (setting pitLipMeleeDeniedEnabled, shipped on). Red before 1c053b325bc5: visit 8 run T042734 (2 wardens downed) and the
    # sitting's E3 (a warden standing on the rim downed in 360 ticks by 3 stabs).
    raiders = set(G['raiders'])
    stabs = _rim_stabs(S.r['moatWardenHits'], raiders)
    S.row('MOAT_rim_wardens_not_stabbed', not any(stabs.values()) and not any(c['wardenAbleAfter'] is False for c in caught),
          {'hitsByHeldRaiders': {w: h for w, h in stabs.items() if h}, 'wardens': len(caught),
           'wardensDowned': len([c for c in caught if c['wardenAbleAfter'] is False])},
          unmeasured=not caught or any(not isinstance(h, list) for h in S.r['moatWardenHits'].values()))
    _moat_fuel(S, G, dry_at, 'MOAT')
    # control: the same raid with the leaf lowered -- they walk over the bridge, one after the other, and nobody swims
    S.again()
    G = _moat_stage(S, raised=False)
    c = _moat_watch(S, G, until_swimmers=0, until_crossed=2)
    S.row('MOAT_control_bridge_down_no_swim', len(c['crossed']) >= 2 and not c['swam'],
          {'swimmers': sorted(c['swam']), 'crossedToThePlot': sorted(c['crossed']), 'reachedTheRing': sorted(c['reached']),
           'read': sorted(c['read']), 'polls': c['polls'], 'leafDown': c['leafDown']},
          unmeasured=not c['read'] or not c['leafDown'] or (not c['swam'] and len(c['crossed']) < 2))


def _moat_fuel(S, G, dry_at, tag):
    """Chemfuel from the Dump tank, through the powered pump, into the drained moat; then the toss-flame order lights it."""
    _poll_ticks(S, lambda: 'running=True' in S.sc(NSP, 'ProofPump', '%d,%d' % G['pump']), 400)
    p0 = S.sc(NSP, 'ProofPump', '%d,%d;pour' % G['pump'])
    S.ticks(4 * 250); S.pulse(10)
    p1 = S.sc(NSP, 'ProofPump', '%d,%d' % G['pump'])
    rows = S.cells(G['ring'])
    fuel = [c for c, q in zip(G['ring'], rows) if q.get('fluid') == FUEL and q.get('dl')]
    t0, t1 = kv(p0).get('tank', ''), kv(p1).get('tank', '')
    units = [int(t.rsplit(':', 1)[1]) if t.rsplit(':', 1)[-1].isdigit() else None for t in (t0, t1)]
    blind = (_vacuous(p0) or _vacuous(p1) or 'running=True' not in p0 or None in units or not rows
             or all(not q for q in rows) or dry_at is None)
    S.row(tag + '_chemfuel_pumped', bool(fuel) and units[1] < units[0],
          {'pumpBefore': p0, 'pumpAfter': p1, 'chemfuelSquares': len(fuel), 'drained': dry_at is not None}, unmeasured=blind)
    if fuel:
        near = next((c for c in fuel if _moat_lip(G, c)), fuel[0])      # a chemfuel square a colonist on solid ground can stand by
        _toss(S, near, tag + '_moat_burns', at=_moat_lip(G, near))
    else:
        S.row(tag + '_moat_burns', False, 'no chemfuel square in the moat to light', unmeasured=True)


# sc_moat_walkers (owner, 2026-11-23: no raid in a test unless the mod's own function is about raiders; the cheapest test that
# decides the bar, standing_rulings.md): each part of moat_raid_sequence that one ordered colonist can decide, on sc_moat_raid's
# own map. What only raiders decide (they choose to swim, they are held and taken from the rim as enemies, they stab no
# warden) stays with sc_moat_raid, which is paused. The rim capture with no raid is sc_hole_prison's.
MW_POLL, MW_POLLS = 30, 120          # a swim of four squares is watched every 30 ticks, at most 3,600 ticks
MW_REACH_TICKS = 600                 # the labels follow a pour within about 60 ticks (visit 10); ten times that is a refusal
MW_BLOCK_TICKS = 1500                # an order that a drained moat refuses is given this long to be wrong


def _at(S, pid):
    """(x, z) of a pawn on the map (jawa/site_state), or None when the read does not name it."""
    p = next((q for q in S.call('jawa/site_state').get('pawns') or [] if q.get('id') == pid), None)
    return None if p is None or p.get('x') is None else (p['x'], p['z'])


def _mw_in_plot(G, at):
    return at is not None and O[0] + MOAT_W <= at[0] < O[0] + MOAT_N - MOAT_W and O[1] + MOAT_W <= at[1] < O[1] + MOAT_N - MOAT_W


def _order_said(r, pid):
    """What jawa/order_pawn said of one pawn. Its success means arrival, so at waitTicks=0 it is False for a good order too."""
    p = next((q for q in r.get('pawns') or [] if q.get('id') == pid), None)
    if p is None:
        return ('no pawn row: %s' % (r.get('message') or r.get('error') or r))[:120]
    return 'canReach=%s accepted=%s job=%s' % (p.get('canReach'), p.get('orderAccepted'), p.get('curJob'))


def _mw_cross(S, G, pid, to):
    """One drafted colonist is ordered across; every MW_POLL ticks his square and ProofSwim under him are read. -> what was seen."""
    # visit 10 (ArchSmall and Steve1, 2026-11-24): the scene ordered 4 ticks after its staged pour, while the mod's reach labels
    # (RM_WallReach, relabelled on the tick) still held the dry 4 m walls, so the Goto was dropped and he never moved. He is
    # ordered once the mod says he can reach the plot; if it never says so, the order goes out at the bound and the row shows it.
    reach = []

    def open_():
        reach.append(S.sc(WALLREACH, 'ProofReachPair', '%s;%d,%d' % (pid.replace('Human', ''), to[0], to[1])))
        return 'canReach=True' in reach[-1]
    after = _poll_ticks(S, open_, MW_REACH_TICKS, step=30)
    r = S.call('jawa/order_pawn', pawnId=pid, x=to[0], z=to[1], waitTicks=0, draft=True)
    seen = {'orderSaid': _order_said(r, pid), 'start': _at(S, pid), 'reads': 0, 'swam': False, 'tired': None, 'arrived': False, 'last': None,
            'refused': 0, 'reachAfterTicks': after, 'reach': reach[-1]}
    ring = set(G['ring'])
    for _ in range(MW_POLLS):
        S.ticks(MW_POLL)
        at = _at(S, pid)
        if at is None:
            seen['refused'] += 1
            continue
        seen['last'], seen['reads'] = at, seen['reads'] + 1
        txt = S.sc(SWIMP, 'ProofSwim', '%d,%d' % at)
        if txt.startswith('SWIM ' + pid + ' '):
            d = kv(txt)
            if d.get('deepCell') == 'True' and at in ring:
                seen['swam'] = True
            if seen['swam']:
                try:
                    seen['tired'] = max(seen['tired'] or 0.0, float(d.get('exhaustion')))
                except (TypeError, ValueError):
                    pass
        if _mw_in_plot(G, at):
            seen['arrived'] = True
            break
    return seen


def _moat_walkers(S):
    G = _moat_stage(S, raised=True, raiders=False)
    bank, plot = G['raiders_at'][0], (G['col'][0], G['col'][1] + 1)
    w = S.pawn('Colonist', bank, 'player')
    c = _mw_cross(S, G, w, plot)
    # raised leaf: the way over is through the water. Across with no swim read is the bar's false pass ("walking across")
    S.row('MW_raised_leaf_swims_and_tires', c['swam'] and (c['tired'] or 0) > 0, c,
          unmeasured=not c['reads'] or (not c['swam'] and not c['arrived']) or (c['swam'] and c['tired'] is None))
    up = S.sc(DOORS, 'ProofSetGate', 'current|%d,%d|true' % G['sluice'])
    require('lifted=True' in up, 'the sluice did not lift: %s' % up)
    dry_at, dl = None, None
    for k in range(1, MOAT_DRAIN_TICKS // (4 * MOAT_POLL) + 1):
        S.ticks(4 * MOAT_POLL)
        dl = S.dl(G['ring'])
        if None not in dl and not any(dl):
            dry_at = k * 4 * MOAT_POLL
            break
    S.row('MW_drains_fast', dry_at is not None, {'dryAfterTicks': dry_at, 'bound': MOAT_DRAIN_TICKS,
                                                 'wetSquares': None if dl is None else sum(1 for v in dl if v)},
          unmeasured=dl is None or None in dl)
    # drained, leaf up, no ladder: a colonist ordered over a 4 m wall stays where he is
    g = S.pawn('Colonist', bank, 'player')
    S.call('jawa/order_pawn', pawnId=g, x=plot[0], z=plot[1], waitTicks=0, draft=True)
    S.ticks(MW_BLOCK_TICKS)
    at = _at(S, g)
    S.row('MW_drained_moat_is_not_walked_over', not _mw_in_plot(G, at), {'from': bank, 'to': plot, 'at': at, 'dry': dry_at is not None},
          unmeasured=at is None or dry_at is None)
    _moat_fuel(S, G, dry_at, 'MW')
    S.again()
    G = _moat_stage(S, raised=False, raiders=False)
    w = S.pawn('Colonist', bank, 'player')
    c = _mw_cross(S, G, w, plot)
    leaf = kv(S.sc(DPROOF, 'ProofLeaf', '%d,%d' % G['deck']))
    down = leaf.get('progress') == '0' and leaf.get('target') == 'lowered'
    S.row('MW_lowered_leaf_bears_him_dry', c['arrived'] and not c['swam'], dict(c, leafDown=down),
          unmeasured=not c['reads'] or not down or (not c['swam'] and not c['arrived']))


def _toss(S, target, rid, want_fire=True, at=None):
    """The toss-flame order (RM_TossFlame.cs): the colonist walks to the rim and tosses. A lit canal or pond carries the
    liquid-fire engine's own flame, not a vanilla Fire, and chemfuel can burn out within the wait, so the row polls the
    engine's cell report (burning=True) and a vanilla Fire on the square every 60 ticks and keeps the first sight."""
    col = S.pawn('Colonist', at or (target[0], target[1] + 4), 'player')
    r = S.call('jawa/ordered_job', pawnId=col, jobDef='RM_TossFlame', targetAX=target[0], targetAZ=target[1])
    lit, seen = False, None
    for _ in range(20):
        S.ticks(60)
        seen = (S.sc('RimMandrake.FlowWorks.RM_LiquidFireProof', 'ProofCell', '%d,%d' % target),
                S.call('jawa/list_things', defName='Fire', rect='%d,%d,1,1' % target).get('things'))
        if 'burning=True' in seen[0] or seen[1]:
            lit = True
            break
    S.row(rid, r.get('success') is not False and lit == want_fire, (r, seen))
    return col


def _toss_flame(S):
    fuel, water = _line(O[0], O[1], 8), _line(O[0], O[1] + 6, 8)
    S.dig(fuel + water, 4); S.fill(fuel, 1.0, FUEL); S.fill(water, 1.0, WATER)
    _toss(S, fuel[6], 'TOSS_picked_square_lights_first')
    _toss(S, water[6], 'TOSS_control_water_twin_stays_dark', want_fire=False)


def _wetting(S):
    canal, dry = _line(O[0], O[1], 12), _line(O[0], O[1] + 10, 12)
    S.call('jawa/set_terrain_batch', ops='%d,%d,14,16' % (O[0] - 1, O[1] - 3), terrainDef='Sand')
    S.dig(canal + dry, 4); S.fill(canal, 1.5, WATER)
    S.call('jawa/set_plants', ops='%d,%d,12,5;%d,%d,12,5' % (O[0], O[1] - 3, O[0], O[1] + 7), density=1.0, growth=0.1)
    S.ticks(5 * 60000)
    probe = [S.sc('RimMandrake.FlowWorks.RM_Wetting', 'ProbeWetness', '%d,%d' % (O[0] + 5, O[1] + d)) for d in (1, 2, 3)]
    S.row('WET_two_squares_then_none', 'wetted=True' in probe[0] and 'wetted=True' in probe[1] and 'wetted=False' in probe[2], probe)
    S.row('WET_control_dry_canal', 'wetted=False' in S.sc('RimMandrake.FlowWorks.RM_Wetting', 'ProbeWetness', '%d,%d' % (O[0] + 5, O[1] + 11)), 'dry twin')
    S.row('WET_never_standing_water', all(not v for v in S.dl(_line(O[0], O[1] + 1, 12))), S.dl(_line(O[0], O[1] + 1, 12)))


# RIMMANDRAKE_REBUILD_FLOWWORKS_FETCH_SCENE_RAID_NEVER_CAME (visit 1, 2026-11-15): the draft passed '61,61;cover' to
# ProofCover, a read-only x,z probe that refused it, so no cover was ever laid; its raid stopped the governor at tick 60 as an
# undeclared hostile_arrival and site_recover vanished every raider (no fallen, no ladder); and the control read "no ladder"
# off an empty map and PASSED. Now: a 1-wide trench across the passage (each lid rests on its two banks), lids built and
# read back covered, the scene's own raid run on a narrowed governor, and every row UNMEASURED when its event never happened.
# RIMMANDRAKE_STAGE_FLOWWORKS_PIT_TRAP_RAID_NONE_FELL (Test Pilot sitting, game b 2026-11-21): the trench lay ACROSS the raid's
# path, 9 wide and 1 deep, so each raider stood on the deck for one square (about 15 ticks). A plank deck is ONE span and
# gives way on the total load (120 kg, two raiders): one raider alone walked over it and the lids stayed (57,60 read
# covered=True, held=False), and a raid that arrived strung out never put two on it (9 raiders within 2 squares, 200 polls,
# nobody fell: visit 2's miss). The fall was chance. Now it is his pit-trap PASSAGE (scenes.json): a wall line with a gap,
# and the covered pit runs north from the gap ALONG the raid's path, TRAP_PL squares long, so the raiders the gap funnels
# stand on the deck together (4 of 4 live raids: two held within 210 ticks of the first step). A strip of ground stays
# each side of the pit in the gap: the capture's lip, and the way round for the control and for the raid after the fall.
TRAP_PW, TRAP_PL = 2, 8                             # pit squares: x = O[0]-1 .. O[0], z = O[1] .. O[1]+7
TRAP_STRIP = 1                                      # ground left each side of the pit inside the gap
TRAP_WALL = 18                                      # the wall line reaches this far each side of O[0], at z = O[1]
TRAP_COVER = 'RM_PitCover_PlankLattice'             # gives way under 120 kg on the deck: about two raiders at once
TRAP_TREE = 'Plant_TreeOak'                         # wood the raiders could chop for a ladder (scenes.json: saplings beside it)
RAID_STOP_ON = 'clock_discontinuity,modal_stuck,colony_loss,cancel'   # a raid hurts, downs and kills by design
TRAP_POLL, TRAP_POLLS = 60, 200                     # 12,000 ticks: fall, chop, ladder; 60-tick reads as TR_POLL (why there)
TRAP_RAID_AT = (O[0], O[1] - 12)                     # 8-square arrival scatter stays south of the wall (it was O1-4: some
                                                     # landed north of the trench, between it and the defenders)


def _trap_cells():
    x0 = O[0] - TRAP_PW // 2
    return [(x0 + i, O[1] + j) for j in range(TRAP_PL) for i in range(TRAP_PW)]


def _trap_walls():
    """The wall line at z = O[1], broken by the gap: the pit's width and TRAP_STRIP squares of ground each side."""
    x0 = O[0] - TRAP_PW // 2
    gap = range(x0 - TRAP_STRIP, x0 + TRAP_PW + TRAP_STRIP)
    return [(x, O[1]) for x in range(O[0] - TRAP_WALL, O[0] + TRAP_WALL + 1) if x not in gap]


def _trap_rect(pit, pad=1):
    xs, zs = [c[0] for c in pit], [c[1] for c in pit]
    return '%d,%d,%d,%d' % (min(xs) - pad, min(zs) - pad, max(xs) - min(xs) + 1 + 2 * pad, max(zs) - min(zs) + 1 + 2 * pad)


def _trap_lip(cell):
    """The strip square beside pit square `cell` (every pit square touches one: the pit is TRAP_PW = 2 wide)."""
    x0 = O[0] - TRAP_PW // 2
    return (x0 - 1 if cell[0] == x0 else x0 + TRAP_PW, cell[1])


def _cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


# RIMMANDRAKE_TRACE_FLOWWORKS_FALLEN_RAIDER_WAITS_FOR_NO_LADDER: the fetch scene's pit is 3 m (6 levels), the deepest a
# portable ladder spans (portableLadderMaxLevels 6; RaiderTrenchChecks pins "4 m is past a 3 m ladder"). At 4 m (8) no
# raider can ladder it by the mod's own rule, so the scene asked for what the design refuses. The prison scene keeps 4 m.
TRAP_DEPTH, FETCH_DEPTH = 8, 6


def _pit_trap(S, fall=True, depth=TRAP_DEPTH):
    """Stage the passage: the wall line with its gap, the spiked pit running north from the gap (lidded when `fall`), trees
    south of the wall, two defenders north of the pit, and fire a raid of about six south of the wall. -> the pit cells.
    Staging that does not read back is an AssertionError (the scene's _staging row)."""
    pit = _trap_cells()
    S.dig(pit, depth)
    S.call('jawa/spawn_batch', ops=';'.join('RM_Spikes:%d,%d' % c for c in pit))
    S.call('jawa/build_batch', ops=';'.join('Wall:%d,%d' % c for c in _trap_walls()), stuff='BlocksGranite', faction='player')
    standing = {(t.get('x'), t.get('z')) for t in S.call('jawa/list_things', defName='Wall', rect='%d,%d,%d,1' % (
        O[0] - TRAP_WALL, O[1], 2 * TRAP_WALL + 1)).get('things') or []}
    require(set(_trap_walls()) <= standing, 'the passage wall did not read back whole: missing %s' % sorted(
        set(_trap_walls()) - standing)[:4])
    if fall:
        S.call('jawa/build_batch', ops=';'.join('%s:%d,%d' % ((TRAP_COVER,) + c) for c in pit), faction='player',
               wipeExisting=False)
        lids = [S.sc(EXC, 'ProofCover', '%d,%d' % c) for c in pit]
        require(all('covered=True' in t for t in lids), 'the trench lids did not read back covered: %s' % lids[:3])
    S.call('jawa/set_plants', ops='%s:%d,%d,3,2' % (TRAP_TREE, O[0] + 9, O[1] - 4), density=1.0, growth=1.0)
    for dx in (-2, 2):
        S.pawn('Colonist', (O[0] + dx, O[1] + TRAP_PL + 9), 'player')
    _fire_raid(S, 700, TRAP_RAID_AT)
    return pit


def _watch_trap(S, pit, until_ladder=True, until_held=0):
    """Run the raid in TRAP_POLL chunks on the narrowed governor; each poll reads every live raider's place and trap state
    (ProofTrap held=), and any portable ladder in or beside the trench. -> {reached, held, ladder, raiders, polls, refused}.
    reached: a raider came within 2 squares of the trench (the event the rows need); held: raider ids the trench holds;
    refused: ProofTrap replies that were no TRAP read for a raider standing in the trench (a blind read, not a "not held").
    until_held: stop once that many have fallen, held or dead on the spikes (sc_pit_trap_raid captures the living before
    the fetch can take them out; live game b 2026-11-21: one of two died on landing and a wait for two HELD ran the raid
    out for 12,000 ticks).
    fallen: how many went into the trench, the most of (held ids seen) and (held now + corpses on trench squares) at any
    poll. A raider who falls and dies on the spikes between two reads is never seen held (live game b 2026-11-21: one held
    of a raid whose fallen were gone by the next 300-tick read, and visit 2's FETCH_two_fell read one); nobody dies on a
    trench square without going in, so his corpse there counts. The rows that ask "did they fall" read fallen."""
    prior, S.B.stop_on = S.B.stop_on, RAID_STOP_ON
    seen = {'reached': False, 'held': set(), 'ladder': [], 'raiders': 0, 'polls': 0, 'last': [], 'refused': 0,
            'fallen': 0, 'corpses': 0}
    rect = _trap_rect(pit)
    try:
        for _ in range(TRAP_POLLS):
            S.ticks(TRAP_POLL)
            seen['polls'] += 1
            live = [p for p in S.call('jawa/list_pawns', faction='hostile').get('pawns') or []
                    if not p.get('dead') and p.get('x') is not None]
            seen['raiders'] = max(seen['raiders'], len(live))
            seen['last'] = [(p.get('id'), p.get('x'), p.get('z')) for p in live][:8]
            held_now = 0
            for p in live:
                if min(_cheb((p['x'], p['z']), c) for c in pit) <= 2:
                    seen['reached'] = True
                if (p['x'], p['z']) in pit:
                    txt = S.sc(NSP, 'ProofTrap', str(p['id']))
                    if not txt.startswith('TRAP '):
                        seen['refused'] += 1
                    elif 'held=True' in txt:
                        seen['held'].add(p['id'])
                        held_now += 1
            dead = [t for t in S.call('jawa/list_things', group='Corpse', rect=rect).get('things') or []
                    if (t.get('x'), t.get('z')) in pit]
            seen['corpses'] = max(seen['corpses'], len(dead))
            seen['fallen'] = max(seen['fallen'], len(seen['held']), held_now + len(dead))
            lad = S.call('jawa/list_things', defName='RM_LadderPortable', rect=rect).get('things') or []
            if lad:
                seen['ladder'] = lad
                if until_ladder:
                    break
            if until_held and seen['fallen'] >= until_held:
                break
    finally:
        S.B.stop_on = prior
    if seen['held'] or seen['fallen']:
        seen['reached'] = True
    return seen


def _fetch_rows(S, seen):
    no_raid = not seen['reached']
    why = '' if not no_raid else 'the raid never came within 2 squares of the trench (raiders seen %d, last %s); ' % (
        seen['raiders'], seen['last'])
    S.row('FETCH_two_fell', seen['fallen'] >= 2, why + 'fallen %d (held %s, corpses in the trench %d)' % (
        seen['fallen'], sorted(seen['held']), seen['corpses']), unmeasured=no_raid)
    S.row('FETCH_ladder_into_pit', bool(seen['ladder']),
          ('nobody fell, so there was no one to fetch; ' if not seen['held'] else '') + why + str(seen['ladder']),
          unmeasured=not seen['held'])


def _watch_fetch(S, pit, held):
    """After the ladder: run the raid on until one of the held raiders stands or lies OUT of the pit (carried up to the lip
    by RM_RaiderFetchFallen, or climbed out by the ladder). -> (out ids, polls)."""
    prior, S.B.stop_on = S.B.stop_on, RAID_STOP_ON
    out, polls = set(), 0
    try:
        for _ in range(TRAP_POLLS):
            S.ticks(TRAP_POLL)
            polls += 1
            for p in S.call('jawa/list_pawns', faction='hostile').get('pawns') or []:
                if p.get('id') in held and not p.get('dead') and p.get('x') is not None and (p['x'], p['z']) not in pit:
                    out.add(p['id'])
            if out:
                break
    finally:
        S.B.stop_on = prior
    return out, polls


def _fetch_fallen(S):
    pit = _pit_trap(S, depth=FETCH_DEPTH)
    seen = _watch_trap(S, pit)
    _fetch_rows(S, seen)
    # FLOWWORKS_RAIDERS_BUILD_LADDER_FOR_FALLEN: the ladder is half the bar; the fallen must come out (carried if downed)
    if seen['ladder'] and seen['held']:
        out, polls = _watch_fetch(S, pit, seen['held'])
        S.row('FETCH_fallen_brought_out', bool(out), 'held %s out %s after %d polls' % (sorted(seen['held']), sorted(out), polls))
    else:
        S.row('FETCH_fallen_brought_out', False, 'no ladder into the pit or nobody held, so nothing to bring out', unmeasured=True)
    return pit, seen


def _fetch_fallen_scene(S):
    _fetch_fallen(S)
    S.again()
    pit = _pit_trap(S, fall=False, depth=FETCH_DEPTH)   # control: no lid, so no one falls; the same raid must not ladder the pit
    seen = _watch_trap(S, pit, until_ladder=False)
    S.row('FETCH_control_none_fallen_no_ladder', not seen['ladder'] and not seen['held'] and not seen['fallen'],
          ('the raid never came within 2 squares of the trench (raiders seen %d); ' % seen['raiders'] if not seen['reached']
           else '') + 'held %s ladder %s' % (sorted(seen['held']), seen['ladder']), unmeasured=not seen['reached'])


# RIMMANDRAKE_REBUILD_FLOWWORKS_PITTRAP_SCENE_STOPPED_BY_OWN_RAID (visit 1, 2026-11-15): the draft fired its raid and ran
# S.ticks(4000) on the default governor, which stopped at tick 60 on that same raid (GovernorStop hostile_arrival) and the
# scene died with no rows; it also never ordered a capture, so prisoner=True could only ever read False. Now every tick from
# the raid on runs on RAID_STOP_ON (the moat scene's waiver), the watch stops once two are held, a warden on the north lip is
# ordered RM_CaptureDown on each (the moat's idiom), and each row needs its event: no raid at the trench, nobody fallen, a
# reply that is no VERDICT/TRAP read reads UNMEASURED, never PASS.
PTR_CAPTURE_TICKS = 900                              # one RM_CaptureDown from the lip (the moat's MOAT_CAPTURE_TICKS)


def _ptr_prisoner(S, pid):
    """One ProofCaptureDown read -> (True | False | None, reply); None: the reply was no VERDICT (a blind read)."""
    txt = S.sc(NSP, 'ProofCaptureDown', str(pid))
    return (None if not txt.startswith('VERDICT ') else 'prisoner=True' in txt), txt


def _able(S, pid):
    """Is colonist pid spawned, alive and not downed? (the raid this scene fires shoots the warden: live game b 2026-11-21,
    the first warden was downed at about t+600 of its capture window and the second order went to it.)"""
    return any(p.get('id') == pid and not p.get('dead') and not p.get('downed')
               for p in S.call('jawa/list_pawns', faction='player').get('pawns') or [])


def _ptr_fate(S, pid):
    """What the game recorded last about a captive that is no longer on the map: its kill event (who, with what, when),
    else the last damage, else 'no record'. Read from the bridge's damage recorder; a recorder that refuses says so."""
    r = S.B.call('jawa/damage_log', thingId=str(pid), limit=40) or {}
    ev = r.get('events') or []
    kills = [e for e in ev if e.get('kind') == 'kill']
    if kills:
        e = kills[-1]
        return 'killed at tick %s by %s (%s) at %s,%s' % (e.get('tick'), e.get('instigatorId') or 'no instigator',
                                                        e.get('damageDef'), e.get('x'), e.get('z'))
    if not r.get('success'):
        return 'damage recorder refused: %s' % str(r)[:80]
    return ('last damage %s at tick %s, no kill event' % (ev[-1].get('damageDef'), ev[-1].get('tick'))) if ev else 'no record'


def _raid_driven_off(S, held):
    """Every live hostile the pit does not hold leaves the map. -> the ids that left. One still there is a staging fault."""
    free = [p['id'] for p in S.call('jawa/list_pawns', faction='hostile').get('pawns') or []
            if p.get('id') not in held and not p.get('dead') and p.get('x') is not None]
    for pid in free:
        S.call('jawa/pawn_force_incapacitate', pawn=pid, action='vanish')
    left = [p['id'] for p in S.call('jawa/list_pawns', faction='hostile').get('pawns') or []
            if p.get('id') not in held and not p.get('dead') and p.get('x') is not None]
    require(not left, 'free raiders still on the map after the drive-off: %s' % left[:4])
    return free


def _pit_trap_raid(S):
    for k in ('captureDownEnabled', 'superdeepRoomsEnabled'):
        S.setting(k, True)
    pit = _pit_trap(S)                              # fires the raid after its last tick
    prior, S.B.stop_on = S.B.stop_on, RAID_STOP_ON  # the raid this scene fired is waived for every tick of it, capture too
    try:
        seen = _watch_trap(S, pit, until_ladder=False, until_held=2)
        no_raid = not seen['reached']
        where = {'raidersSeen': seen['raiders'], 'polls': seen['polls'], 'refused': seen['refused'], 'last': seen['last'],
                 'fallen': seen['fallen'], 'corpsesInTrench': seen['corpses']}
        S.row('PTR_two_fall', seen['fallen'] >= 2, dict(where, held=sorted(seen['held'])),
              unmeasured=no_raid or (seen['fallen'] < 2 and seen['refused'] > 0))
        # the scene's "driven off" moment: the capture is asked once the free raiders are gone (visit 2: the live raid
        # downed the warden on the lip inside the capture window, and the row could only read UNMEASURED). Every hostile
        # the pit does not hold leaves the map (Vanish: no corpse, no death event); the held stay where they fell.
        gone = _raid_driven_off(S, seen['held']) if seen['held'] else []
        # One warden per captive, both ordered at once (a player with two colonists at the rim does this). Live game b
        # 2026-11-21: with ONE warden capturing in turn, the warden finished the first capture at t=420 and, free again,
        # hit the second held raider beside its lip; one blow killed the spike-wounded man (damage_log: kill, instigator
        # the warden), and the second read was "no spawned pawn". A warden on RM_CaptureDown does not swing.
        caught = []
        for pid in sorted(seen['held'])[:2]:
            before, v = _ptr_prisoner(S, pid)
            cell = kv(v).get('cell', '')
            lip = _trap_lip(tuple(int(q) for q in cell.split(','))) if before is not None and ',' in cell else None
            c = {'pawn': pid, 'before': before, 'after': before, 'lip': lip, 'accepted': False, 'warden': None,
                 'wardenAbleAfter': None, 'verdict': v[:120], 'reply': v[:120], 'trace': []}
            if lip:
                c['warden'] = S.pawn('Colonist', lip, 'player')
                c['accepted'] = S.call('jawa/ordered_job', pawnId=c['warden'], jobDef='RM_CaptureDown', targetAId=pid,
                                       targetBX=lip[0], targetBZ=lip[1]).get('accepted')
            caught.append(c)
        ptrace = [_capture_trace_line(S, [c for c in caught if c['warden']])]
        for _ in range(PTR_CAPTURE_TICKS // TRAP_POLL):               # 60-tick reads: where each captive went, and when
            waiting = [c for c in caught if c['lip'] and c['after'] is False]
            if not waiting:
                break
            for _half in range(2):                                    # a 30-tick trace: who did what to whom, and when
                S.ticks(TRAP_POLL // 2)
                ptrace.append(_capture_trace_line(S, [c for c in caught if c['warden']]))
            for c in waiting:
                c['after'], c['reply'] = _ptr_prisoner(S, c['pawn'])
                c['trace'] = (c['trace'] + [c['reply'][8:60]])[-3:]
                at = kv(c['reply']).get('cell', '')
                if c['after'] is False and ',' in at and tuple(int(q) for q in at.split(',')) not in pit and 'out' not in c:
                    c['out'] = '%s out of the pit at %s, no prisoner: %s' % (c['pawn'], at, ' || '.join(ptrace[-3:])[:420])
        S.r['ptrCaptureTrace'] = ptrace             # beside the rows, as moatCaptureTrace: a row's detail is cut short
        for c in caught:
            c['reply'] = c['reply'][:120]
            if c['warden']:
                c['wardenAbleAfter'] = _able(S, c['warden'])
                if not c['wardenAbleAfter'] or not c['after']:
                    c['wardenHits'] = _hits_on(S, c['warden'])         # who took the warden off the capture, so the row names it
            if c['after'] is None:                                     # gone: say how, so the row names its own miss
                c['fate'] = _ptr_fate(S, c['pawn'])
        # a capture its warden could not finish (downed, no prisoner) or whose captive is gone did not ask the mod:
        # UNMEASURED, never FAIL
        S.row('PTR_fallen_become_prisoners', bool(caught) and all(c['before'] is False and c['after'] for c in caught),
              {'drivenOff': len(gone), 'captured': [
                  '%s prisoner %s->%s, warden able %s, %s%s' % (c['pawn'], c['before'], c['after'], c['wardenAbleAfter'],
                                                            c.get('fate') or c['reply'][8:70],
                                                            ' hits on warden %s: %s' % (c['warden'], c['wardenHits'])
                                                            if c.get('wardenHits') else '') for c in caught]} if caught
              else 'nobody fell, so there was no one to capture',
              unmeasured=not caught or any(c['before'] is None or c['after'] is None
                                           or (not c['after'] and c['wardenAbleAfter'] is False) for c in caught))
        # RIMMANDRAKE_TRACE_FLOWWORKS_HELD_RAIDER_LEFT_4M_TRENCH_ONCE: a raider the 4 m trench holds, alive and no prisoner,
        # read on a square outside the pit (seen once, 2026-11-21, on the old 1-wide staging; how he left was never read).
        # Red for that: the detail carries the last three 30-tick trace lines before the read that found him out.
        # CAUSE (Test Pilot 2026-11-23, Steve1, measured, fixed d15dd762b231): a comrade's fetch. A raider who falls and is
        # DOWNED on the spikes was picked up by a free raider standing on the rim: RM_RaiderFetchFallen's carry walked to
        # ClosestTouch, so the rim was near enough, and no ladder was ever set (run t18 caught it in the wild 1 run in 18;
        # ordered straight on a free raider it lifted the man out within 30 ticks, 2 of 2; on the fix 0 of 2, and the 3 m
        # fetch scene still brings its fallen out by the ladder, 2 of 2). The check that asks it on demand:
        # design/concepts/FlowWorks/version/in_game/testpilot_20261123/trench.py <out> 2 300 --down-held --order-fetch
        # (row TP_held_stay_held); the C# case is RaiderFetch_no_lift_from_the_rim_of_a_deep_pit.
        # RULED OUT, each by its own run: a ladder (none was read by the trench on any 30-tick read; 4 m is past a
        # portable ladder), a kidnap job on a held raider beside a colonist downed on the strip (the free raiders took the
        # colonists; the held stayed), the raid's flight (the held stayed when every free raider left the map), the old
        # across-the-gap staging (held raiders walked the trench floor to hit the wall at its end and stayed held), a
        # standing held raider (31 of 31 stayed for 1,500 ticks: only a downed one is carried).
        S.row('PTR_held_stay_in_the_trench', bool(caught) and not any('out' in c for c in caught),
              [c['out'] for c in caught if 'out' in c] or 'every captive read stood on a pit square until taken (%d trace lines)'
              % len(ptrace), unmeasured=not caught or all(c['before'] is None for c in caught))
        S.again()
        pit = _pit_trap(S, fall=False)              # control: no lid; the same raid must path round and nobody fall
        seen = _watch_trap(S, pit, until_ladder=False)
        S.row('PTR_control_open_pit_no_one_falls', not seen['held'] and not seen['fallen'],
              {'held': sorted(seen['held']), 'fallen': seen['fallen'], 'corpsesInTrench': seen['corpses'],
               'raidersSeen': seen['raiders'], 'refused': seen['refused'], 'last': seen['last']},
              unmeasured=not seen['reached'] or (not seen['held'] and not seen['fallen'] and seen['refused'] > 0))
    finally:
        S.B.stop_on = prior


# RIMMANDRAKE_REBUILD_FLOWWORKS_ISLANDS_SCENE_SPAWNED_A_DRAW_STYLE (visit 1, 2026-11-15): the draft spawned
# 'RM_SuspensionBridge' (a DrawStyleCategoryDef: spawn_batch 'unknown ThingDef'), dropped two bare gates in the channel, fired
# an unplaced raid and never staged a winch loss. Now the bridges are built through the mod's own drag (RM_SuspensionProofs.
# ProofBuild, RM_DrawbridgeProofs.ProofMakeDrawbridge with its winch houses), read back lowered, six sappers stand on the
# long span, both leaves go up, and each row needs its event: no raider on the span, no winch lost, no leaf down reads
# UNMEASURED, never PASS. If the sappers never take a winch in the window that row FAILs and the harness destroys the west
# winch itself (staged=True in the detail) so the drop and the escape are still asked. The control makes both winches
# unbreakable with RM_DrawbridgeProofs.ProofWinchHold (no damage reaches a held winch) and reads their hit points every
# poll; a held winch damaged or lost leaves the control UNMEASURED.
# RIMMANDRAKE_TRACE_FLOWWORKS_HELD_WINCH_FELL_IN_THE_CONTROL (Test Pilot, game b, 2026-11-21), HARNESS: the control used
# to put each winch back to full hit points before every 120-tick chunk. A frag grenade does 100 to the 200 hit point winch
# house, and two landed inside one chunk (read every 20 ticks: 200 -> 100 -> gone), so "held" winches fell (visit 2).
# RULED OUT: the mod dropping a leaf whose winch still stands (the winch left list_things on the read its leaf first said
# winch=False; the other leaf stayed up); stale winch ids after the restage (every reset answered success on fresh ids).
# RIMMANDRAKE_STAGE_FLOWWORKS_ISLAND_RAIDERS_NEVER_CROSS_LOWERED_LEAF (Test Pilot, game b, 2026-11-21), MOD: the mod's own
# winch job (JobGiver_RM_DrawbridgeWinch) sends the grenadiers at the winch; a frag blast at the winch always reaches the
# hinge anchor beside it and often a leaf deck, one lost square collapses the span, and the six stood on the steel span
# over two holes (CanReachMapEdge False, vanilla regions True, pocket grid current and right). Fix: the attacker's hits
# spare that bridge's decks and anchors (RM_DrawbridgeRaid.SparesBridge; selftest Drawbridge_R5_winch_attack_spares_the_
# leaf_it_would_cross). ProofLeaf now reads standing=n/m and ISL_lost_winch_drops_its_leaf needs every deck standing.
# RULED OUT: a bridge read freeing them (4 of 5 runs with no read stuck, 1 free: it flaked on the grenade scatter); a
# stale reachability or pocket grid after NotifyToggled (grid built at the current generation; the veto was correct).
# Probe: probe_islands_exit.py (--read edge pedge trace, --keep).
#   x: west island <= O0 | drawbridge O0..O0+4 (hole +1..+3) | pillar +4,+5 | steel span +5..+16 (hole +6..+15)
#      | pillar +16,+17 | drawbridge +17..+21 (hole +18..+20) | east island >= +21; channel dug 4 m at z = O1-3..O1+3
DPROOF = 'RimMandrake.FlowWorks.Pits.RM_DrawbridgeProofs'
SPROOF = 'RimMandrake.FlowWorks.Pits.RM_SuspensionProofs'
RAIDW = 'RimMandrake.FlowWorks.Pits.JobGiver_RM_DrawbridgeWinch'
ISL_DEEP, ISL_HALF = 8, 3                           # notches (4 m) and the channel's half-width in rows
ISL_PILLARS = (4, 5, 16, 17)                        # undug squares at z = O1 (dx from O0): anchors stand on them
ISL_DRAW = (((0, 4), 'A', -1), ((17, 21), 'B', 22))   # (dx span, hinge bank, winch dx): each winch on its outer island
ISL_LONG = (5, 16)                                  # the steel span between the pillars (up to 20 between supports)
ISL_LEAVES = (2, 19)                                # a deck square of each leaf
ISL_WINCH_DEF = 'RM_DrawbridgeWinch_Timber'
ISL_KIND, ISL_RAIDERS = 'Grenadier_Destructive', 6  # sapper-capable (drawbridge_proof RAID_UP sapper variant)
ISL_POLL, ISL_POLLS = 120, 50                       # 6,000 ticks a watch


def _isl_xz(dx):
    return O[0] + dx, O[1]


def _isl_channel():
    return [(O[0] + dx, O[1] + dz) for dx in range(1, 21) for dz in range(-ISL_HALF, ISL_HALF + 1)
            if not (dz == 0 and dx in ISL_PILLARS)]


def _isl_leaf(S, dx):
    """That leaf's ProofLeaf read; a reply without its winch and progress (REFUSED, 'LEAF none') is a staging fault, never
    a lost winch or a dropped leaf."""
    txt = S.sc(DPROOF, 'ProofLeaf', '%d,%d' % _isl_xz(dx))
    d = kv(txt)
    require('winch' in d and 'progress' in d, 'leaf %d unreadable: %s' % (dx, txt))
    return d


def _isl_hostile_faction(S):
    """A hostile humanlike faction def from spawn_pawn's refusal of faction '?' (drawbridge_proof.faction's recipe)."""
    probe = S.B.call('jawa/spawn_pawn', _answer=True, kindDef=ISL_KIND, x=0, z=0, faction='?', count=1) or {}
    avail = (probe.get('details') or {}).get('available') or []
    hostile = [f.get('def') for f in avail if f.get('hostile') and f.get('def') not in ('Entities', 'Mechanoid', 'Insect')]
    fac = next((f for f in hostile if str(f).startswith('Pirate')), hostile[0] if hostile else None)
    require(fac, 'no hostile humanlike faction to spawn: %s' % str(probe)[:200])
    return fac


def _isl_stage(S, raiders=True):
    """raiders False (sc_islands_walker) puts one colonist on the span and spawns no hostile. Dig the channel, build both drawbridges (winches on the outer islands) and the steel span, read them back lowered,
    put two colonists on the west island and six sappers on the span, then raise both leaves. -> the staged state."""
    S.dig(_isl_channel(), ISL_DEEP)
    winch = []
    for (a, b), bank, wdx in ISL_DRAW:
        txt = S.sc(DPROOF, 'ProofMakeDrawbridge', '%d,%d;%d,%d;timber;%s;winch' % (_isl_xz(a) + _isl_xz(b) + (bank,)))
        d = kv(txt)
        require(d.get('ok') == 'True' and d.get('leaves') == '1', 'drawbridge %d..%d not built as one leaf: %s' % (a, b, txt))
        require(d.get('winchAt') == '%d,%d' % _isl_xz(wdx), 'drawbridge %d..%d winch not on its outer island: %s' % (a, b, txt))
        winch.append(_isl_xz(wdx))
    txt = S.sc(SPROOF, 'ProofBuild', '%d,%d;%d,%d;steel;god' % (_isl_xz(ISL_LONG[0]) + _isl_xz(ISL_LONG[1])))
    require(txt.startswith('BUILD ok=True') and kv(txt).get('records') == '1', 'the long span was not built: %s' % txt)
    leaves = [_isl_leaf(S, dx) for dx in ISL_LEAVES]
    require(all(l.get('progress') == '0' and l.get('winch') == 'True' for l in leaves),
            'the drawbridges do not read lowered with their winches: %s' % leaves)
    ids = []
    for c in winch:
        t = S.call('jawa/list_things', defName=ISL_WINCH_DEF, rect='%d,%d,1,1' % c).get('things') or []
        require(len(t) == 1 and t[0].get('maxHitPoints'), 'no winch house (with its hit points) listed at %s: %s' % (c, t))
        ids.append((t[0]['id'], t[0].get('maxHitPoints')))
    for dz in (-1, 1):
        S.pawn('Colonist', (O[0] - 3, O[1] + dz), 'player')
    if not raiders:
        walker = S.pawn('Colonist', _isl_xz(10), 'player')
        _isl_raise(S)
        return {'winch': winch, 'winch_ids': ids, 'walker': walker}
    fac = _isl_hostile_faction(S)
    raiders = []
    for k in range(ISL_RAIDERS):
        at = _isl_xz(7 + k)
        r = S.call('jawa/spawn_pawn', kindDef=ISL_KIND, x=at[0], z=at[1], faction=fac, count=1)
        pid = ((r.get('pawns') or [{}])[0]).get('id')
        require(pid, 'raider not spawned at %s: %s' % (at, r))
        # set BEFORE the lord: LordToil_AssaultColonySappers picks its sappers at UpdateAllDuties (Mining raw 20; a refusal
        # from a backstory that disables mining is a reading, the IsGoodSapper check below decides)
        S.B.call('jawa/set_pawn_skill', _answer=True, pawn=pid, skill='Mining', level=20)
        has = S.sc('RimWorld.SappersUtility', 'HasBuildingDestroyerWeapon', pid)
        if has != 'True':
            S.call('jawa/pawn_gear', pawn=pid, action='clear', clearWhat='equipment')
            S.call('jawa/pawn_gear', pawn=pid, action='equip', **{'def': 'Weapon_GrenadeFrag'})
        raiders.append(pid)
    S.call('jawa/lord_assault_spawn', pawns=','.join(raiders), sappers=True)
    good = [p for p in raiders if S.sc('RimWorld.SappersUtility', 'IsGoodSapper', p) == 'True']
    require(good, 'no raider IsGoodSapper (none gets the Sapper duty, so none would go for a winch): %s' % raiders)
    _isl_raise(S)
    return {'winch': winch, 'winch_ids': ids, 'raiders': raiders, 'sappers': good}


def _isl_raise(S):
    for dx in ISL_LEAVES:
        txt = S.sc(DPROOF, 'ProofDevSet', '%d,%d;raise;instant' % _isl_xz(dx))
        require(kv(txt).get('target') == 'raised' and kv(txt).get('progress', '0') != '0', 'leaf %d did not go up: %s' % (dx, txt))


def _isl_counter(S):
    r = S.B.call('jawa/mod_settings_field', _answer=True, typeName=RAIDW, field='WinchJobs', action='get') or {}
    try:
        return int(r.get('value'))
    except (TypeError, ValueError):
        return None


def _isl_watch(S, st, until='loss', hold=False):
    """ISL_POLL chunks on the narrowed governor (a raid hurts, downs and kills by design). Each poll: our raiders still alive,
    those on the span (inside the channel) and those on an island, and which winch still stands. `until`: 'loss' stops at
    the first winch lost, 'escape' at the first raider on an island, None runs every poll. `hold` makes both winches
    unbreakable first (ProofWinchHold: the control) and reads each winch's hit points every poll: `held` is the hold's own
    answer, `hurt` the leaves whose held winch read below its full hit points."""
    prior, S.B.stop_on = S.B.stop_on, RAID_STOP_ON
    seen = {'polls': 0, 'on_span': 0, 'live': 0, 'escaped': [], 'lost': [], 'held': None, 'hurt': [], 'last': []}
    mine = set(st['raiders'])
    try:
        if hold:
            got = [kv(S.sc(DPROOF, 'ProofWinchHold', '%d,%d;on' % _isl_xz(dx))) for dx in ISL_LEAVES]
            seen['held'] = all(g.get('held') == 'True' and g.get('winch') == 'True' for g in got)
        for _ in range(ISL_POLLS):
            S.ticks(ISL_POLL)
            if hold:
                for dx, c, (_, full) in zip(ISL_LEAVES, st['winch'], st['winch_ids']):
                    t = S.B.call('jawa/list_things', _answer=True, defName=ISL_WINCH_DEF, rect='%d,%d,1,1' % c) or {}
                    hp = [x.get('hitPoints') for x in t.get('things') or []]
                    if hp != [full] and dx not in seen['hurt']:
                        seen['hurt'].append(dx)
            seen['polls'] += 1
            live = [p for p in S.call('jawa/list_pawns', faction='hostile').get('pawns') or []
                    if p.get('id') in mine and not p.get('dead') and p.get('x') is not None]
            seen['live'] = len(live)
            seen['last'] = [(p['id'], p['x'], p['z']) for p in live]
            seen['on_span'] = max(seen['on_span'], sum(1 for p in live if O[0] < p['x'] < O[0] + 21
                                                       and abs(p['z'] - O[1]) <= ISL_HALF))
            seen['escaped'] = sorted(p['id'] for p in live if p['x'] <= O[0] or p['x'] >= O[0] + 21)
            seen['lost'] = [dx for dx in ISL_LEAVES if _isl_leaf(S, dx).get('winch') != 'True']
            if (until == 'loss' and seen['lost']) or (until == 'escape' and seen['escaped']):
                break
    finally:
        S.B.stop_on = prior
    return seen


def _islands(S):
    st = _isl_stage(S)
    w0 = _isl_counter(S)
    seen = _isl_watch(S, st, until='loss')
    no_raid = not seen['on_span']
    why = 'no raider of ours stood on the span (last %s); ' % seen['last'] if no_raid else ''
    S.row('ISL_trapped_while_winches_stand', not seen['escaped'],
          why + 'on an island before any winch fell %s, polls %d' % (seen['escaped'], seen['polls']), unmeasured=no_raid)
    w1 = _isl_counter(S)
    jobs = None if w0 is None or w1 is None else w1 - w0
    S.row('ISL_raiders_destroy_a_winch', bool(seen['lost']),
          why + 'leaves whose winch fell %s, WinchJobs +%s, sappers %s' % (seen['lost'], jobs, st['sappers']), unmeasured=no_raid)
    lost, staged = list(seen['lost']), False
    if not lost and not no_raid:
        gone = S.call('jawa/destroy_batch', rects='%d,%d,1,1' % st['winch'][0], categories='Building')
        require(int(gone.get('destroyed') or 0) >= 1, 'the staged winch loss destroyed nothing: %s' % gone)
        lost, staged = [ISL_LEAVES[0]], True
    prior, S.B.stop_on = S.B.stop_on, RAID_STOP_ON
    try:
        S.ticks(10)                                      # the crash lands on the next drive step
    finally:
        S.B.stop_on = prior
    after = [_isl_leaf(S, dx) for dx in lost]
    # A leaf "dropped" only if its decks still stand: the raiders' grenades at the winch used to wreck the hinge anchor and
    # a deck, the span collapsed, and ProofLeaf went on reading "progress 0" over a hole (test pilot 2026-11-21).
    def _stands(l):
        n, _, m = (l.get('standing') or '').partition('/')
        return n.isdigit() and m.isdigit() and int(m) > 0 and n == m
    dropped = [dx for dx, l in zip(lost, after) if l.get('progress') == '0' and _stands(l)]
    wrecked = [dx for dx, l in zip(lost, after) if not _stands(l)]
    S.row('ISL_lost_winch_drops_its_leaf', bool(lost) and dropped == lost,
          (why or ('' if lost else 'no winch was lost; ')) + ('leaf %s lost its decks with its winch; ' % wrecked if wrecked else '')
          + 'staged=%s leaves %s after %s' % (staged, lost, after),
          unmeasured=not lost)
    out = _isl_watch(S, st, until='escape') if dropped else None
    S.row('ISL_raiders_escape', bool(out and out['escaped']),
          ('no leaf came down, so there was no way off; ' if not dropped else '') +
          ('' if not out else 'on an island %s, live %d, polls %d, last %s' % (out['escaped'], out['live'], out['polls'],
                                                                               out['last'])),
          unmeasured=not dropped or not (out and (out['live'] or out['escaped'])))
    S.again()                                            # control: the same span, both winches held at full hit points
    st = _isl_stage(S)
    c0 = _isl_counter(S)
    ctl = _isl_watch(S, st, until=None, hold=True)
    c1 = _isl_counter(S)
    up = [_isl_leaf(S, dx) for dx in ISL_LEAVES]
    raised = all(l.get('target') == 'raised' and l.get('progress', '0') != '0' for l in up)
    leaky = bool(ctl['lost']) or bool(ctl['hurt']) or not ctl['held']
    S.row('ISL_control_unbreakable_winches_stay_trapped', not ctl['escaped'] and raised,
          ('no raider of ours stood on the span; ' if not ctl['on_span'] else '') +
          ('the hold did not hold (lost %s, hurt %s); ' % (ctl['lost'], ctl['hurt']) if leaky else '') +
          'held winches %s, on an island %s, leaves %s, WinchJobs +%s, polls %d' % (
              ctl['held'], ctl['escaped'], [l.get('progress') for l in up],
              None if c0 is None or c1 is None else c1 - c0, ctl['polls']),
          unmeasured=not ctl['on_span'] or leaky)


# sc_islands_walker (owner, 2026-11-23: the cheapest test that decides the bar): the bridges' half of
# island_bridges_trap_and_fail, with one ordered colonist on the span and no raider. That raiders go for a winch and break it
# stays with sc_islands, which is paused.
ISLW_WAIT = 1500


def _islands_walker(S):
    st = _isl_stage(S, raiders=False)
    home = (O[0] - 3, O[1])
    S.call('jawa/order_pawn', pawnId=st['walker'], x=home[0], z=home[1], waitTicks=0, draft=True)
    S.ticks(ISLW_WAIT)
    at, up = _at(S, st['walker']), [_isl_leaf(S, dx) for dx in ISL_LEAVES]
    raised = all(l.get('target') == 'raised' and l.get('progress', '0') != '0' for l in up)
    S.row('ISLW_raised_leaves_hold_him_on_the_span', at is not None and O[0] < at[0] < O[0] + 21, {'at': at, 'leaves': up},
          unmeasured=at is None or not raised)
    gone = S.call('jawa/destroy_batch', rects='%d,%d,1,1' % st['winch'][0], categories='Building')
    require(int(gone.get('destroyed') or 0) >= 1, 'the staged winch loss destroyed nothing: %s' % gone)
    S.ticks(10)                                          # the crash lands on the next drive step
    leaf, other = _isl_leaf(S, ISL_LEAVES[0]), _isl_leaf(S, ISL_LEAVES[1])
    n, _, m = (leaf.get('standing') or '').partition('/')
    down = leaf.get('progress') == '0' and n.isdigit() and n == m and int(m) > 0
    S.row('ISLW_lost_winch_drops_its_leaf_alone', down and other.get('progress', '0') != '0' and leaf.get('winch') != 'True',
          {'lost': leaf, 'other': other})
    S.call('jawa/order_pawn', pawnId=st['walker'], x=home[0], z=home[1], waitTicks=0, draft=True)
    S.ticks(ISLW_WAIT)
    at = _at(S, st['walker'])
    S.row('ISLW_he_walks_off_over_the_dropped_leaf', at is not None and at[0] <= O[0], {'at': at}, unmeasured=at is None or not down)


# sc_drawbridge_shores (bar drawbridge_clean_shores_and_looks, FlowWorks 0.2.0): a timber drawbridge and a steel drawbridge
# in each steel look (Scrapper, Industrial, Modern, Futuristic), laid by the mod's one-drag button (ProofOneDrag, the look
# picked as the chooser picks it) over a dug trench, on a player floor. Each plot is read (ProofArt: the shore layers the
# setting draws, the parts' texture paths) and captured lowered and raised. One colonist per plot is ordered across while
# every leaf is raised (refused: he stays on his bank) and again once every leaf is lowered (the control: he crosses).
# The shore floor is read before the bridges and after the scene (unchanged), the trench stays dry (no liquid made), and
# no new error line reaches the journal. The leaves move by ProofDevSet ...;instant (as sc_islands and
# drawbridge_look_stage): a leaf moves only with a powered or worked winch, and the drive is not this bar.
DS_SET = 'RimMandrake.FlowWorks.Pits.RM_DrawbridgeSettings'
DS_FLOOR = 'SterileTile'          # Core Terrain_Floors.xml: a pale player floor, so a pad or footing drawn on it shows
DS_W, DS_L = 2, 4                 # lanes and leaf length: drawbridge_look_stage CASES (2, 4)
DS_DZ = 5                         # rows between plots: 2 lanes, a frame post beside each, one clear row
DS_DEEP = 8                       # notches (4 m): drawbridge_look_stage DEEP; sc_islands' 4 m channel holds a walker
DS_WAIT = ISLW_WAIT               # ticks for an ordered colonist to cross (sc_islands_walker's wait)
DS_LOOKS = ('Scrapper', 'Industrial', 'Modern', 'Futuristic')   # Machinery.PipeStyles looks (REEL_LOOKS)


def _ds_layout():
    """The pure plot: X the hinge anchors' column, one plot per (material, look), lane 0 at z, lane 1 at z - 1 (an east drag
    steps its lanes to -z: drawbridge_look_stage.grid). Trench x X+1..X+L over every plot and two rows past; the colonists'
    yard west of it, closed by walls at x X-6 and rows zlo-3 / zhi+3 (to the trench's corner)."""
    X, Zb = O[0] + 8, O[1] + 4
    plots = [('timber', None)] + [('steel', L) for L in DS_LOOKS]
    out = []
    for i, (mat, look) in enumerate(plots):
        z = Zb + DS_DZ * i
        out.append({'name': mat if look is None else 'steel_' + look, 'mat': mat, 'look': look, 'z': z,
                    'start': (X, z), 'end': (X + DS_L + 1, z - (DS_W - 1)), 'deck': (X + 1, z),
                    'from': (X - 4, z), 'to': (X + DS_L + 3, z)})
    zlo, zhi = Zb - (DS_W - 1), Zb + DS_DZ * (len(plots) - 1)
    trench = [(X + i, z) for i in range(1, DS_L + 1) for z in range(zlo - 2, zhi + 3)]
    walls = ([(x, zlo - 3) for x in range(X - 6, X + 2)] + [(x, zhi + 3) for x in range(X - 6, X + 2)]
             + [(X - 6, z) for z in range(zlo - 2, zhi + 3)])
    shores = '%d,%d,3,%d;%d,%d,3,%d' % (X - 2, zlo - 2, zhi - zlo + 5, X + DS_L + 1, zlo - 2, zhi - zlo + 5)
    return {'X': X, 'zlo': zlo, 'zhi': zhi, 'plots': out, 'trench': trench, 'walls': walls, 'shores': shores,
            'rect': (X - 8, zlo - 4, DS_L + 16, zhi - zlo + 9)}


def _ds_floor(S, G):
    """The shore floor as get_terrain_batch's replayable ops string; None when the read gave nothing."""
    r = S.call('jawa/get_terrain_batch', rects=G['shores'])
    return r.get('ops') or None


def _ds_set_all(S, G, way):
    """Every leaf raised or lowered at once; a leaf that does not read its new state is a staging fault."""
    for P in G['plots']:
        txt = S.sc(DPROOF, 'ProofDevSet', '%d,%d;%s;instant' % (P['deck'] + (way,)))
        d = kv(txt)
        want = 'raised' if way == 'raise' else 'lowered'
        require(d.get('target') == want and (d.get('progress', '0') != '0') == (way == 'raise'),
                '%s leaf did not go %s: %s' % (P['name'], 'up' if way == 'raise' else 'down', txt))
    S.ticks(2)
    return [kv(S.sc(DPROOF, 'ProofLeaf', '%d,%d' % P['deck'])) for P in G['plots']]


def _ds_cross(S, G, pids):
    for P, pid in zip(G['plots'], pids):
        S.call('jawa/order_pawn', pawnId=pid, x=P['to'][0], z=P['to'][1], waitTicks=0, draft=True)
    S.ticks(DS_WAIT)
    return [_at(S, pid) for pid in pids]


def _drawbridge_shores(S):
    import validation_core as V
    tap = V.LogTap(S.B)
    S.setting('cleanShores', True, DS_SET)                    # the shipped default (Mod Settings > Drawbridges, on)
    G = _ds_layout()
    X, (rx, rz, rw, rh) = G['X'], G['rect']
    S.call('jawa/destroy_batch', rects='%d,%d,%d,%d' % G['rect'], categories='All')
    S.call('jawa/set_terrain_batch', ops='%s:%d,%d,%d,%d' % ((DS_FLOOR,) + G['rect']))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,%d,%d' % G['rect'])
    S.dig(G['trench'], DS_DEEP)
    S.call('jawa/spawn_batch', ops=';'.join('Wall:%d,%d' % q for q in G['walls']), stuff='BlocksGranite')
    floor0, wet0 = _ds_floor(S, G), S.dl(G['trench'])
    require(floor0 and DS_FLOOR in floor0, 'the shore floor was not laid: %s' % floor0)
    for P in G['plots']:
        txt = S.sc(DPROOF, 'ProofOneDrag', '%d,%d;%d,%d;%s' % (P['start'] + P['end'] + (P['mat'],))
                   + (';' + P['look'] if P['look'] else ''))
        d = kv(txt)
        require(d.get('ok') == 'True' and d.get('linked') == '1', '%s was not laid by one drag with its winch: %s' % (P['name'], txt))
        P['drag'] = txt
    S.ticks(2)
    arts = [S.sc(DPROOF, 'ProofArt', '%d,%d' % P['deck']) for P in G['plots']]
    S.shot('lowered', (rx, rz), rw, rh)
    for P in G['plots']:
        S.shot('lowered_' + P['name'].lower(), (X - 3, P['z'] - 3), DS_L + 8, 6)
    pids = [S.pawn('Colonist', P['from'], 'player') for P in G['plots']]
    up = _ds_set_all(S, G, 'raise')
    S.shot('raised', (rx, rz), rw, rh)
    for P in G['plots']:
        S.shot('raised_' + P['name'].lower(), (X - 3, P['z'] - 3), DS_L + 8, 6)
    at_up = _ds_cross(S, G, pids)
    # Give the lowered control a fresh start on the near bank, even if the raised leaf let a pawn across.
    for pid in pids:
        S.call('jawa/pawn_force_incapacitate', pawn=pid, action='vanish')
    control_pids = [S.pawn('Colonist', P['from'], 'player') for P in G['plots']]
    down = _ds_set_all(S, G, 'lower')
    at_down = _ds_cross(S, G, control_pids)
    floor1, wet1 = _ds_floor(S, G), S.dl(G['trench'])

    crossed = [a is not None and a[0] >= X + DS_L + 1 for a in at_down]
    S.row('DS_lowered_lets_pawn_cross', all(crossed),
          {'at': at_down, 'want': 'x >= %d' % (X + DS_L + 1), 'leaves': [l.get('progress') for l in down]},
          unmeasured=None in at_down)
    held = [a is not None and a[0] <= X for a in at_up]
    raised = all(l.get('target') == 'raised' and l.get('progress', '0') != '0' for l in up)
    S.row('DS_raised_refuses_pawn', all(held),
          ('the lowered control did not cross, so a refusal says nothing; ' if not all(crossed) else '')
          + str({'at': at_up, 'want': 'x <= %d' % X, 'leaves': [l.get('progress') for l in up]}),
          unmeasured=None in at_up or not raised or not all(crossed))
    A = [kv(a) for a in arts]
    blind = [P['name'] for P, a, d in zip(G['plots'], arts, A) if not a.startswith('DRAWART tier=') or not d.get('leaf')]
    shore = [(P['name'], {k: d.get(k) for k in ('clean', 'pad', 'footing', 'ink', 'gatePanel')}) for P, d in zip(G['plots'], A)]
    S.row('DS_shores_clean', not blind and all(d.get('clean') == 'True' and all(d.get(k) == 'False' for k in
                                                ('pad', 'footing', 'ink', 'gatePanel')) for d in A),
          {'shore': shore, 'unread': blind}, unmeasured=bool(blind))
    parts = ('leaf', 'winch', 'frame', 'edge', 'moor')
    for P, a, d in zip(G['plots'], arts, A):
        paths = [d.get(k) or '-' for k in parts]
        missing = [p for p in paths if p.startswith('missing:')]
        if P['look'] is None:
            shown = [p for p in paths if any(L in p for L in DS_LOOKS)]
            S.row('DS_timber_draws_one_look', not missing and not shown and d.get('tier') == 'Timber',
                  {'looksShown': shown, 'missing': missing, 'art': a}, unmeasured=P['name'] in blind or d.get('winch') == '-')
        else:
            L = P['look']
            S.row('DS_steel_%s_draws_its_look' % L, not missing and d.get('picked') == L and d.get('look') == L
                  and d.get('tier') == 'Steel' and all(L in p for p in paths),
                  {'notOfLook': [p for p in paths if L not in p], 'missing': missing, 'art': a},
                  unmeasured=P['name'] in blind or d.get('winch') == '-')
    S.row('DS_shore_floor_kept', floor0 == floor1, {'before': floor0, 'after': floor1}, unmeasured=not floor1)
    S.row('DS_no_liquid_made_or_lost', wet0 == wet1 and all(v == 0 for v in wet1),
          {'trenchCells': len(wet1), 'wetBefore': sum(1 for v in wet0 if v), 'wetAfter': sum(1 for v in wet1 if v),
           'want': 'every trench square dry before and after (no source, no fill)'},
          unmeasured=None in wet0 + wet1 or not wet1)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('DS_no_new_error_line', not errs,
          {'errors': [str(e.get('Message', ''))[:160] for e in errs[:5]], 'count': len(errs), 'lostEntries': tap.lost},
          unmeasured=tap.lost > 0)


# 0.2.0 bar canal_film_crops_drink (live decider sc_canal_film_crops). A potato field beside a filled canal and its twin beside a
# dry canal; a day later the film is read cell by cell (RM_SheetProofs.ProofFilmCell: depth, look, paint, cause, drink, plant,
# inspect), the canal's debit against the sheet ledger's canal inflow, and the crops' drink. Then a shallow flood stands in a
# walled pen of the same field, beyond the film's reach: standing water only there, the crops under it drink, then drown at the
# crop-drown delay while the film's crops beside it live (a film never counts toward the crop timer, owner).
FILM_FIELD_ROWS = 5                  # field rows north of the canal: the film's 2 squares (owner 2026-11-04), the 3rd unreached, the pen
FILM_DAY = 60000                     # one in-game day (GenDate.TicksPerDay): the film tops up each pulse, the crops drink a day
FILM_BASE_PULSE_TICKS = 250          # RM_SheetMath.CropDelayBasePulseTicks: the setting's own pulse unit
FILM_DROWN_BASE = 120                # cropDrownPulses at its 250-tick base: the Mod Settings slider floor, half a day
FILM_FLOOD_DL = 2000                 # 10 cm per pen square: past SheetUpDl (3 cm) with a day of soil soak (2 cm), drying and drink
                                     # (0.5 cm each) spent, about twice over (our own margin); "shallow" against a 50 cm cap
FILM_CANAL_FILL_M = 2.0              # the canal's water: its 4-notch (2 m) cut full to the ground (see the staging)
FILM_X = 3                           # the read column: 3 squares in from the canal's west end, 4 clear of the pen wall


def _set_tank(S, arg):
    """'x,z;LiquidDef;units' into the tank at x,z (Store mode) through ProofTank, the one tank writer; units past the
    tank's capacity are clamped to it (the capacity is read from ProofTank's refusal)."""
    cell, liquid, units = arg.split(';')
    txt = S.sc(NSP, 'ProofTank', '%s;Store;%s;%s' % (cell, liquid, units))
    if txt.startswith('REFUSED: bad liquid/units') and '(capacity ' in txt:
        cap = txt.rsplit('(capacity ', 1)[1].rstrip(')')
        txt = S.sc(NSP, 'ProofTank', '%s;Store;%s;%s' % (cell, liquid, cap))
    require(txt.startswith('TANK'), 'tank at %s not set: %s' % (cell, txt))
    return txt


def _film_cell(S, c):
    txt = S.sc(SHEET, 'ProofFilmCell', '%d,%d' % c)
    return txt, kv(txt) if txt.startswith('FILMCELL') else {}


def _film_ledger(S):
    txt = S.sc(SHEET, 'ProofSheetLedger', 'probe')
    d = kv(txt)
    return d, txt


def _canal_film_crops(S):
    """SITE (visit 3, 2026-12-10): the calm-site load re-applies only map controls, and a load turns the storyteller back
    on, so during this scene's two game days the storyteller fired an orbital trader whose stock (vanilla
    ThingSetMaker_TraderStock -> Book.GenerateBook) logged 'Research book had no valid projects' and failed
    FILM_no_new_error_line on 2 of 2 fresh processes on tier flowworks, with every behavioural row PASS. The storyteller is
    held off (helpers.storyteller_off: no new incidents, the queue cleared) for the scene's advance only and restored on
    exit; no bar of this scene is about incidents."""
    import validation_core as V
    H = V._helpers()
    with H.SettingsTransaction(S.B) as tx:
        held = H.storyteller_off(S.B, tx)
        S.r.setdefault('held', []).append({'storyteller_off': held.evidence})
        _canal_film_crops_run(S, V)


def _canal_film_crops_run(S, V):
    tap = V.LogTap(S.B)
    x0, z0 = O
    canal, dry = _line(x0, z0, 12), _line(x0, z0 + 10, 12)
    pen = [(x, z) for x in range(x0 + 8, x0 + 11) for z in (z0 + 4, z0 + 5)]
    walls = ([(x, z) for x in range(x0 + 7, x0 + 12) for z in (z0 + 3, z0 + 6)]
             + [(x, z) for x in (x0 + 7, x0 + 11) for z in (z0 + 4, z0 + 5)])
    rect = (x0 - 1, z0 - 3, 14, 15)
    S.call('jawa/destroy_batch', rects='%d,%d,%d,%d' % rect, categories='All')
    S.call('jawa/set_terrain_batch', ops='%d,%d,%d,%d' % rect, terrainDef='Soil')
    S.call('jawa/set_roof_batch', ops='None:%d,%d,%d,%d' % rect)
    S.setting('canalFilmEnabled', True, SHEET_SET)          # the shipped default (Mod Settings > Canal overflow: canal film)
    S.setting('sheetOverflowEnabled', False, SHEET_SET)     # shipped default: the film is not overflow and needs no overflow
    S.setting('cropsDrownEnabled', True, SHEET_SET)         # shipped default
    S.setting('cropDrownPulses', FILM_DROWN_BASE, SHEET_SET)
    # Filled to the brim (FILM_CANAL_FILL_M): since 5cf5a121c5 (2026-12-12) a canal whose water stands more than one notch
    # (0.5 m) below the ground wets nothing (RM_FilmMath.ReachFor). The scene filled 1.5 m of a 2 m cut, exactly one notch
    # down, so the first pulse's draw put the water past the line, the film stopped and the banks were dry a day later
    # (FILM rows 0 dL, cause None; the ledger's ground take 11,144 dL; ArchBig 2026-12-15). A day's draw is about 930 dL a
    # square, a tenth of a notch: a full canal stays inside the reach, and over half full, all day.
    S.dig(canal + dry, 4); S.fill(canal, FILM_CANAL_FILL_M, WATER)
    S.call('jawa/spawn_batch', ops=';'.join('Wall:%d,%d' % q for q in walls), stuff='BlocksGranite')
    S.call('jawa/set_plants', ops='Plant_Potato:%d,%d,12,%d;Plant_Potato:%d,%d,12,3' % (x0, z0 + 1, FILM_FIELD_ROWS, x0, z0 + 7),
           density=1.0, growth=0.1)
    wet = [(x0 + FILM_X, z0 + d) for d in (1, 2, 3)]        # 1, 2 and 3 squares from the filled canal
    twin = [(x0 + FILM_X, z0 + 10 - d) for d in (1, 2)]     # 1 and 2 squares from the dry canal
    row1 = [(x, z0 + 1) for x in range(x0, x0 + 7)]          # the bank row west of the pen wall
    c0, l0 = S.dl(canal), _film_ledger(S)[0]
    p0 = [_film_cell(S, c)[1].get('plant') for c in wet + twin + pen]
    require(all(v and v > 0 for v in c0) and all(v == 0 for v in S.dl(dry)),
            'canals not staged: filled %s, dry %s' % (c0, S.dl(dry)))
    require(all(p == 'Plant_Potato' for p in p0), 'the field was not planted: %s' % p0)
    require(l0.get('film') == 'True', 'the film switch did not take: %s' % l0)
    import scene_plants as SP
    if SP.on('film_off'):          # planted: the canal film switched off for the day the banks are read (no damp banks)
        S.setting('canalFilmEnabled', False, SHEET_SET)

    S.ticks_fed(FILM_DAY)
    W = [_film_cell(S, c) for c in wet]
    T = [_film_cell(S, c) for c in twin]
    R = [_film_cell(S, c)[1] for c in row1]
    c1, (l1, _) = S.dl(canal), _film_ledger(S)
    S.shot('film', (x0 - 1, z0 - 3), 14, 15)
    blind = not all(d for _, d in W + T) or not all(R) or None in c1 or 'inCanal' not in l1
    S.row('FILM_wets_two_squares_then_none',
          all(int(d.get('dl', 0)) > 0 and d.get('cause') == 'Canal' for _, d in W[:2]) and int(W[2][1].get('dl', 1)) == 0,
          {'by distance 1,2,3': [(d.get('dl'), d.get('cause')) for _, d in W], 'want': 'wet from a canal at 1 and 2, dry at 3'},
          unmeasured=blind)
    S.row('FILM_dry_twin_stays_dry', all(d.get('dl') == '0' and d.get('look') == 'Dry' for _, d in T),
          {'by distance 1,2': [(d.get('dl'), d.get('look')) for _, d in T]}, unmeasured=blind)
    S.row('FILM_reads_damp_not_standing', all(d.get('look') == 'Damp' and d.get('paint') == 'Damp' for d in R)
          and 'Damp ground' in W[0][0],
          {'bank row look/paint': [(d.get('look'), d.get('paint')) for d in R], 'inspect': W[0][0][-120:]}, unmeasured=blind)
    drunk = int(l1.get('drunk', 0)) - int(l0.get('drunk', 0))
    S.row('FILM_crops_drink_the_film', all(int(d.get('drink', 0)) > 0 and d.get('plant') == 'Plant_Potato' for _, d in W[:2])
          and drunk > 0 and 'plants drink' in W[0][0],
          {'drink milli-dL/pulse at 1,2': [d.get('drink') for _, d in W[:2]], 'ledgerDrunkDl': drunk}, unmeasured=blind)
    paid, drop = int(l1.get('inCanal', 0)) - int(l0.get('inCanal', 0)), sum(c0) - sum(c1 or [0])
    S.row('FILM_canal_pays_what_ground_takes', paid > 0 and drop >= paid and l1.get('closes') == 'True',
          {'groundTookDl': paid, 'canalDropDl': drop, 'ledgerCloses': l1.get('closes'),
           'want': 'the canal fell by at least what the ground took; the sheet ledger closes'}, unmeasured=blind)

    S.setting('sheetOverflowEnabled', True, SHEET_SET)      # the flood is overflow: on for this half only
    before = [_film_cell(S, c)[1] for c in pen]
    spills = [kv(S.sc(SHEET, 'ProofSheetSpill', '%d,%d;%d;Flood' % (c + (FILM_FLOOD_DL,)))) for c in pen]
    S.ticks(500)                                            # two pulses at the 250-tick default: the flood settles in the pen
    F = [_film_cell(S, c)[1] for c in pen]
    bank = _film_cell(S, row1[FILM_X])[1]
    flooded = all(int(s.get('accepted', 0)) > 0 for s in spills)
    S.row('FILM_damp_before_standing', all(d.get('look') == 'Dry' for d in before)
          and all(d.get('look') == 'Standing' for d in F) and bank.get('look') == 'Damp',
          {'penBefore': [d.get('look') for d in before], 'penAfter': [(d.get('dl'), d.get('look')) for d in F],
           'bankBeside': bank.get('look'), 'spilled': [s.get('accepted') for s in spills]}, unmeasured=not flooded)
    S.row('FILM_plants_drink_standing_water', all(int(d.get('drink', 0)) > 0 for d in F if d.get('plant') == 'Plant_Potato')
          and any(d.get('plant') == 'Plant_Potato' for d in F),
          {'penDrink': [(d.get('plant'), d.get('drink')) for d in F]}, unmeasured=not flooded)
    S.shot('flood', (x0 - 1, z0 - 3), 14, 15)

    S.ticks_fed(2 * FILM_DROWN_BASE * FILM_BASE_PULSE_TICKS)  # twice the half-day delay (our own margin)
    G = [_film_cell(S, c)[1] for c in pen]
    Wd = [_film_cell(S, c)[1] for c in wet[:2]]
    c2, (l2, _) = S.dl(canal), _film_ledger(S)
    stood = all(d.get('look') == 'Standing' or d.get('plant') != 'Plant_Potato' for d in G)
    S.row('FILM_flooded_crop_drowns', all(d.get('plant') != 'Plant_Potato' for d in G),
          {'penPlants': [(d.get('plant'), d.get('look')) for d in G]}, unmeasured=not flooded or not stood)
    S.row('FILM_film_crop_lives', all(d.get('plant') == 'Plant_Potato' and d.get('look') == 'Damp' for d in Wd),
          {'filmCrops': [(d.get('plant'), d.get('look')) for d in Wd]}, unmeasured=not all(Wd))
    paid2, drop2 = int(l2.get('inCanal', 0)) - int(l0.get('inCanal', 0)), sum(c0) - sum(c2 or [0])
    S.row('FILM_no_liquid_made', l2.get('closes') == 'True' and drop2 >= paid2,
          {'ledger': l2, 'canalDropDl': drop2, 'groundTookDl': paid2}, unmeasured=None in (c2 or [None]))
    S.shot('drowned', (x0 - 1, z0 - 3), 14, 15)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('FILM_no_new_error_line', not errs,
          {'errors': [str(e.get('Message', ''))[:160] for e in errs[:5]], 'count': len(errs), 'lostEntries': tap.lost},
          unmeasured=tap.lost > 0)


# 0.2.0 bar bigger_pump_serves_more (live decider sc_pump_station_gain; owner ruling OWNER:1796105717630665211 "Agreed, no
# hydraulics pressure": the gain is a rate shared among the ends plus a lift depth). Three rigs, each with the SAME set of
# outlets: two hose reels coupled to the pump's ports whose free ends are Outflow ends pouring into dug catches, and a
# sprinkler head on a pipe run to a full tank.  R: a small pump (RM_LiquidPump) on a shallow pool.  L: a small pump on a
# deep pool.  S: the repaired pumping station (RM_PumpingStation_Repaired, the bar's "Refurbished pumping station", 3x2)
# on the same deep pool.  Two pumpless control pools (one shallow, one deep) measure what the map takes from standing
# water meanwhile.  Every pump cycle (one window) reads each rig's catches, pool, tank, pump and head.  Rows:
#   PSG_station_keeps_every_end_fed      PASS: S, in every window after the warm-up, raised both catches and its pool fell.
#   PSG_small_pump_cannot_keep_them      PASS: R raised both catches in no window, while it did feed an end (an R that fed
#                                        nothing is UNMEASURED: a dead pump also "cannot keep them").
#   PSG_station_draws_deep               PASS: S's deep pool fell by more than one level past the deep control's fall.
#   PSG_small_pump_refuses_deep          PASS: L read powered and draw mode, moved nothing, raised no catch, its pool fell no
#                                        more than the deep control's plus one level, and its inspect names the lift
#                                        (RMFlow_PumpTooDeep, read from the shipped Keys file).
#   PSG_due_sprinkler_sprays_under_load  PASS: every R pulse whose need was known before it (the head's lastNeed > 0) sprayed
#                                        whole (Spraying, lastUnits == lastNeed) in a window where R's ends were also fed;
#                                        fewer than two such pulses is UNMEASURED.
#   PSG_no_liquid_made                   PASS: per rig, what its catches, tank, head and two hoses gained (each hose's
#                                        heldUnits read at the start and the end) is no more than its pool's fall, the
#                                        rest is within ambient loss (the controls' worst per-square fall times the rig's
#                                        pool and catch squares), and its net's lostUnits did not grow.
#   PSG_no_new_error_line                PASS: no error or exception line since the scene began (UNMEASURED if the tap lost
#                                        entries).
# Every coordinate stays under 150 for a quicktest map (O = (60, 60): x <= 103, z <= 133).
PSG_LEVEL_DL = 10000          # RM_PumpMath.TankUnitsPerLevel: one notch-volume, the smallest whole move of a pump
PSG_CYCLE = 250               # RM_PumpMath.CycleTicks: one pump cycle = one reading window
PSG_PULSE = 2500              # RM_SprinklerKernel.PulseTicks
PSG_NOTCH_M = 0.5             # one dig notch in metres (flowworks_excavation_rect waterM = dl x 0.5 / 10000)
PSG_SMALL_LIFT_M = 8.0        # RM_PumpRate.SmallPumpLiftMetres (model/pipes_at_pits/pumps.py BASIC pump)
PSG_STATION_LIFT_M = 20.0     # RM_PumpingStation.xml liftMetres (the deepest machine dig)
PSG_SHALLOW_LEVELS, PSG_SHALLOW_WATER_M = 4, 2.0   # a brim-full 2 m pool: its surface at the brim, within any pump's lift
PSG_DEEP_LEVELS = 40          # RM_DigDepthMath.MaxDigCeiling = DefaultMachineDigDepth (maxMachineDigDepth): 20 m
PSG_DEEP_WATER_M = 8.0        # surface 20 - 8 = 12 m below the brim: past the small pump's 8 m, within the station's 20 m
PSG_CATCH_LEVELS = 8          # a 3x3 catch 8 notches deep holds 9 x 8 x 10000 dL > PSG_WINDOWS x one level an end a cycle
PSG_WARM = 4                  # windows before any is judged: each hose fills first (hoseHoldsLiquid) and the rotation starts
PSG_PULSES = 3                # head pulses the judged run spans
PSG_WINDOWS = PSG_WARM + PSG_PULSES * PSG_PULSE // PSG_CYCLE + 1     # 35 windows = 8750 ticks
PSG_END_RUN = 13              # reel corner to free end: 10 squares of straight run past the 2-wide reel > V.REEL_LEAD_ROOM 6
PSG_POWER_BOUND = 400         # ticks to read powered beside a charged battery (_hose_plot's bound)


def _psg_too_deep_text():
    """The shipped English text of RMFlow_PumpTooDeep, read from the Keys file the DLL ships with (never retyped)."""
    import xml.etree.ElementTree as ET
    keys = Path(__file__).resolve().parents[1] / 'Languages' / 'English' / 'Keyed' / 'FlowWorks_Keys.xml'
    node = ET.parse(str(keys)).getroot().find('RMFlow_PumpTooDeep')
    return (node.text or '').strip() if node is not None else ''


def _pump_station_gain(S):
    import validation_core as V
    tap = V.LogTap(S.B)
    ox, oz = O
    for name, value in (('pumpRateEnabled', True), ('liquidPumpEnabled', True), ('machineDigEnabled', True),
                        ('maxMachineDigDepth', PSG_DEEP_LEVELS)):
        S.setting(name, value)
    S.setting('enabled', True, typ=REEL_HS)
    S.setting('freeEndRolesEnabled', True, typ=REEL_HS)
    S.setting('sprinklersEnabled', True, typ='RimMandrake.FlowWorks.Sprinklers.RM_SprinklerSettings')
    engine = S.B.call('jawa/mod_settings_field', typeName=SETTINGS, field='depthEngineEnabled', action='get').get('value')
    require(str(engine).lower() == 'true', 'the depth engine is off (it snaps at load): %s' % engine)
    S.call('jawa/destroy_batch', rects='%d,%d,46,74' % (ox - 2, oz), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,46,74' % (ox - 2, oz))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,46,74' % (ox - 2, oz))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)    # no rain into the pools; the reload drops the lock

    def box(x0, z0, w, h):
        return [(x, z) for x in range(x0, x0 + w) for z in range(z0, z0 + h)]

    def rig(key, ax, az, pump_def, hw, top, deep):
        """One rig at pump Position (ax, az): hw = half width past Position, top = the footprint's top row past az."""
        R = {'key': key, 'pump': (ax, az), 'def': pump_def, 'deep': deep, 'pool': box(ax - 1, az - 4, 3, 4)}
        R['reelN'], R['endN'] = (ax - 1, az + top + 1), (ax - 1, az + top + PSG_END_RUN)
        R['reelE'], R['endE'] = (ax + hw + 1, az), (ax + hw + PSG_END_RUN, az)
        R['catchN'] = box(R['endN'][0] - 1, R['endN'][1] + 1, 3, 3)    # beyond each free end: the outlet pours into a D8
        R['catchE'] = box(R['endE'][0] + 1, R['endE'][1] - 1, 3, 3)    # neighbour that is a channel (pump_outflow_live)
        R['tank'], R['head'], R['battery'] = (ax - hw - 9, az), (ax - hw - 6, az), (ax + hw + 3, az - 3)
        R['pipes'] = [(ax + hw - k, az) for k in range(0, 2 * hw + 8)]  # under the pump (garden precedent) to the tank
        levels, water = (PSG_DEEP_LEVELS, PSG_DEEP_WATER_M) if deep else (PSG_SHALLOW_LEVELS, PSG_SHALLOW_WATER_M)
        S.dig(R['pool'], levels)
        S.dig(R['pool'], 0, water_m=water)
        S.dig(R['catchN'] + R['catchE'], PSG_CATCH_LEVELS)
        return R

    rigs = [rig('R', ox + 12, oz + 6, 'RM_LiquidPump', 0, 0, False), rig('L', ox + 12, oz + 30, 'RM_LiquidPump', 0, 0, True),
            rig('S', ox + 12, oz + 54, 'RM_PumpingStation_Repaired', 1, 1, True)]
    ctrl = {'shallow': box(ox + 32, oz + 2, 3, 4), 'deep': box(ox + 37, oz + 2, 3, 4)}
    S.dig(ctrl['shallow'], PSG_SHALLOW_LEVELS)
    S.dig(ctrl['shallow'], 0, water_m=PSG_SHALLOW_WATER_M)
    S.dig(ctrl['deep'], PSG_DEEP_LEVELS)
    S.dig(ctrl['deep'], 0, water_m=PSG_DEEP_WATER_M)

    def build(ops):
        b = S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
        require(int(b.get('survived') or 0) >= len(ops), 'build_batch built less than asked: %s' % str(b)[:300])

    build(['RM_UniversalPipe:%d,%d' % c for R in rigs for c in R['pipes']] + ['RM_LiquidTank:%d,%d' % R['tank'] for R in rigs])
    build([op for R in rigs for op in ('%s:%d,%d' % ((R['def'],) + R['pump']), 'RM_SprinklerHead:%d,%d' % R['head'],
                                        V.reel_toward(R['reelN'], R['endN']), V.reel_toward(R['reelE'], R['endE']),
                                        'Battery:%d,%d,0' % R['battery'])])
    S.ticks(2)

    def thing(defn, at):
        th = S.call('jawa/list_things', defName=defn, rect='%d,%d,1,1' % at, limit=2).get('things') or []
        return th[0].get('id') if th else None

    for R in rigs:
        bat = thing('Battery', R['battery'])
        require(bat is not None, 'no Battery at %s to charge' % (R['battery'],))
        got = S.call('jawa/battery_set', thing=bat, mode='setPct', value=1.0)
        require((got.get('storedEnergyPctAfter') or 0) >= 0.99, 'battery at %s not charged: %s' % (R['battery'], str(got)[:160]))
        cap = S.hp('tank:%d,%d' % R['tank']).get('capacity')
        require(cap, 'no tank capacity at %s' % (R['tank'],))
        txt = S.sc(NSP, 'ProofTank', '%d,%d;Store;%s;%d' % (R['tank'] + (FRESH, int(cap))))
        require(txt.startswith('TANK') and _num(txt, 'units') == int(cap), 'tank at %s not filled: %s' % (R['tank'], txt))
        mode = S.sc(NSP, 'ProofPump', '%d,%d;draw' % R['pump'])
        require(mode.startswith('PUMP') and 'pour=False' in mode, 'pump at %s not in draw mode: %s' % (R['pump'], mode))
    for R in rigs:
        powered = _poll_ticks(S, lambda R=R: S.hp('pump:%d,%d' % R['pump']).get('powered'), PSG_POWER_BOUND)
        require(powered is not None, '%s pump never read powered beside a charged battery' % R['key'])
        for side in 'NE':
            lay = S.hp('lay:%d,%d,%d,%d' % (R['reel' + side] + R['end' + side]))   # the reel's footprint corner (_hose_plot)
            require(lay.get('success') and lay.get('layOk'), '%s: hose %s would not lay: %s' % (R['key'], side, lay))
            role = S.sc('RimMandrake.FlowWorks.Machinery.RM_LineProofs', 'ProofHoseRole', '%d,%d;Outflow' % R['reel' + side])
            require(role == 'ROLE role=Outflow', '%s: hose %s not Outflow: %s' % (R['key'], side, role))

    # valid opportunity: the pools stand where the lift test needs them (dEff notches deep, waterM of water)
    def surface_below_brim(cells):
        rows = S.cells(cells)
        return max((q.get('dEff') or 0) * PSG_NOTCH_M - (q.get('waterM') or 0) for q in rows) if rows else None

    for R in rigs:
        below = surface_below_brim(R['pool'])
        R['belowBrimM'] = below
        if R['deep']:
            require(below is not None and PSG_SMALL_LIFT_M < below <= PSG_STATION_LIFT_M,
                    '%s pool surface %s m below the brim, not in (%g, %g]' % (R['key'], below, PSG_SMALL_LIFT_M, PSG_STATION_LIFT_M))
        else:
            require(below is not None and below <= PSG_SMALL_LIFT_M, '%s pool surface %s m below the brim' % (R['key'], below))
        # the rig's two hoses, by id: what they HOLD is read (CompHoseReel.heldUnits) at the start and the end and counted
        # with the gains. Visit 1 2026-12-07 on ArchBig: the ledger counted a path-length estimate (~500 dL a hose), but
        # a pump level whose hoses are not yet full goes INTO them whole (RM_LiquidNet.FillRoutes: "a hose may hold up to
        # one level over its capacity"), so each hose took 10,000 dL in the first windows and R and S read ~10,000 dL
        # "lost past bound" that the hoses held.
        R['hoses'] = [h.get('id') for h in S.hp('census').get('hoses') or []
                      if any(V.reel_at(h.get('reel'), R['reel' + side]) for side in 'NE')]
        R['ids'] = {'pump': thing(R['def'], R['pump'])}
    S.shot('staged', (ox - 2, oz), 46, 74)

    def read(R):
        want = R['pool'] + R['catchN'] + R['catchE']
        rows = S.cells(want) or []
        m = {(q.get('x'), q.get('z')): q.get('dl') for q in rows}
        dl = lambda cells: sum(int(m.get(c) or 0) for c in cells)   # noqa: E731
        pump, head = S.hp('pump:%d,%d' % R['pump']), S.hp('sprinkler:%d,%d' % R['head'])
        net = S.hp('net:%d,%d' % R['pump'])
        return {'blind': len(m) < len(want), 'pool': dl(R['pool']), 'N': dl(R['catchN']), 'E': dl(R['catchE']), 'tank': _tank_units(S, R['tank']),
                'powered': pump.get('powered'), 'pour': pump.get('pourMode'), 'moved': pump.get('moved'),
                'state': head.get('state'), 'lastUnits': head.get('lastUnits'), 'lastNeed': head.get('lastNeed'),
                'total': head.get('totalUnits'), 'next': head.get('nextPulseTick'), 'lost': net.get('lostUnits'),
                'spilled': net.get('spilledUnits')}

    def ctrl_dl():
        return {k: sum(int(q.get('dl') or 0) for q in S.cells(c)) for k, c in ctrl.items()}

    def held(R):
        got = [_one_held(S, hid) for hid in R['hoses']]
        return None if len(got) != 2 or None in got else sum(got)

    c0 = ctrl_dl()
    held0 = {R['key']: held(R) for R in rigs}
    series = {R['key']: [read(R)] for R in rigs}
    import scene_plants as SP
    for w in range(PSG_WINDOWS):
        S.ticks(PSG_CYCLE)
        if w == PSG_WINDOWS // 2 and SP.on('psg_catch_drained'):     # planted: R's north catch emptied (liquid lost)
            S.dig(rigs[0]['catchN'], 0, water_m=0)
        for R in rigs:
            series[R['key']].append(read(R))
    c1 = ctrl_dl()
    held1 = {R['key']: held(R) for R in rigs}
    S.r['psg'] = {'series': series, 'controls': [c0, c1], 'belowBrimM': {R['key']: R['belowBrimM'] for R in rigs}}
    for R in rigs:
        S.shot('end_' + R['key'], (R['pump'][0] - 12, R['pump'][1] - 5), 32, 24)

    def fed(a, b):
        """Which ends a window fed (its catch rose), its pool's fall."""
        return [s for s in 'NE' if b[s] > a[s]], a['pool'] - b['pool']

    def windows(key):
        sr = series[key]
        return [(i, fed(sr[i - 1], sr[i])) for i in range(1, len(sr))]

    blind = [k for k, sr in series.items() if any(r['blind'] for r in sr)]   # a square the cell read did not return
    judged = lambda key: [x for x in windows(key) if x[0] > PSG_WARM]   # noqa: E731
    sS, sR, sL = series['S'], series['R'], series['L']

    # 1) the station keeps every end fed
    miss = [(i, f, d) for i, (f, d) in judged('S') if len(f) < 2 or d <= 0]
    unpow = [i for i, r in enumerate(sS) if not r['powered'] or r['pour']]
    S.row('PSG_station_keeps_every_end_fed', not miss and not unpow,
          {'windowsMissingAnEnd': miss[:6], 'missCount': len(miss), 'judged': len(judged('S')), 'limit': 0,
           'unpoweredOrPour': unpow[:6]}, unmeasured=bool(blind))

    # 2) the small pump cannot keep them
    most = max((len(f) for i, (f, d) in judged('R')), default=0)
    fed_any = sum(1 for i, (f, d) in judged('R') if f)
    S.row('PSG_small_pump_cannot_keep_them', most < 2 and fed_any > 0,
          {'mostEndsFedInAWindow': most, 'limit': '< 2', 'windowsFeedingAnEnd': fed_any, 'judged': len(judged('R')),
           'perWindow': [len(f) for i, (f, d) in judged('R')][:40], 'stationPerWindow': [len(f) for i, (f, d) in judged('S')][:40]},
          unmeasured=fed_any == 0 or bool(blind))

    # 3) the station draws from the deep pool
    ctrl_deep = c0['deep'] - c1['deep']
    drop_S = sS[0]['pool'] - sS[-1]['pool']
    S.row('PSG_station_draws_deep', drop_S - ctrl_deep > PSG_LEVEL_DL,
          {'stationPoolFallDl': drop_S, 'deepControlFallDl': ctrl_deep, 'limit': '> control + %d' % PSG_LEVEL_DL,
           'belowBrimM': rigs[2]['belowBrimM'], 'windows': len(sS) - 1}, unmeasured=bool(blind))

    # 4) the small pump refuses the deep pool
    drop_L = sL[0]['pool'] - sL[-1]['pool']
    rose_L = [i for i, (f, d) in windows('L') if f]
    inspect = None
    if rigs[1]['ids']['pump'] is not None:
        for t in S.call('jawa/inspect_string', thingIds=rigs[1]['ids']['pump']).get('things') or []:
            inspect = ' | '.join(t.get('inspect') or [])
    want = _psg_too_deep_text()
    L_powered = all(r['powered'] and not r['pour'] for r in sL)
    S.row('PSG_small_pump_refuses_deep', L_powered and sL[-1]['moved'] == sL[0]['moved'] and not rose_L
          and drop_L <= ctrl_deep + PSG_LEVEL_DL and bool(want) and want in (inspect or ''),
          {'moved': [sL[0]['moved'], sL[-1]['moved']], 'catchRoseInWindows': rose_L[:6], 'poolFallDl': drop_L,
           'limit': '<= control %d + %d' % (ctrl_deep, PSG_LEVEL_DL), 'belowBrimM': rigs[1]['belowBrimM'],
           'inspectHasLift': bool(want) and want in (inspect or ''), 'inspect': (inspect or '')[:120], 'windows': len(sL) - 1},
          unmeasured=not L_powered or inspect is None or not want or bool(blind))

    # 5) a due sprinkler sprays under load (R: the small pump's whole rate is wanted by its ends every cycle)
    pulses = []
    for i in range(1, len(sR)):
        a, b = sR[i - 1], sR[i]
        if a['next'] != b['next'] and (a['lastNeed'] or 0) > 0:
            f, d = fed(a, b)
            pulses.append({'w': i, 'state': b['state'], 'units': b['lastUnits'], 'need': b['lastNeed'], 'endsFed': len(f)})
    bad = [p for p in pulses if not (p['state'] == 'Spraying' and (p['need'] or 0) > 0 and p['units'] == p['need'] and p['endsFed'] >= 1)]
    S.row('PSG_due_sprinkler_sprays_under_load', len(pulses) >= 2 and not bad,
          {'pulsesJudged': len(pulses), 'failed': bad[:4], 'limit': 'Spraying, units == need, an end fed', 'pulses': pulses[:4]},
          unmeasured=len(pulses) < 2 or bool(blind))

    # 6) no liquid made or lost outside the claim
    per_sq = max((c0[k] - c1[k]) / float(len(ctrl[k])) for k in ctrl)
    ledger, worst_made, worst_lost = {}, None, None
    ok = True
    for R in rigs:
        sr = series[R['key']]
        a, b = sr[0], sr[-1]
        h0, h1 = held0[R['key']], held1[R['key']]
        if None in (a['tank'], b['tank'], a['total'], b['total'], a['lost'], b['lost'], h0, h1):
            ok = None
            continue
        gains = (b['N'] - a['N']) + (b['E'] - a['E']) + (b['tank'] - a['tank']) + (b['total'] - a['total']) + (h1 - h0)
        drop = a['pool'] - b['pool']
        bound = max(per_sq, 0) * (len(R['pool']) + len(R['catchN']) + len(R['catchE']))
        made, lost = gains - drop, drop - gains
        ledger[R['key']] = {'gains': gains, 'poolFall': drop, 'lostDl': lost, 'bound': int(bound), 'netLost': [a['lost'], b['lost']],
                            'hosesHeld': [h0, h1]}
        worst_made = made if worst_made is None else max(worst_made, made)
        worst_lost = lost - bound if worst_lost is None else max(worst_lost, lost - bound)
        if ok and (made > 0 or lost > bound or b['lost'] != a['lost']):
            ok = False
    S.row('PSG_no_liquid_made', bool(ok),
          {'worstMadeDl': worst_made, 'worstLostPastBoundDl': worst_lost, 'limit': '<= 0 both', 'rigs': ledger,
           'controlPerSquareFallDl': per_sq, 'blindRigs': blind}, unmeasured=ok is None or bool(blind))
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('PSG_no_new_error_line', not errs,
          {'errors': [str(e.get('Message', ''))[:160] for e in errs[:5]], 'count': len(errs), 'lostEntries': tap.lost},
          unmeasured=tap.lost > 0)


# 0.2.0 bars pipe_follows_pit_floor_and_wall + buried_pipe_shows_and_exposes (live decider sc_pipe_down_pit_wall):
# two parallel pumped-tank runs across a test plot (all coords < 150 for quicktest):
#   Run A (surface): pool -> pump + full tankA1 -> 9 RM_UniversalPipe across a pit -> empty Fill tankA2.
#     Stage a 1 m pit across the run, then deepen a square under the laid pipe to 2 m: the net stays one and tankA2 gains.
#   Run B (buried):  pool -> pump + full tankB1 -> 3 RM_UniversalPipe + 3 RM_BuriedPipe + 3 RM_UniversalPipe -> empty Fill tankB2.
#     Buried squares start at dug 0 (hidden, seen=False). Dig a 1.5 m cut past the middle buried square: it stays present
#     and connected (does not break), flips to seen=True while its un-dug buried neighbour stays seen=False, and tankB2 gains.
# Capture at play zoom over both runs. Forbidden: liquid made or lost outside the claim; a new error line in Player.log.
PWP_MACH_SET = 'RimMandrake.FlowWorks.Machinery.RM_MachinerySettings'
PWP_LINE_PROOF = 'RimMandrake.FlowWorks.Machinery.RM_LineProofs'
PWP_BURIED_PROOF = 'RimMandrake.FlowWorks.Machinery.RM_BuriedPipe'
PWP_POOL_LEVELS, PWP_POOL_WATER_M = 4, 2.0      # brim-full 2 m pool (within small pump 8 m lift, 360,000 dL in 3x3)
PWP_WAIT_TICKS = 2 * PSG_CYCLE + 50             # two pump cycles + margin for transfer to land in the far tank


def _pipe_down_pit_wall(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.setting('buriedPipeEnabled', True, PWP_MACH_SET)
    S.setting('lineCrossingRulesEnabled', True, PWP_MACH_SET)
    S.call('jawa/destroy_batch', rects='%d,%d,30,24' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,30,24' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,30,24' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    def box(x0, z0, w, h):
        return [(x, z) for x in range(x0, x0 + w) for z in range(z0, z0 + h)]

    def make_run(key, z, buried_xs):
        R = {'key': key, 'z': z, 'battery': (ox + 1, z), 'pump': (ox + 2, z),
             'tank1': (ox + 3, z), 'tank2': (ox + 14, z),
             'pool': box(ox + 1, z - 3, 3, 3),
             'pipes': [(ox + 5 + i, z) for i in range(9)],
             'buried': [(x, z) for x in buried_xs]}
        S.dig(R['pool'], PWP_POOL_LEVELS)
        S.dig(R['pool'], 0, water_m=PWP_POOL_WATER_M)
        return R

    runA = make_run('A', oz + 4, ())
    runB = make_run('B', oz + 12, (ox + 8, ox + 9, ox + 10))
    runs = (runA, runB)
    pitA = [(ox + 8 + i, runA['z'] + dz) for i in range(3) for dz in (-1, 0, 1)]
    cutA = (ox + 9, runA['z'])
    cutB = (ox + 9, runB['z'])
    cutB_strip = [(ox + 9, runB['z'] + dz) for dz in (-1, 0, 1)]
    hiddenB = (ox + 8, runB['z'])

    def build(ops):
        b = S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
        require(int(b.get('survived') or 0) >= len(ops), 'build_batch built less than asked: %s' % str(b)[:300])

    pipe_ops = []
    for R in runs:
        bset = set(R['buried'])
        for c in R['pipes']:
            pipe_ops.append(('%s:%d,%d' % ('RM_BuriedPipe' if c in bset else 'RM_UniversalPipe', c[0], c[1])))
        pipe_ops.extend(['RM_LiquidTank:%d,%d' % R['tank1'], 'RM_LiquidTank:%d,%d' % R['tank2']])
    build(pipe_ops)
    build([op for R in runs for op in ('RM_LiquidPump:%d,%d' % R['pump'], 'Battery:%d,%d,0' % R['battery'])])
    S.ticks(2)

    def thing(defn, at):
        th = S.call('jawa/list_things', defName=defn, rect='%d,%d,1,2' % at, limit=2).get('things') or []
        return th[0].get('id') if th else None

    for R in runs:
        bat = thing('Battery', R['battery'])
        require(bat is not None, 'no Battery at %s' % (R['battery'],))
        got = S.call('jawa/battery_set', thing=bat, mode='setPct', value=1.0)
        require((got.get('storedEnergyPctAfter') or 0) >= 0.99, 'battery at %s not charged: %s' % (R['battery'], str(got)[:160]))
        cap = S.hp('tank:%d,%d' % R['tank1']).get('capacity')
        require(cap, 'no tank capacity at %s' % (R['tank1'],))
        t1 = S.sc(NSP, 'ProofTank', '%d,%d;Store;%s;%d' % (R['tank1'] + (FRESH, int(cap))))
        require(t1.startswith('TANK') and _num(t1, 'units') == int(cap), 'tank1 at %s not filled: %s' % (R['tank1'], t1))
        t2 = S.sc(NSP, 'ProofTank', '%d,%d;Fill;%s;0' % (R['tank2'] + (FRESH,)))
        require(t2.startswith('TANK') and _num(t2, 'units') == 0, 'tank2 at %s not emptied: %s' % (R['tank2'], t2))
        mode = S.sc(NSP, 'ProofPump', '%d,%d;draw' % R['pump'])
        require(mode.startswith('PUMP') and 'pour=False' in mode, 'pump at %s not in draw mode: %s' % (R['pump'], mode))
        powered = _poll_ticks(S, lambda R=R: S.hp('pump:%d,%d' % R['pump']).get('powered'), PSG_POWER_BOUND)
        require(powered is not None, '%s pump never read powered beside a charged battery' % R['key'])

    def net_same(R):
        txt = S.sc(PWP_LINE_PROOF, 'ProofNet', '%d,%d;%d,%d' % (R['tank1'] + R['tank2']))
        d = kv(txt) if isinstance(txt, str) and txt.startswith('NET') else {}
        return d.get('same'), txt

    def buried_read(c):
        txt = S.sc(PWP_BURIED_PROOF, 'ProofBuried', '%d,%d' % c)
        return (kv(txt) if isinstance(txt, str) and txt.startswith('BURIED') else {}), txt

    def pool_dl(R):
        rows = S.cells(R['pool']) or []
        if len(rows) < len(R['pool']) or any(q.get('dl') is None for q in rows):
            return None
        return sum(int(q['dl']) for q in rows)

    def net_lost(R):
        return S.hp('net:%d,%d' % R['pump']).get('lostUnits')

    # Valid opportunity: both runs start connected; buried pipe starts present and hidden (dug 0, seen False).
    for R in runs:
        same, txt = net_same(R)
        require(same == 'True', '%s net not connected at start: %s' % (R['key'], txt))
    b0, b0_txt = buried_read(cutB)
    require(b0.get('present') == 'True' and b0.get('dug') == '0' and b0.get('seen') == 'False',
            'buried pipe at %s did not start hidden: %s' % (cutB, b0_txt))

    # Baseline readings before cuts
    snap0 = {R['key']: {'pool': pool_dl(R), 'tank1': _tank_units(S, R['tank1']), 'tank2': _tank_units(S, R['tank2']),
                        'lost': net_lost(R)} for R in runs}

    # Cut 1 (surface run): dig a 1 m pit across Run A, then deepen the centre square under the laid pipe to 2 m.
    S.dig(pitA, 2)
    S.dig([cutA], 2)
    S.ticks(2)
    sameA, sameA_txt = net_same(runA)
    tA_before = _tank_units(S, runA['tank2'])
    S.ticks(PWP_WAIT_TICKS)
    tA_after = _tank_units(S, runA['tank2'])
    blindA = sameA is None or tA_before is None or tA_after is None
    S.row('PWP_surface_pipe_carries_after_cut',
          not blindA and sameA == 'True' and tA_after > tA_before,
          {'same': sameA, 'net': sameA_txt, 'tank2Before': tA_before, 'tank2After': tA_after,
           'gain': None if blindA else tA_after - tA_before, 'limit': 'same=True and gain > 0'},
          unmeasured=blindA)

    # Cut 2 (buried run): dig a 1.5 m cut (3 notches > B=2) past the middle buried pipe; neighbour stays at dug 0.
    S.dig(cutB_strip, 3)
    S.ticks(2)
    b_cut, b_cut_txt = buried_read(cutB)
    b_hid, b_hid_txt = buried_read(hiddenB)
    sameB, sameB_txt = net_same(runB)
    tB_before = _tank_units(S, runB['tank2'])
    S.ticks(PWP_WAIT_TICKS)
    tB_after = _tank_units(S, runB['tank2'])
    blindB = (not b_cut or not b_hid or sameB is None or tB_before is None or tB_after is None)
    exposed_ok = (b_cut.get('present') == 'True' and int(b_cut.get('dug') or -1) >= 2 and b_cut.get('seen') == 'True')
    neighbour_hidden = (b_hid.get('present') == 'True' and b_hid.get('dug') == '0' and b_hid.get('seen') == 'False')
    S.row('PWP_buried_pipe_exposes_and_carries',
          not blindB and exposed_ok and neighbour_hidden and sameB == 'True' and tB_after > tB_before,
          {'cut': b_cut_txt, 'neighbour': b_hid_txt, 'same': sameB, 'net': sameB_txt,
           'tank2Before': tB_before, 'tank2After': tB_after,
           'gain': None if (tB_before is None or tB_after is None) else tB_after - tB_before,
           'limit': 'cut present+dug>=2+seen=True, neighbour seen=False, same=True, gain > 0'},
          unmeasured=blindB)

    S.shot('pit_wall_and_exposed_buried', (ox, oz), 18, 16)

    # Forbidden effects: no liquid made or lost in the net; no new error line in Player.log.
    ledger, ok, blind_cons = {}, True, False
    for R in runs:
        s0 = snap0[R['key']]
        p1, t1_1, t2_1, l1 = pool_dl(R), _tank_units(S, R['tank1']), _tank_units(S, R['tank2']), net_lost(R)
        if None in (s0['pool'], s0['tank1'], s0['tank2'], s0['lost'], p1, t1_1, t2_1, l1):
            blind_cons = True
            continue
        tank_gain = (t1_1 - s0['tank1']) + (t2_1 - s0['tank2'])
        pool_drop = s0['pool'] - p1
        made = tank_gain - pool_drop
        ledger[R['key']] = {'tankGain': tank_gain, 'poolDrop': pool_drop, 'made': made, 'netLost': [s0['lost'], l1]}
        if made > 0 or l1 != s0['lost']:
            ok = False
    S.row('PWP_no_liquid_made', not blind_cons and ok,
          {'runs': ledger, 'limit': 'made <= 0 and netLost unchanged'}, unmeasured=blind_cons)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('PWP_no_new_error_line', not errs,
          {'errors': [str(e.get('Message', ''))[:160] for e in errs[:5]], 'count': len(errs), 'lostEntries': tap.lost},
          unmeasured=tap.lost > 0)


# 0.2.0 bar dig_fill_repair_in_one_place (live decider sc_dig_controls):
# verifies that Dig, Fill and Repair live in one Architect > Orders button (Designator_RM_DigControls), every supported
# depth is offered, the preview's cells and work match what the control designates on a soil patch, sand is refused with
# its reason, and a real colonist dig completes and is timed. Forbidden: liquid made; a new error line in Player.log.
DC_CTRL = 'RimMandrake.FlowWorks.Designator_RM_DigControls'
DC_FW_SET = 'RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings'
DC_DIG_STEP_TICKS = 500
DC_DIG_MAX_TICKS = 20000          # generous hang bound for one 0.5 m soil cut (shipped ~7,529 ticks at MiningSpeed 1.0)


def _dig_controls(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.setting('unifiedDigControlsEnabled', True, DC_FW_SET)
    S.setting('digToDepthEnabled', True, DC_FW_SET)
    S.setting('fillInEnabled', True, DC_FW_SET)
    S.setting('sandMudSlidesBackEnabled', True, DC_FW_SET)
    S.call('jawa/destroy_batch', rects='%d,%d,22,16' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,22,16;Sand:%d,%d,3,3' % (ox - 2, oz - 2, ox + 8, oz + 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,22,16' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)
    S.ticks(2)

    def read_ctrl(arg):
        txt = S.sc(DC_CTRL, 'ProofControl', arg)
        ok_head = isinstance(txt, str) and txt.split(' ', 1)[0] in ('ORDERS', 'PREVIEW', 'ORDER')
        return (kv(txt) if ok_head else {}), txt

    # 1) Orders tab: dig, fill and repair in one place, every supported depth offered
    ord_d, ord_txt = read_ctrl('orders')
    blind_ord = not ord_d
    vis = ord_d.get('visible', '')
    modes = int(ord_d.get('modes') or 0) if not blind_ord else 0
    depths = int(ord_d.get('depths') or 0) if not blind_ord else 0
    dmin = int(ord_d.get('min') or 0) if not blind_ord else 0
    dmax = int(ord_d.get('max') or 0) if not blind_ord else 0
    S.row('DC_orders_in_one_place',
          not blind_ord and vis == 'Designator_RM_DigControls' and modes >= 5 and depths >= 4 and dmin == 1 and dmax == depths,
          {'raw': ord_txt, 'visible': vis, 'modes': modes, 'depths': depths, 'min': dmin, 'max': dmax,
           'limit': 'visible=Designator_RM_DigControls, modes>=5, depths>=4, 1..depths'},
          unmeasured=blind_ord)

    stable_labels = _num(ord_txt, 'stableLabels')
    S.row('DC_orders_label_stays_dig_fill', stable_labels == modes == 5,
          {'raw': ord_txt, 'want': 'Dig / Fill in all five modes'}, unmeasured=stable_labels is None)

    # 2) Preview vs designated cells and work on a 2x2 Soil patch at depth 2 notches (1.0 m)
    soil_rect = '%d,%d,2,2' % (ox + 2, oz + 2)
    pv_d, pv_txt = read_ctrl('preview;DigToDepth;2;' + soil_rect)
    or_d, or_txt = read_ctrl('order;DigToDepth;2;' + soil_rect)
    blind_pv = not pv_d or not or_d
    pv_acc = int(pv_d.get('accepted') or -1) if not blind_pv else -1
    or_des = int(or_d.get('designated') or -1) if not blind_pv else -1
    pv_work = int(pv_d.get('work') or 0) if not blind_pv else 0
    or_work = int(or_d.get('work') or 0) if not blind_pv else 0
    pv_notches = int(pv_d.get('notches') or 0) if not blind_pv else 0
    S.shot('dig_controls_preview', (ox, oz), 14, 10)
    S.row('DC_preview_matches_jobs',
          not blind_pv and pv_acc == 4 and or_des == pv_acc and pv_notches == 8 and pv_work > 0 and or_work == pv_work,
          {'preview': pv_txt, 'order': or_txt, 'limit': 'accepted=designated=4, notches=8, preview work == order work > 0'},
          unmeasured=blind_pv)

    # 3) Loose ground (Sand) refused with its reason
    sand_rect = '%d,%d,3,3' % (ox + 8, oz + 2)
    sn_d, sn_txt = read_ctrl('order;DigStep;1;' + sand_rect)
    blind_sn = not sn_d
    sn_acc = int(sn_d.get('accepted') or -1) if not blind_sn else -1
    sn_des = int(sn_d.get('designated') or -1) if not blind_sn else -1
    sn_ref = int(sn_d.get('refused') or -1) if not blind_sn else -1
    why_pv = str(sn_d.get('firstRefusal', '')).lower()
    why_des = str(sn_d.get('desRefusal', '')).lower()
    S.row('DC_sand_refused_with_reason',
          not blind_sn and sn_acc == 0 and sn_des == 0 and sn_ref == 9 and 'slide' in why_pv and 'slide' in why_des,
          {'raw': sn_txt, 'limit': 'accepted=0, designated=0, refused=9, reason explains slide back in'},
          unmeasured=blind_sn)

    # 4) A real dig timed by a colonist with a shovel on one Soil square
    dig_cell = (ox + 3, oz + 6)
    pawn_id = S.pawn('Colonist', (ox + 2, oz + 6), 'player')
    S.call('jawa/spawn_batch', ops='RM_Shovel:%d,%d,1' % (ox + 2, oz + 7), stuff='Steel')
    S.call('jawa/set_work_priority', pawnId=pawn_id, workType='Mining', priority=1)
    # a random Colonist may have Mining 0 (MiningSpeed 0.1: about 75,000 ticks a cut, past the bound): visit 1 2026-12-07
    # read depth 0 after 20,000 ticks (trap a-fill-stall-is-a-mining-zero-worker-not-a-stuck-job). Mining 8 = MiningSpeed 1.0,
    # the speed the bound and the shipped ~7,529-tick cut assume.
    S.call('jawa/set_pawn_skill', pawn=pawn_id, skill='Mining', level=8)
    timed_d, timed_txt = read_ctrl('order;DigStep;1;%d,%d,1,1' % dig_cell)
    require(timed_d.get('designated') == '1', 'timed dig square did not designate: %s' % timed_txt)
    elapsed, final_d = 0, None
    while elapsed < DC_DIG_MAX_TICKS:
        S.ticks_fed(DC_DIG_STEP_TICKS)
        elapsed += DC_DIG_STEP_TICKS
        rows = S.cells([dig_cell]) or []
        final_d = rows[0].get('dEff') if rows else None
        if final_d is not None and int(final_d) >= 1:
            break
    blind_dig = final_d is None
    S.row('DC_real_dig_timed',
          not blind_dig and int(final_d) >= 1 and elapsed > 0,
          {'cell': dig_cell, 'depthAfter': final_d, 'elapsedTicks': elapsed, 'boundTicks': DC_DIG_MAX_TICKS,
           'pawn': pawn_id, 'limit': 'depthAfter >= 1 within bound'},
          unmeasured=blind_dig)

    # 5) Forbidden effects: no liquid made, no new error line
    plot_cells = [(x, z) for x in range(ox, ox + 12) for z in range(oz, oz + 10)]
    rows = S.cells(plot_cells) or []
    blind_liq = len(rows) < len(plot_cells) or any(q.get('dl') is None for q in rows)
    total_dl = 0 if blind_liq else sum(int(q['dl']) for q in rows)
    S.row('DC_no_liquid_made', not blind_liq and total_dl == 0,
          {'totalDl': total_dl, 'limit': '0'}, unmeasured=blind_liq)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('DC_no_new_error_line', not errs,
          {'errors': [str(e.get('Message', ''))[:160] for e in errs[:5]], 'count': len(errs), 'lostEntries': tap.lost},
          unmeasured=tap.lost > 0)


# pool_intake_feeds_pump (FlowWorks 0.2.0): an intake in a deep pool with a pump and tank fills the tank while the pool drops,
# stops past lift or when exposed with its reason on inspect; control intake with no pump draws nothing.
PIL_INTAKE_T = 'RimMandrake.FlowWorks.Machinery.RM_PoolIntake'
PIL_MACH_SET = 'RimMandrake.FlowWorks.Machinery.RM_MachinerySettings'
PIL_POOL_LEVELS = 20          # 10 m deep pool (deeper than small pump's 8 m lift)
# Starts 7.5 m below the brim (within the 8 m lift) and drops past it. Visit 1 2026-12-07 on ArchBig staged 3.0 m (7 m
# below): 4,000 ticks drew 152,736 dL and stood at -7.8 m, still drawing; the draw to -8.0 m needs 180,000 dL, past the
# tank's 160,000 units, so the tank would fill first and the stop would never be the lift's. 2.5 m: 90,000 dL to the lift.
PIL_WATER_M = 2.5
PIL_CHUNK = 500               # ticks between reads of the pools, the tanks and the intake
# The bound on waiting for the intake to stop. Danger: an intake that never stops drawing holds the bridge forever.
# Measured need: visit 1 drew ~38 dL a tick (152,736 dL in 4,000 ticks), so the 90,000 dL to the lift take ~2,400 ticks;
# ten times that and more. Past it the stop row reads FAIL (the intake kept drawing).
PIL_DRAW_CHUNKS_MAX = 60


def _pool_intake_lift(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.setting('poolIntakeEnabled', True, PIL_MACH_SET)
    S.setting('pumpRateEnabled', True)
    S.setting('liquidPumpEnabled', True)
    # HELD for the run: the 0.2.0 canal film (bar canal_film_crops_drink) wets the banks from wet dug squares by design, so
    # the pumpless control pool fell 2,736 dL in 4,000 ticks (visit 1 2026-12-07): its "draws nothing" is a pool that stands
    # still, which only holds with the film off. Restored by the scene's end (S.setting records the prior value).
    S.setting('canalFilmEnabled', False, SHEET_SET)
    S.call('jawa/destroy_batch', rects='%d,%d,28,22' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,28,22' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,28,22' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    # Active rig (A): deep pool + RM_PoolIntake + pipes + RM_LiquidPump + Battery + RM_LiquidTank
    poolA = [(ox + x, oz + z) for x in range(2, 5) for z in range(2, 5)]
    intakeA = (ox + 4, oz + 3)
    pumpA = (ox + 7, oz + 3)
    tankA = (ox + 9, oz + 3)
    batA = (ox + 7, oz + 5)
    pipesA = [(ox + 5, oz + 3), (ox + 6, oz + 3), (ox + 8, oz + 3)]

    # Control rig (B): identical pool + RM_PoolIntake + pipes + RM_LiquidTank, NO pump
    poolB = [(ox + x, oz + z) for x in range(2, 5) for z in range(12, 15)]
    intakeB = (ox + 4, oz + 13)
    tankB = (ox + 9, oz + 13)
    pipesB = [(ox + 5, oz + 13), (ox + 6, oz + 13), (ox + 7, oz + 13), (ox + 8, oz + 13)]

    S.dig(poolA + poolB, PIL_POOL_LEVELS)
    S.dig(poolA + poolB, 0, water_m=PIL_WATER_M)

    import scene_plants as SP
    ops = ['RM_PoolIntake:%d,%d' % intakeA, 'RM_PoolIntake:%d,%d' % intakeB,
           'RM_LiquidTank:%d,%d' % tankA, 'RM_LiquidTank:%d,%d' % tankB, 'Battery:%d,%d,0' % batA]
    if not SP.on('intake_no_pump'):                  # planted: rig A has no pump
        ops.append('RM_LiquidPump:%d,%d' % pumpA)
    ops += ['RM_UniversalPipe:%d,%d' % c for c in pipesA + pipesB]
    b = S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    require(int(b.get('survived') or 0) >= len(ops), 'build_batch built less than asked: %s' % str(b)[:260])
    S.ticks(2)

    th = S.call('jawa/list_things', defName='Battery', rect='%d,%d,1,2' % batA, limit=2).get('things') or []
    require(th, 'no Battery at %s' % (batA,))
    S.call('jawa/battery_set', thing=th[0]['id'], mode='setPct', value=1.0)
    S.sc(NSP, 'ProofTank', '%d,%d;Fill;%s;0' % (tankA + (FRESH,)))
    S.sc(NSP, 'ProofTank', '%d,%d;Fill;%s;0' % (tankB + (FRESH,)))

    def pool_sum(cells):
        rows = S.cells(cells) or []
        if len(rows) < len(cells) or any(r.get('dl') is None for r in rows):
            return None
        return sum(int(r['dl']) for r in rows)

    def tank_u(cell):
        # ProofTank has no Read mode: a two-part arg sets the mode it names and reads back. Both tanks were set to Fill
        # above, so ';Fill' reads them unchanged (visit 1 2026-12-07: ';Read' came back 'REFUSED: unknown mode Read' and
        # both pool rows read UNMEASURED)
        t = S.sc(NSP, 'ProofTank', '%d,%d;Fill' % cell)
        return None if not isinstance(t, str) or not t.startswith('TANK') else _num(t, 'units')

    pA0, pB0 = pool_sum(poolA), pool_sum(poolB)
    tA0, tB0 = tank_u(tankA), tank_u(tankB)
    # each chunk read until the draw stops (the scene's claim): intake A reads drawing=False, then one chunk more in which
    # tank A must not gain (the stop is real, not only reported); a draw that never stops reaches PIL_DRAW_CHUNKS_MAX
    stA, chunks, series = None, 0, []
    while chunks < PIL_DRAW_CHUNKS_MAX:
        S.ticks(PIL_CHUNK); chunks += 1
        stA = S.sc(PIL_INTAKE_T, 'ProofPoolIntake', '%d,%d' % intakeA)
        series.append((chunks * PIL_CHUNK, pool_sum(poolA), tank_u(tankA)))
        if not isinstance(stA, str) or 'drawing=True' not in stA:
            break
    pA1, pB1 = pool_sum(poolA), pool_sum(poolB)
    tA1, tB1 = tank_u(tankA), tank_u(tankB)
    S.ticks(PIL_CHUNK)
    tA2 = tank_u(tankA)
    stB = S.sc(PIL_INTAKE_T, 'ProofPoolIntake', '%d,%d' % intakeB)

    blind_a = None in (pA0, pA1, tA0, tA1)
    S.row('PIL_pool_falls_and_tank_fills', not blind_a and pA1 < pA0 and tA1 > tA0,
          {'poolBefore': pA0, 'poolAfter': pA1, 'tankBefore': tA0, 'tankAfter': tA1}, unmeasured=blind_a)
    blind_b = None in (pB0, pB1, tB0, tB1)
    S.row('PIL_control_without_pump_draws_nothing', not blind_b and pB1 == pB0 and tB1 == tB0,
          {'poolBefore': pB0, 'poolAfter': pB1, 'tankBefore': tB0, 'tankAfter': tB1}, unmeasured=blind_b)
    blind_stA = not isinstance(stA, str) or not stA.startswith('INTAKE') or tA1 is None or tA2 is None
    # the REASON is read from the inspect text alone: the state's own 'lift=' field matched 'lift' on every line, so an
    # intake idle for no pump passed (visit 1 2026-12-07, the planted intake_no_pump reading)
    reason = stA.split('inspect=', 1)[1].lower() if not blind_stA and 'inspect=' in stA else ''
    stopped_ok = (not blind_stA) and ('drawing=False' in stA) and ('lift' in reason or 'exposed' in reason) and tA2 == tA1
    S.row('PIL_stops_past_lift_or_exposed_with_reason', stopped_ok,
          {'intakeA': stA, 'afterTicks': chunks * PIL_CHUNK, 'bound': PIL_DRAW_CHUNKS_MAX * PIL_CHUNK,
           'tankAAtStopThenOneChunkLater': (tA1, tA2), 'series': series[-4:]}, unmeasured=blind_stA)
    blind_stB = not isinstance(stB, str) or not stB.startswith('INTAKE')
    ctrl_ok = (not blind_stB) and ('pump=False' in stB) and ('drawing=False' in stB)
    S.row('PIL_control_inspect_says_no_pump', ctrl_ok, {'intakeB': stB}, unmeasured=blind_stB)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('PIL_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# pour_spreads_inspect_tells (FlowWorks 0.2.0): water pour and tar pour side by side spread over time at each liquid's
# own pace and look; inspect on a wet cell names wetness, source and plant draw.
PS_SHEET_PROOFS = 'RimMandrake.FlowWorks.Sheet.RM_SheetProofs'
PS_SHEET_SET = 'RimMandrake.FlowWorks.Sheet.RM_SheetSettings'


def _pour_spreads(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.setting('pourSpreadEnabled', True, PS_SHEET_SET)
    S.setting('canalFilmEnabled', True, PS_SHEET_SET)
    S.setting('otherLiquidsSpillEnabled', True, PS_SHEET_SET)
    S.call('jawa/destroy_batch', rects='%d,%d,24,14' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,24,14' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,24,14' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)
    water_origin = (ox + 4, oz + 5)
    tar_origin = (ox + 14, oz + 5)
    S.call('jawa/spawn_batch', ops='Plant_Rice:%d,%d' % (water_origin[0] + 1, water_origin[1]))

    pw = S.sc(PS_SHEET_PROOFS, 'ProofSheetPour', '%d,%d;RM_Fluid_Water;1600' % water_origin)
    pt = S.sc(PS_SHEET_PROOFS, 'ProofSheetPour', '%d,%d;RM_Fluid_Tar;1600' % tar_origin)
    S.call('rimworld/screenshot_cell_rect', x=ox, z=oz, width=20, height=11, fileName='pour_spreads_t0')

    def rect_read(cx, cz):
        r = S.sc(PS_SHEET_PROOFS, 'ProofSheetRect', '%d;%d;7;7' % (cx - 3, cz - 3))
        if not isinstance(r, str) or not r.startswith('SHEETRECT'):
            return None, None
        return _num(r, 'wet'), _num(r, 'maxDl')

    w_wet0, w_max0 = rect_read(*water_origin)
    t_wet0, t_max0 = rect_read(*tar_origin)
    for _ in range(4):
        S.ticks(250)
    S.call('rimworld/screenshot_cell_rect', x=ox, z=oz, width=20, height=11, fileName='pour_spreads_t4')
    w_wet4, w_max4 = rect_read(*water_origin)
    t_wet4, t_max4 = rect_read(*tar_origin)
    insp = S.sc(PS_SHEET_PROOFS, 'ProofSheetInspect', '%d,%d' % (water_origin[0] + 1, water_origin[1]))

    blind_p = not (isinstance(pw, str) and pw.startswith('SHEETPOUR') and isinstance(pt, str) and pt.startswith('SHEETPOUR'))
    blind_r = None in (w_wet0, w_max0, t_wet0, t_max0, w_wet4, w_max4, t_wet4, t_max4)
    S.row('PS_bulges_then_spreads', not (blind_p or blind_r) and w_wet0 == 1 and t_wet0 == 1 and w_wet4 > 1 and t_wet4 > 1,
          {'w0': (w_wet0, w_max0), 'w4': (w_wet4, w_max4), 't0': (t_wet0, t_max0), 't4': (t_wet4, t_max4)},
          unmeasured=blind_p or blind_r)
    S.row('PS_water_faster_than_tar', not blind_r and w_max4 < t_max4 and w_wet4 >= t_wet4,
          {'w4': (w_wet4, w_max4), 't4': (t_wet4, t_max4)}, unmeasured=blind_r)
    blind_i = not isinstance(insp, str) or not insp.startswith('SHEETINSPECT')
    low = (insp or '').lower()
    S.row('PS_inspect_tells_wetness_source_and_plant_draw',
          not blind_i and 'cm' in low and ('spilled' in low or 'canal' in low or 'rain' in low) and 'plants drink' in low,
          {'inspect': insp}, unmeasured=blind_i)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('PS_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# water_reaches_shut_sluice_face (FlowWorks 0.2.0): shut sluice with water on one side draws water right up to its panel
# for every gate turn (N/S and E/W); no bare dirt gap.
WSF_WALLS = 'RimMandrake.FlowWorks.SectionLayer_RMExcavationWalls'


def _wet_sluice_face(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,22,16' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,22,16' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,22,16' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    # Channel 1 (N-S, E-W panel, water north of shut sluice): matches walk 5's bare-dirt north of sluice
    ch_ns = [(ox + 4, oz + z) for z in range(2, 9)]
    gate_ns = (ox + 4, oz + 5)
    wet_ns = [(ox + 4, oz + z) for z in range(6, 9)]
    # Channel 2 (E-W, N-S panel, water west of shut sluice)
    ch_ew = [(ox + x, oz + 11) for x in range(10, 17)]
    gate_ew = (ox + 13, oz + 11)
    wet_ew = [(ox + x, oz + 11) for x in range(10, 13)]

    S.dig(ch_ns + ch_ew, 4)
    ops = ['RM_Sluice:%d,%d,0' % gate_ns, 'RM_Sluice:%d,%d,1' % gate_ew]
    b = S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    require(int(b.get('survived') or 0) >= 2, 'build_batch built less than 2 sluices: %s' % str(b)[:200])
    S.dig(wet_ns + wet_ew, 0, water_m=1.5)
    S.ticks(250)
    S.call('rimworld/screenshot_cell_rect', x=ox + 2, z=oz + 1, width=16, height=13, fileName='wet_sluice_face')

    r_ns = S.sc(WSF_WALLS, 'ProofSluiceWetFace', '%d,%d' % gate_ns)
    r_ew = S.sc(WSF_WALLS, 'ProofSluiceWetFace', '%d,%d' % gate_ew)
    blind_ns = not isinstance(r_ns, str) or not r_ns.startswith('SLUICEFACE')
    blind_ew = not isinstance(r_ew, str) or not r_ew.startswith('SLUICEFACE')
    ns_ok = (not blind_ns) and ('draws=True' in r_ns) and ('wetHalf=True' in r_ns) and ('window=0.0,1.0,0.5,1.0' in r_ns)
    ew_ok = (not blind_ew) and ('draws=True' in r_ew) and ('wetHalf=True' in r_ew) and ('window=0.0,0.5,0.0,1.0' in r_ew)
    S.row('WSF_face_on_sluice_reaches_panel', ns_ok, {'ns': r_ns}, unmeasured=blind_ns)
    S.row('WSF_side_view_sluice_reaches_panel', ew_ok, {'ew': r_ew}, unmeasured=blind_ew)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('WSF_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# hidden_body_shows_still_sign (FlowWorks 0.2.0): human corpse & animal corpse under tar get still sign,
# living pawn under tar gets living sign, corpse under clear water gets none.
HBS_SUBMERGE = 'RimMandrake.FlowWorks.RM_SubmergeDraw'


def _hidden_body_sign(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.clear('%d,%d,22,12' % (ox - 2, oz - 2), 'Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,22,12' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,22,12' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    tar_pit = [(ox + x, oz + z) for x in range(2, 7) for z in range(2, 5)]
    water_pit = [(ox + x, oz + z) for x in range(11, 15) for z in range(2, 5)]
    S.dig(tar_pit, 6)
    S.fill(tar_pit, 2.0, 'RM_Fluid_Tar')
    S.dig(water_pit, 6)
    S.dig(water_pit, 0, water_m=2.0)

    import scene_plants as SP
    dz = 6 if SP.on('bodies_on_dry') else 0          # planted: the two tar corpses lie on dry ground north of the pit
    S.kill(S.pawn('Colonist', (ox + 3, oz + 3 + dz), 'player'))
    S.kill(S.pawn('Muffalo', (ox + 4, oz + 3 + dz), 'none', xeno=False))
    S.pawn('Colonist', (ox + 5, oz + 3), 'player')
    S.kill(S.pawn('Colonist', (ox + 12, oz + 3), 'player'))
    S.ticks(120)
    S.call('rimworld/screenshot_cell_rect', x=ox + 1, z=oz + 1, width=16, height=6, fileName='hidden_body_sign')

    r = S.sc(HBS_SUBMERGE, 'ProofHiddenBodySigns', 'probe')
    blind = not isinstance(r, str) or not r.startswith('BODYSIGNS')
    h_still = None if blind else _num(r, 'humanStill')
    a_still = None if blind else _num(r, 'animalStill')
    liv = None if blind else _num(r, 'living')
    clr = None if blind else _num(r, 'clearNone')
    S.row('HBS_corpses_get_still_sign', not blind and (h_still or 0) >= 1 and (a_still or 0) >= 1,
          {'read': r}, unmeasured=blind)
    S.row('HBS_living_gets_living_sign', not blind and (liv or 0) >= 1, {'read': r}, unmeasured=blind)
    S.row('HBS_clear_water_gets_no_sign', not blind and (clr or 0) >= 1, {'read': r}, unmeasured=blind)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('HBS_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


def _segs(txt, tag):
    """The '|'-separated segments of a probe reading that start with `tag`, each as a dict of its key=value words (a value that
    is a number is a float; label= and desc= take the rest of the segment, spaces included)."""
    import re
    out = []
    for seg in str(txt).split('|'):
        if not seg.startswith(tag + ' '):
            continue
        rest = ''
        m = re.search(r' label=', seg)
        if m:
            seg, rest = seg[:m.start()], seg[m.start() + 1:]
        d = {}
        for w in seg.split()[1:]:
            if '=' in w:
                k, v = w.split('=', 1)
                try:
                    d[k] = float(v)
                except ValueError:
                    d[k] = v
        m = re.match(r'label=(.*?) desc=(.*)$', rest)
        if m:
            d['label'], d['desc'] = m.group(1), m.group(2)
        out.append(d)
    return out


# sc_steel_span_pawn (FlowWorks 0.2.0 bar steel_bridge_pawn_planted): a colonist stands on a steel suspension bridge across
# a dug pit; the bridge is turned through the four looks (Scrapper, Industrial, Modern, Futuristic). Each look reads, off the
# map, the draw altitude of the bridge's own near and far railing pieces, the pawn's own draw altitude and feet against the deck
# edges, and the cable the bridge's end posts draw against the art's own. The verdicts below are the scene's.
SSP_PATCH = 'RimMandrake.FlowWorks.Pits.RM_Patch_SteelBridgePawnPlanted'
SSP_LOOKS = ('Scrapper', 'Industrial', 'Modern', 'Futuristic')


def _steel_span_pawn(S):
    import validation_core as V
    import scene_plants as SP
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.clear('%d,%d,18,10' % (ox - 2, oz - 2), 'Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,18,10' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,18,10' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    pit = [(ox + x, oz + z) for x in range(3, 9) for z in range(2, 5)]
    S.dig(pit, 4)
    # the mod's own drag (a bridge record, anchors at both ends), the way the islands scene builds its span
    built = S.sc(SPROOF, 'ProofBuild', '%d,%d;%d,%d;steel;god' % (ox + 2, oz + 3, ox + 9, oz + 3))
    require(built.startswith('BUILD ok=True') and _num(built, 'records') >= 1, 'the steel span was not built: %s' % built)
    if not SP.on('steel_span_no_railing'):             # planted: the span the pawn crosses has no railing at all
        S.call('jawa/build_batch', ops=';'.join('RM_SuspensionRailing:%d,%d' % (ox + x, oz + 3) for x in range(3, 9)),
               faction='player', wipeExisting=False)
    S.pawn('Colonist', (ox + 5, oz + 3), 'player')
    S.ticks(60)
    cell = '%d,%d' % (ox + 5, oz + 3)
    reads = {}
    for look in SSP_LOOKS:
        got = S.sc(SPROOF, 'ProofBridgeLook', '%s;%s' % (cell, look))
        S.ticks(30)
        S.call('rimworld/screenshot_cell_rect', x=ox + 1, z=oz + 1, width=11, height=5, fileName='steel_span_pawn_' + look)
        r = S.sc(SSP_PATCH, 'ProofSteelSpanPawn', cell)
        segs = _segs(r, 'STEELSPAN') if r.startswith('STEELSPAN') else []
        reads[look] = (segs[0] if segs else None, r, got)
    blind = any(v[0] is None for v in reads.values())
    d = {k: v[0] for k, v in reads.items()}
    on_deck = not blind and all(d[k]['onSteel'] >= 1 for k in SSP_LOOKS)
    railed = on_deck and all(d[k]['railings'] >= 1 for k in SSP_LOOKS)
    layers = railed and all(d[k]['nearAlt'] > d[k]['pawnAlt'] and d[k]['farAlt'] < d[k]['pawnAlt'] for k in SSP_LOOKS)
    detail = {k: v[1] for k, v in reads.items()}
    S.row('SSP_near_over_far_under', layers, detail, unmeasured=blind or not on_deck)
    S.row('SSP_pawn_feet_planted', on_deck and all(d[k]['planted'] == d[k]['onSteel'] for k in SSP_LOOKS), detail,
          unmeasured=blind or not on_deck)
    cables = None
    if not blind:
        c = {k: d[k]['cable'] for k in SSP_LOOKS}
        cables = (c['Scrapper'] < d['Scrapper']['cableBase'] and c['Industrial'] < d['Industrial']['cableBase']
                  and abs(c['Modern'] - d['Modern']['cableBase']) < 1e-4 and c['Futuristic'] < d['Futuristic']['cableBase']
                  and c['Futuristic'] < c['Modern'] < c['Industrial'])
    S.row('SSP_cables_by_look', bool(cables), detail, unmeasured=blind)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('SSP_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# sc_bridges_walked (RIMMANDRAKE_FIX_STEEL_BRIDGE_RAILS_TOWERS_CABLES_AND_JETTY_LOAD; his walk 2026-12-12: "Please do more
# thorough testing of having people actually walk across the bridges and grab some snapshots of how they appear graphically
# while they're on the bridge"; station 58: one colonist, Nate, brought a steel jetty down). Every bridge and jetty a player
# builds over a 4 m pit (timber; steel in each look, east-west and north-south; heavy east-west in each look; steel and heavy
# jetties reaching east in each look), railings on: a colonist walks across (captures at the near end, mid-span and the far
# end), then two colonists together, then a muffalo carrying a full pack. Each deck must hold every one of them as a floor;
# the span's load and rating are read while each stands mid-span. Kind A (a pass/fail reading per bridge), no clock past the
# walks. Rows: one per bridge (BW_<name>), held = the deck squares still standing after all three crossings.
BW_LOOKS = ('Scrapper', 'Industrial', 'Modern', 'Futuristic')
BW_PLOT_W, BW_PLOT_H, BW_PER_ROW = 11, 9, 5


def _bw_plan():
    """[(name, kind, tier, look, dir)]: kind bridge|jetty, dir 'ew' or 'ns' (a jetty reaches east)."""
    plan = [('timber_ew', 'bridge', 'timber', None, 'ew')]
    plan += [('steel_%s_%s' % (l, d), 'bridge', 'steel', l, d) for d in ('ew', 'ns') for l in BW_LOOKS]
    plan += [('heavy_%s_ew' % l, 'bridge', 'heavy', l, 'ew') for l in BW_LOOKS]
    plan += [('%s_jetty_%s' % (t, l), 'jetty', t, l, 'ew') for t in ('steel', 'heavy') for l in BW_LOOKS]
    return plan


def _bw_geometry(kind, d, px, pz):
    """(pit cells, drag a, drag b, near ground, mid deck, far end, shot rect x, z, w, h) of one plot."""
    if d == 'ns':
        pit = [(px + x, pz + z) for x in range(3, 6) for z in range(2, 6)]
        return pit, (px + 4, pz + 1), (px + 4, pz + 6), (px + 4, pz), (px + 4, pz + 3), (px + 4, pz + 7), px + 1, pz, 7, 9
    pit = [(px + x, pz + z) for x in range(3, 7) for z in range(2, 5)]
    if kind == 'jetty':
        return pit, (px + 2, pz + 3), (px + 4, pz + 3), (px + 1, pz + 3), (px + 3, pz + 3), (px + 4, pz + 3), px, pz + 1, 9, 6
    return pit, (px + 2, pz + 3), (px + 7, pz + 3), (px + 1, pz + 3), (px + 4, pz + 3), (px + 8, pz + 3), px, pz + 1, 10, 6


def _bw_span(S, cell):
    """ProofSpan at a deck square -> dict (tier load rating state decks) or None when no bridge stands there."""
    r = S.sc(SPROOF, 'ProofSpan', '%d,%d' % cell)
    if not r.startswith('SPAN tier='):
        return None, r
    d = {k: _num(r, k) for k in ('load', 'rating', 'decks')}
    d['state'] = r.split('state=')[1].split()[0]
    return d, r


def _bw_walkers(S, ids, to, wait):
    """Order each walker to `to` (the last one waits); -> [arrived?] from order_pawn's own reading."""
    got = []
    for k, pid in enumerate(ids):
        r = S.call('jawa/order_pawn', pawnId=pid, x=to[0], z=to[1], waitTicks=wait if k == len(ids) - 1 else 1,
                   draft=True) or {}
        got.append(bool(((r.get('pawns') or [{}])[0]).get('arrived')))
    return got


def _bw_pack(S, at, pid):
    """A full pack on a muffalo: two stacks of steel (75 x 0.5 kg each = 75 kg; a muffalo carries 84) put in its inventory.
    -> the number of stacks it holds."""
    S.B.call('jawa/spawn_batch', ops='Steel:%d,%d,75;Steel:%d,%d,75' % (at[0], at[1], at[0], at[1]))
    held = 0
    for t in (S.B.call('jawa/list_things', defName='Steel', rect='%d,%d,1,1' % at, limit=10) or {}).get('things') or []:
        r = S.B.call('jawa/inventory_transfer', pawn=pid, mode='add', thing=t['id']) or {}
        held += 1 if r.get('success') is not False else 0
    return held


def _bridges_walked(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    plan = _bw_plan()
    ox, oz = O[0] - 40, O[1] - 30
    rows_n = (len(plan) + BW_PER_ROW - 1) // BW_PER_ROW
    rect = '%d,%d,%d,%d' % (ox - 1, oz - 1, BW_PER_ROW * BW_PLOT_W + 2, rows_n * BW_PLOT_H + 2)
    S.clear(rect, 'Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:' + rect)
    S.call('jawa/set_roof_batch', ops='None:' + rect)
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)
    table = []
    for k, (name, kind, tier, look, d) in enumerate(plan):
        px, pz = ox + (k % BW_PER_ROW) * BW_PLOT_W, oz + (k // BW_PER_ROW) * BW_PLOT_H
        pit, a, b, near, mid, far, sx, sz, sw, sh = _bw_geometry(kind, d, px, pz)
        S.dig(pit, 8)
        row_look = '-'
        if kind == 'jetty':
            built = S.sc(SPROOF, 'ProofJetty', '%d,%d;%d,%d;%s;god;%s' % (a + b + (tier, look)))
        else:
            built = S.sc(SPROOF, 'ProofBuild', '%d,%d;%d,%d;%s;god' % (a + b + (tier,)))
            if look:
                row_look = S.sc(SPROOF, 'ProofBridgeLook', '%d,%d;%s' % (mid + (look,)))
        rails = S.sc(SPROOF, 'ProofRails', '%d,%d;on' % mid)
        span0, raw0 = _bw_span(S, mid)
        row = {'station': name, 'kind': kind, 'tier': tier, 'look': look or '-', 'dir': d, 'built': built[:80], 'look_set': row_look[:80],
               'rails': rails, 'decks0': span0 and span0['decks'], 'walks': []}
        if not span0 or not span0['decks']:
            row['why'] = 'not built: %s / %s' % (built[:120], raw0[:120])
            table.append(row)
            S.row('BW_%s' % name, False, row, unmeasured=True)
            continue
        for who, kinds in (('one colonist', ['Colonist']), ('two colonists', ['Colonist', 'Colonist']),
                           ('a loaded muffalo', ['Muffalo'])):
            ids = [S.pawn(kd, near, 'player', xeno=(kd == 'Colonist')) for kd in kinds]
            pack = _bw_pack(S, near, ids[0]) if kinds == ['Muffalo'] else None
            S.ticks(30)
            tag = '%s_%s' % (name, who.replace(' ', '_'))
            if who == 'one colonist':
                S.shot(tag + '_near', (sx, sz), sw, sh)
            at_mid = _bw_walkers(S, ids, mid, 900)
            S.ticks(60)
            s_mid, raw_mid = _bw_span(S, mid)
            S.shot(tag + '_mid', (sx, sz), sw, sh)
            at_far = _bw_walkers(S, ids, far, 900) if kind == 'bridge' else at_mid
            S.ticks(60)
            if who == 'one colonist' and kind == 'bridge':
                S.shot(tag + '_far', (sx, sz), sw, sh)
            s_end, raw_end = _bw_span(S, mid)
            held = bool(s_mid and s_end and s_end['decks'] == span0['decks'])
            row['walks'].append({'who': who, 'held': held, 'arrived_mid': at_mid, 'arrived_far': at_far,
                                 'load_mid': s_mid and s_mid['load'], 'rating': s_mid and s_mid['rating'],
                                 'state_mid': s_mid and s_mid['state'], 'pack_stacks': pack,
                                 'read_mid': raw_mid[:100], 'read_end': raw_end[:100]})
            for pid in ids:
                S.call('jawa/pawn_force_incapacitate', pawn=pid, action='vanish')
            if not held:
                break        # a fallen deck carries nobody else
        row['held'] = all(w['held'] for w in row['walks']) and len(row['walks']) == 3
        table.append(row)
        walked = all(all(w['arrived_mid']) for w in row['walks'])
        S.row('BW_%s' % name, row['held'], row, unmeasured=not walked and row['held'])
    S.r['bridges_walked'] = table
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('BW_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)

# sc_works_rebuild_turn (FlowWorks 0.2.0 bar works_on_approved_footprints): each of the four works wrecked, then rebuilt on the
# same square as Kludged and then Refurbished; the two rotatable works turned through all four facings. After each grade the
# scene reads every work the map holds: the footprint it occupies, its inspect name, and its four port squares. The approved
# footprints are the owner's, held in one place: RM_WorksFootprintMath.ApprovedSpecs (the scene read its own copy until
# 2026-12-15, which kept the tar refinery at 2x4 after his picked art of 2026-12-12 (ac87b57633) turned it to 4x2 in the
# spec and the defs, so the row read FAIL on a correct build).
WRT_SCATTER = 'RimMandrake.FlowWorks.Machinery.GenStep_RM_LiquidWorksScatter'


def _wrt_approved(path=None):
    """{base: (w, h)} from the mod's approved-footprint table (the C# source), the one decider of the approved sizes."""
    import re
    path = path or (HERE.parent / 'Source/Machinery/RM_WorksFootprintMath.cs')
    rows = re.findall(r'BaseName\s*=\s*"(\w+)"\s*,\s*Width\s*=\s*(\d+)\s*,\s*Height\s*=\s*(\d+)',
                      Path(path).read_text(encoding='utf-8'))
    out = {b: (int(w), int(h)) for b, w, h in rows}
    require(len(out) == 4, 'approved-footprint table unreadable: %s' % out)
    return out


WRT_APPROVED = _wrt_approved()
WRT_TURNS = (('RM_PumpingStation', (0,)), ('RM_DetoxWorks', (0,)), ('RM_DesalPlant', (0, 1, 2, 3)), ('RM_TarRefinery', (0, 1, 2, 3)))
WRT_GRADES = ('Wrecked', 'Kludged', 'Repaired')


def _works_ports_ok(t):
    """True when the work's four port squares each lie just outside its footprint, centred on the side they are named for."""
    cells = [p.split(',') for p in str(t.get('ports', '')).split(';')]
    if len(cells) != 4:
        return False
    x0, z0, x1, z1 = int(t['minX']), int(t['minZ']), int(t['minX'] + t['w'] - 1), int(t['minZ'] + t['h'] - 1)
    for side, (px, pz, back) in enumerate((int(c[0]), int(c[1]), int(c[2])) for c in cells):
        outside = {0: pz == z1 + 1 and x0 <= px <= x1, 1: px == x1 + 1 and z0 <= pz <= z1,
                   2: pz == z0 - 1 and x0 <= px <= x1, 3: px == x0 - 1 and z0 <= pz <= z1}[side]
        if not outside or back != side:
            return False
    return True


def _works_rebuild_turn(S):
    import validation_core as V
    import scene_plants as SP
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,38,16' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,38,16' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,38,16' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    spots, i = [], 0
    for base, turns in WRT_TURNS:
        for rot in turns:
            spots.append((base, rot, ox + 4 + 7 * (i % 5), oz + 4 + 7 * (i // 5)))
            i += 1
    reads = {}
    for grade in WRT_GRADES:
        # planted: the final rebuild lands one square east of its ruin (a rebuild that does not fit its own cells)
        shift = 1 if SP.on('works_rebuilt_elsewhere') and grade == 'Repaired' else 0
        ops = ['%s_%s:%d,%d,%d' % (base, grade, x + shift, z, rot) for base, rot, x, z in spots]
        S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=True)
        S.ticks(30)
        if grade == 'Repaired':
            S.call('rimworld/screenshot_cell_rect', x=ox, z=oz, width=36, height=14, fileName='works_rebuild_turn')
        r = S.sc(WRT_SCATTER, 'ProofWorksFootprint', 'map')
        reads[grade] = _segs(r, 'WORKT') if r.startswith('WORKS') else None
    blind = any(v is None for v in reads.values())
    by = {}
    if not blind:
        for grade, things in reads.items():
            for t in things:
                by.setdefault((t['base'], int(t['rot'])), {}).setdefault(grade, []).append(t)
    complete = not blind and all(len(by.get((b, r), {}).get(g, [])) == 1 for b, r, _x, _z in spots for g in WRT_GRADES)
    detail = {'things': {g: (len(v) if v is not None else None) for g, v in reads.items()}}
    footprints = complete
    labels = complete
    ports = complete
    nports = 0
    if complete:
        for base, rot, _x, _z in spots:
            w0, h0 = WRT_APPROVED[base]
            want = (h0, w0) if rot % 2 else (w0, h0)
            seen = set()
            for g in WRT_GRADES:
                t = by[(base, rot)][g][0]
                seen.add((t['minX'], t['minZ'], t['w'], t['h']))
                if (int(t['w']), int(t['h'])) != want:
                    footprints = False
                    detail.setdefault('bad_size', []).append((base, rot, g, int(t['w']), int(t['h'])))
                text = ('%s %s' % (t.get('label', ''), t.get('desc', ''))).lower()
                if 'repaired' in text or (g == 'Repaired' and 'refurbished' not in str(t.get('label', '')).lower()):
                    labels = False
                    detail.setdefault('bad_label', []).append((base, rot, g, t.get('label')))
                nports += 4
                if not _works_ports_ok(t):
                    ports = False
                    detail.setdefault('bad_ports', []).append((base, rot, g, t.get('ports')))
            if len(seen) != 1:                              # the rebuild stands on its own cells
                footprints = False
                detail.setdefault('moved', []).append((base, rot, sorted(seen)))
    S.row('WRT_footprints_approved', footprints, detail, unmeasured=not complete)
    S.row('WRT_labels_refurbished', labels, detail, unmeasured=not complete)
    S.row('WRT_ports_per_rotation', ports and nports >= 4 * len(spots) * len(WRT_GRADES), dict(detail, ports=nports),
          unmeasured=not complete)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('WRT_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# sc_rain_fills_moat (FlowWorks 0.2.0 bar rain_fills_open_moat_and_tank): an open moat, an open tank, a roofed tank
# and a tank set to chemfuel under forced heavy rain, then black rain: the open two rise; the roofed and fuel tank do not.
RFM_PROOFS = 'RimMandrake.FlowWorks.Sheet.RM_SheetProofs'


RFM_BLACK_RAIN = 'RM_FE_BlackRain'
# Game time each rain falls. Danger guarded: none (a fixed span, no wait loop). Measured need: sc_source_refills read the
# first notch 4,500 ticks into locked rain at SRC_RAIN_FILL (2026-11-25 and visit 12); 6,000 lands at least one notch.
RFM_RAIN_TICKS = 6000


def _rain_fills_moat(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,22,12' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,22,12' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,22,12' % (ox - 2, oz - 2))

    moat = [(ox + x, oz + 2) for x in range(2, 6)]
    S.dig(moat, 4)
    ops = [
        'RM_LiquidTank:%d,%d' % (ox + 8, oz + 2),   # open tank
        'RM_LiquidTank:%d,%d' % (ox + 12, oz + 2),  # roofed tank
        'RM_LiquidTank:%d,%d' % (ox + 16, oz + 2),  # fuel tank
    ]
    S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    S.call('jawa/set_roof_batch', ops='RoofConstructed:%d,%d,2,2' % (ox + 12, oz + 2))
    _set_tank(S, '%d,%d;RM_Liquid_Chemfuel;1000' % (ox + 16, oz + 2))

    # The moat takes rain only from the engine's pulses in real weather (RM_MapComponent_Excavation.RainLevelsNow: rainRate x
    # rainFillPerPulse notches a pulse); ProofRainCollect steps the TANKS' collection only. Visit 1 2026-12-07 on ArchBig gave
    # the moat 60 ticks of rain and read moatDl=0 under both. Now each rain falls RFM_RAIN_TICKS of game time at the
    # sc_source_refills rate (SRC_RAIN_FILL: the shipped 0.01 lands one notch in ~25,000 ticks of rain), and the moat's own
    # squares are read after each. Black rain is the game's (RM_FE_BlackRain, Pyrelands in the biomes compose).
    S.setting('rainFillPerPulse', SRC_RAIN_FILL)
    import scene_plants as SP
    if SP.on('rain_moat_roofed'):                    # planted: the moat squares roofed, so no rain reaches them
        S.call('jawa/set_roof_batch', ops=';'.join('RoofConstructed:%d,%d,1,1' % c for c in moat))
    m0 = S.dl(moat)
    S.call('jawa/weather_set', weather='Rain', lockWeather=True)
    S.ticks(RFM_RAIN_TICKS)
    m_heavy = S.dl(moat)
    r_heavy = S.sc(RFM_PROOFS, 'ProofRainCollect', '6000;Rain')
    S.call('jawa/weather_set', unlock=True)
    S.call('jawa/weather_set', weather=RFM_BLACK_RAIN, lockWeather=True)
    S.ticks(RFM_RAIN_TICKS)
    m_black = S.dl(moat)
    r_black = S.sc(RFM_PROOFS, 'ProofRainCollect', '6000;' + RFM_BLACK_RAIN)
    S.call('jawa/weather_set', unlock=True)
    S.call('rimworld/screenshot_cell_rect', x=ox, z=oz, width=20, height=6, fileName='rain_fills_moat')

    blind_h = not isinstance(r_heavy, str) or not r_heavy.startswith('RAINCOLLECT')
    blind_b = not isinstance(r_black, str) or not r_black.startswith('RAINCOLLECT')
    blind_m = None in m0 + m_heavy + m_black
    blind = blind_h or blind_b or blind_m
    h_open = None if blind else _num(r_heavy, 'openTank')
    b_open = None if blind else _num(r_black, 'openTank')
    b_roof = None if blind else _num(r_black, 'roofedTank')
    b_fuel = None if blind else _num(r_black, 'fuelTank')
    moat_dl = None if blind else (sum(m0), sum(m_heavy), sum(m_black))
    S.row('RFM_open_rises_heavy_and_black',
          not blind and (h_open or 0) > 0 and (b_open or 0) > (h_open or 0) and moat_dl[0] < moat_dl[1] < moat_dl[2],
          {'heavy': r_heavy, 'black': r_black, 'moatDl': moat_dl, 'rainTicks': RFM_RAIN_TICKS}, unmeasured=blind)
    S.row('RFM_roofed_and_fuel_stay_dry',
          not blind and (b_roof or 0) == 0 and (b_fuel or 0) == 1000,
          {'heavy': r_heavy, 'black': r_black}, unmeasured=blind)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('RFM_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# sc_swale_soaks (FlowWorks 0.2.0 bar swale_soaks_and_enriches): a swale floor (TerrainDef RM_Swale) laid beside plain
# soil/sand, watered alike: swale soaks strictly faster than plain soil and enriches neighbouring soil; capture shows floor.
SWS_RULES = 'RimMandrake.FlowWorks.RM_SwaleRules'


def _swale_soaks(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,14,10' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Sand:%d,%d,6,6;Soil:%d,%d,6,6' % (ox, oz, ox + 6, oz))
    S.call('jawa/set_terrain_batch', ops='RM_Swale:%d,%d,2,2' % (ox + 2, oz + 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,14,10' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Rain', lockWeather=True)
    # watered alike: 60 ticks of rain left no sheet water on the swale, so nothing fed it (visit 1 2026-12-07: stepped=0;
    # RM_Swale.IsFed reads wet excavation, water terrain or sheet water): the same spill on each swale square and on its
    # plain-soil twin six squares east. A spill is overflow: RM_SheetSettings.SpillsFrom refuses every source while
    # sheetOverflowEnabled is off (the shipped default), so the first watering read 'accepted=0' (visit 1 02:10); on for
    # this scene only, as sc_canal_film_crops' flood half
    S.setting('sheetOverflowEnabled', True, SHEET_SET)
    for dx in (2, 3):
        for dz in (2, 3):
            for c in ((ox + dx, oz + dz), (ox + 6 + dx, oz + dz)):
                spill = S.sc(SHEET, 'ProofSheetSpill', '%d,%d;2000;Flood' % c)   # Pump spills only with overflow on
                require((_num(spill, 'accepted') or 0) > 0, 'water not spilled at %s: %s' % (c, spill))
    S.ticks(60)
    S.call('rimworld/screenshot_cell_rect', x=ox, z=oz, width=12, height=6, fileName='swale_soaks')

    r = S.sc(SWS_RULES, 'ProofSwaleSoak', 'probe')
    blind = not isinstance(r, str) or not r.startswith('SWALE')
    has_terr = None if blind else _num(r, 'hasTerr')
    has_thing = None if blind else _num(r, 'hasThing')
    plain = None if blind else _num(r, 'plainSoak')
    swale = None if blind else _num(r, 'swaleSoak')
    stepped = None if blind else _num(r, 'stepped')
    S.row('SWS_is_floor_not_building', not blind and has_terr == 1 and has_thing == 0, {'read': r}, unmeasured=blind)
    S.row('SWS_soaks_faster_than_soil', not blind and None not in (plain, swale) and swale > plain,
          {'read': r}, unmeasured=blind)
    S.row('SWS_enriches_neighbours', not blind and (stepped or 0) >= 1, {'read': r}, unmeasured=blind)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('SWS_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# sc_pit_depth_look (FlowWorks 0.2.0 bar pit_depth_reads_beside_pawn): pits of three depths (1 m, 2 m, 4 m), a nested pit-within-a-pit
# (a 2 m pit cut 2 m deeper inside a 2 m pit), a pit holding 1 m of water, a pawn on the ground beside the first pit and one in the
# deepest; captures at play zoom. The probe reads, for the rim squares named, the depth, the neighbour levels and the liquid the MAP
# holds and the wall, edge, shade and floor the wall layer draws from them, plus where each pawn stands. The verdicts are the scene's.
PDL_WALLS = 'RimMandrake.FlowWorks.SectionLayer_RMExcavationWalls'
PDL_FLOOR_MIN = 0.08          # the visible floor a trapped pawn and liquid stay readable on (the bar: "its liquid and a trapped pawn stay readable")


def _pit_depth_look(S):
    import validation_core as V
    import scene_plants as SP
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.clear('%d,%d,32,12' % (ox - 2, oz - 2), 'Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,32,12' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,32,12' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    def pit(x0, x1, z0=2, z1=4):
        return [(ox + x, oz + z) for x in range(x0, x1) for z in range(z0, z1 + 1)]
    flat = SP.on('pit_depth_flat')                    # planted: the three pits dug to one depth, so depth cannot read from the walls
    S.dig(pit(1, 4), 4 if flat else 2)
    S.dig(pit(6, 9), 4)
    S.dig(pit(11, 14), 4 if flat else 8)
    S.dig(pit(16, 22, 1, 6), 4)
    S.dig(pit(18, 20, 3, 4), 4)
    S.dig(pit(24, 27), 4)
    S.dig(pit(24, 27), 0, water_m=1.0)
    S.pawn('Colonist', (ox + 4, oz + 3), 'player')
    S.pawn('Colonist', (ox + 12, oz + 3), 'player')
    S.ticks(60)
    S.call('rimworld/screenshot_cell_rect', x=ox, z=oz, width=28, height=8, fileName='pit_depth_look')

    # rim squares: N = the north rim (the face the camera sees), S = the south rim, M = a middle square of a pit
    probe = {'p1N': (2, 4), 'p1S': (2, 2), 'p1M': (2, 3), 'p2N': (7, 4), 'p2S': (7, 2), 'p2M': (7, 3),
             'p3N': (12, 4), 'p3S': (12, 2), 'p3M': (12, 3), 'inN': (18, 4), 'wetN': (25, 4), 'wetM': (25, 3)}
    r = S.sc(PDL_WALLS, 'ProofPitDepthLook', ';'.join('%d,%d' % (ox + x, oz + z) for x, z in probe.values()))
    blind = not isinstance(r, str) or not r.startswith('PITLOOK')
    cells = {} if blind else {(int(c['x']) - ox, int(c['z']) - oz): c for c in _segs(r, 'PITCELL')}
    pawns = [] if blind else _segs(r, 'PITPAWN')
    got = {k: cells.get(v) for k, v in probe.items()}
    dug = not blind and all(got[k] is not None and got[k]['d'] > 0 for k in probe)
    detail = {'read': r[:300]}
    mono = False
    if dug:
        a, b, c = got['p1N'], got['p2N'], got['p3N']
        mono = (a['d'] < b['d'] < c['d'] and a['wall'] < b['wall'] < c['wall'] and a['shade'] < b['shade'] < c['shade']
                and a['floor'] > b['floor'] > c['floor'] > PDL_FLOOR_MIN and got['wetN']['lv'] > 0
                and got['wetN']['floor'] > PDL_FLOOR_MIN)
    S.row('PDL_depth_monotonic', mono, detail, unmeasured=not dug)
    nested = False
    if dug:
        a, b = got['p2N'], got['inN']
        # the inner cut sits deeper in absolute terms but drops the same from its rim: equal drop, equal wall
        nested = (b['d'] > a['d'] and b['d'] - b['n'] == a['d'] - a['n'] and abs(b['wall'] - a['wall']) < 1e-6)
    S.row('PDL_nested_equal_walls', nested, detail, unmeasured=not dug or got['inN']['d'] - got['inN']['n'] != got['p2N']['d'] - got['p2N']['n'])
    edge = False
    if dug:
        rims = [got[k] for k in ('p1S', 'p2S', 'p3S')]
        mids = [got[k] for k in ('p1M', 'p2M', 'p3M', 'wetM')]
        edge = (all(c['d'] > c['s'] for c in rims) and len({round(c['edge'], 6) for c in rims}) == 1 and rims[0]['edge'] > 0
                and all(c['d'] == c['s'] and c['edge'] == 0 for c in mids))
    S.row('PDL_uniform_edge_line', edge, detail, unmeasured=not dug)
    beside = [p for p in pawns if p['own'] == 0 and p['beside'] > 0]
    trapped = [p for p in pawns if p['own'] > 0]
    S.row('PDL_pawns_beside_and_trapped', len(beside) >= 1 and len(trapped) >= 1, dict(detail, pawns=pawns[:4]), unmeasured=blind or not pawns)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('PDL_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# sc_tank_gauges (FlowWorks 0.2.0 bar tank_side_shows_fill_and_liquid): tanks at empty, partial, and full holding
# water and tar across looks; screenshot beside ProofTankGauges state read.
TG_TANK = 'RimMandrake.FlowWorks.LiquidTypes.Building_LiquidTank'


def _tank_gauges(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,20,10' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,20,10' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,20,10' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    ops = [
        'RM_LiquidTank:%d,%d' % (ox + 2, oz + 2),   # empty
        'RM_LiquidTank:%d,%d' % (ox + 6, oz + 2),   # partial water
        'RM_LiquidTank:%d,%d' % (ox + 10, oz + 2),  # full water
        'RM_LiquidTank:%d,%d' % (ox + 14, oz + 2),  # partial tar
    ]
    S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    _set_tank(S, '%d,%d;RM_Liquid_FreshWater;80000' % (ox + 6, oz + 2))
    _set_tank(S, '%d,%d;RM_Liquid_FreshWater;160000' % (ox + 10, oz + 2))
    _set_tank(S, '%d,%d;RM_Liquid_Tar;80000' % (ox + 14, oz + 2))
    import scene_plants as SP
    if SP.on('gauge_off'):                           # planted: the tank gauge switched off (no fill drawn)
        S.setting('tankGaugeEnabled', False, 'RimMandrake.FlowWorks.Machinery.RM_MachinerySettings')
    S.ticks(60)
    S.call('rimworld/screenshot_cell_rect', x=ox, z=oz, width=18, height=6, fileName='tank_gauges')

    r = S.sc(TG_TANK, 'ProofTankGauges', 'probe')
    blind = not isinstance(r, str) or not r.startswith('TANKGAUGES')
    tot = None if blind else _num(r, 'total')
    matched = None if blind else _num(r, 'matched')
    empty = None if blind else _num(r, 'empty')
    partial = None if blind else _num(r, 'partial')
    full = None if blind else _num(r, 'full')
    S.row('TG_fill_matches_stock', not blind and (tot or 0) >= 4 and matched == tot, {'read': r}, unmeasured=blind)
    S.row('TG_empty_partial_full_seen', not blind and (empty or 0) >= 1 and (partial or 0) >= 1 and (full or 0) >= 1,
          {'read': r}, unmeasured=blind)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('TG_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# sc_two_liquids_one_network (FlowWorks 0.2.0 bar set_liquid_per_tank_and_outlet): one shared pipe network with a
# water tank and a chemfuel tank; each outlet gets only its chosen liquid and waits when its liquid is empty (never fuel).
MON_CLS = 'RimMandrake.FlowWorks.Machinery.RM_NetworkMonitor'


def _two_liquids_one_network(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,18,10' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,18,10' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,18,10' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    ops = ['RM_LiquidTank:%d,%d' % (ox + 2, oz + 2), 'RM_LiquidTank:%d,%d' % (ox + 8, oz + 2)]
    for x in range(ox + 2, ox + 12):
        ops.append('RM_UniversalPipe:%d,%d' % (x, oz + 2))
    ops.append('RM_SprinklerHead:%d,%d' % (ox + 11, oz + 2))
    S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    _set_tank(S, '%d,%d;RM_Liquid_FreshWater;40000' % (ox + 2, oz + 2))
    _set_tank(S, '%d,%d;RM_Liquid_Chemfuel;80000' % (ox + 8, oz + 2))
    import scene_plants as SP
    if SP.on('picker_off'):                          # planted: the per-end liquid choice switched off
        S.setting('liquidPickerEnabled', False, 'RimMandrake.FlowWorks.Machinery.RM_MachinerySettings')
    S.ticks(60)
    S.call('rimworld/screenshot_cell_rect', x=ox, z=oz, width=15, height=6, fileName='two_liquids_one_network')

    r = S.sc(MON_CLS, 'ProofTwoLiquids', 'probe')
    blind = not isinstance(r, str) or not r.startswith('TWOLIQUIDS')
    wait_ok = None if blind else _num(r, 'waitWhenEmpty')
    water_ok = not blind and 'waterPick=RM_Liquid_FreshWater' in r
    fuel_ok = not blind and 'fuelPick=RM_Liquid_Chemfuel' in r
    S.row('TLN_each_outlet_gets_own_liquid', water_ok and fuel_ok, {'read': r}, unmeasured=blind)
    S.row('TLN_empty_chosen_waits_not_fuel', not blind and wait_ok == 1, {'read': r}, unmeasured=blind)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('TLN_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# sc_network_panel (FlowWorks 0.2.0 bar monitor_opens_network_panel): a network with no monitor (panel closed),
# then a central monitor placed on the network (panel opens with stock, flows, and choices).
def _network_panel(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,16,10' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,16,10' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,16,10' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    ops = ['RM_LiquidTank:%d,%d' % (ox + 2, oz + 2)] + ['RM_UniversalPipe:%d,%d' % (x, oz + 2) for x in range(ox + 2, ox + 9)]
    S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    _set_tank(S, '%d,%d;RM_Liquid_FreshWater;40000' % (ox + 2, oz + 2))
    S.ticks(30)
    before = S.sc(MON_CLS, 'ProofNetworkPanel', 'before')

    import scene_plants as SP
    if not SP.on('panel_no_monitor'):                # planted: the monitor is never built
        S.call('jawa/build_batch', ops='RM_CentralMonitor:%d,%d' % (ox + 8, oz + 2), faction='player', wipeExisting=False)
    S.ticks(30)
    after = S.sc(MON_CLS, 'ProofNetworkPanel', 'after')
    S.call('rimworld/screenshot_cell_rect', x=ox, z=oz, width=12, height=6, fileName='network_panel')

    b_blind = not isinstance(before, str) or not before.startswith('NETPANEL')
    a_blind = not isinstance(after, str) or not after.startswith('NETPANEL')
    blind = b_blind or a_blind
    b_open = None if blind else _num(before, 'panelOpen')
    a_open = None if blind else _num(after, 'panelOpen')
    a_eps = None if blind else _num(after, 'endpoints')
    S.row('NP_closed_without_monitor', not blind and b_open == 0, {'before': before}, unmeasured=blind)
    S.row('NP_opens_with_monitor_and_lists_ends', not blind and a_open == 1 and (a_eps or 0) >= 2,
          {'after': after}, unmeasured=blind)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('NP_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# sc_fountain_loop (FlowWorks 0.2.0 bar fountain_runs_and_returns): all three fountain designs fed water from a
# pumped tank, ditch + intake return; jet rises with supply and stops at max head; total volume conserved.
FNT_CLS = 'RimMandrake.FlowWorks.Machinery.Building_RM_Fountain'


def _fountain_loop(S):
    import validation_core as V
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,20,12' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,20,12' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,20,12' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)

    ditch = [(ox + x, oz + 2) for x in range(4, 14)]
    S.dig(ditch, 2)
    battery = (ox + 3, oz + 4)
    sites = [(ox + x, oz + 3) for x in (6, 9, 12)]
    ops = [
        'Battery:%d,%d,0' % battery,
        'RM_LiquidTank:%d,%d' % (ox + 1, oz + 3),
        'RM_LiquidPump:%d,%d' % (ox + 3, oz + 3),
        'RM_PoolIntake:%d,%d' % (ox + 4, oz + 2),
        'RM_Fountain_TieredBowl:%d,%d' % (ox + 6, oz + 3),
        'RM_Fountain_SpoutPillar:%d,%d' % (ox + 9, oz + 3),
        'RM_Fountain_CairnSpring:%d,%d' % (ox + 12, oz + 3),
    ] + ['RM_UniversalPipe:%d,%d' % (x, oz + 3) for x in range(ox + 2, ox + 13)]
    S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    S.ticks(2)
    batteries = S.call('jawa/list_things', defName='Battery', rect='%d,%d,1,1' % battery).get('things') or []
    require(len(batteries) == 1 and batteries[0].get('id'), 'the fountain pump battery was not built')
    charge = S.call('jawa/battery_set', thing=batteries[0]['id'], mode='setPct', value=1.0)
    require((charge.get('storedEnergyPctAfter') or 0) >= 0.99, 'the fountain pump battery was not charged')
    tank = S.sc(NSP, 'ProofTank', '%d,%d;Store;RM_Liquid_FreshWater;60000' % (ox + 1, oz + 3))
    require(tank.startswith('TANK') and _num(tank, 'units') == 60000, 'the fountain stock was not staged')

    def wait_for_pump(x):
        powered = _poll_ticks(S, lambda: S.hp('pump:%d,%d' % (x, oz + 3)).get('powered'), 400)
        require(powered is not None, 'the fountain pump at x=%d did not power on' % x)
        S.ticks(300)

    def read_heads(phase):
        return [S.sc(FNT_CLS, 'ProofFountainHead', '%d,%d,%s' % (cell + (phase,))) for cell in sites]

    wait_for_pump(ox + 3)
    low = read_heads('low')
    S.call('jawa/build_batch', ops='RM_LiquidPump:%d,%d' % (ox + 4, oz + 3),
           faction='player', wipeExisting=False)
    wait_for_pump(ox + 4)
    high = read_heads('high')
    read_heads('setCap')
    S.ticks(300)
    capped_heads = read_heads('capped')
    reads = [[(_num(r, 'supply'), _num(r, 'head'), _num(r, 'cap')) if r.startswith('FOUNTAINHEAD ') else (None,) * 3
              for r in phase] for phase in (low, high, capped_heads)]
    seen = all(None not in row for phase in reads for row in phase)
    offered = seen and all(0 < a[0] < b[0] and c[0] == b[0] and abs(c[2] - 0.14) < 1e-5
                           for a, b, c in zip(*reads))
    S.row('FL_each_live_jet_rises_and_caps',
          offered and all(0 < a[1] < b[1] <= b[2] and b[1] > c[2] and 0 < c[1] <= c[2]
                          for a, b, c in zip(*reads)),
          {'low': low, 'high': high, 'capped': capped_heads}, unmeasured=not offered)
    S.shot('capped', (ox, oz), 16, 7)

    r = S.sc(FNT_CLS, 'ProofFountainLoop', 'probe')
    blind = not isinstance(r, str) or not r.startswith('FOUNTAINLOOP')
    spawned = None if blind else _num(r, 'spawned')
    rises = None if blind else _num(r, 'rises')
    capped = None if blind else _num(r, 'capped')
    conserved = None if blind else _num(r, 'conserved')
    S.row('FL_three_designs_and_head_cap', not blind and (spawned or 0) >= 3 and rises == 1 and capped == 1,
          {'read': r}, unmeasured=blind)
    S.row('FL_ditch_return_conserved', not blind and conserved == 1, {'read': r}, unmeasured=blind)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('FL_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


# sc_fountain_liquids (FlowWorks 0.2.0 bar fountain_liquid_reads_by_motion): the fountain staged on a pumped tank holding water,
# chemfuel, slime and tar in turn, then with motion switched off, then in a cold snap (a second fountain on water and a third on
# chemfuel, whose freezing points differ by 40 C). Each reading is the fountain as the MAP holds it: the liquid it jets, that liquid's
# motion kind, the mode it draws in and the temperature at its square. The verdicts are the scene's.
FLQ_LIQUIDS = (('RM_Liquid_FreshWater', 'WaterArc'), ('RM_Liquid_Chemfuel', 'ChemfuelFineSpray'),
               ('RM_Liquid_SlimeGreen', 'MucusClumpSplatter'), ('RM_Liquid_Tar', 'TarOozeSputter'))
FLQ_COLD = ('ColdSnap', 'DeepFreeze')        # sheet_overflow_proof COLD: measured 7.5 -> -2.4 C in 4,500 ticks (r5K, 2026-11-01)
# Game time the cold may take. Danger guarded: none (a fixed span). Measured need: the fountain's square fell 1.3 C a 500 ticks from 15 C and
# stood at 4.7 C after 3,700 ticks of ColdSnap + DeepFreeze (ArchSmall, 2026-12-07): water freezes at 0 C, so it needs longer than 6,000.
FLQ_COLD_TICKS = 24000


def _fountain_rig(S, ox, z, liquid):
    """tank | pump | pipe | fountain on row z, the pump's battery charged, the tank full of `liquid`; the fountain's cell."""
    ops = ['Battery:%d,%d,0' % (ox + 3, z + 1), 'RM_LiquidTank:%d,%d' % (ox + 1, z), 'RM_LiquidPump:%d,%d' % (ox + 3, z),
           'RM_Fountain_TieredBowl:%d,%d' % (ox + 6, z)] + ['RM_UniversalPipe:%d,%d' % (x, z) for x in range(ox + 2, ox + 6)]
    S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False)
    S.ticks(2)
    batteries = S.call('jawa/list_things', defName='Battery', rect='%d,%d,1,1' % (ox + 3, z + 1)).get('things') or []
    require(len(batteries) == 1 and batteries[0].get('id'), 'the fountain pump battery was not built')
    charge = S.call('jawa/battery_set', thing=batteries[0]['id'], mode='setPct', value=1.0)
    require((charge.get('storedEnergyPctAfter') or 0) >= 0.99, 'the fountain pump battery was not charged')
    _set_tank(S, '%d,%d;%s;60000' % (ox + 1, z, liquid))
    powered = _poll_ticks(S, lambda: S.hp('pump:%d,%d' % (ox + 3, z)).get('powered'), 400)
    require(powered is not None, 'the fountain pump at z=%d did not power on' % z)
    return (ox + 6, z)


def _fountain_read(S, cell, choose=None):
    r = S.sc(FNT_CLS, 'ProofFountainLiquids', '%d,%d%s' % (cell + ((';choose=' + choose) if choose else '',)))
    segs = _segs(r, 'FOUNTAINLIQUIDS') if r.startswith('FOUNTAINLIQUIDS') else []
    return (segs[0] if segs else None), r


def _fountain_liquids(S):
    import validation_core as V
    import scene_plants as SP
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,14,22' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,14,22' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,14,22' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)
    water, chem = FLQ_LIQUIDS[0][0], FLQ_LIQUIDS[1][0]
    f1 = _fountain_rig(S, ox, oz + 2, water)
    f2 = _fountain_rig(S, ox, oz + 8, water)
    f3 = _fountain_rig(S, ox, oz + 14, chem)
    _fountain_read(S, f3, chem)                          # a fountain is never fed a fuel the player did not choose
    S.ticks(300)

    # 1. the four liquids through the one fountain
    seq = []
    one = SP.on('fountain_one_liquid')                  # planted: the tank stays water whatever the scene asks for
    for liquid, kind in FLQ_LIQUIDS:
        stock = water if one else liquid
        _set_tank(S, '%d,%d;%s;60000' % (ox + 1, oz + 2, stock))
        _fountain_read(S, f1, stock)
        S.ticks(600)
        d, raw = _fountain_read(S, f1)
        seq.append((liquid, kind, d, raw))
        S.shot('liquid_' + liquid.split('_')[-1], (ox, oz), 10, 6)
    blind = any(d is None for _l, _k, d, _r in seq)
    motion = not blind and all(d['liquid'] == liq and d['kind'] == kind and d['mode'] == 'AnimatedMotion' and d['supply'] > 0
                               for liq, kind, d, _r in seq) and len({d['kind'] for _l, _k, d, _r in seq}) == 4
    S.row('FLQ_distinct_liquid_motion', motion, {'reads': [r for _l, _k, _d, r in seq]}, unmeasured=blind)

    # 2. motion switched off: the painted picture; back on: the motion
    painted = None
    if not SP.on('fountain_motion_stays_on'):           # planted: the switch is left on
        S.setting('fountainMotionEnabled', False, MACH)
    S.ticks(300)
    off, off_raw = _fountain_read(S, f2)
    S.setting('fountainMotionEnabled', True, MACH)
    S.ticks(60)
    on, on_raw = _fountain_read(S, f2)
    # 3. cold: water freezes at 0 C, chemfuel at -40 C: at one temperature the one is ice and the other still runs
    started = [_soft(S, 'jawa/game_condition', action='start', condition=n, durationTicks=FLQ_COLD_TICKS + 2000) for n in FLQ_COLD]
    cold = None
    try:
        waited = 0
        while (_fountain_read(S, f2)[0] or {}).get('ambient', 99) > -1:
            if waited >= FLQ_COLD_TICKS:
                waited = None
                break
            S.ticks_fed(1000, chunk=1000)
            waited += 1000
        S.ticks(600)
        w, w_raw = _fountain_read(S, f2)
        c, c_raw = _fountain_read(S, f3)
        cold = (waited, w, w_raw, c, c_raw)
    finally:
        for n in FLQ_COLD:
            _soft(S, 'jawa/game_condition', action='end', condition=n)
    ok_motion_off = off is not None and on is not None and off['mode'] == 'PaintedFallback' and on['mode'] == 'AnimatedMotion'
    ok_cold = bool(cold and cold[0] is not None and cold[1] and cold[3] and cold[1]['mode'] == 'FrozenIce'
                   and cold[3]['mode'] == 'AnimatedMotion' and cold[1]['ambient'] <= 0 and cold[3]['freezeC'] < cold[1]['ambient'])
    S.row('FLQ_freeze_and_painted_fallback', ok_motion_off and ok_cold,
          {'off': off_raw, 'on': on_raw, 'cold': (cold[2], cold[4]) if cold else None},
          unmeasured=off is None or on is None or not cold or cold[1] is None or cold[3] is None or cold[0] is None)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('FLQ_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


CONV_CLS = 'RimMandrake.FlowWorks.RM_ConversionProof'
SWO_TICKS = 600


def _switch_segments(txt):
    """'SWITCHES count=N|Full.Type: a=1,b=0|...' -> {(full type, field): 0|1}."""
    out = {}
    for seg in str(txt).split('|')[1:]:
        typ, _, fields = seg.partition(': ')
        for f in fields.split(','):
            if '=' in f:
                k, v = f.split('=', 1)
                out[(typ, k)] = int(v)
    return out


def _every_switch_off(S):
    import validation_core as V
    import scene_plants as SP
    tap = V.tap_start(S.B)
    ox, oz = O[0] + 4, O[1] + 4
    S.call('jawa/destroy_batch', rects='%d,%d,12,10' % (ox - 2, oz - 2), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,12,10' % (ox - 2, oz - 2))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,12,10' % (ox - 2, oz - 2))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)
    fountain = _fountain_rig(S, ox, oz + 2, 'RM_Liquid_FreshWater')
    tank = (ox + 1, oz + 2)
    arg = '%d,%d;%d,%d' % (tank + fountain)
    _fountain_read(S, fountain, 'RM_Liquid_FreshWater')

    def work():
        r = S.sc(CONV_CLS, 'ProofSwitchWork', arg)
        return (_segs(r, 'SWITCHWORK')[0] if r.startswith('SWITCHWORK') else None), r

    # control: with the switches as shipped the rig does work (the tank is spent into the fountain), or an off reading proves nothing
    S.ticks(SWO_TICKS)
    run0, raw0 = work()
    S.ticks(SWO_TICKS)
    run1, raw1 = work()
    listing = S.sc(CONV_CLS, 'ProofSwitchList', 'map')
    before = _switch_segments(listing) if listing.startswith('SWITCHES') else {}
    flipped = 0
    try:
        for (typ, name), v in sorted(before.items()):
            if SP.on('switch_left_on'):                                     # planted: no switch goes off (a switch that stops no work)
                continue
            S.setting(name, False, typ)
            flipped += 1
        S.ticks(60)
        off0, off_raw0 = work()
        S.ticks(SWO_TICKS)
        off1, off_raw1 = work()
    finally:
        S.restore_settings()
    S.ticks(SWO_TICKS)
    back, back_raw = work()
    after = _switch_segments(S.sc(CONV_CLS, 'ProofSwitchList', 'map'))
    controlled = run0 is not None and run1 is not None and run1['tankUnits'] < run0['tankUnits'] and run1['supply'] > 0
    reads = None not in (off0, off1, back)
    still = reads and (off1['tankUnits'] < off0['tankUnits'] or off1['supply'] > 0 or off1['vfeRule'] == 1)
    S.row('SWO_all_off_no_work', controlled and reads and (flipped > 0 or SP.on('switch_left_on')) and not still,
          {'flipped': flipped, 'control': (raw0, raw1), 'off': (off_raw0, off_raw1)},
          unmeasured=not controlled or not reads or (flipped == 0 and not SP.on('switch_left_on')))
    resumed = reads and back['tankUnits'] < off1['tankUnits'] and back['supply'] > 0
    S.row('SWO_defaults_restored', bool(before) and after == before and bool(resumed),
          {'restored_same_as_shipped': after == before, 'back': back_raw}, unmeasured=not before or not reads)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('SWO_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


RAID_CLS = 'RimMandrake.FlowWorks.RM_RaiderTrench'


RAID_STAGE_ONLY = [False]     # --stage-only: build and read the cast, then stop before any raid (raids may stay paused)
RAID_TRENCH_DZ = -8           # the covered trench: a row of TR_LEN squares this far south of the moat, on the raiders' bank


def _raid_stage(S):
    """The cast sc_raid_finds_its_way's raiders meet, staged with no raid call (the set-down judge, 2026-12-15: "Staging the
    moat, the pit with a fallen raider, the covered trench and the island with a winch needs no raid call"): the moat ring
    round the plot, its drawbridge lowered with the winch on the island and the drain pit beside it (_moat_stage, raiders
    False: no hostile walks); one hostile downed in the drain pit (no bleeding); a trench south of the moat under TRAP_COVER
    lids. Each piece is read back into a RAID_STAGE_* row and the whole is captured. -> G."""
    G = _moat_stage(S, raised=False, raiders=False)
    fac = _isl_hostile_faction(S)
    fallen_at = G['pit'][len(G['pit']) // 2]
    fallen = S.pawn(MOAT_KIND, fallen_at, fac)
    S.call('jawa/pawn_force_incapacitate', pawn=fallen, action='downed', allowBleedingWounds=False)
    trench = _line(O[0], O[1] + RAID_TRENCH_DZ, TR_LEN)
    S.dig(trench, TR_NOTCHES)
    S.call('jawa/build_batch', ops=';'.join('%s:%d,%d' % ((TRAP_COVER,) + c) for c in trench), faction='player',
           wipeExisting=False)
    # the clock's default stop rule removes every hostile (site_recover): the fallen raider is waived like a fired raid's
    prior, S.B.stop_on = S.B.stop_on, RAID_STOP_ON
    try:
        S.ticks(2)
    finally:
        S.B.stop_on = prior
    leaf = _moat_leaf(S, G)
    S.row('RAID_STAGE_island_winch', leaf.get('progress') == '0' and leaf.get('winch') == 'True',
          {'leaf': leaf, 'winch': G['winch'], 'plot': [O[0] + MOAT_W, O[1] + MOAT_W, MOAT_PLOT]})
    down = next((p for p in S.call('jawa/list_pawns', faction='hostile').get('pawns') or [] if p.get('id') == fallen), None)
    S.row('RAID_STAGE_fallen_in_pit', bool(down) and down.get('downed') is True and (down.get('x'), down.get('z')) in set(G['pit']),
          {'pawn': fallen, 'faction': fac, 'read': down, 'pit': [G['pit'][0], G['pit'][-1]]}, unmeasured=down is None)
    lids = [S.sc(EXC, 'ProofCover', '%d,%d' % c) for c in trench]
    S.row('RAID_STAGE_trench_covered', all('covered=True' in t for t in lids),
          {'trench': [trench[0], trench[-1]], 'covered': sum('covered=True' in t for t in lids), 'of': len(trench), 'first': lids[:1]})
    S.shot('raid_stage', (O[0] - 1, O[1] + RAID_TRENCH_DZ - 1), MOAT_N + 10, MOAT_N - RAID_TRENCH_DZ + 2)
    return G


def _raid_finds_its_way(S):
    """sc_raid_finds_its_way (FlowWorks 0.2.0 raiders_find_their_own_way, Kind B, budget 2400 ticks, x_of_y 2/3):
    traces storyteller raiders' own jobs against a moat, a pit with a fallen raider, a covered trench, and
    an island with a drawbridge winch — zero scripted orders. Waits for raid_pause.py show to lift before live runs;
    --stage-only stages and reads the cast (_raid_stage) and stops, so the cast is proven while raids stay paused."""
    import validation_core as V
    _raid_stage(S)
    if RAID_STAGE_ONLY[0]:
        return
    tap = V.tap_start(S.B)
    prior, S.B.stop_on = S.B.stop_on, RAID_STOP_ON   # the storyteller's raiders and the fallen one are the scene's subject
    try:
        S.ticks(600)
    finally:
        S.B.stop_on = prior
    r = S.sc(RAID_CLS, 'ProofRaidChoices', 'probe')
    blind = not isinstance(r, str) or not r.startswith('RAIDCHOICES')
    raiders = None if blind else _num(r, 'raiders')
    swim = None if blind else _num(r, 'swim')
    ladder = None if blind else _num(r, 'ladder')
    chop = None if blind else _num(r, 'chop')
    jump = None if blind else _num(r, 'jump')
    winch = None if blind else _num(r, 'winch')
    cover_safe = None if blind else _num(r, 'coverSafe')
    cover_cage = None if blind else _num(r, 'coverCage')
    no_raid = blind or (raiders or 0) <= 0
    traced = sum(1 for v in (swim, ladder, chop, jump, winch, cover_safe) if (v or 0) > 0)
    S.row('RAID_own_jobs_traced', not no_raid and traced >= 1, {'read': r, 'traced': traced}, unmeasured=no_raid)
    S.row('RAID_no_cage_cover', not no_raid and (cover_cage or 0) == 0, {'read': r}, unmeasured=no_raid)
    errs = [e for e in tap.since() if str(e.get('Level', '')).lower() in ('error', 'exception')]
    S.row('RAID_no_new_error_line', not errs, {'count': len(errs), 'lost': tap.lost}, unmeasured=tap.lost > 0)


def _vacuous(v):
    """A read that cannot carry a verdict: nothing, a REFUSED reply, or every field empty/zero. Its row is UNMEASURED."""
    if v is None or (isinstance(v, str) and (not v.strip() or 'REFUSED' in v)):
        return True
    if isinstance(v, (tuple, list)):
        return not v or any(_vacuous(x) for x in v if isinstance(x, str) or x is None) or not any(v)
    return False


def _litres(readout):
    """'OK Hole 2 m · Water 1.00 m (2,000 L)' -> 2000.0; an 'OK Hole' line with no Water part -> 0.0; anything else None."""
    import re
    if not isinstance(readout, str) or not readout.startswith('OK Hole'):
        return None
    m = re.search(r'Water\s+[\d.]+\s*m\s*\(([\d,.]+)\s*L\)', readout)
    return float(m.group(1).replace(',', '')) if m else (None if 'Water' in readout else 0.0)


FW_MARKS = ('flowworks', 'rm_fluid', 'rm_mapcomponent_excavation', 'rm_liquid')   # a journal entry that names FlowWorks


def _walk_kit(S):
    """The walk's map and its reads, shared by sc_walk (his walk) and its three split scenes: the cells, the journal tap
    opened at scene start, the pond's litres, the state digest and pays() (a row: the pond's litres fell and the cells it
    paid into are wet)."""
    import types
    import validation_core as V
    K = types.SimpleNamespace(tap=V.tap_start(S.B))
    K.pond = [(O[0] - 4 + i, O[1] - 1 + j) for i in range(3) for j in range(3)]
    K.swim = [(O[0] + 2 + i, O[1] - 6 + j) for i in range(3) for j in range(3)]      # apart from the pond, moat and fuel pit
    K.fuel_pit = [(O[0] + 2 + i, O[1] + 4 + j) for i in range(3) for j in range(3)]
    K.moat3 = _line(O[0] - 14, O[1], 10)                                               # west of the pond, joins (O-4, O)
    moat = _line(O[0] - 1, O[1], 21)
    K.moat1, K.moat2 = moat[:10], moat[10:]
    keys = ('excavatedCellCount', 'superdeepCellCount', 'bodyCount', 'activeFluid')

    def litres():
        return _litres(S.sc(NSP, 'ProofReadout', '%d,%d' % (O[0] - 3, O[1])))

    def digest():
        e = S.call('jawa/flowworks_engine_state')
        return tuple(e.get(k) for k in keys) + (S.sc(FLUIDID, 'ProofCensus').split('|')[0].strip(), litres())

    def pays(rid, p_before, cells):
        p_after, wet = litres(), S.dl(cells)
        bad = _vacuous((p_before,)) or p_after is None or None in wet
        S.row(rid, not bad and p_after < p_before and any(wet), (p_before, p_after, wet), unmeasured=bad)
        return p_after
    K.litres, K.digest, K.pays = litres, digest, pays
    return K


def _walk_log_row(S, K, tag):
    """WALK_log_clean: no warning or error naming FlowWorks since the scene's tap opened, on a journal proven live and read
    without a gap (a lost or dead journal is UNMEASURED, never clean)."""
    import validation_core as V
    tap = K.tap
    alive = V.log_alive(S.B, tag).get('alive')
    ours = [str(x.get('Message', ''))[:160] for x in tap.since() if any(k in str(x.get('Message', '')).lower() for k in FW_MARKS)]
    S.row('WALK_log_clean', not ours, {'flowworks_lines': ours[:5], 'lost': tap.lost, 'alive': alive, 'gaps': tap.gaps[:3],
          'warn_plus_all_mods': len(tap.entries)}, unmeasured=bool(tap.lost) or not alive)


def _walk(S):
    """sc_walk on his full list. The bar: state digests match across a mid-way reload (control: a pre-fill reload differs);
    the pond pays again after the reload and an off/on of the master switch; no leftovers; the log clean (FlowWorks lines).
    Stage 6 visit 1 (RIMMANDRAKE_FINISH_FLOWWORKS_WALK_SCENE_HALF_THE_BAR_UNASKED): the draft compared 'stock'/'cells', keys
    engine_state never returns (None == None passed); and depthEngineEnabled snaps at game load unless depthEngineLiveForTests
    is set, so its off/on never stopped anything. Every row below refuses a vacuous read (UNMEASURED, never PASS).
    Holder run-1794816885 added the bar's swimmer (one in 2 m of water at the mid-way save, read again after the reload: same
    cell, still in deep water; "the swimmers stand on the bed" is its red) and its second order on the same map (chemfuel
    into its own pit first, then the pond drained into a third moat). Not here: prisoners at the save, the wetted garden
    (moved to 0.2.0), and a PUMPED chemfuel fill (the scene pours it through ProofFillWithFluid)."""
    K = _walk_kit(S)
    tap, pond, swim, fuel_pit, moat1, moat2, moat3 = K.tap, K.pond, K.swim, K.fuel_pit, K.moat1, K.moat2, K.moat3
    litres, digest, pays = K.litres, K.digest, K.pays

    S.setting('depthEngineLiveForTests', True)        # the off/on below must reach the running engine, not the next load
    S.dig(pond, 4); S.fill(pond, 2.0, WATER)
    S.dig(swim, 4); S.fill(swim, 2.0, WATER)          # brim-full 2 m: deep enough to swim (>= 1.8 m), a bank to leave by
    p0 = litres()
    S.dig(moat1, 4); S.pulse(40)
    pays('WALK_pond_pays', p0, moat1)

    swimmer = S.pawn('Colonist', swim[4], 'player')
    a = digest()
    if S.save_mid is None:
        S.row('WALK_reload_digest_matches', False, 'no mid-way save hook passed to the scene', unmeasured=True)
        S.row('WALK_swimmer_survives_reload', False, 'no mid-way save hook passed to the scene', unmeasured=True)
    else:
        r0 = _ph_read(S, swimmer)
        k0, t0 = _ph_swim(S, swimmer, swim)
        S.save_mid(); S.ticks(600); S.load_mid()
        b = digest()
        S.row('WALK_reload_digest_matches', a == b, (a, b), unmeasured=_vacuous(a) or _vacuous(b))
        r1 = _ph_read(S, swimmer)
        k1, t1 = _ph_swim(S, swimmer, swim)
        afloat = bool(k0) and k0.get('deepCell') == 'True'
        S.row('WALK_swimmer_survives_reload', afloat and bool(k1) and bool(r1) and r1['cell'] == r0['cell']
              and k1.get('deepCell') == 'True' and k1.get('water') == k0.get('water'),
              {'before': (r0 and r0['cell'], t0), 'after': (r1 and r1['cell'], t1)},
              unmeasured=not afloat or r0 is None or _vacuous(b))
        S.again()                                      # the control: the scene-begin save, made before the fill
        c = digest()
        S.row('WALK_control_prefill_reload_differs', c != a, (c, a), unmeasured=_vacuous(a) or c[0] is None)
        S.load_mid()
        S.setting('depthEngineLiveForTests', True)     # a load does not reset a static, but say it again after one

    a2 = digest()
    S.setting('depthEngineEnabled', False); S.ticks(600); S.setting('depthEngineEnabled', True); S.ticks(600)
    b2 = digest()
    S.row('WALK_toggle_off_on_digest_matches', a2 == b2, (a2, b2), unmeasured=_vacuous(a2) or _vacuous(b2))

    # the switch took: off, a dry moat dug onto the wet one stays dry and the pond keeps its stock through two pulse intervals
    p2 = litres()
    S.setting('depthEngineEnabled', False)
    S.dig(moat2, 4); S.ticks(600)
    held, p_off = S.dl(moat2), litres()
    bad = None in held or _vacuous((p2,)) or p_off is None
    S.row('WALK_switch_off_holds_water', not bad and not any(held) and p_off == p2, (p2, p_off, held), unmeasured=bad)
    S.setting('depthEngineEnabled', True); S.ticks(600); S.pulse(40)
    pays('WALK_pond_pays_again', p2, moat2)

    # no leftovers: every wet cell carries its fluid, water is the only fluid, and the bodies are the ones before the switch
    e, census = S.call('jawa/flowworks_engine_state'), S.sc(FLUIDID, 'ProofCensus')
    import re
    m = re.search(r'unrecorded (\d+) \| fluids \[([^\]]*)\]', census)
    bad = m is None or e.get('bodyCount') is None or a2[2] is None
    S.row('WALK_no_leftovers', not bad and m.group(1) == '0' and m.group(2) == WATER and e.get('bodyCount') == a2[2],
          (census, e.get('bodyCount'), a2[2]), unmeasured=bad)

    # the second order, on this same map (its false pass is "the repeat runs on a fresh map"): chemfuel first, into its own
    # pit, then the water drained after; the fuel keeps its stock, the pond pays a third time, the census holds exactly
    # water and chemfuel with every wet cell recorded
    S.walk(swimmer, (O[0] + 6, O[1] - 5), 600)        # out of the swim pool before the long run (not a row)
    S.dig(fuel_pit, 4); S.fill(fuel_pit, 1.0, FUEL); S.pulse(10)
    f0, p3 = S.dl(fuel_pit), litres()
    S.dig(moat3, 4); S.pulse(40)
    pays('WALK_second_order_pond_pays', p3, moat3)
    f1 = S.dl(fuel_pit)
    bad = None in f0 or None in f1 or not any(f0)
    S.row('WALK_second_order_fuel_holds', not bad and all(abs(x - y) <= 1e-6 for x, y in zip(f0, f1)), (f0, f1),
          unmeasured=bad)
    census2 = S.sc(FLUIDID, 'ProofCensus')
    m2 = re.search(r'unrecorded (\d+) \| fluids \[([^\]]*)\]', census2)
    fl = None if m2 is None else {x.strip() for x in m2.group(2).split(',') if x.strip()}
    S.row('WALK_second_order_no_leftovers', m2 is not None and m2.group(1) == '0' and fl == {WATER, FUEL}, census2,
          unmeasured=m2 is None)

    _walk_log_row(S, K, 'sc_walk')


# sc_walk split in three (RIMMANDRAKE_SHRINK_FLOWWORKS_SCENES_HUNG_BRIDGE_RAN_27_TIMES, design/specs/2026-11-24-oversized-
# scenes/table.md section 1: about eight claims in one scene, 11 runs and 3 not passed). Each scene stages only what its claim
# reads, on the FlowWorks tier list; no row reads another mod. The rows keep sc_walk's ids and logic (_walk_kit), so a fault
# that turned an sc_walk row red turns the same row red here (selftest_walk_scene.py).
WALK_RELOAD_GAP = 60     # ticks between the mid-way save and its load: the save must survive game time, not only a reload


def _walk_reload(S):
    """sc_walk_reload: a save and reload keep the pond and the swimmer. Dig and fill the pond and the swim pool, put a
    swimmer in 2 m of water, save, 60 ticks, load: the state digest is equal and the swimmer is in the same cell, still in
    deep water. Control: the scene-begin save (made before the fill) differs."""
    K = _walk_kit(S)
    S.setting('depthEngineLiveForTests', True)
    S.dig(K.pond, 4); S.fill(K.pond, 2.0, WATER)
    S.dig(K.swim, 4); S.fill(K.swim, 2.0, WATER)
    S.pulse(5)
    swimmer = S.pawn('Colonist', K.swim[4], 'player')
    a = K.digest()
    if S.save_mid is None:
        for rid in ('WALK_reload_digest_matches', 'WALK_swimmer_survives_reload', 'WALK_control_prefill_reload_differs'):
            S.row(rid, False, 'no mid-way save hook passed to the scene', unmeasured=True)
    else:
        r0 = _ph_read(S, swimmer)
        k0, t0 = _ph_swim(S, swimmer, K.swim)
        S.save_mid(); S.ticks(WALK_RELOAD_GAP); S.load_mid()
        b = K.digest()
        S.row('WALK_reload_digest_matches', a == b, (a, b), unmeasured=_vacuous(a) or _vacuous(b))
        r1 = _ph_read(S, swimmer)
        k1, t1 = _ph_swim(S, swimmer, K.swim)
        afloat = bool(k0) and k0.get('deepCell') == 'True'
        S.row('WALK_swimmer_survives_reload', afloat and bool(k1) and bool(r1) and r1['cell'] == r0['cell']
              and k1.get('deepCell') == 'True' and k1.get('water') == k0.get('water'),
              {'before': (r0 and r0['cell'], t0), 'after': (r1 and r1['cell'], t1)},
              unmeasured=not afloat or r0 is None or _vacuous(b))
        S.again()                                      # the control: the scene-begin save, made before the fill
        c = K.digest()
        S.row('WALK_control_prefill_reload_differs', c != a, (c, a), unmeasured=_vacuous(a) or c[0] is None)
    _walk_log_row(S, K, 'sc_walk_reload')


def _walk_switch(S):
    """sc_walk_switch: off and on leaves the water alone, and the switch reaches the running engine. The pond pays its
    first moat (the instrument sees a draw); off then on, the digest is equal; off, a dry moat dug onto the wet one stays
    dry for 600 ticks and the pond keeps its litres; on, the pond pays it; no leftover fluid."""
    import re
    K = _walk_kit(S)
    S.setting('depthEngineLiveForTests', True)        # the off/on must reach the running engine, not the next load
    # HELD for the run: the 0.2.0 canal film (bar canal_film_crops_drink) wets the banks from wet dug squares by design and
    # debits the water it wets while the engine runs, so no digest of litres is equal across 600 ticks on (visit 1
    # 2026-12-07 on ArchBig: 1895 L then 1864 L across off/on). The claim is the depth engine's switch, not the film.
    S.setting('canalFilmEnabled', False, SHEET_SET)
    S.dig(K.pond, 4); S.fill(K.pond, 2.0, WATER)
    p0 = K.litres()
    S.dig(K.moat1, 4); S.pulse(40)
    K.pays('WALK_pond_pays', p0, K.moat1)
    a2 = K.digest()
    S.setting('depthEngineEnabled', False); S.ticks(600); S.setting('depthEngineEnabled', True); S.ticks(600)
    b2 = K.digest()
    S.row('WALK_toggle_off_on_digest_matches', a2 == b2, (a2, b2), unmeasured=_vacuous(a2) or _vacuous(b2))
    p2 = K.litres()
    S.setting('depthEngineEnabled', False)
    S.dig(K.moat2, 4); S.ticks(600)
    held, p_off = S.dl(K.moat2), K.litres()
    bad = None in held or _vacuous((p2,)) or p_off is None
    S.row('WALK_switch_off_holds_water', not bad and not any(held) and p_off == p2, (p2, p_off, held), unmeasured=bad)
    S.setting('depthEngineEnabled', True); S.ticks(600); S.pulse(40)
    K.pays('WALK_pond_pays_again', p2, K.moat2)
    e, census = S.call('jawa/flowworks_engine_state'), S.sc(FLUIDID, 'ProofCensus')
    m = re.search(r'unrecorded (\d+) \| fluids \[([^\]]*)\]', census)
    bad = m is None or e.get('bodyCount') is None or a2[2] is None
    S.row('WALK_no_leftovers', not bad and m.group(1) == '0' and m.group(2) == WATER and e.get('bodyCount') == a2[2],
          (census, e.get('bodyCount'), a2[2]), unmeasured=bad)
    _walk_log_row(S, K, 'sc_walk_switch')


def _walk_second_order(S):
    """sc_walk_second_order: fuel first, then water, works. Chemfuel poured into its own pit first, then the pond drained
    into a moat: the pond pays, the fuel keeps its stock, and the census holds exactly water and chemfuel with every wet
    cell recorded."""
    import re
    K = _walk_kit(S)
    S.setting('depthEngineLiveForTests', True)
    S.dig(K.pond, 4); S.fill(K.pond, 2.0, WATER)
    S.dig(K.fuel_pit, 4); S.fill(K.fuel_pit, 1.0, FUEL); S.pulse(10)
    f0, p3 = S.dl(K.fuel_pit), K.litres()
    S.dig(K.moat3, 4); S.pulse(40)
    K.pays('WALK_second_order_pond_pays', p3, K.moat3)
    f1 = S.dl(K.fuel_pit)
    bad = None in f0 or None in f1 or not any(f0)
    S.row('WALK_second_order_fuel_holds', not bad and all(abs(x - y) <= 1e-6 for x, y in zip(f0, f1)), (f0, f1),
          unmeasured=bad)
    census2 = S.sc(FLUIDID, 'ProofCensus')
    m2 = re.search(r'unrecorded (\d+) \| fluids \[([^\]]*)\]', census2)
    fl = None if m2 is None else {x.strip() for x in m2.group(2).split(',') if x.strip()}
    S.row('WALK_second_order_no_leftovers', m2 is not None and m2.group(1) == '0' and fl == {WATER, FUEL}, census2,
          unmeasured=m2 is None)
    _walk_log_row(S, K, 'sc_walk_second_order')


# RIMMANDRAKE_REBUILD_FLOWWORKS_GARDEN_SCENE_MACHINES_NEVER_PIPED (visit 1, 2026-11-15): the draft spawned drill, pump, head,
# tank and faucet side by side with no pipe between them (nothing could fill the tank), ran one 60,000-tick advance on a colony
# nobody fed (the governor stopped at tick 480 on "starving"), and read only the tank: it had no converter or still, so none
# of the five owed blind-challenge cases nor the planted faults CALLER_CONV_DROPS_CLIPPED, CALLER_SPR_SPRAYS_WITHOUT_PUMP and
# DEF_STILL_RATE_TENFOLD could turn a row red. Now: five separate nets, each in the layout a live walk proved (tank, one
# unbroken pipe run, the pump and every machine built OVER the pipe: sprinkler_live.py's docstring), and a drill pouring into
# its dug outlet (a drill writes the cell it faces, never a pipe); one 60,000-tick window in governed 2,500-tick chunks (one
# sprinkler pulse each) with the colonists fed between chunks; every row UNMEASURED when its read is vacuous.
#   W  garden: tank, pump, head over potatoes             -> GARDEN_head_draws_its_net (spr_net_draw)
#   P  the same head with no pump on its net              -> GARDEN_no_pump_no_spray (CALLER_SPR_SPRAYS_WITHOUT_PUMP)
#   F  tank, pipe, faucet; a thirsty colonist beside it   -> GARDEN_faucet_drinks_from_its_tank (bottle_jobs: the faucet half)
#   C  toxic tank, drip filter, fresh tank                -> GARDEN_filter_keeps_its_rate (CONVERTER_RATE_REMAINDER_EATEN_BY_
#                                                            THE_CAP, CALLER_CONV_DROPS_CLIPPED)
#   S  salt tank, sun-pan still, fresh tank, open sky     -> GARDEN_still_within_its_def_rate (DEF_STILL_RATE_TENFOLD)
#   D  drill, its dug outlet, a set subsurface yield      -> GARDEN_drill_pours_its_yield, GARDEN_drill_charges_what_landed
#   Y  walled 5x5 yard, 3 cm poured at its centre         -> GARDEN_walled_yard_lies_level (SHEET_DRY_ISLAND_UNDER_A_POOL)
# Not here: bottle fill/empty/wash jobs and material choice (the faucet drink is the only bottle_jobs half staged); the
# subsurface survey roll (the scene SETS the yield, so it proves the pour, not which maps hold what).
GARDEN_W = 60000                       # ticks: 240 rare ticks, the converter's two-batch margin (selftest_garden_scene.py)
GARDEN_CHUNK = 2500                    # one sprinkler pulse (sprinkler_live.PULSE); colonists fed between chunks
CONV_MULT = 4.1                        # converterRateMultiplier for the scene (shipped slider 0.1..5): 820 units a rare tick
                                       # for the filter, so 6,000-unit batches leave a remainder each time (at 1.0 they divide
                                       # exactly and a caller dropping the clipped income could not show)
FILTER = dict(per=4800 * 10 / 240.0, inp=6000, out=2000)    # RM_DripFilter, ToxicWater filter step 600 L -> 200 L
STILL = dict(per=6000 * 10 / 240.0, inp=4000, out=2000)     # RM_SunPanStill, SaltWater distill 400 L -> 200 L
SPR_UNITS_PER_CELL = 5                 # sprinkler_live.UNITS_PER_CELL
DRILL_PER_CYCLE = 0.3                  # drillUnitsPerCycle: part levels, so a whole-level charge would burn the rest
MACH = 'RimMandrake.FlowWorks.Machinery.RM_MachinerySettings'
SHEET, SHEET_SET = 'RimMandrake.FlowWorks.Sheet.RM_SheetProofs', 'RimMandrake.FlowWorks.Sheet.RM_SheetSettings'
FRESH, TOXIC, SALT = 'RM_Liquid_FreshWater', 'RM_Liquid_ToxicWater', 'RM_Liquid_SaltWater'


def _conv_batches(rare, per, inp, keep=True, a0=0.0):
    """Batches a converter with ample input and room runs in `rare` rare ticks: CompLiquidConverter.CompTickRare's budget
    (one candidate; CapAccrued, ClippedIncome, AccruedAfterPick). keep=False is the planted CALLER_CONV_DROPS_CLIPPED."""
    acc, n = a0, 0
    for _ in range(rare):
        acc += per
        cap = min(acc, per + inp if per > inp else inp)
        clipped = max(0.0, min(acc - cap, per))
        acc = cap
        k = int(acc // inp)
        if k > 0:
            acc -= k * inp
            acc += clipped if keep else 0.0
            n += k
    return n


def _conv_window(dt, c, mult):
    """[lo, hi] batches a healthy converter may run in dt ticks (one rare tick of phase either way; up to one budget
    accrued before the fill)."""
    per, r = c['per'] * mult, int(dt // 250)
    return _conv_batches(max(r - 1, 0), per, c['inp']), _conv_batches(r + 1, per, c['inp'], a0=per + 1)


def _num(txt, key):
    import re
    m = re.search(r'\b%s=(-?[\d.Ee+-]+)' % key, txt or '')
    return float(m.group(1)) if m else None


def _garden(S, nets='WPFCSDY', chunks=GARDEN_W // GARDEN_CHUNK):
    """sc_garden on every net (his look), or the nets a support scene names: the layout, each tool call and each row are
    the same ones whichever nets are staged, so a support reads its rows exactly as sc_garden did."""
    ox, oz = O
    W, P, F, Cn, St = (ox, oz), (ox, oz + 6), (ox, oz + 12), (ox, oz + 18), (ox, oz + 24)
    D, Y = (ox + 16, oz), (ox + 16, oz + 10)
    S.call('jawa/destroy_batch', rects='%d,%d,30,32' % (ox - 4, oz - 6), categories='Building,Plant,Item,Filth')
    S.call('jawa/set_terrain_batch', ops='Soil:%d,%d,30,32' % (ox - 4, oz - 6))
    S.call('jawa/set_roof_batch', ops='None:%d,%d,30,32' % (ox - 4, oz - 6))
    S.call('jawa/weather_set', weather='Clear', lockWeather=True)     # the still needs sun; the reload drops the lock
    if 'C' in nets or 'S' in nets:
        S.setting('converterRateMultiplier', CONV_MULT, typ=MACH)
    if 'D' in nets:
        S.setting('drillUnitsPerCycle', DRILL_PER_CYCLE)
    if 'Y' in nets:
        S.setting('sheetOverflowEnabled', True, typ=SHEET_SET)

    def build(ops, **kw):
        return S.call('jawa/build_batch', ops=';'.join(ops), faction='player', wipeExisting=False, **kw)

    def pipe(at, n):
        return ['RM_UniversalPipe:%d,%d' % (at[0] + i, at[1]) for i in range(2, 2 + n)]

    part = {'W': ['RM_LiquidTank:%d,%d' % W] + pipe(W, 5), 'P': ['RM_LiquidTank:%d,%d' % P] + pipe(P, 4),
            'F': ['RM_LiquidTank:%d,%d' % F] + pipe(F, 4),
            'C': ['RM_LiquidTankTall:%d,%d' % Cn] + pipe(Cn, 5) + ['RM_LiquidTank:%d,%d' % (Cn[0] + 7, Cn[1])],
            'S': ['RM_LiquidTankTall:%d,%d' % St] + pipe(St, 6) + ['RM_LiquidTank:%d,%d' % (St[0] + 8, St[1])]}
    build([op for k in 'WPFCS' if k in nets for op in part[k]])
    mach = {'W': ['RM_LiquidPump:%d,%d' % (W[0] + 3, W[1]), 'RM_SprinklerHead:%d,%d' % (W[0] + 5, W[1]),
                  'PowerConduit:%d,%d' % (W[0] + 3, W[1] - 1), 'PowerConduit:%d,%d' % (W[0] + 3, W[1] - 2),
                  'Battery:%d,%d,0' % (W[0] + 3, W[1] - 4)],
            'P': ['RM_SprinklerHead:%d,%d' % (P[0] + 5, P[1])], 'F': ['RM_PipeFaucet:%d,%d' % (F[0] + 5, F[1])],
            'C': ['RM_DripFilter:%d,%d' % (Cn[0] + 4, Cn[1])], 'S': ['RM_SunPanStill:%d,%d' % (St[0] + 3, St[1])],
            'D': ['RM_LiquidDrill:%d,%d,0' % D, 'PowerConduit:%d,%d' % (D[0] - 1, D[1]), 'Battery:%d,%d,0' % (D[0] - 2, D[1] - 1)]}
    build([op for k in 'WPFCSD' if k in nets for op in mach[k]])
    if 'Y' in nets:
        build(['Wall:%d,%d' % (Y[0] + i, Y[1] + j) for i in range(-1, 6) for j in range(-1, 6) if i in (-1, 5) or j in (-1, 5)],
              stuff='Steel')
    for k, b in (('W', (W[0] + 3, W[1] - 4)), ('D', (D[0] - 2, D[1] - 1))):
        if k not in nets:
            continue
        # jawa/battery_set, not jawa/gss_stage: gss_stage resolves Gimme Some Slack types and is refused (TypeLoad) on a list
        # without it, which left this scene unstaged on 2026-11-20 (owner_review_stage.py carries the same lesson).
        bat = S.call('jawa/list_things', defName='Battery', rect='%d,%d,1,1' % b, limit=2).get('things') or []
        require(bool(bat), 'no Battery at %s to charge' % (b,))
        got = S.call('jawa/battery_set', thing=bat[0].get('id'), mode='setPct', value=1.0)
        require((got.get('storedEnergyPctAfter') or 0) >= 0.99, 'battery at %s not charged: %s' % (b, str(got)[:160]))
    if 'W' in nets:
        S.call('jawa/set_plants', ops='Plant_Potato:%d,%d,5,3' % (W[0] + 4, W[1] + 1), density=1.0, growth=0.1)

    def tank(at, liquid=None, units=None):
        """(units, ticksGame) through ProofTank (its read form sets Store, the mode every tank here runs in)."""
        arg = '%d,%d;Store' % at + ('' if liquid is None else ';%s;%d' % (liquid, units))
        r = S.B.call('jawa/static_call', type=NSP, method='ProofTank', args=arg) or {}
        S.r['calls'].append({'tool': 'jawa/static_call', 'args': [NSP, 'ProofTank', arg], 'result': r})
        txt = str(r.get('result', ''))
        u = _num(txt, 'units') if txt.startswith('TANK') else None
        return (int(u) if u is not None else None), r.get('ticksGame')

    def thing(defn, at):
        th = S.call('jawa/list_things', defName=defn, rect='%d,%d,1,1' % at, limit=2).get('things') or []
        return th[0].get('id') if th else None

    def inspect(tid):
        if tid is None:
            return None
        for t in S.call('jawa/inspect_string', thingIds=tid).get('things') or []:
            return ' | '.join(t.get('inspect') or [])
        return None

    ids = {k: thing(d, at) for k, d, at, n in (('headW', 'RM_SprinklerHead', (W[0] + 5, W[1]), 'W'),
                                              ('headP', 'RM_SprinklerHead', (P[0] + 5, P[1]), 'P'),
                                              ('pump', 'RM_LiquidPump', (W[0] + 3, W[1]), 'W'),
                                              ('faucet', 'RM_PipeFaucet', (F[0] + 5, F[1]), 'F'),
                                              ('filter', 'RM_DripFilter', (Cn[0] + 4, Cn[1]), 'C'),
                                              ('still', 'RM_SunPanStill', (St[0] + 3, St[1]), 'S'),
                                              ('drill', 'RM_LiquidDrill', D, 'D')) if n in nets}
    missing = sorted(k for k, v in ids.items() if not v)
    ids.setdefault('headW', None); ids.setdefault('headP', None)
    require(not missing, 'not built: %s' % missing)
    d0 = None
    if 'D' in nets:
        drill = S.sc(NSP, 'ProofDrill', '%d,%d;%s;200' % (D[0], D[1], FRESH))
        require(drill.startswith('DRILL'), 'drill yield: %s' % drill)
        outlet = tuple(int(v) for v in drill.split('outlet=')[1].split()[0].split(','))
        S.dig([outlet], 8)
    S.ticks(250)                                   # sprinkler_live.COLD_WAIT: the pump's power switches on first

    fill = {k: tank(at, liq, u) for k, at, liq, u in (('W', W, FRESH, 100000), ('P', P, FRESH, 100000),
                                                      ('F', F, FRESH, 100000), ('C', Cn, TOXIC, 250000),
                                                      ('S', St, SALT, 250000)) if k in nets}
    require(all(v[0] for v in fill.values()), 'a tank would not fill: %s' % fill)
    spill = S.sc(SHEET, 'ProofSheetSpill', '%d,%d;15000;Pump' % (Y[0] + 2, Y[1] + 2)) if 'Y' in nets else None
    drinker = None
    if 'F' in nets:
        drinker = S.pawn('Colonist', (F[0] + 5, F[1] + 1), 'player')
        S.call('jawa/pawn_need', pawn=drinker, action='need', need='RM_Thirst', level=0.05)
    if 'D' in nets:
        d0 = S.sc(NSP, 'ProofDrill', '%d,%d' % D)

    def feed():
        # the drinker stays thirsty only until the faucet's tank has paid its drink: after that a thirsty drinker took a
        # second drink from the filter's fresh output tank (visit 3, 2026-11-21: C2 63985 = 32 x 2000 - 15, one tank drink
        # at tick ~40000), so the filter row read a drink as a lost batch (SITE)
        drank = 'F' in fill and bool(log) and log[-1]['t'].get('F') and log[-1]['t']['F'][0] < fill['F'][0]
        for p in S.call('jawa/list_pawns', faction='player').get('pawns') or []:
            needs = dict((x.get('need'), x.get('level')) for x in
                         (S.B.call('jawa/pawn_need', pawn=p['id'], action='list') or {}).get('needs') or [])
            if needs.get('Food', 1.0) < 0.5:
                S.B.call('jawa/pawn_need', pawn=p['id'], action='need', need='Food', level=1.0)
            # topped up well above ThirstyBelow (0.3, RM_ThirstMath): at < 0.3 a pawn already seeks a drink inside the chunk
            if (p['id'] != drinker or drank) and needs.get('RM_Thirst', 1.0) < 0.9:
                S.B.call('jawa/pawn_need', pawn=p['id'], action='need', need='RM_Thirst', level=1.0)

    log = []                                       # one entry a chunk: tank units, drill read, yard read, head lines
    stop, cells_prior = None, None
    tanks = [(n, at) for n, at in (('W', W), ('P', P), ('F', F), ('C', Cn), ('C2', (Cn[0] + 7, Cn[1])), ('S', St),
                                   ('S2', (St[0] + 8, St[1]))) if n[0] in nets]
    for k in range(chunks):
        feed()
        try:
            S.ticks(GARDEN_CHUNK)
        except Exception as e:                     # noqa: BLE001 - a GovernorStop: the window is broken, rows say so
            stop = repr(e)[:300]
            break
        log.append({'t': {n: tank(at) for n, at in tanks},
                    'drill': S.sc(NSP, 'ProofDrill', '%d,%d' % D) if 'D' in nets else None,
                    'yard': S.sc(SHEET, 'ProofSheetRect', '%d;%d;5;5' % Y) if 'Y' in nets else None,
                    'headW': inspect(ids['headW']), 'headP': inspect(ids['headP'])})
        # the yard's 25 squares, read on every chunk that still holds half the spill: it dries through the window (live
        # 2026-11-20: 14552 dL after one chunk, 3695 after 24), so an end-of-window read would see a film, not the 3 cm
        half = _num(spill, 'accepted') if str(spill).startswith('SPILL') else None
        if half and (_num(log[-1]['yard'], 'dl') or 0) >= half / 2:
            got, err = _yard_cells(S, Y, cells_prior)
            log[-1]['cells'], log[-1]['cellsErr'] = got, err
            cells_prior = got or cells_prior
    S.r['garden_log'] = log
    why = ('the clock stopped: %s; ' % stop) if stop else ''
    _garden_rows(S, fill, log, d0, spill, why, full=stop is None, nets=nets)


def _garden_rows(S, fill, log, d0, spill, why, full, nets='WPFCSDY'):
    import re
    u = lambda e, n: (e['t'][n][0] if e and e['t'].get(n) else None)            # noqa: E731
    tk = lambda e, n: (e['t'][n][1] if e and e['t'].get(n) else None)           # noqa: E731
    last = log[-1] if log else None

    sprayed = False
    if 'W' in nets:
        # W: one pulse a chunk; chunk 0 holds the cold pulse, so chunks 1 -> 2 are one clean pulse
        if len(log) >= 3 and None not in (u(log[1], 'W'), u(log[2], 'W')):
            m = re.search(r'(\d+) cells', log[2]['headW'] or '')
            drop, cells = u(log[1], 'W') - u(log[2], 'W'), (int(m.group(1)) if m else None)
            S.row('GARDEN_head_draws_its_net', cells is not None and drop == cells * SPR_UNITS_PER_CELL
                  and 'Spraying' in (log[2]['headW'] or ''), {'drop': drop, 'cells': cells, 'head': log[2]['headW']},
                  unmeasured=cells is None or drop == 0)
        else:
            S.row('GARDEN_head_draws_its_net', False, why + 'fewer than three chunk reads', unmeasured=True)
        sprayed = len(log) >= 3 and None not in (u(log[1], 'W'), u(log[2], 'W')) and u(log[1], 'W') > u(log[2], 'W')

    if 'P' in nets:
        # P: the same head with no pump on its net never sprays (and only means something when W's head did)
        p_end = u(last, 'P')
        S.row('GARDEN_no_pump_no_spray', p_end == fill['P'][0] and (last['headP'] or '').startswith('No pressure'),
              why + str({'filled': fill['P'][0], 'end': p_end, 'head': last and last['headP'], 'pumpedHeadSprayed': sprayed}),
              unmeasured=p_end is None or not sprayed or not full)

    if 'F' in nets:
        # F: the faucet's tank is drawn by the thirsty colonist (no other fixture on its net)
        f_end = u(last, 'F')
        S.row('GARDEN_faucet_drinks_from_its_tank', f_end is not None and f_end < fill['F'][0],
              why + str({'filled': fill['F'][0], 'end': f_end}), unmeasured=f_end is None or not full)

    if 'C' in nets:
        # C: input drawn in whole batches, the output made to match, the count inside the healthy window
        c_end, c2_end = u(last, 'C'), u(last, 'C2')
        if None in (c_end, c2_end, tk(last, 'C'), fill['C'][1]) or not full:
            S.row('GARDEN_filter_keeps_its_rate', False, why + 'unreadable %s' % [c_end, c2_end], unmeasured=True)
        else:
            took, dt = fill['C'][0] - c_end, tk(last, 'C') - fill['C'][1]
            lo, hi = _conv_window(dt, FILTER, CONV_MULT)
            n = took / float(FILTER['inp'])
            S.row('GARDEN_filter_keeps_its_rate', n == int(n) and lo <= n <= hi and c2_end == int(n) * FILTER['out'],
                  {'batches': n, 'window': [lo, hi], 'made': c2_end, 'ticks': dt}, unmeasured=took == 0)

    if 'S' in nets:
        # S: no chunk draws more than the def's rate could at full sun; it must have run at all
        drops, bad = [], []
        for a, b in zip([{'t': {'S': fill['S']}}] + log, log):
            if None in (u(a, 'S'), u(b, 'S'), tk(a, 'S'), tk(b, 'S')):
                bad.append('unreadable'); continue
            dt, d = tk(b, 'S') - tk(a, 'S'), u(a, 'S') - u(b, 'S')
            cap = (int(((dt // 250) + 1) * STILL['per'] * CONV_MULT + STILL['inp']) // STILL['inp']) * STILL['inp']
            drops.append(d)
            if d > cap:
                bad.append('chunk drew %d over %d ticks, the def allows %d' % (d, dt, cap))
        made = u(last, 'S2')
        S.row('GARDEN_still_within_its_def_rate', not bad and made == sum(drops) // STILL['inp'] * STILL['out'],
              why + str({'drops': drops, 'bad': bad[:3], 'made': made}), unmeasured=not drops or not sum(drops) or 'unreadable' in bad)

    if 'D' in nets:
        # D: the drill pours, and the reserve it spent is what landed plus what it still holds
        reads = [d0] + [e['drill'] for e in log]
        r0 = _num(d0, 'reserve')
        pick = next((x for x in reads[1:] if (_num(x, 'outletUnits') or 0) > 0), None)
        S.row('GARDEN_drill_pours_its_yield', pick is not None, why + str(reads[-1])[:200],
              unmeasured=not log or r0 is None)
        if pick is None or r0 is None:
            S.row('GARDEN_drill_charges_what_landed', False, why + 'nothing landed: %s' % str(reads[-1])[:200], unmeasured=True)
        else:
            # deltas from the baseline read: the drill may already have poured during the staging ticks
            spent = r0 - _num(pick, 'reserve')
            landed = _num(pick, 'outletUnits') - (_num(d0, 'outletUnits') or 0.0)
            pend = _num(pick, 'pending')
            gain = pend - (_num(d0, 'pending') or 0.0)
            S.row('GARDEN_drill_charges_what_landed', abs(spent - landed - gain) <= 0.02 + 0.01 * spent and pend >= -1e-4,
                  {'spent': spent, 'landed': landed, 'pendingGain': gain, 'base': d0[:200], 'read': pick[:200]},
                  unmeasured=spent <= 0)

    if 'Y' in nets:
        # Y: the walled yard's 3 cm lies level over all 25 squares (no dry island); the latest read still holding half of it.
        # Level means the SURFACE (depth + the kernel's ±1 cm micro-relief, D8/D9), not equal depths: visit 2 (2026-11-19)
        # read maxDl 461 over a mean of 312 on every one of 24 reads, the relief's own signature, and the old depth test
        # failed it (RIMMANDRAKE_PROBE_FLOWWORKS_GARDEN_YARD_MOUND_RELIEF_OR_KERNEL). The read must also see a mound planted
        # after it, or the row is UNMEASURED.
        took = _num(spill, 'accepted') if str(spill).startswith('SPILL') else None
        good = [e['yard'] for e in log if took and (_num(e['yard'], 'dl') or 0) >= took / 2]
        y = good[-1] if good else (log[-1]['yard'] if log else None)
        wet, Y = _num(y, 'wet'), (O[0] + 16, O[1] + 10)            # _garden's yard
        held = [e for e in log if took and (_num(e['yard'], 'dl') or 0) >= took / 2]
        lvs = [(log.index(e), _yard_level(e['cells'])) for e in held if e.get('cells')]
        lvs = [(i, lv) for i, lv in lvs if lv]
        err = next((e.get('cellsErr') for e in held if not e.get('cells')), None) or (None if held else 'no chunk holds half the spill')
        worst = max(lvs, key=lambda t: t[1]['spread']) if lvs else None
        lows = [(i, lv['low']) for i, lv in lvs if lv['low']]
        # the instrument's own foil, after the window: 4 cm more on the corner square, read back before a pulse can level it.
        # It must rise there by most of the foil and nowhere else, or the per-square read cannot see a mound (UNMEASURED).
        base = _yard_cells(S, Y, held[-1]['cells'])[0] if held and held[-1].get('cells') else None
        rise = others = None
        if base:
            S.sc(SHEET, 'ProofSheetSpill', '%d,%d;%d;Pump' % (Y[0], Y[1], YARD_MOUND_DL))
            mound = _yard_cells(S, Y, base)[0]
            if mound:
                d = {(a[0], a[1]): b[2] - a[2] for a, b in zip(base, mound)}
                rise, others = d.pop(Y), max([abs(v) for v in d.values()] or [0])
        sees = rise is not None and rise >= 0.9 * YARD_MOUND_DL and others <= YARD_LEVEL_DL
        whole = bool(lvs) and len(lvs) == len(held)
        S.row('GARDEN_walled_yard_lies_level', bool(good) and wet == 25 and whole and worst[1]['spread'] <= YARD_LEVEL_DL
              and not lows,
              why + str({'worstSurfaceSpread': worst and worst[1]['spread'], 'atChunk': worst and worst[0], 'limit': YARD_LEVEL_DL,
                         'chunksRead': len(lvs), 'chunksHeld': len(held), 'depthSpread': worst and worst[1]['depthSpread'],
                         'free': worst and worst[1]['free'], 'low': lows[:2], 'foil': {'rise': rise, 'others': others},
                         'err': err, 'read': y, 'spill': spill[:40]}),
              unmeasured=not good or not whole or not sees)


SHEET_MATH = 'RimMandrake.FlowWorks.RM_SheetMath'
# RM_SheetMath.Params (read 2026-11-20): ReliefDl = RetentionDl = DlPerCm = 200 dL (1 cm on one square), SheetCapDl = 50 cm.
SHEET_RELIEF_DL, SHEET_RETENTION_DL, SHEET_CAP_DL = 200, 200, 10000
# The surface a read can see after a pulse: Pulse runs Level then Losses (RM_SheetMath.cs Pulse); Level sets every free
# member's surface to L0 or L0 + 1 (1 dL), then Losses takes each wet cell's soak and evaporation as whole dL with its own
# milli-dL remainder carried, so on one terrain class each loss differs by at most 1 dL between squares: 1 + 1 + 1 = 3 dL
# (0.015 cm). Live 2026-11-20 (sc_garden_20261120T221816) read 0-3 over 15 chunks. A foil of 4 cm (800 dL) is twice the
# relief's whole range, so a read that cannot see it cannot see a mound at all.
YARD_LEVEL_DL, YARD_MOUND_DL = 3, 800


def _yard_cells(S, Y, prior=None):
    """[(x, z, dl, relief)] over the 5x5 yard: dl by ProofSheetCell, relief by the mod's own RM_SheetMath.Relief on the
    map's salt (Gen.HashCombineInt(world seed, map.uniqueID), RM_MapComponent_Sheet) and cell index z * W + x. `prior`
    reuses its reliefs. -> (cells, None) or (None, why)."""
    if prior is None:
        w, m = S.call('jawa/world_info_get'), S.call('jawa/map_info')
        seed, uid, W = (w.get('info') or {}).get('seed'), m.get('mapId'), m.get('sizeX')
        if None in (seed, uid, W):
            return None, 'no seed / map id / width: %s %s %s' % (seed, uid, W)
        h = S.sc('Verse.Gen', 'HashCombineInt', '%d|%d' % (seed, uid))
        try:
            salt = int(h) & 0xFFFFFFFF
        except ValueError:
            return None, 'HashCombineInt: %s' % h[:80]
        rel = {}
        for i in range(5):
            for j in range(5):
                x, z = Y[0] + i, Y[1] + j
                r = S.sc(SHEET_MATH, 'Relief', '%d|%d|%d' % (salt, z * W + x, SHEET_RELIEF_DL))
                try:
                    rel[(x, z)] = int(r)
                except ValueError:
                    return None, 'Relief: %s' % r[:80]
    else:
        rel = {(c[0], c[1]): c[3] for c in prior}
    out = []
    for (x, z), r in sorted(rel.items()):
        dl = _num(S.sc(SHEET, 'ProofSheetCell', '%d,%d' % (x, z)), 'dl')
        if dl is None:
            return None, 'ProofSheetCell %d,%d unreadable' % (x, z)
        out.append((x, z, int(dl), r))
    return out, None


def _yard_level(cells):
    """The surface spread over the free members (R < dl < cap, where LevelPuddle sets dl + relief to L0 or L0 + 1), the
    depth spread beside it, and the cells held at or below retention whose surface lies under the level (water that should
    have run to them): {'spread', 'depthSpread', 'free', 'low'}; None when no square is free."""
    free = [c[2] + c[3] for c in cells if SHEET_RETENTION_DL < c[2] < SHEET_CAP_DL]
    if not free:
        return None
    lo = min(free)
    return {'spread': max(free) - lo, 'depthSpread': max(c[2] for c in cells) - min(c[2] for c in cells), 'free': len(free),
            'low': [(c[0], c[1]) for c in cells if c[2] <= SHEET_RETENTION_DL and c[2] + c[3] < lo - 1]}


TUB_LABEL = 'RimMandrake.FlowWorks.RM_Patch_MouseoverDepth'
TUB_POOL = 'RimMandrake.FlowWorks.RM_GeyserPoolProof'
SUBMERGE = 'RimMandrake.FlowWorks.RM_SubmergeDraw'
TUB_MAP = 250     # the calm site's side, the draft's list rect: a geyser whose pit or cold control would leave it is skipped


def _tub_layout(gx, gz):
    """geyser_tub_live.py's measured layout (PASS 4 of 4, visit 2) round a geyser whose 2x2 is gx..gx+1, gz..gz+1: the 6x6
    pit of geyser_pit_scene.pit_rect, its floor square beside the vent (the label and soak square), and the 2x2 cold
    control dug 3 squares east of the pit."""
    return {'rect': (gx - 2, gz - 2, 6, 6), 'floor': (gx - 1, gz - 1),
            'beside': [(gx + 6, gz - 1), (gx + 7, gz - 1), (gx + 6, gz), (gx + 7, gz)]}


def _geyser_tub(S):
    """inv_geyser_tub. RIMMANDRAKE_POINT_FLOWWORKS_GEYSER_CHECK_AT_VISIT_ONE_RUNNER: the draft inspected the geyser's own
    cell and waited for a hot-spring need, which the mod never writes (visit 2 FAIL). These are geyser_tub_live.py's
    reads: the player's terrain line (RM_Patch_MouseoverDepth.ProofPitLabel) on the pool's floor, and the soak hediffs
    RM_HotPoolSoak / RM_HotPoolAfterglow on an ordered RM_SoakInGeyserPool. The dry control is the same pit before its fill."""
    if str(HERE) not in sys.path:     # imported by path (a selftest, scene_empty_game): live_session sits beside this file
        sys.path.append(str(HERE))
    from live_session import hediffs
    gey = S.call('jawa/list_things', defName='SteamGeyser', rect='0,0,%d,%d' % (TUB_MAP, TUB_MAP), limit=50).get('things') or []
    fits = [t for t in gey if isinstance(t, dict) and 2 <= t.get('x', -1) and t['x'] + 7 < TUB_MAP and 2 <= t.get('z', -1)
            and t['z'] + 3 < TUB_MAP]
    require(fits, 'no SteamGeyser with room for its pit on the prepared map: %s' % str(gey)[:160])
    g, L = fits[0]['id'], _tub_layout(fits[0]['x'], fits[0]['z'])
    x0, z0, w, h = L['rect']
    S.dig([(x0 + i, z0 + j) for i in range(w) for j in range(h)], 8)
    S.ticks(70)

    def label(c):
        return S.sc(TUB_LABEL, 'ProofPitLabel', '%d,%d' % c)

    t = label(L['floor'])
    S.row('TUB_dry_pit_not_a_tub', t.startswith('line=Pit') and 'Hot tub' not in t, t)
    # ProofFillRect takes METRES (geyser_pit_scene.py's fill of its G2 pool)
    f = S.sc(SUBMERGE, 'ProofFillRect', '%d,%d,%d,%d,1.00,%s' % (x0, z0, w, h, WATER))
    S.ticks(30)
    t = label(L['floor'])
    S.row('TUB_reads_hot_tub', 'Hot tub' in t and 'Water 1.00 m' in t, '%s (fill: %s)' % (t, f[:80]))
    S.dig(L['beside'], 8, 1.0)
    t = label(L['beside'][0])
    S.row('TUB_beside_stays_cold', t.startswith('line=Pit') and 'water' in t and 'Hot tub' not in t, t)
    p = S.pawn('Colonist', L['floor'], 'player')
    o = S.call('jawa/ordered_job', pawnId=p, jobDef='RM_SoakInGeyserPool', targetAId=g, targetBX=L['floor'][0],
               targetBZ=L['floor'][1], waitTicks=1)
    S.ticks(600)
    mid = hediffs(S.call('jawa/pawn_get', pawn=p))
    pool = S.sc(TUB_POOL, 'Read', g)
    S.ticks(2700)
    after = hediffs(S.call('jawa/pawn_get', pawn=p))
    S.row('TUB_pawn_soaks_bonus', bool(o.get('accepted')) and 'RM_HotPoolSoak' in mid and 'RM_HotPoolAfterglow' in after
          and 'soakers=1' in pool, {'order': str(o)[:120], 'mid': mid, 'after': after, 'pool': pool[:200]},
          unmeasured=not o.get('accepted'))


def _coating_wash(S):
    """inv_liquid_coating, owed under RIMMANDRAKE_DESIGN_LIQUID_DIRT_AS_CONDITION_NOT_GRAPHICS: red until the condition exists."""
    oil, water = _line(O[0], O[1], 4), _line(O[0] + 6, O[1], 4)
    S.dig(oil + water, 2); S.fill(oil, 0.5, OIL); S.fill(water, 0.5, WATER)
    col = S.pawn('Colonist', (O[0] - 1, O[1]), 'player')
    S.walk(col, oil[-1], 600); S.walk(col, (O[0] + 5, O[1] + 2), 400)
    h = S.call('jawa/list_pawns', faction='player', rect='%d,%d,1,1' % (O[0] + 5, O[1] + 2), includeHealth=True)
    coated = 'Coated' in str(h) or 'coated' in str(h)
    S.row('COAT_named_condition', coated, str(h)[:200])
    S.walk(col, water[-1], 600)
    h2 = S.call('jawa/list_pawns', faction='player', rect='%d,%d,1,1' % water[-1], includeHealth=True)
    # RIMMANDRAKE_BUILD_FLOWWORKS_COATING_WASH_PASSED_ON_NOTHING (visit 1 passed this with no coat on the pawn): washing
    # passes only a coat seen before the water, and only on a read that found the pawn
    found = "'pawns': [{" in str(h2) or '"pawns": [{' in str(h2)
    S.row('COAT_water_washes_it', coated and found and 'oated' not in str(h2),
          ('no coat before the water: nothing to wash; ' if not coated else '') + str(h2)[:200])


scene_fill_front = _run('scene_fill_front', _fill_front)
scene_one_surface = _run('scene_one_surface', _one_surface)
scene_source_pays = _run('scene_source_pays', _source_pays)
scene_source_draws = _run('scene_source_draws', _source_draws)
scene_source_refills = _run('scene_source_refills', _source_refills)
scene_lake_endless = _run('scene_lake_endless', _src_lake_site)
scene_pawn_height = _run('scene_pawn_height', _pawn_height)
scene_hose_look = _run('scene_hose_look', _hose_look)
scene_one_network = _run('scene_one_network', _one_network)
scene_trench_cover = _run('scene_trench_cover', _trench_cover)
scene_trench_cover_pawns = _run('scene_trench_cover_pawns', lambda S: _trench_cover(S, raid=False))
scene_ice = _run('scene_ice', _ice)
scene_moat_raid = _run('scene_moat_raid', _moat_raid)
scene_moat_walkers = _run('scene_moat_walkers', _moat_walkers)
scene_toss_flame = _run('scene_toss_flame', _toss_flame)
scene_wetting = _run('scene_wetting', _wetting)
scene_fetch_fallen = _run('scene_fetch_fallen', _fetch_fallen_scene)
scene_islands = _run('scene_islands', _islands)
scene_islands_walker = _run('scene_islands_walker', _islands_walker)
scene_walk_moat_season = _run('scene_walk_moat_season', _walk)
scene_walk_reload = _run('scene_walk_reload', _walk_reload)
scene_walk_switch = _run('scene_walk_switch', _walk_switch)
scene_walk_second_order = _run('scene_walk_second_order', _walk_second_order)
scene_pit_trap_raid = _run('scene_pit_trap_raid', _pit_trap_raid)
scene_garden = _run('scene_garden', _garden)
# sc_garden's two supports (RIMMANDRAKE_SHRINK_FLOWWORKS_SCENES_HUNG_BRIDGE_RAN_27_TIMES; table.md section 1: a game day,
# seven machines in one staging, a fed colony, deciding no bar). The pumped head beside the head with no pump, over one clean
# pulse (the first chunk holds the cold pulse); the faucet drink, one colonist, one chunk.
SUPPORT_PUMP_CHUNKS, SUPPORT_FAUCET_CHUNKS = 3, 1
scene_sprinkler_pump = _run('scene_sprinkler_pump', lambda S: _garden(S, nets='WP', chunks=SUPPORT_PUMP_CHUNKS))
scene_faucet_drink = _run('scene_faucet_drink', lambda S: _garden(S, nets='F', chunks=SUPPORT_FAUCET_CHUNKS))
scene_geyser_tub = _run('scene_geyser_tub', _geyser_tub)
scene_coating_wash = _run('scene_coating_wash', _coating_wash)
scene_reel_deployed = _run('scene_reel_deployed', _reel_deployed)
scene_drawbridge_shores = _run('scene_drawbridge_shores', _drawbridge_shores)
scene_canal_film_crops = _run('scene_canal_film_crops', _canal_film_crops)
scene_pump_station_gain = _run('scene_pump_station_gain', _pump_station_gain)
scene_pipe_down_pit_wall = _run('scene_pipe_down_pit_wall', _pipe_down_pit_wall)
scene_dig_controls = _run('scene_dig_controls', _dig_controls)
scene_pool_intake_lift = _run('scene_pool_intake_lift', _pool_intake_lift)
scene_pour_spreads = _run('scene_pour_spreads', _pour_spreads)
scene_wet_sluice_face = _run('scene_wet_sluice_face', _wet_sluice_face)
scene_hidden_body_sign = _run('scene_hidden_body_sign', _hidden_body_sign)
scene_steel_span_pawn = _run('scene_steel_span_pawn', _steel_span_pawn)
scene_bridges_walked = _run('scene_bridges_walked', _bridges_walked)
scene_works_rebuild_turn = _run('scene_works_rebuild_turn', _works_rebuild_turn)
scene_rain_fills_moat = _run('scene_rain_fills_moat', _rain_fills_moat)
scene_swale_soaks = _run('scene_swale_soaks', _swale_soaks)
scene_pit_depth_look = _run('scene_pit_depth_look', _pit_depth_look)
scene_tank_gauges = _run('scene_tank_gauges', _tank_gauges)
scene_two_liquids_one_network = _run('scene_two_liquids_one_network', _two_liquids_one_network)
scene_network_panel = _run('scene_network_panel', _network_panel)
scene_fountain_loop = _run('scene_fountain_loop', _fountain_loop)
scene_fountain_liquids = _run('scene_fountain_liquids', _fountain_liquids)
scene_every_switch_off = _run('scene_every_switch_off', _every_switch_off)
scene_raid_finds_its_way = _run('scene_raid_finds_its_way', _raid_finds_its_way)
STAGE3_SCENES = {f.__name__: f for f in (scene_fill_front, scene_one_surface, scene_source_pays, scene_pawn_height,
                 scene_hose_look, scene_trench_cover, scene_ice, scene_moat_raid, scene_moat_walkers,
                 scene_trench_cover_pawns, scene_islands_walker, scene_toss_flame, scene_wetting,
                 scene_fetch_fallen, scene_islands, scene_walk_moat_season, scene_pit_trap_raid, scene_garden,
                 scene_geyser_tub, scene_coating_wash, scene_walk_reload, scene_walk_switch,
                 scene_walk_second_order, scene_source_draws, scene_source_refills, scene_lake_endless,
                 scene_sprinkler_pump, scene_faucet_drink, scene_one_network, scene_reel_deployed,
                 scene_drawbridge_shores, scene_canal_film_crops, scene_pump_station_gain, scene_pipe_down_pit_wall,
                 scene_dig_controls, scene_pool_intake_lift, scene_pour_spreads, scene_wet_sluice_face,
                 scene_hidden_body_sign, scene_steel_span_pawn, scene_bridges_walked, scene_works_rebuild_turn, scene_rain_fills_moat,
                 scene_swale_soaks, scene_pit_depth_look, scene_tank_gauges, scene_two_liquids_one_network,
                 scene_network_panel, scene_fountain_loop, scene_fountain_liquids, scene_every_switch_off,
                 scene_raid_finds_its_way)}


def _hole_prison_stage(B, snapshot, reload_snapshot, receipt, save_mid=None, load_mid=None):
    """scene_hole_prison in the table's shape, so the certificate's empty-game check examines it: it asserts instead of
    writing rows, so an assertion is one UNMEASURED staging row (as _run does) and a clean end is one PASS row."""
    rows = []
    try:
        scene = globals()['scene_hole_prison']   # looked up at call time: a selftest swaps the scene for a stub
        scene(B, snapshot, reload_snapshot, receipt, save_occupied=save_mid, load_occupied=load_mid)
        rows.append({'id': 'PRISON_capture_holds_without_bed', 'status': 'PASS', 'kind': 'MOD',
                     'detail': 'every require of scene_hole_prison held'})
    except AssertionError as e:
        rows.append({'id': 'scene_hole_prison_staging', 'status': 'UNMEASURED', 'kind': 'HARNESS', 'detail': repr(e)[:400]})
    return {'status': 'PASS' if all(r['status'] == 'PASS' for r in rows) else 'FAIL', 'rows': rows}


_hole_prison_stage.__name__ = 'scene_hole_prison'
STAGE3_SCENES['scene_hole_prison'] = _hole_prison_stage



# A scene whose bar needs a storyteller raid, with the rows it writes. While raid tests are paused (raid_pause.py) the
# scene loads nothing and advances no clock: its rows read UNMEASURED with the pause's words. Until 2026-12-15 it loaded
# the calm site, saved, advanced 600 ticks waiting for a raid the pause forbids, and reloaded (21 s for a known UNMEASURED).
RAID_SCENES = {'scene_raid_finds_its_way': ('RAID_own_jobs_traced', 'RAID_no_cage_cover', 'RAID_no_new_error_line')}


def raid_paused_why(scene, refusal=None):
    """The raid pause's words when SCENE needs a raid and raid tests are paused; else None."""
    if scene not in RAID_SCENES:
        return None
    if refusal is None:
        import rimbridge_client as RC
        refusal = RC._raid_refusal
    return refusal('jawa/lord_assault_spawn', {})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--absolute', action='store_true')
    ap.add_argument('--abort', action='store_true')
    ap.add_argument('--stage-only', action='store_true', help='scene_raid_finds_its_way: stage and read its cast, no raid '
                    '(runs while raid tests are paused)')
    ap.add_argument('--scene', default='scene_hole_prison', choices=['scene_hole_prison'] + sorted(STAGE3_SCENES))
    import scene_plants as SP
    ap.add_argument('--plant', action='append', default=[], choices=SP.KNOWN,
                    help='switch a scene_plants name on for this run (a planted reading; the row must read FAIL)')
    a = ap.parse_args()
    SP.PLANTS = SP.PLANTS | frozenset(a.plant)
    import validation_core as V
    import test_site_saves as T
    from game_paths import SAVES
    B = V.Bridge()
    res = {'script': __file__, 'started': time.time(), 'mode': 'live', 'calls': [], 'plants': sorted(SP.PLANTS)}
    name = ('WHITTLE_HolePrison_Begin_' if a.scene == 'scene_hole_prison' else 'FW_%s_Begin_' % a.scene) + time.strftime('%Y%m%dT%H%M%S')
    try:
        RAID_STAGE_ONLY[0] = bool(getattr(a, 'stage_only', False))
        why = None if RAID_STAGE_ONLY[0] else raid_paused_why(a.scene)
        if why:
            res['status'], res['rows'] = 'UNMEASURED', [{'id': rid, 'status': 'UNMEASURED', 'kind': 'HARNESS',
                                                         'detail': why} for rid in RAID_SCENES[a.scene]]
            return 2
        loaded = T.load_site(B.call, 'calm')
        res['site'] = loaded
        require(loaded['verified'], 'disposable calm site failed to load: '+str(loaded))
        # A guarded save verifies a new file appeared and no old slot changed.
        def snapshot():
            return T.save_site(B.call, name, SAVES)
        def reload_snapshot():
            r = T.load_site(B.call, 'calm', name=name, check=False)
            require(r['verified'], 'snapshot reload failed: '+str(r))
        occupied = name + '_Occupied'
        def save_occupied():
            return T.save_site(B.call, occupied, SAVES)
        def load_occupied():
            r = T.load_site(B.call, 'calm', name=occupied, check=False, map_controls=('modal_broker',))
            require(r['verified'], 'occupied reload failed: '+str(r))
            return r
        # Pyrelands' dry-land letter beside a scene's own declared hostile resumes (site_noise.py; visit 14, sc_hole_prison
        # 21:50 PST was voided by it); every other stop still stops.
        from site_noise import SITE_NOISE
        with CG.expected_disturbance(*SITE_NOISE):
            if a.scene != 'scene_hole_prison':
                out = STAGE3_SCENES[a.scene](B, snapshot, reload_snapshot, res, save_mid=save_occupied, load_mid=load_occupied)
                require(out['status'] == 'PASS', 'rows not all PASS: %s' % [(x['id'], x['status']) for x in out['rows']])
                res['status'] = 'PASS'
                return 0
            scene_hole_prison(B, snapshot, reload_snapshot, res, relative=not a.absolute, abort=a.abort,
                              save_occupied=save_occupied, load_occupied=load_occupied,
                              expected_sha256=hashlib.sha256((HERE.parent/'Assemblies/RimMandrakeFlowWorks.dll').read_bytes()).hexdigest())
        res['status'] = 'PASS'
    except Exception as e:
        res['status'], res['error'] = 'FAIL', repr(e)
    finally:
        res['finished'] = time.time()
        Path(a.out).write_text(json.dumps(res, indent=2, default=str), encoding='utf-8')
        print(res['status'], a.out, res.get('error', ''), flush=True)
    return 0 if res['status'] == 'PASS' else 1

if __name__ == '__main__':
    sys.exit(main())
