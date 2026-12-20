# The pinned Python exists on every host that runs units, and no launch starts a unit whose interpreter is absent

Code: `src/RimMandrake/rimflow/pinned_py.py`, `src/RimMandrake/rimflow/control.py` (`unit_executables`, `absent_executables`, `exec_failure`, and their use in `launch_unit`), `src/RimMandrake/rimflow/detached_helper.py` (`outcome`), `src/RimMandrake/Utils/ops_clocks.py` (`install`) and `infrastructure/stevedesktop/bootstrap_wsl.sh` (`pinned_py`, the daily self-upgrade).
Tests: `src/RimMandrake/rimflow/selftest_pinned_py.py`.
Item: `RIMMANDRAKE_PROVISION_PINNED_PY_ON_EVERY_HOST_AND_REFUSE_ABSENT`.

Commit 5b660aa9a5 made RimMandrake's units and child processes run `/home/mandrake/ClaudeWork/python/py` (`PINNED_PY`). Only Archmagi had that path. On SteveDesktop, systemd failed every unit that named the path at EXEC (status 203). The start check of a detached run (its `ExecCondition`) runs through that path, so systemd skipped the unit without a word: `systemd-run` returned 0, the run stayed `admitted` in the control store, and the end watcher reported each run hours later as "killed: unknown" with no result. On 2026-12-19, four detached runs on SteveDesktop never started this way (admitted 17:00, 17:03, 18:42 and 21:43 PST).

## PROMISES

- **ensure-links-an-absent-pin-to-a-fitting-candidate.** `pinned_py.py ensure` links an absent or dangling `PINNED_PY` to the first candidate (uv's 3.14 minor directory, then `/usr/bin/python3`) that runs Python 3.14 or newer. `ensure` passes over a lower candidate, never re-points a present path, and with no fitting candidate exits 1, names each candidate with its version, and makes nothing.
- **launch-fails-before-admission-on-an-absent-executable.** `control.launch_unit` reads the absolute executable of each `Exec*=` property (its systemd prefix stripped) and of the payload. When one is absent on this host, the launch fails (rc `LAUNCH_EXEC_ABSENT_RC`, not a refusal) before admission, naming the path and the provisioning command; `systemd-run` is never called. An absent `PINNED_PY` is provisioned first when a candidate fits, and then the launch goes on.
- **a-start-check-failed-at-exec-is-a-launch-failure.** When a blocking `systemd-run` returns 0 and the run is still `admitted`, the start check never ran. The launch then marks the run `fail_launch` and returns a launch failure (rc `LAUNCH_EXEC_FAILED_RC`) that names the journal's EXEC line, at once. The payload never runs.
- **finish-reads-an-exec-failure-as-launch-failed.** A run with no result and no ExecStopPost variables, whose unit the journal says failed at EXEC, ends "launch failed: ... (<path>: <error>)", never "killed: unknown". With no EXEC line, the run ends "killed: unknown" as before.
- **bootstrap-provisions-the-pin-every-pass-and-daily.** `bootstrap_wsl.sh` runs `pinned_py.py ensure` in its clone pass and in pass1 and pass2, and the daily self-upgrade runs it after it pulls the runner clone.
- **ops-clocks-install-provisions-the-pin-first.** `ops_clocks.py install --apply` provisions `PINNED_PY` before it writes a unit text that names it, and writes nothing (exit 2) when it cannot.

## ACCEPTS

- **a-launch-with-no-wait.** A launch with `--no-block` or a timer, path or socket option: `systemd-run` returns before the start check runs, so the after-launch reading is skipped; the end reading (`outcome`) still names an EXEC failure.
- **a-lagging-journal.** The after-launch reading waits up to 3 s for the journal's EXEC line (measured 0.15 to 0.23 s on SteveDesktop, 2026-12-20). A later line leaves the launch failure said without the path.
