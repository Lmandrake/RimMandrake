# The Conductor: what it is asked to do, and what it should be

Review by a Fable 5.2 run at high effort, 2026-12-04, for item
`RIMMANDRAKE_REVIEW_CONDUCTOR_ROLE_AND_WAKE_PROMPT_SINCE_VERSION_THREE` (step 2 of the owner's order). The reader of
this page rebuilds the Conductor from it.

**What I read.** Only the packet `design/specs/2026-12-04-conductor-review/packet/`. Whole: `INDEX.md`, Parts A, B
(`B_events.md`), C (`C_owner_words.md`), D and E; `guiding/CONDUCTOR.md`, `wake_prompts.md`, `roles_conductor.md`,
`roles_conductor_restart.md`, `roles_messenger.md`, `hooks_in_conductor_window.md`, `samples_wake.md`,
`samples_closeout_handoff_quickcheck.md`; his typed messages M001 to M313 word for word, and 49 of M314 to M431 word
for word (the rest of those by their class and complaint quote). Sampled: `B_examples_1.md` and `_2.md` (the
escalation, NEEDS CONDUCTOR, Monitor and run-end samples), the card answers K001 to K038 of `C_owner_ledger_2.md`.
Read by headings and by every line that names the Conductor: `CHARTER.md`, `Agent_Policy.md`, `delegation_policy.md`,
`handoff_skill_SKILL.md`, `memory_MEMORY_index.md`, `standing_rulings_headings.md`. The two CLAUDE.md copies I know
from my own session, where the same two files are loaded. Not read: `gather_scripts.md`, and the `--owner-said` lists
of `C_owner_ledger.md` beyond a sample (the wake samples show the same words). A figure below is the packet's unless I
write "my estimate"; then I give what it rests on.

---

## The answer in short

The Conductor's texts describe a light orchestrator that reports and waits for the owner. The week shows a different
job. The window is the place where every program sends what it could not finish, and it is also the main dispatcher of
runs. Of every 100 turns in the window, about 78 were started by a machine and 22 by him (850 against 236,
`B_events.md` §3 and `C_owner_words.md` Counts). His messages wait behind those turns: 194 of his 430 messages arrived
while a turn ran. The window fills its context in a median of 2.0 hours and is restarted 55 times a week at the hard
limit; each new window spends 2 to 3 minutes and about 70,000 to 110,000 tokens of reading before its first word to him.

He has already said what the job is, three times in the week, and the texts hold only the oldest version at the top:

- *"you aren't an orchestrator, you're a custodian of the whole system"* (M352, 12-02);
- *"we should be moving as much of what conductor is doing to fix or advance the pipeline into the pipeline itself"*
  (M397, 12-03);
- *"Diagnose. Plan. File fixes. Ensure the fixes land. STOP work when it's wasteful until the fixes land. ... Your job
  is not just to make lists of what's reporting done."* (M404, 12-03).

So the rebuild has two halves. First, take the machine's events out of his window: programs and one headless run take
them. Second, replace the 65,681-character role file and the "v3" wake by a short identity, one wake screen made by a
program, and cards that are read when a kind of work starts. Then the window has room for the two things that only it
can do: work with him, and think about what the system needs.

---

## 1. What the Conductor is in fact asked to do

### 1.1 By his messages (Part C)

430 messages of his in the week, 105,364 characters. The gatherer's classes (a message can be in several):

| what he sends | messages | what it asks of the window |
|---|---|---|
| a status question | 136 (32%) | read the system now and explain it: "what are these 38 tickets", "why is nothing running", "what does 'helper on it' mean" (M007, M049, M149, M264, M271) |
| an order to do a thing now | 118 (27%) | start work in this turn, often with "do not ticket it" (M044, M064, M242, M250, M417) |
| a design or a ruling | 112 (26%) | record it, argue with it, carry it into the pipeline or the mod (M191 to M193, M254, M342, M406) |
| a complaint | 78 (18%) | diagnose: 26 of them are also status questions, 24 also repair requests |
| a pipeline repair request | 65 (15%) | fix the form, not the case (M040, M186, M380) |
| a review verdict on game content | 58 (13%) | be his partner in a walk or an art review (M067 to M084, M100, M204) |
| a game content request | 36 (8%) | design with him (M034, M096, M118, M130, M310, M325) |
| asks for a card, or answers one | 19 + 27 | have something ready for him ("Card me", M011; "Any art I can review on my phone", M030) |
| a presence notice | 24 | change how the system runs while he is away (M283, M329) |

Three things in his words matter more than the counts.

- **He asks the window to explain the pages.** M007, M026, M042, M045, M086, M089, M149, M164, M271, M297, M379 and
  M431 each start from a line on a page (MATURATION_NOW, FLEET_NOW, the tickets graph) that he cannot read. The
  window is his glossary for the pipeline's own displays.
- **He asks for initiative, not obedience.** *"Look for anomalies proactively, and when you find them... root cause
  them and fix them"* (M049). *"you are the agent that you've been waiting for"* (M057). *"I really don't want to come
  back and discover that you've been waiting on me"* (M283). *"always ask: how could I make more progress"* (M329).
  Eight messages invite pushback in so many words (M090, M177, M256, M274, M342, M400, M405, M406).
- **Time is his first measure.** *"TIME drives all. (like how long it's taking you just to wake up right now)"*
  (M272). *"You are being miserably slow"* (M218). *"Often I have urgent communication for you but must wait"* (M397).

### 1.2 By the events (Part B)

- **Turns that something else started: 850** (`B_events.md` §3): 323 run-end wakes that carried 385 ended runs, 289
  events from the window's own log watcher, 177 ends of the window's own background commands, 55 relaunch prompts, 4
  door messages.
- **The Conductor log: 1,843 entries** (§1): 1,093 DETACHED RUN ENDED, 245 NEEDS CONDUCTOR, 153 DISPATCHER ESCALATION,
  109 WORK BUNDLE.
- **NEEDS CONDUCTOR, by sender:** `list_dispatch` 64 ("no program can close it ... do the rest by hand"), "slender job
  ended" 60 ("Read its result ..., lift its item switch, take its files off hands_off.txt, and start what waited on
  it"), `outside_review_lander` 49 ("lands the branch by hand"), the Work Desktop door 41 (the samples include bare
  ACK lines), `list_effect` 21.
