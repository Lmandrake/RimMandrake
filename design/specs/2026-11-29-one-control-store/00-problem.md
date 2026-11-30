# Problem: one control store that is the single source of truth for two agent pipelines

This page is the neutral statement of the problem. It holds the owner's words and the measurements, and no pick.
The measurements are in `census.md` beside this file.

This is the text that the reviewer saw on 2026-11-29. Three of its figures were made more exact afterwards, and
`census.md` and `options.md` hold the exact ones: red behaviour tests are 11 of 337 (3%) with 22 more of unknown
class; "only 31 tests really read that file" is a lower bound; "125 against 130" was computed, and 113 to 127 is the
range over four settings files.

## The owner's words (Sun 2026-11-29, Pacific time)

About 5:20 PM PST, after a publish was undone a second time by one self-test:

> What the hell is wrong with "the earlier publish was undone a second time by the same self-test fault." This is so
> stupid... why are we even having problems like this? Why is there no central authority we communicate with to set
> reality for these things? What am I not understanding here? Pushback if you must, but I'm getting tired of this
> feeling like a pipeline held together by loose text files anyone can mess with, and ceremony that refuses things for
> foolish reasons. Please explain to me why this is hard. DO NOT CHANGE ANYTHING YET. I need to understand first.

By 5:31 PM PST (the time of the ledger event that holds these words), after the operator agent's answer:

> Yes, after this walk bring me those design options. We are going to ticket this change up for sure. Both pipelines
> should be part of this single control store for a single source of truth.

He welcomes pushback where the evidence supports it.

## The system, in neutral terms

A software factory run by LLM agents, on one main Linux machine (WSL2) and one second machine reached over SSH.

- **Two pipelines.** The mod pipeline moves each product unit (a game mod, about 12) through stages. The ticket
  pipeline works a list of tickets. Each is a timed program (a "tick") that reads state and launches LLM agent runs as
  detached systemd units. Some runs start on the second machine.
- **One operator.** One human talks to one LLM operator agent. Other agents are launched as helpers. Agents make
  nearly every change, to the product and to the pipeline's own code.
- **One git repo, many clones.** Each run works in its own clone. Work lands on `main` through one `publish` script.
  The script replays the commit onto `main`, runs checks, and pushes. On a red check it refuses and takes the commit
  off the clone's HEAD.
- **A control store exists already.** Since 2026-11-18: one SQLite file on the main machine, outside every clone,
  commanded by one-line commands. It holds on/off switches by scope, the owner's holds on mods, stop orders,
  per-mod counts and limits, a queue order, and a record of every act (who, when, why, the owner's words). Every
  launch of both pipelines passes one admission function that reads the store. An act binds at once, with no publish.
  A timer copies the act record to a file in git. If the store cannot be read, nothing launches.
- **Settings in git.** Each pipeline also has a JSON settings file in the repo: slots, pauses with the owner's words,
  the list of mods that may advance, a machine load line, run caps, slots on the second machine. About ten more JSON
  files hold other settings (a switch for the second machine, a raid-test pause, schedules, allocator rules). The
  second machine reads its settings from its own clone of the repo.
- **Two more stores outside git.** The account plan (which model account is used, and its limits) has its own file
  and its own one-line command. The game locks (who drives each live game) have their own lock files and command.
- **Registries in git.** Shared list files that a run must add a row to when it adds code: the list of pipeline
  tests, the list of promise pages, three allowlists of lints, and one generated file with a row per judge brief.

## The measurements (all in `census.md`)

**Steering acts.** In 11 days the control store took 368 acts, about 33 a day. In 14 days, 37 steering acts went
through settings files in git, under 3 a day (13 on the ticket pipeline's file, 7 on the mod pipeline's file).

**The door, by kind of change** (78 publish records of one day):

| change | checks | whole publish, median |
|---|---|---|
| ledger lines only | none | 16 s |
| text only | 19 whole-tree checks | 51 s |
| code that is not pipeline machinery | 29 whole-tree checks | 59 s |
| pipeline machinery, wide | 29 whole-tree checks and 173 to 216 pipeline tests | 769 s; 4 of 6 refused; one waited 390 s for a slot |

A one-line change to a pipeline's settings file selects about as many pipeline tests as a change to its code
(125 against 130, computed with the door's own selection). Only 31 tests really read that file. The door's
per-test read records go out of date when any code that the test loaded changes, and pipeline machinery changes
73 to 178 times a day, so the door falls back to the import list (278 of 280 tests).

**Tests pin shipped values.** An order of the owner at 6:25 AM to lower one settings value landed at 3:41 PM,
9 h 16 min later. Two tests pinned the old value; the first publish was refused after 905 s. Eleven days before, a
stop order took 21 min to bind for the same reason.

**Refusals of the door in 7 days** (at least 337; about 7,570 landings in the same period):

| class | share |
|---|---|
| a form lint was red (an allowlist, a time budget with no reason, a missing deadline, a remnant of a retired name) | 36% |
| a conflict with another writer (the top paths are registry files and the generated file; one settings file, once) | 30% |
| a generated file in git was stale | 7% |
| the push-race limit (origin moved under every try) | 7% |
| a promise on a page had no test | 6% |
| a red behaviour test | 3%, and up to 7% more that could not be classed |
| a test read live state (machine load, a wall-clock bar) | 2% |
| other | 2% |

**Tests and the live machine.** 188 of 291 door tests load a module that can read the machine load; 3 tests were
seen red from it in 7 days. The fix for the instance of 2026-11-29 was eight lines.

**Writers.** 53 to 95 distinct work items a day change pipeline machinery (six of seven days; 13 on the first). The most-changed files are registries:
the pipeline test list (254 commits in 14 days), the generated judge file (178), two allowlists (50 and 47).

## What is wanted

Design options, with costs, for **one control store that is the single source of truth for both pipelines**. The
options must differ in substance. For each: what the owner gets, what it costs to build, what it risks, what it does
not solve. Cover:

1. How much moves into the store: the switches and pauses only; every setting; settings with limits and holds; more.
2. Where the store lives, and how the second machine and a detached run read it.
3. How a change is made, recorded and undone, and who may write.
4. How history and review survive when a setting is no longer a line in git.
5. What happens when the store cannot be read. A run that cannot read a setting stops and names the setting. A run
   never falls back to a default that lets work start.
6. The migration: its order, what breaks on the way, and how each step is checked.

Then judge three other remedies that the operator agent named, each on the evidence above, and say whether each is
still needed if the control store option is built:

- no test reads the live machine;
- a publish of settings, text or ledger runs only the checks that read those files;
- one integration lane for pipeline machinery (one place where machinery changes are merged and checked in order).

Answer plainly: does moving settings out of git lose the review and the history that the owner also wants? Is the
real cost the publish door and not the files? Would a smaller change remove most of the pain?
