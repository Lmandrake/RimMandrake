# BOUNDARY: the "Restricted now" section of MATURATION_NOW, Design Version 0.1.0

Code: `src/RimMandrake/Utils/maturation_restricted.py` (the readers `SOURCES`, `read_all`, the pure builder `section`,
the renderers `md_lines` and `html_block`) and its calls in `src/RimMandrake/Utils/maturation_now.py` (`_gather`,
`build`, `build_detail`). The `since` stamp of a pause: `set_pause` in `src/RimMandrake/rimflow/list_dispatch.py` and `main` in
`src/RimMandrake/rimflow/raid_pause.py`.
Tests: `src/RimMandrake/Utils/selftest_maturation_restricted.py`.
Item: `RIMMANDRAKE_SHOW_DISABLED_NOW_ON_PIPELINE_PAGE_HE_LEARNS_LATE`. Written 2026-11-29.

Why it exists. The owner, about 3:40 PM PST 2026-11-29: *"We clearly need some kind of simple dashboard showing me what
is enabled and disabled for both pipelines. I am forever learning something is disabled that I didn't realize. Please
add a section to maturation now that explicitly says what is currently disabled succinctly so I am aware there is a
restriction in place along with for how long and why."* That day he learned three restrictions late: the code review
pause, the `all` switch and the switch on Pyrelands.

A restriction is anything that, at the moment the page is built, stops or narrows work in the Maturation Pipeline (the
mods) or the Workshop Pipeline (the ticket lane, `list_dispatch.py`). The section is the first section of
MATURATION_NOW, in the `.md` and the `.html`. MATURATION_DETAIL carries the same section, with every line in full.

Offline simulation: yes. Each reader takes its store from a path or a callable in its context, so the selftest plants
one restriction of each kind in temporary stores (a real control store made by `control.py`, real JSON files) and runs
the real readers and the real builder against a fixed clock.

## ACCEPTS

- **the-control-store.** `control.switches(p)` (every live switch: scope, layer, why, said, until, act, extra) and the
  `ts` of each switch's act, through `control.py`. His holds on mods are its `owner` layer rows.
- **the-hold-file.** `mod_owner_hold.load_file()` (`mod_owner_hold.json`): a hold that the store does not hold yet.
- **the-games.** `game_lock.query_all(pipe=False)`: each game's state; `HIS_HOLD` with `owner_hold` is his hold on a game.
  A `pipe off game:<g>` switch comes from the control store, not from here.
- **the-lane-settings.** `list_dispatch.json`, read through `list_dispatch._pause_setting` and `_game_pause_setting`
  (the code review pause and the game work pause, with their `since` when written), its `enabled`, `codex_lane.enabled`,
  `machine_load_per_core`, `load_line` and its `narrowed` list (a setting that a dated act lowered: its path, its value
  now, its usual value, since, until, why).
- **the-machine-load.** `os.getloadavg()` and `os.cpu_count()` of the machine that builds the page.
- **the-host-switch.** `host_work_switch.load()`: each machine switched to pipeline work only.
- **the-account-plan.** The actuator's `notice.json` (written by the account tick; `account_plan.notice_dir()`), read
  through `codex_lane.room` and `account_plan.notice_refusal`, and the plan's `holds` through `account_plan.active`.
