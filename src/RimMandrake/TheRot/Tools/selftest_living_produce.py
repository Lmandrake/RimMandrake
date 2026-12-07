#!/usr/bin/env python3
"""selftest_living_produce.py -- TheRot's two living-produce fungal foods declare RM_LivingProduceExtension.

RIMMANDRAKE_RETARGET_LIVING_PRODUCE_PATCH_ROT_FOLDED:
RM_MapComponent_LivingProduce (mandrake.rm.environmentalhazards) warms any room holding stacks of
ThingDefs carrying RimMandrake.EnvironmentalHazards.RM_LivingProduceExtension. Historically an
UtinniPatches patch (RotDecayHarvest_LivingProduce.xml) tried to attach it behind FindMod
'RimUtinni: Rot Spore Kit' onto RUT_Glimmerslime / RUT_RawDulcis, which became inert when RotSporeKit
was absorbed into src/RimMandrake/TheRot and renamed RM_Glimmerslime / RM_RawDulcis.

Per the cross-mod contract rule (CLAUDE.md, A need that crosses two mods), TheRot (the item's mod)
declares the extension directly in RM_RotSporeKit_Flora.xml with MayRequire on
mandrake.rm.environmentalhazards, and the dead UtinniPatches patch is removed.

Run:
    python3 src/RimMandrake/TheRot/Tools/selftest_living_produce.py
"""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
THE_ROT = HERE.parent
REPO = THE_ROT.parents[2]

FLORA = THE_ROT / "Defs" / "ThingDefs_Plants" / "RM_RotSporeKit_Flora.xml"
ABOUT = THE_ROT / "About" / "About.xml"
DEAD_PATCH = REPO / "src" / "RimUtinni" / "UtinniPatches" / "Patches" / "RotDecayHarvest_LivingProduce.xml"
EXT_SOURCE = REPO / "src" / "RimMandrake" / "EnvironmentalHazards" / "Source" / "RM_LivingProduceExtension.cs"

ACTING_PKG = "mandrake.rm.environmentalhazards"
EXT_CLASS = "RimMandrake.EnvironmentalHazards.RM_LivingProduceExtension"
TARGETS = ("RM_Glimmerslime", "RM_RawDulcis")


def check_flora_xml(xml_text: str, targets=TARGETS) -> list[str]:
    """Return a list of contract violations for the target fungal food ThingDefs."""
    failures: list[str] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        return [f"XML parse error: {exc}"]

    if root.tag != "Defs":
        return [f"expected <Defs> root, found <{root.tag}>"]

    by_name: dict[str, list[ET.Element]] = {name: [] for name in targets}
    for td in root.findall("ThingDef"):
        dn = (td.findtext("defName") or "").strip()
        if dn in by_name:
            by_name[dn].append(td)

    for name in targets:
        defs = by_name[name]
        if len(defs) != 1:
            failures.append(f"{name}: expected 1 ThingDef, found {len(defs)}")
            continue
        td = defs[0]
        mod_exts = td.findall("modExtensions")
        if len(mod_exts) == 0:
            failures.append(f"{name}: missing <modExtensions> with {EXT_CLASS}")
            continue
        if len(mod_exts) > 1:
            failures.append(f"{name}: has {len(mod_exts)} <modExtensions> elements (RimWorld only reads one)")
            continue
        matches = [li for li in mod_exts[0].findall("li") if li.get("Class") == EXT_CLASS]
        if len(matches) != 1:
            failures.append(f"{name}: expected 1 <li Class=\"{EXT_CLASS}\">, found {len(matches)}")
            continue
        li = matches[0]
        may_req = (li.get("MayRequire") or "").strip().lower()
        if may_req != ACTING_PKG:
            failures.append(
                f"{name}: {EXT_CLASS} <li> has MayRequire={li.get('MayRequire')!r}, want {ACTING_PKG!r}"
            )
        heat_el = li.find("heatPerUnit")
        if heat_el is not None and (heat_el.text or "").strip():
            try:
                val = float(heat_el.text.strip())
            except ValueError:
                failures.append(f"{name}: non-numeric heatPerUnit {heat_el.text!r}")
            else:
                if val < 0.0:
                    failures.append(f"{name}: negative heatPerUnit {val} (would cool instead of warm)")
    return failures


