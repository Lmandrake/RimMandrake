# SteveDesktop Bash hook trial measurement

Measured on SteveDesktop WSL on December 1, 2026. Both arms used the same
[200 recorded Bash tool inputs](commands.jsonl).

| Arm | PreToolUse | PostToolUse | Wall time for 200 |
|---|---:|---:|---:|
| SteveDesktop project settings | 15 | 1 | 25.781 s |
| SteveDesktop trial settings | 1 | 1 | 22.871 s |

The replay saves 2.910 seconds over 200 commands, about 11.3%. It starts
3,200 hook commands before and 400 after. Shell wrappers and subprocesses
inside the checks are included in the wall time.

The harness starts matching hooks concurrently within each event, then runs
the post-hook for allowed inputs. The corpus is a read-oriented sample of
successful Bash calls from the transcripts available on SteveDesktop. Each
entry names its source session and message UUID. The recorded commands
themselves are never executed. This is hook wall time in a replay outside the
interactive Claude client. The run uses a private checkpoint directory so a
real account switch cannot change the timing arm.

The audit counted 18 for Archmagi. The project contributes 15 pre-hooks and
one post-hook on both hosts. Archmagi's user settings add the Machinist Bash
guard and the dashboard post-hook. SteveDesktop's user settings had no Bash
match in either event. The account-switch checkpoint needs the successful
PostToolUse event and remains in that phase.

Reproduce from the repository root.

    python3 .claude/hooks/selftest_bash_gate.py
    python3 .claude/hooks/selftest_bash_gate.py --benchmark

## Checks and evidence

The parity run uses three [recorded refusals](refusals.json) and 15 fixture
cases. It observes a refusal from each of the 14 Bash checks that can
block, the nonblocking skill warning, and the account-switch checkpoint.
The replay verifies the combined verdict and each message's wording.
The crash test holds two existing refusals on either side of a planted
crash and also tests the crash on an otherwise allowed input.

The four checks named in the [Gemini audit](../2026-12-01-efficiency-audit/audit.md)
all remain. The replay observes their four refusals on the push fixture.
It also observes texture refusal at commit and orphan item prose refusal
on a publish command before a native pre-push hook would run. A bare Git
pre-push verdict is evidence for the transfer it sees. The Bash hook
messages speak to the earlier command and its suggested repair.

## Trial operation

The active checkout on SteveDesktop uses a local Git filter for
`.claude/settings.json`. It keeps the upstream settings in the Git index and
writes the trial configuration to the working file. Claude reads its ordinary
project settings and instructions. The filter reapplies the trial when Git
checks out an updated copy of the settings. If the upstream Bash registration
changes, the filter writes the complete upstream configuration.

Disable the trial from this checkout with one command.

    python3 .claude/hooks/bash_hook_trial.py disable

The test verifies that Git can stage and update the settings while keeping
the canonical configuration upstream, and that rollback restores the original
settings. Disable the trial before editing that file or checking out a revision
that predates the filter. Tests of the individual legacy settings registrations
use the default project configuration from main.

The blind Gemini read found a discrepancy when an old orphan check passes on
a missing push directory, and a risk to project instructions and skills from
the initial launcher flags. The parity test now includes the missing directory.
The activation test checks the project settings file, instructions and skill in
place through activation, a Git checkout update and rollback.

Publication ran 13 tree checks. The eight selected pipeline checks ran on the
exact candidate tree before publication. The commit records that independent
run in its publish trailer.

A fleet switch needs the owner's decision after a real SteveDesktop session,
checks of each host's user hook inventory and aggregate latency, and a
separate change to the shared project settings with a rollback. The two
Archmagi user hooks must be accounted for if their process count is in scope.

The replay follows Claude Code's hook-event ordering. [Hooks reference](https://code.claude.com/docs/en/hooks)
