#!/usr/bin/env python3
"""Regression tests for pinned missing-provider send refusal and work_router withdraw."""
import contextlib
import fcntl
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import codex_lane as CL
import list_dispatch as LD
import whole_jobs as WJ
import work_router as WR

ITEM = "RIMMANDRAKE_TEST_WITHDRAW_QUEUED_SEND"
NOW = 1796235300


def _base_item(provider="gemini", needs="offline"):
    return {
        "title": "Test routed send and withdraw",
        "effect": "cmd:git diff --check",
        "needs": needs,
        "provider": provider,
        "verdict": "fails",
    }


def t_withdraw_help_exits_zero():
    result = subprocess.run(
        [sys.executable, str(HERE / "work_router.py"), "withdraw", "--help"],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
    )
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
    assert "withdraw" in result.stdout.lower() and "--dry-run" in result.stdout, result.stdout


def t_send_refuses_pinned_host_missing_provider_cli_or_signin():
    cfg = {"machine_load_per_core": 1}

    # Exact Dec 2 10:12 AM failure: --provider gemini --host SteveDesktop when SteveDesktop lacks agy/sign-in.
    # Must refuse both with and without the structured missing_provider flag (pre-sync remote compatibility).
    for reading in (
        {"why": "Gemini CLI or sign-in marker is missing"},
        {"why": "Gemini CLI or sign-in marker is missing", "missing_provider": True},
    ):
        with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
                patch.object(LD, "switch_refuses", return_value=None):
            LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
            item = _base_item("gemini")
            files_called = []
            room_calls = []

            def room(host, provider):
                room_calls.append((host, provider))
                return dict(reading)

            fx = {
                "facts": lambda _: {"items": {ITEM: item}, "runs": {}},
                "whole_room": room,
                "whole_records": lambda: ([], {}),
                "routed_files": lambda iid, paths, take: files_called.append((iid, paths, take)),
                "codex_launch": lambda *a: (_ for _ in ()).throw(AssertionError("should not launch")),
                "codex_remote_launch": lambda *a: (_ for _ in ()).throw(AssertionError("should not launch")),
            }
            brief = "## Files owned by this job\n\n- `src/RimMandrake/rimflow/work_router.py`\n"
            reply = CL.send(ITEM, brief=brief, provider="gemini", host=WR.STEVE, cfg=cfg, fx=fx, now=NOW, routed=True)
            assert reply["decision"] == "refused", reply
            assert "Guardian" in reply["why"] and "Gemini CLI or sign-in marker is missing" in reply["why"], reply
            assert "Retry without --host" in reply["why"] and WR.ARCH in reply["why"], reply
            assert not files_called, files_called
            assert room_calls == [(WR.STEVE, "gemini")], room_calls
            assert ITEM not in LD.saved_status("state.json")["codex_lane"]["items"]
            assert CL.claim_refusal(ITEM) is None

            # A follow-up send without --host (or to Archmagi) is NOT blocked by a dead queued claim.
            launched = []
            fx2 = dict(
                fx,
                whole_room=lambda h, p: dict(reading) if h == WR.STEVE else {"load": 2.0, "cores": 14},
                codex_launch=lambda iid, job: (launched.append(iid) or (0, "", "rm-gemini-job-ok")),
            )
            reply2 = CL.send(ITEM, provider="gemini", cfg=cfg, fx=fx2, now=NOW, routed=True)
            assert reply2["decision"] == "queued" and reply2["host"] == WR.ARCH and launched == [ITEM], reply2

    # Codex pinned host missing CLI or login also refuses immediately with path to pass.
    for msg in ("Codex CLI or Dispatch door is missing", "Codex has no readable login"):
        with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
                patch.object(LD, "switch_refuses", return_value=None):
            LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
            item = _base_item("codex")
            fx = {
                "facts": lambda _: {"items": {ITEM: item}, "runs": {}},
                "whole_room": lambda h, p: {"why": msg},
                "whole_records": lambda: ([], {}),
                "codex_advice": lambda: {"state": "OK"},
            }
            reply = CL.send(ITEM, provider="codex", host=WR.STEVE, cfg=cfg, fx=fx, now=NOW, routed=True)
            assert reply["decision"] == "refused" and msg in reply["why"] and WR.ARCH in reply["why"], reply
            assert ITEM not in LD.saved_status("state.json")["codex_lane"]["items"]

    # Bridge ticket pinned to Archmagi when Archmagi lacks Gemini sign-in: path to pass must NOT suggest Work Desktop.
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
        item = _base_item("gemini", needs="bridge")
        fx = {
            "facts": lambda _: {"items": {ITEM: item}, "runs": {}},
            "whole_room": lambda h, p: {"why": "Gemini CLI or sign-in marker is missing"},
            "whole_records": lambda: ([], {}),
        }
        reply = CL.send(
            ITEM, provider="gemini", model="claude-opus-5-5-high", host=WR.ARCH, cfg=cfg, fx=fx, now=NOW, routed=True
        )
        assert reply["decision"] == "refused" and "Work Desktop" not in reply["why"], reply
        assert ITEM not in LD.saved_status("state.json")["codex_lane"]["items"]

    # Temporary waits (high load, unreachable host, Work Desktop not ready) MUST still queue, not refuse.
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        item = _base_item("gemini")
        for host, room_fn in (
            (WR.STEVE, lambda h, p: {"load": 20.0, "cores": 14}),
            (WR.STEVE, lambda h, p: (_ for _ in ()).throw(OSError("SSH timed out"))),
            ("Work Desktop", lambda h, p: {"why": "worker has not confirmed whole-job pickup"}),
        ):
            LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
            fx = {
                "facts": lambda _: {"items": {ITEM: item}, "runs": {}},
                "whole_room": room_fn,
                "whole_records": lambda: ([], {}),
            }
            reply = CL.send(ITEM, provider="gemini", host=host, cfg=cfg, fx=fx, now=NOW, routed=True)
            assert reply["decision"] == "queued", (host, reply)

    # Healthy pinned host only probes whole_room ONCE (no duplicate SSH call).
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(LD, "switch_refuses", return_value=None):
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
        item = _base_item("codex")
        probes = []

        def single_room(h, p):
            probes.append((h, p))
            return {"load": 2.0, "cores": 18}

        fx = {
            "facts": lambda _: {"items": {ITEM: item}, "runs": {}},
            "whole_room": single_room,
            "whole_records": lambda: ([], {}),
            "codex_advice": lambda: {"state": "OK"},
            "codex_policy": lambda: ({"rev": 1}, None),
            "codex_remote_launch": lambda h, pkt: (0, "", "rm-codex-job-once"),
        }
        reply = CL.send(ITEM, provider="codex", host=WR.STEVE, cfg=cfg, fx=fx, now=NOW, routed=True)
        assert reply["decision"] == "queued" and probes == [(WR.STEVE, "codex")], (reply, probes)

    # local_room marks missing CLI/sign-in with missing_provider=True.
    with patch.object(WR, "gemini_account", return_value=WJ.PR.empty()):
        res = WJ.local_room("gemini")
        assert res.get("missing_provider") is True and "Gemini CLI or sign-in marker is missing" in res["why"], res
    with patch.object(WJ.shutil, "which", return_value=None):
        res = WJ.local_room("codex")
        assert res.get("missing_provider") is True and "Codex CLI or Dispatch door is missing" in res["why"], res


