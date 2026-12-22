#!/usr/bin/env python3
"""Offline regression checks for four TerminalBiomes fresh-read repairs (L0: real source + planted breaks).

1. RM_GenStep_TwilightChannels.AuthorChannel: diagonal flow directions (NE/SE/SW/NW) stepped only along
   `centre + perp * w`, visiting one (x+z) parity and leaving a checkerboard of unauthored dry holes
   through the channel bed, margin, and bank band. Must stamp an orthogonal bridge cell on diagonal steps.
2. RM_MapComponent_GreyLampWatch.PruneAnswerState: dowsing a lamp forgot Lit/Watched/Scraped/Answered,
   dispatched, and retryAfter, but left the lamp ID in warnedWatch so RM_GreyLampWatcherMsg never fired
   again after relighting. Must prune warnedWatch alongside dispatched and retryAfter.
3. RM_MapComponent_WellLedger.SetLidDarkDimming: gated both dark=true and dark=false on IsActiveHere(),
   so disabling Skylight drift during a lid-dark day caused SetLidDarkDimming(false) to return early and
   leave every skylight permanently capped at LidDarkRadius (0.1f). Must allow dark=false to clear lidDark.
4. RM_TerminalBiomesSettings.Masters & DoWindowContents:
   (a) greyLampGiantMinRadius was declared under greyLampGiantEnabled and wrapped in an inner Dependent scope,
       locking the slider when the giant was off even though IsWorklightClass reads it for the watcher too;
   (b) seekGlowDrawnToDeepfire was marked Independent and promised live on its own in the Mod enabled tooltip,
       even though RM_JobGiver_SeekGlow gates on GreyLampDrawnActive (masterEnabled && greySeaEnabled &&
       greyLampDrawnEnabled).

Runs on the shipped sources, then on in-memory copies with each defect planted; every planted defect must fail.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Source")
CHANNELS_CS = os.path.join(SRC, "RM_GenStep_TwilightChannels.cs")
LAMP_CS = os.path.join(SRC, "RM_GreyLampResponse.cs")
WELL_CS = os.path.join(SRC, "RM_MapComponent_WellLedger.cs")
MOD_CS = os.path.join(SRC, "RM_TerminalBiomesMod.cs")

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s%s" % ("ok  " if cond else "FAIL", name, "" if cond else " | " + detail))
    if not cond:
        FAILS.append(name)


def _method_body(text, signature):
    """Brace-balanced body of the first method matching `signature`, // comments stripped."""
    i = text.find(signature)
    if i < 0:
        return None
    j = text.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return "\n".join(ln.split("//", 1)[0] for ln in text[j + 1:k].splitlines())
    return None


def _simulate_channel_strip(path, has_diagonal_bridge):
    """Simulate AuthorChannel's cell-visit footprint (MarginHalfWidth=2, BandHalfWidth=2) on a path."""
    offsets = {
        "N": (0, 1), "NE": (1, 1), "E": (1, 0), "SE": (1, -1),
        "S": (0, -1), "SW": (-1, -1), "W": (-1, 0), "NW": (-1, 1),
    }

    def dir_between(a, b):
        dx = max(-1, min(1, b[0] - a[0]))
        dz = max(-1, min(1, b[1] - a[1]))
        for name, vec in offsets.items():
            if vec == (dx, dz):
                return name
        return "S"

    authored = set()
    for i, centre in enumerate(path):
        d = dir_between(centre, path[i + 1] if i + 1 < len(path) else centre)
        fx, fz = offsets[d]
        px, pz = -fz, fx
        stamps = [centre]
        if has_diagonal_bridge and fx != 0 and fz != 0:
            stamps.append((centre[0] + fx, centre[1]))
        for origin in stamps:
            for w in range(-4, 5):
                authored.add((origin[0] + px * w, origin[1] + pz * w))
    return authored


