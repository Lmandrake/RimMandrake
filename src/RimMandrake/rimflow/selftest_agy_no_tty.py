#!/usr/bin/env python3
"""Selftest for agy_no_tty.py, the check before each command of an unattended Gemini run, and for order7_guard's root
call. No agy and no Windows call is made.

Planted breaks it must catch: a command of an unattended run left on the terminal, a rewrite in a run a person
answers (the hook's default decision is allow), a rewrite that loses a command's heredoc or trailing comment or its
exit code, an unreadable input that blocks the command, the hook not registered for run_command, and the root call of
order7_guard inheriting a terminal.

Each test is named for its promise in design/specs/2026-12-27-conhost-reap/boundary.md.
"""
import json
import os
import pty
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "Utils"))
import agy_no_tty as H  # noqa: E402
import order7_guard as G  # noqa: E402

FAILS = []
UNATTENDED = [["python3", "hook"], ["/home/x/.local/bin/agy", "--print=do it", "--dangerously-skip-permissions"]]
ATTENDED = [["python3", "hook"], ["/home/x/.local/bin/agy"], ["-bash"]]


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def call(cmd, name="run_command"):
    return json.dumps({"toolCall": {"name": name, "args": {"CommandLine": cmd}}, "hookEventName": "PreToolUse"})


def rewritten(cmd):
    out = H.answer(call(cmd), UNATTENDED, wsl=True)
    return out and out["overwrite"]["CommandLine"]


def on_a_terminal(command):
    """Run `command` with bash on a fresh pty, as agy does. -> (exit code, output)."""
    pid, fd = pty.fork()
    if pid == 0:
        os.execv("/bin/bash", ["bash", "-c", command])
    out = b""
    while True:
        try:
            chunk = os.read(fd, 4096)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    _, status = os.waitpid(pid, 0)
    os.close(fd)
    return os.waitstatus_to_exitcode(status), out.decode(errors="replace").replace("\r", "")


def t_an_unattended_gemini_command_gets_no_terminal_on_stdin():
    probe = "test -t 0 && echo TTY || echo NOTTY"
    ok("TTY" == on_a_terminal(probe)[1].strip(), "an-unattended-gemini-command-gets-no-terminal-on-stdin: red without")
    ok("NOTTY" == on_a_terminal(rewritten(probe))[1].strip(),
       "an-unattended-gemini-command-gets-no-terminal-on-stdin: the rewritten command")


def t_the_rewrite_keeps_the_command():
    for label, cmd in (("a heredoc", "cat <<'EOF'\nhello\nEOF"), ("a trailing comment", "echo hello  # note"),
                       ("a background job", "echo hello & wait"), ("two lines", "x=hel\necho ${x}lo"),
                       ("a redirected line", "printf 'olleh' | rev")):
        rc, out = on_a_terminal(rewritten(cmd))
        ok(rc == 0 and out.strip() == "hello", "the-rewrite-keeps-the-command: " + label)
    comment = "# note"
    ok(on_a_terminal(rewritten(comment) or comment) == (0, ""),
       "the-rewrite-keeps-the-command: a comment with no command")
    ok(on_a_terminal(rewritten("false"))[0] == 1, "the-rewrite-keeps-the-command: the exit code")
    ok(on_a_terminal(rewritten("exit 7"))[0] == 7, "the-rewrite-keeps-the-command: exit")


def t_a_run_a_person_answers_is_left_alone():
    ok(H.answer(call("ls"), ATTENDED, wsl=True) is None, "a-run-a-person-answers-is-left-alone")
    ok(H.answer(call("ls"), UNATTENDED, wsl=False) is None, "a-run-a-person-answers-is-left-alone: not under WSL")
    ok(H.answer(call("ls", "view_file"), UNATTENDED, wsl=True) is None,
       "a-run-a-person-answers-is-left-alone: another tool")


def t_an_unreadable_input_changes_nothing():
    for bad in ("", "not json", "[]", json.dumps({"toolCall": {"name": "run_command", "args": {}}})):
        ok(H.answer(bad, UNATTENDED, wsl=True) is None, "an-unreadable-input-changes-nothing: %r" % bad[:30])
    r = subprocess.run([sys.executable, str(HERE / "agy_no_tty.py")], input="not json", capture_output=True, text=True,
                       timeout=60)
    ok(r.returncode == 0 and r.stdout.strip() == "", "an-unreadable-input-changes-nothing: the program exits 0, silent")


def t_the_check_is_registered_for_gemini_commands():
    conf = json.loads((HERE.parents[2] / ".agents" / "hooks.json").read_text())
    groups = [g for h in conf.values() for g in h.get("PreToolUse", []) if g.get("matcher") == "run_command"]
    ok(any("agy_no_tty.py" in x["command"] for g in groups for x in g["hooks"]) and "stop_hold" in conf,
       "the-check-is-registered-for-gemini-commands: run_command, and the stop hold stays")


def t_the_root_call_of_order7_guard_gets_no_terminal():
    seen = {}

    def fake(argv, **kw):
        seen.update(kw, argv=argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    with patch.object(G.subprocess, "run", fake):
        G.as_root("true")
    ok(seen.get("stdin") is subprocess.DEVNULL and seen["argv"][0] == "wsl.exe",
       "the-root-call-of-order7-guard-gets-no-terminal")



def main():
    t_an_unattended_gemini_command_gets_no_terminal_on_stdin()
    t_the_rewrite_keeps_the_command()
    t_a_run_a_person_answers_is_left_alone()
    t_an_unreadable_input_changes_nothing()
    t_the_check_is_registered_for_gemini_commands()
    t_the_root_call_of_order7_guard_gets_no_terminal()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
