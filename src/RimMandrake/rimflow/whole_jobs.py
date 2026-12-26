#!/usr/bin/env python3
"""Whole-item job admission, runner packets and measured runs on the two WSL hosts."""
import argparse
import fcntl
import filecmp
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

import codex_lane as CL
from gemini_lane import WORK_DESKTOP
import handoff_record as HR
import list_dispatch as LD
import machine_line as ML
import probe_result as PR
import run_host

ARCH, STEVE = "Archmagi", "SteveDesktop"      # the stored names; run_host.show(...) is the name a person reads
ROOTS = {ARCH: "~/rm/dispatch", STEVE: run_host.BENCH}
TOOL = "src/RimMandrake/rimflow/whole_jobs.py"
LEGACY = Path("/mnt/d/ClaudeWork/rimmandrake/scratch/codex_jobs")
SHOWINGS = Path("/mnt/d/ClaudeWork/rimmandrake/showings")
UNIT = re.compile(r"rm-(codex|gemini)-job-([A-Za-z0-9_.-]+)")
END_HANDOFFS = {
    "done": ("job ended: done", "done", "-"),
    "void": ("job ended: void", "failed", "killed-system"),
    "stalled": ("job ended: stalled", "failed", "killed-system"),
    "error": ("job ended: failed", "failed", "fix-unknown"),
    "failed": ("job ended: failed", "failed", "fix-unknown"),
}


def local_host():
    host = run_host.NAMES.get(socket.gethostname().lower())
    if not host:
        raise ValueError("whole jobs use Archmagi or Guardian")
    return host


def job_root():
    return Path.home() / "rm/runs/conductor_jobs"


def request(host, command, packet=None):
    target = run_host.STOP_HOSTS[host.lower()]
    cmd = "cd " + ROOTS[host] + " && " + shlex.join(["python3", TOOL, command])
    options = {"input": json.dumps(packet)} if packet is not None else {"stdin": subprocess.DEVNULL}
    from codex_host import SSH_READ_S

    # A stalled SSH coordinator keeps the caller. The Workshop transport uses
    # its existing launch guard for sends/withdraws and read guard for facts.
    timeout = LD.LAUNCH_TIMEOUT_S if command in ("send", "withdraw") else SSH_READ_S
    answer = subprocess.run(run_host._ssh(target, cmd), **options, capture_output=True, text=True, timeout=timeout)
    if answer.returncode:
        raise ValueError(answer.stderr.strip() or answer.stdout.strip() or f"{run_host.show(host)} returned {answer.returncode}")
    result = json.loads(answer.stdout.splitlines()[-1]) if answer.stdout.strip() else None
    if not isinstance(result, dict):
        raise ValueError(f"{run_host.show(host)} returned no {command} receipt")
    return result


def send(item, provider, brief="", host=None, sandbox=None, model=None, build_mod=None, sealed_steward=None,
         game=None, wake_on_end=False, ordered_fix=None, effort=None):
    """build_mod: the mod of a Stage 3 build, blind cycle, or in-game visit that the Maturation tick sends; the route
    never places it on the Work Desktop (place). sealed_steward: optional sealed Steward's decisions text for a blind
    cycle, written to {job}/steward_decisions.sealed.md outside prompt.md so the blind judge never reads it before lane
    1. game: optional Archmagi game instance letter ('a'|'b') for an in-game/bridge job claimed via game_lock.py.
    wake_on_end: True to post the Conductor run-end wake (run_end_wake.post) when the job ends."""
    if local_host() == ARCH:
        return CL.send(item, brief, sandbox, provider=provider, model=model, routed=True, host=host,
                       build_mod=build_mod, sealed_steward=sealed_steward, game=game, wake_on_end=wake_on_end,
                       **({"ordered_fix": ordered_fix} if ordered_fix else {}),
                       **({"effort": effort} if effort is not None else {}))
    packet = dict(item=item, provider=provider, brief=brief, host=host, sandbox=sandbox, model=model)
    if effort is not None:
        packet["effort"] = effort
    if ordered_fix:
        packet["ordered_fix"] = ordered_fix
    if build_mod:
        packet["build_mod"] = build_mod
    if sealed_steward:
        packet["sealed_steward"] = sealed_steward
    if game:
        packet["game"] = game
    if wake_on_end:
        packet["wake_on_end"] = True
    return request(ARCH, "send", packet)


def withdraw(item, why="", *, dry_run=False):
    if local_host() == ARCH:
        return CL.withdraw(item, why=why, dry_run=dry_run)
    return request(ARCH, "withdraw", dict(item=item, why=why, dry_run=dry_run))


MISSING_PROVIDER_REASONS = (
    "Gemini CLI or sign-in marker is missing",
    "Codex CLI or Dispatch door is missing",
    "Codex has no readable login",
)


def missing_provider_refusal(host, provider, reading, *, needs="offline"):
    """Refuse a pinned host that lacks the provider's CLI or sign-in (a state no wait ends)."""
    if not isinstance(reading, dict):
        return None
    why = str(reading.get("why") or "")
    if not (reading.get("missing_provider") or any(phrase in why for phrase in MISSING_PROVIDER_REASONS)):
        return None
    if needs in BRIDGE_NEEDS:
        alternatives = [ARCH] if host != ARCH else []
    elif provider == "gemini":
        alternatives = [h for h in (ARCH, STEVE, WORK_DESKTOP) if h != host]
    else:
        alternatives = [h for h in (ARCH, STEVE) if h != host]
    if alternatives:
        path = f"Retry without --host, or pass --host {' or '.join(map(run_host.show, alternatives))}."
    else:
        path = f"Install or sign in to {provider} on {run_host.show(host)}, then retry."
    return f"No job started. {run_host.show(host)}: {why}. {path}"


def local_room(provider):
    import machine_line

    if provider == "gemini":
        from work_router import gemini_account

        if not gemini_account().value:
            return {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True}
    elif not (shutil.which("codex") and (Path.home() / "dev/Dispatch/providers/chatgpt/bin/door_agent.py").is_file()):
        return {"why": "Codex CLI or Dispatch door is missing", "missing_provider": True}
    else:
        # A wedged local login read must leave the other host available.
        login = subprocess.run(["codex", "login", "status"], stdin=subprocess.DEVNULL, capture_output=True,
                               timeout=CL.SYSTEMCTL_TIMEOUT_S)
        if login.returncode:
            return {"why": "Codex has no readable login", "missing_provider": True}
    reading = machine_line.read_local()
    if reading.get("could_not_look"):
        return {"why": reading["could_not_look"]}
    return dict(load=max(reading["load1"], reading["load5"]), cores=reading["cores"], why=LD._pool())


def read_room(host, provider):
    if host == WORK_DESKTOP:
        from gemini_lane import desktop_room
        return desktop_room(LD.REPO)
    if host == local_host():
        return local_room(provider)
    return request(host, "room", {"provider": provider})


