# Ignition smoke "stopping at section edges": a capture artefact of the off-screen texture render

Item RIMMANDRAKE_TRACE_IGNITION_SMOKE_STOPPING_AT_SECTION_EDGES. Probe: `src/RimMandrake/Ignition/proof/scene_smoke_section_seam_probe.py`
at e99785a4e0, run on Steve3 2026-12-14 06:10 PST (run folder on SteveDesktop:
`D:\RimTest\data\scratch\scene_runs\20261214T061002_scene_smoke_section_seam_probe_Steve3_13504`), Ignition DLL sha256
076830c30124c7bc (the repo's DLL), RimWorld 1.7.5028 rev893, tier pyrelands, map fresh:quicktest with the station cleaned.

## What the probe did
A 1-damage Bomb blast of radius 2.9 on a paused tick, the player's camera far away at (64,26), as the visit's sweep did. Blast a at
(14,50) (section lines x = 17 and z = 51); blast b at (32,48) (lines x = 34 and z = 51). On ticks 0, 15, 36 and 300 after each blast,
three readings of the same tick: Ignition's smoke field (smokeHead), the off-screen capture (`s.shot`, `jawa/artboard_capture`
target `texture`, what the visit's judges saw) and the game's own frame (`jawa/artboard_capture` target `frame`).

## Readings
- The smoke field is a round blob on both sides of the lines (blast a, ticks 0 to 36: smokeHead 0.32 at the centre, 0.08 at z = 51,
  0.01 at z = 52; blast b: 0.02 at x = 33, 0.01 at x = 34). The tables of tick 36 are below.
- The game's own frame of each tick draws a round cloud with no straight edge.
- The off-screen texture capture of the same tick cuts the cloud with hard straight edges on the section lines: blast a at x = 17 and
  z = 51, blast b at x = 34 and z = 51. Only the section that holds the blast centre draws the cloud.
- Picture: `ignition_smoke_seam_probe_texture_vs_frame.jpg` (left texture, right frame; red ticks mark the section lines).

## Verdict
A capture artefact: the off-screen texture render (`jawa/artboard_capture` target `texture`) draws Ignition's smoke section by
section and leaves the neighbour sections' smoke out; the game draws it whole. Not an Ignition dirty-marking fault: the item's theory
was also refuted in code (`MarkSmokePaint` dirties the sections at the four corners +-2 cells of every changed cell), and three
other theories were refuted by readings (no roof on the stage save; plume bins of 8 cells registered by radius; no "Could not
regenerate layer" in Steve3's log over the visit run).

## smokeHead at tick 36 (rows z, top first; columns x from the rect's left edge)

```
blast a t 36 tick 97 x from 8
  z56   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z55   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z54   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z53   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z52   .    .    .    .    .  0.01 0.02 0.01   .    .    .    .    .    .    .    . 
  z51   .    .    .    .  0.01 0.08 0.16 0.08 0.01   .    .    .    .    .    .    . 
  z50   .    .    .    .  0.02 0.16 0.32 0.16 0.02   .    .    .    .    .    .    . 
  z49   .    .    .    .  0.01 0.08 0.16 0.08 0.01   .    .    .    .    .    .    . 
  z48   .    .    .    .    .  0.01 0.02 0.01   .    .    .    .    .    .    .    . 
  z47   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z46   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z45   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z44   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
blast b t 36 tick 397 x from 26
  z54   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z53   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z52   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z51   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z50   .    .    .    .    .  0.01 0.02 0.01   .    .    .    .    .    .    .    . 
  z49   .    .    .    .  0.01 0.08 0.16 0.08 0.01   .    .    .    .    .    .    . 
  z48   .    .    .    .  0.02 0.16 0.32 0.16 0.02   .    .    .    .    .    .    . 
  z47   .    .    .    .  0.01 0.08 0.16 0.08 0.01   .    .    .    .    .    .    . 
  z46   .    .    .    .    .  0.01 0.02 0.01   .    .    .    .    .    .    .    . 
  z45   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z44   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z43   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z42   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
```
