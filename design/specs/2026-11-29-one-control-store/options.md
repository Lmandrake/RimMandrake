# One control store for both pipelines: the options, with costs

Item `RIMMANDRAKE_DESIGN_ONE_CONTROL_STORE_OPTIONS_WITH_COSTS_BOTH_PIPELINES`. Written Sun 2026-11-29, 6:14 PM to
6:52 PM PST. This page is design text.

**Decided.** The owner answered decisions 1 to 4 by card at about 12:10 AM PST Mon 2026-11-30 (the card is on
`RIMMANDRAKE_BRING_CONTROL_STORE_OPTIONS_AFTER_WALK_ONE_TRUTH`). The Conductor decided decision 5. Each answer is in
§8. The boundary page of the store is `boundary.md` beside this page. Its tickets were filed by
`RIMMANDRAKE_WRITE_CONTROL_STORE_PAGE_AND_TICKETS_HE_RULED`. Sections 4, 7 and 9 below say where his answer to
decision 2 (all three groups) changes them.

The long tables are in `census.md` beside this page. Each number carries one mark:

- MEASURED: an instrument read it. The source is named.
- ESTIMATE: computed from measured parts.
- UNMEASURED: nobody could look.

Words used on this page:

- **The store**: the control store that exists, `~/.local/state/rimmandrake/control/control.db`, commanded by `./pipe`.
- **The door**: the checks that `./publish` runs before it pushes a commit.
- **A setting**: a value that someone changes to steer the fleet. Example: the number of slots.
- **A definition**: a value that describes the code and changes with the code. Example: the list of tests.
- **A steering act**: one change of one setting.
- **A shared list**: a file in git to which a run must add a row when it adds code.
- **A form lint**: a check on how code is written or listed, not on what the code does.
- **A build run**: one helper run that builds one step, with its tests.
- **A fresh read**: one run that did not make a change and reads that change once.

## 1. Your words

Sun 2026-11-29, about 5:20 PM PST:

> What the hell is wrong with "the earlier publish was undone a second time by the same self-test fault." This is so
> stupid... why are we even having problems like this? Why is there no central authority we communicate with to set
> reality for these things? What am I not understanding here? Pushback if you must, but I'm getting tired of this
> feeling like a pipeline held together by loose text files anyone can mess with, and ceremony that refuses things for
> foolish reasons. Please explain to me why this is hard. DO NOT CHANGE ANYTHING YET. I need to understand first. Be
> succinct and use STE. I am also starting my walk.

Sun 2026-11-29, by 5:31 PM PST (the time of the ledger event that holds the words):

> Yes, after this walk bring me those design options. We are going to ticket this change up for sure. Both pipelines
> should be part of this single control store for a single source of truth.

## 2. Why this is hard today

1. Settings live in three kinds of place. The store takes about 33 acts a day [MEASURED]. The accounts and the game
   locks each have their own store and command. About ten JSON files in git take under 3 steering acts a day [MEASURED].
2. The door treats a settings file in git as code. One line of the Workshop Pipeline's file selects 113 to 127
   pipeline tests [ESTIMATE]. With `CLAUDE.md` in the same commit, it ran 173 and 216 tests [MEASURED].
3. Tests read the real file that steers the fleet, and two tests pinned its values. You ordered a lower load line at
   6:25 AM. It bound at 3:41 PM, 9 h 16 min later [MEASURED].
4. The door refused at least 337 publishes in 7 days [MEASURED, a floor]. Two of them were about a settings file.
5. The largest classes are other things: form lints 36%, conflicts 30%, stale generated files 7% [MEASURED].
6. About half of the conflicts are on generated files and shared lists that many runs must edit [MEASURED].
7. 53 to 95 tickets a day change pipeline machinery [MEASURED]. So the door's records of what each test reads go out
   of date. The door then falls back to nearly every test.
8. A refusal took the commit off the run's clone in 169 of the 337 cases [MEASURED].
9. SteveDesktop reads its settings from its own clone. Archmagi's Windows host refuses its key; Archmagi's WSL host
   takes its Tailscale SSH [MEASURED, `conflicts_remeasure.md` §5].

So your picture is right about the files, and the pain is wider than the files. One control store is needed. One
control store will not stop most of the refusals. Section 5 holds the remedies for those.

## 3. The census, short