def room_refusal(cfg, reading):
    if reading.get("why"):
        return reading["why"]
    load, cores = reading.get("load"), reading.get("cores")
    if type(load) not in (int, float) or not math.isfinite(load) or load < 0 or type(cores) is not int or cores <= 0:
        return "COULD NOT LOOK: load or core count is unreadable"
    import machine_line

    _, _, unread = machine_line.line_of(cores, cfg)
    if unread:
        return f"COULD NOT LOOK: {unread}"
    _, why, _ = LD.machine_load(cfg, load, cores)
    return why


BRIDGE_NEEDS = ("bridge", "game-up")


def allows_bridge(provider, model, host=None):
    from gemini_lane import is_claude_model, usable_model

    return provider == "gemini" and is_claude_model(model) and usable_model(model) and host in (None, ARCH)


def place(cfg, item, provider, preferred=None, room=read_room, *, model=None, build_mod=None):
    """-> (host, why). The Work Desktop takes offline pipeline work only: never a ticket that mod_work reads as a
    mod's, and never a Stage 3 build that names its mod (build_mod; its ticket has no home, so mod_work reads none)."""
    candidates, reasons = [], []
    needs = item.get("needs") or "offline"
    if needs in BRIDGE_NEEDS:
        if not allows_bridge(provider, model, preferred):
            why = ("bridge work on an agy claude- model runs on Archmagi only"
                   if provider == "gemini" and preferred not in (None, ARCH)
                   else f"the whole-job route takes offline work only (this item needs {needs})")
            return None, why
        hosts = (ARCH,)
    else:
        hosts = (ARCH, STEVE, WORK_DESKTOP) if provider == "gemini" else (ARCH, STEVE)
    for host in (preferred,) if preferred else hosts:
        why = ("the ticket's home needs Archmagi" if host != ARCH and
               item.get("home") in (cfg.get("archmagi_only_homes") or {}) else None)
        if host == WORK_DESKTOP and (build_mod or (item.get("mod_work") or {}).get("mod") or
                                     (item.get("mod_work") or {}).get("names")):
            why = "the Work Desktop worker takes offline pipeline work"
        if host == STEVE:
            why = why or LD.switch_refuses(host, item)
        if not why:
            try:
                reading = room(host, provider)
                why = room_refusal(cfg, reading)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                why = f"COULD NOT LOOK: {exc}"
        if why:
            reasons.append(f"{run_host.show(host)}: {why}")
        else:
            candidates.append((reading["load"] / reading["cores"], host, reading))
    if not candidates:
        return None, "; ".join(reasons)
    _, host, reading = min(candidates)
    return host, f"{run_host.show(host)} has room ({ML.per_cpu_text(reading['load'], reading['cores'])})"


MOD_OFFLINE_NEEDS = ("offline", "deploy", "harvest", "owner")


def refusal(facts, iid, provider, now, *, model=None, host=None, build_mod=None):
    import start_check as SC
    from gemini_lane import is_claude_model, usable_model

    item = (facts.get("items") or {}).get(iid)
    if not item:
        return "no open ledger item"
    park = SC.check_facts(item, now, starter=provider)
    needs = item.get("needs") or "offline"
    needs_why = None
    if needs in BRIDGE_NEEDS:
        if provider == "gemini" and is_claude_model(model) and usable_model(model):
            if host not in (None, ARCH):
                needs_why = "bridge work on an agy claude- model runs on Archmagi only"
        else:
            needs_why = f"the whole-job route takes offline work only (this item needs {needs})"
    elif needs != "offline" and not (build_mod and needs in MOD_OFFLINE_NEEDS):
        needs_why = f"the whole-job route takes offline work only (this item needs {needs})"
    run = (facts.get("runs") or {}).get(iid) or {}
    return (item.get("held") or item.get("off_unreadable") or item.get("off") or
            (park.why if park else None) or
            needs_why or
            ("the ticket has a live lease" if item.get("claimed") else None) or
            ("the item is in a live run or the run records could not be read"
             if facts.get("runs") is None or run.get("live") or run.get("bundle") else None))


def unit_of(packet):
    return f"rm-{packet['provider']}-job-{packet['attempt'].rsplit('-', 1)[-1]}"


def pickup(packet):
    """Read the authoritative claim and gates without modifying the queue."""
    if local_host() != ARCH:
        raise ValueError("Archmagi owns pickup authority")
    iid, provider = packet["item"], packet["provider"]
    state = CL.saved_status().get("items") or {}
    rec = state.get(iid) or {}
    if (rec.get("state") != "sent" or rec.get("attempt") != packet["attempt"] or
            (rec.get("host") or ARCH) != packet["host"] or (rec.get("request") or {}).get("provider") != provider):
        return {"why": "the coordinator did not confirm this claim"}
    now = time.time()
    model = packet.get("model") or (rec.get("request") or {}).get("model")
    build_mod = packet.get("build_mod") or (rec.get("request") or {}).get("build_mod")
    order = (rec.get("request") or {}).get("ordered_fix")
    facts = CL.mod_facts(iid, now, build_mod, provider=provider, model=model,
                         **({"ordered_fix": order} if order else {}))
    why = refusal(facts, iid, provider, now, model=model, host=packet.get("host"),
                  build_mod=build_mod)
    if not why and provider == "codex":
        allowed, reason = CL.share(CL.read_advice())
        why = None if allowed else reason
    elif not why and provider == "gemini":
        import gemini_lane as GL

        pools = GL.read_augur_pools(now)
        rec_req = rec.get("request") or {}
        if packet.get("game") or rec_req.get("game") or (facts.get("items") or {}).get(iid, {}).get("needs") in BRIDGE_NEEDS:
            why = GL.agy_bridge_pool_wait(pools, now)
        else:
            why = GL.pool_room_refusal(GL.pool_of(model), pools, now)
    return {"why": why}


def route_holds(members, state=None):
    """-> {member: why} for each of `members` that a routed whole job holds: Archmagi's Workshop lane records in the
    states list_dispatch._codex_bundle_holds counts (queued, sent, built, landing, unknown), bundle members included.
    `state`: those records (a test's); else read here on Archmagi, or asked of Archmagi elsewhere, where a run's routing
    claim is invisible: SteveDesktop's tick bundled HARNESS_REPAIR_CAUSE_DE655A6A while a direct Gemini job held it
    (RIMMANDRAKE_GATE_BUNDLE_LAUNCH_ON_UNPUBLISHED_GEMINI_CLAIM). Raises when the records cannot be read."""
    want = list(dict.fromkeys(members))
    if state is None:
        if local_host() != ARCH:
            got = request(ARCH, "held", {"items": want}).get("held")
            if not isinstance(got, dict):
                raise ValueError("Archmagi's held answer carries no held map")
            return {m: str(got[m]) for m in want if m in got}
        state = CL.saved_status().get("items") or {}
    held, members_of = LD._codex_bundle_holds({"codex_lane": {"items": state}})
    out = {}
    for m in want:
        if m not in held:
            continue
        lead = members_of[m][0] if m in members_of else m
        rec = state.get(lead) or {}
        # the provider by list_dispatch._codex_bundle_holds' rule: an old lane record carries neither field
        prov = str((rec.get("request") or {}).get("provider") or
                   ("gemini" if str(rec.get("kind") or "").startswith("gemini") else "codex")).lower()
        out[m] = "the routed %s whole job %s holds it (%s on Archmagi%s)" % (
            prov, rec.get("unit") or rec.get("attempt") or lead, rec.get("state"),
            "" if lead == m else ", a member of %s's bundle" % lead)
    return out


