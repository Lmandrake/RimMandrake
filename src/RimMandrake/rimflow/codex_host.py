#!/usr/bin/env python3
"""SteveDesktop transport for the Workshop Codex worker."""
import json
import re
import shlex
import subprocess

import run_host

TOOL = "src/RimMandrake/rimflow/codex_lane.py"
SSH_READ_S = 60  # budget: class=ssh


def place(cfg, hosts, item, local_over):
    """Use SteveDesktop for offline work when Archmagi is over its load line."""
    import list_dispatch as LD

    if not local_over:
        return None, "Archmagi keeps its Codex placement"
    if item.get("needs") not in (None, "offline") or item.get("home") in (cfg.get("archmagi_only_homes") or {}):
        return None, "the item needs Archmagi"
    for host in sorted(cfg.get("hosts") or {}):
        reading = ((hosts or {}).get(host) or {}).get("codex") or {}
        if not reading.get("tools") or not reading.get("pool") or LD.switch_refuses(host, item):
            continue
        over, why, unread = LD.machine_load(cfg, reading.get("load"), reading.get("cores"))
        if not over and not unread:
            return host, "Archmagi is at its load line and %s has Codex room" % host
    return None, "no supported Codex host has measured machine room"


def valid_attempt(attempt):
    return isinstance(attempt, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", attempt) is not None


def request(host, command, attempt=None, packet=None, runner=subprocess.run):
    """One SSH request. Missing or unreadable output leaves the remote state unknown."""
    target = run_host.door(host)
    if not target:
        return None, "no host door for %s" % host
    if attempt is not None and not valid_attempt(attempt):
        raise ValueError("invalid attempt ID")
    words = ["python3", TOOL, command]
    if attempt is not None:
        words.append(attempt)
    cmd = shlex.join(words)
    cmd = run_host.in_bench(cmd) if packet is not None else "cd %s && %s" % (run_host.BENCH, cmd)
    inputs = {"input": json.dumps(packet)} if packet is not None else {"stdin": subprocess.DEVNULL}
    from list_dispatch import LAUNCH_TIMEOUT_S

    try:
        answer = runner(run_host._ssh(target, cmd), **inputs, capture_output=True, text=True,
                        timeout=LAUNCH_TIMEOUT_S if packet is not None else SSH_READ_S)
        if answer.returncode:
            return None, (answer.stderr or answer.stdout or "SSH returned no receipt").strip()
        payload = json.loads(answer.stdout.splitlines()[-1])
        if not isinstance(payload, dict):
            raise ValueError("expected a host receipt object")
        return payload, None
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as exc:
        return None, str(exc)


def start(host, packet, runner=subprocess.run):
    answer, why = request(host, "host-start", packet["attempt"], packet, runner)
    if answer is None:
        return 75, why, None
    unit = answer.get("unit")
    return (0 if unit else 75), answer.get("why", ""), unit


def read(host, attempt, runner=subprocess.run):
    return request(host, "host-read", attempt, runner=runner)[0]


def room(host, pool_more, runner=subprocess.run):
    """Use the host's actual tools and OS load before its checkout needs any new code."""
    import machine_line

    target = run_host.door(host)
    if not target:
        return None
    cmd = ("command -v codex >/dev/null && "
           "test -f ~/dev/Dispatch/providers/chatgpt/bin/door_agent.py && "
           "{ " + machine_line.REMOTE_CMD + "; }")
    try:
        answer = runner(run_host._ssh(target, cmd), stdin=subprocess.DEVNULL, capture_output=True,
                        text=True, timeout=SSH_READ_S)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"could_not_look": str(exc)}
    if answer.returncode:
        return {"could_not_look": (answer.stderr or "the Codex host tools could not be read").strip()}
    measured = machine_line.parse(answer.stdout)
    if "could_not_look" in measured:
        return measured
    return {"tools": True, "pool": isinstance(pool_more, int) and pool_more > 0,
            "load": max(measured["load1"], measured["load5"]), "cores": measured["cores"]}