def check_channels(text):
    errs = []
    author = _method_body(text, "void AuthorChannel(")
    if author is None:
        return ["AuthorChannel not found"]
    has_diag_check = bool(re.search(r"\.x\s*!=\s*0\s*&&\s*\w+\.z\s*!=\s*0", author))
    has_bridge = bool(re.search(r"new\s+IntVec3\(\s*centre\.x\s*\+\s*\w+\.x\s*,\s*0\s*,\s*centre\.z\s*\)", author)
                      or re.search(r"centre\s*\+\s*new\s+IntVec3\(\s*\w+\.x\s*,\s*0\s*,\s*0\s*\)", author))
    if not (has_diag_check and has_bridge):
        errs.append("AuthorChannel does not stamp an orthogonal bridge cell on diagonal flow steps")
    # Verify the geometry property itself: a 45-degree diagonal (2,2)..(20,20) must cover opposite-parity cell (10,11)
    # sitting directly between centreline cells (10,10) and (11,11), and a slope-0.5 line must cover (4,12).
    diag_path = [(k, k) for k in range(2, 21)]
    covered_diag = _simulate_channel_strip(diag_path, has_diag_check and has_bridge)
    if (10, 11) not in covered_diag:
        errs.append("diagonal path (2,2)..(20,20) leaves opposite-parity cell (10,11) unauthored")
    shallow_path = [(2, 10), (3, 11), (4, 11), (5, 12), (6, 12), (7, 13)]
    covered_shallow = _simulate_channel_strip(shallow_path, has_diag_check and has_bridge)
    if (4, 12) not in covered_shallow:
        errs.append("slope-0.5 path leaves adjacent cell (4,12) unauthored")
    # Bridge cell must also respect NearHatch and InBounds
    if has_bridge and "NearHatch" not in author:
        errs.append("AuthorChannel lost NearHatch check")
    return errs


def check_lamp(text):
    errs = []
    prune = _method_body(text, "void PruneAnswerState(")
    if prune is None:
        return ["PruneAnswerState not found"]
    if not re.search(r"warnedWatch\.Count\s*==\s*0", prune):
        errs.append("PruneAnswerState early-return guard ignores warnedWatch.Count == 0")
    if not (re.search(r"warnedWatch\.RemoveWhere\([^;]*!lamps\.Lit\.ContainsKey", prune)
            or re.search(r"foreach\s*\([^)]*warnedWatch[^)]*\)[^;]*!lamps\.Lit\.ContainsKey[^;]*warnedWatch\.Remove", prune, re.S)):
        errs.append("PruneAnswerState does not prune warnedWatch for lamps absent from lamps.Lit")
    return errs


def check_well(text):
    errs = []
    meth = _method_body(text, "void SetLidDarkDimming(bool dark)")
    if meth is None:
        return ["SetLidDarkDimming not found"]
    if re.search(r"if\s*\(\s*!IsActiveHere\(\)\s*\)", meth):
        errs.append("SetLidDarkDimming gates dark=false on IsActiveHere(), stranding dimmed wells when drift is disabled")
    if not re.search(r"if\s*\(\s*dark\s*&&\s*!IsActiveHere\(\)\s*\)", meth):
        errs.append("SetLidDarkDimming does not gate dark=true on IsActiveHere()")
    if "lidDark = dark;" not in meth or "ApplyVisualState(" not in meth:
        errs.append("SetLidDarkDimming does not update lidDark and re-apply ApplyVisualState")
    return errs


