#!/usr/bin/env python3
"""selftest_gemini_worker_whole_jobs.py - Offline acceptance tests for whole jobs & unmarked checked tickets.

Item: RIMMANDRAKE_WIDEN_GEMINI_WORKER_TO_WHOLE_JOBS_AND_UNMARKED_CHECKED_TICKETS
Page: design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md
Code: src/RimMandrake/rimflow/gemini_worker.py

Tests with a fake session runner and a local bare git origin:
- a committed job folder (`infrastructure/agents/gemini_worker/jobs/<name>/`) is claimed once, run in an
  isolated checkout in one fresh print session, appends `progress.md`, writes `DONE.md` + `receipt.json`,
  and lands them on main (with no outcome check needed and no ledger file written);
- with no marked work and no whole job waiting, an unmarked offered ticket with an outcome check is taken
  (oldest first), while a ticket of a held mod, a ticket of one mod, or a ticket naming a hands_off.txt
  file is NOT taken;
- a whole job asking for a running RimWorld (or Windows C# compiler / systemd unit / Archmagi-only state)
  is refused with its reason and starts no session;
- the work router (`gemini_lane.desktop_room`, `whole_jobs.place`, `gemini_lane.desktop_read`) can pick
  Work Desktop for a whole job of provider `gemini` and read its finished receipt.
"""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import gemini_lane as GL  # noqa: E402
import gemini_worker as GW  # noqa: E402
import whole_jobs as WJ  # noqa: E402

TMP = tempfile.mkdtemp(prefix="st_gemini_worker_whole_")
atexit.register(shutil.rmtree, TMP, True)

NOW = 1796226000.0  # 2026-12-02 07:40 PST


def _ev_file(tid, title="Offline pipeline cleanup", provider=None, needs="offline",
             effect="path-has:docs/unmarked.txt::DONE", home=None, ts="2026-12-01T18:00:00Z"):
    ev = {
        "event": "file",
        "id": tid,
        "title": title,
        "kind": "task",
        "target": "v1",
        "for": "BUILD",
        "seat": "OWNER",
        "ts": ts,
    }
    if provider is not None:
        ev["provider"] = provider
    if needs is not None:
        ev["needs"] = needs
    if effect is not None:
        ev["effect"] = effect
    if home is not None:
        ev["home"] = home
    return ev


def _git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise RuntimeError("git %s failed (%d): %s" % (" ".join(args), r.returncode, (r.stderr or r.stdout).strip()))
    return r.stdout


def _make_git_fixture(name, hands_off_text="# empty\n", held_mods=()):
    base = Path(TMP) / name
    upstream = base / "origin.git"
    coord = base / "coord"
    state = base / "state"
    base.mkdir(parents=True, exist_ok=True)
    _git(base, "init", "--bare", "-b", "main", str(upstream))
    coord.mkdir(parents=True, exist_ok=True)
    _git(coord, "init", "-b", "main")
    _git(coord, "config", "user.name", "Fixture")
    _git(coord, "config", "user.email", "fixture@example.invalid")
    _git(coord, "remote", "add", "origin", str(upstream))

    (coord / "infrastructure" / "agents" / "gemini_worker" / "jobs").mkdir(parents=True, exist_ok=True)
    (coord / "infrastructure" / "state" / "gemini_worker").mkdir(parents=True, exist_ok=True)
    (coord / "infrastructure" / "state" / "items").mkdir(parents=True, exist_ok=True)
    (coord / "src" / "RimMandrake" / "rimflow").mkdir(parents=True, exist_ok=True)

    (coord / GW.HANDS_OFF_REL).write_text(hands_off_text, encoding="utf-8")
    (coord / GW.CLAIMS_REL).write_text("", encoding="utf-8")
    (coord / GW.LOG_REL).write_text("# Outside Reviewer Log\n", encoding="utf-8")
    (coord / GW.STATUS_REL).write_text("# Status\n", encoding="utf-8")
    holds = [{"mod": m, "said": "owner hold"} for m in held_mods]
    (coord / GW.HELD_MODS_REL).write_text(json.dumps({"holds": holds}) + "\n", encoding="utf-8")

    _git(coord, "add", "--all")
    _git(coord, "commit", "-m", "fixture base")
    _git(coord, "push", "-u", "origin", "main")
    return upstream, coord, state


