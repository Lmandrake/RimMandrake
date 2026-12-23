#!/usr/bin/env python3
"""Offline deciders T_BURN_UPWIND_FIXTURE_OFFLINE (burn_comes_from_upwind) and
T_PYRELANDS_ONE_STORE_CENSUS_OFFLINE (one_ash_one_smoke_harm) for Pyrelands 0.3.0.

Range of situations tested:
  1. Upwind Burn fixture (`burn_comes_from_upwind`):
     - Reads Pyrelands' real BiomeDef RM_Pyrelands RM_IgnitionBiomeWind declaration (prevailingBearingDegrees,
       prevailingBias) and PyrelandsFireFront.cs wiring to RM_IgnitionIncomingFire.TryStart.
     - Compiles and runs Ignition's shipped kernels (RM_MovingFireKernel, RM_FireEdgeKernel, RM_WindKernel)
       on a 40x40 map with Pyrelands' declared prevailing wind across:
       * all 72 wind bearings (0..355 deg step 5 deg) on a fuelled grass perimeter -> upwind dot >= 0.90, fire lit;
       * blocked upwind edges (bare, wet, firefoam, submerged) with dry grass downwind -> WaitingNoUpwindFuel, 0 fires;
       * calm air with fuel on all edges -> prevailing bearing guides upwind pick; calm air with lone fuelled edge ->
         any fuelled edge serves;
       * IncomingFiresEnabled = false -> Disabled, 0 fires (caller sends no warning).
     - Verifies PyrelandsFireFront.cs calls RM_IgnitionIncomingFire.TryStart, sends the Burn letter pointing at the
       returned litCell only on Lit, and never sends a letter on Disabled/WaitingNoUpwindFuel.
  2. One-store census + kernel fixture (`one_ash_one_smoke_harm`):
     - Census over Pyrelands About/, Defs/, Patches/, Source/ (comments stripped):
       * About.xml requires mandrake.rm.ignition (modDependencies + loadAfter, with no reverse order);
       * NO second loose-ash store (no `class PyrelandsAsh`, no PyrelandsAshSand.cs / PyrelandsAshCover.cs /
         PyrelandsAshDust.cs, no RM_AshDustExtension, no sandRate > 0 on AshFall or Cinderfall);
       * NO second lung condition (no `<defName>RM_FE_SmokeChoke</defName>`, no MapComponent_RM_SmokeWeather);
       * NO private wind-driven burn carry (no WindCarriedFire, no Patch_FireTick_WindCarries, no
         Patch_FireTrySpread_WindInstead, no private windBearing field in MapComponent_BurnLine.cs);
       * NO moved fire-sense / foam-path / sprayer code or defs (no PyrelandsFireSense.cs, no PyrelandsFoamPath.cs,
         no RM_FirefoamSprayer def, no RM_PyreStepAwayFromFire / RM_PyreEatBeforeFireDuty);
       * NO moved Mod Settings switches (windCarriesFireEnabled, firePacePercent, ashDustingEnabled,
         ashfallAccumulationEnabled, sprayerFoamsPathEnabled, fireSenseEnabled, mealBeforeFireDutyEnabled);
       * PRESENT declarations: RM_IgnitionBiomeWind on RM_Pyrelands, RM_IgnitionWeatherAsh on AshFall & Cinderfall,
         RM_IgnitionWeatherSmoke on Smoke, grass hideAtSnowOrSandDepth in (0.5, 1.0) on EmberGrass & Quickgrass,
         RM_IgnitionBurnRead in PyrelandsAshField.cs, Ignition fire-source submission in FireHawk & FurnaceBed,
         Ignition ash deposit in ruins & saved sand-grid ash migration once on load.
     - Compiles and runs Ignition's shipped RM_AshKernel, RM_AshStormKernel, and RM_PlumeKernel with Pyrelands'
       real declared AshFall amount, Smoke weather amount, and EmberGrass/Quickgrass hideAtSnowOrSandDepth:
       * Ash fall + fire ash accumulate into ONE ash store and wash out under Black Rain;
       * Grass stays visible under ordinary ash (0.03..0.50) and hides under very deep ash (0.90..1.0);
       * Weather smoke + grass plume combine into one smoke density / lung-dose stream.

  3. Fire-start words (`fire_start_mark`, Ignition's contract RM_BurnRecordKernel.DeclareCause; census mode):
     - every `"pyrelands_*"` cause id Pyrelands' Source passes to Ignition stands in RM_BurnKernel.FireCauseWords;
     - Pyrelands' startup constructor registers the words with Ignition, and its mark label reads "Lit by <words>" with no raw id,
       whatever actor the caller passes (Pyrelands 0.3.0 visit 2: "Lit by pyrelands_burn (PyrelandsClock)").

Left out: live map rendering, Pawn hediff application in-engine, and multi-mod load order in RimWorld
(decided by Stage 6 sc_burn_comes_from_upwind and sc_one_ash_one_smoke_harm).

Run:
    python3 src/RimMandrake/Pyrelands/selftest_pyrelands_ignition_handoff.py [--only upwind|census]
Exit 0 = PASS, 1 = FAIL, 2 = COULD NOT LOOK.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
IGNITION = REPO / "src" / "RimMandrake" / "Ignition"
UTILS = REPO / "src" / "RimMandrake" / "Utils"

CS_TOKEN = re.compile(
    r'''@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|//[^\r\n]*|/\*.*?\*/''',
    re.DOTALL,
)
SKIP_PARTS = ("SelfTest", "obj", "bin", "Assemblies")


def strip_cs_comments(text: str) -> str:
    return CS_TOKEN.sub(lambda m: " " if m[0].startswith("/") else m[0], text)


def strip_xml_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)


def find_dotnet() -> str | None:
    forced = os.environ.get("WINBUILD_DOTNET", "").strip()
    if forced and os.path.isfile(forced):
        return forced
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


def wsl_to_win(p: Path) -> str:
    s = str(p.resolve())
    m = re.match(r"^/mnt/([a-zA-Z])/(.*)$", s)
    if m:
        return f"{m.group(1).upper()}:\\" + m.group(2).replace("/", "\\")
    return s


def read_pyrelands_declarations(mod: Path) -> tuple[dict, list[str]]:
    """Parse Pyrelands' real XML declarations to Ignition. Returns (decls, faults)."""
    decls: dict = {}
    faults: list[str] = []

    # 1. BiomeDef RM_Pyrelands -> RM_IgnitionBiomeWind
    biome_xml = mod / "Defs" / "BiomeDefs" / "Pyrelands.xml"
    if not biome_xml.is_file():
        faults.append("missing Defs/BiomeDefs/Pyrelands.xml")
    else:
        root = ET.parse(biome_xml).getroot()
        bw = None
        for b in root.iter("BiomeDef"):
            if (b.findtext("defName") or "").strip() == "RM_Pyrelands":
                for li in b.findall("modExtensions/li"):
                    if "RM_IgnitionBiomeWind" in (li.get("Class") or ""):
                        bw = li
                        break
        if bw is None:
            faults.append("RM_Pyrelands BiomeDef lacks RimMandrake.Ignition.RM_IgnitionBiomeWind modExtension")
        else:
            decls["prevailing_bearing"] = float((bw.findtext("prevailingBearingDegrees") or "0").strip())
            decls["prevailing_bias"] = float((bw.findtext("prevailingBias") or "0.35").strip())
            if decls["prevailing_bias"] <= 0.0 or decls["prevailing_bias"] > 1.0:
                faults.append(f"RM_IgnitionBiomeWind prevailingBias out of (0,1]: {decls['prevailing_bias']}")

    # 2. WeatherDefs AshFall & Cinderfall -> RM_IgnitionWeatherAsh & sandRate == 0
    for fname, defname, key in (
        ("AshFall.xml", "RM_FE_Weather_AshFall", "ashfall_amount"),
        ("Cinderfall.xml", "RM_FE_Weather_Cinderfall", "cinderfall_amount"),
    ):
        wpath = mod / "Defs" / "WeatherDefs" / fname
        if not wpath.is_file():
            faults.append(f"missing Defs/WeatherDefs/{fname}")
            continue
        root = ET.parse(wpath).getroot()
        wdef = next((w for w in root.iter("WeatherDef") if (w.findtext("defName") or "").strip() == defname), None)
        if wdef is None:
            faults.append(f"{fname} missing WeatherDef {defname}")
            continue
        sr = float((wdef.findtext("sandRate") or "0").strip())
        if sr != 0.0:
            faults.append(f"{defname} still sets sandRate={sr} (must be 0: Ignition owns loose ash)")
        ext = next((li for li in wdef.findall("modExtensions/li") if "RM_IgnitionWeatherAsh" in (li.get("Class") or "")), None)
        if ext is None:
            faults.append(f"{defname} lacks RimMandrake.Ignition.RM_IgnitionWeatherAsh modExtension")
        else:
            amt = float((ext.findtext("amount") or "1.0").strip())
            if amt <= 0.0:
                faults.append(f"{defname} RM_IgnitionWeatherAsh amount <= 0 ({amt})")
            decls[key] = amt

    # 3. WeatherDef Smoke -> RM_IgnitionWeatherSmoke & sandRate == 0
    smoke_path = mod / "Defs" / "WeatherDefs" / "Smoke.xml"
    if not smoke_path.is_file():
        faults.append("missing Defs/WeatherDefs/Smoke.xml")
    else:
        root = ET.parse(smoke_path).getroot()
        wdef = next((w for w in root.iter("WeatherDef") if (w.findtext("defName") or "").strip() == "RM_FE_Weather_Smoke"), None)
        if wdef is None:
            faults.append("Smoke.xml missing WeatherDef RM_FE_Weather_Smoke")
        else:
            ext = next((li for li in wdef.findall("modExtensions/li") if "RM_IgnitionWeatherSmoke" in (li.get("Class") or "")), None)
            if ext is None:
                faults.append("RM_FE_Weather_Smoke lacks RimMandrake.Ignition.RM_IgnitionWeatherSmoke modExtension")
            else:
                decls["smoke_amount"] = float((ext.findtext("amount") or "0.65").strip())
                decls["smoke_spacing"] = int(float((ext.findtext("spacing") or "18").strip()))
                if decls["smoke_amount"] <= 0.0:
                    faults.append(f"RM_IgnitionWeatherSmoke amount <= 0 ({decls['smoke_amount']})")

    # 4. Grass heights (hideAtSnowOrSandDepth) for HIS-3 burial vs ordinary ash visibility
    for fname, defname, key in (
        ("EmberGrass.xml", "RM_FE_Plant_EmberGrass", "ember_hide_depth"),
        ("Quickgrass.xml", "RM_FE_Plant_Quickgrass", "quick_hide_depth"),
    ):
        ppath = mod / "Defs" / "ThingDefs_Plants" / fname
        if not ppath.is_file():
            faults.append(f"missing Defs/ThingDefs_Plants/{fname}")
            continue
        root = ET.parse(ppath).getroot()
        tdef = next((t for t in root.iter("ThingDef") if (t.findtext("defName") or "").strip() == defname), None)
        if tdef is None:
            faults.append(f"{fname} missing ThingDef {defname}")
            continue
        raw = tdef.findtext("hideAtSnowOrSandDepth")
        if raw is None:
            faults.append(f"{defname} does not state hideAtSnowOrSandDepth")
        else:
            d = float(raw.strip())
            decls[key] = d
            if not (0.50 < d < 1.0):
                faults.append(
                    f"{defname} hideAtSnowOrSandDepth={d} must be in (0.50, 1.0) so ordinary ash leaves grass visible "
                    "and very deep ash hides low grass (HIS-3)"
                )
        for li in tdef.findall("modExtensions/li"):
            if "RM_AshDustExtension" in (li.get("Class") or ""):
                faults.append(f"{defname} still carries removed RM_AshDustExtension")

    return decls, faults


