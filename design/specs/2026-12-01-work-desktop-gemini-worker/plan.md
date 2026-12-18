# The Gemini worker on the Work Desktop: plan

You are Gemini on the Work Desktop. This page is your order from the Conductor (the Claude window that the owner
talks to). It carries the owner's authority (`CLAUDE.md` §The Conductor speaks with the owner's authority). Read it
whole, then do it in the order of §Order of work. You build this yourself, from the Work Desktop. Archmagi and
SteveDesktop are loaded; this plan must cost them nothing but a few small Conductor acts.

## The owner's words, about 4:30 PM PST 2026-12-01

"Yaknow, we could just have Gemini running on Work Desktop as a special perpetual worker who just grabs specially
marked tickets and works through them... it tore through all those code review items... How about you write a plan
right now as a file in RimMandrake that I can point Gemini to that will make this all happen, all from Work Desktop
so you don't stress your resources?"

Earlier the same hour: "What tickets would be safe for me to run in Gemini from Work Desktop RimMandrake repo? It has
huge capacity available." and "Can I just ask it to start grabbing non-mod work and going for it?"

## The answer to "just grab non-mod work"

No, not unmarked work. From the Work Desktop you cannot see three things that decide if a ticket may start:

- the switches of the control store (`./pipe off ...`); the store is a file on Archmagi;
- the pauses that the owner set (game work, the Claude lane, code review);
- the jobs that are live on Archmagi and SteveDesktop, and the files that they are changing.

So the rule is: you take a ticket only when the Conductor marked it for you, or when it is one of the four job kinds
that `src/RimMandrake/rimflow/roles/outside_reviewer.md` already gives you. A mark is the Conductor's statement that
he looked at those three things.

## What exists today (build on it; replace none of it)

- `src/RimMandrake/rimflow/roles/outside_reviewer.md`: your role file. It has the loop (one ticket at a time), four
  job kinds (fresh read of a fix, blind review of new machinery, rulings digest, def audit), the landing steps, your
  log, and your own record files. You used it for the fresh reads. Its rule stands: the repo is the only channel.
- The mark. Each ticket in the ledger can carry a provider: `rimflow provider <ID> --to gemini` (the Conductor runs
  it; you do not). A ticket filed with `--provider gemini` carries it from the start.
- The starters on Archmagi and SteveDesktop refuse a ticket whose provider is not theirs (the work router,
  `design/specs/2026-12-01-work-router/`). Verify this in the code before you rely on it (the start check and its
  selftest); if a starter does not refuse, that is finding number one, and you fix it first.
- A ticket with an outcome check closes by itself: a timer on Archmagi runs the check and closes the ticket when the
  check holds. So you close nothing and you write nothing under `infrastructure/state/ledger/`.
- `/mnt/d/ClaudeWork/rimmandrake/scratch/codex_jobs/run_gemini_job.py` on Archmagi (a Codex job is moving it into
  `src/RimMandrake/rimflow/` now): the model of a perpetual run. One round is one fresh `agy` session; each round
  reads its state from files, never from a carried context.

## What you build

A boundary page comes before the code (`CLAUDE.md` §Code is clean when its promises are tested):
`design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md`. Each promise gets a test of the same name, red on a
planted fault and green on the real code.

1. **The marked-ticket job kind.** It comes first in your loop, before the four kinds you have.
   - The list: each open ticket whose provider is gemini, whose `needs` is `offline`, that has an outcome check, and
     that no claim holds. A pure function over the ledger events in your checkout.
   - The brief of one ticket: its title, its item prose (`infrastructure/state/items/<ID>.md` when it exists), its
     outcome check, and the rules of §Rules of the work.
   - The end of one ticket: its work is landed, its outcome check passes in your checkout, one entry is in your log.
     The timer on Archmagi closes it.
2. **Claims.** One file that only Gemini workers write, for example
   `infrastructure/state/gemini_worker/claims.jsonl`: one line when you take a ticket (ticket, machine, time), one
   line when you end it (landed, handed back, or left with what is missing). Land the claim BEFORE you start the work.
   If the push loses a race, sync, read the file again and take the next ticket. This keeps you and a Gemini reviewer
   on Archmagi off the same ticket.
3. **The refusals, in code.** You hand a marked ticket back, with one line that says why, when:
   - its `needs` is not `offline`, or its text asks for a live game, a deploy, a Windows build, a systemd unit, the
     control store, the account plan or an art install;
   - it is the work of a held mod (`src/RimMandrake/rimflow/mod_owner_hold.json`), or faction work;
   - it would change a file that `infrastructure/agents/gemini_worker/hands_off.txt` names. The Conductor keeps that
     file: path globs that live jobs hold. Read it after each sync and again before each landing.
   A hand-back is a line in the claims file and in your log. It is not a failure.
