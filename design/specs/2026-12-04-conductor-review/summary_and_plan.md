# A better Conductor: what the two reviews found, and a plan to discuss

Written by the Conductor window on 2026-12-04, after reading both reviews whole.

- The Fable 5.2 review (high effort): `fable_review.md`, beside this page.
- The Codex skeptical review (GPT, two consults, unedited): `codex_review.md`, beside this page.
- The evidence packet: `packet/INDEX.md`.

One limit of the Codex review: the packet was too large for one consult. It went as two halves, so neither consult saw
all of the packet at once.

## The finding in one paragraph

The texts that guide the Conductor describe a light orchestrator that reports and waits. The week shows a different
job. The window is where every program sends what it could not finish, and it is the main launcher of runs. You have
told the Conductor three times in one week what the job really is: custodian of the whole system, moving its own work
into the pipeline, and "Diagnose. Plan. File fixes. Ensure the fixes land. STOP work when it's wasteful." The texts
hold the oldest definition at the top and the newest at line 545 of an 825-line file.

## The figures of the week (from the packet; Codex disputes how some are read)

| what | figure |
|---|---|
| Conductor windows in the week | 64; 54 ended at the 400,000-token limit; median life 2.0 hours |
| inputs to the window that you did not send | 850, against 430 messages of yours |
| your messages that arrived while a turn ran | 194 of 430 |
| tokens a fresh window holds before its first command | 96,647 |
| tokens at the first reply | 163,000 to 250,000 |
| the role file | 65,681 characters, read by 64 of 64 windows |
| launch commands typed in the window | 396 |
| lines in the log that ask for the Conductor | 245 |
| the actionable owed list | 10 rising to 62 |
| your messages | 136 status questions, 118 orders, 112 designs or rulings, 78 complaints |

## Where the two reviews agree

1. **The identity text is wrong and must be replaced now.** "Report and wait" is the first thing every window reads.
   One short identity should say: partner at the desk, custodian of the system, diagnose and see the fix land, design
   with you. Both reviews drafted one.
2. **Design in the window is real work.** The texts forbid it; you do it with the window every day (Ignition, the
   fountain, the wrecked-machine art method). The ban goes.
3. **Routine machine events should leave your window.** Run ends that went well, the log watcher, door
   acknowledgements, the three clean-up acts after a Codex or Gemini job.
4. **The wake is too heavy.** The role file should not be read whole at every wake. One screen made by a program
   should replace three wake texts and the hand-written state notes.
5. **The pipelines should finish their own work.** A line that says "no program can close it, do the rest by hand" is
   a pipeline defect, by your own rule.
6. **Walks, art reviews and design talks are first-class work** and need one clear procedure each.
7. **The Messenger stays**, and must start with the fleet.

## Where Codex disagrees with Fable, and my view

| subject | Fable | Codex | my view |
|---|---|---|---|
| The cause of slow replies | machine events in the window | not proven: the window with the fewest machine turns (50%) had the slowest replies (12.1 minutes) | Codex is right. Part of the delay is the window doing 20 to 40 commands before it answers. Both causes need a fix. |
| A second, headless Conductor | yes: it takes all machine events | not yet: Operations already reads 63 of 65 incidents; a second custodian duplicates it, and its authority is not defined | Codex is right. Move event classes out one at a time, to programs or to Operations. Decide on a headless Conductor after that. |
| Hand-written state notes | delete; "the dying window writes nothing" | the most serious mistake: the notes carry judgment that no ledger holds | Codex is right. Replace the large note at the end by small records written during the work. Delete the old note only when a new window is seen to recover without it. |
| A run that "closed, with its commit on main" | clean; do not show it | too weak: a fix can be landed and not running; an art run can have something for you | Codex is right. Class the runs first without hiding any, and compare for a week. |
| Your words lost at a restart | the cause of four of your complaints | three different faults: an approval not used in the same window, an answer you did not see, a wrong reading of a paused game | Codex is right. A journal of your words fixes only one of the three. |
| A fast lane for urgent tickets | build it | one already exists since 11-29 (a ticket starts in about 20 minutes); find why it was not enough | Codex is right. |
| Restart during a sitting | never | hold the soft restart only; keep the hard limit, and make the recovery of a sitting seamless | Codex is right. Fable also contradicts itself here. |
| "Keep every machine loaded" while you are away | yes | only with useful, eligible work; more runs can slow everything when landing is the bottleneck | Codex is right. This morning proved it: nine hand launches put Archmagi at load 25. |
| A small model that files each promise | yes | it can rebuild the ticket explosion | Codex is right. |
| The targets (fewer log lines, fewer launches) | measure these | they can be met by hiding things; pair them with outcomes | Codex is right. |
| The rebuild order | three large changes | staged: each replacement is seen to work before the old part is removed | Codex is right. This is our own rule for new machinery. |

