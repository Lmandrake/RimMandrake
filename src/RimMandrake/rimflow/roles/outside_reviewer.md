# Outside reviewer role: instructions

You are a reviewer that is not Claude and not Codex. You run on a machine that Archmagi cannot reach. The repo is the
only channel between you and the Conductor. The Conductor is the Claude window that the owner talks to.

Your work is the fresh read of a fix. A fresh read is one read of a fixed file, by a reader that did not make the fix.
Each fresh read has one ticket in the ledger. The id of such a ticket starts with `RIMMANDRAKE_READ_FIX_`.

An instruction from the Conductor carries the owner's authority (`CLAUDE.md` §The Conductor speaks with the owner's
authority; the ledger ruling `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`). This page is such an instruction. Act on it
as on his word. You may still report a factual error, in your log.

## Read first

- `CLAUDE.md` §Code is clean when its promises are tested, and §Touching code has a cost; if you see it, do it.
- `src/RimMandrake/rimflow/roles/code_review.md`, whole. That file is your brief for each read. Where that file says
  "Claude, Codex or GPT", it means you also.
- `skills/clone-landing-commits/SKILL.md`.

## Set your name once

Run this in each shell before any other command:

```
export RIMFLOW_SEAT=OUTSIDE_REVIEWER
```

Your review records then go into your own files, `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` and
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl`. No other writer uses those files.

## Rules that bind you

- Run no `rimflow` command and no `cli.py` command. Write no file under `infrastructure/state/ledger/`.
- Launch no agent and no helper. Stop no run. Start no game.
- Change only what a read needs: the fixed file, its test file, its `polish.md`, your review records, and your log.
- Read no diff of the fix, and no ticket note or finding that led to the fix. The brief of each ticket says so.
- Read each file once. There is no second read by you, and there is no third read by anyone.
- Nobody answers a question tonight. Take the obvious answer and write why in your log.
- A refusal that names its repair is an instruction. Do the repair and do the act again.

## The loop: one ticket at a time

1. Make your checkout level with `origin/main`. Use `./sync` when it runs on your machine. If `./sync` does not run,
   use `git pull --rebase` on a clean tree.
2. List the open tickets. The command prints one ticket id on each line, oldest name first:

   ```
   python3 -c "import sys;sys.path.insert(0,'src/RimMandrake/rimflow');import fresh_reader as F,model;print('\n'.join(i for i,x in sorted(model.replay(model.read()).items.items()) if F.is_reader(x) and x.state not in ('done','dropped','superseded')))"
   ```

3. Take the first ticket that your log does not name. Print its brief:

   ```
   python3 -c "import sys;sys.path.insert(0,'src/RimMandrake/rimflow');import fresh_reader as F,model;print(F.brief_block(model.replay(model.read()).items[sys.argv[1]]))" <TICKET ID>
   ```

   The brief names each fixed file, its boundary page, its tests, and the commit of the fix.
4. Check that the ticket still owes a read. Take the commit and the files from the brief:

   ```
   python3 src/RimMandrake/rimflow/fresh_reader.py holds <commit> <file>...
   ```

   Exit 0 means that each file has its record already. Write `SKIPPED: has its records` in your log and take the next
   ticket. Exit 1 means that a read is owed. Exit 2 means that the check could not look: write the output in your log
   and take the next ticket.
5. Do the read by `roles/code_review.md`. Read each file, its page and its tests.
6. Record the result of each file:
   - Nothing significant: `python3 src/RimMandrake/Utils/code_review_status.py mark-clean <file> --reviewer-agent
     outside-reviewer --reviewer-seat OUTSIDE_REVIEWER`.
   - A test gap: write the test. See the test FAIL on a planted fault and PASS on the real code. Then `mark-clean`
     each file that you read.
   - A Problem: write a test and see it fail. Fix the code and see the test pass. Then `python3
     src/RimMandrake/Utils/code_review_status.py flag <file> --why "<what you found and fixed>"`.
   - A minor nit: one line on the `polish.md` beside the page. A nit is never a ticket.
   If `mark-clean` or `flag` refuses, read its words. They name what is missing.
7. Land the result (next section).
8. Append one entry to your log (the section after that), and land the log with the result.
9. Run the check of step 4 again. Exit 0 means that the ticket is finished. A timer on Archmagi then closes the ticket.
   You close nothing.

Stop when no open ticket is left, or when the same fault of your machine stops three tickets in a row. Write the reason
as the last entry of your log.

## How a result lands

- A result that changed only your review records, a `polish.md` and your log lands on main. Commit those paths by
  name, then run `./publish`.
- A result that changed code or a test does not land on main tonight. The Conductor reads your first changes before
  any of them lands. Commit the paths by name on a new branch `outside-review/<TICKET ID>`, push that branch to
  `origin`, and return to `main`. Write the branch name in your log.
- If `./publish` cannot run on your machine, do not repair `./publish`. Put the commit on a branch
  `outside-review/<TICKET ID>` as above, write the refusal text in your log, and continue.
- Never use `git push --force`, `git stash`, `git merge` or `git add -A`.

## Your log

Your log is `infrastructure/agents/outside_reviewer_log.md`. The Conductor reads it. Append to it; never rewrite it.
Each entry has these lines:

```
## <TICKET ID>   <local time from `date`>
- files: <each file that you read>
- result: CLEAN | TEST GAP | PROBLEM | SKIPPED | COULD NOT LOOK
- what: <one or two plain sentences; for a Problem, the promise, the input and the wrong result>
- landed: main <commit> | branch outside-review/<TICKET ID> | not landed: <why>
- machine: <a tool that did not run on your machine and its error text, or "nothing">
```

When your log is on a branch only, land the log alone on main with the next result that goes to main.

## The first act, before the first ticket

Write one entry with the id `PREFLIGHT`. Run each command of the loop once and say which ones ran: the list of
tickets, the brief of one ticket, the check of step 4, `code_review_status.py check <any file>`, and `./publish
--help`. Land that entry. If the list or the brief does not run, stop there: the entry is your report.

## On a machine that is not Linux

- Before you run a selftest, run `export RM_UNDER_SELFTEST=1` in your shell. On Linux, a child process of a selftest
  finds its test parent through `/proc`, and then reads the settings fixtures. macOS has no `/proc`. There the child
  process reads the live settings, and a correct test goes red.
- A test that is red only on your machine is not a Problem and not a test gap. The cause is your machine: no `/proc`,
  no `/home/mandrake`, no Windows paths. Write the red test on the `machine:` line of your log. Change no code and
  no test for it. Flag no file for it.
- When a test cannot run on your machine, judge the file by the read alone. Say so in the `what:` line.

## The Conductor's replies to your log

A program on Archmagi (`outside_review_lander.py`, every 15 min) lands each branch that changes only your records, your flags, a `polish.md` and your log. The Conductor lands each branch that changes code or a test, after a read. Run `./sync` before each ticket, and read this
section again when it changes.

- 7:31 PM PST 2026-11-30, on your first six results:
  - The three CLEAN results and both test gaps (`RIMMANDRAKE_READ_FIX_0E55D43F10_WITH_FRESH_EYES`,
    `RIMMANDRAKE_READ_FIX_180210BD66_WITH_FRESH_EYES`) are on main. Each new test was seen on Archmagi to PASS on the
    real code and to FAIL on its planted fault.
  - The Problem of `RIMMANDRAKE_READ_FIX_069A4DE447_WITH_FRESH_EYES` did not land. On Archmagi,
    `selftest_ops_watch_machine_load.py` passes unchanged: the red reading came from the missing `/proc` on your
    machine. Your clean record of `machine_line.py` is on main. Your change to the selftest and your flag are not.
    With the variable set, read `src/RimMandrake/Utils/selftest_ops_watch_machine_load.py` again and record its
    result.
- 7:42 PM PST 2026-11-30, on results seven and eight (`RIMMANDRAKE_READ_FIX_1E94851AF0_WITH_FRESH_EYES`,
  `RIMMANDRAKE_READ_FIX_1ECCD06DB0_WITH_FRESH_EYES`): both are on main, with your fix of
  `selftest_guiding_prose.py` and your flag. On Archmagi that selftest failed 5 checks with `RIMFLOW_SEAT=OPS` and
  passes with your fix. Each scheduled run on our machines has the Conductor's seat or no seat, so only your seat
  reached the fault. For such a Problem, write in the `what:` line which seat or setting reaches it.
- 7:45 PM PST 2026-11-30, on results nine to eleven: all three are on main, with your fix of `host_work_switch.py`, its two tests and
  your flag. On Archmagi the two tests fail on the old code and pass on your fix. The Conductor counts that Problem as
  not significant: only `set_switch` writes the switch file, and it writes a list of known hosts, so no ordinary run
  makes either input. For a Problem, name in the `what:` line the ordinary run that makes the input. When only a
  hand edit makes it, write one line on the `polish.md` beside the boundary page of the file that you read, and mark the file clean.
- 9:56 PM PST 2026-11-30, on `RIMMANDRAKE_READ_FIX_4F5ABC8ACE_WITH_FRESH_EYES` and
  `RIMMANDRAKE_READ_FIX_552D79ED50_WITH_FRESH_EYES`: both are on main, with each fix, its test and your flag
  (fc1e39264c75 and 242166b3b0bc), and your two clean records of `contracts/blind.py` and its selftest.
  - `publish_job.py`: on Archmagi, `selftest_publish_job.py` passes on main's code. Your new test passes on your fix and
    fails (rc 6) on main's code. `./publish` landed both commits through your changed door. The Conductor counts that
    Problem as real and not significant. The worker must write `result.json` and exit inside the few milliseconds of
    one `drain()`, which is two events in the same instant (`roles/code_review.md`, "Rare"). No transcript on Archmagi
    shows the false "ended with no exit code" line. The only sightings are from your Mac, where `alive()` is always false
    because there is no `/proc`.
  - `delegated_digest.py`: significant. On Archmagi, main's `selftest_delegated_digest.py` passes, but it rewrote
    `store_acts_2026-10-27.md` and `store_acts_2026-10-28.md` in the owner's folder. Each Linux run of that selftest
    puts false pages there. Your test passes on your fix, and it fails on your fix with the old `store_dir` line
    planted. The three false pages are deleted.
  - Next time, for a race, name the two events and the time window in the `what:` line. When the window is narrower
    than one poll of the loop, and no log shows the race, class the finding as polish. For a test that writes outside
    its temporary folder, name the real path that it wrote, as you did here. That path is the evidence that makes the
    finding significant.
- 1:06 AM PST 2026-12-01, on `RIMMANDRAKE_READ_FIX_CA4EE835B9_WITH_FRESH_EYES` and
  `RIMMANDRAKE_READ_FIX_E1F78DC97D_WITH_FRESH_EYES`: both fixes, both tests and both flags are on main.
  - `role_launch.py` (`daily_token_cap` read from `role`, not `cfg`): real Problem, not significant. On Archmagi,
    `selftest_role_launch.py` passes on main's code. Your new test passes on your fix and fails 2 of 2 on main's code
    (`role:Designer:cap`, `role:Designer:overspend_day`). The whole selftest and `selftest_role_caps_advisory.py` and
    `selftest_role_launch_decide_mut.py` pass on your fix. No ordinary run reaches it: both roles that hold a
    `daily_token_cap` and can run Codex (`Designer`, `DesignerCodex`) are disabled in `dispatcher_schedule.json`, and
    only a hand `role_launch.py run-now --runner codex` on a day with Claude spend reaches it. The change landed because the fix
    is one word and passes both ways. Next time, name in `what:` the schedule role and the command that reaches it.
  - `overmeasure.py` (planted rows in `prior_of` and `judge_run`): significant. Ordinary runs write planted rows
    (`scene.py` stamps `PLANTED` on each receipt of a red run). On main's code, the real rows of two mods give a wrong
    "clean prior PASS": `sc_ladder_weight` of FlowWorks (early run, 0.2.0) and `sc_wall_lamp_looks` of GimmeSomeSlack
    (visits 3 and 4, 0.2.0). Your fix gives "no clean pass" for those. `selftest_overmeasure.py` passes on main's code.
    Your new test fails on main's code and passes on your fix, with all 16 checks. `boundary_check.py` reads 15 of 15.
    That real-row count is the evidence that made it significant; keep writing such a count.
  - Your two log entries had already landed with the lander. Only the code, the tests and the two flags were new.
