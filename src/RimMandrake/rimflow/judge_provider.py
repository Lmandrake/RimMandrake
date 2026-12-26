#!/usr/bin/env python3
"""Provider transport only: judge_beside keeps the packet, verdict, blindness and seal.

Native source fields are read without truncation. The normalized transcript is
also the existing external watchdog's metering source, under its pinned transport
session. The answer names the actual independent provider session separately.
"""
import argparse
import ast
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'Utils'))
sys.path.insert(0, str(HERE))
import effort as EF
import harness_transcript as HT
import job_title as JT


class EvidenceFault(RuntimeError):
    pass


def provider_model(model=None, provider=None, effort=None):
    if provider is None:
        provider = next((p for p in ('codex', 'gemini') if EF.is_known_model(model, p)), 'claude')
    provider = str(provider).lower()
    actual, level, fault = EF.resolve_model(provider, model, effort)
    if fault:
        raise EvidenceFault(fault)
    return provider, actual, level


def _whole(value):
    return type(value) is int and value >= 0


def _usage(inp, cached, out):
    if not all(_whole(x) for x in (inp, cached, out)):
        raise EvidenceFault('native token/cache counts are missing or malformed')
    return dict(input_tokens=inp, cache_creation_input_tokens=0,
                cache_read_input_tokens=cached, output_tokens=out)


_PATCH_PATH_RE = re.compile(r'^\*\*\* (?:(?:Update|Add|Delete) File|Move to):[ \t]+(.+?)[ \t]*$', re.M)
_VIEW_IMAGE_OBJ_RE = re.compile(
    r'^\{\s*(?:(?:[A-Za-z_$][\w$]*|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\s*:\s*(?:"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|\d+|true|false|null)\s*,\s*)*'
    r'(?:path|["\']path["\'])\s*:\s*("(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')'
    r'\s*(?:,\s*(?:[A-Za-z_$][\w$]*|"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\')\s*:\s*(?:"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|\d+|true|false|null)\s*)*,?\s*\}$'
)


def _call_arg_span(raw, open_paren):
    depth = 1
    i = open_paren + 1
    n = len(raw)
    quote = None
    while i < n and depth > 0:
        ch = raw[i]
        if quote:
            if ch == '\\':
                i += 2
                continue
            if ch == quote:
                quote = None
        else:
            if ch in ('"', "'", '`'):
                quote = ch
            elif ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
                if depth == 0:
                    return raw[open_paren + 1:i]
        i += 1
    raise EvidenceFault('native image path is not a readable literal')


def _exec_view_image_paths(raw):
    paths = []
    for m in re.finditer(r'\btools\.view_image\s*\(', raw):
        arg = _call_arg_span(raw, m.end() - 1).strip()
        m_path = _VIEW_IMAGE_OBJ_RE.match(arg)
        if not m_path:
            raise EvidenceFault('native image path is not a readable literal')
        try:
            val = ast.literal_eval(m_path.group(1))
        except (SyntaxError, ValueError) as exc:
            raise EvidenceFault('native image path is not a readable literal') from exc
        if not isinstance(val, str):
            raise EvidenceFault('native image path is not a readable literal')
        paths.append(val)
    return paths


def _apply_patch_paths(args):
    raw = args.get('native_code') if isinstance(args.get('native_code'), str) else (
        args.get('patch') if isinstance(args.get('patch'), str) else None)
    if not isinstance(raw, str):
        return []
    return [m.group(1) for m in _PATCH_PATH_RE.finditer(raw) if m.group(1)]


def _codex_output_is_error(output):
    """Return False only when a Codex tool output explicitly reports success; fail closed otherwise."""
    if isinstance(output, dict):
        meta = output.get('metadata')
        if isinstance(meta, dict) and meta.get('exit_code') == 0:
            return False
        return output.get('exit_code') != 0
    if isinstance(output, str):
        stripped = output.strip()
        if stripped.startswith('{'):
            try:
                parsed = json.loads(stripped)
            except ValueError:
                parsed = None
            if isinstance(parsed, dict):
                return _codex_output_is_error(parsed)
        if stripped.startswith('Success.'):
            return False
        if re.search(r'(?:^|\n)(?:Exit code:\s*0|Process exited with code 0)\b', output):
            return False
    return True