**3.1 What the store holds today** [MEASURED, a read-only look at the store, 6:16 PM PST 2026-11-29]

| it holds | rows |
|---|---|
| switches by scope (all, mod, stage, item, family, role, game), with your holds | 19 |
| the record of every act: who, when, why, your words, before, after | 368 in 11 days |
| every admitted launch of both pipelines | 1,988 |
| stop orders, voided runs, refused launches | 94, 65, 457 |
| counts and limits for one mod | 7 |

- Both pipelines already launch through the store. A test of the store goes red if a launch goes around it.
- The store holds no setting of the Workshop Pipeline. It holds no general setting of the Maturation Pipeline.

**3.2 Every other place that sets reality** (the full table: `census.md` table 2)

| place | what it decides | pipeline | writer | needs a publish |
|---|---|---|---|---|
| `src/RimMandrake/rimflow/list_dispatch.json` | on/off, two pauses with your words, slots, the load line, caps | Workshop; the load line also Maturation | a hand edit, runs | yes |
| `src/RimMandrake/rimflow/maturation_dispatch.json` | on/off, the advancing list, slots, caps, the stage ceiling | Maturation | a hand edit, runs | yes |
| `src/RimMandrake/rimflow/mod_owner_hold.json` | your holds; a second home beside the store | both | a tool | yes |
| `src/RimMandrake/rimflow/host_work_switch.json` | which machine takes pipeline work only | both | a tool | yes |
| `src/RimMandrake/rimflow/raid_pause.json` | raid tests paused | Maturation | a tool | yes |
| six more JSON files | side lanes, the role schedule, the slot allocator, test tunables | both | hand edits, runs | yes |
| the account plan file | the account order and lines | both | `./acct` | no |
| the game locks | who drives each game; your OWNER hold | both | the game tools | no |
| systemd units | which timer runs | both | `systemctl` | no |

Definitions stay out of this table. The largest are the shared lists, for example `pipeline_tests.json`.

**3.3 How often the settings files changed** [MEASURED, 14 days of git, 213 commits]

| file | commits | steering acts | changes of shape (a key added or removed) |
|---|---|---|---|
| `list_dispatch.json` | 38 | 13 | 18 |
| `maturation_dispatch.json` | 17 | 7 | 4 |
| `mod_owner_hold.json` | 5 | 3 | 0 |
| all files of the two pipelines and their side lanes | | 37 | |

- Conflicts on these files in 7 days: 1 [MEASURED, a floor]. One steering act was put back by hand.
- Git names one author for every commit, so git cannot tell a hand from a run.

**3.4 Publishes that failed or were undone, 7 days** [MEASURED: a search of 2,774 run transcripts; a floor]

| cause | refusals | share |
|---|---|---|
| a form lint was red | 120 | 36% |
| a conflict with another writer | 101 | 30% |
| a generated file in git was stale | 23 | 7% |
| a red check whose test name the reader cut (class unknown) | 22 | 7% |
| the push-race limit: origin moved under every try | 22 | 7% |
| a promise on a boundary page had no test | 21 | 6% |
| a red behaviour test: a candidate real fault in the commit | 11 | 3% |
| a test read live state (load, a wall-clock bar) | 5, and 2 more that the search did not see | 2% |
| other | 12 | 4% |
| a slot wait | 0 | a wait delays; it does not refuse |

- The ticket `RIMMANDRAKE_FAKE_LOAD_IN_PROSE_SELFTEST_PUBLISH_UNDONE_TWICE` is the 2 uncounted rows. Its fix is
  `1e94851af0`: eight lines that give the test an idle load reading.
- Landings that runs saw in the same 7 days: 7,568 [MEASURED].

**3.5 Selftests that read the live machine**

| kind | count | mark |
|---|---|---|
| tests that load code that can read the machine load | 188 of 291 | MEASURED, an upper bound: a test with a stand-in is counted |
| tests seen red from the live load in 7 days | 3 | MEASURED, a lower bound |
| tests with a wall-clock bar in their source | 4 | MEASURED, a lower bound |
| time of day, a live account, the network | | UNMEASURED: reads inside the code under test were not traced |
| tests that read the real `list_dispatch.json` | 31 | MEASURED, a lower bound |

**3.6 What a publish runs** [MEASURED, 78 publish records of 2026-11-29]

