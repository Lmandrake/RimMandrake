#!/usr/bin/env python3
"""Offline selftest for RimMandrake: Ignition (`T_KERNEL_AND_CENSUS` in test_table.json).

Runs all offline proofs without RimWorld/Verse:
  1. Case table freshness against kept Python simulator (`generate_case_tables.py --check`)
  2. Kept Python simulator unit suite (`design/specs/2026-12-01-ignition-engine-proof/sim`)
  3. Pure C# kernel test harness (`Source/SelfTest/RimMandrakeIgnition.SelfTest.csproj` on net8.0)
  4. First functional script offline checks (`validation.py` STATIC + `--mock`)
  5. Three-tier naming lint check on `src/RimMandrake/Ignition` (`naming_lint.py`)
  6. Runtime surface: every promised name in the game-side source and defs (`selftest_ignition_surface.py`), generated
     field and fixture files current (`make_surface_fields.py --check`, `make_fixture_defs.py --check`)

Usage:
  python3 src/RimMandrake/Ignition/selftest_ignition.py
  python3 src/RimMandrake/Ignition/selftest_ignition.py --only wind
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SIM_DIR = REPO / "design" / "specs" / "2026-12-01-ignition-engine-proof" / "sim"
SELFTEST_CSPROJ = HERE / "Source" / "SelfTest" / "RimMandrakeIgnition.SelfTest.csproj"
CASE_TABLES_DIR = HERE / "Source" / "SelfTest" / "CaseTables"
UTILS_DIR = REPO / "src" / "RimMandrake" / "Utils"


def find_dotnet() -> str | None:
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


def run_step(label: str, cmd: list[str], cwd: Path | None = None) -> tuple[bool, str]:
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True)
    combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    ok = proc.returncode == 0
    last_line = combined.splitlines()[-1] if combined else "(no output)"
    if ok:
        print(f"PASS [{label}]: {last_line}")
    else:
        print(f"FAIL [{label}] (rc={proc.returncode}):")
        print(combined)
    return ok, combined


def check_naming_lint() -> bool:
    if str(UTILS_DIR) not in sys.path:
        sys.path.insert(0, str(UTILS_DIR))
    import naming_lint  # noqa: E402

    tiers, sanctioned = naming_lint.load_map()
    tier = naming_lint.resolve_tier(HERE, tiers)
    violations = naming_lint.lint_mod(HERE, tier, sanctioned)
    if violations:
        print(f"FAIL [naming_lint]: {len(violations)} violation(s) on {HERE.relative_to(REPO)} [{tier}]")
        for kind, msg in violations:
            print(f"  {kind:10s} {msg}")
        return False
    print(f"PASS [naming_lint]: 0 violations on {HERE.relative_to(REPO)} [{tier}]")
    return True


def _wsl_to_win(path: Path) -> str:
    p = str(path.resolve())
    if p.startswith("/mnt/") and len(p) > 6 and p[6] == "/":
        return f"{p[5].upper()}:\\{p[7:].replace('/', '\\')}"
    return p


def _run_csharp_harness(dotnet: str, only: str | None) -> tuple[bool, str]:
    extra = ["--cases", str(CASE_TABLES_DIR)]
    if only:
        extra += ["--only", only]

    if dotnet.endswith(".exe"):
        # WSL/Archmagi Windows-native dotnet.exe: stage into WINBUILD_ROOT/IgnitionSelfTest
        if str(UTILS_DIR) not in sys.path:
            sys.path.insert(0, str(UTILS_DIR))
        from rmpaths import rm_str  # noqa: E402
        stage = Path(os.environ.get("WINBUILD_ROOT", rm_str("build"))) / "IgnitionSelfTest"
        for d in ("bin", "obj"):
            shutil.rmtree(stage / "SelfTest" / d, ignore_errors=True)
        (stage / "Kernel").mkdir(parents=True, exist_ok=True)
        (stage / "SelfTest" / "CaseTables").mkdir(parents=True, exist_ok=True)
        for src in (HERE / "Source" / "Kernel").glob("*.cs"):
            shutil.copy(src, stage / "Kernel" / src.name)
        for src in (HERE / "Source" / "SelfTest").glob("*"):
            if src.is_file():
                shutil.copy(src, stage / "SelfTest" / src.name)
        for src in CASE_TABLES_DIR.glob("*.json"):
            shutil.copy(src, stage / "SelfTest" / "CaseTables" / src.name)
        csproj = _wsl_to_win(stage / "SelfTest" / "RimMandrakeIgnition.SelfTest.csproj")
        cases_arg = _wsl_to_win(stage / "SelfTest" / "CaseTables")
        cmd = [dotnet, "run", "--project", csproj, "-c", "Release", "--", "--cases", cases_arg]
        if only:
            cmd += ["--only", only]
        return run_step(f"csharp_kernels:{only}" if only else "csharp_kernels", cmd, cwd=REPO)

    for d in ("bin", "obj"):
        shutil.rmtree(HERE / "Source" / "SelfTest" / d, ignore_errors=True)
    cmd = [
        dotnet,
        "run",
        "--project",
        str(SELFTEST_CSPROJ),
        "-c",
        "Release",
        "--",
    ] + extra
    return run_step(f"csharp_kernels:{only}" if only else "csharp_kernels", cmd, cwd=REPO)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", help="run only a single C# kernel suite (wind|fire_edge|embers|plumes|rooms|contracts|settings)")
    args = ap.parse_args(argv)

    dotnet = find_dotnet()
    if dotnet is None:
        print("UNMEASURED: dotnet SDK not found on this machine; cannot run pure-C# kernel harness")
        return 1

    if args.only:
        ok, _ = _run_csharp_harness(dotnet, args.only)
        return 0 if ok else 1

    results: list[tuple[str, bool]] = []

    ok, _ = run_step(
        "case_tables",
        [sys.executable, str(HERE / "generate_case_tables.py"), "--check"],
        cwd=REPO,
    )
    results.append(("case_tables", ok))

    ok, _ = run_step(
        "python_sim",
        [sys.executable, "-m", "unittest", "discover", "-s", str(SIM_DIR), "-q"],
        cwd=REPO,
    )
    results.append(("python_sim", ok))

    ok, _ = _run_csharp_harness(dotnet, None)
    results.append(("csharp_kernels", ok))

    ok_static, _ = run_step(
        "validation_static",
        [sys.executable, str(HERE / "validation.py")],
        cwd=REPO,
    )
    ok_mock, _ = run_step(
        "validation_mock",
        [sys.executable, str(HERE / "validation.py"), "--mock"],
        cwd=REPO,
    )
    results.append(("validation_script", ok_static and ok_mock))

    ok_lint = check_naming_lint()
    results.append(("naming_lint", ok_lint))

    # 6. the game-side build keeps the runtime surface: every promised name present, generated files current
    ok_s, _ = run_step("surface", [sys.executable, str(HERE / "selftest_ignition_surface.py")], cwd=REPO)
    ok_f, _ = run_step("surface_fields_current", [sys.executable, str(HERE / "make_surface_fields.py"), "--check"], cwd=REPO)
    ok_x, _ = run_step("fixture_defs_current", [sys.executable, str(HERE / "make_fixture_defs.py"), "--check"], cwd=REPO)
    results.append(("surface", ok_s and ok_f and ok_x))

    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    verdict = "PASS" if passed == total else "FAIL"
    print(f"IGNITION_SELFTEST: {verdict} ({passed}/{total} checks passed)")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
