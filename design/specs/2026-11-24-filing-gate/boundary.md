# BOUNDARY: the filing gate (`filing_gate.py`) and its set-down judge (`set_down_judge.py`), Design Version 0.4.0

Code: `src/RimMandrake/rimflow/filing_gate.py` (all of it); its two doors in `cli.py` (`_filing_door`, called by `_file`
and by `cmd_spawn`, with the flags `--not-now`, `--did-it` and `--not-worth-it`); the Stop hook
`.claude/hooks/filing_refusal_before_stop.py`; `detached_helper.filing_refusal_lines` and its use in `finish`; the
set-down judge `src/RimMandrake/rimflow/set_down_judge.py`, its transcript reader `src/RimMandrake/rimflow/harness_transcript.py`, its brief `src/RimMandrake/rimflow/roles/set_down_judge.md`
and its calibration `src/RimMandrake/rimflow/set_down_calibration.py` (cases `set_down_cases.json`, table
`judge_agreement.md`, both beside this page); the `tolerate` field of `refusal_contract.judge_cases`.
Items: `RIMMANDRAKE_REFUSE_FILING_WITHOUT_EVIDENCE_WHY_NOT_FIX_IT_NOW`, and
`RIMMANDRAKE_TIGHTEN_SET_DOWN_CLASSES_ANY_TWELVE_LETTERS_PASS` (0.4.0: on 2026-11-25 the Conductor read 25 set-downs of
12 hours and found about 16 with no sincere attempt; the owner then ordered a filer that pushes back inside the run, a
refusal that states the requirements with no menu, and a block, not a daily statistic). Why: on 2026-11-24 three runs wrote up work in
place of doing the work. `CLAUDE.md` §Touching code has a cost (test 2) had the rule and no check. Each promise has a
test of its name in `src/RimMandrake/rimflow/selftest_filing_gate.py` (`t_`, and underscores for dashes), and each test
there is of a promise here. The hook has its own selftest, `.claude/hooks/selftest_filing_refusal_before_stop.py`.

## ACCEPTS (the only inputs this is built for)

- **a-filing.** The door (`file` or `spawn`), the id, the title, the kind of the ticket, the unit of the run that files
  it (`RM_ROLE_UNIT`, empty in a window), whether the filing carries the owner's authority (`--owner-said` or
  `--by-card`; `--per-ruling` alone is not his authority), the name of a program that files (`RM_FILING_PROGRAM`, set
  by the program in the env of its own cli call), and at most one of `--not-now`, `--did-it` and `--not-worth-it`.
- **a-headless-conductor-run.** A headless Conductor run carries `RM_ROLE_UNIT`, so the gate treats it as a helper. Only
  the Conductor window (no unit) is exempt.
- **the-state-folder.** `RM_DISPATCHER_STATE`, or else `/mnt/d/ClaudeWork/rimmandrake/dispatcher`. The refusals of a
  unit are in `<state>/filing_refusals/<unit>.jsonl`. A test process (`test_process.under_test()`) that has the real
  state folder files as a window: it writes no record into the real state. A test that brings its own state folder
  and sets a unit of its own gets the whole gate; the unit it inherited from its run (the `RM_ROLE_UNIT` in the launch
  env of its nearest test program, `/proc/<pid>/environ`) is not its own.
- **the-live-runs.** The units that `detached_helper` shows launching or running, and the Dispatcher roles' runs that its state shows running (`rm-role-<name>-<n>`), or `None` when the detached records cannot be read.
- **the-mod-folders.** A function that says if a folder of that name is in `design/concepts/`, `src/RimMandrake/`, `src/RimStarWars/` or `src/RimUtinni/`.
- **the-mod-of-the-run.** `RM_CONTROL_MOD` in the env of the filing unit's launch record (`detached_helper.py`; every
  maturation and Dispatch launch sets it), or `None` when the record cannot be read, has no such key, or says `none`.
