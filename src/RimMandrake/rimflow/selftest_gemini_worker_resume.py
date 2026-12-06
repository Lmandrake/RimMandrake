#!/usr/bin/env python3
"""selftest_gemini_worker_resume.py - offline tests for Work Desktop Gemini worker stop-order resume & startup faults.

Item: RIMMANDRAKE_RESUME_GEMINI_WORKER_AFTER_STOP_STAYED_UNLOADED
Page: design/specs/2026-12-01-work-desktop-gemini-worker/boundary.md

Promises covered:
  - ticket_stop_order_ends_only_ticket_in_hand_and_worker_takes_next
  - whole_worker_stop_order_is_named_says_when_it_ends_and_resumes
  - pass_start_failure_writes_one_line_in_status_and_lands_it

Pure offline simulation: temp git repos, fake clocks, fake `agy`/`sync`/`publish`, no network, no live store.
"""
import atexit
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

TMP = tempfile.mkdtemp(prefix="st_gemini_worker_resume_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["TMPDIR"] = TMP
os.environ["RM_DOOR_NO_LIVE_READS"] = "1"
os.environ["RM_UNDER_SELFTEST"] = "1"

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import gemini_worker as GW  # noqa: E402
import time_budget  # noqa: E402

NOW = 1796234400.0  # 2026-12-02 10:00:00 PST
TS_EARLY = "2026-12-01T20:00:00Z"
TS_CLOSE = "2026-12-02T08:17:00Z"


def _git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL,
    ).stdout.strip()


def _ev_file(iid, title="Offline fix", effect="cmd:true", provider="gemini", ts=TS_EARLY):
    return {
        "event": "file",
        "id": iid,
        "title": title,
        "kind": "fix",
        "needs": "offline",
        "for": "BENCH",
        "seat": "OWNER",
        "provider": provider,
        "effect": effect,
        "ts": ts,
    }


