"""Compile shipped Crown decisions and inspect actual native caller wiring, no game."""
import os
from pathlib import Path
import subprocess
import tempfile
import sys
from xml.sax.saxutils import escape
HERE=Path(__file__).resolve().parent

def run():
    kernel=HERE/'Source/Kernel/RM_CrownMobKernel.cs'
    if not kernel.is_file():
        print('Crown kernel worst=1 missing shipped decision; limit=0; cases=1',flush=True)
        return False
    subprocess.run([sys.executable,str(HERE.parent/'Utils/winbuild.py'),str(HERE/'Source/RM_LeaningScrub.csproj')],cwd=HERE.parents[2],check=True)
    sources=[kernel,HERE/'Source/SelfTest/CrownCheck/Program.cs',HERE/'Source/SelfTest/CrownCheck/CrownCaller.cs']
    with tempfile.TemporaryDirectory(prefix='scrub-crown-source-') as tmp:
        p=Path(tmp);includes=''.join('<Compile Include="'+escape(str(f))+'" />' for f in sources)
        p.joinpath('check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup>'+includes+'</ItemGroup></Project>')
        result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet','--',str(HERE/'Assemblies/RimMandrake.LeaningScrub.dll')],env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
        return result.returncode==0
if __name__=='__main__':raise SystemExit(not run())
