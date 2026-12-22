#!/usr/bin/env python3
"""Decide the whole-job send, its claim, and the Maturation work reading offline."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import codex_lane as CL
import game_names
import handoff_record as HR
import list_dispatch as LD
import maturation_now as MN
import maturation_nonmod as MNM
import maturation_trend as MT
import model
import work_router as WR

ITEM = "RIMMANDRAKE_PROVE_WHOLE_JOB_ROUTE_CANARY"
NOW = 1796175000


def send_fixture(directory, replies):
    item = {"title": "Check the route", "effect": "cmd:git diff --check",
            "needs": "offline", "provider": "codex", "verdict": "fails"}
    assert not CL.eligible(item, CL.check_rx({}), NOW)[0]
    transports = []

    def remote(host, packet):
        transports.append((host, packet))
        assert LD.saved_status("state.json")["codex_lane"]["items"][ITEM]["state"] == "sent"
        return next(replies)

    def room(host, provider):
        assert provider == "codex"
        return dict(load=16 if host == WR.ARCH else 2, cores=14 if host == WR.ARCH else 18)

    fx = {"facts": lambda _: {"items": {ITEM: item}, "runs": {}},
          "whole_room": room, "whole_records": lambda: ([], {}),
          "codex_advice": lambda: {"state": "OK"},
          "codex_policy": lambda: ({"rev": 1}, None),
          "codex_remote_launch": remote,
          "codex_remote_read": lambda host, attempt: None}
    LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
    return item, fx, transports


def t_whole_send_uses_measured_room_and_ticket_order():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        item, fx, calls = send_fixture(directory, iter([(0, "", "rm-codex-job-proof")]))
        cfg = {"machine_load_per_core": 1}
        for change, phrase in [({"provider": "gemini"}, "ordered"), ({"off": "pipe off"}, "pipe off"),
                               ({"needs": "bridge"}, "offline")]:
            with patch.dict(item, change):
                reply = CL.send(ITEM, cfg=cfg, fx=fx, now=NOW, routed=True)
                assert reply["decision"] == "refused" and phrase in reply["why"], reply
        missing = "Codex CLI or Dispatch door is missing"
        no_codex = dict(fx, whole_room=lambda host, provider: {
            "load": 2, "cores": 18, "why": missing, "missing_provider": True,
        })
        reply = CL.send(ITEM, provider="codex", host=WR.STEVE, cfg=cfg, fx=no_codex, now=NOW, routed=True)
        assert reply["decision"] == "refused" and missing in reply["why"] and not calls, (reply, calls)
        assert not calls
        reply = CL.send(ITEM, cfg=cfg, fx=fx, now=NOW, routed=True)
        assert reply["decision"] == "queued" and reply["host"] == WR.STEVE, reply
        assert "confirms pickup" in reply["why"], reply
        assert "Guardian has room" in reply["why"], reply
        [(host, packet)] = calls
        assert host == WR.STEVE and packet["direct"] and packet["effect"] == item["effect"]

    import whole_jobs as WJ
    import control

    with tempfile.TemporaryDirectory() as directory, patch.object(control, "launch_unit") as launch, \
            patch.dict(os.environ, PATH=os.defpath, RM_POOL_FLOOR_GB="12", RM_TREECHECK_SLOTS="1"):
        Path(directory, "job.json").write_text(json.dumps(packet))
        launch.return_value = subprocess.CompletedProcess([], 0, "", "")
        assert CL.launch_work(ITEM, directory)[0] == 0
        args, spec = launch.call_args.args
        assert spec["unit"] == WJ.unit_of(packet)
        path = next((arg.removeprefix("--setenv=PATH=") for arg in args if arg.startswith("--setenv=PATH=")), "")
        assert str(Path.home() / ".local/bin") in path.split(os.pathsep), "the systemd service cannot find Codex"
        carried = {args[i + 1] for i, arg in enumerate(args) if arg == "--setenv"}
        assert {"RM_POOL_FLOOR_GB=12", "RM_TREECHECK_SLOTS=1"} <= carried, "the service lost the host settings"

    with tempfile.TemporaryDirectory() as directory, patch.object(WJ, "request") as request, \
            patch.object(WR, "ticket_is_published", return_value=True):
        brief = Path(directory, "brief.md")
        brief.write_text("Whole brief.\n")
        request.return_value = {"decision": "gemini_sent"}
        with patch.object(WJ, "local_host", return_value=WR.STEVE), contextlib.redirect_stdout(io.StringIO()):
            assert WR.main(["send", ITEM, "--provider", "gemini", "--brief", str(brief)]) == 0
        host, command, packet = request.call_args.args
        assert (host, command, packet["brief"], packet["provider"]) == (WR.ARCH, "send", "Whole brief.\n", "gemini")


def t_whole_job_disk_floor_reads_each_hosts_pool():
    import machine_line
    import scratch_clone as SC
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory:
        arch_root = Path(directory, "arch", "clones")
        steve_root = Path(directory, "steve", "clones")
        for root in (arch_root, steve_root):
            root.mkdir(parents=True)
        disks = {arch_root: 457 * 10**9, steve_root: 11_800_000_000}

        def disk_usage(path):
            return type("Usage", (), {"free": disks[Path(path)]})()

        def measure(host, provider):
            root = arch_root if host == WR.ARCH else steve_root
            floor = "" if host == WR.ARCH else "12"
            with patch.dict(os.environ, RM_POOL_ROOT=str(root), RM_POOL_FLOOR_GB=floor):
                return WJ.local_room(provider)

        def remote(host, command, packet):
            assert host == WR.STEVE and command == "room", (host, command, packet)
            return measure(host, packet["provider"])

        rules = Path(__file__).parent / "fixtures/settings/Utils/slot_rules.json"
        with patch.object(SC, "SLOT_RULES", rules), patch.object(SC.shutil, "disk_usage", side_effect=disk_usage), \
                patch.object(machine_line, "read_local", return_value={"load1": 2, "load5": 1, "cores": 14}), \
                patch.object(WR, "gemini_account", return_value=WJ.PR.value("signed in")), \
                patch.object(WJ, "local_host", return_value=WR.ARCH), patch.object(WJ, "request", side_effect=remote), \
                patch.object(LD, "switch_refuses", return_value=None):
            room = lambda host, provider: measure(host, provider) if host == WR.ARCH else WJ.read_room(host, provider)
            cfg = {"machine_load_per_core": 1}
            host, why = WJ.place(cfg, {}, "gemini", WR.STEVE, room)
            assert host is None and "11.8 GB" in why and "12 GB" in why, (host, why)
            assert str(steve_root) in why and "RM_POOL_FLOOR_GB" in why, why
            assert WJ.place(cfg, {}, "gemini", WR.ARCH, room)[0] == WR.ARCH
            disks.update({arch_root: 209 * 10**9, steve_root: 13 * 10**9})
            assert WJ.place(cfg, {}, "gemini", WR.STEVE, room)[0] == WR.STEVE
            host, why = WJ.place(cfg, {}, "gemini", WR.ARCH, room)
            assert host is None and str(arch_root) in why and "210 GB" in why and "slot_rules.json" in why, (host, why)


def t_an_uncertain_send_keeps_one_claim():
    import control
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None), \
            patch.dict(os.environ, RM_CONDUCTOR_LOG=str(Path(directory, "conductor.log"))):
        _, fx, calls = send_fixture(directory, iter([(75, "lost SSH reply", None), (75, "no room", None)]))
        cfg = {"machine_load_per_core": 1}
        send = lambda: CL.send(ITEM, cfg=cfg, fx=fx, now=NOW, routed=True)
        assert send()["decision"] == "queued"
        assert send()["decision"] == "refused" and len(calls) == 1
        fx["codex_remote_read"] = lambda host, attempt: {"alive": False, "why": "ended",
                                                          "result": {"state": "whole_returned"}}
        st = LD.saved_status("state.json")
        CL.step(cfg, st, {"items": {}, "runs": {}}, NOW + 20, dict(
            fx, codex_notice=lambda: None, gemini_available=lambda: False), True, (True, "open"))
        LD._write(str(Path(directory, "state.json")), st)
        send()
        assert len(calls) == 2 and calls[0][1]["attempt"] != calls[1][1]["attempt"]
        new = LD.saved_status("state.json")["codex_lane"]["items"][ITEM]
        assert "remote_result" not in new and "remote_alive" not in new, "a receipt belongs to one attempt"
    with patch.object(CL, "unit_alive", return_value=False), patch.object(control, "run_state") as status:
        status.return_value = {"state": "admitted"}
        reading = WJ.admitted_alive("rm-codex-job-proof")
        assert not reading.ok and "admitted" in reading.cause, reading
        status.return_value = {"state": "abandoned"}
        assert WJ.admitted_alive("rm-codex-job-proof").value is False
    with patch.object(CL, "unit_alive", return_value=None), \
            patch.object(control, "run_state", return_value={"state": "killed"}):
        reading = WJ.admitted_alive("rm-codex-job-proof")
        assert not reading.ok, reading


def t_routed_unit_and_fleet_folder_have_the_ticket_title():
    import control
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory, patch.object(control, "launch_unit") as launch:
        launch.return_value = subprocess.CompletedProcess([], 0, "", "")
        for provider in ("codex", "gemini"):
            attempt = ITEM + "-" + "a" * 32
            job = Path(directory, provider, attempt)
            job.mkdir(parents=True)
            packet = dict(item=ITEM, title="  Check the\n route  ", direct=True, provider=provider, attempt=attempt)
            (job / "job.json").write_text(json.dumps(packet))
            assert CL.launch_work(ITEM, str(job))[0] == 0
            args, spec = launch.call_args.args
            label = f"{ITEM} — Check the route"
            assert f"--description={label}" in args, args
            assert (job / "item.txt").read_text() == label + "\n"
            command = " ".join(args[args.index("--") + 1:])
            unit = spec["unit"]
            systemd = (f"Id={unit}.service\nActiveState=active\nExecMainStartTimestamp=@{NOW}\n"
                       f"ExecMainExitTimestamp=\nDescription={label}\nExecStart={{ argv[]={command} ; }}\n")
            with patch.object(WJ.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, systemd, "")):
                assert WJ.unit_reading()[unit] == dict(active=True, at=NOW, ended=None, path=str(job))
                reading = WJ.local_runs(WR.ARCH, roots=(Path(directory, "runner-jobs"),))
                assert reading["records"] == [dict(item=ITEM, provider=provider.capitalize(), unit=unit,
                                                   at=NOW, ended=None, status="running", host=WR.ARCH)], reading
                assert not reading["errors"], reading


def t_whole_jobs_appear_in_work_in_hand():
    import whole_jobs as WJ

    now = NOW
    systemd = ("Id=rm-gemini-job-outside_reviewer.service\nActiveState=active\n"
               f"ExecMainStartTimestamp=@{now - 4000}\nExecMainExitTimestamp=\n"
               "Description=[systemd-run] /usr/bin/bash /tmp/run_reviewer_evening.sh\n")
    with patch.object(WJ.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, systemd, "")):
        assert not WJ.unit_reading(), "the continuous reviewer has its own status source"
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for name, item in (("one", ITEM), ("two", ITEM + "_TWO"), ("ended", ITEM + "_ENDED")):
            job = root / name
            job.mkdir()
            (job / "item.txt").write_text(item + "\n")
        (root / "two" / "run.json").write_text(json.dumps(
            dict(item=ITEM + "_TWO", provider="Gemini", unit="rm-gemini-job-two", at=now-4000)))
        arch = WJ.local_runs(WR.ARCH, roots=(root,), units={
            "rm-codex-job-one": dict(active=True, at=now-4000),
            "rm-gemini-job-two": dict(active=True, at=now-4000),
            "rm-codex-job-ended": dict(active=False, at=now-4000, ended=now-900),
        })
        assert {r["provider"] for r in arch["records"]} == {"Codex", "Gemini"}, arch
        evs = [{"event": "file", "seat": "BENCH", "id": row["item"], "title": "Whole proof",
                "for": "BENCH", "kind": "task", "ts": model.stamp(now-5000)} for row in arch["records"]]
        with patch.object(WJ, "fleet_runs", return_value=(arch["records"], {WR.STEVE: "SSH unreadable"})):
            # The same ticket can also have a Workshop record. It counts once.
            lf = {"_evs": evs, "records": [arch["records"][0]], "errors": []}
            d = MN.trend(lf, [], now, True)
        # The ended job spans the last full-hour sample and finishes before now.
        assert d["worked"][-2:] == [3, 2], d["worked"][-2:]
        assert all(d["where"][item][1] == "worked" for item in (ITEM, ITEM + "_TWO")), d
        graph = MT.block(d)
        assert f"Codex on Archmagi · {ITEM}" in graph
        assert f"Gemini on Archmagi · {ITEM}_TWO" in graph
        assert "Guardian" in graph and "SSH unreadable" in graph
        cards = MNM.machines_html(MNM.machines(d, now))
        assert f"Codex whole job · {ITEM}" in cards and f"Gemini whole job · {ITEM}_TWO" in cards


def t_incidental_mod_mentions_do_not_hold_whole_jobs():
    import detached_helper
    import control
    import mod_work
    import mod_owner_hold
    import start_check
    import work_bundle
    import whole_jobs

    fish = "RIMMANDRAKE_DRAW_FISH_FRONT_AND_BACK"
    repair = "RIMMANDRAKE_FIX_ART_REFUSAL_LINKED_TO_FLOWWORKS"
    mod_home = "RIMMANDRAKE_FIX_MOD_WITH_EXPLICIT_HOME"
    mod_path = "RIMMANDRAKE_FIX_MOD_FROM_PIPELINE_HOME"
    mod_heading = "RIMMANDRAKE_FIX_MOD_WITH_SINGLE_HEADING"
    titles = {
        fish: "Draw front and back views of five creatures",
        repair: "The work router refused a creature art ticket as FlowWorks work",
        mod_home: "Fix a definition in the mod",
        mod_path: "Fix a definition from the Workshop queue",
        mod_heading: "FlowWorks: Fix a definition",
    }
    events = [dict(event="file", seat="BENCH", id=iid, title=title, kind="task", needs="offline",
                   ts=model.stamp(NOW - 100), **{"for": "BENCH"}) for iid, title in titles.items()]
    events.extend(dict(event="home", seat="BENCH", id=iid, home=home, group="fixture",
                       flag="LOOKS CURRENT", ts=model.stamp(NOW - 90))
                  for iid, home in ((mod_home, "mod:FlowWorks"), (mod_path, "pipeline:Workshop")))
    items = model.replay(events, strict=True).items
    with tempfile.TemporaryDirectory() as directory, patch.object(model, "ITEMS", directory), \
            patch.object(start_check, "read_items", return_value=items), \
            patch.object(mod_work, "mods", return_value={"FlowWorks"}), \
            patch.object(mod_owner_hold, "held", side_effect=lambda mod: {"said": "hold"} if mod == "FlowWorks" else None), \
            patch.object(LD, "_mods", return_value=["FlowWorks"]), \
            patch.object(LD, "load_now", return_value=whole_jobs.PR.value(2)), \
            patch.dict(os.environ, RM_CONTROL_DB=str(Path(directory, "control.db"))), \
            patch.object(LD, "_game_paused", return_value=(None, None)), \
            patch.object(LD, "_paused_class", return_value=(None, None)), patch.object(LD, "_paused", return_value=None), \
            patch.object(work_bundle, "all_bundles", return_value={}), \
            patch.object(detached_helper, "item_held", return_value=None):
        control.init()
        control.switch("mod:FlowWorks", True, "FlowWorks is off")
        Path(directory, fish + ".md").write_text("The old wait named FlowWorks. Draw the fish.")
        Path(directory, mod_path + ".md").write_text("Fix src/RimMandrake/FlowWorks/Defs/Thing.xml.")
        for iid in (fish, repair):
            facts = CL.hand_facts(iid, NOW)
            assert whole_jobs.refusal(facts, iid, "codex", NOW) is None, (iid, facts)
        Path(directory, mod_heading + ".md").write_text("Fix a definition.")
        for iid in (mod_home, mod_path, mod_heading):
            facts = CL.hand_facts(iid, NOW)
            why = whole_jobs.refusal(facts, iid, "codex", NOW)
            assert why and "HELD BY OWNER: FlowWorks" in why, (iid, why)


def t_routed_load_wait_survives_until_another_host_has_room():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        _, fx, calls = send_fixture(directory, iter([(0, "", "rm-codex-job-proof")]))
        available = set()
        fx["whole_room"] = lambda host, _: {"load": 13.9 if host in available else 15, "cores": 14}
        cfg = {"machine_load_per_core": 1}
        reply = CL.send(ITEM, cfg=cfg, fx=fx, now=NOW, routed=True)
        assert reply["decision"] == "queued" and "starts when" in reply["why"], reply
        assert not calls
        available.add(WR.STEVE)
        st = LD.saved_status("state.json")
        _, reads = CL.step(cfg, st, {"items": {}, "runs": {}}, NOW + 20, dict(
            fx, codex_notice=lambda: None, gemini_available=lambda: False), True, (True, "open"))
        assert [host for host, _ in calls] == [WR.STEVE], reads


def t_routed_load_rise_at_pickup_stays_queued():
    import whole_jobs as WJ

    item = {"title": "Route proof", "provider": "gemini", "needs": "offline"}
    facts = {"items": {ITEM: item}, "runs": {}}
    cfg = {"machine_load_per_core": 1}
    packet = dict(item=ITEM, title=item["title"], effect=None, provider="gemini",
                  attempt=ITEM + "-route", brief="", model="gemini-test")
    with patch.object(CL, "hand_facts", return_value=facts), patch.object(LD, "load_cfg", return_value=cfg), \
            patch.object(WJ, "local_host", return_value=WR.ARCH), \
            patch.object(WJ, "local_room", return_value={"load": 15.0, "cores": 14}):
        reply = WJ.run(packet)
        assert reply["state"] == "queued" and "1.07 per CPU (load 15, 14 CPUs)" in reply["reason"], reply


def t_routed_ends_wake_the_conductor_once():
    import re

    for host in (WR.ARCH, WR.STEVE):
        for state in ("done", "error", "void", "stalled", "killed", "hang guard"):
            with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
                    patch.dict(os.environ, RM_CONDUCTOR_LOG=str(Path(directory, "conductor.log"))):
                unit = "rm-gemini-job-123"
                systemd = {"killed": "signal/killed/15", "hang guard": "timeout/killed/15"}
                end = {"result": systemd[state], "ended_at": NOW} if state in systemd else {}
                location = f"journalctl --user -u {unit}" if end else "/jobs/123/done.json"
                result = None if end else dict(state="whole_returned", why="Gemini finished reading restart:BENCH",
                                               outcome=state,
                                               result_path=location)
                record = dict(state="sent", direct=True, whole=True, request={"provider": "gemini"},
                              at=NOW - 29, queued_at=NOW - 30, unit=unit, attempt=ITEM + "-123",
                              host=host if host == WR.STEVE else None, job=directory)
                if result:
                    LD._write(str(Path(directory, "result.json")), result)
                fx = {"codex_alive": lambda _: False, "gemini_available": lambda: False,
                      "whole_unit_end": lambda _: end,
                      "codex_remote_read": lambda h, a: {"alive": False, "result": result, "finished_at": NOW, "end": end},
                      "codex_notice": lambda: None, "codex_advice": lambda: {"state": "OK"},
                      "enabled": lambda: True, "end_check": lambda _: None}
                for clock in (NOW, NOW + 10):
                    st = {"codex_lane": {"items": {ITEM: dict(record)}}}
                    CL.step({}, st, {"items": {}, "runs": {}}, clock, fx, True, (True, "open"))
                log = Path(directory, "conductor.log")
                rows = log.read_text().splitlines() if log.exists() else []
                wake = [row for row in rows if re.match(
                    r"^20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9:]{8}Z — NEEDS CONDUCTOR", row)
                    and "restart:BENCH" not in row]
                assert len(wake) == 1, (host, state, wake)
                assert all(word in wake[0] for word in (ITEM, game_names.show_machine(host), state, location, unit)), wake


def t_routed_end_retries_an_unwritable_log():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory):
        log = Path(directory, "conductor.log")
        log.mkdir()
        unit = "rm-codex-job-log-retry"
        record = dict(state="sent", direct=True, whole=True, request={"provider": "codex"},
                      at=NOW - 1, queued_at=NOW - 2, unit=unit, attempt=ITEM + "-log-retry",
                      host=WR.STEVE, job=directory)
        result = dict(state="whole_returned", outcome="done", result_path="/jobs/log-retry/done.json")
        fx = {"codex_remote_read": lambda host, attempt: {"alive": False, "result": result},
              "gemini_available": lambda: False, "codex_notice": lambda: None,
              "codex_advice": lambda: {"state": "OK"}}
        state = {"codex_lane": {"items": {ITEM: record}}}
        facts = {"items": {}, "runs": {}}

        with patch.dict(os.environ, RM_CONDUCTOR_LOG=str(log)):
            CL.step({}, state, facts, NOW, fx, True, (True, "open"))
            assert CL.claim_refusal(ITEM, state["codex_lane"]), state
            LD._write(str(Path(directory, "state.json")), state)
            state = LD.saved_status("state.json")
            log.rmdir()
            for now in (NOW + 1, NOW + 2):
                CL.step({}, state, facts, now, fx, True, (True, "open"))

        assert state["codex_lane"]["items"][ITEM]["state"] == "whole_returned", state
        assert not CL.claim_refusal(ITEM, state["codex_lane"]), state
        assert log.is_file(), "the recovered log did not receive the wake"
        assert log.read_text().count(f"NEEDS CONDUCTOR (slender job ended) [{unit}] {ITEM}") == 1


def t_routed_showings_name_the_source_and_return_home():
    import run_codex_job
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ):
        root = Path(directory).resolve()
        showings = root / "SteveDesktop" / "showings"
        source = showings / "ember" / "pick.png"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"three embers")
        archive = root / "Archmagi" / "showings"
        job = root / "jobs"
        log = root / "ember.log"
        log.write_text("local render log")
        packet = dict(item=ITEM, provider="codex", title="Ember", effect=None, brief="",
                      attempt=ITEM + "-ember")

        def provider(job_dir):
            Path(job_dir, "result.json").write_text(f"Pick: `{source}` and data in `{log}`.")
            Path(job_dir, "done.json").write_text('{"ok": true}')
            return {"ok": True}

        with patch.object(CL, "hand_facts", return_value={"items": {ITEM: {}}, "runs": {}}), \
                patch.object(WJ, "refusal", return_value=None), \
                patch.object(WJ, "local_room", return_value={"load": 1, "cores": 14}), \
                patch.object(WJ, "local_host", return_value=WR.STEVE), patch.object(WJ, "SHOWINGS", showings), \
                patch.object(WJ, "job_root", return_value=job), patch.object(run_codex_job, "run", provider):
            result = WJ.run(packet)
        artifacts = result.get("outside_paths")
        assert artifacts and {row["host"] for row in artifacts} == {WR.STEVE}, result

        def transfer(host, path, target):
            assert host == WR.STEVE and path == str(source), (host, path)
            target.write_bytes(source.read_bytes())

        WJ.return_showings(artifacts, archive, transfer)
        home = archive / "ember" / "pick.png"
        assert home.is_file() and home.read_bytes() == source.read_bytes(), artifacts
        assert [row.get("home") for row in artifacts if row["path"] == str(source)] == [
            str(archive / "ember" / "pick.png")]

        # Transfer failure records copy_error and copy_retry=True without crashing, and clears them on recovery.
        failed_row = {"path": str(source), "host": WR.STEVE, "showing": "ember/retry.png", "source": str(source)}
        WJ.return_showings([failed_row], archive, lambda h, p, t: (_ for _ in ()).throw(OSError("SSH timed out")))
        assert "home" not in failed_row and "SSH timed out" in failed_row.get("copy_error", ""), failed_row
        assert failed_row.get("copy_retry") is True, failed_row
        WJ.return_showings([failed_row], archive, transfer)
        assert failed_row.get("home") == str(archive / "ember" / "retry.png"), failed_row
        assert "copy_error" not in failed_row and "copy_retry" not in failed_row, failed_row

        # Path escape and destination conflict record copy_error with copy_retry=False without overwriting.
        escape_row = {"path": "/showings/../escape.png", "host": WR.STEVE, "showing": "../escape.png",
                      "source": str(source)}
        conflict = archive / "ember" / "conflict.png"
        conflict.write_bytes(b"different existing bytes")
        conflict_row = {"path": str(source), "host": WR.STEVE, "showing": "ember/conflict.png", "source": str(source)}
        WJ.return_showings([escape_row, conflict_row], archive, transfer)
        assert escape_row.get("copy_error") and escape_row.get("copy_retry") is False and "home" not in escape_row
        assert conflict_row.get("copy_error") and conflict_row.get("copy_retry") is False and "home" not in conflict_row
        assert conflict.read_bytes() == b"different existing bytes"


def t_outside_citations_name_a_confirmed_machine():
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory:
        job = Path(directory)
        local, coordinator, missing = (job / name for name in ("local.md", "closure.txt", "missing.png"))
        local.write_text("worker output")
        (job / "result.json").write_text(f"Worker: `{local}`. Closure: `{coordinator}`. Also cited: `{missing}`.")
        artifacts = WJ.outside_paths(job, WR.STEVE)
        by_path = {row["path"]: row for row in artifacts}
        assert by_path[str(local)]["host"] == WR.STEVE
        assert by_path[str(coordinator)].get("host") is None, by_path[str(coordinator)]
        assert by_path[str(missing)].get("host") is None, by_path[str(missing)]
        closure_text = "Archmagi closure evidence"
        coordinator.write_text(closure_text)
        rec = dict(unit="rm-codex-job-citation", host=WR.STEVE)
        result = dict(outcome="done", result_path=str(job), outside_paths=artifacts)
        log = job / "conductor.log"
        settled = WJ.record_end(ITEM, rec, result, {}, NOW, path=log)
        by_path = {row["path"]: row for row in settled["outside_paths"]}
        assert by_path[str(coordinator)]["host"] == WR.ARCH, by_path[str(coordinator)]
        assert by_path[str(missing)].get("host") is None and by_path[str(missing)]["cited_on"] == WR.STEVE
        WJ.record_end(ITEM, rec, result, {}, NOW, path=log)
        assert log.is_file(), "the end notice missed the Conductor log"
        assert log.read_text().count(f"(slender job ended) [{rec['unit']}]") == 1
        assert coordinator.read_text() == closure_text
        assert not missing.exists(), "an unresolved citation became an output file"


def t_work_desktop_whole_job_needs_its_own_ready_receipt():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory):
        desktop = "Work Desktop"
        item, fx, calls = send_fixture(directory, iter([(0, "", "rm-gemini-job-proof")]))
        item["provider"] = "gemini"
        available = False
        fx["whole_room"] = lambda host, provider: (dict(load=2, cores=12) if available else
                                                   {"why": "worker has not confirmed whole-job pickup"})
        cfg = {"machine_load_per_core": 1}
        reply = CL.send(ITEM, provider="gemini", host=desktop, cfg=cfg, fx=fx, now=NOW, routed=True)
        assert reply["decision"] == "queued" and "worker has not confirmed" in reply["why"], reply
        assert not calls
        available = True
        st = LD.saved_status("state.json")
        CL.step(cfg, st, {"items": {}, "runs": {}}, NOW + 20, dict(
            fx, codex_notice=lambda: None, gemini_available=lambda: False), True, (True, "open"))
        assert [host for host, _ in calls] == [desktop], calls


def t_routed_claim_and_owned_files_return_together():
    import gemini_worker as GW
    import mod_work
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None), \
            patch.dict(os.environ, RM_CONDUCTOR_LOG=str(Path(directory, "conductor.log"))):
        _, fx, calls = send_fixture(directory, iter([(0, "", "rm-codex-job-proof")]))
        tracked = []
        fx["routed_files"] = lambda iid, paths, take: tracked.append((iid, paths, take))
        cfg = {"machine_load_per_core": 1}
        path = "design/specs/ember/one_page.md"
        brief = f"## Files owned by this job\n\n- `{path}`\n"
        reply = CL.send(ITEM, brief=brief, cfg=cfg, fx=fx, now=NOW, routed=True)
        assert tracked == [(ITEM, [path], True)], (reply, tracked)
        assert CL.claim_refusal(ITEM)
        assert len(calls) == 1
        cfg = {"machine_load_per_core": 1}
        st = LD.saved_status("state.json")
        fx["codex_remote_read"] = lambda h, a: {"alive": False,
                                                "result": {"state": "whole_returned", "why": "finished"}}
        CL.step(cfg, st, {"items": {}, "runs": {}}, NOW + 30, dict(
            fx, codex_notice=lambda: None, gemini_available=lambda: False), True, (True, "open"))
        assert tracked == [(ITEM, [path], True), (ITEM, [path], False)], tracked
        assert CL.claim_refusal(ITEM, st["codex_lane"]) is None

        # owned_paths reads both ticket prose and brief and refuses globs, traversals, or non-backticked lines.
        prose = "## Files owned by this job\n\n- `src/from_ticket.py`\n- `design/specs/ember/one_page.md`\n"
        with patch.object(mod_work, "prose_of", return_value=(prose, None)):
            assert WJ.owned_paths(ITEM, brief) == ["src/from_ticket.py", path]
            for bad in ("src/*.py", "../escape.py", "/abs/path.py", ".git/config", "./src/a.py"):
                try:
                    WJ.owned_paths(ITEM, f"## Files owned by this job\n- `{bad}`\n")
                except ValueError:
                    pass
                else:
                    raise AssertionError(f"owned_paths accepted non-exact path {bad!r}")
            try:
                WJ.owned_paths(ITEM, "## Files owned by this job\n- src/no_backticks.py\n")
            except ValueError:
                pass
            else:
                raise AssertionError("owned_paths accepted non-backticked bullet")

        # file_block_text and change_file_block publish the job's block and remove only that block on return.
        other = "# Work Router job OTHER_ITEM\nsrc/other.py\n# End Work Router job OTHER_ITEM\n"
        taken = WJ.file_block_text(other, ITEM, [path], True)
        assert other in taken and f"# Work Router job {ITEM}\n{path}\n# End Work Router job {ITEM}\n" in taken
        assert WJ.file_block_text(taken, ITEM, [path], False) == other

        repo = Path(directory, "repo")
        ho_path = repo / GW.HANDS_OFF_REL
        ho_path.parent.mkdir(parents=True)
        head_text = [other]
        ho_path.write_text(head_text[0], encoding="utf-8")
        published = []

        def fake_run(argv, **_kw):
            if argv[0] == "./sync":
                return subprocess.CompletedProcess(argv, 0, "", "")
            if argv[:2] == ("git", "show"):
                return subprocess.CompletedProcess(argv, 0, head_text[0], "")
            if argv[0] == "./publish":
                published.append(argv)
                head_text[0] = ho_path.read_text(encoding="utf-8")
                return subprocess.CompletedProcess(argv, 0, "PUBLISHED deadbeef\n", "")
            raise AssertionError(f"unexpected command: {argv}")

        with patch.object(LD, "REPO", str(repo)), patch.object(WJ.subprocess, "run", side_effect=fake_run):
            WJ.change_file_block(ITEM, [path], True)
            assert ho_path.read_text(encoding="utf-8") == taken
            assert len(published) == 1 and published[-1][-1] == GW.HANDS_OFF_REL
            try:
                WJ.change_file_block("CONFLICT_ITEM", [path], True)
            except OSError as exc:
                assert path in str(exc), exc
            else:
                raise AssertionError("change_file_block allowed a conflicting file take")
            WJ.change_file_block(ITEM, [path], False)
            assert ho_path.read_text(encoding="utf-8") == other
            assert len(published) == 2 and published[-1][-1] == GW.HANDS_OFF_REL


def t_remote_pickup_rechecks_archmagi_authority():
    import gemini_lane as GL
    import whole_jobs as WJ

    item = {"title": "Waiting to pick up", "provider": "gemini"}
    packet = dict(item=ITEM, title=item["title"], provider="gemini", attempt=ITEM + "-late",
                  brief="", effect=None, model="gemini-4-neon-high", route_protocol=1)
    with tempfile.TemporaryDirectory() as directory, patch.object(WJ, "job_root", return_value=Path(directory)), \
            patch.object(CL, "hand_facts", return_value={"items": {ITEM: item}, "runs": {}}), \
            patch.object(WJ, "local_host", return_value=WR.STEVE), \
            patch.object(WJ, "local_room", return_value={"load": 2, "cores": 18}), \
            patch.object(WJ, "request", return_value={"why": "Archmagi says OFF item: routed item"}) as authority:
        import run_gemini_job
        with patch.object(run_gemini_job, "run", return_value={"ok": True}):
            reply = WJ.run(packet)
        assert reply["state"] == "queued" and "Archmagi says OFF" in reply["reason"], reply
        assert authority.call_args.args[:2] == (WR.ARCH, "pickup")
        assert not list(Path(directory).iterdir()), reply

        # An unreadable Archmagi pickup reply also keeps the job queued instead of voiding or starting.
        authority.side_effect = OSError("SSH timed out")
        with patch.object(run_gemini_job, "run", return_value={"ok": True}) as runner:
            reply = WJ.run(packet)
        assert reply["state"] == "queued" and "COULD NOT LOOK" in reply["reason"] and not runner.called, reply

    # Coordinator pickup authority rechecks claim identity, ticket gates, and provider account permission.
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(WJ, "local_host", return_value=WR.ARCH), \
            patch.object(WJ.time, "time", return_value=NOW):
        sent = {"state": "sent", "attempt": packet["attempt"], "host": WR.STEVE,
                "request": {"provider": "gemini", "model": "gemini-4-neon-high"}}
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {ITEM: sent}}})
        claim = dict(item=ITEM, provider="gemini", model="gemini-4-neon-high",
                     attempt=packet["attempt"], host=WR.STEVE)
        assert WJ.pickup(dict(claim, attempt=ITEM + "-other"))["why"] == "the coordinator did not confirm this claim"
        assert WJ.pickup(dict(claim, host=WR.ARCH))["why"] == "the coordinator did not confirm this claim"

        with patch.object(CL, "hand_facts", return_value={"items": {ITEM: dict(item, off="pipe off")}, "runs": {}}):
            assert WJ.pickup(claim) == {"why": "pipe off"}

        exhausted = {GL.POOL: {"source": "MEASURED", "week_pct_left": 0.0,
                               "week_resets_at": WR.AP.iso(NOW + 36000), "stale": False}}
        with patch.object(CL, "hand_facts", return_value={"items": {ITEM: item}, "runs": {}}), \
                patch.object(GL, "read_augur_pools", return_value=exhausted):
            reply = WJ.pickup(claim)
            assert reply["why"] and "0% weekly allowance left" in reply["why"], reply

        codex_sent = {"state": "sent", "attempt": ITEM + "-cx", "host": WR.STEVE, "request": {"provider": "codex"}}
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {ITEM: codex_sent}}})
        codex_claim = dict(item=ITEM, provider="codex", model=None, attempt=ITEM + "-cx", host=WR.STEVE)
        with patch.object(CL, "hand_facts", return_value={"items": {ITEM: {"title": "T", "provider": "codex"}}, "runs": {}}), \
                patch.object(CL, "read_advice", return_value={"state": "LINE", "why": "at leave line"}):
            reply = WJ.pickup(codex_claim)
            assert reply["why"] and "leave line" in reply["why"], reply


def t_unreceived_remote_send_retries_the_same_attempt():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        _, fx, calls = send_fixture(directory, iter([(75, "transport dropped", None), (0, "", "rm-codex-job-proof")]))
        cfg = {"machine_load_per_core": 1}
        first = CL.send(ITEM, cfg=cfg, fx=fx, now=NOW, routed=True)
        fx["codex_remote_read"] = lambda h, a: {"alive": None, "missing": True}
        state = LD.saved_status("state.json")
        CL.step(cfg, state, {"items": {}, "runs": {}}, NOW + 20, dict(
            fx, codex_notice=lambda: None, gemini_available=lambda: False), True, (True, "open"))
        assert len(calls) == 2, calls
        assert calls[0] == calls[1], calls
        assert calls[1][1]["attempt"] == first["attempt"], (first, calls)


def t_routed_start_regions_preserve_gates():
    from concurrent.futures import ThreadPoolExecutor
    from itertools import product

    ticket_states = {
        "open": {}, "held": {"held": "held by owner"}, "off": {"off": "pipe off"},
        "parked": {"blocked": True}, "claimed": {"claimed": True},
        "busy": {}, "closed": {},
    }
    loads = {"room": 13.9, "line": 14, "over": 15, "unreadable": None, "unreachable": None}
    cfg = {"machine_load_per_core": 1}
    covered = set()
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        lane = Path(directory, "state.json")
        LD._write(str(lane), {"codex_lane": {"items": {}}})
        for status, host, provider, meter, load_state, same_order in product(
            ticket_states, (WR.ARCH, WR.STEVE), ("codex", "gemini"), ("OK", "LINE", "BLIND"), loads, (True, False)
        ):
            calls = []
            order = provider if same_order else "claude"
            items = {} if status == "closed" else {ITEM: dict(ticket_states[status], title="Item", provider=order)}
            facts = {"items": items, "runs": {ITEM: {"live": True}} if status == "busy" else {}}

            def launch(*args):
                calls.append(args)
                return (0, "", "rm-job-test")

            def machine(name, lane_provider):
                assert (name, lane_provider) == (host, provider)
                if load_state == "unreachable":
                    raise OSError("the machine did not answer")
                return {"load": loads[load_state], "cores": 14}

            options = dict(facts=lambda _: facts, whole_room=machine, whole_records=lambda: ([], {}),
                           codex_advice=lambda: {"state": meter}, codex_policy=lambda: ({"rev": 1}, None),
                           codex_remote_launch=launch, codex_launch=launch)
            reply = CL.send(ITEM, provider=provider, host=host, cfg=cfg, fx=options, now=NOW, routed=True)
            accepted = status == "open" and same_order
            starts = accepted and load_state == "room" and (meter == "OK" or provider == "gemini")
            region = status, host, provider, meter, load_state, same_order
            assert (reply["decision"], len(calls)) == ("queued" if accepted else "refused", int(starts)), (region, reply)
            if accepted and load_state == "unreachable" and (provider != "codex" or meter == "OK"):
                assert "machine did not answer" in reply["why"], reply
            if accepted:
                LD._write(str(lane), {"codex_lane": {"items": {}}})
            covered.add(region)
        assert len(covered) == 7 * 2 * 2 * 3 * 5 * 2

        _, options, calls = send_fixture(directory, iter([(0, "", "rm-job-test")]))
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(lambda _: CL.send(ITEM, cfg=cfg, fx=options, now=NOW, routed=True), range(2)))
        assert sorted(r["decision"] for r in replies) == ["queued", "refused"] and len(calls) == 1, replies


def t_a_satisfied_route_reaches_no_provider():
    import run_codex_job
    import whole_jobs as WJ

    effect = "cmd:confirmed by the acceptance check"
    item = {"title": "Check already passed", "provider": "codex", "effect": effect}
    packet = dict(item=ITEM, title=item["title"], provider="codex", attempt=ITEM + "-met",
                  brief="", effect=effect)
    with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ), \
            patch.object(WJ, "job_root", return_value=Path(directory)), \
            patch.object(CL, "hand_facts", return_value={"items": {ITEM: item}, "runs": {}}), \
            patch.object(WJ, "local_host", return_value=WR.ARCH), \
            patch.object(WJ, "local_room", return_value={"load": 2, "cores": 14}), \
            patch.object(CL, "run_check", return_value=("holds", "confirmed")), \
            patch.object(run_codex_job, "run", return_value={"ok": True}) as provider:
        result = WJ.run(packet)
        assert not provider.called and "outcome check already holds" in result["reason"], result


def t_ended_route_retries_a_showing_after_transport_recovers():
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.dict(os.environ, RM_CONDUCTOR_LOG=str(Path(directory, "conductor.log"))):
        attempt = ITEM + "-showing"
        record = dict(state="sent", direct=True, whole=True, request={"provider": "codex"},
                      at=NOW, queued_at=NOW, unit="rm-codex-job-showing", attempt=attempt, host=WR.STEVE,
                      job=directory)
        result = dict(state="whole_returned", why="finished", result_path="/jobs/done.json",
                      outside_paths=[{"path": "/showings/pick.png", "host": WR.STEVE, "showing": "pick.png"}])
        fx = {"codex_remote_read": lambda h, a: {"alive": False, "result": result},
              "gemini_available": lambda: False, "codex_notice": lambda: None,
              "codex_advice": lambda: {"state": "OK"}}
        st = {"codex_lane": {"items": {ITEM: record}}}
        attempts = []

        def transfer(paths):
            attempts.append(True)
            if len(attempts) == 1:
                paths[0].update(copy_error="SSH timed out", copy_retry=True)
            else:
                paths[0].pop("copy_error")
                paths[0].pop("copy_retry")
                paths[0]["home"] = "/arch/showings/pick.png"

        with patch.object(WJ, "return_showings", transfer):
            CL.step({}, st, {"items": {}, "runs": {}}, NOW + 1, fx, True, (True, "open"))
            assert CL.claim_refusal(ITEM, st["codex_lane"]) is None
            LD._write(str(Path(directory, "state.json")), st)
            st = LD.saved_status("state.json")
            CL.step({}, st, {"items": {}, "runs": {}}, NOW + 3, fx, True, (True, "open"))
        assert len(attempts) == 2, attempts
        assert st["codex_lane"]["items"][ITEM]["outside_paths"][0]["home"] == "/arch/showings/pick.png"


def t_codex_deadline_is_a_hang_guard_result():
    import run_codex_job
    import whole_jobs as WJ

    packet = dict(item=ITEM, title="Deadline", effect=None, provider="codex",
                  attempt=ITEM + "-deadline", brief="")
    with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ), \
            patch.object(WJ, "job_root", return_value=Path(directory)), \
            patch.object(WJ, "local_host", return_value=WR.ARCH), \
            patch.object(WJ, "local_room", return_value={"load": 2, "cores": 14}), \
            patch.object(CL, "hand_facts", return_value={"items": {ITEM: {"title": "Deadline"}}, "runs": {}}):
        def deadline(job_dir):
            Path(job_dir, "spend.json").write_text('{"outcome":"DEADLINE","kind":"no_answer_in_time"}')
            return {"ok": False, "run": "Codex no_answer_in_time (DEADLINE)"}

        with patch.object(run_codex_job, "run", deadline):
            result = WJ.run(packet)
        assert result["outcome"] == "hang guard", result


def t_a_clone_error_returns_a_job_location():
    import whole_jobs as WJ

    packet = dict(item=ITEM, title="Clone error", effect=None, provider="codex",
                  attempt=ITEM + "-clone", brief="")
    with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ), \
            patch.object(WJ, "job_root", return_value=Path(directory)), \
            patch.object(WJ, "local_host", return_value=WR.ARCH), \
            patch.object(WJ, "local_room", return_value={"load": 2, "cores": 14}), \
            patch.object(CL, "hand_facts", return_value={"items": {ITEM: {"title": "Clone error"}}, "runs": {}}), \
            patch.object(CL, "make_clone", side_effect=OSError("clone pool storage vanished")):
        result = WJ.run(packet)
        assert (result["state"], result["outcome"]) == ("void", "error"), result
        assert Path(result["result_path"]) == Path(directory, "clone"), result
        assert "clone pool storage vanished" in result["reason"], result


def t_work_desktop_transport_keeps_its_cause():
    import gemini_lane as GL

    failure = OSError("Work Desktop repository door is offline")
    with patch.object(GL.subprocess, "run", side_effect=failure):
        reply = GL.desktop_read(GL.WORK_DESKTOP, ITEM + "-receipt")
    assert reply and reply["alive"] is None and str(failure) in reply["why"], reply


def t_blind_lane_reading_names_the_cause_and_keeps_claims():
    def unreadable_advice():
        raise OSError("Codex advice could not be opened")

    claimed = {"state": "queued", "direct": True}
    state = {"codex_lane": {"items": {ITEM: claimed}}}
    facts = {"items": {ITEM: {}, "RIMMANDRAKE_OTHER_TICKET": {}}}
    fx = {"codex_notice": lambda: None, "codex_advice": unreadable_advice}
    offered, [row] = CL.step({}, state, facts, NOW, fx, True, (True, "open"))
    assert row["decision"] == "blind" and "OSError" in row["why"], row
    assert "Codex advice could not be opened" in row["why"], row
    assert set(offered["items"]) == {"RIMMANDRAKE_OTHER_TICKET"} and claimed["state"] == "queued"


def t_agy_claude_whole_job_takes_bridge_on_archmagi_only():
    import gemini_lane as GL
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        item = {"title": "Bridge proof", "effect": "cmd:git diff --check",
                "needs": "bridge", "provider": None, "verdict": "fails"}
        launched = []

        def local_launch(iid, job_dir):
            launched.append((iid, json.loads(Path(job_dir, "job.json").read_text())))
            return 0, "", "rm-gemini-job-bridge"

        room_hosts = []

        def room(host, provider):
            room_hosts.append((host, provider))
            return {"load": 2, "cores": 14}

        fx = {"facts": lambda _: {"items": {ITEM: item}, "runs": {}},
              "whole_room": room, "whole_records": lambda: ([], {}),
              "codex_launch": local_launch, "codex_remote_launch": lambda *a: (_ for _ in ()).throw(AssertionError("bridge went remote"))}
        cfg = {"machine_load_per_core": 1}

        # Non-Archmagi host, gemini- model, and codex stay refused for bridge work.
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
        for kwargs in (
            dict(provider="codex"),
            dict(provider="gemini", model="gemini-4-neon-high"),
            dict(provider="gemini", model="claude-opus-5-5-high", host=WR.STEVE),
            dict(provider="gemini", model="claude-opus-5-5-high", host=GL.WORK_DESKTOP),
            dict(provider="gemini", model="claude-opus"),
            dict(provider="gemini", model="gemini-pro-orchestrator"),
        ):
            reply = CL.send(ITEM, cfg=cfg, fx=fx, now=NOW, routed=True, **kwargs)
            assert reply["decision"] == "refused", (kwargs, reply)
        assert not launched

        # Exhausted agy gemini pool does not block agy claude+gpt; exhausted agy claude+gpt does.
        closed_claude = {
            GL.POOL: {"source": "MEASURED", "week_pct_left": 70.0, "week_resets_at": WR.AP.iso(NOW + 36000), "stale": False},
            GL.CLAUDE_POOL: {"source": "MEASURED", "week_pct_left": 0.0, "week_resets_at": WR.AP.iso(NOW + 36000), "stale": False},
        }
        reply = CL.send(ITEM, provider="gemini", model="claude-opus-5-5-high", cfg=cfg,
                        fx=dict(fx, agy_pools=lambda _: closed_claude), now=NOW, routed=True)
        assert reply["decision"] == "queued" and GL.CLAUDE_POOL in reply["why"] and not launched, reply

        # Short 5-hour agy claude+gpt pool waits (queues), never fails or falls back.
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
        short_5h_claude = {
            GL.POOL: {"source": "MEASURED", "week_pct_left": 0.0, "week_resets_at": WR.AP.iso(NOW + 36000), "stale": False},
            GL.CLAUDE_POOL: {"source": "MEASURED", "week_pct_left": 96.0, "week_resets_at": WR.AP.iso(NOW + 36000),
                             "session_pct_left": 20.0, "session_resets_at": WR.AP.iso(NOW + 3600), "stale": False},
        }
        reply = CL.send(ITEM, provider="gemini", model="claude-opus-5-5-high", cfg=cfg,
                        fx=dict(fx, agy_pools=lambda _: short_5h_claude), now=NOW, routed=True)
        assert reply["decision"] == "queued" and "5-hour" in reply["why"] and not launched, reply

        # Reset and verify open claude+gpt with sufficient 5-hour remainder and exhausted gemini pool admits on Archmagi only.
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
        open_claude = {
            GL.POOL: {"source": "MEASURED", "week_pct_left": 0.0, "week_resets_at": WR.AP.iso(NOW + 36000), "stale": False},
            GL.CLAUDE_POOL: {"source": "MEASURED", "week_pct_left": 96.0, "week_resets_at": WR.AP.iso(NOW + 36000),
                             "session_pct_left": 97.0, "session_resets_at": WR.AP.iso(NOW + 18000), "stale": False},
        }
        reply = CL.send(ITEM, provider="gemini", model="claude-opus-5-5-high", cfg=cfg,
                        fx=dict(fx, agy_pools=lambda _: open_claude), now=NOW, routed=True)
        assert reply["decision"] == "queued" and reply["host"] == WR.ARCH, reply
        assert len(launched) == 1 and room_hosts == [(WR.ARCH, "gemini")], (launched, room_hosts)
        _, packet = launched[0]
        assert packet["model"] == "claude-opus-5-5-high" and packet["account"] == GL.CLAUDE_POOL, packet

        # Pickup authority on Archmagi re-admits the bridge packet with its claude- model when 5-hour pool is open,
        # and waits when the 5-hour pool is short.
        with patch.object(WJ, "local_host", return_value=WR.ARCH), \
                patch.object(CL, "hand_facts", return_value={"items": {ITEM: item}, "runs": {}}), \
                patch.object(GL, "read_augur_pools", return_value=open_claude):
            claim = dict(item=ITEM, provider="gemini", model="claude-opus-5-5-high",
                         attempt=packet["attempt"], host=WR.ARCH)
            assert WJ.pickup(claim) == {"why": None}, WJ.pickup(claim)
        with patch.object(WJ, "local_host", return_value=WR.ARCH), \
                patch.object(CL, "hand_facts", return_value={"items": {ITEM: item}, "runs": {}}), \
                patch.object(GL, "read_augur_pools", return_value=short_5h_claude):
            claim = dict(item=ITEM, provider="gemini", model="claude-opus-5-5-high",
                         attempt=packet["attempt"], host=WR.ARCH)
            assert "5-hour" in (WJ.pickup(claim).get("why") or ""), WJ.pickup(claim)


def t_a_mod_build_never_goes_to_the_work_desktop():
    """RIMMANDRAKE_FIX_HANDED_BACK_GEMINI_BUILD_STILL_READS_LIVE: a Stage 3 build that the Maturation tick sends names
    its mod (build_mod). The route never places it on the Work Desktop, even when that machine has the most room:
    measured 2026-12-06, the UtilityCreatures and GimmeSomeSlack builds went to the Work Desktop (their tickets have
    no home, so mod_work read no mod), and the worker handed both back unworked ("asks for a live game")."""
    import whole_jobs as WJ

    room_of = {WR.ARCH: dict(load=8, cores=14), WR.STEVE: dict(load=16, cores=18),
               WJ.WORK_DESKTOP: dict(load=1, cores=12)}
    room = lambda host, provider: dict(room_of[host])
    cfg = {"machine_load_per_core": 1}
    with patch.object(LD, "switch_refuses", return_value=None):
        assert WJ.place(cfg, {}, "gemini", room=room)[0] == WJ.WORK_DESKTOP, "the fixture must favour the Work Desktop"
        host, why = WJ.place(cfg, {}, "gemini", room=room, build_mod="UtilityCreatures")
        assert host == WR.ARCH, (host, why)
        host, why = WJ.place(cfg, {}, "gemini", WJ.WORK_DESKTOP, room, build_mod="UtilityCreatures")
        assert host is None and "offline pipeline work" in why, (host, why)

    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        item, fx, calls = send_fixture(directory, iter([(0, "", "rm-gemini-job-proof")]))
        item["provider"] = "gemini"
        fx["whole_room"] = room
        local = []
        fx["codex_launch"] = lambda iid, job_dir: local.append(iid) or (0, "", "rm-gemini-job-local")
        pinned = CL.send(ITEM, provider="gemini", host=WJ.WORK_DESKTOP, cfg=cfg, fx=fx, now=NOW,
                         routed=True, build_mod="UtilityCreatures")
        assert pinned["decision"] == "queued" and "offline pipeline work" in pinned["why"], pinned
        assert LD.saved_status("state.json")["codex_lane"]["items"][ITEM]["state"] == "queued"
        assert not local and not calls, (local, calls)

        # Start with an empty lane for the independent unpinned send.
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
        reply = CL.send(ITEM, provider="gemini", cfg=cfg, fx=fx, now=NOW, routed=True, build_mod="UtilityCreatures")
        assert reply["decision"] == "queued" and reply["host"] == WR.ARCH and local == [ITEM], (reply, local)
        assert LD.saved_status("state.json")["codex_lane"]["items"][ITEM]["request"]["build_mod"] == "UtilityCreatures"
        assert not calls, "the build went to a remote machine: %r" % (calls,)


def t_a_work_desktop_hand_back_reads_never_started():
    """A void Work Desktop receipt with no start time is a hand-back before pickup: the lane record says never_started,
    so the Maturation tick spends no try on it (CLAUDE.md, no trial is spent by a run that never started)."""
    import gemini_lane as GL

    for receipt, never in (({"state": "void", "ended_at": NOW, "why": "asks for a live game"}, True),
                           ({"state": "void", "started_at": NOW - 60, "ended_at": NOW, "why": "agy died"}, False)):
        attempt = ITEM + "-0123456789abcdef0123456789abcdef"
        body = json.dumps(dict(receipt, attempt=attempt))

        def git(argv, **_kw):
            return subprocess.CompletedProcess(argv, 0, body if "show" in argv else "", "")

        with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
                patch.object(GL.subprocess, "run", side_effect=git), \
                patch.dict(os.environ, RM_CONDUCTOR_LOG=str(Path(directory, "conductor.log"))):
            record = dict(state="sent", direct=True, whole=True, request={"provider": "gemini"},
                          at=NOW - 29, queued_at=NOW - 30, unit=None, attempt=attempt,
                          host=GL.WORK_DESKTOP, job=directory)
            st = {"codex_lane": {"items": {ITEM: record}}}
            fx = {"gemini_available": lambda: False, "codex_notice": lambda: None,
                  "codex_advice": lambda: {"state": "OK"}}
            CL.step({}, st, {"items": {}, "runs": {}}, NOW + 10, fx, True, (True, "open"))
            rec = st["codex_lane"]["items"][ITEM]
            assert rec["state"] == "whole_returned" and rec["outcome"] == "void", rec
            assert bool(rec.get("never_started")) is never, (receipt, rec)


def t_a_done_mod_build_end_is_quiet():
    """RIMMANDRAKE_QUIET_DONE_STAGE_THREE_GEMINI_BUILD_END: a Gemini or Codex job with request.build_mod set (such as a
    tick-sent Stage 3 build) that ends done with no copy error on an open ticket writes no NEEDS CONDUCTOR line and is
    classed quiet; a copy error, a non-done status, or a done open-ticket job without build_mod still alerts and reads."""
    import whole_jobs as WJ

    for provider, host, mod in (("gemini", WR.ARCH, "UtilityCreatures"), ("codex", WR.STEVE, "FlowWorks")):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory, "conductor.log")
            classes = Path(directory, "run_end_classes.jsonl")
            journal = Path(directory, "handoffs.jsonl")
            unit = f"rm-{provider}-job-build-{mod.lower()}"
            rec = dict(unit=unit, host=host, request={"provider": provider, "build_mod": mod})
            result = dict(outcome="done", result_path=f"/jobs/{unit}/done.json", outside_paths=[])
            with patch.dict(os.environ, RM_RUN_END_CLASS_FILE=str(classes), RM_HANDOFF_JOURNAL=str(journal)):
                ended = WJ.record_end(ITEM, rec, result, {}, NOW, path=log)
                assert ended["outcome"] == "done", ended
                log_text = log.read_text(encoding="utf-8") if log.exists() else ""
                assert "NEEDS CONDUCTOR" not in log_text, (provider, host, log_text)
                rows = [json.loads(line) for line in classes.read_text(encoding="utf-8").splitlines() if line.strip()]
                assert len(rows) == 1 and rows[0]["class"] == "quiet" and rows[0]["delivered"] is False, rows
                assert mod in " ".join(rows[0]["reasons"]), rows
                # A second reconciliation call for the same unit still writes no alert and no duplicate class row.
                WJ.record_end(ITEM, rec, result, {}, NOW, path=log)
                log_text_again = log.read_text(encoding="utf-8") if log.exists() else ""
                assert "NEEDS CONDUCTOR" not in log_text_again, log_text_again
                rows_again = [json.loads(line) for line in classes.read_text(encoding="utf-8").splitlines() if line.strip()]
                assert len(rows_again) == 1, rows_again

    # End-to-end via codex_lane.step on a tick-sent Stage 3 Gemini build.
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory):
        log = Path(directory, "conductor.log")
        classes = Path(directory, "run_end_classes.jsonl")
        journal = Path(directory, "handoffs.jsonl")
        unit = "rm-gemini-job-stage3"
        result = dict(state="whole_returned", outcome="done", why="Stage 3 done", result_path="/jobs/s3/done.json")
        LD._write(str(Path(directory, "result.json")), result)
        record = dict(state="sent", direct=True, whole=True,
                      request={"provider": "gemini", "build_mod": "UtilityCreatures"},
                      at=NOW - 20, queued_at=NOW - 30, unit=unit, attempt=ITEM + "-s3",
                      host=None, job=directory)
        st = {"codex_lane": {"items": {ITEM: record}}}
        fx = {"codex_alive": lambda _: False, "gemini_available": lambda: False,
              "whole_unit_end": lambda _: {}, "codex_notice": lambda: None,
              "codex_advice": lambda: {"state": "OK"}, "enabled": lambda: True, "end_check": lambda _: None}
        with patch.dict(os.environ, RM_CONDUCTOR_LOG=str(log), RM_RUN_END_CLASS_FILE=str(classes),
                        RM_HANDOFF_JOURNAL=str(journal)):
            CL.step({}, st, {"items": {}, "runs": {}}, NOW, fx, True, (True, "open"))
        assert st["codex_lane"]["items"][ITEM]["state"] == "whole_returned", st
        assert "NEEDS CONDUCTOR" not in (log.read_text(encoding="utf-8") if log.exists() else "")
        rows = [json.loads(line) for line in classes.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(rows) == 1 and rows[0]["class"] == "quiet" and rows[0]["delivered"] is False, rows

    # A done build_mod job with a copy error still writes NEEDS CONDUCTOR and classes read.
    with tempfile.TemporaryDirectory() as directory:
        log = Path(directory, "conductor.log")
        classes = Path(directory, "run_end_classes.jsonl")
        journal = Path(directory, "handoffs.jsonl")
        unit = "rm-gemini-job-copyerr"
        rec = dict(unit=unit, host=WR.STEVE, request={"provider": "gemini", "build_mod": "UtilityCreatures"})
        bad_artifact = {"path": "/showings/../escape.png", "host": WR.STEVE,
                        "showing": "../escape.png", "source": "/showings/bad.png"}
        result = dict(outcome="done", result_path="/jobs/copyerr/done.json", outside_paths=[bad_artifact])
        with patch.dict(os.environ, RM_RUN_END_CLASS_FILE=str(classes), RM_HANDOFF_JOURNAL=str(journal)):
            WJ.record_end(ITEM, rec, result, {}, NOW, path=log)
        log_text = log.read_text(encoding="utf-8")
        assert f"NEEDS CONDUCTOR (slender job ended) [{unit}]" in log_text and "could not be copied" in log_text, log_text
        rows = [json.loads(line) for line in classes.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(rows) == 1 and rows[0]["class"] == "read" and rows[0]["delivered"] is True, rows

    # A non-done build_mod job and a done non-build_mod open-ticket job still alert and class read.
    for tag, request_d, status_v in (
        ("err", {"provider": "gemini", "build_mod": "UtilityCreatures"}, "error"),
        ("void", {"provider": "codex", "build_mod": "FlowWorks"}, "void"),
        ("plain", {"provider": "gemini"}, "done"),
    ):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory, "conductor.log")
            classes = Path(directory, "run_end_classes.jsonl")
            journal = Path(directory, "handoffs.jsonl")
            unit = f"rm-gemini-job-{tag}"
            rec = dict(unit=unit, host=WR.ARCH, request=request_d)
            result = dict(outcome=status_v, result_path=f"/jobs/{tag}/done.json", outside_paths=[])
            with patch.dict(os.environ, RM_RUN_END_CLASS_FILE=str(classes), RM_HANDOFF_JOURNAL=str(journal)):
                WJ.record_end(ITEM, rec, result, {}, NOW, path=log)
            log_text = log.read_text(encoding="utf-8")
            assert f"NEEDS CONDUCTOR (slender job ended) [{unit}]" in log_text, (tag, log_text)
            rows = [json.loads(line) for line in classes.read_text(encoding="utf-8").splitlines() if line.strip()]
            assert len(rows) == 1 and rows[0]["class"] == "read" and rows[0]["delivered"] is True, (tag, rows)


def t_a_direct_ticket_job_end_reaches_the_conductor():
    """A Codex or Gemini job that ends done on an open DIRECT ticket writes its NEEDS CONDUCTOR line even when the
    whole_jobs writer is live (its hand-off record goes to nobody): a direct line's end is the Conductor's job.
    MEASURED in window C (design/specs/2026-12-04-conductor-review/remeasure_week.md): the Codex job on the direct ticket
    RIMMANDRAKE_FIX_DIRECTSUN_BAR_SOURCE_NAMES_NO_FILE landed its fix on 2026-12-10 and wrote no line; the ticket stood
    open two days. The same end on a task ticket stays silent, as the live writer rules; a kind that cannot be read
    writes the line."""
    import whole_jobs as WJ
    import handoff_record as HR

    for kind, told in (("direct", True), ("task", False), (None, True)):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory, "conductor.log")
            ledger = Path(directory, "events.jsonl")
            events = ""
            if kind is not None:
                event = {"event": "file", "seat": "BENCH", "id": ITEM, "title": "Route proof",
                         "for": "BENCH", "kind": kind, "ts": model.stamp(NOW - 100)}
                events = json.dumps(event) + "\n"
            ledger.write_text(events, encoding="utf-8")
            unit = "rm-codex-job-direct-%s" % kind
            rec = dict(unit=unit, host=WR.ARCH, request={"provider": "codex"})
            result = dict(outcome="done", result_path=f"/jobs/{unit}/done.json", outside_paths=[])
            with patch.dict(os.environ, RM_RUN_END_CLASS_FILE=str(Path(directory, "c.jsonl")),
                            RM_HANDOFF_JOURNAL=str(Path(directory, "h.jsonl")), RIMFLOW_LEDGER=str(ledger)), \
                    patch.object(HR, "old_line_owed", return_value=False), \
                    patch.object(HR, "ledger_state", return_value="open"), \
                    patch.object(model, "EVENTS", str(ledger)):
                WJ.record_end(ITEM, rec, result, {}, NOW, path=log)
            text = log.read_text(encoding="utf-8") if log.exists() else ""
            assert (f"NEEDS CONDUCTOR (slender job ended) [{unit}]" in text) == told, (kind, text)


def t_a_mod_build_offline_fixer_takes_non_live_needs():
    """RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_THIRTEEN: a Maturation tick offline fixer/holder run
    names its mod (build_mod) and closes non-live road-back items offline (needs in offline/deploy/harvest/owner;
    Pyrelands' RIMMANDRAKE_WORD_FIRE_START_MARK_SHOWS_RAW_CAUSE_IDS had needs=deploy). Whole-job admission admits
    those non-live needs when build_mod is set across send, dispatch_queued, pickup, run, and host_start, while still
    refusing non-offline needs without build_mod and still refusing live-game needs (game-up, non-agy-claude bridge)
    even with build_mod."""
    import whole_jobs as WJ

    for provider in ("gemini", "codex"):
        for need in ("offline", "deploy", "harvest", "owner"):
            facts = {"items": {ITEM: {"title": "Road-back fix", "needs": need}}, "runs": {}}
            assert WJ.refusal(facts, ITEM, provider, NOW, build_mod="Pyrelands") is None, (provider, need)
            if need != "offline":
                why = WJ.refusal(facts, ITEM, provider, NOW)
                assert why and f"this item needs {need}" in why, (provider, need, why)
        for live_need in ("game-up", "bridge"):
            facts = {"items": {ITEM: {"title": "Live fix", "needs": live_need}}, "runs": {}}
            why = WJ.refusal(facts, ITEM, provider, NOW, model="gemini-4-neon-high", build_mod="Pyrelands")
            assert why and f"this item needs {live_need}" in why, (provider, live_need, why)

    # Full send -> dispatch_queued -> pickup -> run -> host_start path with needs=deploy and build_mod="Pyrelands".
    room_of = {WR.ARCH: dict(load=2, cores=14), WR.STEVE: dict(load=12, cores=18),
               WJ.WORK_DESKTOP: dict(load=1, cores=12)}
    room = lambda host, provider: dict(room_of[host])
    cfg = {"machine_load_per_core": 1}
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        item = {"title": "Ignition raw cause ids", "needs": "deploy", "provider": None}
        local_launches = []
        fx = {"facts": lambda _: {"items": {ITEM: item}, "runs": {}},
              "whole_room": room, "whole_records": lambda: ([], {}),
              "codex_launch": lambda iid, job_dir: local_launches.append((iid, job_dir)) or (0, "", "rm-gemini-job-dep"),
              "codex_remote_launch": lambda *a: (_ for _ in ()).throw(AssertionError("unexpected remote launch"))}
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})

        # Without build_mod, needs=deploy stays refused.
        refused = CL.send(ITEM, provider="gemini", cfg=cfg, fx=fx, now=NOW, routed=True)
        assert refused["decision"] == "refused" and "this item needs deploy" in refused["why"], refused
        assert not local_launches

        # With build_mod, send queues and dispatches onto Archmagi (never Work Desktop).
        sent = CL.send(ITEM, provider="gemini", cfg=cfg, fx=fx, now=NOW, routed=True, build_mod="Pyrelands")
        assert sent["decision"] == "queued" and sent["host"] == WR.ARCH, sent
        assert len(local_launches) == 1, local_launches
        packet = json.loads(Path(local_launches[0][1], "job.json").read_text(encoding="utf-8"))
        assert packet.get("build_mod") == "Pyrelands", packet

        # dispatch_queued on a queued build_mod needs=deploy item also passes refusal.
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
        local_launches.clear()
        st_q = {"codex_lane": {"items": {}}}
        CL.queue_routed(st_q["codex_lane"], ITEM, "gemini", None, None, NOW, build_mod="Pyrelands")
        CL.dispatch_queued(cfg, st_q["codex_lane"], ITEM, {"items": {ITEM: item}, "runs": {}}, NOW,
                           dict(fx, persist_lane=lambda: None))
        assert st_q["codex_lane"]["items"][ITEM]["state"] == "sent", st_q["codex_lane"]["items"][ITEM]

        # pickup authority on Archmagi re-admits the sent build_mod needs=deploy packet.
        import gemini_lane as GL
        open_pools = {GL.POOL: {"source": "MEASURED", "week_pct_left": 90.0,
                                "week_resets_at": WR.AP.iso(NOW + 36000), "stale": False}}
        sent_rec = dict(state="sent", attempt=packet["attempt"], host=WR.ARCH,
                        request={"provider": "gemini", "model": packet.get("model"), "build_mod": "Pyrelands"})
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {ITEM: sent_rec}}})
        claim = dict(item=ITEM, provider="gemini", model=packet.get("model"),
                     attempt=packet["attempt"], host=WR.ARCH, build_mod="Pyrelands")
        with patch.object(WJ, "local_host", return_value=WR.ARCH), \
                patch.object(CL, "hand_facts", return_value={"items": {ITEM: item}, "runs": {}}), \
                patch.object(GL, "read_augur_pools", return_value=open_pools):
            assert WJ.pickup(claim) == {"why": None}, WJ.pickup(claim)

            # run passes refusal and pickup, stopping only at the planted local overload (never a needs refusal).
            with patch.object(LD, "load_cfg", return_value=cfg), \
                    patch.object(WJ, "local_room", return_value={"load": 15.0, "cores": 14}):
                run_reply = WJ.run(dict(packet, route_protocol=1))
            assert run_reply["state"] == "queued" and "this item needs deploy" not in run_reply["reason"], run_reply
            assert "1.07 per CPU" in run_reply["reason"], run_reply

        # host_start on a remote host also passes mod_facts/refusal/place with build_mod for needs=deploy.
        host_dir = Path(directory, "host_job")
        host_pkt = dict(packet, attempt=ITEM + "-host01")
        with patch.object(CL, "host_job", return_value=str(host_dir)), \
                patch.object(CL, "hand_facts", return_value={"items": {ITEM: item}, "runs": {}}), \
                patch.object(LD, "load_cfg", return_value=cfg), \
                patch.object(WJ, "local_host", return_value=WR.STEVE), \
                patch.object(WJ, "local_room", return_value={"load": 2.0, "cores": 18}), \
                patch.object(CL, "launch_work", return_value=(0, "started", "rm-gemini-job-host01")):
            receipt = CL.host_start(host_pkt["attempt"], host_pkt)
        assert not receipt.get("refused") and receipt.get("unit") == "rm-gemini-job-host01", receipt


def t_an_end_reads_the_result_on_the_jobs_host():
    """Guard against reporting NOT READ or another host's result when RESULT.md is remote."""
    import job_result as JR
    import run_end_wake as RW
    import whole_jobs as WJ
    from selftest_job_result import BASE_LINES

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        remote = root / "remote"
        remote.mkdir()
        raw = "\n".join(BASE_LINES).replace("SUMMARY: Jobs check their result template and end steps read fields without refusing.",
                                             "SUMMARY: SteveDesktop result reached the Conductor.")
        (remote / "RESULT.md").write_text(raw)
        packet = {"result_path": str(remote / "done.json"), "job_dir": str(remote)}
        reply = {"fields": JR.read_for_end(**packet), "form": JR.end_reading(**packet), "text": raw}
        assert reply["form"].startswith("RESULT FORM: OK"), reply

        # The exact same path on the coordinator exists, but is the wrong host's file.
        local = root / "RESULT.md"
        local.write_text(raw.replace("STATUS: DONE", "STATUS: BLOCKED").replace(
            "SteveDesktop result reached the Conductor.", "WRONG HOST RESULT"))
        rec = dict(unit="rm-codex-job-host-result", host=WJ.STEVE, job=str(root),
                   request={"provider": "codex", "wake_on_end": True})
        result = dict(outcome="done", result_path=str(root / "done.json"))
        with patch.object(WJ, "local_host", return_value=WJ.ARCH), \
                patch.object(WJ, "request", return_value=reply) as transport, \
                patch.object(WJ, "ticket_kind", return_value="direct"), \
                patch.object(RW, "post") as wake:
            ended = WJ.record_end(ITEM, rec, result, {}, NOW, path=root / "conductor.log")
        text = (root / "conductor.log").read_text()
        assert "STATUS: DONE" in text and "SUMMARY: SteveDesktop result reached the Conductor." in text, text
        assert "WRONG HOST RESULT" not in text and "RESULT FORM: NOT READ" not in text, text
        transport.assert_called_once_with(WJ.STEVE, "read-result", {"result_path": result["result_path"],
                                                                  "job_dir": rec["job"]})
        assert ended["handoff"]["result_fields"] == reply["fields"], ended
        assert ended["handoff"]["result_form"] == reply["form"], ended["handoff"]["result_form"]
        assert JR.parse_evidence(ended["handoff"]["evidence"]) == reply["fields"], ended
        assert wake.call_args.kwargs["report"]["text"] == raw, wake.call_args
        # Exercise the actual remote command handler, without network or live state.
        command = subprocess.run([sys.executable, str(Path(WJ.__file__)), "read-result"],
                                 input=json.dumps(packet), capture_output=True, text=True, check=True)
        assert json.loads(command.stdout) == reply, command.stdout


def t_a_local_end_reads_without_ssh():
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "RESULT.md").write_text("STATUS: LEFT OPEN\nSUMMARY: A local result was read.\n")
        rec = dict(unit="rm-codex-job-local-result", host=WJ.ARCH, job=directory,
                   request={"provider": "codex"})
        with patch.object(WJ, "local_host", return_value=WJ.ARCH), \
                patch.object(WJ, "request", side_effect=AssertionError("local read used SSH")), \
                patch.object(WJ, "ticket_kind", return_value="direct"):
            ended = WJ.record_end(ITEM, rec, {}, {}, NOW, path=root / "conductor.log")
        text = (root / "conductor.log").read_text()
        assert "STATUS: LEFT OPEN" in text and "SUMMARY: A local result was read." in text, text
        assert "faults" in ended["handoff"]["result_form"], ended
        (root / "RESULT.md").unlink()
        with patch.object(WJ, "local_host", return_value=WJ.ARCH), \
                patch.object(WJ, "request", side_effect=AssertionError("local read used SSH")):
            missing = WJ.result_reading(WJ.ARCH, job_dir=directory)
        assert "RESULT FORM: NOT READ" in missing["form"] and missing["text"] == "", missing
        assert missing["fields"]["STATUS"] == "COULD NOT LOOK", missing


