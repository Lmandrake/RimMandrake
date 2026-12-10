#!/usr/bin/env python3
"""selftest_load_never_reads_biome.py -- Ignition's map component never reads the map's biome while a save is loading.

The fault (live, Steve1 2026-12-10, Test Pilot sitting RIMMANDRAKE_HUNT_MOAT_COLONIST_STOPS_ON_LEAF_ANCHOR_NEVER_SWIMS):
every load of a save written with Ignition logged

    SaveableFromNode exception: System.ArgumentOutOfRangeException: Index was out of range ...
       at Verse.Map.get_Biome()
       at RimMandrake.Ignition.RM_IgnitionMapComponent.InitWind()
       at RimMandrake.Ignition.RM_IgnitionMapComponent.ExposeData()

(3 of 3 loads of such saves, 0 of 5 loads of a save with no Ignition node). ExposeData runs InitWind at LoadingVars, and
InitWind read map.Biome to register the biome's prevailing wind. A map that is still loading has no world tile yet, so
Map.Biome throws; the game then drops the whole component node, and with it every saved Ignition field (wind, fire and
burn records, smoke, heat, ash, soot).

What must hold in the source (comments and strings blanked):
  1. InitWind touches the biome only through RegisterBiomeWind(), and only when no save is being read or written
     (`Scribe.mode == LoadSaveMode.Inactive`).
  2. FinalizeInit calls RegisterBiomeWind() after EnsureInit(): a loaded map gets its biome's wind once its tile exists
     (ExposeData sets `initialized`, so EnsureInit does not run InitWind again after a load).
  3. RegisterBiomeWind() is where the biome's wind is registered.
The game smoke harness also runs the shipping load and registration methods with a biome
whose bearing differs from the default. Exit 0 green, 1 red.

    python3 src/RimMandrake/Ignition/selftest_load_never_reads_biome.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WIND = os.path.join(HERE, "Source", "Game", "Wind.cs")
COMP = os.path.join(HERE, "Source", "Game", "RM_IgnitionMapComponent.cs")
GUARDED = r"if \(Scribe\.mode == LoadSaveMode\.Inactive\)\s*RegisterBiomeWind\(\);"


def code(text):
    """C# text with comments and string literals blanked (a comment may name the old read)."""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r'"(?:\\.|[^"\\])*"', '""', text)
    return re.sub(r"//[^\n]*", " ", text)


def body(text, signature):
    """The brace-matched body of the method whose declaration contains `signature`; None when it is not there."""
    at = text.find(signature)
    if at < 0:
        return None
    start = text.find("{", at)
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    return None


def faults(wind, comp):
    """-> the list of broken promises in this pair of source texts (empty = all hold)."""
    wind, comp = code(wind), code(comp)
    out = []
    init = body(wind, "private void InitWind()")
    if init is None:
        out.append("InitWind not found in Wind.cs")
    else:
        rest = re.sub(GUARDED, " ", init)
        if not re.search(GUARDED, init):
            out.append("InitWind does not call RegisterBiomeWind() under `Scribe.mode == LoadSaveMode.Inactive`")
        if "Biome" in rest:
            out.append("InitWind reads the biome outside the guard (ExposeData runs InitWind while the save loads)")
    expose = body(comp, "public override void ExposeData()")
    if expose is None:
        out.append("ExposeData not found in RM_IgnitionMapComponent.cs")
    elif "Biome" in expose:
        out.append("ExposeData reads the biome while the save loads")
    fin = body(comp, "public override void FinalizeInit()")
    if fin is None:
        out.append("FinalizeInit not found in RM_IgnitionMapComponent.cs")
    elif not re.search(r"EnsureInit\(\);\s*RegisterBiomeWind\(\);", fin):
        out.append("FinalizeInit does not call RegisterBiomeWind() after EnsureInit(): a loaded map never gets its biome's wind")
    reg = body(wind, "private void RegisterBiomeWind()")
    if reg is None:
        out.append("RegisterBiomeWind not found in Wind.cs")
    elif "GetModExtension<RM_IgnitionBiomeWind>()" not in reg or "RegisterPrevailingBearing(" not in reg:
        out.append("RegisterBiomeWind does not register the biome's prevailing wind")
    return out


def main():
    wind = open(WIND, encoding="utf-8").read()
    comp = open(COMP, encoding="utf-8").read()
    fails = []

    def check(name, ok, detail=""):
        print("%s  %s %s" % ("ok  " if ok else "FAIL", name, "" if ok else detail))
        if not ok:
            fails.append(name)

    found = faults(wind, comp)
    check("load_never_reads_biome/shipped_source", not found, "; ".join(found))
    # planted breaks of the shipped text: each must be seen (skipped, and counted red, when the shipped text is broken)
    old_read = "RM_IgnitionBiomeWind biomeWind = map?.Biome?.GetModExtension<RM_IgnitionBiomeWind>();"
    plants = [
        ("P_BIOME_READ_BACK_IN_INITWIND", lambda w, c: (re.sub(GUARDED, old_read, code(w), count=1), c),
         "reads the biome outside the guard"),
        ("P_GUARD_DROPPED", lambda w, c: (code(w).replace("if (Scribe.mode == LoadSaveMode.Inactive) RegisterBiomeWind();", "RegisterBiomeWind();", 1), c),
         "does not call RegisterBiomeWind() under"),
        ("P_FINALIZE_CALL_DROPPED", lambda w, c: (w, re.sub(r"(EnsureInit\(\);)\s*RegisterBiomeWind\(\);", r"\1", code(c), count=1)),
         "FinalizeInit does not call RegisterBiomeWind()"),
    ]
    for name, plant, want in plants:
        w2, c2 = plant(wind, comp)
        changed = (w2, c2) != (wind, comp) and (code(w2), code(c2)) != (code(wind), code(comp))
        got = faults(w2, c2)
        check("load_never_reads_biome/" + name, changed and any(want in g for g in got),
              "the planted break was %s" % ("not seen: %s" % got if changed else "not plantable (the shipped text lacks the line)"))
    from selftest_ignition import check_game_smoke, find_dotnet

    dotnet = find_dotnet()
    check("load_never_reads_biome/behavior", bool(dotnet) and check_game_smoke(dotnet, "load_biome"),
          "expected zero reads during LoadingVars and the configured bearing after finalization"
          if dotnet else "dotnet SDK unavailable")
    print("%d fail(s)" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