| the change touches | whole-tree checks | pipeline tests | whole publish, median |
|---|---|---|---|
| ledger lines only | 0 | 0 | 16 s |
| text only | 19 | 0 or 1 | 51 s |
| code that is no pipeline file | 29 | 0 | 59 s |
| pipeline files, a wide change (6 records, 4 refused) | 29 | 173 to 216 | 769 s |
| one settings file of a pipeline, alone | 29 | 113 to 127 | ESTIMATE: no such record exists |

## 4. The options

Each option makes one store the single source of truth for both pipelines. The options differ in where the store
lives and in how a reader reaches it.

**Rules that every option keeps**

- Only settings move. Definitions stay in git with the code.
- Each setting has a declaration in git, beside the code that reads it: name, type, allowed range, the danger it guards.
- One steering act is one record: who, when, why, your words, the value before, the value after. Undo is a new act.
- The store checks each write against the declaration before the write binds.
- A reader that cannot read a setting starts nothing and names the setting. No reader falls back to a default.
- A setting with no row in the store is also a stop. Only a recorded migration step writes a first row.
- A test never reads live values. A test gets a store of its own, or a fixture.
- Git keeps the history. A timer copies every act to a file in git; it does this today for the switches.
- Who may write is a convention. Every agent runs as one Unix user, so the store cannot lock out a process.

### Option A: typed settings in the store that exists

- **How it works.** The store gets a table of settings. `./pipe set <name> <value> --why "..."` changes one.
  `./pipe settings` shows every value with who set it, when and why. Readers call one function.
- **How much moves.** Three groups, in order:
  1. The values that you and the Conductor steer by hand. They are: on/off of each pipeline, the pauses, slots and
     the load line. Also the advancing list, your holds, the SteveDesktop switch and the raid pause. These files took
     24 of the 37 steering acts [MEASURED].
  2. The limits and caps: run caps, the stage ceiling, runs per visit, bundle sizes.
  3. The account plan, the role schedule and the slot allocator. See decision 2. **He chose all three groups.** So
     group 3 moves too, last, one component at a time: the slot allocator, then the role schedule, then the account
     plan. `./acct` stays, as a command on the store. Each step of group 3 shows equal decisions in the offline
     replay before it lands, and has a tested undo (`boundary.md` §MIGRATION).
- **The second machine.** Each machine admits the runs that it launches in its own store: Archmagi's held 2,069 runs
  and SteveDesktop's 316 detached runs on 2026-11-30 [MEASURED, `conflicts_remeasure.md` §5]. Archmagi sends
  SteveDesktop one copy of all values, with its revision and time, at each act and each minute. SteveDesktop's own
  test lane reads that copy. If the copy is too old, the lane starts nothing and says so.
- **A detached run** reads through the same function, on the machine where it runs, at each decision. It keeps no
  copy of a value.
- **What you get.** A steering act binds at the next launch decision, with no publish. One command shows every value.
  No test, conflict or slot wait can refuse or delay a steering act. Your holds and the advancing list get one home.
- **Cost** [ESTIMATE]. 7 to 10 build runs and 6 to 7 fresh reads: 21 to 43 million weighted tokens. 4 to 6 days.
  Basis: a build run costs 2.0 to 3.5 million weighted tokens, and a fresh read 1.2 million [MEASURED, 830 runs].
  With group 3 (his answer): about 3 to 5 more build runs [ESTIMATE], so about 27 to 61 million weighted tokens in
  all [ESTIMATE: 3 to 5 runs at 2.0 to 3.5 million each, on top of the range above].
- **Risks.**
  - A reader still reads the old file, and two values disagree. Guard: the key leaves the file in the same commit.
  - A clone on an older commit keeps its old file until its run ends.
  - A value can be valid alone and wrong with another value. The store needs rules across settings.
  - The store is one file on one machine. Guard: the copy of acts in git, and a tested restore.
  - A new setting needs two steps: the code with its declaration, then the migration step. Today one commit does both.
- **Does not solve.** 335 of the 337 refusals seen. The game locks stay apart: a lock says who holds a game now, and
  it is not a setting. The accounts move with group 3.

### Option B: one settings file in git, with one writer and the ledger's door

- **How it works.** The acts are lines in one file in git. Only `./pipe` writes the file. The file lands through the
  door that the ledger uses: no check, 9 to 68 s [MEASURED]. Each reader reads the copy in its clone.