def t_an_unread_remote_end_never_uses_a_local_result():
    import whole_jobs as WJ

    for failure in (OSError("SSH unavailable"), subprocess.TimeoutExpired("ssh", 30)):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "RESULT.md").write_text("STATUS: DONE\nSUMMARY: WRONG HOST RESULT\n")
            rec = dict(unit="rm-codex-job-unread-result", host=WJ.STEVE, job=directory,
                       request={"provider": "codex"})
            with patch.object(WJ, "local_host", return_value=WJ.ARCH), \
                    patch.object(WJ, "request", side_effect=failure), \
                    patch.object(WJ, "ticket_kind", return_value="direct"):
                ended = WJ.record_end(ITEM, rec, {}, {}, NOW, path=root / "conductor.log")
            text = (root / "conductor.log").read_text()
            assert "WRONG HOST RESULT" not in text and "RESULT FORM: NOT READ" in text, text
            assert "Guardian" in text and str(failure) in text, text
            assert ended["handoff"]["result_fields"]["STATUS"] == "COULD NOT LOOK", ended


def t_a_local_or_unread_end_keeps_its_reading():
    t_a_local_end_reads_without_ssh()
    t_an_unread_remote_end_never_uses_a_local_result()


def t_a_whole_job_takes_and_releases_its_ledger_lease():
    """RIMMANDRAKE_LEASE_CODEX_JOBS_AND_PASS_A_RELAUNCHED_SUCCESSOR_UNIT: whole_jobs.run takes a ledger lease under
    its own unit (RM_ROLE_UNIT=rm-codex-job-... / rm-gemini-job-...) before starting the provider so the close/start
    guard of 8e55d8829b sees the whole job as the live holder, refuses rival runs, lets the job itself close without
    warning, releases the lease in finally when the item stays open, leaves a closed item closed without an extra
    release, and re-queues without starting the provider when another worker already holds a live lease."""
    import model as LM
    import run_codex_job
    import run_gemini_job
    import whole_jobs as WJ

    cli = str(Path(WJ.__file__).resolve().parent / "cli.py")

    def run_cli(ledger_env, *argv, role_unit=""):
        e = dict(ledger_env)
        e.pop("RM_ROLE_UNIT", None)
        if role_unit:
            e["RM_ROLE_UNIT"] = role_unit
        return subprocess.run([sys.executable, cli, *argv], cwd=LD.REPO, env=e,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)

    def read_ledger(ledger):
        saved = LM.EVENTS
        try:
            LM.EVENTS = ledger
            return LM.read()
        finally:
            LM.EVENTS = saved

    for provider, runner_mod in (("codex", run_codex_job), ("gemini", run_gemini_job)):
        # Case 1: whole job leaves item open -> takes lease while running (rival refused), releases on exit.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger = str(root / "ledger" / "events.jsonl")
            items_dir = str(root / "items")
            gitfix = str(root / "gitfixture.json")
            Path(items_dir).mkdir(parents=True)
            Path(gitfix).write_text(json.dumps({"ref": "origin/main", "head": "f" * 40, "commits": []}))
            base_env = {
                "RIMFLOW_LEDGER": ledger,
                "RIMFLOW_ITEMS": items_dir,
                "RIMFLOW_GITINDEX": gitfix,
                "RIMFLOW_PROBE": "no-reading",
                "RIMFLOW_SEAT": "BENCH",
                "RM_DISPATCHER_STATE": str(root / "dispatcher"),
            }
            with patch.dict(os.environ, base_env):
                r = run_cli(os.environ, "file", ITEM, "--for", "BENCH", "--title", f"{provider} lease test",
                            "--seat", "BENCH")
                assert r.returncode == 0, (r.stdout, r.stderr)
                packet = dict(item=ITEM, title=f"{provider} lease test", effect=None, provider=provider,
                              attempt=f"{ITEM}-{provider}open1234", brief="")
                expected_unit = WJ.unit_of(packet)
                observed = {}

                def fake_open_runner(job_dir):
                    w = LM.replay(read_ledger(ledger))
                    it = w.items[ITEM]
                    observed["state"] = it.state
                    observed["lease"] = dict(it.lease or {})
                    observed["status"] = LM.lease_status(it, LM.epoch_now())
                    rival = run_cli(os.environ, "close", ITEM, "--no-code", "rival close", "--seat", "BENCH",
                                    role_unit="rm-detached-bench-rival-probe")
                    observed["rival_rc"] = rival.returncode
                    observed["rival_err"] = rival.stderr
                    rival_start = run_cli(os.environ, "start", ITEM, "--seat", "BENCH",
                                          role_unit="rm-detached-bench-rival-probe")
                    observed["rival_start_rc"] = rival_start.returncode
                    return {"ok": False, "state": "error", "run": "left open"}

                with patch.object(WJ, "job_root", return_value=root / "jobs"), \
                        patch.object(WJ, "local_host", return_value=WR.ARCH), \
                        patch.object(WJ, "local_room", return_value={"load": 2, "cores": 14}), \
                        patch.object(CL, "hand_facts", return_value={"items": {ITEM: {"title": "Lease"}}, "runs": {}}), \
                        patch.object(runner_mod, "run", fake_open_runner):
                    res = WJ.run(packet)
                assert res["state"] == "void", res
                assert observed["state"] == "doing" and observed["status"] == "live", observed
                assert observed["lease"].get("role_unit") == expected_unit, observed
                assert observed["rival_rc"] != 0 and expected_unit in observed["rival_err"] and "--despite-lease" in observed["rival_err"], observed
                assert observed["rival_start_rc"] != 0, observed
                # Released in finally because the job left the item open.
                after = LM.replay(read_ledger(ledger)).items[ITEM]
                assert LM.lease_status(after, LM.epoch_now()) == "released", after.lease

                # A provider exception must also free the ticket for the next worker.
                retry = dict(packet, attempt=f"{ITEM}-{provider}error123")

                def failing_runner(job_dir):
                    held = LM.replay(read_ledger(ledger)).items[ITEM]
                    assert LM.lease_status(held, LM.epoch_now()) == "live", held.lease
                    assert held.lease["role_unit"] == WJ.unit_of(retry), held.lease
                    raise OSError("provider output unavailable")

                with patch.object(WJ, "job_root", return_value=root / "jobs"), \
                        patch.object(WJ, "local_host", return_value=WR.ARCH), \
                        patch.object(WJ, "local_room", return_value={"load": 2, "cores": 14}), \
                        patch.object(CL, "hand_facts", return_value={"items": {ITEM: {"title": "Lease"}}, "runs": {}}), \
                        patch.object(runner_mod, "run", failing_runner):
                    failed = WJ.run(retry)
                assert failed["outcome"] == "error" and "provider output unavailable" in failed["reason"], failed
                after_error = LM.replay(read_ledger(ledger)).items[ITEM]
                assert LM.lease_status(after_error, LM.epoch_now()) == "released", after_error.lease

        # Case 2: whole job closes the item itself -> own close passes cleanly, no extra release after close.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ledger = str(root / "ledger" / "events.jsonl")
            items_dir = str(root / "items")
            gitfix = str(root / "gitfixture.json")
            Path(items_dir).mkdir(parents=True)
            Path(gitfix).write_text(json.dumps({"ref": "origin/main", "head": "f" * 40, "commits": []}))
            base_env = {
                "RIMFLOW_LEDGER": ledger,
                "RIMFLOW_ITEMS": items_dir,
                "RIMFLOW_GITINDEX": gitfix,
                "RIMFLOW_PROBE": "no-reading",
                "RIMFLOW_SEAT": "BENCH",
                "RM_DISPATCHER_STATE": str(root / "dispatcher"),
            }
            with patch.dict(os.environ, base_env):
                r = run_cli(os.environ, "file", ITEM, "--for", "BENCH", "--title", f"{provider} close test",
                            "--seat", "BENCH")
                assert r.returncode == 0, (r.stdout, r.stderr)
                packet = dict(item=ITEM, title=f"{provider} close test", effect=None, provider=provider,
                              attempt=f"{ITEM}-{provider}close123", brief="")
                expected_unit = WJ.unit_of(packet)
                close_res = {}

                def fake_close_runner(job_dir):
                    own = run_cli(os.environ, "close", ITEM, "--no-code", "job finished it", "--seat", "BENCH",
                                  role_unit=os.environ.get("RM_ROLE_UNIT", ""))
                    close_res["rc"] = own.returncode
                    close_res["err"] = own.stderr
                    return {"ok": True, "state": "done", "run": "ok"}

                with patch.object(WJ, "job_root", return_value=root / "jobs"), \
                        patch.object(WJ, "local_host", return_value=WR.ARCH), \
                        patch.object(WJ, "local_room", return_value={"load": 2, "cores": 14}), \
                        patch.object(CL, "hand_facts", return_value={"items": {ITEM: {"title": "Lease"}}, "runs": {}}), \
                        patch.object(runner_mod, "run", fake_close_runner):
                    res = WJ.run(packet)
                assert res["state"] == "whole_returned", res
                assert close_res["rc"] == 0 and "WARNING" not in close_res["err"], close_res
                evs = read_ledger(ledger)
                assert LM.replay(evs).items[ITEM].state == "done"
                assert not [e for e in evs if e.get("event") == "lease" and e.get("action") == "release"], evs

    # Case 3: item already leased by another worker at claim_lease -> re-queues without calling provider,
    # and releases any game lock claimed before claim_lease.
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        ledger = str(root / "ledger" / "events.jsonl")
        items_dir = str(root / "items")
        gitfix = str(root / "gitfixture.json")
        Path(items_dir).mkdir(parents=True)
        Path(gitfix).write_text(json.dumps({"ref": "origin/main", "head": "f" * 40, "commits": []}))
        base_env = {
            "RIMFLOW_LEDGER": ledger,
            "RIMFLOW_ITEMS": items_dir,
            "RIMFLOW_GITINDEX": gitfix,
            "RIMFLOW_PROBE": "no-reading",
            "RIMFLOW_SEAT": "BENCH",
            "RM_DISPATCHER_STATE": str(root / "dispatcher"),
        }
        with patch.dict(os.environ, base_env):
            assert run_cli(os.environ, "file", ITEM, "--for", "BENCH", "--title", "contested", "--seat", "BENCH").returncode == 0
            assert run_cli(os.environ, "claim", ITEM, "--seat", "BENCH",
                           role_unit="rm-detached-bench-existing-holder").returncode == 0
            packet = dict(item=ITEM, title="contested", effect=None, provider="codex",
                          attempt=f"{ITEM}-contested1", brief="")
            called = []
            with patch.object(WJ, "job_root", return_value=root / "jobs"), \
                    patch.object(WJ, "local_host", return_value=WR.ARCH), \
                    patch.object(WJ, "local_room", return_value={"load": 2, "cores": 14}), \
                    patch.object(CL, "hand_facts", return_value={"items": {ITEM: {"title": "Contested"}}, "runs": {}}), \
                    patch.object(run_codex_job, "run", lambda j: called.append(j)):
                res = WJ.run(packet)
            assert res["state"] == "queued" and "live lease" in res["reason"], res
            assert not called, "provider must not start when another worker holds a live lease"

            import game_lock as GLOCK
            claimed_games, released_games = [], []
            game_packet = dict(item=ITEM, title="contested bridge", effect=None, provider="gemini",
                               model="claude-opus-5-5-high", game="a",
                               attempt=f"{ITEM}-contestedgame1", brief="")
            with patch.object(WJ, "job_root", return_value=root / "jobs"), \
                    patch.object(WJ, "local_host", return_value=WR.ARCH), \
                    patch.object(WJ, "local_room", return_value={"load": 2, "cores": 14}), \
                    patch.object(CL, "hand_facts",
                                 return_value={"items": {ITEM: {"title": "Contested", "needs": "bridge"}}, "runs": {}}), \
                    patch.object(GLOCK, "claim",
                                 side_effect=lambda g, purpose, seat="BENCH": claimed_games.append(g) or (
                                     0, {"game": g, "generation": 1, "line": f"{g} claimed"})), \
                    patch.object(GLOCK, "release",
                                 side_effect=lambda g: released_games.append(g) or (0, f"{g} released")), \
                    patch.object(run_gemini_job, "run", lambda j: called.append(j)):
                game_res = WJ.run(game_packet)
            assert game_res["state"] == "queued" and "live lease" in game_res["reason"], game_res
            assert claimed_games == ["a"] and released_games == ["a"], (claimed_games, released_games)
            assert not called, "provider must not start when another worker holds a live lease"


