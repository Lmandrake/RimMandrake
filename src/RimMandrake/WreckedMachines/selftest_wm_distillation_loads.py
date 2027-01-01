#!/usr/bin/env python3
"""T_DISTILLATION_LOADS: the distillation module line still fits FlowWorks as FlowWorks is today, and it distils by its promise.
Read offline from the shipped files of both mods.

    python3 src/RimMandrake/WreckedMachines/selftest_wm_distillation_loads.py

The danger: the line runs on FlowWorks' converter. A rename in FlowWorks (six patches of five mods broke on 2026-12-06), a tar
row that becomes distillable, or a Kludged level as fast as the Refurbished one ships unseen when nothing reads both mods.

  beside_flowworks     every def of the line (its three levels, two projects and its line def) carries MayRequire with the
                       packageId of FlowWorks' own About.xml, so the mod loads clean without FlowWorks
  adds_three_levels    the line's file holds exactly the three level defs
  no_collision         no level's defName is a def that FlowWorks ships itself
  classes_resolve      every Class="RimMandrake.FlowWorks..." in the levels is a class in FlowWorks' Source, and every child
                       element is a public field of that class or of a base the game gives it
  values_resolve       the converter's tier is a value of FlowWorks' enum, its product is a LiquidDef that FlowWorks ships, and
                       each process it names is a conversion of a FlowWorks liquid (this mod's own patch adds one to foul
                       rain; a FlowWorks with no foul rain, as src holds on 2026-12-31, leaves that process without work)
  config_rules         FlowWorks' own ConfigErrors rules for the converter hold (a product for distillsAny, the Rare ticker)
  rate_per_grade       each working level makes fresh water at its own rate (litres of input a day x tierRate x output per
                       input, FlowWorks' defaults where a field is not written). The tierRate is the one the game runs by: the
                       level's shipped ratio (kludgedRatio, refurbishedRatio in Source/WreckedMachinesMod.cs), which
                       RM_GradeText.Apply writes over the XML value. PASS when 0 < Kludged < Refurbished
  refuses_named        no FlowWorks LiquidDef whose name is tar, oil, fuel, propane or slime is distillable, no level names a
                       process that such a liquid's conversions use, at least one other liquid is distillable, and the product
                       is not one of them. The rows found must include tar, a fuel and a slime (sanity probe)
  own_pictures         each level draws its own picture from Textures/WreckedMachines/Modules/Distillation, the file is there,
                       and no two levels share one

Left out: whether a module really fills a tank in play is play (the live checks of 0.2.9 read it); FlowWorks' converter code is
FlowWorks' own and its selftests read it.

Verdicts per row PASS / FAIL. Exit 0 all PASS; 1 a FAIL; 2 COULD NOT LOOK (a file of either mod is missing or unreadable),
which is never a verdict. The planted faults at the end show each row able to fail: a row that a fault does not turn red fails
the run.
"""
import copy
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
FLOW = os.path.normpath(os.path.join(HERE, "..", "FlowWorks"))
LEVEL_FILE = os.path.join(HERE, "Defs", "ThingDefs_Buildings", "Buildings_WreckedMachines_Distillation.xml")
LINE_FILES = (os.path.join(HERE, "Defs", "ResearchProjectDefs", "ResearchProjects_WreckedMachines_Distillation.xml"),
              os.path.join(HERE, "Defs", "MachineLines", "MachineLines_WreckedMachines_distillation.xml"))
LEVELS = ("RM_WM_Distillation_Wrecked", "RM_WM_Distillation_Kludged", "RM_WM_Distillation_Repaired")
NS = "RimMandrake.FlowWorks"
CONVERTER = NS + ".Machinery.CompProperties_LiquidConverter"
# Fields the game's own base classes give (Verse.CompProperties, Verse.DefModExtension), read through RimSage 2026-11-27.
BASE_FIELDS = {"CompProperties": {"compClass"}, "DefModExtension": set()}
LIQUID_DEF = NS + ".LiquidTypes.LiquidDef"
WORKING = (LEVELS[1], LEVELS[2])                     # the levels that distil: the wreck is rubble with no converter
RATE_FIELDS = ("inputLitresPerDay", "tierRate", "distillInputLitres", "distillOutputLitres")
SPRITE_TEX = "WreckedMachines/Modules/Distillation/"


