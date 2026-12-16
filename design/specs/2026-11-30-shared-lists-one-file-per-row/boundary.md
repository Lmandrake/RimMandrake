# Boundary: the two shared lists hold one file per row

Code: `src/RimMandrake/Utils/shared_lists.py`. Data: `src/RimMandrake/Utils/pipeline_tests.d/` and
`src/RimMandrake/Utils/boundary_pages.d/`. Tests: each promise has a test of its name in
`src/RimMandrake/Utils/selftest_shared_lists.py`. Item: `RIMMANDRAKE_SPLIT_SHARED_LISTS_ONE_FILE_PER_ROW`.

The failure: two writers that each add a row to one shared JSON list touch the same lines, and the second landing
stops on a merge conflict. Measured: 14 conflicts on boundary_check.py's page table and 5 on `pipeline_tests.json` in 7
days (`design/specs/2026-11-29-one-control-store/census.md`, table 4), and one more on `boundary_pages.json` on
2026-11-30, after 838 s of tests. With one file per row, two writers that add two different rows add two different
files, and git merges them with no conflict. Two writers that add the same row still meet as one add/add conflict, as
they should.

Offline simulation: no. This code is no state machine. The tests run the real reader and writer on real folders, and
the real `git merge` on two branches that each add one row.

## The layout

- `pipeline_tests.d/_config.json`: every key of the list that is not a row (`_doc`, `nightly`, `timeout_s`,
  `_timeout_s`, `live_excluded`).
- `pipeline_tests.d/tests/<name>.json`: one test row (`test`, `seconds`, `inputs`, `any_change`, `args`, `_why`).
- `pipeline_tests.d/pipeline_files/<name>.json`: one pipeline file glob, `{"glob": "<glob>"}`.
- `boundary_pages.d/_config.json`: the prose (`_doc`).
- `boundary_pages.d/<name>.json`: one page row, `{"page": "<page>", "tests": "<tests file>"}`.
- `<name>` is `row_name(<the row's key>)`: the key with `src/RimMandrake/` or `design/specs/` taken off its front,
  each `/` written as `.`, and each character that a Windows file name cannot hold written as `_` with a short hash
  of the whole key after it. The `add` commands write the name; a reader takes any `.json` name.

## ACCEPTS (the only inputs this is built for)

- **a-root-with-the-folders.** A repo root or a checkout of one, with the two folders in it, or without them (a test
  fixture with no list).
- **a-git-tree.** A commit or tree that `git ls-tree` and `git cat-file` can read, for land.sh's landing tree.

## DOES NOT SURVIVE (not promised)

- **a-hand-renamed-row.** A row file whose name is not `row_name` of its key still reads. Two writers that then add
  the same row under two names make two files, and the reader refuses the pair as a twin (below), at the next read.

## LIMITS

- None of its own. The git calls of `read_pipeline_tests_at` run under the caller's limits.

## PROMISES (each one is owed a test of the same name)

- **the-folder-reads-as-the-old-list.** `read_pipeline_tests(root)` returns the same dict that the one JSON file
  gave: the config keys, `tests` as a list of rows and `pipeline_files` as a list of globs, each sorted by row file
  name. `read_boundary_pages(root)` returns `{page: tests file}`. A folder that is absent reads as None.
- **a-bad-row-is-unreadable.** A row file that does not parse, is not an object, lacks its key or has a key that is
  not a non-empty string, and two row files with one key, raise `Unreadable` with the file named. A reader never
  skips such a row.
- **the-retired-file-is-refused.** When `pipeline_tests.json` or `boundary_pages.json` exists beside its folder (a
  branch from before the split), the reader raises `Unreadable` and names the folder that holds the rows now.
- **two-writers-of-two-rows-merge-clean.** Two branches that each add one row with the `add` commands merge with
  no conflict, and the merged folder reads with both rows. Two branches that add the same row conflict.
- **write-then-read-is-equal.** `write_pipeline_tests(root, cfg)` and `write_boundary_pages(root, pages)` write the
  folders so that the reader returns `cfg` and `pages` again (rows in file-name order).
- **the-git-tree-reads-as-the-checkout.** `read_pipeline_tests_at(git, rev)` returns, for a committed tree, what
  `read_pipeline_tests` returns on its checkout, and None when the tree has no folder.
- **the-git-tree-reads-in-two-git-calls.** `read_pipeline_tests_at` reads a committed tree of many rows with one
  `git ls-tree` and one `git show` (more only when the argument list passes `SHOW_ARG_BYTES`), not one `git show`
  per row, and returns what the checkout reads. A row whose text git changes (CRLF) is read alone and still reads
  as its checkout; an empty committed row is `Unreadable`, named.
- **the-digest-moves-with-each-row.** `digest(root, folder)` changes when a row is added, changed or removed, and is
  the same for equal folders.

Later lists beside this page: `polish.md` (none yet); `next_version.md` (none yet).
