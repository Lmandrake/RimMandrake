#!/usr/bin/env python3
"""Keep Core and Odyssey's ordinary rain names in the black-rain substitution."""

import json
import re
from pathlib import Path


READS = ["src/RimMandrake/Pyrelands/Source/Kernel/RM_FireEcoKernel.cs"]
# Core and Odyssey WeatherDefs: snow, tox rain and blood rain keep their own effects.
ORDINARY_RAIN = {"Rain", "FoggyRain", "RainyThunderstorm", "TorrentialRain"}


def main():
    source = Path(READS[0]).read_text(encoding="utf-8-sig")
    declaration = re.search(r"\bstring\[\]\s+OrdinaryRainDefNames\s*=\s*\{([^}]+)\}\s*;", source)
    if declaration is None:
        raise AssertionError("could not read OrdinaryRainDefNames")
    entries = declaration[1].strip().removesuffix(",")
    actual = set(json.loads("[" + entries + "]"))
    missing = ORDINARY_RAIN - actual
    extra = actual - ORDINARY_RAIN
    assert not missing and not extra, f"ordinary rain: missing {sorted(missing)}, extra {sorted(extra)}"
    print("PASS: ordinary rain substitutions cover Core and Odyssey rain")


if __name__ == "__main__":
    main()
