# A closed machine takes no new launch

Item `RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A` (the user's order of 2026-12-12: "do NOT launch anything
else on SteveDesktop" until its disks are reconfigured; study `design/specs/2026-12-12-machine-disk-layout/study.md`).
Design Version: 2.0.0 (the work router is retired; each launch asks the switch itself).
Code: `src/RimMandrake/rimflow/machine_closed.py`, `src/RimMandrake/rimflow/detached_helper.py` (`switch_refusal`),
`src/RimMandrake/rimflow/game_lock.py` (`machine_closed_text`), `src/RimMandrake/rimflow/control_settings.py`
(`machine_closed.machines`, step `machine-closed`), `src/RimMandrake/rimflow/control.py` (`show`).
Tests: `src/RimMandrake/rimflow/selftest_machine_closed.py`.

Danger guarded: a program or a hand starts new work on a machine whose disks the user has ordered reconfigured, so the
reconfiguration meets a new clone, a new game load or a new build on the disk it is moving. Evidence: the order of
2026-12-12 above; `./pipe off` has no machine target, so no other switch can carry the order. Offline simulation: yes (a
throwaway control store; no machine is touched).

## ACCEPTS

- **The hold is the user's.** Only his words (`--said`) or the Conductor's act (`--per-ruling
  RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why`) close or lift a machine. A run that is not the Conductor
  window is refused.
- **Machines.** `SteveDesktop` (shown as Guardian) only.
- **Where it binds.** Each detached launch (`detached_helper.py launch`): on Archmagi for a launch with `--host`, and on
  SteveDesktop for a launch started there. Each new claim of a game on SteveDesktop.

## PROMISES

- **a_closed_machine_takes_no_new_launch.** With SteveDesktop in `machine_closed.machines`, a detached launch for
  SteveDesktop is refused before its line opens, and the refusal names the machine, the reason and the end condition
  (`is closed to new launches by`). A launch for Archmagi goes. With the list empty each launch goes.
- **his_pass_does_not_open_it.** `--despite-load` (a load line pass) and `--despite-off` (a pass of a control off) do not
  pass a closed machine, for a program and for a hand.
- **closing_and_lifting_are_one_line_commands.** `python3 src/RimMandrake/rimflow/machine_closed.py close SteveDesktop
  --reason "<why>" --ends-when "<condition>" --said "<his words>"` closes it (the first close writes the setting's first
  row itself), and `... open SteveDesktop --said "<his words>"` lifts it. Each needs one authority and refuses with its
  repair when it is missing; each lift keeps the closed row in the act's record (`./pipe log`).
- **a_closed_machine_shows_in_pipe_show.** `./pipe show` (and so `./now`, which prints it) carries one line while a
  machine is closed, naming the machine, the reason, who said it, the end condition and the lift command; with none
  closed it carries no line.
- **a_store_that_cannot_be_read_closes_it.** An unreadable store or a store with no row yet (`SettingMissing`, since no
  reader falls back to a default) closes SteveDesktop with a COULD NOT LOOK wording. A hold that cannot be read is never
  read as open.
- **a_closed_machine_refuses_a_new_claim.** On a closed machine `game_lock.py claim` and `run` refuse a new take of a
  game with exit 3 and the closure's text; `--despite-hold` does not pass it; a take that the process tree already
  holds is not touched. Tested by `selftest_game_lock.py` (`t_a_closed_machine_refuses_a_new_claim`).

## DOES NOT SURVIVE (not promised)

- Stopping or moving a run that is live on the closed machine. The user's order names new launches only.

## Use and recovery

Close: `python3 src/RimMandrake/rimflow/machine_closed.py close SteveDesktop --reason "<why>" --ends-when "<condition>"
--said "<his words>"` (the Conductor: `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<act>"`).
Lift: `python3 src/RimMandrake/rimflow/machine_closed.py open SteveDesktop --said "<his words>"` (the same two
authorities). Read: `python3 src/RimMandrake/rimflow/machine_closed.py show`, `./pipe show`, `./now`. Undo of a mistaken
act: `./pipe undo <act>` or `./pipe set machine_closed.machines '[]' --why "..."`.