- **What you get.** History stays native to git. Both machines read the file with no new path.
- **Cost** [ESTIMATE]. 3 to 5 build runs and 2 to 3 fresh reads: 8 to 21 million weighted tokens. 2 to 3 days.
- **Risks.**
  - An act binds after a publish and a pull: about 1 to 3 minutes [ESTIMATE], and more when origin is busy.
  - Two acts on one setting from two clones both land. Git keeps both lines and gives them no order.
  - It needs GitHub. It makes a second store beside the one that exists.
- **Does not solve.** Instant steering. One store. On 2026-11-18 a stop took 21 min to bind because a hold was a file.

### Option C: a control service that both machines call

- **How it works.** One small program on Archmagi stands in front of the store. Every reader and writer calls it,
  from both machines. It also takes in the account plan, the role schedule and the slot allocator.
- **What you get.** The central authority in the plainest sense. One place shows what is wanted and what runs.
- **Cost** [ESTIMATE]. 18 to 30 build runs and 8 to 12 fresh reads: 46 to 119 million weighted tokens. 10 to 15 days.
- **Risks.**
  - The program must stay alive. When it is down, nothing launches.
  - It replaces the account plan, which works and on which the whole fleet depends.
  - A run on SteveDesktop that loses the network must stop itself at a deadline. That logic is new and hard.
- **Does not solve.** The door.
- **A smaller part of it is in option A.** The one copy of values that Archmagi sends to SteveDesktop needs no service.

## 5. The three other remedies, and one that the census found

### 5.1 No test reads the live machine

- **Evidence.** 7 of at least 337 refusals in 7 days [MEASURED]. 188 of 291 door tests load code that can read the
  load. Each such refusal undoes a publish that someone else must repeat.
- **Remedy.** The door sets one flag. Under the flag, the reader of the load raises `TEST READ LIVE STATE`. The same
  for the reader of a live account and of a live game. Then the author sees the fault at the first run.
- **Size** [ESTIMATE]. 1 to 2 build runs: 2 to 7 million weighted tokens. Reads that do not pass these readers stay.
- **Needed if the store is built:** yes. The store removes only the reads of live settings.

### 5.2 A publish runs only the checks that read the changed files

- **What `./publish` does today against the rule** (`CLAUDE.md` §After a change, only the checks that the change
  touches run again). It follows the rule in three places and falls short in four.
  - Ledger lines run no check. Text runs the 19 whole-tree checks that read text. Both follow the rule.
  - Pipeline tests are chosen by what each test read in its last green run. This follows the rule.
  - A code change runs all 29 whole-tree checks, whatever it touches. They take 20 to 87 s [MEASURED].
  - A record of what a test read stops counting when any code that the test loaded changes. Machinery changes 73 to
    178 times a day. So one settings line selects 113 to 127 tests, where 31 read the file.
  - Five settings files are on no list of pipeline files. A change to one runs none of the 8 to 45 tests that read it.
  - The door ran 176 tests for 709 s on a commit that it already knew could not land [MEASURED, one record].
- **Remedy.** Refuse a conflict before the tests run. Renew the read records on main by a timer. List the five files.
- **Size** [ESTIMATE]. 2 to 3 build runs: 4 to 11 million weighted tokens.
- **Needed if the store is built:** for settings, no: a steering act no longer passes the door. For code, yes.

### 5.3 One integration lane for machinery

- **Evidence.** 101 conflicts and 22 push-race refusals in 7 days on Archmagi [MEASURED, a floor; with SteveDesktop
  about 112 and 24, `conflicts_remeasure.md`]. 54 of the 101 conflicts name a generated
  file, a shared list or a shared append file. 25 name code only.
- **Pushback.** A lane moves each conflict to a run that knows less than the author. First remove the files that
  cause the conflicts: one file per row in place of each shared list, and no generated file in git.
- **Size** [ESTIMATE]. The lists and the generated file: 3 to 5 build runs, 6 to 18 million weighted tokens.
  A real lane: 4 to 8 build runs, 8 to 28 million.
- **Needed if the store is built:** yes, the store removes 1 of the 101 conflicts. Decide on the lane after the
  conflicts are measured again. Up to about half can go without a lane; the code conflicts stay.

