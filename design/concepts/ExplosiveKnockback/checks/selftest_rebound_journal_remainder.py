#!/usr/bin/env python3
"""Check the source of the remaining distance in the goods rebound journal."""
from pathlib import Path
import re

READS = ("src/RimMandrake/ExplosiveKnockback/Source/RM_ThingFlyer_Knockback.cs",)


def main():
    source = (Path(__file__).resolve().parents[4] / READS[0]).read_text(encoding="utf-8-sig")
    rebound = re.findall(r'RM_KnockbackJournal\.Add\("item_rebound",(.*?)\);', source, re.S)
    assert rebound, "The goods flyer must record its rebounds"
    for row in rebound:
        assert re.search(r'"left",\s*cellsLeft\s*,', row), "The journal must use the current remainder for left"
    print("PASS: the goods rebound journal records the current remainder")


if __name__ == "__main__":
    main()
