# Waste and rot: `src/RimMandrake/rimflow/rerun_relation.py` (the change relation)

Queue position 1 of [queue.json](../queue.json) (flagged by the older review,
`infrastructure/state/code_review/flags/BENCH.jsonl:140`). Read whole (3,065 lines at origin/main `536c0c2f3c`) on
2026-12-16 against `src/RimMandrake/rimflow/roles/code_review.md` §Waste and rot, by ticket
`RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

Before the read: no review record or flag for the file after 2026-12-11; no running `rm-*` unit names it
(`systemctl --user list-units --state=running 'rm-*'`, 00:10 PST); last commit on it `d36ec7324a` (2026-12-14).

## Callers

`relate()` is called at 9 sites in 7 files: `build_match.py` (the in-game build match), `maturation.py` (4 sites),
`conductor_assert.py`, `judge_beside.py`, `overmeasure.py`, `raid_pause.py`, `tweak.py`. Timer caller: the dispatch
tick (`maturation_dispatch.py` through `build_match.py` and `maturation.py`). The answer is kept between processes in
`.git/rm_relate/` (dispatch clone: 1,089 answer files, 35 MB; `.git/rm_relate_blobs/`: 2,665 parses, 45 MB; both
pruned at 3 days, so bounded).

## Measured

A cold relation of GimmeSomeSlack's 234 in-game checks (`RM_RELATE_DISK=0`, rows from `build_match.carried_rows`):
39.4 s wall and 334 MB peak under cProfile. Unprofiled, 18.1 s, of which `Relation.undeclared` took 7.4 s.

| function | calls | cumulative s (profiled) |
|---|---|---|
| `Relation.part_hits` | 11,397 (2,581 from `_touches`, 8,816 from `undeclared`) | 19.3 |
| `Relation.undeclared` | 7 (one per old commit) | 14.7 |
| `Relation._part_words` | 11,397 | 9.9 |
| `py_reach` | 360 | 4.7 |

Probe: `rr_undeclared_probe.py` and `rr_parthits_compare2.py` (scratch scripts of the job, not kept in the repo).

## Findings

### wasteful: one part reading made again for each check and each asker (FIXED)

`part_hits(tid, f, o)` depends on the check only through its declaration (`_decl_key`), yet it was computed once per
check in `_touches` and again per check in `undeclared`. Of the 11,397 calls, 5,873 repeated an earlier
(declaration, file, old commit): 4,542 of 8,816 in `undeclared`, 1,331 of 2,581 in `_touches`.

Fix in the file: `part_hits` keeps its reading in `Relation._py` under `("parthits", declaration, file, old commit)`;
`drop(old)` forgets it with the commit. Test first: `selftest_rerun_relation.py::t_part_hits_are_read_once_per_declaration`
(new promise `part-hits-are-read-once-per-declaration` on `design/specs/2026-11-21-rerun-only-related/boundary.md`):
12 readings on the code before (red), 4 after (green). On the real GimmeSomeSlack input the answers before and after are
identical (whole JSON compared), readings 11,397 → 5,524, wall 20.2 s → 17.1 to 17.7 s (runs ordered after, before,
after, so the order does not favour the fix).

### dead: `head_sha(root, runner)` (FIXED)

`git grep -n -E "\.head_sha\b|import .*head_sha"` over the repo finds no caller; the other `head_sha` is `cli.py`'s
own function. Deleted (2 lines). The 268 checks of `selftest_rerun_relation.py` stay green.

### wasteful: every caller pays for `undeclared`, one reads it (RETURNED, fix: null)

`relate()` always lists the changed files and members no check declares. Of the 9 call sites, only `build_match.py`
reads `undeclared` (`grep -c undeclared` per caller: `conductor_assert.py`, `judge_beside.py`, `overmeasure.py`,
`raid_pause.py`, `tweak.py` 0; `maturation.py`'s 4 matches are its own `undeclared_stops`, a different fact). Cost:
7.4 s of an 18.1 s cold GimmeSomeSlack relation before the fix above; after it, `undeclared` mostly reuses
`_touches`' part readings, and its remaining cost was not measured separately. Smallest change: `relate(...,
undeclared=True)`; the 8 callers that discard it pass `False`; the flag joins `_inputs_hash`. The fix changes the
callers, so it does not stay in this file.

### polish

- `CS_SPACE` and `CS_LABEL`: three `re.compile(r"\s*")` and one label pattern were compiled inside the C# parser's loops
  (2,885,858 `re._compile` lookups, 1.0 s of the 39.4 s profiled run). Hoisted to module constants in this change.
- `main()` builds a second `Relation` for the count of checks that name no C# member: a hand-run CLI, a few times a
  day at most. Left as is.
- `Relation._renamed` reads `check_aliases.json` again for each changed JSON file of each check. No measured cost: JSON
  changes in a mod's declared paths are rare.