def owned_paths(iid, brief):
    import mod_work

    prose, why = mod_work.prose_of(iid)
    if why:
        raise OSError(why)
    paths = []
    for text in (prose, brief):
        section = re.search(r"^(#{2,6}) Files owned by this job\s*$\n(.*?)(?=^#{1,6} |\Z)", text or "", re.M | re.S)
        if not section:
            continue
        for line in section[2].splitlines():
            if not line.strip():
                continue
            match = re.fullmatch(r"\s*[-*]\s+`([^`]+)`\s*", line)
            if not match:
                raise ValueError("list each owned repository file as a backticked bullet")
            value = match[1]
            path = PurePosixPath(value)
            if (path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0] == ".git"
                    or any(char in value for char in "*?[]\\") or value != str(path)):
                raise ValueError(f"give an exact repository file path: {value}")
            paths.append(value)
    return list(dict.fromkeys(paths))


def file_block_text(text, iid, paths, take):
    start, end = f"# Work Router job {iid}\n", f"# End Work Router job {iid}\n"
    block = start + "".join(path + "\n" for path in paths) + end
    if start in text:
        if block not in text:
            raise ValueError(f"the hands_off block for {iid} changed")
        return text if take else text.replace(block, "", 1)
    return text + ("" if text.endswith("\n") else "\n") + block if take else text


def change_file_block(iid, paths, take):
    if not paths:
        return
    from gemini_worker import HANDS_OFF_REL, _parse_hands_off_lines, matching_hands_off
    repo = Path(LD.REPO)
    path = repo / HANDS_OFF_REL

    def checked(*argv):
        reply = subprocess.run(argv, cwd=repo, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                               timeout=LD.LAUNCH_TIMEOUT_S)
        if reply.returncode:
            raise OSError((reply.stderr or reply.stdout).strip() or f"{argv[0]} returned {reply.returncode}")
        return reply.stdout

    checked("./sync")
    before = checked("git", "show", f"HEAD:{HANDS_OFF_REL}")
    after = file_block_text(before, iid, paths, take)
    current = path.read_text(encoding="utf-8")
    if current not in (before, after):
        raise OSError(f"{HANDS_OFF_REL} has another unpublished edit")
    if take:
        others = file_block_text(before, iid, paths, False)
        conflicts = matching_hands_off(paths, _parse_hands_off_lines(others.splitlines(), ticket_id=iid))
        if conflicts:
            raise OSError("another job holds " + ", ".join(conflicts))
    if before == after:
        return
    if current != after:
        with tempfile.TemporaryDirectory(dir=path.parent) as temp:
            pending = Path(temp) / path.name
            pending.write_text(after, encoding="utf-8")
            os.replace(pending, path)
    verb = "take" if take else "return"
    checked("./publish", "-m", f"Work Router: {verb} files for {iid}", HANDS_OFF_REL)


def unit_end(unit):
    import control

    try:
        row = control.run_state(unit) if unit else None
    except control.Unreadable as exc:
        raise ValueError(f"the end of {unit}: {exc}") from exc
    if not row:
        return {}
    return {key: row[key] for key in ("state", "why", "result", "ended_at")}


def outside_path(spelling):
    win = re.fullmatch(r"([A-Za-z]):[/\\](.+)", spelling)
    if win:
        return Path(f"/mnt/{win[1].lower()}/{win[2].replace(chr(92), '/')}")
    return Path(spelling)


def outside_paths(job, host):
    """Read the runner's final answer, where it cites paths in backticks or links."""
    clone_file = job / "clone.txt"
    clone = Path(clone_file.read_text().strip()) if clone_file.is_file() else None
    paths = {}
    for name in ("result.json", "DONE.md"):
        answer = job / name
        if not answer.is_file():
            continue
        for match in re.finditer(r"`([^`\r\n]+)`|\]\(([^)\r\n]+)\)", answer.read_text(errors="replace")):
            spelling = match[1] or match[2]
            path = outside_path(spelling)
            if not path.is_absolute() or (clone is not None and path.is_relative_to(clone)):
                continue
            row = dict(path=spelling, host=host)
            canonical = path.resolve()
            if not canonical.exists():
                row.update(host=None, cited_on=host)
            elif canonical.is_relative_to(SHOWINGS.resolve()) and canonical.is_file():
                row.update(showing=str(canonical.relative_to(SHOWINGS.resolve())), source=str(canonical))
            paths[spelling] = row
    return list(paths.values())


def fetch_showing(host, source, target):
    from codex_host import SSH_READ_S

    door = run_host.door(host)
    if not door or not Path(source).is_relative_to(SHOWINGS):
        raise ValueError("the result does not name a remote file under showings")
    quoted = shlex.quote(source)
    cmd = 'test "$(realpath -- ' + quoted + ')" = ' + quoted + ' && cat -- ' + quoted
    with target.open("wb") as out:
        reply = subprocess.run(run_host._ssh(door, cmd), stdin=subprocess.DEVNULL, stdout=out,
                               stderr=subprocess.PIPE, timeout=SSH_READ_S)
    if reply.returncode:
        raise OSError(reply.stderr.decode(errors="replace").strip() or f"could not copy {run_host.show(host)}: {source}")


def return_showings(artifacts, root=None, transfer=fetch_showing):
    root = (root or SHOWINGS).resolve()
    for row in artifacts:
        if not row.get("showing") or row.get("home"):
            continue
        try:
            target = (root / row["showing"]).resolve()
            if not target.is_relative_to(root):
                raise ValueError("the destination leaves the Archmagi showings folder")
            if row["host"] != ARCH:
                target.parent.mkdir(parents=True, exist_ok=True)
                with tempfile.TemporaryDirectory(dir=target.parent) as directory:
                    temp = Path(directory) / target.name
                    transfer(row["host"], row["source"], temp)
                    if target.exists():
                        if not filecmp.cmp(temp, target, shallow=False):
                            raise FileExistsError(f"Archmagi already has a different file at {target}")
                    else:
                        os.link(temp, target)
            row["home"] = str(target)
            row.pop("copy_error", None)
            row.pop("copy_retry", None)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            row["copy_error"] = str(exc)
            row["copy_retry"] = not isinstance(exc, (ValueError, FileExistsError))


