# Machine Looks 0.1.0: the build plan

Design Version 0.1.0 (the pipeline locks a new mod at 0.1.0). Bars: `tree.json`. Scenes and showcases: `scenes.json`.
Root: `root.md` (VALIDATED by his card of 2026-12-06). Decisions and their undo: `record.json`.

Early look: 0.1.0 (the dressed base: every machine of the set in one look beside the wiring, the battery bank's new
gauges, the turret guns and the warning signs in the look)

## What it is

A mod of art and draw code. It adds no mechanic, no tick, no job and no item. Names: packageId
`mandrake.rm.machinelooks`, folder `src/RimMandrake/MachineLooks/`, namespace `RimMandrake.MachineLooks`, prefix
`RM_` (`design/NAMING_SCHEME_PLAN.md`).

## The set (measured at stage 3; record.json `d_set_measured_stage3`)

36 buildable defs from `design/specs/2026-11-20-vanilla-electrical-art-home/power_census.json`, checked with RimSage:

| group (one Mod Settings switch each) | defs |
|---|---|
| climate | Heater, Cooler, AtmosphericHeater (Anomaly) |
| production | ElectricStove, ElectricSmithy, ElectricSmelter, ElectricTailoringBench, TableMachining, FabricationBench, BiofuelRefinery, ElectricCrematorium, BioferriteShaper (Anomaly), SerumCentrifuge (Anomaly), SubcoreEncoder (Biotech), MechGestator (Biotech), LargeMechGestator (Biotech) |
| research | HiTechResearchBench, MultiAnalyzer |
| entertainment | TubeTelevision, FlatscreenTelevision, MegascreenTelevision |
| generation | WoodFiredGenerator, ChemfuelPoweredGenerator, SolarGenerator, WindTurbine, WatermillGenerator, GeothermalGenerator, ToxifierGenerator (Biotech), BioferriteGenerator (Anomaly), Electroharvester (Anomaly), GravcorePowerCell (Odyssey) |
| turrets | Turret_MiniTurret, Turret_Autocannon, Turret_Sniper, Turret_RocketswarmLauncher, Turret_FoamTurret |

Trap: the census's `buildable` reads False for the two mech gestators, whose `designationCategory` comes from a parent
def; RimSage's merged def shows `Biotech`. `C_SET_CENSUS` measures the set in the live game with
`game_defs.in_game`, never from the census or the dump.

Not in the set: lamps (Gimme Some Slack), the battery's picture (Gimme Some Slack), Ship_Reactor, the grav engine and
every unbuildable def, and the census row "other" (next version, `record.json` `next_version`).

## Structure and reuse

1. **Styles.** One `ThingStyleDef` per def per look, `RM_<Def>_<Look>`, defNames frozen once shipped (rule
   `R_STYLE_FIELD`). A patch adds `CompProperties_Styleable` to each def of the set that lacks it. Textures under
   `RimMandrake/MachineLooks/<Group>/<Def>/<Look>`, at drawSize x 128 px per cell (`C_TEXTURE_SHAPE`).
2. **The picker.** Link `src/RimMandrake/_Shared/StylePicker/StylePickerCore.cs` as its third consumer (Gimme Some
   Slack and FlowWorks are the other two). Machine Looks' own files hold its gizmo ("Restyle this machine") and its
   look list. The look icons are a copy at `RimMandrake/MachineLooks/UI/Looks/<Look>.png` (`kept_art.md`). A change to
   the shared core reruns the other two consumers' picker checks (`readiness.md` §What one fix sends back).
3. **Default and load.** A postfix where a building is spawned for the first time sets the default look on an empty
   slot of a set def; precedence: the player's pick, then an ideoligion's style chosen at build, then the default. A
   once-per-load pass (`FinalizeInit` of a GameComponent) fills only empty slots. The default reads Gimme Some
   Slack's default look through a soft reference when Gimme Some Slack is loaded (no hard dependency); Mod Settings
   can set it apart.
4. **Drawn parts.** Harmony on the draw of each part, choosing the material from the thing's style (rule
   `R_DRAW_TIME_MATERIAL`): `Building_TurretGun` / `TurretTop` (gun top), `CompPowerPlantWind` (blades),
   `CompPowerPlantWater` (wheel), `Building_MechGestator` (glass tank and top). This is the turret prototype that
   comes before any turret art (design.md, GPT point 2).
