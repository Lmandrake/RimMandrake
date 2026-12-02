# Ignition’s ember extreme

Decision design, 2026-12-01 PST. The moving edge carries fire, and Plumes and Rooms carry smoke. In ordinary weather,
a crew can read the head and hold a prepared line. In a dry gale the ground can catch fire beyond the break.
Give the player a warning they can act on and a way out across the wind.

**Pick.** Let dry fuel and hard wind work together. Give the player a **Dry gale** danger letter when the fire starts
to build the heat that lifts coals. The letter should pause at its first appearance, point to the fire, and say
“Embers may cross the break. Move across the wind.” Dry grass and bent smoke explain the letter. A player who sees
dry grass and low, fast spray before ignition can stage water and plan a route while the ground is still clear.

## What makes the extreme

- **Two limits.** The grass has to be very dry and the wind very hard. This is easy to learn from the ground and
  the way the wind bends cloth, spray and smoke. A hard gale over damp ground stays fightable. Some slightly
  weaker winds drive the driest grass past the crew before this rule calls for a warning.
- **Wind and dryness together.** Drier exposed fuel needs less wind for long embers. More moisture takes more
  wind, then the effect falls away. A stand of dry grass on the edge of a gale can force a retreat. Soaked
  ground can still keep a landing ember from starting a fire. Use the local fuel and the single wind that
  Ignition shares with the other mods. A fire can start on any map and reach this state. Wetting fuel, clearing
  it and falling out of the gale all take something away from the fire.

Both rules require fire and a build-up of heat in its exposed fuel before they let long embers go. The onset of that
build-up is the warning state. Hotter dry fuel makes loose coals sooner. A lull drops those coals back into the
fire, and fresh fire still has to heat its own fuel. In the lab we use accumulated dry heat for a grass source
during the current strong-wind spell. In the game that state belongs to the exposed burning patch. When wind
shifts, the sign and the embers read the shared bearing. When rain wets a patch or the wind eases, launches stop,
and the sign stays while any long
embers are still in flight. An ember path and an actual new fire should both be visible. Random throws decide
where coals land. Fuel, heat and wind decide whether they can travel far.

## Signs the player can read

The first danger cue for each option would come from the same build-up state. The steady test first reaches it when
the front is lit. The lead on an existing fire in changing weather, and the lead a player can actually use, need a
look in the game.

- **Ground and wind.** Dry grass pales. Dust, fountain spray and streamers bend low and agree with the smoke.
  These are preparation signs before a fire. For a precise warning, add ash lifting in a low sheet from the active
  fire as it enters the dangerous build-up. Let ordinary dust and dry grass keep their everyday meanings so the
  precise cue is distinct. A dark sky can show that there is a lot of smoke. Its colour can change for other
  reasons, so use it as context. **ESTIMATE medium to high build cost.** Needs fuel appearance, shared wind
  effects and a readable ash layer over several ground colours. A player zoomed into a room can miss it.
- **Crown and sound.** Low sparks climb into a bright ragged crown and the fire’s sound rises to a roar as the
  build-up starts. The sparks in this cue stay in the fire until the first coals can travel. The crown leans with
  the plume. It settles in a lull and returns if the fire builds again. **ESTIMATE medium build cost.** Needs
  an effect and a sound loop tied to the same state, with silhouettes that read through smoke and daylight.
  A player can miss the fire or play with sound off.
- **Dry gale letter.** Show it on entry while the coals are heating. A click jumps to the fire. Name the
  danger and say to move across the wind. Keep the active warning visible while the fire can launch long embers
  or any are in flight. On a lull, clear it when the last coal has landed. Use one letter for a continuous
  danger on a map, with an updated target if the dangerous fire moves. **ESTIMATE lowest build cost.** Needs
  the shared danger state, a letter that pauses, a target and a rule for clearing and renewing the warning.
  It reaches the player away from the fire. Save the active warning and flight state across load.

## What the sweep showed

**MEASURED** with `ember_extreme.py`. Same moving edge, east wind, 275 wind/dryness bins, 3 seeds per bin and
the proof’s 18-cell grass lane. The two defences are a wet strip with a back-burn and six water crews. A defence
holds a bin when that same defence holds against every seed whose undefended fire reaches the protected grass.
“Running” uses the proof’s spread class between creeping fire and fire that outruns a walker. The sweep keeps
the proof’s control deadline and its follow-up after the control breach. Smoke does not change the crew or
walking result in this fixture.

