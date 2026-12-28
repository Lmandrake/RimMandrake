# BOUNDARY: an unattended Gemini command gets no terminal on stdin, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/agy_no_tty.py`, the `windows_stdin` group of `.agents/hooks.json`, and `as_root` of
`src/RimMandrake/Utils/order7_guard.py`. Line: `RIMMANDRAKE_END_SPINNING_CONSOLE_HOSTS_ON_GUARDIAN_BY_PROGRAM`, written
Sun 2026-12-27. Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_agy_no_tty.py`.

## Why

The four of 2026-12-27 came from Gemini runs on Guardian. `agy` runs a command on a terminal that nobody answers. A
Windows program started there never runs: its console host (`--headless --inheritcursor`) asks the terminal for the
cursor position and waits, and it spins after the command is cancelled. The commands were `wsl.exe -u root -- id` at
8:47 PM PST on Dec 25 (`order7_guard` work), and `powershell.exe Get-WinEvent` at 9:04 and 11:03 PM; the 9:07 host
matches the same run's command 43 s before. Reproduced on 2026-12-27 in a bare pseudo-terminal: stdin on the terminal
left a host at 1.1 processors; stdin from `/dev/null` made no host and the program ran.

## The design

- **The cause.** Before each `run_command` of an unattended `agy` run under WSL, the command is run in a group with
  stdin from `/dev/null`. The hook answers only a run started with `--dangerously-skip-permissions`, because a hook's
  default decision is allow. `order7_guard`'s root call takes no terminal of its caller's.

## ACCEPTS (the only inputs this is built for)

- **an-agy-pretooluse-call.** The JSON that `agy` gives a `PreToolUse` hook for `run_command`.

## DOES NOT SURVIVE (not promised)

- **typing-into-a-running-command.** Text that an unattended `agy` run sends to a command it started does not reach it,
  because stdin is `/dev/null`.
- **other-terminals.** A person, or another agent's terminal, that starts a Windows program on a terminal nobody answers
  still leaves a host. `conhost_reap.py` ends it on Guardian only.

## PROMISES (each one is owed a test of the same name)

- **an-unattended-gemini-command-gets-no-terminal-on-stdin.** The rewritten command sees no terminal on stdin.
- **the-rewrite-keeps-the-command.** A heredoc, a comment, a background job, two lines, a pipe and the exit code behave
  as before.
- **a-run-a-person-answers-is-left-alone.** No rewrite without the skip flag, off WSL, or for another tool.
- **an-unreadable-input-changes-nothing.** The hook says nothing and exits 0.
- **the-check-is-registered-for-gemini-commands.** `.agents/hooks.json` names it for `run_command`.
- **the-root-call-of-order7-guard-gets-no-terminal.** `as_root` passes `stdin=DEVNULL`.

## Offline simulation: yes

A real pseudo-terminal drives the rewritten command. Live readings of 2026-12-27: `agy` printed `TTY` without the
hook and `NOTTY` with it, and ran `cmd.exe` to its end with it.
