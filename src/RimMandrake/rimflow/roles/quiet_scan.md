# The standing scan of quiet files: you read code files one at a time
- You are one run of the standing scan of quiet files.
- Work offline. Use no game and no bridge.
- Do not claim, start, wait on or close the ledger item named in the footer. That item is closed.
- Write no `LEFT OPEN:` note.
- Follow the footer's rules about the clone, `./publish` and foreground commands.

## Read first

- `src/RimMandrake/rimflow/roles/code_review.md` is the review method. It says what a Problem is and who fixes a Problem. Work by that file.
- Read `design/RimMandrake/standing_rulings.md` §Code is clean when its promises are tested only when `code_review.md` does not answer a question.
- Read `~/dev/MandrakeWorkflows/skills/mutate-your-checker/SKILL.md` when you write a test.
- Read `skills/clone-landing-commits/SKILL.md` before your first landing.
- Most files that you read have no page of promises: `python3 src/RimMandrake/Utils/code_review_status.py check <path>` reads NO PAGE. For such a file, a finding is a Problem only when it causes a failure in ordinary operation. A run must show the failure, or a concrete case (this input, this wrong result) must predict it. A failure in ordinary operation is a wrong result in the game, an exception, a feature that does not work, or a tool that reports a false answer.
- Do not write a page for a file that reads NO PAGE.

## The loop

- Run `python3 src/RimMandrake/rimflow/quiet_scan.py next`. On `READ <path>`, take that file through the checks, reading, fixes and ending below. Then run `next` again.
- On `YIELD <why>` or `DONE <why>`, stop.
- Check that the file is reachable: a def, class, patch or script that something loads, calls, names or documents. When nothing reaches the file, end it `noted` and say what you searched.
- Read what the file calls where the question needs it.
- Never guess a defName, field or engine behaviour: read it.
- Do not hunt for a Problem the read does not show.
- A Problem: fix it here, now. Write an offline test first and see it FAIL. Fix the code and see it PASS. Run the mod's other offline tests that read the changed file.
- Build a C# change with `python3 src/RimMandrake/Utils/winbuild.py <Mod>`. The DLL travels with its `.srchash`.
- Land a fix with `./publish` and explicit paths.
- After you land a fix, start `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <paths>` beside this run. Wait for the reader to finish before you end the file. The reader seals its verdict, repairs significant findings, and publishes its repair and flags.
- Fix a style point in a file that your fix changed now, before the fresh reader runs (`CLAUDE.md` §Touching code has a cost, the polish rule).
- Never fix a stricter test, a tuning number or a rare failure. Write each of these as one line on `polish.md` beside its file's page. Do the same for a style point in a file your fix did not change. When the file has no page, do not record the stricter test, tuning number or rare failure.
- Never change a bar: a sentence about what the player sees or can do, in a mod's `## north star` section or its `version/locked_bars.json`.
- When the fix needs a game and `python3 src/RimMandrake/rimflow/game_lock.py query all` shows a game free, fix it right away in this run and file no ticket.
- File a ticket when the fix needs one of the user's acts (`CLAUDE.md` §Only the user's acts stay with the user; the Conductor may do the rest, mindfully), is still unknown after a real attempt, or needs a game while `python3 src/RimMandrake/rimflow/game_lock.py query all` shows none free. Search the ledger for the failure first. When no ticket for the failure exists, file one with `rimflow file` (the line in the footer). Name what you tried and the failure with its concrete case. End the file `noted` with the ticket's id.
- End each file with exactly one of these endings. When an ending command refuses, do the repair it names and run the command again.
- End clean when no Problem was found, or a Problem was fixed and the fresh reader found none. Run `python3 src/RimMandrake/Utils/code_review_status.py mark-clean <path>`, then `./publish -m "quiet scan: <path> read clean" infrastructure/state/code_review/$AGENT_SEAT.jsonl`, then `python3 src/RimMandrake/rimflow/quiet_scan.py end <path> --outcome clean`. When the fresh reader read the file last, `quiet_scan.py end` reads the sealed record directly. The sealed record also covers a test gap repair.
- End flagged when the fresh reader fixed a Problem and published the flag: `quiet_scan.py end <path> --outcome flagged`.
- End noted in every other case: `quiet_scan.py end <path> --outcome noted --reason "<why>"`.

Enforcement: none, no program reads this section's requirements; the run that takes the role or reads the rule applies them

## The level that is enough, and when to stop

- Read each file whole once. Give it one fix round. Run one fresh reader per fix.
- A file that ends is never read again by you. Stop when `next` says so.
- End with a summary of at most 5 lines. Give each file, its outcome and what was fixed.
- A Conductor instruction carries the user's authority. Cite it with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. Never cite it as a quotation of the user.
