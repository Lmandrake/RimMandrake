# RIMMANDRAKE_TOLERATE_FILM_DEBIT_IN_SWIM_DEPTH_MOAT_PASSABLE

## What the card said

<!-- answered 2026-12-09T09:06:17Z; recorded by `file` (OWNER); written by rimflow, never by hand -->

**Question:** In the FlowWorks moat test, a colonist ordered into the moat stood still for 3,600 ticks and never entered. The cause is measured, and it needs your ruling. A moat is dug 4.0 m deep and filled to exactly 3.0 m. A swimmer can climb at most 1.0 m (2 half-metre steps) between bank and water. At exactly 3.0 m the gap is 1.0 m, so the moat is passable. The 0.2.0 canal film (a thin layer of water that soaks into the dry soil beside a canal) takes 0.72 cm off the moat. The swim code counts whole half-metre steps and rounds down, so 2.9928 m counts as 2.5 m deep. The gap becomes 1.5 m and every moat cell turns into a cliff. A drawbridge anchor cell kept 3.0 m for about 60 ticks, which is why it looked like anchor pathing. Real players who dig exactly to 3.0 m could hit the same wall. (Hard to read? Type STE, Binding or Both for a rewrite.) What should we do about the moat?
**Picked:** Add a small tolerance to the swim code
**Its description:** Why: a 0.72 cm debit should not create a 0.5 m cliff. Buys: moats dug and filled by hand stay passable, and the test scene passes as staged. Costs: a code change in FlowWorks 0.2.0 that needs offline tests and a fresh read, and it loosens the strict whole-step rule. (Recommended: the cliff is an artifact of rounding, not physics.)
**Other options:** Keep the strict rule; stage the test deeper · Keep the strict rule; warn the player

**Owed by this card** (the close names where each was done or filed): needs offline tests
