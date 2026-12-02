#!/usr/bin/env python3
"""Check which settings the live Rules() adapter gives the knockback planner."""
from pathlib import Path
import re

READS = ("src/RimMandrake/ExplosiveKnockback/Source/RM_KnockbackMod.cs",)

EXPECTED = {
    "throwDowned": "throwDowned",
    "throwAnimals": "throwAnimals",
    "throwMechanoids": "throwMechanoids",
    "throwItems": "throwItems",
    "throwCorpses": "throwCorpses",
    "flyingGoods": "flyingGoods",
    "closedContainerGuard": "closedContainerGuard",
    "openStorageProtects": "openStorageProtectsGoods",
    "shoveClosedContainers": "shoveClosedContainers",
    "shieldsAbsorbThrow": "shieldsAbsorbThrow",
    "wild": "GoodsThrowWild",
    "containerMassLimit": "closedContainerMassLimit",
    "gasPawnCooldownTicks": "gasPawnCooldownTicks",
    "goodsRebound": "goodsRebound",
    "goodsReboundKeepPercent": "goodsReboundKeepPercent",
    "maxBounces": "RM_ThingFlyer_Knockback.MaxBounces",
}


def main():
    root = Path(__file__).resolve().parents[4]
    source = (root / READS[0]).read_text(encoding="utf-8-sig")
    source = re.sub(r"//[^\n]*|/\*.*?\*/", "", source, flags=re.S)
    rules = re.search(r"\bKbRules\s+Rules\s*\(\s*\)\s*\{\s*return\s+new\s+KbRules\s*\{([^{}]*)\}", source)
    assert rules, "Could not find the Rules() initializer"
    assignments = re.findall(r"(\w+)\s*=\s*([^,]+)", rules[1])
    for field, setting in EXPECTED.items():
        values = ["".join(value.split()) for name, value in assignments if name == field]
        assert values == [setting], f"Rules() must set {field} from {setting}, got {values}"
    print("PASS: Rules() passes the configured values to KbRules")


if __name__ == "__main__":
    main()