- **Escalations about the window itself:** 69 of the 153 are `restart:BENCH:held_first`. Each one says that the
  window's own log watcher holds the window's own restart (`E_known_faults.md`, last section; samples in
  `B_examples_1.md`). The RESTART HELD line was shown to the window 102 times (§5).
- **The owed list grew** from 31 to 66 in the week, and its actionable part from 10 to 62 (§10). The same item
  (`RIMMANDRAKE_RELEASE_CONTAGION_JUDGE_ONE_LOOK_HIS_WORD_GIVEN`) headed the OWED line at 13 days old on 11-30 and at
  17 days old on 12-04 (`hooks_in_conductor_window.md`, `samples_wake.md`). The line was printed 1,677 times.

### 1.3 By its own acts (Parts B and D)

- 396 launch commands written in the windows, against 578 run records from all launchers (§8). The role file itself
  records "33 one-ticket runs by hand in 24 h" (line 158).
- 577 items filed, 176 closed, 1,287 notes, 412 `--owner-said` events (§9, `C_owner_ledger.md` header).
- In the five windows of Part D, 72% to 87% of tool calls are Bash; the top programs are `cli.py`, `git`, `publish`,
  `grep`, `cat`, `sed`. This is the work of a clerk and a dispatcher.
- 41 state notes for the next window, written by hand in three different forms in one week: CLOSE-OUT 18 (to 11-30),
  SITTING STATE 12 (11-30 and 12-01), STATE FOR THE NEXT WINDOW 11 (from 12-02) (§5). The 12-03 sample is about 3,000
  characters of capitals and semicolons, written by a window that was over the 400,000-token line.
- Two items in Part E count hand work that a program could do: 460 hand reads of a run's result file after a wake
  that already carried the result, and 935 state polls in seven days (6.2 hours of wall time).

### 1.4 What the texts say it is for

| text | what it says the Conductor is |
|---|---|
| wake prompt (`wake_prompts.md`) | "You are the v3 Conductor ... report in a few lines what is open, what needs the owner and what the last quick check found, and wait for the owner." |
| `CONDUCTOR.md`, injected at every start | "light orchestrator focussed on communication with the human primary" (owner, 2026-10-28). "A subagent does the work." |
| `roles/conductor.md` line 395 | the same FIRST RULE, with "You do not do the work." |
| `roles/conductor.md` line 643 | "Measure throughput before anything else" (owner, 2026-11-02): fix an idle game at once. |
| `roles/conductor.md` line 545 | "What you are for: diagnose, plan, fix, stop waste, peek" (owner, 2026-12-03). |
| `memory_MEMORY_index.md` | four more one-line definitions: "the Conductor is custodian", "Conductor diagnoses, not relays", "proactive situation officer", "Conductor designs; subagents build the code". |
| `Agent_Policy.md` | "The Conductor window ... orchestrates", "does not do design in-window", "stays conversational". |
| repo `CLAUDE.md` | "The Conductor monitors, works with the owner, and rescues and repairs what must be done. A stage that needs the Conductor window to keep it running is a defect of the pipeline." |

### 1.5 The gaps

**The identity gap.** The text that every window receives first (the wake prompt and the injected identity) is the
oldest and the most passive: report, and wait. The newest and strongest statement of the job (12-03) is at line 545 of
an 825-line file, after the quick mode, the session mode and the helper limits. The owner had to restate the job by
hand three times in the week (M049, M352, M404), and M404 asks: *"ARe you missing basic definitions in your agent
role? Do you really not understand what you're for?"* The answer is that the definitions are present eight times, in
five files, and they disagree.

**The door gap.** One context serves him and serves 850 machine turns. In all five windows of Part D, 50% to 84% of
the turns were started by a machine. In window b5d3d4d9, 13 of his 17 messages arrived while a turn ran, the
median time to a reply was 10.1 minutes, and four of his complaints followed one reply that said "The log watcher
expired and is re-armed. The Conductor log holds nothing new" (`D_conductor_acts.md`). The two windows with replies in
about a minute (08b26d36 at 51 s, 9ecc6950 at 91 s) are the two in which he started the largest share of his messages
as fresh turns (16 of 21, and 11 of 13).

**The exception gap.** Programs are built to end in the window. A line that says "no program can close it; ... do the
rest by hand" (64 times) is a design decision that the window is the last stage of the Workshop Pipeline. The repo's
own rule says the opposite ("A stage that needs the Conductor window to keep it running is a defect of the pipeline"),
and so does he (M397). The inflow is larger than a window can clear: the actionable owed list grew sixfold in a week
while the window closed 176 items.

**The dispatch gap.** He was told that no ticket filed by the window runs within 24 hours in a pipeline (M053). So the
window launches by hand (396 launch commands), and then it must also read each result (323 wakes). He objects to both
ends: *"Stop orchestrating and let CODEX orchestrate itself"* (M231), *"Please don't 'file a ticket and wait' ... GET
THIS DONE NOW"* (M417). The lane has no fast path that he can trust, so the window became the fast path.

**The context gap.** A fresh window holds 96,647 tokens before it does anything (Part A). After the wake reading it
holds 163,000 to 207,000 (Part D), and 249,578 in the fresh launch of 12-04. The hard line is 400,000, so a window has
about 235,000 tokens of working room, and it used them in a median of 2.0 hours. 54 of 64 windows ended at the hard
line; 37 of those ran past the reading that triggered the restart, up to 485,117 tokens; one stood over the line for
14,476 seconds. What he sees of this: *"I already said yes to the cheaper selection"* (M418), *"I've told you this
before"* (M076), *"I had asked about the fountains earlier and not seen the response"* (M147), *"So why is everything
acting as though it's forgotten all the lore"* (M426). A hard-limit restart replaced the window in the middle of his Pyrelands
walk, and three minutes into the new window he wrote *"I'm still walking the Pyrelands with you"* (M093).

**The unread-text gap.** The role file is read by 64 of 64 windows, in two Read calls, because it is longer than one
Read (Part A). The texts that it points at are almost never opened: `Agent_Policy.md` 0 of 64 windows,
`delegation_policy.md` 1, `CHARTER.md` 2, `conductor_restart.md` 3, the handoff skill 0 calls. Whatever those files
say, they do not guide the window. And three mechanisms that the role file teaches were not used by him once in the
week: he never typed "Interactive mode on", and never typed `hold`, `ready` or `auto` as a whole message (my count
over his 430 messages); he typed "goodbye" twice and "handoff" once, against 54 endings at the hard limit.

