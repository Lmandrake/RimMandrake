# The quiet scan of the saved test maps (2026-12-14)

The user predicted that a scan of the saved test maps would find a large number of violations. This page holds that
measurement: what the scan found in each test map that the mods under development saved today, by mod and by class.

The prediction is right. The scan found 976 interferers in 51 of 129 saves [measured, 4:23 PM PST]. 875 of them
come from three places: the second staging round of ExplosiveKnockback (580), Ignition's range saves (170) and
LeaningScrub's range save (125).

An interferer count is a count of findings, not of pawns: a pawn can be in two classes (hostile and downed, or wild
and downed). 36 findings count a pawn a second time, so the 976 findings are about 940 distinct pawns and lords.

## What was scanned, and how

- **The saves:** every `SITTING_*` and `RM_Range_*` save in the saves folders of Steve1, Steve2 and Steve3 (on
  SteveDesktop), and the 25 `GSS_SITTING_*` keeper saves of the GimmeSomeSlack sitting on ArchBig (the START and
  proof-block keepers; read from local copies with the same sha256). The scan does not include `_AFTER` keepers,
  ArchSmall, or the ArchBig saves of other runs.
- **When:** the scan began at 4:21 PM PST. Three staging runs still held Steve1, Steve2 and Steve3 and were still
  writing saves (the ExplosiveKnockback run, the FlowWorks and Pyrelands run, and the DirectSun and LeaningScrub run).
  So the numbers below are a snapshot, not the final set.
- **The instrument:** `src/RimMandrake/Utils/save_scan.py`. The scan reads the `.rws` XML offline, with no game. The scan
  reads factions and their relation to the player, pawns (faction, downed, mental state, prisoner, current job),
  needs, weather, game conditions, lords, the storyteller and the incident queue. The scan knows 978 races (predator, animal
  or humanlike) from the def XML of the game install and of our `src`.
- **One save:** `python3 src/RimMandrake/Utils/range_saves.py scan <Mod> [--save <S>] [--file <copy>] [--record]`.
  `--record` writes the result into the mod's manifest. When a save that matches its manifest hash holds an
  interferer, `--record` also marks the save pending, with the reason `interferer`, so that its next rehearsal
  rebuilds it.
- **Every finding** names the place: the map, the cell, the part of the map, and the bay when the cell is inside one.
  Every finding also names the mitigation that our skills give (below).

## Interferers and held classes

An **interferer** acts by itself and spoils a test that runs on the map. The rule
(`design/RimMandrake/standing_rulings.md` §A saved test map stands until a reason changes it) names an interferer as
one of the four reasons to rebuild a save.

A **held** class is a risk only while the clock runs without the quiet profile (`jawa/calm_profile`). A range visit
arms the quiet profile on every load. A sitting that runs the clock without it lets these classes act. So the scan
counts them, and does not call them violations.

| class | kind | the mitigation our skills name |
|---|---|---|
| hostile | interferer | kill the hostiles (skills/rimworld-live-review §1: `jawa/damage` Bomb on each hostile id, swept to 0) |
| raid | interferer | kill the hostiles; the raid lord leaves with its pawns |
| manhunter | interferer | `jawa/destroy_bulk filter=nonColonists` (skills/live-debugging-proof-harness, sites-and-timing) |
| predator | interferer | `jawa/destroy_bulk filter=factionlessAnimals` (skills/rimworld-live-review traps §1; no death, no fire) |
| wild_animal | interferer | `jawa/destroy_bulk filter=factionlessAnimals` |
| fire | interferer | `jawa/map_fire`, or the bay clear (`stage_map._clear_band`) before the save |
| downed | interferer | `jawa/pawn_health action=healAll` (the range heals a new cast) |
| condition | interferer | end the condition before the save (a standing lightning storm drops the tile) |
| needs | held | the needs hold of the quiet profile (`holdNeeds`), armed on every load |
| mood | held | the random-mental-state switch and the mental gate of the quiet profile |
| weather | held | forced Clear weather of the quiet profile |
| incident_pending | held | the quiet profile holds the incident queue aside |
| storyteller | held | the storyteller switch of the quiet profile |
| pinned_cast | held | none needed: the pen pin of the range (`jawa/pen_pin`) holds a staged pawn in a long Wait |

The scan applies no mitigation. No mitigation was applied to any save today.

## The counts, by mod and by class

