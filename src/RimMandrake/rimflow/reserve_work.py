#!/usr/bin/env python3
"""Small, expendable jobs for measured expiring allowance; no independent launcher.

Boundary: design/specs/2026-12-07-one-decider/reserve_work_boundary.md.
The applied Workshop tick files normal jobs. Its ordinary offer/claim/start path
owns execution. Operations receives the existing incident signal contract.
"""
import argparse
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'Utils'))
import account_plan as AP
import time_budget as TB

PREFIX = 'RIMMANDRAKE_RESERVE_'
SETTING = 'router.reserve_work'
REPO = HERE.parents[2]
CLOSED = ('done', 'dropped', 'superseded')
# The ticket lane's decisions that start nothing now, whatever route the router would give the ticket. A decision that
# only waits for room (pool_full, slots_full, account_hold, router_waits) stays ready work. 'reshape' and 'chain_stop'
# wait for a hand; 'bundle_live' waits for its home's live bundle to end, 'bundle_hold' for a larger bundle;
# 'waits_game' and 'judge_waits_game' wait for a free live game; 'pool_wait', 'provider_waits', 'no_cap',
# 'handoff_park', and 'climb_tried' refuse the launch without consuming the expiring pool.
LANE_REFUSES = ('blocked', 'held', 'stopped', 'system_wait', 'unseen', 'waiting', 'waits_on', 'handoff_wait',
                'handoff_park', 'reshape', 'chain_stop', 'bundle_live', 'bundle_hold',
                'waits_game', 'judge_waits_game', 'pool_wait', 'provider_waits', 'no_cap', 'climb_tried')


def state_path():
    return AP.plan_dir() / 'reserve_work.json'


def load_json(path, missing=None):
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError:
        if missing is not None:
            return copy.deepcopy(missing)
        raise
    if not isinstance(value, dict):
        raise ValueError(f'{path}: expected an object')
    return value


def save(path, state):
    AP.write_atomic(Path(path), state)


def validate(cfg):
    keys = [e['key'] for e in cfg['entries']]
    if len(keys) != len(set(keys)) or any(not re.fullmatch(r'[a-z][a-z0-9]*(?:-[a-z0-9]+)*', k) for k in keys):
        raise ValueError('reserve entry keys must be unique lower-case slugs')
    return cfg


def policy():
    import control_settings as CS
    return validate(CS.setting(SETTING))


def dormant_entries(cfg):
    return [e['key'] for e in cfg['entries'] if not e['sources']]


def provider(account, snap):
    label = str((snap.get('accounts', {}).get(account) or {}).get('provider') or '').lower()
    return 'codex' if account == 'codex' else 'gemini' if label in ('gemini', 'antigravity') or account.startswith('agy') else 'claude'


def window(burn, account, now):
    at = AP.stamp((burn or {}).get('at'))
    row = ((burn or {}).get('accounts') or {}).get(account) or {}
    end = AP.stamp(row.get('ends'))
    risk = row.get('at_risk_pts')
    if (at is None or not 0 <= now-at <= AP.NOTICE_FRESH_S or row.get('state') != 'on'
            or type(risk) not in (int, float) or not 0 < risk <= 100 or end is None or end <= now):
        return None
    return row


def is_reserve(iid):
    return str(iid or '').startswith(PREFIX)


def candidates(entry, root):
    root = Path(root).resolve()
    seen = set()
    for pattern in entry['sources']:
        # A selected source stays inside this checkout, including symlink resolution.
        if Path(pattern).is_absolute() or '..' in Path(pattern).parts:
            raise ValueError('reserve sources must be relative checkout globs')
        for path in sorted(root.glob(pattern)):
            if not path.is_file() or not path.resolve().is_relative_to(root):
                continue
            source = path.relative_to(root).as_posix()
            if source in seen:
                continue
            seen.add(source)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            key = hashlib.sha256((entry['key']+'\0'+source+'\0'+digest).encode()).hexdigest()[:16].upper()
            yield dict(item=PREFIX+entry['key'].upper().replace('-', '_')+'_'+key,
                       entry=entry['key'], source=source, source_sha256=digest, task=entry['task'])