def _sync_and_publish():
    def sync_repo(repo_path):
        _git(repo_path, "fetch", "--quiet", "origin", "main")
        _git(repo_path, "reset", "--keep", "origin/main")
        return True, "SYNCED"

    def publish_repo(repo_path, message, paths):
        _git(repo_path, "add", "--all", "--", *paths)
        r_diff = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=str(repo_path))
        if r_diff.returncode == 0:
            sha = _git(repo_path, "rev-parse", "HEAD").strip()
            return True, "PUBLISHED " + sha, sha
        _git(repo_path, "commit", "-m", message, "--", *paths)
        r_push = subprocess.run(["git", "push", "origin", "HEAD:main"],
                                cwd=str(repo_path), capture_output=True, text=True)
        if r_push.returncode != 0:
            _git(repo_path, "reset", "--soft", "HEAD~1")
            _git(repo_path, "reset", "-q", "HEAD", "--", *paths)
            return False, "non-fast-forward: " + (r_push.stderr or r_push.stdout), None
        sha = _git(repo_path, "rev-parse", "HEAD").strip()
        return True, "PUBLISHED " + sha, sha

    return sync_repo, publish_repo


def t_whole_job_folder_is_claimed_once_run_and_lands_done_md():
    upstream, coord, state = _make_git_fixture("whole_job_ok")
    sync_repo, publish_repo = _sync_and_publish()

    job_name = "RIMMANDRAKE_WHOLE_SAMPLE-abc123"
    job_rel = GW.JOBS_REL + "/" + job_name
    job_dir = coord / job_rel
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "item.txt").write_text("RIMMANDRAKE_WHOLE_SAMPLE\n", encoding="utf-8")
    (job_dir / "prompt.md").write_text(
        "Audit pipeline notes in {clone} and write result into {job}/DONE.md.\n",
        encoding="utf-8",
    )
    (job_dir / "request.json").write_text(json.dumps({"model": "gemini-4-neon-low"}), encoding="utf-8")
    (job_dir / "progress.md").write_text("- queued\n", encoding="utf-8")
    publish_repo(coord, "Conductor commits whole job",
                 [job_rel + "/item.txt", job_rel + "/prompt.md", job_rel + "/request.json", job_rel + "/progress.md"])

    sessions = []

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        sessions.append((prompt, os.path.realpath(cwd)))
        assert model == "gemini-4-neon-low", model
        assert "{clone}" not in prompt and "{job}" not in prompt, prompt
        out_job = Path(cwd) / job_rel
        (out_job / "DONE.md").write_text("# Done\nAll notes audited.\n", encoding="utf-8")
        (Path(cwd) / "docs").mkdir(exist_ok=True)
        (Path(cwd) / "docs" / "audit_note.md").write_text("audited\n", encoding="utf-8")
        return {"rc": 0, "answer": "Finished whole job"}

    res = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: [],
        slot_publisher=publish_repo,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        modset_reader=lambda: {"FlowWorks", "GimmeSomeSlack"},
    )
    assert res["action"] == "slots_done", res
    assert len(sessions) == 1, sessions
    assert sessions[0][1] != os.path.realpath(coord), "whole job must run in isolated checkout"

    # Verify DONE.md, progress.md, receipt.json, and audit_note.md landed on origin/main
    sync_repo(coord)
    assert (coord / job_rel / "DONE.md").is_file()
    assert "All notes audited." in (coord / job_rel / "DONE.md").read_text(encoding="utf-8")
    progress = (coord / job_rel / "progress.md").read_text(encoding="utf-8")
    assert progress.startswith("- queued\n") and len(progress.splitlines()) > 1, progress
    receipt = json.loads((coord / job_rel / "receipt.json").read_text(encoding="utf-8"))
    assert receipt["attempt"] == job_name and receipt["state"] == "done", receipt
    with patch.object(WJ.LD, "REPO", str(coord)):
        routed = GL.desktop_read(GL.WORK_DESKTOP, job_name)
    assert routed["alive"] is False and routed["result"]["result_path"] == job_rel + "/DONE.md", routed
    assert (coord / "docs" / "audit_note.md").is_file()
    assert not (coord / "infrastructure" / "state" / "ledger").exists()

    claims = GW.read_claims(str(coord / GW.CLAIMS_REL))
    takes = [r for r in claims if r.get("event") == "take"]
    assert len(takes) == 1 and takes[0]["ticket"] == GW.whole_job_claim_key(job_name), takes

    # Second pass must NOT re-claim or re-run the completed whole job
    res2 = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: NOW + 60,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: [],
        slot_publisher=publish_repo,
        session_runner=fake_session,
        modset_reader=lambda: {"FlowWorks", "GimmeSomeSlack"},
    )
    assert res2["action"] == "idle", res2
    assert len(sessions) == 1, "completed whole job must never run twice"


