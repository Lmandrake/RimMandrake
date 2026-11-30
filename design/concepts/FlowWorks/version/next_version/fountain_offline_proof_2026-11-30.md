# The FlowWorks fountain's moving liquid, proven offline in Python (2026-11-30)

Item: `RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN`. Design and the owner's words:
`fountain_design_2026-11-30.md` beside this file. His bar: *"It must read as a fountain, not a blue droplet mass."*
Nothing here is C#, a def or a game run. Written 2026-11-30 about 6:45 AM PST.

## What was built

- `src/RimMandrake/FlowWorks/art_source/Fountain/jet.py`: the picture at a moment is a pure function of the tick, the
  flow schedule, the wind, the temperature, the liquid, the design and the lit flag. Each parcel of liquid is placed in
  closed form from its spout, its launch time and a hash seed. Nothing is carried from frame to frame. Every periodic
  term has the loop period, so the frame at tick t and at t plus one period are the same bit for bit.
- One thickness number per liquid (`Liquid.theta`) derives everything else: throw speed, break point, piece size and
  count, spread, ribbon width, lumpiness, strands, sputters and the kind of landing. Water 0.05, mucus 0.6, tar 0.93,
  chemfuel 0.08. FlowWorks has no liquid named mucus. Its slimes (`viscosityClass` Heavy,
  `Defs/LiquidTypes/LiquidDefs/RM_LiquidDefRegistry.xml`) are the thick liquids, so mucus here is a green-yellow slime.
- The spout points, the basin ellipses and the stone that stands in front of each basin were measured on the aligned
  pictures of A, B and C (`../../../../../src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/fountain_three_aligned/`).
  The basin surface is the wet picture's painted water, recoloured for each liquid. Under it is the dry picture.
- `selftest_jet.py` is GREEN on 4 checks:
  - the same inputs give the same frame, bit for bit, also after other frames were drawn;
  - frame t equals frame t plus 1 period and t plus 7 periods;
  - at flow 0 there is no liquid quad, and the frame equals the dry picture;
  - a planted carried particle pool turns the first check red.
  Each of the other two checks was also seen red on a planted fault: time not taken modulo the period made the loop
  check red, and a 0.03 flow leak at "off" made the flow-0 check red.
- `previews.py` builds the GIFs, the judge's stills, the MP4 sheet and the bench. `judge_previews.py` is the judge.

## The two algorithms compared (water, full flow, calm; 240 frames each)

| design | ribbon + pieces: quads a frame (mean / max) | geometry ms a frame (median / max) | pieces only: quads a frame | geometry ms |
|---|---|---|---|---|
| A, tiered bowl | 200 / 218 | 2.31 / 6.73 | 912 / 918 | 0.84 / 1.68 |
| B, spout pillar | 126 / 137 | 1.51 / 4.08 | 394 / 401 | 0.56 / 1.30 |
| C, cairn spring | 139 / 151 | 1.24 / 2.73 | 244 / 251 | 0.70 / 3.13 |

- A quad is one ribbon segment, piece, ring, strand, flame or smoke puff. That is what a C# port would draw.
- **Ribbon + pieces reads as a fountain, and it draws 2 to 4.5 times fewer quads.** Pieces only draws a stream as
  froth. The judge called pieces only "bulkier and foamier, especially on A" and picked the ribbon.
- In Python the pieces-only geometry is faster, because each numpy call has a fixed cost and the ribbon makes more
  calls. A C# port's cost goes with the quad count, so ribbon + pieces is also the cheaper one to draw. [guess ~75%:
  well under 0.1 ms a fountain a frame in C#; nothing was measured in C#.]
- The PIL raster takes 8 to 43 ms a frame (the lit cases are the slowest, because of the blur). It serves only the
  previews and says nothing about the GPU.
- Every case's numbers: `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\work\preview_stats.json`;
  the bench: `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\work\bench.json`. The ribbon cases of
  all liquids and conditions stay between 30 quads (B frozen) and 231 (B tar lit).

## The judge's verdicts

GPT through `gpt_consult.py` made none of the previews. It answered one question for each preview at true scale:
*does this read as a fountain of that liquid, yes or no, and why*. Before that, I looked at every preview at 4x and at
true scale. Records: `infrastructure/state/delegated/2026-11-30/flowworks_fountain_jet_<group>.json` (the groups are
algorithms, liquids, gauge_wind, frozen_lit and rework).

- Round 1 gave 20 YES and 3 NO:
  - `A_tar_full`: the falls "resemble rigid rods";
  - `B_tar_full`: the arcs "resemble cables";
  - `C_water_gauge`: the cascade looked the same at every flow.
- All three were reworked once:
  - tar ropes are lumpy, and a gob swells, hangs and drops at each mouth;
  - the width of every stream and sheet now follows the flow drawn;
  - the gauge stills show the middle of each phase.
- Round 2 checked those three and the four previews whose pictures the rework changed. The three reworked previews
  and three of the four changed ones read YES. **`B_tar_lit` reads NO in round 2.** It was YES in round 1, before the
  tar rework. The judge said: "the orange spots read as glowing beads and hot patches in black liquid ... continual
  flames along the streams and basin are not legible". There is no third check, so the preview is shown with this
  verdict. The fix that the judge names, which is not done: flame shapes on burning tar big enough to survive true
  scale.

