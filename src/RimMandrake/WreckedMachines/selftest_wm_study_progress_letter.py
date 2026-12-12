#!/usr/bin/env python3
"""Every study of this mod survives its unfinished sessions: no exception, no per-session letter.

The danger: CompAnalyzable.OnAnalyzed (RimWorld 1.7) sends a progress letter after each session that leaves the analysis
unfinished, and takes its text from `Props.progressedLetters[timesDone - 1]`, else `Props.progressedLetters.Last()`. A study
comp with no progressedLetters throws "Sequence contains no elements" there. Our studies need 3 sessions and named none, so
sessions 1 and 2 of every study logged a red error, and CompMachineStudy.OnAnalyzed never reached its StartCooldown (the
cooldown that spaces sessions out). Seen live 2026-12-12, WreckedMachines range rehearsal on Steve1: JobDriver_AnalyzeItem,
RM_WM_AutomatedSmelter_Wrecked, two errors.

DESIGN.md "Research" names one letter, on completion. So each comp gets one progressedLetters entry and no
progressedLetterLabel: CompAnalyzable.SendLetter sends nothing when the label is empty.

Reads the mod's Defs and Patches as the game applies them (PatchOperationAdd by XPath), offline. Exit 0 every study comp
holds; 1 a comp would throw or send a per-session letter; 2 could not read.
"""
import glob
import os
import sys

from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "RimMandrake.WreckedMachines.CompMachineStudy"


def combined(mod=HERE):
    root = etree.Element("Defs")
    for path in sorted(glob.glob(os.path.join(mod, "Defs", "**", "*.xml"), recursive=True)):
        for el in etree.parse(path).getroot():
            if isinstance(el.tag, str):
                root.append(el)
    return etree.ElementTree(root)


def apply_patches(tree, mod=HERE):
    """The PatchOperationAdd operations of the mod's Patches, applied as the game does (value children appended)."""
    for path in sorted(glob.glob(os.path.join(mod, "Patches", "**", "*.xml"), recursive=True)):
        for op in etree.parse(path).getroot().iter("Operation"):
            if op.get("Class") != "PatchOperationAdd":
                continue
            xpath, value = op.findtext("xpath"), op.find("value")
            for node in tree.xpath("/" + xpath.strip()):
                for child in value:
                    node.append(etree.fromstring(etree.tostring(child)))
    return tree


def faults(tree):
    out, seen = [], 0
    for comp in tree.xpath('/Defs/ThingDef/comps/li[compClass="%s"]' % STUDY):
        seen += 1
        name = comp.getparent().getparent().findtext("defName")
        rng = (comp.findtext("analysisRequiredRange") or "1~1").split("~")
        required = max(int(float(n)) for n in rng)
        letters = [li.text for li in comp.findall("progressedLetters/li")]
        if required > 1 and not [t for t in letters if t]:
            out.append("%s: %d sessions and no progressedLetters: sessions 1..%d throw in SendAppropriateProgressLetter"
                       % (name, required, required - 1))
        if (comp.findtext("progressedLetterLabel") or "").strip():
            out.append("%s: a per-session letter label (DESIGN.md names one letter, on completion)" % name)
    return out, seen


def main():
    try:
        tree = apply_patches(combined())
    except (OSError, etree.XMLSyntaxError) as exc:
        print("COULD NOT READ: %s" % exc)
        return 2
    bad, seen = faults(tree)
    if not seen:
        print("COULD NOT READ: no %s comp found in Defs" % STUDY)
        return 2
    for line in bad:
        print("FAIL " + line)
    print("%s: %d study comps, %d fault(s)" % ("PASS" if not bad else "FAIL", seen, len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