def offer(job):
    return dict(**({'model': job['model']} if job.get('model') else {}), item=job['item'], kind='review', needs='offline', is_review=True, read_only=True,
                provider_order=job['provider'], codex_only=job['provider'] == 'codex',
                home='pipeline:reserve-'+job['item'][-16:].lower(), impact={'independent': True})


def progress(job, item, snap):
    if item is None:
        return None
    # A note and an account-meter fall are deliberately absent. Normal claim,
    # start, completion and real run records are evidence of reserve work.
    acts = [getattr(item, k, None) for k in ('claim_ts','started_at','built_sha','closed_sha')]
    runs = [(r.get('unit'), r.get('ended'), r.get('status')) for r in snap.get('runs') or () if r.get('item') == job['item']]
    return json.dumps([getattr(item, 'state', None), acts, runs], sort_keys=True)



def pool_snapshot(account, snap):
    # A Claude login selects its pool. Other providers carry their pool in the
    # route/model and may use either host without switching a Claude login.
    if provider(account,snap) != 'claude':
        return snap
    return dict(snap,machines={n:h for n,h in snap['machines'].items() if h.get('live_account') == account})


def normal_blocker(snap, account, route):
    if snap.get('offers') is None:
        return 'COULD NOT LOOK at normal ready offers'
    for normal in snap['offers']:
        members = [normal.get('item'), *(normal.get('members') or ())]
        if any(is_reserve(i) for i in members) or normal.get('lane_decision') in LANE_REFUSES:
            continue
        placed = route(normal, pool_snapshot(account,snap))
        if placed.get('provider') and placed.get('account') == account:
            return 'normal ready work goes first: '+str(normal['item'])
    return None