def t_withdraw_removes_queued_request_and_returns_owned_files():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory):
        path = "design/specs/ember/one_page.md"
        queued_rec = {
            "state": "queued",
            "why": "SteveDesktop: Gemini CLI or sign-in marker is missing",
            "at": NOW - 60,
            "queued_at": NOW - 60,
            "direct": True,
            "whole": True,
            "request": {
                "brief": "",
                "sandbox": None,
                "provider": "gemini",
                "model": "gemini-4-neon-high",
                "account": "agy",
                "preferred": WR.STEVE,
                "paths": [path],
                "files_ready": True,
            },
        }
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {ITEM: queued_rec}}})
        returned = []
        fx = {"routed_files": lambda iid, paths, take: returned.append((iid, paths, take))}

        # Dry run reports would_withdraw without modifying state or hands_off.txt.
        dry = CL.withdraw(ITEM, why="dead host", dry_run=True, fx=fx, now=NOW)
        assert dry["decision"] == "would_withdraw" and dry["host"] == WR.STEVE, dry
        assert not returned
        assert ITEM in LD.saved_status("state.json")["codex_lane"]["items"]

        # Applied withdraw returns owned files, removes item from items, records history.
        res = CL.withdraw(ITEM, why="SteveDesktop has no Gemini", fx=fx, now=NOW)
        assert res["decision"] == "withdrawn" and res["paths_returned"] == [path], res
        assert returned == [(ITEM, [path], False)], returned

        lane = LD.saved_status("state.json")["codex_lane"]
        assert ITEM not in lane["items"]
        assert CL.claim_refusal(ITEM, lane) is None
        assert not WR.whole_job_rows(lane, [])
        history = lane.get("withdrawn") or []
        assert len(history) == 1 and history[0]["item"] == ITEM, history
        assert history[0]["why"] == "SteveDesktop has no Gemini" and history[0]["preferred"] == WR.STEVE, history

        # Item can be sent again cleanly right after withdraw.
        item = _base_item("gemini")
        send_fx = {
            "facts": lambda _: {"items": {ITEM: item}, "runs": {}},
            "whole_room": lambda h, p: {"load": 2.0, "cores": 14},
            "whole_records": lambda: ([], {}),
            "codex_launch": lambda iid, job: (0, "", "rm-gemini-job-rerouted"),
        }
        with patch.object(LD, "switch_refuses", return_value=None):
            again = CL.send(ITEM, provider="gemini", cfg={"machine_load_per_core": 1}, fx=send_fx, now=NOW + 1, routed=True)
        assert again["decision"] == "queued" and again["host"] == WR.ARCH, again


