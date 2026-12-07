# Boundary: tagged code-review records commit without helper collisions, Design Version 0.1.0

Item `RIMMANDRAKE_SHARD_CODE_REVIEW_MARKS_SO_HELPERS_STOP_COLLIDING`, 2026-12-07. The fault:
`infrastructure/state/code_review/<SEAT>.jsonl` (and `flags/<SEAT>.jsonl`) is one shared append-only file per seat, so
parallel helpers running in the same clone write mark-clean lines into the same file and neither can commit its own
marks without sweeping the other's lines (pathspec commit takes the whole working-tree file, and staging into the
shared index is refused by the blanket-stage hook).

Code: `src/RimMandrake/Utils/code_review_status.py` (`cmd_mark_clean`, `cmd_reopen`, `cmd_flag`, `cmd_unflag`,
`cmd_commit`, `save`, `_record`).

Offline simulation: yes. The tests drive the real `code_review_status.py` CLI (`mark-clean`, `reopen`, `flag`,
`unflag`, `commit`) and `ledger_lint.py` against throwaway git repositories via `CODE_REVIEW_STATUS_ROOT`, simulating
two parallel helpers sharing one clone and one seat.

## ACCEPTS

- **a-tag.** `--tag <TAG>` on `mark-clean`, `reopen`, `flag`, `unflag` and `commit`, or the `CODE_REVIEW_TAG`
  environment variable when `--tag` is omitted. Must be non-empty after stripping whitespace.
- **a-commit-request.** `code_review_status.py commit [--tag <TAG>] (-m <MSG> | -F <FILE>) [--seat <SEAT>]` in a git
  repository with a resolved `HEAD`, where `<SEAT>` is valid (`[A-Za-z0-9_]+`, defaulting to `_seat()`).

## DOES NOT SURVIVE (not promised)

- **untagged-concurrent-records.** Records written without `--tag` or `CODE_REVIEW_TAG` carry no `tag` field and are
  never selected by `commit --tag`.
- **two-helpers-reusing-one-tag.** Two helpers that pass the same tag share ownership of that tag's uncommitted lines
  and commit them together.
- **an-unborn-branch.** A git repository with no `HEAD` commit yet is refused (exit 2); `mark-clean` already requires
  tracked, committed files.

## PROMISES (each one is owed a test of the same name)

- **parallel-helpers-commit-only-own-marks.** Two helpers write `mark-clean --tag` lines for one seat in the same
  clone; each commits with `code_review_status.py commit --tag <tag> -m <msg>`, and `git show` of each commit holds
  that helper's lines and none of the other's. Both commits pass `ledger_lint.py`, and `check --record` plus
  `review_identity.identity()` verify the committed marks.
- **out-of-order-commits-stay-clean.** When the second helper commits before the first helper (opposite of append
  order in `<SEAT>.jsonl`), each commit holds only its own lines and none of the other's, the first helper's
  uncommitted lines survive intact until it commits, and after both commit `git status --porcelain` is clean and
  `ledger_lint.py` passes.
- **shared-index-stays-untouched.** An unrelated file staged in the shared `.git/index` before `commit --tag` is
  neither included in the created commit nor unstaged from `.git/index`.
- **env-tag-marks-and-commits.** `CODE_REVIEW_TAG` stamps `"tag"` on `mark-clean`, `reopen`, `flag` and `unflag` and
  selects records in `commit` when `--tag` is omitted; an explicit `--tag` overrides `CODE_REVIEW_TAG`; omitting both
  writes no `"tag"` key.
- **flags-and-reopen-commit-by-tag.** `commit --tag` commits that helper's uncommitted tagged records across both
  `<SEAT>.jsonl` and `flags/<SEAT>.jsonl` (`mark-clean`, `reopen`, `flag`, `unflag`) in one commit while leaving
  another helper's records in both shards uncommitted.
- **refuses-missing-empty-or-torn-commit.** `commit` exits 2 and creates no commit when `--tag`/`CODE_REVIEW_TAG` is
  missing or blank, when no uncommitted record carries that tag (including re-committing an already-committed tag),
  when the message is empty, or when a shard's last line lacks a trailing newline. `mark-clean`, `reopen`, `flag` and
  `unflag` with a blank `--tag` exit 2 and write nothing.

## LIMITS

- **commit-head-retries.** Up to 5 compare-and-swap retries when `HEAD` moves concurrently between `rev-parse` and
  `update-ref` (`COMMIT_HEAD_RETRIES = 5`), and up to 10 retries at 0.2 s when updating the shard entry in a contended
  `.git/index` (`INDEX_LOCK_RETRIES = 10`). Danger: unbounded retries would loop forever if `HEAD` or `.git/index.lock`
  is stuck; refusing after the bound leaves no commit lost or overwritten.