def step(cfg, burn, snap, state, items, now, *, root=REPO, file_job=None, route=None, signal=None, retire_job=None, apply=True):
    """One deterministic pass with explicit effects. Dry passes mutate no caller state."""
    validate(cfg)
    if not apply:
        state = copy.deepcopy(state)
    out = dict(at=now, admitted=[], would_admit=[], dormant=dormant_entries(cfg), accounts={})
    if not cfg['enabled']:
        out['why'] = 'reserve work is off'
        return out
    import work_router as WR
    route = route or WR._route_offer_core
    jobs = state.setdefault('jobs', {})
    windows = state.setdefault('windows', {})
    for iid, job in list(jobs.items()):
        it = items.get(iid)
        if (AP.stamp(job['ends']) <= now and (it is None or
                (it.state in ('proposed','ready') and not getattr(it,'lease',None)))
                and not any(r.get('item') == iid for r in snap.get('runs') or ())):
            if apply and retire_job:
                retire_job(job)
                del jobs[iid]

    # Keep only unresolved intents and open jobs; completed IDs live in the
    # ledger, which supplies cross-reset deduplication without an endless cache.
    on = {a:r for a in (burn or {}).get('accounts', {}) if (r:=window(burn,a,now))}
    advanced_by = {}
    for account, row in on.items():
        reset = row['ends']
        old = windows.get(account)
        if not old or old['ends'] != reset:
            old = dict(ends=reset, since=now, progress={}, incident=0, alarm=False)
            windows[account] = old
        advanced = False
        for iid, job in jobs.items():
            if job['account'] != account:
                continue
            stamp = progress(job, items.get(iid), snap)
            # The initial projection of a filed-but-unstarted job is no progress.
            if stamp is not None and stamp != old['progress'].get(iid):
                if (old['progress'].get(iid) is not None
                        or getattr(items.get(iid), 'state', None) not in ('proposed', 'ready')
                        or any(r.get('item') == iid for r in snap.get('runs') or ())):
                    advanced = True
                old['progress'][iid] = stamp
        advanced_by[account] = advanced
    for iid in list(jobs):
        if iid in items and items[iid].state in CLOSED:
            del jobs[iid]
    for account, row in on.items():
        reset = row['ends']
        old = windows[account]
        prov = provider(account, snap)
        pool_model = None
        from gemini_lane import CLAUDE_POOL, bridge_claude_model
        if account == CLAUDE_POOL:
            pool_model = bridge_claude_model()
        eligible = [e for e in cfg['entries'] if prov in e['providers'] and e['sources']]
        # A Temporary Stop on Codex sends every reserve job elsewhere: no act of Operations ends that wait, so it is no
        # stall. The incident clock starts again when the stop ends.
        held = WR.codex_stop_for(offer(dict(item=PREFIX, provider=prov)), snap) if prov == 'codex' else None
        if held:
            eligible = []
            old.update(since=now, alarm=False)
            block = f"the Codex stop {held.get('act') or '-'} holds reserve jobs: {held.get('why') or 'no reason given'}"
        else:
            block = normal_blocker(snap, account, route)
        advanced = advanced_by[account]
        available = any(j['account'] == account for j in jobs.values())
        for entry in eligible:
            pending = [j for j in jobs.values() if j['entry']==entry['key']]
            # Existing jobs from a previous reset are never refiled onto a new pool.
            if len(pending) >= entry['max_queued'] and all(j['item'] in items and not j.get('pending_file') for j in pending):
                continue
            for target in candidates(entry, root):
                iid = target['item']
                retrying = iid in jobs and bool(jobs[iid].get('pending_file'))
                if iid in items and not retrying:
                    if items[iid].state not in CLOSED:
                        available = True
                    continue
                available = True
                if block:
                    break
                job = jobs.get(iid)
                if job is None:
                    if len(jobs) >= cfg['max_queued']:
                        block = 'reserve queue bound; waiting for an existing job'
                        break
                    if len(pending) >= entry['max_queued']:
                        continue
                    job = dict(target, account=account, provider=prov, ends=reset, model=pool_model)
                    job['title'] = ('Useful reserve work; source '+job['source']+' at '+job['source_sha256']+'. '+job['task']+
                        ' Stop safely midway if allowance ends. Land small value with evidence through normal checks; '
                        'make no user review pile. Read the source revision before acting; if superseded, close with proof. '
                        'Do not take a game or bridge. Use the normal launcher RESULT.md contract.')
                if job['account'] != account or job['ends'] != reset:
                    continue
                placed = route(offer(job), pool_snapshot(account,snap))
                if not placed.get('provider') or placed.get('account') != account:
                    block = placed.get('why') or 'no route on the expiring pool'
                    break
                if not apply:
                    out['would_admit'].append(iid)
                    jobs[iid] = job
                    if job not in pending:
                        pending.append(job)
                    continue
                job['pending_file'] = True
                jobs[iid] = job       # pass_once persists the intent before each filing
                try:
                    file_job(job)
                except (OSError, ValueError, subprocess.SubprocessError) as exc:
                    block = 'filing failed: '+str(exc)
                    break
                job.pop('pending_file', None)
                out['admitted'].append(iid)
                if job not in pending:
                    pending.append(job)
                advanced = True
        if advanced:
            old.update(since=now, alarm=False)
        if not available:
            block = block or 'no uncompleted selected source revision; dormant entries need concrete inputs'
        if not block:
            block = 'waiting for reserve claim, start or landed result'
        stalled = available and bool(eligible) and not advanced and now-old['since'] >= cfg['stalled_s']
        if stalled:
            if not old['alarm']:
                old['incident'] += 1
                old['alarm'] = True
            key = alarm_key(account, old)
            old['alarm_key'] = key
            why = f'{account} reset {reset}: measured points remain at risk; no reserve progress; blocker: {block}'
            if apply and signal:
                signal(key,why,now)
        old['progress'] = {i:s for i,s in old['progress'].items() if i in jobs}
        out['accounts'][account] = dict(ends=reset, blocker=block, stalled=bool(stalled), progress=advanced)
    # A fresh off reading stops signals; unknown or stale readings retain the prior incident.
    burn_at = AP.stamp((burn or {}).get('at'))
    burn_fresh = burn_at is not None and 0 <= now - burn_at <= AP.NOTICE_FRESH_S
    for account, old in list(windows.items()):
        if not burn_fresh or account in on:
            continue
        row = (burn or {}).get('accounts', {}).get(account)
        end = AP.stamp(old.get('ends'))
        if (row or {}).get('state') == 'off':
            old.update(since=now, alarm=False)
        elif not row and end is not None and end <= now:
            del windows[account]
    return out