def t_withdraw_preserves_state_if_file_block_return_fails():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory):
        path = "design/specs/ember/one_page.md"
        queued_rec = {
            "state": "queued",
            "why": "waiting",
            "at": NOW - 60,
            "queued_at": NOW - 60,
            "direct": True,
            "whole": True,
            "request": {"provider": "gemini", "preferred": WR.STEVE, "paths": [path], "files_ready": True},
        }
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {ITEM: queued_rec}}})

        def boom(iid, paths, take):
            raise OSError("hands_off.txt has another unpublished edit")

        try:
            CL.withdraw(ITEM, fx={"routed_files": boom}, now=NOW)
        except OSError as exc:
            assert "unpublished edit" in str(exc)
        else:
            raise AssertionError("expected OSError when file block return fails")
        # State must remain intact so the owned file block is never leaked.
        assert LD.saved_status("state.json")["codex_lane"]["items"][ITEM]["state"] == "queued"


def t_withdraw_refuses_non_queued_or_attempted_or_unknown_items():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory):
        # Missing state.json -> refused, not OSError.
        res = CL.withdraw(ITEM, now=NOW)
        assert res["decision"] == "refused" and "no queued" in res["why"].lower(), res

        # Invalid item ID -> refused.
        bad = CL.withdraw("../escape", now=NOW)
        assert bad["decision"] == "refused", bad

        returned = []
        fx = {"routed_files": lambda *a: returned.append(a)}
        cases = {
            "ITEM_SENT": {
                "state": "sent",
                "direct": True,
                "attempt": "ITEM_SENT-abc",
                "unit": "rm-gemini-job-abc",
                "host": WR.STEVE,
                "request": {"provider": "gemini", "paths": ["a.py"], "files_ready": True},
            },
            "ITEM_BUILT": {"state": "built", "job": "/tmp/job"},
            "ITEM_RETURNED": {"state": "whole_returned", "direct": True, "request": {"provider": "codex"}},
            "ITEM_QUEUED_WITH_ATTEMPT": {
                "state": "queued",
                "direct": True,
                "attempt": "ITEM_QUEUED_WITH_ATTEMPT-123",
                "request": {"provider": "codex", "paths": ["b.py"], "files_ready": True},
            },
            "ITEM_QUEUED_WITH_UNIT": {
                "state": "queued",
                "direct": True,
                "unit": "rm-codex-job-123",
                "request": {"provider": "codex"},
            },
            "ITEM_NON_DIRECT": {"state": "queued"},
        }
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": cases}})

        # Unknown item -> refused.
        unk = CL.withdraw("RIMMANDRAKE_UNKNOWN", fx=fx, now=NOW)
        assert unk["decision"] == "refused", unk

        for iid in cases:
            reply = CL.withdraw(iid, fx=fx, now=NOW)
            assert reply["decision"] == "refused", (iid, reply)
        assert not returned
        assert set(LD.saved_status("state.json")["codex_lane"]["items"]) == set(cases)

        # Corrupt state.json raises ValueError (COULD NOT LOOK).
        Path(directory, "state.json").write_text("{not json", encoding="utf-8")
        try:
            CL.withdraw(ITEM, now=NOW)
        except ValueError:
            pass
        else:
            raise AssertionError("expected ValueError on corrupt state.json")


