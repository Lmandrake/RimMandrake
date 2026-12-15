# Boundary: every open direct line of the Conductor is listed at each wake and in the owed list, until it is closed

Line: `RIMMANDRAKE_LIST_EVERY_OPEN_DIRECT_LINE_OF_THE_CONDUCTOR_AT`. Design Version: pipeline code (no mod).
Evidence: `design/RimMandrake/rulings_audit_2026-12-14.md` §How a window restart loses work, mechanisms 1, 2, 3 and 8.

## The harm
The Conductor parks an unfinished promise as a direct line marked `mine`. No lane starts a `mine` line, `owed.py` left
it out, and no wake named it. MEASURED by the audit: 7 of 10 lines that hold his orders appeared in no later wake; 104
lines were open, and 88 of the direct lines filed since 2026-12-10 were never started. A `mine` line was therefore invisible to the next
window, and his order was lost at the window restart.

## Promises (each is one test in `selftest_open_direct_lines.py` or `selftest_wake_sentences_stay_open.py`)
1. **count-in-hook-line**: `owed.banner` (the line the Conductor sees on every message) ends with the count of the seat's
   open direct lines marked `mine` and the age of the oldest. The seat's lines are those of the seat and those filed
   `--for OWNER` by the Conductor under his words. A line marked `open` or `taken` belongs to a worker and is not counted.
   Danger guarded: a lost promise. Nothing else shows it.
2. **list-in-owed-view**: `owed.direct_block` lists every such line, oldest first, with age and `RUN LIVE <unit>` or
   `no run`. The run state comes from the run records (`owed.read_live_runs`): a record `launching` or `running` whose
   unit is not dead; a run on another host is live while its record says so. A record folder that cannot be read says
   `run state: could not look (<cause>)`, never `no run`.
3. **wake-lists-until-closed**: `seat_restart.py wake` (short and full) prints that block at every wake. More than 30
   lines: the 30 oldest and every line opened in the last 24 hours are printed, and the whole list goes to
   `<dispatcher state>/open_direct_lines.<SEAT>.txt`, whose path the wake prints. A closed line leaves the list.
   Danger guarded: the 8 KiB wake cap cutting the list (26 of 44 wakes overflowed). The block is outside the cap and
   bounded by those two rules (each line is cut at 150 characters).
4. **message-recorded-only-when-every-order-is**: a typed message of his has a home only when every sentence of it that is
   not a question and has 4 words or more is on the ledger in an `--owner-said` event (the existing 5-word-run rule, applied
   to each sentence). A message with no such sentence keeps the whole-message rule. Danger guarded: one recorded
   sentence hid whole messages (4 measured at 1% to 49% of their words recorded).
5. **no-home-stays-until-recorded-or-released**: a message with an unrecorded sentence is printed at every wake until
   a later `--owner-said` event records it or `seat_restart.py release-words <key> --why "<reason>"` releases it. The
   list is the carry file `<restart dir>/wake_unhomed.<SEAT>.json`, written when the wake stamps. Danger guarded: the 1:59 AM
   order that printed once and was lost.
6. **fleet-prompt-not-his**: `seat_restart.RESTART_PROMPT_RE` also matches the fleet-launch prompt text that the installed
   Windows Terminal profiles still carry (`LEGACY_FIRST_PROMPTS`). The profiles are refreshed by
   `python3 src/RimMandrake/Utils/install_wt_seat_profiles.py` (a profile of the old text stays matched until then).
7. **triage**: `rimflow direct triage [--dry-run]` prints the open `mine` lines in three groups and closes the first two:
   (a) DONE: a run record of the line ended and its RESULT says `STATUS: DONE`; the line closes with the one landed sha
   when exactly one sha stands and it owes no fresh read, else with a one-line evidence text that names the run and the
   shas; a sha that owes a fresh read is printed with its read command and the line stays open; (b) SUPERSEDED: a note
   or the title of the line says `superseded by <ID>` or `replaced by <ID>` with a closed item `<ID>`, or an item filed
   `--caused-by` the line is done; closes with the item; (c) OPEN: no run ever; never closed by the command. A line with a
   run live, or a run that ended with no DONE, is group (c') `RUN NOT DONE`, never closed. Danger guarded: closing a line
   with no evidence loses the promise a second time.

Offline simulation: no. The list is a read of the ledger and the run records; the test plants lines and records.

## Not here
Capture of his typed words, `said` entries and hooks: `design/specs/2026-12-14-his-words-stay-open/`.
