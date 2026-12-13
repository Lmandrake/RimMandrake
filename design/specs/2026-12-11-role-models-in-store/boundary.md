# BOUNDARY: every role's model and effort live in the control store, Design Version 0.1.0

Item `RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE`. The seat windows' half came first and keeps its own page:
`design/specs/2026-12-09-seat-model-in-store/boundary.md` (the rows `seat_windows.<seat>.*`).

The owner, 2026-12-09: "Please capture all model role definitions into the control store along with the conductor one
so switching models and effort is trivial."

Code: `src/RimMandrake/rimflow/role_models.py` (the role registry, the guards, the listing, the setter, the agent-file
writer and the standing check), `src/RimMandrake/rimflow/control_settings.py` (step `role-models`: the rows
`role_models.<role>.model` and `role_models.<role>.effort`, the migration seed `ROLE_SEEDS`, one rule per role),
`src/RimMandrake/rimflow/control.py` (`cmd_model`), and the readers: `dispatcher.py` (`load_schedule`),
`maturation_dispatch.py` (`load_cfg`, `cfg_model`), `pipeline_control.py`, `maturation_autonomy.py`, `mod_model.py`,
`list_dispatch.py`, `work_bundle.py`, `maturation.py`, `fast_add.py`, `judge_beside.py`, `coverage_judge.py`,
`coverage_calibration.py`, `set_down_judge.py`, `tweak.py`, `codex_lane.py`, `fresh_read_beside.py`, `gemini_lane.py`,
`gemini_worker.py`, `outside_reviewer_keeper.py`, `look_judge_calibration.py`, `scene_look_calibration.py`,
`art_calibration.py`, `stop_rule_calibration.py`, `effort.py` (`floor`), `src/RimMandrake/Utils/guiding_prose.py`,
`src/RimMandrake/Utils/artpipe/artpiped.py` and `src/RimMandrake/Utils/northstar_driver/judge_cli.py`.
Tests: `src/RimMandrake/Utils/selftest_role_models_from_store.py`.

## ACCEPTS (the only inputs this route is built for)

- **named-roles.** The roles of `role_models.ROLES`: the seat windows (`conductor`, `messenger`), the scheduled roles of
  `dispatcher_schedule.json` (`conductor-check`, `operations`, `operations-alarm`, `operations-revisit`, `designer`),
  the launched roles (`builder`, `fixer`, `mod-steward`, `in-game-driver`, `judge`, `scene-look-judge`,
  `coverage-judge`, `set-down-judge`, `tweak-reader`, `codex-lander`, `guiding-prose-reader`, `fresh-reader`, `fresh-reader-claude`,
  `gemini-lane`, `outside-reviewer`, `art-image`) and each `.claude/agents/rm-*.md` agent; with the aliases the registry
  names.
