# BOUNDARY: every changed requirement names the program that enforces it, Design Version 0.1.0

Line: `RIMMANDRAKE_CENSUS_EVERY_PROSE_RULE_AGAINST_THE_PROGRAM_THAT`, written 2026-12-14. Brief: `brief.md` beside this
page. Census and ranking: `design/RimMandrake/rule_enforcement_census_2026-12-14.md`.

Code: `src/RimMandrake/Utils/rule_enforcement.py` (all of it), `src/RimMandrake/Utils/rule_enforcement_baseline.json`
(the standing faults). Tests: `src/RimMandrake/Utils/selftest_rule_enforcement.py`, each `t_` function one promise by
name. Where it runs: a row of `src/RimMandrake/Utils/publish_tree_checks.json` (`rule_enforcement.py check`), selected
only when a rule file, the baseline or the program changes; and the nightly door set on `main`.

Offline simulation: yes. The check is a pure function of the files of a tree and, for the baseline's growth, of one
earlier commit's baseline; the tests build throwaway git repos with rule files and run the real command.

## The commands

    python3 src/RimMandrake/Utils/rule_enforcement.py check [--base REV]   exit 0 no new fault, 1 a fault, 3 could not look
    python3 src/RimMandrake/Utils/rule_enforcement.py list                 every section with no marker, one line each
    python3 src/RimMandrake/Utils/rule_enforcement.py baseline             rewrite the baseline from this tree (drops
                                                                           repaired sections; `check` refuses a gain)

A rule file is one of the files in `RULE_FILES` of the program: the full-text rule files (`standing_rulings.md`,
`delegation_policy.md`, `biome_rulings.md`, `CHARTER.md`, `GUIDING_PRINCIPLES.md`, `CODE_REVIEW_STANDARD.md`) and the
role texts (`src/RimMandrake/rimflow/roles/*.md`). The root `CLAUDE.md` holds pointers only and is not read.

A section is one `## ` heading with everything under it, its `### ` subsections included, up to the next `## ` heading
(headings inside a fenced code block do not count). A file with no `## ` heading is one section. The text before the
first `## ` heading is not a section.

A section is marked when it holds a line with `Enforced by:` that names at least one program in backticks, every named
path existing in the tree (a `path::function` or `path §part` is read as `path`), or a line
`Enforcement: none, <reason>` with a reason. A `Checked by:` line is not a marker: it is the claim the census found false
in many sections.

## ACCEPTS (the only inputs this is built for)

- **a-tree-of-this-repo.** A checkout whose root holds the rule files that exist (a missing rule file is skipped).
- **a-git-base-for-the-growth-check.** `--base REV`, else `git merge-base HEAD origin/main` in that checkout.

## PROMISES

- **an-unmarked-section-not-in-the-baseline-is-refused.** A section with no marker whose file, heading and text are not
  an entry of the baseline prints `UNENFORCED FAULT <file> § <heading>` with its repair, and `check` exits 1. A new
  section and a changed standing section are both such sections, so a new or changed requirement must carry a marker.
- **a-standing-fault-is-counted-not-refused.** A section with no marker that is an entry of the baseline (same file,
  heading and text) is counted on the count line and refuses nothing.
- **a-named-program-must-exist.** An `Enforced by:` line that names no program, or names a path that does not exist,
  prints `FAULT` with the path and `check` exits 1.
- **a-marker-is-a-line-of-its-own.** A marker line starts with its label, after an optional list bullet and bold
  (`- **Enforced by:** ...`). A mention of `Enforced by:` inside a sentence is prose: neither a marker nor a fault of one.
  A program named with no folder is looked for at the root, in `src/RimMandrake/Utils/`, `src/RimMandrake/rimflow/` and
  `.claude/hooks/`.
- **enforcement-none-needs-a-reason.** `Enforcement: none,` with no reason after it is not a marker.
- **the-baseline-may-not-gain.** When a base is readable, a baseline entry that the base's baseline did not hold makes
  `check` exit 1; so the count of unmarked sections can fall and never rise. With no readable base this part prints
  `baseline growth: COULD NOT LOOK (<why>)` and the rest of the check still decides.
- **no-wording-heading-or-size-is-pinned.** Any wording, any heading and any length of a section pass when the section
  carries a marker; a renamed heading is a new section and needs a marker, never a fixed name.
- **a-missing-baseline-could-not-look.** An unreadable or malformed baseline exits 3 with the cause; it is never read
  as zero standing faults.
- **baseline-keeps-only-the-unmarked.** `baseline` writes exactly the unmarked sections of the tree, so a section given a
  marker leaves it.

## DOES NOT SURVIVE (not promised)

- **a-marker-that-names-a-program-that-does-not-enforce.** The check reads that the program exists, never that it
  refuses; the census page proves a sample of named programs by a planted fault.
- **a-deleted-program-on-a-landing-that-touches-no-rule-file.** The door selects this check only on a rule-file change,
  so a program deleted alone goes red at the nightly door set on `main`, not at its own landing.
- **a-requirement-split-below-a-section.** The unit is the `## ` section; one marker covers every requirement in it.

## LIMITS

None. The check has no cap, wait or retry.
