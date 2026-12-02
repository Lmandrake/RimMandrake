#!/usr/bin/env python3
"""Whole-item job admission, runner packets and measured runs on the two WSL hosts."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import subprocess
import sys
import time

import codex_lane as CL
import list_dispatch as LD
import probe_result as PR
import run_host

ARCH, STEVE = "Archmagi", "SteveDesktop"
ROOTS = {ARCH: "~/rm/dispatch", STEVE: run_host.BENCH}
TOOL = "src/RimMandrake/rimflow/whole_jobs.py"
LEGACY = Path("/mnt/d/ClaudeWork/rimmandrake/scratch/codex_jobs")
UNIT = re.compile(r"rm-(codex|gemini)-job-([A-Za-z0-9_.-]+)")


def local_host():
    host = run_host.NAMES.get(socket.gethostname().lower())
    if not host:
        raise ValueError("whole jobs use Archmagi or SteveDesktop")
    return host


def job_root():
    return Path.home() / "rm/runs/conductor_jobs"


def request(host, command, packet=None):
    target = run_host.STOP_HOSTS[host.lower()]
    cmd = "cd " + ROOTS[host] + " && " + shlex.join(["python3", TOOL, command])
    options = {"input": json.dumps(packet)} if packet is not None else {"stdin": subprocess.DEVNULL}
    from codex_host import SSH_READ_S

    # A stalled SSH coordinator keeps the caller. The Workshop transport uses
    # its existing launch guard for sends and read guard for facts.
    timeout = LD.LAUNCH_TIMEOUT_S if command == "send" else SSH_READ_S
    answer = subprocess.run(run_host._ssh(target, cmd), **options, capture_output=True, text=True, timeout=timeout)
    if answer.returncode:
        raise ValueError(answer.stderr.strip() or answer.stdout.strip() or f"{host} returned {answer.returncode}")
    result = json.loads(answer.stdout.splitlines()[-1]) if answer.stdout.strip() else None
    if not isinstance(result, dict):
        raise ValueError(f"{host} returned no {command} receipt")
    return result


def send(item, provider, brief="", host=None, sandbox=None, model=None):
    if local_host() == ARCH:
        return CL.send(item, brief, sandbox, provider=provider, model=model, routed=True, host=host)
    return request(ARCH, "send", dict(item=item, provider=provider, brief=brief, host=host,
                                      sandbox=sandbox, model=model))


def local_room(provider):
    import machine_line

    if provider == "gemini":
        from work_router import gemini_account

        if not gemini_account().value:
            return {"why": "Gemini CLI or sign-in marker is missing"}
    elif not (shutil.which("codex") and (Path.home() / "dev/Dispatch/providers/chatgpt/bin/door_agent.py").is_file()):
        return {"why": "Codex CLI or Dispatch door is missing"}
    else:
        # A wedged local login read must leave the other host available.
        login = subprocess.run(["codex", "login", "status"], stdin=subprocess.DEVNULL, capture_output=True,
                               timeout=CL.SYSTEMCTL_TIMEOUT_S)
        if login.returncode:
            return {"why": "Codex has no readable login"}
    reading = machine_line.read_local()
    if reading.get("could_not_look"):
        return {"why": reading["could_not_look"]}
    return dict(load=max(reading["load1"], reading["load5"]), cores=reading["cores"], why=LD._pool())


def read_room(host, provider):
    if host == local_host():
        return local_room(provider)
    return request(host, "room", {"provider": provider})


def room_refusal(cfg, reading):
    if reading.get("why"):
        return reading["why"]
    load, cores = reading.get("load"), reading.get("cores")
    if type(load) not in (int, float) or not math.isfinite(load) or load < 0 or type(cores) is not int or cores <= 0:
        return "COULD NOT LOOK: load or core count is unreadable"
    _, why, unread = LD.machine_load(cfg, load, cores)
    return why or unread


def place(cfg, item, provider, preferred=None, room=read_room):
    candidates, reasons = [], []
    for host in (preferred,) if preferred else (ARCH, STEVE):
        why = ("the ticket's home needs Archmagi" if host == STEVE and
               item.get("home") in (cfg.get("archmagi_only_homes") or {}) else None)
        if host == STEVE:
            why = why or LD.switch_refuses(host, item)
        if not why:
            try:
                reading = room(host, provider)
                why = room_refusal(cfg, reading)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                why = f"COULD NOT LOOK: {exc}"
        if why:
            reasons.append(f"{host}: {why}")
        else:
            candidates.append((reading["load"] / reading["cores"], host, reading))
    if not candidates:
        return None, "; ".join(reasons)
    _, host, reading = min(candidates)
    return host, f"{host} has room (load {reading['load']:.1f} on {reading['cores']} cores)"


def refusal(facts, iid, provider, now):
    import start_check as SC

    item = (facts.get("items") or {}).get(iid)
    if not item:
        return "no open ledger item"
    park = SC.check_facts(item, now, starter=provider)
    needs = item.get("needs") or "offline"
    run = (facts.get("runs") or {}).get(iid) or {}
    return (item.get("held") or item.get("off_unreadable") or item.get("off") or
            (park.why if park else None) or
            (f"the whole-job route takes offline work only (this item needs {needs})" if needs != "offline" else None) or
            ("the ticket has a live lease" if item.get("claimed") else None) or
            ("the item is in a live run or the run records could not be read"
             if facts.get("runs") is None or run.get("live") or run.get("bundle") else None))


def unit_of(packet):
    return f"rm-{packet['provider']}-job-{packet['attempt'].rsplit('-', 1)[-1]}"


def admitted_alive(unit):
    """Keep an ambiguous admission until control reconciles or records the end."""
    import control

    try:
        row = control.run_state(unit)
    except (OSError, control.Unreadable) as exc:
        return PR.could_not_look(f"{unit} admission: {exc}")
    alive = CL.unit_alive(unit)
    if row and row["state"] in control.LIVE_STATES:
        if alive is not True:
            return PR.could_not_look(f"{unit} is {row['state']} and has no confirmed live unit or end")
        return PR.value(True)
    if row is None and alive is None:
        return PR.could_not_look(f"systemd could not confirm {unit}")
    return PR.value(alive if row is None else False)


def run(packet):
    """Run in the admitted service. Keep the provider's files separate from the lane result."""
    from start_check import ROUTE_ENV
    import run_codex_job
    import run_gemini_job

    iid, provider = packet["item"], packet["provider"]
    now = time.time()
    why = refusal(CL.hand_facts(iid, now), iid, provider, now)
    why = why or room_refusal(LD.load_cfg(), local_room(provider))
    if why:
        return dict(state="void", reason=why)
    unit = unit_of(packet)
    job = job_root() / packet["attempt"].rsplit("-", 1)[-1]
    job.mkdir(parents=True, exist_ok=False)
    (job / "item.txt").write_text(iid + "\n", encoding="utf-8")
    prompt = (f"Own the whole RimMandrake ticket {iid} in {{clone}}.\n{packet['title']}\n"
              f"Outcome check: {packet['effect'] or 'use the evidence the item asks for'}.\n\n"
              f"{packet['brief']}\n\n"
              "Before starting another unit of work or publishing, read any stop order with "
              "`python3 src/RimMandrake/rimflow/control.py hook` and follow the order it prints.\n")
    if provider == "gemini":
        prompt += ("\nRead CLAUDE.md and `rimflow show` for this ticket. Read any state.md and progress.md "
                   "in {job} to pick up where the previous round left off. Test first, publish finished units with "
                   "./publish and explicit paths, and close the item with its published SHA when it passes. "
                   "Keep the owner's holds, five acts and pipe stops. Start no Claude run. "
                   "Append the local time, landed work and SHA to {job}/progress.md after each publish. "
                   "Leave the outcome and evidence in {job}/DONE.md when done, or the next step in {job}/state.md.\n")
        (job / "model.txt").write_text(packet["model"] + "\n", encoding="utf-8")
    else:
        (job / "whole.txt").touch()
        (job / "sandbox.txt").write_text((packet.get("sandbox") or "danger-full-access") + "\n", encoding="utf-8")
    (job / "prompt.md").write_text(prompt, encoding="utf-8")
    LD._write(str(job / "run.json"), dict(item=iid, provider=provider.capitalize(), unit=unit, at=now))
    os.environ[ROUTE_ENV] = f"{iid}: {provider}"
    os.environ["RIMFLOW_SEAT"] = "BENCH"
    os.environ["RM_ROLE_UNIT"] = unit
    runner = run_codex_job if provider == "codex" else run_gemini_job
    result = runner.run(str(job))
    return dict(state="whole_returned" if result["ok"] else "void",
                reason=f"{provider.capitalize()} returned in {job}")


