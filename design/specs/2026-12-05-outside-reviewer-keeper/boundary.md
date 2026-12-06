# Boundary: the Archmagi outside reviewer keeper

Code: `src/RimMandrake/rimflow/outside_reviewer_keeper.py`.
Unit: `src/RimMandrake/Utils/systemd/rm-outside-reviewer-keep.{service,timer}`.
Tests: each promise has a test of its name in `src/RimMandrake/rimflow/selftest_outside_reviewer_keeper.py`.
Item: `RIMMANDRAKE_RUN_GEMINI_REVIEWER_ON_ARCHMAGI_BY_TIMER_NOT_BY_HAND`.

The failure: on 2026-12-01 the Conductor started the Gemini outside reviewer (`agy`) once by hand on Archmagi (unit `rm-gemini-outside-reviewer`, script `D:\ClaudeWork\rimmandrake\scratch\gemini_reviewer\run_reviewer.sh`); when that single prompt ended, nothing started it again, and nothing alarmed if `agy` signed out or the reviewer stopped.

Offline simulation: no. Each beat reads the control store, `agy models`, and systemd user units directly and computes the same decision cleanly. Tests run the real code against fake runners and temporary state directories.

## What one beat does

1. Check the control switches (`control.blocked`) for `family:outside_reviewer_keep` (or `all`). If off or unreadable, pause without launching or alarming.
2. Read the `agy` sign-in state first (`agy models` exits 0). If `agy models` fails, times out, or `agy` is absent, plan no start, raise one alarm (`outside_reviewer:down`), and leave `healthy.json` untouched.
3. Read live and failed `rm-gemini-outside-reviewer*` user units from `systemctl --user list-units`. If systemd cannot be read, plan no start, raise one alarm (`outside_reviewer:down`), and leave `healthy.json` untouched.
4. If a reviewer unit is live (`active`, `activating`, or `reloading`), plan no start, clear any open alarm, and write `healthy.json`, even if an older reviewer unit is failed.
5. If no reviewer unit is live, plan a start of `rm-gemini-outside-reviewer-<ts>` through `control.launch_unit`. The transient unit runs `outside_reviewer_keeper.py run`, creates its own `--slim --fetch` scratch clone via `scratch_clone.py`, runs `agy --print <prompt> --model <model> --dangerously-skip-permissions --output-format text` with `RIMFLOW_SEAT=OUTSIDE_REVIEWER`, and returns the clone on exit.
6. If no reviewer is live and a previous reviewer unit is failed, attempt to reset the failed units before launching the replacement. Raise one alarm (`outside_reviewer:down`) even if the launch succeeds. A failed or refused launch also raises that alarm. In both cases leave `healthy.json` untouched.

## ACCEPTS (the only inputs this is built for)

- **archmagi-systemd-user-session.** A Linux host with `systemctl --user`, `agy` installed (default `~/.local/bin/agy`), and the RimMandrake dispatch clone at `/home/mandrake/rm/dispatch`.
- **control-and-incident-stores.** The local control store (`control.py`) and incident ledger (`incident.py`, `alarm_routes.json`).

## DOES NOT SURVIVE (not promised)

- **silent-agy-no-op.** An `agy` session that exits 0 while reviewing nothing still keeps `healthy.json` fresh; `infrastructure/agents/outside_reviewer_log.md` shows whether reads land.
- **concurrent-manual-clone-edits.** Modifying a live reviewer's scratch clone by hand while `agy` runs inside it is unsupported.

## LIMITS

- Local commands (`agy models`, `systemctl`, `git`, `control.launch_unit`): `time_budget.CALL_S` (1800 s, class `call`).
- Scratch clone creation (`scratch_clone.py`): `time_budget.LAUNCH_S` (10800 s, class `launch`).
- Reviewer `agy` run hang guard: `job_clone_return.WHOLE_JOB_HANG_S` (60 h, class from `job_clone_return.py`; Gemini `report_cards` job ran 5 h 55 min on 2026-12-01).
- Keeper service `TimeoutStartSec`: 1800 s (`# budget: class=call`).

## PROMISES (each one is owed a test of the same name)

- **plans-start-when-idle-and-signed-in.** When no `rm-gemini-outside-reviewer*` unit is live and no reviewer unit is failed, and `agy models` exits 0, `plan()` returns `action="start"` with a `rm-gemini-outside-reviewer-<ts>` unit name and `alarm=False`.
- **plans-none-when-reviewer-live.** When a `rm-gemini-outside-reviewer*` unit is live (`active`, `activating`, or `reloading`) and `agy models` exits 0, `plan()` returns `action="none"` and `tick(apply=True)` starts no second unit, clears any open alarm, and writes `healthy.json` even if an older reviewer unit is failed.
- **sign-in-read-first-and-alarm-on-failure.** `agy models` is checked before deciding to start; when `agy models` exits non-zero, times out, or `agy` is missing, `plan()` returns `action="alarm"` (`cause="signed_out"`), starts nothing, raises one `outside_reviewer:down` alarm, and does not write `healthy.json`.
- **stopped-or-failed-reviewer-raises-one-alarm.** When launching the reviewer unit fails or is refused, systemd cannot be read, or a reviewer unit is in `failed` state while no reviewer unit is live, `tick(apply=True)` raises one `outside_reviewer:down` alarm; repeated unhealthy beats keep the same single open alarm without signalling again until a healthy beat clears it.
- **preserves-reviewer-failure-detail.** When `agy models`, `systemctl list-units`, or the unit launcher exits nonzero, `reading.json` records the failing command, exit code, and full stdout and stderr with whitespace collapsed. A nonzero exit from `scratch_clone.py` records the same details in `last_run.json`.
- **launch-uses-control-and-permissive-agy.** Starting a reviewer unit goes exclusively through `control.launch_unit`, uses `family="outside_reviewer_keep"` (falling back to `"outside_review_land"` only if an older overlaid `control.FAMILIES` lacks it), passes `--dangerously-skip-permissions` and `--model` to `agy`, sets `RIMFLOW_SEAT=OUTSIDE_REVIEWER`, and creates and returns a scratch clone of its own.
- **pause-and-off-stop-it.** When `control.blocked` reports the family or pipeline off (or the control store is unreadable), `tick(apply=True)` starts no reviewer unit and raises no alarm.
- **healthy-reading-written-only-when-healthy.** `healthy.json` is written atomically only when a beat is healthy (live, started cleanly with no failed unit, or paused); signed-out, could-not-look, launch-failed, and failed-unit restart beats write `reading.json` only and leave `healthy.json` untouched.
- **shipped-unit-and-alarm-route-registered.** `rm-outside-reviewer-keep.{service,timer}` exist in `src/RimMandrake/Utils/systemd/` pointing at `/home/mandrake/rm/dispatch`, `rm-outside-reviewer-keep` is registered in `ops_clocks.json`, `outside_reviewer_keep` is in `control.FAMILIES`, and `outside_reviewer:down` resolves to a route in `alarm_routes.json`.

Later lists beside this page: `polish.md` (none yet); `next_version.md` (none yet).