5. **Gauges and the contract.** A mod extension on a style, `RM_LookGauge`: the gauge window per rotation, the fill
   direction and the fill pictures; no extension means vanilla's bar (rule `R_GAUGE_CONTRACT`). Harmony on each vanilla
   caller of `GenDraw.DrawFillableBar` in the set: `Building_Battery.DrawAt`, `CompPowerPlantSolar.PostDraw`,
   `CompPowerPlantWind.PostDraw`, `CompRefuelable.PostDraw`, `Building_MechGestator.DrawAt`. A styled thing with a
   declaration draws the look's gauge in place of the bar. Gimme Some Slack's battery styles declare against the
   contract in a patch of their own, guarded by `PatchOperationFindMod` for Machine Looks (CLAUDE.md §A need that
   crosses two mods); that patch is a Gimme Some Slack patch version and joins its 0.3.0 battery art pass (its
   `polish.md` already holds the gauge-window line for this). `C_GAUGE_CENSUS` is the census check.
6. **Signs.** Harmony on `OverlayDrawer`'s render of NeedsPower, PowerOff, BrokenDown and OutOfFuel: the thing being
   drawn over picks the sign of its look (rule `R_SIGN_FOLLOWS_THING`); anything else draws vanilla's. Each look's
   sign keeps vanilla's silhouette and colour cue, and keeps no power apart from switched off.
7. **Mod Settings.** A plain on/off per group, default on. A group switched off draws vanilla's picture, parts, gauge
   and signs for its machines and leaves their stored style in the slot. A default-look setting (follow the wiring, or
   a look). A "clear this mod's looks" button that removes only `RM_` styles of this mod, on every map and in every
   stockpile and container.
8. **Proof script.** `src/RimMandrake/MachineLooks/validation.py` with the three scenes of `scenes.json`, filed as
   `RIMMANDRAKE_BUILD_MACHINE_LOOKS_FIRST_VERSION_DRESSED_BASE`.

## Order

1. The instruments first: `C_SET_CENSUS`, `C_GAUGE_FILL`, `C_GAUGE_CENSUS`, `C_SIGN_SET`, `C_NO_TICK` and the three
   scene entry points, each red before its part exists.
2. The skeleton: About, settings, styles with placeholder pictures, the picker as third consumer, default and load,
   clear.
3. The turret-top prototype and the other drawn parts, with placeholder art.
4. The gauge contract and the battery gauge first (his finding), then the other gauges; the Gimme Some Slack
   declaration patch.
5. The signs.
6. Art, one group at a time, each judged by the art judge against `design/RimMandrake/art_judge_brief.md` and the
   Gimme Some Slack pictures of the same look before `art install`. Order: climate, production, research,
   entertainment, generation, turrets (the battery gauge and signs art with the first group).
7. Offline tests green, then the live plan, then the live pass (CLAUDE.md §The test is built with the item).

## Small list

Machine Looks, Gimme Some Slack (its battery looks carry the gauge declaration; its default look is followed),
Harmony, all five expansions, an advanced-zoom mod, Character Editor. Ideology's style precepts serve the ideoligion
scenes. Written by the builder to `version/small_list.json`.

## Three designs for the gauge (a real choice)

- **A. Patch each vanilla caller (the pick).** Five small prefixes, each knows its thing, so it can read the style.
  Cost: five patch points to keep. Risk: another mod that also patches `Building_Battery.DrawAt`.
- **B. One patch on `GenDraw.DrawFillableBar` with the current thing in a thread-static slot.** One patch point, but
  the slot must be set by a patch on each caller anyway, and any other caller in any mod would read a stale thing.
  Rejected: more fragile than A for no saving.
- **C. No gauge code: a picture per fill step swapped by the style graphic.** No draw patch, but a picture set per
  step per look per facing, and the battery's base picture would redraw on every charge change (a map mesh rebuild).
  Rejected: art count and mesh cost, against `d_forty_colonist_load`.

## Risks

- Another mod that patches the same draw methods or replaces a turret's top: test on the small list only now; the
  full list waits for the integration phase (about 0.3.0).
- An ideoligion style and our default on the same build: the precedence in step 3, decided by `ideo_style`.
- Art volume (about 250 pictures for the Core set, more for the DLC defs): one group at a time, each judged before
  install; a bar never counts pictures.
- Two mods on the battery: its picture is Gimme Some Slack's, its gauge and signs are ours, joined only by the
  contract. If the Gimme Some Slack declaration is late, the battery keeps vanilla's bar (the contract's default) and
  the `gauges` bar stays undecided for the battery until it lands.

## offline simulation

Yes, narrow. The shipped code, run against fake things and settings with no game: the gauge's fill-to-picture
function (`C_GAUGE_FILL`, fill from empty to full, each rotation and look), the style precedence (pick, ideoligion,
default, empty slot on load) and the settings rule (a group off draws vanilla, the stored style kept). It leaves out
everything rendered: whether a picture reads as our art, gauges and signs at play zoom, and motion; those are the live
scenes. No state machine and no physics: the rest is art and one cheap live look decides it.