def end_facts_of(unit, rec, now):
    """-> (filing refusals left unanswered, files with a reader's significant finding left) for the run that ended: the
    two facts the climb reads (left_open_continue.end_signature). [] for a fact that could not be read (it then says
    "not read" nowhere: an unreadable look is never a finding). A flag counts for the run only when it is set since the
    run began AND names one of the files that the run owns (rec["request"]["paths"]): a flag that another run set in
    that window never counts for this one. A run that owns no named file has no flag that is its own."""
    refused, finding = [], []
    try:
        import filing_gate as FG
        left, _ = FG.read_refusals(unit, FG.state_dir())
        refused = [str(r["id"]) for r in left or []]
    except Exception:  # noqa: BLE001
        pass
    try:
        owned = set(((rec.get("request") or {}).get("paths")) or ())
        if owned:
            import code_review_status as CRS
            since = float(rec.get("at") or rec.get("queued_at") or now)
            for path, flag in sorted(CRS.flags().items()):
                when = HR.parse_iso(flag.get("ts"))
                if path in owned and when is not None and when.timestamp() >= since:
                    finding.append(path)
    except Exception:  # noqa: BLE001
        pass
    return refused, finding


def quiet_build_end(status, request, has_copy_error):
    """True when a tick-sent offline mod build (request.build_mod set, not a game/wake job) ended done with no copy
    error and needs no Conductor line."""
    req = request or {}
    if req.get("game") or req.get("wake_on_end"):
        return False
    return status == "done" and bool(str(req.get("build_mod") or "").strip()) and not has_copy_error


def ticket_kind(iid):
    """-> the ledger kind of ticket `iid` ("direct", "task", ...), or None when the ledger cannot be read or holds no
    such ticket. A direct ticket's job end is the Conductor's job, as a direct launch's is (detached_helper.finish):
    its NEEDS CONDUCTOR line is written even when this writer is live. MEASURED 2026-12-10: the Codex job on the direct
    ticket RIMMANDRAKE_FIX_DIRECTSUN_BAR_SOURCE_NAMES_NO_FILE landed its fix, wrote no line, and the ticket stood open
    two days (design/specs/2026-12-04-conductor-review/remeasure_week.md)."""
    try:
        import model as LM
        it = LM.replay(LM.read()).items.get(iid)
    except Exception:  # noqa: BLE001 - a kind that cannot be read is None: the line is written
        return None
    return getattr(it, "kind", None) if it is not None else None


def local_result_reading(result_path=None, job_dir=None):
    """Read the template where the job ran, using job_result's result-file selection."""
    import job_result as JR

    _, raw = JR._end_source(result_path=result_path, job_dir=job_dir)
    text = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw or ""
    try:
        from detached_helper import _truestore
        pages = _truestore().pages_named((Path(job_dir) / "prompt.md").read_text(encoding="utf-8")) if job_dir else []
    except (OSError, ValueError):
        pages = []
    reading = {"fields": JR.read_text(text),
               "form": JR.end_reading(result_path=result_path, job_dir=job_dir), "text": text}
    return dict(reading, truestore_pages=pages) if pages else reading


def result_reading(host, result_path=None, job_dir=None):
    """A remote WSL path belongs to that host, even if a local file has the same name. Never blocks the end on error."""
    import job_result as JR

    try:
        if host in (ARCH, STEVE) and host != local_host():
            reading = request(host, "read-result", {"result_path": result_path, "job_dir": job_dir})
            if (not isinstance(reading.get("fields"), dict) or not isinstance(reading.get("form"), str)
                    or not isinstance(reading.get("text"), str)):
                raise ValueError("the result reader returned no fields, form or text")
            return reading
        # Work Desktop's returned files are on the coordinator, as before.
        return local_result_reading(result_path, job_dir)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return {"fields": JR.read_text(None), "text": "",
                "form": f"RESULT FORM: NOT READ: {run_host.show(host)}: {JR.plain_cause(str(exc))}"}


