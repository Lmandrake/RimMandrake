#!/usr/bin/env python3
"""Check the off-map instant-marriage branch and its result shape."""
import re
from pathlib import Path


def main():
    source = Path(__file__).with_name("JawaBench.BridgeTools").joinpath("JawaBenchEventTools.cs").read_text(encoding="utf-8")
    method = source.split("Task<object> SocialMarry(", 1)[1].split('[Tool(', 1)[0]
    before_branch, after_branch = method.split("if (!ceremony)", 1)
    # With two unspawned pawns both Map values are null. The immediate
    # branch must be reachable and the response must tolerate a null map.
    if re.search(r"if\s*\(map\s*==\s*null\)\s*return", before_branch):
        raise AssertionError("Two off-map pawns are refused before instant marriage")
    if "MarriageCeremonyUtility.Married(a, b)" not in after_branch or "lords = map?.lordManager.lords.Count" not in after_branch:
        raise AssertionError("Instant marriage cannot report success for two off-map pawns")
    print("PASS: two off-map pawns can reach instant marriage and its result")


if __name__ == "__main__":
    main()
