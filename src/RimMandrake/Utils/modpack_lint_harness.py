#!/usr/bin/env python3
"""Shared planted-defect harness for the per-mod def lints (lint_feverwood_defs.py, lint_theforge_defs.py,
lint_cauldron_defs.py). Proves the lint is clean on the REAL shipped mod (Textures, Languages and About included, so
texpath-resolves actually runs), copies the mod to a temp dir, proves it clean there, then plants ONE defect at a time
and requires the lint to report a given ERROR text. A lint that cannot fail proves nothing.

A LIBRARY, not a test: named modpack_lint_harness.py (not selftest_*) so the runner's discovery does not count it
as a guaranteed-green "test" (it has no __main__; renamed 2026-10-08, audit §6).

Used by selftest_<mod>_lint.py:  run(mod_name, lint_script, plants) -> exit code; tier="RimUtinni" for a mod of another tier
plants = [(label, relative file under the mod, old text, new text, expected substring of an ERROR line)]
keep = folder names the default copy leaves out that this lint reads (e.g. ("Languages",) for a Keyed-string check)
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
LINT_TIMEOUT_S = 300   # one lint run; a hang must fail the selftest, not stall the runner


def run(mod, script, plants, keep=(), tier="RimMandrake"):
    tmp = tempfile.mkdtemp(prefix="lintplant_")
    copy = os.path.join(tmp, tier, mod)         # <tier>/<mod> as in src/, so a csproj's relative paths still resolve
    real = os.path.join(os.path.dirname(SRC), tier, mod)

    own = os.path.join(real, script)       # a mod's own lint sits in its folder (tests earn their place, part 4)
    script_path = own if os.path.isfile(own) else os.path.join(HERE, script)

    def lint(mod_dir=copy):
        p = subprocess.run([sys.executable, script_path, "--mod-dir", mod_dir, "--quiet"],
                           capture_output=True, text=True, timeout=LINT_TIMEOUT_S)
        return p.returncode, p.stdout + p.stderr

    bad = 0
    try:                                    # everything after mkdtemp: a failed copy or a hung lint strands no lintplant_ dir
        shutil.copytree(real, copy, ignore=shutil.ignore_patterns(*[x for x in ("Textures", "Assemblies", "__pycache__", "obj", "bin", "Languages", "About") if x not in keep]))
        shared = os.path.join(SRC, "_Shared")
        if os.path.isdir(shared):
            shutil.copytree(shared, os.path.join(tmp, "RimMandrake", "_Shared"))

        # The copy drops Textures/Languages/About, which silences texpath-resolves; so the shipped mod
        # itself must lint clean too, or texture paths of these mods were checked nowhere (audit §7).
        rc, out = lint(real)
        real_ok = rc == 0
        print(("ok   " if real_ok else "FAIL ") + "the real mod dir (with Textures) is clean"
              + ("" if real_ok else " | " + " / ".join(l for l in out.splitlines() if l.startswith("ERROR"))))
        bad += not real_ok
        rc, out = lint()
        clean = rc == 0
        print(("ok   " if clean else "FAIL ") + "untouched copy is clean" + ("" if clean else " | " + (out.strip().splitlines() or [""])[0]))
        bad += not clean
        for label, rel, old, new, want in plants:
            path = os.path.join(copy, rel.replace("/", os.sep))
            orig = open(path, "rb").read()
            text = orig.decode("utf-8")
            if text.count(old) < 1:
                print(f"FAIL {label}: pattern not found in {rel}")
                bad += 1
                continue
            try:
                open(path, "wb").write(text.replace(old, new, 1).encode("utf-8"))
                rc, out = lint()
                hit = rc == 1 and any(l.startswith("ERROR") and want in l for l in out.splitlines())
                print(("ok   " if hit else "FAIL ") + label + ("" if hit else f" | rc={rc} wanted ERROR containing {want!r}; got {out.strip().splitlines()[-1] if out.strip() else ''}"))
                bad += not hit
            finally:
                open(path, "wb").write(orig)
        rc, out = lint()
        print(("ok   " if rc == 0 else "FAIL ") + "restored copy is clean again")
        bad += rc != 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{mod} lint planted-defect selftest: {len(plants) + 3 - bad}/{len(plants) + 3} ok")
    return 1 if bad else 0