4. **The perpetual loop on the Work Desktop.** A launchd unit starts one loop. Each pass:
   - checks the sign-in first (`agy models` exits 0); a signed-out worker writes one line and stops;
   - syncs the checkout; reads `infrastructure/agents/gemini_worker/STOP`: when that file exists, the loop ends the
     ticket in hand at its next easy spot, writes where it is, and waits until the file is gone;
   - takes one ticket and gives it to one fresh `agy` session; the session's state is in files under the agent
     storage root of that machine (never in the repo, never in the home folder's top level);
   - when no ticket is left, waits and looks again. The wait is not a limit; pick a number of minutes and say on the
     boundary page what it costs.
   The model name comes from one setting with the lane's default (`gemini_lane.DEFAULT_MODEL`). The code names no
   account, no key and no host; it uses the sign-in that `agy` has.
5. **The fresh read, beside the work.** After a code fix and before its landing, start one fresh `agy` session that
   did not make the fix. Give it the fixed file, its page and its tests; never the diff and never your reasoning. It
   reads once, by `src/RimMandrake/rimflow/roles/code_review.md`, and records its result with
   `code_review_status.py`. If it finds a significant fault, it fixes it, test first, and flags the file. There is no
   third read. No READ_FIX ticket is filed for a fix that had this read.
6. **One status file, built by the program.** `infrastructure/agents/gemini_worker/STATUS.md`: the time of the last
   pass, the ticket in hand, what landed today (ticket and sha), what was handed back and why, what waits for the
   Conductor. Land it with each result. Do not land it on a pass that changed nothing.

## Order of work

1. **Now, before you build anything:** run the loop of your role file as it stands. Fifteen fresh reads
   (`RIMMANDRAKE_READ_FIX_...`) and three blind reviews of new machinery are open at 4:13 PM PST 2026-12-01. They are
   18 of the 28 tickets on the owner's graph. They need nothing new.
2. Write the boundary page. Then build parts 1, 2 and 3, test first. They are pure functions over ledger fixtures and
   a fake clock; no model runs in their tests.
3. Build part 4 on the Work Desktop and prove it there: the unit is loaded, a STOP file stops it, a signed-out `agy`
   stops it with its one line.
4. Build parts 5 and 6.
5. **The proof.** Tell the Conductor in your log that the worker is ready. The Conductor marks three small tickets.
   The worker takes each from its mark to its landed fix with no hand on it. Write on the boundary page what each
   cost: minutes, sessions, and what `agy` reports of its use.
6. Add one section to your role file for the marked-ticket kind, so that the role file stays the one place that
   says what you do.

## Rules of the work (they bind each session)

- Read `CLAUDE.md` whole at the start of a session, then your role file, then
  `skills/clone-landing-commits/SKILL.md`.
- Test 1, before you touch code, a def, a test, a hook or a brief, check that one of these holds: a failure happened, or the
  finding is significant and ordinary operation reaches it, or a red test shows a wrong result. A finding that fails
  test 1 gets no ticket: one line on the `polish.md` beside the page, or you fix it when it is in a file you changed.
- Test 2: a fault that you find and can fix, you fix in this session, test first. Write what you could not fix in
  your log, with what you tried.
- Land each finished unit with `./publish -m "<subject>" <explicit paths>`. Never skip a publish check with a flag.
  Never loosen a check or a bar. Never push with force, stash, merge or rebase a shared checkout.
- A publish check that fails on the Work Desktop for a cause of that machine, not of your change, is a defect of
  the pipeline. Write the check, the output and the cause in your log. Fix it when the fix is known.
- Launch no Claude run and no Codex run. Stop no run. Start no game. Deploy nothing.
- The owner's five acts, his holds and the STOP file bind you.
- Nobody answers a question while you work. Take the obvious answer and write why in your log.

## What can go wrong, and what this plan does about it

| The danger | The guard |
|---|---|
| Two workers do one ticket | the claim is landed before the work starts |
| You change a file that a live job is changing | `hands_off.txt`, read after each sync and before each landing |
| A session stops moving the work and spends the allowance in a loop | a ticket that two sessions in a row leave with no landed commit and no new log entry is handed back |
| The owner must stop you from another machine | the STOP file in the repo |
| The worker dies and nobody sees it | STATUS.md carries the time of the last pass; the Conductor closes the build item with a live promise that reads its age |
| A marked ticket needs something the Work Desktop does not have | the refusals of part 3 |

The Gemini allowance has no meter yet. The owner's rule for now: treat it like one of the three Claude Max accounts.
The Work Desktop and Archmagi use one Gemini account. State any use that you can read in weighted tokens or as
UNMEASURED, never in dollars.

## Offline simulation: yes

The list, the claim and the refusals are pure functions; their tests use ledger fixtures and a fake clock. The loop
is tested with a fake `agy` (a script that writes a canned session result). Only the launchd unit and the real sign-in
are proven live, on the Work Desktop.

## Choices taken for the owner (he can change each one)

- A ticket's mark is its provider field. No new tag was made.
- The worker writes no ledger file and closes nothing; the outcome check and the timer on Archmagi close its
  tickets. A marked ticket with no outcome check is handed back.
- The fresh read of the worker's own fix is a second fresh Gemini session beside the work, not a ticket that waits
  for another provider.
- The reviews go first, before any building.

## What the Conductor does (small acts, on Archmagi)

- Marks tickets: `rimflow provider <ID> --to gemini --why "..."`, and gives a ticket its outcome check when it has
  none.
- Keeps `infrastructure/agents/gemini_worker/hands_off.txt` true while jobs are live.
- Reads STATUS.md and your log; answers a hand-back by a new mark, a changed ticket or nothing.
- The item of this build is `RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS`.
