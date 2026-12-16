#!/usr/bin/env python3
"""Facts, ordering and recorded cgroup effects for the who-starts-next router rule.

Boundary: design/specs/2026-12-10-who-starts-next/boundary.md. Pure planning is separate from admit's state/effects.
"""
from contextlib import contextmanager
import fcntl
import json
import math
import os
from pathlib import Path
import re
import shlex
import subprocess
import time

KEYS = ('router.waiting_starts', 'router.start_share_c', 'router.start_share_d', 'router.start_share_e',
        'router.review_freeze_wait_s')
KINDS = ('judge', 'repair', 'build', 'design', 'review')


def number(n):
    return type(n) in (int, float) and math.isfinite(n)


def policy():
    import control_settings as CS
    try:
        on = CS.setting(KEYS[0])
    except Exception:
        return dict(enabled=False)
    if on is not True:
        return dict(enabled=False)
    try:
        raw = CS.read_snapshot(KEYS)
        p = dict(enabled=True, **{k: raw[n] for k,n in zip(
            ('c_share','d_share','e_share','freeze_wait_s'), KEYS[1:])})
        validate(p)
        return p
    except Exception as exc:
        return dict(enabled=True, unread='waiting-start settings: '+str(exc))


def validate(p):
    c,d,e,w = (p.get(k) for k in ('c_share','d_share','e_share','freeze_wait_s'))
    if not all(number(v) for v in (c,d,e,w)) or not 0 < e < d < c < 1 or w <= 0:
        raise ValueError('set 0 < E share < D share < C share < 1 and a positive freeze wait before enabling')


def rank(offer, snap):
    """Never trust a requested rank. Dependencies are read by project() or supplied as recorded replay facts."""
    fix = offer.get('fix_impact') if offer.get('kind') == 'fresh_reader' else None
    impact = fix if isinstance(fix,dict) else offer.get('impact') or {}
    kind = (offer.get('fix_kind') or 'repair') if offer.get('kind') == 'fresh_reader' else offer.get('kind')
    if offer.get('kind') == 'fresh_reader' and kind not in KINDS: kind='repair'
    if kind not in KINDS:
        if offer.get('blind_judge'): kind='judge'
        elif offer.get('is_review') or offer.get('read_only'): kind='review'
        elif offer.get('stage') in ('design','designer','coverage') or offer.get('work') == 'design': kind='design'
        else: kind='build'
    unread = list(impact.get('unread') or [])
    if unread: cls='C'
    elif impact.get('live_holders'): cls='A'
    elif impact.get('blocked_mods'): cls='B'
    elif impact.get('design_only'): cls='D'
    elif impact.get('mod_stage') or (offer.get('mod') and kind not in ('design','review')): cls='C'
    elif impact.get('independent') is True and (kind == 'review' or fix is not None): cls='E'
    else:
        cls='C'; unread.append('what waits on '+str(offer.get('item') or 'this start'))
    remaining=snap.get('stages_left') or {}
    targets=impact.get('blocked_mods') or [offer.get('mod')]
    known=[remaining[m] for m in targets if number(remaining.get(m))]
    left=impact.get('stages_left',min(known) if known else None)
    left=left if number(left) and left >= 0 else 1e9
    first=offer.get('first_at', offer.get('at', snap.get('at',0)))
    first=first if number(first) else snap.get('at',0)
    live_loop = bool(offer.get('live_loop') or (cls == 'A' and kind in ('judge', 'repair') and not offer.get('paperwork')
                     and offer.get('kind') != 'fresh_reader'))
    start_priority = 0 if offer.get('emergency') else 1 if live_loop else 2
    return dict(start_priority=start_priority,rank=cls,rank_kind=kind,stages_left=left,first_at=first,unread_facts=unread,
                rank_why='; '.join(unread) if unread else str(impact))


def key(row):
    return (row.get('start_priority', 2), row['rank'], KINDS.index(row['rank_kind']),row['stages_left'],row['first_at'],row.get('item',''))


