#!/usr/bin/env python3
"""Selftest for block_conductor_agent.py: four readings, each through the registered form (stdin payload, env set per case).

    python3 .claude/hooks/selftest_block_conductor_agent.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "block_conductor_agent.py")
PAYLOAD = {"tool_name": "Agent", "tool_input": {"subagent_type": "rm-fixer", "model": "sonnet", "prompt": "go"}}


def run(env_add, stdin=None):
    env = {k: v for k, v in os.environ.items()
           if k not in ("AGENT_SEAT", "RM_ROLE_UNIT", "RM_ALLOW_CONDUCTOR_SUBAGENT")}
    env.update(env_add)
    p = subprocess.run([sys.executable, HOOK], input=json.dumps(PAYLOAD) if stdin is None else stdin,
                       capture_output=True, text=True, env=env, timeout=30)
    out = p.stdout.strip()
    return p.returncode, (json.loads(out) if out else None)


def denied(res):
    rc, out = res
    h = out.get("hookSpecificOutput") if isinstance(out, dict) else None
    return (rc == 0 and isinstance(h, dict) and h.get("hookEventName") == "PreToolUse"
            and h.get("permissionDecision") == "deny")


fails = []
res = run({"AGENT_SEAT": "BENCH"})
if not denied(res):
    fails.append("Conductor window (BENCH, no RM_ROLE_UNIT) was not refused: %r" % (res,))
elif "detached_helper.py launch --direct" not in res[1]["hookSpecificOutput"]["permissionDecisionReason"]:
    fails.append("the refusal does not print the detached launch command")
r = run({"AGENT_SEAT": "BENCH", "RM_ALLOW_CONDUCTOR_SUBAGENT": "0"})
if not denied(r):
    fails.append("RM_ALLOW_CONDUCTOR_SUBAGENT=0 was not refused: %r" % (r,))
for name, add in (("another seat", {"AGENT_SEAT": "FOUNDRY"}),
                  ("a detached worker", {"AGENT_SEAT": "BENCH", "RM_ROLE_UNIT": "rm-detached-bench-x-1"}),
                  ("the user's order (env)", {"AGENT_SEAT": "BENCH", "RM_ALLOW_CONDUCTOR_SUBAGENT": "1"}),
                  ("no seat at all", {})):
    r = run(add)
    if r != (0, None):
        fails.append("%s was not passed: %r" % (name, r))
r = run({"AGENT_SEAT": "BENCH"}, stdin="{not json")
if r != (0, None):
    fails.append("a broken payload did not fail open: %r" % (r,))
print("FAIL\n" + "\n".join(fails) if fails else "PASS selftest_block_conductor_agent (refused / other seat / detached / user order / fail-open)")
sys.exit(1 if fails else 0)