def _tool(name, args, ident):
    """A lossless input plus the common typed path/command surface; unknown calls refuse."""
    original = args
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {'native_code': args}
    if not isinstance(args, dict):
        raise EvidenceFault('native tool arguments are not readable: '+str(name))
    bare = str(name).split('.')[-1]
    if any(word in bare.lower() for word in ('session_search', 'search_sessions', 'history', 'conversation')):
        raise EvidenceFault('forbidden history tool: '+str(name))
    names = {'read_file':'Read','view_image':'Read','open_image':'Read','Read':'Read',
             'write_file':'Write','Write':'Write','edit_file':'Edit','Edit':'Edit','apply_patch':'Edit',
             'run_command':'Bash','run_workflow':'Bash','exec_command':'Bash','Bash':'Bash',
             'write_stdin':'Bash','wait':'Bash','Glob':'Glob','Grep':'Grep',
             'update_steps':'TodoWrite','update_plan':'TodoWrite'}
    if bare == 'exec':
        raw = args.get('native_code')
        if not isinstance(raw,str):
            raise EvidenceFault('native exec has no readable code')
        nested = re.findall(r'tools\.([A-Za-z0-9_]+)\s*\(',raw)
        if not nested or any(n not in ('exec_command','write_stdin','view_image','apply_patch') for n in nested):
            raise EvidenceFault('unrecognized nested native tool call')
        # Preserve the actual JavaScript and every explicit image path. Shell commands
        # remain Bash inputs, as in the existing Claude transcript boundary.
        paths = _exec_view_image_paths(raw)
        if nested.count('view_image') != len(paths):
            raise EvidenceFault('native image path is not a readable literal')
        blocks = [_tool('view_image', {'path':p},ident+'-image-'+str(i)) for i,p in enumerate(paths)]
        return [dict(type='tool_use',id=ident,name='Bash',input={'command':raw,'native_name':name,'native_input':original}),*blocks]
    if bare == 'apply_patch':
        paths = _apply_patch_paths(args)
        if not paths:
            raise EvidenceFault('native apply_patch has no readable target path')
        blocks = [dict(type='tool_use',id=ident if i==0 else ident+'-patch-'+str(i),name='Edit',
                       input=dict(args,file_path=p,native_name=name,native_input=original))
                  for i,p in enumerate(paths)]
        return blocks[0] if len(blocks)==1 else blocks
    if bare not in names:
        raise EvidenceFault('unrecognized native tool: '+str(name))
    inp = dict(args, native_name=name, native_input=original)
    inp.pop('path',None)
    for source in ('Path','path','file_path','Cwd','workdir','ScriptPath'):
        if isinstance(args.get(source),str):
            inp['file_path']=args[source]
            break
    if bare == 'run_workflow':
        if isinstance(args.get('ScriptPath'),str) and inp.get('file_path') != args['ScriptPath']:
            inp['path']=args['ScriptPath']
        if 'command' not in inp:
            if isinstance(args.get('Script'),str):inp['command']=args['Script']
            elif isinstance(args.get('ScriptPath'),str):inp['command']=args['ScriptPath']
    if 'CommandLine' in args:inp['command']=args['CommandLine']
    if 'cmd' in args:inp['command']=args['cmd']
    return dict(type='tool_use',id=ident,name=names[bare],input=inp)


