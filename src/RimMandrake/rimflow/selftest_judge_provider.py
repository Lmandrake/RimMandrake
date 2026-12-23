#!/usr/bin/env python3
"""Offline provider-route counterfactuals; no agent, network or game starts."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge_beside as J


class Contract(unittest.TestCase):
    def test_explicit_provider_never_claude(self):
        for provider in ('codex', 'gemini'):
            reqs=[]
            def route(req):
                reqs.append(req)
                return {'provider': provider.title(), 'model': 'model-of-'+provider, 'bound': True}
            r=J.route_judge_look('Example','code_fix',provider=provider,binds=True,router_fn=route)
            self.assertEqual(reqs[0]['provider_order'],[provider])
            self.assertNotIn('model',reqs[0])
            self.assertEqual(r['provider'].lower(),provider)
            r=J.route_judge_look('Example','code_fix',provider=provider,binds=False)
            spec=J.judge_launch_spec('/room','code_fix',model=r['model'])
            self.assertNotIn('claude',spec['argv'])
            self.assertEqual(spec['env']['RM_JUDGE_PROVIDER'],provider)
            with patch.object(J,'look_route',return_value=r), patch.object(J,'prepare_session',side_effect=AssertionError('provider fork not verified')):
                self.assertIsNone(J.prepare('/root','Example','code_fix','a'*40,None,None,provider=provider))
            fix=J.fixer_launch_spec('old-judge','/room','/clone',model=r['model'])
            self.assertNotIn('claude',fix['argv'])
            self.assertNotIn('--resume',fix['argv'])
            self.assertTrue(fix['fresh'])

    def test_typed_source_evidence(self):
        import judge_provider as P
        with tempfile.TemporaryDirectory() as t:
            for provider,events in [('codex',[
                {'type':'turn_context','payload':{'model':'gpt-6.2-sol'}},
                {'type':'response_item','timestamp':'2026-12-12T00:00:00Z','payload':{'type':'function_call','name':'view_image','arguments':json.dumps({'path':'/outside/image.png'}),'call_id':'img'}},
                {'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':{'input_tokens':90,'cached_input_tokens':20,'output_tokens':10},'last_token_usage':{'input_tokens':90}}}},
            ]),('gemini',[
                {'type':'PLANNER_RESPONSE','created_at':'2026-12-12T00:00:00Z','step_index':1,'model':'gemini-4-neon-high','status':'DONE','tool_calls':[{'name':'read_file','args':{'Path':'/outside/image.png','StartLine':1}}],'input_tokens':70,'cache_read_tokens':20,'output_tokens':10},
            ])]:
                raw=Path(t,provider+'.raw.jsonl');raw.write_text(''.join(json.dumps(e)+'\n' for e in events))
                model='gpt-6.2-sol' if provider=='codex' else 'gemini-4-neon-high'
                normalized,usage,ctx=P.normalize(provider,raw,model=model)
                self.assertEqual(usage['input_tokens'],70)
                self.assertEqual(usage['cache_read_input_tokens'],20)
                self.assertEqual(usage['output_tokens'],10)
                self.assertEqual(ctx,90)
                dest=Path(t,provider+'.jsonl');dest.write_text(''.join(json.dumps(e)+'\n' for e in normalized))
                self.assertEqual(J.check_look_transcript_in_room(str(dest),t),['/outside/image.png'])
                self.assertIn('/outside/image.png',json.dumps(normalized))
                bad=list(events);bad.append({'type':'response_item','payload':{'type':'function_call','name':'session_search','arguments':'{}'}} if provider=='codex' else {'type':'PLANNER_RESPONSE','tool_calls':[{'name':'session_search','args':{}}]})
                raw.write_text(''.join(json.dumps(e)+'\n' for e in bad))
                with self.assertRaisesRegex(P.EvidenceFault,'forbidden history tool'):P.normalize(provider,raw,model=model)

    def test_cold_independence_and_metering(self):
        import judge_provider as P
        for provider in ('codex','gemini'):
            with tempfile.TemporaryDirectory() as t:
                p=Path(t,'raw');p.write_text('{}\n')
                with self.assertRaises(P.EvidenceFault):P.normalize(provider,p,model='model')
        with self.assertRaises(J.Refused):
            J.route_judge_look('Example','code_fix',provider='codex',binds=True,maker_session='maker',router_fn=lambda _: {'provider':'Claude','model':'opus'})

    def test_actual_process_launchers_and_evidence_refusal(self):
        import hashlib
        import judge_provider as P
        from types import SimpleNamespace
        import effort as E
        for provider in ('codex','gemini'):
            model,_,_=E.resolve_model(provider)
            with tempfile.TemporaryDirectory() as t:
                raw=Path(t,'raw.jsonl');raw.write_text('native source')
                tp=Path(t,'typed.jsonl');tp.write_text('{}\n')
                calls=[]
                packet=dict(provider=provider,model=model,session_id='independent',result='{}',transcript=str(tp),native_transcript=str(raw),native_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),usage={'input_tokens':1,'cache_read_input_tokens':0,'cache_creation_input_tokens':0,'output_tokens':1},modelUsage={model:{'inputTokens':1,'cacheReadInputTokens':0,'cacheCreationInputTokens':0,'outputTokens':1}})
                def runner(argv,**kw):
                    calls.append((argv,kw));return SimpleNamespace(returncode=0,stdout=json.dumps(packet),stderr='')
                spec=J.judge_launch_spec(t,'code_fix',model=model)
                with patch.dict(J.RL.MODEL_PRICES,{model:dict(J.RL.MODEL_PRICES[J.RL.REF_MODEL])}):
                    self._launch_cases(J,provider,model,t,spec,runner,calls,packet)

    def _launch_cases(self,J,provider,model,t,spec,runner,calls,packet):
                for remote in (None,'SteveDesktop'):
                    with patch('detached_helper.claude_bin',side_effect=AssertionError('Claude launch')):
                        self.assertEqual(J._judge_process(spec['argv'],t,spec['env'],'independent packet',runner,remote=remote)['provider'],provider)
                    argv=calls[-1][0]
                    self.assertNotIn('claude',argv)
                    self.assertIn('--provider',argv)
                    self.assertEqual(argv[argv.index('--provider')+1],provider)
                    self.assertEqual(argv[argv.index('--model')+1],model)
                self.assertNotIn('claude',J.prepare_argv('prepared',[],model=model))
                for key,value in [('native_sha256','wrong'),('usage',{}),('provider','claude'),('native_transcript','/does-not-exist')]:
                    old=packet[key];packet[key]=value
                    with self.assertRaises(J.CouldNotLook):J._judge_process(spec['argv'],t,spec['env'],'packet',runner)
                    packet[key]=old

    def test_unpriced_model_never_starts(self):
        import effort as E
        for provider in ('codex','gemini'):
            model,_,_=E.resolve_model(provider)
            spec=J.judge_launch_spec('/room','code_fix',model=model)
            with patch.object(J.RL,'resolve_model',side_effect=J.RL.UnknownModel('fixture: prices null')):
                with self.assertRaises(J.CouldNotLook):
                    J._judge_process(spec['argv'],'/room',spec['env'],'packet',lambda *a,**k:self.fail('unpriced launch'))

    def test_native_tools_and_usage_regions(self):
        import judge_provider as P
        with tempfile.TemporaryDirectory() as t:
            raw=Path(t,'raw')
            for inp in (0,1,90,2**31):
                for cache in (0,inp):
                    rows=[{'type':'turn_context','payload':{'model':'model'}},{'type':'response_item','payload':{'type':'custom_tool_call','name':'functions.exec','input':'await tools.view_image({path: \"/outside/picture.png\"});','call_id':'x'}},{'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':{'input_tokens':inp,'cached_input_tokens':cache,'output_tokens':3}}}}]
                    raw.write_text(''.join(json.dumps(e)+'\n' for e in rows))
                    typed,u,ctx=P.normalize('codex',raw,model='model')
                    self.assertEqual(u['input_tokens'],inp-cache);self.assertIsNone(ctx)
                    self.assertIn('/outside/picture.png',json.dumps(typed))
            for value in (-1,None,True,1.5,'3'):
                rows[-1]['payload']['info']['total_token_usage']['input_tokens']=value
                raw.write_text(''.join(json.dumps(e)+'\n' for e in rows))
                with self.assertRaises(P.EvidenceFault):P.normalize('codex',raw,model='model')
            rows[-1]['payload']['info']['total_token_usage']['input_tokens']=10
            rows[-1]['payload']['info']['total_token_usage']['cached_input_tokens']=0
            for name,pattern in (('unknown_tool','unrecognized native tool'),('mcp__claude_sessions__search','unrecognized native tool'),('session_search','forbidden history tool')):
                rows[1]['payload']['name']=name
                raw.write_text(''.join(json.dumps(e)+'\n' for e in rows))
                with self.assertRaisesRegex(P.EvidenceFault,pattern):P.normalize('codex',raw,model='model')

    def test_native_process_answer_and_raw_source(self):
        import io
        import judge_provider as P
        from types import SimpleNamespace
        for provider in ('codex','gemini'):
            with tempfile.TemporaryDirectory() as t:
                room=Path(t,'room');room.mkdir()
                model='gpt-6.1-sol' if provider=='codex' else 'gemini-4-neon-high'
                actual='11111111-2222-3333-4444-555555555555'
                raw=Path(t,'actual-native.jsonl')
                ev=[{'type':'turn_context','payload':{'model':model}},{'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':{'input_tokens':9,'cached_input_tokens':2,'output_tokens':4},'last_token_usage':{'input_tokens':9}}}}] if provider=='codex' else [{'type':'PLANNER_RESPONSE','status':'DONE','model':model,'step_index':1,'input_tokens':7,'cache_read_tokens':2,'output_tokens':4,'tool_calls':[]}]
                raw.write_text(''.join(json.dumps(x)+'\n' for x in ev))
                stream='\n'.join(json.dumps(x) for x in [{'type':'thread.started','thread_id':actual},{'type':'item.completed','item':{'type':'agent_message','text':'{"verdict":"PASS"}'}}]) if provider=='codex' else json.dumps({'status':'SUCCESS','conversation_id':actual,'response':'{"verdict":"PASS"}'})
                seen=[]
                class Process:
                    returncode=0
                    def __init__(self,argv,**kw):
                        seen.append((argv,kw));self.stdin=io.StringIO();kw['stdout'].write(stream);kw['stdout'].flush()
                    def wait(self,**kw):return 0
                with patch.object(P,'native_command',return_value=([provider,'native-fixture'],{'CODEX_HOME':t})),patch.object(P.HT,'_find_codex',return_value=(str(raw),'')),patch.object(P.HT,'_find_agy',return_value=(str(raw),'')),patch.object(P.HT,'_agy_tx_path',return_value=str(raw)):
                    result=P.run(provider,model,'high',str(room),'transport-fixture','judge packet',runner=Process,transcript=str(Path(t,'project/transport-fixture.jsonl')),poll_s=1,timeout=100)
                self.assertEqual(result['session_id'],actual)
                self.assertEqual(result['usage']['input_tokens'],7)
                self.assertEqual(Path(result['native_transcript']).read_bytes(),raw.read_bytes())
                self.assertTrue(Path(result['transcript']).is_file())
                self.assertNotIn('claude',seen[0][0])

    def test_native_remote_transport_and_streamed_mirror(self):
        import judge_remote as R
        from types import SimpleNamespace
        import threading
        with tempfile.TemporaryDirectory() as t:
            room=Path(t,'room');room.mkdir();sid='11111111-2222-3333-4444-555555555555'
            remote_tx=str(Path(t,'remote',sid+'.jsonl'));calls=[];watched=threading.Event()
            native=b'{"native":"source"}\n';typed=b'{"type":"assistant"}\n'
            result={'provider':'codex','session_id':'actual-native','transcript':remote_tx,'native_transcript':remote_tx.removesuffix('.jsonl')+'.provider/native-transcript.jsonl'}
            def ssh(argv,**kw):
                calls.append(argv)
                command=argv[-1]
                if argv[0]=='tar':return SimpleNamespace(returncode=0,stdout=b'archive',stderr=b'')
                if 'judge_provider.py' in command:
                    self.assertTrue(watched.wait(2),'the remote transcript must be polled while native process runs')
                    return SimpleNamespace(returncode=0,stdout=json.dumps(result).encode(),stderr=b'')
                if command.endswith(remote_tx):
                    watched.set();return SimpleNamespace(returncode=0,stdout=typed,stderr=b'')
                if command.endswith('native-transcript.jsonl'):return SimpleNamespace(returncode=0,stdout=native,stderr=b'')
                return SimpleNamespace(returncode=0,stdout=b'',stderr=b'')
            args=['python3','judge_provider.py','--provider','codex','--model','gpt-6.1-sol','--session-id',sid,'--transcript',remote_tx,'--poll-s','0.01']
            rc,out,err=R.run('SteveDesktop',str(room),t,args,'judge packet',runner=ssh,projects=str(Path(t,'projects')))
            self.assertEqual(rc,0,err);answer=json.loads(out)
            self.assertEqual(Path(answer['native_transcript']).read_bytes(),native)
            self.assertEqual(Path(answer['transcript']).read_bytes(),typed)
            self.assertFalse(any('claude -p' in ' '.join(a) for a in calls))

    def test_real_look_lane_one_neutral_and_repair_specs(self):
        import effort as E
        import maturation as M
        for provider in ('codex','gemini'):
            model,_,_=E.resolve_model(provider)
            with tempfile.TemporaryDirectory() as t:
                tp=Path(t,'typed.jsonl');tp.write_text('{}\n');seen=[]
                def process(argv,cwd,env,prompt,runner,**kw):
                    seen.append((argv,env,kw))
                    self.assertEqual(env['RM_JUDGE_PROVIDER'],provider)
                    self.assertNotIn('claude',argv)
                    return {'result':json.dumps({'lane1_rows':[{'id':'row'}],'criterion_verdict':'sound','verdict':'PASS'}),'transcript':str(tp),'session_id':'independent'}
                with patch.object(J,'_mod_source_entries',return_value=[]),patch.object(M,'scoped_offline_bars',return_value=[]),patch.object(J,'build_room',return_value={'files':[]}),patch.object(J,'_judge_process',side_effect=process):
                    self.assertEqual(J.read_lane_one(t,'Example','a'*40,{},['bar'],{'bar':'words'},model,None,t,remote='SteveDesktop'),[{'id':'row'}])
                    self.assertEqual(seen[-1][2]['remote'],'SteveDesktop')
                    self.assertEqual(J.neutral_read('bar',{'bar':'words'},'code_fix',model,t,None)['criterion_verdict'],'sound')
                def runlook(root,req,room,scope,role,bars,judge,**kw):
                    self.assertEqual(kw['launch_model'],model)
                    launch=J.judge_launch_spec(room,'code_fix',model=kw['launch_model'])
                    return judge({'bars':bars,'look_id':'look','files':[]},launch,None)
                with patch.object(J,'look_inputs',return_value=({},['bar'],{'bar':'words'})),patch.object(J,'look_store',return_value=t),patch.object(J,'_room_parent',return_value=t),patch.object(J,'bound_packet',side_effect=lambda x,**k:x),patch.object(J,'run_look',side_effect=runlook),patch.object(J,'_judge_process',side_effect=process):
                    J.look(t,'Example','code_fix','a'*40,model,None,provider=provider,router_fx={'binds':False})
                fix=J.fixer_launch_spec('sealed-judge',t,t+'-clone',model=model)
                self.assertEqual(fix['env']['RM_JUDGE_PROVIDER'],provider)
                self.assertTrue(fix['fresh'])
                self.assertNotIn('--resume',fix['argv'])

    def test_mod_constraint_is_shared_with_tick_and_direct_look(self):
        with tempfile.TemporaryDirectory() as t:
            version=Path(t,'design/concepts/Example/version');version.mkdir(parents=True)
            record=version/'judge_route.json';record.write_text(json.dumps({'provider':'codex','why':'user: never start Claude in this item'}))
            route=J.look_route('Example','blind_round','opus',rfx={'root':t,'binds':False})
            self.assertEqual(route['provider'],'codex')
            self.assertNotEqual(route['model'],'opus')
            with self.assertRaises(J.Refused):J.look_route('Example','blind_round',None,provider='gemini',rfx={'root':t,'binds':False})
            for value in ({'provider':'claude','why':'bad'}, {'provider':'codex','why':''},{'provider':'codex'},[]):
                record.write_text(json.dumps(value))
                with self.assertRaises(J.Refused):J.look_route('Example','blind_round','opus',rfx={'root':t,'binds':False})

    def test_codex_model_is_read_from_native_turn_context(self):
        import judge_provider as P
        with tempfile.TemporaryDirectory() as t:
            raw=Path(t,'raw')
            usage={'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':{'input_tokens':1,'cached_input_tokens':0,'output_tokens':1}}}}
            for events in ([usage],[{'type':'turn_context','payload':{'model':'different-model'}},usage]):
                raw.write_text(''.join(json.dumps(e)+'\n' for e in events))
                with self.assertRaises(P.EvidenceFault):P.normalize('codex',raw,model='requested-model')

    def test_actual_native_maker_ids_and_literal_image_paths(self):
        import judge_provider as P
        with patch.dict(os.environ,{'CODEX_THREAD_ID':'native-maker','ANTIGRAVITY_CONVERSATION_ID':'gemini-maker'},clear=True):
            self.assertIn('native-maker',J._collect_maker_sessions())
            self.assertIn('gemini-maker',J._collect_maker_sessions())
            with self.assertRaises(J.Refused):
                J.route_judge_look('Example','code_fix',provider='codex',binds=True,router_fn=lambda _: {'provider':'Codex','model':'gpt-6.1-sol','session':'native-maker'})
        for code in ('await tools.view_image({"path": "/outside/image.png"});',"await tools.view_image({path: '/outside/image.png'});"):
            blocks=P._tool('functions.exec',code,'image')
            self.assertTrue(any(b['input'].get('file_path')=='/outside/image.png' for b in blocks))
        with self.assertRaises(P.EvidenceFault):P._tool('functions.exec','await tools.view_image({path: imageVariable});','image')
        for name,args in [('run_workflow',{'Cwd':'/outside','Script':'read'}),('exec_command',{'workdir':'/outside','cmd':'read'})]:
            self.assertEqual(P._tool(name,args,'cwd')['input'].get('file_path'),'/outside')

    def test_native_context_uses_last_turn_not_cumulative_spend(self):
        with tempfile.TemporaryDirectory() as t:
            tx=Path(t,'tx.jsonl');tx.write_text(json.dumps({'type':'assistant','message':{'usage':{'input_tokens':1000,'cache_read_input_tokens':0,'cache_creation_input_tokens':0,'output_tokens':3},'content':[]}})+'\n')
            for provider in ('codex','gemini'):
                source={'provider':provider,'transcript':str(tx),'context_tokens':100}
                self.assertEqual(J.session_context_tokens(source),100)
                source.pop('context_tokens')
                self.assertIsNone(J.session_context_tokens(source))

    def test_remote_keeps_route(self):
        import judge_remote as R
        self.assertEqual(R._provider(['python3','judge_provider.py','--provider','codex']),'codex')
        self.assertEqual(R._provider(['python3','judge_provider.py','--provider','gemini']),'gemini')

    def test_apply_patch_workflow_exec_and_codex_items(self):
        import judge_provider as P
        with tempfile.TemporaryDirectory() as t:
            room=Path(t,'room');room.mkdir()
            patch_text='*** Begin Patch\n*** Update File: /outside/secret.py\n@@\n-a\n+b\n*** Move to: /outside/moved.py\n*** End Patch\n'
            usage={'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':{'input_tokens':5,'cached_input_tokens':0,'output_tokens':2}}}}
            rows=[
                {'type':'turn_context','payload':{'model':'gpt-6.1-sol'}},
                {'type':'response_item','timestamp':'2026-12-12T00:00:00Z','payload':{'type':'custom_tool_call','name':'apply_patch','input':patch_text,'call_id':'p1'}},
                usage,
            ]
            raw=Path(t,'patch.jsonl');raw.write_text(''.join(json.dumps(e)+'\n' for e in rows))
            normalized,_,_=P.normalize('codex',raw,model='gpt-6.1-sol')
            dest=Path(t,'patch.typed.jsonl');dest.write_text(''.join(json.dumps(e)+'\n' for e in normalized))
            outside=J.check_look_transcript_in_room(str(dest),str(room))
            self.assertIn('/outside/secret.py',outside)
            self.assertIn('/outside/moved.py',outside)
            with self.assertRaises(P.EvidenceFault):
                P._tool('apply_patch','*** Begin Patch\nnot a header\n*** End Patch\n','bad-patch')

            wf_block=P._tool('run_workflow',{'ScriptPath':'/outside/script.py'},'wf1')
            self.assertEqual(wf_block['input'].get('file_path'),'/outside/script.py')
            wf_inline=P._tool('run_workflow',{'Script':'print(1)'},'wf2')
            self.assertEqual(wf_inline['input'].get('command'),'print(1)')

            ok_exec=P._tool('functions.exec','await tools.exec_command({cmd: \'echo "{\\"path\\": \\"/room/a\\"}"\'});','e1')
            self.assertEqual(len(ok_exec),1)
            self.assertEqual(ok_exec[0]['name'],'Bash')
            with self.assertRaises(P.EvidenceFault):
                P._tool('functions.exec','const p = "/outside/img.png"; await tools.view_image({path: p}); // path: "/room/ok.png"','e2')

            out_rows=[
                {'type':'turn_context','payload':{'model':'gpt-6.1-sol'}},
                {'type':'response_item','timestamp':'2026-12-12T00:00:00Z','payload':{'type':'function_call','name':'Write','arguments':json.dumps({'file_path':'/tmp/probe.py'}),'call_id':'w1'}},
                {'type':'response_item','timestamp':'2026-12-12T00:00:01Z','payload':{'type':'function_call_output','call_id':'w1','output':'Exit code: 0\nOutput:\nwrote'}},
                {'type':'response_item','timestamp':'2026-12-12T00:00:02Z','payload':{'type':'function_call','name':'Read','arguments':json.dumps({'file_path':'/tmp/probe.py'}),'call_id':'r1'}},
                {'type':'response_item','timestamp':'2026-12-12T00:00:03Z','payload':{'type':'function_call','name':'Write','arguments':json.dumps({'file_path':'/outside/existing.py'}),'call_id':'w2'}},
                {'type':'response_item','timestamp':'2026-12-12T00:00:04Z','payload':{'type':'function_call_output','call_id':'w2','output':'Exit code: 1\nError: denied'}},
                {'type':'response_item','timestamp':'2026-12-12T00:00:05Z','payload':{'type':'function_call','name':'Read','arguments':json.dumps({'file_path':'/outside/existing.py'}),'call_id':'r2'}},
                usage,
            ]
            raw.write_text(''.join(json.dumps(e)+'\n' for e in out_rows))
            normalized,_,_=P.normalize('codex',raw,model='gpt-6.1-sol')
            results={b['tool_use_id']:b for row in normalized if row.get('type')=='user' for b in row['message']['content']}
            self.assertIs(results['w1']['is_error'],False)
            self.assertIs(results['w2']['is_error'],True)
            dest.write_text(''.join(json.dumps(e)+'\n' for e in normalized))
            self.assertEqual(J.check_look_transcript_in_room(str(dest),str(room)),['/outside/existing.py'])

            for bad_typ in ('local_shell_call','web_search_call','mcp_call'):
                bad_rows=[{'type':'turn_context','payload':{'model':'gpt-6.1-sol'}},{'type':'response_item','payload':{'type':bad_typ}},usage]
                raw.write_text(''.join(json.dumps(e)+'\n' for e in bad_rows))
                with self.assertRaises(P.EvidenceFault):P.normalize('codex',raw,model='gpt-6.1-sol')
            for bad_row in ({'type':'response_item','payload':'not-a-dict'},{'type':'event_msg','payload':{'type':'token_count','info':'bad'}},{'type':'event_msg','payload':{'type':'token_count','info':{'total_token_usage':'bad'}}}):
                raw.write_text(''.join(json.dumps(e)+'\n' for e in [{'type':'turn_context','payload':{'model':'gpt-6.1-sol'}},bad_row,usage]))
                with self.assertRaises(P.EvidenceFault):P.normalize('codex',raw,model='gpt-6.1-sol')
            raw.write_text(json.dumps({'type':'PLANNER_RESPONSE','tool_calls':'bad','status':'DONE','model':'gemini-4-neon-high','input_tokens':1,'cache_read_tokens':0,'output_tokens':1})+'\n')
            with self.assertRaises(P.EvidenceFault):P.normalize('gemini',raw,model='gemini-4-neon-high')

    def test_native_command_agy_transport_and_gemini_polling(self):
        import io
        import subprocess
        from types import SimpleNamespace
        import agy_transport as A
        import dispatch_door as DD
        import judge_provider as P

        cold=A.agy_args('judge prompt','gemini-4-neon-high')
        self.assertIn('--print=judge prompt',cold)
        self.assertEqual(cold[cold.index('--model')+1],'gemini-4-neon-high')
        self.assertEqual(cold[cold.index('--output-format')+1],'json')
        self.assertNotIn('--conversation',cold)
        resumed=A.agy_args('judge prompt','gemini-4-neon-high',resume='conv-123')
        self.assertEqual(resumed[resumed.index('--conversation')+1],'conv-123')

        ok_proc=SimpleNamespace(returncode=0,stdout='log line\n'+json.dumps({'status':'SUCCESS','conversation_id':'cid-1','response':'{"verdict":"PASS"}'}),stderr='')
        self.assertEqual(A.parse_reply(ok_proc),('cid-1','{"verdict":"PASS"}'))
        for bad_proc in (
            SimpleNamespace(returncode=1,stdout=json.dumps({'status':'SUCCESS','conversation_id':'cid-1','response':'ok'}),stderr='boom'),
            SimpleNamespace(returncode=0,stdout='not json',stderr=''),
            SimpleNamespace(returncode=0,stdout='[]',stderr=''),
            SimpleNamespace(returncode=0,stdout=json.dumps({'status':'ERROR','conversation_id':'cid-1','response':'denied'}),stderr=''),
            SimpleNamespace(returncode=0,stdout=json.dumps({'status':'SUCCESS','conversation_id':'','response':'ok'}),stderr=''),
            SimpleNamespace(returncode=0,stdout=json.dumps({'status':'SUCCESS','conversation_id':'cid-1','response':{'bad':1}}),stderr=''),
        ):
            with self.assertRaises(P.EvidenceFault):
                A.parse_reply(bad_proc,error_cls=P.EvidenceFault)

        fake_door=SimpleNamespace(
            launch_home=lambda os_name,profile:('/door/home',None,None),
            child_env=lambda os_name,home:{'CODEX_HOME':'/door/home','PATH':'/door/bin:/usr/bin','EXTRA':'drop'},
            find_codex=lambda os_name:'/door/bin/codex',
        )
        # the live Codex leave line is not this contract's subject: at the line (8% left, 2026-12-19) it turned this red
        # whenever run outside run_selftests' RM_UNDER_SELFTEST (code_review_status check)
        with patch.object(DD,'load',return_value=fake_door),patch('codex_advice.gate',return_value=0):
            argv,cenv=P.native_command('codex','gpt-6.1-sol','high','/room/.judge_request.md',env={'PATH':'/usr/bin','HOME':'/home/u'},clone='/clone')
            ro_argv,_=P.native_command('codex','gpt-6.1-sol','high','/room/.judge_request.md',env={'PATH':'/usr/bin','HOME':'/home/u'})
        self.assertEqual(argv[0],'/door/bin/codex')
        self.assertNotIn('claude',argv)
        self.assertEqual(argv[argv.index('-m')+1],'gpt-6.1-sol')
        self.assertEqual(argv[argv.index('--sandbox')+1],'workspace-write')
        self.assertEqual(ro_argv[ro_argv.index('--sandbox')+1],'read-only')
        self.assertEqual(argv[argv.index('--add-dir')+1],'/clone')
        self.assertEqual(cenv['PATH'],'/door/bin:/usr/bin')
        self.assertEqual(cenv['CODEX_HOME'],'/door/home')
        self.assertNotIn('EXTRA',cenv)
        with patch.object(A,'local_agy',return_value='/bin/agy'):
            g_argv,_=P.native_command('gemini','gemini-4-neon-high','high','/room/.judge_request.md',env={'PATH':'/usr/bin'})
        self.assertEqual(g_argv[0],'/bin/agy')
        self.assertIn('--model',g_argv)
        said=next(a for a in g_argv if a.startswith('--print=')).splitlines()
        self.assertEqual(said[0],'--print=Independent judge: sealed room evidence')
        self.assertTrue(said[1].startswith('Read /room/.judge_request.md whole.'))
        self.assertNotIn('--conversation',g_argv)

        with tempfile.TemporaryDirectory() as t:
            room=Path(t,'room');room.mkdir()
            old_tx=Path(t,'old.jsonl')
            old_tx.write_text(json.dumps({'type':'PLANNER_RESPONSE','status':'DONE','model':'gemini-4-neon-high','step_index':1,'input_tokens':99999,'cache_read_tokens':0,'output_tokens':99,'tool_calls':[]})+'\n')
            new_tx=Path(t,'new.jsonl')
            actual='22222222-3333-4444-5555-666666666666'
            dest=Path(t,'project/transport.jsonl')
            polls=[0]
            seen_dest_during_stale=[]
            seen_dest_during_fresh=[]
            def find_agy(_env):
                if polls[0]<2:return (str(old_tx),'')
                return (str(new_tx),'')
            class PollProcess:
                returncode=0
                def __init__(self,argv,**kw):
                    self.stdin=io.StringIO();self._out=kw['stdout']
                def wait(self,timeout=None):
                    polls[0]+=1
                    if polls[0]==1:raise subprocess.TimeoutExpired(['gemini'],timeout)
                    if polls[0]==2:
                        seen_dest_during_stale.append(dest.exists())
                        new_tx.write_text(json.dumps({'type':'PLANNER_RESPONSE','status':'DONE','model':'gemini-4-neon-high','step_index':1,'input_tokens':11,'cache_read_tokens':3,'output_tokens':5,'tool_calls':[]})+'\n')
                        raise subprocess.TimeoutExpired(['gemini'],timeout)
                    seen_dest_during_fresh.append(dest.exists())
                    self._out.write(json.dumps({'status':'SUCCESS','conversation_id':actual,'response':'{"verdict":"PASS"}'}))
                    self._out.flush()
                    return 0
            with patch.object(P,'native_command',return_value=(['gemini','fixture'],{})),patch.object(P.HT,'agy_home',return_value=t),patch.object(P.HT,'_find_agy',side_effect=find_agy),patch.object(P.HT,'_agy_tx_path',return_value=str(new_tx)):
                res=P.run('gemini','gemini-4-neon-high','high',str(room),'transport','packet',runner=PollProcess,transcript=str(dest),timeout=100)
            self.assertEqual(seen_dest_during_stale,[False])
            self.assertEqual(seen_dest_during_fresh,[True])
            self.assertEqual(res['usage']['input_tokens'],11)


def t_explicit_provider_never_claude():
    return unittest.TestSuite([Contract('test_explicit_provider_never_claude'),Contract('test_actual_process_launchers_and_evidence_refusal'),Contract('test_real_look_lane_one_neutral_and_repair_specs'),Contract('test_mod_constraint_is_shared_with_tick_and_direct_look')])


def t_typed_source_evidence():
    return unittest.TestSuite([Contract('test_typed_source_evidence'),Contract('test_native_tools_and_usage_regions'),Contract('test_codex_model_is_read_from_native_turn_context'),Contract('test_actual_native_maker_ids_and_literal_image_paths'),Contract('test_apply_patch_workflow_exec_and_codex_items')])


def t_cold_independence_and_metering():
    return unittest.TestSuite([Contract('test_cold_independence_and_metering'),Contract('test_unpriced_model_never_starts'),Contract('test_native_process_answer_and_raw_source'),Contract('test_native_context_uses_last_turn_not_cumulative_spend'),Contract('test_native_command_agy_transport_and_gemini_polling')])


def t_remote_keeps_route():
    return unittest.TestSuite([Contract('test_remote_keeps_route'),Contract('test_native_remote_transport_and_streamed_mirror')])


def main():
    suite=unittest.TestSuite([t_explicit_provider_never_claude(),t_typed_source_evidence(),t_cold_independence_and_metering(),t_remote_keeps_route()])
    r=unittest.TextTestRunner(verbosity=2).run(suite)
    print('judge-provider worst=%d limit=0 cases=%d' % (len(r.failures)+len(r.errors),r.testsRun))
    return int(not r.wasSuccessful())

if __name__=='__main__':raise SystemExit(main())