### 5.4 Found by the census: a form lint must not undo the commit

- **Evidence.** Form lints, untested promises and stale generated files are 164 of the 337 refusals (49%) [MEASURED].
  Your rule says that a fault of form is repaired where it is found and never stops the work (`CLAUDE.md`).
- **Remedy.** The door keeps the commit and names the repair. A tool repairs what is mechanical: a stale generated
  file, a missing row in a list. A lint that can hide a real omission still refuses, with the commit kept.
- **Size** [ESTIMATE]. 2 to 3 build runs: 4 to 11 million weighted tokens.
- This is the "ceremony that refuses things for foolish reasons", by count.

## 6. The two GPT passes

**The blind answer** (GPT saw your words and the census, and no design):

1. It chose the same first option: extend the SQLite store with typed settings. 6 to 10 runs, 3 to 5 days.
2. Its second option was new: whole sets of settings as numbered releases, with a draft, a diff and one switch.
3. Its third option was a controller that owns every launch on both machines. 18 to 30 runs.
4. It said plainly that a control store leaves most of the recorded publish failures untouched.
5. It found six faults in the census numbers. All six were right, and `census.md` was corrected.

**The critique** (GPT saw the design, with no author named):

1. It agreed with the pick: option A, groups 1 then 2, with the door work beside it.
2. It rejected one rule of the design: a reader that writes a starting value when a row is missing.
3. It said that the second machine must read one whole copy with a revision, not one value at a time.
4. It found that "at most 2% of refusals" was not supported. The search is a floor; the true share is unmeasured.
5. It said that split lists are sound work, and are not shown to replace an integration lane.

**What changed because of them:**

- The rule for a missing row is now a stop. Only a recorded migration step writes a first row.
- The second machine gets one copy of all values with its revision. Archmagi sends it.
- Option A's cost now holds backup and restore, rules across settings, and clones on older commits.
- Six census numbers were corrected, and three claims were made narrower (`02m-remeasure.md`).
- The lane decision stays open until the conflicts are measured again.
- Not taken: releases of settings with a draft step. See decision 4.

## 7. The recommendation

**Build option A, groups 1 and 2. Do the door work beside it, because the door work removes more pain.**

He took option A and the door work beside it, and moved group 3 too. The ticket list below is the list as filed; the
list put to him had 16 tickets, and the changes are named under it.

The reason: option A finishes what you ordered on 2026-11-18, at the lowest cost that gives instant steering. Its
parts exist: the store, the act record, the copy to git and the one launch gate. Each test already gets a store of
its own.
Option B cannot be instant. Option C costs about 2 to 3 times more and puts the account plan at risk.

The order of work, as tickets that you could approve. None is filed.

*First: three small repairs of the door (they are safe alone, and each is one run).*

1. `RIMMANDRAKE_REFUSE_CONFLICT_BEFORE_TESTS_PUBLISH_RAN_709_SECONDS`
2. `RIMMANDRAKE_COMPARE_FAILED_CASE_NAMES_NOT_LIVE_READINGS`
3. `RIMMANDRAKE_GUARD_LIVE_READS_IN_TESTS_FAIL_AT_AUTHOR`

*Then: the store, in this order.*

4. The boundary page: `boundary.md`, written by `RIMMANDRAKE_WRITE_CONTROL_STORE_PAGE_AND_TICKETS_HE_RULED`, with its
   fresh reader ticket. No ticket of its own.
5. `RIMMANDRAKE_BUILD_TYPED_SETTINGS_IN_STORE_STOP_BY_NAME` (the declarations, the table, the commands, the check,
   the stop, the census, the migration step machinery)