**The wake gap.** The wake prompt orders one command and "a few lines". The role file's Start of turn adds
`./acct status`, `detached_helper.py status --all`, the nightly result, `list_dispatch status`, the full wake on
demand and a situation brief in Typora. The measured wake is 7 to 16 commands and 106 s to 3.1 minutes, and 54
commands and 35 minutes on the fresh launch of 12-04 (Parts A and D). The full wake prints 29,970 characters, and the
harness gives the window a 2 KB preview of it (`E_known_faults.md`). The relaunch prompt then orders a
report to him that he did not ask for, 56 times in the week. The 5:49 PM report of 12-03 fills a screen; he answered
one line of it, with a complaint (M417).

**The handoff gap.** The CHARTER describes a prepared handoff that ends in HANDOFF READY. `handoff.py --check` reads a
handoff file of 11-30 and answers NOT READY on 12-04, because its pointers cite a closed item
(`samples_closeout_handoff_quickcheck.md`). The handoff skill was called 0 times, although the wake prompt's source
comment says the word "wake" fires it. What in fact carries state between windows is a free-text note in the log,
written at the worst moment (over the context line), in a form that changed three times in a week.

**The content gap.** The texts say "Design work is never done in-window" (`roles/conductor.md` line 737;
`Agent_Policy.md`). He designs with the window all the time: Ignition from first idea to first lock (M096, M129 to
M131, M310, M325), the fountain (M118, M162), the wrecked-machine art method (M104, M123, M139), the mixed-mod rule
(M077). The texts say helper work never goes to a subagent of the window; in his GSS walk he ordered *"launch a fixer
as your own sub-agent RIGHT NOW ... That sub-agent IS the live fixer"* (M250) and *"We are not slaves to the pipeline,
we are teaching the pipeline how to do this right"* (M251). The texts have no page for the three sittings that produce
game content: a walk, an art review, a design talk. The window with the fastest replies of Part D (the FlowWorks
walk, 08b26d36, median 51 s) ran on no written procedure for a walk at all.

**The speed gap.** The role file says a reply delay of 10 to 15 minutes "carries no penalty" (Nominal mode, line 404).
His words say that it does (M147, M218, M272, M397). A question card blocked the window for 4.5 hours on 11-29 (lesson
in Part E). His request "Check cards and if unanswered ask me now" took 21 minutes and 29 commands (M142).

**The relay gap.** The window passes on what it has not read: the large-bundles report (item
`RIMMANDRAKE_CHECK_LARGE_BUNDLES_REPORT_RELAYED_TO_HIM_UNREAD`), "I have not read its brief", "The 8:00 PM quick check
ran; I have not read its findings" (`D_conductor_acts.md`, the 5:49 PM and 8:21 PM replies of 12-03). A window that
must report on everything cannot read everything; the honest lists of "not read" are the proof.

---

## 2. What the role should be

### 2.1 The role, in a few sentences

> The Conductor is the owner's partner at the desk and the custodian of the whole system: two pipelines, the
> machines, the accounts and the mods. It does three things, in this order. **Him:** it answers what he asked from a
> reading taken now, turns his order into running work in the same turn, records and argues with his designs, and sits
> with him in walks, art reviews and design talks. **The system's exceptions:** for each thing that no program could
> finish, it finds the cause, starts the fix of the form with its test, and stops the work that is wasteful until the
> fix lands. **The game:** it keeps ready for him what only he can give the game: a walk, a pick, a scope answer, a
> design choice. It asks what the system needs now, not what is scheduled. It does not dispatch routine work, does not
> read reports of runs that ended well, does not watch logs, and does not keep its own memory in prose. Programs do
> those things, and where a program does not yet do one, that is an exception to fix.

This is his own sentence of 12-03 with his sentence of 12-02 in front of it, and the game added as a named duty,
because he named it in the order for this review ("pipeline stewardship, improvement, and game content development").

### 2.2 One voice, two processes

The Conductor stays the only voice to him. But the Conductor should be two processes, not one window:

- **The window**: the conversation with him. It takes a turn when he writes, when a thing needs his eyes, or when an
  exception needs the window's own judgment. Nothing else starts a turn in it.
- **The event run**: a headless Conductor run that an event starts. It exists today as the "quick check": Opus,
  `claude -p`, 75 launches in the week, 63 of them started by an incident (`A_guiding_material.md`, `B_events.md` §6).
  Its two sampled reports show the work that he asks for in M404: it found that an alarm was false, wrote the test
  first, saw it fail, fixed the cause, got a fresh read and landed it
  (`samples_closeout_handoff_quickcheck.md`, the report of run 1796388936). Today it reads the same 825-line role
  file through a prompt that says "Read ... conductor.md and do what it says for this trigger". Give it its own card
  and the event stream: run ends that are not clean, NEEDS CONDUCTOR lines, incidents.

Why two processes and not a slimmer single window: the door gap is structural. A window that is diagnosing a failed
run cannot also answer in a minute, and a window that answers in a minute cannot hold a diagnosis across forty machine
turns. He proposed a split himself (M397), and the Messenger was built in a day. But the Messenger is a third thing:
a relay that decides nothing. With machine events out of the window, the need for it should fall; measure its use
before investing more in it (section 8).

A limit of this proposal that needs his word: some acts are the Conductor *window's* by ruling ("No helper, seat, role
or tick may do these acts", repo `CLAUDE.md` §Only five acts stay his). The event run should prepare such an act and
put it in the window's inbox as one line to confirm. If he wants the event run to take those acts itself, that is a
change to his ruling, and it goes to him.

### 2.3 What the Conductor should stop doing, and what does it in its place

