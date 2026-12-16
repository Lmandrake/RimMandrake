# Whole waste read: seat_model.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 127.
Read all 256 lines (10,600 bytes) at origin/main `9e25a4f17e671c5b137ddb2c69d6d6a89114623f` on
2026-12-16 by detached waste worker w7 on the Work Desktop (macOS). Source SHA256 before the repair:
`d3bd267505449155765861286c86a6040191be99fec77728156171692a3e139c`; after:
`f530dde93d60491675958e53f7b1a28d7876e3dcb029a87cbb11ee084d69f098`.

## Before the read

The source matched origin/main; its newest commit was `051f29e39b` (2026-12-09). The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4001`, 2026-12-09, before the rule date; no `reads/`
report covered the file, so the read was owed.

## Callers

The queue's static timer chain is `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py` ->
`control.py` -> `seat_model.py`; `control.py` imports this module lazily only in its `./pipe model` branch
(`control.py:2285`), so the timer firing does not load it. The recurring callers that run it are launches:
`seat_loop.sh:19` and `messenger_loop.sh:27` (one `values` subprocess per window start), `seat_restart.relaunch_argv`
(`seat_restart.py:1329`), `dispatcher.recover` (`dispatcher.py:1493`), `install_wt_seat_profiles.launch_line`
(`install_wt_seat_profiles.py:356`) and `effort.floor` for a window launch (`effort.py:76`). Writers are
`./pipe model` (`control.py:2309`) and `role_models.py:368`.

## Measured findings

- **Bare `sonnet`/`opus` resolved to a provider id the store's own rule refuses, duplicate-decider, fixed.**
  `validate_model` and the store rule `seat_windows.known_claude_models`
  (`control_settings._seat_window_models_ok` -> `effort._claude_known_entry`) decide one fact, "is this a
  storable seat model", by different code. Where `ANTHROPIC_DEFAULT_SONNET_MODEL`/`..._OPUS_MODEL` name a provider
  id (this machine: set), `validate_model("sonnet")` returned `us.anthropic.claude-sonnet-5`, and the rule refused
  it: `./pipe model conductor sonnet` exited REFUSED, as did `messenger opus` and `messenger default default`
  (the shipped default could not be restored). Measured: on origin/main `selftest_seat_model_from_store.py`
  had 20 FAIL lines here (18 with the three variables unset from the shell: `role_launch.model_id` also reads
  `~/.claude/settings.json`'s `env`). The page (`design/specs/2026-12-09-seat-model-in-store/boundary.md`
  §known-claude-models) promises only that bare `fable` resolves to an id; `sonnet`/`opus` are
  `role_launch.CLI_ALIASES`, which the launch line resolves itself (`role_launch.launch_model`). The repair keeps
  a bare CLI-alias tier as given (one condition, `fam not in RL.CLI_ALIASES`). On a machine where the variables are
  unset the result is unchanged (`model_id` returned None and the alias came back already).
  New test `t_bare_cli_tier_is_kept_for_the_store_rule` patches `role_launch.model_id` to provider ids: 3 FAIL on
  the old code, 4 PASS on the new.

No waste finding is significant: the `values` path is one store snapshot read per window start (`read_snapshot`,
one SQLite transaction), measured 0.10 s wall and 28.9 MB peak RSS (`/usr/bin/time -l`); `-X importtime` shows
`control_settings` 24.7 ms and `role_launch` 19.4 ms cumulative, paid once per window start, polish.
`set_seat` with an idempotency key reads the store a second time on a replay (`read_seat` inside the `txn`), a
hand-run `./pipe` path: polish. No dead code: every public function has a call site (search above) except
`valid_model_text` and `validate_effort`, both used inside this module. No unbounded growth: the module appends
nothing. No retired requirement found.

## Tests before and after

- `src/RimMandrake/Utils/selftest_seat_model_from_store.py`: origin/main 20 FAIL; repaired 2 FAIL. The 2 left
  (`install_wt_seat_profiles.launch_line(MESSENGER)` and `non-store tile HESTIA keeps opus / high`) expect the bare
  alias on the launch line, but `role_launch.launch_model` on this machine emits the environment's provider id:
  an environment fact of the Mac, not this file; pre-existing and out of scope.
- `selftest_effort_ladder.py` (1 FAIL, `ANTHROPIC_DEFAULT_FABLE_MODEL` unset on the Mac) and
  `selftest_seat_restart.py` (2 FAIL, lock record identity) fail identically on origin/main and the repair:
  pre-existing. `selftest_install_wt_seat_profiles.py` and `selftest_run_spend_and_model_alias.py` pass on both.

## NOT READ

Live seat windows, `seat_loop.sh` and `messenger_loop.sh` were not started (no systemd/WT on this Mac). The real
control store on this machine does not exist (`values` exits 3, UNREADABLE), so launch timings were measured
against the failure path and the selftest's fixture store only: COULD NOT LOOK at a live store read time.
