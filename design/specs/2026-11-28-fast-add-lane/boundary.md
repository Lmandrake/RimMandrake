# BOUNDARY: the fast add lane, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/fast_add.py`, its worker template `src/RimMandrake/rimflow/roles/fast_add.md`, and the
fast add lines of `src/RimMandrake/Utils/maturation_now.py`. Item: `RIMMANDRAKE_BUILD_FAST_ADD_LANE_ONE_IDEA_NOT_WHOLE_PIPELINE`.
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_fast_add.py`.

## What it is for

The owner, 9:05 AM PST 2026-11-28, at the end of his order for the FlowWorks ladder weight limit: "Fast add mode. Let's
develop this capability for simple tickets like this to not clog the whole pipeline up for a single idea."

A fast add is one small idea of the owner for a mod that is in the Maturation Pipeline. A fast add is the one exception to the Design Version rule by which a new bar joins a locked current version. The lane takes the idea from his
words to a tested change in the mod and one station on his walk. The mod does not move back a stage. The idea does not
pass through the Designer, the blind challenge cycles or the coverage judge. Rule:
`design/RimMandrake/standing_rulings.md` §A fast add takes one small idea of his to the game.

    fast_add.py open <Mod> --owner-said "<his words>" --design-file <F> [--id NAME] [--dry-run]
    fast_add.py status <ID> [--run]          exit 0 done, 1 not done, 2 could not look
    fast_add.py record <ID> [--bar-id B] [--offline-row T]... [--live-row T]... [--station N --station-file P]
                            [--station-mark TEXT] [--fix-sha SHA]
    fast_add.py adopt <ID> <Mod> --idea "..." --bar "..." [the record flags]    a ticket that a hand opened
    fast_add.py stop <ID> --why "<why the idea is not small>"
    fast_add.py list [<Mod>]                 one line per fast add: the idea and its state

`open` writes the lane's record `infrastructure/state/fast_adds/<ID>.json`, lands it, files the ticket with his words
and the outcome check `fast_add.py status <ID>`, writes the worker's brief from `roles/fast_add.md` into
`<agent storage>/rimmandrake/conductor/briefs/`, and launches one detached worker (`detached_helper.py launch`). It prints
the ticket, the brief path and the run. The ticket closes by its outcome check (`list_effect.py`), or by the worker's
close; a note never closes it.

## ACCEPTS (the only inputs this is built for)

- **a-design-file.** A text file with header lines `Name:`, `Idea:`, `Bar:`, `Test:` and an optional `Said-at:`, then a
  blank line, then the Conductor's design paragraph. `--id` names the ticket when `Name:` is absent.
- **a-mod-record.** `design/concepts/<Mod>/version/` with `VERSION.json`, `stage_record.json`, `locked_bars.json`,
  `test_table.json`, `in_game/early_rows.jsonl` and `in_game/unrun.jsonl` as the Maturation Pipeline writes them.
- **the-hold-list.** `mod_owner_hold.load()`: his holds and the control store's `pipe off` rows.
- **the-ledger.** The fresh reader tickets (`fresh_reader.reader_tickets()`), read only by `status`.

## DOES NOT SURVIVE (not promised)

- **a-worker-that-dies.** The detached run's own `finish` and `left_open_continue.py` carry it. `status` reads the parts
  that the dead run left.
- **a-wrong-size-judgment.** The lane cannot see that an idea is not small. The worker sees it in the build and stops
  the fast add (`stop`). No count of lines or files decides it.
- **a-hand-edit-of-the-record.** The record is written by this program only.
- **a-stale-offline-stamp-without-run.** Without `--run`, `status` trusts a `runs_today` stamp only when the stamp is
  green on the row's present build (`judge_certificate.test_build`); a stamp on an older build reads not done.

## PROMISES (each one is owed a test of the same name)

- **open-files-one-ticket-with-his-words.** `open` on a mod in the pipeline files exactly one ticket. The filing
  carries his words in `--owner-said`, the bar, the pass or fail test, and the outcome check `fast_add.py status <ID>`.
- **open-writes-one-brief-with-words-design-and-bar.** The same `open` writes one brief. The brief holds his words, the
  design paragraph, the bar sentence, the test, the mod and its version, and no unfilled slot.
- **open-asks-the-launcher-for-one-worker.** The same `open` asks its selected launcher once, for that ticket and
  that brief, after the ticket is filed: `detached_helper.py launch` for the detached route or `whole_jobs.send` for
  a bound Codex/Gemini route.
- **open-refuses-a-held-mod-and-names-the-lift.** A mod that his hold or a `pipe off` row holds is refused. The refusal
  quotes the hold and names how it is lifted. Nothing is filed, written or launched.
- **open-refuses-a-passed-version-and-writes-the-next-version-line.** A mod whose current version is passed is refused.
  The refusal says that the idea goes on the next version, and `open` writes the idea with his words as one section of
  `version/next_version/README.md`. Nothing is filed or launched.
- **open-refuses-a-bar-with-a-number.** A bar sentence that holds a digit, or that `bar_rule.detect` reads as a tuning
  number, an asset count or declared data, is refused. The refusal says to write what the player sees and to put the
  number in the design as a Mod Setting default.
- **open-refuses-a-mod-not-in-the-pipeline.** A mod with no stage record, or one whose version is not locked (Intake,
  the Designer), is refused. The refusal names where the idea goes instead.
- **a-design-file-fault-of-form-is-repaired-or-handed-back.** A missing `Idea:` is repaired from the bar, and a missing
  `Said-at:` from the clock, with a note. A missing name, bar, test or design paragraph is handed back in the same call
  with the form that passes. Neither is a stop of substance.
- **a-dry-run-writes-and-launches-nothing.** `open --dry-run` prints the ticket, the brief text and the launch line. It
  files, writes, publishes and launches nothing.
- **a-second-fast-add-on-the-same-mod-is-accepted.** A second `open` on the same mod, while the first fast add is open,
  is accepted. The second brief names the first fast add among the other runs on the mod.
- **status-is-not-done-while-a-part-is-missing.** `status` exits 1 and names each missing part, while one of the five
  parts is missing: the offline rows pass; the live row is recorded or is UNRUN with its command; the bar is on the
  locked version; the station is on the walk map; the fresh reader has a sealed verdict or a legacy ticket.
- **status-is-done-when-all-five-parts-hold.** `status` exits 0 when all five parts hold.
- **status-of-an-unknown-fast-add-could-not-look.** `status` of an ID with no record, or with a mod record it cannot
  read, or an offline row that `--run` could not start or that passed its hang guard, exits 2 and names the cause. It
  never reads done or not done.
- **adopt-takes-a-live-ticket-without-a-launch.** `adopt` writes the lane's record for a ticket that is already on the
  ledger. It files nothing and launches nothing.
- **stop-records-why-and-sends-the-idea-on.** `stop` marks the fast add stopped with the reason, writes the reason as a
  note on the ticket, and writes the idea as one section of the mod's `version/next_version/README.md`, where the
  Designer takes it by the ordinary route.
- **the-page-shows-each-open-fast-add-in-one-line.** The Maturation Pipeline page shows, under each mod, one line for
  each fast add of the mod's current version: the idea in plain words and its state (building, tested offline, tested
  in game, at your walk as station N, or stopped). The line holds no token or spend figure.
- **the-brief-holds-every-rule-section-of-the-pilot.** The brief that `open` writes has a section for each rule section
  of the pilot brief (`ladder_weight_limit_20261128.md`): his words, the design, the job, the acceptance test, another
  run on the mod, the rules that bind, and how the run ends. It also has the section on an idea that is not small.
- **the-template-holds-no-spend-figure.** The template and every brief it makes hold no spend, cap or remainder figure.

- **open-carries-routed-effort-to-whole-worker.** A bound Codex or Gemini route sends the filed fast add once
  through the whole-job sender, preserving explicit routed effort locally or in the coordinator packet. An omitted
  effort keeps downstream defaults. `selftest_fast_add.py::t_open_carries_routed_effort_to_whole_worker` exercises
  the actual sender with only its transport stubbed, and reaches no detached launcher.

## LIMITS

- `status --run` runs each offline row's command under `judge_certificate.RUN_TIMEOUT_S`, the one hang guard of a
  deciding offline test (its danger and longest run are written beside it there).
- `LAUNCH_TIMEOUT_S` (`time_budget.LAUNCH_S`, class launch) guards one `cli.py file`, ledger note or
  `detached_helper.py launch`; `PUBLISH_TIMEOUT_S` (`time_budget.PUBLISH_S`, class publish) guards one `./publish`;
  `time_budget.CALL_S` (class call) guards the one `agent_storage.py` call. Each is a hang guard, never a speed bar.
- The worker's spend cap is `ticket_lane.opus_cap_usd` in the control store (`control_settings.setting("ticket_lane.opus_cap_usd")`);
  its declaration and danger live in `src/RimMandrake/rimflow/control_settings.py`. The brief states no spend.

## Offline simulation: yes, and why

Yes. The lane is a state machine over files (the mod record, the hold list, the lane's record) and three outside calls
(the ledger filing, `./publish`, the launcher). The selftest runs the real `fast_add.py` against a fake mod record in a
temporary root, a fake hold list and fake runners for the three outside calls. Nothing copies the logic. The live part
is the first real use: the ladder ticket, adopted in this item's pilot check, and the next idea of his that goes through
`open`.
