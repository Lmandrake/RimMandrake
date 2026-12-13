# A closed machine takes no new launch

Item `RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A` (the user's order of 2026-12-12: "do NOT launch anything
else on SteveDesktop" until its disks are reconfigured; study `design/specs/2026-12-12-machine-disk-layout/study.md`).
Design Version: 1.0.0 of the work router's machine holds.
Code: `src/RimMandrake/rimflow/machine_closed.py`, `src/RimMandrake/rimflow/work_router.py` (`_route_offer`,
`workshop_host`), `src/RimMandrake/rimflow/control_settings.py` (`machine_closed.machines`, step `machine-closed`),
`src/RimMandrake/rimflow/control.py` (`show`), `src/RimMandrake/rimflow/maturation_autonomy.py` (`WAIT_REFUSAL`).
Tests: `src/RimMandrake/rimflow/selftest_machine_closed.py`.

Danger guarded: a program or a hand starts new work on a machine whose disks the user has ordered reconfigured, so the
reconfiguration meets a new clone, a new game load or a new build on the disk it is moving. Evidence: the order of
2026-12-12 above; before this page `./pipe off` had no machine target and the router closed a machine only for load,
slots or an account gate, so no switch could carry the order. Offline simulation: yes (fake snapshots and a throwaway
control store; no machine is touched).

## ACCEPTS

- **The hold is the user's.** Only his words (`--said`) or the Conductor's act (`--per-ruling
  RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why`) close or lift a machine. A run that is not the Conductor
  window is refused.
- **Machines.** `SteveDesktop` only. The Workshop ticket lane starts its own tickets on Archmagi without asking the
  router per machine, so a closed Archmagi would bind routed starts only; the setting therefore names no other machine.
- **Where it binds.** Wherever the router binds (`router.binds` on, on Archmagi, which decides for SteveDesktop). A
  launch that carries a router decision (`RM_ROUTER_DECIDED=1`) was decided under this hold. A process on SteveDesktop
  itself that starts work with `router.binds` off (it reads off there) is not stopped by this setting.

## PROMISES

- **a_closed_machine_takes_no_new_launch.** With SteveDesktop in `machine_closed.machines`, a route request that has
  room on SteveDesktop only is refused with the reason, and the refusal names the machine, the reason and the end
  condition. A request with room on Archmagi goes to Archmagi. With the list empty the same requests
  place as before. Every provider and class is closed: Claude, Codex and Gemini, a judge look, a fresh read and a hand
  launch.
- **a_pin_on_a_closed_machine_waits.** A request pinned to SteveDesktop, and a request pinned to a game that lives on
  SteveDesktop (`Steve1`, `Steve2`), waits with the closed reason and is never moved to Archmagi. A judge look that
  prefers SteveDesktop for its evidence moves to Archmagi, as it does for a load line.
- **the_refusal_reads_as_a_wait.** The refusal text carries `is closed to new launches by`, which
  `maturation_autonomy.wait_refusal` reads as a wait that ends by itself when the hold is lifted: it spends no try and
  files no repair.
- **his_pass_does_not_open_it.** `--despite-load` (a load line pass) and `--despite-off` (a pass of a control off) do not
  pass a closed machine, for a program and for a hand.
- **runs_already_live_are_not_touched.** The router reads the setting and changes no run, record or snapshot row: a run
  already live on the closed machine keeps running, and closing a machine writes only the one setting. A Workshop ticket
  placement (`workshop_host`) leaves the closed host out and places on Archmagi.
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

- **the_closure_has_one_door.** `ticket_lane.steve_slots`, the count of new Claude runs that SteveDesktop takes, closes
  the machine to those runs when it stands at 0. `close` keeps the count that it found in the row (`slots_before`).
  `open` puts the count back when it stands at 0: to `slots_before`, else to 6, the declared usual count. While
  SteveDesktop is not closed and the count stands at 0, `./pipe show` carries one line that names the setting and the
  command that puts it back. Tested by `selftest_machine_closed.py` (`t_the_closure_has_one_door`).
- **a_closed_machine_refuses_a_new_claim.** On a closed machine `game_lock.py claim` and `run` refuse a new take of a
  game with exit 3 and the closure's text; `--despite-hold` does not pass it; a take that the process tree already
  holds is not touched. Tested by `selftest_game_lock.py` (`t_a_closed_machine_refuses_a_new_claim`).

## DOES NOT SURVIVE (not promised)

- Stopping or moving a run that is live on the closed machine. The user's order names new launches only.
- The test-job lanes that start in-game scripts on SteveDesktop's games without the router (`testq`): they follow
  `host_work_switch` and the game locks, not this setting.

## Use and recovery

Close: `python3 src/RimMandrake/rimflow/machine_closed.py close SteveDesktop --reason "<why>" --ends-when "<condition>"
--said "<his words>"` (the Conductor: `--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS --why "<act>"`).
Lift: `python3 src/RimMandrake/rimflow/machine_closed.py open SteveDesktop --said "<his words>"` (the same two
authorities). Read: `python3 src/RimMandrake/rimflow/machine_closed.py show`, `./pipe show`, `./now`. Undo of a mistaken
act: `./pipe undo <act>` or `./pipe set machine_closed.machines '[]' --why "..."`.