`(sitting)` is a save that a staging run wrote for the user's sitting. `(range)` is a save of the quiet range
(`range_live.py`).

| mod | saves | not read | saves with interferers | interferers | hostile | raid | manhunter | predator | wild animal | fire | downed | condition | needs (held) | weather (held) | storyteller (held) | pinned cast (held) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DirectSun (range) | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 54 | 0 | 6 | 0 |
| DirectSun (sitting) | 1 | 0 | 1 | 7 | 0 | 0 | 0 | 0 | 7 | 0 | 0 | 0 | 9 | 0 | 1 | 0 |
| ExplosiveKnockback (sitting) | 44 | 0 | 35 | 580 | 106 | 35 | 0 | 176 | 214 | 33 | 16 | 0 | 610 | 0 | 44 | 0 |
| FlowWorks (sitting) | 42 | 0 | 3 | 12 | 8 | 0 | 0 | 0 | 2 | 0 | 2 | 0 | 408 | 2 | 42 | 0 |
| GimmeSomeSlack (sitting) | 25 | 0 | 4 | 82 | 3 | 1 | 0 | 2 | 57 | 0 | 19 | 0 | 236 | 0 | 25 | 0 |
| Ignition (range) | 7 | 0 | 7 | 170 | 15 | 7 | 0 | 17 | 131 | 0 | 0 | 0 | 554 | 0 | 7 | 198 |
| LeaningScrub (range) | 2 | 0 | 1 | 125 | 15 | 4 | 0 | 2 | 104 | 0 | 0 | 0 | 1004 | 0 | 2 | 500 |
| WreckedMachines (range) | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 66 | 0 | 2 | 16 |
| **all** | **129** | **0** | **51** | **976** | 147 | 47 | 0 | 197 | 515 | 33 | 37 | 0 | 2941 | 2 | 129 | 714 |

The classes mood and incident_pending read 0 on every save and are not shown. Pyrelands and LeaningScrub had no
sitting save yet when the scan ran. WreckedMachines is not under development, but its range saves were in the same
folders.

## What the counts show

- **ExplosiveKnockback, second staging round: 580 interferers in 35 saves, on every save written from 4:02 PM on.**
  The nine saves of its first round (3:34 PM to 3:53 PM) hold no interferer. Every save of the second round holds a
  dormant mechanoid cluster: a lord of the hostile Mechanoid faction on `LordJob_SleepThenAssaultColony`, with
  `RM_CathedralRoach`, `RM_LivingBolt` and `Mech_Cyclops`. The cluster wakes and attacks the colony. The saves also
  hold wild predators (`RM_Protosolpuga`, `RSW_Urusai`, `RSW_Strill`) and wild animals (`RSW_Zeer`, `RSW_Jamel`).
  Some saves also hold fires and downed pawns. Example: `SITTING_ExplosiveKnockback_1_pawn_flight_and_obstacles__door_water.rws` on Steve1, cluster at cells
  161,187 to 162,181 (north part of map 0).
- **Ignition's range saves: 170 interferers in 7 saves** (the plain save, probe copies and empty copies). Four saves
  on Steve1 (`RM_Range_Ignition`, `_ALIAS_PROBE`, `_DIAGNOSTIC`, `_EMPTY`) hold a fleshbeast assault lord of the
  hostile Entities faction (`LordJob_FleshbeastAssault`), 21 interferers each. The three `_SITE_PROOF` saves (two on
  Steve1, one on Steve2) hold a dormant mechanoid cluster (`LordJob_SleepThenAssaultColony`); the Steve2 copy holds
  44 interferers. All seven also hold predators and wild animals.
- **LeaningScrub's range save: 125 interferers in 1 save**: 4 raid lords; 15 hostiles (10 `RM_LivingBolt`, other
  mechanoids and 2 fleshbeasts); 2 wild predators (`RM_Shokka`, `RM_Fuzzviper`); and 104 wild animals, of which 49
  are `RM_Thornhold` and 42 are muffalo. Its empty copy is clean. The 500 pinned-cast pawns are the staged roster in
  its pens and are not interferers.
