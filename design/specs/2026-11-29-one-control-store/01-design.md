# A design: one control store for both pipelines (pass 1)

Inputs: `00-problem.md` (the owner's words, the system) and `census.md` (the measurements). The three options were
set before the blind review was read; this page was written down after it. Nothing here is built.

**This is the text that the reviewer saw at 6:42 PM PST 2026-11-29. The page for the owner is `options.md`.** The
review and the re-measure (`02m-remeasure.md`) found these statements of this page wrong, and `options.md` corrects
each:

- §3, the seed rule: a reader must not write a starting value for a missing row. A missing row is a stop.
- §1 and §8, "98%" and "at most 2%": 2 of the 337 refusals seen were about a settings file. The true share is
  unmeasured, because the search is a floor.
- §4 option A, group 1: its files carry 24 of the 37 steering acts, not all but 11.
- §4 option A, the second machine: Archmagi's Windows host refuses SteveDesktop's key; Archmagi's WSL host takes
  SteveDesktop's Tailscale SSH (`conflicts_remeasure.md` §5, 2026-11-30). Archmagi sends one copy of all values.
- §4, the costs of options B and C: from the stated basis they are 8 to 21 and 46 to 119 million weighted tokens.
- §5 and §8, "125 to 216 tests": one settings file alone selects 113 to 127 tests (computed); 173 and 216 were
  measured for a commit that also changed `CLAUDE.md`.
- §8, "a test process cannot read the live store": only a test that uses the store's own accessor is kept out.

## 1. The problem, restated

The owner wants one authority that sets reality for both pipelines. Success is three things that a program can check:

- A steering act binds at the next launch decision, with no publish, on both machines.
- One command answers "what is every value now, who set it, when, why".
- No steering act can be refused, delayed or undone by a test, a conflict or a slot wait.

The census adds a fourth thing that the owner did not ask for, and that the evidence asks for: most refusals of the
door have nothing to do with settings (98% of at least 337 in 7 days). A control store does not touch them.

## 2. What exists (nothing is rebuilt)

- The store: one SQLite file with switches, his holds, stops, per-mod counts and limits, and the act record.
  `./pipe` commands it. Every launch of both pipelines passes its one admission function. Acts are copied to git.
- A test process gets its own empty store. No test reaches the live one.
- `./acct` and its plan file command the accounts. The game tools command the game locks.
- The ledger's door: a publish of ledger lines runs no check and takes 9 to 68 s, with union merge and no conflict.
- The door's selection by read records (`door_reads.py`).

## 3. Rules that every option keeps

- **A setting is a value that someone changes to steer the fleet.** A definition describes the code and changes with
  the code. Only settings move. Each setting has a declaration in git, beside the code that reads it: its name, its
  type, its allowed range, its starting value, and the danger that its limit guards.
- **Every write is one act:** who, when (UTC and Pacific), why, his words or the ruling, the value before, the value
  after, a revision number. An act may change several settings at once. `undo` is a new act.
- **A write is checked against the declaration** (type and range) before it binds. That check takes milliseconds.
- **Unreadable is a stop.** A reader that cannot read the store launches nothing and names the setting. A readable
  store with no row for a declared setting is a fault of form: the reader writes the declared starting value as an act
  of kind `seed` and goes on. No reader ever uses a value that is in no act.
- **Tests never see live values.** A test gets the declared starting values in its own store, or a fixture.
- **Who may write is a convention, not a lock.** Every agent runs as the same Unix user. The tools refuse a helper
  that tries to lift his hold; nothing stops a process that writes the file directly. That is true today as well.
- **History in git.** The export that copies acts to git also writes the current values as one text file, one
  setting per line. `git log -p` on that file is the history of every value. Git is the record, never the truth.

## 4. The options

### Option A: typed settings in the SQLite store that exists

- **How.** A `settings` table in `control.db`: name, value, revision, act. `./pipe set <name> <value> --why ...`,
  `./pipe settings [name]`, `./pipe undo <act>`. Readers call one function, `setting(name)`. The admission function
  reads the settings that decide a launch inside its own transaction.
- **How much moves, in three groups.**
  1. The values that people steer by hand: each pipeline's on/off, the two pauses and their mods, slots, the
     SteveDesktop slots, the load line, the advancing list, his holds, the SteveDesktop work switch, the raid pause.
     These are all of the 37 steering acts of 14 days except the 11 on two files that are gone or rarely touched.
  2. The limits and caps: run caps, the stage ceiling, runs per visit, bundle sizes, retry bounds.
  3. Other stores: the account plan, the role schedule, the slot allocator. The game locks never move: a lock says
     who holds a game now, and it is not a setting.
- **The second machine.** Each machine admits the runs that it launches in its own store: SteveDesktop's store held
  316 detached runs on 2026-11-30 (`conflicts_remeasure.md` §5). The test lane on
  SteveDesktop reads his holds, the advancing list and the work switch from its clone today. It would ask Archmagi
  over SSH at each decision (one round trip measured at 1.7 to 2.05 s). If Archmagi does not answer, the lane starts
  nothing and says so.
- **A detached run** reads through the same function on the machine where it runs. A long run reads again at each
  launch decision; it holds no copy.
- **Cost.** 6 to 9 build runs and 5 short fresh reads: 18 to 38 million weighted tokens [ESTIMATE: 2 to 3.5 million
  per build run, 1.2 million per read; `census.md` §Spend of one run]. 3 to 5 calendar days.
- **Risks.** A reader that still reads the file (two truths in the migration). SteveDesktop stops when Archmagi is
  off. The store is on one disk of one machine.
- **Does not solve.** Any refusal of the door that is not about a settings file.
- **Best when** the fleet stays two machines with one dispatcher, and instant steering is the aim.

### Option B: the settings stay in git, as one file with one writer and the ledger's door

- **How.** One append-only file of acts in git (`infrastructure/state/control/settings.jsonl`, union merge) and its
  folded view. Only `./pipe` writes it, through the door that the ledger uses (no check, 9 to 68 s measured). Each
  reader reads the copy in its clone. The dispatch clone and SteveDesktop's clone pull at each tick.
- **What he gets.** History and review stay native to git. Both machines read it with no new path. No conflict.
- **Cost.** 3 to 5 build runs: 8 to 18 million weighted tokens [ESTIMATE]. 2 to 3 days.
- **Risks.** An act binds after a publish and a pull: about 1 to 3 minutes, and longer when origin is busy (22
  push-race refusals in 7 days). It needs GitHub. It makes a second store beside `control.db`, unless the switches
  move back into git, which is the state that took 21 min to bind a stop on 2026-11-18.
- **Does not solve.** Instant binding. One store.
- **Best when** SteveDesktop must keep working while Archmagi is off.

### Option C: a control service that both machines call

- **How.** One small service on Archmagi in front of the SQLite file. Every reader and writer on both machines calls
  it over the private network. It takes in the account plan, the schedules and the slot allocator, so that one
  authority answers every "may this start" question. Remote runs hold a lease that the service can end.
- **What he gets.** The literal central authority. One place that shows what is wanted and what runs.
- **Cost.** 18 to 30 build runs: 50 to 100 million weighted tokens [ESTIMATE]. 10 to 15 days. The design of
  2026-11-18 priced "all pipeline state in one database" at 2 to 3 weeks.
- **Risks.** A process that must stay alive: when it is down, nothing launches. It replaces two stores that work
  (the account plan, built 2026-11-24, on which the whole fleet depends). A lock held by a live process becomes a
  lease that can expire wrongly.
- **Does not solve.** The door.
- **Best when** a third machine joins, or duplicate launches and orphan runs are measured as a real loss.

## 5. The three other remedies

- **No test reads the live machine.** Evidence: 7 of at least 337 refusals; 188 of 291 door tests load code that can
  read the load. Size: 1 to 2 runs. The door sets one environment flag; under it, the one reader of the load, of the
  live account and of a live game raises `TEST READ LIVE STATE: <what>`. Then the author sees the fault at once.
  Needed with the store: yes. The store removes only the reads of live settings.
- **A publish runs only the checks that read the changed files.** The door does this today in three layers. Where it
  falls short is measured: a settings line costs 125 to 216 tests because the read records go stale; five settings
  files run none of the tests that read them. Size: 1 to 2 runs (a timer that renews the records on main; the five
  files). Needed with the store: only for code.
- **One integration lane for machinery.** Evidence: 101 conflicts and 22 push-race refusals in 7 days; 53 to 95 items
  a day change machinery. But the top conflict paths are shared lists and one generated file. Cheaper first: one
  file per row for each shared list, and no generated file in git. Then measure the conflicts again. Size of a real
  lane: 4 to 8 runs. Needed with the store: yes, it is independent.

A fifth remedy that the census found: **a form lint repairs or names the fix before the publish, and does not undo
the commit.** 36% of the refusals are form lints. The repo's own rule says that a fault of form never stops work.

## 6. Recommendation

Option A, group 1 first, then group 2. Group 3 only as one read view (`./pipe show` prints the account plan and the
schedule beside the settings); the account plan keeps its own store until it gives trouble.

Before or beside it, the door: refuse a conflict before the tests run; give tests fixtures; split the shared lists;
stop committing the generated judge file; make form lints repair. These are where most of the measured refusals are.

What would change this: a measured need for SteveDesktop to work while Archmagi is off (then B's file as a mirror);
or measured losses from duplicate launches (then C).

## 7. Decisions for the owner

1. Which option: A, B or C.
2. How far the move goes: group 1; groups 1 and 2; or also the account plan and the schedules.
3. May SteveDesktop stop when Archmagi does not answer, or must it keep working on its last known values?
4. Whether the door work goes first, beside, or after the store.
5. Whether a steering act needs a second look before it binds, or binds at once and is shown in the daily digest.

## 8. Claims that the recommendation rests on

A star marks a claim that would change the recommendation if it were wrong.

| | claim | status | how |
|---|---|---|---|
| ★ | Every launch of both pipelines is admitted through the store, on Archmagi | measured | 13 callers of `launch_unit`; 1,991 runs in the store, all with host Archmagi |
| ★ | A test process cannot read the live store | measured | read of `control.db_path()` |
| ★ | Steering acts through files are under 3 a day | measured | JSON before and after each of 213 commits |
| ★ | A settings line selects 125 to 216 pipeline tests; 31 tests read the file | measured and computed | 3 publish records; the door's own functions; read records |
| ★ | Settings files cause at most 2% of the door's refusals | measured, a floor | the 7-day refusal search: 1 conflict, 1 pinned value |
| ★ | The SteveDesktop side reads holds, the advancing list and the work switch from its clone | measured | literal search of the code that runs there |
| ★ | An SSH round trip between the machines is about 2 s | measured one way | 3 calls; the other direction unmeasured |
| | One build run costs 2 to 3.5 million weighted tokens | measured | 830 opus runs of 7 days, 75th to 90th percentile |
| | Option A is 6 to 9 build runs | estimated | the list of steps in §4 |
| | Splitting the shared lists removes most conflicts | assumed | the top conflict paths are lists; not tried |
| | SteveDesktop's lane does not need to work while Archmagi is off | assumed | nobody measured what it does then |
