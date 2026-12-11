#!/usr/bin/env python3
"""selftest_xenotype_patches_guarded.py -- RIMMANDRAKE_GUARD_UTINNI_XENOTYPE_PATCHES_WHEN_RACES_ABSENT.

UtinniPatches ships on small lists (such as Pyrelands' 20-mod tier) that do NOT load
StarWarsRaces or StarWarsPatches. Every PatchOperation in UtinniPatches/Patches/ that
targets a XenotypeDef must:
  1. succeed (return True, 0 RimWorld 'Patch operation ... failed' errors) when no
     RSW_ XenotypeDefs are loaded;
  2. apply its intended gene additions and removals cleanly when StarWarsRaces and
     StarWarsPatches ARE loaded;
  3. stay idempotent (0 errors, 0 duplicate <li> entries) if applied twice;
  4. work cleanly when only StarWarsPatches is loaded without StarWarsRaces;
  5. match the generator in design/Jawa/mods/xenotype_tolerances.py so regenerating
     XenotypeTolerances_Ashkarr.xml cannot reintroduce unguarded <nomatch> Adds.
"""
import copy
import glob
import os
import sys

from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PATCHES_DIR = os.path.join(HERE, "Patches")
RACES_XENO_DIR = os.path.join(REPO, "src", "RimStarWars", "StarWarsRaces", "Defs", "XenotypeDefs")
SWP_XENO_DIR = os.path.join(REPO, "src", "RimStarWars", "StarWarsPatches", "Defs", "XenotypeDefs")
GENERATOR = os.path.join(REPO, "design", "Jawa", "mods", "xenotype_tolerances.py")

GIANT_WEAPON_SPECIES = [
    "RSW_RimMandrakeWookiee",
    "RSW_RimMandrakeGamorrean",
    "RSW_RimMandrakeHerglic",
    "RSW_RimMandrakeTrandoshan",
    "RSW_RimMandrakeTogorian",
    "RSW_RimMandrakeLasat",
    "RSW_RimMandrakeFeeorin",
    "RSW_RimMandrakeSithMassassi",
    "RSW_RimMandrakeAqualish",
    "RSW_RimMandrakeCathar",
    "RSW_RimMandrakeChagrian",
    "RSW_RimMandrakeGungan",
    "RSW_RimMandrakeKaleesh",
    "RSW_RimMandrakeKlatoonian",
    "RSW_RimMandrakeNelvaanian",
]

TOLERANCE_SPECIES = [
    "RSW_MandrakeJawa",
    "RSW_RimMandrakeJawa",
    "RSW_RimMandrakeHutt",
    "RSW_RimMandrakeTusken",
    "RSW_RimMandrakeWookiee",
    "RSW_Jawa_Xeno_Gamorrean",
]

REMOVED_TEMP_GENES = ("MinTemp_SmallIncrease", "MaxTemp_LargeIncrease")
ADDED_TEMP_GENES = ("MinTemp_SmallDecrease", "MaxTemp_SmallIncrease")


def _short_class(cls):
    return (cls or "").rsplit(".", 1)[-1]


def _norm_xpath(xp):
    xp = (xp or "").strip()
    return xp if xp.startswith("/") else "/" + xp


def _value_children(op):
    v = op.find("value")
    return [c for c in v if isinstance(c.tag, str)] if v is not None else []


def apply_op(op, doc, active_mods=()):
    """Minimal faithful interpreter for RimWorld PatchOperation.ApplyWorker.

    Returns True on success, False on failure (which RimWorld logs as a red
    'Patch operation ... failed' ERROR).
    """
    cls = _short_class(op.get("Class"))
    if cls == "PatchOperationFindMod":
        mods = [(li.text or "").strip() for li in op.findall("./mods/li")]
        matched = any(m in active_mods for m in mods)
        branch = op.find("match") if matched else op.find("nomatch")
        return True if branch is None else apply_op(branch, doc, active_mods)
    if cls == "PatchOperationSequence":
        ops = op.find("operations")
        if ops is None:
            return True
        for li in ops:
            if isinstance(li.tag, str) and not apply_op(li, doc, active_mods):
                return False
        return True
    if cls == "PatchOperationConditional":
        xp = _norm_xpath(op.findtext("xpath"))
        branch = op.find("match") if doc.xpath(xp) else op.find("nomatch")
        return True if branch is None else apply_op(branch, doc, active_mods)

    xp = _norm_xpath(op.findtext("xpath"))
    nodes = doc.xpath(xp)
    if not nodes:
        return False
    for node in nodes:
        if cls == "PatchOperationAdd":
            for child in _value_children(op):
                node.append(copy.deepcopy(child))
        elif cls == "PatchOperationReplace":
            parent = node.getparent()
            idx = parent.index(node)
            parent.remove(node)
            for offset, child in enumerate(_value_children(op)):
                parent.insert(idx + offset, copy.deepcopy(child))
        elif cls == "PatchOperationRemove":
            node.getparent().remove(node)
        else:
            raise AssertionError("Unhandled PatchOperation class: %s" % cls)
    return True


