#!/usr/bin/env python3
"""Guard expiring useful work, pool boundaries and Operations evidence, offline."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import reserve_work as RW
import work_router as WR
import selftest_work_router as SWR
from selftest_work_router import NOW


def snapshot(codex_stop=None, **kw):
    # The key keeps every test off the live control store, which work_router.codex_stop_of reads when the key is absent.
    return dict(SWR.snapshot(**kw), codex_stop=codex_stop)


def config():
    # budget: fixture
    return dict(enabled=True, max_queued=2, stalled_s=1200, entries=[
        dict(key="docs", task="Read one document for contradictions; fix a concrete error with evidence.",
             sources=["design/*.md"], providers=["codex", "gemini", "claude"], max_queued=1)])


def burn(now=NOW, state="on", risk=12, ends=None):
    return dict(at=RW.AP.iso(now), accounts={"codex": dict(state=state, at_risk_pts=risk,
                ends=RW.AP.iso(ends or NOW+7200))})


def setup(tmp):
    root=Path(tmp); (root/"design").mkdir(); (root/"design/a.md").write_text("One small useful source")
    (root/"design/b.md").write_text("Another source")
    return root


def route(offer, snap):
    return dict(item=offer["item"], provider="codex", account="codex", machine="Archmagi", why="room")


def t_standing_list_generates_small_deduplicated_jobs():
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); state={}; items={}; filed=[]
        def file_job(job):
            filed.append(job); items[job["item"]]=SimpleNamespace(state="proposed", history=[])
        kwargs=dict(root=root, file_job=file_job, route=route)
        first=RW.step(config(), burn(), snapshot(), state, items, NOW, **kwargs)
        assert len(filed)==1 and first["admitted"]==[filed[0]["item"]], first
        job=filed[0]; assert job["source"]=="design/a.md" and "source" in job["title"].lower()
        RW.step(config(), burn(), snapshot(), state, items, NOW+10, **kwargs)
        assert len(filed)==1, filed
        items[job["item"]].state="done"
        RW.step(config(), burn(), snapshot(), state, items, NOW+20, **kwargs)
        assert len(filed)==2 and filed[1]["source"]=="design/b.md" and filed[0]["item"]!=filed[1]["item"], filed
        # Completed sources are not re-filed across reset windows; unchanged sources keep one stable ID across windows,
        # while a revised source produces a new job ID.
        items[filed[1]["item"]].state="done"
        RW.step(config(), burn(NOW+30, ends=NOW+10000), snapshot(), state, items, NOW+30, **kwargs)
        assert len(filed)==2, filed
        fresh_state={}; fresh_filed=[]
        RW.step(config(), burn(NOW+40, ends=NOW+14000), snapshot(), fresh_state, {}, NOW+40,
                root=root, file_job=fresh_filed.append, route=route)
        assert len(fresh_filed)==1 and fresh_filed[0]["item"]==filed[0]["item"], (fresh_filed, filed[0])
        (root/"design/a.md").write_text("One small useful source, revised")
        RW.step(config(), burn(NOW+50, ends=NOW+10000), snapshot(), state, items, NOW+50, **kwargs)
        assert len(filed)==3 and filed[2]["source"]=="design/a.md" and filed[2]["item"]!=filed[0]["item"], filed
        # A recorded intent survives a failed filing and retries the same ID.
        state2={}; ids=[]
        def crash(job): ids.append(job["item"]); raise OSError("filing unavailable")
        RW.step(config(), burn(), snapshot(), state2, {}, NOW, root=root, file_job=crash, route=route)
        RW.step(config(), burn(), snapshot(), state2, {}, NOW+10, root=root, file_job=crash, route=route)
        assert len(ids)==2 and ids[0]==ids[1], ids
        # A closed job from an inactive pool must not consume another pool's queue bound.
        snap_multi=snapshot(); snap_multi["accounts"]["agy"]=dict(snap_multi["accounts"]["steven"],provider="Gemini",left=80,line=20)
        state3={}; items3={}; filed3=[]
        def file3(job):
            filed3.append(job); items3[job["item"]]=SimpleNamespace(state="proposed", history=[])
        RW.step(config(), burn(), snap_multi, state3, items3, NOW, root=root, file_job=file3, route=route)
        assert len(filed3)==1 and filed3[0]["account"]=="codex"
        done_id=filed3[0]["item"]; items3[done_id].state="done"
        bm_agy=dict(at=RW.AP.iso(NOW+30), accounts={
            "codex": dict(state="off", at_risk_pts=0, ends=RW.AP.iso(NOW+7200)),
            "agy": dict(state="on", at_risk_pts=12, ends=RW.AP.iso(NOW+7200)),
        })
        res_agy=RW.step(config(), bm_agy, snap_multi, state3, items3, NOW+30, root=root, file_job=file3)
        assert done_id not in state3["jobs"] and len(filed3)==2 and filed3[1]["account"]=="agy", (res_agy, state3)


def t_a_ready_row_the_ticket_lane_refuses_does_not_block_reserve_work():
    # Danger: seven rows that the lane read "held" under a stop counted as ready work, so no reserve job started on
    # an expiring account (incident reserve-work:steven, 2026-12-23).
    items={}
    for iid in ("HELD", "LAUNCH"):
        item=WR.model.Item(iid, 0); item.title="Ready work"; item.home={"home": "pipeline:test"}; items[iid]=item
    # "reshape" and "chain_stop" launch nothing until a hand acts; "bundle_live" waits for its home's live bundle to end
    # and "bundle_hold" for a larger bundle, hours each; "waits_game" and "judge_waits_game" wait for a free live game;
    # "pool_wait", "provider_waits", "no_cap", "handoff_park", and "climb_tried" start nothing on the expiring pool;
    # "pool_full", "slots_full", "account_hold", "router_waits", and "launch" wait only for room or launch now.
    for decision, blocks in (("held", False), ("handoff_wait", False), ("handoff_park", False), ("reshape", False),
                             ("chain_stop", False), ("bundle_live", False), ("bundle_hold", False),
                             ("waits_game", False), ("judge_waits_game", False), ("pool_wait", False),
                             ("provider_waits", False), ("no_cap", False), ("climb_tried", False),
                             ("pool_full", True), ("slots_full", True), ("account_hold", True),
                             ("router_waits", True), ("launch", True)):
        iid="LAUNCH" if blocks else "HELD"
        lane={"items": {iid: {"decision": decision, "stage": "ready", "why": "the lane's reason"}}}
        with patch.object(WR.MW, "mods", return_value=set()), patch.object(WR.order_signals, "prose_text", return_value=""):
            offers=WR.offer_rows(items, lane, {}, {}, NOW, {})
        assert [o["item"] for o in offers]==[iid], offers
        with tempfile.TemporaryDirectory() as tmp:
            filed=[]
            r=RW.step(config(), burn(), snapshot(offers=offers), {}, {}, NOW, root=setup(tmp),
                      file_job=filed.append, route=route)
        assert bool(filed) is not blocks, (decision, r)
        # The router's reserve gate must also ignore LANE_REFUSES rows and still park behind pool_full/launch.
        job=dict(item=RW.PREFIX+"DOCS_0123456789ABCDEF", provider="codex", account="codex",
                 ends=burn()["accounts"]["codex"]["ends"])
        snap=snapshot(offers=offers)
        snap.update(burn_mode=burn(), reserve_work=dict(config=config(), jobs={job["item"]: job}))
        with patch.object(WR, "_route_offer_core", side_effect=lambda o,s,*a: route(o,s)):
            placed=WR._route_offer(RW.offer(job), snap)
        assert (placed["provider"] is not None) is not blocks, (decision, placed)


def t_burn_mode_starts_only_on_its_pool_after_ready_work():
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); cfg=config(); off_cfg=dict(cfg, enabled=False); filed=[]; snap=snapshot(offers=[dict(item="NORMAL")]); state={}
        r_off=RW.step(off_cfg, burn(), snapshot(), {}, {}, NOW, root=root, file_job=filed.append, route=route)
        assert not filed and "off" in (r_off.get("why") or ""), r_off
        r=RW.step(cfg, burn(), snap, state, {}, NOW, root=root, file_job=filed.append, route=route)
        assert not filed and "NORMAL" in r["accounts"]["codex"]["blocker"], r
        snap["offers"]=[]
        RW.step(cfg, burn(), snap, state, {}, NOW+1, root=root, file_job=filed.append, route=route)
        assert len(filed)==1
        job=filed[0]; offer=dict(item=job["item"], provider_order="codex")
        snap.update(burn_mode=burn(), reserve_work=dict(config=cfg, jobs=state["jobs"]))
        with patch.object(WR, "_route_offer_core", side_effect=lambda o,s,*a: route(o,s)):
            assert WR._route_offer(offer,snap)["account"]=="codex"
            snap["burn_mode"]=burn(state="off")
            assert WR._route_offer(offer,snap)["provider"] is None
            snap["burn_mode"]=burn(); snap["reserve_work"]=dict(config=off_cfg, jobs=state["jobs"])
            assert WR._route_offer(offer,snap)["provider"] is None
            snap["reserve_work"]=dict(config=cfg, jobs=state["jobs"]); snap["offers"]=[dict(item="NORMAL")]
            assert WR._route_offer(offer,snap)["provider"] is None
            snap["offers"]=[]
            with patch.object(WR, "_route_offer_core", return_value=dict(item=job["item"],provider="gemini",account="agy",why="wrong pool")):
                assert WR._route_offer(offer,snap)["provider"] is None
        # A bundled reserve member has the same account guard.
        with patch.object(WR, "_route_offer_core", side_effect=lambda o,s,*a: route(o,s)):
            snap["burn_mode"]=burn(state="off")
            bundle=dict(item="LEAD", members=["LEAD",job["item"]])
            assert WR._route_offer(bundle,snap)["provider"] is None
            snap["burn_mode"]=burn()
            assert WR._route_offer(bundle,snap)["account"]=="codex"
            with patch.object(WR, "_route_offer_core", return_value=dict(item="LEAD",provider="gemini",account="agy",why="wrong pool")):
                assert WR._route_offer(bundle,snap)["provider"] is None


def t_stalled_reserve_work_rings_operations():
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); cfg=config(); state={}; items={}; signals=[]
        def blocked(offer,snap): return dict(item=offer["item"],provider=None,why="disk floor on Archmagi")
        kw=dict(root=root,file_job=lambda j:None,route=blocked,signal=lambda *args:signals.append(args))
        RW.step(cfg,burn(),snapshot(),state,items,NOW,**kw)
        RW.step(cfg,burn(NOW+600,risk=11),snapshot(),state,items,NOW+600,**kw)
        assert not signals, signals
        r=RW.step(cfg,burn(NOW+1300,risk=11),snapshot(),state,items,NOW+1300,**kw)
        assert len(signals)==1 and "disk floor" in signals[-1][1] and "codex" in signals[-1][1] and burn()["accounts"]["codex"]["ends"] in signals[-1][1], (signals, r)
        key=signals[-1][0]
        RW.step(cfg,burn(NOW+1400,risk=10),snapshot(),state,items,NOW+1400,**kw)
        assert len(signals)==2 and signals[-1][0]==key and state["windows"]["codex"]["alarm"] is True, (
            "outside consumption is no reserve progress", signals, state)
        # The real incident route and fold deduplicate signals and send Operations.
        import incident as I
        table=I.load_table()
        assert I.route_of(table,key)["reader"]=="Operations"
        journal=root/"told.jsonl"
        for sig_key,why,at in signals: I.signal(dict(incident={"enabled":True}),sig_key,why,at,path=str(journal))
        rows=I.read_rows(str(journal))
        status=dict(t=NOW+1400,points={},alarms={})
        answer=I.step(table,rows,status,NOW+1400)
        opened=[e for e in answer["rows"] if e.get("ev")=="opened"]
        assert len(opened)==1 and opened[0]["reader"]=="Operations", answer
        # An off window stops signals; a different reset has a new identity.
        count=len(signals)
        RW.step(cfg,burn(NOW+1500,state="off"),snapshot(),state,items,NOW+1500,**kw)
        assert len(signals)==count
        RW.step(cfg,burn(NOW+1600,ends=NOW+10000),snapshot(),state,items,NOW+1600,**kw)
        RW.step(cfg,burn(NOW+2900,ends=NOW+10000),snapshot(),state,items,NOW+2900,**kw)
        assert signals[-1][0]!=key
        # No eligible source (only dormant entries, or all matched sources already done) must not ring Operations.
        dormant_cfg=dict(cfg, entries=[dict(key="borderline-art", task="Redraw borderline art.", sources=[], providers=["codex"], max_queued=1)])
        dormant_state={}; dormant_sigs=[]
        dkw=dict(root=root, file_job=lambda j: None, route=blocked, signal=lambda *a: dormant_sigs.append(a))
        RW.step(dormant_cfg, burn(), snapshot(), dormant_state, {}, NOW, **dkw)
        r_dormant=RW.step(dormant_cfg, burn(NOW+1300), snapshot(), dormant_state, {}, NOW+1300, **dkw)
        assert not dormant_sigs and not r_dormant["accounts"]["codex"]["stalled"], (dormant_sigs, r_dormant)
        done_items={c["item"]: SimpleNamespace(state="done", history=[]) for c in RW.candidates(cfg["entries"][0], root)}
        done_state={}; done_sigs=[]
        ckw=dict(root=root, file_job=lambda j: None, route=blocked, signal=lambda *a: done_sigs.append(a))
        RW.step(cfg, burn(), snapshot(), done_state, done_items, NOW, **ckw)
        r_done=RW.step(cfg, burn(NOW+1300), snapshot(), done_state, done_items, NOW+1300, **ckw)
        assert not done_sigs and not r_done["accounts"]["codex"]["stalled"], (done_sigs, r_done)


def t_preview_and_unmeasured_inputs_do_not_mutate():
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); cfg=config(); before={}; filed=[]
        for b in (None, {}, burn(state="off"),burn(state="unmeasured"),burn(NOW-10000),burn(ends=NOW-1)):
            RW.step(cfg,b,snapshot(),before,{},NOW,root=root,file_job=filed.append,route=route)
        assert not filed
        # Missing, unmeasured, stale, and past-reset Burn Mode must also park existing reserve offers at the router gate.
        iid=RW.PREFIX+"DOCS_0123456789ABCDEF"
        job=dict(item=iid, provider="codex", account="codex", ends=burn()["accounts"]["codex"]["ends"])
        offer=RW.offer(job)
        with patch.object(RW.AP, "plan_dir", return_value=root):
            for label, b in (("missing", None), ("unmeasured", burn(state="unmeasured")),
                             ("stale", burn(NOW-10000)), ("past_reset", burn(ends=NOW-1))):
                snap=snapshot(offers=[])
                snap.update(burn_mode=b, reserve_work=dict(config=cfg, jobs={iid: job}))
                why, acct=RW.route_guard(offer, snap, route)
                assert acct is None and why, (label, why, acct)
                with patch.object(WR, "_route_offer_core", side_effect=lambda o,s,*a: route(o,s)):
                    placed=WR._route_offer(offer, snap)
                assert placed["provider"] is None, (label, placed)
        state={}
        result=RW.step(cfg,burn(),snapshot(),state,{},NOW,root=root,file_job=filed.append,route=route,apply=False)
        assert not state and not filed and result["would_admit"], result
        stalled_state=dict(jobs={}, windows={"codex": dict(
            ends=burn()["accounts"]["codex"]["ends"], since=NOW-1300, progress={}, incident=0, alarm=False)})
        before_stalled=copy.deepcopy(stalled_state)
        sig=[]
        def blocked(o,s): return dict(item=o["item"], provider=None, why="disk floor")
        dry_stalled=RW.step(cfg, burn(), snapshot(), stalled_state, {}, NOW, root=root, file_job=filed.append,
                            route=blocked, signal=lambda *a: sig.append(a), apply=False)
        assert not sig and stalled_state==before_stalled and dry_stalled["accounts"]["codex"]["stalled"], (
            sig, stalled_state, dry_stalled)
        normal=dict(item="ORDINARY",kind="build",needs="offline",test_proven=True)
        with patch.object(WR,"_route_offer_core",side_effect=lambda o,s,*a: route(o,s)):
            assert WR._route_offer(normal,snapshot())["account"]=="codex"


def t_applied_tick_and_normal_lane_use_the_generated_job():
    # The production tick hook runs before the cached ledger scope. Effects stay
    # fake here; the ordinary lane then sends the resulting normal whole job.
    import contextlib
    import list_dispatch as LD
    import tick_scope as TS
    order=[]
    @contextlib.contextmanager
    def scope(*a,**k):
        order.append('scope')
        yield
    with patch.object(LD,'lane_off',return_value=None), \
         patch.object(RW,'pass_once',side_effect=lambda *a,**k:(order.append('pass_once'),{})[1]) as run, \
         patch.object(TS,'scope',side_effect=scope), \
         patch.object(LD,'_tick',side_effect=lambda *a,**k:(order.append('_tick'),'tick')[1]):
        assert LD.tick({},True)=='tick'
        run.assert_called_once_with(apply=True)
        assert order==['pass_once','scope','_tick'], order
        order.clear(); run.reset_mock(); LD.tick({},False); assert not run.called and order==['scope','_tick'], order
    from selftest_router_binds import _Tick, _tick, _item, _row, _decision
    iid=RW.PREFIX+'DOCS_0123456789ABCDEF'
    lane=_Tick(plan={'rows':[_row(iid,'Codex','reserve account has room')]})
    result=_tick({iid:_item(provider='codex',effect=None,shape_due=True,verdict='no_check',title='Read one reserve source')},lane,apply=True)
    assert _decision(result,iid)[0]=='router_sent', result
    assert len(lane.packets)==1 and lane.packets[0]['item']==iid and lane.packets[0]['whole'], lane.packets
    assert not lane.claude


def t_store_migration_and_runtime_intents_are_isolated():
    import control as C
    import control_settings as CS
    import model
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); db=str(root/'control.db'); C.init(db)
        CS.migrate('router-reserve-work',root=RW.REPO,p=db)
        stored=CS.setting(RW.SETTING,p=db)
        assert stored['enabled'] and len(stored['entries'])==12
        assert all(e['providers']==['codex'] for e in stored['entries'] if e['key']=='borderline-art')
        plan=root/'plan'; plan.mkdir(); (plan/'burn_mode.json').write_text(json.dumps(burn()))
        items={}; called=[]
        def file_job(job):
            persisted=json.loads((plan/'reserve_work.json').read_text())
            assert job['item'] in persisted['jobs'], 'intent must precede the ledger write'
            called.append(job); items[job['item']]=SimpleNamespace(state='proposed')
        with patch.object(RW.AP,'plan_dir',return_value=plan), patch.object(RW.time,'time',return_value=NOW), \
             patch.object(RW,'policy',return_value=config()), patch.object(CS,'setting',return_value=True), \
             patch.object(model,'read',return_value=[]), patch.object(model,'replay',return_value=SimpleNamespace(items=items)), \
             patch.object(WR,'collect',return_value=snapshot()) as collect_mock, patch.object(WR,'_route_offer_core',side_effect=lambda o,s,*a:route(o,s)), \
             patch.object(RW,'REPO',root), patch.object(RW,'file_normal',side_effect=file_job):
            # root is explicit through a temporary step adapter; no repo source is consumed.
            actual=RW.step
            with patch.object(RW,'step',side_effect=lambda *a,**k:actual(*a,root=root,**k)):
                dry=RW.pass_once(); assert dry['would_admit'] and not called and not (plan/'reserve_work.json').exists()
                live=RW.pass_once(apply=True); assert live['admitted'] and len(called)==1
                RW.pass_once(apply=True); assert len(called)==1
            assert collect_mock.call_args_list and all(
                c.kwargs.get('scope') == 'plan' and c.kwargs.get('reserve') is True
                for c in collect_mock.call_args_list
            ), collect_mock.call_args_list
        # CLI filing is published at its ordinary home act, with no custom launcher.
        with patch.object(model,'read',return_value=[]), patch.object(model,'replay',return_value=SimpleNamespace(items={})), \
             patch.object(RW.subprocess,'run',return_value=SimpleNamespace(returncode=0)) as cli:
            RW.file_normal(called[0])
            commands=[c.args[0] for c in cli.call_args_list]
            assert commands[0][2]=='file' and commands[1][2]=='home' and commands[2][2]=='shape' and '--enter' in commands[2] and '--publish' in commands[2], commands
            # The worker reads the filed title, so it must name the selected source and the entry's small task.
            title=commands[0][commands[0].index('--title')+1]
            assert 'design/a.md' in title and config()['entries'][0]['task'] in title, title


def t_incident_standing_holds_on_unknown_and_clears_on_progress():
    import incident as I
    import dispatcher as D
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); state={}; signals=[]
        def blocked(o,s):return dict(item=o['item'],provider=None,why='load line')
        kw=dict(root=root,file_job=lambda j:None,route=blocked,signal=lambda *a:signals.append(a))
        RW.step(config(),burn(),snapshot(),state,{},NOW,**kw)
        RW.step(config(),burn(NOW+1300),snapshot(),state,{},NOW+1300,**kw)
        state['at']=NOW+1300
        key=signals[0][0]
        with patch.object(RW,'policy',return_value=config()),patch.object(RW,'state_path',return_value=root/'reserve.json'), \
             patch.object(RW.AP,'plan_dir',return_value=root):
            (root/'reserve.json').write_text(json.dumps(state)); (root/'burn_mode.json').write_text(json.dumps(burn(NOW+1300)))
            assert RW.standing(NOW+1300)==[key]
            b=burn(NOW+1300,state='unmeasured');(root/'burn_mode.json').write_text(json.dumps(b))
            assert RW.standing(NOW+1300) is False
            st={};D.stand(st,'reserve-work',RW.standing(NOW+1300),NOW+1300)
            assert I.standing_of(st['standing'],key,NOW+1300,2700)=='stale'
            # Missing, stale, or corrupt reserve/burn_mode readings must hold (False), never assert recovery ([]).
            stale_t=NOW+1300+RW.AP.NOTICE_FRESH_S+1
            (root/'burn_mode.json').write_text(json.dumps(burn(NOW-10000,state='off')))
            assert RW.standing(NOW+1300) is False
            (root/'burn_mode.json').unlink()
            assert RW.standing(NOW+1300) is False
            (root/'burn_mode.json').write_text(json.dumps(burn(stale_t,state='off')))
            assert RW.standing(stale_t) is False
            (root/'burn_mode.json').write_text(json.dumps(burn(NOW+1300,state='off')))
            (root/'reserve.json').write_text('{not json')
            assert RW.standing(NOW+1300) is False
            (root/'reserve.json').unlink()
            assert RW.standing(NOW+1300) is False
            (root/'reserve.json').write_text(json.dumps(state))
            assert RW.standing(NOW+1300)==[]
            # While Burn Mode remains on, recovery by admission or recorded job progress clears the alarm and standing.
            items={}; admitted=[]
            def file_job(job):
                admitted.append(job); items[job['item']]=SimpleNamespace(state='proposed', history=[])
            sig_before=len(signals)
            RW.step(config(), burn(NOW+1400), snapshot(), state, items, NOW+1400,
                    root=root, file_job=file_job, route=route, signal=lambda *a: signals.append(a))
            assert len(admitted)==1 and len(signals)==sig_before and state['windows']['codex']['alarm'] is False, (signals, state)
            state['at']=NOW+1400
            (root/'reserve.json').write_text(json.dumps(state)); (root/'burn_mode.json').write_text(json.dumps(burn(NOW+1400)))
            assert RW.standing(NOW+1400)==[], RW.standing(NOW+1400)
            # Stall again with the unstarted job in queue, then recover via recorded job progress while still on.
            RW.step(config(), burn(NOW+2700), snapshot(), state, items, NOW+2700,
                    root=root, file_job=file_job, route=blocked, signal=lambda *a: signals.append(a))
            assert len(signals)==sig_before+1 and state['windows']['codex']['alarm'] is True, (signals, state)
            key2=signals[-1][0]; state['at']=NOW+2700
            (root/'reserve.json').write_text(json.dumps(state)); (root/'burn_mode.json').write_text(json.dumps(burn(NOW+2700)))
            assert RW.standing(NOW+2700)==[key2], RW.standing(NOW+2700)
            items[admitted[0]['item']].state='doing'
            RW.step(config(), burn(NOW+2800), snapshot(), state, items, NOW+2800,
                    root=root, file_job=file_job, route=blocked, signal=lambda *a: signals.append(a))
            assert len(signals)==sig_before+1 and state['windows']['codex']['alarm'] is False, (signals, state)
            state['at']=NOW+2800
            (root/'reserve.json').write_text(json.dumps(state)); (root/'burn_mode.json').write_text(json.dumps(burn(NOW+2800)))
            assert RW.standing(NOW+2800)==[], RW.standing(NOW+2800)
        table=I.load_table()
        signal=dict(kind=key,metric=key,why='load line',told_at=I.iso(NOW+1300))
        status=dict(t=NOW+1300,points={},alarms={})
        first=I.step(table,[signal],status,NOW+1300,standing={'reserve-work':dict(t=NOW+1300,keys=[key])})
        rows=[signal]+first['rows']
        again=I.step(table,rows,status,NOW+1310,cursor=first['cursor'],standing={'reserve-work':dict(t=NOW+1310,keys=[key])})
        assert not [e for e in again['rows'] if e.get('ev')=='opened'], again
        quiet=I.step(table,rows,dict(status,t=NOW+1320),NOW+1320,cursor=first['cursor'],
                     standing={'reserve-work':dict(t=NOW+1320,keys=[])})
        recovered=I.step(table,rows+quiet['rows'],dict(status,t=NOW+6000),NOW+6000,cursor=first['cursor'],
                         standing={'reserve-work':dict(t=NOW+6000,keys=[])})
        assert any(e.get('ev')=='closed' for e in recovered['rows']),recovered


def t_expired_unclaimed_jobs_are_retired_without_touching_running_work():
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); state={}; items={}; jobs=[]; retired=[]
        RW.step(config(),burn(),snapshot(),state,items,NOW,root=root,file_job=jobs.append,route=route)
        iid=jobs[0]['item']; items[iid]=SimpleNamespace(state='proposed')
        RW.step(config(),burn(NOW+7300,state='off'),snapshot(),state,items,NOW+7300,
                root=root,file_job=jobs.append,route=route,retire_job=lambda j:retired.append(j['item']))
        assert retired==[iid] and not state['jobs']
        # The dropped source revision is not filed again in a later window; the next source is.
        items[iid].state='dropped'; again=[]
        RW.step(config(),burn(NOW+7310,ends=NOW+20000),snapshot(),{},items,NOW+7310,
                root=root,file_job=again.append,route=route)
        assert [j['source'] for j in again]==['design/b.md'], again
        state['jobs'][iid]=jobs[0];items[iid].state='doing';retired.clear()
        RW.step(config(),burn(NOW+7400,state='off'),snapshot(),state,items,NOW+7400,
                root=root,file_job=jobs.append,route=route,retire_job=lambda j:retired.append(j['item']))
        assert not retired and iid in state['jobs']
        # Production pass_once(apply=True) when Burn Mode turns off must still retire expired
        # unclaimed jobs and refresh reserve_work.json so standing() stays fresh through sustain_min.
        import control_settings as CS
        import model
        plan=root/'plan'; plan.mkdir()
        stalled_state=dict(
            at=NOW,
            jobs={iid: dict(jobs[0], ends=RW.AP.iso(NOW+7200))},
            windows={'codex': dict(ends=RW.AP.iso(NOW+7200), since=NOW-1300, progress={}, incident=1, alarm=True)},
        )
        (plan/'reserve_work.json').write_text(json.dumps(stalled_state))
        after_window=NOW+7400
        (plan/'burn_mode.json').write_text(json.dumps(burn(after_window, state='off')))
        off_items={iid: SimpleNamespace(state='proposed', lease=None)}
        retired_live=[]
        with patch.object(RW.AP,'plan_dir',return_value=plan), patch.object(RW.time,'time',return_value=after_window), \
             patch.object(RW,'policy',return_value=config()), patch.object(CS,'setting',return_value=True), \
             patch.object(model,'read',return_value=[]), patch.object(model,'replay',return_value=SimpleNamespace(items=off_items)), \
             patch.object(WR,'collect',return_value=snapshot()) as collect_mock, \
             patch.object(RW,'retire_normal',side_effect=lambda j:retired_live.append(j['item'])):
            assert RW.standing(after_window) is False, RW.standing(after_window)
            RW.pass_once(apply=True)
            collect_mock.assert_called_once_with(scope='plan', reserve=True)
            assert retired_live==[iid], retired_live
            assert RW.standing(after_window)==[], RW.standing(after_window)
            persisted=json.loads((plan/'reserve_work.json').read_text())
            assert persisted['at']==after_window and iid not in persisted['jobs'] and not persisted['windows']['codex']['alarm'], persisted
        later=after_window+1500
        (plan/'burn_mode.json').write_text(json.dumps(burn(later, state='off')))
        with patch.object(RW.AP,'plan_dir',return_value=plan), patch.object(RW.time,'time',return_value=later), \
             patch.object(RW,'policy',return_value=config()), patch.object(CS,'setting',return_value=True), \
             patch.object(model,'read',side_effect=AssertionError('no ledger read when jobs are empty')), \
             patch.object(WR,'collect',side_effect=AssertionError('no router collect when jobs are empty')):
            RW.pass_once(apply=True)
            assert RW.standing(later)==[], RW.standing(later)


def t_ordinary_plan_reads_current_burn_mode_for_reserve_offers():
    # The production lane asks `plan --admit`, whose normal snapshot omits the
    # page-only Burn Mode. A cached on window must still reach the real router.
    iid=RW.PREFIX+'DOCS_0123456789ABCDEF'
    job=dict(item=iid,provider='codex',account='codex',ends=burn()['accounts']['codex']['ends'])
    offer=RW.offer(job)
    snap=snapshot(offers=[offer])
    snap.update(burn_mode=None,reserve_work=dict(config=config(),jobs={iid:job}),
                waiting_policy=dict(enabled=False),reservations=[],route_marks=[],gemini_first=False)
    with patch.object(RW,'load_json',return_value=burn()):
        rows=WR.plan(snap)
    assert len(rows)==1 and rows[0]['provider']=='Codex' and rows[0]['account']=='codex',rows
    # A real off reading still parks the exact same ordinary-plan offer.
    with patch.object(RW,'load_json',return_value=burn(state='off')):
        assert WR.plan(snap)[0]['provider'] is None


def t_claude_reserve_selects_its_account_host_and_gemini_still_runs():
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); snap=snapshot(); filed=[]; state={}
        snap['accounts']['lukas']=dict(snap['accounts']['steven'])
        snap['machines']['SteveDesktop']['live_account']='lukas'
        bm=burn(); bm['accounts']['steven']=bm['accounts'].pop('codex')
        result=RW.step(config(),bm,snap,state,{},NOW,root=root,file_job=filed.append)
        assert len(filed)==1 and filed[0]['account']=='steven',result
        job=filed[0];snap.update(burn_mode=bm,reserve_work=dict(config=config(),jobs=state['jobs']),offers=[RW.offer(job)])
        placed=WR.plan(snap)[0]
        assert (placed['provider'],placed['account'],placed['machine'])==('Claude','steven','Archmagi'),placed
        # Normal work that can use steven's host goes first even when the
        # unfiltered router would prefer lukas on SteveDesktop.
        snap['offers']=[dict(item='NORMAL_CLAUDE',provider_order='claude',needs='offline')]
        state2={};more=[]
        result=RW.step(config(),bm,snap,state2,{},NOW,root=root,file_job=more.append)
        assert not more and 'NORMAL_CLAUDE' in result['accounts']['steven']['blocker'],result
        # Gemini takes its measured pool through the same real router.
        snap=snapshot(); snap['accounts']['agy']=dict(snap['accounts']['steven'],provider='Gemini',left=80,line=20)
        bm=burn();bm['accounts']['agy']=bm['accounts'].pop('codex');more=[];state3={}
        result=RW.step(config(),bm,snap,state3,{},NOW,root=root,file_job=more.append)
        assert len(more)==1 and more[0]['provider']=='gemini' and more[0]['account']=='agy',result


def t_partial_filing_retries_home_and_shape_on_next_pass():
    import subprocess
    import model
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); state={}; items={}; attempts=[]
        def flaky_file(job):
            attempts.append(job['item'])
            # First attempt creates the ledger item ('cli.py file' succeeded) then fails before home/shape.
            items[job['item']]=SimpleNamespace(state='proposed', home=None, shape_named=None)
            if len(attempts)==1:
                raise subprocess.SubprocessError('shape publish failed')
        first=RW.step(config(), burn(), snapshot(), state, items, NOW, root=root, file_job=flaky_file, route=route)
        assert not first['admitted'] and 'filing failed' in first['accounts']['codex']['blocker'], first
        second=RW.step(config(), burn(NOW+10), snapshot(), state, items, NOW+10, root=root, file_job=flaky_file, route=route)
        assert len(attempts)==2 and attempts[0]==attempts[1] and second['admitted']==[attempts[0]], (attempts, second)
        third=RW.step(config(), burn(NOW+20), snapshot(), state, items, NOW+20, root=root, file_job=flaky_file, route=route)
        assert len(attempts)==2 and not third['admitted'], (attempts, third)
        # Real file_normal() must skip 'file' when the item already exists in the ledger and still run 'home' and 'shape'.
        job=state['jobs'][attempts[0]]
        for label, existing in (
            ('unhomed', SimpleNamespace(state='proposed', home=None, shape_named=None)),
            ('homed_unshaped', SimpleNamespace(state='proposed', home={'home': 'pipeline:reserve-'+job['item'][-16:].lower()}, shape_named=None)),
        ):
            with patch.object(model, 'read', return_value=[]), \
                 patch.object(model, 'replay', return_value=SimpleNamespace(items={job['item']: existing})), \
                 patch.object(RW.subprocess, 'run', return_value=SimpleNamespace(returncode=0)) as cli:
                RW.file_normal(job)
            commands=[c.args[0] for c in cli.call_args_list]
            verbs=[c[2] for c in commands]
            assert verbs==['home', 'shape'] and '--enter' in commands[-1] and '--publish' in commands[-1], (label, commands)


def t_global_queue_bound_and_stale_off_alarm_guard():
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp)
        (root/'design/c.md').write_text('Third source')
        (root/'tests').mkdir(); (root/'tests/t1.md').write_text('Test source 1')
        cfg=config()
        cfg['entries'].append(dict(key='tests', task='Check test doc.',
                                   sources=['tests/*.md'], providers=['codex', 'gemini', 'claude'], max_queued=1))
        state={}; items={}; filed=[]
        def file_job(job):
            filed.append(job); items[job['item']]=SimpleNamespace(state='proposed', history=[])
        RW.step(cfg, burn(), snapshot(), state, items, NOW, root=root, file_job=file_job, route=route)
        assert len(filed)==2 and len(state['jobs'])==2, filed
        extra_cfg=copy.deepcopy(cfg)
        extra_cfg['entries'][0]['max_queued']=2
        r_bound=RW.step(extra_cfg, burn(NOW+5), snapshot(), state, items, NOW+5, root=root, file_job=file_job, route=route)
        assert len(filed)==2 and 'queue bound' in r_bound['accounts']['codex']['blocker'], r_bound
        # A stale 'off' burn_mode reading must never clear an open alarm in step().
        state2={}; sig=[]
        def blocked(o,s): return dict(item=o['item'], provider=None, why='disk floor')
        kw=dict(root=root, file_job=lambda j:None, route=blocked, signal=lambda *a:sig.append(a))
        RW.step(config(), burn(), snapshot(), state2, {}, NOW, **kw)
        RW.step(config(), burn(NOW+1300), snapshot(), state2, {}, NOW+1300, **kw)
        assert state2['windows']['codex']['alarm'] is True
        RW.step(config(), burn(NOW+100, state='off'), snapshot(), state2, {}, NOW+3000, **kw)
        assert state2['windows']['codex']['alarm'] is True, state2['windows']['codex']


def t_list_home_offer_and_unreadable_reserve_state():
    import io
    from contextlib import redirect_stderr
    import control_settings as CS
    import list_home as LH
    with tempfile.TemporaryDirectory() as tmp:
        plan=Path(tmp)/'plan'; plan.mkdir()
        iid=RW.PREFIX+'DOCS_0123456789ABCDEF'
        job=dict(item=iid, provider='codex', account='codex', ends=burn()['accounts']['codex']['ends'])
        (plan/'reserve_work.json').write_text(json.dumps(dict(at=NOW, jobs={iid: job}, windows={})))
        (plan/'burn_mode.json').write_text(json.dumps(burn()))
        it=SimpleNamespace(id=iid, state='ready', provider='codex', kind='review', title='Reserve read',
                           home=dict(home='pipeline:reserve-'+iid[-16:].lower(), group='reserve-work',
                                     flag='LOOKS CURRENT', reason='reserve'),
                           effect=None, live=None, live_broken=None, blocked=None, wait_until=None,
                           waits_on=[], history=[], direct=None, owner=None, seat=None)
        items={iid: it}
        read_fn=lambda x: dict(mod=None, home=x.home['home'])
        with patch.object(RW.AP,'plan_dir',return_value=plan), patch.object(RW,'policy',return_value=config()):
            with patch.object(CS,'setting',return_value=True):
                o_on=LH.offer(items, [iid], set(), reading=read_fn, now=NOW, any_provider=True, game_pause={'on': False})
                assert iid in o_on['offer'] and iid not in o_on['parked'], o_on
                (plan/'burn_mode.json').write_text(json.dumps(burn(state='off')))
                o_off=LH.offer(items, [iid], set(), reading=read_fn, now=NOW, any_provider=True, game_pause={'on': False})
                assert iid not in o_off['offer'] and iid in o_off['parked'], o_off
                # Unmeasured, stale, past-reset, and missing burn_mode.json must all park the reserve offer.
                for label, payload in (('unmeasured', burn(state='unmeasured')),
                                       ('stale', burn(NOW-10000)),
                                       ('past_reset', burn(ends=NOW-1)),
                                       ('missing', None)):
                    if payload is None:
                        (plan/'burn_mode.json').unlink()
                    else:
                        (plan/'burn_mode.json').write_text(json.dumps(payload))
                    o_parked=LH.offer(items, [iid], set(), reading=read_fn, now=NOW, any_provider=True, game_pause={'on': False})
                    assert iid not in o_parked['offer'] and iid in o_parked['parked'], (label, o_parked)
                (plan/'burn_mode.json').write_text(json.dumps(burn()))
                with patch.object(RW,'policy',return_value=dict(config(), enabled=False)):
                    o_dis=LH.offer(items, [iid], set(), reading=read_fn, now=NOW, any_provider=True, game_pause={'on': False})
                    assert iid not in o_dis['offer'] and 'off' in o_dis['parked'].get(iid, ''), o_dis
            with patch.object(CS,'setting',return_value=False):
                o_unbind=LH.offer(items, [iid], set(), reading=read_fn, now=NOW, any_provider=True, game_pause={'on': False})
                assert iid not in o_unbind['offer'] and 'binding router' in o_unbind['parked'].get(iid, ''), o_unbind
            # Corrupt reserve_work.json reports COULD NOT LOOK and refuses in offer, route_guard, and main('pass').
            (plan/'reserve_work.json').write_text('{not json')
            with patch.object(CS,'setting',return_value=True), patch.object(RW.time,'time',return_value=NOW):
                o_bad=LH.offer(items, [iid], set(), reading=read_fn, now=NOW, any_provider=True, game_pause={'on': False})
                assert iid not in o_bad['offer'] and 'COULD NOT LOOK' in o_bad['parked'].get(iid, ''), o_bad
                why, acct=RW.route_guard(dict(item=iid), dict(at=NOW, burn_mode=burn(), offers=[]), route)
                assert acct is None and 'COULD NOT LOOK' in (why or ''), (why, acct)
                err=io.StringIO()
                with redirect_stderr(err):
                    rc=RW.main(['pass'])
                assert rc==2 and 'COULD NOT LOOK' in err.getvalue(), (rc, err.getvalue())


def t_timer_filing_and_retirement_have_an_explicit_ledger_seat():
    # A systemd timer has no interactive session role or ambient RIMFLOW_SEAT.
    # Exercise the real CLI authority resolver against each subprocess env.
    import cli
    import model
    job=dict(item=RW.PREFIX+'DOCS_0123456789ABCDEF',title='Read one selected source',provider='codex',entry='docs')
    seen=[]
    def command(argv,**kwargs):
        with patch.dict(os.environ,kwargs.get('env',{}),clear=True):
            assert cli.resolve_seat(None,required=False)=='BENCH',argv
        seen.append(argv[2])
        return SimpleNamespace(returncode=0)
    with patch.dict(os.environ,{},clear=True),patch.object(model,'read',return_value=[]), \
         patch.object(model,'replay',return_value=SimpleNamespace(items={})),patch.object(RW.subprocess,'run',side_effect=command):
        RW.file_normal(job)
    assert seen==['file','home','shape'],seen
    item=SimpleNamespace(state='proposed',lease=None)
    with patch.dict(os.environ,{},clear=True),patch.object(model,'read',return_value=[]), \
         patch.object(model,'replay',return_value=SimpleNamespace(items={job['item']:item})),patch.object(RW.subprocess,'run',side_effect=command):
        RW.retire_normal(job)
    assert seen[-1]=='drop'


def t_filing_from_inside_a_helper_run_names_its_program():
    # Danger (filing_gate.py): a pass that runs inside a helper run (RM_ROLE_UNIT set) was refused at the filing door as
    # "a helper run files a task ticket with no evidence", so the reserve job never filed (agy incident 2026-12-19).
    import filing_gate
    import model
    job=dict(item=RW.PREFIX+'DOCS_0123456789ABCDEF',title='Read one selected source',provider='codex',entry='docs')
    envs=[]
    def command(argv,**kwargs):
        envs.append(kwargs['env'])
        return SimpleNamespace(returncode=0)
    with patch.dict(os.environ,{'RM_ROLE_UNIT':'rm-role-operations-1'},clear=True),patch.object(model,'read',return_value=[]), \
         patch.object(model,'replay',return_value=SimpleNamespace(items={})),patch.object(RW.subprocess,'run',side_effect=command):
        RW.file_normal(job)
    prog=envs[0].get('RM_FILING_PROGRAM')
    assert prog, envs[0]
    assert filing_gate.decide('task',envs[0]['RM_ROLE_UNIT'],False,prog,None,None,None).ok


def t_unreadable_control_store_config_reports_could_not_look():
    # Danger (preview_and_unmeasured_inputs_do_not_mutate): control.Unreadable and control_settings.SettingMissing
    # do not inherit from (OSError, ValueError, KeyError), so route_guard, work_router._route_offer, list_home.offer,
    # and main('pass') must report COULD NOT LOOK and start nothing rather than raising.
    import io
    from contextlib import redirect_stderr
    import control as C
    import control_settings as CS
    import list_home as LH
    iid=RW.PREFIX+'DOCS_0123456789ABCDEF'
    offer=dict(item=iid, provider_order='codex')
    snap=snapshot()
    it=SimpleNamespace(id=iid, state='ready', provider='codex', kind='review', title='Reserve read',
                       home=dict(home='pipeline:reserve-'+iid[-16:].lower(), group='reserve-work',
                                 flag='LOOKS CURRENT', reason='reserve'),
                       effect=None, live=None, live_broken=None, blocked=None, wait_until=None,
                       waits_on=[], history=[], direct=None, owner=None, seat=None)
    items={iid: it}
    read_fn=lambda x: dict(mod=None, home=x.home['home'])
    with tempfile.TemporaryDirectory() as tmp:
        plan=Path(tmp)/'plan'; plan.mkdir()
        job=dict(item=iid, provider='codex', account='codex', ends=burn()['accounts']['codex']['ends'])
        (plan/'reserve_work.json').write_text(json.dumps(dict(at=NOW, jobs={iid: job}, windows={})))
        (plan/'burn_mode.json').write_text(json.dumps(burn()))
        for exc_cls in (CS.SettingMissing, CS.SettingUnreadable, C.Unreadable):
            with patch.object(RW.AP, 'plan_dir', return_value=plan), patch.object(RW.time, 'time', return_value=NOW), \
                 patch.object(CS, 'setting', return_value=True), \
                 patch.object(RW, 'policy', side_effect=exc_cls('control store unavailable')):
                why, acct=RW.route_guard(offer, dict(at=NOW, burn_mode=burn(), offers=[]), route)
                assert acct is None and 'COULD NOT LOOK' in (why or ''), (exc_cls, why, acct)
                placed=WR._route_offer(offer, snap)
                assert placed.get('provider') is None and 'COULD NOT LOOK' in (placed.get('why') or ''), (exc_cls, placed)
                o_bad=LH.offer(items, [iid], set(), reading=read_fn, now=NOW, any_provider=True, game_pause={'on': False})
                assert iid not in o_bad['offer'] and 'COULD NOT LOOK' in o_bad['parked'].get(iid, ''), (exc_cls, o_bad)
                err=io.StringIO()
                with redirect_stderr(err):
                    rc=RW.main(['pass'])
                assert rc==2 and 'COULD NOT LOOK' in err.getvalue(), (exc_cls, rc, err.getvalue())


def t_standing_ignores_non_live_claude_windows_while_holding_active_alarms():
    # Danger (stalled_reserve_work_rings_operations): account_plan.burn_mode emits only meter accounts and the live
    # Claude login, so a non-live Claude account kept in state['windows'] poisoned standing(now) to False forever.
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp)
        state=dict(
            at=NOW,
            jobs={},
            windows={
                'steven': dict(ends=RW.AP.iso(NOW - 3600), since=NOW - 7200, progress={}, incident=0, alarm=False),
                'agy': dict(ends=RW.AP.iso(NOW + 3600), since=NOW, progress={}, incident=1, alarm=False),
            },
        )
        bm=dict(at=RW.AP.iso(NOW), accounts={
            'agy': dict(state='off', at_risk_pts=0, ends=RW.AP.iso(NOW + 3600)),
            'codex': dict(state='off', at_risk_pts=0, ends=RW.AP.iso(NOW + 7200)),
            'system': dict(state='off', at_risk_pts=0, ends=RW.AP.iso(NOW + 7200)),
        })
        (root/'reserve.json').write_text(json.dumps(state))
        (root/'burn_mode.json').write_text(json.dumps(bm))
        with patch.object(RW, 'policy', return_value=config()), patch.object(RW, 'state_path', return_value=root/'reserve.json'), \
             patch.object(RW.AP, 'plan_dir', return_value=root):
            assert RW.standing(NOW) == [], RW.standing(NOW)
            # An unexpired alarming window missing from burn_mode.json must still hold (never assert recovery).
            state['windows']['steven'] = dict(ends=RW.AP.iso(NOW + 3600), since=NOW - 2000, progress={}, incident=1, alarm=True)
            (root/'reserve.json').write_text(json.dumps(state))
            assert RW.standing(NOW) is False, RW.standing(NOW)
            # Once that omitted account's reset has passed, standing() no longer holds and step() prunes it on fresh burn_mode.
            state['windows']['steven']['ends'] = RW.AP.iso(NOW - 60)
            (root/'reserve.json').write_text(json.dumps(state))
            assert RW.standing(NOW) == [], RW.standing(NOW)
            RW.step(config(), bm, snapshot(), state, {}, NOW, root=root, file_job=lambda j: None, route=route)
            assert 'steven' not in state['windows'], state['windows']
            # An unmeasured reading on a tracked account still returns False.
            bm_unm=copy.deepcopy(bm); bm_unm['accounts']['agy']['state']='unmeasured'
            (root/'burn_mode.json').write_text(json.dumps(bm_unm))
            (root/'reserve.json').write_text(json.dumps(state))
            assert RW.standing(NOW) is False, RW.standing(NOW)


def t_empty_source_entries_are_printed_as_dormant_generators():
    # Boundary DOES NOT SURVIVE: empty source selections are dormant generators, printed as such.
    import io
    from contextlib import redirect_stdout
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp)
        cfg=config()
        cfg['entries'].append(dict(key='borderline-art', task='Redraw borderline art.', sources=[], providers=['codex'], max_queued=1))
        cfg['entries'].append(dict(key='paired-trial', task='Run paired trial.', sources=[], providers=['codex', 'gemini', 'claude'], max_queued=1))
        out=io.StringIO()
        with patch.object(RW, 'policy', return_value=cfg), patch.object(RW, 'state_path', return_value=root/'missing.json'), \
             redirect_stdout(out):
            rc=RW.main(['status'])
        assert rc == 0, rc
        status_doc=json.loads(out.getvalue())
        assert status_doc.get('dormant') == ['borderline-art', 'paired-trial'], status_doc
        state={}; filed=[]
        step_out=RW.step(cfg, burn(), snapshot(), state, {}, NOW, root=root, file_job=filed.append, route=route)
        assert step_out.get('dormant') == ['borderline-art', 'paired-trial'], step_out
        assert len(filed) == 1 and filed[0]['entry'] == 'docs', filed


def t_entry_provider_restriction_blocks_other_pools_without_stalling():
    # Boundary ACCEPTS / burn_mode_starts_only_on_its_pool_after_ready_work: a provider-restricted entry with real
    # sources must not file onto another provider's expiring pool or ring Operations for it.
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp)
        cfg=dict(config(), entries=[
            dict(key='codex-only', task='Read one codex-only source.', sources=['design/*.md'], providers=['codex'], max_queued=1)])
        snap=snapshot()
        snap['accounts']['agy']=dict(snap['accounts']['steven'], provider='Gemini', left=80, line=20)
        for account in ('steven', 'agy'):
            state={}; filed=[]; signals=[]
            bm=burn(NOW); bm['accounts'][account]=bm['accounts'].pop('codex')
            bm_late=burn(NOW+1300); bm_late['accounts'][account]=bm_late['accounts'].pop('codex')
            RW.step(cfg, bm, snap, state, {}, NOW, root=root, file_job=filed.append, signal=lambda *a: signals.append(a))
            r_late=RW.step(cfg, bm_late, snap, state, {}, NOW+1300, root=root, file_job=filed.append, signal=lambda *a: signals.append(a))
            assert not filed and not signals and not r_late['accounts'][account]['stalled'], (account, filed, signals, r_late)
        codex_filed=[]
        RW.step(cfg, burn(), snap, {}, {}, NOW, root=root, file_job=codex_filed.append, route=route)
        assert len(codex_filed)==1 and codex_filed[0]['account']=='codex' and codex_filed[0]['entry']=='codex-only', codex_filed


def t_a_codex_stop_of_the_user_is_no_stall_of_reserve_work():
    # Danger: his stop "Codex is for art generation only" (2026-12-20) sends every reserve job off Codex, so each Codex
    # window rang Operations for a wait that no act of Operations ends, and the alarm named another blocker.
    stop=dict(act="ct_001265", why="Codex is for art generation only", except_kind=["art"])
    def elsewhere(offer, snap): return dict(item=offer["item"], provider="Gemini", account="agy", why="Gemini is open")
    with tempfile.TemporaryDirectory() as tmp:
        root=setup(tmp); state={}; signals=[]; filed=[]
        kw=dict(root=root, file_job=filed.append, route=elsewhere, signal=lambda *a: signals.append(a))
        held=snapshot(codex_stop=stop); free=snapshot(codex_stop=None)
        for at in (NOW, NOW+1300):
            r=RW.step(config(), burn(at), held, state, {}, at, **kw)["accounts"]["codex"]
        assert not signals and not filed and not r["stalled"] and "ct_001265" in r["blocker"], (signals, filed, r)
        # The correct case: with no stop the same wait is a stall, counted from the end of the stop, and it rings.
        RW.step(config(), burn(NOW+1400), free, state, {}, NOW+1400, **kw)
        assert not signals, signals
        RW.step(config(), burn(NOW+2600), free, state, {}, NOW+2600, **kw)
        assert len(signals)==1 and state["windows"]["codex"]["alarm"] is True, (signals, state)
        # A stop that starts during the incident ends it.
        RW.step(config(), burn(NOW+2700), held, state, {}, NOW+2700, **kw)
        assert len(signals)==1 and state["windows"]["codex"]["alarm"] is False, (signals, state)
        # Without a route stub (real router), held files no Codex job and names the stop while free does file onto codex.
        real_filed=[]; real_signals=[]
        r_held=RW.step(config(), burn(NOW), held, {}, {}, NOW, root=root, file_job=real_filed.append,
                       signal=lambda *a: real_signals.append(a))["accounts"]["codex"]
        assert not real_filed and not real_signals and not r_held["stalled"] and "ct_001265" in r_held["blocker"], (
            real_filed, real_signals, r_held)
        free_filed=[]
        RW.step(config(), burn(NOW), free, {}, {}, NOW, root=root, file_job=free_filed.append)
        assert len(free_filed)==1 and free_filed[0]["account"]=="codex", free_filed
        # Even if a route hook would place on codex, RW.step itself refuses to file while codex_stop holds this kind.
        forced_filed=[]
        r_forced=RW.step(config(), burn(NOW), held, {}, {}, NOW, root=root, file_job=forced_filed.append, route=route)["accounts"]["codex"]
        assert not forced_filed and "ct_001265" in r_forced["blocker"], (forced_filed, r_forced)
        # A stop whose except_kind exempts the reserve offer's job kind neither blocks filing nor excuses a real stall.
        reserve_kind=WR.offer_kind(RW.offer(dict(item=RW.PREFIX, provider="codex")))
        exempt=snapshot(codex_stop=dict(act="ct_001266", why="Codex is for other jobs only", except_kind=[reserve_kind]))
        exempt_filed=[]
        RW.step(config(), burn(NOW), exempt, {}, {}, NOW, root=root, file_job=exempt_filed.append)
        assert len(exempt_filed)==1 and exempt_filed[0]["account"]=="codex", exempt_filed
        exempt_state={}; exempt_signals=[]; exempt_blocked_filed=[]
        ekw=dict(root=root, file_job=exempt_blocked_filed.append, route=elsewhere, signal=lambda *a: exempt_signals.append(a))
        RW.step(config(), burn(NOW), exempt, exempt_state, {}, NOW, **ekw)
        r_ex=RW.step(config(), burn(NOW+1300), exempt, exempt_state, {}, NOW+1300, **ekw)["accounts"]["codex"]
        assert not exempt_blocked_filed and len(exempt_signals)==1 and r_ex["stalled"] and exempt_state["windows"]["codex"]["alarm"] is True, (
            exempt_blocked_filed, exempt_signals, r_ex, exempt_state)


def t_reserve_collect_includes_reserve_runs_for_progress_and_retirement():
    # Danger: work_router.collect(scope="plan", reserve=True) dropped all non-mod-builder detached runs and skipped
    # codex_runs(), so reserve_work.pass_once() always saw snap["runs"] == [] for reserve jobs, losing both run
    # progress evidence and live-run retirement protection.
    iid_sent = RW.PREFIX + "STALE_DESIGN_1111111111111111"
    iid_ended = RW.PREFIX + "OLD_TICKETS_2222222222222222"
    iid_det = RW.PREFIX + "STALE_DESIGN_3333333333333333"
    iid_det_ended = RW.PREFIX + "OLD_TICKETS_4444444444444444"
    iid_unclaimed = RW.PREFIX + "OLD_TICKETS_5555555555555555"
    orig_iterdir = Path.iterdir
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        jobs_dir = root / "codex_lane" / "jobs"
        jobs_dir.mkdir(parents=True)
        sent_dir = jobs_dir / (iid_sent + "-run1")
        sent_dir.mkdir()
        (sent_dir / "job.json").write_text(json.dumps(dict(
            item=iid_sent, provider="gemini", account="agy", model="gemini-pro", at=RW.AP.iso(NOW - 60))))
        ended_dir = jobs_dir / (iid_ended + "-run2")
        ended_dir.mkdir()
        (ended_dir / "job.json").write_text(json.dumps(dict(
            item=iid_ended, provider="gemini", account="agy", model="gemini-pro", at=RW.AP.iso(NOW - 90000))))
        ended_res = ended_dir / "result.json"
        ended_res.write_text(json.dumps(dict(state="whole_returned")))
        os.utime(ended_res, (NOW - 86400, NOW - 86400))
        normal_dir = jobs_dir / "NORMAL_ITEM-run3"
        normal_dir.mkdir()
        (normal_dir / "job.json").write_text(json.dumps(dict(
            item="NORMAL_ITEM", provider="codex", at=RW.AP.iso(NOW - 120))))
        normal_res = normal_dir / "result.json"
        normal_res.write_text(json.dumps(dict(state="whole_returned")))
        os.utime(normal_res, (NOW - 30, NOW - 30))
        cl_state = {"items": {
            iid_sent: {"state": "sent", "unit": "rm-gemini-job-live1", "job": str(sent_dir)},
            iid_ended: {"state": "whole_returned", "unit": "rm-gemini-job-done2", "job": str(ended_dir)},
            "NORMAL_ITEM": {"state": "whole_returned", "unit": "rm-codex-job-norm3", "job": str(normal_dir)},
        }}
        det_recs = [
            dict(item="MOD_BUILD", unit="u-build", status="running", at=NOW - 120, host=WR.ARCH,
                 env={"RM_CONTROL_STAGE": "offline_build", "RM_CONTROL_MOD": "M"}),
            dict(item=iid_det, unit="rm-detached-res-live", status="running", at=NOW - 60, host=WR.ARCH, env={}),
            dict(item=iid_det_ended, unit="rm-detached-res-old", status="finished", at=NOW - 90000,
                 ended=NOW - 86400, host=WR.ARCH, env={}),
            dict(item="OTHER_ITEM", unit="u-other", status="finished", at=NOW - 120, ended=NOW - 30,
                 host=WR.ARCH, env={}),
        ]
        open_items = {
            iid_sent: SimpleNamespace(state="proposed", lease=None),
            iid_ended: SimpleNamespace(state="ready", lease=None),
            iid_det: SimpleNamespace(state="proposed", lease=None),
            iid_det_ended: SimpleNamespace(state="ready", lease=None),
            iid_unclaimed: SimpleNamespace(state="proposed", lease=None),
        }
        with SWR.fixture_collection() as reads, \
             patch.object(Path, "iterdir", orig_iterdir), \
             patch.object(WR.DH, "unit_reading", return_value="live"), \
             patch.object(WR.CL, "unit_alive", return_value=True), \
             patch.object(WR.AP, "burn_mode", return_value=burn()), \
             patch.object(WR.WS, "policy", return_value={"enabled": False}):
            reads[WR.LD, "sdir"].return_value = str(root)
            reads[WR.CL, "saved_status"].return_value = cl_state
            reads[WR, "detached_records"].return_value = [dict(r) for r in det_recs]
            reads[WR.model, "replay"].return_value = SimpleNamespace(items=open_items)
            reads[WR, "object_file"].side_effect = (
                lambda p: json.loads(Path(p).read_text(encoding="utf-8")) if Path(p).exists() else {"account": "steven", "at": NOW}
            )
            scoped = WR.collect(scope="plan")
            assert {r["item"] for r in scoped["runs"]} == {"MOD_BUILD"}, scoped["runs"]
            snap = WR.collect(scope="plan", reserve=True)
        seen_items = {r["item"] for r in snap["runs"]}
        assert seen_items == {"MOD_BUILD", iid_sent, iid_ended, iid_det, iid_det_ended}, snap["runs"]
        assert "NORMAL_ITEM" not in seen_items and "OTHER_ITEM" not in seen_items, snap["runs"]
        # Real snap['runs'] protects expired jobs that already have a live/ended run while retiring an unclaimed one.
        src_root = setup(tmp)
        past = RW.AP.iso(NOW - 60)
        retire_state = dict(
            jobs={
                iid_sent: dict(item=iid_sent, account="agy", provider="gemini", ends=past, entry="docs"),
                iid_ended: dict(item=iid_ended, account="agy", provider="gemini", ends=past, entry="docs"),
                iid_det: dict(item=iid_det, account="steven", provider="claude", ends=past, entry="docs"),
                iid_det_ended: dict(item=iid_det_ended, account="steven", provider="claude", ends=past, entry="docs"),
                iid_unclaimed: dict(item=iid_unclaimed, account="agy", provider="gemini", ends=past, entry="docs"),
            },
            windows={},
        )
        retired = []
        RW.step(config(), burn(NOW, state="off"), snap, retire_state, open_items, NOW,
                root=src_root, file_job=lambda j: None, route=route, retire_job=lambda j: retired.append(j["item"]))
        assert retired == [iid_unclaimed] and {iid_sent, iid_ended, iid_det, iid_det_ended}.issubset(retire_state["jobs"]), (
            retired, retire_state["jobs"])
        # Real snap['runs'] also records progress when a filed job starts a Gemini/Codex run before ledger claim.
        bm_agy = dict(at=RW.AP.iso(NOW), accounts={"agy": dict(state="on", at_risk_pts=12, ends=RW.AP.iso(NOW + 7200))})
        prog_state = dict(
            jobs={iid_sent: dict(item=iid_sent, account="agy", provider="gemini", ends=RW.AP.iso(NOW + 7200), entry="docs")},
            windows={"agy": dict(ends=RW.AP.iso(NOW + 7200), since=NOW - 1300, progress={}, incident=0, alarm=False)},
        )
        sig = []
        r_prog = RW.step(config(), bm_agy, snap, prog_state, {iid_sent: open_items[iid_sent]}, NOW,
                         root=src_root, file_job=lambda j: None,
                         route=lambda o, s: dict(item=o["item"], provider=None, why="busy"),
                         signal=lambda *a: sig.append(a))
        assert r_prog["accounts"]["agy"]["progress"] is True and not r_prog["accounts"]["agy"]["stalled"] and not sig, (
            r_prog, sig, prog_state)
        # Correct case: an unstarted job with no run record still records no progress and rings Operations after stalled_s.
        idle_state = dict(
            jobs={iid_unclaimed: dict(item=iid_unclaimed, account="agy", provider="gemini", ends=RW.AP.iso(NOW + 7200), entry="docs")},
            windows={"agy": dict(ends=RW.AP.iso(NOW + 7200), since=NOW - 1300, progress={}, incident=0, alarm=False)},
        )
        idle_sig = []
        r_idle = RW.step(config(), bm_agy, snap, idle_state, {iid_unclaimed: open_items[iid_unclaimed]}, NOW,
                         root=src_root, file_job=lambda j: None,
                         route=lambda o, s: dict(item=o["item"], provider=None, why="busy"),
                         signal=lambda *a: idle_sig.append(a))
        assert r_idle["accounts"]["agy"]["progress"] is False and r_idle["accounts"]["agy"]["stalled"] is True and len(idle_sig) == 1, (
            r_idle, idle_sig, idle_state)


def main():
    t_reserve_collect_includes_reserve_runs_for_progress_and_retirement()
    print("PASS t_reserve_collect_includes_reserve_runs_for_progress_and_retirement")
    t_filing_from_inside_a_helper_run_names_its_program()
    print("PASS t_filing_from_inside_a_helper_run_names_its_program")
    t_unreadable_control_store_config_reports_could_not_look()
    print("PASS t_unreadable_control_store_config_reports_could_not_look")
    t_standing_ignores_non_live_claude_windows_while_holding_active_alarms()
    print("PASS t_standing_ignores_non_live_claude_windows_while_holding_active_alarms")
    t_empty_source_entries_are_printed_as_dormant_generators()
    print("PASS t_empty_source_entries_are_printed_as_dormant_generators")
    t_entry_provider_restriction_blocks_other_pools_without_stalling()
    print("PASS t_entry_provider_restriction_blocks_other_pools_without_stalling")
    t_a_codex_stop_of_the_user_is_no_stall_of_reserve_work()
    print("PASS t_a_codex_stop_of_the_user_is_no_stall_of_reserve_work")
    t_standing_list_generates_small_deduplicated_jobs()
    print("PASS t_standing_list_generates_small_deduplicated_jobs")
    t_a_ready_row_the_ticket_lane_refuses_does_not_block_reserve_work()
    print("PASS t_a_ready_row_the_ticket_lane_refuses_does_not_block_reserve_work")
    t_burn_mode_starts_only_on_its_pool_after_ready_work()
    print("PASS t_burn_mode_starts_only_on_its_pool_after_ready_work")
    t_stalled_reserve_work_rings_operations()
    print("PASS t_stalled_reserve_work_rings_operations")
    t_preview_and_unmeasured_inputs_do_not_mutate()
    print("PASS t_preview_and_unmeasured_inputs_do_not_mutate")
    t_applied_tick_and_normal_lane_use_the_generated_job()
    print("PASS t_applied_tick_and_normal_lane_use_the_generated_job")
    t_store_migration_and_runtime_intents_are_isolated()
    print("PASS t_store_migration_and_runtime_intents_are_isolated")
    t_incident_standing_holds_on_unknown_and_clears_on_progress()
    print("PASS t_incident_standing_holds_on_unknown_and_clears_on_progress")
    t_expired_unclaimed_jobs_are_retired_without_touching_running_work()
    print("PASS t_expired_unclaimed_jobs_are_retired_without_touching_running_work")
    t_ordinary_plan_reads_current_burn_mode_for_reserve_offers()
    print("PASS t_ordinary_plan_reads_current_burn_mode_for_reserve_offers")
    t_claude_reserve_selects_its_account_host_and_gemini_still_runs()
    print("PASS t_claude_reserve_selects_its_account_host_and_gemini_still_runs")
    t_partial_filing_retries_home_and_shape_on_next_pass()
    print("PASS t_partial_filing_retries_home_and_shape_on_next_pass")
    t_global_queue_bound_and_stale_off_alarm_guard()
    print("PASS t_global_queue_bound_and_stale_off_alarm_guard")
    t_list_home_offer_and_unreadable_reserve_state()
    print("PASS t_list_home_offer_and_unreadable_reserve_state")
    t_timer_filing_and_retirement_have_an_explicit_ledger_seat()
    print("PASS t_timer_filing_and_retirement_have_an_explicit_ledger_seat")
    print("PASS reserve work promises")

if __name__=="__main__": main()
