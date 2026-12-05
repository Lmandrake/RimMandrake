#!/usr/bin/env python3
"""selftest_restart_hold_not_mcp.py - an MCP server of a window never holds its restart; the hold line names why.

Page: design/specs/2026-12-04-restart-hold-not-mcp/boundary.md. Item: RIMMANDRAKE_FIX_RESTART_HOLD_COUNTS_MCP_SERVERS_AS_COMMANDS.
Each test reads the real seat_restart.background_commands / background_holds against a fake process table."""
import os
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selftest_seat_restart as T  # noqa: E402  (sets RM_DISPATCHER_STATE to its temp dir before dispatcher loads)
from selftest_seat_restart import SR, check  # noqa: E402


def _fake_proc(root):
    def proc(pid, ppid, cmd, env):
        d = os.path.join(root, str(pid))
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "stat"), "w") as f:
            f.write("%d (x y) S %d 0 0\n" % (pid, ppid))
        with open(os.path.join(d, "cmdline"), "wb") as f:
            f.write("\0".join(shlex.split(cmd)).encode())
        with open(os.path.join(d, "environ"), "wb") as f:
            f.write(env.encode())
    return proc


SHELL_ENV = "HOME=/home/x\0CLAUDECODE=1\0CLAUDE_CODE_SHELL=/bin/bash\0"
# the environ of an MCP server and of a Bash-tool shell, as read live on 2026-12-04 (10 servers, 4 shells, 5 windows)
MCP_ENV = SHELL_ENV + "CLAUDE_PROJECT_DIR=/home/x/rm\0CLAUDE_CODE_LAUNCHED_BY_SESSION_IDS=abc\0"
BASH_ENV = SHELL_ENV + "CLAUDE_PID=200\0CLAUDE_CODE_EXECPATH=/x/claude\0"


def t_mcp_server_never_holds_a_restart():
    """RIMMANDRAKE_FIX_RESTART_HOLD_COUNTS_MCP_SERVERS_AS_COMMANDS: the window's two RimSage stdio.ts MCP servers carry
    CLAUDE_CODE_SHELL now, and held a Conductor restart for over 3 h on 2026-12-04."""
    root = os.path.join(T.TMP, "proc-mcp")
    proc = _fake_proc(root)
    proc(200, 1, "claude", env="HOME=/home/x\0")
    proc(201, 200, "/home/x/.bun/bin/bun run /home/x/checkout/RimSage16/src/stdio.ts", env=MCP_ENV)
    proc(202, 200, "/home/x/.bun/bin/bun run /home/x/checkout/RimSage17/src/stdio.ts", env=MCP_ENV)
    got = SR.background_commands(200, root)
    check(got == [], "the window's MCP servers that carry the env mark are no background command (%s)" % got)
    check(SR.background_holds(200, root) == [], "two MCP servers alone hold no restart")
    proc(203, 200, "./publish -m x", env=BASH_ENV)
    got = SR.background_commands(200, root)
    check(got == [203], "a real Bash-tool command beside them still holds (%s)" % got)
    proc(204, 200, "python3 serve.py", env=MCP_ENV + "CLAUDE_PID=200\0")
    got = SR.background_commands(200, root)
    check(got == [203, 204], "a child with CLAUDE_PID is never dropped as an MCP server (%s)" % got)


def t_hold_line_names_command_and_why():
    root = os.path.join(T.TMP, "proc-why")
    proc = _fake_proc(root)
    proc(300, 1, "claude", env="HOME=/home/x\0")
    proc(301, 300, "./publish -m x", env=BASH_ENV)
    held = SR.background_holds(300, root)
    check(len(held) == 1 and "./publish -m x" in held[0] and "CLAUDE_CODE_SHELL" in held[0],
          "an exec'd command is named whole, with the environ that made it count (%s)" % held)
    proc(302, 300, "/usr/bin/zsh -c 'source /h/.claude/shell-snapshots/s.sh && eval sleep 600'",
         env="HOME=/home/x\0")
    held = SR.background_holds(300, root)
    reasons = [reason for line in held for reason in line.split("; ")]
    check(any("`./publish -m x`" in reason and "CLAUDE_CODE_SHELL" in reason for reason in reasons),
          "the exec'd command keeps its environ reason beside a shell (%s)" % held)
    check(any("`sleep 600`" in reason and "shell snapshot" in reason for reason in reasons),
          "a shell with only the snapshot marker is named by its body and its snapshot (%s)" % held)


def t_hold_line_is_short():
    """RIMMANDRAKE_MEASURE_WHY_CONDUCTOR_CONTEXT_GROWS_PAST_ITS_LINE: the hold line goes into the window on every
    prompt while the hold stands. On 2026-12-04 it quoted a log watcher's whole 700-character loop each time (12 prompts
    of 1,137 characters in the window 2416c2f1)."""
    root = os.path.join(T.TMP, "proc-short")
    proc = _fake_proc(root)
    proc(400, 1, "claude", env="HOME=/home/x\0")
    loop = ("f=/mnt/d/log.md; n=$(wc -c <$f); while true; do m=$(wc -c <$f); if [ $m -gt $n ]; then tail -c +$n $f | "
            "grep -E '(DISPATCHER ESCALATION|NEEDS CONDUCTOR|HUNT OPENED|SHORT OF X OF Y|LONG ON ONE CHECK)' | "
            + "grep -v x | " * 40 + "cut -c1-600; n=$m; fi; sleep 20; done")
    proc(401, 400, "/usr/bin/zsh -c " + shlex.quote("source /h/.claude/shell-snapshots/s.sh && eval " + loop),
         env="HOME=/home/x\0")
    held = SR.background_holds(400, root)
    check(len(held) == 1 and len(held[0]) <= 400, "a held line for one long command stays short (%d chars)"
          % len(held[0] if held else ""))
    check(held and "`" + loop[:160] + "…`" in held[0],
          "the displayed command is cut after its first 160 characters (%s)" % held)
    check(held and "f=/mnt/d/log.md" in held[0] and "pid 401" in held[0] and "snapshot" in held[0],
          "the cut line still names the pid, the head of the command and why it counts (%s)" % held)


def main():
    for fn in (t_mcp_server_never_holds_a_restart, t_hold_line_names_command_and_why, t_hold_line_is_short):
        fn()
    print("\n%s: %d failure(s)" % ("FAIL" if T.FAILS else "PASS", len(T.FAILS)))
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
