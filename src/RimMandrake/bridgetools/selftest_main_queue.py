#!/usr/bin/env python3
"""Offline checks for the companion's one door to the main thread (JawaBenchMainQueue.cs). No game or bridge.

Danger guarded (bridge review 2026-12-13, family-invokeasync-omits-cancellation-token, MEASURED_NO_GAME.md): a
main-thread body queued without the tool's cancellation token still runs after the client gave up, so a retry after
a stall runs both bodies. The C# harness (MainQueueSelfTest/Program.cs) runs the production wrapper on a copy of the
server's queue; the source check holds every tool to the wrapper. RM_MAIN_QUEUE_SOURCE can point at a planted copy.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src/RimMandrake/Utils"))
import winbuild  # noqa: E402

SOURCE = Path(os.environ.get("RM_MAIN_QUEUE_SOURCE", ROOT))
BRIDGE = SOURCE / "src/RimMandrake/bridgetools/JawaBench.BridgeTools"
WRAPPER = "JawaBenchMainQueue.cs"
# Files left on the direct call, each with the reason. Remove a row when its reason ends.
LEFT = {
    "JawaBenchMapCompTiming.cs": "the LeaningScrub run owns this file (mapcomp-cleanup-via-main-thread)",
}
UNITS = ("old_shape_runs_after_giveup", "body_whose_client_gave_up_does_not_run", "retry_after_stall_runs_one_body",
         "token_blind_queue_still_drops_the_body", "already_cancelled_is_not_queued", "live_call_returns_the_body_value",
         "body_exception_reaches_the_tool", "action_body_whose_client_gave_up_does_not_run",
         "cleanup_runs_after_the_client_gave_up")


def code_only(text):
    """Comments and string contents blanked, offsets kept."""
    out, i, n = list(text), 0, len(text)

    def blank(a, b):
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "
    while i < n:
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            blank(i, j)
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blank(i, j)
            i = j
        elif text[i] == '"':
            verbatim = i > 0 and text[i - 1] == "@" or text[i - 2:i] in ("@$", "$@")
            j = i + 1
            while j < n:
                if verbatim and text.startswith('""', j):
                    j += 2
                    continue
                if not verbatim and text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    break
                j += 1
            blank(i + 1, j)
            i = j + 1
        elif text[i] == "'" and text.find("'", i + 1) - i <= 8:
            j = text.find("'", i + 1 if text[i + 1] != "\\" else i + 3)
            blank(i + 1, j)
            i = j + 1
        else:
            i += 1
    return "".join(out)


def in_finally(code, pos):
    """True when pos lies inside a finally block."""
    depth, i = 0, pos
    while i > 0:
        i -= 1
        if code[i] == "}":
            depth += 1
        elif code[i] == "{":
            if depth == 0:
                if re.search(r"\bfinally\s*$", code[:i]):
                    return True
            else:
                depth -= 1
    return False


def source_findings(bridge):
    bad = []
    for path in sorted(bridge.glob("*.cs")):
        if path.name == WRAPPER:
            continue
        code = code_only(path.read_text(encoding="utf-8-sig"))
        for m in re.finditer(r"\.\s*MainThread\b(?!\s*\.\s*IsMainThread\b)", code):
            if path.name not in LEFT:
                bad.append(f"{path.name}:{code.count(chr(10), 0, m.start()) + 1} accesses the main-thread queue outside ctx.OnMain")
        for m in re.finditer(r"\bOnMainEvenIfCancelled\b", code):
            if not in_finally(code, m.start()):
                bad.append(f"{path.name}:{code.count(chr(10), 0, m.start()) + 1} uses OnMainEvenIfCancelled outside a finally")
    return bad


def units(bridge):
    dotnet = shutil.which("dotnet")
    windows = not dotnet and shutil.which("wslpath")
    if windows:
        dotnet = winbuild.dotnet_exe()
    if not dotnet:
        raise RuntimeError("no .NET SDK could be located")

    def native(path):
        return subprocess.check_output(["wslpath", "-w", str(path)], text=True).strip() if windows else str(path)

    tmp_root = ROOT / ".git"
    if windows:      # a Windows SDK reading a \\wsl$ tree is slow (selftest_deviation_record.py): build on agent storage
        tmp_root = Path(subprocess.check_output(
            [sys.executable, str(Path.home() / "dev/Lodestar/bin/lib/agent_storage.py"), "rimmandrake"],
            text=True).strip()) / "scratch"
        tmp_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mainqueue-", dir=tmp_root) as tmp:
        d = Path(tmp)
        shutil.copy2(HERE / "MainQueueSelfTest/Program.cs", d)
        shutil.copy2(bridge / WRAPPER, d)
        (d / "Test.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net8.0</TargetFramework>'
            '<OutputType>Exe</OutputType><ImplicitUsings>disable</ImplicitUsings></PropertyGroup></Project>')
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1")
        # Timeouts guard a hung dotnet.exe (a WSL interop launch that never returns); a cold build measured under 30 s.
        build = winbuild.run_interop_captured([dotnet, "build", native(d / "Test.csproj"), "--disable-build-servers", "-v:q"],
                                              cwd=d, env=env, capture_output=True, text=True, timeout=300)
        if build.returncode:
            raise RuntimeError(build.stdout + build.stderr)
        run = winbuild.run_interop_captured([dotnet, native(d / "bin/Debug/net8.0/Test.dll")],
                                            cwd=d, env=env, capture_output=True, text=True, timeout=120)
    return dict(line[2:].split(" ", 1) for line in run.stdout.splitlines() if line.startswith("U "))


def main():
    failed = 0
    bad = source_findings(BRIDGE)
    for line in bad:
        print("FAIL source:", line)
    failed += bool(bad)
    if not bad:
        print(f"PASS source: every main-thread body goes through {WRAPPER} (left: {', '.join(LEFT) or 'none'})")
    with tempfile.TemporaryDirectory(prefix="mainqueue-alias-") as tmp:
        planted = Path(tmp)
        (planted / "Alias.cs").write_text(
            "var queue = ctx.MainThread; queue.InvokeAsync(() => Mutate());", encoding="utf-8")
        if not source_findings(planted):
            print("FAIL source: the aliased queue call plant passed")
            return 1
    try:
        got = units(BRIDGE)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"COULD NOT LOOK at the main-thread wrapper: {exc} - UNMEASURED, not a pass or a fail")
        return 1
    for name in UNITS:
        result = got.get(name)
        failed += result != "ok"
        print(f"{'PASS' if result == 'ok' else 'FAIL'} {name}: {result or 'the harness did not run the check'}")
    print(f"main queue: {len(UNITS) + 1 - failed} checks passed of {len(UNITS) + 1}")
    return int(failed > 0)


if __name__ == "__main__":
    sys.exit(main())