def t_unmarked_checked_ticket_is_taken_when_idle_and_held_mod_is_refused():
    hands_off = "src/RimMandrake/rimflow/held_by_other.py\n"
    upstream, coord, state = _make_git_fixture(
        "unmarked_checked", hands_off_text=hands_off, held_mods=("FlowWorks",),
    )
    sync_repo, publish_repo = _sync_and_publish()

    events = [
        # Held mod ticket (no provider mark, has check) -> MUST NOT BE TAKEN
        _ev_file("RM_HELD_MOD", title="Fix FlowWorks pipe pressure in src/RimMandrake/FlowWorks/pipe.py",
                 provider=None, effect="path-has:docs/held.txt::NO", ts="2026-12-01T10:00:00Z"),
        # Single non-held mod ticket -> MUST NOT BE TAKEN (belongs to mod's maturation pipeline)
        _ev_file("RM_ONE_MOD", title="Fix src/RimMandrake/GimmeSomeSlack/wire.py",
                 provider=None, effect="path-has:docs/onemod.txt::NO", ts="2026-12-01T11:00:00Z"),
        _ev_file("RM_MOD_TITLE_ONLY", title="Fit Gimme Some Slack to the new map edge",
                 effect="path-has:docs/onemod_title.txt::NO", ts="2026-12-01T11:01:00Z"),
        # Names a hands_off.txt file -> MUST NOT BE TAKEN
        _ev_file("RM_HANDS_OFF", title="Refactor src/RimMandrake/rimflow/held_by_other.py",
                 provider=None, effect="path-has:docs/ho.txt::NO", ts="2026-12-01T12:00:00Z"),
        _ev_file("RM_BARE_HOLD", title="Refactor held_by_other.py",
                 effect="path-has:docs/another.txt::NO", ts="2026-12-01T12:01:00Z"),
        # Unmarked with NO outcome check -> MUST NOT BE TAKEN
        _ev_file("RM_NO_CHECK", title="Pipeline docs polish", provider=None, effect=None,
                 ts="2026-12-01T13:00:00Z"),
        # Marked for codex -> MUST NOT BE TAKEN
        _ev_file("RM_FOR_CODEX", title="Pipeline check for codex", provider="codex",
                 effect="path-has:docs/codex.txt::NO", ts="2026-12-01T14:00:00Z"),
        # Two valid unmarked checked pipeline tickets -> OLDEST FIRST taken!
        _ev_file("RM_UNMARKED_NEW", title="Newer pipeline doc docs/new.txt",
                 provider=None, effect="path-has:docs/new.txt::NEW_OK", ts="2026-12-01T16:00:00Z"),
        _ev_file("RM_UNMARKED_OLD", title="Older pipeline doc docs/old.txt",
                 provider=None, effect="path-has:docs/old.txt::OLD_OK", ts="2026-12-01T15:00:00Z"),
    ]

    # Pure selector check: oldest valid unmarked ticket comes first; invalid ones excluded
    sel = GW.select_unmarked_checked_tickets(
        events, claims_records=[], hands_off_globs=["src/RimMandrake/rimflow/held_by_other.py"],
        held_mods=["FlowWorks"], modset={"FlowWorks", "GimmeSomeSlack"}, now=NOW,
    )
    elig_ids = [it.id for it in sel["eligible"]]
    assert elig_ids == ["RM_UNMARKED_OLD", "RM_UNMARKED_NEW"], elig_ids

    ran = []

    def fake_session(prompt, model, cwd, session_dir, timeout=None):
        tid = "RM_UNMARKED_OLD" if "RM_UNMARKED_OLD" in prompt else "RM_UNMARKED_NEW"
        ran.append(tid)
        rel = "docs/old.txt" if tid == "RM_UNMARKED_OLD" else "docs/new.txt"
        val = "OLD_OK" if tid == "RM_UNMARKED_OLD" else "NEW_OK"
        p = Path(cwd) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(val + "\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    # Run with 1 slot via run_slots_pass(slots=1) to verify oldest-first ordering end-to-end
    res = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=1,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: events,
        slot_publisher=publish_repo,
        session_runner=fake_session,
        fresh_reader=lambda r, ch, bp, tf, mn, sd: {"verdict": "CLEAN", "reads": 1, "records": []},
        modset_reader=lambda: {"FlowWorks", "GimmeSomeSlack"},
    )
    assert res["action"] == "slots_done", res
    assert ran == ["RM_UNMARKED_OLD", "RM_UNMARKED_NEW"], ran
    sync_repo(coord)
    assert (coord / "docs" / "old.txt").is_file()
    assert (coord / "docs" / "new.txt").is_file()
    assert not (coord / "docs" / "held.txt").exists()


