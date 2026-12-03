# Brief: what can we do about the publish checks? One deep analysis, then one skeptical review

This brief goes to two models, each working alone: Codex, then Gemini. Neither reads the other's pages. Where this
brief says `<model>`, write `codex` or `gemini`. Parent item: `RIMMANDRAKE_RETHINK_PUBLISH_CHECKS_TWO_MODELS_THEN_HIS_APPROVAL`.

## The owner's words (1:37 AM PST 2026-12-03)

"So what can we do about all those publish checks? Can we do a review of them to see if they can be compressed to
fewer checks? Could we land in parallel so the checks aren't a stopper and let us keep working? Could we change
paradigms entirely to avoid it? Do a deep codex analysis of the issue with real examples from our project and all
relevant code and the goals and metrics and intentions. Then ask it for a deep skeptical review of them leaning towards
greater time efficiency while maintaining our level of rigor but not increasing that further."

## What this job is, and is not

- It is an analysis and a review. You write two pages. You change no code, test, hook, setting or list.
- The Conductor merges your pages with the other model's pages. The owner approves the merged record before anything
  is built. So write for a reader who must decide, and give each proposal the evidence that a decision needs.
- Rigor stays where it is. Do not propose a new check, a stricter check or a new gate. A proposal may move a check,
  merge checks, run a check later, or remove a check that guards nothing.

## The problem, with tonight's readings

`./publish` is the one door to origin/main (`src/RimMandrake/Utils/publish.py`). Every agent run lands through it.
The door replays the commit onto origin/main in a full checkout and runs two sets of checks there: the whole-tree
checks, and the pipeline tests that it selects for the change.

- Measured 2026-12-01 to 2026-12-02 (`design/specs/2026-12-02-publish-wait-measured/measurement.md`, read it whole):
  a publish that runs pipeline tests waited 40 minutes at the median, and 82 at the most, for one of two tree-check
  slots. A wide publish ran about 220 pipeline tests for about 24 minutes. Only about 14 of them (5 to 68) read a path
  that the change touched (ESTIMATE on that page). A small publish waited 48 minutes for 2.7 minutes of its own checks.
- Measured by the Conductor, 2026-12-03 about 1:13 AM to 1:35 AM PST: one commit that changed 10 pipeline files waited
  1,162 s for a tree-check slot. Then 25 tree checks took 180.6 s. Then the door selected 197 of 325 pipeline tests.
- A ledger-only publish the same night ran 2 to 4 tree checks in about 20 s and landed in one to three minutes.
- A helper run reported at 12:19 AM PST: "It took the wide slot and waited 47 minutes."
- Archmagi (14 logical processors) stood at or over its load line of 17.5 for most of the night of 2026-12-02. The
  processes with the most processor time were selftests of the door's check trees. The ticket lane started nothing
  for about nine hours, and 34 to 43 startable tickets waited.
- The Work Desktop (macOS) cannot land some fixes at all: six pipeline tests need `/proc` or `/home/mandrake` and are
  red there, so its fixes arrive as branches that a second machine lands.

## What we want (goals, metrics, intentions)

- The intention of the door: no red main. A change that breaks a promise of the pipeline does not land.
- The intention of the rules: evidence is spent where it is likely to change what we do, weighed against its cost
  (`infrastructure/agents/CHARTER.md`, the Principle of Impactful Evidence, at the top). A test is as strict as the
  harm it guards, and no stricter (same place). After a change, only the checks that the change touches run again
  (`CLAUDE.md` §After a change, only the checks that the change touches run again).
- The metrics that we care about, in this order:
  1. minutes from "the work is done" to "the work is on main", for a small change and for a wide change;
  2. processor-minutes that the door spends for each landing, because the same processors run the agents;
  3. the count of reds that reach main, and how fast one is found and repaired. This must not get worse.
- A limit names the danger that it guards (`CLAUDE.md` §No limit without the danger it guards). The same holds for a
  check: say which failure each check has caught, or would catch.

## What to read

- The door: `src/RimMandrake/Utils/publish.py`, `publish_job.py`, `treecheck_slots.py`, `door_reads.py`,
  `door_timing.py`, `run_selftests.py`, `shared_lists.py`, `land_door.py`, `polish_door.py`, and `./tweak`.
