# BOUNDARY: live visit kit and blind cycle lane-2 kit (`visit_kit.py`, `cycle_kit.py`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/visit_kit.py`, `src/RimMandrake/rimflow/cycle_kit.py`, `src/RimMandrake/rimflow/selftest_visit_kit.py`, and `src/RimMandrake/rimflow/selftest_cycle_kit.py`.

Item: `RIMMANDRAKE_BUILD_VISIT_AND_CYCLE_KITS_SEVENTEEN_COPIES_TODAY`. Acceptance: `design/specs/2026-11-23-agent-work-to-code/acceptance/rank2_visit_and_cycle_kits_accept.py`.

Scope boundary: these kits orchestrate work around scenes and blind-round lane 2. Everything inside one scene remains in `src/RimMandrake/Utils/scene.py` (`scene.contract`, `scene.open`, `scene.py accept`, `scene.py explore`) and is never rebuilt here.

Offline simulation: **yes** for the offline contract of both kits. Every promise below is tested offline with fake scenes, fake build readers, temporary visit directories, and disposable git repositories with judge-supplied fault patches and shell deciders. The live visit bring-up against a running RimWorld instance has no offline test and is recorded UNRUN until exercised on a live game.

## ACCEPTS

- **a-mod-and-visits-dir.** `visit_kit.open_plan(mod, visits_dir)` takes a non-empty mod name and that mod's visits directory path, scans only `visits_dir` for `visit_<N>` folders, creates the next `visit_<N+1>` folder without copying scripts, and returns `{"visit", "folder", "last_visit", "could_not_look", "text"}`.
- **a-scene-list-and-build-reader.** `visit_kit.run_scenes(scenes, out_dir, build_read, expect_build, deadline_s=3600)` takes a sequence of `{"id", "argv"}` scene specs, an output folder for `rows.jsonl`, a callable `build_read()` returning the loaded build string or `None`, the expected build string, and a positive `deadline_s`.
- **judge-faults-and-deciders.** `cycle_kit.lane2(faults, deciders, root, out_path, deadline_s=600)` takes judge-authored `[{"id", "patch"}]` faults, `[{"id", "command"}]` shell deciders, a git repository root, an output JSONL path, and a positive `deadline_s`.

## DOES NOT SURVIVE

- **a-live-game-crash-or-owner-hold.** The offline runner records `COULD NOT LOOK` for any scene that dies, hangs, or reads a wrong/unreadable build; it never touches a live game's focus, overrides an owner hold, or flies a flyer.
- **a-sigkill-during-lane2.** A `SIGKILL` skips Python `finally` blocks; `cycle_kit.lane2` plants faults through `judge_certificate.plant_and_run`, which writes `plant_record` before `git apply` so the next check or `./publish` reverses any leftover fault.
- **an-unexpressible-experiment.** Free one-off investigation scripts stay with the agent; `visit_kit` does not restrict free scripts.

## LIMITS

- `DEFAULT_SCENE_DEADLINE_S = 3600`. Danger: a hung live scene holds the visit runner and game lock indefinitely. Evidence: `rank2_visit_and_cycle_kits_accept.py` contract specifies `deadline_s=3600`, well above real scene runs (under 180 s).
- `DEFAULT_DECIDER_DEADLINE_S = 600`. Danger: a hung blind-cycle decider holds the tree with a planted fault applied. Evidence: `rank2_visit_and_cycle_kits_accept.py` contract specifies `deadline_s=600`, well above single offline decider runs (under 60 s).

## PROMISES

- **a-dead-scene-leaves-a-row.** Every scene in `run_scenes` leaves at least one row in `rows.jsonl`; a scene that dies (non-zero exit), hangs past `deadline_s` (`hung` in `why`), cannot start, exits `0` with no `ROW` output, or dies after printing a `PASS` row leaves a `COULD NOT LOOK` row (keeping any printed row), and never stops subsequent scenes. An empty scene list returns `status == "empty"` and `rows == []`.
- **the-kit-never-classes.** Every row produced by `visit_kit.run_scenes` has `"class": None`, even when a scene outputs `FAIL` or emits a class field; failure classification and picture judgement stay with agents, and `write_summary` leaves blank `Class:` and `Why:` lines.
- **the-build-is-read-before-each-scene.** `visit_kit.run_scenes` calls `build_read()` before every scene; a build that differs from `expect_build` leaves `COULD NOT LOOK` naming both builds, and `None` (or a raising reader) leaves `COULD NOT LOOK` without running the scene.
- **no-cross-mod-copy-on-open.** `visit_kit.open_plan` reads only the named mod's `visits_dir`, copies no scripts, never reads another mod's folder, and explicitly states `no last visit` with `last_visit: None` when the mod has no prior visit.
- **the-kit-writes-no-fault.** `cycle_kit.lane2` applies only the judge-supplied patch files in `faults`, never generating or mutating faults; an empty `faults` list returns `status == "empty"` and `rows == []`.
- **clean-baseline-and-build-error-rules.** `cycle_kit.lane2` runs every decider on the clean tree first; any decider not green on the clean tree reads `could_not_look` for every fault, and a build/compile/syntax error under a planted fault reads `could_not_look` rather than `caught`.
- **tree-restored-after-every-fault.** `cycle_kit.lane2` plants and reverses every fault via `judge_certificate.plant_and_run` and terminates hung decider process groups on `deadline_s`, leaving the git tree byte-identical (`tree_clean: True`) after catches, misses, non-applying patches, hangs, and `SIGTERM`.
