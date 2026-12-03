#!/usr/bin/env python3
"""biome_census.read_rosters: a patch that Adds into a fish GROUP (fishTypes/freshwater_Common) adds roster rows; an Add
into one species' own node does not."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import biome_census as B  # noqa: E402

BIOME = """<Defs><BiomeDef><defName>RM_Wet</defName>
<wildAnimals><RM_Frog>1</RM_Frog></wildAnimals>
<fishTypes><freshwater_Common><RM_InlineCatch>1</RM_InlineCatch></freshwater_Common></fishTypes>
</BiomeDef></Defs>"""

X = 'Defs/BiomeDef[defName="RM_Wet"]/'
GROUPS = ("freshwater_Common", "freshwater_Uncommon", "saltwater_Common", "saltwater_Uncommon")


def add(xpath, value):
    return f'<li Class="PatchOperationAdd"><xpath>{xpath}</xpath><value>{value}</value></li>'


# the shape UtinniPatches uses: FindMod -> Conditional on the group -> Add into the group
PATCH = ('<Patch><Operation Class="PatchOperationFindMod"><mods><li>x</li></mods>'
         '<match Class="PatchOperationSequence"><operations>'
         + "".join(f'<li Class="PatchOperationConditional"><xpath>{X}fishTypes/{g}</xpath>'
                   f'<match Class="PatchOperationAdd"><xpath>{X}fishTypes/{g}</xpath>'
                   f'<value><RSW_{g}Catch MayRequire="a.b">0.4</RSW_{g}Catch></value></match></li>' for g in GROUPS)
         + add(X + "wildAnimals/RM_Frog", "<RM_NotARow>1</RM_NotARow>")
         + add(X + "fishTypes/freshwater_Common/RM_InlineCatch", "<RM_NotAFish>1</RM_NotAFish>")
         + "</operations></match></Operation></Patch>")


def check_wookiee_timeout(fails):
    with patch.object(B.urllib.request, "urlopen", side_effect=TimeoutError("page timed out")):
        result = B.wookiee_lookup(["Frog"], {"Frog": ["Frog"]})
    if not result or not result.get("error") or result.get("title"):
        fails.append(f"Wookieepedia page timeout should be unmeasured: {result}")


def main() -> int:
    saved = B.SRC, B.REPO
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        mod = repo / "src" / "Tier" / "ModX"
        (mod / "Defs").mkdir(parents=True)
        (mod / "Patches").mkdir()
        (mod / "Defs" / "b.xml").write_text(BIOME)
        (mod / "Patches" / "p.xml").write_text(PATCH)
        B.SRC, B.REPO = repo / "src", repo
        B._PKG.clear()
        try:
            ent = B.read_rosters()["RM_Wet"]["entries"]
        finally:
            B.SRC, B.REPO = saved
            B._PKG.clear()
    want = {("wildAnimals", "RM_Frog"), ("fishTypes", "RM_InlineCatch")} | {("fishTypes", f"RSW_{g}Catch") for g in GROUPS}
    fails = []
    if set(ent) != want:
        fails.append(f"missing {sorted(want - set(ent))} extra {sorted(set(ent) - want)}")
    row = ent.get(("fishTypes", "RSW_freshwater_CommonCatch"))
    if row and (row["commonality"], row["source"], row["may_require"]) != (0.4, "patch", "a.b"):
        fails.append(f"patched fish row {row}")
    check_wookiee_timeout(fails)
    print("FAIL " + "; ".join(fails) if fails else "PASS selftest_biome_census_rosters")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
