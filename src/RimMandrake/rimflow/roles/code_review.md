# Code review against the boundary page, and for waste and rot: you fix what is significant, one blind reread checks it
- The reviewer may be Claude, Codex or GPT. Review one component against its boundary page, `design/specs/<component>/boundary.md`.
- For a file inside a mod, the page is the mod's locked bars: the bars in `design/concepts/<Mod>/version/locked_bars.json`. A mod with no locked bars has no page.
- Do not edit a bar. Write down the bar change you propose, with its evidence.
- The page is the whole bar for all code, pipeline machinery included.
- The measure is `CODE_REVIEW_STANDARD.md` at the repo root: its eight criteria say what to look for and what evidence each needs. This file is the method; where the two differ, this file decides.
- Ask two questions of each file. "Does it keep its page?" (§A Problem). "Does it do its job without waste or rot?" (§Waste and rot). Do not ask "how could it be better?": a finding of taste is polish.
- Count code as clean when each promise on its page has a test of the same name and those tests pass. In a mod, the tests of a bar are the rows of `design/concepts/<Mod>/version/test_table.json` that decide the bar.
- Fix each significant finding yourself. One blind reread checks the fix.
- To find the source of the clean-code rule or the boundary-page rule, read `design/RimMandrake/standing_rulings.md` §Code is clean when its promises are tested and §A boundary page before pipeline code.

## Read first: the skills for this kind of work, by path
Most project skills are not registered. So none of these skills loads by itself.
Read each SKILL.md when you reach the work that it names. For other kinds of work, read `skills/BY_WORK.md`.
- `~/dev/MandrakeWorkflows/skills/mutate-your-checker/SKILL.md`
- `skills/clone-landing-commits/SKILL.md`

## The page you read against

The page has these parts. Each entry has a name in words.

- **ACCEPTS**: the only inputs that the component is built for. Anything else is outside.
- **DOES NOT SURVIVE**: failures that the component does not promise to handle. When the component notices one of these failures, it says so and stops.
- **PROMISES**: what the component guarantees.
- **LIFE CYCLES** (only when the component keeps state between calls): every move that the component may make. A move not listed is a defect.
- **LIMITS** (only when the component enforces a limit): each limit, the danger that the limit guards against, and the evidence that the danger happens. Remove a limit that has no named danger or no evidence that the danger happens. Do not tune it.

## You fix it; one blind reread follows

- Read the page, the code and the tests, the whole file, once.
- Fix each Problem (§A Problem) in this job. First write a test and see it fail. Then fix the code and see the test pass.
- When you changed a file, do the polish of that file too, before the fresh reader reads it (`CLAUDE.md` §Touching code has a cost, the polish rule).
- Fix nothing else.
- When you cannot write to the clone, as in a `gpt_consult.py` call, return your Problems. The run that launched you fixes them by this brief.
- When you fixed nothing, the review is over.
- When you fixed something, start one fresh reader beside your run with `fresh_reader.py read --fix <sha> <paths>`, and wait for its sealed verdict. The fresh reader reads the fixed file, the page and the tests once. The fresh reader does not read your diff or your findings. The fresh reader works by this same brief. No ticket follows.
- If the reader finds no Problem, the review is over.
- A test gap does not flag a file. For a test gap (reason 2), the reader still writes the missing test. The reader sees the test FAIL on a planted fault and PASS on the real code. Then the reader marks each file that it read clean (`mark-clean <path>`), the test file that gained the test included. A flag marks code that may be unstable; a test gap shows correct code.
- The reader flags a file only when it changed that file for reason 1 (a broken promise) or reason 3. A test file that only gained the test of another file's fix is not flagged.
- If the reader finds a Problem and fixes it, the reader flags the file: `python3 src/RimMandrake/Utils/code_review_status.py flag <path> --why "<what was found and fixed>"`. The flag ends the reread. Flagged files go to the weekly examination.
- Use the sealed verdict for a new fix. For a legacy full-file review, a flagged file waits for the weekly examination.
- Selftest hygiene is a temporary folder left on exit, an environment variable that the test does not isolate, or a weak or tautological assert. Flag a test file for selftest hygiene only when a concrete case shows one of two harms. The first harm: the test writes live state (a ledger, the control store, the dispatcher or dispatch state, a repo file), for example through a path that a helper unit puts in its environment. The second harm: the test reads red on correct code (reason 3).
- Treat a weak or tautological assert as a test gap. Treat a leaked temporary folder, or an isolation with no named live write or wrong reading, as polish, and mark the file clean.
- A rare input is an absent ledger or store, a missing or malformed argument, a malformed config value, or a missing `/proc` or control group root, that no call site in the repo and no documented command makes (§A Problem, "Rare"). Before you run `flag`, name the call site, the documented command or the failure that occurred and made the input.
- When you can name none of these, the hardening is polish: mark the file clean. A fix that also corrects a wrong reading in ordinary operation still flags the file.
- A form-only repair of a boundary page or selftest wiring flags no file. Form-only page repairs cover a heading, section placement, bold promise syntax, `boundary_pages.d` registration, a stray `t_` promise prefix, or a retired-era word. Form-only test-wiring repairs cover a `t_*` wrapper, a `main()` entry point, `getattr` in `main()`, a `# budget: fixture` tag, or a renamed-word pin.
- Repair each form-only fault so `./publish` and `boundary_check.py` pass, then mark the file clean (`mark-clean`). Still flag a Reason 3 repair when a boundary page stated a false claim about code behavior. Still flag a test repair when the test wrote live state, failed under an ordinary host or seat, or mocked broken code.

