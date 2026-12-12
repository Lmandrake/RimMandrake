"""Reject known mutating native calls in actual compiled observation callbacks.

This catches direct random draws and the measured Plant.YieldNow side effect;
it does not certify all transitive engine getters. Native traces remain live.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import sys
from xml.sax.saxutils import escape

HERE=Path(__file__).resolve().parent


def main(build=True):
    if build:
        subprocess.run([sys.executable,str(HERE.parent/'Utils/winbuild.py'),str(HERE/'Source/RM_LeaningScrub.csproj')],cwd=HERE.parents[2],check=True)
    with tempfile.TemporaryDirectory(prefix='scrub-observation-readonly-') as directory:
        root=Path(directory)
        root.joinpath('check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup><Compile Include="'+escape(str(HERE/'Source/ObservationCheck/Program.cs'))+'" /></ItemGroup></Project>')
        return subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(root/'check.csproj'),'--verbosity','quiet','--',str(HERE/'Assemblies/RimMandrake.LeaningScrub.dll')],
            env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')).returncode


if __name__=='__main__':raise SystemExit(main())