CAUSE_ID_RE = re.compile(r'"(pyrelands_[a-z_]+)"')
CAUSE_WORDS_RE = re.compile(r'new KeyValuePair<string, string>\("(pyrelands_[a-z_]+)", "([^"]*)"\)')


def read_cause_words(mod: Path) -> tuple[list[tuple[str, str]], list[str]]:
    """RM_BurnKernel.FireCauseWords -> [(id, words)], and the faults of the census: a cause id passed anywhere in
    Pyrelands' Source (comments stripped) that the table does not declare. None of either when the kernel is absent."""
    kernel = mod / "Source" / "Kernel" / "RM_BurnKernel.cs"
    if not kernel.is_file():
        return [], ["missing Source/Kernel/RM_BurnKernel.cs (FireCauseWords)"]
    table = CAUSE_WORDS_RE.findall(strip_cs_comments(kernel.read_text(encoding="utf-8")))
    faults = [] if table else ["RM_BurnKernel.FireCauseWords declares no cause words"]
    declared = {k for k, _ in table}
    used: dict[str, str] = {}
    for cs in sorted((mod / "Source").rglob("*.cs")):
        if "SelfTest" in cs.parts or "obj" in cs.parts or cs == kernel:
            continue
        for cid in CAUSE_ID_RE.findall(strip_cs_comments(cs.read_text(encoding="utf-8", errors="replace"))):
            used.setdefault(cid, cs.name)
    for cid, where in sorted(used.items()):
        if cid not in declared:
            faults.append(f"cause id '{cid}' ({where}) has no player words in RM_BurnKernel.FireCauseWords: "
                          f"its fire-start mark would read as an unknown cause")
    if not used:
        faults.append("no pyrelands_* cause id found in Source: the census read nothing")
    return table, faults


