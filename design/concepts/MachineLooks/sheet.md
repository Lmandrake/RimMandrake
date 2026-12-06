# Machine Looks

The vanilla machines a colony plugs in wear the four looks of the Gimme Some Slack wiring, with their guns, blades,
gauges and warning signs, so that no basegame cartoon stands beside our art.

## his words

- 2026-11-20 (OWNER:1796525764716266320) “Generate art for the heater too, and other vanilla basegame electrical objects that we commonly test with like production desks and research benches and things and turrets. No reason not to, we have plenty of CODEX image generation tokens and it looks a bit ridiculous right now with basegame cartoons next to our beautiful new versions. Wall coolers. That sort of thing. Televisions. Vanilla things that consume electricity. Generators. Solar panels.”
- 2026-12-04 (OWNER:1796525677039980973) “Ugh. The new battery art we generated is beautiful, but the battery indicator itself is horrible from the vanilla game. We will need to re-think battery indicators, but that is not part of this mod. That goes with the total vanilla tech reskin project... whichever mod that landed in.”
- 2026-12-06, by card (OWNER:1796577305993153938) “Is this the mod? → Signs wear the look too”

## does

- [leaf:dressed_base] A player who builds the heaters, coolers, benches, research benches, televisions, generators, solar panels and turrets of a colony sees each one in the look picked for it, drawn with the detail of our wiring art, and none of them as a basegame cartoon.
- [leaf:drawn_parts] A player sees a styled turret aim and fire with a gun in its look, and a styled wind turbine's blades, watermill's wheel and mech gestator's tank and lid in the machine's look, moving as vanilla's do.
- [leaf:gauges] On a bank of styled batteries, a player at play zoom tells empty, part-charged and full apart by a gauge in each battery's look, and sees no vanilla yellow bar on any styled battery, solar panel, wind turbine, fuelled generator or gestator.
- [leaf:signs] When a styled machine loses power, is switched off, breaks down or runs out of fuel, the warning sign above it is drawn in its look and still reads at once as that warning.
- [leaf:pick_a_look] A player picks a look for one machine with the wiring's look icons, and only that machine changes.
- [leaf:default_follows] New machines, and the unstyled machines of an old base when the mod is added, take the wiring's default look without a pick.
- [leaf:ideo_style] An ideoligion's style on a cooler or generator is kept at build, on load and around restyles, and the player can still pick a look by hand.
- [leaf:clear_looks] A player can clear this mod's looks, remove the mod and load the save cleanly, with ideoligion styles and wiring looks untouched.
- [leaf:settings] Switching a group off in Mod Settings draws its machines, parts, gauges and signs as vanilla; switching it on brings the looks back; every switch off still plays.
- [leaf:whole_base] A whole base in one look, partly restyled, saved and reloaded mid-way, keeps every machine, part, gauge and sign in the look it was given.

## the set, the edges and the calls taken for you

- The set is every buildable Core or DLC machine of the kinds the root names: 36 defs measured at stage 3 (plan.md).
  Lamps stay with Gimme Some Slack; the battery's own picture stays in Gimme Some Slack, where you passed it; its gauge
  and its signs are drawn here.
- The signs that wear the look are no power, switched off, broken down and out of fuel. Each keeps vanilla's outline
  and colour, so a player learns no new sign. Forbid marks stay vanilla.
- Effects, projectiles, pawns inside a machine and the selection UI stay vanilla.
- Flagship (showcase 1, a delegated call you can undo here): the dressed base, every machine in one look beside the
  wiring, with guns aiming, blades turning, a battery bank at three charges and every warning sign showing.
- No fridge picture now: vanilla has no fridge, and the cold-storage pictures belong to Cuisine and ColdStorage.

## later

- Every other powered vanilla thing: comms console, nutrient paste dispenser, hydroponics basin, autodoor, vitals
  monitor, scanners, deep drill, the Biotech gene and mech machines and the rest (your 2026-11-20 words, “Vanilla
  things that consume electricity”).