def check_mod(text):
    errs = []
    decls = {}
    for m in re.finditer(r'\.Declare\(([^)]*)\)', text):
        names = re.findall(r'"(\w+)"', m.group(1))
        if names:
            master = names[0]
            for dep in names[1:]:
                decls.setdefault(dep, set()).add(master)
    indep = {n for m in re.finditer(r'\.Independent\(([^)]*)\)', text) for n in re.findall(r'"(\w+)"', m.group(1))}

    if decls.get("greyLampGiantMinRadius") != {"greySeaEnabled"}:
        errs.append(f"greyLampGiantMinRadius masters={decls.get('greyLampGiantMinRadius')}, expected {{'greySeaEnabled'}}")
    if re.search(r'using\s*\(\s*Dependent\(\s*list\s*,\s*"greyLampGiantMinRadius"\s*\)\s*\)', text):
        errs.append("greyLampGiantMinRadius is still wrapped in its own Dependent scope (greys out when giant is off)")

    if "seekGlowDrawnToDeepfire" in indep:
        errs.append("seekGlowDrawnToDeepfire is still declared Independent despite RM_JobGiver_SeekGlow gating on GreyLampDrawnActive")
    if decls.get("seekGlowDrawnToDeepfire") != {"greyLampDrawnEnabled"}:
        errs.append(f"seekGlowDrawnToDeepfire masters={decls.get('seekGlowDrawnToDeepfire')}, expected {{'greyLampDrawnEnabled'}}")
    if not re.search(r'using\s*\(\s*Dependent\(\s*list\s*,[^)]*"seekGlowDrawnToDeepfire"[^)]*\)\s*\)', text):
        errs.append("seekGlowDrawnToDeepfire is not drawn inside a Dependent scope")
    if "three stay live on their own" in text or "light-seekers drawn to deepfire, and the hazard clocks" in text:
        errs.append("Mod enabled tooltip still claims seekGlowDrawnToDeepfire stays live on its own")
    return errs


def main():
    ch_src = open(CHANNELS_CS, encoding="utf-8").read()
    la_src = open(LAMP_CS, encoding="utf-8").read()
    we_src = open(WELL_CS, encoding="utf-8").read()
    mo_src = open(MOD_CS, encoding="utf-8").read()

    for label, fn, src in (
        ("RM_GenStep_TwilightChannels: diagonal bridge fills opposite parity", check_channels, ch_src),
        ("RM_GreyLampResponse: PruneAnswerState clears warnedWatch on dowse", check_lamp, la_src),
        ("RM_MapComponent_WellLedger: SetLidDarkDimming(false) clears lidDark when inactive", check_well, we_src),
        ("RM_TerminalBiomesMod: Masters & UI match IsWorklightClass and SeekGlow gates", check_mod, mo_src),
    ):
        e = fn(src)
        check(label, not e, "; ".join(e))

    # Planted-fault verification: every break must redden its check when the real code is green.
    if not FAILS:
        plants = [
            ("plant: drop diagonal bridge in TwilightChannels", check_channels,
             re.sub(r"if\s*\([^)]*\.x\s*!=\s*0\s*&&\s*\w+\.z\s*!=\s*0\)", "if (false)", ch_src, count=1)),
            ("plant: stop pruning warnedWatch in GreyLampResponse", check_lamp,
             re.sub(r"warnedWatch\.RemoveWhere\([^;]*\);", "", la_src, count=1)),
            ("plant: drop warnedWatch.Count from PruneAnswerState guard", check_lamp,
             la_src.replace(" && warnedWatch.Count == 0", "", 1)),
            ("plant: gate SetLidDarkDimming(false) on IsActiveHere()", check_well,
             we_src.replace("if (dark && !IsActiveHere())", "if (!IsActiveHere())", 1)),
            ("plant: re-parent greyLampGiantMinRadius under greyLampGiantEnabled", check_mod,
             mo_src.replace('"greyLampGiantBurnHours", "greyLampGiantMinRadius"', '"greyLampGiantBurnHours"', 1)
                   .replace('.Declare("greyTearFreeEnabled", "greyTearFreeDamage")',
                            '.Declare("greyTearFreeEnabled", "greyTearFreeDamage")\n            .Declare("greyLampGiantEnabled", "greyLampGiantMinRadius")', 1)),
            ("plant: mark seekGlowDrawnToDeepfire Independent again", check_mod,
             mo_src.replace('.Declare("greyLampDrawnEnabled", "seekGlowDrawnToDeepfire")', '', 1)
                   .replace('.Independent("twilightCagesPassableBeneath", "hazardClockInspectEnabled")',
                            '.Independent("twilightCagesPassableBeneath", "seekGlowDrawnToDeepfire", "hazardClockInspectEnabled")', 1)),
        ]
        for label, fn, broken in plants:
            e = fn(broken)
            check(label + " -> fails as expected", bool(e), "planted defect went uncaught")

    print("%s (%d failure(s))" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
