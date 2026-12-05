# SteveDesktop Bash hook gate

Code: `.claude/hooks/bash_gate.py`, `.claude/hooks/bash_hook_trial.py`.
Test: `.claude/hooks/selftest_bash_gate.py`.

## ACCEPTS

The Bash PreToolUse JSON object, current directory, project directory, and
environment the existing command hooks receive. The gate uses their current
Python entry points. The trial command accepts a clean project settings file
in a Git checkout on SteveDesktop. Claude loads the generated project settings
through its normal project settings source.

## DOES NOT SURVIVE

A process kill, interpreter failure, or a check that never returns. Existing
checks that deliberately handle unavailable data keep that behavior. The gate
catches errors that escape a check.
A changed Bash registration uses the upstream hooks until the gate supports the
new registration. Disable the trial before checking out a revision that predates
the filter program or editing the project's settings.

## PROMISES

- **bash verdicts and words match.** Each configured Bash pre-check is covered.
  A Bash pre-check is a hook in a group whose matcher names Bash. A hook on
  every tool (matcher `*`) is not a Bash pre-check; it runs beside the gate.
  The combined verdict refuses when any check refuses. Each check receives the
  same input. Its verdict and words appear in the combined response in project
  settings order.
- **a crash refuses and the other checks finish.** An uncaught check error
  produces one plain line naming the check. The gate still presents the
  other checks' verdicts.
- **local activation preserves other wiring.** SteveDesktop activation
  replaces only the Bash pre-checks, retains the checkpoint, other
  matchers and each hook on every tool (matcher `*`), survives a checkout update, and has a one-command rollback. The
  indexed settings retain their original bytes.

## LIMITS

The trial settings add the existing Bash hook timeouts for the combined process.
The sum preserves time for serial checks that may wait on Git or storage.

## OFFLINE SIMULATION

Yes. Replay recorded Bash hook inputs with isolated Git repositories and
checkpoint files. Run legacy hook processes and the real gate against the
same inputs. Verify local settings in a disposable repository and measure the
two hook paths on SteveDesktop without running the recorded shell commands.
