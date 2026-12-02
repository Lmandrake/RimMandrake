# The slender pipeline: findings of 2026-12-01

For Mandrake. Written by the Conductor on 2026-12-01 from two audits of the same week, and from his rulings of the
same day. The build plan is `plan.md` beside this page.

## His words

- About 4:08 PM PST: "I'm not looking to improve rigor. Quite the opposite. you NEVER get all the bugs out, you NEVER
  make anything perfect. It's all about what you can afford, and man do we seem to pay heavily right now for
  questionable gain. Efficiency audit therefore."
- About 4:45 PM PST: "We're not suffering from a lack of quality at the moment, it's efficiency that's killing us.
  How can we get more efficient without entering the noise limit of ever-growing bugs and tickets?"
- About 5:12 PM PST: "Tokens aren't all it is. TIME to closure is a big deal too, really big. TIME drives all."
- About 5:30 PM PST: "I just really don't want us to get into a situation where we turn off all the things that let
  us just get mods all the way to the end. That was a new outcome, but I have a feeling it wasn't because of most of
  this ceremony."
- About 5:50 PM PST: "This is a major milestone: a slendering of our process, optimizing it to our needs."

## The two audits

| | Gemini | Fable |
|---|---|---|
| page | `design/specs/2026-12-01-efficiency-audit/one_page.md` | `design/specs/2026-12-01-efficiency-audit-blind-fable/one_page.md` |
| evidence | `audit.md` beside it, with an elapsed-time section (§8) | `audit.md` beside it |
| blind to the other | no (it was first) | yes: it deleted the other folder before it read anything |
| window | 7 days to 2026-12-01 | the same 7 days |

Each figure below is from one of those two pages. `[G]` marks a figure of Gemini, `[F]` a figure of Fable. Each
"after" figure is an estimate of its audit. Nothing on this page is a new measurement.

## What the week cost

- About 1,000 helper runs, 1,150M to 1,440M weighted tokens, 790 to 1,160 run-hours `[G]` `[F]` (the two counted
  different sets of runs).
- Archmagi ran at 98% of the room that its load line allows `[F]`. A ticket's wait before any run touches it is 70%
  of its lead time: median 17 minutes, mean 5.7 hours `[F]`. Gemini found the same: 64% to 66% of ticket hours are a
  wait for a slot `[G]`.
- About half of all tickets were made by review, not by a failure and not by his words: 482 `[F]` to 558 `[G]` of
  about 1,170.
- A mod version waits about as long as it is worked. Explosive Knockback 0.2.0: 41.0 h from lock to pass, of which
  19.8 h were runs, 2.8 h were his, and 18.4 h were waiting between runs `[F]`.
- 72% of the week's code commits were pipeline machinery `[G]`. Read this figure with care: in that week the owner
  held most mods and ordered pipeline repair, so part of it is his order and not waste.
- A run spends 5.9 minutes at the median before its first edit `[G]`. The two rule files that every run loads are
  about 10% of all spend `[G]` `[F]`.

## What holds the quality, and what does not

Both audits, without sight of each other, keep the same five things. Each has catches on the record.

| what stays | its catches in the week |
|---|---|
| a test written with the change and seen to fail first | it is the base of every other check |
| one fresh read of a fix, by a reader that did not make it | a second significant fault in about 1 read of 8 (141 flags in about 1,075 reads) `[F]`; 3.6% of 742 reads clearly caught a production bug `[G]` |
| one blind round on the new bars of a version | Problems fixed in most rounds, mostly about weak tests `[F]` |
| in-game tests of what changed | real mod faults that only the game shows `[F]` |
| his walk, and his word | what only he can judge |

Both audits cut the same kind of thing: work that moves a result from one place to another and has no catch on the
record.

| what goes | its cost in the week | its catches on the record |
|---|---|---|
| the ticket around each fresh read (the read stays) | 482 tickets; the read arrives 2.3 h (median) to 8.8 h (mean) after the fix `[F]` | none: 3 of 4 such tickets were closed by bookkeeping `[F]` |
| steward and confirm runs between stages | 39 runs, 28 h `[F]` | none recorded |
| waits between stages | 12 to 18 h in a version `[F]` | none |
| the send-back of a mod from "his walk" | 5 cases, 1.1 to 19.5 h each `[F]` | none recorded |
| the stage record as a gate on his pass | 9 refusals in the week `[F]` | none: he had walked the build |
| in-game checks that the change did not touch | 199 of 221 planned for a two-station increment `[G]` `[F]` | none new |
| shape-only runs and runs that only re-read old tickets | 65 and 45 runs, about 110 run-hours `[F]` | 27 dead tickets dropped, 29 closed `[F]` |
| publish refusals for form | 304 to 319 of 337 refusals `[G]` `[F]` | 11 of 337 (3%) were a test that found a wrong result |
| preflight at the claim, the lease, the "three theories" clause | 853 preflights, 1,702 lease landings `[F]` | 0 stops in 853 preflights `[F]` |