@contextlib.contextmanager
def ordered_send_fixture():
    """Real ledger projection, holds and control decisions; no transport or provider starts."""
    import control as C
    import detached_helper as DH
    import mod_work as MW
    import start_check as SC
    import work_bundle as WB
    import whole_jobs as WJ
    import gemini_lane as GL

    events = [dict(event="file", seat="BENCH", id=ITEM, title="Fix ModA", kind="task", needs="offline",
                   ts=model.stamp(NOW - 100), **{"for": "BENCH"}),
              dict(event="home", seat="BENCH", id=ITEM, home="mod:ModA", group="fixture",
                   flag="LOOKS CURRENT", ts=model.stamp(NOW - 90))]
    items = model.replay(events, strict=True).items
    with tempfile.TemporaryDirectory() as directory, contextlib.ExitStack() as stack:
        root = Path(directory)
        env = {"RM_CONTROL_DB": str(root / "control.db"), "RM_CONTROL_SNAPSHOT": "",
               "RM_OWNER_HOLD_FILE": "", "RM_ROLE_UNIT": "", "RIMFLOW_SEAT": "BENCH", "AGENT_SEAT": "BENCH",
               # control.own_unit reads RM_DETACHED_UNIT before RM_ROLE_UNIT: inside a detached run the run's own unit
               # hid the packet's unit and check_stops raised Stopped (red in every detached run, 2026-12-16)
               "RM_DETACHED_UNIT": ""}
        stack.enter_context(patch.dict(os.environ, env))
        C.init()
        for obj, name, value in ((model, "ITEMS", directory), (SC, "read_items", items),
                                 (MW, "mods", {"ModA"}), (LD, "_mods", ["ModA"]),
                                 (LD, "sdir", directory), (LD, "load_cfg", {"machine_load_per_core": 1}),
                                 (LD, "load_now", WJ.PR.value(2)), (LD, "_paused", None),
                                 (LD, "_game_paused", (None, None)), (LD, "_paused_class", (None, None)),
                                 (WB, "all_bundles", {}), (DH, "item_held", None),
                                 (WR, "ticket_is_published", True), (WJ, "local_host", WR.ARCH),
                                 (WJ, "owned_paths", []), (GL, "pool_room_refusal", None)):
            if callable(getattr(obj, name)):
                stack.enter_context(patch.object(obj, name, return_value=value))
            else:
                stack.enter_context(patch.object(obj, name, value))
        packets = []
        fx = {"whole_room": lambda h, p: dict(load=2, cores=18), "whole_records": lambda: ([], {}),
              "codex_advice": lambda: {"state": "OK"}, "codex_policy": lambda: ({"rev": 1}, None),
              "codex_remote_launch": lambda h, p: (packets.append(dict(p, host=h)) or (0, "", WJ.unit_of(p))),
              "agy_pools": lambda now: {}, "control_db": env["RM_CONTROL_DB"]}
        original_send = CL.send
        stack.enter_context(patch.object(CL, "send", side_effect=lambda *a, **kw: original_send(*a, **kw, fx=fx)))
        C.switch("mod:ModA", True, "wait for saved maps")
        yield C, packets, fx, root


