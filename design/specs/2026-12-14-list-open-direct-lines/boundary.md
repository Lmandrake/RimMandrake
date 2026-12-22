# BOUNDARY: every open direct line of the Conductor is counted at each wake and listed in the owed list, until it is closed, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/owed.py` (`open_direct`, `direct_suffix`, `read_live_runs`, `direct_block`, `direct_count_line`), `src/RimMandrake/rimflow/direct_triage.py`, `src/RimMandrake/rimflow/cli.py` (`queue --owed`, `direct triage`), `src/RimMandrake/rimflow/seat_restart.py` (`_wake_direct`, `RESTART_PROMPT_RE`, `LEGACY_FIRST_PROMPTS`).
Tests: `src/RimMandrake/rimflow/selftest_open_direct_lines.py` (each promise below has a test of its name). The wake's no-home list is the second page, `wake_words.md`, in this folder.
Item: `RIMMANDRAKE_LIST_EVERY_OPEN_DIRECT_LINE_OF_THE_CONDUCTOR_AT`, written 2026-12-14. Evidence: `design/RimMandrake/rulings_audit_2026-12-14.md`, §How a window restart loses work, mechanisms 1, 2, 3 and 8.

Why. The Conductor parks an unfinished promise as a direct line marked `mine`. No lane starts a `mine` line, `owed.py` left it out, and no wake named it. MEASURED by the audit: 7 of 10 lines that hold his orders appeared in no later wake; 104 lines were open, and 88 of the direct lines filed since 2026-12-10 were never started. A `mine` line was invisible to the next window, and his order was lost at the window restart.

Offline simulation: no. The list is a read of the ledger and the run records; the test plants lines and records.

## ACCEPTS

- **the-replayed-ledger.** Items with `kind`, `open`, `owner`, `direct` (mark), `created_at`, `title`; the run records of the dispatcher state folder.

## DOES NOT SURVIVE

- **a-line-marked-open-or-taken.** It belongs to a worker and is not listed or counted.
- **his-typed-words.** Their capture and binding are `design/specs/2026-12-14-his-words-stay-open/`.

## PROMISES

- **hook-line-counts-the-mine-lines.** `owed.banner` (the line the Conductor sees on every message) ends with the count of the seat's open direct lines marked `mine` and the age of the oldest. The seat's lines are its own and those filed `--for OWNER` by the Conductor under his words. A closed line, a line of another seat or kind, and a line marked `open` or `taken` are not counted. Danger guarded: a lost promise; nothing else shows it.
- **the-owed-view-lists-oldest-first-with-run-state.** `owed.direct_block` lists every such line oldest first with its age and `RUN LIVE` or `no run`. No open line: nothing is printed.
- **unread-run-records-say-could-not-look-never-no-run.** A run-record folder that cannot be read says `run state: could not look (<cause>)`, and each line reads `run?`, never `no run`; a view that did not read the records says `run state not read`.
- **a-long-list-prints-the-oldest-and-the-last-day-and-the-rest-goes-to-a-file.** More than 30 lines: the 30 oldest and every line opened in the last 24 hours are printed, and the whole list goes to `<dispatcher state>/open_direct_lines.<SEAT>.txt`, whose path the last line prints; a failed write is said. 30 lines or fewer: all printed, no file.
- **live-runs-read-from-the-run-records.** A record `launching` or `running` whose unit is not dead is live; a run on another host reads live while its record says so; a finished record or a dead unit is not live; an unreadable folder is could-not-look, never an empty map.
- **the-short-wake-prints-the-count-and-the-command-beside-cut-words.** `seat_restart.py wake` prints one line at every wake: the count, the age of the oldest line, the run state, the command that lists the lines and the triage command. That line keeps its room when words are cut (26 of 44 wakes overflowed). With no open line it prints nothing; a ledger that cannot be read says `COULD NOT LOOK`. Until 2026-12-22 the wake printed the whole block (87 lines open, about 7,000 characters at each wake).
- **the-installed-launch-prompt-is-not-his-message.** `RESTART_PROMPT_RE` matches the fleet-launch prompt text that the installed Windows Terminal profiles still carry (`LEGACY_FIRST_PROMPTS`) as well as the template's; a person quoting it among his words is still a human message. The profiles are refreshed by `python3 src/RimMandrake/Utils/install_wt_seat_profiles.py`.
- **run-facts-read-status-and-shas-from-the-result.** `direct_triage.run_facts` reads the `STATUS:` word and the shas of the `LANDED:` line from a run's RESULT (its out file, else the record's text); a hex word with no digit is no sha.
- **triage-closes-a-done-run-with-its-one-sha.** `rimflow direct triage` closes a line a run ended `STATUS: DONE` with that run's one landed sha, or with an evidence line naming the run and the shas when none or several stand.
- **triage-never-closes-a-sha-that-owes-its-read-or-cannot-be-read.** A sha that owes a fresh read stays open and prints its read command; a sha that cannot be read stays open with the cause.
- **triage-closes-a-superseded-line-only-on-a-done-item-named-as-its-successor.** A note or title saying `superseded by` or `replaced by` a done item, or a done item filed `--caused-by` the line, closes it with that item. A bare mention, or an item not done, closes nothing.
- **triage-never-closes-a-live-run-a-run-not-done-or-a-line-with-no-run.** These are printed in their groups and stay open: a closed line with no evidence loses the promise a second time.
- **triage-dry-run-closes-nothing-and-a-failed-close-stays-open.** `--dry-run` writes nothing; a close that returns non-zero leaves the line listed open.

## LIFE CYCLES

- **a message:** the hook prints `OWED …` → `owed.banner` → `direct_suffix`.
- **a wake or `queue CONDUCTOR --owed`:** `direct_block(world, seat, runs=read_live_runs())`.
- **the Conductor works the list down:** `rimflow direct triage [--dry-run]`, then `rimflow direct close <ID> <sha | evidence>` for each line he decides.
