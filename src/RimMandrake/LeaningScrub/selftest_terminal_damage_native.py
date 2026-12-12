"""Run the shipped pure damage scope and inspect native callback IL; no Find/Unity execution."""
import os
from pathlib import Path
import subprocess
import tempfile
import sys
from xml.sax.saxutils import escape
HERE=Path(__file__).resolve().parent

def method(source,signature):
    at=source.index(signature);left=source.index('{',at);depth=1;end=left+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[at:end]

def main():
    subprocess.run([sys.executable,str(HERE.parent/'Utils/winbuild.py'),str(HERE/'Source/RM_LeaningScrub.csproj')],cwd=HERE.parents[2],check=True)
    with tempfile.TemporaryDirectory(prefix='terminal-damage-decision-') as directory:
        p=Path(directory)
        source=(HERE/'Source/RM_StallFormsObservation.cs').read_text()
        callbacks=(HERE/'Source/SelfTest/TerminalDamageCheck/Edge.cs').read_text()
        for name in ('DamageBefore','DamageAfter'):
            callbacks=callbacks.replace('// INSERT_'+name,method(source,'public static void '+name+'('))
        (p/'NativeCallbacks.cs').write_text(callbacks)
        sources=[p/'NativeCallbacks.cs',HERE/'Source/SelfTest/TerminalDamageCheck/Program.cs',HERE/'Source/Kernel/RM_DamageObservationKernel.cs']
        items=''.join('<Compile Include="'+escape(str(source))+'"/>' for source in sources)
        (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup>'+items+'</ItemGroup></Project>')
        return subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet','--',str(HERE/'Assemblies/RimMandrake.LeaningScrub.dll')],env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1')).returncode
if __name__=='__main__':raise SystemExit(main())