def normalize(provider, raw, *, model):
    """Native Codex rollout / agy transcript -> typed messages and measured per-run usage.

    Codex token_count is the cumulative thread total (fresh threads only). Cached
    input is a subset there. agy PLANNER_RESPONSE input excludes its separately
    reported cache_read_tokens. These exact native fields are retained in source.
    """
    rows=[]; total=None; context=None; saw=False; native_model_seen=False
    with open(raw,encoding='utf-8') as f:
        for i,line in enumerate(f):
            try:e=json.loads(line)
            except ValueError as exc:raise EvidenceFault('unreadable native transcript JSON') from exc
            if not isinstance(e,dict):raise EvidenceFault('native transcript row is not an object')
            blocks=[]; usage=None
            stamp=e.get('timestamp') or e.get('created_at')
            if provider=='codex':
                raw_p=e.get('payload')
                if raw_p is not None and not isinstance(raw_p,dict):raise EvidenceFault('native Codex payload is malformed')
                p=raw_p or {}; typ=p.get('type')
                if e.get('type')=='turn_context':
                    if p.get('model') != model:raise EvidenceFault('native Codex model differs from routed model')
                    native_model_seen=True
                if e.get('type')=='response_item':
                    if typ in ('function_call','custom_tool_call'):
                        b=_tool(p.get('name'),p.get('arguments') if typ=='function_call' else p.get('input'),str(p.get('call_id') or i))
                        blocks.extend(b if isinstance(b,list) else [b])
                    elif typ in ('function_call_output','custom_tool_call_output'):
                        rows.append(dict(type='user',timestamp=stamp,message={'content':[{'type':'tool_result','tool_use_id':p.get('call_id'),'content':p.get('output'),'is_error':_codex_output_is_error(p.get('output'))}]}))
                    elif typ=='message':
                        if p.get('role')=='assistant':
                            content=p.get('content')
                            if content is not None and not isinstance(content,list):raise EvidenceFault('native Codex message content is malformed')
                            blocks.extend(content or [])
                    elif typ!='reasoning':
                        raise EvidenceFault('unsupported native Codex response item: '+str(typ))
                if e.get('type')=='event_msg' and typ=='token_count':
                    info=p.get('info')
                    if info is not None and not isinstance(info,dict):raise EvidenceFault('native Codex usage is malformed')
                    u=(info or {}).get('total_token_usage')
                    if u is not None:
                        if not isinstance(u,dict):raise EvidenceFault('native Codex usage is malformed')
                        inp=u.get('input_tokens'); cached=u.get('cached_input_tokens'); out=u.get('output_tokens')
                        if not all(_whole(x) for x in (inp,cached,out)) or cached>inp:raise EvidenceFault('native Codex usage is malformed')
                        total=_usage(inp-cached,cached,out)
                        last=(info or {}).get('last_token_usage')
                        if last is not None and not isinstance(last,dict):raise EvidenceFault('native Codex usage is malformed')
                        last=last or {}
                        context=last.get('input_tokens') if _whole(last.get('input_tokens')) else None
            elif provider=='gemini':
                if e.get('type')=='PLANNER_RESPONSE':
                    tcs=e.get('tool_calls')
                    if tcs is not None and not isinstance(tcs,list):raise EvidenceFault('native Gemini tool calls are malformed')
                    for j,t in enumerate(tcs or []):
                        if not isinstance(t,dict):raise EvidenceFault('native Gemini tool call is malformed')
                        b=_tool(t.get('name'),t.get('args'),str(e.get('step_index',i))+'-'+str(j))
                        blocks.extend(b if isinstance(b,list) else [b])
                    if e.get('status')=='DONE':
                        usage=_usage(e.get('input_tokens'),e.get('cache_read_tokens'),e.get('output_tokens'))
                        native_model=e.get('model')
                        if native_model != model:raise EvidenceFault('native Gemini model differs from routed model')
                        total={k:(total or {}).get(k,0)+v for k,v in usage.items()}; context=usage['input_tokens']+usage['cache_read_input_tokens']
                    if isinstance(e.get('content'),str):blocks.append({'type':'text','text':e['content']})
                elif e.get('type')=='GENERIC':
                    rows.append(dict(type='user',timestamp=stamp,message={'content':[{'type':'text','text':str(e.get('content') or ''),'native_event':e}]}))
            else:raise EvidenceFault('unsupported provider '+str(provider))
            if blocks:
                saw=True
                rows.append(dict(type='assistant',timestamp=stamp,message=dict(id='native-'+str(i),model=model,content=blocks)))
    if total is None:raise EvidenceFault('native transcript has no measured usage')
    if provider=='codex' and not native_model_seen:raise EvidenceFault('native Codex transcript has no measured model')
    # The cumulative usage is emitted once, never duplicated across content blocks.
    rows.append(dict(type='assistant',timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),
                     message=dict(id='native-usage',model=model,usage=total,content=[])))
    return rows,total,context


