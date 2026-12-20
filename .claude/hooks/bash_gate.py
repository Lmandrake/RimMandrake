#!/usr/bin/env python3
"""Run the existing RimMandrake Bash PreToolUse checks in one Python process."""
import importlib.util
import io
import json
import os
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Order and stderr treatment come from .claude/settings.json. The activator
# verifies this list against the tracked config before it replaces the hooks.
CHECKS = (
    ("block_blind_scan", True),
    ("block_blanket_git_stage", True),
    ("block_shared_tree_merge", True),
    ("block_dll_source_mismatch", True),
    ("block_ledger_lint", True),
    ("queue_lint", False),
    ("block_canon_contradiction", False),
    ("block_unledgered_texture", True),
    ("block_orphan_item_prose", True),
    ("warn_skill_unwired", False),
    ("block_forged_validation", True),
    ("block_worktrees", False),
    ("block_tmpfs_clone", False),
    ("block_unbounded_robocopy", False),
    ("block_trap_commands", False),
    ("block_hand_edited_sheet", False),
)
WARNING_EXITS = {"queue_lint", "warn_skill_unwired"}


def run_check(name, raw, hide_stderr):
    """Capture one legacy hook's output before adapting its transport."""
    stdin, argv, paths = sys.stdin, sys.argv, sys.path[:]
    cwd, env = os.getcwd(), dict(os.environ)
    stdout, stderr = io.StringIO(), io.StringIO()
    script = HERE / (name + ".py")
    try:
        sys.stdin, sys.argv = io.StringIO(raw), [str(script)]
        with redirect_stdout(stdout), redirect_stderr(stderr):
            spec = importlib.util.spec_from_file_location(name, script)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if name == "block_worktrees":
                status = module.main([])
            else:
                status = module.main()
    finally:
        sys.stdin, sys.argv = stdin, argv
        sys.path[:] = paths
        if os.environ != env:
            os.environ.clear()
            os.environ.update(env)
        if os.getcwd() != cwd:
            os.chdir(cwd)
    return status or 0, stdout.getvalue(), "" if hide_stderr else stderr.getvalue()


def decision(name, status, stdout, stderr):
    """Return one denial or notice, preserving the check's text."""
    if status == 2 and stderr and not stdout:
        return stderr.removesuffix("\n"), ""
    if status != 0 and not (status == 1 and name in WARNING_EXITS and stderr):
        raise ValueError("unexpected hook exit")
    if stdout:
        info = json.loads(stdout)["hookSpecificOutput"]
        if info["hookEventName"] != "PreToolUse" or info["permissionDecision"] != "deny":
            raise ValueError("unexpected hook output")
        reason = info["permissionDecisionReason"]
        if not isinstance(reason, str) or not reason:
            raise ValueError("missing refusal reason")
        return reason.removesuffix("\n"), stderr.removesuffix("\n")
    return "", stderr.removesuffix("\n")


def main():
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("expected an object")
    except ValueError:
        print("Bash gate could not read its hook input.", file=sys.stderr)
        return 2
    if payload.get("tool_name") != "Bash":
        return 0

    reasons, notices, ordered = [], [], []
    crashed = False
    for name, hide_stderr in CHECKS:
        try:
            reason, notice = decision(name, *run_check(name, raw, hide_stderr))
        except (Exception, SystemExit):
            crashed = True
            ordered.append(f"Bash hook crashed: {name}.py")
            continue
        if reason:
            reasons.append(reason)
            ordered.append(reason)
        if notice:
            notices.append(notice)
            ordered.append(notice)

    if crashed:
        print("\n".join(ordered), file=sys.stderr)
        return 2
    result = {}
    if reasons:
        result["hookSpecificOutput"] = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": "\n".join(reasons),
        }
    if notices:
        result["systemMessage"] = "\n".join(notices)
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