def context():
    return dict(config=policy(), jobs=load_json(state_path(), {}).get('jobs', {}))


def route_jobs(offer_row, snap):
    ids = [offer_row.get('item'), *(offer_row.get('members') or ())]
    ids += [o.get('item') for o in offer_row.get('member_offers') or ()]
    return [i for i in ids if is_reserve(i)]


def route_guard(offer_row, snap, route):
    ids = route_jobs(offer_row,snap)
    if not ids:
        return None, None
    data = snap.get('reserve_work')
    try:
        data = data if data is not None else context()
        cfg, jobs = data['config'], data['jobs']
        if not cfg['enabled']:
            return 'reserve work is off', None
        burn = snap.get('burn_mode')
        if burn is None:
            burn = load_json(AP.plan_dir()/'burn_mode.json',{})
        accounts = set()
        for iid in ids:
            job = jobs.get(iid)
            if not job:
                return 'COULD NOT LOOK at reserve job '+iid, None
            current = window(burn,job['account'],snap['at'])
            if not current or current['ends'] != job['ends']:
                return 'reserve job waits for its measured Burn Mode window', None
            accounts.add(job['account'])
        if len(accounts) != 1:
            return 'reserve bundle crosses account pools', None
        account = accounts.pop()
        return normal_blocker(snap,account,route), account
    except Exception as exc:
        return 'COULD NOT LOOK at reserve work: '+str(exc), None


def offer_hold(iid, now):
    if not is_reserve(iid):
        return None
    try:
        import control_settings as CS
        if CS.setting('router.binds') is not True:
            return 'reserve work waits for the binding router'
        data = context()
        why, _ = route_guard(dict(item=iid),dict(at=now, reserve_work=data,
            burn_mode=load_json(AP.plan_dir()/'burn_mode.json',{}),offers=[]),lambda *a:None)
        return why
    except Exception as exc:
        return 'COULD NOT LOOK at reserve offer: '+str(exc)


def file_normal(job):
    """Ordinary CLI contract, idempotent after an intent or partial filing."""
    import model
    world = model.replay(model.read())
    cmd = [sys.executable,str(HERE/'cli.py')]
    # A program files this job, even when the pass runs inside a helper run (filing_gate.py would refuse it there).
    env = dict(os.environ,RIMFLOW_SEAT='BENCH',RM_FILING_PROGRAM='reserve_work')
    if job['item'] not in world.items:
        subprocess.run(cmd+['file',job['item'],'--for','BENCH','--needs','offline','--provider',job['provider'],
            '--title',job['title'],'--independent','one expendable source revision; no user review',
            '--why','Burn Mode reserve generator '+job['entry']],check=True,cwd=REPO,timeout=TB.PUBLISH_S,env=env)
    subprocess.run(cmd+['home',job['item'],'--home','pipeline:reserve-'+job['item'][-16:].lower(),
        '--group','reserve-work','--flag','LOOKS CURRENT','--reason','one selected reserve source revision'],check=True,cwd=REPO,timeout=TB.PUBLISH_S,env=env)
    subprocess.run(cmd+['shape',job['item'],'--enter','--publish',
        '--why','name this small reserve source for its ordinary Work intake'],check=True,cwd=REPO,timeout=TB.PUBLISH_S,env=env)


def retire_normal(job):
    import model
    item = model.replay(model.read()).items.get(job['item'])
    if item and item.state in ('proposed','ready') and not item.lease:
        env = dict(os.environ,RIMFLOW_SEAT='BENCH')
        subprocess.run([sys.executable,str(HERE/'cli.py'),'drop',job['item'],'--reason',
            'The reserve allowance window expired before a claim; this expendable source revision is retired.',
            '--why','reserve work cannot start after its allowance window','--publish'],check=True,cwd=REPO,timeout=TB.PUBLISH_S,env=env)


