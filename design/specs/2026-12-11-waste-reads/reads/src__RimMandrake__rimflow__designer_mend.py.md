# Whole waste read: designer_mend.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 156.
Read all 131 lines (6,777 bytes) at origin/main `ccff81f0fffa59ee30141f4d40a50cd8f1189867` on
2026-12-16 by detached waste worker w8 on the Work Desktop (macOS). Source SHA256:
`dcbc6d44bd6af3f28ecdad55a7e9fd2241ec725837cdb218f810554a6a36711c`.

## Before the read

No reads/ report covered this file. The newest clean record of the source was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, dated 2026-12-02 (cleanCount 2), before
2026-12-11, so the read was owed. The source's newest commit is `ba5875676f` (2026-11-24).

## Recurring caller

The module has one production importer, `src/RimMandrake/rimflow/role_launch.py`. The Designer role's
timer-driven launch calls `mend_plan` (line 2032) on every Designer launch that has no `coverage_pre`.
`mend_plan` returns `{"owed": False}` before it calls `designer_mend` unless the concept's newest
stage result is a stage 5 return. `DM.head` (line 2045) runs only when a session is resumed. So the
module's file reads happen only on a launch that follows a coverage judge refusal. The ledger shards
hold 3 lines that mention a mend outcome [measured, grep]. 12 of 19 `design/concepts/*/stage.json`
files hold any return [measured].

## Findings

- **Transcript read twice per candidate run, not significant, listed.** `_usable` scans the transcript
  once for the model (`transcript_model`) and once more for the context (`DH.context_tokens`), with at
  most 2 candidate runs per plan. On the largest of 130 RimMandrake transcripts on this machine
  (1,618,587 bytes), the two scans took 5.3 ms and 2.5 ms [measured]. On a 51.7 MB transcript they took
  67 ms and 44 ms [measured]. One merged scan would save at most one of the two scans, on a launch path
  that runs rarely. That saving does not repay a change that crosses into `detached_helper.py`.
- **Unused parameter, polish.** `same_model(want, ran, env=None)` has one caller (line 81), and that
  caller never passes `env`. The `env` parameter has 0 callers that pass it [measured, grep of src].
  `RL.model_id(tier, None)` reads the process environment. Behaviour is unchanged; the parameter is
  left in place for the selftest seam.
- **Lazy imports inside functions (`role_launch`, `detached_helper`, `maturation_dispatch`, `modledger`,
  `designer_stage`).** Each import runs once per process and is a module-cache lookup after that. These
  imports keep the pure `owed` path import-free. Not waste.

No dead code, no second decider of one fact, and no requirement that is gone. `EXAM` and `JUDGE` are
read by `role_launch.py` and by this file. `owed` and `mend_plan` both test "newest result is a
stage 5 return". The check in `mend_plan` is a cheap early exit before it loads the tree and the
verdict, and `owed` is the decider that `plan` returns. They agree by construction, so this is not a
second decider.

## Tests

`python3 src/RimMandrake/rimflow/selftest_designer_mend.py`: `PASS: 0 failure(s)` before the read;
no code changed, so there is no after run. Fixes: none.

## NOT READ

The live Designer launch on a real stage 5 return was not exercised on this machine (no systemd on
macOS; the role timer runs elsewhere): COULD NOT LOOK at live call counts per day. Per-day launch
frequency of a mend: NOT READ beyond the 3 ledger mentions. `detached_helper.find_transcript`'s glob
over every project folder was not measured here; it belongs to `detached_helper.py`'s own read.
