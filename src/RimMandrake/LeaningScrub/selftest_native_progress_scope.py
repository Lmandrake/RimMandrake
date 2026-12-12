"""Run the shipped native-progress decision seam, without a Unity player."""
import os
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent

def main():
    project=HERE/'Source/SelfTest/ProgressCheck/ProgressCheck.csproj'
    if not project.is_file():raise AssertionError('shipped native progress check project is absent')
    env=dict(os.environ,DOTNET_ROLL_FORWARD='Major',DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')
    return subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(project),'--verbosity','quiet'],env=env).returncode

if __name__=='__main__':raise SystemExit(main())