def t_whole_job_asking_for_live_game_is_refused_with_reason():
    upstream, coord, state = _make_git_fixture("whole_job_refused")
    sync_repo, publish_repo = _sync_and_publish()

    job_name = "RIMMANDRAKE_LIVE_PROOF-xyz999"
    job_rel = GW.JOBS_REL + "/" + job_name
    job_dir = coord / job_rel
    job_dir.mkdir(parents=True, exist_ok=True)
    (job_dir / "item.txt").write_text("RIMMANDRAKE_LIVE_PROOF\n", encoding="utf-8")
    (job_dir / "prompt.md").write_text(
        "Start a running RimWorld (RimWorldWin64) and run a live game RimBridge proof on ArchBig.\n",
        encoding="utf-8",
    )
    publish_repo(coord, "Conductor commits live-game whole job", [job_rel + "/item.txt", job_rel + "/prompt.md"])

    sessions_started = []

    def fail_if_called(*args, **kwargs):
        sessions_started.append(args)
        return {"rc": 1}

    res = GW.run_slots_pass(
        repo=str(coord),
        state_dir=str(state),
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: sync_repo(coord),
        slot_syncer=sync_repo,
        events_reader=lambda: [],
        slot_publisher=publish_repo,
        session_runner=fail_if_called,
        modset_reader=lambda: {"FlowWorks"},
    )
    assert res["action"] == "handed_back", res
    assert "live game" in res["reason"].lower() or "rimworld" in res["reason"].lower(), res
    assert not sessions_started

    sync_repo(coord)
    receipt = json.loads((coord / job_rel / "receipt.json").read_text(encoding="utf-8"))
    assert receipt["attempt"] == job_name and receipt["state"] == "void", receipt
    assert "live game" in (receipt.get("why") or "").lower() or "rimworld" in (receipt.get("why") or "").lower(), receipt
    claims = GW.read_claims(str(coord / GW.CLAIMS_REL))
    assert any(r.get("outcome") == "handed_back" and job_name in r.get("ticket", "") for r in claims), claims
    log_text = (coord / GW.LOG_REL).read_text(encoding="utf-8")
    assert job_name in log_text and "HANDED BACK" in log_text, log_text

    # Also verify pure refusal checks for Windows C# compiler, systemd unit, and Archmagi-only state
    for prompt_text, expected in (
        ("Compile with dotnet.exe using the C# compiler on Windows.", "windows"),
        ("Install and enable rm-foo.service systemd timer unit.", "systemd"),
        ("Read /mnt/d/ClaudeWork/rimmandrake/control.db directly on Archmagi.", "archmagi"),
    ):
        why = GW.whole_job_refusal_reason("job-x", "RM_X", prompt_text)
        assert why is not None and (expected in why.lower() or "control store" in why.lower()), (prompt_text, why)


def t_work_router_can_route_whole_gemini_job_to_work_desktop():
    upstream, coord, state = _make_git_fixture("router_desktop")
    # Write fresh whole_job_room.json via gemini_worker helper
    GW.write_whole_job_room(str(coord), now=NOW, ready=True, load=1.2, cores=16)

    # gemini_lane.desktop_room must read it as ready with valid load & cores
    room = GL.desktop_room(str(coord), now=NOW + 10)
    assert room.get("why") is None and room["load"] == 1.2 and room["cores"] == 16, room

    # whole_jobs.place must be able to pick Work Desktop for a gemini offline pipeline item
    def fake_room(host, provider):
        if host == GL.WORK_DESKTOP:
            return room
        return {"why": "busy"}

    cfg = {"machine_load_per_core": 1.0, "archmagi_only_homes": {}}
    item = {"home": "pipeline:rimflow", "mod_work": {"mod": None, "names": []}}
    with patch.object(WJ.LD, "switch_refuses", return_value=None):
        host, why = WJ.place(cfg, item, "gemini", room=fake_room)
        assert host == GL.WORK_DESKTOP, (host, why)

        # And when preferred="Work Desktop", place picks Work Desktop directly
        host2, why2 = WJ.place(cfg, item, "gemini", preferred=GL.WORK_DESKTOP, room=fake_room)
        assert host2 == GL.WORK_DESKTOP, (host2, why2)

        # And for a mod item, Work Desktop is refused by place()
        mod_item = {"home": "mod:FlowWorks", "mod_work": {"mod": "FlowWorks", "names": ["FlowWorks"]}}
        host3, why3 = WJ.place(cfg, mod_item, "gemini", preferred=GL.WORK_DESKTOP, room=fake_room)
        assert host3 is None and "pipeline" in why3.lower(), (host3, why3)