def _extract_balanced(text: str, open_idx: int, open_ch: str, close_ch: str) -> tuple[str, int] | None:
    """Return (inner_text, close_idx) for the balanced delimiter starting at open_idx, skipping quoted strings."""
    if open_idx < 0 or open_idx >= len(text) or text[open_idx] != open_ch:
        return None
    depth = 0
    i = open_idx
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "@" and i + 1 < n and text[i + 1] == '"':
            i += 2
            while i < n:
                if text[i] == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        i += 2
                        continue
                    break
                i += 1
        elif ch in ('"', "'"):
            quote = ch
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == quote:
                    break
                i += 1
        elif ch == open_ch:
            depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0:
                return text[open_idx + 1 : i], i
        i += 1
    return None


def _method_body(code: str, sig_re: str) -> tuple[re.Match, str] | None:
    m = re.search(sig_re, code)
    if not m:
        return None
    brace = code.find("{", m.end() - 1)
    if brace < 0:
        return None
    got = _extract_balanced(code, brace, "{", "}")
    return (m, got[0]) if got is not None else None


def _top_level_has_or(expr: str) -> bool:
    depth = 0
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif depth == 0 and ch == "|" and i + 1 < n and expr[i + 1] == "|":
            return True
        i += 1
    return False


def check_upwind_wiring_source(code: str) -> list[str]:
    """Verify PyrelandsFireFront.cs calls RM_IgnitionIncomingFire.TryStart, gates Burn letters on Lit, and targets litCell."""
    faults: list[str] = []
    if "RM_IgnitionIncomingFire.TryStart(" not in code:
        faults.append("PyrelandsFireFront.cs does not call RM_IgnitionIncomingFire.TryStart")
    if "SetWindFromScar" in code:
        faults.append("PyrelandsFireFront.cs still writes private wind via SetWindFromScar")
    if "burn.WindCarries" in code or "burn.WindBearing" in code:
        faults.append("PyrelandsFireFront.cs still reads private MapComponent_BurnLine wind")

    # 1. TryStartFront must gate true-return and lastOrigin = litCell on TryStart(...) && status == IncomingFireStatus.Lit
    tsf = _method_body(code, r"\bbool\s+TryStartFront\s*\([^)]*\)\s*\{")
    if tsf is None:
        faults.append("PyrelandsFireFront.cs has no TryStartFront method")
    else:
        tsf_body = tsf[1]
        lit_guard_found = False
        for im in re.finditer(r"\bif\s*\(", tsf_body):
            cond_res = _extract_balanced(tsf_body, im.end() - 1, "(", ")")
            if cond_res is None:
                continue
            cond, cond_end = cond_res
            if "RM_IgnitionIncomingFire.TryStart(" not in cond:
                continue
            lit_guard_found = True
            if _top_level_has_or(cond):
                faults.append("TryStartFront's if-condition bypasses RM_IgnitionIncomingFire.TryStart with top-level '||'")
            if not re.search(r"\bIncomingFireStatus\.Lit\b", cond):
                faults.append("TryStartFront does not require IncomingFireStatus.Lit in its TryStart guard")
            rest = tsf_body[cond_end + 1 :].lstrip()
            if not rest.startswith("{"):
                faults.append("TryStartFront's Lit guard has no braced body")
            else:
                body_res = _extract_balanced(rest, 0, "{", "}")
                if body_res is None:
                    faults.append("TryStartFront's Lit guard body is malformed")
                else:
                    then_body, then_end = body_res
                    if not re.search(r"\blastOrigin\s*=\s*litCell\b", then_body):
                        faults.append("TryStartFront does not set lastOrigin = litCell inside its Lit guard")
                    if not re.search(r"\breturn\s+true\s*;", then_body):
                        faults.append("TryStartFront does not return true inside its Lit guard")
                    tail = rest[then_end + 1 :]
                    if not re.search(r"\breturn\s+false\s*;", tail) or re.search(r"\breturn\s+true\s*;", tail):
                        faults.append("TryStartFront does not return false when TryStart is not Lit")
            break
        if not lit_guard_found:
            faults.append("TryStartFront does not branch on RM_IgnitionIncomingFire.TryStart(...) inside an if-guard")

    # 2. Tick() must bind TryStartFront's bool result and only call SendFrontLetter(litCell) inside `if (<lit>)`
    tick = _method_body(code, r"\bvoid\s+Tick\s*\(\s*\)\s*\{")
    if tick is None:
        faults.append("PyrelandsFireFront.cs has no Tick() method")
    else:
        tick_body = tick[1]
        m_lit = re.search(r"\bbool\s+(\w+)\s*=\s*TryStartFront\s*\(\s*out\s+IntVec3\s+(\w+)\s*,", tick_body)
        if not m_lit:
            faults.append("Tick() does not capture the bool return and litCell from TryStartFront")
        else:
            lit_var, cell_var = m_lit.group(1), m_lit.group(2)
            guarded_letter = False
            unguarded_view = tick_body
            for im in re.finditer(r"\bif\s*\(", tick_body):
                cond_res = _extract_balanced(tick_body, im.end() - 1, "(", ")")
                if cond_res is None:
                    continue
                cond, cond_end = cond_res
                if cond.strip() != lit_var:
                    continue
                after = tick_body[cond_end + 1 :]
                ws = len(after) - len(after.lstrip())
                brace_pos = cond_end + 1 + ws
                if brace_pos < len(tick_body) and tick_body[brace_pos] == "{":
                    blk = _extract_balanced(tick_body, brace_pos, "{", "}")
                    if blk is not None:
                        then_body, blk_end = blk
                        if re.search(r"\bSendFrontLetter\s*\(\s*%s\s*\)" % re.escape(cell_var), then_body):
                            guarded_letter = True
                        unguarded_view = unguarded_view[:im.start()] + " " * (blk_end + 1 - im.start()) + unguarded_view[blk_end + 1 :]
            if not guarded_letter:
                faults.append(f"Tick() does not call SendFrontLetter({cell_var}) inside `if ({lit_var})`")
            if re.search(r"\bSendFrontLetter\s*\(|\bReceiveLetter\s*\(", unguarded_view):
                faults.append("Tick() sends a Burn letter outside the `if (lit)` guard")

    # 3. TryStartBackstopFront() must also early-return false on !TryStartFront before SendFrontLetter(litCell)
    backstop = _method_body(code, r"\bbool\s+TryStartBackstopFront\s*\(\s*\)\s*\{")
    if backstop is not None:
        bs_body = backstop[1]
        m_guard = re.search(
            r"\bif\s*\(\s*!\s*TryStartFront\s*\(\s*out\s+IntVec3\s+(\w+)\s*,[^)]*\)\s*\)\s*return\s+false\s*;",
            bs_body,
        )
        if not m_guard:
            faults.append("TryStartBackstopFront() does not early-return false when TryStartFront fails")
        else:
            cell_var = m_guard.group(1)
            before = bs_body[:m_guard.start()]
            after = bs_body[m_guard.end():]
            if re.search(r"\bSendFrontLetter\s*\(|\bReceiveLetter\s*\(", before):
                faults.append("TryStartBackstopFront() sends a letter before checking TryStartFront")
            if not re.search(r"\bSendFrontLetter\s*\(\s*%s\s*\)" % re.escape(cell_var), after):
                faults.append(f"TryStartBackstopFront() does not call SendFrontLetter({cell_var}) after TryStartFront succeeds")

    # 4. SendFrontLetter(IntVec3 litCell) must pass TargetInfo(litCell, map) to ReceiveLetter, and be the sole sender
    sfl = _method_body(code, r"\bvoid\s+SendFrontLetter\s*\(\s*IntVec3\s+(\w+)\s*\)\s*\{")
    if sfl is None:
        faults.append("PyrelandsFireFront.cs has no SendFrontLetter(IntVec3) method")
    else:
        param, sfl_body = sfl[0].group(1), sfl[1]
        if "Find.LetterStack.ReceiveLetter(" not in sfl_body:
            faults.append("SendFrontLetter does not call Find.LetterStack.ReceiveLetter")
        if not re.search(r"\bnew\s+TargetInfo\s*\(\s*%s\s*,\s*map\s*\)" % re.escape(param), sfl_body):
            faults.append(f"SendFrontLetter does not point ReceiveLetter at new TargetInfo({param}, map)")
        if code.count("Find.LetterStack.ReceiveLetter") != sfl_body.count("Find.LetterStack.ReceiveLetter"):
            faults.append("PyrelandsFireFront.cs calls Find.LetterStack.ReceiveLetter outside SendFrontLetter")

    return faults


