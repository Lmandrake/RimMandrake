# The user's verdict on a check is recorded by one command

Item: RIMMANDRAKE_RECORD_THE_USER_S_VERDICT_ON_A_CHECK_BY. Design Version of the pipeline: unversioned (pipeline code).

Code: `src/RimMandrake/rimflow/maturation.py`, `src/RimMandrake/rimflow/conductor_assert.py`, `src/RimMandrake/rimflow/report_cards.py`, `src/RimMandrake/rimflow/overmeasure.py`

## Danger guarded

On 2026-12-14 the user ruled a Pyrelands check PASS. `maturation.py live-row` refused the record ("the live card of
Pyrelands is not open ... no standing save: a live scene read would build a fresh map"), although recording a verdict
reads no scene and builds no map. The Conductor copied the FAIL row by hand and changed its fields (commit
dc323d717f). A hand-copied row can carry a wrong field, and a refused ruling costs a rerun the user has ruled needless.

## PROMISES

- **an-owner-pass-for-a-mod-with-no-standing-save-is-recorded.** `maturation.py owner-row <Mod> --test <check>
  --verdict PASS|FAIL --owner-said "<his words>" [--visit N]` writes one new row after the check's newest row, in the
  file that holds it. The row keeps the run's facts (build, game, evidence, command, mod hash), sets the verdict with
  its outcome and class, `by: OWNER`, `owner_said`, and `overrules: "<the old row's time> <its verdict>"`. Stage 6
  exit and `next` (`ingame_to_run`) then read the check passed, for a mod with no standing save.
- **the-old-row-stays-in-the-file.** The old row is never edited or deleted.
- **an-owner-row-without-his-words-is-refused.** Without `--owner-said` (or `--by-card`) the verb refuses with a
  `REPAIR:` line and writes nothing; `--by-card` stands in for his words.
- **a-builders-pass-row-for-that-mod-is-still-refused.** `live-row` of a builder's PASS still needs the cards, the
  landed plan and the acceptance gate.
- **a-live-row-of-a-run-that-happened-is-not-refused-for-the-standing-save.** `live-row` calls
  `report_cards.live_gate(..., records_run=True)`: the standing-save reason (a live scene read would build a fresh
  map) stays where a scene read starts (`range_live.py`), never at a row that records a run already made.
- **a-change-the-check-reads-owes-it-again.** An OWNER row stands over the kind reading, the earlier-FAIL count and the
  scene verdict ledger (`conductor_assert.overrules_reading`, read by `read_ingame_exit`, `ingame_to_run`, the
  walk-owed reader and overmeasure) only until a change touches what the check reads.
- **an-owner-fail-holds-the-check.** An OWNER FAIL row reads as a MOD failure of the check at Stage 6 exit.
- **dry-run-writes-nothing-and-prints-the-row.** `--dry-run` prints the row and the file it would join; it writes
  nothing.
- **a-check-with-no-row-is-refused-with-a-repair-line.** A ruling follows a run: a check with no row is refused with a
  `REPAIR:` line.

## Proof on the real record

`owner-row --dry-run` on Pyrelands `sc_grass_regreens`, on visit 6's rows as they stood before commit dc323d717f, prints
the row that commit wrote by hand, field for field, except: `at` (the write time), `by` (the hand row's free text),
`note` (the hand row's measured prose; the verb's note says the row is his ruling and keeps the run's note after it) and
the new `overrules` field.

Offline simulation: yes. Every promise reads rows in a throwaway git repository; no game is needed.