def record_end(iid, rec, result, end, now, path=None, check=None):
    """check: (verdict, detail) of the item's outcome check read after the run (holds | fails | unmeasured | a wrong
    check), or None when the caller did not read it. The route, the check and the climb's other facts go into the
    hand-off record's evidence (left_open_continue.end_evidence), and the record returns as ended["handoff"]."""
    import conductor_log_guard
    from conductor_log_guard import shared_append
    from detached_helper import conductor_log_path
    from model import stamp

    unit = rec.get("unit") or unit_of(dict(rec, provider=rec["request"]["provider"]))
    host = rec.get("host") or ARCH
    status = result.get("outcome") if result else None
    raw = end.get("result") or ""
    if not status:
        if raw.startswith("timeout/"):
            status = "hang guard"
        elif end.get("state") == "killed" or raw.startswith("signal/") or "/killed/" in raw:
            status = "killed"
        elif raw.startswith("exit-code/"):
            status = "error"
        else:
            status = "done" if (result or {}).get("state") == "whole_returned" else "void"
    location = (result or {}).get("result_path") or f"journalctl --user -u {unit}"
    why = (result or {}).get("why") or end.get("why") or raw or "the unit ended without a result"
    artifacts = (result or {}).get("outside_paths") or []
    for row in artifacts:
        if row.get("host") is None and row.get("cited_on"):
            cited = outside_path(row["path"])
            if cited.is_absolute() and cited.exists():
                row["host"] = ARCH
    return_showings(artifacts)
    has_copy_error = any(row.get("copy_error") for row in artifacts)
    copy_note = (" An outside file could not be copied. See the route receipt."
                 if has_copy_error else "")
    when = rec.get("remote_finished_at") or end.get("ended_at") or now
    path = path or conductor_log_path()
    conductor_log_guard.refuse_if_test(path)
    tag = f"(slender job ended) [{unit}]"
    import job_result as JR
    import left_open_continue as LOC
    request = (rec.get("request") or {}) if isinstance(rec, dict) else {}
    verdict, detail = check or (None, "")
    check_text = (None if not check else str(detail) if str(detail).startswith("wrong:") else
                  verdict if verdict in ("holds", "fails") else
                  JR.not_read(LD._one(detail, 300) if str(detail or "").strip() else "the outcome check gave no reading"))
    refused, finding = end_facts_of(unit, rec, now) if isinstance(rec, dict) else ([], [])
    evidence = LOC.end_evidence(unit, status, request.get("provider") or "", request.get("model"), request.get("effort"),
                                check=check_text, refused=refused, finding=finding)
    reading = result_reading(host, result_path=(result or {}).get("result_path"),
                             job_dir=rec.get("job") if isinstance(rec, dict) else None)
    result_fields = reading["fields"]
    try:        # what the job said of the Truestore pages its prompt named (truestore.py count)
        from detached_helper import _truestore
        _truestore().keep_answer(unit, iid, "", reading["text"], pages=reading.get("truestore_pages") or [])
    except Exception as exc:  # noqa: BLE001  a count never stops the end of a job
        print(f"whole_jobs: the Truestore page answer of {unit} was not kept: {exc}", file=sys.stderr)
    evidence = f"{evidence}; {JR.format_evidence(result_fields)}"
    # the launcher's check of the result form at the joint (job_result.end_reading): one line, refuses nothing
    result_form = reading["form"]
    handoff = {"evidence": evidence, "about": f"run:{unit}", "ticket": iid, "result_fields": result_fields,
               "result_form": result_form}
    template_status = " ".join(str(result_fields.get("STATUS", JR.COULD_NOT_LOOK)).split())
    summary = " ".join(str(result_fields.get("SUMMARY", JR.COULD_NOT_LOOK)).split())
    text = (f"NEEDS CONDUCTOR {tag} {iid} on {run_host.show(host)}: {status}. "
            f"Result on {run_host.show(host)}: {LD._one(location, 300)}.{copy_note} {result_form}. "
            f"STATUS: {template_status}; SUMMARY: {summary}")
    job_rec = rec if isinstance(rec, dict) else {}
    ticket_state_for_journal = None
    with open(str(path) + ".job_ends.lock", "a", encoding="utf-8") as lk:       # beside the log: append() locks the log itself
        fcntl.flock(lk, fcntl.LOCK_EX)
        told = f" — NEEDS CONDUCTOR {tag} ".encode()
        if not os.path.exists(path) or told not in shared_append.read(path):
            ticket_state = hrec = hwhat = None
            try:
                ticket_state = HR.ledger_state(iid)
                ticket_state_for_journal = ticket_state
                kind, outcome, reason = END_HANDOFFS.get(status, ("job ended: other state", "info", "-"))
                # once_per_run: a live writer writes no line, so the log no longer shows the end was told; the
                # journal does (the same run's record is kept, not repeated)
                handoff["evidence"] = evidence
                hrec, hwhat = HR.write({"writer": "whole_jobs", "ticket": iid if ticket_state else None,
                                        "ticket_state": ticket_state, "about": f"run:{unit}",
                                        "kind": kind, "outcome": outcome, "reason": reason,
                                        "evidence": evidence, "text": text}, now=HR.parse_iso(stamp(now)),
                                       once_per_run=True)
            except (OSError, HR.Refused) as exc:
                print(f"whole_jobs: could not write the hand-off for {unit}: {exc}", file=sys.stderr)
            quiet_build = quiet_build_end(status, request, has_copy_error)
            wrote_line = False
            if ticket_state not in HR.CLOSED and not quiet_build and (HR.old_line_owed(hrec)
                                                                  or ticket_kind(iid) in ("direct", None)):
                conductor_log_guard.append(path, f"\n{stamp(when)} — {text}\n")
                wrote_line = True
            if hwhat != "already":
                try:    # silent, beside the delivery (run_end_class.py); never raises
                    import run_end_class
                    run_end_class.note_end({
                        "kind": "slender",
                        "unit": unit,
                        "item": iid,
                        "status": status,
                        "item_state": ticket_state,
                        "build_mod": request.get("build_mod") or None,
                        "copy_error": has_copy_error,
                    }, wrote_line, now=when if isinstance(when, (int, float)) else None)
                except Exception:  # noqa: BLE001 - classing changes no delivery
                    pass
    ended = dict(outcome=status, why=why, ended=when, result_path=location, outside_paths=artifacts, handoff=handoff)
    if (result or {}).get("never_started"):
        ended["never_started"] = True       # handed back before pickup: the Maturation tick spends no try on it
    if request.get("wake_on_end") or request.get("game"):
        try:
            import run_end_wake as REW
            rep_text = reading["text"]
            if not rep_text:
                rep_text = why or status
            rep_status = "value" if status == "done" and rep_text else ("failed" if status != "done" else "empty")
            wake_state = "success" if status == "done" else status
            REW.post(
                unit, wake_state, location, item=iid, owed="",
                report={"status": rep_status, "text": rep_text, "why": ""},
                now=when if isinstance(when, (int, float)) else now,
            )
        except Exception as exc:  # noqa: BLE001 - wake failure never loses the recorded end
            print(f"whole_jobs: run_end_wake failed for {unit}: {exc}", file=sys.stderr)
    try:
        import gemini_lane as GL
        import route_journal as RJ
        prov = request.get("provider") or ("gemini" if str(job_rec.get("kind") or "").startswith("gemini") else "codex")
        jmodel = request.get("model") or (result or {}).get("model")
        jeffort = request.get("effort")
        jacct = request.get("account") or (result or {}).get("account") or (GL.pool_of(jmodel) if prov == "gemini" else "codex")
        joutcome, jcause, jsha = RJ.classify_whole_end(
            job_rec, result, end, check=check, ticket_state=ticket_state_for_journal, result_fields=result_fields,
        )
        jusage = (result or {}).get("usage") if isinstance(result, dict) else None
        if RJ.normalize_usage(jusage) == RJ.UNMEASURED:
            jusage = RJ.read_job_usage(job_rec.get("job"))
        RJ.safe_record_end(
            unit=unit,
            job=iid,
            kind=job_rec.get("kind") or ("gemini" if prov == "gemini" else "build"),
            machine=host,
            harness="agy" if prov == "gemini" else prov,
            provider=prov,
            model=jmodel,
            effort=jeffort,
            account=jacct,
            climb_step=job_rec.get("climb") or job_rec.get("routes_tried") or 0,
            outcome=joutcome,
            cause=jcause,
            landed_sha=jsha,
            usage=jusage,
            launch_source="whole_jobs",
            now=when,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"route_journal: whole_jobs end failed for {unit}: {exc}", file=sys.stderr)
    return ended


def admitted_alive(unit):
    """Keep an ambiguous admission until control reconciles or records the end."""
    import control

    try:
        row = control.run_state(unit)
    except (OSError, control.Unreadable) as exc:
        return PR.could_not_look(f"{unit} admission: {exc}")
    alive = CL.unit_alive(unit)
    if alive is True:
        return PR.value(True)
    if row and row["state"] in control.LIVE_STATES:
        return PR.could_not_look(f"{unit} is {row['state']} and has no confirmed live unit or end")
    if alive is None:
        return PR.could_not_look(f"systemd could not confirm {unit}")
    return PR.value(alive if row is None else False)


TRUESTORE_ROOT = LD.REPO


def truestore_text(packet):
    """-> the Truestore pages of the job's subject (Utils/truestore.py), as a detached run gets them; "" for none."""
    from detached_helper import truestore_text as pages_text
    return pages_text(packet["brief"] or "", packet["item"], TRUESTORE_ROOT, packet["title"] or "")


