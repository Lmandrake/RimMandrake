"""Native work-giver calls are diagnostic mutations, never a pure read.

Only the production pure run-lock core executes; no native callback is invoked.
"""
import ast
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from xml.sax.saxutils import escape

HERE=Path(__file__).resolve().parent
CS=HERE/'JawaBench.BridgeTools'
PROBE=CS/'JawaBenchWorkGiverProbeTools.cs'
TOOL='jawa/workgiver_probe'


def tool_attribute():
    source=PROBE.read_text()
    return source[source.index('[Tool('):source.index('public static async Task<object> WorkGiverProbe')]


def tool_name():
    match=re.search(r'\[Tool\(\s*("(?:[^"\\]|\\.)*")',tool_attribute())
    assert match,'[Tool(...)] name literal absent'
    return ast.literal_eval(match.group(1))


def description():
    text=re.search(r'Description\s*=\s*(.*?),\s*ResultDescription',tool_attribute(),re.S).group(1)
    return ''.join(ast.literal_eval(m.group()) for m in re.finditer(r'"(?:[^"\\]|\\.)*"',text))


def metadata_faults(value):
    faults=[]
    if not value.startswith('MUTATING DIAGNOSTIC:'):faults.append('diagnostic classification absent')
    for phrase in ('allocate job IDs','scratch state','clears JobFailReason','Never starts a job'):
        if phrase not in value:faults.append('side-effect/no-start disclosure absent: '+phrase)
    if re.search(r'read[ -]only|pure quer',value,re.I):faults.append('false purity declaration')
    return faults


def t_truthful_diagnostic_metadata():
    published=tool_name();assert published==TOOL,'published tool name differs: '+published
    current=description();assert not metadata_faults(current),metadata_faults(current)
    # These mutants must remain distinguishable from a truthful description.
    for text in (current.replace('allocate job IDs','return results'),current.replace('scratch state','answers'),current.replace('clears JobFailReason','reads reasons'),current+' Read-only.',current.replace('MUTATING DIAGNOSTIC:','READ ONLY:')):
        assert metadata_faults(text),'accepted a missing or false side-effect contract'
    source=PROBE.read_text()
    assert "vanilla's own pure queries" not in source and 'READ-ONLY CONTRACT:' not in source,'source still promises native purity'
    return 7


def t_existing_classifiers_refuse_a_read():
    # The production client is imported without making a connection or a call.
    client_path=HERE.parent/'Utils/rimbridge_client.py'
    spec=importlib.util.spec_from_file_location('workgiver_contract_client',client_path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    klass=module.RimBridge;client=klass.__new__(klass)
    published=tool_name()
    assert not client.looks_read_only(published,{}),'client omitted diagnostic mutation tracking: '+published
    assert published==TOOL,'published tool name differs: '+published
    native='''using System;namespace JawaBench.BridgeTools{class Program{static int Main(){
string tool=TOOL_NAME,desc=DESCRIPTION;bool read=JawaBenchRunLockCore.DeclaredRead(desc);int bad=0;
if(read||JawaBenchRunLockCore.Passes(tool,read,null))bad++;
if(JawaBenchRunLockCore.Refuse(tool,read,null,"live-original",false,new JawaBenchRunLockCore.LockLog())==null)bad++;
if(JawaBenchRunLockCore.Refuse(tool,read,null,null,false,null)!=null)bad++;
if(JawaBenchRunLockCore.Refuse(tool,read,null,"live-original",true,null)!=null)bad++;
Console.WriteLine("classifier worst="+bad+"; limit=0; cases=4");return bad==0?0:1;}}}'''.replace('TOOL_NAME',json.dumps(published)).replace('DESCRIPTION',json.dumps(description()))
    with tempfile.TemporaryDirectory(prefix='workgiver-contract-') as temp:
        path=Path(temp);(path/'Program.cs').write_text(native)
        files=[path/'Program.cs',CS/'JawaBenchRunLockCore.cs']
        items=''.join('<Compile Include="'+escape(str(p))+'"/>' for p in files)
        (path/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup>'+items+'</ItemGroup></Project>')
        subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(path/'check.csproj'),'--verbosity','quiet'],check=True,env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
    return 6


def t_useful_diagnostic_without_starting_jobs():
    # Inspect the actual body, rather than invoking game callbacks offline.
    import tool_metadata
    source=tool_metadata.source_without_comments(str(PROBE))
    for text in ('sc.HasJobOnThing(p, t, false)','sc.JobOnThing(p, t, false)','"ResourceDeliverJobFor"','DescribeJob(','JobFailReason.Clear()'):
        assert text in source,'useful diagnostic silently removed: '+text
    for text in ('StartJob(', 'TryTakeOrderedJob', 'TakeOrderedJob(', 'JobQueue.Enqueue(', 'EnqueueFirst(', 'EnqueueLast('):
        assert text not in source,'diagnostic starts/queues native work: '+text
    # The ordinary checks must actually select this regression for its source.
    root=HERE.parents[2];test='src/RimMandrake/bridgetools/selftest_workgiver_probe_contract.py'
    registration=json.loads((root/'src/RimMandrake/Utils/boundary_pages.d/2026-12-12-workgiver-probe-contract.boundary.md.json').read_text())
    assert registration==dict(page='design/specs/2026-12-12-workgiver-probe-contract/boundary.md',tests=test),'boundary regression registration differs'
    pipeline=json.loads((root/'src/RimMandrake/Utils/pipeline_tests.d/tests/bridgetools.selftest_workgiver_probe_contract.py.json').read_text())
    assert pipeline['test']==test and str(PROBE.relative_to(root)) in pipeline['inputs'] and test in pipeline['inputs'],'pipeline does not select actual probe regression'
    return 13


def main():
    tests=(t_truthful_diagnostic_metadata,t_existing_classifiers_refuse_a_read,t_useful_diagnostic_without_starting_jobs);worst=cases=0
    for test in tests:
        try:cases+=test()
        except Exception as error:worst+=1;print(test.__name__+': '+str(error),flush=True)
    print('workgiver diagnostic contract worst=%d broken promises; limit=0; cases=%d'%(worst,cases),flush=True)
    return int(worst!=0)


if __name__=='__main__':raise SystemExit(main())