## The picks that the owner makes (each preview: true scale and 4x, each beside a vanilla human)

All the previews are in `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\`. One MP4 shows every case
side by side: `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\flowworks_fountain_all_cases_sheet.mp4`.

1. **Algorithm** (recommended: ribbon + pieces):
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\A_water_full.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_water_full.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\C_water_full.gif`
   - against pieces only:
     - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\A_water_full_piecesonly.gif`
     - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_water_full_piecesonly.gif`
     - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\C_water_full_piecesonly.gif`
2. **Thickness: does mucus clump and splatter, does tar ooze and sputter?** All YES.
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\A_mucus_full.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_mucus_full.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\C_mucus_full.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\A_tar_full.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_tar_full.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\C_tar_full.gif`
3. **The flow as a gauge.** Each loop runs 12 s: off, climbing, full height, sagging and sputtering, backed up. All
   YES.
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\A_water_gauge.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_water_gauge.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\C_water_gauge.gif`
4. **Wind** (blowing east). All YES. His choice: how far a strong wind may carry liquid past the rim. In the strong
   preview it lands on the ground, as the design asks (the spill lands where the picture lands).
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_water_wind_light.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_water_wind_moderate.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_water_wind_strong.gif`
5. **Frozen** (an ice picture, still). All YES.
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\A_water_frozen.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_water_frozen.gif`
   - `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\C_water_frozen.gif`
6. **Lit**:
   - chemfuel, YES: `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_chemfuel_lit.gif`
   - tar, **NO** (see above): `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\B_tar_lit.gif`

The judge's stills for each preview are in `D:\ClaudeWork\rimmandrake\showings\flowworks_fountain_20261130\judge\`.

## Can a pipe or a hose that pumps out chemfuel or tar be lit today? (code read, no game run)

**No, when the hose or outlet spills onto dry ground.** Paths are under `src/RimMandrake/FlowWorks/`.

- On dry, standable ground the outlet kind is `Ground` (`Source/Machinery/RM_LiquidSpill.cs:80-85`). The spill then
  lays filth: `liquid?.spillFilth ?? RM_Filth_LiquidSpill` (`RM_LiquidSpill.cs:393`).
- `RM_Liquid_Chemfuel` sets no `spillFilth` (`Defs/LiquidTypes/LiquidDefs/RM_LiquidDefRegistry.xml:491-514`), so it
  lays `RM_Filth_LiquidSpill` (`Defs/LiquidTypes/ThingDefs/RM_Filth_LiquidSpill.xml:13-35`). That def has only Beauty
  and Cleanliness stats.
- Tar lays `RM_Filth_Tar` (`Patches/LiquidTypes/RM_LiquidSpillFilth.xml:9-15`; def
  `Defs/LiquidTypes/ThingDefs/RM_Filth_Tar.xml:78-107`). That def has no Flammability either.
- Vanilla `BaseFilth` sets no Flammability (`Data/Core/Defs/ThingDefs_Misc/Filth_Various.xml:4-21`), and the stat
  defaults to 0 (`Data/Core/Defs/Stats/Stats_Basics_General.xml:141`).
- Vanilla's own chemfuel puddle, `Filth_Fuel`, has Flammability 2.0 (`Filth_Various.xml:365`). FlowWorks does not use it.
- FlowWorks' fire code lights sheet squares and canal channels only (`Source/Sheet/RM_SheetFire.cs:69-88`,
  `TryLight` at `:123`). Nothing reads spill filth for fire.
- **Yes, when the liquid is a sheet or a canal.**
  - Chemfuel (`RM_Fluid_Chemfuel`, `Defs/Canals/FluidDefs/FlowWorks_PitFluids.xml:86-96`) burns as an inferno.
  - Tar (`RM_Fluid_Tar`, `Defs/Canals/FluidDefs/FlowWorks_Fluids.xml:53-69`) burns as a slow creeping fuse.
  - A lit sheet square burns while it holds liquid. It goes out only when its liquid is gone or its fluid cannot burn
    (`RM_SheetFire.cs:255`), so a sheet that is fed keeps burning.
  - Sheets are fed by canal overflow, flood release and fill-in, not by a hose on dry ground.
  - No smoke or soot effect exists for burning tar (searched `RM_LiquidFire.cs`, `RM_SheetFire.cs`, `RM_FireMath.cs`
    and `FlowWorks_LiquidFire.xml`). His "slower and smokier" is half true today: tar burns slower, but it makes no
    smoke.
- So the fountain cannot simply inherit fire from the dry-ground spill. Either the fountain's basin is a burnable sheet
  or pool, or the hose spill is made burnable. This gap is filed for FlowWorks' next version in `README.md` beside
  this file. Its acceptance test is there.

## What is not here

- No C#, no def and no game run, by the brief. The motion was judged from stills. Only the owner's look at the GIFs, or
  a game, sees it move.
- `B_tar_lit` keeps its NO, as written above.
- C has no jet, so on C "pieces only" changes only the spill. The cairn's cascade is the same path in both algorithms.
- Polish: the 4x panels repeat the human at 4x. A pick sheet could show him once.