def _write(path,text):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(text,encoding='utf-8');os.replace(tmp,path)


def native_command(provider, model, effort, prompt_file, *, env, clone=None):
    """Return actual argv/env through the existing Dispatch sign-in door or agy discovery."""
    if provider=='codex':
        import codex_advice
        if codex_advice.gate('judge_provider')!=0:
            raise EvidenceFault('Codex is at its leave line (./acct can-use codex): no Codex judge starts')
        import dispatch_door
        D=dispatch_door.load()
        home,refuse,_=D.launch_home('linux',None)
        if refuse:raise EvidenceFault(refuse)
        child=D.child_env('linux',home)
        # Retain only the door's sign-in variables on the already scrubbed judge env.
        door_path=child.get('PATH')
        child={k:v for k,v in child.items() if k in ('CODEX_HOME','PATH') or k in env}
        child.update(env)
        if door_path:child['PATH']=door_path
        child['CODEX_HOME']=str(home)
        argv=[str(D.find_codex('linux')),'exec','--json','--ignore-user-config','--ignore-rules','--skip-git-repo-check',
              '--disable','plugins','--disable','hooks','--disable','memories','--disable','skill_search',
              '-c','web_search="disabled"','-c','project_doc_max_bytes=0','-c','mcp_servers={}',
              '-c','model_reasoning_effort='+json.dumps(effort),'-m',model,
              '--sandbox','workspace-write' if clone else 'read-only']
        if clone:argv+=['--add-dir',clone]
        # Lane one needs executable probes in its isolated room; its caller grants
        # workspace-write explicitly below, without granting another source tree.
        argv+=['-']
        return argv,child
    if provider=='gemini':
        from agy_transport import local_agy,agy_args,command_env
        exe=local_agy()
        if not exe:raise EvidenceFault('the routed machine has no agy executable')
        said='Read '+str(prompt_file)+' whole. It contains your complete independent judge instructions and packet. Follow those instructions.'
        return [exe,*agy_args(JT.titled(said,'Independent judge',env.get('RM_JUDGE_KIND') or 'sealed room evidence'),model)],command_env(env)
    raise EvidenceFault('unsupported provider '+str(provider))


