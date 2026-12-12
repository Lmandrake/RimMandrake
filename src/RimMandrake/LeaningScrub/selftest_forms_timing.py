"""Compile the shipped Forms kernel and exact native leaf caller bodies offline."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
from xml.sax.saxutils import escape
HERE=Path(__file__).resolve().parent


def method(source,name):
    match=re.search(r'public (?:bool|void) '+name+r'\([^\n]*\)\s*\{',source);assert match,'actual native method missing: '+name
    left=source.index('{',match.start());end=left+1;depth=1
    while depth:depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[match.start():end]


def caller_links(forms,lash):
    # Leaf bodies execute in the harness below. These links establish that the
    # actual map loops respect their refusal before alert/reveal/count effects.
    assert re.search(r'bool accepted = RM_FormsKernel.TryRearTicks\([^;]+\) && rear.Rear\(ticks\);',forms),'native duration conversion not guarded'
    assert re.search(r'if \(accepted && !wasReared',forms),'native rearing refusal still alerts'
    assert re.search(r'if\s*\(tmpQuench\[i\]\.Burst\(map\)\)\s*(?:\{\s*)?burst\+\+',forms),'refused native bursts counted'
    for prefix in ('pr','lit'):
        assert re.search(r'if \(!RM_FormsKernel.TryNextScratch\(now, '+prefix+r'\.contactIntervalTicks, out int \w+\)\) (?:continue|break);\s*if \(Scratch\(',forms),'native contact damage precedes representability: '+prefix
    return 5


def main():
    forms=(HERE/'Source/RM_VenomvineForms.cs').read_text();lash=(HERE/'Source/RM_TwitcherLash.cs').read_text()
    edge=(HERE/'Source/SelfTest/FormsTimingCheck/Edge.cs').read_text()
    for name,source in (('Rear',forms),('Burst',forms),('TryStrike',lash),('SweepRearing',forms)):edge=edge.replace('// INSERT_'+name+'\n',method(source,name)+'\n')
    edge=edge.replace('// INSERT_RearingClock','\n'.join(re.search(r'private (?:const )?int '+name+r' = [^;]+;',forms).group() for name in ('lastRearMessageTick','RearMessageGap')))
    with tempfile.TemporaryDirectory(prefix='forms-timing-') as directory:
        path=Path(directory);(path/'NativeEdges.cs').write_text(edge)
        files=[path/'NativeEdges.cs',HERE/'Source/SelfTest/FormsTimingCheck/Program.cs',HERE/'Source/Kernel/RM_FormsKernel.cs',HERE/'Source/Kernel/RM_LeanKernel.cs']
        items=''.join('<Compile Include="'+escape(str(p))+'"/>' for p in files)
        (path/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup>'+items+'</ItemGroup></Project>')
        run=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(path/'check.csproj'),'--verbosity','quiet'],env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
    try:cases=caller_links(forms,lash);print('native timing links worst=0; limit=0; cases='+str(cases))
    except AssertionError as error:print('native timing links worst=1; limit=0; cases=5; first='+str(error));return 1
    return run.returncode


if __name__=='__main__':raise SystemExit(main())
