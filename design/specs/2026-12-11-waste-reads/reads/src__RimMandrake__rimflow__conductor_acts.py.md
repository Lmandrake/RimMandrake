# Whole waste read: conductor_acts.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 132.
Read all 218 lines (10,352 bytes) at origin/main `51d640017556f3a756112b15cec0214565a61521` on
2026-12-16 at about 08:50 PST, by detached waste worker w8 on the Work Desktop (macOS). Source SHA256:
`e47ff519a76eabbdbf88670aa2750edf5d2c64c5de766729729efc3ae1009453`.

## Before the read

`git pull --rebase` succeeded; the file exists. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3630`, dated 2026-12-07, before the rule date, so the
read was owed. No reads/ report covered this file. The file's newest commit is
`8398d57adfcc085cbe7dc4371c9c30450375dd9a` (2026-12-07, the sixth kept act). The boundary page
`design/specs/2026-11-19-conductor-acts/boundary.md` carries a flag (`flags/OUTSIDE_REVIEWER.jsonl:61`); this read
does not clear it.

## Recurring callers

The queue's timer chain is `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py return --all`
-> `cli.py` (a `note` subprocess) -> `conductor_acts.py`. On that path `cli.py` imports the module at start and calls
`cli_gate`/`tagged` only for a `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS` write;
`detached_helper.py` passes no such ruling, so the timer pays the import alone. Other callers, all one call per
act or per event: `model.his_or_conductor` (ledger fold, one `is_conductor_event` per event citing the ruling),
`refresh.py`, `broadcast.py`, `shortfall.py`, `owner_queue.py` (`lock_problem`), `to_his_eye.py`, and `cli.py`'s
bridge-hold cut (`check("owner bridge hold")`).

## Measured findings

- **Import cost on the timer path, no finding.** `python3 -X importtime -c "import rimflow.cli"`: 
  `rimflow.conductor_acts` self time 706 us of a 60-72 ms cli import. Standalone it is 10-11 ms cumulative, of which
  `subprocess` is about 7 ms and is shared with cli.py. The module reads no file and starts no process at import.
- **The fold's per-event check, no finding.** All 442 ledger events (of 109,299 lines in
  `infrastructure/state/ledger/events/*.jsonl`) that contain the ruling's name were passed to `is_conductor_event`:
  341 true, 101 refused ("the event does not cite ..."), 4.22 ms total. Each call is pure regex and dict work; no
  store read, no subprocess.
- **`digest_note`, no finding.** One `cli.py note` subprocess per recorded act, which is the act's ledger record
  itself; it runs from hand-run or Conductor-run commands, never from a loop over a store.

## Other categories

- **Two deciders, listed, not fixed.** `maturation_hands._has_conductor_reason` re-counts words with its own code
  ("matching conductor_acts.MIN_WORDS", `CONDUCTOR_MIN_WORDS = 4` at `maturation_hands.py:75`). The answers differ
  on `"delegated: conductor act: ok"`: `conductor_acts.why_problem` refuses it (1 word after the tag),
  `_has_conductor_reason` accepts it (it trusts the prefix). Measured by calling both. The fold lives in
  `maturation_hands.py`, outside this file, and making it call `why_problem` changes which hand acts the fold
  accepts, so it changes what a check reads: not a small fix here. `model.CONDUCTOR_RULING` repeats `RULING` as a
  constant to avoid an import cycle (`model.py:2818`); the same string, polish.
- **Dead code, polish.** The `kept` sub-command has no caller in `src/`, `design/`, `infrastructure/` or `skills/`
  except this file's own docstring (grep); it is a documented hand-run listing, so it is kept. Every other function
  has a reached caller (grep above). `MINDFUL`'s text values are read only by the selftest; the keys are used by
  `check`.
- **Growth, none.** The module appends nothing. **Stale requirement, none.** All six kept acts and four mindful acts
  are current in `design/RimMandrake/delegation_policy.md` and the 2026-12-07 faction ruling.

## Tests

`python3 src/RimMandrake/rimflow/selftest_conductor_acts.py`: ALL PASS. No code changed, so no before/after pair
and no fresh read is owed.

## NOT READ

The live Linux timer (`systemctl`, enabled state, firing cadence) could not be looked at from macOS: COULD NOT LOOK.
The `cli.py` and `maturation_hands.py` bodies beyond the call sites cited were not read whole.
