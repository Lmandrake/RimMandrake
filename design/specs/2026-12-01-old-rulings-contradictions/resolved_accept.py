#!/usr/bin/env python3
"""Reject known losing lore statements in current design prose."""

from pathlib import Path
import re
import sys

from contradictions_accept import ROOT

LOSING_STATEMENTS = {
    "OR-01": r"rivers do not connect the basins|no\s+river link is ever written into a basin|"
             r"eight rivers (?:in, none out|arrive; nothing leaves but sky)",
    "OR-02": r"the only way into the antipode war\s+lab|"
             r"the only way in is the \*\*Rakatan command codes|they are the \*\*only way into the\s+ancient war lab",
    "OR-03": r"same metabolism, opposite sign|growth stalls in exactly\s+one place",
    "OR-04": r"\*Cold Stores\* and \*Farside Station\* in the Horror Wastes|"
             r"dark margin \(`HorrorWastes`, `AB_PropaneLakes`\)",
    "OR-05": r"`AB_MycoticJungle` \(1,939 tiles\),\s*`AB_FeraliskInfestedJungle`",
    "OR-06": r"(?<!burst )lethality(?: \(ruled\))?: injury\s*\+\s*knockdown ceiling|"
             r"lethality capped at injury\+knockdown, no deaths|"
             r"respecting the existing injury-and-knockdown ceiling for ordinary and witnessed floods",
    "OR-07": r"wall-it-out \(the Empire|Empire.s wall-it-out fire strategy",
    "OR-08": r"helixien gas \(volcanic/deep-desert tiles\)|"
             r"helixien pockets on volcanic/deep-desert tiles|helixien/volcanic|helixien: Chill crater",
    "OR-09": r"the Jawa keep only low-tier repair, reconstruction and maintenance|"
             r"Droid construction\*\* — the whole droid-building branch",
    "OR-10": r"meat on dead cold ground at the forest's starving edge spoils at the ordinary rate|"
             r"\*\*Rot scope — RULED as drafted",
    "OR-11": r"M7 both comps · M8 pale tree|Pale tree — RULED cap 2|"
             r"pale tree and its two levels of psylink",
    "OR-12": r"their glow is MINERAL — geological, not alive|"
             r"glow mineral not alive|biological (?:light|glow) (?:from|of) (?:living )?(?:lantern|crystal)",
    "OR-13": r"everything scavengeable on this planet is Rakatan|"
             r"campaign's entire material economy is one side's leavings",
    "OR-14": r"The Horror content goes into dungeons",
}
HISTORICAL = {
    "design/Jawa/reconciled_lore/DRAIN_2026-11-26.md",
}


def scan(path):
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    # Verbatim historical quotes are kept on a single marked line or in a marked blockquote.
    historical_quote = False
    for index, line in enumerate(lines):
        if re.match(r"^\s*>\s*\*\*REPLACED 2026-12-01\*\*", line):
            historical_quote = True
        elif not re.match(r"^\s*>", line):
            historical_quote = False
        if historical_quote or "REPLACED 2026-12-01" in line:
            lines[index] = "\n"
    prose = "".join(lines)
    for ruling, expression in LOSING_STATEMENTS.items():
        for match in re.finditer(expression, prose, re.IGNORECASE):
            yield ruling, prose.count("\n", 0, match.start()) + 1, " ".join(match[0].split())


def main():
    paths = [ROOT / "infrastructure/state/canon.yml"]
    for directory in ("design", "skills"):
        paths.extend((ROOT / directory).rglob("*.md"))
    found = set()
    for path in sorted(paths):
        relative = path.relative_to(ROOT).as_posix()
        if path.parent == Path(__file__).resolve().parent or relative in HISTORICAL:
            continue
        for ruling, line, excerpt in scan(path):
            if path.name == "SKILL.md":
                print(f"WARNING: rule prose {relative}: line {line}, {ruling}: {excerpt}")
            else:
                print(f"FAIL {ruling} {relative}:{line}: {excerpt}")
                found.add(ruling)
    print(f"Resolved lore: {len(found)} of {len(LOSING_STATEMENTS)} contradictions found.")
    return int(bool(found))


if __name__ == "__main__":
    sys.exit(main())