- The lists: `src/RimMandrake/Utils/pipeline_tests.d/` (with `_config.json`) and `boundary_pages.d/`.
- The pages: `design/specs/2026-12-01-publish-door-delta/` (all three files),
  `design/specs/2026-11-22-publish-door-judges-landing-tree/`, `design/specs/2026-11-26-door-reads/`,
  `design/specs/2026-11-29-publish-outlives-its-caller/`, `design/specs/2026-11-30-door-live-read-guard/`,
  `design/specs/2026-12-01-door-form/`, `design/specs/2026-12-01-tweak-process/`,
  `design/specs/2026-12-02-publish-wait-measured/measurement.md`.
- The work in flight: ticket `RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH` (`rimflow show`)
  and its commits on origin/main (`git log origin/main --oneline --grep CUT_PUBLISH_WAIT`). It builds changes 1 and 2
  of the measurement page. Say what is left after it, not what it already does.
- The door's own timing records, which `door_timing.py` now writes: find where, and use them as data.
- The history of reds: `git log origin/main` for reverts and for commits that repair a red main, the publish incidents
  (`python3 src/RimMandrake/rimflow/cli.py incidents`), and `design/specs/2026-12-02-brittle-tools-cleanup/record.md`.
- The rules: `CLAUDE.md` (the sections named above, and §Code is clean when its promises are tested, §Touching code
  has a cost), `design/RimMandrake/standing_rulings.md` for the full text of each, `design/RimMandrake/GIT_WORKFLOW.md`.

## Page 1: the deep analysis

Write `design/specs/2026-12-03-publish-checks-rethink/analysis_<model>.md`. It answers his three questions with
measurements from this repo, not with general advice.

1. **Where the time goes now.** One table from real publishes of the last two days: the wait for a slot, the tree
   checks, the pipeline tests, the replay and the push. Give the median and the worst case for a small change and a
   wide change. Mark each number MEASURED, ESTIMATE or UNMEASURED. Name the 20 slowest checks and their seconds.
2. **Can the checks be compressed to fewer checks?** Group the whole-tree checks and the pipeline tests by what each
   one reads and guards. Show concrete examples of: two checks that guard the same promise; a check whose cost is far
   above the harm that it guards; a check that no change of the last month could have made red; a slow check that a
   faster check of the same promise could replace. Give counts, and name real files.
3. **Could we land in parallel, so that the checks do not stop the work?** Work out at least these designs against
   our code and our rules, each with what breaks and what catches it:
   - land first, check after, with an automatic revert or a repair alarm on a red;
   - a merge queue that checks several landings as one batch and bisects on a red;
   - checks that run on another machine (SteveDesktop, a second checkout) while the author works on;
   - per-area lanes, so that a change to one area never waits for a check of another area.
4. **Could we change the paradigm to avoid the problem?** At least three different paradigms, for example: checks
   moved from the door to a timer on origin/main; a run that carries its own evidence so that the door only verifies
   it; a trunk with a "last known green" pointer that launches read. For each: what the first week would look like in
   this repo, what it costs to build, and the failure that it does not survive.
5. **A ranked list of proposals.** For each one: the minutes and processor-minutes that it saves (with the
   measurement behind the number), the rigor that it keeps and how, the files that it changes, the size of the work
   (small, medium, large), the test that would show that it works, and how to undo it. Put first what gives the most
   time for the least risk. Say which proposals exclude each other.

## Page 2: the deep skeptical review of the checks

Write `design/specs/2026-12-03-publish-checks-rethink/skeptical_review_<model>.md`. Read the checks as a skeptic who
wants the time back and will not give up rigor.

- Go through every whole-tree check and every class of pipeline test. For each: the promise that it guards; the last
  time that it caught a real fault (a commit, an incident, or "no record found"); its cost in seconds; your verdict:
  KEEP AT THE DOOR, MERGE WITH <check>, RUN LATER (name where: a timer, the nightly, after the landing), or REMOVE.
- A verdict of RUN LATER or REMOVE names the fault that could then reach main, how likely it is from the history, and
  what would find it and how fast.
- Then turn the skeptic on Page 1. For each proposal there: the strongest argument against it, the concrete case in
  which it goes wrong (this change, this wrong result), and whether you still stand by it.
- End with one list: what you would do first, second and third, and what you would not do.

## Level, limits, stop

- Enough is: each of the five parts of Page 1 and each check class of Page 2 has its evidence and its verdict.
- Prefer a measurement to an opinion. Where you cannot measure, write UNMEASURED and say what would measure it.
- You may run a check to time it. Do not run the whole pipeline test set more than once: Archmagi is loaded.
- No time limit. Land the two pages with `./publish` (they are text, so they take no tree-check slot). Close your
  ticket with the sha.