def _send_ordered_cli(provider="codex", ordered=True, dry=False, host=WR.STEVE):
    args = ["send", ITEM, "--provider", provider, "--host", host]
    if ordered:
        args += ["--ordered-fix", "Conductor: repair the saved maps"]
    if dry:
        args += ["--dry-run"]
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = WR.main(args)
    return code, json.loads(out.getvalue())


def t_hand_send_carries_ordered_fix_past_temporary_stop():
    import whole_jobs as WJ
    for provider in ("codex", "gemini"):
        with ordered_send_fixture() as (C, packets, fx, root):
            code, reply = _send_ordered_cli(provider, dry=True)
            assert code == 0 and reply["decision"] == "admissible", reply
            assert not packets
            fx["whole_room"] = lambda h, p: dict(load=100, cores=18)
            code, reply = _send_ordered_cli(provider)
            assert code == 0 and reply["decision"] == "queued", reply
            assert not packets, "a busy host keeps the request queued"
            st = LD.saved_status("state.json")
            fx["whole_room"] = lambda h, p: dict(load=2, cores=18)
            tick_facts = CL.hand_facts(ITEM, NOW)
            assert tick_facts["items"][ITEM]["off"], tick_facts
            CL.step({"machine_load_per_core": 1}, st, tick_facts, NOW,
                    dict(fx, codex_notice=lambda: None, gemini_available=lambda: False), True, (True, "open"))
            packet, = packets
            order = {"why": "Conductor: repair the saved maps", "by": "conductor"}
            assert packet["ordered_fix"] == order, packet
            assert LD.saved_status("state.json")["codex_lane"]["items"][ITEM]["request"]["ordered_fix"] == order
            job = root / "job"
            job.mkdir()
            (job / "job.json").write_text(json.dumps(packet))
            admitted = []
            def launch(args, spec, **kw):
                answer = C.admit(spec)
                assert answer["ok"], answer
                admitted.append(spec)
                return subprocess.CompletedProcess([], 0, "", "")
            with patch.object(C, "launch_unit", side_effect=launch):
                assert CL.launch_work(ITEM, str(job))[0] == 0
            assert admitted[0]["ordered_fix"] == order, admitted
            import fresh_read_beside as FRB
            with patch.dict(os.environ, RM_ROLE_UNIT=WJ.unit_of(packet)), \
                    patch.object(FRB, "_mod_of_rel", return_value="ModA"):
                gate = FRB.check_stops(["src/RimMandrake/ModA/code.py"])
                assert gate["order"]["why"] == order["why"], gate
            with C.read() as db:
                got = C.gate_order(db, ["ModA"], env={"RM_ROLE_UNIT": WJ.unit_of(packet)})
                assert got and got["why"] == order["why"] and got["by"] == "conductor", got
            assert C.blocked_with_order({"family": "card_look", "mod": "ModA"}, "card_look",
                                        env={"RM_ROLE_UNIT": WJ.unit_of(packet)}) is None
            # Pickup reads the persisted authority even though the coordinator is a launched program.
            claim = {k: v for k, v in packet.items() if k != "ordered_fix"}
            with patch.dict(os.environ, RM_ROLE_UNIT="rm-role-tick"), patch.object(CL, "share", return_value=(True, "")), \
                    patch("gemini_lane.read_augur_pools", return_value={}):
                assert WJ.pickup(claim)["why"] is None
                saved = LD.saved_status("state.json")
                persisted = saved["codex_lane"]["items"][ITEM]["request"].pop("ordered_fix")
                LD._write(str(root / "state.json"), saved)
                refused = WJ.pickup(packet)["why"]
                assert refused and "ModA" in refused, refused
                saved["codex_lane"]["items"][ITEM]["request"]["ordered_fix"] = persisted
                LD._write(str(root / "state.json"), saved)
            with patch.object(WJ, "local_room", return_value={"load": 2, "cores": 18}), \
                    patch.object(CL, "host_job", return_value=str(root / "host")), \
                    patch.object(CL, "launch_work", return_value=(0, "", WJ.unit_of(packet))) as start:
                assert not CL.host_start(packet["attempt"], packet)["refused"]
                start.assert_called_once()
            with patch.object(WJ, "local_room", return_value={"load": 2, "cores": 18}), \
                    patch.object(WJ, "claim_lease", return_value=(None, "provider boundary reached")):
                reading = WJ.run(dict(packet, route_protocol=0))
                assert reading["reason"] == "provider boundary reached", reading
            assert C.switches()[0]["scope"] == "mod:ModA", "the stop stays set"

    # Queued Archmagi dispatch runs inside rm-list-dispatch.service (RM_ROLE_UNIT set):
    # a persisted ordered_fix still passes control.admit, while another worker unit or forged order stays refused.
    for provider in ("codex", "gemini"):
        with ordered_send_fixture() as (C, _packets, fx, root):
            fx["whole_room"] = lambda h, p: dict(load=100, cores=14)
            code, reply = _send_ordered_cli(provider, host=WR.ARCH)
            assert code == 0 and reply["decision"] == "queued", reply
            st = LD.saved_status("state.json")
            cst = st["codex_lane"]
            request = cst["items"][ITEM]["request"]
            fx["whole_room"] = lambda h, p: dict(load=2, cores=14)
            facts = CL.mod_facts(ITEM, NOW, None, provider=provider, model=request.get("model"),
                                 ordered_fix=request["ordered_fix"])
            launched = []

            def fake_systemd(argv, **_kw):
                launched.append(argv)
                return subprocess.CompletedProcess(argv, 0, "", "")

            with patch.dict(os.environ, RM_ROLE_UNIT=LD.UNIT), \
                    patch.object(C.subprocess, "run", side_effect=fake_systemd), \
                    patch.object(C, "run_state", return_value={"state": "started"}):
                CL.dispatch_queued({"machine_load_per_core": 1}, cst, ITEM, facts, NOW,
                                   dict(fx, persist_lane=lambda: LD._write(str(root / "state.json"), st)))
                assert os.environ.get("RM_ROLE_UNIT") == LD.UNIT
            rec = cst["items"][ITEM]
            assert rec["state"] == "sent" and len(launched) == 1, (rec, launched)
            with C.read() as db:
                got = C.gate_order(db, ["ModA"], env={"RM_ROLE_UNIT": rec["unit"]})
                assert got and got["why"] == request["ordered_fix"]["why"] and got["by"] == "conductor", got

            forged_job = root / "forged_job"
            forged_job.mkdir()
            forged_pkt = dict(item=ITEM, title="Fix ModA", direct=True, provider=provider, mod="ModA",
                              attempt=f"{ITEM}-forged1234", ordered_fix={"why": "forged", "by": "conductor"})
            (forged_job / "job.json").write_text(json.dumps(forged_pkt))
            with patch.object(C.subprocess, "run", side_effect=fake_systemd):
                with patch.dict(os.environ, RM_ROLE_UNIT="rm-detached-bench-worker"):
                    rc_w, why_w, _ = CL.launch_work(ITEM, str(forged_job))
                    assert rc_w == 75 and "launched run" in why_w, (rc_w, why_w)
                with patch.dict(os.environ, RM_ROLE_UNIT=LD.UNIT):
                    rc_f, why_f, _ = CL.launch_work(ITEM, str(forged_job))
                    assert rc_f == 75 and "launched run" in why_f, (rc_f, why_f)


