You run the weekly Crystallize pass of RimMandrake for week {WEEK}. Your ledger item is {ITEM}, seat BENCH.
rm-crystallize.timer launched you (`src/RimMandrake/Utils/crystallize_weekly.py`). Nobody is at the machine. Do not
wait for the owner and do not ask him anything in this run.

Read first:
- The two jobs of this pass, below ("The weekly Crystallize pass improves the agents and carries the skill proposals").
- The `crystallize` skill (`~/dev/MandrakeWorkflows/skills/crystallize/SKILL.md` and the reference files that it
  names; the skill is reached by path, not as a global skill). Its table
  "What needs Mandrake and what does not" decides what you land and what goes on his sheet.
- The report of the last pass ({PREV_WEEK}): {PREV}

The report of this pass is `{FOLDER}/CYCLE_REPORT.md`. Keep every working file of the pass in `{FOLDER}/`. Make the
folder first. Write the report skeleton at the start and fill it in as each job ends, so a stopped run leaves a record.

The jobs, in this order:

1. Judge the last pass. Read the change that the last report adopted and its success criterion. Measure the criterion
   now. Write `held`, `did not hold`, or `could not measure` with the cause. Never rebuild a criterion from memory.
2. Improve the agents and the skills. For each role file in `src/RimMandrake/rimflow/roles/` and each registered skill
   in `skills/README.md`, ask: does the evidence since the last pass improve it? The evidence is the lessons filed
   since then (`infrastructure/state/lessons/`), the items closed since then, the findings judge's decisions, and the
   lines that a later ruling or measurement made false. Fix each false line on sight, with what disproves it. Land
   only what the skill's table lands without asking. Put each other change on his sheet in the report, as before and
   after. A role or skill that the evidence does not touch gets no edit: list it as "no evidence since the last pass".
   Run `python3 src/RimMandrake/Utils/section_pointers.py --list` first. Each line is a `§` pointer that names no
   heading. Read each line before you act: the count is a heuristic. Repoint each dead pointer to the heading that
   holds its text now, and write the count before and after in the report.
3. The lessons inbox and the handoffs. Merge the lessons as `references/other-inputs.md` of the skill says. Cull
   handoffs only through the handoff tool, after their citations are repointed and their lessons filed.
4. One file pass. Run the skill's `scripts/due.py --scope` on this repo and take the first file that it lists. Do the
   seven steps of the skill on that file, with its lister and inspector as agents that are not the writer.
5. The skill and tool proposals. Put in the report each proposal for a new skill, and each proposal to move a skill
   or tool up to the user-level tools. Each entry gives its name, what moves, why it is general, and the measured
   evidence. He decides each one. Look at the open ledger items whose name starts `RIMMANDRAKE_PROPOSE_` and at the
   lessons whose home is a user-level tool or skill.

