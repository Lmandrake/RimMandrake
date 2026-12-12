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
        dotnet = str(Path.home()/'.dotnet/dotnet')
        env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1', DOTNET_CLI_TELEMETRY_OPTOUT='1')
        check = [dotnet, 'run', '--project', str(root/'check.csproj'), '--verbosity', 'quiet', '--']
        fixture = root/'fixture'
        fixture.mkdir()
        project = fixture/'fixture.csproj'
        project.write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
                           '<TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>')
        (fixture/'Fixture.cs').write_text("""
namespace Verse { public class Thing { public void Destroy() {} } }
namespace RimMandrake.LeaningScrub {
    public static class DestroyObservation { public static void Read(Verse.Thing t) => t.Destroy(); }
}
""")
        subprocess.run([dotnet, 'build', str(project), '--verbosity', 'quiet'], env=env, check=True)
        planted = subprocess.run(check + [str(fixture/'bin/Debug/net10.0/fixture.dll')],
                                 env=env, capture_output=True, text=True)
        if planted.returncode != 1 or 'FORBIDDEN RimMandrake.LeaningScrub.DestroyObservation.Read -> Verse.Thing.Destroy' not in planted.stdout:
            raise AssertionError(f'compiled checker accepted planted Thing.Destroy call: {planted.stdout}{planted.stderr}')
        return subprocess.run(check + [str(HERE/'Assemblies/RimMandrake.LeaningScrub.dll')], env=env).returncode



if __name__=='__main__':raise SystemExit(main())
