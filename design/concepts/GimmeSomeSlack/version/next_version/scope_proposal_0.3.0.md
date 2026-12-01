# Gimme Some Slack 0.3.0 scope proposal

**His answer (about 9:53 PM PST 2026-11-30, ledger `OWNER:1796104415515303327`):** *"Seems like GSS doesn't need a full
new version, it's more of an incremental improvement. Agree? If so, let's get that started right now. EVERYTHING listed
there, let's get it all in a small version increment. Or push back."* The Conductor's reading, told to him: one small
version, 0.3.0, that holds every entry of this page that still has work, with the cord fix inside it and no separate
0.2.1. The Designer run on `RIMMANDRAKE_OPEN_SLACK_ZERO_THREE_SMALL_INCREMENT_HE_SAID_NOW` opens it.
**Opened 2026-11-30:** 0.3.0 (MINOR) with seven new bars (the launch warning, its unlink and its switch; the fallen wire's
curve; the plain shock switch; every switch off; the cord at a pipe device's corner), `shock_reach_setting` changed, and the
single flight, the five close-out findings and the battery art pass as work that adds no bar (`../VERSION.json`).

## Your decisions

- **Should this version show which power wires will snap before you launch a gravship?** I recommend yes.\
  You get time to disconnect the wires. It costs a launch dialog change and a live check.
- **Should this version smooth the sharp bend where a fallen wire reaches the ground?** I recommend yes.\
  Fallen wires look like loose cable. It costs a change to the shared shape code and checks against the shock area.
- **Should the built cord fix ship alone as 0.2.1 or go inside 0.3.0?** I recommend the standalone patch.\
  You get clear pump connections sooner. It costs a separate patch pass and a station on the joint walk.

This page asks for your scope decision. Your answer is required before either version opens or locks.
[Passed version](../passes/0.2.0.json) · [Patch record](README.md)

## The version I recommend

Before launch, read which power wires will snap and where they meet the ground.
When a wire falls, see a smooth bend where it comes down onto open ground.
Turn the launch warning or shocks off with a plain switch in Mod Settings.

## Problems

### A power cord enters a pump through a pipe port

- **DROPPED** from this scope. Ship the built correction in standalone 0.2.1, as the mixed-mod ruling specifies. <!-- backlog:84 backlog:86 -->
- A declared pipe device takes its power cord at a corner on a diagonal. Its pipe ports stay clear.
- Small. One cord entry rule covers a lead beside the device and a conduit under it.
- Gimme Some Slack supplies the rule. FlowWorks declares corner entry on its own devices when Gimme Some Slack is present.
- The fix is on main. The current device check passed. The recorded live check shows the fixed pump and an unchanged heater.
- Use the Gimme Some Slack station on the joint walk with FlowWorks. Show the pump with a conduit underneath.
- His words from the FlowWorks walk follow. [Patch ticket](../../../../../infrastructure/state/items/RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE.md) · [Live proof](../evidence/cord_entry_live_20261129/run3_build2_success.json)

  > I've told you this before. The electric cables need to go into pipe devices like pumps that take pipe connections in all directions from diagonals... otherwise they look like they come in through a pipe connector and it looks very odd.

  > yes general rule for mixed mod interaction tickets.

### A fallen wire bends sharply at the ground

- **IN** because the bend can make a loose cable look like a bent rod on open ground. <!-- polish:16 -->
- The wire curves as its hanging part meets the ground. A wall can still force a tight turn.
- Medium. The same cable shape feeds the drawing and the cells where a live wire can shock a pawn.
- Gimme Some Slack owns the shape. This change needs no work from another mod.
- The current shape still uses the soft bend limit from the close-out. The open-ground check records some sharp turns.
- His words on the fall follow. [Polish](../polish.md) · [AerialSelfTest.cs](../../../../../src/RimMandrake/GimmeSomeSlack/Source/SelfTest/AerialSelfTest.cs)

  > falls straight, turns by about 90 degrees on the ground, and runs straight again, so it reads as a bent rod

### Small findings from the close-out

- Poles built together can link in pairs. A fallen ship cable can face its old direction after the ship turns.
- A battery linked through another battery can miss the run's look.
- A switch can show its baked glow. A lamp with its own look can show the run's look in the connected menu.
- **DROPPED** as a group. The close-out calls these insignificant. Fixes would touch several link and drawing rules. <!-- polish:11 -->
- Medium as a group. Changes would touch links, landing, look choice and switch art. They need no work from another mod.
- The link queue uses the nearest eligible anchor. The ship cable stores a map offset.
- Battery look choice follows a run it touches. The switch glow cover runs while cord art is on.
- The connected menu marks the run's look. The lamp's own menu marks its own look.
  [Polish](../polish.md) · [Anchor code](../../../../../src/RimMandrake/GimmeSomeSlack/Source/Aerial/CompAerialAnchor.cs) · [Link queue](../../../../../src/RimMandrake/GimmeSomeSlack/Source/Aerial/RM_MapComponent_Aerial.cs) · [Look choices](../../../../../src/RimMandrake/GimmeSomeSlack/Source/Aerial/ConduitStylePicker.cs) · [Switch light](../../../../../src/RimMandrake/GimmeSomeSlack/Source/SwitchLightDraw.cs)

## Divergent changes

### See which wires will snap before launch

- **IN.** The launch dialog names the ground anchors and gives their map cells. You can cancel and unlink a wire.
- The warning lists a span if it is up and only its ship end will lift. A cut span stays off the list.
- A wire between anchors aboard stays off this list. The keep-wires switch applies to those wires.
- Medium. The launch dialog and the take-off code must use the same rule for which wires snap.
- Needs the Odyssey launch dialog and the existing power anchor links. It needs no code from another mod.
- The existing warning comes at take-off. The new warning gives the player a choice before the ship leaves.
  [Current launch code](../../../../../src/RimMandrake/GimmeSomeSlack/Source/Aerial/CompAerialAnchor.cs) · [Example of the launch dialog in use](../../../../../src/RimMandrake/EnvironmentalHazards/Source/RM_Patch_LaunchHeldColonistWarning.cs)

### A wire snaps between the ship and the ground

- **DROPPED** as new work. The ship already leaves a fallen wire at the ground anchor and shows a snap message. <!-- backlog:63 backlog:68 -->
- No build work remains. Odyssey is needed for flight. This work needs no change in another mod.
- The study describes the old coil behaviour. The passed bar and current code describe the snap.
- The message says the wire snapped. The player sees the ship's fallen half after landing.
- The study was filed as `RIMMANDRAKE_CENSUS_COSTLY_TEST_ACTS_REPEATED_HE_SAW_SHIP_FLY`.
- His words from the close-out follow. [Costly test study](../../../../specs/2026-11-23-costly-test-acts/one_page.md) · [Passed bar](../locked_bars.json) · [Live row](../test_table.md) · [Owner wording](../../record.json)

  > Yes, the wire should snap ship-to-ground. Of course it would.

### The look menu shows a picture for each look

- **DROPPED** as Gimme Some Slack work. The build and Restyle menus already use matching icons and passed their bar. <!-- backlog:13 backlog:15 backlog:16 backlog:38 -->
- No build work remains here. FlowWorks owns its menu work. Both mods can use the same pictures from their own files.
- The old shared folder was a way to supply the icons. The player sees the pictures that each mod loads.
- His words on the menu and on when to take it follow. [Backlog](README.md) · [Commission](../../../../specs/2026-11-20-vanilla-electrical-art-home/commissions.md) · [Gimme Some Slack menu](../../../../../src/RimMandrake/GimmeSomeSlack/Source/Aerial/ConduitStylePicker.cs) · [Passed bar](../locked_bars.json) · [Icon ticket](../../../../../infrastructure/state/items/closed/RIMMANDRAKE_WIRE_STYLE_ICONS_INTO_EVERY_LOOK_MENU.md) · [Filing ticket](../../../../../infrastructure/state/items/closed/RIMMANDRAKE_SORT_SLACK_WALK_INTO_PATCH_AND_NEXT_VERSION.md) · [FlowWorks ticket](../../../../../infrastructure/state/items/RIMMANDRAKE_REDRAW_FLOWWORKS_FOUR_PLACEHOLDER_ARTS_FOR_ZERO_TWO.md)

  > the "change style" really needs some proper icons to represent the different options (true on ALL mods that use our style switches)

  > the new scope as the next version

### A battery wears the look of its run

- **DROPPED** as new work. The battery follows its run or wears the look you give it. The bar already passed. <!-- backlog:19 backlog:21 backlog:40 -->
- No build work remains. Gimme Some Slack styles the vanilla battery and needs no work from another mod.
- The earlier design sent it to Machine Looks. The close-out order put it in Gimme Some Slack.
- The icons and battery art share the commission `RIMMANDRAKE_DESIGN_HOME_FOR_VANILLA_ELECTRICAL_ART`.
- His words on the battery and the art design follow. [Backlog and close-out](README.md) · [Battery code](../../../../../src/RimMandrake/GimmeSomeSlack/Source/Aerial/ConduitStyles.cs) · [Passed bar](../locked_bars.json) · [Live row](../test_table.md) · [Battery ticket](../../../../../infrastructure/state/items/closed/RIMMANDRAKE_STYLE_SLACK_BATTERY_LIKE_THE_LAMP.md)

  > Go ahead and commission different looks for the battery at this time for the various styles too, like we did for the lamp already.

  > design and decide and advise

## Work that adds no bar

### The battery meter and its case

- The vanilla charge bar covers the painted gauge window. The charge still reads as the battery's meter.
- **LATER** for lining up the painted window with the charge bar. The meter reads now. This can wait for battery art. <!-- polish:18 -->
- Medium. The art would need to line up in each look and facing at play zoom. It needs no other mod.
- The Modern case has a small depth difference between views at close zoom.
- **DROPPED** for the Modern case depth. The art judge kept it and the difference does not show at play zoom. <!-- polish:20 -->
- Small if revisited. It would be a picture edit and a comparison of views. It needs no other mod.
  [Polish](../polish.md) · [Walk with the battery meter](../walk_brief/arrival_2.md) · [Art judgment](../../../../../infrastructure/state/delegated/2026-11-24/GSS_Close_Battery_SwitchUnlit.json)

### Use a single flight to check the wiring rules

- **IN** as test work. The player sees the same wires. A shorter live check is useful when this version touches launch. <!-- backlog:74 -->
- Medium. The removal check covers both switch values. The offline check must also prove that the game passes the switch value.
- Needs Odyssey for the flight and the existing gravship test. No change in another mod is needed.
- Fly with keep-wires on. Read the wire left at the ground anchor and the wire that stays up aboard.
- Read the landed power grid. Keep the brackets, the battery, its consumers and the check that rejects the old grid.
- Offline, prove that keep-wires off removes the aboard span and that landing skips auto-link.
- Plant a fault that ignores the switch. The check must fail on the fault and pass on the real code.
- Use the single flight only once the offline test gives the same evidence for the other switch value.
  [Study](../../../../specs/2026-11-23-costly-test-acts/one_page.md) · [Existing tests](../test_table.md) · [Flight test](../../../../../src/RimMandrake/GimmeSomeSlack/northstar/gravship_scene.py)

### Remove spare stops from the review map

- **DROPPED** because the close-out dropped station removal. The spare stops stayed and the old gap notes left the generator. <!-- backlog:25 backlog:27 backlog:44 -->
- The player sees no change in play. Small in the review tool, with extra checks for any stop that carries proof.
- This work needs no change from another mod.
- His words follow. [Close-out](README.md) · [Review generator](../../../../../src/RimMandrake/GimmeSomeSlack/human_review.py) · [Review map ticket](../../../../../infrastructure/state/items/closed/RIMMANDRAKE_CUT_SLACK_REVIEW_STATIONS_NOBODY_READS.md)

  > We should just delete stations we don't actually use for review, so we don't keep reviewing it or excusing it

### Repeat the old coverage review

- **DROPPED** because the close-out dropped the carryover review. This proposal calls for checks of the work that changes play. <!-- backlog:7 backlog:10 backlog:36 -->
- The player sees no change. Small as a review task. It needs no other mod.
- The old review was filed as `RIMMANDRAKE_JUDGE_SLACK_COVERAGE_AGAIN_UNDER_CALIBRATED_BRIEF`.
- The earlier card records the choice and its reason. [Backlog and close-out](README.md) · [Card record](../../../../../infrastructure/state/items/closed/RIMMANDRAKE_LAND_JUDGE_PROMPT_CALLS_FOUR_ANSWERED_BY_CARD.md)

  > Leave them, re-judge at next version

  > two of the three are already in live in-game visits, which find real failures better than a paper re-read. Buys: no spend or delay now; each gets a tested judge when its next Design Version opens.

The open-ticket list shows no rows under `mod:GimmeSomeSlack`. The cord fix is under `fix:GimmeSomeSlack`.
[List command](../../../../../src/RimMandrake/rimflow/list_home.py)

## The conversion and Mod Settings

- **IN.** The player gets plain controls for the launch warning and shocks. The condition check needs no biome rewrite.
- Small. The settings screen already has switches for messy cords, overhead power lines, switch lights, ignition, alerts and power-tap clamps.
- Keep the existing settings. Add **Warn before wires snap at launch** under Overhead lines, on by default.
- Add **Live wires can shock** as a plain switch, on by default. Keep the reach choice under it.
- A saved **None** becomes off. A saved **Only downed lines** or **All** keeps its reach. Fresh settings use **All**.
- Both switches apply to the current map. With all switches off, the player can still load a colony and use vanilla power.
- Floor cords follow real power connections and the ground they can cross. An overhead wire needs linked anchors and a clear span.
- A crossing pawn can receive a shock when a wire still carries power. Restoring the wire or cutting power removes the hazard.
- A live fallen wire can light fuel it touches. Power theft needs a clamp on another faction's power network.
- For the launch warning, the ship footprint and the state of each link decide what appears.
- The warning reads the ship's anchor links when the launch dialog opens.
- The fallen shape uses the existing rebuild. The scope adds no map-wide scan, job or tick loop.
- The conversion list has no entry for Gimme Some Slack. Its current settings and drivers have no biome gate.
- FlowWorks remains an optional partner for shared devices and hazards. This scope adds no new mod dependency.
  [Guiding Principles](../../../../../GUIDING_PRINCIPLES.md) · [Conversion list](../../../../specs/2026-11-21-guiding-principles/conversion_list.md) · [Cord settings](../../../../../src/RimMandrake/GimmeSomeSlack/Source/GimmeSomeSlackMod.cs) · [Overhead settings](../../../../../src/RimMandrake/GimmeSomeSlack/Source/Aerial/AerialSettings.cs) · [Settings proof](../test_table.md)

## The bars proposed

- Before launch, the dialog names and locates the ground anchors whose overhead power wires will snap.
- The next launch dialog omits a wire after the player unlinks it.
- The launch dialog omits the wire warning when the player turns it off.
- A fallen power wire curves from its anchor onto open ground like a loose cable.
- Mod Settings lets the player turn shocks off and restore their chosen reach.
- With every feature switch off, the player can load a colony and use vanilla power.

## Offline simulation

**Yes.** The launch rule and cable shape have more cases than a live flight or a still picture can show.

- Run shipped C# against a fake map and game. Share the same launch rule with the dialog and take-off.
- Vary where each anchor stands, whether its span is up or cut, and both keep-wires switch values.
- Test warning and shock switches on and off. Include saved settings with each old shock reach.
- Run the shipped cable shape on open and blocked ground. Sweep wire lengths, directions, strand counts and shape seeds.
- Check the ground cells against the shape that the player sees. Check live and dead ends and the pawn repairing that wire.
- The fake game leaves out the real dialog, the drawn cable and the map transfer on launch.
- In game, open the launch dialog beside linked anchors. Cancel, unlink the ground wire and open the dialog again.
- Use a cut wire and a wire aboard as controls. Read the dialog's actual text and the real link state.
- At play zoom, look at a fallen wire on open ground beside one that a wall forces to turn.
- Flip the new switches on a loaded colony. Check that the warning responds and a live wire shocks only when enabled.
- One flight checks the actual map transfer. A static read cannot show where the wire lies after the ship leaves.
  [Current offline checks and scenes](../test_table.md) · [Cheapest test ruling](../../../../RimMandrake/standing_rulings.md#the-cheapest-test-that-decides-the-bar--owner-2026-11-23)

## Pictures to draw before the bars lock

- Draw the launch dialog with a wire warning and a ground anchor location. Use the normal warning style.
- Draw the same fallen wire at play zoom on open ground and beside a wall. Show where it first touches ground.
- Draw the live end with its spark and the dead end without a spark. Use the current cable textures.
- These are review pictures. The launch dialog and cable drawing can use the existing game art.

For an early look, keep a small-list save with a launch-ready ship and a fallen wire station.
Give the save a grid key for the launch controls, ground anchors and fallen wire.
For the current build, open the saved close-out walk at the fallen wire station to judge the bend.
[Current walk save](../walk_brief/arrival_2.md) · [Early look ruling](../../../../RimMandrake/standing_rulings.md#the-opportunistic-early-look--owner-by-card-2026-11-29)
