## spec
`RSW_CoolingUnits` (researchView 5.00,5.60, prerequisite Electricity) and `RSW_CryoStorage` (16.00,5.60, prerequisites
RSW_CoolingUnits and Cryptosleep) sit on the Main research tab. Both are in
`src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml` (mod mandrake.rsw.cuisine, each def `MayRequire="mandrake.rm.coldstorage"`).
Their positions were set without a look at the research tab. The def dump carries no researchView position, so only the
live research tab can answer.

Work, on ColdStorage's small list (all five expansions loaded):
1. In game, read the Main tab's node rectangles. Neither node may overlap another project's node.
2. Capture the tab at both nodes. A judge that did not place them says whether their prerequisite arrows read cleanly
   (no arrow runs under another node, no arrow is hidden).
3. If either fails, move the node in the def and repeat 1 and 2.

Home: mod ColdStorage (`design/concepts/ColdStorage`). This is game work on a mod that does not advance now. It waits for
the game work pause.

## verify
One live row in `design/concepts/ColdStorage/version/in_game/early_rows.jsonl` with `item`
COLD_STORAGE_RSW_RESEARCH_VERIFY_LAYOUT, `test` research_tab_layout, verdict PASS and outcome SUCCESS. The row's evidence
names the node rectangles read and the judged capture.

## criteria
On the Main research tab, RSW_CoolingUnits and RSW_CryoStorage overlap no other node, and their arrows read cleanly.

## refs
file: src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml
def: ResearchProjectDef/RSW_CoolingUnits
def: ResearchProjectDef/RSW_CryoStorage
