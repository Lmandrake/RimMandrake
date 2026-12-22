#!/usr/bin/env python3
"""Selftest for src/RimMandrake/Abyss/validation.py __main__ exit status.

Proves that running validation.py as a script exits 0 on the real files and exits
non-zero when freed_beasts_check() alone fails (regression guard for omitting fb
from the __main__ sys.exit condition).

    python3 src/RimMandrake/Utils/selftest_abyss_validation.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))            # .../src
ABYSS = os.path.join(SRC, "RimMandrake", "Abyss")


def _stage(tmp):
    mod = os.path.join(tmp, "src", "RimMandrake", "Abyss")
    os.makedirs(mod)
    for sub in ("About", "Assemblies", "Patches", "Source", "Textures"):
        os.symlink(os.path.join(ABYSS, sub), os.path.join(mod, sub))
    shutil.copytree(os.path.join(ABYSS, "Defs"), os.path.join(mod, "Defs"))
    shutil.copy(os.path.join(ABYSS, "validation.py"), os.path.join(mod, "validation.py"))
    for sibling in ("RimUtinni", "RimStarWars"):
        os.symlink(os.path.join(SRC, sibling), os.path.join(tmp, "src", sibling))
    return mod


def _run(mod):
    return subprocess.run(
        [sys.executable, os.path.join(mod, "validation.py")],
        capture_output=True,
        text=True,
        timeout=60,
    )


def main():
    failures = 0

    with tempfile.TemporaryDirectory() as tmp:
        mod = _stage(tmp)
        res = _run(mod)
        if res.returncode != 0 or "FREED BEASTS static: PASS" not in res.stdout:
            print("FAIL sanity: validation.py rc=%d\n%s%s" % (res.returncode, res.stdout, res.stderr))
            failures += 1
        else:
            print("ok   sanity: validation.py exits 0 on real files")

    with tempfile.TemporaryDirectory() as tmp:
        mod = _stage(tmp)
        summ = os.path.join(mod, "Defs", "ThingDefs_Races", "RM_Summ.xml")
        text = open(summ, encoding="utf-8").read()
        old, new = "<maxGenerationAge>3</maxGenerationAge>", "<maxGenerationAge>10</maxGenerationAge>"
        if old not in text:
            raise SystemExit("planted-break setup failed: %r not in %s" % (old, summ))
        open(summ, "w", encoding="utf-8").write(text.replace(old, new, 1))
        res = _run(mod)
        lines = [ln for ln in res.stdout.splitlines() if " static: " in ln]
        other_fails = [ln for ln in lines if not ln.startswith("FREED BEASTS static:") and "FAIL" in ln]
        if "FREED BEASTS static: FAIL" not in res.stdout or other_fails:
            print("FAIL setup: expected only FREED BEASTS to fail, got:\n%s%s" % (res.stdout, res.stderr))
            failures += 1
        elif res.returncode == 0:
            print("FAIL freed_beasts_check failure exited 0:\n%s" % res.stdout)
            failures += 1
        else:
            print("ok   caught: freed_beasts_check failure exits %d" % res.returncode)

    print("%s abyss validation selftest" % ("PASS" if failures == 0 else "FAIL"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
