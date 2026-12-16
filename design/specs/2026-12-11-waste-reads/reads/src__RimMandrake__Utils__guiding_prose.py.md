# Whole waste read: guiding_prose.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 29.
Read all 926 lines (queue record: 921 lines, 48,738 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617`
on 2026-12-16 between 07:00 and 07:20 PST, on the Work Desktop (macOS) by detached waste worker w1. Source SHA256
before the repair: `dbc413c33a4f1620a76273019f508abcac7eccc6e9eaf3e0c0c516280f6d9e59`; after:
`b4e5568646a4c58e46c8a3fb112b2877686120d636753f43d1ace210c2b56810`.

## Before the read

The newest clean record for this path is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` of
2026-12-02T20:09Z (the queue's `old_read`). The flag of 2026-12-04 in `infrastructure/state/code_review/flags/BENCH.jsonl`
remains debt. No `reads/` report and no clean record after 2026-12-11 covered the file, so the read was owed.
The source's newest commit was `0ad3082232`.

## Recurring callers

- **The landing.** `publish.py` calls `after_publish` after each `./publish` that changes guiding prose
  (`publish.py` near line 3891). The call runs `check_files` over every changed guiding file.
- **The launch.** `detached_helper.py` calls `before_launch` and `after_launch` on each `launch` (lines 2293 to 2315).
  The queue's timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → this file.
- **The daily timer.** `rm-guiding-prose.service` runs `guiding_prose.py recheck`. Each recheck makes one throwaway
  landing and two throwaway launches.
- **Writer checks.** `job_result.py check_free_text` (19 call sites in `job_result.py` and `handoff_record.py`) calls
  `check_text` once for each free-text field.

## Measured findings

- **Old texts parsed again for each new file, wasteful, fixed.** `check_files` called
  `changed_sentences(text, list(olds.values()))` once for each new file, and each call parsed every old text again.
  The measure: 22 real guiding files from `git ls-files`, with the first half of each file as its old text, run through
  `check_files(..., "publish")`. That landing made 506 `sentences()` calls (22 × 22 old + 22 new). After the repair, one
  set of old sentence keys is built per run (`old_keys`), and the same landing makes 44 calls. The time of one run fell
  from 0.74 s to 0.21 s. The result objects of old and new code are equal (49 faults, the same JSON). Test
  `t_old_texts_are_parsed_once_for_a_landing` failed with 12 parses for 6 texts on the old code, then passed with 6.
- **A brief masked again for each sentence, wasteful, fixed.** `program_faults` called
  `masked(section_text(..., whole=brief))` once for each sentence. In a brief (the `launch` and `brief` doors) the
  section is the whole text, so a brief of N sentences masked its whole text N times. `CLAUDE.md` read as a brief made 229
  `masked()` calls for 228 sentences and took 0.42 s. After the repair, each section's mask is held for the one call
  (a dict local to `program_faults`), and a brief is masked once. `CLAUDE.md` now takes 0.10 s. The results of old and new
  code were equal on 12 real guiding files read as briefs. Test `t_a_section_is_masked_once_for_its_sentences` failed with
  10 masks for 10 sentences on the old code, then passed with 1.

The two promises are on the page: `design/specs/2026-11-23-guiding-prose-check/boundary.md`, PROMISES,
**old-texts-are-parsed-once-for-a-landing** and **a-section-is-masked-once-for-its-sentences**
(`boundary_check.py`: promises covered 23 of 23). No cache or state is kept between calls.

## Findings below the evidence bar

- **Ledger scan for item ids, polish.** `Tree.item` reads every ledger shard (65,940,067 bytes in 20 files) once for
  each `Tree`. The scan took 0.07 to 0.10 s here. `check_files` builds one `Tree` per run, but `check_text` builds one for
  each call, so `job_result.py` pays for one scan per free-text field that holds a sentence. The number of fields that
  one `job_result.py check` reads was not measured, so no cost per day is claimed.
- **Run records, growth: NOT READ.** `record` appends one row to `runs.jsonl` for each landing and launch, and
  `after_launch` appends one key per sentence to `sent_brief_sentences.txt`. `before_launch` reads
  `returned_briefs.txt` whole, and `check_brief` reads `sent_brief_sentences.txt` whole on each launch. Nothing trims
  these files. The store lives in the Dispatcher's state dir (`doorbell.state_dir()` is
  `/mnt/d/ClaudeWork/rimmandrake/dispatcher`), which this Mac does not have. Size now and growth per day: COULD NOT LOOK
  (no `/mnt/d` on macOS). Ledger history and run records are not removed by this read.
- No dead-code, duplicate-decider or retired-requirement finding met the method's evidence bar. Every subcommand of
  `main` has a documented caller (the module docstring, `publish.py`, `detached_helper.py`, `rm-guiding-prose.service`,
  `refusal_contract.py` for `calibrate`).

## Tests before and after

- `python3 src/RimMandrake/Utils/selftest_guiding_prose.py`: PASS on unchanged origin/main (154 check lines, 26 s);
  with the two new tests only, the 2 new checks FAILED; after the repair PASS (158 check lines, 0 failures).
- `python3 src/RimMandrake/rimflow/selftest_brief_new.py`: ALL PASS (4) after the repair.
- `python3 src/RimMandrake/rimflow/selftest_job_result.py`: ALL PASS after the repair.
- `python3 src/RimMandrake/Utils/boundary_check.py design/specs/2026-11-23-guiding-prose-check/boundary.md --tests
  src/RimMandrake/Utils/selftest_guiding_prose.py`: promises covered 23 of 23.

## NOT READ

- The model reader's cost (`ask_model`). No model was called; the reader stays off in every test.
- The `recheck` doors' run time (a throwaway `publish.py` landing and two launches). These ran inside the selftest.
  Each was not timed by itself.
- The live run-record store on SteveDesktop: COULD NOT LOOK from this Mac.
- `rm-guiding-prose.timer` being enabled, and the branches that run in real use: not measured (no systemd on macOS).

## After the landing

The repair landed as `589329b0559f`. `fresh_reader.py read --fix 589329b0559f` on both code files printed "No paths need
a fresh read.": `flag_kind` reads both files as FLAGGED (`older`), and a FLAGGED file is not read again
(`src/RimMandrake/rimflow/roles/code_review.md`). `code_review_status.py check` reads `guiding_prose.py` DIRTY only
because `selftest_role_models_from_store.py` exits 1 (`seat_windows.conductor.model='us.anthropic.claude-opus-5-5'
breaks seat_windows.known_claude_models`). That test fails the same way with the source of origin/main `8db6ce42e2`
on this Mac, so the red is pre-existing and is not caused by this repair.
