## The work

Fix: a Claude run launched on SteveDesktop is refused because the router's account gate cannot look

The fault, seen at 6:46 AM and 6:52 AM PST 2026-12-08. Archmagi was over its load line, so `python3 src/RimMandrake/rimflow/detached_helper.py launch --seat CONDUCTOR --item <ID> --brief-file <F> --model opus --budget-usd 60` went to SteveDesktop ("REMOTE: launch on SteveDesktop"). The launch there printed: "REFUSED: stated model opus waits: SteveDesktop: its live Claude account gate closed (COULD NOT LOOK: FileNotFoundError: [Errno 2] No such file or directory: '/home/mandrake/.local/state/rimmandrake/account_plan/machine.stevedesktop.json'); Archmagi: account steven gate closed (at its line)".

Readings at the same time on Archmagi: `./acct can-use steven` said yes (steven had 29% left, line 5%). The file `machine.stevedesktop.json` exists on Archmagi in `~/.local/state/rimmandrake/account_plan/` and said "nothing is refused". On SteveDesktop that folder holds only `frame.json`. So the gate check of `src/RimMandrake/rimflow/work_router.py` (the block that fills `machines[host]`, about line 425 to 475, and `_claude_wait_reason`) ran on SteveDesktop, where the account notice of SteveDesktop is not at the path that the code reads, and where the account plan of Archmagi cannot be read. Both hosts then read closed, and no Claude run can start on SteveDesktop by a hand launch. Also wrong: the text "Archmagi: account steven gate closed (at its line)" names a line that was not reached; a gate that could not be read must say so.

The work:
1. Find what the remote launch runs on SteveDesktop and which file holds SteveDesktop's own account notice there (`src/RimMandrake/Utils/account_plan.py`, the `machine` functions; `run_host.py`; `control_snapshot.py`).
2. Write a test first that is red for this fault: the gate check, run as on SteveDesktop with the files that SteveDesktop really has, reads SteveDesktop open when its notice refuses nothing.
3. Fix the code. A gate that cannot look names "could not look" and its cause, and never "at its line".
4. Prove it live: launch a harmless read-only detached run on SteveDesktop with `--host SteveDesktop --read-only` and a one-line brief ("print the date and end"), and show that it starts.
5. File no ticket for what you fix here. Land with `./publish`. Run the fresh read of the fix once (`python3 src/RimMandrake/rimflow/fresh_reader.py read --fix <sha> <path>...`, tool limit over 10 minutes). Close the ticket of this run with the sha.

Rules for this run:
- Read `skills/using-rimflow/SKILL.md`, `skills/clone-landing-commits/SKILL.md` and `skills/using-stevedesktop/SKILL.md` first.
- Two tests bind every touch of code (`CLAUDE.md`, section "Touching code has a cost").
- Log each ledger act with `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM` and this text in `--why`: "Conductor, on the order of the user of 6:35 AM PST 2026-12-08: full functionality now; diagnose and repair".
- Start no workers of your own except the one proof run of step 4. Stop no run of another agent. Start no game work.
- End with a result that a reader with no context understands.