- **a-model-the-role-can-run.** A Claude tier or versioned id for a Claude role (the tier only, for a role whose launcher
  takes tiers), a Codex model for the fresh reader, a known Gemini model for the Gemini roles, a priced Gemini image
  model for `art-image`; or `default` (the role's seed).
- **an-effort-level-or-none.** An effort level of `effort.LEVELS`, `none` (the launch states no effort) or `default`,
  for a role whose launch takes an effort.
- **one-command-surface.** `./pipe model` (the listing), `./pipe model <role>` (one role), `./pipe model <role>
  <model>|default [--effort <level>] --why "<reason>"` with the store's provenance flags, and `role_models.py agents
  [--write]` and `role_models.py check`.

## DOES NOT SURVIVE (not promised)

- **running-launches.** A run already started keeps the model and effort it launched with. The command says when the
  value applies: at the next launch, at the next Dispatcher run, at the next seat restart, or for an agent at the next
  `agents --write` and publish.
- **agent-files-without-a-publish.** An `rm-*` agent's model and effort are read by the Claude CLI from the agent file in
  git, so a set of an agent role reaches a launch only after `role_models.py agents --write` and a publish.
- **per-call-models.** A model that a caller passes on purpose (a mod's pinned builder model, a CLI `--model`, a
  scene's `judge_model`, a climb on the effort ladder, `GEMINI_WORKER_MODEL`, `RM_SET_DOWN_JUDGE_MODEL`) still wins for
  that call; the role row is the default when the caller names none.
- **tier-defaults-and-routes.** `effort.EFFORT` (each tier's default effort), `effort.MODEL_UP` and `effort.RUNGS` name
  no role and stay in `effort.py`. The `DesignerCodex` row keeps its `model` key: its Codex runner never reads it.

## PROMISES (each one is owed a test of the same name)

- **every-role-lives-in-one-table.** Each role has exactly one `model` row and one `effort` row in the control store's
  settings table, the registry and the migration seed name the same roles, and `./pipe model` with no argument lists
  every role with its model, effort, who set it and when.
- **listing-after-migration-equals-before.** Migrating the shipped files into an empty store gives every role the model
  and effort that the code launched it with before the migration (the listing of commit `c5a54c00b4`), the fixture
  store's seed equals the migration seed, and each calibration harness reads the model of the role it calibrates.
- **pipe-model-sets-any-role-fast-no-commit.** `./pipe model <role> <model> [--effort <level>] --why "..."` writes the
  store in under 1 second with no git commit and no file written, prints the old and new values and when they apply,
  prints a notice when a calibrated judge's model changes (its calibration is unmeasured for the new model), and
  `default` restores the seed.
- **launch-lines-read-the-store-at-launch.** After a set in a fixture store, with no publish, the launch line of a
  scheduled role (`role_launch.launch_argv` of the Dispatcher's Operations row, and its mode runs) and of launched roles
  (`coverage_judge.judge_tail`, the Codex lander's launch, the mod pipeline's settings, the Workshop's fixer, the Gemini
  lane) carry the new model and effort.
- **unreadable-store-stops-the-launch.** With the store missing, `role_models.model`, `coverage_judge.judge_tail` and
  `gemini_lane.DEFAULT_MODEL` raise `RoleUnreadable` naming the store and the key; a git-only machine's Gemini worker
  reads the store's copy in git (`infrastructure/state/control/snapshot.json`), and with neither it raises naming the
  key. No reader falls back to a constant.
- **a-wrong-value-is-refused-by-name.** These writes are refused naming the danger they guard, and write nothing:
  - Haiku.
  - A cheaper tier on a judging role.
  - A model of a provider other than the one the role's launch runs on (a Claude model for the Gemini lane, a Codex
    model for the art image call); the refusal cites the router's evidenced reservations (art is Codex, audio is
    Gemini).
  - A full id on a role whose launcher takes tiers.
  - A model with no spend cap on a capped role.
  - An effort under the floor.
  - An effort on a role whose launch takes none.
  - An unknown role.
  - A write with no `--why`.
  The same guard holds for `./pipe set` of a role's row.
- **no-second-copy-stays.** `role_models.py check` is red when any tracked source file binds a module-level model
  constant to a model name, when a launcher in `role_models.ROLE_CLI` has a literal `--model` default, or when a
  retired JSON key (`role_models.GONE_JSON`) is back. It is green on this tree. The only allowed copies are the seeds in
  `control_settings.py` and the tier table in `effort.py`.
- **agent-files-follow-the-store.** `role_models.py agents` names each `.claude/agents/rm-*.md` file whose `model:` or
  `effort:` line differs from the store, and `--write` writes both lines from the store (effort `none` removes the line).

## LIMITS

- **Under 1 second per store write.** `./pipe model <role> ...` touches only SQLite (`control.db`): no git, no build, no
  `./publish`. Danger guarded: a model switch under account pressure that waits minutes on a publish (2 min 16 s measured
  on 2026-12-09 for the Conductor before the seat page). Measured on 2026-12-11: 0.26 s in process, 0.43 s for the whole
  command.

## Offline simulation: yes

Every promise is exercised against throwaway SQLite fixture stores (`RM_CONTROL_DB`), a real `./pipe model` subprocess,
the real launch builders (`role_launch.launch_argv`, `coverage_judge.judge_tail`, `codex_lane.launch_lander` with the
launcher stubbed, `maturation_dispatch.load_cfg`), and throwaway git trees for the standing check and the agent files.
The live store, the live agent files and git history are never changed.