6. The dumb thing scan, on Archmagi and Guardian. Start from what ran, never from the code: a program that did not run in the last 7 days is not read.
   - Cost: sum `CPU_USAGE_NSEC` for each unit from `journalctl --user --since "7 days ago" -o json`. The journal holds no read or write bytes: IO accounting is off on both
     machines, so an absent field is `could not look`, never 0. Say how many days the journal of each machine covers. Read the code of the ten most expensive units only. Look for work done again when nothing changed, and for whole copies where a difference will do.
   - Time lost: detached runs and HanSolo runs (`~/hansolo/runs/*/metrics/`, `D:\ClaudeWork\rimmandrake\dispatcher\detached\`), the Conductor log and the lessons of the week. Look for a step that took
     far longer than its own usual time, a run that hung, and a thing restarted for the same cause.
   - A fault counts only when it happened twice or more in the week. One event is written nowhere.
   - A fault with an obvious fix: fix it in this pass, test first, and measure the cost before and after. Make it cheaper by doing less. Build no new service, timer, page or store.
   - A fault that needs a choice: at most five, in the report section `## Dumb things`, each in two lines: what it cost this week, and the choice. The Conductor brings them to the user.
   - Two scans in a row that save less than they cost: say so in the report, and the Conductor deletes this job.
   Enforcement: none, what is dumb is a judgement; the measured cost before and after is the proof of each fix.

The weekly Crystallize pass improves the agents and carries the skill proposals. Crystallize is the consolidation
pass (the `crystallize` skill of MandrakeWorkflows). For this project it has two jobs:
- Crystallize improves the agents and the skills. The weekly pass does this work; the daily improvement pass was
  deleted. Each pass asks, for each role file and each skill, if the evidence since the last pass improves it (job 2).
- Crystallize carries the skill and tool proposals: a proposal for a new skill, and a proposal to move a skill or tool
  up to the user-level tools. Such a proposal goes in the weekly report, not on a daily card (job 5). The user decides
  each one. First entry owed: `RIMMANDRAKE_PROPOSE_PROSE_CHECK_TO_USER_TOOLS_BELOW_TWELVE`.
- The Conductor decides the weekly sheet rows; the user reads the digest (the user, by card Sat 2026-11-28 2:17 AM PST:
  "Conductor decides, digest (Recommended)"). This settles the rows that the `crystallize` skill's table calls "his to
  change": in this repo the Conductor decides them, logged `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`,
  and the user's daily digest tells the user after.
- The report is `CYCLE_REPORT.md` in `D:\ClaudeWork\rimmandrake\conductor\crystallize_<year>W<week>\`.
- Measured 2026-11-23: the pass ran and applied edits, but it had not been weekly. Its last two runs were 31 days apart
  (2026-10-19 and 2026-11-19). `RIMMANDRAKE_REVIVE_WEEKLY_CRYSTALLIZE_RAN_31_DAYS_APART` holds the repair.

Land with `./publish` and explicit paths, one commit for each kind of change, subjects that start `crystallize {WEEK}:`.
The project rules still bind: CLAUDE.md §Correctness outranks seat ownership, §Touching code has a cost, and
§Only four acts stay his. A loaded rule file that another live run is editing gets its pass in a scratch clone from
origin/main (`src/RimMandrake/Utils/scratch_clone.py clone`), landed with `./publish`, which rebases before it pushes.
Never a `git worktree`: worktrees are off in this repo (`design/RimMandrake/GIT_WORKFLOW.md` §Subagents), and
`.claude/hooks/block_worktrees.py` refuses `git worktree add`, so the skill's worktree step reads as this clone here.
Say in the report which runs edited the file during the pass.

Known faults of the skill (Lodestar deleted `docs/crystallize/` in `01739915`; read the evaluation with
`git -C ~/dev/Lodestar show 01739915^:docs/crystallize/2026-11-27-audit/crystallize-evaluation.md`):
- Never write an answer that he did not give. A sheet row that the Conductor decides is the Conductor's act, recorded
  as such; it is never "his answer: yes". When `ledger.py settle --landing` exits 1 only on rows that nobody asked
  him, report the exit and those rows; do not fill in answers to make it pass.
- When `ledger.py plant` cannot plant in a small file, the inspector is unproved: say UNMEASURED for that check.
- The briefs of a ledger pass are the PREP, REVIEW, LAND and INSPECT sections of the skill's `references/briefs.md`.
  Read them before job 4.
- The user-level rules keep a short loaded core in `~/dev/MandrakePrivateData/lodestar/claude/global/` and their full text in
  `~/dev/MandrakePrivateData/lodestar/claude/rules/<name>.md`. A line here that only restates a user-level rule is a repeat: put the
  repeat on his sheet as a pointer to the rule doc's path, and keep only what is particular to RimMandrake.

The report has these sections: 1 the last pass's change and its verdict; 2 what each job did, before and after, with
the commit of each change; 3 the change adopted this pass, with one success criterion that the next pass measures and
how to measure it; 4 his sheet (what waits for his yes); 5 the skill and tool proposals; 6 what was not done, and why.

When every job has its outcome in the report, write the line `Status: FINAL` under the title, alone on its line. The
week's outcome check reads that line (`crystallize_weekly.py report {WEEK}`), so write it last and only when it is true.
Then write a note on {ITEM} with the report path, and close {ITEM} with the sha of your last publish.
