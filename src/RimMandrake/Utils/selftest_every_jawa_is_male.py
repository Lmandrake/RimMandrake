#!/usr/bin/env python3
"""Every Jawa is male / androgynous (his words of 2026-12-24, S20261224T211354Z-c49f; design/truestore/jawa_clan.md).
The danger: a cast note or a xenotype that brings a female Jawa back into the game. Offline."""
import glob, os, sys, tempfile
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
import cast_to_xml as c

fails = []
def check(n, ok, d=""):
    print("%s  %s %s" % ("ok  " if ok else "FAIL", n, "" if ok else d))
    if not ok: fails.append(n)

def problems_of(race, gender):
    note = "## PLACE\n\n**Test Person** · %s · %s · 31\n`traits: Brawler`\nchildhood: x\nadult: y\n> hook\n" % (race, gender)
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "INHABITED_CAST_X.md")
        with open(f, "w", encoding="utf-8") as fh: fh.write(note)
        probs = []
        c.parse_file(f, "X", {}, {}, probs)
    return [p for p in probs if "every Jawa is male" in p]

check("generator refuses a female Jawa", bool(problems_of("Jawa", "f")))
check("generator refuses an uppercase-F Jawa", bool(problems_of("Jawa", "F")))
check("generator refuses an unknown-gender Jawa", bool(problems_of("Jawa", "unknown")))
check("generator accepts a male Jawa", not problems_of("Jawa", "m"))
check("generator accepts a female Rodian", not problems_of("Rodian", "f"))

notes = sorted(glob.glob(os.path.join(c.CAST_DIR, "INHABITED_CAST_*.md")))
seen, bad = 0, []
for f in notes:
    for i, l in enumerate(open(f, encoding="utf-8"), 1):
        m = c.ENTRY_RE.match(l.rstrip("\n"))
        if m and m.group("race").strip().lower() == "jawa":
            seen += 1
            if m.group("gender").strip() != "m": bad.append("%s:%d" % (os.path.basename(f), i))
check("the cast notes hold Jawa (the reading looked)", seen > 0, "0 Jawa in %d notes" % len(notes))
check("no Jawa in a cast note is anything but m", not bad, "%d of %d: %s" % (len(bad), seen, bad))

seen, bad = 0, []
for f in sorted(glob.glob(os.path.join(c.OUT_DIR, "CastRoster_*.xml"))):
    for p in ET.parse(f).getroot():
        if (p.findtext("race") or "").strip().lower() == "jawa":
            seen += 1
            if p.findtext("gender") != "Male": bad.append(p.findtext("label"))
check("the shipped rosters hold Jawa (the reading looked)", seen > 0)
check("every Jawa of the shipped rosters is Male", not bad, "%d of %d: %s" % (len(bad), seen, bad))

seen, bad = 0, []
for f in glob.glob(os.path.join(ROOT, "src", "RimStarWars", "StarWarsRaces", "Defs", "XenotypeDefs", "*.xml")):
    for x in ET.parse(f).getroot().iter("XenotypeDef"):
        if (x.findtext("label") or "").strip().lower() == "jawa":
            seen += 1
            if "Outland_AllMale" not in [g.text for g in x.findall("./genes/li")]: bad.append(x.findtext("defName"))
check("the Jawa xenotypes were found (the reading looked)", seen > 0)
check("every Jawa xenotype carries the all-male gene", not bad, str(bad))
print("FAILED" if fails else "ok"); sys.exit(1 if fails else 0)