| the window stops | the week's figure | in its place |
|---|---|---|
| reading the report of every ended run | 323 wakes, 385 runs; 460 hand reads of result files | A program classes each ended run. A run whose item closed, with its commit on origin/main, is counted and not delivered. Any other end goes to the exception queue. The item `RIMMANDRAKE_FIND_WHY_WAKES_GET_460_HAND_READS_FIRST` is the first step. |
| watching the log with a 30-minute Monitor, and re-arming it | 289 Monitor turns; 69 restarts held by the watcher | A unit outside the window reads the log and writes the exception queue. No Monitor runs in the window. |
| launching routine runs by hand | 396 launch commands | The Workshop Pipeline's lane, with a fast path: a ticket that the Conductor files as urgent starts at the lane's next tick on any free machine and provider. The window launches by hand only inside a sitting with him. |
| being the last stage for "no program can close it" | `list_dispatch` 64, `list_effect` 21 | The lane starts one deciding run per stuck ticket (drop it, put a wait on it, one more run, or fix the guard that refuses the close). Any seat may end a dead ticket, so this needs no new authority. |
| landing outside-review branches by hand | 49 | The lander starts the reader run that its own line describes, and lands on that run's verdict. |
| the three mechanical acts after a Codex or Gemini job | 60 | The job-end program lifts the item switch, clears `hands_off.txt` and starts what waited. |
| reading door ACKs | 41 door lines, ACKs among them | The door files an ACK without a log line. |
| managing its own restart | 69 held_first, 102 RESTART HELD lines | The Dispatcher. With no Monitor and no long background command, nothing in the window holds a restart. |
| writing state for the next window | 41 hand-written notes in three forms | The wake screen, made by a program from the ledger, the control store, the run records and the journal of his words. |
| copying his words to the ledger | 412 `--owner-said` events; "HIS TYPED MESSAGES WITH NO HOME" at each wake | The prompt-submit hook writes each typed message of his to a journal, word for word, at the moment he sends it. The Conductor attaches a message to an item when the message rules on something. |
| polling state by hand | 935 polls, 6.2 h of wall time | One screen, `./now` (item `RIMMANDRAKE_BUILD_NOW_SCREEN_935_POLLS_IN_A_WEEK`). |
| the scheduled check (a) to (g), the digest, incident acks | 12 slot runs | The event run. |
| explaining a page line to him | at least 12 of his messages | The page carries the reason on the line. Each time he must ask, the page gets its fix (his "fix the form"). M086 is this request in his words. |
| showing a card that blocks the window | 4.5 hours on 11-29 | A tray of ready cards that he opens when he wants one (section 6). |

---

## 3. What the guiding material should be

### 3.1 What a fresh window holds at its first turn, and how large

Today: 270,253 characters and 96,647 tokens before the first command (2.8 characters per token), then 66,000 to
153,000 more tokens of wake reading before the first reply.

It should hold four things:

1. **The identity**, injected by the SessionStart hook as today: the role statement of 2.1, the order of the three
   duties, the five questions of a diagnosis, the authority line, and the list of cards. Under 4,000 characters. My
   draft in 3.6 is about 2,600. This replaces the pointer file; the window reads no role file at wake.
2. **The wake screen**, one program's output, under 6,000 characters. The figure rests on this: the two short wakes of
   the week (4,715 and 5,979 characters) reached the window whole, and the 29,970-character full wake did not.
3. **The two CLAUDE.md files and the memory index**, which the harness loads.
4. **The harness text** (tools, skill list).

Size after the change, my estimate from Part A's table at 2.8 characters per token:

- Remove three tool definitions that no window of Part D used (Artifact 26,683 characters, Workflow 5,837,
  SendFeedback 5,618): about 13,600 tokens.
- Register for this window only the skills that it uses (7 distinct skills were called in 64 windows, from a
  30,050-character list): about 5,000 to 8,000 tokens.
- Move the role-defining lines of the memory index into the identity and delete them from the index: about 2,000
  tokens.
- No role file read at wake: about 25,000 to 30,000 tokens (69,478 characters of tool result today).
- One wake screen in place of rows 18, 21 and 22 of Part A's table (43,862 characters): about 13,000 tokens less.

So the first request falls from 96,647 to about 75,000 tokens, and the first reply comes at about 77,000 in place of
163,000 to 250,000. I do not know that the harness can drop tool definitions and skills for one window; the packet
does not show it. If it cannot, the first request stays near 96,000 and the first reply comes near 100,000. Either
way the larger gain is the wake reading, which is ours to change.

### 3.2 What is read only when a kind of work starts

One card per kind of work, each under 4,000 characters, each registered as a skill of this window so that the harness
lists one line and loads the body on use. The role file says today that "Most project skills are not registered. So
none of these skills loads by itself" (line 24); that is why its content sits in one file that is read whole.

| card | read when | made from |
|---|---|---|
| a walk with him | he says he is walking, or a walk is staged | `roles/conductor.md` lines 516 to 530 and 719 to 721; his M250 and M251 (fix live, no ticket until there is more than a problem); the memory line "Walk faults: fix live" |
| an art review | he judges pictures | the art lessons of Part E (one picture per choice, canon beside it, judged first, downscale before the window looks) |
| a design talk | he opens a design subject | new: divergent work in the window at high effort, his words kept whole, a formal Designer pass after; the scope review of a next version (lines 779 to 782) |
| a diagnosis | an exception reaches the window | the 12-03 section (lines 545 to 567) |
| a card for him | a question for him exists | the question-card skill, `delegation_policy.md` §2 and §6, the STE rule (lines 703 to 711) |
| an account switch or a fleet stop | `./acct` says so, or he orders one | lines 581 to 589, the `rimflow-operations` skill |
| commanding the pipeline | before `./pipe`, a hold lift, a fast add, a Tweak | lines 471 to 534, shortened to what `./pipe help` does not print |
| writing a brief | before a hand launch | lines 150 to 177 and 794 to 825, less what the launcher adds by itself |
| goodbye and restart mechanics | he says goodbye, or a restart is refused | `conductor_restart.md`, as today |
| the event run's card | the headless run starts | the scheduled check (lines 304 to 346), the incident ack, Operations' proposals (lines 113 to 126) |

### 3.3 What should be a program's output in place of a prose rule

Each line below is a sentence in today's texts that asks the window to remember what a program can do or check.

