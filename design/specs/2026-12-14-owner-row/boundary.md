# The user's verdict on a check is recorded by one command

Item: RIMMANDRAKE_RECORD_THE_USER_S_VERDICT_ON_A_CHECK_BY. Design Version of the pipeline: unversioned (pipeline code).

## Danger guarded

On 2026-12-14 the user ruled a Pyrelands check PASS. `maturation.py live-row` refused the record ("the live card of
Pyrelands is not open ... no standing save: a live scene read would build a fresh map"), although recording a verdict
reads no scene and builds no map. The Conductor copied the FAIL row by hand and changed its fields (commit
dc323d717f). A hand-copied row can carry a wrong field, and a refused ruling costs a rerun the user has ruled needless.

## Promises (each has a test in `src/RimMandrake/rimflow/selftest_owner_row.py`)

1. `maturation.py owner-row <Mod> --test <check> --verdict PASS|FAIL --owner-said "<his words>" [--visit N] [--dry-run]`
   writes one new row after the check's newest row, in the file that holds it. The row keeps the run's facts (build,
   game, evidence, command, mod hash), sets the verdict with its outcome and class, `by: OWNER`, `owner_said`, and
   `overrules: "<the old row's time> <its verdict>"`. `--by-card` stands in for `--owner-said`.
2. The old row is never edited or deleted.
3. The verb calls no live gate and no acceptance gate. Without his words it refuses with a `REPAIR:` line; a check with
   no row is refused with a `REPAIR:` line too.
4. Every reader that lets a Conductor assertion stop the kind reading, the earlier-FAIL count and the scene verdict
   ledger (`conductor_assert.overrules_reading`) takes an OWNER row the same way: Stage 6 exit, `ingame_to_run`
   (what `next` and the brief read), the walk-owed reader, and overmeasure. A change that touches what the check reads
   owes the check again (the relate state is not `untouched`), as for any PASS.
5. `maturation.py live-row` no longer refuses a row for the standing-save reason (`report_cards.live_gate(...,
   records_run=True)`): the row records a run that already happened. The reason stays where a live scene read starts
   (`range_live.py`). A builder's PASS row still passes the acceptance gate.

## Proof on the real record

`owner-row --dry-run` on Pyrelands `sc_grass_regreens`, on visit 6's rows as they stood before commit dc323d717f, prints
the row that commit wrote by hand, field for field, except: `at` (the write time), `by` (the hand row's free text),
`note` (the hand row's measured prose; the verb's note says the row is his ruling and keeps the run's note after it) and
the new `overrules` field.

Offline simulation: yes. Every promise reads rows in a throwaway git repository; no game is needed.
