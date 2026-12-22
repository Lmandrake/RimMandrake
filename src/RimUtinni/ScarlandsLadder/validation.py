"""validation.py -- first script for RimUtinni: Scarlands Ladder (mandrake.rut.scarlandsladder).

The five rungs of the Scarlands reveal, as data for mandrake.rm.lorestages. Nothing in play moves the ladder: the pilgrim
camps and journals were switched off by the user on 2026-12-22 (design/RimMandrake/biome_switch_off_2026-12-22.md). Run:

    python.exe src/RimMandrake/Utils/modcheck/cli.py run ScarlandsLadder

Environment: minimal + every DLC + mandrake.rm.lorestages + mandrake.rm.biomes (RM_Warscar) + this mod.

LIVE: the shipped ladder table is loaded and its ladderId and maxStage read back equal to the XML. The rung walk itself is
LoreStages' own proof (Source/SelfTest).

STATIC (offline): `python3 validation.py` checks the five shipped rung texts equal the ruled cast bible section 6B, the
R25 ban, and that no camp or journal is left in the mod.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BIBLE = os.path.join(REPO, "design", "Jawa", "worldbuilding", "biomes", "warscar_bedazzle_cast_2026-09-30.md")


def _bible_rows():
    """[(description, journal page)] for rungs 1-5 from section 6B's table."""
    txt = open(BIBLE, encoding="utf-8").read()
    sec = txt[txt.index("### 6B."):txt.index("## 7.")]
    rows = []
    for line in sec.splitlines():
        m = re.match(r"\| \*\*(\d) · [^|]*\*\* \| (.*?) \| \*\"(.*?)\"\* \|$", line.strip())
        if m:
            rows.append((m.group(2).strip(), m.group(3).strip()))
    return rows


def static_checks():
    bad = []
    rows = _bible_rows()
    if len(rows) != 5:
        return ["cast bible 6B parsed %d rungs, expected 5 (instrument check)" % len(rows)]
    ladder = ET.parse(os.path.join(HERE, "Defs", "LoreStageTableDefs", "RUT_ScarlandsLadder.xml")).getroot()
    desc = {}
    for tgt in ladder.iter("li"):
        if tgt.findtext("field") == "description":
            for st in tgt.find("stages"):
                desc[int(st.findtext("stage"))] = st.findtext("text")
    for i, (d, _) in enumerate(rows, 1):
        if desc.get(i) != d:
            bad.append("rung %d description differs from cast bible 6B" % i)
    for sub in ("Source", "Assemblies", "Patches"):
        if os.path.isdir(os.path.join(HERE, sub)) and [f for _, _, fs in os.walk(os.path.join(HERE, sub)) for f in fs]:
            bad.append("%s/ is back: this mod is data only (camps and journals are switched off)" % sub)
    bad.extend(r25_findings())
    return bad


# R25 (_freeze_rulings_2026-09-07.md; cast bible 6B's "Rules the text keeps"): the player may INFER the
# Assailants' authorship, never be TOLD it -- no Rakata, Assailants or scaria authorship in any text the
# player reads. Scans every element text under Defs/ and Patches/ (rung texts, labels,
# descriptions, letters), never comments, so a design note in an XML comment does not trip it.
R25_BANNED = re.compile(r"\b(rakatan?s?|assailants?|infinite empire)\b", re.I)


def r25_findings(root=HERE):
    hits, scanned = [], 0
    for sub in ("Defs", "Patches"):
        for dp, _dirs, files in os.walk(os.path.join(root, sub)):
            for fn in files:
                if not fn.endswith(".xml"):
                    continue
                for el in ET.parse(os.path.join(dp, fn)).getroot().iter():
                    txt = (el.text or "").strip()
                    if not isinstance(el.tag, str) or not txt:
                        continue
                    scanned += 1
                    m = R25_BANNED.search(txt)
                    if m:
                        hits.append("R25: %s <%s> names %r" % (fn, el.tag, m.group(0)))
    if scanned < 10:
        return ["R25 scan read only %d text nodes -- instrument blind, not clean" % scanned]
    return hits


def _build_suite():
    from modcheck import Suite
    suite = Suite("ScarlandsLadder")
    # NORTHSTAR_PARTIAL_GAPS_FILL_1: the ladder table's ladderId/maxStage read back equal to the XML.
    from modcheck import shipped_defs
    shipped_defs.add_chain(suite, __file__,
                           fields_by_type={"RimMandrake.LoreStages.RM_LoreStageTableDef": ("ladderId", "maxStage")},
                           sanity=("RUT_ScarlandsLadder",), min_count=1)
    return suite


try:
    suite = _build_suite()
except ImportError:
    suite = None

if __name__ == "__main__":
    problems = static_checks()
    print("STATIC: %s" % ("PASS (0 findings)" if not problems else "FAIL"))
    for p in problems:
        print("  - " + p)
    sys.exit(1 if problems else 0)