def xenotype_patch_files():
    """All patch XML files in UtinniPatches/Patches/ whose <xpath> references XenotypeDef."""
    found = []
    for path in sorted(glob.glob(os.path.join(PATCHES_DIR, "**", "*.xml"), recursive=True)):
        root = etree.parse(path).getroot()
        if any("XenotypeDef" in (el.text or "") for el in root.iter("xpath")):
            found.append(path)
    return found


def run_patch_file(path, doc, active_mods=()):
    """Run all top-level <Operation> nodes in path against doc. Return list of failed op labels."""
    root = etree.parse(path).getroot()
    failures = []
    for idx, op in enumerate(root.findall("./Operation"), 1):
        if not apply_op(op, doc, active_mods):
            xp = (op.findtext("xpath") or "").strip()
            failures.append("%s Operation[%d] (%s: %s)" % (
                os.path.basename(path), idx, _short_class(op.get("Class")), xp))
    return failures


def build_defs_doc(xml_paths=(), include_need_beauty=True, need_beauty_existing_genes=()):
    root = etree.Element("Defs")
    if include_need_beauty:
        td = etree.SubElement(root, "ThoughtDef")
        etree.SubElement(td, "defName").text = "NeedBeauty"
        if need_beauty_existing_genes:
            ng = etree.SubElement(td, "nullifyingGenes")
            for g in need_beauty_existing_genes:
                etree.SubElement(ng, "li").text = g
    for p in xml_paths:
        src_root = etree.parse(p).getroot()
        for el in src_root:
            if isinstance(el.tag, str):
                root.append(copy.deepcopy(el))
    return etree.ElementTree(root)


def genes_of(doc, def_name):
    return [(li.text or "").strip() for li in doc.xpath(
        '/Defs/XenotypeDef[defName="%s"]/genes/li' % def_name)]


def test_races_absent_zero_failures():
    """When StarWarsRaces and StarWarsPatches are absent (Pyrelands 20-mod tier), 0 ops fail."""
    files = xenotype_patch_files()
    assert len(files) >= 3, "expected at least 3 XenotypeDef patch files, got %r" % files
    failures = []
    for existing in ((), ("SomeOtherGene",), ("RUT_Jawa_MessImmune",)):
        doc = build_defs_doc(xml_paths=(), include_need_beauty=True, need_beauty_existing_genes=existing)
        for path in files:
            failures.extend(run_patch_file(path, doc))
        nb_genes = [(li.text or "").strip() for li in doc.xpath('/Defs/ThoughtDef[defName="NeedBeauty"]/nullifyingGenes/li')]
        if nb_genes.count("RUT_Jawa_MessImmune") != 1:
            failures.append("NeedBeauty(existing=%r): expected 1 RUT_Jawa_MessImmune, got %r" % (existing, nb_genes))
    return failures


def test_races_present_applies_and_idempotent():
    """When StarWarsRaces + StarWarsPatches are present, all patches apply once and stay idempotent."""
    xml_paths = (
        sorted(glob.glob(os.path.join(RACES_XENO_DIR, "*.xml")))
        + sorted(glob.glob(os.path.join(SWP_XENO_DIR, "*.xml")))
    )
    assert xml_paths, "no XenotypeDef XMLs found under StarWarsRaces/StarWarsPatches"
    doc = build_defs_doc(xml_paths=xml_paths, include_need_beauty=True)
    files = xenotype_patch_files()
    problems = []

    for path in files:
        problems.extend(run_patch_file(path, doc))

    for sp in GIANT_WEAPON_SPECIES:
        nodes = doc.xpath('/Defs/XenotypeDef[defName="%s"]/genes/li[text()="BS_GiantWeaponWielder"]' % sp)
        if len(nodes) != 1:
            problems.append("%s: expected 1 BS_GiantWeaponWielder gene, got %d" % (sp, len(nodes)))
        elif nodes[0].get("MayRequire") != "redmattis.bigsmall.core":
            problems.append("%s: BS_GiantWeaponWielder lost MayRequire=redmattis.bigsmall.core" % sp)

    jawa_genes = genes_of(doc, "RSW_MandrakeJawa")
    if jawa_genes.count("RUT_Jawa_MessImmune") != 1:
        problems.append("RSW_MandrakeJawa: expected 1 RUT_Jawa_MessImmune, got %d" % jawa_genes.count("RUT_Jawa_MessImmune"))

    nb_genes = [(li.text or "").strip() for li in doc.xpath('/Defs/ThoughtDef[defName="NeedBeauty"]/nullifyingGenes/li')]
    if nb_genes.count("RUT_Jawa_MessImmune") != 1:
        problems.append("NeedBeauty: expected 1 RUT_Jawa_MessImmune in nullifyingGenes, got %r" % nb_genes)

    for sp in TOLERANCE_SPECIES:
        gs = genes_of(doc, sp)
        for g in ADDED_TEMP_GENES:
            if gs.count(g) != 1:
                problems.append("%s: expected 1 %s, got %d" % (sp, g, gs.count(g)))
        for g in REMOVED_TEMP_GENES:
            if g in gs:
                problems.append("%s: %s was not removed" % (sp, g))

    # Second pass: idempotency (0 failures, still count == 1 for every added gene)
    for path in files:
        problems.extend("pass2: " + f for f in run_patch_file(path, doc))
    for sp in GIANT_WEAPON_SPECIES:
        if genes_of(doc, sp).count("BS_GiantWeaponWielder") != 1:
            problems.append("pass2: %s duplicated BS_GiantWeaponWielder" % sp)
    if genes_of(doc, "RSW_MandrakeJawa").count("RUT_Jawa_MessImmune") != 1:
        problems.append("pass2: RSW_MandrakeJawa duplicated RUT_Jawa_MessImmune")
    for sp in TOLERANCE_SPECIES:
        gs = genes_of(doc, sp)
        for g in ADDED_TEMP_GENES:
            if gs.count(g) != 1:
                problems.append("pass2: %s duplicated %s (count=%d)" % (sp, g, gs.count(g)))

    return problems