def t_idle_worker_advertises_whole_job_room():
    import machine_line
    from account_plan import NOTICE_FRESH_S

    _, coord, state = _make_git_fixture("idle_room")
    sync, publish = _sync_and_publish()
    clock = NOW
    args = dict(state_dir=str(state), now_fn=lambda: clock, signin_check=lambda: (True, "signed in"),
                syncer=lambda: sync(coord), events_reader=lambda: [], slot_publisher=publish)
    actual_pass = GW.run_slots_pass
    with patch.object(machine_line, "read_local", return_value={"load1": 2, "load5": 1, "cores": 16}), \
            patch.object(GW, "run_slots_pass", side_effect=lambda **kw: actual_pass(**kw, **args)):
        assert GW.main(["once", "--repo", str(coord)]) == 0
        room = GL.desktop_room(coord, now=clock)
        assert room == {"load": 2, "cores": 16, "why": None}, room
        head = _git(coord, "rev-parse", "origin/main").strip()
        assert _git(coord, "show", "--format=", "--name-only", head).strip() == GW.ROOM_REL
        clock += NOTICE_FRESH_S / 4
        assert GW.main(["once", "--repo", str(coord)]) == 0
        assert _git(coord, "rev-parse", "origin/main").strip() == head
        clock += NOTICE_FRESH_S / 2
        assert GW.main(["once", "--repo", str(coord)]) == 0
        assert _git(coord, "rev-parse", "origin/main").strip() != head
        assert json.loads((coord / GW.ROOM_REL).read_text())["at"] == clock


def t_a_free_slot_advertises_room_while_another_slot_works():
    """Measured 2026-12-02 13:02-18:20 PST: the Work Desktop worker ran passes with one to three of four slots idle
    and always some marked or unmarked ticket to take, so the pass-start idle branch never ran and no room notice
    reached main. A slot that finds no work while another slot works publishes the room."""
    import machine_line

    def one_pass(name, **extra):
        _, coord, state = _make_git_fixture(name)
        sync, publish = _sync_and_publish()
        job_rel = GW.JOBS_REL + "/busy-room"
        job = coord / job_rel
        job.mkdir()
        (job / "prompt.md").write_text("Review the notes.\n", encoding="utf-8")
        (job / "item.txt").write_text("RM_BUSY_ROOM\n", encoding="utf-8")
        publish(coord, "route whole job", [job_rel + "/prompt.md", job_rel + "/item.txt"])
        seen = []

        def session(_brief, _model, checkout, _session_dir, timeout=None):
            seen.append(checkout)
            Path(checkout, job_rel, "DONE.md").write_text("# Done\n", encoding="utf-8")
            return {"rc": 0}

        with patch.object(machine_line, "read_local", return_value={"load1": 3, "load5": 2, "cores": 16}):
            res = GW.run_slots_pass(repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=2,
                                    now_fn=lambda: NOW, signin_check=lambda: (True, "ok"), syncer=lambda: sync(coord),
                                    slot_syncer=sync, events_reader=lambda: [], slot_publisher=publish,
                                    session_runner=session, review_status_runner=lambda *a: (True, "OK"),
                                    fresh_reader=lambda *a: {"verdict": "CLEAN", "reads": 1, "records": []},
                                    **extra)
        assert res["action"] == "slots_done" and len(seen) == 1, (res, seen)
        sync(coord)
        return coord

    quiet = one_pass("busy_room_quiet")
    assert not (quiet / GW.ROOM_REL).exists(), "a pass without report_room publishes no room"
    coord = one_pass("busy_room", report_room=True)
    room = GL.desktop_room(coord, now=NOW)
    assert room == {"load": 3, "cores": 16, "why": None}, room


