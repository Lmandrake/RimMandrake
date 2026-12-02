# RIMMANDRAKE_MERGE_TWO_EFFICIENCY_AUDITS_DO_RECOMMENDATIONS_HOLD

## What the card said

<!-- answered 2026-12-02T02:02:25Z; recorded by `note` (OWNER); written by rimflow, never by hand -->

**Question:** The plan is running: ten jobs are building the cuts both audits agree on. Three points are not settled, because only one audit backs them or the two disagree. First: a 'fresh read' is one read of a fixed file by a reader that did not make the fix. Both audits move it beside the fixing run with no ticket, which takes it from about 2 hours to 3 to 5 minutes. They disagree on which fixes get one. Fable measured a second real fault in about 1 read of 8. Gemini measured that most of those faults were in tests, and that 3.6% of reads clearly caught a production bug. (Hard to read? Type STE, Binding or Both for a rewrite.) Which fixes get a fresh read?
**Picked:** Read every fix (Recommended)
**Its description:** Why: keep the one check with catches on record until a month of data says otherwise; beside the run a read costs minutes, so cutting it buys little time. Buys: nothing reaches main unread. Costs: reads of tests and lints go on, where most finds were weak tests, not product bugs.
**Other options:** Skip tests, lints, small fixes · Read mod code only

**Question:** Second: the Designer chain is the design of a mod version before any code: six design stages, an exam with five readers, and a coverage judge, each a cold start, ten or more runs. Gemini would make it one warm session with one blind judge beside it. Fable did not address it, and nobody measured what the exam and the coverage judge catch. FlowWorks 0.2.0 is already past design, so this does not slow tomorrow's restart. When do we collapse the Designer chain?
**Picked:** After the first slim version passes (Recommended)
**Its description:** Why: change one end of the pipeline at a time, so a fault points at its cause; only one audit backs this cut. Buys: FlowWorks 0.2.0 tests the build-side cuts cleanly. Costs: the next new design, such as Pyrelands 0.3.0, still pays ten cold runs until then.
**Other options:** Tonight, with the rest · Leave it as it is

**Question:** Third: a tool hook is a small program that checks a shell command before an agent runs it (your holds, the model ban, the scan guard). Today 18 of them start on every command, about 1.27 million starts a week on a full machine. Gemini would merge them into one gate process. Fable did not address it, and the time gain is not measured. The risk is particular: a broken gate either blocks every command of every agent or lets everything through. How do we handle the tool hooks?
**Picked:** Trial on SteveDesktop first (Recommended)
**Its description:** Why: measure the gain and catch a broken gate on one machine before the fleet depends on it. Buys: a real before-and-after time for a command, at low risk. Costs: Archmagi keeps 18 starts per command for a few more days; one more job tonight.
**Other options:** Everywhere tonight · Leave the hooks alone