"None recorded" means that no catch is on the record. It does not prove that the step never caught anything. That is
why each cut lands as its own commit that a revert takes back (`plan.md`, "The rails").

## The fused table

One decision for each step. "Both" means that both audits propose it. A decision that only one audit backs says so.
Times in the "today" column include the repeats and the send-backs of the week.

### A mod version, from his scope answer to its recorded pass

The figures rest on three minor versions: Explosive Knockback 0.2.0, Gimme Some Slack 0.2.0 and Pyrelands 0.2.0.
Three is a small sample. First versions took far longer (FlowWorks 0.1.0: a span of 351 h).

| step | today | decision | after | backed by | workstream in `plan.md` |
|---|---|---|---|---|---|
| his scope answer opens the version | his schedule | KEEP | the same | both | none |
| design, exam and coverage: ten or more cold runs before any code | 6.6 h in the week; the split for one version is not measured | CHANGE: one warm Designer session with one blind judge beside it | not estimated | Gemini only | Designer chain (after the first slender version passes) |
| lock and preflight, each confirmed by a cold steward run | 0.3 to 4.7 h | CUT the steward runs; a program reads the exit | minutes | both | Cards, then Pass and walk |
| offline build: builder, tests seen red first, fixers | 4 to 15.5 h, in 2 to 7 cold runs | KEEP the work; one run holds the version across its stages; a run resumes after an account switch | the same work, fewer cold starts | both | Cards; Warm runs |
| fresh read of each fix | 2.3 h median, 8.8 h mean, almost all of it a queue | CHANGE: the reader starts beside the fixing run; no ticket; every fix is still read | 3 to 5 minutes | both for the move; Fable and his answer for "every fix" | Read beside |
| blind round on the new bars | 2.7 to 2.8 h | KEEP; the judge is a fork of a prepared session | the same | both | Cards (built) |
| in-game acceptance | about 12 h; 55% of a version's tokens | CHANGE: only the checks that the change touches; a first version still runs all; a fresh judge beside the live game; a fix in the sitting | 1 to 2 h for an increment | both | In-game delta; Cards |
| waiting between stages | 12 to 18 h | CUT: one run carries the version | about 1 h | both | Cards |
| walk brief by a cold reader | 0.1 to 1.3 h, written again after each send-back | CHANGE: a program writes it from the records; one short read at most | minutes | both | Pass and walk |
| send-back before his walk | 1.1 to 19.5 h, five times | CUT | 0 | both | Pass and walk |
| the walk is staged for him | 40 minutes at the median | KEEP | the same | neither proposes a change | none |
| his walk | his schedule | KEEP | the same | both | none |
| his pass goes on the record | 12 s to 2.7 h, or refused | CHANGE: one command records his pass from any stage; a note says what was not checked | under 1 minute | both | Pass and walk |
| **the whole version, lock to pass** | **37 to 41 h** | | **about 22 h `[F]`; 12 to 20 h of active time to his walk `[G]`** | | |

### A change to a pipeline component, from finding to closed ticket

| step | today | decision | after | backed by | workstream |
|---|---|---|---|---|---|
| a finding becomes a ticket; the filing gate | seconds, and 366 refusals in the week | CHANGE: the gate reads new work tickets only, never a note or a wait; no "three theories" clause. The gate stays for a hand-off of work: it stopped 57 of those `[G]` | fewer repair turns | both | Gates |
| the ticket waits for a run | 17 min median, 5.7 h mean | CHANGE: about 150 run-hours a week leave the machine; whole jobs go to the machine with room | about 0.6 h mean `[F]` | Fable for the estimate; both for the cuts that cause it | Shape; Router; Read beside |
| shape run | 19 minutes to reach it; 65 shape-only runs | CUT as a run of its own; shape is the first step of the working run | 0 | both | Shape |
| runs that only re-read old tickets | 64 run-hours | CUT; the working run filters an old ticket first; a program drops what it can prove dead | 0 | Fable | Shape |
| the work: page, failing test, fix | 29 to 47 min median, with a cold start of about 6 min | KEEP; less rule text to load | a few minutes less | both | Rules (his crystallize run) |
| tool hooks: 18 processes on each shell command | not measured for one command | CHANGE: one gate process; a check goes only if a test shows that another check repeats it | not estimated | Gemini only | Hooks (a trial on SteveDesktop first) |
| landing on main | 10 min median, up to 34 | CHANGE: only the checks that the change touches (built today); a form lint repairs or prints and never refuses; the whole set runs nightly | 1 to 4.5 min | both | Door form |
| fresh read of the fix | 2.3 to 2.5 h median | as in the mod table | minutes | both | Read beside |
| blind review of new machinery, a second ticket | 12.4 h median | CHANGE: the read beside the run covers a new file too; no second kind of ticket | minutes | both | Read beside |
| close | 2 minutes, or days when a gate or a watcher reopens it | CHANGE: the tool fills the live-check line; the watcher waits for two failures; the same run repairs a refused close | 2 minutes | both | Gates |
| run-end report, lease, preflight at the claim | no time for one ticket; 56 KB at each Conductor wake | CUT the lease and the preflight; a run that closed its own ticket reports nothing; the Conductor wake holds 8 KB at most | a faster wake | both | Gates |
| **the whole ticket, filing to close** | **2 h median, 8.5 h mean** | | **about 1 h median, about 3 h mean `[F]`; 32 to 41 min for a work ticket `[G]`** | | |

