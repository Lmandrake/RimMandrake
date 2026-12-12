# Graffiti 0.1.0 in-game acceptance, visit 2

Unit: rm-detached-bench-rimmandrake-fix-graffiti-insult-shows-no-1796593858 (item RIMMANDRAKE_FIX_GRAFFITI_INSULT_SHOWS_NO_OFFENSE_AT_HIS_WALK, with RIMMANDRAKE_REPAIR_ARTBOARD_CAPTURE_DRAWS_ONE_GRAFFITI_ROW). Game: ArchBig. Tier: graffiti_solo. 2026-12-06, 1:55 PM to 4:40 PM PST.

## Before the pass: his walk fault, and the capture fault

- His walk (save GRAFFITI_0.1.0_WALK_REBUILT_20261206_104002): "I Drafted a colonist next to a mark that should offend him, and I did not see any offense. I released him, and still did not see any offense. That's a fix. Drafted pawns should still be affected by insults. I saw no social reaction nor Hediff."
- Cause, measured on his save: every colonist but one had read the social-wall mockery 3,400 to 9,300 ticks before the save; the hurt landed then (GrfWkSubj: mood -8.8, opinion -33, the log line "went white"). A drafted pawn is read like any other, but only the first reading showed anything: a look within the day of a reading returned at once, and a reading a day later said nothing.
- Fix 5e0e9da733: a colonist who sees again a mark that hurts them (Humiliated, FriendDefends, Offended, Jealous, RivalTag) shows the sting, drafted or not: a line over them, at most one an in-game hour, and one Social-log line a day per reader and mark. Mood and opinion keep their own rules. Offline: fuzz family `sting` (row T_STING_OFFLINE), red on the planted parent rule (red_seen.json). Live: sc_mockery's new clause `hurt_shows_again_drafted_and_released` PASS on the fix, FAIL on the planted build on that clause alone; on his save, the drafted GrfWkSubj and the released GrfWkLove each stung with a log line, and on the planted build neither. Fresh reader: two test gaps, repaired by the reader at 2f288f5823 (the clause now also reads the text mote over each pawn).
- Capture fault: jawa/artboard_capture drew one of the gallery's five wall rows (each row alone, frames 4 and 60, after a regenerate, after a camera jump: byte-identical); the game's screen capture drew all. Cause not found in one pass. Judge looks now use the screen capture at a measured 64 px per cell (judge_beside `capture_with: screen` 5b03f300dd, `ppc` 6e72504015).

## The pass

One pass of 28 chains, each on its own fresh quicktest map (14:38 to 15:27 PST), on the build of 2f288f5823: 26 PASS, 2 APPARATUS FAULT. Digests in `pass/`.

- sc_temperament: the cast clean freak drew a backstory that rules Cleaning out, so the break's own gate was rightly closed. Repaired (cb829b558a): GrfNeat is cast again until it can clean. FAIL reading: the spoiled run; PASS: the rerun, every component.
- sc_art_skill: first the site refused itself (rooms' Beauty differed before any mark); then a free colonist joy-painted inside control room B (Beauty -0.97 vs -0.89, FAIL reading). Repaired (cb829b558a): the control holds every free painter. Rerun PASS, every component.
- Midway ArchBig stopped rendering (screenshots timed out, ticks ran; a display-reconnect notice on the desktop); restarted, and the two reruns ran on the fresh game.
- sc_fight_giver PASS in play: the free subject confronted the painter over the mark (the scene repair of RIMMANDRAKE_TRACE_GRAFFITI_DUE_CONFRONT_NEVER_STARTED_IN_PLAY).

## The looks

- sc_gallery FAIL (MOD, art): staged by `src/RimMandrake/Graffiti/stage_gallery_look.py` (every def, one copy per texture, dirt beside each, five pages at 64 px). Sealed LOOK-Graffiti-live_game-1-b725f7: PASS punk_register, no_english, not_dirt, inv_mark_art_set; REFUSE reads_at_play_zoom: warn_2, paste_flyer_0, paste_flyer_1 and guilty_0 lose their subject at 64 px; the three sigils were staged with no maker ideoligion. Filed RIMMANDRAKE_REDRAW_GRAFFITI_FOUR_MARKS_LOST_AT_PLAY_ZOOM. The earlier look on the walk save (38 px, one copy per def) was refused for missing evidence.
- sc_spree_variety PASS: sealed LOOK-Graffiti-live_game-1-338100 (marks_various, inv_mark_art_set). Its first look was refused only because the artboard drew the recolour row bare.

## Not seen by any check

- On the walk save's gallery, at about 38 px per cell, a crimson smear sat under each lower-row mark; on the staged gallery at 64 px no smear shows. Traced 2026-12-11 (RIMMANDRAKE_TRACE_GRAFFITI_CRIMSON_SMEAR_UNDER_PAINTED_MARKS): each smear is the painter's own tag (Filth_Mark.PrintSignature) at the foot of a signed mark, in that painter's one ink; one colonist painted the whole gallery and the ink is crimson; the staged marks have no maker, so no tag. By design; the cause is in `strange.jsonl`.

## Exit
```
ingame_rows: {sc_spree_wall: pass, sc_spree_variety: pass, sc_wall_closeup: pass, sc_gallery: fail, sc_beauty_pair: pass, sc_art_skill: pass, sc_own_fun: pass, sc_mockery: pass, sc_tribute_memorial: pass, sc_answer_wall: pass, sc_scrub_protection: pass, sc_sigil: pass, sc_player_orders: pass, sc_hostile_thought: pass, sc_raid_retaken: pass, sc_going_over: pass, sc_visitors: pass, sc_temperament: pass, sc_settings: pass, sc_wall_loss: pass, sc_weathered_raid_mark: pass, H1_IDEO_RELOAD: pass, sc_fight_giver: pass, sc_reread_clock: pass, sc_mood_returns_to_zero: pass, sc_exit_tag_held_pawn: pass, sc_pressure_points_read: pass, sc_visit_orders: pass, sc_marks_survive_reload: pass, sc_breach_pick_read: pass}
strange_open: 0
savegame: /mnt/c/Users/Mandrake/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon Studios/Saves/GRAFFITI_0.1.0_WALK_REBUILT_20261206_104002.rws
exit_met: false
```

Written by the Conductor on 2026-12-06 5:45 PM PST from `rows.jsonl` (the last row of each of the 30 checks): the
visit's run ended without this block. 29 checks PASS. sc_gallery FAIL: the sealed look refused reads_at_play_zoom for
four marks (warn_2, paste_flyer_0, paste_flyer_1, guilty_0); their redraw is
RIMMANDRAKE_REDRAW_GRAFFITI_FOUR_MARKS_LOST_AT_PLAY_ZOOM. The owner passed reads_at_play_zoom at the Gallery by his own
look at about 1:00 PM PST the same day, before this look; whether his pass stands over the look's refusal of the four
marks is his call. The crimson smear under "Not seen by any check" is traced and explained in `strange.jsonl`.
