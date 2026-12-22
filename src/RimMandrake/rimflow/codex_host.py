#!/usr/bin/env python3
"""SteveDesktop transport for the Workshop Codex worker."""
import json
import re
import shlex
import subprocess

import run_host

TOOL = "src/RimMandrake/rimflow/codex_lane.py"
SSH_READ_S = 60  # budget: class=ssh


ARCH = "Archmagi"
# One Codex job placed this tick counts as this much load on its machine until the machine's own reading shows it (the
# load average lags a new job by minutes). DANGER it guards: a burst after a Codex reset placed 21 jobs on Archmagi in
# one tick (11:30 AM PST 2026-12-13) because nothing counted the jobs already placed. EVIDENCE: 23 placements on
# SteveDesktop on 2026-12-12 read about 0.83 load per running Codex job; 1.0 rounds up, which only spreads jobs more.
JOB_LOAD = 1.0


def room_of(cfg, load, cores, placed=0):
    """-> the load units left under the machine's line (machine_load_per_core x cores, list_dispatch.machine_load's line)
    after `placed` jobs of this tick, or None when the line, the load or the cores cannot be read. Pure."""
    per = cfg.get("machine_load_per_core")
    if not per or load is None or not cores:
        return None
    return float(per) * int(cores) - float(load) - JOB_LOAD * int(placed or 0)


def place(cfg, hosts, item, local, placed=None):
    """-> (host, why): a remote host takes this Codex whole job when it has more room under its line than Archmagi,
    counting the jobs this tick placed on each (`placed`: {machine: count}); None keeps the job on Archmagi (or, when
    Archmagi is over its line, the lane makes it wait). `local`: Archmagi's {"load", "cores"}. Pure but for the switch
    file. Boundary design/specs/2026-12-01-work-router/boundary.md, a_codex_burst_goes_to_the_machine_with_more_room."""
    import list_dispatch as LD

    placed, local = placed or {}, local or {}
    if item.get("needs") not in (None, "offline") or item.get("home") in (cfg.get("archmagi_only_homes") or {}):
        return None, "the item needs Archmagi"
    local_over, _, local_unread = LD.machine_load(cfg, local.get("load"), local.get("cores"))
    arch_room = None if local_over else room_of(cfg, local.get("load"), local.get("cores"), placed.get(ARCH))
    if not local_over and arch_room is None:
        return None, "Archmagi keeps its Codex placement (%s)" % (local_unread or "its room cannot be compared")
    best, best_room, whys = None, None, []
    for host in sorted(cfg.get("hosts") or {}):
        reading = ((hosts or {}).get(host) or {}).get("codex") or {}
        if not reading.get("tools") or not reading.get("pool"):
            whys.append("%s: no Codex tools or pool reading" % run_host.show(host))
            continue
        refused = LD.switch_refuses(host, item)
        if refused:
            whys.append("%s: %s" % (run_host.show(host), refused))
            continue
        over, why, unread = LD.machine_load(cfg, reading.get("load"), reading.get("cores"))
        room = None if (over or unread) else room_of(cfg, reading.get("load"), reading.get("cores"), placed.get(host))
        if room is None or room <= 0:
            whys.append("%s: %s" % (run_host.show(host), why or unread or "no room left under its line after %d placed this tick"
                                    % int(placed.get(host) or 0)))
            continue
        if best_room is None or room > best_room:
            best, best_room = host, room
    if best is not None and (local_over or best_room > arch_room):
        return best, "%s has more Codex room (%.1f under its line, %d placed this tick) than Archmagi (%s)" % (
            run_host.show(best), best_room, int(placed.get(best) or 0),
            "over its line" if local_over else "%.1f under its line" % arch_room)
    if local_over:
        return None, "no supported Codex host has measured machine room: " + ("; ".join(whys) or "no host")
    return None, "Archmagi has the most Codex room (%.1f under its line, %d placed this tick)" % (
        arch_room, int(placed.get(ARCH) or 0))


def valid_attempt(attempt):
    return isinstance(attempt, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", attempt) is not None


def request(host, command, attempt=None, packet=None, runner=subprocess.run):
    """One SSH request. Missing or unreadable output leaves the remote state unknown."""
    target = run_host.door(host)
    if not target:
        return None, "no host door for %s" % run_host.show(host)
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


def room(host, pool_more, runner=subprocess.run, load=None, cores=None):
    """Use the host's actual tools and OS load before its checkout needs any new code. When `load` and `cores` were
    already measured in the same tick (`list_dispatch.host_facts`), skip the duplicate remote load probe."""
    import machine_line

    target = run_host.door(host)
    if not target:
        return None
    have_load = (isinstance(load, (int, float)) and not isinstance(load, bool)
                 and type(cores) is int and cores > 0)
    cmd = ("command -v codex >/dev/null && "
           "test -f ~/dev/Dispatch/providers/chatgpt/bin/door_agent.py"
           + ("" if have_load else " && { " + machine_line.REMOTE_CMD + "; }"))
    try:
        answer = runner(run_host._ssh(target, cmd), stdin=subprocess.DEVNULL, capture_output=True,
                        text=True, timeout=SSH_READ_S)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"could_not_look": str(exc)}
    if answer.returncode:
        return {"could_not_look": (answer.stderr or "the Codex host tools could not be read").strip()}
    pool_ok = type(pool_more) is int and pool_more > 0
    if have_load:
        return {"tools": True, "pool": pool_ok, "load": load, "cores": cores}
    measured = machine_line.parse(answer.stdout)
    if "could_not_look" in measured:
        return measured
    return {"tools": True, "pool": pool_ok,
            "load": max(measured["load1"], measured["load5"]), "cores": measured["cores"]}
