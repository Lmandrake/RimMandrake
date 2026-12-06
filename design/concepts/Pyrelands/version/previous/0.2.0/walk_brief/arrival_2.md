# Pyrelands 0.2.0: walk brief, arrival 2
written_by: conductor-window-40fd7795

Written at 6:05 PM PST 2026-11-29 by the Conductor window (session 40fd7795), after the walk, as the record of arrival 2. The Conductor window made the stage moves of this evening on the owner's verdict; it is not a fresh reader. The body is the brief of arrival 1, which the fresh reader rm-detached-bench-rimmandrake-steward-pyrelands-pre-human-1795996152 wrote (arrival_1.md holds that reader's own line). The one new paragraph is the first paragraph under "What changed since his last look".

## What to open

- **The savegame:** `D:\ClaudeWork\rimmandrake\instances\b\Saves\PYRELANDS_0.2.0_VISIT1_WALK_SIGNED.rws` on **ArchSmall**
  (27,672,452 bytes, saved 2026-11-29 10:07 AM PST [measured]). Storyteller Cassandra on Peaceful. The save is paused.
- **The smoke companion:** `D:\ClaudeWork\rimmandrake\instances\b\Saves\PYRELANDS_0.2.0_VISIT1_WALK_SIGNED_SMOKE.rws`, the
  same map with the smoke weather forced and locked (station 8). Smoke is map-wide, so it has its own save.
- **The mod list:** the Pyrelands small list, tier `pyrelands` (19 mods, all five expansions, the advanced-zoom mod and
  Character Editor), `D:\Luke\dev\RimMandrake\design\concepts\Pyrelands\version\small_list.json`. ArchSmall already runs
  this tier. The walk build was Pyrelands at commit 720a3efbce (composed mod hash 3e98ad7e); ArchSmall now runs 235a595465, which adds only the ash-cover fix below.
- **Sign books:** each station has a sign book that says what to look at, what to do and what to decide. The sidecar is
  `D:\ClaudeWork\rimmandrake\instances\b\JawaBenchReviewSigns\PYRELANDS_0.2.0_VISIT1_WALK_SIGNED.txt`.
- **Where to look first:** station 1 (burn front) at the map's south-west, then east along the row. The sign cells
  (x, z) and the rect each station covers:

| station | sign cell | rect (x, z, w, h) |
|---|---|---|
| 1 burn front | 38, 37 | 28, 20, 20, 16 |
| 2 creatures | 78, 37 | 68, 20, 20, 16 |
| 3 scorch-fruit | 118, 32 | 112, 22, 12, 12 |
| 4 roofed grass START | 231, 52 | 228, 43, 13, 9 |
| 4a roofed grass AFTER | 245, 52 | 241, 43, 8, 9 |
| 5 charred ruin | 175, 75 | 167, 63, 16, 12 |
| 6 one spark | 110, 69 | 100, 52, 20, 16 |
| 7 grass under ash | 42, 85 | 32, 75, 21, 9 |
| 8 smoke (companion save) | at station 2's window | a colonist in the open, one in a sealed 3x3 room |

- **Creature pens:** a block of 16 stone pens at x 40 to 125, z 189 to 240 (the staging log: block at 40,189, 86 by 52).
  Each pen holds six animals of one kind (three male, three female, a juvenile and a baby where the kind has them), all
  PASS at staging (`D:\Luke\dev\RimMandrake\design\concepts\Pyrelands\version\in_game\visit_1\evidence\walk_save.json`):
  RM_FireHawk, RM_FurnaceBeast, RM_Ullai, RM_Emberscythe, RM_Sytheclaw, RM_Barbslinger, RM_FireWasp, RM_Flamefang,
  RM_Ashwallow, RSW_Anooba, RSW_Iriaz, RSW_Nuna, RSW_Orray, RSW_Zeer, RSW_Dalgo, RSW_Gizka. These are the same 16 kinds
  whose art you approved on 2026-11-24. This reader did not load the save to re-read the pens (a steward run takes no
  bridge); the reading above is the staging run's own.