def _make_git_repo(name, *, with_origin=False, fixture_holds=True):
    base = Path(TMP) / name
    repo = base / "repo"
    (repo / "infrastructure" / "agents" / "gemini_worker" / "jobs").mkdir(parents=True)
    (repo / "infrastructure" / "state" / "gemini_worker").mkdir(parents=True)
    (repo / "infrastructure" / "state" / "control").mkdir(parents=True)
    (repo / "infrastructure" / "state" / "items").mkdir(parents=True)
    (repo / "src" / "RimMandrake" / "rimflow" / "roles").mkdir(parents=True)

    (repo / GW.LOG_REL).write_text("# Outside Reviewer Log\n", encoding="utf-8")
    (repo / GW.HANDS_OFF_REL).write_text("# none\n", encoding="utf-8")
    (repo / GW.CLAIMS_REL).write_text("", encoding="utf-8")
    (repo / GW.STATUS_REL).write_text("# Work Desktop Gemini Worker Status\n\n## Waiting for Conductor\n- none\n",
                                      encoding="utf-8")
    (repo / GW.CODE_REVIEW_ROLE_REL).write_text("# Code Review\n", encoding="utf-8")
    if fixture_holds:
        (repo / GW.HELD_MODS_REL).write_text(json.dumps({"holds": []}) + "\n", encoding="utf-8")
    else:
        (repo / GW.HELD_MODS_REL).write_text(json.dumps({"moved": "control.db"}) + "\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Fixture")
    _git(repo, "config", "user.email", "fixture@example.invalid")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "fixture base")

    if with_origin:
        bare = base / "origin.git"
        subprocess.run(["git", "init", "--bare", "-b", "main", str(bare)],
                       check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        _git(repo, "remote", "add", "origin", str(bare))
        _git(repo, "push", "-u", "origin", "main")
        return repo, bare
    return repo


def _git_publisher(repo, published_log, *, push=False):
    def _pub(msg, paths):
        published_log.append((msg, list(paths)))
        _git(repo, "add", "--", *paths)
        r = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--quiet"],
                           stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            _git(repo, "commit", "-m", msg)
            if push:
                _git(repo, "push", "origin", "main")
        sha = _git(repo, "rev-parse", "HEAD")
        return True, "PUBLISHED " + sha, sha
    return _pub


def _slot_git_publisher(published_log, *, push=True):
    def _pub(r_path, msg, paths):
        published_log.append((str(r_path), msg, list(paths)))
        _git(r_path, "add", "--", *paths)
        r = subprocess.run(["git", "-C", str(r_path), "diff", "--cached", "--quiet"],
                           stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            _git(r_path, "commit", "-m", msg)
            if push:
                pr = subprocess.run(["git", "-C", str(r_path), "push", "origin", "main"],
                                    capture_output=True, text=True, stdin=subprocess.DEVNULL)
                if pr.returncode != 0:
                    _git(r_path, "reset", "--hard", "HEAD~1")
                    return False, (pr.stderr or pr.stdout or "non-fast-forward").strip(), None
        sha = _git(r_path, "rev-parse", "HEAD")
        return True, "PUBLISHED " + sha, sha
    return _pub


def _waiting_bullets(status_text):
    in_wait = False
    out = []
    for line in status_text.splitlines():
        if line.startswith("## "):
            in_wait = line.strip() == "## Waiting for Conductor"
            continue
        if in_wait and line.startswith("- "):
            out.append(line[2:])
    return out


def _write_exec(path, text):
    p = Path(path)
    p.write_text(text, encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)


def t_ticket_stop_order_ends_only_ticket_in_hand_and_worker_takes_next():
    # 1A. Mid-session cancellation in invoke_agy_session kills the process group cleanly.
    pid_file = Path(TMP) / "stop_child.pid"
    fake_agy = _write_exec(
        Path(TMP) / "fake_agy_stop_mid.py",
        "#!/usr/bin/env python3\n"
        "import subprocess, sys, time\n"
        "if len(sys.argv) > 1 and sys.argv[1] == 'models':\n"
        "    print('gemini-4-neon-high')\n"
        "    sys.exit(0)\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        "open(%r, 'w').write(str(child.pid))\n"
        "time.sleep(60)\n" % (str(pid_file),),
    )

    def _stop_once_child_exists():
        if pid_file.is_file() and pid_file.read_text(encoding="utf-8").strip().isdigit():
            return "stop order on ticket in hand"
        return None

    sess_dir = os.path.join(TMP, "sess_mid_stop")
    res = GW.invoke_agy_session(
        prompt="work ticket",
        model="gemini-4-neon-high",
        cwd=TMP,
        session_dir=sess_dir,
        agy_bin=fake_agy,
        timeout=time_budget.CALL_S,
        stop_check=_stop_once_child_exists,
        stop_poll_s=0.05,  # budget: fixture
    )
    assert res.get("stopped") is True, "invoke_agy_session did not stop on stop_check: %r" % (res,)
    assert "stop order" in (res.get("stop_reason") or ""), res
    child_pid = int(pid_file.read_text(encoding="utf-8").strip())
    deadline = time.monotonic() + 3.0
    child_alive = True
    while time.monotonic() < deadline:
        try:
            os.kill(child_pid, 0)
            time.sleep(0.05)
        except ProcessLookupError:
            child_alive = False
            break
    assert not child_alive, "child process %d survived ticket stop cancellation" % child_pid

    # 1B. One-slot loop: stop order ends ticket in hand (RM_T1); worker stays loaded and takes RM_T2 on next pass.
    repo = _make_git_repo("ticket_stop_loop")
    state_dir = str(Path(TMP) / "state_ticket_stop_loop")
    events = [
        _ev_file("RM_T1", title="First ticket to be stopped"),
        _ev_file("RM_T2", title="Second ticket taken on next pass"),
    ]
    published = []
    pub = _git_publisher(repo, published)
    worked = []
    sleeps = []

    def sess_runner(prompt, model, cwd, sdir):
        if "RM_T1" in prompt:
            worked.append("RM_T1")
            # Leave an uncommitted edit AND write a ticket stop order for RM_T1 while it is in hand.
            (Path(cwd) / "partial_t1.txt").write_text("half done\n", encoding="utf-8")
            GW.write_stop_ticket(Path(cwd) / GW.STOP_TICKET_REL, ticket="RM_T1", reason="Archmagi landing branch")
            return {"rc": 0, "answer": "interrupted"}
        worked.append("RM_T2")
        (Path(cwd) / "docs_t2.md").write_text("fixed t2\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    def eff_runner(eff, cwd):
        if (Path(cwd) / "docs_t2.md").is_file():
            return "holds", "ok"
        return "fails", "not yet"

    rc = GW.run_loop(
        repo=str(repo),
        poll_minutes=5.0,
        max_passes=2,
        sleeper=sleeps.append,
        state_dir=state_dir,
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: events,
        publisher=pub,
        session_runner=sess_runner,
        effect_runner=eff_runner,
        preland_hands_off_reader=lambda: [],
        printer=lambda *a, **k: None,
    )
    assert rc == 0, rc
    assert worked == ["RM_T1", "RM_T2"], "worker did not move from stopped RM_T1 to RM_T2: %r" % (worked,)
    assert not (repo / "partial_t1.txt").exists(), "uncommitted edit from stopped RM_T1 was not reverted"
    assert (repo / "docs_t2.md").is_file(), "RM_T2 fix was not landed"
    claims = GW.read_claims(str(repo / GW.CLAIMS_REL))
    cstate = GW.replay_claims(claims)
    t1_ends = [r for r in cstate["ended_by_ticket"].get("RM_T1", []) if r.get("outcome") == "stopped"]
    assert len(t1_ends) == 1, "RM_T1 missing stopped claim end: %r" % (claims,)
    assert cstate["stalled_streak"].get("RM_T1", 0) == 0, "ticket stop must not increment stalled_streak"
    assert any(r["ticket"] == "RM_T2" for r in cstate["landed"]), "RM_T2 not landed: %r" % (cstate["landed"],)

    # 1C. Unnamed STOP_TICKET ("stop current ticket in hand") ends only RM_CUR_1; next pass takes RM_CUR_2.
    repo_cur = _make_git_repo("ticket_stop_current")
    state_cur = str(Path(TMP) / "state_ticket_stop_cur")
    events_cur = [
        _ev_file("RM_CUR_1", title="Current ticket in hand"),
        _ev_file("RM_CUR_2", title="Next marked ticket"),
    ]
    pub_cur_log = []
    pub_cur = _git_publisher(repo_cur, pub_cur_log)
    worked_cur = []

    def sess_cur(prompt, model, cwd, sdir):
        if "RM_CUR_1" in prompt:
            worked_cur.append("RM_CUR_1")
            GW.write_stop_ticket(Path(cwd) / GW.STOP_TICKET_REL, ticket=None, reason="stop current ticket")
            return {"rc": 0, "answer": "stopped"}
        worked_cur.append("RM_CUR_2")
        (Path(cwd) / "cur2.md").write_text("done\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    GW.run_loop(
        repo=str(repo_cur),
        poll_minutes=5.0,
        max_passes=2,
        sleeper=lambda _s: None,
        state_dir=state_cur,
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: events_cur,
        publisher=pub_cur,
        session_runner=sess_cur,
        effect_runner=lambda _e, cwd: ("holds", "ok") if (Path(cwd) / "cur2.md").is_file() else ("fails", "no"),
        preland_hands_off_reader=lambda: [],
        printer=lambda *a, **k: None,
    )
    assert worked_cur == ["RM_CUR_1", "RM_CUR_2"], "unnamed STOP_TICKET blocked next ticket: %r" % (worked_cur,)

    # 1D. Multi-slot: stopping RM_SLOT_A ends only RM_SLOT_A; RM_SLOT_B finishes and freed slot takes RM_SLOT_C.
    repo_s, _bare_s = _make_git_repo("ticket_stop_slots", with_origin=True)
    state_s = str(Path(TMP) / "state_ticket_stop_slots")
    events_s = [
        _ev_file("RM_SLOT_A", title="Slot A ticket edit docs/a.md"),
        _ev_file("RM_SLOT_B", title="Slot B ticket edit docs/b.md"),
        _ev_file("RM_SLOT_C", title="Slot C ticket edit docs/c.md"),
    ]
    slot_pub_log = []
    both_started = threading.Barrier(2, timeout=time_budget.CALL_S)
    slot_worked = []
    slot_lock = threading.Lock()

    def slot_sess(prompt, model, cwd, sdir, timeout=None):
        if "RM_SLOT_A" in prompt:
            with slot_lock:
                slot_worked.append("RM_SLOT_A")
            both_started.wait()
            (Path(cwd) / "a_partial.md").write_text("partial\n", encoding="utf-8")
            GW.write_stop_ticket(repo_s / GW.STOP_TICKET_REL, ticket="RM_SLOT_A", reason="stop only A")
            return {"rc": 0, "answer": "stopped"}
        if "RM_SLOT_B" in prompt:
            with slot_lock:
                slot_worked.append("RM_SLOT_B")
            both_started.wait()
            time.sleep(0.05)
            (Path(cwd) / "b_done.md").write_text("b ok\n", encoding="utf-8")
            return {"rc": 0, "answer": "done"}
        with slot_lock:
            slot_worked.append("RM_SLOT_C")
        (Path(cwd) / "c_done.md").write_text("c ok\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    def slot_eff(eff, cwd):
        p = Path(cwd)
        if (p / "b_done.md").is_file() or (p / "c_done.md").is_file():
            return "holds", "ok"
        return "fails", "not yet"

    def slot_sync(r_path):
        _git(r_path, "fetch", "--quiet", "origin", "main")
        _git(r_path, "reset", "--keep", "origin/main")
        return True, "SYNCED"

    res_s = GW.run_slots_pass(
        repo=str(repo_s),
        state_dir=state_s,
        machine="WorkDesktop",
        slots=2,
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: slot_sync(repo_s),
        slot_syncer=slot_sync,
        events_reader=lambda: events_s,
        slot_publisher=_slot_git_publisher(slot_pub_log, push=True),
        session_runner=slot_sess,
        effect_runner=slot_eff,
        preland_hands_off_reader=lambda: [],
        printer=lambda *a, **k: None,
    )
    assert res_s["action"] == "slots_done", res_s
    by_ticket = {r["ticket"]: r["action"] for r in res_s["results"]}
    assert by_ticket.get("RM_SLOT_A") == "ticket_stopped", by_ticket
    assert by_ticket.get("RM_SLOT_B") == "landed", by_ticket
    assert by_ticket.get("RM_SLOT_C") == "landed", by_ticket

    # 1E. CLI `stop-ticket` writes STOP_TICKET without unloading launchd.
    repo_cli = _make_git_repo("ticket_stop_cli")
    rc_cli = GW.main(["stop-ticket", "--repo", str(repo_cli), "--ticket", "RM_CLI_1", "--reason", "stop one"])
    assert rc_cli == 0, rc_cli
    assert (repo_cli / GW.STOP_TICKET_REL).is_file()
    assert GW.ticket_stop_reason("RM_CLI_1", str(repo_cli)) is not None
    assert GW.ticket_stop_reason("RM_CLI_2", str(repo_cli)) is None


def t_whole_worker_stop_order_is_named_says_when_it_ends_and_resumes():
    # 2A. Separate named order; refuses missing end condition.
    assert GW.STOP_WORKER_REL != GW.STOP_TICKET_REL
    assert GW.STOP_WORKER_REL != GW.STOP_REL
    repo_bad = _make_git_repo("stop_worker_refuse")
    refused = False
    try:
        GW.write_stop_worker(repo_bad / GW.STOP_WORKER_REL, reason="no end condition")
    except ValueError:
        refused = True
    assert refused, "write_stop_worker must refuse an order that does not say when it ends"
    assert not (repo_bad / GW.STOP_WORKER_REL).exists()

    rc_refuse = GW.main(["stop-worker", "--repo", str(repo_bad), "--reason", "missing end"])
    assert rc_refuse != 0, "CLI stop-worker must refuse when no end condition is given"
    assert not (repo_bad / GW.STOP_WORKER_REL).exists()

    parse_refused = False
    try:
        GW.parse_stop_worker("reason: pause with no end\n")
    except GW.StopOrderError:
        parse_refused = True
    assert parse_refused, "parse_stop_worker must reject a whole-worker stop with no end condition"

    # 2B. Timed `until:` whole-worker stop -> stays loaded -> automatically resumes once now >= until.
    repo_t = _make_git_repo("stop_worker_until")
    state_t = str(Path(TMP) / "state_stop_worker_until")
    until_ts = NOW + 600.0
    GW.write_stop_worker(repo_t / GW.STOP_WORKER_REL, reason="wait for Archmagi", until=GW.iso_utc(until_ts))
    clock = [NOW]
    pub_t_log = []
    pub_t = _git_publisher(repo_t, pub_t_log)
    worked_t = []
    sleeps_t = []

    def sleep_advance(s):
        sleeps_t.append(s)
        clock[0] = until_ts + 1.0

    def sess_t(prompt, model, cwd, sdir):
        worked_t.append("RM_AFTER_UNTIL")
        (Path(cwd) / "resumed.md").write_text("ok\n", encoding="utf-8")
        return {"rc": 0, "answer": "done"}

    rc_t = GW.run_loop(
        repo=str(repo_t),
        poll_minutes=5.0,
        max_passes=2,
        sleeper=sleep_advance,
        state_dir=state_t,
        machine="WorkDesktop",
        now_fn=lambda: clock[0],
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: [_ev_file("RM_AFTER_UNTIL", title="Work after timed stop ends")],
        publisher=pub_t,
        session_runner=sess_t,
        effect_runner=lambda _e, cwd: ("holds", "ok") if (Path(cwd) / "resumed.md").is_file() else ("fails", "no"),
        preland_hands_off_reader=lambda: [],
        printer=lambda *a, **k: None,
    )
    assert rc_t == 0, rc_t
    assert len(sleeps_t) == 1, "worker did not wait while STOP_WORKER was active: %r" % (sleeps_t,)
    assert worked_t == ["RM_AFTER_UNTIL"], "worker did not auto-resume after until elapsed: %r" % (worked_t,)
    assert any(GW.STATUS_REL in paths and "stop" in msg.lower() for msg, paths in pub_t_log), pub_t_log

    # 2C. `until_ticket_closed:` whole-worker stop -> resumes automatically when that ticket closes in ledger.
    repo_c = _make_git_repo("stop_worker_closed")
    state_c = str(Path(TMP) / "state_stop_worker_closed")
    GW.write_stop_worker(
        repo_c / GW.STOP_WORKER_REL,
        reason="wait for Archmagi landing 96f40234b868",
        until_ticket_closed="RM_GATE_96F",
    )
    ev_open = [
        _ev_file("RM_GATE_96F", title="Gate ticket"),
        _ev_file("RM_AFTER_CLOSE", title="Ticket waiting for resume"),
    ]
    ev_closed = list(ev_open) + [
        {"event": "close", "id": "RM_GATE_96F", "sha": "96f40234b868", "no_code": True, "seat": "OWNER", "ts": TS_CLOSE},
    ]
    pub_c_log = []
    pub_c = _git_publisher(repo_c, pub_c_log)
    worked_c = []
    out_c1 = GW.run_one_pass(
        repo=str(repo_c),
        state_dir=state_c,
        machine="WorkDesktop",
        now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: ev_open,
        publisher=pub_c,
        session_runner=lambda *a, **k: worked_c.append("bad") or {"rc": 0},
        printer=lambda *a, **k: None,
    )
    assert out_c1["action"] == "worker_stopped", out_c1
    assert not worked_c
    status_c1 = (repo_c / GW.STATUS_REL).read_text(encoding="utf-8")
    assert "RM_GATE_96F" in status_c1, status_c1

    def _sess_after_close(p, m, cwd, s):
        (Path(cwd) / "after_close.md").write_text("ok\n", encoding="utf-8")
        worked_c.append("RM_AFTER_CLOSE")
        return {"rc": 0, "answer": "done"}

    out_c2 = GW.run_one_pass(
        repo=str(repo_c),
        state_dir=state_c,
        machine="WorkDesktop",
        now_fn=lambda: NOW + 60,
        signin_check=lambda: (True, "ok"),
        syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: ev_closed,
        publisher=pub_c,
        session_runner=_sess_after_close,
        effect_runner=lambda _e, cwd: ("holds", "ok") if (Path(cwd) / "after_close.md").is_file() else ("fails", "no"),
        preland_hands_off_reader=lambda: [],
        printer=lambda *a, **k: None,
    )
    assert out_c2["action"] == "landed" and out_c2["ticket"] == "RM_AFTER_CLOSE", out_c2
    assert worked_c == ["RM_AFTER_CLOSE"]

    # 2D. `until_commit:` whole-worker stop -> resumes automatically once commit is an ancestor of HEAD.
    repo_g = _make_git_repo("stop_worker_commit")
    state_g = str(Path(TMP) / "state_stop_worker_commit")
    # Create a commit on a side branch not yet on main.
    _git(repo_g, "checkout", "-b", "side-landing")
    (repo_g / "landed_gate.txt").write_text("96f40234b868\n", encoding="utf-8")
    _git(repo_g, "add", "landed_gate.txt")
    _git(repo_g, "commit", "-m", "gate landing")
    gate_sha = _git(repo_g, "rev-parse", "HEAD")
    _git(repo_g, "checkout", "main")
    GW.write_stop_worker(repo_g / GW.STOP_WORKER_REL, reason="wait for commit", until_commit=gate_sha)
    pub_g_log = []
    pub_g = _git_publisher(repo_g, pub_g_log)
    out_g1 = GW.run_one_pass(
        repo=str(repo_g), state_dir=state_g, machine="WorkDesktop", now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: [_ev_file("RM_AFTER_COMMIT")], publisher=pub_g,
        session_runner=lambda *a, **k: {"rc": 0}, printer=lambda *a, **k: None,
    )
    assert out_g1["action"] == "worker_stopped", out_g1
    # Now fast-forward main to include gate_sha (simulate Archmagi landing).
    _git(repo_g, "merge", "--no-edit", "side-landing")
    out_g2 = GW.run_one_pass(
        repo=str(repo_g), state_dir=state_g, machine="WorkDesktop", now_fn=lambda: NOW + 60,
        signin_check=lambda: (True, "ok"), syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: [], publisher=pub_g, printer=lambda *a, **k: None,
    )
    assert out_g2["action"] == "idle", "did not resume once until_commit reached HEAD: %r" % (out_g2,)

    # 2E. Malformed STOP_WORKER on disk fails closed and lands one line in STATUS.md.
    repo_m = _make_git_repo("stop_worker_malformed")
    state_m = str(Path(TMP) / "state_stop_worker_malformed")
    (repo_m / GW.STOP_WORKER_REL).write_text("pause without saying when it ends\n", encoding="utf-8")
    pub_m_log = []
    pub_m = _git_publisher(repo_m, pub_m_log)
    out_m = GW.run_slots_pass(
        repo=str(repo_m), state_dir=state_m, machine="WorkDesktop", slots=2, now_fn=lambda: NOW,
        signin_check=lambda: (True, "ok"), syncer=lambda: (True, "SYNCED"),
        events_reader=lambda: [_ev_file("RM_SHOULD_NOT_RUN")],
        publisher=pub_m, session_runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("session must not start")),
        printer=lambda *a, **k: None,
    )
    assert out_m["action"] == "stop_worker_invalid", out_m
    assert out_m.get("status_landed") is True, out_m
    assert any(GW.STATUS_REL in paths for _m, paths in pub_m_log), pub_m_log
    head_status_m = _git(repo_m, "show", "HEAD:" + GW.STATUS_REL)
    bullets_m = _waiting_bullets(head_status_m)
    assert len(bullets_m) == 1 and "STOP_WORKER" in bullets_m[0] and "\n" not in bullets_m[0], bullets_m

    # 2F. `publish-room` respects active STOP_WORKER and clears once expired.
    repo_rm = _make_git_repo("stop_worker_room")
    state_rm = str(Path(TMP) / "state_stop_worker_room")
    GW.write_stop_worker(repo_rm / GW.STOP_WORKER_REL, reason="brief maintenance", until=GW.iso_utc(time.time() + 3600))
    room_pubs = []
    import machine_line
    with patch.object(GW, "check_agy_signin", return_value=(True, "ok")), \
            patch.object(GW, "agent_storage_root", return_value=state_rm), \
            patch.object(machine_line, "read_local", return_value={"load1": 1.0, "load5": 1.0, "cores": 8}), \
            patch.object(GW, "default_publish", side_effect=lambda r, m, p: room_pubs.append(p) or (True, "PUBLISHED abc", "abc")):
        rc_rm1 = GW.main(["publish-room", "--repo", str(repo_rm)])
        assert rc_rm1 == 0
        rm_data1 = json.loads((repo_rm / GW.ROOM_REL).read_text(encoding="utf-8"))
        assert rm_data1["ready"] is False and "whole-worker stop" in (rm_data1.get("why") or ""), rm_data1
        # Expired STOP_WORKER -> ready True!
        GW.write_stop_worker(repo_rm / GW.STOP_WORKER_REL, reason="expired maintenance", until=GW.iso_utc(time.time() - 60))
        rc_rm2 = GW.main(["publish-room", "--repo", str(repo_rm)])
        assert rc_rm2 == 0
        rm_data2 = json.loads((repo_rm / GW.ROOM_REL).read_text(encoding="utf-8"))
        assert rm_data2["ready"] is True, rm_data2


def t_pass_start_failure_writes_one_line_in_status_and_lands_it():
    # 3A. Unreadable control copy in run_one_pass AND run_slots_pass writes one line in STATUS.md and lands it.
    for runner in ("run_one_pass", "run_slots_pass"):
        repo = _make_git_repo("ctrl_fail_" + runner, fixture_holds=False)
        state = str(Path(TMP) / ("state_ctrl_fail_" + runner))
        (repo / "infrastructure" / "state" / "control" / "snapshot.json").write_text("{corrupt\n", encoding="utf-8")
        _git(repo, "add", "infrastructure/state/control/snapshot.json")
        _git(repo, "commit", "-m", "corrupt control copy")
        pub_log = []
        pub = _git_publisher(repo, pub_log)
        sessions = []
        kw = dict(
            repo=str(repo),
            state_dir=state,
            machine="WorkDesktop",
            now_fn=lambda: NOW,
            signin_check=lambda: (True, "ok"),
            syncer=lambda: (True, "SYNCED"),
            events_reader=lambda: [_ev_file("RM_BLOCKED_BY_CTRL")],
            publisher=pub,
            session_runner=lambda *a, **k: sessions.append(1) or {"rc": 0},
            door_cmd=["/nonexistent/fixture-door"],
            printer=lambda *a, **k: None,
        )
        if runner == "run_slots_pass":
            kw["slots"] = 2
        out = getattr(GW, runner)(**kw)
        assert out["action"] == "control_unreadable", (runner, out)
        assert out.get("status_landed") is True, (runner, out)
        assert not sessions, (runner, sessions)
        assert len(pub_log) == 1 and pub_log[0][1] == [GW.STATUS_REL], (runner, pub_log)
        committed_status = _git(repo, "show", "HEAD:" + GW.STATUS_REL)
        bullets = _waiting_bullets(committed_status)
        assert len(bullets) == 1 and "control replica unreadable" in bullets[0].lower(), (runner, bullets)
        assert "\n" not in bullets[0], bullets

        # Second pass with identical control failure must NOT spam a duplicate STATUS.md commit.
        out2 = getattr(GW, runner)(**kw)
        assert out2["action"] == "control_unreadable", (runner, out2)
        assert len(pub_log) == 1, "repeated identical control_unreadable spammed duplicate publish: %r" % (pub_log,)

    # 3B. Runtime ImportError during pass start writes one line in STATUS.md, lands it, and loop stays loaded.
    for runner in ("run_one_pass", "run_slots_pass"):
        repo_imp = _make_git_repo("imp_fail_" + runner)
        state_imp = str(Path(TMP) / ("state_imp_fail_" + runner))
        pub_imp_log = []
        pub_imp = _git_publisher(repo_imp, pub_imp_log)
        kw = dict(
            repo=str(repo_imp),
            state_dir=state_imp,
            machine="WorkDesktop",
            now_fn=lambda: NOW,
            signin_check=lambda: (True, "ok"),
            syncer=lambda: (True, "SYNCED"),
            events_reader=lambda: [_ev_file("RM_BLOCKED_BY_IMP")],
            publisher=pub_imp,
            session_runner=lambda *a, **k: (_ for _ in ()).throw(AssertionError("session must not run")),
            printer=lambda *a, **k: None,
        )
        if runner == "run_slots_pass":
            kw["slots"] = 2
        with patch.object(GW, "_ensure_pass_imports",
                          side_effect=ImportError("No module named 'missing_pipeline_dep'")):
            out = getattr(GW, runner)(**kw)
        assert out["action"] == "import_error", (runner, out)
        assert out.get("status_landed") is True, (runner, out)
        assert len(pub_imp_log) == 1 and pub_imp_log[0][1] == [GW.STATUS_REL], (runner, pub_imp_log)
        committed_status = _git(repo_imp, "show", "HEAD:" + GW.STATUS_REL)
        bullets = _waiting_bullets(committed_status)
        assert len(bullets) == 1 and "import error" in bullets[0].lower() and "missing_pipeline_dep" in bullets[0], bullets

    # 3C. Real top-level ImportError in a subprocess executing `gemini_worker.py once` writes and lands STATUS.md!
    repo_sub = _make_git_repo("top_level_import_err")
    state_sub = str(Path(TMP) / "state_top_level_import_err")
    sub_rimflow = repo_sub / "src" / "RimMandrake" / "rimflow"
    sub_utils = repo_sub / "src" / "RimMandrake" / "Utils"
    sub_utils.mkdir(parents=True, exist_ok=True)
    # Copy gemini_worker.py into the isolated temp repo and place a broken control_copy.py beside it.
    shutil.copy2(Path(HERE) / "gemini_worker.py", sub_rimflow / "gemini_worker.py")
    (sub_rimflow / "control_copy.py").write_text(
        "raise ImportError('simulated broken control_copy module')\n", encoding="utf-8",
    )
    _write_exec(repo_sub / "sync", "#!/usr/bin/env bash\necho SYNCED\nexit 0\n")
    _write_exec(
        repo_sub / "publish",
        "#!/usr/bin/env python3\n"
        "import subprocess, sys\n"
        "msg = sys.argv[2]\n"
        "paths = sys.argv[3:]\n"
        "subprocess.run(['git', 'add', '--', *paths], check=True)\n"
        "subprocess.run(['git', 'commit', '-m', msg], check=True)\n"
        "sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()\n"
        "print('PUBLISHED ' + sha)\n",
    )
    fake_bin = Path(TMP) / "fake_bin_sub"
    fake_bin.mkdir(exist_ok=True)
    _write_exec(
        fake_bin / "agy",
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "if len(sys.argv) > 1 and sys.argv[1] == 'models':\n"
        "    print('gemini-4-neon-high')\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n",
    )
    _git(repo_sub, "add", ".")
    _git(repo_sub, "commit", "-m", "add isolated worker with broken import")

    sub_env = dict(os.environ)
    sub_env["PATH"] = str(fake_bin) + os.pathsep + sub_env.get("PATH", "")
    sub_env["PYTHONPATH"] = os.pathsep.join([HERE, UTILS])
    sub_env["GEMINI_WORKER_STATE_DIR"] = state_sub
    sub_env["RM_DOOR_NO_LIVE_READS"] = "1"
    r_sub = subprocess.run(
        [sys.executable, str(sub_rimflow / "gemini_worker.py"), "once", "--repo", str(repo_sub)],
        cwd=str(repo_sub), capture_output=True, text=True, stdin=subprocess.DEVNULL, env=sub_env,
        timeout=time_budget.CALL_S,
    )
    assert "Traceback" not in (r_sub.stderr or ""), "top-level import error crashed with traceback: %s" % r_sub.stderr
    committed_sub = _git(repo_sub, "show", "HEAD:" + GW.STATUS_REL)
    bullets_sub = _waiting_bullets(committed_sub)
    assert len(bullets_sub) == 1, "expected 1 waiting bullet in landed STATUS.md, got %r (out=%s err=%s)" % (
        bullets_sub, r_sub.stdout, r_sub.stderr)
    assert "import error" in bullets_sub[0].lower() and "control_copy" in bullets_sub[0], bullets_sub


def main():
    tests = (
        t_ticket_stop_order_ends_only_ticket_in_hand_and_worker_takes_next,
        t_whole_worker_stop_order_is_named_says_when_it_ends_and_resumes,
        t_pass_start_failure_writes_one_line_in_status_and_lands_it,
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
