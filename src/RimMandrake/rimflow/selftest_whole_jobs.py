#!/usr/bin/env python3
"""Decide the whole-job send, its claim, and the Maturation work reading offline."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import codex_lane as CL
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
        assert not calls
        reply = CL.send(ITEM, cfg=cfg, fx=fx, now=NOW, routed=True)
        assert reply["decision"] == "codex_sent" and reply["host"] == WR.STEVE, reply
        assert "SteveDesktop has room" in reply["why"], reply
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

    with tempfile.TemporaryDirectory() as directory, patch.object(WJ, "request") as request:
        brief = Path(directory, "brief.md")
        brief.write_text("Whole brief.\n")
        request.return_value = {"decision": "gemini_sent"}
        with patch.object(WJ, "local_host", return_value=WR.STEVE), contextlib.redirect_stdout(io.StringIO()):
            assert WR.main(["send", ITEM, "--provider", "gemini", "--brief", str(brief)]) == 0
        host, command, packet = request.call_args.args
        assert (host, command, packet["brief"], packet["provider"]) == (WR.ARCH, "send", "Whole brief.\n", "gemini")


def t_an_uncertain_send_keeps_one_claim():
    import control
    import whole_jobs as WJ

    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        _, fx, calls = send_fixture(directory, iter([(75, "lost SSH reply", None), (75, "no room", None)]))
        cfg = {"machine_load_per_core": 1}
        send = lambda: CL.send(ITEM, cfg=cfg, fx=fx, now=NOW, routed=True)
        assert send()["decision"] == "codex_live"
        assert send()["decision"] == "refused" and len(calls) == 1
        fx["codex_remote_read"] = lambda host, attempt: {"alive": False, "why": "ended",
                                                          "result": {"state": "whole_returned"}}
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
        assert "SteveDesktop" in graph and "SSH unreadable" in graph
        cards = MNM.machines_html(MNM.machines(d, now))
        assert f"Codex whole job · {ITEM}" in cards and f"Gemini whole job · {ITEM}_TWO" in cards


def main():
    for test in (t_whole_send_uses_measured_room_and_ticket_order, t_an_uncertain_send_keeps_one_claim,
                 t_whole_jobs_appear_in_work_in_hand):
        test()
        print("PASS", test.__name__)


if __name__ == "__main__":
    main()