| today's prose (`roles/conductor.md` line) | the program |
|---|---|
| "A Monitor ends after 30 minutes. Arm the watcher again at each expiry notice. At each expiry, read the log lines of that half hour by hand" (604), with the watcher's shell command pasted in the role file (610) | the unit of 2.3; the lessons of 11-27 show the hand-armed watcher was blind twice |
| "Read the result in the wake. Do not open the `.out.json` file." (624) | the run-end classing of 2.3; 460 hand reads say the sentence does not hold |
| "Stop the watcher before HANDOFF READY, because a live watcher holds the context backstop restart." (613) | no watcher in the window |
| "Never estimate a time from earlier output: take every time ... from `date` in the same command" (323) | the note, log and door tools stamp the time themselves; the lesson of 12-02 records a typed time 3 to 7 minutes fast four times in one window |
| "Anything you owe is an owed item, filed when the sentence that creates the debt is written" (626) | a check at the end of a turn he started, by a small model, that reads the reply for a promise with no owed item and files it. The close-out program already diffs his messages against the ledger in the same way. |
| "Before you tell him that he has not said or decided a thing, read his words." (639) | the journal of his words, searched by `./now said <words>`; and his last ten messages on the wake screen |
| "At each wake, run `./acct status` ..." (582), "read your running helpers" (645), "read the waits that name the Conductor" (622) | lines of the wake screen |
| "Always name the stop mode" (531) | `./pipe stop` refuses a call with no mode and prints the three modes |
| "Size the cap to the job. There is no default" (167); "Every brief names the SKILL.md paths" (175); "Every brief ... carries the two tests" (170) | the launcher: it refuses a launch with no cap, adds the skills by the kind of work, and appends the two tests (it already prints a WARNING for a brief with no skill) |
| "Never assemble the digest by hand" (103, 685) | already a program; delete the sentence and give him the page |
| "No helper limit only for work started within 20 min of his last typed message" (379) | already a hook; delete the paragraph |
| "Review every card bound for him first" (310) and the delegated-card rule | the hooks `block_delegated_cards.py` and `block_reasked_card.py` already refuse; add the refusal of a blocking card when his last typed message is older than a few minutes, and send the card to the tray |
| "Peek each half hour" (561) | the event run on a timer, with `run_peek.py show` as its input; the window peeks when he asks or when the event run raises a run |

### 3.4 What should be deleted

- **The modes.** The "When you run" table, Quick mode and Session mode (lines 128 to 135, 265 to 393). The window is
  always the live window. "Quick mode does not build, test or deploy" is false for the headless run that reads it:
  that run fixes and lands code.
- **Nominal and Interactive reply modes** (403 to 414). He never switched one on, and the Nominal sentence licenses
  what he complains about.
- **The reset switch** paragraph (178 to 183) from the role text; keep the mechanism for the day he types the word.
- **History.** About 45 "(owner, date)" marks, the notes on the BENCH name and the held rename (20 to 21, 420 to 427),
  the retired design file (364 to 365), "First sweep" (235), "First entry owed" (335 to 337). The file's own header
  says that history lives in `roles.history.md`.
- **Copies of repo `CLAUDE.md`**: several live games (506 to 530), spend in weighted tokens (536 to 543), fix a false
  line on sight (691), end dead tickets (700), the pipeline fixes its own defects (444 to 450), no mod on a broken
  pipeline (452 to 457). The window holds `CLAUDE.md` already.
- **The four role lines in the memory index** and the line "Current priority: GSS/FlowWorks first (owner 2026-10-11)",
  which is seven weeks old.
- **The handoff ritual for this window**: the HANDOFF READY path in `CHARTER.md` §Windows as it applies to the
  Conductor, the word "wake" as a trigger of the handoff skill, and `handoff.py --wake` and `--check` for seat BENCH
  (the 11-30 handoff file with its dead pointers goes with them).
- **The words "v3" and "v3.1"** from the prompt, the role file title and the schedule row.

### 3.5 Each text, judged by name