- **Captures of each station**, looked at by the visit driver and by this reader:
  `D:\Luke\dev\RimMandrake\design\concepts\Pyrelands\version\in_game\visit_1\evidence\walk\` (PNG originals in
  `D:\ClaudeWork\rimmandrake\showings\pyre020_visit1_walk\`).

## What changed since his last look

This arrival records a walk that is done. The owner walked this build on ArchSmall from about 5:20 PM to 6:00 PM PST 2026-11-29 with the brief of arrival 1, and gave his verdict: pass. At 4:56 PM PST the tick moved the mod back to Stage 6 for three checks that the ash-cover fix 235a595465 touches (P_mapgen_log, sc_grass_seen_under_ash, sc_smoke_weather_chokes). No machine ran those three checks on the fixed build. The staging run looked at smoke and at grass under ash on the fixed build, and the owner saw both at his walk. Nobody read the map generation log on the fixed build. The text below is the brief of arrival 1, unchanged.

Your last look was the 0.1.0 walk, which you passed on 2026-11-24. 0.2.0 holds what you picked on your two scope cards of
2026-11-26 (*"Certainly all of these and likely more too"*).

- **Fire catches and runs faster** (bar `fire_catches_and_runs`). Your words, walk of 2026-11-24: *"The fire barely
  catches, to be honest. I had expected faster spread."* A new Mod Setting "Fire pace" (default the new faster pace, low end
  0.1.0's pace): dee99a8141. In game, one spark's head ran 85 cells against 46 at 0.1.0's pace on the same map (two of two
  valid runs). Stations 1 and 6.
- **Roofed grass wilts and dies where you can see it** (bar `roofed_grass_declines_visibly`). Your words, 2026-11-24:
  *"OMG, the grass just suddenly all dies at the same time. Kinda weird. And it doesn't turn into dead grass, just...
  barren nothing."* Each plant now withers on its own clock and leaves dead grass: 9a477f6cfc, 29a624db2c, 22d37a6dd4,
  bfd82bde52 (the wilting grass sags). Station 4 (START, the roof just built) and 4a (AFTER).
- **Choking smoke comes as its own weather** (bar `pyre_smoke_weather_chokes`). Your words, 2026-11-13: *"the choking
  smoke that sometimes come as its own weather..."* A smoke weather in the Pyrelands table, a breathing hediff on pawns in
  the open, and Mod Settings for on/off and frequency: f22ea373e2. Station 8, in the smoke companion save.
- **Each mechanic has its own plain switch, with no biome in it** (bar `mechanics_switch_plain_no_biome`; the rule that a
  mechanic works by its conditions). "Enable outside the Pyrelands biome" and its three sub-settings are gone: 474c9d6807.
  Vanilla ash is now refused only on Pyrelands ground: cffdcdf2a8.
- **The crestfeather has its own picture** (bar `crestfeather_has_its_own_look`), no longer a tinted thrumbo horn. Your
  words, 2026-11-13: *"That gives a great reason for players to hunt the Firehawk."* 9dd787b326. Hunt a fire-hawk from
  the pen to see one drop.
- **Grass stays seen under deep ash** (bar `grass_still_seen_under_ash`). Your picture of 2026-11-13: *"The grass grows so
  swiftly, you only barely know what bare ash looks like save for right after a fire."* 9df96a1a4f, then the visit found
  the grass still hidden under deep ash (MovingDunes, composed into the same package, stamped a hide depth on it) and fixed
  it in e9c73fc708. Station 7.
- **A fire-hawk error is gone:** a fire-hawk carrying an ember from a source that burned out logged a job error in long
  play. Fixed in the visit: 720a3efbce.

The lines of `look_changed_labels.py show --mod Pyrelands --save PYRELANDS_0.2.0_VISIT1_WALK_SIGNED` (exit 0):

```
save PYRELANDS_0.2.0_VISIT1_WALK_SIGNED against no earlier look (every cell new)
1 burn front: new since your last look
2 creatures: new since your last look
3 scorch-fruit: new since your last look
4 roofed grass START: new since your last look
4a roofed grass AFTER: new since your last look
5 charred ruin: new since your last look
6 one spark: new since your last look
7 grass under ash: new since your last look
```

The output of `look_notes.py Pyrelands` (exit 0):

```
Look notes for Pyrelands: no pass of his is pinned (version/pins.json holds none): nothing to list.
```

## Known, not fixed: you need not report these

- **The venom scene's own wait-out can misread a death** (a check, not the mod):
  RIMMANDRAKE_REPAIR_PYRE_VENOM_SCENE_MISREADS_DEATH_AND_TEND. The venom bar passed on its repaired scene in this visit.
  A single flamefang bite can kill an unarmoured pawn outright; that is vanilla damage, not the venom.
- **16 art and text entries added after your 2026-10-16 art sheet still have no judge's verdict** [measured today: "16
  unjudged"]: RIMMANDRAKE_JUDGE_PYRE_POST_SHEET_ART_CRESTFEATHER_A_HORN. Its crestfeather half is done (above).
- **0.1.0's long live reads are still owed** (foreign kinds on the full list, a 1 s stall, a Titan pool dump, the
  scorch-fruit freezer fill): RIMMANDRAKE_READ_PYRE_LONG_RUN_FOUR_OWED_ZHAKKA_FIRST.
- **Out of this version by your cards of 2026-11-26:** black rain filling the moat and tanks (FlowWorks work,
  RIMMANDRAKE_BUILD_BLACK_RAIN_FILLS_MOATS_TANKS_STAY_DRY); the Deep Desert Tribes, which sleep until faction work starts;
  the Struck Glass rite, burning a field on purpose and caravan warmth (later, PYRELANDS_STRUCK_GLASS_RITE_BUILD_1 for the
  rite).
- **Open raid bars:** none. No scene of the 0.2.0 test table stages a raid (`stages_raid` appears in no row), so the
  Stage 6 exit has no `paused_raids`.
- **Bars moved to the next version:** none. `version/VERSION.json` has no `bars_moved_to_next_version`.

## What I noticed first

- **Smoke, seen in the companion save itself** (2026-11-29, item RIMMANDRAKE_STAGE_PYRELANDS_WALK_ON_ARCHSMALL_PENS_SMOKE_UNREAD).
  The companion was loaded on ArchSmall and run 3 in-game hours (not saved): a brown-grey haze dims the whole view
  (`D:\Luke\dev\RimMandrake\design\concepts\Pyrelands\version\in_game\visit_1\evidence\walk\station_8_smoke.jpg`, now the 3-hour
  picture); the colonist in the open carries choking smoke 0.19 (Breathing 90%, Moving 86%), the one in the roofed room carries
  none [measured]. The open colonist is drafted at the load; vanilla undrafts an idle colonist after a while, and she then
  walks off the station (she had left it by 7 hours).
- **The ash cover was invisible on every loaded save; fixed before your walk.** On the first load of the walk save the
  deep ash at stations 5 and 7 drew black: vanilla's sand grid forgets its running total on a load, and the ash layer hid
  itself on that total. Fixed in 235a595465 (the layer reads its own cells); the walk game runs the fixed build. The walk save
  itself is unchanged.
- **Grass under ash reads clearly** at station 7: a grey-dusted patch of grass, plainly grass, beside the bare-ash
  control. This was the fault the visit found and fixed (e9c73fc708).
- **Roofed grass AFTER** (station 4a) reads as a mat of dark, dead grass, not the "barren nothing" of your 0.1.0 walk.
- **Three planted faults were not run in game** (the visit summary, "Owed cases"): rain that waters under a roof, the
  fresh-burn bonus switch ignored, and the dig switch ignored. Each switch has its offline decider; no in-game scene reads
  the dig switch. If a switch seems to do nothing while you play, that is where to look.
- **The walk save was staged on the build before the fire-hawk fix** (e9c73fc708, not 720a3efbce). The fix changes no
  station (build match: 42 of 42 checks count on the walk build), but a fire-hawk carrying an ember is not staged at any
  station: watch one in the pens or by the burn front.
- Build match today: 42 of 42 count, 0 to run. Three changed files no check declares (`gate_live_proof.py`, retired with
  P_gate, and the two new selftests that are themselves deciders): nothing for you to see.