def unit_reading():
    argv = ["systemctl", "--user", "show", "rm-codex-job-*", "rm-gemini-job-*", "--timestamp=unix",
            "-p", "Id,ActiveState,ExecMainStartTimestamp,ExecMainExitTimestamp,Description", "--no-pager"]
    result = subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                            timeout=CL.SYSTEMCTL_TIMEOUT_S)
    if result.returncode:
        raise ValueError(result.stderr.strip() or "systemd job units could not be read")
    out = {}
    for section in result.stdout.strip().split("\n\n"):
        if not section:
            continue
        props = dict(line.split("=", 1) for line in section.splitlines())
        name = props["Id"].removesuffix(".service")
        match = UNIT.fullmatch(name)
        description = props.get("Description", "")
        legacy = any(script in description for script in ("run_codex_job.py", "run_gemini_job.py"))
        routed = bool(match and re.fullmatch(r"[a-f0-9]{32}", match[2]) and "codex_lane.py work" in description)
        if not (legacy or routed):
            continue
        start, end = (float(props[k][1:]) if props.get(k, "").startswith("@") else None
                      for k in ("ExecMainStartTimestamp", "ExecMainExitTimestamp"))
        active = props["ActiveState"] in run_host.LIVE_UNIT
        out[name] = dict(active=active, at=start, ended=end, path=description.rsplit(" ", 1)[-1])
    return out


