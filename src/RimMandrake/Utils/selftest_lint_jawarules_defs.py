#!/usr/bin/env python3
"""Selftest for lint_jawarules_defs.py: non-canonical --src-root in jr-guard, baseline & crash hygiene in plant_check.

    python3 src/RimMandrake/Utils/selftest_lint_jawarules_defs.py
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
LINT = os.path.join(HERE, "lint_jawarules_defs.py")
sys.path.insert(0, HERE)
import lint_jawarules_defs as L  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else f"  [{detail}]"))
    if not cond:
        FAILS.append(name)


def make_fixture_src(td, broken=False):
    src = os.path.join(td, "src")
    dst = os.path.join(src, "RimStarWars")
    os.makedirs(dst)
    shutil.copytree(
        os.path.join(L.SRC, "RimStarWars", "JawaRules"),
        os.path.join(dst, "JawaRules"),
        ignore=shutil.ignore_patterns("__pycache__", "Assemblies", "bin", "obj", "SelfTest"),
    )
    for other, sub in (("StarWarsRaces", "Defs"), ("Armoury", "Defs")):
        shutil.copytree(
            os.path.join(L.SRC, "RimStarWars", other, sub),
            os.path.join(dst, other, sub),
            dirs_exist_ok=True,
        )
    tex_dir = os.path.join(dst, "Armoury", "Textures", "SWApparel", "Robes", "jawa")
    os.makedirs(tex_dir, exist_ok=True)
    with open(os.path.join(tex_dir, "hood.png"), "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
    if broken:
        shutil.rmtree(os.path.join(dst, "Armoury", "Defs")); os.makedirs(os.path.join(dst, "Armoury", "Defs"))
    return src


def run_lint(args, cwd):
    return subprocess.run([sys.executable, LINT] + args, cwd=cwd, capture_output=True, text=True)


def main():
    # 1. Non-canonical --src-root ./src skips JawaRules itself in jr-guard, while still flagging unguarded external XML
    with tempfile.TemporaryDirectory() as td:
        src = make_fixture_src(td)
        r = run_lint(["--quiet", "--src-root", "./src"], cwd=td)
        out = r.stdout + r.stderr
        check("1a --src-root ./src exits 0 on clean fixture", r.returncode == 0, f"rc={r.returncode} {out.strip()}")
        check("1b --src-root ./src reports no false jr-guard on JawaRules itself",
              "ERROR jr-guard" not in out, out.strip())

        ext_xml = os.path.join(src, "RimStarWars", "Armoury", "Defs", "UnguardedJawaRulesRef.xml")
        with open(ext_xml, "w", encoding="utf-8") as fh:
            fh.write(
                "<Defs><ThingDef><defName>TestUnguarded</defName>"
                "<modExtensions><li Class=\"RimMandrake.StarWars.JawaRules.RSW_JawaGearRule\"/>"
                "</modExtensions></ThingDef></Defs>\n"
            )
        r_bad = run_lint(["--quiet", "--src-root", "./src"], cwd=td)
        out_bad = r_bad.stdout + r_bad.stderr
        guard_lines = [l for l in out_bad.splitlines() if l.startswith("ERROR jr-guard:")]
        check("1c --src-root ./src still catches unguarded external XML and skips JawaRules",
              r_bad.returncode == 1
              and any("UnguardedJawaRulesRef.xml" in l for l in guard_lines)
              and not any("RimStarWars/JawaRules/" in l for l in guard_lines),
              f"rc={r_bad.returncode} lines={guard_lines}")

    # 2. plant_check rejects Traceback crashes and fails when the unmutated baseline is broken
    has_helper = hasattr(L, "_plant_hits")
    check("2a lint_jawarules_defs exposes _plant_hits", has_helper)
    if has_helper:
        check("2b _plant_hits accepts rc=1 with ERROR and no Traceback",
              L._plant_hits(1, "ERROR jr-hood: bad\n", "") == ["ERROR jr-hood: bad"])
        check("2c _plant_hits rejects Traceback in stderr",
              L._plant_hits(1, "", "Traceback (most recent call last):\nRuntimeError: boom\n") == [])
        check("2d _plant_hits rejects ERROR accompanied by Traceback",
              L._plant_hits(1, "ERROR jr-hood: bad\n", "Traceback (most recent call last):\n") == [])
        check("2e _plant_hits rejects non-1 returncode",
              L._plant_hits(2, "ERROR jr-hood: bad\n", "") == [])

    # 2f. Broken baseline (no Armoury garments -> every run fails before any mutation) must fail plant_check, not pass 13/13
    with tempfile.TemporaryDirectory() as td:
        broken_src = make_fixture_src(td, broken=True)
        old_src = L.SRC
        buf = io.StringIO()
        try:
            L.SRC = broken_src
            with redirect_stdout(buf):
                rc_broken = L.plant_check()
        finally:
            L.SRC = old_src
        check("2f plant_check returns non-zero when unmutated baseline already errors",
              rc_broken != 0, f"rc={rc_broken} out={buf.getvalue().strip()[:200]}")

    # 2g. Crashing subprocess (Traceback) must not be counted as CAUGHT by plant_check
    with tempfile.TemporaryDirectory() as td:
        clean_src = make_fixture_src(td)
        old_src = L.SRC
        real_run = subprocess.run

        def crashing_run(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 1, "", "Traceback (most recent call last):\nRuntimeError: crash\n")

        buf = io.StringIO()
        try:
            L.SRC = clean_src
            subprocess.run = crashing_run
            with redirect_stdout(buf):
                rc_crash = L.plant_check()
        finally:
            subprocess.run = real_run
            L.SRC = old_src
        check("2g plant_check fails when linter crashes with Traceback",
              rc_crash != 0 and "CAUGHT" not in buf.getvalue(),
              f"rc={rc_crash} out={buf.getvalue().strip()[:200]}")

    # 3. Clean fixture passes plant_check and catches all PLANTS with real ERROR lines
    with tempfile.TemporaryDirectory() as td:
        clean_src = make_fixture_src(td)
        old_src = L.SRC
        buf = io.StringIO()
        try:
            L.SRC = clean_src
            with redirect_stdout(buf):
                rc_ok = L.plant_check()
        finally:
            L.SRC = old_src
        out_ok = buf.getvalue()
        caught_lines = [l for l in out_ok.splitlines() if l.startswith("CAUGHT")]
        check("3a plant_check exits 0 on clean fixture", rc_ok == 0, f"rc={rc_ok} out={out_ok.strip()[:300]}")
        check("3b plant_check catches all PLANTS with ERROR lines and no Traceback",
              len(caught_lines) == len(L.PLANTS)
              and all("  ERROR " in l and "Traceback" not in l for l in caught_lines),
              f"caught={len(caught_lines)}/{len(L.PLANTS)}")

    print(f"RESULT: {'PASS' if not FAILS else 'FAIL'} ({len(FAILS)} failure(s))")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