def project(offer, snap):
    """Read evidence, not a caller's adjective. Historical fixtures already carry frozen dependency facts."""
    if ('impact' in offer or 'fix_impact' in offer) and not offer.get('_projected'):
        return dict(offer)
    members=offer.get('member_offers')
    if members:
        ranked=[project(m,snap) for m in members]
        strict=min(ranked,key=lambda o:key(dict(o,**rank(o,snap))))
        return dict(offer,impact=strict.get('impact'),kind=strict.get('kind'),mod=strict.get('mod'),_projected=True)
    out=dict(offer); facts={}; mod=offer.get('mod'); kind=offer.get('kind')
    blockers=snap.get('readiness_blocks')
    if blockers is None:
        facts['unread']=['open readiness paths']
    else:
        blocked=[m for m,ids in blockers.items() if offer.get('item') in ids or
                 any(i in ids for i in offer.get('members') or [])]
        if blocked: facts['blocked_mods']=blocked
    # A design coverage judge holds only a design, even though the kind tie-break remains judge.
    design=offer.get('work') == 'design' or offer.get('stage') in ('design','designer','coverage','design_lock')
    in_live_loop = offer.get('stage') == 'in_game' and offer.get('needs') in ('bridge', 'game-up')
    if not design and (kind in ('judge','repair','fresh_reader') or in_live_loop) and mod:
        live=[r['unit'] for r in snap.get('runs') or [] if r.get('mod')==mod and r.get('builder') and not r.get('ended')]
        if live:
            facts['live_holders']=live
            if in_live_loop and kind != 'fresh_reader': out['live_loop']=True
        elif snap.get('runs') is None: facts.setdefault('unread',[]).append('live holders of '+mod)
    if design: facts['design_only']=True
    elif mod: facts['mod_stage']=mod
    elif offer.get('is_review') or offer.get('independent_review'):
        # Only named independent reads/polish are E; a generic read-only request is insufficient.
        facts['independent']=True
    elif not facts.get('blocked_mods') and not facts.get('live_holders'):
        facts.setdefault('unread',[]).append('start dependencies')
    if kind == 'fresh_reader':
        facts['mod_stage']=mod or 'published fix close'
        # The close-gating read inherits recorded fix facts when its item is still waiting/running.
        parent=offer.get('fix_item')
        for r in snap.get('waiting') or []:
            if parent and r.get('item')==parent:
                out['fix_impact']=r.get('impact');out['fix_kind']=r.get('kind','repair')
    out['impact']=facts
    out['_projected']=True
    return out


def lowered(snap, cls, p):
    if cls in ('A','B'): return snap
    share=p.get(cls.lower()+'_share'); machines={}
    for name,h in snap['machines'].items():
        h=dict(h); load,line=h.get('load'),h.get('load_line')
        why=None
        if not number(load) or not number(line) or not number(share):
            why='COULD NOT LOOK: class '+cls+' load, machine line or stored start share'
        elif load >= line*share:
            why=f'class {cls} start line: load {load:g} >= {share:g} x machine line {line:g}'
        if why:
            h.update(load_open=False,load_why=why,gemini_load_open=False,gemini_why=why)
        machines[name]=h
    return dict(snap,machines=machines)


def machines_for(offer, snap):
    import machine_route as MR
    pins=offer.get('pins') or {}; m=pins.get('machine') or offer.get('machine') or offer.get('judge_prefer')
    if not m and pins.get('game'):
        import work_router as R
        m=R.game_host(R.canonical_game(pins['game']))
    return [MR.canonical_machine(m)] if m else list(snap['machines'])


def plan(offers, snap, route, p):
    """One order across lanes. A blocked higher start cannot reserve room behind its account/hold/disk stop."""
    if not p.get('enabled'): return [route(o,snap) for o in offers]
    try: validate(p)
    except ValueError as exc:
        return [dict(route(o,snap),provider=None,machine=None,why=p.get('unread') or str(exc)) for o in offers]
    pending={o['item']:o for o in snap.get('waiting') or []}
    for o in offers: pending[o['item']]=o
    ordered=[dict(q,**rank(q,snap)) for q in (project(o,snap) for o in pending.values())]
    ordered.sort(key=key); results={}; ahead={}
    for offer in ordered:
        cls=offer['rank']; adjusted=lowered(snap,cls,p)
        mm={n:dict(h) for n,h in adjusted['machines'].items()}
        for n,prior in ahead.items():
            if n in mm:
                why=f'waiting behind class {prior["rank"]} {prior["item"]}: {prior.get("why", "higher router rank")}'
                mm[n].update(load_open=False,load_why=why,gemini_load_open=False,gemini_why=why)
        adjusted=dict(adjusted,machines=mm)
        row=dict(route(offer,adjusted),**rank(offer,snap))
        row['load_wait_machines']=[]
        # Check load as a distinct fact, preserving every other brake in route(). This is a pure eligibility
        # counterfactual; no effect or permission is issued from this result.
        open_load={}
        for n,h in snap['machines'].items():
            h=dict(h)
            gw=str(h.get('gemini_why') or '')
            if not gw or 'load' in gw.lower(): h.update(gemini_load_open=True,gemini_why=None)
            h.update(load_open=True,load_why=None,load=0)
            open_load[n]=h
        room=route(offer,dict(snap,machines=open_load))
        candidates=machines_for(offer,snap)
        if room.get('provider') and not row.get('provider'):
            n=room.get('machine')
            if n in candidates:
                ahead.setdefault(n,row)
                if not row.get('provider') and not snap['machines'][n].get('load_open'):
                    row['load_wait_machines']=[n]
        if row.get('provider'): ahead.setdefault(row['machine'],row)
        results[offer['item']]=row
    ids={o['item'] for o in offers}
    return [results[o['item']] for o in ordered if o['item'] in ids]