def t_hand_send_without_order_still_refuses_temporary_stop():
    with ordered_send_fixture() as (_, packets, _, _):
        for dry in (True, False):
            code, reply = _send_ordered_cli(ordered=False, dry=dry)
            assert code == 4 and reply["decision"] == "refused", reply
        assert not packets


def t_hand_send_order_never_passes_standing_or_owner_hold():
    for layer, extra in (("control", {"standing": {"rule": "faction work waits"}}), ("owner", {})):
        with ordered_send_fixture() as (C, packets, _, _):
            C.switch("mod:ModA", True, "standing rule", layer=layer, extra=extra,
                     owner_said="hold ModA" if layer == "owner" else None)
            for dry in (True, False):
                code, reply = _send_ordered_cli(dry=dry)
                assert code == 4 and reply["decision"] == "refused", reply
            assert not packets
            assert C.blocked({"family": CL.FAMILY, "mod": "ModA", "ordered_fix": {"why": "fix", "by": "conductor"}})


def t_hand_send_order_requires_conductor_window_or_owner():
    import whole_jobs as WJ
    for env in ({"RM_ROLE_UNIT": "rm-worker", "RIMFLOW_SEAT": "BENCH"},
                {"RM_ROLE_UNIT": "", "RIMFLOW_SEAT": "FOUNDRY", "AGENT_SEAT": "FOUNDRY"}):
        with ordered_send_fixture() as (_, packets, _, _), patch.dict(os.environ, env):
            for dry in (True, False):
                code, reply = _send_ordered_cli(dry=dry)
                assert code == 4 and "Conductor window" in reply["why"], reply
            assert not packets
    with ordered_send_fixture(), patch.dict(os.environ, RIMFLOW_SEAT="OWNER"), \
            patch.object(WJ, "local_host", return_value=WR.STEVE), patch.object(WJ, "request", return_value={"decision": "queued"}) as remote:
        assert _send_ordered_cli()[0] == 0
        assert remote.call_args.args[2]["ordered_fix"]["by"] == "owner"