def alarm_key(account, row):
    return 'reserve-work:'+account+':'+hashlib.sha256(row['ends'].encode()).hexdigest()[:12]+':'+str(row['incident'])


def standing(now):
    """Dispatcher standing contract: unknown/stale is False, never a recovery."""
    try:
        cfg = policy()
        if not cfg['enabled']:
            return []
        state = load_json(state_path())
        if not 0 <= now-state['at'] <= AP.NOTICE_FRESH_S:
            return False
        burn = load_json(AP.plan_dir()/'burn_mode.json')
        at = AP.stamp(burn.get('at'))
        if at is None or not 0 <= now-at <= AP.NOTICE_FRESH_S:
            return False
        keys = []
        for account, old in state.get('windows',{}).items():
            row = (burn.get('accounts') or {}).get(account)
            end = AP.stamp(old.get('ends'))
            expired = end is not None and end <= now
            if row is None:
                if old.get('alarm') and not expired:
                    return False
                continue
            if row.get('state') == 'unmeasured':
                return False
            if window(burn,account,now) and old.get('alarm'):
                keys.append(alarm_key(account,old))
        return keys
    except Exception:
        return False


def signal_operations(key, why, now):
    import dispatcher
    import incident
    if not incident.signal(dispatcher.load_schedule(),'reserve-work:'+key.removeprefix('reserve-work:'),why,now):
        raise ValueError('Operations incident signals are disabled')


def pass_once(*, apply=False):
    """Serialize ledger intents. No provider or game starts at this door."""
    import control_settings as CS
    import model
    import work_router as WR
    now = time.time()
    cfg = policy()
    burn = load_json(AP.plan_dir()/'burn_mode.json',{})
    dormant = dormant_entries(cfg)
    if not cfg['enabled']:
        return dict(at=now, admitted=[], dormant=dormant, why='reserve work is off')
    has_on = any(window(burn,a,now) for a in burn.get('accounts',{}))
    path = state_path()
    peek = load_json(path,{})
    if not has_on and not peek.get('jobs') and not peek.get('windows'):
        return dict(at=now, admitted=[], dormant=dormant, why='no fresh measured Burn Mode window')
    if CS.setting('router.binds') is not True:
        return dict(at=now, admitted=[], dormant=dormant, why='reserve work waits for the binding router')
    lock = None
    try:
        if apply:
            path.parent.mkdir(parents=True,exist_ok=True)
            lock = open(str(path)+'.lock','a')
            fcntl.flock(lock,fcntl.LOCK_EX)
        state = load_json(path,{})
        if not has_on and not state.get('jobs') and not state.get('windows'):
            return dict(at=now, admitted=[], dormant=dormant, why='no fresh measured Burn Mode window')
        if has_on:
            items = model.replay(model.read()).items
            snap = WR.collect(scope='plan',reserve=True)
        elif state.get('jobs'):
            items = model.replay(model.read()).items
            expired = any((AP.stamp(j.get('ends')) or float('inf')) <= now for j in state['jobs'].values())
            snap = WR.collect(scope='plan',reserve=True) if expired else dict(runs=[], offers=[])
        else:
            items, snap = {}, dict(runs=[], offers=[])
        # Save the intent first. A crash after a successful file leaves the same
        # stable ID to repair, never a second job.
        def file_job(job):
            save(path,state)
            file_normal(job)
        result = step(cfg,burn,snap,state,items,now,file_job=file_job,signal=signal_operations,retire_job=retire_normal,apply=apply)
        if apply:
            state['at'] = now
            state['reading'] = result
            save(path,state)
        return result
    finally:
        if lock:
            lock.close()


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('status','pass'))
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args(argv)
    try:
        if args.command == 'status':
            cfg = policy()
            result = dict(config=cfg, dormant=dormant_entries(cfg), state=load_json(state_path(), {}))
        else:
            result = pass_once(apply=args.apply)
        print(json.dumps(result,indent=2))
        return 0
    except Exception as exc:
        print('COULD NOT LOOK: reserve work: '+str(exc),file=sys.stderr)
        return 2

if __name__=='__main__':
    raise SystemExit(main())