def state_path():
    import doorbell
    return Path(os.environ.get('RM_WAITING_STARTS_STATE') or (Path(doorbell.state_dir())/'waiting_starts.json'))


def empty(): return dict(waiting={},running={},frozen={},lost={},events=[])


def read(path=None):
    try: s=json.loads(Path(path or state_path()).read_text())
    except FileNotFoundError: return empty()
    if not isinstance(s,dict) or any(not isinstance(s.get(k),t) for k,t in
            (('waiting',dict),('running',dict),('frozen',dict),('events',list))):
        raise ValueError('waiting-start state has unreadable fields')
    return s


@contextmanager
def transaction(path=None):
    p=Path(path or state_path());p.parent.mkdir(parents=True,exist_ok=True)
    import test_process
    if test_process.under_test() and path is None and not os.environ.get('RM_WAITING_STARTS_STATE'):
        raise OSError('test process writes no live waiting-start state')
    with p.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX); s=read(p)
        yield s
        save(s,p)


def save(s, path=None):
    p=Path(path or state_path());tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(s,allow_nan=False)+'\n');tmp.replace(p)


def systemctl(verb, unit, machine):
    import machine_route as MR
    import time_budget
    if not re.fullmatch(r'rm-[a-zA-Z0-9_.:@-]+(?:\.service)?',unit):
        raise ValueError('unrecognised review unit '+unit)
    cmd=['systemctl','--user',verb,unit]
    if MR.canonical_machine(machine) != MR.this_machine():
        cmd=['ssh','-o','BatchMode=yes','-o','ConnectTimeout=10',MR.PROBE_TARGET[machine],shlex.join(cmd)]
    r=subprocess.run(cmd,text=True,capture_output=True,timeout=time_budget.CALL_S)
    return r.returncode==0,(r.stdout+r.stderr).strip() or ('exit '+str(r.returncode))


def codex_at_line_now():
    """True when Codex's answer to `./acct can-use codex` is NO (codex_advice LINE); a blind answer is False."""
    import codex_advice
    return codex_advice.advice()["state"] == "LINE"


def maintain(s, snap, p, effect=systemctl, checkpoint=None, codex_at_line=codex_at_line_now):
    """Run only from an applying admission. Each successful freeze is persisted before the next unit operation. A Codex
    unit (rm-codex-*) is not thawed while Codex is at its leave line: it stays frozen and keeps its record (page
    design/specs/2026-11-27-codex-lane/boundary.md, a codex unit is not thawed at the line)."""
    now=snap['at']
    actions=[('thaw',unit,rec.get('machine')) for unit,rec in s['frozen'].items()
             if rec.get('end_thaw_pending')]
    for machine,h in snap['machines'].items():
        ab=[w for w in s['waiting'].values() if w.get('rank') in ('A','B') and machine in w.get('load_wait_machines',[])]
        waiting_ab=[w for w in s['waiting'].values() if w.get('rank') in ('A','B') and machine in machines_for(w,snap)]
        should_freeze=p.get('enabled') and any(now-w.get('load_since',now)>p['freeze_wait_s'] for w in ab)
        room=(number(h.get('load')) and number(h.get('load_line')) and number(p.get('e_share')) and h['load']<h['load_line']*p['e_share'])
        for unit,run in list(s['running'].items()):
            if run.get('machine')!=machine: continue
            if should_freeze and run.get('rank')=='E' and run.get('rank_kind')=='review' and unit not in s['frozen']:
                actions.append(('freeze',unit,machine))
            elif unit in s['frozen'] and not s['frozen'][unit].get('end_thaw_pending') and (not p.get('enabled') or (not waiting_ab and room)):
                actions.append(('thaw',unit,machine))
    at_line=None
    for verb,unit,machine in list(actions):
        if verb=='thaw' and unit.startswith('rm-codex-') and not s['frozen'].get(unit,{}).get('end_thaw_pending'):
            at_line=codex_at_line() if at_line is None else at_line
            if at_line:
                actions.remove((verb,unit,machine))
                s['events'].append(dict(at=now,verb='keep',unit=unit,machine=machine,ok=True,
                                        why='Codex is at its leave line: the unit stays frozen'))
    for verb,unit,machine in actions:
        # Persist ownership intent first: a crash after systemctl freeze still leaves a unit we can thaw.
        if verb=='freeze':
            s['frozen'][unit]=dict(at=now,verb=verb,unit=unit,machine=machine,ok=None,why='operation pending')
        if checkpoint: checkpoint(s)
        try: ok,why=effect(verb,unit,machine)
        except Exception as exc: ok,why=False,str(exc)
        event=dict(at=now,verb=verb,unit=unit,machine=machine,ok=ok,why=why)
        s['events'].append(event)
        if ok:
            if verb=='freeze':
                s['frozen'][unit]=event
                s.setdefault('exposed',{})[unit]=dict(event)
            else:
                s['frozen'].pop(unit,None)
                exposure = s.get('exposed', {}).get(unit)
                if exposure:
                    exposure['thawed_at'] = now
        elif verb=='freeze' or unit_gone(why):
            s['frozen'].pop(unit,None)
        if checkpoint: checkpoint(s)
    return actions