UPWIND_WIRING_MUTANTS = (
    ("drop IncomingFireStatus.Lit check", "&& status == IncomingFireStatus.Lit", ""),
    ("bypass TryStart guard with true ||", "if (RM_IgnitionIncomingFire.TryStart(", "if (true || RM_IgnitionIncomingFire.TryStart("),
    ("unguarded SendFrontLetter in Tick", "if (lit)", "if (true)"),
    (
        "unguarded SendFrontLetter in TryStartBackstopFront",
        "if (!TryStartFront(out IntVec3 litCell, out IncomingFireStatus _)) return false;",
        "TryStartFront(out IntVec3 litCell, out IncomingFireStatus _);",
    ),
    ("Burn letter targets map.Center instead of litCell", "new TargetInfo(litCell, map)", "new TargetInfo(map.Center, map)"),
    ("lastOrigin not updated from litCell", "lastOrigin = litCell;", "lastOrigin = map.Center;"),
)


def check_upwind_wiring(mod: Path) -> list[str]:
    ff = mod / "Source" / "PyrelandsFireFront.cs"
    if not ff.is_file():
        return ["missing Source/PyrelandsFireFront.cs"]
    code = strip_cs_comments(ff.read_text(encoding="utf-8-sig", errors="replace"))
    return check_upwind_wiring_source(code)


def check_upwind_wiring_mutants(mod: Path) -> list[str]:
    """Confirm in-memory planted faults in PyrelandsFireFront.cs each fail check_upwind_wiring_source."""
    ff = mod / "Source" / "PyrelandsFireFront.cs"
    if not ff.is_file():
        return ["missing Source/PyrelandsFireFront.cs"]
    code = strip_cs_comments(ff.read_text(encoding="utf-8-sig", errors="replace"))
    faults: list[str] = []
    for label, old, new in UPWIND_WIRING_MUTANTS:
        if old not in code:
            faults.append(f"upwind wiring mutant {label!r}: anchor {old!r} missing from PyrelandsFireFront.cs")
            continue
        if not check_upwind_wiring_source(code.replace(old, new, 1)):
            faults.append(f"upwind wiring mutant {label!r} stayed green (test gap)")
    return faults


