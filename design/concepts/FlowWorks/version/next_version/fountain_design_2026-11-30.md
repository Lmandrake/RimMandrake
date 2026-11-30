# The FlowWorks fountain as a showpiece: design in progress (2026-11-30)

A design conversation between the owner and the Conductor, the morning of 2026-11-30. Nothing here is built. No fountain
code exists in FlowWorks (searched 2026-11-30: no fountain building, comp or def). The earlier build spec is
`infrastructure/state/items/closed/FOUNTAIN_LOOP_BUILD_PUMPS_ITS_OWN_RAIN.md`; the sculpture family brainstorm is
`design/RimMandrake/fountain_sculptures_v2_2026-10-23.md`. The art (designs A, B and C, basins aligned) is described in
`art_fountain_three_aligned_2026-11-29.md` beside this file.

## His words

About 5:35 AM PST:

> Fountain: Approved, these are all excellent and should be kept as valid variants for the fountain. We should do some
> design work to think about how we could animate the fountain beautifully in the game. It's something of a showpiece. I
> would like to know what code lay behind the fountain in FlowWorks so far. If none, I would like to do some of the
> designing with you now on it.

About 6:05 AM PST, after the Conductor's proposal:

> The fountain makes FlowWorks' various liquids come to life dramatically. I am shocked we might be able to implement an
> actual fountain. We should try, then optimize for performance later. It would need to support all the different
> liquids, so this is a big deal for viscosity studies. Thin liquids would work as expected. Thicker liquids (mucus)
> would clump and splatter disgustingly. Extremely thick liquids (tar) would simply ooze out with occasional vile
> sputters. Three painted frames as fallback makes sense. I love that the Jet height follows the water that was taken and
> is a dynamic measure of the pressure/flow in your pipes. That's real value and insight for the player, as art. It also
> invites the player to place this upon an "island" of raised land within a decorative moat around it, fully engaging the
> Rimworld experience. That leads us to need to consider "buried pipe" as a real option now in FlowWorks: it would show
> the pipe diving underground where regular pipe meets it. It should be much more expensive to install (labor) due to the
> digging required. We need to think about how the pipes interact when they hit a canal/pit. I think we should have pipes
> attempt to be intelligent about it, using mixtures of "bridge over it" vs. "pipe just angles downward/upward in 3D as
> expected" to "pipe climbs down the wall and runs along the pit floor." I need some design discussion with you on the
> feasibility of this, to keep it from getting so complex we end up in another nightmare dev loop for pipes alone: that's
> not desired. So YES, let's see what we can do with a really beautiful fountain as you designed. I also really like that
> the fountain shows the wind, the freeze temperature, and the colony water pressure. Drop the rainbow for now. Sounds is
> excellent but on another sound pass we're not ready for yet. Yes, let's look for highly efficient algorithms in Python
> first. It must read as a fountain, not a blue droplet mass. Once we prove out the three fountains we have, we can have
> a whole art/sculpture line of fountains of varying sizes. We must also think about chemfuel fountains and what happens
> when they are ignited: continual fire. That is right, because the player can already have a pipe/hose pumping out
> chemfuel and lighting it (something for us to check too already present). Same for tar, only slower and smokier.

## Settled by him

- The jet is real moving liquid, not three cycled frames. The three painted frames stay as the fallback when the effect
  is switched off in Mod Settings.
- Jet height follows the liquid that the fountain drew: the fountain is a gauge of the flow and pressure in the pipes.
- The fountain shows the wind and the freeze temperature.
- It supports every FlowWorks liquid, and the liquid's thickness decides the look:
  - thin (water): a fountain as expected;
  - thicker (mucus): clumps and splatters;
  - very thick (tar): oozes out, with occasional sputters.
- A fountain of a liquid that burns can be lit, and then burns continually while it is fed. Chemfuel burns fast; tar
  burns slower and smokier.
- It must read as a fountain, not as a mass of blue droplets.
- Try first, then make it fast. Find efficient algorithms offline in Python first.
- Dropped for now: the rainbow. Later, on a sound pass: sound that follows the flow.
- After the three designs are proven: a line of fountain sculptures of several sizes.

## The Conductor's proposal for the mechanism (to prove offline)

- **A pure function, no stored particles.** The picture of the fountain at a moment is a function of the time, the flow
  drawn, the wind, the temperature, the liquid and the design. Each droplet's place is computed in closed form from its
  spout point, its launch time and a fixed seed. Nothing is simulated from frame to frame, so the cost is flat and the
  picture is the same after a save and a load.
- **Streams first, droplets second.** Near each spout the liquid is a continuous ribbon along its arc, with a texture
  that scrolls along it. The ribbon breaks into droplets near the top of the arc and on the way down. This is what makes
  it read as a fountain.
- **One thickness number per liquid** sets: how far the ribbon holds before it breaks, the size and number of the
  pieces, how high the same flow throws them, and how they land (ripple, splat, or a slow dome that sputters).
- **Spout points** are measured from each design's picture, so A, B and C keep their shapes.
- **The basin and the spillway** use FlowWorks' own liquid surface.
- **Flow to height:** the jet climbs when switched on, sags and sputters as the supply falls, and falls to a burble when
  the basin is backed up.
