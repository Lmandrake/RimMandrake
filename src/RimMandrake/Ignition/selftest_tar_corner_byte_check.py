#!/usr/bin/env python3
"""Acceptance check for RIMMANDRAKE_TIME_IGNITION_TAR_CORNER_BYTE_RED_ON_STEVEDESKTOP.

Verifies three properties of `tar_mask/the_corner_byte_is_exact_and_cheap` in
`src/RimMandrake/Ignition/Source/SelfTest/TarMaskTests.cs` without modifying any repo file:
  1. real_code_passes: the real `tar_mask` suite passes on the current build.
  2. slower_bench_passes: with Stopwatch elapsed time scaled 10x (simulating a 10x slower CPU),
     `tar_mask/the_corner_byte_is_exact_and_cheap` still passes (no absolute wall-time limit).
  3. planted_scan_fails: with `RM_SmokePaint.TarCutVertexByte` reverted to the 129-byte linear
     scan, `tar_mask/the_corner_byte_is_exact_and_cheap` fails red.

Exit 0 when all three hold, 1 when any fails, 2 if dotnet or sources cannot be read.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
UTILS_DIR = REPO / "src" / "RimMandrake" / "Utils"
CASE_TABLES_DIR = HERE / "Source" / "SelfTest" / "CaseTables"
DEFS_DIR = HERE / "Defs"
CASE_NAME = "tar_mask/the_corner_byte_is_exact_and_cheap"

# Hang guard for one dotnet build+run of tar_mask (~10-20 s measured).
RUN_TIMEOUT_S = 300

SCALED_STOPWATCH_CS = """
    internal sealed class ScaledStopwatch
    {
        private readonly System.Diagnostics.Stopwatch _inner;
        private const double Scale = 10.0;
        private ScaledStopwatch(System.Diagnostics.Stopwatch inner) { _inner = inner; }
        public static long Frequency => System.Diagnostics.Stopwatch.Frequency;
        public static ScaledStopwatch StartNew() => new ScaledStopwatch(System.Diagnostics.Stopwatch.StartNew());
        public void Stop() => _inner.Stop();
        public void Restart() => _inner.Restart();
        public void Reset() => _inner.Reset();
        public void Start() => _inner.Start();
        public TimeSpan Elapsed => TimeSpan.FromTicks((long)Math.Round(_inner.Elapsed.TotalMilliseconds * Scale * TimeSpan.TicksPerMillisecond));
        public long ElapsedTicks => (long)Math.Round(_inner.ElapsedTicks * Scale);
        public long ElapsedMilliseconds => (long)Math.Round(_inner.Elapsed.TotalMilliseconds * Scale);
    }