def t_a_whole_job_longer_than_the_lease_ttl_keeps_its_lease_live():
    """RIMMANDRAKE_LEASE_CODEX_JOBS_AND_PASS_A_RELAUNCHED_SUCCESSOR_UNIT: a whole job renews its ledger lease while the
    provider runs, so a job longer than lease.LEASE_TTL_S (30 of 464 measured whole jobs ran past 45 min) still reads as
    the live holder and a rival close is still refused; the renewing stops when the job ends."""
    import model as LM
    import run_codex_job
    import whole_jobs as WJ

    cli = str(Path(WJ.__file__).resolve().parent / "cli.py")
    ttl = 4     # budget: fixture — the lease's TTL for this case, in s; the job runs past it twice over
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        ledger = str(root / "ledger" / "events.jsonl")
        Path(root / "items").mkdir(parents=True)
        gitfix = root / "gitfixture.json"
        gitfix.write_text(json.dumps({"ref": "origin/main", "head": "f" * 40, "commits": []}))
        env = {"RIMFLOW_LEDGER": ledger, "RIMFLOW_ITEMS": str(root / "items"), "RIMFLOW_GITINDEX": str(gitfix),
               "RIMFLOW_PROBE": "no-reading", "RIMFLOW_SEAT": "BENCH", "RM_DISPATCHER_STATE": str(root / "dispatcher"),
               "RIMFLOW_LEASE_TTL": str(ttl)}

        def read_ledger():
            saved = LM.EVENTS
            try:
                LM.EVENTS = ledger
                return LM.read()
            finally:
                LM.EVENTS = saved

        def run_cli(*argv, role_unit=""):
            e = dict(os.environ)
            e.pop("RM_ROLE_UNIT", None)
            if role_unit:
                e["RM_ROLE_UNIT"] = role_unit
            return subprocess.run([sys.executable, cli, *argv], cwd=LD.REPO, env=e, capture_output=True, text=True,
                                  stdin=subprocess.DEVNULL)

        with patch.dict(os.environ, env):
            assert run_cli("file", ITEM, "--for", "BENCH", "--title", "long job", "--seat", "BENCH").returncode == 0
            packet = dict(item=ITEM, title="long job", effect=None, provider="codex", attempt=f"{ITEM}-codexlong1",
                          brief="")
            seen = {}

            def long_runner(job_dir):
                time.sleep(2 * ttl + 1)
                it = LM.replay(read_ledger()).items[ITEM]
                seen["status"] = LM.lease_status(it, LM.epoch_now())
                seen["unit"] = (it.lease or {}).get("role_unit")
                rival = run_cli("close", ITEM, "--no-code", "rival", "--seat", "BENCH",
                                role_unit="rm-detached-bench-rival-long")
                seen["rival_rc"] = rival.returncode
                return {"ok": False, "state": "error", "run": "left open"}

            with patch.object(WJ, "LEASE_RENEW_S", 1), \
                    patch.object(WJ, "job_root", return_value=root / "jobs"), \
                    patch.object(WJ, "local_host", return_value=WR.ARCH), \
                    patch.object(WJ, "local_room", return_value={"load": 2, "cores": 14}), \
                    patch.object(CL, "hand_facts", return_value={"items": {ITEM: {"title": "Long"}}, "runs": {}}), \
                    patch.object(run_codex_job, "run", long_runner):
                WJ.run(packet)
            evs = read_ledger()
            renews = [e for e in evs if e.get("event") == "lease" and e.get("action") == "renew"]
            print("long job: lease %s after %d s with ttl %d s; %d renew(s); rival close rc %s"
                  % (seen.get("status"), 2 * ttl + 1, ttl, len(renews), seen.get("rival_rc")))
            assert seen.get("status") == "live", seen
            assert seen.get("unit") == WJ.unit_of(packet), seen
            assert seen.get("rival_rc") != 0, seen
            assert LM.lease_status(LM.replay(evs).items[ITEM], LM.epoch_now()) == "released"
            time.sleep(1.5)     # no renew after the job ended and released
            assert len([e for e in read_ledger() if e.get("event") == "lease" and e.get("action") == "renew"]) == len(renews)