def t_one_slot_uses_the_whole_job_worker():
    with patch.object(GW, "run_slots_pass", return_value={"action": "idle"}) as slots, \
            patch.object(GW, "run_one_pass", return_value={"action": "idle"}) as old, \
            patch.object(GW, "agent_storage_root", side_effect=AssertionError("test needs fixture storage")):
        assert GW.main(["once", "--slots", "1"]) == 0
        assert GW.run_loop(slots=1, max_passes=1, state_dir=os.path.join(TMP, "one_slot_state")) == 0
        assert slots.call_count == 2 and all(call.kwargs["slots"] == 1 for call in slots.call_args_list)
        assert not old.called


def t_only_committed_job_folders_are_admitted():
    _, coord, _ = _make_git_fixture("uncommitted_job")
    job = coord / GW.JOBS_REL / "uncommitted"
    job.mkdir()
    (job / "prompt.md").write_text("Make an offline change.\n", encoding="utf-8")
    (job / "item.txt").write_text("RM_EXAMPLE\n", encoding="utf-8")
    got = GW.select_whole_jobs(str(coord), [])
    assert not got["eligible"] and not got["hand_backs"], got


def t_an_unpublished_whole_job_retries_without_a_new_session():
    _, coord, state = _make_git_fixture("whole_kept")
    sync, publish = _sync_and_publish()
    job_rel = GW.JOBS_REL + "/whole-kept"
    job = coord / job_rel
    job.mkdir()
    (job / "prompt.md").write_text("Review the notes.\n", encoding="utf-8")
    (job / "item.txt").write_text("RM_WHOLE_KEPT\n", encoding="utf-8")
    publish(coord, "route whole job", [job_rel + "/prompt.md", job_rel + "/item.txt"])
    done = job_rel + "/DONE.md"
    seen = []

    def session(_brief, _model, checkout, _session_dir, timeout=None):
        seen.append(checkout)
        Path(checkout, done).write_text("# Done\n", encoding="utf-8")
        Path(checkout, "checked_patch.py").write_text("VALUE = 1\n", encoding="utf-8")
        return {"rc": 0}

    def failing_publisher(repo, message, paths):
        if done in paths:
            return False, "publish check temporarily unavailable", None
        return publish(repo, message, paths)

    args = dict(repo=str(coord), state_dir=str(state), machine="WorkDesktop", slots=1,
                now_fn=lambda: NOW, signin_check=lambda: (True, "ok"), syncer=lambda: sync(coord),
                slot_syncer=sync, events_reader=lambda: [], session_runner=session,
                fresh_reader=lambda *args: {"verdict": "CLEAN", "reads": 1, "records": []},
                review_status_runner=lambda *args: (True, "OK"))
    first = GW.run_slots_pass(slot_publisher=failing_publisher, **args)
    assert first["results"][0]["action"] == "publish_failed", first
    assert len(seen) == 1 and not (coord / done).exists(), seen
    second = GW.run_slots_pass(slot_publisher=publish, **args)
    assert second["action"] == "landed" and len(seen) == 1, (second, seen)
    sync(coord)
    assert (coord / done).read_text(encoding="utf-8") == "# Done\n"
    assert (coord / "checked_patch.py").read_text(encoding="utf-8") == "VALUE = 1\n"
    assert b"refs/heads/gemini-worker/whole-jobs/whole-kept" in GW.worker_git(
        str(coord), "ls-remote", "origin", "refs/heads/gemini-worker/whole-jobs/whole-kept")