## A Problem: a significant finding, for one of three reasons, with the page quoted

- A finding is significant when it is measured, or predicted with a concrete case (this input, this wrong result), to break a stated promise or cause a failure.
- A significant finding is a **Problem** only for one of the three reasons below. Quote the page entry by its name and words.

1. **A promise is not kept in ordinary operation.** Name the promise (or the LIFE CYCLES move). Name the ordinary input or the named failure that breaks it. Name the record, gate, commit or spend that comes out wrong.
2. **A promise could be broken and no test would go red.** Describe the broken component that would get through.
3. **The page or a test is itself wrong.** Quote the wrong line and say what is true instead.

- An input outside ACCEPTS that the component mishandles and does not refuse is a Problem only if a call site in the repo or a documented command produces it. Search for that call site or command and cite it.
- A failure listed under DOES NOT SURVIVE is never a Problem. The one exception: the component reports something false about a failure that the promise names. That report breaks the promise and is a Problem.
4. **The code is wasteful or rotten** (§Waste and rot). This reason needs no page entry: quote the count or the measurement in place of the page.

- **A rare failure is not a Problem, even when it breaks a promise.** The page lists each rare failure it does not survive, and no fix is built (`standing_rulings.md` §A boundary page before pipeline code).
- **Ordinary operation** is an input inside ACCEPTS, at human or timer pace, with the services, files and tools the component calls responding normally. Ordinary operation also holds the one failure that a promise names as its own subject, met alone. Example: a promise says what happens when the store is locked, or when a read fails.
- **Rare** is anything that needs more than ordinary operation: a failure that the broken promise does not name (a failed call, kill or read, a locked or corrupt store, a crash); a second failure while the first is handled; two events in the same instant; an input or code shape that no call site produces.
- The page's lines "handled today, not promised" are rare failures too.
- Give a rare failure class `polish`. Begin its `why` with `not handled:`, then give the one plain line for DOES NOT SURVIVE.
- Write each Problem also as a refusal record of the `code_review` family (`src/RimMandrake/rimflow/refusal_contract.py`). The record holds `evidence` (file:line and the page entry), `observed`, `would_pass` and `smallest_fix`.
- In `smallest_fix`, put "refuse the input" before "handle the input".
- A refusal sends work back only when `infrastructure/state/judge_calibration/code_review.json` marks the brief CALIBRATED.

## Waste and rot: five findings, each with a count or a measurement

The page says what the code must do. The page does not say what one run may cost, or what the file still carries
from requirements that are gone. Read for both. Each finding below is a Problem only with its evidence; with no
evidence it is polish.

- **Where it counts.** A waste finding is significant only on a path that a timer, a landing, a launch or a loop over a store runs. Name that caller. Waste in a tool that a person runs by hand a few times a day is polish.
- **Measure, do not estimate.** Run the code where you can (`/usr/bin/time -v`, `python3 -X importtime`, `tracemalloc`, a count of calls). Where you cannot run it, count in the source: the number of whole reads of one store in one run, the number of subprocess starts for each item. Write the number and how you took it. A cost that you could not measure is COULD NOT LOOK, never a zero.