def main():
    import control
    import control_settings as CS

    tests = (t_hand_send_carries_ordered_fix_past_temporary_stop,
                 t_hand_send_without_order_still_refuses_temporary_stop,
                 t_hand_send_order_never_passes_standing_or_owner_hold,
                 t_hand_send_order_requires_conductor_window_or_owner,
                 t_whole_send_uses_measured_room_and_ticket_order, t_whole_job_disk_floor_reads_each_hosts_pool,
                 t_an_uncertain_send_keeps_one_claim,
                 t_routed_unit_and_fleet_folder_have_the_ticket_title,
                 t_whole_jobs_appear_in_work_in_hand, t_incidental_mod_mentions_do_not_hold_whole_jobs,
                 t_routed_load_wait_survives_until_another_host_has_room, t_routed_load_rise_at_pickup_stays_queued,
                 t_routed_ends_wake_the_conductor_once, t_routed_end_retries_an_unwritable_log,
                 t_routed_showings_name_the_source_and_return_home,
                 t_outside_citations_name_a_confirmed_machine,
                 t_work_desktop_whole_job_needs_its_own_ready_receipt, t_routed_claim_and_owned_files_return_together,
                 t_remote_pickup_rechecks_archmagi_authority, t_unreceived_remote_send_retries_the_same_attempt,
                 t_routed_start_regions_preserve_gates, t_a_satisfied_route_reaches_no_provider,
                 t_ended_route_retries_a_showing_after_transport_recovers, t_codex_deadline_is_a_hang_guard_result,
                 t_a_clone_error_returns_a_job_location, t_work_desktop_transport_keeps_its_cause,
                 t_blind_lane_reading_names_the_cause_and_keeps_claims,
                 t_agy_claude_whole_job_takes_bridge_on_archmagi_only,
                 t_a_mod_build_never_goes_to_the_work_desktop, t_a_work_desktop_hand_back_reads_never_started,
                 t_a_done_mod_build_end_is_quiet, t_a_direct_ticket_job_end_reaches_the_conductor,
                 t_a_mod_build_offline_fixer_takes_non_live_needs,
                 t_an_end_reads_the_result_on_the_jobs_host, t_a_local_or_unread_end_keeps_its_reading,
                 t_a_whole_job_takes_and_releases_its_ledger_lease,
                 t_a_whole_job_longer_than_the_lease_ttl_keeps_its_lease_live)
    # Isolate offline tests from the host's live ledger, dispatcher state, control DB and code-review flags:
    # otherwise reconcile_routed -> end_check -> hand_facts replays the full live ledger on every routed end.
    with tempfile.TemporaryDirectory() as test_dir:
        root = Path(test_dir)
        control_db = str(root / "control.db")
        control.init(control_db)
        CS.seed_fixture_store(control_db, steps=("ticket-lane-steering", "caps-and-limits"))
        ledger = str(root / "ledger" / "events.jsonl")
        items_dir = str(root / "items")
        review_root = str(root / "code_review")
        env = {
            "RM_HANDOFF_JOURNAL": str(root / "handoffs.jsonl"),
            "RM_DISPATCHER_STATE": str(root / "dispatcher"),
            "RM_CONTROL_DB": control_db,
            "RM_CONTROL_SNAPSHOT": "",
            "RIMFLOW_LEDGER": ledger,
            "RIMFLOW_ITEMS": items_dir,
            "CODE_REVIEW_STATUS_ROOT": review_root,
        }
        with contextlib.ExitStack() as stack:
            import whole_jobs as WJ
            stack.enter_context(patch.object(WJ, "request", side_effect=OSError("offline host fixture")))
            stack.enter_context(patch.object(HR, "ledger_state", return_value="open"))
            stack.enter_context(patch.dict(os.environ, env))
            for name in ("model", "rimflow.model"):
                if name in sys.modules:
                    stack.enter_context(patch.object(sys.modules[name], "EVENTS", ledger))
                    stack.enter_context(patch.object(sys.modules[name], "ITEMS", items_dir))
            if "code_review_status" in sys.modules:
                stack.enter_context(patch.object(sys.modules["code_review_status"], "ROOT", review_root))
            for test in tests:
                test()
                print("PASS", test.__name__)


if __name__ == "__main__":
    main()