def local_runs(host, roots=None, units=None, since=None):
    if roots is None:
        roots = (job_root(), LEGACY) if host == ARCH else (job_root(),)
    rows, errors = [], []
    if units is None:
        try:
            units = unit_reading()
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            errors.append(str(exc))
            units = {}
    seen = set()
    by_path = {u["path"]: name for name, u in units.items() if u.get("path")}
    for root in roots:
        try:
            jobs = sorted(root.iterdir())
        except FileNotFoundError:
            continue
        except OSError as exc:
            errors.append(str(exc))
            continue
        for job in jobs:
            try:
                row = job_row(job, units, by_path.get(str(job)))
            except (OSError, ValueError, KeyError) as exc:
                errors.append(f"{job.name}: {exc}")
                continue
            if row and row["unit"] not in seen and (row["ended"] is None or since is None or row["ended"] >= since):
                rows.append(dict(row, host=host))
                seen.add(row["unit"])
    for name, unit in units.items():
        if UNIT.fullmatch(name) and unit["active"] and unit["at"] and name not in seen:
            errors.append(f"{name}: no readable job folder")
    return dict(records=rows, errors=errors)


def file_time(path):
    try:
        return PR.value(path.stat().st_mtime)
    except FileNotFoundError:
        return PR.empty()


def job_row(job, units, named_unit=None):
    meta = job / "run.json"
    if meta.is_file():
        row = json.loads(meta.read_text(encoding="utf-8"))
        provider, unit, start = row["provider"], row["unit"], row["at"]
    elif named_unit and UNIT.fullmatch(named_unit):
        provider, unit, start = UNIT.fullmatch(named_unit)[1].capitalize(), named_unit, None
    else:
        codex, gemini = (f"rm-{provider}-job-{job.name}" for provider in ("codex", "gemini"))
        if gemini in units or (job / "rounds.jsonl").exists() or (job / "round_1.answer.md").exists():
            provider, unit = "Gemini", gemini
        elif codex in units or (job / "events.jsonl").exists():
            provider, unit = "Codex", codex
        else:
            return None
        start = file_time(job / "clone.txt").value
    observed = units.get(unit) or {}
    start = observed.get("at") or start
    active = bool(observed.get("active") and not observed.get("ended"))
    end = None if active else observed.get("ended") or file_time(job / "done.json").value or None
    if not start or (not active and end is None):
        return None
    iid = (job / "item.txt").read_text(encoding="utf-8").strip()
    if not iid:
        raise ValueError("item.txt is empty")
    return dict(item=iid, provider=provider, unit=unit, at=start, ended=end,
                status="running" if active else "finished")


def fleet_runs(since=None):
    import test_process

    if test_process.under_test():
        return [], {"fleet": "the test did not supply a whole-job reading"}
    here = local_host()
    rows, errors = [], {}
    for host in (ARCH, STEVE):
        try:
            reading = local_runs(host, since=since) if host == here else request(host, "runs", {"since": since})
            rows.extend(reading["records"])
            if reading["errors"]:
                errors[host] = "; ".join(reading["errors"])
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            errors[host] = str(exc)
    return rows, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("room", "send", "runs"))
    command = parser.parse_args().command
    packet = json.load(sys.stdin)
    if command == "room":
        result = local_room(packet["provider"])
    elif command == "runs":
        result = local_runs(local_host(), since=packet["since"])
    else:
        if local_host() != ARCH:
            parser.error("Archmagi owns the Workshop send lock")
        iid = packet.pop("item")
        result = CL.send(iid, routed=True, **packet)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
