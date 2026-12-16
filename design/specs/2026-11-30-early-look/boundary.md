# BOUNDARY: the opportunistic early look on a version heavy in visuals or UI, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/early_look.py` (the mark in `plan.md`, the record `version/early_look.json`, the
brief lines, the status rows and the commands `mark`, `unmark`, `skip`, `looked` and `status`), the early-look lines
in `ingame_brief_text` and `brief_text` of `src/RimMandrake/rimflow/maturation.py`, and the "Ready for his review" rows
of `src/RimMandrake/Utils/maturation_nonmod.py`, and the early-look fault lines under each mod of
`src/RimMandrake/Utils/maturation_now.py` (`early_look_fault_lines`, `sub_lines`).
Item: `RIMMANDRAKE_OFFER_EARLY_LOOK_ON_VISUAL_MODS_HE_MAY_SKIP`, written 2026-11-30. His card of 11:58 PM PST
2026-11-29 (OWNER:1796025618565326155), typed: "(1) Yes, unless I say I have no time and thus skip it. It will be
opportunistic." The one-week study (`design/specs/2026-11-29-one-week-of-mods/one_page.md` §2, §3) measured two
FlowWorks send-backs by his walk after every check had passed, 44.5 h and 56.5 h each.
Ruling: `design/RimMandrake/standing_rulings.md` §The opportunistic early look.
Changed by his card of 10:55 PM PST 2026-12-04 ("Same-day fix, no hold"; item
`RIMMANDRAKE_START_EARLY_LOOK_FAULT_FIX_THE_SAME_DAY_NO_HOLD`): one finding per fault, a later look keeps the open
faults, and the page shows each open fault with its hours. On 2026-12-04 his look named Ignition's smoke fault at
5:41 AM PST, and its fix started at 8:11 PM PST.
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_early_look.py`.

## ACCEPTS (the only inputs this is built for)

- **a-mark-in-plan-md.** One line in `design/concepts/<Mod>/plan.md` that starts `Early look:` (a list dash or bold
  allowed) and names one or more versions (`0.2.0`), then its reason. The Designer writes it. The Conductor adds or
  removes it with `early_look.py mark|unmark`.
- **the-record.** `design/concepts/<Mod>/version/early_look.json`: `version`, `visit`, `game`, `save`, `grid_key`,
  `at`, `unit`, written by the live driver of the visit; `skipped`, `looked`, `faults` (a list of {`at`, `said`}, one
  per fault he named) and `resolved` written by `early_look.py`. A record written before `faults` existed reads its
  `looked` words whole as one fault.
- **a-stage-record.** `version/stage_record.json` as `maturation.py` writes it.

## DOES NOT SURVIVE (not promised)

- **a-driver-that-saves-no-look.** The live driver writes the save and the record. A driver that does not leaves no
  line. The next visit's brief asks again while no record exists for the version. No exit checks it, by his word.
- **a-save-that-is-gone.** The line names the save that the record names. Nothing checks the save file on the game.

## PROMISES (each one is owed a test of the same name)

- **a-marked-version-is-read-from-plan-md.** `marked` reads a mark line that names the version. It reads no mark for
  another version, for a plan with no mark line, or for a missing plan.
- **a-marked-first-visit-brief-asks-for-the-save.** The in-game brief of a marked version with no early-look record
  asks the driver for one keeper save with a grid key and the record `version/early_look.json`, and says that no exit
  reads it. The brief of an unmarked version, or of a version whose record exists, has no such section.
- **a-recorded-look-shows-one-ready-line.** A marked version with its record, not skipped and not looked, before his
  walk, gives one "early look ready" row under "Ready for his review", with the game and the save.
- **a-ready-row-reads-its-time-by-the-one-decider.** The row's `at` is the epoch that `_instant` gives for the
  record's `at` (a time with no zone is UTC), the same reading that the fault ages use; an unreadable time is 0.
- **an-unmarked-version-shows-no-line.** An unmarked version gives no row, even with a record.
- **a-skip-or-a-look-removes-the-line.** `skip <Mod> --why` records the skip and `looked <Mod> --findings` records
  his words. After either, the version gives no row. A record of another version gives no row.
- **his-words-reach-the-fixer.** After `looked`, the offline-build brief and the in-game brief of that version carry
  his words as findings that the next counted pass waits on, and name `early_look.py resolve` (changed 2026-12-05:
  standing_rulings.md §The opportunistic early look).
- **no-stage-exit-reads-the-look.** The exit readers (`read_exit`, `read_ingame_exit`, `exit_met_clause`, `evaluate`,
  `advance`, `blind_facts`) do not read the early look, and the in-game exit reads the same with or without a ready,
  unlooked early look. The gate before the counted pass (`open_fix_set`, read by `ingame_facts`) holds for the look
  only when it has his words and no resolve after them: a ready save, a skip and a resolved look add no blocking item.
- **each-fault-is-its-own-finding.** `looked --fault "..."` (repeated) records one fault per entry; with no
  `--fault`, his words whole are one fault, and a look with no words is none. Each open fault is one blocking item of
  `open_fix_set` and one line of the fixer's brief.
- **a-second-look-keeps-the-first-faults.** A later look adds its faults beside the open ones; it never replaces them.
  A resolve closes every fault named at or before it, and a fault named after the resolve stays open.
- **each-open-fault-shows-its-hours.** `page_lines` gives one line per open fault of the current version, with the
  hours since he named it. The Maturation page draws the lines under the mod (`maturation_now.sub_lines`). A resolved
  fault and a look with no fault give no line.

Later lists beside this page: `polish.md` (none yet) and `next_version.md` (none yet).
