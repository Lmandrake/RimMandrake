"""Compile/run shipped Walking decision with its exact draw observer, no game."""
import os
from pathlib import Path
import subprocess
import tempfile
import sys
from xml.sax.saxutils import escape

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Utils'))
from game_version import reference
INPUTS=Path('/mnt/d/ClaudeWork/build/rimworld-source/inputs')
CANDIDATES=[p for p in INPUTS.glob(reference()+'.*') if (p/'Assembly-CSharp.dll').is_file()]
assert len(CANDIDATES)==1,'declared game build-reference inputs absent or ambiguous'
HARMONY=Path('/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100/2009463077/1.7/Assemblies/0Harmony.dll')

def run():
    assert HARMONY.is_file(),'installed native Harmony assembly unread'
    subprocess.run([sys.executable, str(HERE.parent/'Utils/winbuild.py'),
                    str(HERE/'Source/RM_LeaningScrub.csproj')], cwd=HERE.parents[2], check=True)
    sources=[HERE/'Source/SelfTest/HomeObservationCheck.cs',HERE/'Source/RM_HomeWalkTap.cs',
             HERE/'Source/Kernel/RM_FormsKernel.cs',HERE/'Source/Kernel/RM_LeanKernel.cs']
    with tempfile.TemporaryDirectory(prefix='scrub-home-tap-') as tmp:
        p=Path(tmp)
        includes=''.join('<Compile Include="'+escape(str(f))+'" />' for f in sources)
        project='<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup>'+includes+'<Reference Include="0Harmony"><HintPath>'+escape(str(HARMONY))+'</HintPath></Reference></ItemGroup></Project>'
        (p/'check.csproj').write_text(project)
        result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet','--',str(HERE/'Assemblies/RimMandrake.LeaningScrub.dll'),str(CANDIDATES[0]/'Assembly-CSharp.dll')],
            env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
        assert result.returncode==0,'native Walking observation changed a decision, random draw or attribution'

if __name__=='__main__':run()