def t_whole_job_refusal_reads_only_ticket_text_not_job_prompt_boilerplate():
    import steering_numbers as SN

    clean_packet = {
        "item": "RM_CLEAN_BOILER",
        "title": "Record the router reason in the route journal.",
        "effect": "cmd:python3 src/RimMandrake/rimflow/selftest_route_journal.py",
        "brief": "",
        "provider": "gemini",
    }
    clean_prompt = WJ.job_prompt(clean_packet, desktop=True)
    assert "control store" in clean_prompt and "./pipe settings" in clean_prompt, clean_prompt

    # Direct refusal check on a prompt built by whole_jobs.job_prompt(desktop=True):
    # red before the fix ('asks for the control store'), green after (None).
    why_clean = GW.whole_job_refusal_reason("RM_CLEAN_BOILER-abc123", "RM_CLEAN_BOILER", clean_prompt)
    assert why_clean is None, f"clean job_prompt(desktop=True) refused: {why_clean!r}"

    # Boilerplate paths from job_prompt (control.py, job_result.py, result_template.md, inventory.md)
    # must not leak into hands_off matching or slot file-overlap extraction.
    own_paths = GW._text_paths(GW.whole_job_own_text(clean_prompt))
    assert "src/RimMandrake/rimflow/selftest_route_journal.py" in own_paths, own_paths
    for bp_path in (
        "src/RimMandrake/rimflow/control.py",
        "src/RimMandrake/rimflow/job_result.py",
        "design/specs/2026-12-07-one-decider/result_template.md",
        "design/specs/2026-12-08-steering-numbers/inventory.md",
    ):
        assert bp_path not in own_paths, (bp_path, own_paths)
    why_ho = GW.whole_job_refusal_reason(
        "RM_CLEAN_BOILER-abc123",
        "RM_CLEAN_BOILER",
        clean_prompt,
        hands_off_globs=[
            "src/RimMandrake/rimflow/control.py",
            "src/RimMandrake/rimflow/job_result.py",
            "design/specs/2026-12-07-one-decider/result_template.md",
            "design/specs/2026-12-08-steering-numbers/inventory.md",
        ],
    )
    assert why_ho is None, f"job_prompt boilerplate tripped hands_off: {why_ho!r}"

    # Standalone standard store-pointer sentence (BRIEF_POINTER) does not stop a job
    # on either the whole-job path or the marked-ticket path.
    why_ptr = GW.whole_job_refusal_reason(
        "RM_PTR-abc123", "RM_PTR", "Clean offline parser work.\n" + SN.BRIEF_POINTER,
    )
    assert why_ptr is None, f"BRIEF_POINTER alone tripped whole_job_refusal_reason: {why_ptr!r}"

    # Tickets whose own text names 'control store' or 'live game' are STILL refused.
    store_packet = dict(clean_packet, item="RM_OWN_STORE", title="Migrate the control store schema directly.")
    store_prompt = WJ.job_prompt(store_packet, desktop=True)
    why_store = GW.whole_job_refusal_reason("RM_OWN_STORE-abc123", "RM_OWN_STORE", store_prompt)
    assert why_store == "asks for the control store", why_store

    live_packet = dict(clean_packet, item="RM_OWN_LIVE", title="Verify pawn mood in a live game visit.")
    live_prompt = WJ.job_prompt(live_packet, desktop=True)
    why_live = GW.whole_job_refusal_reason("RM_OWN_LIVE-abc123", "RM_OWN_LIVE", live_prompt)
    assert why_live == "asks for a live game", why_live

    # Marked-ticket path: BRIEF_POINTER in prose does not stop a clean ticket, while real 'control store' does.
    marked_events = [
        _ev_file("RM_MARKED_CLEAN", title="Clean offline parser fix.", provider="gemini",
                 effect="path-has:docs/x.txt::OK"),
    ]
    marked_item = GW.replay_events(marked_events).items["RM_MARKED_CLEAN"]
    assert GW.refusal_reason(marked_item, prose="Notes.\n" + SN.BRIEF_POINTER) is None
    assert GW.refusal_reason(marked_item, prose="Write directly to the control store.\n" + SN.BRIEF_POINTER) == "asks for the control store"

    # End-to-end select_whole_jobs with committed jobs and ledger events:
    # - clean ticket with job_prompt(desktop=True) AND extra brief boilerplate is eligible;
    # - ticket whose own ledger prose says 'live game' is refused;
    # - ticket whose own ledger title says 'control store' is refused.
    _, coord, _ = _make_git_fixture("whole_job_boilerplate")
    _, publish_repo = _sync_and_publish()

    def _commit_job(job_name, item_id, prompt_text):
        rel = GW.JOBS_REL + "/" + job_name
        jdir = coord / rel
        jdir.mkdir(parents=True, exist_ok=True)
        (jdir / "item.txt").write_text(item_id + "\n", encoding="utf-8")
        (jdir / "prompt.md").write_text(prompt_text, encoding="utf-8")
        publish_repo(coord, "commit " + job_name, [rel + "/item.txt", rel + "/prompt.md"])

    # Clean ledger ticket whose whole-job brief even carries standing rules mentioning live game / ArchBig
    clean_with_brief = WJ.job_prompt(
        dict(clean_packet, brief="Standing rules: if a fix needs a live game take ArchBig when free."),
        desktop=True,
    )
    _commit_job("RM_CLEAN_BOILER-abc123", "RM_CLEAN_BOILER", clean_with_brief)
    _commit_job("RM_OWN_STORE-abc123", "RM_OWN_STORE", store_prompt)
    _commit_job("RM_OWN_LIVE-abc123", "RM_OWN_LIVE", WJ.job_prompt(
        dict(clean_packet, item="RM_OWN_LIVE", title="Check mood transition."), desktop=True,
    ))
    prose_rel = GW.ITEMS_REL + "/RM_OWN_LIVE.md"
    (coord / prose_rel).write_text("Requires running a live game visit.\n", encoding="utf-8")
    publish_repo(coord, "commit item prose", [prose_rel])

    events = [
        _ev_file("RM_CLEAN_BOILER", title=clean_packet["title"], effect=clean_packet["effect"]),
        _ev_file("RM_OWN_STORE", title=store_packet["title"], effect=clean_packet["effect"]),
        _ev_file("RM_OWN_LIVE", title="Check mood transition.", effect=clean_packet["effect"]),
    ]
    sel = GW.select_whole_jobs(
        str(coord),
        [],
        hands_off_globs=["src/RimMandrake/rimflow/control.py"],
        events=events,
        prose_reader=lambda tid: GW.read_item_prose(str(coord), tid),
    )
    elig_ids = [j["item_id"] for j in sel["eligible"]]
    hb_map = {j["item_id"]: why for j, why in sel["hand_backs"]}
    assert elig_ids == ["RM_CLEAN_BOILER"], (elig_ids, hb_map)
    assert hb_map.get("RM_OWN_STORE") == "asks for the control store", hb_map
    assert hb_map.get("RM_OWN_LIVE") == "asks for a live game", hb_map

    # Also verify select_whole_jobs without ledger events (events=[]) accepts a clean job_prompt(desktop=True)
    # and refuses a ticket whose own text mentions 'control store'.
    _, coord_noleg, _ = _make_git_fixture("whole_job_boilerplate_no_ledger")
    _, pub_noleg = _sync_and_publish()
    for jn, iid, pt in (
        ("RM_CLEAN_BOILER-noleg", "RM_CLEAN_BOILER", clean_prompt),
        ("RM_OWN_STORE-noleg", "RM_OWN_STORE", store_prompt),
    ):
        rel = GW.JOBS_REL + "/" + jn
        jdir = coord_noleg / rel
        jdir.mkdir(parents=True, exist_ok=True)
        (jdir / "item.txt").write_text(iid + "\n", encoding="utf-8")
        (jdir / "prompt.md").write_text(pt, encoding="utf-8")
        pub_noleg(coord_noleg, "commit " + jn, [rel + "/item.txt", rel + "/prompt.md"])
    sel_noleg = GW.select_whole_jobs(str(coord_noleg), [], events=[])
    assert [j["item_id"] for j in sel_noleg["eligible"]] == ["RM_CLEAN_BOILER"], sel_noleg
    assert {j["item_id"]: w for j, w in sel_noleg["hand_backs"]} == {
        "RM_OWN_STORE": "asks for the control store",
    }, sel_noleg


