# FlowWorks walk of 2026-11-29 (version 0.1.0, PASSED with a polish list)

Item: `RIMMANDRAKE_WRITE_FLOWWORKS_WALK_FIVE_RESULT_POLISH_NEXT`. Format: `README.md` here and `flowworks_walk_20261125.md`.

- **When and where:** about 1:40 PM to 2:58 PM PST, ArchBig, the mod's small list `flowworks_list`
  (`design/concepts/FlowWorks/version/small_list.json`), save `FLOWWORKS_WALK_VISIT14_20261129`, walk brief
  `design/concepts/FlowWorks/version/walk_brief/arrival_5.md`.
- **Build:** the committed FlowWorks DLL built from the source of the morning of 2026-11-29 (the walk brief's measure);
  the pass is tagged `mod/FlowWorks/v0.1.0` on `248983c6bc`.
- **Result:** passed, his verdict at 3:15 PM PST: "Pass with polish list. The polish should be a new work bundle in the
  next version." (`OWNER:1795994138661096993`). The walk result is
  `old-designs:design/concepts/FlowWorks/version/walk_brief/walk_5_result.md`. Every defect below goes to the next version, in the
  work bundle "Work bundle of his walk 5" of `old-designs:design/concepts/FlowWorks/version/next_version/README.md`. None goes back
  to 0.1.0.
- **His words, whole:** the notes on `RIMMANDRAKE_RECORD_FLOWWORKS_WALK_FIVE_HIS_FINDINGS_LIVE`. **His pictures:**
  `D:\ClaudeWork\rimmandrake\walks\flowworks_arrival_5\` (PNG, not in the repo); a JPEG copy of each, under 1 MB, is in
  `flowworks_walk_20261129/` beside this file, with the same name and the extension `.jpg`.

## The defects

One row per statement. "Check" says what a check would assert and its candidate kind. No proof hook is needed unless the
row says so.

| station | his words (2026-11-29, between 1:45 and 3:02 PM PST) | picture | where it goes | check, and its kind |
|---|---|---|---|---|
| 1 | "there are enigmatic white thin regions beside the black boundary lines that do not make sense and do not add to the understanding of height." | pasted_image_1, pasted_image_2, pasted_image_3, screenshot10 | next-version bundle, "Black pit frame lines" | no white line beside a pit's black frame (look) |
| 1 | "two black boundaries drawn beside each other in differing regions of height appear to sometimes "add together" in width rather than overlapping, producing confusing messages. Black frames should not vary in width." | pasted_image_2, pasted_image_3, screenshot10 | same entry | a frame where two edges meet is no wider than one edge (look) |
| 37, 14 | "I do note that we need to decrease the thickness of these black frame lines no matter what: they're too severe." | none | same entry | the frame line is thin (look) |
| 1 | "a "pit within a pit" should have similar visual characteristics in terms of wall height depiction (ignoring the "darker ground shade" we are using for absolute pit depth of course)." "The depiction of "cliff height" in both of them is totally unrelated, incorrectly." | pasted_image_4, pasted_image_5, screenshot9 | next-version bundle, "A pit within a pit" | the same drop draws the same wall from the surface and from a pit floor (look) |
| 27 | "The N/S sluice gate incorrectly does not show water behind one side of the sluice gate (bare dirt is present north of the sluice gate despite water presence). This one could easily have been checked by you with a single screenshot and this very test..." | screenshot11 | next-version bundle, "The north-south sluice" | the wet side's water reaches the gate (one capture + fast in-game state read) |
| 31 | "E/W drawbridge looks great, but it cannot change look yet." | pasted_image_6 | next-version bundle, "The east-west drawbridge" | Choose style on the drawbridge offers the looks (offline + look) |
| 31 | "The drawbridge graphic itself has a pair of planks to the left that are disconnected from the rest of the wooden planks connecting it to the ground. I don't really understand anything on the ground to the west of the drawbridge itself: the thin wooden planks are just flooring (so just let the player make flooring) and the larger planks don't seem to have any meaning at all, nor are they connected." | pasted_image_6, screenshot12 | same entry | the near shore shows no planks or floor art of the drawbridge (look, art judge) |
| 31 | "On the distant shore, the ground is shown as bare grey with photo-realistic pegs. Just the pegs should be shown, allowing the player to make whatever flooring they desire there." | screenshot12 | same entry | the far shore shows only the pegs (look, art judge) |
| 84 | "Fire under the bridge should not be shown on top of the bridge: that would indicate the bridge itself is on fire." | none | next-version bundle, "Fire under a bridge" | a fire under a deck draws below the deck (look) |
| 52 | "Steel bridge railings on looks stupid: they are like wooden railroad ties on a steel bridge, they should be a steel fence, save for heavy bridge." | pasted_image_9 | next-version bundle, "Steel and heavy bridges in the four looks" | review sheets for him, each picture first passed by an art judge (taste) |
| 52 | "The chains in the air for the steel bridge are ridiculously large (each link is huge), should just be steel cabling." | pasted_image_9 | same entry | same sheets (taste) |
| 52, 60 to 63 | "Industrial cabling also is ridiculously large." | pasted_image_9 | same entry | same sheets (taste) |
| 52, 60 to 63 | "Futuristic should have even thinner lines and seem sleek, elegant, almost spider-web-like. We need another art pass with sheets for steel and heavy in the 4 styles to review these issues, rather than just typed comments here." | none | same entry | same sheets (taste) |
| 50, 51 | "You don't need styles for wooden bridges: you don't have them for ropes, don't need them for wooden either." | none | next-version bundle, "The timber bridge has no look choice" | the timber bridge's def offers no look (offline) |
| 56, 57, 72, 73 | "I don't know the difference between the grated suspension bridge and the suspension bridge. Why do we have both?" Then: "Its description should emphasize this function: it allows liquids to drain through and fire to rise up as a sort of trap, unlike a normal bridge." | none | next-version bundle, "Grated bridges stay" | each grated bridge's description leads with the drain and the fire (offline) |
| 44 | "Concealed pits should literally look like their surrounding ground cover (i.e. concealed) with only minor "tells" to show how it's different ... I now move that concealed pits should move to the next version, this is too complex to hold up this pass." | pasted_image_7, pasted_image_8 | next-version bundle, "Concealed pits, his new design" (his word) | a Designer pass first; then look and a live scene of the build refusal |
| 84 | "We need to add an animation of "tossing a flame" as a small burning object trailing cinders/smoke rather than just having fire simply appear at the indicated spot. (next version)." | none | next-version bundle, "The toss-a-flame animation" (his word) | look |
| 84 | "I assume thick smoke is deferred to next version perhaps?" | none | the next-version entry `RIMMANDRAKE_DESIGN_TAR_SMOKE_AND_GAS_ON_THE_WIND` | design, next version |
| pipes area | "I've told you this before. The electric cables need to go into pipe devices like pumps that take pipe connections in all directions from diagonals... otherwise they look like they come in through a pipe connector and it looks very odd." | pasted_image_10 | Gimme Some Slack, by the mixed-mod rule `RIMMANDRAKE_ENACT_MIXED_MOD_RULE_ACTOR_OWNS_ITEM_DECLARES` | not FlowWorks work |

## Passes he named (kept as bars, not defects)

Station 1's depth and the stepped north wall · the E-W sluice (26) · water in pits and its faint surface motions (37,
14) · the tar burn (84) · the timber bridge (50, 51) · the rope bridges · the drawbridge's look, lowering animation and
winch (31) · the Modern steel look · the grated bridges as an option (56, 57, 72, 73) · the reach interface (79 to 83) ·
the moat drains into the deeper pit (31) · the ladders (85) · the jetties (58, 59, 74 to 77).

## Not the mod's

- His reproach at station 27 is about the walk brief: no capture of this save was taken or read before he opened it
  (`arrival_5.md`, Known, not fixed).
