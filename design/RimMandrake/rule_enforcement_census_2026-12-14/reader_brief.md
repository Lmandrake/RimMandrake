# Census reader brief (one Sonnet reader per file or file group)

Repo: the clone `/home/mandrake/rm/runs/clones/RIMMANDRAKE_CENSUS_EVERY_PROSE_RULE_AGAINST_THE_PROGRAM_THAT.det`
(work only there, read-only except for your one output file). Do not commit, do not run `./publish`, do not launch
anything, do not edit any other file.

## Your job

List every requirement in your assigned file(s) (or line range): one row per requirement an agent or program must obey
(a "must", "never", "always", an imperative, a "X is Y" rule that constrains behaviour). Skip pure description,
history and pointers that state no requirement of their own. For each row, decide its class:

- **ENFORCED**: a program fails, refuses or goes red when the rule is broken, AND something runs that program without
  an agent choosing to (a hook registered in `.claude/settings.json`; a row of `src/RimMandrake/Utils/publish_tree_checks.json`
  or `src/RimMandrake/Utils/pipeline_tests.d/tests/*.json` that `./publish` runs; a guard inside the command that does the
  act, e.g. `rimflow` refusing a write, `detached_helper.py launch` refusing a launch, `publish.py` refusing a landing;
  a timer). Name the program as `path::function` and say what runs it. You must have READ the code path that refuses:
  quote the condition in a few words. A program that only prints advice, a warning, or a note is NOT enforcement.
- **PARTLY**: part of the rule is checked and part is not, or the check exists but nothing runs it (only by hand), or
  it only warns. Say exactly which part has no check.
- **UNENFORCED**: no program fails when the rule is broken. Before you write this, search: `grep -rn` the rule's key
  words and any program the rule names across `src/RimMandrake/Utils src/RimMandrake/rimflow .claude/hooks .claude/settings.json`.
  A `Checked by:` line in the rule files is a CLAIM to verify, not proof.
- **JUDGMENT**: a rule of taste or design that no program can decide (one line why).
- **DUP**: (root `CLAUDE.md` only) the line restates a requirement whose full text is in another file of the census;
  name that file and section and do not classify it again.

For each UNENFORCED or PARTLY row also give:
- **harm**: what breaks when the rule is broken, in one line;
- **case**: a known case where it was broken (a page in `design/RimMandrake/*2026-12-*.md`, a lesson in
  `infrastructure/state/lessons/`, a commit `git log --oneline -S'<words>'` or `--grep`), or `no known case`.
  Spend at most a few searches per row; `no known case` is allowed.
- **repair**: the checker that would enforce it (what it reads, what makes it red, where it would run: a hook, the
  publish door on touched files, a launch check, a gate) and its size: S (one small lint or guard on an input that
  already exists, under ~80 lines with its test), M (a new reading of state that exists), L (needs a new record or
  instrument, or the fact is not machine-readable today).

## Output

Write ONE markdown file at the path you are given, with exactly this table (one row per requirement, ids `<key>-01`, `<key>-02`, …):

| id | heading | requirement | class | enforcer (path::function — what runs it) | gap or why | harm | case | repair (size) |
|---|---|---|---|---|---|---|---|---|

Leave harm/case/repair as `-` for ENFORCED, JUDGMENT and DUP rows. Keep each cell to one line; no `|` inside cells.
Above the table write one line: `Source: <file(s)> at <git rev-parse --short HEAD>; rows: N; ENFORCED a, PARTLY b,
UNENFORCED c, JUDGMENT d, DUP e`.

Work efficiently: read your file(s) whole once; batch greps in one shell call with `;`. Do not read whole large
programs; grep for the refusing branch. Stop and write what you have at about 120k tokens of context. Your final
message is three lines: the output path, the counts line, and the three UNENFORCED/PARTLY rows you judge most harmful.
