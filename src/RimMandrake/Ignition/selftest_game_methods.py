"""Compile selected adapter methods against small stand-ins for the game API."""
from pathlib import Path
import sys
import tempfile

from selftest_ignition import _run, _stage_root, _wsl_to_win, find_dotnet


def method(source, signature):
    start = source.index(signature)
    return source[start:source.index("\n        }", start) + len("\n        }")]


def run(body, *sources):
    dotnet = find_dotnet()
    if dotnet is None:
        raise SystemExit("UNMEASURED: dotnet SDK required for game adapter checks")
    stage = _stage_root() if dotnet.lower().endswith(".exe") else None
    if stage is not None:
        stage.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ignition-game-methods-", dir=stage) as tmp:
        folder = Path(tmp)
        (folder / "Probe.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>',
            encoding="utf-8",
        )
        (folder / "Program.cs").write_text(body, encoding="utf-8")
        for source in sources:
            source = Path(source)
            (folder / source.name).write_bytes(source.read_bytes())
        project = folder / "Probe.csproj"
        result = _run([dotnet, "run", "--project", _wsl_to_win(project) if stage else str(project)])
        print(result.stdout, end="")
        print(result.stderr, end="", file=sys.stderr)
        return result.returncode == 0