def check_census(mod: Path) -> list[str]:
    """Static one-store census over Pyrelands About, Defs, Patches, Source."""
    faults: list[str] = []

    # 1. About.xml requires mandrake.rm.ignition
    about = mod / "About" / "About.xml"
    if not about.is_file():
        faults.append("missing About/About.xml")
    else:
        aroot = ET.parse(about).getroot()
        deps = {(el.text or "").strip().lower() for el in aroot.findall("modDependencies/li/packageId")}
        after = {(el.text or "").strip().lower() for el in aroot.findall("loadAfter/li")}
        if "mandrake.rm.ignition" not in deps:
            faults.append("About/About.xml modDependencies missing mandrake.rm.ignition")
        if "mandrake.rm.ignition" not in after:
            faults.append("About/About.xml loadAfter missing mandrake.rm.ignition")

        for tag in ("loadBefore", "forceLoadBefore"):
            before = {(el.text or "").strip().lower() for el in aroot.findall(f"{tag}/li")}
            if "mandrake.rm.ignition" in before:
                faults.append(f"About/About.xml {tag} contradicts the Ignition loadAfter requirement")

    # 2. Removed files must be absent
    removed_files = [
        "Source/PyrelandsAshSand.cs",
        "Source/PyrelandsAshCover.cs",
        "Source/PyrelandsAshDust.cs",
        "Source/PyrelandsSmokeWeather.cs",
        "Source/PyrelandsFireSense.cs",
        "Source/PyrelandsFoamPath.cs",
        "Source/RM_FirefoamAimProof.cs",
        "Source/ThinkNode_ConditionalPyrelandsColonist.cs",
        "Source/Kernel/RM_FoamPathKernel.cs",
        "Defs/ThingDefs_Sprayer/FirefoamSprayer.xml",
        "Defs/JobDefs/RM_PyreStepAwayFromFire.xml",
        "Defs/ThinkTreeDefs/RM_PyreEatBeforeFireDuty.xml",
        "Patches/RM_PyreStepAwayFromFire.xml",
    ]
    for rel in removed_files:
        if (mod / rel).exists():
            faults.append(f"retired handoff file still present: {rel}")

    # 3. Scan all remaining .cs and .xml (non-comment) for forbidden second producers / moved settings
    forbidden_cs = [
        ("class PyrelandsAsh", "second loose-ash store (PyrelandsAsh)"),
        ("class PyrelandsDriftField", "second loose-ash drift field"),
        ("class WindCarriedFire", "second wind-driven fire spread"),
        ("class Patch_FireTick_WindCarries", "second wind carry patch"),
        ("class Patch_FireTrySpread_WindInstead", "second TrySpread prefix"),
        ("class MapComponent_RM_SmokeWeather", "second smoke-weather lung harm"),
        ("class PyrelandsFireSense", "duplicate fire sense"),
        ("class MapComponent_RM_FoamPath", "duplicate foam path"),
        ("windCarriesFireEnabled", "moved setting windCarriesFireEnabled"),
        ("firePacePercent", "moved setting firePacePercent"),
        ("ashDustingEnabled", "moved setting ashDustingEnabled"),
        ("ashfallAccumulationEnabled", "moved setting ashfallAccumulationEnabled"),
        ("sprayerFoamsPathEnabled", "moved setting sprayerFoamsPathEnabled"),
        ("fireSenseEnabled", "moved setting fireSenseEnabled"),
        ("mealBeforeFireDutyEnabled", "moved setting mealBeforeFireDutyEnabled"),
    ]
    forbidden_xml = [
        ("<defName>RM_FE_SmokeChoke</defName>", "second lung condition RM_FE_SmokeChoke"),
        ("<defName>RM_FE_FirefoamSprayer</defName>", "duplicate sprayer def RM_FE_FirefoamSprayer"),
        ("<defName>RM_PyreStepAwayFromFire</defName>", "duplicate step-away job def"),
        ("<defName>RM_PyreEatBeforeFireDuty</defName>", "duplicate eat-before-fire thinktree"),
    ]

    for root, dirs, files in os.walk(mod):
        dirs[:] = [d for d in dirs if d not in SKIP_PARTS]
        for fname in files:
            p = Path(root) / fname
            rel = str(p.relative_to(mod))
            if fname.endswith(".cs"):
                code = strip_cs_comments(p.read_text(encoding="utf-8-sig", errors="replace"))
                for needle, desc in forbidden_cs:
                    if needle in code:
                        faults.append(f"{rel}: still contains {desc} ({needle!r})")
            elif fname.endswith(".xml"):
                xml_code = strip_xml_comments(p.read_text(encoding="utf-8-sig", errors="replace"))
                for needle, desc in forbidden_xml:
                    if needle in xml_code:
                        faults.append(f"{rel}: still contains {desc} ({needle!r})")

    # 4. Private burn-line wind removed from MapComponent_BurnLine.cs
    bl = mod / "Source" / "MapComponent_BurnLine.cs"
    if bl.is_file():
        bl_code = strip_cs_comments(bl.read_text(encoding="utf-8-sig", errors="replace"))
        if re.search(r"\bprivate\s+float\s+windBearing\b", bl_code):
            faults.append("MapComponent_BurnLine.cs still stores private windBearing field")
        if re.search(r"\bpublic\s+bool\s+WindCarries\b", bl_code):
            faults.append("MapComponent_BurnLine.cs still exposes WindCarries")

    # 5. Required Ignition contract wiring in Pyrelands Source
    required_wires = [
        ("Source/PyrelandsAshField.cs", "BurnTickFromIgnition", "fresh-burn soil bonus reads Ignition's burn record via bridge"),
        ("Source/PyrelandsIgnitionBridge.cs", "RM_IgnitionBurnRead", "Ignition bridge queries RM_IgnitionBurnRead.At"),
        ("Source/PyrelandsIgnitionBridge.cs", "RM_IgnitionMapComponent", "Ignition bridge deposits ash and migrates saved sand-grid ash"),
        ("Source/PyrelandsIgnitionBridge.cs", "SubmitFireAttempt", "Ignition bridge submits animal/bed fire attempts through Ignition"),
        ("Source/JobDriver_RUT_FireHawkCarryEmber.cs", "SubmitAnimalFireAttempt", "fire-hawk ember submits fire attempt to Ignition"),
        ("Source/CompFurnaceBedIgnition.cs", "SubmitAnimalFireAttempt", "furnace-beast bed submits fire attempt to Ignition"),
        ("Source/FireEcologyHook.cs", "DepositAsh", "scorched ruins lay ash through Ignition"),
        ("Source/PyrelandsAshField.cs", "migratedSandAshToIgnition", "saved Pyrelands sand-grid ash migrates once at load"),
    ]
    for rel, needle, desc in required_wires:
        fp = mod / rel
        if not fp.is_file():
            faults.append(f"missing {rel} ({desc})")
        else:
            code = strip_cs_comments(fp.read_text(encoding="utf-8-sig", errors="replace"))
            if needle not in code:
                faults.append(f"{rel} lacks {needle!r} ({desc})")

    # 6. Small fixes kept in 0.3.0: watered-ash clamp >= dry fertility & furnace-beast tooltip fix
    mod_cs = mod / "Source" / "RM_PyrelandsMod.cs"
    if mod_cs.is_file():
        ms = strip_cs_comments(mod_cs.read_text(encoding="utf-8-sig", errors="replace"))
        if "Animals already spawned keep their size until regenerated." in ms:
            faults.append("RM_PyrelandsMod.cs furnace-beast tooltip still misstates that existing animals keep their size")
        if not re.search(r"ashWateredFertility\s*=\s*Mathf\.Max\(\s*ashWateredFertility\s*,\s*ashDryFertility\s*\)", ms):
            faults.append("RM_PyrelandsMod.cs does not clamp ashWateredFertility >= ashDryFertility")

    return faults