6. `RIMMANDRAKE_FEED_TESTS_FIXTURES_NOT_LIVE_SETTINGS_FILES`
6a. `RIMMANDRAKE_RESTORE_STORE_FROM_ACTS_FILE_BEFORE_ANY_MOVE` (new: option A's risk "one file on one machine")
6b. `RIMMANDRAKE_SEND_STORE_ACTS_TO_DAILY_DIGEST_WITH_UNDO` (new: his answer to decision 4)
7. `RIMMANDRAKE_MOVE_TICKET_LANE_STEERING_INTO_STORE`
8. `RIMMANDRAKE_MOVE_MOD_PIPELINE_STEERING_INTO_STORE`
9. `RIMMANDRAKE_MOVE_HOLDS_AND_PAUSES_INTO_STORE_ONE_HOME`
10. `RIMMANDRAKE_PUSH_STORE_SNAPSHOT_TO_STEVEDESKTOP_STALE_STOPS`
11. `RIMMANDRAKE_MOVE_CAPS_AND_LIMITS_INTO_STORE_SECOND_GROUP`
12. Group 3, in place of `RIMMANDRAKE_SHOW_ACCOUNT_PLAN_AND_SCHEDULE_IN_PIPE_SHOW` (his answer to decision 2):
    - 12a. `RIMMANDRAKE_MOVE_SLOT_ALLOCATOR_RULES_INTO_STORE_REPLAY_EQUAL`
    - 12b. `RIMMANDRAKE_MOVE_ROLE_SCHEDULE_INTO_STORE_REPLAY_EQUAL`
    - 12c. `RIMMANDRAKE_MOVE_ACCOUNT_PLAN_INTO_STORE_ACCT_STAYS_UNDO_TESTED` (last)

*Beside the store (other files, so other runs can do them at the same time).*

13. `RIMMANDRAKE_KEEP_COMMIT_ON_FORM_LINT_REPAIR_MECHANICAL_ONES`
14. `RIMMANDRAKE_SPLIT_SHARED_LISTS_ONE_FILE_PER_ROW`
15. `RIMMANDRAKE_STOP_COMMITTING_GENERATED_JUDGE_CALIBRATION_FILE`
16. `RIMMANDRAKE_MEASURE_CONFLICTS_AGAIN_THEN_RULE_ON_MERGE_LANE`

**The migration, step by step** (tickets 7 to 12c; each step is one group of settings)

- The step imports the values and moves the readers. It removes the keys from the file in the same commit.
- What breaks on the way: a reader that was missed fails at once and names its key. That is the aim.
- What stays wrong for a short time: a clone on an older commit reads its old file until its run ends.
- The check of each step: the offline sweep of the real tick runs twice, on the file and on the store. The launch
  decisions must be equal (section 9).
- A test lists every declared setting and goes red on a reader of an old key.

**Plain answers to the three questions**

- *Does a move out of git lose review and history?* History: no. Every act is in the store and in a file in git.
  Review: this run found no step that makes someone read a settings commit before it lands. The tests that ran
  were tests of the code, and two of them pinned the value. A typed check at the write replaces them. One thing is lost: one commit can no
  longer change the code and the value together.
- *Is the real cost the publish gate and not the files?* Mostly yes. 335 of the 337 refusals seen are not about a
  settings file. But the files have their own harm: 9 h 16 min for one order, and two homes for your holds.
- *Would a smaller change remove most of the pain?* For settings: a file with no door check would land in 16 s.
  It would still need a publish and a pull, and it would still be a second store. For the whole pain: no one change.
  The three repairs at the top of the list are the smallest useful step.

## 8. The decisions that are yours

1. **Which option.** **His answer: "Extend the database (Recommended)", option A.** The option's description, word
   for word: "Why: it finishes instant steering at the lowest cost. Buys: a change binds at the next launch with no
   publish; one command shows every value, who set it and why. Costs: 21 to 43 million weighted tokens, 4 to 6 days
   (estimate); the truth is one file on Archmagi, with a copy of every act in git."
   - A (recommended): instant steering, 21 to 43 million weighted tokens, one machine holds the truth.
   - B: cheapest, history native to git; an act binds in minutes, and there are two stores.
   - C: one program for everything; 46 to 119 million, and the fleet stops when the program stops.
2. **How far the move goes.** **His answer: "All three groups".** The option's description, word for word: "Why: one
   store in the full sense. Buys: accounts and schedules are read and changed in the same place. Costs: about 3 to 5
   more build runs (estimate), and it rewires the account plan that the whole fleet depends on." He picked this in
   place of the recommended groups 1 and 2.
   - Groups 1 and 2 (recommended): all steering of both pipelines. The accounts keep `./acct`. Gain: low risk.
     Cost: "one store" is true for the pipelines, and not for the accounts and the game locks.
   - Also the account plan and the schedules: one store in the full sense. Cost: about 3 to 5 more build runs
     [ESTIMATE]. It also changes the account plan. That plan is five days old, and a fault in it stops the fleet.
3. **What SteveDesktop does when Archmagi does not answer.** **His answer: "Stop new work, say so (Recommended)".**
   The option's description, word for word: "Why: one truth, so SteveDesktop never starts work that you stopped.
   Buys: a stop is a stop on both machines. Costs: SteveDesktop sits idle while Archmagi is off."
   - It stops new work and says so (recommended). Gain: one truth. Cost: SteveDesktop idles while Archmagi is off.
   - It keeps its last known values for a set time. Gain: it keeps working. Cost: it can start work that you stopped.
4. **Does a steering act bind at once?** **His answer: "At once, in your digest (Recommended)".** The option's
   description, word for word: "Why: you asked for instant response. Buys: a stop or a change acts at the next launch,
   and each act reaches your daily digest with its undo. Costs: a wrong value also binds at once; the guard is a type
   and range check at the write."
   - At once, and it is in your daily digest (recommended; your order of 2026-11-18 asked for instant response).
   - Or a draft, a diff and a second step for some settings. Gain: a look before it binds. Cost: slower, more ceremony.
5. **Where the door work goes.** **The Conductor's call: beside the store, and the three small repairs of the door
   first.**
   - Beside the store (recommended): the three small repairs first, then tickets 13 to 16 in other runs.
   - After the store: fewer writers at one time. Cost: about 48 refusals a day go on [MEASURED: 337 in 7 days].
   - Before the store: the larger pain goes first. Cost: your ruling on the store waits.

**His requirement for the build**, typed after the card: "Please ensure that the new central authority database is
deterministic python, not just more LLM prose. I think that's what you were already saying, but ensure it is so as
much as possible within design reason." `boundary.md` holds it as the promise `every-act-is-a-program`, and names
each rule that cannot be a program, with its reason.

## 9. Offline simulation: yes

- **What it covers.** The migration. Each step must leave every launch decision of both ticks as it was.
- **Its form.** The real code against a fake clock. Four sweeps exist: `src/RimMandrake/Utils/tick_sweep.py` (the
  Maturation tick), `src/RimMandrake/rimflow/lane_sweep.py` (the Workshop tick),
  `src/RimMandrake/Utils/testq/steve_lane_sweep.py` (the SteveDesktop test lane) and
  `src/RimMandrake/Utils/account_plan_sweep.py` (the account plan's timed pass, which group 3 now needs). Each runs
  once with the settings file and once with the store. The decisions must be equal.
- **Group 3 adds two replays.** The slot allocator and the role schedule have no sweep. Their steps each build one:
  the real decision code over recorded readings on a fake clock, once with the old file and once with the store.
  Each step of group 3 also runs its undo in the replay.
- **Also by simulation:** the stop when the store cannot be read, a missing row, and a copy on SteveDesktop that is
  too old. Each is a case of the sweep with a stand-in store.
- **Not by simulation:** the real send of the copy to SteveDesktop. One live reading checks it.
- The settings table itself is not a state machine. Its promises get plain tests.

## 10. What this run could not look at

- **Refusals before today in full.** `./publish` keeps its own records only since 7:23 AM PST 2026-11-29. The 7-day
  count comes from run transcripts and is a floor. A run that cut the refusal line is not counted.
- **The fleet's typical publish time.** The 6 long records are all from the Conductor's clone, on one day.
- **Who made each settings commit.** Git names one author for all 25,766 commits.
- **Live reads inside the code under test** (time of day, a live account, the network). Only the load was traced.
- **How many of the 11 red behaviour tests were real faults.** This run did not read each one.
- **What SteveDesktop's lane does today when Archmagi is off.** Nobody measured it.
- **What the Conductor did in the 9 h 16 min.** The refusal took 905 s; the rest was not traced.
- **The cost of each option.** Every cost is an estimate from the measured spend of past runs and a count of steps.

## Files beside this page

| file | what it holds |
|---|---|
| `census.md` | the six census tables in full, the methods, and the faults that were found and not fixed |
| `refusals_7d.md` | one row for each of the 337 refusals |
| `00-problem.md` | the neutral problem page that GPT saw |
| `01-design.md` | the design before the review |
| `02a-gpt-blind.md`, `02-gpt.md` | the two GPT answers, word for word |
| `02m-remeasure.md` | each claim measured again, and each review finding with its status |
| `status.md` | the steps of this design run |