def test_starwarspatches_only_partial_load():
    """With only StarWarsPatches (no StarWarsRaces), 0 ops fail and RSW_Jawa_Xeno_Gamorrean is patched."""
    xml_paths = sorted(glob.glob(os.path.join(SWP_XENO_DIR, "*.xml")))
    doc = build_defs_doc(xml_paths=xml_paths, include_need_beauty=True)
    problems = []
    for path in xenotype_patch_files():
        problems.extend(run_patch_file(path, doc))
    gs = genes_of(doc, "RSW_Jawa_Xeno_Gamorrean")
    for g in ADDED_TEMP_GENES:
        if gs.count(g) != 1:
            problems.append("partial load: RSW_Jawa_Xeno_Gamorrean missing %s" % g)
    return problems


def test_generator_matches_guarded_shape():
    """design/Jawa/mods/xenotype_tolerances.py emits the guarded <match> Add shape, not unguarded <nomatch>."""
    src = open(GENERATOR, encoding="utf-8").read()
    problems = []
    if '<nomatch Class="PatchOperationAdd">' in src:
        problems.append("xenotype_tolerances.py still emits unguarded <nomatch Class=\"PatchOperationAdd\">")
    if 'genes[not(li[text()="' not in src or '<match Class="PatchOperationAdd">' not in src:
        problems.append("xenotype_tolerances.py does not emit genes[not(li[text()=...])] with <match Class=\"PatchOperationAdd\">")
    return problems


def test_mutant_unguarded_nomatch_caught():
    """Sanity mutant: an unguarded nomatch Add against a missing XenotypeDef must return False."""
    mutant = etree.fromstring(
        '<Operation Class="PatchOperationConditional">'
        '<xpath>/Defs/XenotypeDef[defName="RSW_MandrakeJawa"]/genes/li[text()="RUT_Jawa_MessImmune"]</xpath>'
        '<nomatch Class="PatchOperationAdd">'
        '<xpath>/Defs/XenotypeDef[defName="RSW_MandrakeJawa"]/genes</xpath>'
        '<value><li>RUT_Jawa_MessImmune</li></value>'
        '</nomatch>'
        '</Operation>'
    )
    empty_doc = build_defs_doc(xml_paths=(), include_need_beauty=False)
    if apply_op(mutant, empty_doc) is not False:
        return ["mutant stayed green: unguarded nomatch Add returned True on missing XenotypeDef"]
    return []


def main():
    cases = [
        ("races_absent_zero_failures", test_races_absent_zero_failures),
        ("races_present_applies_and_idempotent", test_races_present_applies_and_idempotent),
        ("starwarspatches_only_partial_load", test_starwarspatches_only_partial_load),
        ("generator_matches_guarded_shape", test_generator_matches_guarded_shape),
        ("mutant_unguarded_nomatch_caught", test_mutant_unguarded_nomatch_caught),
    ]
    total_fails = 0
    for name, fn in cases:
        probs = fn()
        if probs:
            total_fails += len(probs)
            print("FAIL %s (%d):" % (name, len(probs)))
            for p in probs[:35]:
                print("  - " + p)
        else:
            print("ok   %s" % name)
    print("selftest_xenotype_patches_guarded: %s" % ("PASS" if total_fails == 0 else "FAIL (%d)" % total_fails))
    return 1 if total_fails else 0


if __name__ == "__main__":
    sys.exit(main())