- **GimmeSomeSlack: 82 interferers in 4 of 25 saves.** The FlowWorks joint yard START save
  (`GSS_SITTING_5_flowworks_joint_yard_cord_entry_pump`) holds a fleshbeast assault lord, 3 hostile fleshbeasts, 2
  wild predators and 37 wild animals. The other three are proof-block keepers that hold only muffalo:
  `GSS_SITTING_1_workshop_floor_and_looks_proof_all_scenes` holds 18 wild muffalo, 17 of them downed, and each of the
  two `proof_all_aerial` keepers holds one wild muffalo that is downed. A proof-block keeper is the save at the end of
  one block of the mod's `proof_all.py` run, and these blocks shock and zap animals. So we guess that these muffalo
  are the block's own test animals, left unpinned [guess ~70%]. A save does not mark a test animal that is not
  pinned, so the scan counts them.
- **FlowWorks: 12 interferers in 3 of 42 saves**: 8 hostile humans (2 of them also downed, so counted twice) and 2
  wild animals (a muffalo and a hare). 6 of the hostile humans are in a pit scene and a prison scene
  (`sc_covered_pit`, `sc_hole_prison`); we guess that they are those scenes' own cast [guess ~65%]. The other 2 are in
  `SITTING_FlowWorks_2_one_water_surface_LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE`, which is neither.
- **DirectSun: its 6 range saves are clean.** The one sitting save holds 7 wild animals (guinea pigs and an armadillo,
  none pinned).
- **The held classes are on every save.** The storyteller is Cassandra on Rough on all 129 saves, and every colonist
  has a need that crosses its line within one day (60,000 ticks). These classes are quiet only while the quiet profile
  is armed. A sitting that runs the clock without the profile lets them act.

## Is the number large?

Yes. 51 of 129 saves (40%) hold at least one interferer, and the interferers number 976. The spread is uneven: three
sources hold 875 of the 976 (90%): ExplosiveKnockback's second round (580), Ignition's range map (170) and
LeaningScrub's range map (125). The other 101 interferers are in 8 of the other 86 saves. We guess that a part of
these 101 are the scenes' own test pawns that were not pinned (the muffalo of GimmeSomeSlack's proof blocks, the
humans of the FlowWorks pit and prison scenes) [guess ~65%].

## What is recorded

- The adopted saves have their scan in their manifest (`last_scan`):
  - DirectSun: `design/concepts/DirectSun/version/range_saves.json`, 1 range save, 0 interferers.
  - GimmeSomeSlack: `design/concepts/GimmeSomeSlack/version/range_saves.json`, 25 saves. The 4 saves with
    interferers are marked pending with the reason `interferer`; the next staging rebuilds them.
  - ExplosiveKnockback: `design/concepts/ExplosiveKnockback/version/range_saves.json`, 44 sitting saves adopted at
    5:11 PM PST with `range_saves.py adopt-sitting`. The 9 first-round saves are clean and stand. The 35
    second-round saves are marked pending with the reason `interferer` (the dormant mechanoid cluster).
- The sitting saves of FlowWorks, Pyrelands, DirectSun, LeaningScrub and Ignition are adopted with
  `python3 src/RimMandrake/Utils/range_saves.py adopt-sitting <Mod> --game <Game> --why "<the staging run>"` when
  the staging run that writes them has finished. At 5:10 PM PST those runs were still writing saves. Until then those mods have no manifest entry, and `range_saves.py saves` lists them as NONE.
- Ignition's and LeaningScrub's range saves are not adopted, because no record shows that they passed a null run
  [measured 4:35 PM PST]: Ignition's rehearsal record on Archmagi
  (`D:\ClaudeWork\rimmandrake\scratch\scene_ranges\Ignition\rehearsal.json`, written 12-12 11:02 PM) reads UNRUN,
  and LeaningScrub's rehearsal record on SteveDesktop (`/mnt/d/RimTest/data/scratch/scene_ranges/LeaningScrub/rehearsal.json`,
  written 12-14 8:39 AM) reads INCOMPLETE and keeps no null. The repair is a new rehearsal on a free
  game: `python3 src/RimMandrake/Utils/range_live.py rehearse <Mod> --game <free game>`.

## Limits of this scan

- The scan reads the saved file, not a running game. A hostile that arrives after the load is not in the file.
- A wild animal inside a walled bay may be a staged cast pawn that the stager did not pin. Outside the walled bays, the
  scan appends "(outside the walled bays)" to the finding.
- The race index comes from def XML. A race that a C# class or a patch makes a predator is read from its XML only.
- The counts are a snapshot taken while three staging runs were still writing saves.