def job_prompt(packet, desktop=False):
    from steering_numbers import BRIEF_POINTER
    prompt = (f"Own the whole RimMandrake ticket {packet['item']} in {{clone}}.\n{packet['title']}\n"
              f"Outcome check: {packet['effect'] or 'use the evidence the item asks for'}.\n\n"
              f"{packet['brief']}\n\n"
              "Cite every outside output file by absolute path in backticks in your final result. "
              "For Gemini put those paths in DONE.md as well.\n\n"
              "Before starting another unit of work or publishing, read any stop order with "
              "`python3 src/RimMandrake/rimflow/control.py hook` and follow the order it prints.\n\n"
              "Write your final result in the form of `design/specs/2026-12-07-one-decider/result_template.md` as "
              "`{job}/RESULT.md` (and copy it into `{job}/DONE.md` for Gemini) and as your final message. Before you "
              "end, check it with `python3 src/RimMandrake/rimflow/job_result.py check {job}/RESULT.md` "
              "(and `python3 src/RimMandrake/rimflow/job_result.py check {job}/DONE.md` for Gemini) and repair "
              "any missing, malformed, or binding-language fault. When the job ends, the launcher runs the same "
              "check on that file and writes its `RESULT FORM:` line on the Conductor's line.\n")
    if desktop:
        prompt += ("\nFollow the Work Desktop worker's rules. The worker writes the job's progress and DONE.md "
                   "into its inbox folder. Leave ledger writes and closure to Archmagi.\n")
    elif packet["provider"] == "gemini":
        prompt += ("\nRead CLAUDE.md and `rimflow show` for this ticket. Read any state.md and progress.md "
                   "in {job} to pick up where the previous round left off. Test first, publish finished units with "
                   "./publish and explicit paths, and close the item with its published SHA when it passes. "
                   "Keep the owner's holds, his acts and pipe stops. Start no Claude run. "
                   "Append the local time, landed work and SHA to {job}/progress.md after each publish. "
                   "Leave the outcome and evidence in {job}/DONE.md when done, or the next step in {job}/state.md.\n")
    return prompt + BRIEF_POINTER + truestore_text(packet)


def _lease_cli_path():
    return str(Path(__file__).resolve().parent / "cli.py")


def _lease_ledger_ready():
    """True when whole_jobs should take/release a ledger lease in this process. Skips the live ledger under a test
    process unless RIMFLOW_LEDGER redirects it, and skips an empty redirected test ledger where no item was filed."""
    import test_process

    ledger = os.environ.get("RIMFLOW_LEDGER")
    if test_process.under_test() and not ledger:
        return False
    if ledger:
        p = Path(ledger)
        if not p.is_file() and not (p.parent / "events").is_dir():
            return False
    return True


def claim_lease(iid, unit, provider):
    """Take a ledger lease on `iid` under `RM_ROLE_UNIT=unit` before starting the provider, so the close/start guard
    of 8e55d8829b sees Codex/Gemini whole jobs as live holders. -> (token_or_None, refusal_or_None)."""
    if not _lease_ledger_ready():
        return None, None
    from start_check import ROUTE_ENV

    argv = [sys.executable, _lease_cli_path(), "claim", iid, "--seat", "BENCH",
            "--why", f"whole_jobs.run ({provider} unit {unit})"]
    if not os.environ.get("RIMFLOW_LEDGER"):
        argv.append("--publish")
    env = dict(os.environ, RIMFLOW_SEAT="BENCH", RM_ROLE_UNIT=unit, **{ROUTE_ENV: f"{iid}: {provider}"})
    reply = subprocess.run(argv, cwd=LD.REPO, env=env, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=CL.GIT_TIMEOUT_S)
    said = ((reply.stdout or "") + "\n" + (reply.stderr or "")).strip()
    if reply.returncode in (0, 4):      # 4 = ledger_landing.LANDING_FAILED: written locally, publish failed
        if reply.returncode == 4:
            print(f"whole_jobs: lease written locally but publish failed for {unit}: {LD._one(said, 240)}",
                  file=sys.stderr)
        match = re.search(r"lease token\s+([A-Za-z0-9._-]+)", reply.stdout or "")
        return (match[1] if match else None), None
    if "is LEASED until" in said:
        first = next((ln.strip() for ln in said.splitlines() if "is LEASED until" in ln), "the ticket has a live lease")
        return None, f"the ticket has a live lease ({LD._one(first, 240)})"
    if "does not exist" not in said:
        print(f"whole_jobs: lease claim skipped for {unit} (exit {reply.returncode}): {LD._one(said, 240)}",
              file=sys.stderr)
    return None, None


# How often a running whole job renews its ledger lease: the lease contract's own interval (lease.RENEW_EVERY_S, 10 min,
# inside its 45 min TTL). Measured: 30 of 464 whole jobs ran past 45 min, so a lease taken once lapses mid-run.
LEASE_RENEW_S = None


def renew_every_s():
    import lease
    return LEASE_RENEW_S or lease.RENEW_EVERY_S


def keep_lease(iid, token, unit, provider):
    """Start renewing the whole job's ledger lease every renew_every_s() until the returned Event is set. A refused
    renewal (the item ended, the lease was revoked) stops the renewing and says so. -> threading.Event or None."""
    if not token:
        return None
    stop = threading.Event()

    def loop():
        while not stop.wait(renew_every_s()):
            argv = [sys.executable, _lease_cli_path(), "renew", iid, "--token", token, "--seat", "BENCH",
                    "--why", f"whole_jobs.run still running ({provider} unit {unit})"]
            if not os.environ.get("RIMFLOW_LEDGER"):
                argv.append("--publish")
            env = dict(os.environ, RIMFLOW_SEAT="BENCH", RM_ROLE_UNIT=unit)
            try:
                reply = subprocess.run(argv, cwd=LD.REPO, env=env, capture_output=True, text=True,
                                       stdin=subprocess.DEVNULL, timeout=CL.GIT_TIMEOUT_S)
            except (OSError, subprocess.SubprocessError) as exc:
                print(f"whole_jobs: lease renew failed for {unit}: {exc}", file=sys.stderr)
                continue
            if reply.returncode not in (0, 4):
                said = ((reply.stdout or "") + "\n" + (reply.stderr or "")).strip()
                print(f"whole_jobs: lease renew refused for {unit}, renewing stops (exit {reply.returncode}): "
                      f"{LD._one(said, 240)}", file=sys.stderr)
                return

    stop.thread = threading.Thread(target=loop, name=f"lease-{unit}", daemon=True)
    stop.thread.start()
    return stop