def refused_word(defname):
    """The bar's word (tar, oil, fuel, slime; propane is a fuel) that a LiquidDef's name carries, or None. Read by the camel-case
    parts after the prefix, so ChalkWater is no 'tar' and Chemfuel is a fuel."""
    parts = [p.lower() for p in re.findall(r"[A-Z][a-z]*|[a-z]+", defname.split("_")[-1])]
    for p in parts:
        if p in ("tar", "oil", "slime"):
            return p
        if p == "propane" or p.endswith("fuel"):
            return "fuel"
    return None


def flowworks_liquids():
    """defName -> (distillable, set of conversion processes), over every LiquidDef in FlowWorks' Defs and Patches, with the
    conversions that this mod's own patches add."""
    out = {}
    for sub in ("Defs", "Patches"):
        for dp, _, fs in os.walk(os.path.join(FLOW, sub)):
            for f in fs:
                if not f.endswith(".xml"):
                    continue
                try:
                    root = ET.fromstring(_read(os.path.join(dp, f)))
                except ET.ParseError as e:
                    raise CouldNotLook("%s does not parse: %s" % (os.path.join(dp, f), e))
                for el in root.iter(LIQUID_DEF):
                    dn = (el.findtext("defName") or "").strip()
                    if not dn:
                        continue
                    procs = {(li.findtext("process") or "").strip() for li in el.findall("conversions/li")} - {""}
                    out[dn] = ((el.findtext("distillable") or "").strip().lower() == "true", procs)
    if len(out) < 10:
        raise CouldNotLook("read %d LiquidDefs in FlowWorks (sanity probe: at least 10)" % len(out))
    for dp, _, fs in os.walk(os.path.join(HERE, "Patches")):
        for f in fs:
            if not f.endswith(".xml"):
                continue
            for op in ET.fromstring(_read(os.path.join(dp, f))).iter("match"):
                m = re.search(r'LiquidDef\[defName="(\w+)"\]/conversions$', (op.findtext("xpath") or "").strip())
                if m:       # a liquid that this FlowWorks does not hold yet: the patch is a Conditional, so it stays quiet
                    out.setdefault(m.group(1), (False, set()))[1].update(x.text.strip() for x in op.iter("process") if x.text)
    return out


def converter_defaults():
    """The converter's own defaults for the rate fields, read from FlowWorks' Source: a level that leaves a field out gets it."""
    for dp, _, fs in os.walk(os.path.join(FLOW, "Source")):
        for f in fs:
            if f == "CompLiquidConverter.cs":
                txt = _read(os.path.join(dp, f))
                got = {m.group(1): float(m.group(2)) for m in
                       re.finditer(r"public\s+float\s+(\w+)\s*=\s*(-?[\d.]+)f?\s*;", txt) if m.group(1) in RATE_FIELDS}
                if set(got) != set(RATE_FIELDS):
                    raise CouldNotLook("CompLiquidConverter.cs gives defaults for %s, want %s" % (sorted(got), list(RATE_FIELDS)))
                return got
    raise CouldNotLook("FlowWorks' Source holds no CompLiquidConverter.cs")


def shipped_ratios():
    """level defName -> the tierRate the game gives it: RM_GradeText.Apply writes the level's ratio over the XML value."""
    src = os.path.join(HERE, "Source")
    if not re.search(r'GetField\("tierRate"\)\??\.SetValue\(conv,\s*RM_ProcessLists\.RatioOf\(d\)\)', _read(os.path.join(src, "RM_Grades.cs"))):
        raise CouldNotLook("RM_Grades.cs no longer writes the level's ratio over tierRate: read what rate the game runs by now")
    mod, out = _read(os.path.join(src, "WreckedMachinesMod.cs")), {}
    for lv, field in zip(WORKING, ("kludgedRatio", "refurbishedRatio")):
        m = re.search(r"public\s+static\s+float\s+%s\s*=\s*([\d.]+)f?\s*;" % field, mod)
        if not m:
            raise CouldNotLook("WreckedMachinesMod.cs holds no shipped value of %s" % field)
        out[lv] = float(m.group(1))
    return out


def _levels(root):
    return {(d.findtext("defName") or "").strip(): d for d in root.findall("ThingDef")}