def check_contract_source(source_text: str) -> list[str]:
    """Verify the acting mod defines the exact namespace and class name declared in XML."""
    ns_match = re.search(r"\bnamespace\s+([\w.]+)", source_text)
    cls_match = re.search(r"\bclass\s+(RM_LivingProduceExtension)\s*:\s*DefModExtension\b", source_text)
    if not ns_match or not cls_match:
        return [f"contract class {EXT_CLASS} not found in {EXT_SOURCE.name}"]
    full = f"{ns_match.group(1)}.{cls_match.group(1)}"
    if full != EXT_CLASS:
        return [f"contract mismatch: source defines {full}, XML expects {EXT_CLASS}"]
    return []


def check_about(about_text: str) -> list[str]:
    """Verify TheRot's About.xml declares its dependency and loadAfter on mandrake.rm.environmentalhazards."""
    failures: list[str] = []
    root = ET.fromstring(about_text)
    deps = {(el.text or "").strip().lower() for el in root.findall("./modDependencies/li/packageId")}
    after = {(el.text or "").strip().lower() for el in root.findall("./loadAfter/li")}
    if ACTING_PKG not in deps:
        failures.append(f"TheRot About.xml modDependencies lacks {ACTING_PKG}")
    if ACTING_PKG not in after:
        failures.append(f"TheRot About.xml loadAfter lacks {ACTING_PKG}")
    return failures


def run_planted_faults() -> list[tuple[str, bool]]:
    """Prove the checker catches every fault class on synthetic XML."""
    good = (
        "<Defs>"
        "<ThingDef><defName>RM_Glimmerslime</defName>"
        f'<modExtensions><li Class="{EXT_CLASS}" MayRequire="{ACTING_PKG}" /></modExtensions>'
        "</ThingDef>"
        "<ThingDef><defName>RM_RawDulcis</defName>"
        f'<modExtensions><li Class="{EXT_CLASS}" MayRequire="{ACTING_PKG}" /></modExtensions>'
        "</ThingDef>"
        "</Defs>"
    )
    cases: list[tuple[str, bool]] = []
    cases.append(("planted: valid pair passes", check_flora_xml(good) == []))

    wrong_root = good.replace("<Defs>", "<InvalidRoot>").replace("</Defs>", "</InvalidRoot>")
    cases.append(("planted: wrong root fails", any("expected <Defs>" in f for f in check_flora_xml(wrong_root))))

    no_ext = good.replace(f'<modExtensions><li Class="{EXT_CLASS}" MayRequire="{ACTING_PKG}" /></modExtensions>', "", 1)
    cases.append(("planted: missing modExtensions fails", any("missing <modExtensions>" in f for f in check_flora_xml(no_ext))))

    no_req = good.replace(f' MayRequire="{ACTING_PKG}"', "", 1)
    cases.append(("planted: missing MayRequire fails", any("MayRequire" in f for f in check_flora_xml(no_req))))

    dup_ext = good.replace(
        "</modExtensions>",
        "</modExtensions><modExtensions><li Class=\"Other\" /></modExtensions>",
        1,
    )
    cases.append(("planted: duplicate modExtensions fails", any("2 <modExtensions>" in f for f in check_flora_xml(dup_ext))))

    neg_heat = good.replace(
        f'<li Class="{EXT_CLASS}" MayRequire="{ACTING_PKG}" />',
        f'<li Class="{EXT_CLASS}" MayRequire="{ACTING_PKG}"><heatPerUnit>-1.0</heatPerUnit></li>',
        1,
    )
    cases.append(("planted: negative heatPerUnit fails", any("negative heatPerUnit" in f for f in check_flora_xml(neg_heat))))
    return cases


def main() -> int:
    failures: list[str] = []

    if not FLORA.is_file():
        failures.append(f"missing flora file: {FLORA}")
    else:
        failures.extend(check_flora_xml(FLORA.read_text(encoding="utf-8")))

    if not ABOUT.is_file():
        failures.append(f"missing About.xml: {ABOUT}")
    else:
        failures.extend(check_about(ABOUT.read_text(encoding="utf-8")))

    if not EXT_SOURCE.is_file():
        failures.append(f"missing contract source: {EXT_SOURCE}")
    else:
        failures.extend(check_contract_source(EXT_SOURCE.read_text(encoding="utf-8")))

    if DEAD_PATCH.exists():
        failures.append(f"dead patch still exists: {DEAD_PATCH.relative_to(REPO)}")

    planted = run_planted_faults()
    for label, ok in planted:
        print("%s  %s" % ("ok  " if ok else "FAIL", label))
        if not ok:
            failures.append(label)

    for f in failures:
        print("FAIL:", f)

    print("selftest_living_produce: %s" % ("FAILED (%d)" % len(failures) if failures else "PASSED"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
