# Whole waste read: selftest_pre_design_concepts.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 273.
Read all 230 lines (11,580 bytes) at origin/main `956716fea0f0afe160a236901030c160a512e579` on
2026-12-16 at about 11:05 PST, on the Work Desktop (macOS), by detached waste worker w11. Source SHA256:
`6da73e371106a1d97f7b874ef378c7b9a211891002259c3061fc94053765421a`.

## Before the read

`git pull --rebase` succeeded and the source matched origin/main. The source's newest commit was
`f8546cee1b56f1619d3c12f0c22724e4caaf183c`. The only clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1454` (2026-12-05, cleanCount 1, same SHA256). That record
is older than 2026-12-11, so the read was still owed. No reads/ report covered the file. The queue row marks the file
not flagged, with no timer chain.

## Recurring callers

- No timer runs the file: the queue's timer chain is empty, and no `.timer` or `.service` names it.
- Landing path: `src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_pre_design_concepts.py.json` marks the
  test `any_change` with inputs `pre_design_concepts.py`, `maturation_now.py`, `design/pre_design_concepts/*.md` and
  the boundary page. `publish.py:2195` and `land_door.py:31` run it at `./publish` when a change touches one of them.
  Since 2026-12-02, 56 commits touched those inputs (`git log --since=2026-12-02 --format=%h -- <inputs> | sort -u`);
  `maturation_now.py` alone had 43. So the test is on a landing path, and its cost counts.

## Measurements

Taken in this clone against the live store `design/pre_design_concepts/` (13 entries, 252 KB). The measuring script
imports the selftest, wraps `subprocess.run`, counts each child by program and verb, and times each with
`time.perf_counter`.

- Whole run: 21.02 s wall, rc 0, `ALL 6 PASS`, 17 child Python starts.
- `maturation_now.py --root … --no-live --print`: 6 calls, 14.62 s (70% of the run). One for the real-store copy,
  one after the planted concepts, three for the unreadable-store cases and one for the empty store.
- `pre_design_concepts.py`: `check` 4 calls 1.74 s, `due` 2 calls 1.01 s, `offered` 5 calls 3.32 s.
- `python3 -X importtime`: 9.4 ms cumulative for `pre_design_concepts`.
- The test copies the real store into a temp root three times (252 KB each) and removes each copy in `finally`.

## Findings

No significant finding. Each item below has its count; none is a Problem.

- **Six whole page builds per landing run, wasteful, listed.** The six `maturation_now.py` builds cost 14.62 s of the
  21.02 s run, and each one builds the whole page to read one line. Each build tests a different store state (real,
  planted, three unreadable causes, empty), so no build repeats another's work. Reading the line from an in-process call
  instead of the printed page would change what the check reads (the page itself), so by the brief this is not a small
  fix. No fix was made.
- **Declared seconds below the measured run, polish.** The pipeline-test record declares `"seconds": 10`; the measured
  run is 21.02 s. The only reader of `seconds` found is `publish.py:1687`, and that reads it only for `form: true`
  checks, which this record is not. The number decides nothing today. The record is outside this file's read.
- **Growth with no bound: none.** The test writes only into `tempfile.mkdtemp` roots and removes each in `finally`.
  `P.sweep` writes `log.md` into a temp `uncreated_storage/conductor`, removed with its root.
- **Dead code: none found.** Each helper has a caller: `lib`, `run`, `concept`, `tmp_root`, `page`, `page_line` and
  all six tests in `main` (grep over the file). `concept`'s `kind` argument is passed positionally once (`gone.md`).
- **Two deciders of one fact: none found.** `page_line` parses the page's printed line; it does not recompute the count,
  which comes from `P.read_store`.
- **Stale requirement: none found.** The CHARTER check reads a current route (`design/pre_design_concepts/` is in
  `infrastructure/agents/CHARTER.md`).

## Tests

Before and after (no code changed): `python3 src/RimMandrake/Utils/selftest_pre_design_concepts.py` gave `ALL 6 PASS`
(rc 0), 21.02 s.

## NOT READ

- `./publish` on the Linux seat: COULD NOT LOOK from macOS. How many landings ran this test was not measured; the 56
  commits are a count of input changes, not of test runs.
- `maturation_now.py` and `pre_design_concepts.py` themselves are outside this read; `pre_design_concepts.py` has its
  own report (`src__RimMandrake__Utils__pre_design_concepts.py.md`).