def release_lease(iid, token, unit, provider):
    """Release the whole job's ledger lease on exit when the item is still open (non-terminal)."""
    if not token or not _lease_ledger_ready():
        return False
    try:
        import model as LM
        ledger = os.environ.get("RIMFLOW_LEDGER")
        saved = LM.EVENTS
        try:
            if ledger:
                LM.EVENTS = ledger
            it = LM.replay(LM.read()).items.get(iid)
        finally:
            LM.EVENTS = saved
        if it is None or it.state in LM.TERMINAL:
            return False
    except Exception:  # noqa: BLE001 - unreadable local state: still attempt release so a dead lease does not linger
        pass
    argv = [sys.executable, _lease_cli_path(), "release", iid, "--token", token, "--seat", "BENCH",
            "--why", f"whole_jobs.run ended ({provider} unit {unit})"]
    if not os.environ.get("RIMFLOW_LEDGER"):
        argv.append("--publish")
    env = dict(os.environ, RIMFLOW_SEAT="BENCH", RM_ROLE_UNIT=unit)
    reply = subprocess.run(argv, cwd=LD.REPO, env=env, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=CL.GIT_TIMEOUT_S)
    if reply.returncode not in (0, 4):
        said = ((reply.stdout or "") + "\n" + (reply.stderr or "")).strip()
        print(f"whole_jobs: lease release failed for {unit} (exit {reply.returncode}): {LD._one(said, 240)}",
              file=sys.stderr)
        return False
    return True


def art_job_files(job, item, model):
    """A Codex whole job of an art ticket runs on the art model, whatever model a climb or the router named (his order,
    S20261221T071816Z-3ee5: "please utilize that model when calling Codex for art"). Writes <job>/model.txt and kind.txt
    (run_codex_job passes the kind on, so agent_runner holds the same line at the call). -> the model the job runs on."""
    import codex_art_model as CAM
    if CL.item_kind(item) != CAM.KIND:
        return model
    model = CAM.art_model()
    (job / "model.txt").write_text(model + "\n", encoding="utf-8")
    (job / "kind.txt").write_text(CAM.KIND + "\n", encoding="utf-8")
    return model


