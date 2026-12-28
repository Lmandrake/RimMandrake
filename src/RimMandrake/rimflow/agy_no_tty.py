#!/usr/bin/env python3
"""agy_no_tty.py: before each command of an unattended Gemini (agy) run under WSL, take the terminal off its stdin.

agy runs a command on a terminal that nobody answers. A Windows program started there never runs: its console host
asks the terminal for the cursor position, waits for ever and spins one processor after the command is cancelled
(Guardian, four on 2026-12-25, 43 processor hours each; `wsl.exe -u root -- id` and two `powershell.exe` calls). With
stdin from /dev/null WSL makes no such console and the program runs.

A PreToolUse hook of .agents/hooks.json for run_command. It rewrites only a run that already allows everything
(--dangerously-skip-permissions): a hook's default decision is allow, so it must not answer for a run a person answers.
Anything it cannot read changes nothing. Page: design/specs/2026-12-27-conhost-reap/boundary.md.
"""
from __future__ import annotations

import json
import os
import sys

SKIP = "--dangerously-skip-permissions"


def ancestors() -> list[list[str]]:
    out, pid = [], os.getpid()
    while pid > 1:
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                out.append([a.decode(errors="replace") for a in f.read().split(b"\0") if a])
            with open("/proc/%d/stat" % pid) as f:
                pid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return out


def under_wsl() -> bool:
    try:
        with open("/proc/sys/kernel/osrelease") as f:
            return "microsoft" in f.read().lower()
    except OSError:
        return False


def answer(text: str, chain: list[list[str]], wsl: bool) -> dict | None:
    """-> the hook's reply, or None to say nothing."""
    try:
        call = json.loads(text)["toolCall"]
        name, cmd = call["name"], call["args"]["CommandLine"]
    except (ValueError, KeyError, TypeError):
        return None
    if not wsl or name != "run_command" or not isinstance(cmd, str) or not cmd.strip():
        return None
    if not any(SKIP in argv and any(os.path.basename(a) == "agy" for a in argv[:2]) for argv in chain):
        return None
    # A brace group must contain a command. Bash ignores only spaces and tabs before a line comment.
    if all(not line or line.startswith("#") for line in (line.lstrip(" \t") for line in cmd.split("\n"))):
        return None
    # A group, not a subshell: cd and exit keep their meaning. The newline ends a heredoc or a comment.
    return {"decision": "allow", "overwrite": {"CommandLine": "{ %s\n} </dev/null" % cmd}}


def main() -> int:
    out = answer(sys.stdin.read(), ancestors(), under_wsl())
    if out:
        print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
