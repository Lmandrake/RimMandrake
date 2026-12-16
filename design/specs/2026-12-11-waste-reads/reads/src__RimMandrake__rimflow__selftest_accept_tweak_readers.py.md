# Whole waste read: selftest_accept_tweak_readers.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 266.
Read all 290 lines (12,495 bytes) at origin/main `956716fea0f0afe160a236901030c160a512e579` on
2026-12-16 (Work Desktop, macOS, detached worker w7). Source SHA256:
`dce2cdd664449145b18ca7d2c3a9c0a8dfe1213da45707ad2d1d5578aadf3222`.

## Before the read

The source matched origin/main. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3792`, 2026-12-08, before the rule date; no `reads/`
report covered the file, so the read was owed. The source's newest commit was `75bf94b103` (2026-12-08).

## Callers

No timer reaches this file (`queue.json` position 266: empty `timer_chain`). Its recurring caller is the landing:
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_accept_tweak_readers.py.json` makes `./publish`
run it when a landing touches `tweak`, `src/RimMandrake/rimflow/tweak.py` or `src/RimMandrake/Utils/account_plan.py`.
Measured with `git log --since=2026-12-08T19:00 origin/main`: 34 commits touched `tweak.py` and 18 touched
`account_plan.py` since the file's last change. Nothing imports the file.

## Measured findings

- **A requirement that is gone, listed, not fixed** (`stale-requirement`). The file is the acceptance test of
  `RIMMANDRAKE_TWEAK_READERS_OBEY_ACCOUNT_PLAN_ANY_PROVIDER`. Commit `75bf94b103` retired that requirement:
  "Blind read (user override): no Tweak asks for a blind read, code included; tweak.py picks no reader, starts no
  read, accepts empty reads on receipts". The same commit rewrote all five scenarios to assert `calls == []`,
  and added `src/RimMandrake/rimflow/selftest_accept_tweak_no_reader.py`, which asserts `calls == []`,
  `reads == []` and `valid_receipt` for a def, a Python and a C# Tweak. Static count: `tweak.main` reaches none
  of `review`, `pick_reader`, `provider_allowed` or `read_repair` (the only callers are in `tweak.py` itself
  and `selftest_tweak.py`). So the account-plan fixture (`_seed_account_plan`, 39 lines, and the
  `codex_left`/`agy_left`/`claude_left` arguments of five scenarios) cannot change any asserted result.
  Four scenario names are false ("gemini_reads", "names_each_reason", "claude_can_read", "names_the_reader").
  The only assertions not also made by the sibling are `maker="claude"`/`"gemini"` runs and
  `"work_router" not in sys.modules`. The `account_plan.py` input in the registration makes 18 landings since
  2026-12-08 run a test whose outcome does not depend on `account_plan.py`.
  Fix not made: the fix is to delete the file and its two registrations (moving the `work_router` assert into the
  sibling) or to drop `account_plan.py` from its inputs. Both change what a landing check reads, which the brief
  bars for this worker; the Conductor or a direct worker decides it.
- **Wasteful work, part COULD NOT LOOK** (`wasteful`). Each of five scenarios builds its own git repo, bare remote,
  control store and account plan and runs a whole Tweak. Measured on this Mac with `TMPDIR` resolved: one
  scenario made 99 subprocess starts in 57.2 s; the whole file ran 137.6 s wall (2.2 s user) against the
  registration's `"seconds": 4`. The Mac run ends at `TWEAK REFUSED: Install strace beside bwrap`, so it is not
  the Linux cost. The Linux wall time per landing: COULD NOT LOOK (no bwrap/strace on macOS).

No dead-code finding beyond the stale fixture above. No unbounded growth: the test writes only under its
`TemporaryDirectory`. No duplicate decider: it calls `T.changes`, `T.blob` and `T.valid_receipt` rather than
recomputing them.

## Tests before and after

No code changed, so there is no after run. Before, on unchanged origin/main on macOS:
`python3 src/RimMandrake/rimflow/selftest_accept_tweak_readers.py` failed all five scenarios with
`TWEAK REFUSED: src/RimMandrake/Example/Source/rate.py is absent or traverses a symlink` (17.4 s), because
`tempfile` returns `/var/folders/...` and `/var` is a symlink to `/private/var` (the `target.resolve() != target`
check at `tweak.py` `run`). With `TMPDIR` set to the resolved path, all five fail at the bwrap/strace refusal.
Both failures are pre-existing and come from the host, not the code; they say nothing about Linux.

## NOT READ

`tweak.py` and `selftest_accept_tweak_no_reader.py` were read only for the lines cited. The Linux run time
and the landing's actual run count of this test (versus the commits that touched its inputs) were not measured.
