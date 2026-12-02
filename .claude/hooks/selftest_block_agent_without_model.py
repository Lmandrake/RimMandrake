#!/usr/bin/env python3
"""Selftest for block_agent_without_model.py. Run it after any edit to that file.

The cases that matter are the FALSE BLOCKS — `fork` and named agent types. A
guard that refuses a legitimate spawn costs more than the habit it prevents.
"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.environ.get("HOOK") or os.path.join(HERE, "block_agent_without_model.py")
spec = importlib.util.spec_from_file_location("hook", HOOK)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)

CASES = [
    # (name, tool_input, expect_block)
    ("bare general-purpose", {"subagent_type": "general-purpose"}, True),
    ("no subagent_type at all", {"prompt": "go"}, True),
    ("Explore, no model", {"subagent_type": "Explore"}, True),
    ("Plan, no model", {"subagent_type": "Plan"}, True),
    ("claude, no model", {"subagent_type": "claude"}, True),
    ("empty-string model", {"subagent_type": "general-purpose", "model": ""}, True),
    ("whitespace model", {"subagent_type": "general-purpose", "model": "  "}, True),
    ("sonnet given, general-purpose", {"subagent_type": "general-purpose", "model": "sonnet"}, False),
    ("sonnet given", {"subagent_type": "Explore", "model": "sonnet"}, False),
    ("opus given", {"model": "opus"}, False),
    # false-block guards
    ("fork ignores model", {"subagent_type": "fork"}, False),
    ("named plugin agent", {"subagent_type": "feature-dev:code-reviewer"}, False),
    ("named agent, mixed case", {"subagent_type": "Code-Simplifier"}, False),
    ("case-insensitive gate", {"subagent_type": "GENERAL-PURPOSE"}, True),
]

fails = []
for name, ti, expect in CASES:
    got = hook.needs_model(ti)
    if got != expect:
        fails.append("%s: expected block=%s, got %s" % (name, expect, got))

BAN_CASES = [
    ("alias", {"model": "haiku"}, True),
    ("mixed case with spaces", {"model": " Haiku "}, True),
    ("full id", {"model": "us.anthropic.claude-haiku-5-5"}, True),
    ("on a named agent", {"subagent_type": "rm-fixer", "model": "haiku"}, True),
    ("on fork", {"subagent_type": "fork", "model": "haiku"}, True),
    ("sonnet", {"model": "sonnet"}, False),
    ("opus", {"model": "opus"}, False),
    ("no model", {"subagent_type": "general-purpose"}, False),
    ("named agent, no pin here", {"subagent_type": "feature-dev:code-reviewer"}, False),
]
for name, ti, expect in BAN_CASES:
    if hook.banned(ti) != expect:
        fails.append("ban %s: expected %s" % (name, expect))

old_project_dir = os.environ.get("CLAUDE_PROJECT_DIR")
try:
    with tempfile.TemporaryDirectory() as root:
        agents = os.path.join(root, ".claude", "agents")
        os.makedirs(agents)
        with open(os.path.join(agents, "pinned.md"), "w") as out:
            out.write("---\nname: pinned\nmodel: haiku\n---\n")
        with open(os.path.join(agents, "fine.md"), "w") as out:
            out.write("---\nname: fine\nmodel: sonnet\n---\nmodel: haiku in the body\n")
        os.environ["CLAUDE_PROJECT_DIR"] = root
        if not hook.banned({"subagent_type": "pinned"}):
            fails.append("definition pin not refused")
        if hook.banned({"subagent_type": "pinned", "model": "sonnet"}):
            fails.append("explicit sonnet over a pin refused")
        if hook.banned({"subagent_type": "fine"}):
            fails.append("body text read as a pin")
finally:
    if old_project_dir is None:
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
    else:
        os.environ["CLAUDE_PROJECT_DIR"] = old_project_dir


def run_hook(raw):
    return subprocess.run([sys.executable, HOOK], input=raw, capture_output=True, text=True)


# The whole contract over stdin: ban deny, missing-model deny, valid allow, garbage fail-open.
run = run_hook(json.dumps({"tool_input": {"model": "haiku"}}))
try:
    out = json.loads(run.stdout)["hookSpecificOutput"]
    if run.returncode != 0 or out["permissionDecision"] != "deny" or "banned" not in out["permissionDecisionReason"]:
        fails.append("stdin ban: wrong deny")
except Exception:
    fails.append("stdin ban: no deny")

run = run_hook(json.dumps({"tool_input": {"subagent_type": "general-purpose"}}))
try:
    out = json.loads(run.stdout)["hookSpecificOutput"]
    if run.returncode != 0 or out["permissionDecision"] != "deny" or "no `model`" not in out["permissionDecisionReason"]:
        fails.append("stdin needs_model: wrong deny")
except Exception:
    fails.append("stdin needs_model: no deny")

run = run_hook(json.dumps({"tool_input": {"subagent_type": "Explore", "model": "sonnet"}}))
if run.returncode != 0 or run.stdout.strip() != "":
    fails.append("stdin allowed spawn: rc=%d out=%r" % (run.returncode, run.stdout[:120]))

run = run_hook("{not json")
if run.returncode != 0 or run.stdout.strip() != "":
    fails.append("stdin garbage fail-open: rc=%d out=%r" % (run.returncode, run.stdout[:120]))

total = len(CASES) + len(BAN_CASES) + 7
print("%d/%d" % (total - len(fails), total))
for f in fails:
    print("  FAIL " + f)
sys.exit(1 if fails else 0)