def run(packet):
    """Run in the admitted service. Keep the provider's files separate from the lane result."""
    from start_check import ROUTE_ENV
    import run_codex_job
    import run_gemini_job

    iid, provider = packet["item"], packet["provider"]
    host = local_host()
    now = time.time()
    build_mod = packet.get("build_mod")
    model = packet.get("model")
    order = packet.get("ordered_fix")
    facts = CL.mod_facts(iid, now, build_mod, provider=provider, model=model,
                         **({"ordered_fix": order} if order else {}))
    why = refusal(facts, iid, provider, now, model=model, host=host, build_mod=build_mod)
    if not why and host == STEVE:
        why = LD.switch_refuses(host, facts["items"][iid])
    if not why and packet.get("route_protocol") == 1:
        claim = dict(item=iid, provider=provider, model=model, attempt=packet["attempt"], host=host,
                     **({"build_mod": build_mod} if build_mod else {}))
        try:
            receipt = pickup(claim) if host == ARCH else request(ARCH, "pickup", claim)
            why = receipt["why"]
        except (OSError, KeyError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            why = f"COULD NOT LOOK: Archmagi pickup authority: {exc}"
    if why:
        return dict(state="void" if why == "no open ledger item" else "queued", reason=why)
    try:
        cfg = LD.load_cfg()
        why = room_refusal(cfg, local_room(provider))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        why = f"COULD NOT LOOK: local room at pickup: {exc}"
    if why:
        return dict(state="queued", reason=why)
    needs = (facts["items"][iid].get("needs") or "offline")
    if needs == "offline" and (effect := facts["items"][iid].get("effect")):
        verdict, _ = CL.run_check(effect, LD.REPO)
        if verdict == "holds":
            return dict(state="whole_returned", outcome="done", reason="the outcome check already holds")
        why = room_refusal(cfg, local_room(provider))
        if why:
            return dict(state="queued", reason=why)
    unit = unit_of(packet)
    game = packet.get("game")
    claimed_game = None
    lock_info = None
    if game:
        import game_lock as GLOCK
        purpose = f"{packet.get('build_mod') or iid} in-game visit ({unit})"
        rc_lock, lock_info = GLOCK.claim(game, purpose, seat="BENCH")
        if rc_lock != 0:
            lock_line = lock_info.get("line") if isinstance(lock_info, dict) else str(lock_info)
            return dict(state="queued", reason=f"game {game} lock not claimed: {lock_line}")
        claimed_game = game
    lease_token = None
    lease_refusal = None
    try:
        lease_token, lease_refusal = claim_lease(iid, unit, provider)
    except Exception as exc:  # noqa: BLE001
        print(f"whole_jobs: lease claim failed for {unit}: {exc}", file=sys.stderr)
    if lease_refusal:
        if claimed_game:
            try:
                import game_lock as GLOCK
                GLOCK.release(claimed_game)
            except Exception as exc:  # noqa: BLE001
                print(f"whole_jobs: game_lock release failed for {claimed_game}: {exc}", file=sys.stderr)
        return dict(state="queued", reason=lease_refusal)
    saved_game_env = {}
    renewing = None
    try:
        job = job_root() / packet["attempt"].rsplit("-", 1)[-1]
        job.mkdir(parents=True, exist_ok=False)
        (job / "item.txt").write_text(iid + "\n", encoding="utf-8")
        if provider == "gemini":
            import effort as EF
            import gemini_lane as GL
            g_model = packet.get("model")
            g_effort = packet.get("effort")
            if not (g_model and GL.is_claude_model(g_model) and GL.usable_model(g_model)):
                rm, reff, rerr = EF.resolve_model("gemini", g_model, g_effort)
                if rerr is None:
                    g_model, g_effort = rm, reff
            (job / "model.txt").write_text((g_model or GL.DEFAULT_MODEL) + "\n", encoding="utf-8")
            if g_effort:
                (job / "effort.txt").write_text(str(g_effort) + "\n", encoding="utf-8")
            model = g_model or model
        else:
            (job / "whole.txt").touch()
            (job / "sandbox.txt").write_text((packet.get("sandbox") or "danger-full-access") + "\n", encoding="utf-8")
            for name in ("model", "effort"):    # router or climb names its model and effort (effort.py)
                if packet.get(name):
                    (job / f"{name}.txt").write_text(str(packet[name]) + "\n", encoding="utf-8")
            if provider == "codex":
                model = art_job_files(job, facts["items"][iid], model)
        (job / "prompt.md").write_text(job_prompt(packet), encoding="utf-8")
        if packet.get("sealed_steward"):
            (job / "steward_decisions.sealed.md").write_text(str(packet["sealed_steward"]), encoding="utf-8")
        meta = dict(item=iid, provider=provider.capitalize(), unit=unit, at=now,
                    **({"effort": packet.get("effort")} if packet.get("effort") else {}),
                    **({"game": claimed_game} if claimed_game else {}))
        if provider == "gemini":
            from gemini_lane import pool_of
            meta.update(model=model, account=pool_of(model))
        LD._write(str(job / "run.json"), meta)
        try:
            import gemini_lane as GL
            import route_journal as RJ
            jmodel = model or (GL.DEFAULT_MODEL if provider == "gemini" else None)
            jacct = meta.get("account") or ("codex" if provider == "codex" else GL.pool_of(jmodel))
            RJ.safe_record_start(
                job=iid,
                kind=packet.get("kind") or ("gemini" if provider == "gemini" else "build"),
                machine=host,
                harness="agy" if provider == "gemini" else provider,
                provider=provider,
                model=jmodel,
                effort=packet.get("effort"),
                account=jacct,
                unit=unit,
                why_chosen=packet.get("route_reason") or "whole_jobs.run",
                climb_step=packet.get("climb_step") or 0,
                launch_source="whole_jobs",
                now=now,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"route_journal: whole_jobs start failed for {unit}: {exc}", file=sys.stderr)
        os.environ[ROUTE_ENV] = f"{iid}: {provider}"
        os.environ["RIMFLOW_SEAT"] = "BENCH"
        os.environ["RM_ROLE_UNIT"] = unit
        if claimed_game:
            import game_lock as GLOCK
            aimed = GLOCK.aim_env(claimed_game, dict(os.environ))
            aimed["RM_GAME_INSTANCE"] = str(claimed_game)
            aimed["RM_DRIVER_PID"] = str(os.getpid())
            gen = lock_info.get("generation") if isinstance(lock_info, dict) else None
            if gen is not None:
                aimed[GLOCK.GEN_ENV] = str(gen)
                aimed[GLOCK.GAME_ENV] = str(claimed_game)
                names = [n for n in aimed.get("WSLENV", "").split(":") if n]
                for name in (GLOCK.GEN_ENV, GLOCK.GAME_ENV, "RM_GAME_INSTANCE"):
                    if name not in names:
                        names.append(name)
                aimed["WSLENV"] = ":".join(names)
            for k, v in aimed.items():
                if os.environ.get(k) != v:
                    saved_game_env[k] = os.environ.get(k)
                    os.environ[k] = v
        runner = run_codex_job if provider == "codex" else run_gemini_job
        renewing = keep_lease(iid, lease_token, unit, provider)
        try:
            result = runner.run(str(job))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            result = dict(ok=False, state=str(exc), outcome="hang guard" if isinstance(exc, subprocess.TimeoutExpired) else "error")
    finally:
        if renewing is not None:     # stop, and let an in-flight renew land before the release below
            renewing.set()
            renewing.thread.join(CL.GIT_TIMEOUT_S)
        for k, prev in saved_game_env.items():
            if prev is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = prev
        if claimed_game:
            try:
                import game_lock as GLOCK
                GLOCK.release(claimed_game)
            except Exception as exc:  # noqa: BLE001 - process-keyed lock also clears on process exit
                print(f"whole_jobs: game_lock release failed for {claimed_game}: {exc}", file=sys.stderr)
        if lease_token:
            try:
                release_lease(iid, lease_token, unit, provider)
            except Exception as exc:  # noqa: BLE001
                print(f"whole_jobs: lease release failed for {unit}: {exc}", file=sys.stderr)
    detail = result.get("state") or str(result.get("run", ""))
    outcome = result.get("outcome")
    if not outcome:
        spend = LD._read(str(job / "spend.json"), {}) if provider == "codex" and not result["ok"] else {}
        if result["ok"]:
            outcome = "done"
        elif "hang guard" in detail or (isinstance(spend, dict) and spend.get("outcome") == "DEADLINE"):
            outcome = "hang guard"
        elif detail.startswith("stalled:"):
            outcome = "stalled"
        else:
            outcome = "error"
    done = job / "done.json"
    paths = outside_paths(job, host)
    if done.is_file():
        LD._write(str(done), dict(json.loads(done.read_text()), outside_paths=paths))
    return dict(state="whole_returned" if result["ok"] else "void", outside_paths=paths,
                outcome=outcome, result_path=str(done) if done.is_file() else str(job),
                reason=f"{provider.capitalize()} {outcome} in {job}: {LD._one(detail, 200)}")


def unit_reading():
    argv = ["systemctl", "--user", "show", "rm-codex-job-*", "rm-gemini-job-*", "--timestamp=unix",
            "-p", "Id,ActiveState,ExecMainStartTimestamp,ExecMainExitTimestamp,Description,ExecStart", "--no-pager"]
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
        command = re.search(r"\bcodex_lane\.py work --job (/.+?)\s+;", props.get("ExecStart", ""))
        legacy = any(script in description for script in ("run_codex_job.py", "run_gemini_job.py"))
        routed = bool(match and re.fullmatch(r"[a-f0-9]{32}", match[2]) and
                      (command or "codex_lane.py work" in description))
        if not (legacy or routed):
            continue
        start, end = (float(props[k][1:]) if props.get(k, "").startswith("@") else None
                      for k in ("ExecMainStartTimestamp", "ExecMainExitTimestamp"))
        active = props["ActiveState"] in run_host.LIVE_UNIT
        path = command[1] if routed and command else description.rsplit(" ", 1)[-1]
        out[name] = dict(active=active, at=start, ended=end, path=path)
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
        match = UNIT.fullmatch(name)
        if not (match and unit["active"] and unit["at"] and name not in seen):
            continue
        # During pickup, only the launcher folder exists. Its item.txt is a display label.
        path = unit.get("path")
        if path and not unit.get("ended") and re.fullmatch(r"[a-f0-9]{32}", match[2]):
            try:
                packet = json.loads((Path(path) / "job.json").read_text(encoding="utf-8"))
                iid = packet["item"]
                if not (packet.get("direct") and unit_of(packet) == name and isinstance(iid, str) and iid):
                    raise ValueError("launcher packet does not identify this routed job")
            except (OSError, ValueError, KeyError, TypeError) as exc:
                errors.append(f"{name}: {exc}")
            else:
                rows.append(dict(item=iid, provider=match[1].capitalize(), unit=name, at=unit["at"],
                                 ended=None, status="running", host=host))
            continue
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
    parser.add_argument("command", choices=("room", "send", "withdraw", "runs", "end", "pickup", "held", "read-result"))
    command = parser.parse_args().command
    packet = json.load(sys.stdin)
    if command == "room":
        result = local_room(packet["provider"])
    elif command == "runs":
        result = local_runs(local_host(), since=packet["since"])
    elif command == "end":
        result = CL.receive_routed_end(packet)
    elif command == "read-result":
        result = local_result_reading(result_path=packet.get("result_path"), job_dir=packet.get("job_dir"))
    elif command == "pickup":
        result = pickup(packet)
    elif command == "held":
        if local_host() != ARCH:
            parser.error("Archmagi owns the Workshop routing claims")
        result = {"held": route_holds(packet["items"])}
    elif command == "withdraw":
        if local_host() != ARCH:
            parser.error("Archmagi owns the Workshop send lock")
        result = CL.withdraw(packet["item"], why=packet.get("why") or "", dry_run=bool(packet.get("dry_run")))
    else:
        if local_host() != ARCH:
            parser.error("Archmagi owns the Workshop send lock")
        iid = packet.pop("item")
        result = CL.send(iid, routed=True, **packet)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