- **the-filing-transcript.** The transcript of the filing run, found by `harness_transcript.find` from the filing
  process's environment: a Claude Code run by `CLAUDE_CODE_SESSION_ID` (`detached_helper.find_transcript`; with no id,
  the newest recent transcript of its folder), a Codex run by `CODEX_THREAD_ID` (its rollout under `~/.codex/sessions`;
  with no id, the newest recent rollout of its folder), an `agy` (Gemini) run by `ANTIGRAVITY_CONVERSATION_ID` (its
  `transcript.jsonl` under `ANTIGRAVITY_APP_DATA_DIR` or `~/.gemini/antigravity-cli/brain/<id>/.system_generated/logs/`;
  with no id, the newest recent transcript of its folder via `conversation_summaries.db`), or a run of unmarked harness
  by folder search across the three harnesses. Or that it cannot be found or read. An `agy` run whose own transcript is
  absent is named, never guessed from another harness.
- **the-judge-door.** One bare `claude -p` call: no tools, no settings, no MCP, no session kept, an empty folder. The
  model is `RM_SET_DOWN_JUDGE_MODEL`, or else the alias `opus`, which the CLI resolves from the environment. The account
  is the one the environment holds; the code names none. `RM_SET_DOWN_JUDGE=0`, a test process, or a bare shell (no
  `CLAUDECODE`, no `CODEX_THREAD_ID`, no `ANTIGRAVITY_CONVERSATION_ID`, no `RM_ROLE_UNIT`) turns the judge off: the
  set-down then reads `could not judge: off`. The judge's own model is Claude whatever harness filed.
- **the-calibration.** The row `set_down_judge` of `infrastructure/state/judge_calibration.json`.
- **a-sha.** For `--did-it`: what git says of it in the clone (`RIMFLOW_GIT_CWD`, or else the repository): it exists,
  it is on `origin/main`, and it changes a path that is not a ledger path. Or that git cannot be read.

## DOES NOT SURVIVE

- A run that gives false evidence in good form. The gate checks what a program can check. The count by class on the
  ledger shows a class that is used as a habit.
- An agent that sets `RM_FILING_PROGRAM` or `RM_UNDER_SELFTEST` in its own shell. The gate cannot tell that agent from
  a program or a test. The rule is that only a program sets them, in the env of its own cli call.