def unit_gone(why):
    """True when systemd's answer to a thaw says that the unit no longer exists ("Unit <name> not found."; read on
    Archmagi 2026-12-11 for an ended transient unit). Nothing is frozen then, so its freeze record is dropped and no
    thaw is sent again. Any other failure (a machine that does not answer) keeps the record for the next try."""
    return isinstance(why,str) and ('not found' in why or 'not loaded' in why)


def drop_stale_mod_stages(s, offers, snap):
    """A mod-stage waiter that no caller will ask for again is not a waiter: the same mod and stage is now asked
    under another version, or the mod already has a live builder run. Waiters of other kinds are left alone;
    they wait for load or room and keep the start order."""
    current={(o.get('mod'),o.get('stage')):o['item'] for o in offers if o.get('kind')=='mod_stage'}
    runs=snap.get('runs')
    live={r.get('mod') for r in runs or [] if r.get('mod') and r.get('builder') and not r.get('ended')}
    asked={o['item'] for o in offers}
    for iid,req in list(s['waiting'].items()):
        if req.get('kind')!='mod_stage' or iid in asked: continue
        newer=current.get((req.get('mod'),req.get('stage')))
        if (newer and newer!=iid) or (runs is not None and req.get('mod') in live):
            s['waiting'].pop(iid)


REFUSED_PREFIX='refused: '


def tell_refusal(req, row, now, tell=None):
    """A refusal that no wait ends (an order against a reservation, an order against the stated model) is told to the
    Conductor once per ticket and per reason, in the Conductor log. Danger: such a ticket sat in the waiting list
    for 2 hours with no word to anyone (2026-12-10, two control-store tickets ordered to Claude and refused as
    graphics), and its work was lost without a notice. A log that cannot be written is kept on the request
    (`refusal_tell_error`) and the admission goes on: the list's order never depends on the log."""
    why=row.get('why') or ''
    if row.get('provider') or not why.startswith(REFUSED_PREFIX):
        req.pop('refusal_told',None);req.pop('refusal_tell_error',None);return
    if req.get('refusal_told')==why: return
    text=('router refuses %s for good until its order or the reservation changes: %s. To end it: `rimflow provider %s '
          '--to <provider>` or lift the reservation (`./pipe settings router.reservations`).' % (row['item'],why[len(REFUSED_PREFIX):],row['item']))
    try:
        if tell is None:
            import detached_helper as DH
            tell=lambda t,n: DH.conductor_line(t,n,head='NEEDS CONDUCTOR (router refusal)',owed=True)
        tell(text,now);req['refusal_told']=why;req.pop('refusal_tell_error',None)
    except Exception as exc:  # noqa: BLE001  the log could not be written: say so on the request, try again next tick
        req['refusal_tell_error']='%s: %s'%(type(exc).__name__,exc)