"""

LINEAR_SCAN_METHOD = """        public static byte TarCutVertexByte(double share)
        {
            int best = TarCutClosedByte;
            if (!(share > 0)) return (byte)best;
            double bestGap = Math.Abs(TarCutByteShare(best) - share);
            for (int b = TarCutClosedByte + 1; b <= 255; b++)
            {
                double g = Math.Abs(TarCutByteShare(b) - share);
                if (g < bestGap) { bestGap = g; best = b; }
            }
            return (byte)best;
        }"""


def _wsl_to_win(path: Path) -> str:
    p = str(path.resolve())
    if p.startswith("/mnt/") and len(p) > 6 and p[6] == "/":
        tail = p[7:].replace('/', '\\')
        return f"{p[5].upper()}:\\{tail}"
    return p


def _find_dotnet() -> str | None:
    # Keep this entry point runnable on Python 3.11, where selftest_ignition
    # cannot be imported because its WSL path conversion uses Python 3.12 syntax.
    for candidate in (
        shutil.which("dotnet"),
        "/opt/homebrew/bin/dotnet",
        "/usr/local/bin/dotnet",
        "/mnt/c/Users/Mandrake/.dotnet/dotnet.exe",
        "/mnt/c/Program Files/dotnet/dotnet.exe",
    ):
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def _stage_parent(dotnet: str) -> Path | None:
    if not dotnet.endswith(".exe"):
        return None
    if str(UTILS_DIR) not in sys.path:
        sys.path.insert(0, str(UTILS_DIR))
    from rmpaths import rm_str  # noqa: E402
    parent = Path(os.environ.get("WINBUILD_ROOT", rm_str("build")))
    parent.mkdir(parents=True, exist_ok=True)
    return parent


def _replace_method_block(source: str, signature: str, replacement: str) -> str:
    idx = source.find(signature)
    if idx < 0:
        raise ValueError(f"signature not found: {signature}")
    line_start = source.rfind("\n", 0, idx) + 1
    brace_open = source.find("{", idx)
    if brace_open < 0:
        raise ValueError(f"opening brace not found for: {signature}")
    depth = 0
    end = -1
    for i in range(brace_open, len(source)):
        ch = source[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end < 0:
        raise ValueError(f"closing brace not found for: {signature}")
    return source[:line_start] + replacement + source[end:]


def _inject_scaled_stopwatch(tar_mask_cs: str) -> str:
    out, n1 = re.subn(r"\bSystem\.Diagnostics\.Stopwatch\b", "ScaledStopwatch", tar_mask_cs)
    out, n2 = re.subn(r"(?<![.\w])Stopwatch(?=\s*\.(?:StartNew|Frequency)\b|\s*\()", "ScaledStopwatch", out)
    if n1 + n2 == 0:
        raise ValueError("no Stopwatch usage found in TarMaskTests.cs")
    last_brace = out.rfind("}")
    if last_brace < 0:
        raise ValueError("namespace closing brace not found in TarMaskTests.cs")
    return out[:last_brace] + SCALED_STOPWATCH_CS + out[last_brace:]


def _run_staged_tar_mask(
    dotnet: str,
    stage_dir: Path | None,
    *,
    mutate_tar_mask=None,
    mutate_smoke_paint=None,
) -> tuple[int, str]:
    with tempfile.TemporaryDirectory(prefix="ignition-tar-corner-", dir=stage_dir) as tmp:
        root = Path(tmp)
        kernel_dir = root / "Kernel"
        selftest_dir = root / "SelfTest"
        cases_dir = selftest_dir / "CaseTables"
        defs_dir = root / "Defs"
        kernel_dir.mkdir(parents=True, exist_ok=True)
        cases_dir.mkdir(parents=True, exist_ok=True)

        for src in (HERE / "Source" / "Kernel").glob("*.cs"):
            shutil.copyfile(src, kernel_dir / src.name)
        for src in (HERE / "Source" / "SelfTest").iterdir():
            if src.is_file():
                shutil.copyfile(src, selftest_dir / src.name)
        for src in CASE_TABLES_DIR.glob("*.json"):
            shutil.copyfile(src, cases_dir / src.name)
        shutil.copytree(DEFS_DIR, defs_dir)

        if mutate_tar_mask is not None:
            p = selftest_dir / "TarMaskTests.cs"
            p.write_text(mutate_tar_mask(p.read_text(encoding="utf-8")), encoding="utf-8")
        if mutate_smoke_paint is not None:
            p = kernel_dir / "RM_SmokePaint.cs"
            p.write_text(mutate_smoke_paint(p.read_text(encoding="utf-8")), encoding="utf-8")

        csproj = selftest_dir / "RimMandrakeIgnition.SelfTest.csproj"
        if stage_dir is not None:
            cmd = [
                dotnet, "run", "--project", _wsl_to_win(csproj), "-c", "Release", "--",
                "--cases", _wsl_to_win(cases_dir), "--defs", _wsl_to_win(defs_dir), "--only", "tar_mask",
            ]
        else:
            cmd = [
                dotnet, "run", "--project", str(csproj), "-c", "Release", "--",
                "--cases", str(cases_dir), "--defs", str(defs_dir), "--only", "tar_mask",
            ]
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")) if "winbuild" not in sys.modules else None
        import winbuild  # noqa: E402   # a lost WSL launch of an exe is retried there
        proc = winbuild.run_interop_captured(cmd, cwd=str(REPO), capture_output=True, text=True, timeout=RUN_TIMEOUT_S)
        output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return proc.returncode, output


def _tar_corner_lines(output: str) -> str:
    kept = [
        line.strip() for line in output.splitlines()
        if "tar corner byte:" in line or CASE_NAME in line or line.startswith("IGNITION_KERNELS")
    ]
    return " | ".join(kept) if kept else (output.splitlines()[-1] if output else "(no output)")


def main() -> int:
    dotnet = _find_dotnet()
    if dotnet is None:
        print("UNMEASURED: dotnet SDK not found on this machine")
        return 2

    stage_dir = _stage_parent(dotnet)
    failures: list[str] = []

    # 1. Real code passes.
    rc1, out1 = _run_staged_tar_mask(dotnet, stage_dir)
    if rc1 == 0:
        print(f"PASS [real_code_passes]: {_tar_corner_lines(out1)}")
    else:
        print(f"FAIL [real_code_passes] (rc={rc1}): {_tar_corner_lines(out1)}")
        failures.append("real_code_passes")

    # 2. 10x slower CPU simulation still passes (proves no absolute wall-time limit).
    try:
        rc2, out2 = _run_staged_tar_mask(dotnet, stage_dir, mutate_tar_mask=_inject_scaled_stopwatch)
    except ValueError as exc:
        print(f"FAIL [slower_bench_passes]: {exc}")
        failures.append("slower_bench_passes")
    else:
        if rc2 == 0:
            print(f"PASS [slower_bench_passes]: {_tar_corner_lines(out2)}")
        else:
            print(f"FAIL [slower_bench_passes] (rc={rc2}): {_tar_corner_lines(out2)}")
            failures.append("slower_bench_passes")

    # 3. Planted 129-byte linear scan fails tar_mask/the_corner_byte_is_exact_and_cheap.
    try:
        rc3, out3 = _run_staged_tar_mask(
            dotnet,
            stage_dir,
            mutate_smoke_paint=lambda s: _replace_method_block(
                s, "public static byte TarCutVertexByte(double share)", LINEAR_SCAN_METHOD
            ),
        )
    except ValueError as exc:
        print(f"UNMEASURED [planted_scan_fails]: {exc}")
        return 2
    else:
        failed_case = f"FAIL [{CASE_NAME}]" in out3
        if rc3 != 0 and failed_case:
            print(f"PASS [planted_scan_fails]: {_tar_corner_lines(out3)}")
        else:
            print(f"FAIL [planted_scan_fails] (rc={rc3}, case_failed={failed_case}): {_tar_corner_lines(out3)}")
            failures.append("planted_scan_fails")

    if failures:
        print(f"TAR_CORNER_BYTE_CHECK: FAIL ({', '.join(failures)})")
        return 1
    print("TAR_CORNER_BYTE_CHECK: PASS (3/3 checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