- **Wind** bends the arcs. The spilled liquid lands where the picture lands, so the ledger stays exact.
- **Freeze:** below the liquid's freezing point the jet is an ice picture and draws nothing.
- **Fire:** a lit fountain of a burning liquid shows flame along the stream and in the basin, by the rules that a spill
  of that liquid already follows.

## To check in the game as it is

- A pipe or a hose that pumps out chemfuel can be lit, and the spill burns while it is fed. He believes this is already
  present. The same for tar. The fountain must inherit this, not rebuild it.

## Open, in discussion with him

### Buried pipe
- His idea: a pipe that runs underground, more expensive in labour, with a picture of the pipe diving where it meets a
  surface pipe.
- The Conductor's view: low risk. Vanilla has the pattern (a hidden conduit: costs more, is not drawn, shows in an
  overlay while you build). It needs the dive picture at each end, an overlay to see it, and its labour cost.

### A pipe that meets a canal or a pit
- His idea: the pipe chooses between a bridge over it, an angle down and up, and a climb down the wall with a run along
  the floor.
- The Conductor's view, to keep it out of a long development loop:
  - The route never changes the flow. The pipe net stays a graph; only the picture and the placement rule change.
  - One rule gives two of his three modes: the pipe is drawn at the height of the ground under it, with a riser where
    two neighbouring heights differ. A shallow canal gives the angle down and up; a deep pit gives the climb down the
    wall and the run along the floor. No case is chosen; the picture is a function of the dug depth of each cell.
  - The bridge over a gap is the pipe span that exists. The only choice is span or follow the ground, and a function of
    the gap's width decides it.
  - The picture is drawn from line segments, as the bridge cables are, not from a sprite for each case. Four looks times
    each case times each direction as sprites is the art explosion to avoid.
  - Digging under a pipe later needs no migration: the function is read again when the cell changes.
  - A buried pipe is the same function with a height under the ground. A pit dug deeper than the pipe exposes it, and it
    then draws on the pit's floor and walls.
  - Refused for now, because each one opens a loop: a mode that the player picks cell by cell; a flow loss by route;
    pressure from height.
  - Solve the whole space offline in Python first (gap width, depth, liquid level), and rule each region, before any C#.

## Settled by him at about 6:20 AM PST

His words:

> I agree with your four lines.

> Agreed, no hydraulics pressure (though we do need a reason for players to need larger vs. smaller vs. many pumps, and
> right now I think we just ask them to have a single pump somewhere on the network weirdly).

> We also need to make liquid intakes for deep pools a structure that can be built, so pipes can simply "draw from" large
> deep bodies. It would be designed to be buildable in deep liquid and provide a source for the network that pipes can
> connect to.

So, for a pipe that meets a canal or a pit, the four lines above stand: the route never changes the flow; one height
function gives the angle and the climb; the bridge is the pipe span that exists; the pipe is drawn from line segments.
Pressure from height stays out. The liquid intake is an entry on `README.md` beside this file.

### Open: a reason for larger, smaller and many pumps
- His point: today one pump anywhere on a network seems to be enough, and that is odd.
- The Conductor's proposal, not yet answered by him: a pump is a rate, not a pressure. Each pump moves so many litres an
  hour. Each fixture asks for so many litres an hour. The network delivers the sum of its pumps, shared among what asks.
  More or larger pumps then mean more sprinklers at once and a higher fountain jet, and the jet shows the shortfall.
  A second number, how deep a pump can lift from, gives a reason for a larger pump at a deep pit. No pipe route enters
  either number.
- What the pump code does today, read by the Conductor at about 7:30 AM PST 2026-11-30 (design
  `design/RimMandrake/liquid_network_semantics_design_2026-10-11.md` §3.3, and `Source/Sprinklers/RM_Sprinkle.cs`
  `HasPressure`): only a pump takes liquid out of the world, at its own budget for each cycle, and several pumps add
  up; a sprinkler needs a working pump anywhere on its network, as a yes or a no; a pump on Pour drains a Dump tank
  faster than gravity. Tank to tank moves, machines that draw from tanks and the slow Dump drain need no pump. So a
  player with full tanks has no reason to own a second pump.
- His answer at about 7:30 AM PST, to the question whether the direction of a pump as a rate suits him: *"Yes, that suits
  me."* The direction: each thing that sprays or jets (a sprinkler, a fountain, an Outflow end) asks for a flow, and the
  network delivers the sum of its working pumps, shared among what asks; a second number is how deep a pump can lift
  from; tank to tank moves and machines stay free of pumps. The offline study
  (`RIMMANDRAKE_STUDY_PIPES_AT_PITS_OFFLINE_BEFORE_ANY_CSHARP`) tests the sharing rule.

### Next step, not launched yet
- One offline study in Python, before any C#: the height function over the whole space (gap width, dug depth, liquid
  level), each region ruled; the buried pipe as the same function below the ground; the intake in a deep pool; the pump
  as a rate. Owed item: `RIMMANDRAKE_LAUNCH_PIPE_PIT_STUDY_HE_AGREED_FOUR_LINES`.