- **the-raid-pause.** `raid_pause.switch()` (`raid_pause.json`).
- **the-timers.** `timers_guard`'s `timers_pauses.json` and `timers_held.json`, and one `systemctl --user list-timers
  --all --no-legend` listing (the pending `timer-resume-*` units).
- **the-role-switches.** `dispatcher_schedule.json` `roles`: an enabled role whose `off_file` exists
  (`role_launch.off_switch`; `CONDUCTOR_OFF` is the Conductor's).
- **the-dispatcher-pause.** The Dispatcher's `PAUSE` file, through `dispatcher.paused_now()`.
- **the-stage-switches.** `maturation_dispatch.json` `enabled`, `blind_enabled`, `ingame_enabled`, `steward_enabled`
  and `red_dispatch.json` `enabled`.
- **the-readiness-lists.** `list_dispatch.readiness_texts()` (each advancing mod that he does not hold: the text of its
  newest readiness list in any of its three forms, `pipe_off_end.newest_readiness`),
  `work_bundle.readiness_blocks` (the BLOCKS tickets) and each mod's `version/stage_record.json` `stage` (a mod at
  `passed` rests and gets no readiness line).
- **the-ledger-titles.** The items of the page's ledger read (`lf["_items"]`), for the title of a switched-off ticket;
  none when the ledger could not be read.

## DOES NOT SURVIVE

- **a-restriction-in-a-store-not-listed.** A store that is not in `SOURCES` is not read. Its restriction is not on the
  section. The count in the `Nothing is restricted` line names how many sources were read, so a reader can see the set.
- **a-leave-line-that-does-not-bind.** An account's leave line shows only while it binds (the notice reads drain, at
  its line, or a stop). A line that will bind later is not a line.
- **a-lane-pause-with-no-since.** A lane pause that was switched on before the pause command stamped `since`, and has no
  `since` written by hand, says `since: not recorded`.
- **a-narrowing-not-on-the-list.** A setting that someone lowered without a row in `narrowed` reads as the usual value.
- **another-machines-stores.** SteveDesktop's games, timers and files are not read from Archmagi.

## PROMISES

- **a-planted-restriction-of-each-source-is-one-line.** One restriction planted in each source gives exactly one line
  for it in the section. Tested by `t_a_planted_restriction_of_each_source_is_one_line`.
- **each-line-holds-five-parts-in-order.** Each line holds, in this order: what is restricted in plain words (no item id
  and no act id at its start); `since <Pacific time>, <age>` (or `since: not recorded`); `until <a time, a reset, an
  event or "someone lifts it">`; `why: ` with his words in quotes when the restriction has his words, else the reason
  cut to one sentence; `lift: ` with the one command that lifts it. Tested by `t_each_line_holds_five_parts_in_order`.
- **his-words-are-quoted.** A restriction whose record carries his words shows those words in double quotes after
  `why:`. Tested by `t_his_words_are_quoted`.
- **an-unreadable-source-reads-could-not-look.** A source whose store cannot be read gives one line `could not look:
  <source>: <cause>`, and never a calm "nothing". Tested by `t_an_unreadable_source_reads_could_not_look`.
- **a-failed-reader-reads-failed.** A reader that raises an error that is not an unreadable store gives one line
  `could not look: <source>: failed: <error>`. Tested by `t_a_failed_reader_reads_failed`.
- **nothing-restricted-says-so.** When every source was read and none holds a restriction, the section is one line:
  `Nothing is restricted (N sources read at <time>)`. The section never prints an empty list. Tested by
  `t_nothing_restricted_says_so`.
- **more-than-five-items-of-one-kind-are-one-count-line.** More than five restrictions of one kind on single items are
  one line that counts them and names the kind (`6 tickets switched off`); the full list is under a fold below the
  section on MATURATION_NOW.html and in full on MATURATION_DETAIL. Five or fewer stay one line each. Tested by
  `t_more_than_five_items_of_one_kind_are_one_count_line`.
- **ordered-by-reach.** The lines go: the whole pipeline, then a machine or a game, then a stage or a kind of work, then
  a mod, then one item. Tested by `t_ordered_by_reach`.
- **first-section-on-both-pages.** `Restricted now` is the first section (`##` heading) of MATURATION_NOW.md and the
  first `<h2>` of MATURATION_NOW.html, and both hold the same lines; nothing but the title, the measured line and the
  page links comes before it. The phone overview image shows it first, under its title. Tested by
  `t_first_section_on_both_pages`.
- **token-blind.** No line prints a percent of an account or a spend figure. Tested by `t_token_blind`.
- **reads-only.** Building the section writes no store that it reads. Tested by `t_reads_only`.
- **a-pause-switched-on-stamps-since.** `list_dispatch.py pause game on` writes `since` (the time) in the control store
  when it turns a pause on that was off, keeps `since` when the pause was already on, and drops it when it turns the
  pause off (tested in `selftest_list_dispatch.py` by `t_the_game_pause_command_writes_the_store_and_counts_the_held`);
  `raid_pause.py pause` and `lift` do the same in `raid_pause.json`. Tested by `t_a_pause_switched_on_stamps_since`.
- **every-readiness-list-form-is-read.** A mod whose readiness list is `version/readiness.md` (or
  `version/readiness_*.md`) gets the same line as one whose list is `version/in_game/readiness_*.md`: no line when it
  reads READY, its BLOCKS count when it does not, and the newest list of the forms decides. The no-list line shows only
  when no form exists. Item RIMMANDRAKE_FIX_READINESS_READER_MISSES_IGNITION_LIST_PAGE_SAYS_NONE (the page said Ignition
  had no list). Tested by `t_every_readiness_list_form_is_read`.