- A run that ends after the Stop hook let it go (two blocks). The run-end text still names each refusal.
- A set-down whose words dodge each pattern of the program check. The judge then reads it, in shadow until calibrated.
- A judge that is wrong in good form. Calibration measures it on 25 real set-downs; a binding judge may still disagree
  with the Conductor on at most 3 of 25 (the Conductor's ruling, 2026-11-25).
- A judge that cannot answer. The set-down passes, and its record says `could not judge` and the cause.

## PROMISES

- **a-helper-work-ticket-with-no-evidence-is-refused.** A run with a unit files a work ticket with no `--not-now`:
  refused, exit 6. The refusal leads with the fixer's words (`FIXER`): fix it in this run, test first.
- **the-refusal-is-a-path-to-pass.** The refusal text leads with `FIXER`. Then it states the requirement that the
  set-down tried to meet and what is missing, or, with no class, what a valid set-down shows, with one example. It names
  the form `<class>: <evidence>`. It never prints the list of classes: `rimflow file --help` holds it. `refusal()` is
  the one home of this wording.
- **evidence-of-a-known-class-files-the-ticket.** `--not-now "<class>: <evidence>"` with a class of the list and
  evidence of 12 characters or more that is not the class name again: filed, and the class and the evidence are
  recorded on the event (`not_now`).
- **an-unknown-class-is-refused.** A class outside the list is refused, "it is large" and "my work would not finish"
  included. The refusal does not list the classes.
- **files-held-names-a-live-run.** Class `files-held` passes only when its evidence names a unit that is live.
- **a-live-role-run-is-a-live-run.** A Dispatcher role's run (a Designer run `rm-role-designer-<n>`) that the Dispatcher's state shows running counts as live evidence for a filing. A state that cannot be read adds no role run, and the detached runs still count.
- **other-mod-names-a-mod-folder.** Class `other-mod` passes only when its evidence names a mod folder that exists. A mod folder is one
  of `design/concepts/<Mod>`, `src/RimMandrake/<Mod>`, `src/RimStarWars/<Mod>` or `src/RimUtinni/<Mod>` (all three shipping tiers).
- **other-mod-refuses-the-mod-of-the-run.** Class `other-mod` whose evidence names only the mod of the filing run (any
  letter case) is refused (item `RIMMANDRAKE_REFUSE_OWN_MOD_HANDOFF_DRIVER_RENAMED_NOTHING`: on 2026-11-25 a visit
  driver filed the rename of 12 of its own mod's defNames as other-mod). The refusal says: fix the fault in this
  sitting, red test first; if the cause is unknown after a sincere attempt, file with `fix-unknown` and name what you
  tried. Evidence that also names another mod folder passes, and the other mod is recorded.
- **fix-unknown-accepts-evidence-of-one-attempt.** The evidence names what the run tried and what it learned.
  Evidence of a real attempt passes without numbered theory headings or a consultation.
- **a-choice-between-known-fixes-is-refused.** Class `fix-unknown` or `no-tool` whose evidence offers two known fixes
  ("two fixes", "a design call", "(a) ... (b)") is refused. The refusal says: take the fix that you recommend, and log
  the choice as delegated. Real text: "two fixes are possible and which one is right is a design call".
- **owner-act-names-an-act-not-a-conductor-call.** Class `owner-act` whose evidence names the Conductor and none of the
  user's acts (kept art, walk, money spend, publication outside the private repos; lifted flight tests and faction work
  are not user acts) or a looser bar is refused. Real text: "the Conductor decides at filing whether this goes on the
  Polish list". Evidence that names a looser bar, or does not name the Conductor, goes to the judge.
- **a-held-game-is-not-a-reason.** A set-down of any class but `files-held` whose evidence says a game is held, busy or
  not free is refused. The refusal says to wait with `game_lock.py run <game> --for "<what>" -- <command>`. Real text:
  "no free game: ArchBig and ArchSmall were both held". The words "game work" name a mod's work under the owner's game
  work pause, not a game, so "held by the owner's game work pause" is not refused for a held game.
- **a-workaround-is-refused.** A set-down whose evidence says that the run worked around the fault is refused: a hand
  workaround with no permanent fix is not allowed. Real text: "worked around in this run".
- **a-set-down-that-did-not-look-is-refused.** A set-down whose evidence says that the run did not read, try, look or
  check, or tried neither fix, is refused. Real text: "Operations did not read FlowWorks/validation.py".
- **the-judge-reads-the-transcript-and-answers.** After the program passes a set-down, the judge reads the set-down,
  its requirement and a digest of the filing run's transcript (each tool call, its first output, the run's own words,
  up to the filing). It answers PASS or REFUSED. A REFUSED answer names what is missing and the next act that would make
  the set-down valid; an answer without them, or with no JSON, is `could not judge`.
- **each-judgment-starts-fresh-with-the-earlier-refusals.** Each call is a new model call. Its prompt holds each
  earlier refusal of the same unit and id from `filing_refusals`, so the second judgment checks what the first asked.
- **a-judge-that-cannot-answer-passes-the-set-down-and-says-so.** No transcript or an unreadable one (then no model call
  is made), a model call that fails or times out, or a malformed answer: the set-down passes, and the event's
  `not_now.judge` says `could not judge` and the cause. A dead judge never stops filing.
- **a-codex-run-is-read-as-a-claude-run-is.** The digest of a Codex rollout holds the run's commands (the `cmd` of each
  `exec` cell, or a function call), the first of each output, and its words, cut at the filing time; a Claude
  transcript reads as before. `find` names the rollout by thread id, else by folder, else says what it looked for.
- **an-agy-run-is-read-as-a-claude-run-is.** The digest of an `agy` transcript (`transcript.jsonl`) holds the run's
  commands (`run_command`'s `CommandLine` and other tool calls), the first of each tool output (`GENERIC`, after
  stripping its timestamp and truncation headers), and the model's visible words (`PLANNER_RESPONSE.content`), skipping
  `thinking` and non-act records, cut at the filing time (`created_at`). `find` names the transcript by
  `ANTIGRAVITY_CONVERSATION_ID`, else by folder (`conversation_summaries.db`), else says what it looked for. Through
  `cli.py`, a calibrated judge reads the `agy` transcript and refuses a weak set-down.
- **the-judge-is-on-for-every-harness-run-and-off-for-a-bare-shell.** `wanted` is on for a Claude Code run, a Codex run,
  an `agy` run and a pipeline run of unmarked harness; off for a bare shell and for `RM_SET_DOWN_JUDGE=0`.