def clause_rows(root, liquids, defaults, ratios):
    """What the module makes, what it refuses and what it draws. -> [(row, ok, detail)]"""
    rows, defs = [], _levels(root)

    # rate_per_grade: litres of fresh water a day at each working level
    rate, why = {}, []
    for lv in WORKING:
        conv = [c for c in (defs[lv].iter("li") if lv in defs else []) if c.get("Class") == CONVERTER]
        if len(conv) != 1:
            why.append("%s has %d converters" % (lv, len(conv)))
            continue
        try:
            v = {k: float((conv[0].findtext(k) or "").strip() or defaults[k]) for k in RATE_FIELDS}
        except ValueError as e:
            why.append("%s: a rate field is no number (%s)" % (lv, e))
            continue
        v["tierRate"] = ratios[lv]
        rate[lv] = (v["inputLitresPerDay"] * v["tierRate"] * v["distillOutputLitres"] / v["distillInputLitres"]
                    if v["distillInputLitres"] > 0 else 0.0)
    k, r = rate.get(WORKING[0]), rate.get(WORKING[1])
    ok = not why and k is not None and r is not None and 0 < k < r
    rows.append(("rate_per_grade", ok, "; ".join(why) or "fresh water a day: Kludged %.0f L, Refurbished %.0f L (PASS 0 < Kludged < "
                 "Refurbished; FAIL Kludged 0 or at or above Refurbished)" % (k, r)))

    # refuses_named: tar, oil, fuel and slime reach no level
    named = {dn: refused_word(dn) for dn in liquids if refused_word(dn)}
    bad = ["%s is distillable" % dn for dn in sorted(named) if liquids[dn][0]]
    their = {p for dn in named for p in liquids[dn][1]}
    for lv in WORKING:
        for conv in [c for c in (defs[lv].iter("li") if lv in defs else []) if c.get("Class") == CONVERTER]:
            hit = sorted({(li.text or "").strip() for li in conv.findall("processes/li")} & their)
            if hit:
                bad.append("%s names process %s, which converts %s" % (lv, hit, sorted(dn for dn in named if set(hit) & liquids[dn][1])))
            prod = (conv.findtext("distillProduct") or "").strip()
            if prod in named:
                bad.append("%s makes %s" % (lv, prod))
    missing = {"tar", "fuel", "slime"} - set(named.values())
    if missing:
        bad.append("sanity: no FlowWorks liquid read as %s, so the reader cannot see them" % sorted(missing))
    takes = sorted(dn for dn, (d, _) in liquids.items() if d and dn not in named)
    if not takes:
        bad.append("no other liquid is distillable, so the module takes nothing")
    rows.append(("refuses_named", not bad, "; ".join(bad) or "%d tar, oil, fuel and slime rows, none distillable or on a level's "
                 "process; %d others distillable" % (len(named), len(takes))))

    # own_pictures: a picture of its own at every level
    bad, seen = [], {}
    for lv in LEVELS:
        tex = (defs[lv].findtext("graphicData/texPath") or "").strip() if lv in defs else ""
        if not tex.startswith(SPRITE_TEX) or not os.path.isfile(os.path.join(HERE, "Textures", *tex.split("/")) + ".png"):
            bad.append("%s draws %r, no picture of the module in Textures" % (lv, tex))
        elif tex in seen:
            bad.append("%s and %s share %s" % (seen[tex], lv, tex))
        seen[tex] = lv
    rows.append(("own_pictures", not bad, "; ".join(bad) or "%d levels, %d pictures" % (len(LEVELS), len(seen))))
    return rows


class CouldNotLook(Exception):
    pass


def _read(path):
    try:
        return open(path, encoding="utf-8").read()
    except OSError as e:
        raise CouldNotLook("%s: %s" % (path, e))


def flowworks_id():
    pid = (ET.fromstring(_read(os.path.join(FLOW, "About", "About.xml"))).findtext("packageId") or "").strip()
    if not pid:
        raise CouldNotLook("FlowWorks' About.xml holds no <packageId>")
    return pid


def flowworks_defs():
    """(every defName FlowWorks ships -> its element tag), over Defs and the defs its own patches add."""
    out, files = {}, 0
    for sub in ("Defs", "Patches"):
        for dp, _, fs in os.walk(os.path.join(FLOW, sub)):
            for f in fs:
                if not f.endswith(".xml"):
                    continue
                files += 1
                try:
                    root = ET.fromstring(_read(os.path.join(dp, f)))
                except ET.ParseError as e:
                    raise CouldNotLook("%s does not parse: %s" % (os.path.join(dp, f), e))
                for el in root.iter():
                    dn = el.findtext("defName")
                    if dn:
                        out[dn.strip()] = el.tag
    if files < 5 or len(out) < 20:
        raise CouldNotLook("FlowWorks read %d xml files and %d defs: the reader cannot see (sanity probe)" % (files, len(out)))
    return out