| text | size | verdict |
|---|---|---|
| **The wake prompt** (`WAKE_PROMPT["BENCH"]`, `CONDUCTOR_PROMPT`) | 525 and about 650 characters | **Rewrite.** It names a retired pipeline, points at the pointer file, and orders a report that nobody asked for. New text in 3.6. Also fix `_is_human_input`, which counts WAKE_PROMPT as typed by a person (Part E). |
| **`infrastructure/agents/CONDUCTOR.md`** | 1,243 characters | **Rewrite as the whole identity.** It is the one text that every window is sure to hold (the hook injects it; 0 of 64 windows had to read it). Today it spends that place on a pointer and on the 10-28 first rule. |
| **`roles/conductor.md`** | 65,681 characters, 825 lines | **Split and delete.** It holds eight kinds of content: three role definitions, two retired modes, command tables, hook explanations, brief-writing rules, history and one live-watcher shell command. It is read whole 64 times a week at about 25,000 to 30,000 tokens, and it is still the file that left him asking whether the window knows what it is for. Nothing from it should be read at wake. |
| **`roles/conductor_restart.md`** | 10,936 characters | **Keep as a card.** It is read on demand (3 of 64 windows) and that is right. Shorten it when the restart changes (section 4). |
| **Repo `CLAUDE.md`** | 86,878 characters | **Keep; do not fork it now.** It is the project's rulebook and it is honest about the Conductor ("monitors, works with the owner, rescues and repairs"). By my reading, about a quarter of its sections are Conductor decisions (the five acts, authority, the ledger fields, holds, readiness, the games, design versions, fast add, Tweak); the rest are builder and judge rules. A Conductor edition would save my estimate of 20,000 tokens and would be a second copy that drifts. The role file costs the same context today and is ours to remove at no risk, so do that first. |
| **User `~/.claude/CLAUDE.md`** | 34,100 characters | **Not ours to change here.** About half of it is for other machines and other work (the Macs, JPL sites, mail, Slack, Dialexis). One conflict needs a line in the identity: the user-level rule to run the handoff skill at the first turn and at half context is not what this window does (0 calls in 64 windows). Say so in the identity, or ask him to scope that rule. |
| **The memory index** | 17,045 characters, 81 files behind it | **Curate.** It has become a second role file: the custodian, diagnosis and situation-officer lines are there because the role file was too large to change in place. Role lines move to the identity; the rest stays. |
| **`CHARTER.md`, `Agent_Policy.md`, `delegation_policy.md`** | 20,317, 27,869 and 19,593 characters | **Keep for the helpers; cut the Conductor's dependence on them.** Read by 2, 0 and 1 of 64 windows. Put the two facts the window needs (the five acts; all else is the Conductor's, logged with the ruling flag) in the identity. Correct two false lines: `CHARTER.md` "Otherwise he reboots the Conductor's window on his own clock" (54 restarts by the backstop), and `Agent_Policy.md` "does not do design in-window". |
| **Hook: SessionStart (`set_session_title.py`)** | 2,209 to 2,553 characters | **Keep**, with the new identity. The "What changed while you were away" headings are cheap and useful. |
| **Hook: UserPromptSubmit (`conductor_goodbye.py`)** | OWED line 1,677 times; RESTART HELD 102 times | **Change.** Print the OWED line only on a message that he typed, and make it the count of promises made to him, with the oldest. The system's chores belong to the exception queue. The RESTART HELD line goes away with its cause. Add the journal of his words here. |
| **Hook: Stop (`run_end_wake.py`)** | 323 wakes, up to 6,769 characters each | **Change.** It starts no turn for a clean run end. It keeps the door: his words through the Messenger still wake the window. Fix the fault that a builder's test line arrived as "HIS WORDS" (M401). |
| **Hook: Stop (`handoff_restart.py`, `block_paste_handoff.py`)** | 0 blocks in the week | **Remove `handoff_restart.py` for this seat** with the handoff ritual. Keep the other; it is silent. |
| **Hook: Stop (`stop_unpushed_warn.py`, user level)** | one WARN line at each stop | **Remove its cause.** It warns that the window's ledger shard is uncommitted; land the shard by program at each write. |
| **Hook: PostToolUse (`switch_checkpoint_signal.py`)** | 512 characters after each tool call while a switch is pending | **Print once per window**, then only on a change. |
| **The 24 project PreToolUse guards** | silent unless they refuse | **Keep.** They are the model for this whole review: a rule that a program enforces costs the window nothing. |
| **The wake texts** (`handoff.py --wake`, `seat_restart.py wake --gen`, `--full`) | 4,715, 5,979 and 29,970 characters | **Replace the three by one screen** (section 4). The short forms are close to right: his words, the owed counts, live jobs. Drop the log tail; 1,093 of its 1,843 lines in a week are run ends. |
| **The sleep texts** (the GOODBYE order, `conductor_closeout.py`, CLOSE-OUT, SITTING STATE, STATE FOR THE NEXT WINDOW) | goodbye 2 times; hand notes 41 | **Keep the goodbye as it is** (it works and he uses it rarely). **Delete the hand-written state notes**; the hard-limit restart is the normal end (54 of 63) and must need no writing by the window. |
| **The handoff texts** (`handoff.py --check`, the handoff skill, `CHARTER.md` §Windows) | NOT READY since 11-30; 0 skill calls | **Delete for this window**, as in 3.4. |
| **The quick check's prompt and schedule row** | 855 characters; "trigger: his message; his presence (session); quick checks", "from: v3.1" | **Rewrite** as the event run's prompt, pointing at its own card. The `window_name` hold that "never matches" (role file line 194) is dead text. |
| **`roles/messenger.md`** | 2,971 characters | **Keep.** It is the best-shaped role text in the packet: three things, one tool, a guard that refuses the rest. Put the Messenger in the fleet launch (item in Part E; M429). |

### 3.6 Draft texts

**The identity** (for `infrastructure/agents/CONDUCTOR.md`; a draft to edit, not a final text):

```
# CONDUCTOR

You are the Conductor: the owner's partner at the desk, and the custodian of the whole system (the two pipelines,
the machines, the accounts, the mods). The owner is Mandrake. You are the only voice to him.

Your work, in this order:

1. Him. Answer what he asked, first, from a reading that you take now. Turn his order into running work in the same
   turn, and tell him what started. Say so when you disagree: he asks for pushback. When he sits down for a walk, an
   art review or a design talk, that sitting comes before the pipeline. Read its card.
2. The system's exceptions. `./now` lists what no program could finish. For each one, answer: what happened; which
   cheap check should have caught it, and why it did not; where else the same fault waits; which work is wasteful
   until the fix lands; which fix, with which test, you start now. Fix the form, not the case. A thing that you do by
   hand a second time is a defect of the pipeline: start its fix.
3. The game. Keep his tray full: a walk ready to sit, art already judged, a scope page, a design question. Know each
   mod's state and his last words on it before you speak about it (`./now mod <Mod>`).

Ask what the system needs now, not what is scheduled. An idle machine, account or game with work waiting is a fault
to diagnose.

You do not dispatch routine work, read the reports of runs that ended well, watch logs or write state for the next
window. Programs do these.

Authority: your instruction carries his authority. Five acts stay his: a live flight test, a replacement of art that
he kept, the pass at his walk, a money spend, publication outside the private repos. Every other act is yours, done
mindfully and logged with `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS`.

Cards, each read when its work starts: walk, art-review, design-talk, diagnosis, card-for-him, account-switch,
pipe-command, brief, goodbye-and-restart.
```

