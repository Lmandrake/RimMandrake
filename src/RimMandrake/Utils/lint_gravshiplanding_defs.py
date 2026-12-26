#!/usr/bin/env python3
"""Offline structure lint of GravshipLanding (mandrake.rm.gravshiplanding). The mod has no Defs: it is Harmony patches,
settings and a live proof hook. Generic lint via lint_mod_defs.py (settings, compile-listed), plus:

  gl-harmony-id    GravshipLandingMod.HarmonyId equals the About packageId (two ids would let a second copy double-patch)
  gl-patch-target  the reveal is a [HarmonyPostfix] on GenStep_GravshipMarker.Generate, and every method the landing rule stands on
                   is patched (LANDING_PATCHES), with no patch that is not in the list
  gl-gates-shared  the postfix and the live proof both go through RevealIfArrival, which calls the kernel's Enabled and Reveal
                   (a second copy of the gate in the proof would make the proof test something the game does not run)
  gl-about         About names Harmony as a dependency and supports 1.6; the packageId is lowercase mandrake.rm.*
  gl-one-gate      each landing-rule patch stands down when the setting is off: it asks RM_LandingJudge.Active or thrustersNeverBlocked
  gl-prefix-first  each prefix of the landing rule runs first: Harmony skips a later prefix that takes an object when another mod's prefix
                   turned the original off (seen 2026-12-25 beside Vanilla Gravship Expanded: the great trunks stayed in the clearing)
  gl-text-key      every RM_GravshipLanding_* key that the C# asks for is in the Keyed file, and no key there is unused
  gl-kernel-pure   Kernel/*.cs names no Verse / RimWorld / UnityEngine / HarmonyLib

    python3 src/RimMandrake/Utils/lint_gravshiplanding_defs.py [--quiet] [--mod-dir D]
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lint_mod_defs  # noqa: E402

LANDING_PATCHES = [
    'typeof(CompGravshipThruster), nameof(CompGravshipThruster.IsBlocked)',
    'typeof(CompGravshipThruster), nameof(CompGravshipThruster.IsOutdoors)',
    'typeof(Designator_MoveGravship), "IsValidCell"',
    'typeof(Designator_MoveGravship), "ValidGravshipLocation"',
    'typeof(Designator_MoveGravship), nameof(Designator_MoveGravship.DrawMouseAttachments)',
    'typeof(Designator_MoveGravship), nameof(Designator_MoveGravship.SelectedUpdate)',
    'typeof(GenStep_GravshipMarker), nameof(GenStep_GravshipMarker.Generate)',
    'typeof(GenStep_ReserveGravshipArea), nameof(GenStep_ReserveGravshipArea.Generate)',
    'typeof(GravshipLandingMarker), "DrawAt"',
    'typeof(GravshipLandingMarker), nameof(GravshipLandingMarker.BeginLanding)',
    'typeof(GravshipPlacementUtility), nameof(GravshipPlacementUtility.PlaceGravshipInMap)',
    'typeof(WorldComponent_GravshipController), nameof(WorldComponent_GravshipController.DestroyTreesAroundSubstructure)',
    'typeof(WorldComponent_GravshipController), nameof(WorldComponent_GravshipController.WorldComponentOnGUI)',
]
REVEAL = "typeof(GenStep_GravshipMarker), nameof(GenStep_GravshipMarker.Generate)"

REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def main(argv):
    rc = lint_mod_defs.run("GravshipLanding", argv, require_xml=False)
    if rc == 2:
        return 2
    mod = os.path.join(REPO, "src", "RimMandrake", "GravshipLanding")
    if "--mod-dir" in argv:
        mod = argv[argv.index("--mod-dir") + 1]
    errs = []
    E = lambda c, m: errs.append("ERROR %s: %s" % (c, m))
    rd = lambda *p: open(os.path.join(mod, *p), encoding="utf-8-sig").read()
    mod_cs, patch_cs, proof_cs = rd("Source", "GravshipLandingMod.cs"), rd("Source", "Patch_GenStep_GravshipMarker.cs"), rd("Source", "GravshipLandingProof.cs")
    try:
        about = ET.fromstring(rd("About", "About.xml"))
    except (OSError, ET.ParseError):
        about = None
    hid = re.search(r'HarmonyId = "([^"]+)"', mod_cs)
    pkg = (about.findtext("packageId") if about is not None else None)
    if about is None:
        # --mod-dir copies drop About: read the repo's
        about = ET.parse(os.path.join(REPO, "src", "RimMandrake", "GravshipLanding", "About", "About.xml")).getroot()
        pkg = about.findtext("packageId")
    if not hid or hid.group(1) != (pkg or "").strip():
        E("gl-harmony-id", "HarmonyId %r differs from the About packageId %r" % (hid.group(1) if hid else None, pkg))
    find = lambda text: re.findall(r"^\s*\[HarmonyPatch\((.*)\)\]\s*$", text, re.M)
    rule_cs = rd("Source", "Patches_LandingRule.cs")
    if find(patch_cs) != [REVEAL]:
        E("gl-patch-target", "the reveal must be one patch on GenStep_GravshipMarker.Generate, found %s" % find(patch_cs))
    if sorted(find(rule_cs)) != sorted(LANDING_PATCHES):
        E("gl-patch-target", "the landing rule's patches differ from the list: %s" % sorted(set(find(rule_cs)) ^ set(LANDING_PATCHES)))
    for block in re.split(r"(?=^[ \t]*\[HarmonyPatch\()", rule_cs.split("internal static class GravshipExpandedBridge")[0], flags=re.M)[1:]:
        if "RM_LandingJudge.Active" not in block and "GravshipLandingSettings.thrustersNeverBlocked" not in block:
            E("gl-one-gate", "the patch on %s never asks its setting" % find(block)[:1])
    if len(re.findall(r"\[HarmonyPrefix\]\s*\[HarmonyPriority\(Priority\.First\)\]", rule_cs)) != rule_cs.count("[HarmonyPrefix]"):
        E("gl-prefix-first", "a prefix of the landing rule has no [HarmonyPriority(Priority.First)]")
    all_cs = "\n".join(open(f, encoding="utf-8-sig").read() for f in glob.glob(os.path.join(mod, "Source", "*.cs")))
    asked = set(re.findall(r'"(RM_GravshipLanding_\w+)"', all_cs))
    keyed = os.path.join(mod, "Languages", "English", "Keyed", "RM_GravshipLanding_Keys.xml")
    if not os.path.isfile(keyed):   # --mod-dir copies drop Languages: read the repo's
        keyed = os.path.join(REPO, "src", "RimMandrake", "GravshipLanding", "Languages", "English", "Keyed", "RM_GravshipLanding_Keys.xml")
    have = set(el.tag for el in ET.parse(keyed).getroot())
    if asked != have:
        E("gl-text-key", "asked for but not written, or written and never asked for: %s" % sorted(asked ^ have))
    if "[HarmonyPostfix]" not in patch_cs:
        E("gl-patch-target", "the patch is not a postfix (the fog grid is only final after the vanilla gen step)")
    if "PatchApplier.Apply(new Harmony(HarmonyId), Assembly.GetExecutingAssembly()" not in mod_cs:
        E("gl-patch-target", "the mod never calls PatchApplier.Apply")
    if not re.search(r"RevealIfArrival\(map, parms\.gravship != null", patch_cs):
        E("gl-gates-shared", "the postfix does not call RevealIfArrival with parms.gravship != null")
    if proof_cs.count("Patch_GenStep_GravshipMarker_Generate.RevealIfArrival(") < 3:
        E("gl-gates-shared", "the live proof no longer drives the shipped RevealIfArrival in all three arms (arrival, setting off, not an arrival)")
    if not re.search(r"RM_LandingKernel\.Enabled\(ModsConfig\.OdysseyActive, arrival, GravshipLandingSettings\.revealOutdoorsBeforeLanding\)", patch_cs):
        E("gl-gates-shared", "RevealIfArrival does not gate on the kernel's Enabled(Odyssey, arrival, setting)")
    if "RM_LandingKernel.Reveal(" not in patch_cs:
        E("gl-gates-shared", "RevealIfArrival does not use the kernel's Reveal")
    deps = [li.findtext("packageId") for li in about.findall("modDependencies/li")]
    if "brrainz.harmony" not in deps:
        E("gl-about", "About does not depend on brrainz.harmony (%s)" % deps)
    if "1.6" not in [li.text for li in about.findall("supportedVersions/li")]:
        E("gl-about", "About does not support 1.6")
    if not re.fullmatch(r"mandrake\.rm\.[a-z0-9]+", pkg or ""):
        E("gl-about", "packageId %r is not mandrake.rm.<lowercase>" % pkg)
    for kf in glob.glob(os.path.join(mod, "Source", "Kernel", "*.cs")):
        for n, line in enumerate(open(kf, encoding="utf-8-sig").read().splitlines(), 1):
            if re.match(r"\s*using\s+(Verse|RimWorld|UnityEngine|HarmonyLib)\b", line):
                E("gl-kernel-pure", "%s:%d `%s`" % (os.path.basename(kf), n, line.strip()))
    for e in errs:
        print(e)
    return 1 if (errs or rc) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
