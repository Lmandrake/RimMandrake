# machine_route.py boundary: a worker on one machine that needs the other

Code: `src/RimMandrake/rimflow/machine_route.py`; its callers are `detached_helper._launch_locked` (the footer text and the
route check) and `work_router._route_offer` (the machine pin).
Tests: `src/RimMandrake/rimflow/selftest_machine_route.py` (one test per promise, by name).
Ruling: the user, 2026-12-09: no check refuses or re-routes a job that needs the other machine; the worker uses the
Tailscale route and gets the job done.

## ACCEPTS

- The machine a run starts on (`Archmagi` or `SteveDesktop`, read from the host name), an ssh runner, and a clock.
- A machine pin in any letter case (`archmagi`, `Archmagi`, `stevedesktop`, `local`).

## DOES NOT SURVIVE

- An ssh that hangs past its 10 s connect limit: the check reads `could not look`, and the launch goes on.

## PROMISES

- **a-steve-run-is-told-the-route-to-archmagi.** The text of a run on SteveDesktop names SteveDesktop as its machine, gives
  the command `ssh mandrake@archmagi-wsl '<command>'` for an act that needs Archmagi, and says that a job that
  needs the other machine is not a reason to stop. The text states no spend.
- **an-archmagi-run-is-told-the-route-to-steve.** The text of a run on Archmagi names Archmagi, gives the command
  `ssh mandrake@stevedesktop-wsl "<command>"`, and says the same.
- **the-route-check-gives-one-of-four-answers.** The check runs one `ssh -o BatchMode=yes mandrake@archmagi-wsl hostname` and reads
  `route open` (exit 0 and a host name), `route refused` (the key is not accepted), `machine not reachable` (no
  connection, time-out, no name), or `could not look` (the call itself failed or said something else). Nothing else.
- **a-closed-route-never-refuses-the-launch.** For each answer but `route open`, the text gains one line, "the route to
  Archmagi is closed now: <answer>", and the launcher writes one line to the Conductor log; the launch goes on. When the
  host has no Conductor log folder, the line is kept in the run's record and the launcher's output instead.
- **the-check-runs-once-and-only-on-steve.** One launch makes one ssh call. A launch on Archmagi makes none.
- **a-machine-pin-in-any-case-is-that-machine.** A pin `--host archmagi` or `stevedesktop` names the router's machine
  `Archmagi` or `SteveDesktop`, so a pin to a machine that is up is not read as "absent from the router snapshot". A pin
  that names no machine of the router stays unavailable. A closed machine (load line, disk floor, account) still waits.