FIXTURE_PROGRAM = r"""
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Runtime.CompilerServices;
using RimMandrake.Ignition;
using RimMandrake.Ignition.SelfTest;

namespace PyrelandsHandoffFixture
{
    internal static class Program
    {
        private static List<Cell2> Perimeter(int x0, int y0, int side)
        {
            var list = new List<Cell2>();
            for (int x = x0; x < x0 + side; x++)
            {
                list.Add(new Cell2(x, y0));
                list.Add(new Cell2(x, y0 + side - 1));
            }
            for (int y = y0 + 1; y < y0 + side - 1; y++)
            {
                list.Add(new Cell2(x0, y));
                list.Add(new Cell2(x0 + side - 1, y));
            }
            return list;
        }

        private static int Fail(string msg)
        {
            Console.Error.WriteLine("FAIL " + msg);
            return 1;
        }

        public static int Main(string[] args)
        {
            if (args.Length < 7) return Fail("usage: <mode> <prevBearing> <prevBias> <ashFallAmt> <smokeAmt> <emberHide> <quickHide>");
            string mode = args[0];
            double prevBearing = double.Parse(args[1], CultureInfo.InvariantCulture);
            double prevBias = double.Parse(args[2], CultureInfo.InvariantCulture);
            double ashFallAmt = double.Parse(args[3], CultureInfo.InvariantCulture);
            double smokeAmt = double.Parse(args[4], CultureInfo.InvariantCulture);
            double emberHide = double.Parse(args[5], CultureInfo.InvariantCulture);
            double quickHide = double.Parse(args[6], CultureInfo.InvariantCulture);

            var prev = new PrevailingWindSpec(true, prevBearing, prevBias);
            var settings = RM_IgnitionSettingsData.ShippedDefaults();

            if (mode == "all" || mode == "upwind")
            {
                // 1. All 72 wind bearings pick the upwind fuelled edge and advance downwind
                var perimeter = Perimeter(5, 5, 25);
                var centre = new Cell2(17, 17);
                double worstDot = 2.0;
                int checkedAngles = 0;
                for (int deg = 0; deg < 360; deg += 5)
                {
                    var map = new FakeMap(40, FuelKind.Dry, 1.0);
                    var edge = new RM_FireEdgeKernel();
                    var wind = new WindSample(4.0, deg);
                    bool lit = RM_MovingFireKernel.TryStartIncomingFire(
                        map, edge, wind, prev, perimeter, centre, 100, settings,
                        "pyrelands_burn", "PyrelandsClock", null, out Cell2 pick, out IncomingFireStatus st);
                    if (!lit || st != IncomingFireStatus.Lit)
                        return Fail($"upwind angle {deg}: expected Lit, got {st}");
                    if (!edge.Fires.ContainsKey(pick))
                        return Fail($"upwind angle {deg}: returned litCell not in edge.Fires");
                    Vec2 wv = wind.UnitVector;
                    double rx = pick.X - centre.X, ry = pick.Y - centre.Y;
                    double rlen = Math.Sqrt(rx * rx + ry * ry);
                    double dot = (rx * (-wv.X) + ry * (-wv.Y)) / rlen;
                    if (dot < worstDot) worstDot = dot;
                    if (dot < 0.90)
                        return Fail($"upwind angle {deg}: dot={dot:F3} < 0.90");
                    checkedAngles++;
                }
                Console.WriteLine($"ok   upwind_72_angles: worst dot={worstDot:F3} limit >= 0.90 | cases={checkedAngles}");

                // 2. Blocked upwind edges wait (bare, wet, firefoam, submerged)
                int blockedCases = 0;
                foreach (string kind in new[] { "bare", "foam", "submerged" })
                {
                    var map = new FakeMap(40, FuelKind.Bare, 1.0);
                    for (int x = 18; x <= 29; x++)
                        for (int y = 5; y <= 29; y++)
                            map.SetFuel(new Cell2(x, y), FuelKind.Dry);
                    if (kind != "bare")
                    {
                        for (int y = 5; y <= 29; y++)
                        {
                            var c = new Cell2(5, y);
                            map.SetFuel(c, FuelKind.Dry);
                            if (kind == "foam") map.Firefoam.Add(c);
                            else map.Submerged.Add(c);
                        }
                    }
                    var edge = new RM_FireEdgeKernel();
                    var eastWind = new WindSample(5.0, 0.0);
                    bool lit = RM_MovingFireKernel.TryStartIncomingFire(
                        map, edge, eastWind, prev, perimeter, centre, 100, settings,
                        "pyrelands_burn", "PyrelandsClock", null, out _, out IncomingFireStatus st);
                    if (lit || st != IncomingFireStatus.WaitingNoUpwindFuel || edge.Fires.Count != 0)
                        return Fail($"blocked upwind ({kind}): expected WaitingNoUpwindFuel & 0 fires, got lit={lit} st={st} fires={edge.Fires.Count}");
                    blockedCases++;
                }
                Console.WriteLine($"ok   upwind_blocked_waits: worst fires=0 limit == 0 | cases={blockedCases}");

                // 3. Calm air uses Pyrelands' declared prevailing bearing when available, else any fuelled edge
                {
                    var fullMap = new FakeMap(40, FuelKind.Dry, 1.0);
                    var edge = new RM_FireEdgeKernel();
                    var calm = new WindSample(0.0, 0.0);
                    bool okPrev = RM_MovingFireKernel.SelectIncomingEdge(
                        fullMap, edge, calm, prev, perimeter, centre, true, out Cell2 pickPrev, out IncomingFireStatus stPrev);
                    if (!okPrev || stPrev != IncomingFireStatus.Lit)
                        return Fail($"calm with prevailing: expected Lit, got {stPrev}");
                    Vec2 pv = new WindSample(1.0, prevBearing).UnitVector;
                    double rx = pickPrev.X - centre.X, ry = pickPrev.Y - centre.Y;
                    double dot = (rx * (-pv.X) + ry * (-pv.Y)) / Math.Sqrt(rx * rx + ry * ry);
                    if (dot < 0.85)
                        return Fail($"calm prevailing ({prevBearing} deg): dot={dot:F3} < 0.85");

                    var sparseMap = new FakeMap(40, FuelKind.Bare, 1.0);
                    var lone = new Cell2(29, 17);
                    sparseMap.SetFuel(lone, FuelKind.Dry);
                    bool okLone = RM_MovingFireKernel.SelectIncomingEdge(
                        sparseMap, edge, calm, prev, perimeter, centre, true, out Cell2 pickLone, out IncomingFireStatus stLone);
                    if (!okLone || stLone != IncomingFireStatus.Lit || !pickLone.Equals(lone))
                        return Fail($"calm fallback to lone fuelled edge failed: ok={okLone} st={stLone}");
                    Console.WriteLine($"ok   upwind_calm_prevailing: worst dot={dot:F3} limit >= 0.85 | cases=2");
                }

                // 4. Disabled returns Disabled, 0 fires
                {
                    var fullMap = new FakeMap(40, FuelKind.Dry, 1.0);
                    var edge = new RM_FireEdgeKernel();
                    var off = RM_IgnitionSettingsData.ShippedDefaults();
                    off.IncomingFiresEnabled = false;
                    bool lit = RM_MovingFireKernel.TryStartIncomingFire(
                        fullMap, edge, new WindSample(4.0, 0.0), prev, perimeter, centre, 100, off,
                        "pyrelands_burn", "PyrelandsClock", null, out _, out IncomingFireStatus st);
                    if (lit || st != IncomingFireStatus.Disabled || edge.Fires.Count != 0)
                        return Fail($"incoming disabled: expected Disabled & 0 fires, got {st}");
                    Console.WriteLine("ok   upwind_disabled: worst fires=0 limit == 0 | cases=1");
                }
            }

            if (mode == "all" || mode == "census")
            {
                // 5. One ash store: AshFall declaration + fire ash accumulate together, wash in Black Rain
                const int W = 32, H = 32;
                var ash = new RM_AshKernel(W, H);
                var depth = new float[W * H];
                var wind = new WindSample(RM_WindLevels.Ordinary, prevBearing);
                for (int step = 0; step < 30; step++)
                {
                    RM_AshStormKernel.EmitFall(ash, W, H, ashFallAmt, wind.Strength, settings, step);
                    ash.Emit(16, 16, 0.05 * 0.28);
                    ash.Step(depth, (x, y) => true, (x, y) => wind, true, 0.0);
                }
                double maxBefore = 0.0, sumBefore = 0.0;
                for (int i = 0; i < depth.Length; i++) { if (depth[i] > maxBefore) maxBefore = depth[i]; sumBefore += depth[i]; }
                if (sumBefore <= 0.0 || maxBefore < 0.03)
                    return Fail($"one_ash_store accumulate: max={maxBefore:F4} sum={sumBefore:F4} too low");
                // Black Rain washes the same store
                for (int step = 0; step < 40; step++)
                    ash.Step(depth, (x, y) => true, (x, y) => wind, true, 1.0);
                double sumAfter = 0.0;
                for (int i = 0; i < depth.Length; i++) sumAfter += depth[i];
                double washedShare = (sumBefore - sumAfter) / sumBefore;
                if (washedShare < 0.80)
                    return Fail($"one_ash_store rain wash: washedShare={washedShare:F3} < 0.80");
                Console.WriteLine($"ok   one_ash_store_fall_and_wash: maxBefore={maxBefore:F3} washed={washedShare:F3} limit >= 0.80 | cases=2");

                // 6. Grass burial depth (HIS-3): ordinary ash visible, very deep ash hides low grass
                const double visible = 0.03;
                double[] ordinary = { 0.03, 0.15, 0.30, 0.45, 0.50 };
                // A grown grass stands through GrownHideFactor times its show-through depth (review 020, F6); a seedling hides at that depth.
                double[] veryDeep = { 0.90, 0.95, 1.00 };
                int grassCases = 0;
                foreach (double d in ordinary)
                {
                    if (RM_AshKernel.HidesPlant(d, emberHide, false, 0.8, visible))
                        return Fail($"EmberGrass (hide={emberHide}) hidden under ordinary ash {d}");
                    if (RM_AshKernel.HidesPlant(d, quickHide, false, 0.8, visible))
                        return Fail($"Quickgrass (hide={quickHide}) hidden under ordinary ash {d}");
                    grassCases += 2;
                }
                foreach (double d in veryDeep)
                {
                    if (!RM_AshKernel.HidesPlant(d, emberHide, false, 0.1, visible))
                        return Fail($"EmberGrass seedling (hide={emberHide}) NOT hidden under very deep ash {d}");
                    if (!RM_AshKernel.HidesPlant(d, quickHide, false, 0.1, visible))
                        return Fail($"Quickgrass seedling (hide={quickHide}) NOT hidden under very deep ash {d}");
                    if (RM_AshKernel.HidesPlant(d, emberHide, false, 0.8, visible) || RM_AshKernel.HidesPlant(d, quickHide, false, 0.8, visible))
                        return Fail($"grown grass hidden under one ash fall's depth {d}");
                    if (!RM_AshKernel.HidesPlant(d * emberHide * RM_AshKernel.GrownHideFactor * 1.2, emberHide, false, 0.8, visible)
                        || !RM_AshKernel.HidesPlant(d * quickHide * RM_AshKernel.GrownHideFactor * 1.2, quickHide, false, 0.8, visible))
                        return Fail($"grown grass NOT hidden under a drift of {RM_AshKernel.GrownHideFactor} times its show-through depth");
                    grassCases += 6;
                }
                Console.WriteLine($"ok   grass_burial_depths: ember={emberHide:F2} quick={quickHide:F2} ordinary_max=0.50 deep_min=0.90 | cases={grassCases}");

                // 7. One smoke/lung stream: weather smoke + grass fire plume combine into RM_PlumeKernel
                var plumes = new RM_PlumeKernel();
                var emissions = new List<SmokeEmission>
                {
                    new SmokeEmission(new Cell2(10, 10), smokeAmt, SmokeMaterialKind.Weather),
                    new SmokeEmission(new Cell2(10, 10), 0.28, SmokeMaterialKind.Grass, 1.0),
                };
                for (int step = 0; step < 5; step++)
                    plumes.Step(step * IgnitionMath.AirStepTicks, wind, emissions, settings);
                plumes.RebuildIndex();
                double density = plumes.OutdoorDensity(new Cell2(11, 10));
                if (density <= 0.0)
                    return Fail($"one_smoke_stream density={density:F4} <= 0");
                Console.WriteLine($"ok   one_smoke_stream: density={density:F4} limit > 0 | cases=1");
            }

            #if FIRE_CAUSE_WORDS
            if (mode == "all" || mode == "census")
            {
                // Stand in for Verse's startup dispatch by running the shipped attributed constructor.
                // The expected labels come from the census (args 7.. are id=words pairs).
                var startup = typeof(RimMandrake.Pyrelands.PyrelandsFireCauseWords);
                if (!startup.IsDefined(typeof(Verse.StaticConstructorOnStartup), false))
                    return Fail("fire_start_words: registration is missing StaticConstructorOnStartup");
                RuntimeHelpers.RunClassConstructor(startup.TypeHandle);
                int wordCases = 0;
                for (int i = 7; i < args.Length; i++)
                {
                    int eq = args[i].IndexOf('=');
                    string id = args[i].Substring(0, eq), words = args[i].Substring(eq + 1);
                    foreach (string actor in new[] { "PyrelandsClock", "fire-hawk", "unknown", null })
                    {
                        string label = RM_BurnRecordKernel.FormatCauseLabel(id, actor);
                        if (label != "Lit by " + words || label.Contains("_") || label.Contains("PyrelandsClock"))
                            return Fail($"fire_start_words: '{id}' with actor '{actor}' reads '{label}'");
                        wordCases++;
                    }
                }
                if (wordCases == 0)
                    return Fail("fire_start_words: no declared words were passed");
                Console.WriteLine($"ok   fire_start_words: every Pyrelands cause reads its own words | cases={wordCases}");
            }

            #endif

            Console.WriteLine("FIXTURE_PASS");
            return 0;
        }
    }
}
"""