def admit(offers, snap, route, p=None, *, path=None, effect=systemctl, tell=None):
    p=p if p is not None else policy()
    if not p.get('enabled'):
        # Disabling is reversible: release freezes that this rule owns, and retain the historical events. With no
        # frozen unit there is nothing to thaw, so the state is not locked or written (test switch_off_writes_nothing).
        if Path(path or state_path()).exists() and read(path).get('frozen'):
            with transaction(path) as s: maintain(s,snap,p,effect,checkpoint=lambda v: save(v,path))
        return [route(o,snap) for o in offers]
    validate(p)
    with transaction(path) as s:
        now=snap['at']
        wanted={o['item'] for o in offers}
        for o in offers:
            prev=s['waiting'].get(o['item']) or {}
            req=project(o,snap); req['first_at']=prev.get('first_at',now)
            if o.get('kind')=='fresh_reader':
                parent=o.get('parent_unit') or os.environ.get('RM_ROLE_UNIT') or os.environ.get('RM_DETACHED_UNIT')
                fix=s['running'].get(parent)
                if fix:
                    req.update(fix_impact=fix.get('impact'),fix_kind=fix.get('kind') or 'repair')
            if 'load_since' in prev: req['load_since']=prev['load_since']
            for k in ('refusal_told','refusal_tell_error'):
                if k in prev: req[k]=prev[k]
            s['waiting'][o['item']]=dict(req,**rank(req,snap))
        for iid,req in list(s['waiting'].items()):
            # A synchronous request (fresh reads have generated RIM... ids) is live evidence of owed work.
            # Only abandoned waits are pruned by the ledger; the current request must receive a route or a wait.
            if snap.get('open_items') is not None and iid.startswith('RIM') and iid not in snap['open_items'] and iid not in wanted:
                s['waiting'].pop(iid);continue
            req=project(req,snap)
            s['waiting'][iid]=dict(req,**rank(req,snap))
        drop_stale_mod_stages(s,offers,snap)
        all_offers=list(s['waiting'].values())
        parent=os.environ.get('RM_ROLE_UNIT') or os.environ.get('RM_DETACHED_UNIT')
        if parent and parent in s['running'] and any(rank(o,snap)['rank']!='E' for o in offers):
            s['running'][parent]['rank']='C'
            s['running'][parent]['rank_kind']='repair'
        rows=plan(all_offers,dict(snap,waiting=[]),route,p)
        for row in rows:
            req=s['waiting'][row['item']]
            req.update(why=row.get('why'),load_wait_machines=row.get('load_wait_machines') or [])
            if req['load_wait_machines']: req.setdefault('load_since',now)
            else: req.pop('load_since',None)
            tell_refusal(req,row,now,tell)
        maintain(s,snap,p,effect,checkpoint=lambda v: save(v,path))
        for r in rows:
            # A mod-stage start, and a blind-round look (judge, stage blind_challenge: the dispatch tick asks for it
            # only while its mod reaches that stage), is re-asked every tick from live state, so a routable one that
            # nobody asked for in this reading is started by its next ask or dropped here; it never holds a slot for a
            # later reading. Evidence: judge:Ignition:blind_round read "has a free Claude slot" for 40 minutes while
            # every class C launch queued behind it, 2026-12-10 (the tick no longer reached the look).
            held=s['waiting'].get(r['item'])
            if r.get('provider') and held and r['item'] not in wanted and (held.get('kind')=='mod_stage' or (
                    held.get('kind')=='judge' and held.get('stage')=='blind_challenge' and held.get('mod'))):
                s['waiting'].pop(r['item'])
        out=[r for r in rows if r['item'] in wanted]
        for r in out:
            if r.get('provider'):
                req=s['waiting'].pop(r['item']);req.update(machine=r['machine'])
                s.setdefault('granted',{})[r['item']]=req
        return out


def started(item, unit, machine, *, request=None, path=None):
    if not policy().get('enabled'): return
    with transaction(path) as s:
        req=s.setdefault('granted',{}).pop(item,None) or s['waiting'].pop(item,None)
        if request: req=dict(request,**rank(request,{}))
        if req:
            s['running'][unit]=dict(req,machine=machine)


def _freeze_at(s, unit, ended_at):
    for name in (unit, unit.removesuffix('.service')):
        active = s['frozen'].get(name)
        if active and not active.get('end_thaw_pending') and (not number(ended_at) or active['at'] <= ended_at):
            return active['at']
        exposure = s.get('exposed', {}).get(name)
        if not exposure or not number(ended_at):
            continue
        thawed_at = exposure.get('thawed_at')
        if number(thawed_at) and exposure['at'] <= ended_at <= thawed_at:
            return exposure['at']
    return None