def flowworks_classes():
    """namespace.Class -> (base name, set of public instance fields), and enum name -> values; by brace matching on the
    Source files. A reader, not a compiler: it is checked by the sanity probe below and by the planted faults."""
    classes, enums, files = {}, {}, 0
    for dp, _, fs in os.walk(os.path.join(FLOW, "Source")):
        if os.sep + "obj" in dp or os.sep + "bin" in dp:
            continue
        for f in fs:
            if not f.endswith(".cs"):
                continue
            files += 1
            txt = re.sub(r"//[^\n]*", "", _read(os.path.join(dp, f)))
            txt = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
            ns = (re.search(r"\bnamespace\s+([\w.]+)", txt) or [None, ""])[1]
            for m in re.finditer(r"\b(class|enum)\s+(\w+)(?:\s*:\s*([\w.<>, ]+?))?\s*\{", txt):
                kind, name, base = m.group(1), m.group(2), (m.group(3) or "").split(",")[0].strip()
                depth, i = 1, m.end()
                while i < len(txt) and depth:
                    depth += {"{": 1, "}": -1}.get(txt[i], 0)
                    i += 1
                body = txt[m.end():i - 1]
                if kind == "enum":
                    enums[name] = [v.split("=")[0].strip() for v in body.split(",") if v.strip()]
                    continue
                flat, d = [], 0                      # the class's own level only: no field of a nested type or a method
                for ch in body:
                    if ch == "{":
                        d += 1
                    elif ch == "}":
                        d -= 1
                    elif d == 0:
                        flat.append(ch)
                fields = set(re.findall(r"\bpublic\s+(?!static\b|const\b|override\b|class\b|enum\b)[\w.<>\[\], ]+?\s+(\w+)\s*(?:=[^;]*)?;",
                                        "".join(flat)))
                classes["%s.%s" % (ns, name)] = (base, fields)
    if files < 20 or CONVERTER not in classes:
        raise CouldNotLook("FlowWorks' Source read %d files and %s the converter's properties class (sanity probe)"
                           % (files, "holds" if CONVERTER in classes else "does not hold"))
    return classes, enums


