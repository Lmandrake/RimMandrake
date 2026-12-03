# Returned whole-item jobs whose tickets were still open

Item `RIMMANDRAKE_CLOSE_RETURNED_WHOLE_ITEMS_STILL_OPEN_THIRTY_SEVEN`, the Conductor's order of 2026-12-03.

## How the list was made

- `codex_lane.saved_status()` read 116 rows in state `whole_returned` at 1:40 AM PST 2026-12-03 (MEASURED).
- The ledger (`cli.load()`) read 92 of those tickets as done, 2 as dropped and 1 as superseded. That left 21 open (MEASURED).
  The count of 37 at 1:28 AM included 16 tickets that other runs closed before this run started.
- `detached_helper.py status --all` on Archmagi lists only the runs that Archmagi launched. So SteveDesktop was also read
  over ssh (lesson `infrastructure/state/lessons/20261203T104501Z-BENCH-detached-helper-py-status-all-archmagi.md`).

## Pipeline fault found and fixed in this run

`c51ece5136`: SteveDesktop refused five whole sends before pickup (its disk floor), so no unit ever ran. The Codex lane
then recorded each one as `whole_returned`, a final state. The tickets ordered to Codex stayed open, and no program sent
them again. Now a host refusal spends no try and returns the item to the send queue. A whole unit that started and then
died stays `whole_returned`. The test `t_a_whole_send_the_host_refused_is_sent_again` was red on the parent and is
green on the fix. The promise is in `design/specs/2026-11-27-codex-lane/boundary.md`. `fresh_reader.py read --fix
c51ece5136` answered "No paths need a fresh read." (both files read CLEAN).

## The table

| ticket | class | sha or reason |
|---|---|---|
| RIMMANDRAKE_REDRAW_FRONT_BACK_VIEWS_OF_FOUR_FISH_FOR_HIS_PICK | DONE, closed | 5b1b2881fb7. His picks are installed: Vizhik dbc13370c38, Heemin a331ae2cb21, Murrin and Vhakk 5b1b2881fb7 |
| RIMMANDRAKE_HARDEN_WORK_ROUTER_UNTIL_TRUSTED_FIRST_PRIORITY | PART DONE | On main: trust report, regressions, sweep, soak (6da4604ccc). Left: a live Work Desktop pickup and the control-store attempt-switch contract. Provider set from codex to none |
| CREATURE_FACINGS_REDRAW_ONE_PICTURE_ZOO | PART DONE | On main: 12ec08373b6, 12da8c4882e. Left: Hesuun, Oddu, SandStalker front and rear, Oovanam front, Tarnn rear, and the wiring of two creatures on held mods |
| EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN | PART DONE | 43 looks wired in per-mod commits. Left: 92 unwired looks |
| RIMMANDRAKE_SHRINK_GRAFFITI_SCENES_SIX_RAIDS_THREE_WEEKS | NOT DONE | Graffiti is held by the owner. Waits for his lift |
| RIMMANDRAKE_SHRINK_LEANINGSCRUB_WALK_FORTY_HANDS_SIX_SYSTEMS | NOT DONE | LeaningScrub is held by the owner. Waits for his lift |
| RIMMANDRAKE_SCRIPT_CONTAGION_SMALL_SCENES_NOT_TWO_WEEKS | NOT DONE | Contagion is held by the owner. Waits for his lift |
| RIMMANDRAKE_SCRIPT_CAULDRON_SMALL_WALK_SCENES_NOT_FORTY_HANDS | NOT DONE | Cauldron is held by the owner. Waits for his lift |
| RIMMANDRAKE_SCRIPT_FEVERWOOD_SMALL_SCENES_NOT_A_CAMPAIGN | NOT DONE | FeverWood is held by the owner. Waits for his lift |
| RIMMANDRAKE_SCRIPT_SLIME_SMALL_WALK_SCENES_NOT_FORTY_HANDS | NOT DONE | GelatinousSlime is held by the owner. Waits for his lift |
| RIMMANDRAKE_SCRIPT_STILLSAND_SMALL_WALK_SCENES_NOT_THE_LOOP | NOT DONE | Stillsand is held by the owner. Waits for his lift |
| RIMMANDRAKE_STRIP_HELD_BIOMES_LEGACY_SUN_FIELDS_AT_LIFT | NOT DONE | Already parked with block --kind owner (three held biomes). Waits for his lift |
| RIMMANDRAKE_FIX_PUBLISH_CONTROL_STORE_FIRST_READ_RACE | NOT DONE, queued again | Never started (SteveDesktop disk floor). Queued through `work_router.py send --provider codex` |
| RIMMANDRAKE_MOVE_CODEX_ORDERED_TICKETS_LANE_CANNOT_SEND | NOT DONE, queued again | Never started (SteveDesktop disk floor). Queued the same way |
| RIMMANDRAKE_KEEP_SCENE_RUN_IDENTITY_WHEN_LEDGER_NOTE_LANDS | NOT DONE, queued again | Never started (SteveDesktop disk floor). Queued the same way |
| RIMMANDRAKE_READ_FIX_6675620973_WITH_FRESH_EYES | NOT DONE | The read job died at launch (no `agy`). The check named a path that does not exist, so the check could never hold. The check is repaired to `skills/rimworld-modding/scripts/validate_patch.py`. Waits for a fresh reader |
| RIMMANDRAKE_READ_FIX_53C957A3F3_WITH_FRESH_EYES | NOT DONE | The read job died at launch (no `agy`). Waits for a fresh reader |
| RIMMANDRAKE_READ_FIX_D4DDD2ED7E_WITH_FRESH_EYES | closed by another run | Its check held at c59b83a8bb7 (outside reviewer). No act |
| RIMMANDRAKE_READ_FIX_D472F863B3_WITH_FRESH_EYES | closed by another run | Its check held at 2744f0cea54 (outside reviewer). No act |
| RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH | SKIPPED, live run | Run rm-detached-bench-rimmandrake-cut-publish-wait-small-publi-1796277310 held it, and that run closed the ticket |
| RIMMANDRAKE_CARRY_CONTROL_COPY_BY_GIT_TO_WORK_DESKTOP | SKIPPED, live run | Run rm-detached-bench-rimmandrake-carry-control-copy-by-git-to-1796286446 is active on SteveDesktop (systemctl read over ssh) |