def freeze_cause(unit, *, ended_at=None, path=None):
    """Attribute an observed end to a freeze that covered it."""
    try:
        s = read(path)
        units = (unit, unit.removesuffix('.service'))
        lost = next((s.get('lost', {}).get(u) for u in units if s.get('lost', {}).get(u)), None)
        if lost:
            return lost
        at = _freeze_at(s, unit, ended_at)
    except (OSError, ValueError) as exc:
        return 'system failure: the review-freeze state could not be read: ' + str(exc)
    return 'system failure during review freeze at ' + str(at) if at is not None else None


def journal_end(unit, success, *, ended_at=None, path=None, effect=None):
    if not unit or not Path(path or state_path()).exists():
        return
    with transaction(path) as s:
        at = _freeze_at(s, unit, ended_at)
        if at is not None and not success:
            s.setdefault('lost', {})[unit] = 'system failure during review freeze at ' + str(at)
        for name in dict.fromkeys((unit, unit.removesuffix('.service'))):
            _thaw_before_forget(s, name, path, effect)
            s['running'].pop(name, None)
            s.get('exposed', {}).pop(name, None)


def _thaw_before_forget(s, name, path, effect):
    """A frozen record is the only thing a thaw is sent by, so it is never dropped while its unit may still be frozen.
    Danger guarded: a unit frozen with no record stays frozen for ever and no stop order reaches it
    (rm-fw-mutation-census, 25 h, 2026-12-10). On the live state the thaw goes to systemd; a thaw of a unit that is
    gone fails and harms nothing. A state file of a test sends none unless the test gives its own effect."""
    rec = s['frozen'].get(name)
    if not rec: return
    effect = effect or (systemctl if path is None else None)
    if effect is None:
        s['frozen'].pop(name, None)  # Explicit fixture paths simulate cleanup without systemd.
        return
    machine = rec.get('machine') or (s['running'].get(name) or {}).get('machine')
    try: ok, why = effect('thaw', name, machine)
    except Exception as exc: ok, why = False, str(exc)
    s['events'].append(dict(at=rec.get('at'), verb='thaw', unit=name, machine=machine, ok=ok, why='at end: ' + str(why)))
    if ok or unit_gone(why):
        s['frozen'].pop(name, None)
    else:
        rec.update(machine=machine, end_thaw_pending=True)


def ended(unit, *, path=None, effect=None):
    with transaction(path) as s:
        _thaw_before_forget(s, unit, path, effect)
        s['running'].pop(unit,None)
        s.get('exposed',{}).pop(unit,None)


def restart_frozen(cst, iid, rec, result, end, now, *, path=None, files=None):
    cause=freeze_cause(rec.get('unit') or '', ended_at=(end or {}).get('ended_at'), path=path)
    successful=isinstance(result,dict) and (result.get('state')=='whole_returned' or result.get('outcome')=='done')
    if not cause or successful: return False
    import route_journal as RJ
    RJ.safe_record_end(unit=rec['unit'],job=iid,outcome=RJ.OUTCOME_KILLED_SYSTEM,cause=cause,now=(end or {}).get('ended_at') or now)
    if files: files(iid,(rec.get('request') or {}).get('paths') or [],False)
    cst['items'][iid]={**{k:rec[k] for k in ('request','queued_at','direct','whole','routes_tried','voids') if k in rec},
                       'state':'queued','at':now,'why':cause,'system_failure':True}
    ended(rec['unit'],path=path)
    return True


def oldest(s, now):
    out={}
    for cls in ('D','E'):
        rows=[r for r in s['waiting'].values() if r.get('rank')==cls]
        r=min(rows,key=lambda r:r['first_at']) if rows else None
        out[cls]=None if r is None else dict(item=r['item'],age_s=max(0,now-r['first_at']),why=r.get('why') or 'awaiting router admission')
    return out


def status_line(now=None, state=None):
    try:
        if hasattr(now,'timestamp'): now=now.timestamp()
        d=oldest(state if state is not None else read(),time.time() if now is None else now)
    except (OSError,ValueError,KeyError) as exc:
        return 'Oldest waiting design and review: COULD NOT LOOK: '+str(exc)
    return 'Oldest waiting '+ '; '.join(
        label+(': none' if d[cls] is None else f': {d[cls]["item"]}, {d[cls]["age_s"]/60:.1f} min, {d[cls]["why"]}')
        for cls,label in (('D','design'),('E','review')))
