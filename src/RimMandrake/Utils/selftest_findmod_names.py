#!/usr/bin/env python3
"""Sweep guard: every PatchOperationFindMod <mods>/<li> names an About <name>, never a <packageId>.

RimWorld's PatchOperationFindMod calls ModLister.HasActiveModWithName(mod), which matches About.xml <name>,
never <packageId>. Naming a packageId (e.g. mandrake.rm.flowworks instead of FlowWorks: Earth & Water) silently
matches nothing and returns true when there is no <nomatch>, so every inner operation becomes a silent no-op
(RIMMANDRAKE_FIX_CLIMBING_GEAR_FINDMOD_NAME_NOT_PACKAGEID, outside-review/DEF_AUDIT_UtinniPatches).

Control: a synthetic tree checks that a top-level packageId, a nested mixed-case packageId with a qualified
Verse.PatchOperationFindMod class, and a Ludeon DLC packageId are all caught, while a real About <name>
containing an XML entity (&amp;) is accepted.

    python3 src/RimMandrake/Utils/selftest_findmod_names.py
"""
import os
import sys
import tempfile
import xml.etree.ElementTree as ET

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
KNOWN_PACKAGE_IDS = {
    "ludeon.rimworld": "Core",
    "ludeon.rimworld.royalty": "Royalty",
    "ludeon.rimworld.ideology": "Ideology",
    "ludeon.rimworld.biotech": "Biotech",
    "ludeon.rimworld.anomaly": "Anomaly",
    "ludeon.rimworld.odyssey": "Odyssey",
    "brrainz.harmony": "Harmony",
}


def collect_abouts(root):
    """-> ({packageId_lower: name}, {name}, about_count) from every About/About.xml under root."""
    pkg_to_name = dict(KNOWN_PACKAGE_IDS)
    names = set(KNOWN_PACKAGE_IDS.values())
    count = 0
    for d, _dirs, files in os.walk(root):
        if os.path.basename(d) != "About" or "About.xml" not in files:
            continue
        p = os.path.join(d, "About.xml")
        try:
            r = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        count += 1
        name = (r.findtext("name") or "").strip()
        pkg = (r.findtext("packageId") or "").strip()
        if name:
            names.add(name)
        if pkg:
            pkg_to_name[pkg.lower()] = name or "(no <name> in About.xml)"
    return pkg_to_name, names, count


def bad_findmods(root, pkg_to_name=None, names=None):
    """-> ([(relpath, entry, expected_name)], entries_checked, about_count) over every Patch *.xml under root."""
    if pkg_to_name is None or names is None:
        pkg_to_name, names, about_count = collect_abouts(root)
    else:
        about_count = 0
    out, checked = [], 0
    for d, _dirs, files in os.walk(root):
        for fn in sorted(files):
            if not fn.endswith(".xml"):
                continue
            p = os.path.join(d, fn)
            try:
                r = ET.parse(p).getroot()
            except ET.ParseError:
                continue
            if r.tag != "Patch":
                continue
            for el in r.iter():
                cls = (el.get("Class") or "").split(".")[-1]
                if cls != "PatchOperationFindMod":
                    continue
                for li in el.findall("mods/li"):
                    val = (li.text or "").strip()
                    if not val:
                        continue
                    checked += 1
                    low = val.lower()
                    if low in pkg_to_name and val not in names:
                        out.append((os.path.relpath(p, root), val, pkg_to_name[low]))
    return out, checked, about_count


def main():
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(os.path.join(t, "FlowWorks", "About"))
        os.makedirs(os.path.join(t, "Consumer", "Patches"))
        with open(os.path.join(t, "FlowWorks", "About", "About.xml"), "w", encoding="utf-8") as f:
            f.write("<ModMetaData><name>FlowWorks: Earth &amp; Water</name>"
                    "<packageId>mandrake.rm.flowworks</packageId></ModMetaData>\n")
        with open(os.path.join(t, "Consumer", "Patches", "test.xml"), "w", encoding="utf-8") as f:
            f.write(
                "<Patch>\n"
                '  <Operation Class="PatchOperationFindMod"><mods><li>mandrake.rm.flowworks</li></mods></Operation>\n'
                '  <Operation Class="PatchOperationSequence"><operations>\n'
                '    <li Class="Verse.PatchOperationFindMod"><mods><li>Mandrake.RM.FlowWorks</li></mods></li>\n'
                "  </operations></Operation>\n"
                '  <Operation Class="PatchOperationFindMod"><mods><li>Ludeon.RimWorld.Odyssey</li></mods></Operation>\n'
                '  <Operation Class="PatchOperationFindMod"><mods><li>FlowWorks: Earth &amp; Water</li></mods></Operation>\n'
                "</Patch>\n"
            )
        found, checked, abouts = bad_findmods(t)
        expected = [
            (os.path.join("Consumer", "Patches", "test.xml"), "mandrake.rm.flowworks", "FlowWorks: Earth & Water"),
            (os.path.join("Consumer", "Patches", "test.xml"), "Mandrake.RM.FlowWorks", "FlowWorks: Earth & Water"),
            (os.path.join("Consumer", "Patches", "test.xml"), "Ludeon.RimWorld.Odyssey", "Odyssey"),
        ]
        if found != expected or checked != 4 or abouts != 1:
            print("FAIL control: expected %r (checked=4, abouts=1), got %r (checked=%d, abouts=%d)"
                  % (expected, found, checked, abouts))
            return 1

    hits, checked, abouts = bad_findmods(os.path.join(REPO, "src"))
    if abouts < 20 or checked < 500:
        print("FAIL sanity: only %d About.xml and %d FindMod entries read; wrong root?" % (abouts, checked))
        return 1
    if hits:
        for rel, val, expected_name in hits:
            print("FAIL FindMod names packageId: src/%s uses %r instead of About <name> %r"
                  % (rel, val, expected_name))
        return 1
    print("PASS %d FindMod entries across %d mods checked, 0 packageId entries (control detected)"
          % (checked, abouts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
