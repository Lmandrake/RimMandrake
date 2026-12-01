#!/usr/bin/env python3
"""Catch a rebound percentage hardcoded in the live rules adapter."""
from pathlib import Path
import re

READS = ("src/RimMandrake/ExplosiveKnockback/Source/RM_KnockbackMod.cs",)


def main():
    root = Path(__file__).resolve().parents[4]
    source = (root / READS[0]).read_text(encoding="utf-8-sig")
    rules = re.search(r"\bKbRules\s+Rules\s*\(\s*\)\s*\{(.*?)^        \}", source, re.S | re.M)
    assert rules, "Could not find the live Rules() adapter"
    assignments = re.findall(r"\bgoodsReboundKeepPercent\s*=\s*([^,]+),", rules[1])
    assert assignments == ["goodsReboundKeepPercent"], "Rules() must forward the configured rebound percentage"
    print("PASS: Rules() forwards the configured rebound percentage")


if __name__ == "__main__":
    main()
