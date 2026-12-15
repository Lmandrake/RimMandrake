# Brief: every prose requirement names the program that enforces it, or is listed as an unenforced fault

The user's ruling of 2026-12-14, word for word: "Any prose requirement that doesn't have a Python checker to enforce
it should count as an unenforced fault and be repaired. This is why stuff is happening alright, and I'm seeing things
like this in the AIMAF project at work as well. All agentic pipelines need these programmatic checks if they are to
be trusted. It's just part of it. Hard lesson learned."

Today's cases (each MEASURED, pages in `design/RimMandrake/`): saved test maps were rebuilt on every change though a
design said to keep them (`quiet_scan_of_saved_maps_2026-12-14.md`); the quiet-map tools exist but a test script may
skip them and no judge reads them; a judge refused for a colour no bar states (`judge_pedantry_scan_2026-12-14.md`);
the Conductor's promises sat in direct lines that no program lists (`rulings_audit_2026-12-14.md`);
`waste_scan_2026-12-14.md`. Runs are at work now on the quiet reading, the judge's standard, direct lines and the
capture of his words: cite them, do not repeat them, and do not edit their files.

Read first: root `CLAUDE.md`, `infrastructure/agents/CHARTER.md`, `design/RimMandrake/standing_rulings.md`,
`design/RimMandrake/delegation_policy.md`, `GUIDING_PRINCIPLES.md`, `CODE_REVIEW_STANDARD.md`, the role texts in
`src/RimMandrake/rimflow/roles/`, `src/RimMandrake/Utils/code_review_status.py` (how a boundary page ties a promise to
a test), `.claude/hooks/`, `pipeline_tests.d/`, `skills/clone-landing-commits/SKILL.md`,
`~/.claude/skills/mutate-your-checker/SKILL.md`, `skills/efficient-subagents/SKILL.md`.

1. **Census.** List every requirement in those rule files and role texts: one row each with the file, the heading,
   the requirement in one line, and its class: ENFORCED (name the program, hook, gate or test that fails when the
   rule is broken, with file and function; a program that only prints advice is not enforcement), PARTLY (what part
   has no check), UNENFORCED, or JUDGMENT (a rule of taste or design that no program can decide; say why in one
   line). Use Sonnet subagents, one per file, each writing its table to a file. Prove a sample of 20 ENFORCED rows
   by planting the violation in a scratch clone and seeing the check go red; report how many did.
2. **Rank the UNENFORCED and PARTLY rows by harm**: what breaks and how often it has (cite a run, a page or a
   commit where it did; `no known case` is allowed).
3. **Repair in this run, test first with a planted fault,** the ten rows of most harm whose checker is small and
   known. For each: the check, where it runs (a hook, the publish door on touched files only, a launch check, a gate),
   and the red-then-green evidence. A checker must be cheap: it runs only when what it reads changed.
4. **Keep it true.** One program, `rule_enforcement.py check`, run at `./publish` when a rule file changes: a new or
   changed requirement must carry `Enforced by: <program>` or `Enforcement: none, <reason>` (JUDGMENT) in the
   full-text file, and the named program must exist. Rows with neither are printed as UNENFORCED FAULT and counted;
   the count may not rise. It pins no wording, heading or size of any rule file.
5. Add the rule to `standing_rulings.md` and one line with a pointer in the root `CLAUDE.md` under "When you write
   or review code". His words go in the commit message.
Page: `design/RimMandrake/rule_enforcement_census_2026-12-14.md`, skeleton first, then each section as it completes:
the counts per class at the top, then the UNENFORCED list ranked, then what was repaired, then what is left with the
size of each repair. Land with `./publish`; then `fresh_reader.py read --fix <sha> <path>...`. RESULT lines.
