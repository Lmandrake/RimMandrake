#!/usr/bin/env python3
"""PreToolUse/Agent hook: the Conductor window starts no in-window subagent; its helper is a detached run.

DANGER GUARDED. A subagent started from the Conductor window holds that window: the window's restart (handoff, soft
line, account switch) waits on every subagent alive, so the window cannot restart or end while one runs. A detached
run (`detached_helper.py launch`) lives in its own systemd unit and survives the restart.
EVIDENCE. On 2026-12-05 the Conductor window started eight subagents although the rule text said to use detached
workers; text alone did not hold. Lesson 20261112T084018Z-BENCH-refused-spawn-holds-slot and the draining text in
block_agent_over_slots.py record the same hold. The user confirmed the rule on 2026-12-09.

WHO. Only the Conductor window: AGENT_SEAT is BENCH and RM_ROLE_UNIT is empty (the same test as
first_line_before_tools.py). A detached worker, a builder, a Test Pilot and every other seat carry another seat or an
RM_ROLE_UNIT and pass: they may start subagents where their own file allows.

EXCEPTION: the user's explicit order in the sitting. No sound reading of a typed message exists: matching the word
"subagent" in his newest message would pass "no subagents" as well as "use a subagent". So the exception is one
environment variable, RM_ALLOW_CONDUCTOR_SUBAGENT=1, that the user sets for the window (or for one call) on his order.

FAILS OPEN on its own error: a broken hook must not stop a worker. It refuses by a JSON decision on stdout (the
registration ends in `|| true`, which mutes an exit 2).

    python3 .claude/hooks/selftest_block_conductor_agent.py
"""
import json
import os
import sys

SEAT = "BENCH"
EXCEPTION_ENV = "RM_ALLOW_CONDUCTOR_SUBAGENT"

REASON = (
    "Blocked: the Conductor window starts no subagent (the Agent tool). A subagent holds this window from its "
    "restart; a detached run survives it.\n\n"
    "Start the helper as a detached run instead:\n"
    "    python3 src/RimMandrake/rimflow/detached_helper.py launch --direct \"<job>\" --brief-file <F> "
    "--model <m> --budget-usd <n>\n"
    "(add `--agent rm-<type>` when a definition in .claude/agents/ fits; known work goes on the direct line).\n\n"
    "Only the user's explicit order in the sitting lifts this: he sets " + EXCEPTION_ENV + "=1 for the window.\n"
    "Rule: infrastructure/agents/Agent_Policy.md §Helpers in this repo."
)


def is_conductor_window(env):
    return (env.get("AGENT_SEAT") or "").strip().upper() == SEAT and not (env.get("RM_ROLE_UNIT") or "").strip()


def decide(env):
    """None to allow, or the refusal text."""
    if (env.get(EXCEPTION_ENV) or "").strip() == "1":
        return None
    return REASON if is_conductor_window(env) else None


def main():
    try:
        json.load(sys.stdin)            # an unreadable payload fails open (nothing to judge)
        reason = decide(os.environ)
    except Exception:  # noqa: BLE001
        return 0
    if reason:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