def t_unreadable_owner_holds_stop_pickup():
    _, coord, state = _make_git_fixture("holds_unreadable")
    (coord / GW.HELD_MODS_REL).unlink()
    with patch.object(GW, "ensure_slot_checkout") as checkout:
        result = GW.run_slots_pass(repo=str(coord), state_dir=str(state), slots=1,
                                   signin_check=lambda: (True, "signed in"), syncer=lambda: (True, ""),
                                   events_reader=lambda: [])
    assert result["action"] == "control_unreadable" and "missing acts export" in result["message"], result
    assert not checkout.called


def main():
    tests = (
        t_whole_job_folder_is_claimed_once_run_and_lands_done_md,
        t_unmarked_checked_ticket_is_taken_when_idle_and_held_mod_is_refused,
        t_whole_job_asking_for_live_game_is_refused_with_reason,
        t_work_router_can_route_whole_gemini_job_to_work_desktop,
        t_idle_worker_advertises_whole_job_room,
        t_a_free_slot_advertises_room_while_another_slot_works,
        t_one_slot_uses_the_whole_job_worker,
        t_only_committed_job_folders_are_admitted,
        t_an_unpublished_whole_job_retries_without_a_new_session,
        t_whole_job_refusal_reads_only_ticket_text_not_job_prompt_boilerplate,
        t_unreadable_owner_holds_stop_pickup,
    )
    bad = 0
    for fn in tests:
        try:
            fn()
            print("PASS %s" % fn.__name__)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("%d of %d pass" % (len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
