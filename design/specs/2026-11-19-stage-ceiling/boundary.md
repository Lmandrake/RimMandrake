# BOUNDARY: the stage ceiling's spend count, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation_dispatch.py`, `view_tokens`, `arrivals`, `_off_ceiling`, `stage_spent` and `offline_tokens`
(what the tick compares with `stage_ceiling_tokens` before a launch), plus `src/RimMandrake/rimflow/report_cards.py`
(`split_spend_by_cards`, `book_launch_spend`, `sum_card_spend`, `check_card_ceilings`) for runs that cross report cards.
Item: `RIMMANDRAKE_TRACE_SLACK_STAGE_SIX_SPEND_BEFORE_FIRST_VISIT`; card-level spend booking added by
`RIMMANDRAKE_BOOK_SPEND_ON_CARD_EVERY_LAUNCH_HAS_ONE` (`design/specs/2026-12-01-stages-are-report-cards/boundary.md`).
Written 2026-11-19. Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_stage_ceiling_arrival.py`,
whose fixture is GimmeSomeSlack's real Stage 6 box of that day (13 runs, nine started before the mod arrived at Stage 6,
so the ceiling stopped it falsely). The count keeps no state between calls, so the page has no LIFE CYCLES.

Under report cards (`report_cards.py`), a run crossing cards splits its tokens at its card marks (checked against its
recorded acts); every launch (look, judge fix, neutral fixer repair, preparation, reload) books spend on its named card;
a segment's tokens before its first mark count on the previous segment's last card (or the first open card, with zero
orphan tokens); a look voided for our fault counts its tokens on its card and stops at two in a row with a NEEDS
CONDUCTOR line; and a passed card ceiling reaches the live run as a stop order and one NEEDS CONDUCTOR line naming that
card.

## ACCEPTS (the only inputs the count is built for)

- **the-status-page-boxes.** The runs `maturation_now.py` placed in the stage's box, each with its unit, start time
  (`runs_seen`) and its weighted_v2 tokens (else its measured list dollars converted once by
  `role_launch.list_usd_to_weighted`, else its cap; a run that never started is a measured 0), as `gather` reads
  them. A Claude run that started and ended with no measured tokens or dollars still counts its cap: the count reads
  its reservation, as for a live run, and the stop names it UNMEASURED. Figures moved to weighted tokens
  2026-11-26 at 250,000 per list dollar (`RIMMANDRAKE_KEEP_STAGE_CEILING_IN_TOKENS_NOT_LIST_DOLLARS`).
- **the-stage-record.** The mod's `version/stage_record.json`: its `moves` (from, to, at) and its `since`.

## DOES NOT SURVIVE (not promised)

- **a-run-placed-in-the-wrong-box.** A run the status page puts in a stage it did not work on, but that started after
  the arrival, is still counted; placement is `maturation_now.py`'s.
- **a-move-with-an-unreadable-time.** It is skipped; the arrival falls back to an older move or the record's since.

## PROMISES (each one is owed a test of the same name)

- **counts-only-since-arrival.** A run that started before the mod's latest arrival at the stage is not counted
  toward that stage's ceiling (in-game, blind challenge and the offline build alike): it was spent on an earlier pass.
- **a-move-within-the-stage-is-not-an-arrival.** A cycle or visit opened inside the stage (a move whose from and to are
  the same stage) does not reset the count; only a move in from another stage does. A record with no such move reads
  its `since` for its current stage.
- **unknown-arrival-counts-every-run.** With no arrival read, every run in the box counts, as before this page.
- **void-runs-spend-nothing.** A void run (hand void, `void_system`, killed before it wrote a result) is shown apart as
  void spend and never counted (his card, 2026-11-18 11:06 AM PST, "Does not count").
- **this-steps-launches-count.** A launch this tick made that the status page has not placed yet counts at its
  weighted tokens, else its cap.
- **a-launch-before-arrival-counts-nothing.** A launch in the step's own book (a card look, which `runs_seen` does
  not hold) is dated by its book entry's `at`, so one from before the mod's latest arrival at the stage is off the
  ceiling like any earlier run. On 2026-12-07T00:06Z Ignition's blind challenge read 100,000,000 of 100,000,000 with an
  empty box: its two card-look entries at their 50,000,000 caps, one of them visit 0.1.0's look of 2026-12-04, before
  the arrival of 2026-12-06 (release `rel-397d3e009a0e`; `RIMMANDRAKE_FIX_STAGE_SPEND_CHARGES_GEMINI_JOB_ITS_WHOLE_CAP`).
- **another-providers-run-counts-no-claude-tokens.** A Gemini or Codex job (its entry's `provider` or `whole_job`
  mark, or a `rm-gemini-job-`, `rm-codex-job-`, `rm-codex-lane-` or `whole-job:` unit) counts 0 weighted Claude tokens,
  never its cap: it spends none, and its own provider's spend is its job record's, in that provider's unit. A Claude
  launch with no tokens read still counts its cap.
- **an-unmeasured-run-is-named-in-the-stop.** A ceiling stop whose count holds launch caps with no tokens read says
  how much of it is caps read UNMEASURED and names those units, before the release command, so the Conductor reads a
  reservation apart from a spend.
- **a-card-look-counts-its-measured-spend-not-its-cap.** A card look (`rm-card-look-*`) with a complete per-unit spend
  measurement — its unit spend record (`<look_store>/<unit>.spend.json`, summing every model process `card_launch_runner`
  ran: prepare, lane 1, looks, fixers and neutral readers, in `weighted_v2` tokens), a `judge_loop` record in
  `design/concepts/<Mod>/version/judge_looks/verdicts.jsonl` carrying that unit's `spend_tokens`, or sealed look rows
  in `verdicts.jsonl` of known `spend_tokens` with no unmeasured fixer or neutral-reader process — enters `gather`'s
  `run_tokens`, so `stage_spent` counts that spend instead of its launch cap and `unmeasured_units` does not name it
  (`RIMMANDRAKE_MEASURE_CARD_LOOK_SPEND_PER_UNIT_NOT_CAP`).
- **an-incomplete-card-look-stays-unmeasured.** A card look whose unit spend record is still in progress
  (`complete: false`) or marks an unmeasured process (`unmeasured: true`), or whose `verdicts.jsonl` record ran fixers
  or neutral readers without recording their spend or sealed no looks, is omitted from `run_tokens`, so it keeps its
  launch cap and the `UNMEASURED` word in the ceiling stop.
- **counts-weighted-tokens-not-list-dollars.** A run's spend is its run record's weighted_v2 `tokens`, never the CLI's
  `cost_usd`: a Fable 5.2 run the CLI priced at Opus rates (costBasis "unknown") counts its whole weight. A run with no
  tokens counts its list dollars at the one rate in `role_launch`, and a legacy `read_usd`/`release_usd` release lifts
  the ceiling through the same rate. Its test runs `selftest_stage_ceiling_tokens.py`.
- **a-run-that-never-started-spends-nothing.** A run whose record says it never started (status `refused`: control
  refused it; `launch_failed`: systemd-run started no unit) counts 0, never its launch cap, in the stage's box and in
  `run_tokens`. On 2026-12-04 at 22:35Z the refused Ignition visit 2 driver's 963.85 cap read Ignition's in-game stage
  as spent at 250,000,045 of 250,000,000, when its three runs had spent 9,037,545, and ArchSmall sat free with 17
  checks owed (`RIMMANDRAKE_FIX_STAGE_CEILING_READS_SPENT_AT_NINE_MILLION_REAL`). Its test runs
  `selftest_stage_ceiling_never_started.py`, on Ignition's four real run records of that hour.
- **a-stage-past-the-ceiling-still-stops.** A stage whose counted runs spent past the ceiling, or whose live run with
  no tokens yet holds its cap past it, still stops the next run and names its release. Its test runs
  `selftest_stage_ceiling_never_started.py`.

- **a-box-run-charged-at-its-cap-is-named-in-the-stop.** A run placed in the stage box that has neither weighted
  tokens nor measured legacy cost is named in the ceiling stop as a launch-cap reservation. A measured run,
  including measured zero, and a void reservation are not named as reservations.
  Test: `src/RimMandrake/rimflow/selftest_stage_ceiling_arrival.py::t_a_box_run_charged_at_its_cap_is_named_in_the_stop`.

## LIMITS

- **`stage_ceiling_tokens`** (`src/RimMandrake/rimflow/maturation_dispatch.json`, 250,000,000 weighted tokens for one
  mod at one stage since its arrival). Effect: no new run launches on that mod at that stage, with a Needs Conductor
  line, until the Conductor releases it (`releases.jsonl`). A pilot holder's per-run cap is what is left of the ceiling
  at that stage, never less than the run cap (`holder_cap`).
  - danger: a stage whose runs do not converge launches run after run while nobody watches. Each run stays inside its
    own cap (the per-run spend stop), so no per-run guard sees the sum, and the sum spends an account.
  - evidence: on 2026-11-12, from 12:12 AM to 3:10 AM PST, ExplosiveKnockback's Designer stage ran its coverage judge
    nine times with "not covered" each time, and charged about 90M weighted tokens while the owner slept. His words:
    *"I had assumed it would need to ask me something and then wait for me, not burn 90M tokens overnight by itself."*
    (`conversations/2026-11-12-2150-a0f60432.md`; lesson
    `infrastructure/state/lessons/20261113T002802Z-BENCH-ek-90m-unmeasured-reservations.md`: 7.5M of the charge was
    measured spend.) That loop ran in the Designer stage, which this ceiling does not read. It is the same shape of
    danger at another stage.
  - longest: 253,808,270 weighted tokens, FlowWorks at in-game acceptance, read at its release of 2026-11-29
    (`D:\ClaudeWork\rimmandrake\dispatcher\maturation\releases.jsonl`, `rel-953a3da217d0`). That stage converged:
    the visit's driver found and fixed mod faults.
  - stays: the owner's level, under 10 times the longest need. USD 60 at the build of 2026-11-14. His card of
    2026-11-15 11:33 AM PST raised it to USD 100 ("Raise the limit to $100"; the card named the cost "a weaker guard for
    a mod that really is burning money"). His order of 2026-11-24 raised every ceiling tenfold (*"Please raise the
    token ceilings for EVERYTHING right now"*, commit `1a612cc1ea`), to 250,000,000 weighted tokens. It is not raised to
    10 times the need here (a delegated evidence-for-ask call of 2026-11-29), for two reasons. A raise would also raise
    each pilot holder's per-run cap tenfold, and the per-run spend stop is his. And the cost that the stops caused, a
    spent ceiling with a game free, now reaches the Conductor at once as a RAISE FIRST line
    (`RIMMANDRAKE_RAISE_SPENT_STAGE_CEILING_FREE_GAME_SAT_IDLE`, `a30e772d20`), and the Conductor releases it per mod.
  - cost measured: the file records 15 releases from 2026-11-15 to 2026-11-29. The week study of 2026-11-22 to
    2026-11-29 measured 15 stops by a ceiling or a run count (16.0 h), plus FlowWorks visit 14 held 25.0 h with two
    games free, and no stop ended a runaway (`design/specs/2026-11-29-one-week-of-mods/one_page.md` section 5).
  - the other guards on the same danger stay: the per-run spend stop, `blind_auto_cycles_per_visit` (his limit of
    three cycles), `ingame_auto_runs_per_visit`, `steward_max_per_version`, and the account plan's leave lines.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