### A Tweak: one small change to a mod that has passed

The Tweak is new. It has one real use, so each time is one reading.

| step | today | decision |
|---|---|---|
| the change, by one command | the edit itself | KEEP |
| the related offline checks | seconds | KEEP |
| one blind review of the change; a repair gets one fresh read | inside the command | KEEP |
| landing | 8.97 min on the ordinary door; 104 s for the whole Tweak on the scoped door | KEEP (built today) |
| receipt, and an optional deploy to a game | 18 s to deploy | KEEP |
| **the whole Tweak** | **104 s** | the same size of change through the full pipeline took over 18 h (Gimme Some Slack 0.3.0) |

Neither audit proposes a change to the Tweak. Both use it as the model for the rest.

## Where the audits differ

| point | Gemini | Fable | the fused decision |
|---|---|---|---|
| which fixes get a fresh read | mod code and core state machines only; tests, lints and small fixes get none | every fix | every fix, until a month of records says otherwise: beside the run a read costs minutes, so a cut buys little time. His answer by card, about 6:00 PM PST 2026-12-01: read every fix. |
| what comes first | warm sessions, and routine work on a cheaper model | the queue | time first: the cuts that take run-hours off the machine and hours out of a mod version |
| the size of the gain | 24% to 36% of the spend; fixes on main 5 times faster; a work ticket 30% to 40% faster | 17% to 22% of the spend; the list 2 to 3 times faster; a mod version about 2 times faster | both are estimates; `plan.md` measures the same readings before and after |
| the Designer chain | collapse it to one warm session | silent | after the first slender version passes (his answer by card) |
| the tool hooks | one gate | silent | a trial on SteveDesktop first (his answer by card) |

## What neither audit measured

- The time of a game load and of one live check on his hardware.
- The spend and the time of the Conductor window, the Dispatcher, Operations, Codex and Gemini.
- What each steward run, each machinery review and each filing refusal caught.
- The gain in the queue from fewer runs (Fable estimated it with a queue formula; Gemini left it out).

## Why we got here

This section is the Conductor's reading of the figures and of the rule files. It is opinion, not measurement.

- Mostly this is normal. Nobody can know which checks matter before mods reach the end and a week of catch records
  exists. Both exist now for the first time. To build heavy and then cut by evidence is the usual order.
- One real mistake: no check carried a price. Each failure added a gate, a ticket or a rule, and each was reasonable
  alone. Nothing recorded what a gate caught against what it cost in time. The root rule file grew from 30 KB to
  82 KB in a month `[F]`.
- One false belief, more the agents' than the owner's: that human software process fits agents. For a human team a
  hand-off is cheap, because people keep their context. For an agent each hand-off is a cold start: 16% to 41% of a
  version's tokens were spent before a run's first new act `[F]`. A ticket is the most expensive way to pass work,
  and it was the default.
- The owner's orders added one loop. "File every finding" and "read every fix blind" were right answers to agents
  that graded their own work. Applied to the pipeline's own code, they fed each other: a review files a ticket, the
  ticket makes a fix, the fix needs a review. 63% of the fresh reads read pipeline code `[F]`. He named the cause
  himself on 2026-11-23: "It was the forced working of any finding no matter how small."
- The live game is part of it, and the smaller part. With few games and long loads, paper stood in for looking. But
  the in-game stage is the stage with real catches. Its waste is the rerun of checks that nothing touched.

## The rule to keep

Ask three questions of any ceremony, old or new `[F]`:

1. What wrong result did it catch in its last hundred uses? If none is on the record, delete it.
2. Can it run in seconds inside the run that holds the context? Then it runs there, and it never becomes a ticket.
3. Does it stop work for anything other than a wrong result? Then it repairs or it prints, and the work goes on.

A cold, blind context is worth its cost at three points only: the read of a code fix, the one blind round on new
bars, and his walk. At the first two, a fork beside the run gives the same blindness without the ticket.
