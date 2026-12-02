#!/usr/bin/env python3
"""Selftest for lint_webwork_defs.py: clean mod lint, non-artefact baseline, and real --plant-check catches.

Verifies:
  1 lint_webwork_defs.py --quiet passes on the real Webwork mod (0 ERROR).
  2 plant_check() filters the temp-dir `../../_Shared/... which does not exist` csproj artefact so an unmutated
    temp copy of Webwork produces 0 real errors (prevents false CAUGHT verdicts on broken rules).
  3 lint_webwork_defs.py --plant-check exits 0, catches every entry in PLANTS with a real error (never
    `../../_Shared/... which does not exist` and never `PLANT TARGET NOT FOUND`).

    python3 src/RimMandrake/Utils/selftest_lint_webwork_defs.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LINT = os.path.join(HERE, "lint_webwork_defs.py")
sys.path.insert(0, HERE)
import lint_webwork_defs as L  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else f"  [{detail}]"))
    if not cond:
        FAILS.append(name)


def check_plant_hits():
    shared = "ERROR compile-listed: csproj lists ../../_Shared/SettingsKit.cs which does not exist"
    local = "ERROR compile-listed: csproj lists Kernel/Missing.cs which does not exist"
    check("only missing shared includes are ignored", L._plant_hits(shared + "\n" + local) == [local])
    crashed = local + "\nTraceback (most recent call last):\nValueError: invalid lint input"
    check("a crashed lint cannot catch a plant", L._plant_hits(crashed) == [])


def main() -> int:
    r_real = subprocess.run([sys.executable, LINT, "--quiet"], capture_output=True, text=True, timeout=120)
    check("1 real Webwork mod passes lint --quiet", r_real.returncode == 0,
          (r_real.stdout + r_real.stderr).strip())

    # 2. Helper filters the temp-dir ../../_Shared csproj artefact on an unmutated copy
    has_filter = hasattr(L, "_plant_hits")
    check("2a lint_webwork_defs exposes _plant_hits artefact filter", has_filter)
    if has_filter:
        check_plant_hits()
        with tempfile.TemporaryDirectory() as td:
            dst = os.path.join(td, "Webwork")
            shutil.copytree(L.DEFAULT_MOD, dst,
                            ignore=shutil.ignore_patterns("__pycache__", "Assemblies", "bin", "obj",
                                                          "Textures", "art", "Languages", "SelfTest"))
            r_clean = subprocess.run([sys.executable, LINT, "--quiet", "--mod-dir", dst],
                                     capture_output=True, text=True, timeout=120)
            hits = L._plant_hits(r_clean.stdout + r_clean.stderr)
            check("2b unmutated temp copy has 0 non-artefact errors", hits == [], str(hits[:3]))

    # 3. --plant-check exits 0 and catches every planted defect on its real error
    r_pc = subprocess.run([sys.executable, LINT, "--plant-check"], capture_output=True, text=True, timeout=600)
    out = r_pc.stdout + r_pc.stderr
    caught_lines = [l for l in out.splitlines() if l.startswith("CAUGHT")]
    artefact_catches = [l for l in caught_lines if "csproj lists" in l and "does not exist" in l]
    not_found = [l for l in out.splitlines() if "PLANT TARGET NOT FOUND" in l]
    check("3a --plant-check exits 0", r_pc.returncode == 0, f"rc={r_pc.returncode}")
    check("3b no PLANT TARGET NOT FOUND", not not_found, str(not_found))
    check("3c no plant caught via temp-dir _Shared csproj artefact", not artefact_catches,
          str(artefact_catches[:3]))
    check("3d all PLANTS caught", len(caught_lines) == len(L.PLANTS) and len(L.PLANTS) >= 14,
          f"caught={len(caught_lines)} plants={len(L.PLANTS)}")

    print(f"RESULT: {'PASS' if not FAILS else 'FAIL'} ({len(FAILS)} failure(s))")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