def rows_for(root, line_roots, pid, shipped, classes, enums, liquids):
    """One (row, ok, detail) per rule, plus the counts read."""
    rows, n = [], {"defs": 0, "classes": 0, "fields": 0, "values": 0}
    added = root.findall("ThingDef")
    every = list(root) + [d for r in line_roots for d in r]
    loose = [d.findtext("defName") for d in every if (d.get("MayRequire") or "").strip().lower() != pid.lower()]
    rows.append(("beside_flowworks", len(every) == 6 and not loose, "%d defs (want 6) with MayRequire %s%s"
                 % (len(every), pid, "; without it: %s" % loose if loose else "")))
    names = [d.findtext("defName") for d in added]
    n["defs"] = len(added)
    rows.append(("adds_three_levels", sorted(names) == sorted(LEVELS), "holds %s" % names))
    processes = {p for _, ps in liquids.values() for p in ps}
    hit = sorted(d for d in names if d in shipped)
    rows.append(("no_collision", not hit, "FlowWorks ships %s itself" % hit if hit else "none of %d names in FlowWorks' %d defs"
                 % (len(names), len(shipped))))
    bad_c, bad_v, bad_r = [], [], []
    for d in added:
        dn = d.findtext("defName")
        for node in d.iter():
            cls = node.get("Class") or ""
            if not cls.startswith(NS + "."):
                continue
            n["classes"] += 1
            if cls not in classes:
                bad_c.append("%s: class %s is not in FlowWorks' Source" % (dn, cls))
                continue
            base, fields = classes[cls]
            known = fields | BASE_FIELDS.get(base, set())
            for kid in node:
                n["fields"] += 1
                if kid.tag not in known:
                    bad_c.append("%s: %s has no public field %s" % (dn, cls.rsplit(".", 1)[1], kid.tag))
            if cls == CONVERTER:
                n["values"] += 2
                tier, product = (node.findtext("tier") or "").strip(), (node.findtext("distillProduct") or "").strip()
                if tier and tier not in enums.get("LiquidConversionTier", []):
                    bad_v.append("%s: tier %r is not one of %s" % (dn, tier, enums.get("LiquidConversionTier")))
                if product and "LiquidDef" not in shipped.get(product, ""):
                    bad_v.append("%s: distillProduct %r is %s in FlowWorks" % (dn, product, shipped.get(product) or "no def"))
                for li in node.findall("processes/li"):
                    if (li.text or "").strip() not in processes:
                        bad_v.append("%s: no FlowWorks liquid has the process %r" % (dn, li.text))
                distills = (node.findtext("distillsAny") or "").strip() == "true"
                if not distills and node.find("processes/li") is None:
                    bad_r.append("%s: no processes and not distillsAny" % dn)
                if distills and not product:
                    bad_r.append("%s: distillsAny with no distillProduct" % dn)
                if (d.findtext("tickerType") or "").strip() != "Rare":
                    bad_r.append("%s: tickerType %r, the converter works on the Rare tick" % (dn, d.findtext("tickerType")))
    rows.append(("classes_resolve", n["classes"] > 0 and not bad_c,
                 "; ".join(bad_c) or "%d class references, %d fields" % (n["classes"], n["fields"])))
    rows.append(("values_resolve", n["values"] > 0 and not bad_v, "; ".join(bad_v) or "%d values" % n["values"]))
    rows.append(("config_rules", n["values"] > 0 and not bad_r, "; ".join(bad_r) or "%d converters" % (n["values"] // 2)))
    return rows, n


def _plant(root, how):
    r = copy.deepcopy(root)
    conv = [x for x in r.iter() if x.get("Class") == CONVERTER]
    kl = [d for d in r.iter("ThingDef") if d.findtext("defName") == LEVELS[1]][0]
    if how == "no_mayrequire":
        del kl.attrib["MayRequire"]
    elif how == "drop_level":
        r.remove(r[0])
    elif how == "collision":
        return r, {LEVELS[2]: "ThingDef"}
    elif how == "class":
        conv[0].set("Class", NS + ".Machinery.CompProperties_LiquidConvertor")
    elif how == "field":
        ET.SubElement(conv[0], "litresPerHour").text = "10"
    elif how == "tier":
        conv[0].find("tier").text = "Kludged"
    elif how == "product":
        conv[0].find("distillProduct").text = "RM_Liquid_PotableWater"
    elif how == "no_such_process":
        conv[0].find("processes/li").text = "RM_PlantedNothing"
    elif how == "ticker":
        kl.find("tickerType").text = "Normal"
    return r, {}


PLANTS = (("no_mayrequire", "beside_flowworks"), ("drop_level", "adds_three_levels"), ("collision", "no_collision"),
          ("class", "classes_resolve"), ("field", "classes_resolve"), ("tier", "values_resolve"),
          ("product", "values_resolve"), ("no_such_process", "values_resolve"), ("ticker", "config_rules"))


def _child(parent, tag):
    """The child `tag` of `parent`, made when it is not there. An Element with no children is falsy: test for None, never `or`."""
    node = parent.find(tag)
    return node if node is not None else ET.SubElement(parent, tag)


def _clause_plant(root, liquids, how, ratios):
    """One fault in a copy of the clause rows' inputs. -> (root, liquids). A field that the shipped def leaves out is made."""
    r, liq = copy.deepcopy(root), dict(liquids)
    defs = _levels(r)
    conv = {lv: [c for c in defs[lv].iter("li") if c.get("Class") == CONVERTER][0] for lv in WORKING}
    if how == "rate_equal":
        for k in RATE_FIELDS:
            node = conv[LEVELS[1]].find(k)
            if node is not None:
                conv[LEVELS[1]].remove(node)
            if conv[LEVELS[2]].find(k) is not None:
                ET.SubElement(conv[LEVELS[1]], k).text = conv[LEVELS[2]].findtext(k)
        # the Kludged level takes in so much more that its smaller ratio makes up the difference
        litres = float(conv[LEVELS[2]].findtext("inputLitresPerDay")) * ratios[LEVELS[2]] / ratios[LEVELS[1]]
        _child(conv[LEVELS[1]], "inputLitresPerDay").text = repr(litres)
    elif how == "rate_zero":
        _child(conv[LEVELS[1]], "inputLitresPerDay").text = "0"
    elif how == "rate_reversed_by_input":     # the XML tierRates read ordered; the game overwrites them, and Kludged is faster
        for lv, litres, tier in ((LEVELS[1], "400", "0.2"), (LEVELS[2], "100", "1")):
            _child(conv[lv], "inputLitresPerDay").text = litres
            _child(conv[lv], "tierRate").text = tier
    elif how in ("tar", "slime", "fuel"):
        dn = sorted(d for d in liq if refused_word(d) == how)[0]
        liq[dn] = (True, liq[dn][1])
    elif how == "process":
        dn = sorted(d for d in liq if refused_word(d) == "tar")[0]
        liq[dn] = (False, {"RM_PlantedCrack"})
        ET.SubElement(_child(conv[LEVELS[2]], "processes"), "li").text = "RM_PlantedCrack"
    elif how == "picture_gone":
        defs[LEVELS[2]].find("graphicData/texPath").text = SPRITE_TEX + "Repaired/RM_WM_Distillation"
    elif how == "picture_shared":
        defs[LEVELS[2]].find("graphicData/texPath").text = defs[LEVELS[1]].findtext("graphicData/texPath")
    elif how == "vanilla_picture":
        defs[LEVELS[0]].find("graphicData/texPath").text = "Things/Building/Ruins/AncientGenerator"
    return r, liq


CLAUSE_PLANTS = (("rate_equal", "rate_per_grade"), ("rate_reversed_by_input", "rate_per_grade"), ("rate_zero", "rate_per_grade"), ("tar", "refuses_named"),
                 ("slime", "refuses_named"), ("fuel", "refuses_named"), ("process", "refuses_named"),
                 ("picture_gone", "own_pictures"), ("picture_shared", "own_pictures"), ("vanilla_picture", "own_pictures"))


def main():
    try:
        pid, shipped = flowworks_id(), flowworks_defs()
        classes, enums = flowworks_classes()
        root = ET.fromstring(_read(LEVEL_FILE))
        line_roots = [ET.fromstring(_read(f)) for f in LINE_FILES]
        liquids, defaults, ratios = flowworks_liquids(), converter_defaults(), shipped_ratios()
    except (CouldNotLook, ET.ParseError) as e:
        print("T_DISTILLATION_LOADS: COULD NOT LOOK: %s" % e)
        return 2
    rows, n = rows_for(root, line_roots, pid, shipped, classes, enums, liquids)
    rows += clause_rows(root, liquids, defaults, ratios)
    for row, ok, detail in rows:
        print("%-18s %-4s %s" % (row, "PASS" if ok else "FAIL", detail))
    bad = [r for r, ok, _ in rows if not ok]
    blind = []
    levels = _levels(root)
    plantable = sorted(levels) == sorted(LEVELS) and all(
        len([c for c in levels[lv].iter("li") if c.get("Class") == CONVERTER]) == 1 for lv in WORKING)
    if not plantable:
        blind.append("nothing planted: the file does not hold the three levels, each working one with one converter")
    for how, want in PLANTS if plantable else ():
        planted, extra = _plant(root, how)
        prow, _ = rows_for(planted, line_roots, pid, dict(shipped, **extra), classes, enums, liquids)
        if dict((r, ok) for r, ok, _ in prow)[want]:
            blind.append("%s did not turn %s red" % (how, want))
    for how, want in CLAUSE_PLANTS if plantable else ():
        p_root, p_liquids = _clause_plant(root, liquids, how, ratios)
        if dict((r, ok) for r, ok, _ in clause_rows(p_root, p_liquids, defaults, ratios))[want]:
            blind.append("%s did not turn %s red" % (how, want))
    total = len(PLANTS) + len(CLAUSE_PLANTS)
    print("planted faults: %d of %d caught%s" % (total - len(blind) if plantable else 0, total, "; " + "; ".join(blind) if blind else ""))
    print("read: FlowWorks %d defs, %d classes; the line's %d levels with %d FlowWorks class references and %d fields"
          % (len(shipped), len(classes), n["defs"], n["classes"], n["fields"]))
    fail = bool(bad or blind)
    print("T_DISTILLATION_LOADS: %s (%d rows, %d not PASS)" % ("FAIL" if fail else "PASS", len(rows), len(bad)))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