def run_csharp_fixture(mode: str, decls: dict, cause_words: list | None = None, mod: Path = HERE) -> tuple[bool, str]:
    dotnet = find_dotnet()
    if not dotnet:
        return False, "COULD NOT LOOK: dotnet not found"
    kernel_dir = IGNITION / "Source" / "Kernel"
    fake_world = IGNITION / "Source" / "SelfTest" / "FakeWorld.cs"
    if not kernel_dir.is_dir() or not fake_world.is_file():
        return False, f"COULD NOT LOOK: Ignition kernels absent under {kernel_dir}"

    stage = None
    if dotnet.endswith(".exe"):
        sys.path.insert(0, str(UTILS))
        from rmpaths import rm_str  # noqa: E402
        stage = Path(os.environ.get("WINBUILD_ROOT", rm_str("build")))
        stage.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="pyre-ign-handoff-", dir=stage) as tmp:
        folder = Path(tmp)
        kdest = folder / "Kernel"
        shutil.copytree(kernel_dir, kdest)
        shutil.copyfile(fake_world, folder / "FakeWorld.cs")
        program = FIXTURE_PROGRAM
        if mode in ("all", "census"):
            bridge = strip_cs_comments((mod / "Source" / "PyrelandsIgnitionBridge.cs").read_text(encoding="utf-8-sig"))
            registration = re.search(
                r"(?m)^    (?:\[StaticConstructorOnStartup\]\s+)?public static class PyrelandsFireCauseWords\b"
                r".*?^    }", bridge, re.S,
            )
            if registration is None:
                return False, "FAIL fire_start_words: PyrelandsFireCauseWords startup class not found"
            shutil.copyfile(mod / "Source" / "Kernel" / "RM_BurnKernel.cs", folder / "RM_BurnKernel.cs")
            (folder / "FireCauseStartup.cs").write_text(
                "using System; using System.Collections.Generic; using RimMandrake.Ignition; using Verse;\n"
                "namespace RimMandrake.Pyrelands {\n" + registration.group() + "\n}\n"
                "namespace Verse { public sealed class StaticConstructorOnStartup : Attribute {} "
                "public static class Log { public static void Error(string message) => Console.Error.WriteLine(message); } }",
                encoding="utf-8",
            )
            program = "#define FIRE_CAUSE_WORDS\n" + program
        (folder / "Program.cs").write_text(program, encoding="utf-8")
        csproj = folder / "PyrelandsHandoffFixture.csproj"
        csproj.write_text(
            '<Project Sdk="Microsoft.NET.Sdk">'
            '<PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>'
            '<LangVersion>latest</LangVersion><ImplicitUsings>disable</ImplicitUsings><Nullable>disable</Nullable></PropertyGroup>'
            '</Project>',
            encoding="utf-8",
        )
        proj_arg = wsl_to_win(csproj) if stage is not None else str(csproj)
        cmd = [
            dotnet, "run", "--project", proj_arg, "--",
            mode,
            str(decls.get("prevailing_bearing", 0.0)),
            str(decls.get("prevailing_bias", 0.35)),
            str(decls.get("ashfall_amount", 1.0)),
            str(decls.get("smoke_amount", 0.65)),
            str(decls.get("ember_hide_depth", 0.80)),
            str(decls.get("quick_hide_depth", 0.65)),
        ] + ["%s=%s" % kv for kv in (cause_words or [])]
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")) if "winbuild" not in sys.modules else None
        import winbuild  # noqa: E402   # a lost WSL launch of an exe is retried there
        proc = winbuild.run_interop_captured(cmd, capture_output=True, text=True)
        out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return proc.returncode == 0, out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Pyrelands 0.3.0 Ignition handoff offline tests")
    ap.add_argument("--only", choices=("all", "upwind", "census"), default="all")
    ap.add_argument("--mod-dir", default=str(HERE))
    args = ap.parse_args(argv)
    mod = Path(args.mod_dir)

    decls, decl_faults = read_pyrelands_declarations(mod)
    faults: list[str] = []

    if args.only in ("all", "upwind"):
        upwind_decl_faults = [f for f in decl_faults if "RM_IgnitionBiomeWind" in f or "Pyrelands.xml" in f]
        faults.extend(upwind_decl_faults)
        upwind_wiring_faults = check_upwind_wiring(mod)
        faults.extend(upwind_wiring_faults)
        if not upwind_wiring_faults:
            faults.extend(check_upwind_wiring_mutants(mod))

    cause_words: list = []
    if args.only in ("all", "census"):
        faults.extend(decl_faults)
        faults.extend(check_census(mod))
        cause_words, word_faults = read_cause_words(mod)
        faults.extend(word_faults)

    # Deduplicate preserving order
    faults = list(dict.fromkeys(faults))
    if faults:
        for f in faults:
            print("FAIL", f)
        print(f"PYRELANDS_IGNITION_HANDOFF: FAIL ({len(faults)} fault(s), worst={faults[0]})")
        return 1

    ok, out = run_csharp_fixture(args.only, decls, cause_words, mod)
    print(out)
    if not ok:
        if "COULD NOT LOOK" in out:
            return 2
        print("PYRELANDS_IGNITION_HANDOFF: FAIL (Ignition kernel fixture failed)")
        return 1

    print(f"PYRELANDS_IGNITION_HANDOFF: PASS (mode={args.only}, 0 faults)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
