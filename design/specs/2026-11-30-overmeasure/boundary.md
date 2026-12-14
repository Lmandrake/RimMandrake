# A program finds a run or a brief that measures more than its change touches

Code: `src/RimMandrake/rimflow/overmeasure.py`, and its call in the Maturation tick
(`src/RimMandrake/rimflow/maturation_dispatch.py`, `_tick`, beside `run_peek`).
Tests: `src/RimMandrake/rimflow/selftest_overmeasure.py`. Item `RIMMANDRAKE_FLAG_OVER_MEASURING_RUNS_BY_PROGRAM_NOT_BY_HAND`.

The owner, about 10:54 PM PST 2026-11-30: "If the pipeline goes hog-wild and over-measures and over-proves, file
fix-the-form tickets immediately to stop this kind of behavior. We shouldn't have to do this by hand. It should be
automatic." The rule it enforces: root `CLAUDE.md` §After a change, only the checks that the change touches run again.

## What it judges

- **A run**: the in-game checks that one visit of a mod's current version ran (`version/in_game/visit_N/rows.jsonl`), or
  that one builder's or fixer's early live run ran (`version/in_game/early_rows.jsonl`, grouped by item). A row on a
  planted fault is not a measurement of the mod and is left out.
- **A brief**: the checks that the Stage 6 brief of the mod's open visit lists. The tick's `ingame_facts`' `to_run`
  says when the brief changed; the brief judged is the one `maturation.ingame_to_run` builds at HEAD when the judgment
  runs (`brief_now`), because the tick lands commits between its gather and its judgment, and a brief judged against a
  later commit than it was built on reads a check OVER that a landing since left untouched.
- **A look** (`judge_look`, `observe_looks_and_reloads`, `RIMMANDRAKE_EXTEND_OVERMEASURE_TO_LOOKS_RELOADS_WALK_PASS`):
  a look whose scope holds a line item passed by an earlier look or by his walk of the last version, with no touching
  change since, files the fixed over-measure ticket (`FIXED["look"]`).
- **A reloaded segment** (`judge_reload_segment`, `observe_looks_and_reloads`): a check executed by a segment after a
  context reload that had a clean pass in the previous segment, with no touching change since, files the fixed
  over-measure ticket (`FIXED["reload"]`).

A check is **owed** when one of these holds; else a run or brief that takes it takes it **OVER**:
- it has no row in any version of the mod (`version/previous/<v>/in_game` included);
- its last reading is not a clean PASS (the deciding row of `live_kinds.reading` is not a PASS with SUCCESS, or its site
  was not checked): the rule of `maturation.ingame_to_run`;
- `rerun_relation.py` reads it touched, or with no readable relation, from its last clean PASS to the run's last
  `mod_sha` (a brief: to HEAD);
- the mod list owes it a row (`build_match.planned_list_owed`), an UNRUN row owes it (`maturation.unrun_owed`), or the
  scene verdict ledger refuses its earlier PASS (`scene_verdicts.exit_veto`, when not Conductor-asserted).

The row source is independent of `build_match.carried_rows`: it reads every version itself, so a brief builder that
loses the earlier versions' rows (`RIMMANDRAKE_CARRY_INGAME_ROWS_ACROSS_VERSION_OPEN_ALL_RERUN`) shows here as OVER.

Offline checks are out of scope: they cost no game, and nothing records per run which offline checks ran.

## Offline simulation: yes

The selftest runs the real code on a throwaway git repository with one mod: a fake ledger (the raise is stood in) and
real git, relation and rows. No copy of the logic.

## ACCEPTS (the only inputs this is built for)

- The tick's `facts` ({mod: facts}); a mod at `in_game` carries `stage`, `visit` and `to_run`; `live_units` is a list or
  UNMEASURED.
- The rows files as `maturation.py live-row` and the visit drivers write them, and a `version/previous/<v>` folder per
  closed version, named by its semantic version.

## PROMISES (each one is owed a test of the same name)

- **baseline-files-nothing.** The runs on disk at the first pass are history: they are recorded as judged and file
  nothing. `overmeasure.py runs --mod M` judges them by hand.
- **planted-untouched-raises.** A new run that executed one check with a clean PASS that no change touched raises one
  item of the run cause, with the counts, and a NEEDS CONDUCTOR line (the Conductor log and the tick's
  `needs_conductor`).
- **touched-only-raises-nothing.** A run of touched checks only raises nothing.
- **earlier-versions-are-prior.** A clean PASS in `version/previous/<v>/in_game` counts: the first run of a new version
  that runs an untouched check again raises.
- **brief-over-raises.** A Stage 6 brief that lists an untouched clean PASS raises an item of the brief cause; a brief
  of owed checks only raises nothing.
- **brief-judged-at-its-own-commit.** A brief gathered while a check was touched, and judged after a landing that leaves
  the check untouched since its last PASS, raises nothing: the brief is built and judged at the same commit. A brief
  that cannot be built at HEAD is UNMEASURED.
- **one-key-raises-once.** A run or brief is judged again only when its rows or its list change, and a check is raised
  once per run or brief.
- **live-run-waits.** While a mod has a live unit, its new runs are not judged; the first tick after the unit ends
  judges them.
- **unlanded-raise-retries.** A raise that did not land (a busy lock, a refused write) leaves the run unjudged, so the
  next tick raises it again.
- **never-run-and-failed-are-owed.** A check with no row, or whose last reading is a FAIL, is owed.
- **no-site-check-is-owed.** A PASS whose site was not checked is no clean pass.
- **unreadable-owed-is-not-over.** An owed reason that says it cannot read (a mod list that does not resolve on this
  machine) makes the check UNMEASURED: neither owed nor OVER.
- **unmeasured-raises-nothing.** A relation or owed reader that fails makes the judgment UNMEASURED; it raises nothing.
- **fixed-id-per-cause.** Each cause has one fixed item (`FIXED`: brief, run). The first raise spawns it under this
  item, adds the finding as a note and publishes.
- **repeat-reopens.** A raise on a done, built or validated item reopens it (`rimflow live --result broken`) and notes;
  on an open item it only notes.
- **retired-item-not-refiled.** A raise on a dropped or superseded item files nothing and says so on the NEEDS
  CONDUCTOR line.
- **ledger-refused-pass-is-owed.** A check whose earlier PASS is refused by `scene_verdicts.exit_veto` (and not
  Conductor-asserted) is owed, not OVER: a brief listing it and a run executing it raise nothing, while a clean ledger
  PASS with no touching change still raises OVER.

## DOES NOT SURVIVE

- **a-relation-that-over-touches.** The judge agrees with `rerun_relation.py` by design. A check that the relation
  reads touched by a coarse link (a Python name clash) is owed here too.
- **a-run-that-runs-only-during-a-live-unit.** A mod whose live unit never ends (a stuck unit) has its runs judged only
  after the unit is gone.
- **runs-before-the-scanner.** A run on disk at the first pass is never filed (baseline-files-nothing).