For these lab settings, two limits means wind at least 21 and dryness at least .8. Combined means wind × dryness
at least 17. The common heat proxy allows launch after 150 dry-equivalent ticks. These are inputs on the
proof’s experimental scales. The short-ember comparison uses the same attempts with a reach scaled to .08,
which yields at most a three-cell jump. The lab samples the first warning and records the first across-strip
trajectory from upwind to the protected grass, then the first ignition anywhere in that grass. A trajectory can
arrive without lighting fuel. Flights in this model are instantaneous. The active test follows the trace if
the grass catches before an ember crosses. Each bin one wind or dryness step below the extreme counts once,
even if it borders the extreme on both axes.

| Rule | Where long embers can start, of 275 bins | Where at least one defence always holds | Warning to first crossing / to first protected ignition | Crossings one step below |
| --- | --- | --- | --- | --- |
| Two limits | **12**, a rectangle in the upper-right. Wind 21–24, dryness .8–1. | **101/101** running bins below. Both lines still lose in **6** faster bins below. Every active bin loses both. | **3.20–5.20 s / 3.20–5.20 s**. Both defences lose in all **72** active trials. The reference walker clears in **72/72**. | **0/42** defended trials in **7** adjacent bins. |
| Wind and dryness together | **17**, a stepped corner. At dryness .8, wind 22–24. At .9, wind 19–24. At 1, wind 17–24. | **101/101** running bins below. All **208** pressuring bins below have a hold. Every active bin loses both. | **3.20–5.44 s / 3.20–4.97 s**. Both defences lose in all **102** active trials. The reference walker clears in **102/102**. | **0/54** defended trials in **9** adjacent bins. |
| Short embers, comparison | **0** long-ember bins. Short embers are possible anywhere their ordinary launch and landing conditions hold. | **88/101** running bins. Of the other **13**, **11** vary by seed and **2** lose both defences in every seed. | No extreme warning. **0/1,350** defended trials carry an ember all the way across the three-cell strip. Short hops can still light grass within or beside a defence before it is ready. | No extreme edge. The wide break also held at the top wind in all **3** seeds. |

**MEASURED escape reference.** From the first protected column to the side of the lane is 9 cells across the wind.
At the proof’s 4.6 cells/s, this takes about 2 s from the sign. It is earlier than both the first crossing and the
first protected ignition in every active trial. That leaves at least 1.2 s on this model clock after walking
clear. This is a straight walk to fuel-free ground. Smoke exposure, hesitation, doors, injuries, falls and
orders to gather animals are outside that reading.

**MEASURED limit of the proof lane.** With no embers, both scheduled defences already lose in the same 17 bins
the combined rule warns about. Of those active trials, every water trial loses before the crews are ready and
every back-burn trial loses before the wet strip goes down. These losses tell us to warn about fast fire as
well as distant spots. They cannot tell us that a break already in place would lose. In the matched picture run
the same lane has a permanent seven-cell strip in place before ignition. At dryness 1 and wind 17, the first
ember to light grass beyond it breaches at **4.39–5.44 s** from the sign, in all **3** seeds. One wind step
down, all **3** still hold at the **60 s** check. This is a separate demonstration with the same starting
fire and a prebuilt break. The combined rule’s 17 bins are a small corner of this grid. How often a colony
actually gets this weather is **UNMEASURED**.

## What the live game must show

A prepared crew can hold an ordinary running fire. In the rare dry gale, the player can read the change while
there is still room to move, and can get clear across the wind before the protected side catches. Read it in
daylight and at night, from normal zoom and while looking away from the fire. Confirm the letter gives real play
time to redirect pawns, that routes account for smoke and slower walkers, that a gust or a load cannot throw an
unannounced coal, and that lulls give useful chances to act. Watch actual colony weather for rarity and repeat
letters. Tune the wind, fuel and look by those experiences.

## Look and reproduce

- `D:\ClaudeWork\rimmandrake\showings\ignition_ember_extreme_20261201\pick_a_ember_window.png`
- `D:\ClaudeWork\rimmandrake\showings\ignition_ember_extreme_20261201\pick_b_extreme_night.png`
- `D:\ClaudeWork\rimmandrake\showings\ignition_ember_extreme_20261201\pick_c_break_holds.png`

From the [kept simulator](../2026-12-01-ignition-engine-proof/sim), run `python3 -m unittest -q`,
`python3 ember_extreme.py /tmp/ignition-ember-sweep.json` and
`python3 ember_picks.py "$OUTPUT" /tmp/ignition-ember-sweep.json`. The test run checks the warning, the hard edge
and the wide break alongside the original suite. The sweep reproduced the proof’s 101 running holds with long
embers off. The images add the existing plume rendering and mark the proposed warning text on the clock.
A blind read independently reproduced the paired wide-break result and checked the warning and timing claims.