def run(provider,model,effort,room,session_id,prompt,*,tools='',clone=None,runner=None,timeout=None,transcript=None,poll_s=None):
    """One cold native process. The existing outer watchdog owns the process group."""
    import time_budget
    env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','LANG','LC_ALL','TERM','USER','TZ','TMPDIR')}
    env.update(RM_JUDGE_ROOM=str(room),RM_JUDGE_KIND=os.environ.get('RM_JUDGE_KIND',''),
               AUGUR_JOB_NAME=JT.title('Independent judge',os.environ.get('RM_JUDGE_KIND') or 'sealed room evidence'))
    if not transcript:raise EvidenceFault('the external watcher names no transcript destination')
    dest=Path(transcript)
    artifact=dest.parent/(session_id+'.provider');artifact.mkdir(parents=True,exist_ok=True)
    request=Path(room)/'.judge_request.md';request.write_text(prompt,encoding='utf-8')
    argv,child_env=native_command(provider,model,effort,request,env=env,clone=clone)
    if provider=='codex' and any(t in tools.split(',') for t in ('Write','Edit','Bash')):
        argv[argv.index('--sandbox')+1]='workspace-write'
    native=artifact/'events.jsonl';err=artifact/'stderr.log';raw=None;actual=None
    started=time.monotonic();limit=timeout or time_budget.CALL_S
    poll_s=1.0 if poll_s is None else float(poll_s)
    source_fault=None
    pre_agy=set()
    if provider=='gemini':
        brain=Path(HT.agy_home({}))/'brain'
        if brain.is_dir():
            for p in brain.glob('*/.system_generated/logs/transcript*.jsonl'):
                pre_agy.add(os.path.realpath(p))
        pre_found,_=HT._find_agy({})
        if pre_found:pre_agy.add(os.path.realpath(pre_found))
    def capture():
        nonlocal raw,actual,source_fault
        try:
            if provider=='codex':
                for line in native.read_text(encoding='utf-8').splitlines():
                    e=json.loads(line)
                    if e.get('type')=='thread.started':actual=e.get('thread_id')
                if actual:raw,_=HT._find_codex({'CODEX_HOME':child_env['CODEX_HOME'],'CODEX_THREAD_ID':actual})
            else:
                cand,_=HT._find_agy({})
                raw=cand if cand and os.path.realpath(cand) not in pre_agy else None
            if raw:
                rows,u,context=normalize(provider,raw,model=model)
                _write(dest,''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
                return u,context
        except (OSError,ValueError,EvidenceFault) as exc:source_fault=str(exc)
        return None,None
    with native.open('w',encoding='utf-8') as out,err.open('w',encoding='utf-8') as errors:
        proc=(runner or subprocess.Popen)(argv,cwd=room,env=child_env,stdin=subprocess.PIPE,stdout=out,stderr=errors,text=True)
        proc.stdin.write(prompt if provider=='codex' else '');proc.stdin.close()
        while True:
            remaining=limit-(time.monotonic()-started)
            if remaining<=0:
                proc.kill();proc.wait();raise EvidenceFault('native judge exceeded its call timeout')
            try:proc.wait(timeout=min(poll_s,remaining));break
            except subprocess.TimeoutExpired:capture()
    if proc.returncode:raise EvidenceFault('native judge exited '+str(proc.returncode)+'; '+str(err))
    if provider=='gemini':
        from agy_transport import parse_reply
        actual,answer=parse_reply(subprocess.CompletedProcess(argv,proc.returncode,native.read_text(encoding='utf-8'),err.read_text(encoding='utf-8')),error_cls=EvidenceFault)
        raw=HT._agy_tx_path(HT.agy_home({}),actual)
        if not raw:raise EvidenceFault('native Gemini judge left no transcript')
        rows,u,context=normalize(provider,raw,model=model)
        _write(dest,''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    else:
        u,context=capture();answer=None
        for line in native.read_text().splitlines():
            e=json.loads(line)
            if e.get('type')=='item.completed' and (e.get('item') or {}).get('type')=='agent_message':answer=e['item'].get('text')
    if not actual or not isinstance(answer,str) or not answer or not raw or u is None:
        raise EvidenceFault(source_fault or 'native judge left no measured answer/transcript')
    original=Path(raw).read_bytes();saved=artifact/'native-transcript.jsonl';saved.write_bytes(original)
    return dict(type='result',session_id=actual,transport_session=session_id,provider=provider,model=model,
                result=answer,transcript=str(dest),native_transcript=str(saved),native_sha256=hashlib.sha256(original).hexdigest(),
                usage=u,context_tokens=context,modelUsage={model:dict(inputTokens=u['input_tokens'],cacheReadInputTokens=u['cache_read_input_tokens'],cacheCreationInputTokens=0,outputTokens=u['output_tokens'])})


def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('--provider',required=True,choices=('codex','gemini'))
    p.add_argument('--model',required=True);p.add_argument('--effort',required=True);p.add_argument('--session-id',required=True)
    p.add_argument('--room',required=True);p.add_argument('--tools',default='');p.add_argument('--add-dir');p.add_argument('--timeout',type=float);p.add_argument('--transcript',required=True);p.add_argument('--poll-s',type=float,required=True)
    a=p.parse_args(argv)
    try:result=run(a.provider,a.model,a.effort,a.room,a.session_id,sys.stdin.read(),tools=a.tools,clone=a.add_dir,timeout=a.timeout,transcript=a.transcript,poll_s=a.poll_s)
    except (OSError,ValueError,RuntimeError) as exc:
        print('judge provider could not look: '+str(exc),file=sys.stderr);return 2
    print(json.dumps(result,ensure_ascii=False));return 0

if __name__=='__main__':raise SystemExit(main())