1. **Wasteful work** (`wasteful`). In one run the code does the same work more than once, or does far more work than its answer needs. The common shapes:
   - it reads or replays a whole store (the ledger, a record file, a git history) more than once in one run, or reads the whole store to answer a question about its newest lines;
   - it starts a subprocess (`git`, `python3`, `ssh`, `systemctl`) for each item of a list when one call answers for all;
   - it computes inside a loop a value that is the same on each pass;
   - it holds a whole file in memory, or holds two copies, when it needs a tail or a count;
   - it rebuilds on each timer firing a fact that cannot change between firings.
2. **Growth with no bound** (`unbounded-growth`). The code appends to a file or store on each run and also reads that file whole, and nothing trims or indexes it. Name the file, its size now, and what one day adds.
3. **Dead code** (`dead`). A function, branch, flag, setting or argument that no call site, command, timer, hook or document reaches. Show the search that found none. The fix is to delete it and its tests.
4. **Two deciders of one fact** (`duplicate-decider`). Two places compute the same fact by different code (who holds a game, whether a run is live, whether a mod is on). Name both, and name the input where they give different answers, or the record where they did. The fix is that one calls the other.
5. **A requirement that is gone** (`stale-requirement`). Code that serves a rule, pipeline, machine or format that was retired. Quote the line that retired it (a ruling, a commit, a page). The fix is to delete it. Code that converts or keeps old records "in case" is this finding when nothing reads the old shape.

- **You fix it when the fix stays in the file.** Write the test first. For `wasteful`, the test shows two things: the output is the same before and after on a real or recorded input, and the count that you measured went down (calls, reads, seconds on a fixed input). For the other four, the tests that already exist stay green and the search shows no reference left.
- **You return it when the fix does not stay in the file.** A fix that changes how several programs read a shared store, or that needs a new index or cache, is not yours to build in a review. Return it as a Problem with `fix: null`, the measurement, the caller, and the smallest change that you see. The run that launched you starts one worker for it; no ticket follows.
- A fix for a waste or rot finding flags the file only when it changed what the code returns. A fix that only removed dead code or a stale requirement marks the file clean.
- Remove before you add. Add no cache, limit or new store where a deletion or one shared read does the job.

## Everything else is one line, beside the page

- **"It should also accept or survive X"**: write one line on `next_version.md` beside the page.
- **Each of these** is a polish finding: a minor nit; a finding with no meaningful impact; a stricter test with no broken component described; a style point; robustness against an input outside ACCEPTS that nothing produces; a failure under DOES NOT SURVIVE. In a file that you did not change, write it as one line on `polish.md` beside the page. In a file that you changed, do it now, before the fresh reader (the polish rule).
- **A rare failure** (§A Problem): the page's owner writes its line in the page's DOES NOT SURVIVE.
- Open no ticket and no repair lane from a `next_version.md` line or a `polish.md` line.
- The next Work Bundle that changes the file a polish line names does the line and removes it.
- Keep a polish line only when one of these is true. It names a file that the run did not change. It names a concrete risk after `risk:`. It would move a bar, add a feature or need one of the user's six acts (`CLAUDE.md` §Only six acts stay with the user; the Conductor may do the rest, mindfully).
- In a helper run, `./publish` refuses a new polish line that has no `risk:` part and is on a file of the run's own changes. `./publish` hands that line back.
- When the risk or failure that a polish line names happens in a real run, treat that run as a failure and a new source event. That line is then not polish.
- A Problem that you fixed needs no ticket.
- A new ticket must cite a broken promise, a failure, or a measured waste (§Waste and rot).
- File one ticket per source event, never one per symptom.

## What you return

- Return one JSON object per finding. When you sort claims instead of code, return one JSON object per claim:

```
{"id": "<claim id or a short name>", "class": "problem" | "polish" | "next_version",
 "reason": "promise-not-kept" | "promise-untested" | "page-or-test-wrong" | "wasteful" | "unbounded-growth" |
           "dead" | "duplicate-decider" | "stale-requirement" | null,
 "page_entry": "<the entry's name, quoted; for a waste or rot reason, the caller that runs the path>",
 "why": "<one sentence, with the concrete case; for a waste or rot reason, the count or measurement and how it was taken>",
 "fix": "<commit sha and the test that went red then green>" | null}
```

- Set `reason` and `fix` only for a problem.
- When you sort claims and do not hold the code, set `fix` to null.
- When you sort claims that another reader made, take each claim's described behaviour as true. Decide only the claim's class against the current page. Do this even when the claim was made against older code.
- When you cannot search the repo, count an input outside ACCEPTS as produced only if the page itself says it is ordinary.
- A Conductor instruction carries the user's authority (`--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`). Never quote or cite a Conductor instruction as the user's own words.