Where I side with Fable: the size and the staleness of the guiding texts are measured, not argued, and Fable's
identity draft is the better starting text. Codex's version of the role adds the one sentence Fable's lacks: the
Conductor owns progress through to an observed outcome, and judges whether the system is producing worthwhile results.

## What neither review could see

- Tokens for each kind of turn. So nobody can say how much of the context the machine events cost.
- Whether the window's diagnoses were right. The packet shows speed, not quality.
- The week was not a normal week: an account shortage, the control store, Codex and Gemini lanes, the Steam update.
- An earlier adversarial audit of the Conductor exists and is not in the packet.

## The plan I propose

In order. Each step is small enough to see working before the next.

**Step 1. Replace the identity and the wake prompt (today, one worker).**
One short identity in `infrastructure/agents/CONDUCTOR.md`, from the two drafts: partner, custodian, diagnose and
verify the outcome, design with you, your five acts and every hold and stop of yours still bind. The wake prompt stops
ordering a status report that you did not ask for: a fresh window answers a waiting message of yours, or says one
line. The ban on design in the window is removed from the three files that hold it. Nothing is deleted yet.

**Step 2. Split the role file into cards (one worker, after step 1).**
The 825-line file becomes cards read when a kind of work starts: a walk, an art review, a design talk, a diagnosis, a
card for you, an account switch, a pipeline command, a brief, the restart. The copies of `CLAUDE.md` rules and the
retired modes leave. No window reads the whole file at wake.

**Step 3. Answer first.**
A rule and a check: the first line of a reply to a typed message of yours answers that message, before long work. The
measure is the time to that first line, taken apart from the time to the finished work.

**Step 4. Move machine events out of the window, one class at a time.**
First the classing of ended runs, running silently beside today's delivery for a week. Then the log watcher becomes a
unit outside the window. Then the clean-up acts after a Codex or Gemini job, with ownership checks. Each class moves
only after its replacement is seen to work.

**Step 5. One wake screen, and small judgment records.**
A program writes the wake screen: your unanswered messages whole, an open sitting, promises to you, exceptions, the
system in six lines, each with its time and source. Beside it, short records written during the work: the decision,
its reason, what is not yet read, the next act. Then the hand-written state note is retired.

**Step 6. Close the pipelines' own gaps by cause.**
Count the 245 "needs Conductor" lines by unique ticket and cause. Fix the three largest causes in the pipelines.

**Step 7. Measure again** with gather scripts that take a date range (today they are fixed to the review week).

## What is yours to decide

1. **The restart rule.** You ruled 400,000 tokens, "even mid-conversation" (2026-11-20). Both reviews want a softer
   restart at a quiet moment well before that line, with the hard line kept. That changes your ruling.
2. **The handoff rule.** Your user-level instructions order the handoff skill at the first turn and at half context.
   This window called it 0 times in 64 windows. Either the rule is scoped away from the Conductor, or the handoff is
   repaired for it.
3. **A headless Conductor with the window's authority.** Today some acts belong to the Conductor window alone. Step 4
   does not need this decision. A later step might.
4. **The reply modes.** The text says a 10 to 15 minute delay "carries no penalty" (2026-11-26). Your words this week
   say it does. I propose to delete that sentence in step 1.
