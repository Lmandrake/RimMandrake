#!/usr/bin/env python3
"""Set up the SteveDesktop trial in one checkout using a local Git filter."""
import copy
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

from bash_gate import CHECKS

SCRIPT = Path(__file__).resolve()
ROOT = SCRIPT.parents[2]
SETTINGS = ".claude/settings.json"
FILTER = "rimmandrake-bash-trial"
ATTRIBUTE = f"/{SETTINGS} filter={FILTER}\n".encode()
PREFIX = 'python3 "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/'
GATE_COMMAND = 'exec python3 "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/bash_gate.py"'
LEGACY_FIELDS = {"type", "command", "timeout", "statusMessage"}


def replace_bash(project):
    """Replace the known Bash matches while keeping every other project setting."""
    active = copy.deepcopy(project)
    kept, selected = [], []
    for group in active["hooks"]["PreToolUse"]:
        matcher = group.get("matcher", "")
        if matcher in ("", "*"):
            # A hook on every tool is not a Bash pre-check: it stays registered and runs beside the gate.
            kept.append(group)
            continue
        if not re.fullmatch(r"\w+(?:\|\w+)*", matcher):
            raise ValueError(f"review the new PreToolUse matcher {matcher!r} before using the trial")
        tools = matcher.split("|")
        if "Bash" not in tools:
            kept.append(group)
            continue
        if set(group) != {"matcher", "hooks"}:
            raise ValueError(f"review the new Bash hook options for {matcher!r} before using the trial")
        selected.extend(group["hooks"])
        if len(tools) > 1:
            kept.append(dict(group, matcher="|".join(tool for tool in tools if tool != "Bash")))

    expected = [PREFIX + name + '.py"' + (" 2>/dev/null || true" if hide else "")
                for name, hide in CHECKS]
    if [hook.get("command") for hook in selected] != expected or any(
        hook.get("type") != "command" or set(hook) - LEGACY_FIELDS for hook in selected
    ):
        raise ValueError("Bash hook wiring has changed. Use the standard launcher until the trial is updated.")
    if active.get("disableAllHooks"):
        raise ValueError("project settings disable all hooks")

    # The gate runs checks serially. Retain the sum of the existing hook
    # budgets, including Claude Code's default for a check with no timeout.
    timeout = sum(hook.get("timeout", 600) for hook in selected)
    kept.append({"matcher": "Bash", "hooks": [{"type": "command", "command": GATE_COMMAND,
                                             "timeout": timeout, "statusMessage": "Checking the Bash command"}]})
    active["hooks"]["PreToolUse"] = kept
    return active


def git(checkout, *args, check=True):
    return subprocess.run(["git", *args], cwd=checkout, capture_output=True, check=check).stdout


def indexed_settings(checkout):
    return git(checkout, "show", ":" + SETTINGS)


def trial_bytes(source):
    return (json.dumps(replace_bash(json.loads(source)), indent=2) + "\n").encode()


def projection(source):
    try:
        return trial_bytes(source)
    except (KeyError, TypeError, ValueError):
        # On a new registration, use the whole upstream configuration until
        # the gate accounts for the change.
        return source


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        pending = Path(output.name)
        try:
            output.write(data)
            output.close()
            pending.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o644)
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def attribute_file(checkout):
    name = git(checkout, "rev-parse", "--path-format=absolute", "--git-path", "info/attributes")
    return Path(os.fsdecode(name.rstrip(b"\n")))


def enable(checkout, host):
    if host.split(".")[0].casefold() != "stevedesktop":
        raise ValueError("the Bash hook trial is only enabled on SteveDesktop")

    source = indexed_settings(checkout)
    active = trial_bytes(source)
    path = checkout / SETTINGS
    attrs = attribute_file(checkout)
    previous = attrs.read_bytes() if attrs.exists() else b""
    if ATTRIBUTE in previous.splitlines(keepends=True):
        if path.read_bytes() != active:
            raise ValueError("trial settings changed. Inspect the checkout before enabling.")
        return
    current_filter = git(checkout, "check-attr", "-z", "filter", "--", SETTINGS).split(b"\0")[2]
    if (source != git(checkout, "show", "HEAD:" + SETTINGS)
            or path.read_bytes() != source or current_filter != b"unspecified"):
        raise ValueError("project settings have local edits or a filter. Use a clean checkout.")

    section = f"filter.{FILTER}"
    if git(checkout, "config", "--local", "--get-regexp", f"^{re.escape(section)}\\.", check=False):
        raise ValueError("a local Git filter already owns the trial's name")
    attrs.parent.mkdir(parents=True, exist_ok=True)
    try:
        for key, command in (("clean", "_clean"), ("smudge", "_smudge")):
            git(checkout, "config", "--local", f"{section}.{key}",
                shlex.join([sys.executable, str(SCRIPT), command]))
        git(checkout, "config", "--local", f"{section}.required", "true")
        atomic_write(attrs, ATTRIBUTE + previous)
        atomic_write(path, active)
        # The clean filter leaves the staged blob alone. Refresh its stat for
        # the different size of the on-disk trial configuration.
        git(checkout, "add", "--", SETTINGS)
    except (OSError, subprocess.CalledProcessError):
        if path.read_bytes() == active:
            atomic_write(path, source)
        if attrs.is_file() and attrs.read_bytes() == ATTRIBUTE + previous:
            atomic_write(attrs, previous)
        git(checkout, "config", "--local", "--remove-section", section, check=False)
        raise


def disable(checkout):
    attrs = attribute_file(checkout)
    previous = attrs.read_bytes() if attrs.exists() else b""
    if ATTRIBUTE not in previous.splitlines(keepends=True):
        return
    path = checkout / SETTINGS
    source = indexed_settings(checkout)
    if path.read_bytes() not in (source, projection(source)):
        raise ValueError("trial settings have edits. Save them before disabling the trial.")
    atomic_write(path, source)
    atomic_write(attrs, previous.replace(ATTRIBUTE, b"", 1))
    git(checkout, "config", "--local", "--remove-section", f"filter.{FILTER}")
    git(checkout, "add", "--", SETTINGS)


def clean(checkout, content):
    source = indexed_settings(checkout)
    if content not in (source, projection(source)):
        raise ValueError("disable the Bash hook trial before editing the project settings")
    return source


def main():
    args = sys.argv[1:]
    try:
        if args == ["_clean"]:
            sys.stdout.buffer.write(clean(Path.cwd(), sys.stdin.buffer.read()))
        elif args == ["_smudge"]:
            sys.stdout.buffer.write(projection(sys.stdin.buffer.read()))
        elif args == ["enable"]:
            enable(ROOT, socket.gethostname())
            print(f"Bash hook trial enabled in {ROOT}")
        elif args == ["disable"]:
            disable(ROOT)
            print(f"Standard Bash hooks restored in {ROOT}")
        else:
            print(f"Usage: {SCRIPT.name} enable|disable", file=sys.stderr)
            return 2
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        if isinstance(exc, subprocess.CalledProcessError):
            exc = os.fsdecode(exc.stderr).strip() or exc
        print(f"Bash hook trial: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
