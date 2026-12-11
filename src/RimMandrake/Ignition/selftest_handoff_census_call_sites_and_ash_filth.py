#!/usr/bin/env python3
"""selftest_handoff_census_call_sites_and_ash_filth.py -- T_HANDOFF_CENSUS_OFFLINE sees two more doubled effects:
Ignition showing one blast's smoke (or drawing one fire's column) from a second call site, and a tenant laying a second
ash on burned ground as a filth of its own that is named for something other than ash.

Bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player sees each blast's smoke and soot
once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light a fire and one smoke column
over a large fire."

Danger it guards: the census (selftest_handoff_census.py) reads PASS while the player sees a doubled effect.
Evidence: judge look LOOK-Ignition-blind_round-1-55c785 (sealed refusal each_effect_once, criterion c42c84d5a45b861c,
judged commit 227b791c33). These plants read "HANDOFF_CENSUS: PASS" there:
  - C1 Ignition's TickBlast calls 'ShowBlastSmoke(lastHotBlast);' and so shows the last blast's smoke again on every air
    step. The census counted only the marker text 'ShowBlastSmoke(n);', argument included;
  - C3 a Pyrelands filth RM_FE_Cinders (label 'cinders') that wears Pyrelands' own ash texture
    (Things/Filth/RM_FE_AshCover), laid on every burning cell by a map component that reads fires. A tenant filth counted
    as ash only when its defName or label read 'ash'.
More plants of the same blind spots:
  - C2 Ignition draws a fire's column a second time through 'using static RimMandrake.Ignition.RM_IgnitionDraw;' and a
    bare 'Column(...)' call;
  - C4 a Pyrelands filth named 'greyfall' that wears the ash texture, with no code that lays it (a filth that wears ash is
    ash wherever it is laid: a def's filthLeaving or a patch lays it as well as code);
  - C5 a Pyrelands filth named 'cinder' with a texture of its own, laid by a helper class in another file, called from a
    map component that reads fires (filth that fires leave is ash on burned ground, whatever its name or texture).

What must stay green:
  - the unplanted copy (ShowBlastSmoke's and Column's own declarations are no calls; the one call of each stands);
  - G1 a Pyrelands tar filth laid by a component that reads no fire;
  - G2 a commented-out second ShowBlastSmoke call;
  - G3 a Pyrelands filth with a texture named 'Splash' (the letters 'ash' inside a word are no ash), laid with no fire read.

The test copies the .cs and .xml files of the five mods to a scratch folder (the tree is never edited), plants one change
per copy, and runs the census on the copy (--mods). Green: the unplanted copy and each G plant read PASS (exit 0), and each
C plant reads FAIL (exit 1) with a DOUBLED line for its effect. Red: a C plant reads PASS or a G plant reads FAIL.
Exit 2: could not measure.

    python3 src/RimMandrake/Ignition/selftest_handoff_census_call_sites_and_ash_filth.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from selftest_handoff_census_any_name import copy_mods, run_census  # noqa: E402

SMOKE = "blast smoke"
COLUMN = "smoke column over a large fire"
ASH = "ash on burned ground"
BLAST_CS = "Ignition/Source/Game/Blast.cs"
WEATHER_CS = "Ignition/Source/Game/FireWeather.cs"
TICK_LINE = "            foreach (string id in blastLingers.Expire(t, S.BlastAftermathEnabled)) UnregisterSmokeSource(id);\n"
COLUMN_LINE = "                if (best.Strength > 0) { columnX = (float)best.CentreX; columnZ = (float)best.CentreY; }\n"
USINGS = "using Verse.Sound;\n"
NS_P = "using RimWorld; using Verse;\nnamespace RimMandrake.Pyrelands {\n"
XML = "<?xml version=\"1.0\" encoding=\"utf-8\" ?>\n<Defs>\n%s</Defs>\n"
FILTH = ("  <ThingDef ParentName=\"BaseFilth\">\n    <defName>%s</defName>\n    <label>%s</label>\n"
         "    <graphicData><texPath>%s</texPath></graphicData>\n"
         "    <filth><cleaningWorkToReduceThickness>30</cleaningWorkToReduceThickness></filth>\n  </ThingDef>\n")
ASH_TEX = "Things/Filth/RM_FE_AshCover"


def lays(cls: str, defname: str, over_fires: bool) -> str:
    where = ("foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire))\n"
             "        FilthMaker.TryMakeFilth(f.Position, map, DefDatabase<ThingDef>.GetNamed(\"%s\"));\n" % defname
             if over_fires else
             "FilthMaker.TryMakeFilth(map.Center, map, DefDatabase<ThingDef>.GetNamed(\"%s\"));\n" % defname)
    return (NS_P + "  public class %s : MapComponent {\n    public %s(Map map) : base(map) { }\n"
            "    public override void MapComponentTick() {\n      if (Find.TickManager.TicksGame %% 250 != 0) return;\n"
            "      %s    }\n  }\n}\n") % (cls, cls, where)


# (id, effect it must read DOUBLED for, or None when it must stay green,
#  {file under src/RimMandrake: new text, or (anchor text that must be in the file, its replacement)})
PLANTS = [
    ("C1_IGN_SHOWS_LAST_BLAST_SMOKE_EACH_TICK", SMOKE, {
        BLAST_CS: (TICK_LINE, TICK_LINE + "            if (lastHotBlast != null) ShowBlastSmoke(lastHotBlast);\n")}),
    ("C2_IGN_SECOND_COLUMN_BY_STATIC_IMPORT", COLUMN, {
        WEATHER_CS: (USINGS, USINGS + "using static RimMandrake.Ignition.RM_IgnitionDraw;\n"),
        "Ignition/Source/Game/FireWeather.cs#2": (COLUMN_LINE, COLUMN_LINE +
            "                if (best.Strength > 0) Column(map, best.CentreX, best.CentreY, best.Strength);\n")}),
    ("C3_PYRE_CINDERS_WEAR_ASH_UNDER_FIRES", ASH, {
        "Pyrelands/Defs/ThingDefs_Ash/RM_FE_Cinders.xml": XML % (FILTH % ("RM_FE_Cinders", "cinders", ASH_TEX)),
        "Pyrelands/Source/MapComponent_PyreCinders.cs": lays("MapComponent_PyreCinders", "RM_FE_Cinders", True)}),
    ("C4_PYRE_GREYFALL_WEARS_ASH", ASH, {
        "Pyrelands/Defs/ThingDefs_Ash/RM_FE_Greyfall.xml": XML % (FILTH % ("RM_FE_Greyfall", "greyfall", ASH_TEX))}),
    ("C5_PYRE_FIRE_FILTH_LAID_BY_A_HELPER", ASH, {
        "Pyrelands/Defs/ThingDefs_Ash/RM_FE_Cinder.xml": XML % (
            FILTH % ("RM_FE_Cinder", "cinder", "Things/Filth/RM_FE_Cinder")),
        "Pyrelands/Source/PyreCinderLayer.cs": NS_P +
        "  public static class PyreCinderLayer {\n    public static void Lay(IntVec3 c, Map map) {\n"
        "      FilthMaker.TryMakeFilth(c, map, DefDatabase<ThingDef>.GetNamed(\"RM_FE_Cinder\"));\n    }\n  }\n}\n",
        "Pyrelands/Source/MapComponent_PyreCinderWatch.cs": NS_P +
        "  public class MapComponent_PyreCinderWatch : MapComponent {\n"
        "    public MapComponent_PyreCinderWatch(Map map) : base(map) { }\n"
        "    public override void MapComponentTick() {\n"
        "      foreach (Thing f in map.listerThings.ThingsOfDef(ThingDefOf.Fire)) PyreCinderLayer.Lay(f.Position, map);\n"
        "    }\n  }\n}\n"}),
    ("G1_PYRE_TAR_FILTH_NO_FIRE", None, {
        "Pyrelands/Defs/ThingDefs_Ash/RM_FE_Tar.xml": XML % (FILTH % ("RM_FE_TarSmear", "tar smear", "Things/Filth/RM_FE_Tar")),
        "Pyrelands/Source/MapComponent_PyreTar.cs": lays("MapComponent_PyreTar", "RM_FE_TarSmear", False)}),
    ("G2_IGN_COMMENTED_SECOND_SHOW", None, {
        BLAST_CS: (TICK_LINE, TICK_LINE + "            // if (lastHotBlast != null) ShowBlastSmoke(lastHotBlast);\n")}),
    ("G3_PYRE_SPLASH_FILTH_NO_FIRE", None, {
        "Pyrelands/Defs/ThingDefs_Ash/RM_FE_Splash.xml": XML % (
            FILTH % ("RM_FE_MudSplash", "mud splash", "Things/Filth/RM_FE_Splash")),
        "Pyrelands/Source/MapComponent_PyreSplash.cs": lays("MapComponent_PyreSplash", "RM_FE_MudSplash", False)}),
]


def plant(mods: Path, pid: str, files: dict) -> str | None:
    """Write the plant into the copy; -> an UNMEASURED reason, or None. A key 'path#n' is a further edit of 'path'."""
    for key, change in files.items():
        rel = key.split("#")[0]
        f = mods / rel
        if isinstance(change, tuple):
            anchor, new = change
            text = f.read_text(encoding="utf-8") if f.is_file() else ""
            if text.count(anchor) != 1:
                return "%s: anchor text found %d times in %s" % (pid, text.count(anchor), rel)
            f.write_text(text.replace(anchor, new), encoding="utf-8")
        else:
            if f.exists():
                return "%s: %s already exists" % (pid, rel)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(change, encoding="utf-8")
    return None


def main() -> int:
    name = "selftest_handoff_census_call_sites_and_ash_filth"
    with tempfile.TemporaryDirectory(prefix="handoff-call-sites-") as tmp:
        base = Path(tmp) / "base"
        copy_mods(base)
        rc, out = run_census(base)
        if rc != 0:
            print(out)
            print("%s: UNMEASURED (the census on the unplanted copy reads rc %d)" % (name, rc))
            return 2
        print("ok    unplanted: HANDOFF_CENSUS PASS")
        fails = []
        for i, (pid, effect, files) in enumerate(PLANTS):
            mods = Path(tmp) / ("p%d" % i)
            shutil.copytree(base, mods)
            why = plant(mods, pid, files)
            if why:
                print("%s: UNMEASURED (%s)" % (name, why))
                return 2
            rc, out = run_census(mods)
            last = next((ln for ln in reversed(out.splitlines()) if ln.startswith("HANDOFF_CENSUS")), "(no verdict line)")
            if effect is None:
                ok = rc == 0
                print("%s  %s (must stay green): %s" % ("ok  " if ok else "FAIL", pid,
                      last if ok else next((ln for ln in out.splitlines() if ln.startswith("DOUBLED")), last)))
            else:
                seen = [ln for ln in out.splitlines() if ln.startswith("DOUBLED") and (" %s:" % effect) in ln]
                ok = rc == 1 and bool(seen)
                print("%s  %s (%s): %s" % ("ok  " if ok else "FAIL", pid, effect, seen[0] if seen else last))
            if not ok:
                fails.append(pid)
        print("%s: %s (%d of %d plants read as they must)"
              % (name, "PASS" if not fails else "FAIL", len(PLANTS) - len(fails), len(PLANTS)))
        return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
