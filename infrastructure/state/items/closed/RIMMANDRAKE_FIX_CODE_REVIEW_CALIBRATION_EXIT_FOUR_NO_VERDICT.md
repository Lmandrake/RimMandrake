# RIMMANDRAKE_FIX_CODE_REVIEW_CALIBRATION_EXIT_FOUR_NO_VERDICT

## spec

The calibration of the code-review brief last ran at 11:47 PM PST on 2026-12-07 and exited 4 with no verdict (`infrastructure/state/judge_calibration/code_review.json`, as read by `docs/crystallize/2026-12-08-pipeline-brief.md`). So no measurement says which provider reads code well. The fresh reader of a code fix defaults to Codex (`fresh_reader.py`), while `infrastructure/state/facts/tool_traps.md` says that GPT review misses most defects, on four diffs with another prompt. The rule is that a job is reserved for one provider only on evidence.

Find why the calibration exits 4, and fix it, test first. Then run the calibration once for each provider that can read code (Claude, Codex, Gemini). If one provider measures worse, record the reservation in `router.reservations` in the control store and on the boundary page, with the job, the provider, the evidence and the date. If none does, correct the trap in `tool_traps.md` to what was measured.

## verify

The calibration command of `code_review.json` exits with a verdict (CALIBRATED or FAILED) for each provider; a selftest is red on the cause of exit 4 and green on the fix.

## criteria

- The cause of exit 4 is named and fixed.
- Each of the three providers has a calibration verdict, or is recorded UNMEASURED with the cause.
- The fresh reader's provider rests on that measurement: a reservation with its evidence, or no reservation and a corrected trap.

## refs

file: infrastructure/state/judge_calibration/code_review.json
file: src/RimMandrake/rimflow/fresh_reader.py
file: infrastructure/state/facts/tool_traps.md