def t_withdraw_cli_and_remote_forwarding():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(WJ, "local_host", return_value=WR.ARCH):
        queued_rec = {
            "state": "queued",
            "why": "waiting",
            "at": NOW - 10,
            "queued_at": NOW - 10,
            "direct": True,
            "whole": True,
            "request": {"provider": "gemini", "preferred": WR.STEVE, "paths": []},
        }
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {ITEM: queued_rec}}})

        # --dry-run exits 0 and preserves state.
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = WR.main(["withdraw", ITEM, "--dry-run"])
        assert rc == 0 and json.loads(out.getvalue())["decision"] == "would_withdraw", (rc, out.getvalue())
        assert ITEM in LD.saved_status("state.json")["codex_lane"]["items"]

        # Applied withdraw exits 0 and removes item.
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = WR.main(["withdraw", ITEM, "--why", "dead host"])
        receipt = json.loads(out.getvalue())
        assert rc == 0 and receipt["decision"] == "withdrawn" and receipt["why"] == "dead host", (rc, receipt)

        # Second withdraw on now-absent item exits 4 (refused).
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = WR.main(["withdraw", ITEM])
        assert rc == 4 and json.loads(out.getvalue())["decision"] == "refused", (rc, out.getvalue())

        # OSError surfaces as COULD NOT LOOK on stderr with exit 2.
        err = io.StringIO()
        with patch.object(WJ, "withdraw", side_effect=OSError("SSH refused")), contextlib.redirect_stderr(err):
            rc = WR.main(["withdraw", ITEM])
        assert rc == 2 and "COULD NOT LOOK" in err.getvalue(), (rc, err.getvalue())

    # Remote invocation from SteveDesktop forwards to Archmagi via whole_jobs.request.
    with patch.object(WJ, "local_host", return_value=WR.STEVE), \
            patch.object(WJ, "request", return_value={"item": ITEM, "decision": "withdrawn", "why": "ok"}) as req:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = WR.main(["withdraw", ITEM, "--why", "re-route", "--dry-run"])
        assert rc == 0 and json.loads(out.getvalue())["decision"] == "withdrawn"
        assert req.call_args.args == (WR.ARCH, "withdraw", {"item": ITEM, "why": "re-route", "dry_run": True})

    # whole_jobs.main() handles the "withdraw" command on Archmagi.
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory), \
            patch.object(WJ, "local_host", return_value=WR.ARCH):
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {}}})
        out = io.StringIO()
        with patch.object(sys, "argv", ["whole_jobs.py", "withdraw"]), \
                patch.object(sys, "stdin", io.StringIO(json.dumps({"item": ITEM, "why": "test", "dry_run": False}))), \
                contextlib.redirect_stdout(out):
            WJ.main()
        assert json.loads(out.getvalue())["decision"] == "refused"


def t_withdraw_acquires_tick_lock():
    with tempfile.TemporaryDirectory() as directory, patch.object(LD, "sdir", return_value=directory):
        queued_rec = {
            "state": "queued",
            "why": "waiting",
            "at": NOW - 10,
            "queued_at": NOW - 10,
            "direct": True,
            "whole": True,
            "request": {"provider": "gemini", "preferred": WR.STEVE, "paths": []},
        }
        LD._write(str(Path(directory, "state.json")), {"codex_lane": {"items": {ITEM: queued_rec}}})
        lock_path = Path(directory, "tick.lock")
        done = threading.Event()
        result = {}

        with lock_path.open("a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)

            def worker():
                result["reply"] = CL.withdraw(ITEM, why="locked test", now=NOW)
                done.set()

            t = threading.Thread(target=worker)
            t.start()
            # Withdraw must block while tick.lock is exclusively held.
            assert not done.wait(0.15), "withdraw bypassed tick.lock"
            fcntl.flock(held, fcntl.LOCK_UN)

        t.join(timeout=5)
        assert done.is_set() and result["reply"]["decision"] == "withdrawn", result


def main():
    tests = (
        t_withdraw_help_exits_zero,
        t_send_refuses_pinned_host_missing_provider_cli_or_signin,
        t_withdraw_removes_queued_request_and_returns_owned_files,
        t_withdraw_preserves_state_if_file_block_return_fails,
        t_withdraw_refuses_non_queued_or_attempted_or_unknown_items,
        t_withdraw_cli_and_remote_forwarding,
        t_withdraw_acquires_tick_lock,
    )
    for test in tests:
        test()
        print("PASS", test.__name__)
    print(f"work router withdraw: {len(tests)} of {len(tests)} pass")


if __name__ == "__main__":
    main()
