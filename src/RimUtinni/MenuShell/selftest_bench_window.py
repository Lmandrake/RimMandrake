#!/usr/bin/env python3
"""selftest_bench_window.py: what the bench window promises and a test can read without a game.

    python3 src/RimUtinni/MenuShell/selftest_bench_window.py     exit 0 clean, 1 a promise is broken, 2 could not look

The rules (place on the screen, words of the state light, bar, order after a drag, steps of plus and minus) run as the real C#
file in tests_bench/. The rest reads the source: each word comes from the language file, each picture from the one skin file,
the switch ships on, and no bench is known by its name. Page: design/specs/2026-12-31-jawa-interface/bench_window.md.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.join(HERE, "Source", "Bench")
FAILS = []


def check(name, cond, detail=""):
    print("%s  %s%s" % ("ok  " if cond else "FAIL", name, "" if cond else ": %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def code(path):
    """The file without its comments: a name in a comment decides nothing."""
    text = open(path, encoding="utf-8-sig").read()
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


def rules():
    dotnet = next((d for d in (shutil.which("dotnet"), os.path.expanduser("~/.dotnet/dotnet")) if d and os.path.exists(d)), None)
    if dotnet is None:
        print("UNMEASURED: no dotnet on this machine: the rules were not run")
        return False
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, DOTNET_ROOT=os.path.dirname(os.path.realpath(dotnet)), DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")
        shutil.copytree(os.path.join(HERE, "tests_bench"), os.path.join(tmp, "tests_bench"), ignore=shutil.ignore_patterns("bin", "obj"))
        os.makedirs(os.path.join(tmp, "Source", "Bench"))
        src = os.path.join(BENCH, "BenchRules.cs")
        if os.path.exists(src):
            shutil.copy(src, os.path.join(tmp, "Source", "Bench"))
        r = subprocess.run([dotnet, "run", "--project", os.path.join(tmp, "tests_bench")], capture_output=True, text=True, env=env)
        sys.stdout.write(r.stdout)
        check("the rules of the window", r.returncode == 0 and "ok  " in r.stdout, (r.stdout + r.stderr)[-600:] if "FAIL" not in r.stdout else "see above")
    return True


def main():
    files = sorted(glob.glob(os.path.join(BENCH, "*.cs")))
    check("the window has its source", len(files) > 1, BENCH)
    text = {os.path.basename(f): code(f) for f in files}
    every = "\n".join(text.values())
    keys = {e.tag for e in ET.parse(os.path.join(HERE, "Languages", "English", "Keyed", "MenuShell.xml")).getroot()}
    used = set(re.findall(r'"(RUT_Bench_\w+)"', every + code(os.path.join(HERE, "Source", "MenuShellMod.cs"))))
    check("it has words", len(used) > 20, len(used))
    check("each word is in the language file", not used - keys, sorted(used - keys))
    check("no word of the language file is without use", not {k for k in keys if k.startswith("RUT_Bench_")} - used, sorted({k for k in keys if k.startswith("RUT_Bench_")} - used))
    loose = re.findall(r'(?:Words|Widgets\.Label|ButtonText|Key)\([^;\n]*?"([A-Z][a-z]+ [a-z][^"]*)"', every)
    check("no English sentence stands in the code", not loose, loose[:5])

    home = ET.parse(os.path.join(HERE, "Textures", "Skin", "skin.xml")).getroot()
    colours, textures = {e.tag for e in home.find("colours")}, {e.tag: e.text for e in home.find("textures")}
    asked = set(re.findall(r'\bC\("(\w+)"', every))
    check("each colour is a colour of the one skin file", asked and not asked - colours, sorted(asked - colours))
    asked = set(re.findall(r'\b(?:Tex|SkinLight\.Texture)\("(\w+)"', every))
    check("each picture is a picture of the one skin file", asked and not asked - set(textures), sorted(asked - set(textures)))
    for lamp in ("lamp", "lampLit", "lampBad", "lampOff", "buttonBad"):
        path = os.path.join(HERE, "Textures", *(textures.get(lamp) or "missing").split("/")) + ".png"
        check("the picture %s is there" % lamp, os.path.exists(path), path)

    mod = code(os.path.join(HERE, "Source", "MenuShellMod.cs"))
    check("the switch ships on", re.search(r"bool benchWindow = true", mod) and re.search(r'Look\(ref benchWindow, "benchWindow", true\)', mod))
    check("the switch is a plain check box", re.search(r"CheckboxLabeled\([^;]*ref benchWindow", mod))
    check("the validation switches it", '"benchWindow"' in open(os.path.join(HERE, "validation.py"), encoding="utf-8").read())

    names = re.findall(r'"(?:Table\w+|ElectricStove|FueledStove|FabricationBench|DrugLab|RSW_\w+|ButcherSpot\w*|ElectricSmelter)"|ThingDefOf\.\w*(?:Table|Bench|Stove)\w*', every)
    check("no bench is known by its name", files and not names, names)
    ran = rules()
    print("%d promise(s) broken" % len(FAILS) if FAILS else "the bench window keeps its promises that need no game")
    return 1 if FAILS else 0 if ran else 2


if __name__ == "__main__":
    sys.exit(main())