- **an-agy-run-with-no-transcript-is-not-judged-by-guess.** When an `agy` run has no `agy` transcript under its app data
  dir, `find` names what it looked for and never borrows a Claude or Codex rollout from the folder; the set-down reads
  `could not judge` and passes.
- **a-whole-job-of-codex-or-gemini-ends-naming-its-unresolved-refusals.** `job_clone_return.finish_job` (the end of a Codex
  or Gemini whole job) puts `filing_refusals` on the job's `done.json`: the lines of `filing_gate.run_end_lines` for the
  job's unit (`RM_ROLE_UNIT`), `could not look` when the record cannot be read. The Stop hook that holds a Claude run
  is not run by Codex or `agy`; this line is their only reader (the hook layer: census, for the user's decision).
- **the-judge-binds-only-when-calibrated.** While the row `set_down_judge` is not CALIBRATED (a changed brief keeps the status its last run earned: keep-judge-authority page), the
  judge is in shadow: its verdict goes on the event (`not_now.judge`, `binds: false`) and in
  `<state>/set_down_judge/<unit>.jsonl`, and it stops nothing. When CALIBRATED, a REFUSED verdict refuses at the door
  (exit 6, recorded) with the judge's missing part and next act. `judge_cases` reads a row's `tolerate` (the count of
  planted cases that may come out the other way, 3 for this row by the Conductor's ruling); with no `tolerate` it is 0.
- **the-judge-is-told-no-spend.** The judge's prompt holds no spend, cost, budget or token figure, and the call passes
  no `--max-budget-usd`.
- **the-judge-call-is-one-bare-model-call.** The call is `claude -p` with `--tools ""`, `--setting-sources ""`,
  `--strict-mcp-config` and `--no-session-persistence`, in an empty folder, with the model of the environment.
- **waits-and-notes-bypass-the-filing-gate.** A note, wait or block uses its own command checks and creates no filing
  refusal.
- **the-door-reads-the-run-facts-only-for-a-class-that-needs-them.** The door reads the live runs, the mod folders and
  the mod of the run (`facts`) only for a set-down of class `files-held` or `other-mod`, the two classes that read
  them; a filing with no `--not-now` or of another class reads none (`facts` reads every run record and asks systemd or
  the run's host of each live one).
- **old-defers-do-not-leave-filing-refusals.** Historical defer records do not add or resolve a filing refusal.
- **a-run-mod-that-cannot-be-read-is-not-a-refusal.** When the mod of the run cannot be read, `other-mod` is filed, the
  record says `could not look` (`own_mod`), and the door prints one note on stderr.
- **could-not-look-is-not-a-refusal.** When the live runs cannot be read, `files-held` is filed and the record says
  `could not look`.
- **the-owner-and-the-conductor-are-never-refused.** A filing with the owner's authority, and a filing from a window
  (no unit), pass with no flag.
- **per-ruling-alone-is-not-the-owner.** A helper that files with `--per-ruling` and no other flag is refused.
- **only-a-reminder-kind-passes-with-no-flag.** The kinds `owed`, `design`, `notice` and `alarm` pass with no flag: such
  a ticket holds a debt or a question, not work. Every other kind is work (`bug`, `task`, no kind, and each other word).
- **a-program-is-never-refused.** A filing by a named program (`RM_FILING_PROGRAM`) passes, and the name is recorded.
- **each-program-that-files-names-itself.** Each program that files through the cli sets `RM_FILING_PROGRAM` to its own
  module and function, in the env of that call, never in a shell.
- **the-door-calls-the-gate-before-it-writes.** `_file` and `cmd_spawn` call the one gate before they write the event,
  and record a resolution after it. Both doors take the three flags.
- **the-file-door-refuses-records-and-writes-nothing.** Through `cli.py file`: a refusal exits 6, records the refusal
  and writes no ledger event. Then a filing with evidence writes the event and resolves the refusal.
- **a-refusal-on-an-id-already-filed-resolves-with-evidence.** Through `cli.py file`: when the id is already an item and
  the run files it again with evidence that passes the door, nothing new is filed (the name gate still refuses the
  existing id), and an open refusal of that id is resolved as filed, because the work already has its item. It
  resolves no refusal of another id.
- **the-spawn-door-has-the-same-gate.** Through `cli.py spawn`: the same refusal, record and resolution.
- **every-refusal-is-recorded.** Each refusal writes one line `{"at", "unit", "id", "title", "kind", "why"}` to
  `<state>/filing_refusals/<unit>.jsonl`. A filing that passes writes no line.
- **a-record-that-cannot-be-written-never-changes-the-refusal.** When the line cannot be written, the refusal is the
  same, and one line on stderr says that the record failed.
- **filing-with-evidence-resolves-a-refusal.** A filing that passes, with the id of a refusal, records `filed`.
- **did-it-files-nothing-and-records-the-sha.** `--did-it <sha>` files nothing, prints
  `nothing filed: <ID> was done in this run at <sha>`, exits 0 and records `did`. A sha that does not exist, that is not
  on `origin/main`, or that changes only ledger paths is refused, exit 6.
- **did-it-reads-git-at-the-door.** Through `cli.py`, on a scratch git repository: a published work commit passes, and a
  ledger-only commit, a local commit and an unknown sha are refused.
- **a-sha-git-cannot-read-is-accepted-and-says-so.** When git cannot be read, `--did-it` is accepted, and the text and the
  record say `could not look`.
- **not-worth-it-files-nothing-and-records-why.** `--not-worth-it "<why>"` with a why of 12 characters or more files
  nothing, exits 0 and records `dropped`. A shorter why is refused.
- **one-way-at-a-time.** Two of the three flags at once: exit 2, nothing recorded.
- **unresolved-says-could-not-look.** `unresolved()` returns `None`, never an empty list, when the file cannot be read.
  A file that does not exist is no refusal.
- **a-test-with-the-real-state-files-as-no-run.** A test process with the real state folder files as a window.
- **a-unit-a-test-inherited-from-its-run-is-no-run.** A test process whose `RM_ROLE_UNIT` is the one that its nearest
  test program was launched with files as a window, with its own state folder too: a selftest run inside a helper
  inherits the helper's unit, and that unit is not the test's. A test that sets a unit of its own gets the whole gate.
- **the-run-end-names-each-unresolved-refusal.** `detached_helper.finish` adds one line
  `REFUSED FILING NOT RESOLVED: <id>: <title>` for each refusal not resolved, or `filing refusals: could not look (<why>)`,
  to its steps, its note and its wake.
- **the-stop-hook-keeps-the-run-until-each-refusal-is-resolved.** The Stop hook blocks a run that has a refusal not
  resolved, and names the id and the three ways. When each is resolved, it is silent.

## CALIBRATION (the set-down judge, measured 2026-11-25)

- The 25 set-downs, their rebuilt classes and the filing transcripts: `set_down_cases.json`. The Conductor named his
  classes by count and example only (reply of 2026-11-25 10:45 AM PST); each label is this run's reconstruction, and
  cases 5 and 16 are marked unsure.
- Run 1, the first brief: 20 of 25 agree; the judge refused 1, 10, 16, 17 and 19, which the labels pass. In each, the
  judge named a next experiment or another route that the run could have taken.
- The one correction of the brief: a sincere search is experiments run, each with a reading, and the count of
  theories is the program's; a refusal rests on a requirement that fails, never on an imagined route.
- Run 2, after the correction: 20 of 25 agree; the judge refused 1, 10, 16 and 19 and passed 11 (a held game).
- Run 3, after a wording-only repair of three pronouns that the landing's prose check found: 21 of 25 agree
  (`judge_agreement.md`); the judge refuses 1, 10 and 16 and passes 11. Case 19 came out REFUSED in runs 1 and 2 and
  PASS in run 3: the verdict on one case can vary between runs of the same brief. The bind rule (at most 3 of 25) is
  not met: the row reads FAILED, so the judge is in shadow. Each call took 9 to 26 s.
- The program half binds now. On the 25 it refuses 17 of the 18 weak set-downs (not 6, a looser bar, which only the
  judge refuses) and 3 of the 7 legitimate ones (10, 16 and 19, by the three-theory rule of 2026-11-25, which those
  texts predate).
- Run 4, 2026-12-07 (RIMMANDRAKE_BIND_SET_DOWN_JUDGE_REFUSAL_SO_FIXABLE_WORK_IS_NOT_FILED_AWAY): the brief is unchanged.
  The Conductor ruled that a set-down which names its own next experiment, or a fix that is known but large or costly to
  rerun, is not "fix unknown after a real attempt" (a large task is not test-2 evidence). Cases 1, 10, 16 and 19 were
  relabeled `refuse`, each with its reason in `why` (16 on the run's own re-read; 11 kept `refuse`). Case 26, the
  FlowWorks set-down of 2026-12-07 that the judge refused rightly while in shadow, was added as `refuse`. Result: 24 of
  26 agree; the two others are 11 (a held game, the judge passes it; the program refuses it) and 19 (REFUSED on the
  Conductor's run of the same day, PASS here). Within the bind rule: the row reads CALIBRATED at its brief's hash and the
  refusal binds. The `pass` side has only three labels (9, 17, 18) and 9 has no transcript, so it always passes unjudged:
  a judge that refused every set-down would still sit inside the rule of 3. The ledger's 181 judged PASS of 2026-11-30
  to 2026-12-07 are the evidence that it does not.
- The calibration needs the filing runs' transcripts and the refusal records of their units, which live on the machine
  that ran them (Archmagi). Run it there (`refusal_contract.py calibrate --model set_down_judge`); on another machine every
  case reads `could not judge`, passes, and the row reads FAILED.
- Repair of 2026-12-07 (item RIMMANDRAKE_MAKE_PIPELINE_JOINTS_WORK_FOR_ANY_PROVIDER, `harness_transcript.py`): the judge
  reads a Codex rollout, and is on for any harness run. Untested against a live Codex filing (the shell's `CODEX_THREAD_ID`
  is not measured here; the folder fallback covers its absence).
- Repair of 2026-12-09 (item RIMMANDRAKE_GIVE_THE_SET_DOWN_JUDGE_A_READER_FOR_AGY, `harness_transcript.py`): the judge
  reads an `agy` (Gemini) transcript (`transcript.jsonl` under `ANTIGRAVITY_APP_DATA_DIR`, default
  `~/.gemini/antigravity-cli`, with folder fallback via `conversation_summaries.db`), built and measured against live
  `agy` transcripts and environment variables on Archmagi (`ANTIGRAVITY_CONVERSATION_ID`, `ANTIGRAVITY_APP_DATA_DIR`,
  `ANTIGRAVITY_AGENT`).
- Cause of `could not judge`: of 52 on the ledger from 2026-11-30 to 2026-12-07, all read `off: not inside Claude Code
  (no CLAUDECODE)`. 33 are Codex and Gemini runs (no Claude transcript to read; the judge reads only a Claude Code
  transcript). 19 are detached Claude runs of 2026-11-30 and 2026-12-01, none since; one run was judged PASS and
  then could not be judged minutes later, so the filing process had lost the variable. The cause of that loss was not found.

## LIMITS

- The transcript digest holds at most `DIGEST_MAX_CHARS` (80,000) characters: the first 30% and the last 70%, with the
  middle elided and counted. Danger: a prompt past the model's context window (about 200,000 tokens, about 800,000
  characters) fails the call, and the set-down then passes unjudged. 80,000 is a tenth of the window.
- The judge call has a hang guard, `JUDGE_TIMEOUT_S` (900 s). Danger: a call that never returns holds the helper's
  `rimflow file` for good. The measured need is in `judge_agreement.md` (the longest of the 25 calibration calls).

- Evidence of 12 characters or more, and a why of 12 characters or more. Danger: a one-word reason ("busy") passes.
  Evidence that it happens: none yet; the shortest true evidence is a unit name or a tool name with a verb, which is
  longer.
- The Stop hook blocks at most 3 times per unit (`stop_hold.MAX_BLOCKS`, slice 33:
  `design/specs/2026-12-07-stop-hold-three-harnesses/boundary.md`). Danger: a model that answers DONE without repairing
  loops without end (Codex did so in 2 of 6 measured holds); after 3 blocks the run ends and the end record still names
  each refusal.
- `--did-it` accepts a sha when git cannot be read. Danger: an unchecked sha. The record says `could not look`.
- A test that sets for its filing the same unit that its run has is read as a window. Danger: that test gets no gate.
  Evidence that it happens: none; the gate's own tests use units that no run has.
- Without `/proc` (not Linux), a test's launch env cannot be read, and a test with its own state folder that inherits a
  unit gets the whole gate. Danger: a red test on such a host. Evidence that it happens: none yet; the helpers seen
  here run on WSL2 Linux.