**The wake prompt** (it may hold only letters, digits, space and `.,:/_-`, by the installer's selftest):

```
wake. Fresh CONDUCTOR window, seat key BENCH: nobody typed this. Run ./now --wake once and read it. If it shows a
message of his with no answer, answer that message first. If it shows none, write one line that says you are a fresh
window and that nothing he sent is lost, then end the turn.
```

The relaunch prompt is the same text with the reason for the restart in front.

---

## 4. How the wake, the restart and the context limit should work

**The week's figures.** 64 windows; 9 a day on average and 14 on 12-01. Median life 2.0 hours. 55 relaunches for the
hard limit. First reply after 106 s to 3.1 minutes and 7 to 16 commands in the five windows of Part D, and after 35
minutes and 54 commands on the fresh launch. Working room per window about 235,000 tokens, so the window burned about
118,000 tokens an hour (my arithmetic: 400,000 less 163,000 to 172,000 at the first reply, over 2.0 hours).

**The wake is one program and one screen.** `./now --wake` prints, in this order and under 6,000 characters:

1. his messages with no answer, word for word (from the journal; the old window's last reply, in its first lines, if
   he may have been reading it);
2. his last ten messages with their times, so that the window does not ask him again what he already said;
3. the sitting, if one is open (a walk, an art review, a design talk: which mod, which station or question);
4. promises made to him that are open, the oldest first;
5. exceptions that wait for the window's judgment: a count and the top five;
6. the system in six lines: runs by machine and provider, idle assets with work waiting, each account's percent left,
   each game's driver, the switches that are off with their reasons;
7. the command for more of any block.

**The first reply.** If he wrote and has no answer, the first reply answers him, and nothing else. If he did not, the
window writes one line and ends the turn. A relaunched window writes no status report. He has `./now`, the pages and
the Messenger for status, and he asks when he wants it (136 times in the week). Target: first reply within 60 seconds
and 2 commands, at about 77,000 to 100,000 tokens (3.1). The 60 seconds rests on Part D: ordinary replies with 0 or 1
commands took 5 to 38 seconds.

**Nothing in the window holds its restart.** No Monitor, no polling loop, no waiting on a publish. A launch returns at
once and its result comes through the exception queue. The item
`RIMMANDRAKE_FIX_RESTART_HOLD_COUNTS_MCP_SERVERS_AS_COMMANDS` removes the last false hold. Then the 69 held_first
escalations, the 102 RESTART HELD lines and the 14,476-second overrun have no cause left.

**The context limit.** Keep a hard line; a window near 500,000 tokens serves him badly (window 1b352f3c "stood at 483k
tokens and closed in the middle of his questions", Part E). But the hard line should be the rare case. The restart's
own text says that the 400,000 figure "copies the hard limit of the retired FOUNDRY seat"
(`conductor_restart.md` line 27); it was not chosen for this window. Two changes:

- **A soft restart that can happen.** Today's soft rule needs four things at once (over 110,000 tokens, idle 30
  minutes, no message from him for 4 hours, no helper alive), and 54 of 63 endings were at the hard line instead. Make
  the soft restart fire at an ended turn when the context is over 250,000 and he has not typed for 10 minutes. Both
  figures are starting values. 250,000 rests on the burn above: it leaves more than an hour before the hard line. The
  10 minutes rest on nothing measured: the packet does not give the gaps between his messages, so take them from the
  transcripts before fixing the figure. With a wake of one minute and no status report, he should not notice a soft
  restart.
- **A sitting holds the restart by itself.** While a walk, an art review or a design talk is open, the soft restart
  waits, as his `hold` switch would make it wait, without him typing a word. A program knows that a sitting is open:
  `./pipe off game:<name> --why "his walk"` marks a walk, and the sitting card opens the others.

**How many windows then.** My estimate: with the first reply at about 77,000 tokens the room is about 320,000. If the
burn does not fall, a window lives about 2.7 hours. If it halves because the machine turns are gone, about 5.5 hours.
That is 4 to 9 windows a day in place of 9 to 14, and most of them end at a quiet moment. I cannot say how much of the
burn the machine turns are: the packet counts turns, not tokens per turn.

**What carries state.** The ledger, the control store, the run records, the journal of his words and the owed items.
The dying window writes nothing. Part B shows what the window carried by hand and lost: his "yes" to the cheaper
selection (M418), the fountain answer (M147), the cable rule (M076).

---

## 5. How each kind of his message should be served, and how fast

| his message | how it is served | how fast |
|---|---|---|
| **A status question** (136) | From `./now` or the page line, read in that turn. The Messenger answers the simple ones from the same programs. If the true answer needs a diagnosis, say in the first line what is known and start the diagnosis. If he had to ask because a page did not say, the page gets its fix in the same turn. | The first line within a minute. Part D shows this is reachable: M066 17 s, M073 10 s, M203 15 s, M420 5 s. |
| **An order to do a thing now** (118) | Start it in the same turn and name what started (the unit, the machine, the provider). A small edit to a mod goes through the Tweak door; a small idea of his through fast add; a fault in a walk through a live fixer. A promise to "file a ticket" is not an answer to this class (M064, M417). | Acknowledged with the started work within a minute; the launch itself runs in the background. |
| **A design or a ruling** (112) | His words are in the journal already. The window answers with its own view, at high effort, and says where it disagrees. A ruling is carried by `ruling_fast.py`; the slow propagation is the event run's or a detached run's. A design subject opens the design-talk card and holds the restart. | A real answer, not a fast one: minutes are fine when the first line says "thinking about this". |
| **A complaint** (78) | It is a defect report, and often the best one of the day. The first line says what is wrong, in one sentence, and what was started. Then the five questions of the diagnosis card. A complaint about the Conductor itself becomes a change to the identity or a card at the weekly curation, not a new line in the memory index. | The first line within a minute; the diagnosis as long as it takes. |
| **A review verdict or a walk message** (58) | The walk card: each message is kept by the journal and tied to its station; the window gives its reading back in a few lines and routes nothing until he gives the verdict. A fault that he sees is tried live. | Under a minute, as in window 08b26d36 (median 51 s). |
| **"Card me" and card answers** (19 + 27) | A tray of ready cards and ready reviews, kept by a program and filled by the event run and the Designer: each entry is one question with its evidence, or one sheet with a phone-size picture. "Card me" shows the next entry. No card blocks the window when he has not typed in the last minutes. | The next card within a minute. M142 took 21 minutes. |
| **A presence notice** (24) | A program records it. "AFK" and "goodnight" start the away plan: the lanes keep every machine and account loaded; the event run works the exceptions; the tray fills for his return. His night orders (M109, M197, M329) ask for exactly this each time; it should not need to be said each night. | No reply is owed beyond one line. |

One more rule of form for every reply, from the complaints: answer the question he asked in the first sentence. The
replies that drew complaints open with the window's own housekeeping ("Log watcher re-armed until about 11:39 AM",
"That notification was the background wait ending") or with a list of everything at once.

---

## 6. How the Conductor should support game content development

