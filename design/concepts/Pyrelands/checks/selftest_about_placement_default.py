#!/usr/bin/env python3
"""Check claims that biome placement is enabled by default in the About description."""

import re
from pathlib import Path
from xml.etree import ElementTree as ET


READS = [
    "src/RimMandrake/Pyrelands/About/About.xml",
    "src/RimMandrake/Pyrelands/Source/RM_PyrelandsMod.cs",
]


def main():
    about, settings = map(Path, READS)
    description = ET.parse(about).getroot().findtext("description")
    assert description, "About.xml has no description"
    setting = re.search(r"\bpublic static bool biomeGenerationEnabled\s*=\s*(true|false)\s*;",
                        settings.read_text(encoding="utf-8-sig"))
    assert setting, "could not read the default for biomeGenerationEnabled"
    if setting[1] == "false":
        claims = re.findall(
            r"\bplacing\b[^.!?]*\bnew(?:ly generated)? worlds?\b[^.!?]*\b(?:is on|is enabled) by default\b",
            description, re.IGNORECASE)
        assert not claims, f"About claims default biome placement, but the shipped switch is off: {claims!r}"
    print("PASS: About's biome placement wording agrees with the shipped default")


if __name__ == "__main__":
    main()
