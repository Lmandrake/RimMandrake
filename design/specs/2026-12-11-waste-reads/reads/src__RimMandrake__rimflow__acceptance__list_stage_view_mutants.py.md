# Whole waste read: acceptance/list_stage_view_mutants.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 301.
Read all 138 lines (9,738 bytes) at origin/main `856c77433af8d7fb123228499264830f95a8b6e3` on 2026-12-16, by
detached waste worker w10 on the Work Desktop (macOS). Light pass (owner card 2026-12-16: finish at lower
cost). Source SHA256: `1117cf22399af651ab7de6cf6a27109090805059cbafd198360e9c99a70b8578`. No code changed.

## Before the read

The file existed at origin/main; newest commit `bbc412458d` (anchor repair, 2026-11-28). The newest clean
record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1207` (2026-12-03, same sha256 as read),
before 2026-12-11. No `reads/` report under this ticket covers this file.

## No recurring caller

Repo-wide grep for `list_stage_view_mutants` under `src/` and `infrastructure/*/` finds only its own
`pipeline_files` glob record (`src/RimMandrake/Utils/pipeline_tests.d/pipeline_files/rimflow.acceptance.list_stage_view_mutants.py.json`,
display-only) and ledger/code-review history. No `pipeline_tests.d/tests/` record runs it, no import, no
timer, no systemd/launchd job, no `queue.json` `timer_chain` entry. Its one caller is a person or agent
running the documented command by hand — the same shape as the sibling `list_shape_mutants.py` (position
285, same ticket).

## Findings

- **Anchor rot, listed, not fixed.** Of 30 mutants, 29 anchors still match exactly once against current
  source; 1 ("his question is not escaped in html", key `OQ`) is NOT APPLIED — `owner_queue.py:555` now
  reads `e(" ".join(str(x["q"]).split())[:130])`, not the old `e(x["q"][:130])`. Escaping itself is unchanged
  (`e = H.escape` still wraps the call); only the intermediate expression changed, so this is anchor drift,
  not a live gap in the escaping. Re-anchoring changes what the check reads, which is out of scope for a
  behaviour-preserving dead-code fix under the light-pass rule. Not significant under §Waste and rot (no
  timer, landing or launch path reads this file).
- **Dead code: none.** Every key in `F` (6), `T` (5), and every value list in `CHECKS` is used: `F` keys all
  appear as a mutant's `fk`; `T` keys all appear via some `CHECKS[fk]` tuple (checked programmatically).
  All four imports (`hashlib`, `os`, `subprocess`, `sys`) are used in the body.
- **Two deciders, growth with no bound: none found.** Files are restored per-mutant and in `finally`, proven
  byte-for-byte by sha256 at the end; no cache or store grows across runs.

## Tests

No change, so one reading. Full run (`python3 src/RimMandrake/rimflow/acceptance/list_stage_view_mutants.py`,
58 s): controls green (5 checks), 29 of 30 mutants caught, files restored byte for byte, exit 1 (the one
NOT APPLIED anchor, pre-existing and unrelated to this read).

## NOT READ

`list_pipeline.py`, `list_dispatch.py`, `no_home.py`, `owner_queue.py`, `maturation_nonmod.py`,
`probe_his_words.py` and the five `T`-side selftests/acceptance scripts (only grepped and anchor-counted, not
read whole). Whether re-anchoring the one rotted mutant would still be caught by `selftest_owner_one_view.py`:
not measured.
