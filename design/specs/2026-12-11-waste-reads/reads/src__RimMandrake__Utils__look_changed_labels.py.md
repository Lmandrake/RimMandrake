# Whole waste read: look_changed_labels.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 129.
Read all 223 lines (10,475 bytes) at origin/main `1d59b019ff914ff87b86c2c62b2f2ad3f4870ca8` on 2026-12-16 by detached waste worker w3
(Work Desktop, macOS). Source SHA256: `671f60b9f4605a0f3d16cf655447a49028e1bfbd4d7d8dc9ffde51339e9d6d1c`.

## Before the read

The file exists. The newest clean record is the 2026-11-26 `OUTSIDE_REVIEWER` record at sha `05a3be9812`
(cleanCount 2), before the 2026-12-11 rule date; no reads/ report existed, so this read was owed.
The newest source commit is `05a3be9812` (2026-11-26).

## Callers

- The queue's timer chain (`rm-clone-return.timer` → `detached_helper.py` → `brief_commands.py` → `maturation.py`)
  reaches this file only through a prose string: `maturation.py` names the module in the Stage 6 brief text
  (around line 9242) and does not import it. No timer runs this module. [measured: grep of maturation.py,
  brief_commands.py, detached_helper.py]
- Callers that do run it: the walk-save builders (`src/RimMandrake/{Pyrelands,Graffiti,WreckedMachines,ExplosiveKnockback}/walk_build.py`,
  `CreatureBehaviors/walk_build_direct_sun.py`, `FlowWorks/northstar/walk_map.py`, the per-visit `design/concepts/*/…/walk_save.py`),
  once per walk-save build; `look_notes.py` (`looks()`) once per notes reading; the `show` command once per walk brief
  (`roles/walk_brief.md`). Each runs once per build or brief, never in a loop.

## Measured findings (none significant: no timer, landing, launch or loop path)

- **Shared inputs hashed once per cell, wasteful, listed (polish).** `hashed` reads every input of every cell anew.
  The Pyrelands walk_build's real 8 stations made 70 file opens for 27 distinct files (`walk_build.py` itself 16 times,
  `Ignition/Source/Game/Fire.cs` 6 times). `label_cells` took 15.0 ms in total (a second `hashed` with the cache warm: 2.6 ms).
  It costs milliseconds once per walk-save build, so it is not worth the touch.
- **`show` reads every cells file twice, wasteful, listed (polish).** `show` calls `looks()`, and then `last_look` calls it again,
  re-reading the stage records too. Real mods: Pyrelands 13 opens / 8 distinct, 3.9 ms; FlowWorks 14 / 8, 4.4 ms; ExplosiveKnockback
  15 / 9, 4.7 ms; UtilityCreatures 6 / 6, 1.9 ms. Each costs under 5 ms per walk brief.
- **Look history read whole per call, growth, listed.** `looks()` reads every `look_cells/*.json` of the mod. The repo-wide total
  today is 29 files, 164 KiB (largest mod: 6 files). This history grows by one file per walk save and is required history (the last
  look must be findable), so no age limit is proposed.

No dead code, second decider or retired requirement was found. `selftest()` delegates to `selftest_look_changed_labels.py`,
which is live. The `previous/*/stage_record.json` and `stage_record_<v>.json` globs both have their own test
(`t_a_kept_stage_record_is_read`).

## Tests

`python3 src/RimMandrake/Utils/look_changed_labels.py --selftest`: PASS 6/6, 0.15 s wall. No code changed, so the before and after results are the same run.

## NOT READ

The cost of running a walk build end to end in a live game was not measured, because no game was used. The cost of the callers' own work was not read.