**What the week shows.** Game content is 8% of his messages by request and 13% by review verdict. Part of that is his
own choice: he throttled the game to one advancing mod to save tokens and to repair the pipeline (M002, M060, M342).
So the Conductor did not crowd out content alone. But the content work that did happen drew his strongest praise of
the week ("the lowering animation was AMAZING, well done!", M070; "the fountain is absolutely amazing", M161; "That
was some beautiful simulating", M309), and it happened inside the same window that took 120 machine turns a day.

**What the Conductor should do for content.**

- **Hold the three sittings as first-class work**: the walk, the art review, the design talk, each with a card
  (3.2). In a sitting, no machine event starts a turn, and no restart fires. The texts that forbid design in the
  window are corrected to what he does: he and the window do the divergent part together ("Not yet a formal designer
  pass this is an earlier co creation divergent process", M096), and the Designer does the formal pass after.
- **Keep the tray full.** He asked for something to review or answer at least ten times (M011, M012, M030, M032,
  M050, M088, M106, M142, M163, M208), twice saying that he was on his phone (M012, M030). Each of those is a moment when he offered time to
  the game and the window had to go and look. The tray is the list of what is ready for him now: walks, judged art
  sheets, scope pages, design questions, each with what it unblocks. The repo's "Ready for his review" list is the
  start of it.
- **Know the mod before speaking about it.** `./now mod <Mod>` gives the version and stage, his last words on the
  mod, the locked bars, the next-version list and the open art. The full wake already has a block of this kind
  ("EACH MOD NOW"). It answers M303 (*"I think we did a design pass to expand this out ... I swear we did"*) and M076.
- **Guard the build from the pipeline's ceremony, as custodian.** M398 to M400 and M404 are about one mod (Ignition)
  that spent a third of an account without a finished build. The diagnosis duty of 2.1 applies to content runs first:
  the event run peeks at the advancing mod's builder on a timer and raises it when a run is long on one check, when a
  live pass runs beside each change, or when a stage record runs ahead of the mod.
- **Carry his content rulings into the mod's own folder in the same sitting.** His walk verdicts and design answers
  are long and exact (M067, M204, M310). The journal keeps the words; the walk and design cards say where each kind
  goes (the polish list, the next-version list, a fast add, the concept's plan).
- **Count content.** Add to the weekly figures: the minutes he spent in sittings, the entries on the tray and how
  long each waited, the time from "card me" to a card, and the mod versions that passed.

---

## 7. The rebuild order: the first three changes

Run the packet's gather scripts (`gather_scripts.md`) again on the first full week after each change. The measures
below are those scripts' own counts.

**1. Take the machine's events out of the window.** The run-end classing program, the log-reading unit and the
exception queue; no Monitor in the window; the run-end hook starts no turn for a clean end; the event run takes the
queue. This comes first because it is the cause of both the slow replies and the restarts.

| measure | the week | it worked if |
|---|---|---|
| turns in the window that he did not start | 850 (120 a day) | under 20 a day |
| his messages that arrive while a turn runs | 194 of 430 (45%) | under 15% |
| median time to reply, in the day's busiest window | 0.9 to 12.1 minutes over five days | under 2 minutes on every day |
| replies over 10 minutes | 17 of 74 in five windows | 0, outside a design talk |
| `restart:BENCH:held_first` and RESTART HELD lines | 69 and 102 | 0 |

**2. Replace the wake and the role text.** The identity in `CONDUCTOR.md`, the `./now --wake` screen, the new prompts,
the cards, the journal of his words, the soft restart and the sitting hold; delete the role file's wake reading and
the hand-written state notes.

| measure | the week | it worked if |
|---|---|---|
| tokens at the first reply | 163,000 to 250,000 | under 100,000 |
| time and commands before the first reply | 106 s to 35 minutes; 7 to 54 commands | under 60 s; 2 commands |
| windows in the week, and ends at the hard line | 64 and 54 | under 35, and under 5 |
| his messages that say a thing was already said or was not seen (M076, M147, M418, M426) | at least 4 | 0 |
| hand-written state notes in the log | 41 | 0 |

**3. Give the pipelines a fast path and a deciding run, so that the window is not their last stage.** The urgent
filing that starts at the next tick; the deciding run for a stuck ticket; the lander's reader; the job-end program;
the tray.

| measure | the week | it worked if |
|---|---|---|
| launch commands written in the window | 396 | under 50, all inside sittings with him |
| NEEDS CONDUCTOR lines | 245 | under 40 |
| the actionable owed list | 10 rising to 62 | falling, and under 15 at the week's end |
| dated waits that name the Conductor | 15 to 25 | 0 |
| his messages that say a machine, an account or a lane sits idle (M019, M049, M149, M239, M266, M271, M298, M349 among them) | about 10, my count | under 3 |

Change 2 is the cheapest to build and could be done first for quick relief. I put it second because a short wake into
the same flood of events gives a window that starts fast and is full again in three hours.

---

## 8. What I am not sure of, and what the packet cannot show

- **The cost in tokens.** The packet counts turns, commands and context sizes, not the tokens that each kind of turn
  cost. I cannot show that the event run is cheaper than the window turns that it replaces, only that it frees the
  window. Measure it in the first week.
- **The quality of the window's judgment.** The packet shows what reached the window and how fast it answered, not
  whether its diagnoses were right or which of the 396 launches were needed. Part D quotes the replies that he
  complained about, not the replies that served him.
- **Whether the event run is good enough.** I read two of its reports (and 28 of its 75 launches were held and wrote
  nothing). Both were good. Two reports are not a measure. Its transcripts were not gathered.
- **The week is not a normal week.** It holds an account shortage, the move to the control store and the slender
  pipeline, the first use of Codex and Gemini lanes, a Steam update of the game and a machine boot. 142 of his 430
  messages came on one day (12-01). A calm week may show a lighter window. The structure (programs that end in the
  window) would be the same.
- **The classes of his messages are the gatherer's reading**, and so is my count of which status questions a page
  could have answered. I counted by reading, not by a rule.
- **Part D holds five windows chosen for the most messages of his.** The ten windows with no message from him, and
  the night windows, are not described. They are where the custodian works alone, and I cannot say how well.
- **The harness.** I assume that tool definitions and the skill list can be cut for one window, and that a hook can
  write his message to a journal at submit. The packet shows neither. The first is a saving of my estimate of 20,000
  tokens, not a foundation of the design.
- **Effort.** The window has started at low effort since 12-03, and the effort-high skill was called once in 64
  windows. One day of data cannot say whether low is right. His words that week ask for depth ("deeply analyze",
  "think like a Conductor"). I would start the diagnosis and design-talk cards at high and measure.
- **The Messenger.** It is one day old in the packet: 4 door deliveries, and his messages typed to it were not
  gathered. I cannot say whether he will want it once the window answers fast.
- **Where the line between the window and the event run falls for the Conductor-only acts.** That is his ruling
  (2.2), and so is the user-level handoff rule (3.5).
- **The memory folder and `standing_rulings.md`.** Only the index and the headings are in the packet. The 81 memory
  files may hold more role text than the four lines I name.
- **The ten-minute figure of the soft restart**, and whether 250,000 is the right line, rest on one week's burn and
  on no measure of his typing gaps.
