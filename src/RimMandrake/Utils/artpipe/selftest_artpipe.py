#!/usr/bin/env python3
"""selftest_artpipe.py — proves artpiped.py's mechanics without ever
touching real Codex.

Every scenario here drives `artpiped.py` as a real subprocess against a
throwaway tempdir queue, with `--worker-script mock_codex_worker.py` and
`$ARTPIPE_MOCK_CONTROL` steering that mock's behaviour per job id — the same
black-box style `selftest_cli.py` already uses in this repo, and for the
same reason: these are the daemon's actual claim/reconcile/detector/
validator code paths, not a hand-simulation of them. NEVER invokes real
codex.exe or generates a real image.

🔑 Fixture rule, learned the hard way: an active/ job must be produced by
`artpiped.claim_next()` (or by a real daemon run), never hand-written
directly into `active/`. An earlier version of `test_crash_reconciliation`
wrote straight into `active/` with today's mtime — which meant it could
never have caught the bug where `claim_next()` forgot to stamp a fresh
mtime after the rename (reconcile()'s age gate then measured time-since-
FILED instead of time-since-CLAIMED, and stole a job that had only been
claimed a moment ago). Going through the real claim path is what makes that
bug visible at all.

    python3 selftest_artpipe.py
"""
from __future__ import annotations

import base64
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.environ["GPT_DOOR_CODEX"] = "/bin/true"   # the ready check only asks that a CLI is named; nothing launches it
os.environ.setdefault("RM_UNDER_SELFTEST", "1")   # no daemon under test asks the live account plan for Codex's line
import common  # noqa: E402
import artpiped  # noqa: E402
import fill_queue  # noqa: E402 — row_to_jobs() unit tests (ARTPIPE_FACING_COHERENCE_1 §2)
import mock_codex_worker  # noqa: E402 — reused directly for write_rollout() in a couple of tests

REPO_ROOT = HERE.parents[3]
sys.path.insert(0, str(REPO_ROOT / "src" / "RimMandrake" / "Utils"))
import image_skills  # noqa: E402  (the image skills live in MandrakeWorkflows)
image_skills.add_to_path()
import pnglib  # noqa: E402
import codex_grumpiness  # noqa: E402

MOCK_WORKER = HERE / "mock_codex_worker.py"
MOCK_GEMINI_WORKER = HERE / "mock_gemini_worker.py"
VALIDATOR = common.DEFAULT_VALIDATOR
SCHEMA = common.MANIFEST_SCHEMA

FAILED: list[str] = []


def ok(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        print(f"ok    {name}")
    else:
        FAILED.append(name)
        print(f"FAIL  {name}" + (f"\n      {detail}" if detail else ""))


# --------------------------------------------------------------------------
# fixtures
# --------------------------------------------------------------------------

def make_reference(path: Path, w: int = 64, h: int = 64) -> None:
    """64x64 RGBA: transparent border, an opaque textured 32x32 red box centred —
    enough geometry for validate_sprite.py's checks to have something to
    compare against."""
    rgba = bytearray(w * h * 4)
    box = (w - 32) // 2
    for y in range(h):
        for x in range(w):
            i = (y * w + x) * 4
            if box <= x < box + 32 and box <= y < box + 32:
                # textured, not one flat colour: a flat box is a geometric placeholder, which the daemon fails
                rgba[i:i + 4] = bytes((200, (x * 7 + y * 13) % 120, 30, 255))
    pnglib.write_rgba(str(path), w, h, bytes(rgba))


def job_dict(job_id: str, reference: Path | str | None, priority: int = 100,
             prompt: str = "a small weathered supply crate, top-down game sprite",
             channel: str = "codex") -> dict:
    return {
        "id": job_id, "rimflow_item_id": "SELFTEST_ARTPIPE",
        "reference": str(reference) if reference else None,
        "canvas": {"width": 64, "height": 64},
        "prompt": prompt,
        "style_notes": "", "priority": priority, "background": "transparent",
        "channel": channel, "facing": None, "facings": [],
    }





def make_job(pending_dir: Path, job_id: str, reference: Path | None,
             priority: int = 100, prompt: str | None = None,
             channel: str = "codex", refusals: int = 0) -> Path:
    job = job_dict(job_id, reference, priority,
                   prompt or "a small weathered supply crate, top-down game sprite",
                   channel)
    if refusals:
        job["rate_limit_requeues"] = refusals
    dest = pending_dir / f"{job_id}.json"
    common.atomic_write_json(dest, job)
    return dest


class Queue:
    """One throwaway queue tree, with a fresh reference PNG ready to use."""

    def __init__(self, tmp: Path):
        self.root = tmp
        self.pending = tmp / "pending"
        self.active = tmp / "active"
        self.done = tmp / "done"
        self.failed = tmp / "failed"
        self.artsrc = tmp / "_artsrc"
        self.codex_home = tmp / "_codex_home"          # the one sign-in folder, a fake sign-in
        self.sign_in()
        self.throughput_log = tmp / "throughput.jsonl"
        # ARTPIPE_CONSOLE_REDESIGN_1: every scenario gets its own logs/status
        # dirs under this tempdir — never the real infrastructure/artpipe/
        # logs//status/ (which production daemons write to concurrently).
        self.logs_dir = tmp / "logs"
        self.status_dir = tmp / "status"
        common.ensure_queue_dirs(self.pending, self.active, self.done,
                                  self.failed, self.artsrc)
        self.reference = tmp / "reference.png"
        make_reference(self.reference)

    def sign_in(self) -> None:
        self.codex_home.mkdir(parents=True, exist_ok=True)
        (self.codex_home / "auth.json").write_text(json.dumps({"auth_mode": "chatgpt", "tokens": {"refresh_token": "fake"}}))

    def daemon_args(self, *extra: str) -> list[str]:
        return [sys.executable, str(HERE / "artpiped.py"),
                "--pending-dir", str(self.pending), "--active-dir", str(self.active),
                "--done-dir", str(self.done), "--failed-dir", str(self.failed),
                "--artsrc-dir", str(self.artsrc), "--codex-home", str(self.codex_home),
                "--throughput-log", str(self.throughput_log),
                "--worker-script", str(MOCK_WORKER),
                "--gemini-worker-script", str(MOCK_GEMINI_WORKER),
                "--validator-script", str(VALIDATOR),
                "--manifest-schema", str(SCHEMA), "--poll-interval", "0.1",
                "--logs-dir", str(self.logs_dir), "--status-dir", str(self.status_dir),
                "--way", "0", *extra]       # never the live store's way; selftest_drawtogether.py tests the others

    def run(self, control: dict, *extra: str, timeout: float = 60) -> subprocess.CompletedProcess:
        control_path = self.root / "control.json"
        control_path.write_text(json.dumps(control))
        env = dict(os.environ)
        env["ARTPIPE_LEGIBILITY_THRESHOLDS"] = ""  # synthetic fixtures are not art
        env["ARTPIPE_MOCK_CONTROL"] = str(control_path)
        return subprocess.run(self.daemon_args(*extra), capture_output=True,
                               text=True, timeout=timeout, env=env)


# --------------------------------------------------------------------------
# scenarios
# --------------------------------------------------------------------------

def test_crash_reconciliation():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        # Explicit priorities: claim_next() sorts by (priority, name), and
        # "fresh" < "orphan" alphabetically would otherwise silently swap
        # which gets claimed first.
        make_job(q.pending, "orphan", q.reference, priority=1)
        make_job(q.pending, "fresh", q.reference, priority=2)

        # Both jobs go through the REAL claim path (claim_next), never a
        # hand-written active/ file — see this file's own module docstring
        # for why that distinction is the whole point of this test.
        orphan_active = artpiped.claim_next(q.pending, q.active)
        fresh_active = artpiped.claim_next(q.pending, q.active)
        ok("fixture: both jobs claimed via the real claim path",
           orphan_active is not None and fresh_active is not None
           and orphan_active.name == "orphan.json" and fresh_active.name == "fresh.json")

        # The ONLY hand-edit in this fixture: backdate the mtime claim_next()
        # just stamped, standing in for "15 minutes elapsed" on the orphan
        # only — never for "claim_next never touched this file".
        old = time.time() - 900
        os.utime(orphan_active, (old, old))

        proc = q.run({}, "--reconcile-only", "--reconcile-min-age", "600")
        ok("reconcile: exits 0", proc.returncode == 0, proc.stderr)
        ok("reconcile: the OLD claim is returned to pending/",
           (q.pending / "orphan.json").is_file() and not orphan_active.is_file())
        ok("reconcile: the FRESH claim (claimed moments ago) is left in active/, not stolen",
           fresh_active.is_file() and not (q.pending / "fresh.json").is_file())


def test_orphan_wedge_housekeeping():
    """ARTPIPE_ORPHAN_WEDGE_1: a stale active/ orphan must be recoverable by a
    RUNNING daemon (reconcile skip_ids spares its own in-flight ids), and the
    main loop must carry the periodic reconcile + codex ready re-check."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "mine", q.reference, priority=1)
        make_job(q.pending, "orph", q.reference, priority=2)
        a = artpiped.claim_next(q.pending, q.active)
        b = artpiped.claim_next(q.pending, q.active)
        old = time.time() - 900
        os.utime(a, (old, old)); os.utime(b, (old, old))
        args = (q.active, q.pending, q.done, q.failed, q.root / "throughput.jsonl", 600.0)
        moved = artpiped.reconcile(*args, skip_ids={"mine"})
        ok("housekeeping: stale orphan returned to pending, own in-flight id spared",
           [m[0] for m in moved] == ["orph"] and a.is_file() and (q.pending / "orph.json").is_file(), moved)
    src = Path(artpiped.__file__).read_text()
    ok("housekeeping: main loop re-reconciles and re-checks the codex channel while running",
       "HOUSEKEEPING_INTERVAL_S" in src and "skip_ids=live" in src
       and "mark_codex_channel_enabled" in src)


def test_claim_next_stamps_fresh_mtime_not_filing_time():
    """Finding: reconcile()'s age gate reads st_mtime, but os.rename PRESERVES
    mtime — so before this fix, a job that sat in pending/ for 20 minutes
    before being claimed carried that 20-minute-old timestamp straight into
    active/, and reconcile() (or a second daemon's startup reconcile) would
    read a claim made one second ago as one stale enough to steal back."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_path = make_job(q.pending, "oldfiled", q.reference)
        old = time.time() - 1200  # filed 20 minutes ago
        os.utime(job_path, (old, old))

        claimed = artpiped.claim_next(q.pending, q.active)
        ok("claim: returns the claimed path", claimed is not None and claimed.name == "oldfiled.json")
        if claimed:
            age = time.time() - claimed.stat().st_mtime
            ok("claim: stamps a FRESH mtime, not the original ~20min-old filing time",
               age < 5, f"age={age:.1f}s (would read ~1200s on the old bug)")

            moved = artpiped.reconcile(q.active, q.pending, q.done, q.failed,
                                      q.throughput_log, min_age_s=600.0)
            ok("claim: a job filed >10min ago but claimed JUST NOW is not stolen by reconcile",
               not any(jid == "oldfiled" for jid, _ in moved) and claimed.is_file())


def test_row5_no_manifest_fails_request_not_account():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "row5job", q.reference)
        make_job(q.pending, "healthy_after", q.reference)
        proc = q.run({"row5job": "no_manifest", "healthy_after": "ok"}, "--once", "--workers", "1")
        ok("row5: daemon exits 0", proc.returncode == 0, proc.stderr)

        manifest = q.failed / "row5job.manifest.json"
        ok("row5: job lands in failed/", (q.failed / "row5job.json").is_file())
        ok("row5: manifest present", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("row5: status failed", m.get("status") == "failed", str(m))
            ok("row5: detector_row is 5", m.get("detector_row") == 5, str(m))

        ok("row5: does NOT stop the account — the next job still succeeds",
           (q.done / "healthy_after.json").is_file())


def test_row1_rate_limit_hard_stop():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "ratelimited1", q.reference, priority=1, refusals=artpiped.RATE_LIMIT_REQUEUES)
        make_job(q.pending, "after1", q.reference, priority=2)
        make_job(q.pending, "after2", q.reference, priority=3)
        # workers=1 forces strict ordering: ratelimited1 must finish (and set
        # hard_stop) before the daemon ever considers claiming after1/after2.
        proc = q.run({"ratelimited1": "rate_limited", "after1": "ok", "after2": "ok"},
                      "--once", "--workers", "1")
        # Finding 5: exit code tracks whether work ACTUALLY REMAINS
        # (pending/), not merely whether a wedge happened — here after1/
        # after2 are genuinely still pending (blocked by the hard stop),
        # so this run correctly exits nonzero.
        ok("row1: daemon exits NONZERO — real work is still pending",
           proc.returncode != 0, proc.stdout + proc.stderr)
        ok("row1: the final line says work remains", "work remains" in proc.stdout,
           proc.stdout)
        ok("row1: ratelimited1 failed", (q.failed / "ratelimited1.json").is_file())

        m_path = q.failed / "ratelimited1.manifest.json"
        if m_path.is_file():
            m = json.loads(m_path.read_text())
            ok("row1: detector_row is 1", m.get("detector_row") == 1, str(m))

        ok("row1: hard stop blocked after1 — still pending, untouched",
           (q.pending / "after1.json").is_file())
        ok("row1: hard stop blocked after2 — still pending, untouched",
           (q.pending / "after2.json").is_file())
        ok("row1: nothing claimed into active/ afterward", not any(q.active.glob("*.json")))


def test_row1_refusal_is_a_pause_that_ends():
    """ONE refusal stopped the daemon for good at 11:45 PM on 2026-12-21 with 613 jobs waiting and 27% of the week
    used. The refusal guards the account from being hammered: a pause that doubles does that, and it ends."""
    d = artpiped.Detector()
    base = artpiped.RATE_LIMIT_PAUSE_S
    d.note_rate_limited(now=1000.0)
    d.note_rate_limited(now=1010.0)          # the other jobs of the same burst
    ok("pause: a burst of refusals is one pause", d.throttled_until == 1000.0 + base, d.throttled_until)
    ok("pause: nothing is claimed while it lasts", d.throttled(now=1000.0 + base - 1))
    ok("pause: it ends by itself", not d.throttled(now=1000.0 + base))
    ok("pause: one job at a time until a picture comes back", d.current_n(5) == 1)
    d.note_answered(now=1020.0)              # a job that was already running when the refusal came
    ok("pause: a job from before the refusal proves nothing", d.current_n(5) == 1)
    t = 1000.0 + base
    d.note_rate_limited(now=t)
    ok("pause: refused again, it doubles", d.throttled_until == t + 2 * base, d.throttled_until)
    for _ in range(12):
        t = d.throttled_until
        d.note_rate_limited(now=t)
    ok("pause: never longer than the cap", d.throttled_until == t + artpiped.RATE_LIMIT_PAUSE_MAX_S)
    d.note_answered(now=d.throttled_until + 60)
    ok("pause: a picture after the pause restores the full rate", d.current_n(5) == 5)
    d.note_rate_limited(now=1e6)
    ok("pause: and the next refusal starts from the short pause", d.throttled_until == 1e6 + base)

    d2 = artpiped.Detector()
    d2.note_rate_limited(now=time.time() - base - 1.0)
    ok("pause: once the pause elapses, hard_stop and admission_blocked both clear",
       not d2.hard_stop and not d2.admission_blocked(), (d2.hard_stop, d2.admission_blocked()))
    ok("pause: after elapsed pause, probe stays at one job at a time until answered",
       d2.current_n(5) == 1, d2.current_n(5))
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "probeok", q.reference, channel="codex")
        claimed = artpiped.claim_next(q.pending, q.active)
        result = {"id": "probeok", "channel": "codex", "status": "ok",
                  "worker_status": "ok", "validator": "PASS", "elapsed_s": 5.0,
                  "attempt_elapsed_s": 5.0, "mode": "generate",
                  "meter_before": None, "meter_after": None, "daemon_attempts": 1}
        budget = artpiped.GeminiBudget(1000.0, q.throughput_log)
        artpiped.finalize_job(claimed, result, q.done, q.failed, q.active,
                              q.throughput_log, d2, budget, 5)
    ok("pause: finalize_job on an ok codex job calls note_answered and restores full rate",
       d2.current_n(5) == 5, d2.current_n(5))

    import console as console_mod
    prev_q = console_mod.QuotaState(
        weekly_pct=27.0, five_h_pct=12.0, weekly_resets_at=None, sleep_until=None,
        refuse_new=False, stop_all=False, hard_stop=False, admission_blocked=False,
        current_n=5, throttled_until=0.0)
    paused_q = console_mod.QuotaState(
        weekly_pct=27.0, five_h_pct=12.0, weekly_resets_at=None, sleep_until=None,
        refuse_new=False, stop_all=False, hard_stop=True, admission_blocked=True,
        current_n=1, throttled_until=1700000300.0)
    enter_lines = console_mod._quota_diff_lines(prev_q, paused_q)
    ok("pause console: multi-worker TooManyRequests emits only the pause line, never a 5h-window drop",
       len(enter_lines) == 1 and "TooManyRequests" in enter_lines[0][1]
       and not any("5h window" in t for _, t in enter_lines), enter_lines)
    restored_q = console_mod.QuotaState(
        weekly_pct=27.0, five_h_pct=12.0, weekly_resets_at=None, sleep_until=None,
        refuse_new=False, stop_all=False, hard_stop=False, admission_blocked=False,
        current_n=5, throttled_until=1700000300.0)
    restore_lines = console_mod._quota_diff_lines(paused_q, restored_q)
    ok("pause console: concurrency restore from TooManyRequests does not blame the 5h window",
       len(restore_lines) == 1 and "restored to 5" in restore_lines[0][1]
       and "5h window" not in restore_lines[0][1], restore_lines)


def test_row1_refused_job_goes_back_to_the_queue():
    """The refused job drew nothing: it waits with the others, and only a job refused RATE_LIMIT_REQUEUES times fails."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "refused1", q.reference, priority=1)
        proc = q.run({"refused1": "rate_limited"}, "--once", "--workers", "1")
        back = q.pending / "refused1.json"
        ok("requeue: the refused job is pending again", back.is_file() and not (q.failed / "refused1.json").exists(),
           proc.stdout + proc.stderr)
        ok("requeue: its refusals are counted", back.is_file()
           and json.loads(back.read_text()).get("rate_limit_requeues") == 1)
        ok("requeue: nothing is left in active/", not any(q.active.glob("*.json")))
        ok("requeue: the pause is named", "paused until" in proc.stdout, proc.stdout)


def test_prompt_echo_does_not_cause_false_hard_stop():
    """Finding: _looks_rate_limited used to substring-match the WHOLE captured
    output, which under a failure dump (codex_image.py prints up to 2000
    chars of raw transcript to stderr on ANY error) routinely echoes the
    prompt back verbatim. A job whose own prompt/style text innocently
    contains throttle-adjacent phrasing must never trip the permanent
    account hard-stop — this drives the REAL daemon subprocess end to end,
    not just the pure _looks_rate_limited() unit check below."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "promptecho"
        prompt = ("a rusted industrial valve; note: the flow was rate limited "
                   "to reduce pressure on the corroded pipe")
        job = job_dict(job_id, q.reference, prompt=prompt)
        common.atomic_write_json(q.pending / f"{job_id}.json", job)

        proc = q.run({job_id: "tool_error_echo_prompt"}, "--once", "--workers", "1")
        ok("prompt-echo: daemon exits 0", proc.returncode == 0, proc.stderr)

        manifest = q.failed / f"{job_id}.manifest.json"
        ok("prompt-echo: job fails as a plain worker error", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("prompt-echo: worker_status is worker_error, not rate_limited",
               m.get("worker_status") == "worker_error", str(m))
            ok("prompt-echo: detector_row is NOT 1 — no false hard-stop from the echoed prompt",
               m.get("detector_row") != 1, str(m))


def test_stale_output_never_accepted_after_worker_failure():
    """Finding: a stale _artsrc/<id>.png left by a PREVIOUS attempt used to
    be accepted as this run's output whenever the worker failed or timed
    out, because the exit code was ignored once image_present was true.
    Fix: delete the target output before spawning, and never file 'ok' off
    an image when the worker exited nonzero. This plants a genuinely valid
    stale file first, then a worker that fails WITHOUT touching that path."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "staleoutput"
        make_job(q.pending, job_id, q.reference)
        stale_path = q.artsrc / job_id / f"{job_id}.png"  # the real per-job scratch dir
        stale_path.parent.mkdir(parents=True, exist_ok=True)
        make_reference(stale_path)  # a genuinely valid image — just STALE
        ok("fixture: the stale file really is there before the run",
           stale_path.is_file())

        proc = q.run({job_id: "tool_error"}, "--once", "--workers", "1")
        ok("stale-output: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("stale-output: job fails despite a valid-looking stale file at its output path",
           (q.failed / f"{job_id}.json").is_file())
        manifest = q.failed / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("stale-output: worker_status is worker_error, never 'ok'",
               m.get("worker_status") == "worker_error", str(m))
            ok("stale-output: status is failed", m.get("status") == "failed", str(m))
        ok("stale-output: the stale file was deleted before the worker ran "
           "(and the failing mock never recreated it)", not stale_path.is_file())


def test_nonzero_exit_never_trusted_even_with_a_fresh_looking_image():
    """The other half of the same finding: even when the worker DOES manage
    to write a perfectly valid image before dying (a kill mid-write, not a
    stale leftover), a nonzero exit must still fail the job — checked BEFORE
    image_present, never after."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "failwithimage"
        make_job(q.pending, job_id, q.reference)
        proc = q.run({job_id: "fail_with_image"}, "--once", "--workers", "1")
        ok("fail-with-image: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("fail-with-image: job fails despite a genuinely valid image on disk",
           (q.failed / f"{job_id}.json").is_file())
        ok("fail-with-image: never landed in done/", not (q.done / f"{job_id}.json").is_file())
        manifest = q.failed / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("fail-with-image: worker_status is worker_error",
               m.get("worker_status") == "worker_error", str(m))


def test_validator_catches_bad_file():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "badimg", q.reference)
        make_job(q.pending, "goodimg", q.reference)
        proc = q.run({"badimg": "bad_image", "goodimg": "ok"}, "--once", "--workers", "2")
        ok("validator: daemon exits 0", proc.returncode == 0, proc.stderr)

        ok("validator: worker's 'ok' self-report is NOT trusted — job fails anyway",
           (q.failed / "badimg.json").is_file())
        bad_manifest = q.failed / "badimg.manifest.json"
        if bad_manifest.is_file():
            m = json.loads(bad_manifest.read_text())
            ok("validator: badimg validator verdict is REJECT", m.get("validator") == "REJECT", str(m))
            ok("validator: badimg findings are non-empty",
               bool(m.get("validator_findings")), str(m))

        ok("validator: a genuinely valid mutated candidate passes and lands in done/",
           (q.done / "goodimg.json").is_file())
        good_manifest = q.done / "goodimg.manifest.json"
        if good_manifest.is_file():
            m = json.loads(good_manifest.read_text())
            ok("validator: goodimg validator verdict is PASS", m.get("validator") == "PASS", str(m))


def test_cannot_validate_distinguished_from_reject():
    """Finding: run_validator collapsed every nonzero validate_sprite.py exit
    into REJECT. Exit 2 means unusable INPUT (e.g. a missing reference
    path), not a rejected image — a job whose reference happens to be
    wrong must be reported as its own kind of failure, never as though the
    worker had produced bad art."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "badrefpath"
        bogus_ref = str(q.root / "does_not_exist.png")
        job = job_dict(job_id, bogus_ref)
        common.atomic_write_json(q.pending / f"{job_id}.json", job)

        # ok_ignore_reference succeeds WITHOUT reading --image at all, so the
        # WORKER never trips over the bogus path — only the daemon's own
        # post-hoc run_validator() call does, which is exactly what this
        # test is isolating.
        proc = q.run({job_id: "ok_ignore_reference"}, "--once", "--workers", "1")
        ok("cannot-validate: daemon exits 0", proc.returncode == 0, proc.stderr)

        manifest_path = q.failed / f"{job_id}.manifest.json"
        ok("cannot-validate: job fails — a bad reference path is never a silent pass",
           manifest_path.is_file())
        if manifest_path.is_file():
            m = json.loads(manifest_path.read_text())
            ok("cannot-validate: validator verdict is CANNOT_VALIDATE, not REJECT",
               m.get("validator") == "CANNOT_VALIDATE", str(m))
            ok("cannot-validate: worker_status names a bad reference path, not an image defect",
               m.get("worker_status") == "bad_reference_path", str(m))


def test_fill_queue_verifies_reference_path_and_stores_absolute():
    """The other half of the same finding: fill_queue.py should catch a
    dangling reference at filing time, before a job carrying it ever
    reaches the daemon, and should store whatever real path it accepts as
    an ABSOLUTE path."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))

        bad_list = q.root / "bad_refs.json"
        bad_list.write_text(json.dumps([{
            "id": "missingref", "rimflow_item_id": "SELFTEST_ARTPIPE", "prompt": "x",
            "canvas_w": 64, "canvas_h": 64, "reference": str(q.root / "nope.png"),
        }]))
        fill = [sys.executable, str(HERE / "fill_queue.py"), "--input", str(bad_list), "--no-subject", "selftest fixture",
                "--pending-dir", str(q.pending), "--active-dir", str(q.active),
                "--done-dir", str(q.done), "--failed-dir", str(q.failed)]
        proc = subprocess.run(fill, capture_output=True, text=True, timeout=30)
        ok("fill_queue: a dangling reference is refused at filing time, not later",
           proc.returncode != 0 and not (q.pending / "missingref.json").is_file(),
           proc.stdout + proc.stderr)

        good_list = q.root / "good_refs.json"
        good_list.write_text(json.dumps([{
            "id": "hasref", "rimflow_item_id": "SELFTEST_ARTPIPE", "prompt": "x",
            "canvas_w": 64, "canvas_h": 64,
            # relative path — fill_queue must resolve it to absolute.
            "reference": os.path.relpath(str(q.reference), start=str(q.root)),
        }]))
        fill2 = [sys.executable, str(HERE / "fill_queue.py"), "--input", str(good_list), "--no-subject", "selftest fixture",
                 "--pending-dir", str(q.pending), "--active-dir", str(q.active),
                 "--done-dir", str(q.done), "--failed-dir", str(q.failed)]
        proc2 = subprocess.run(fill2, capture_output=True, text=True, cwd=str(q.root), timeout=30)
        ok("fill_queue: a real (relative) reference is accepted", proc2.returncode == 0,
           proc2.stdout + proc2.stderr)
        filed = q.pending / "hasref.json"
        if filed.is_file():
            stored = json.loads(filed.read_text())["reference"]
            ok("fill_queue: the stored reference path is absolute", os.path.isabs(stored), stored)


def test_fill_queue_pins_reference_so_it_outlives_its_clone():
    """XART_FAILS_DIAGNOSE_TENTH_SECOND_RENDERS: 378 xart_* jobs were filed with a reference inside a helper clone
    (/home/mandrake/rm/relentless/clones/EXTRA_ART_PER_BIOME_COMMISSION_1/...). The clone went away before the daemon
    ran them, so codex refused each in 0.1 s ('Input image does not exist'). A filed reference must be a copy in the
    content-addressed art store, so it outlives the tree it was filed from, byte for byte."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        clone = q.root / "clone" / "Textures"
        clone.mkdir(parents=True)
        src = clone / "Beast_east.png"
        src.write_bytes(q.reference.read_bytes())
        lst = q.root / "clone_refs.json"
        lst.write_text(json.dumps([{
            "id": "cloneref", "rimflow_item_id": "SELFTEST_ARTPIPE", "prompt": "x",
            "canvas_w": 64, "canvas_h": 64, "reference": str(src)}]))
        env = dict(os.environ, ARTSTORE=str(q.root / "artstore"))
        fill = [sys.executable, str(HERE / "fill_queue.py"), "--input", str(lst), "--no-subject", "selftest fixture",
                "--pending-dir", str(q.pending), "--active-dir", str(q.active),
                "--done-dir", str(q.done), "--failed-dir", str(q.failed)]
        preview = subprocess.run(fill + ["--dry-run"], capture_output=True, text=True, timeout=30, env=env)
        ok("fill_queue: dry-run validates a new reference without writing to the store or queue",
           preview.returncode == 0 and "would write" in preview.stdout
           and not (q.root / "artstore").exists() and not list(q.pending.iterdir()),
           preview.stdout + preview.stderr)
        proc = subprocess.run(fill, capture_output=True, text=True, timeout=30, env=env)
        ok("fill_queue: a reference inside a clone is accepted", proc.returncode == 0, proc.stdout + proc.stderr)
        filed = q.pending / "cloneref.json"
        stored = json.loads(filed.read_text())["reference"] if filed.is_file() else ""
        want = src.read_bytes()
        shutil.rmtree(q.root / "clone")
        ok("fill_queue: the filed reference outlives the clone it came from (pinned in the art store)",
           bool(stored) and Path(stored).is_file() and Path(stored).read_bytes() == want
           and Path(stored).resolve().is_relative_to((q.root / "artstore").resolve()), stored)


def test_fill_queue_blank_priority_cell_does_not_crash():
    """Finding: int(row.get('priority', 100)) crashes on a blank CSV cell,
    because csv.DictReader gives '' (a present, falsy value), not a
    missing key — int('') raises. A single blank cell in a big CSV must
    not take down the whole file's worth of otherwise-valid rows."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        csv_path = q.root / "art_list.csv"
        csv_path.write_text(
            "id,rimflow_item_id,prompt,canvas_w,canvas_h,priority\n"
            "blankprio,SELFTEST_ARTPIPE,a plain crate,64,64,\n"
        )
        fill = [sys.executable, str(HERE / "fill_queue.py"), "--input", str(csv_path), "--no-subject", "selftest fixture",
                "--pending-dir", str(q.pending), "--active-dir", str(q.active),
                "--done-dir", str(q.done), "--failed-dir", str(q.failed)]
        proc = subprocess.run(fill, capture_output=True, text=True, timeout=30)
        ok("fill_queue: a blank priority cell does not crash the row",
           proc.returncode == 0, proc.stdout + proc.stderr)
        filed = q.pending / "blankprio.json"
        ok("fill_queue: the job is filed with the default priority",
           filed.is_file() and json.loads(filed.read_text()).get("priority") == 50)


def test_fill_queue_write_job_never_leaves_a_corrupt_id_blocking_file():
    """Below-cap note: write_job's O_EXCL create-and-write directly at the
    real destination path could leave a partially-written file there if the
    process died mid-write, permanently blocking every future refile of
    that id. The write-tmp-then-os.link pattern means dest only ever
    exists fully-formed or not at all. This proves the happy path still
    produces a complete, parseable file (the crash-mid-write case itself
    isn't simulable from here, but the ordering guarantee — write, close,
    THEN publish — is what the code review asked for and is what this
    exercises end to end)."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        art_list = q.root / "one.json"
        art_list.write_text(json.dumps([{
            "id": "linked", "rimflow_item_id": "SELFTEST_ARTPIPE", "prompt": "x",
            "canvas_w": 64, "canvas_h": 64,
        }]))
        fill = [sys.executable, str(HERE / "fill_queue.py"), "--input", str(art_list), "--no-subject", "selftest fixture",
                "--pending-dir", str(q.pending), "--active-dir", str(q.active),
                "--done-dir", str(q.done), "--failed-dir", str(q.failed)]
        proc = subprocess.run(fill, capture_output=True, text=True, timeout=30)
        ok("fill_queue: files cleanly via write-tmp-then-link", proc.returncode == 0, proc.stderr)
        dest = q.pending / "linked.json"
        ok("fill_queue: the destination is a complete, parseable job file",
           dest.is_file() and json.loads(dest.read_text())["id"] == "linked")
        leftover_tmps = list(q.pending.glob(".linked.json.tmp.*"))
        ok("fill_queue: no leftover tmp file after a clean run", not leftover_tmps,
           [str(p) for p in leftover_tmps])


def test_two_concurrent_daemons_claim_atomically():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        n = 10
        control = {}
        for i in range(n):
            jid = f"race{i}"
            make_job(q.pending, jid, q.reference, priority=i)
            control[jid] = {"behavior": "ok", "sleep_s": 0.1}

        control_path = q.root / "control.json"
        control_path.write_text(json.dumps(control))
        env = dict(os.environ)
        env["ARTPIPE_LEGIBILITY_THRESHOLDS"] = ""  # synthetic fixtures are not art
        env["ARTPIPE_MOCK_CONTROL"] = str(control_path)

        timeline = q.root / "timeline.jsonl"
        env["ARTPIPE_MOCK_TIMELINE"] = str(timeline)
        procs = [subprocess.Popen(q.daemon_args("--once", "--workers", "3"),
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, env=env)
                 for _ in range(2)]
        outs = [p.communicate(timeout=90) for p in procs]

        ok("atomicity: both daemons exit 0",
           all(p.returncode == 0 for p in procs),
           "\n".join(o[1] for o in outs))
        ok("atomicity: pending/ fully drained", not any(q.pending.glob("*.json")))
        ok("atomicity: active/ fully drained (no orphaned claim)", not any(q.active.glob("*.json")))

        # Exclude the *.manifest.json siblings — a bare glob("*.json") also
        # matches them, and "raceN.manifest.json".stem is "raceN.manifest",
        # not "raceN".
        done_ids = {p.stem for p in q.done.glob("*.json") if not p.name.endswith(".manifest.json")}
        failed_ids = {p.stem for p in q.failed.glob("*.json") if not p.name.endswith(".manifest.json")}
        ok("atomicity: every job accounted for exactly once, none lost",
           len(done_ids | failed_ids) == n,
           f"done={sorted(done_ids)} failed={sorted(failed_ids)}")
        ok("atomicity: no job claimed twice into both done/ and failed/",
           not (done_ids & failed_ids), f"overlap={done_ids & failed_ids}")
        manifests = list(q.done.glob("*.manifest.json")) + list(q.failed.glob("*.manifest.json"))
        ok("atomicity: exactly one manifest per job, no duplicates",
           len(manifests) == n, f"{len(manifests)} manifests for {n} jobs")

        timeline_lines = timeline.read_text().splitlines() if timeline.exists() else []
        launches = Counter(json.loads(line)["job"] for line in timeline_lines)
        ok("atomicity: each job launched exactly once", launches == Counter(control.keys()), str(launches))

        ok("atomicity: both daemons used the one sign-in folder", (q.codex_home / "sessions").is_dir())


def test_dry_run_never_touches_the_queue():
    """Finding: --dry-run used to run through the REAL claim/finalize path
    with a synthetic "dry_run" status, which still renamed real jobs out of
    pending/ into active/ and then into done/ — permanently consuming the
    real queue and blocking a later real re-file as a duplicate id. Now it
    is a pure read: pending/ must be byte-for-byte unchanged afterward."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "dryjob", q.reference)
        before = (q.pending / "dryjob.json").read_bytes()

        # A control that would fail hard if the mock were ever actually
        # invoked — proves --dry-run really never spawns it.
        proc = q.run({"dryjob": "rate_limited"}, "--dry-run")
        ok("dry-run: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("dry-run: reports the job it would claim", "dryjob" in proc.stdout, proc.stdout)
        ok("dry-run: pending/dryjob.json is untouched, byte for byte",
           (q.pending / "dryjob.json").is_file()
           and (q.pending / "dryjob.json").read_bytes() == before)
        ok("dry-run: nothing moved into active/", not any(q.active.glob("*.json")))
        ok("dry-run: nothing moved into done/ or failed/",
           not any(q.done.glob("*.json")) and not any(q.failed.glob("*.json")))
        ok("dry-run: no image ever written to _artsrc/", not any(q.artsrc.rglob("*.png")))


def test_fill_queue_refuses_contradicted_facing_prompt_at_filing():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        rows = [{"id": "badfacing", "rimflow_item_id": "SELFTEST_ARTPIPE",
                 "prompt": "a creature shown in three facings", "facings": "south", "canvas_w": 64, "canvas_h": 64},
                {"id": "cleanfacing", "rimflow_item_id": "SELFTEST_ARTPIPE",
                 "prompt": "a creature, side view", "canvas_w": 64, "canvas_h": 64}]
        art_list = q.root / "art_list.json"
        art_list.write_text(json.dumps(rows))
        r = subprocess.run([sys.executable, str(HERE / "fill_queue.py"), "--input", str(art_list),
                            "--no-subject", "selftest fixture", "--pending-dir", str(q.pending),
                            "--active-dir", str(q.active), "--done-dir", str(q.done),
                            "--failed-dir", str(q.failed)], capture_output=True, text=True, timeout=30)
        ok("fill_queue: 'three facings' prompt refused at filing, loudly",
           "badfacing" in r.stderr and "refused at filing" in r.stderr and not (q.pending / "badfacing.json").exists(),
           r.stdout + r.stderr)
        ok("fill_queue: clean row still filed", (q.pending / "cleanfacing.json").exists(), r.stdout + r.stderr)


def test_fill_queue_refuses_duplicate_id():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        art_list = q.root / "art_list.json"
        art_list.write_text(json.dumps([{
            "id": "dupcheck", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "prompt": "x", "canvas_w": 64, "canvas_h": 64,
        }]))
        fill = [sys.executable, str(HERE / "fill_queue.py"), "--input", str(art_list), "--no-subject", "selftest fixture",
                "--pending-dir", str(q.pending), "--active-dir", str(q.active),
                "--done-dir", str(q.done), "--failed-dir", str(q.failed)]
        first = subprocess.run(fill, capture_output=True, text=True, timeout=30)
        ok("fill_queue: first file succeeds", first.returncode == 0, first.stderr)
        second = subprocess.run(fill, capture_output=True, text=True, timeout=30)
        ok("fill_queue: second identical file is refused as duplicate",
           second.returncode != 0 and "REFUSED duplicate" in second.stderr,
           second.stdout + second.stderr)
        ok("fill_queue: pending/ still has exactly one dupcheck.json",
           len(list(q.pending.glob("dupcheck.json"))) == 1)


def test_load_job_validates_value_shapes_not_just_key_presence():
    """Finding: a job with "canvas": {} used to pass load_job's key-presence
    check cleanly and then KeyError deep inside build_job_prompt() — AFTER a
    worker slot had already been acquired, which used to leak it
    permanently. Catching this at load_job() means process_job never
    reaches ctx.slots.get() for a malformed job at all."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        bad = q.pending / "badcanvas.json"
        common.atomic_write_json(bad, {
            "id": "badcanvas", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "canvas": {}, "prompt": "x",
        })
        try:
            common.load_job(bad)
            ok("load_job: rejects an empty canvas object", False,
               "load_job did not raise for canvas={}")
        except common.JobError as exc:
            ok("load_job: rejects an empty canvas object", True)
            ok("load_job: names the actual problem (canvas)", "canvas" in str(exc), str(exc))

        # And end to end: the daemon must fail this job cleanly rather than
        # crash, and must not leak a slot doing it (proven by a SECOND,
        # healthy job in the same --workers 1 run still completing).
        make_job(q.pending, "healthy", q.reference)
        proc = q.run({}, "--once", "--workers", "1")
        ok("load_job e2e: daemon exits 0 despite the malformed job", proc.returncode == 0, proc.stderr)
        ok("load_job e2e: the malformed job fails cleanly", (q.failed / "badcanvas.json").is_file())
        ok("load_job e2e: a healthy job filed alongside it still completes — no leaked slot",
           (q.done / "healthy.json").is_file())


def test_building_facing_gets_the_top_down_building_clause():
    """A 'building sprite' job with a facing must not be handed the creature
    eye-level side-profile clause (the AncientBlackBox_east job failed twice on it,
    2026-10-03); a creature job still is."""
    b = artpiped.build_job_prompt({"id": "b", "prompt": "RimWorld game building sprite: a crate",
                                   "canvas": {"width": 256, "height": 256}, "facing": "east"})
    c = artpiped.build_job_prompt({"id": "c", "prompt": "a six-legged beast",
                                   "canvas": {"width": 256, "height": 256}, "facing": "east"})
    ok("build_job_prompt: building facing is the top-down building clause",
       "top-down building camera" in b and "eye level" not in b, b[-200:])
    ok("build_job_prompt: creature facing keeps the side-profile clause",
       "eye level" in c and "building camera" not in c, c[-200:])


def test_north_south_facing_clause_names_the_camera_and_the_swimmer_view():
    """ARTPIPE_FACING_COHERENCE_1 (2026-10-26): "we see its BACK" with no camera
    words drew three swimmers' north as a top-down dorsal view. North and south
    must state the camera height, refuse overhead, and carry the swimmer
    end-on sentence; a building job still gets only the building clause."""
    def p(facing, prompt="a long eel-like swimmer"):
        return artpiped.build_job_prompt({"id": "s", "prompt": prompt,
                                          "canvas": {"width": 256, "height": 256}, "facing": facing})
    n, s = p("north"), p("south")
    for name, t in (("north", n), ("south", s)):
        ok(f"build_job_prompt: {name} names the camera height and refuses overhead",
           "own height" in t and "NOT a top-down or overhead view" in t, t[-400:])
    # RIMMANDRAKE_ENACT_DIAGONAL_FRONT_BACK_WHEN_HEAD_ON_SHRINKS_ANIMAL: the owner, 2026-12-02, "If the animal doesn't
    # lend itself to look at head-on, turning it a little diagonal helps." The end-on swimmer sentence failed three
    # judged rounds for Vizhik, Murrin, Vhakk and Heemin (2026-12-01); the diagonal passed (2026-12-02).
    ok("build_job_prompt: north carries the swimmer diagonal-from-behind sentence, no face, never a straight top-down plan",
       artpiped.SWIMMER_NORTH in n and "diagonal" in n and "no eye, face or mouth" in n
       and "never a straight top-down plan" in n and "end-on" not in n, n[-600:])
    ok("build_job_prompt: south carries the swimmer diagonal-in-front sentence with the face, north's does not leak",
       artpiped.SWIMMER_SOUTH in s and artpiped.SWIMMER_NORTH not in s and "diagonal" in s
       and "face" in s and "head-on cross-section" in s, s[-400:])
    b = p("north", "RimWorld game building sprite: a crate")
    ok("build_job_prompt: a building north gets no creature camera or swimmer text",
       "building camera" in b and "swimming creature" not in b and "own height" not in b, b[-300:])
    # ARTPIPE_JOBS_WIRE_BODY_PLAN_CLAUSE: the job carries module; the swimmer clause follows it
    def pm(facing, module):
        return artpiped.build_job_prompt({"id": "s", "prompt": "a creature", "module": module,
                                          "canvas": {"width": 256, "height": 256}, "facing": facing})
    for f, const in (("north", artpiped.SWIMMER_NORTH), ("south", artpiped.SWIMMER_SOUTH)):
        sw, wk, fl = pm(f, "swimmer"), pm(f, "walker"), pm(f, "flyer")
        ok(f"build_job_prompt: a swimmer job's {f} carries the unconditional swimmer sentence",
           "It is a swimming creature:" in sw and "If it is a swimming" not in sw, sw[-400:])
        ok(f"build_job_prompt: a walker/flyer job's {f} has no swimmer text at all",
           "swimming creature" not in wk and "swimming creature" not in fl and "own height" in wk, wk[-300:])
        ok(f"build_job_prompt: a job with no module keeps the old conditional {f} sentence", const in p(f), "")
        ok(f"build_job_prompt: a known swimmer's {f} drops the walker's 'we do not see the length of its back' line",
           "we do not see the length of its back" not in sw and "we do not see the length of its back" in wk, sw[-500:])
    import fill_queue
    ok("fill_queue: module is a known row field", "module" in fill_queue.KNOWN_ROW_FIELDS)
    row = {"id": "t_row", "rimflow_item_id": "X", "prompt": "a creature", "canvas_w": 256, "canvas_h": 256,
           "facings": ["north"], "module": "swimmer", "target_def": "RM_CoolantEel"}
    try:
        jobs = fill_queue.row_to_jobs(row)
        jobs = jobs[0] if isinstance(jobs, tuple) else jobs
        ok("fill_queue: row module lands on the job", all(j.get("module") == "swimmer" for j in jobs), str(jobs)[:200])
    except Exception as e:
        ok("fill_queue: row_to_jobs carries module", False, repr(e))


def test_load_job_refuses_a_facing_job_whose_prompt_contradicts_the_stamp():
    """ARTPIPE_FACING_COHERENCE_1 §1's refusal half.

    build_job_prompt() has stamped explicit per-facing view language onto
    every job carrying a `facing` since 2026-09-14. MEASURED 2026-09-20 over
    the whole done/ queue: 348 jobs carry a facing and **42 of them said
    "top-down" in their own prompt body**, so the model was handed the stamp
    and its contradiction together and allowed to choose. That is the
    mechanism behind "south isn't south, north isn't north", and the stamp
    alone cannot catch it.
    """
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))

        bad = q.pending / "contradicted.json"
        common.atomic_write_json(bad, {
            "id": "contradicted", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "canvas": {"width": 256, "height": 256}, "facing": "north",
            "prompt": "Top-down pawn sprite, three facings: a six-legged beast.",
        })
        try:
            common.load_job(bad)
            ok("load_job: refuses a facing job whose body says 'top-down'", False,
               "load_job did not raise")
        except common.JobError as exc:
            msg = str(exc)
            ok("load_job: refuses a facing job whose body says 'top-down'", True)
            ok("load_job: names BOTH offending phrases, not just the first",
               "top-down" in msg and "three facings" in msg, msg)
            ok("load_job: tells the author what to write instead",
               "rear view" in msg and "eyes toward the viewer" in msg, msg)
            ok("load_job: offers the escape hatch (drop the facing key)",
               "drop the 'facing' key" in msg, msg)

        # A job with per-facing surface language is fine.
        good = q.pending / "surfacelang.json"
        common.atomic_write_json(good, {
            "id": "surfacelang", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "canvas": {"width": 256, "height": 256}, "facing": "north",
            "prompt": "Rear view, seen from behind, no face or eyes visible: a six-legged beast.",
        })
        try:
            common.load_job(good)
            ok("load_job: a per-facing surface prompt passes", True)
        except common.JobError as exc:
            ok("load_job: a per-facing surface prompt passes", False, str(exc))

        # The gate fires ONLY when the job declares a facing — an overhead
        # asset (a floor tile, a map icon) is legitimate and simply has none.
        overhead = q.pending / "overheadtile.json"
        common.atomic_write_json(overhead, {
            "id": "overheadtile", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "canvas": {"width": 256, "height": 256},
            "prompt": "Top-down floor tile, seamless overhead view of cracked sand.",
        })
        try:
            common.load_job(overhead)
            ok("load_job: a facing-less overhead asset is NOT caught", True)
        except common.JobError as exc:
            ok("load_job: a facing-less overhead asset is NOT caught", False, str(exc))

        # End to end: the daemon fails it cleanly and does not leak a slot.
        make_job(q.pending, "healthy_after_contradiction", q.reference)
        proc = q.run({}, "--once", "--workers", "1")
        ok("facing-gate e2e: daemon exits 0 despite the refused job",
           proc.returncode == 0, proc.stderr)
        ok("facing-gate e2e: the contradicted job lands in failed/",
           (q.failed / "contradicted.json").is_file())
        ok("facing-gate e2e: a healthy job alongside it still completes",
           (q.done / "healthy_after_contradiction.json").is_file())


def test_load_job_accepts_and_validates_derive_from():
    """ARTPIPE_FACING_COHERENCE_1 §2's job-schema half: `derive_from` names
    a SIBLING job id (the accepted master), a different contract from
    `reference` (an existing shipped sprite being reskinned) — the two must
    never both apply to one job."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))

        good = q.pending / "derived_north.json"
        common.atomic_write_json(good, {
            "id": "derived_north", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "canvas": {"width": 256, "height": 256}, "facing": "north",
            "derive_from": "derived_east",
            "prompt": "Rear view, seen from behind, no face or eyes visible: a six-legged beast.",
        })
        try:
            job = common.load_job(good)
            ok("load_job: accepts a valid derive_from", job.get("derive_from") == "derived_east")
        except common.JobError as exc:
            ok("load_job: accepts a valid derive_from", False, str(exc))

        both = q.pending / "derived_both.json"
        common.atomic_write_json(both, {
            "id": "derived_both", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "canvas": {"width": 256, "height": 256},
            "derive_from": "derived_east", "reference": str(q.reference),
            "prompt": "a six-legged beast",
        })
        try:
            common.load_job(both)
            ok("load_job: refuses derive_from together with reference", False,
               "load_job did not raise")
        except common.JobError as exc:
            ok("load_job: refuses derive_from together with reference", True)
            ok("load_job: names both fields in the refusal",
               "derive_from" in str(exc) and "reference" in str(exc), str(exc))

        selfref = q.pending / "derived_self.json"
        common.atomic_write_json(selfref, {
            "id": "derived_self", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "canvas": {"width": 256, "height": 256},
            "derive_from": "derived_self",
            "prompt": "a six-legged beast",
        })
        try:
            common.load_job(selfref)
            ok("load_job: refuses derive_from naming the job's own id", False,
               "load_job did not raise")
        except common.JobError as exc:
            ok("load_job: refuses derive_from naming the job's own id", True)
            ok("load_job: names the id in the refusal", "derived_self" in str(exc), str(exc))


def test_claim_next_holds_derived_job_until_master_resolves():
    """ARTPIPE_FACING_COHERENCE_1 §2's scheduling half: a pending job
    carrying `derive_from` must sit UNTOUCHED in pending/ until its master
    has a done manifest AND a real PNG on disk — neither alone is enough."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        derived = q.pending / "holdbeast_north.json"
        common.atomic_write_json(derived, {
            "id": "holdbeast_north", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "reference": None, "derive_from": "holdbeast_east",
            "canvas": {"width": 64, "height": 64},
            "prompt": "a six-legged beast, rear view",
            "style_notes": "", "priority": 100, "background": "transparent",
            "channel": "codex", "facing": "north", "facings": ["north", "south", "east"],
        })

        held = artpiped.claim_next(q.pending, q.active,
                                   done_dir=q.done, failed_dir=q.failed, artsrc_dir=q.artsrc)
        ok("claim_next: a derive_from job is HELD while its master has no verdict at all",
           held is None and derived.is_file())

        # A done manifest ALONE (no PNG yet — e.g. a crash between the two
        # writes) must still hold it.
        common.atomic_write_json(q.done / "holdbeast_east.manifest.json", {"status": "ok"})
        still_held = artpiped.claim_next(q.pending, q.active,
                                         done_dir=q.done, failed_dir=q.failed, artsrc_dir=q.artsrc)
        ok("claim_next: a done manifest with NO master PNG yet still holds the derived job",
           still_held is None and derived.is_file())

        (q.artsrc / "holdbeast_east").mkdir(parents=True)
        make_reference(q.artsrc / "holdbeast_east" / "holdbeast_east.png")
        released = artpiped.claim_next(q.pending, q.active,
                                       done_dir=q.done, failed_dir=q.failed, artsrc_dir=q.artsrc)
        ok("claim_next: released once the master's done manifest AND PNG both exist",
           released is not None and released.name == "holdbeast_north.json"
           and (q.active / "holdbeast_north.json").is_file())


def test_claim_next_releases_derived_job_when_master_failed():
    """A HELD derived job is also released — never stuck forever — once the
    master's OWN failed/ manifest exists; claim_next's job is only to stop
    holding it, not to decide the derived job's own verdict (process_job
    does that — see test_derived_job_routes_to_failed_naming_the_master)."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        derived = q.pending / "failbeast_south.json"
        common.atomic_write_json(derived, {
            "id": "failbeast_south", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "reference": None, "derive_from": "failbeast_east",
            "canvas": {"width": 64, "height": 64},
            "prompt": "a six-legged beast, front view",
            "style_notes": "", "priority": 100, "background": "transparent",
            "channel": "codex", "facing": "south", "facings": ["north", "south", "east"],
        })
        held = artpiped.claim_next(q.pending, q.active,
                                   done_dir=q.done, failed_dir=q.failed, artsrc_dir=q.artsrc)
        ok("claim_next: held while the master has no verdict at all", held is None)

        common.atomic_write_json(q.failed / "failbeast_east.manifest.json",
                                 {"status": "failed", "worker_status": "worker_error"})
        released = artpiped.claim_next(q.pending, q.active,
                                       done_dir=q.done, failed_dir=q.failed, artsrc_dir=q.artsrc)
        ok("claim_next: released once the master's failed/ manifest exists",
           released is not None and released.name == "failbeast_south.json")


def test_derived_job_routes_to_failed_naming_the_master():
    """End to end: a derived job claimed while its master's failed/ manifest
    already exists must land in failed/ with a manifest whose note names
    the failed master (so requeue tooling can see it) — never generating
    anything, never touching codex at all."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        common.atomic_write_json(q.failed / "duddedbeast_east.manifest.json",
                                 {"status": "failed", "worker_status": "worker_error"})
        derived = q.pending / "duddedbeast_north.json"
        common.atomic_write_json(derived, {
            "id": "duddedbeast_north", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "reference": None, "derive_from": "duddedbeast_east",
            "canvas": {"width": 64, "height": 64},
            "prompt": "a six-legged beast, rear view",
            "style_notes": "", "priority": 100, "background": "transparent",
            "channel": "codex", "facing": "north", "facings": ["north", "south", "east"],
        })
        proc = q.run({}, "--once", "--workers", "1")
        ok("derived-master-failed e2e: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("derived-master-failed e2e: the derived job lands in failed/, never done/",
           (q.failed / "duddedbeast_north.json").is_file()
           and not (q.done / "duddedbeast_north.json").is_file())
        manifest_path = q.failed / "duddedbeast_north.manifest.json"
        ok("derived-master-failed e2e: a manifest exists", manifest_path.is_file())
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text())
            ok("derived-master-failed e2e: the manifest names the failed master",
               manifest.get("worker_status") == "master_failed"
               and "duddedbeast_east" in manifest.get("note", ""), manifest)


def test_derived_job_attaches_master_and_skips_reskin_validate_end_to_end():
    """ARTPIPE_FACING_COHERENCE_1 §2, end to end through the real (mocked)
    daemon: a derived job's codex call attaches the MASTER image (an 'edit'
    with no reference on the job), reskin-validate is never invoked for it
    (validator reads "skipped" — no reference to trigger it), and the
    measured near-duplicate distance vs the master lands on the manifest."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        master_scratch = q.artsrc / "duplobeast_east"
        master_scratch.mkdir(parents=True)
        make_reference(master_scratch / "duplobeast_east.png")
        common.atomic_write_json(q.done / "duplobeast_east.manifest.json", {"status": "ok"})

        derived = q.pending / "duplobeast_north.json"
        common.atomic_write_json(derived, {
            "id": "duplobeast_north", "rimflow_item_id": "SELFTEST_ARTPIPE",
            "reference": None, "derive_from": "duplobeast_east",
            "canvas": {"width": 64, "height": 64},
            "prompt": "a six-legged beast, rear view",
            "style_notes": "", "priority": 100, "background": "transparent",
            "channel": "codex", "facing": "north", "facings": ["north", "south", "east"],
        })

        proc = q.run({}, "--once", "--workers", "1")
        ok("derived e2e: daemon exits 0", proc.returncode == 0, proc.stderr)
        manifest_path = q.done / "duplobeast_north.manifest.json"
        ok("derived e2e: the derived job completes (a mutated master is not a duplicate)",
           manifest_path.is_file(),
           [p.name for p in q.done.glob("*")] + [p.name for p in q.failed.glob("*")])
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text())
            ok("derived e2e: reskin-validate was never invoked (no reference on this job)",
               manifest.get("validator") == "skipped", manifest.get("validator"))
            ok("derived e2e: the mode was 'edit' — the master WAS attached to the codex call",
               manifest.get("mode") == "edit", manifest.get("mode"))
            ok("derived e2e: the near-duplicate distance vs the master was recorded",
               isinstance(manifest.get("derive_from_distance"), (int, float)), manifest)


def test_derivation_duplicate_gate_fails_exact_copy_passes_different_image():
    """ARTPIPE_FACING_COHERENCE_1 §2's hard duplicate gate, tested directly
    against `_check_size_and_validate`: a derived job's candidate that is
    really just its master again (a side-profile clone) must FAIL naming
    it; a genuinely different image must PASS — the measured distance is
    recorded on the manifest either way."""
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        master = tdp / "master.png"
        make_reference(master, w=64, h=64)

        clone = tdp / "clone.png"
        shutil.copy2(master, clone)
        job = {"canvas": {"width": 64, "height": 64}, "background": "transparent"}
        res_dup = artpiped._check_size_and_validate({}, job, None, clone, common.DEFAULT_VALIDATOR,
                                                     derive_master_png=master)
        ok("derivation gate: an exact copy of the master FAILS as a duplicate",
           res_dup.get("status") == "failed"
           and res_dup.get("worker_status") == "derivation_duplicate_of_master", res_dup)
        ok("derivation gate: the measured distance is recorded even on failure",
           res_dup.get("derive_from_distance") == 0.0, res_dup)

        from PIL import Image as _Img
        different = tdp / "different.png"
        _d = _Img.new("RGBA", (64, 64), (20, 40, 220, 255))   # textured blue: a flat canvas would be a placeholder
        for _y in range(64):
            for _x in range(64):
                _d.putpixel((_x, _y), (20, 40 + (_x * 11 + _y * 5) % 90, 220, 255))
        _d.save(different)
        res_ok = artpiped._check_size_and_validate({}, job, None, different, common.DEFAULT_VALIDATOR,
                                                    derive_master_png=master)
        ok("derivation gate: a clearly different image PASSES the duplicate gate",
           res_ok.get("status") == "ok", res_ok)
        ok("derivation gate: the measured distance on the pass is above the threshold",
           isinstance(res_ok.get("derive_from_distance"), float)
           and res_ok["derive_from_distance"] > artpiped.DERIVE_DUPLICATE_DISTANCE_THRESHOLD,
           res_ok)
        ok("derivation gate: the advisory palette distance vs the master is recorded too",
           "derive_from_palette_distance" in res_ok, res_ok)


def test_fill_queue_carries_owner_note_canon_na_and_warns_on_unknown():
    """Owner note and canon_na ride onto the job; any other unknown row field is WARNED, never silently dropped."""
    import io
    import contextlib
    row = {"id": "noted", "rimflow_item_id": "SELFTEST_ARTPIPE", "prompt": "a beast", "canvas_w": 64,
           "canvas_h": 64, "owner_note": "four legs only.", "canon_na": "2;4;5", "canon_na_reason": "subspecies",
           "bogus_field": "x"}
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        jobs = fill_queue.row_to_jobs(row, no_subject="selftest fixture")
    j = jobs[0]
    ok("fill_queue: owner_note carried onto the job", j.get("owner_note") == "four legs only.", j)
    ok("fill_queue: canon_na parsed to ints + reason carried",
       j.get("canon_na") == [2, 4, 5] and j.get("canon_na_reason") == "subspecies", j)
    ok("fill_queue: unknown field warned (named) on stderr", "bogus_field" in err.getvalue(), err.getvalue())
    ok("fill_queue: unknown field not carried", "bogus_field" not in j)
    err2 = io.StringIO()
    with contextlib.redirect_stderr(err2):
        fill_queue.row_to_jobs(dict(row, bogus_field="", canon_na="", owner_note=""), no_subject="selftest fixture")
    ok("fill_queue: no warning when only known fields", "WARNING" not in err2.getvalue(), err2.getvalue())
    with tempfile.TemporaryDirectory() as td:
        base = {"id": "x", "rimflow_item_id": "S", "canvas": {"width": 8, "height": 8}, "prompt": "p"}
        for bad in ({"owner_note": 5}, {"canon_na": "2"}, {"canon_na": [1.5]}, {"canon_na_reason": 3}):
            pth = Path(td) / "x.json"
            pth.write_text(json.dumps(dict(base, **bad)))
            try:
                common.load_job(pth)
                ok(f"load_job: rejects {bad}", False)
            except common.JobError:
                ok(f"load_job: rejects {bad}", True)
        pth.write_text(json.dumps(dict(base, owner_note="n", canon_na=[2, "Exact text"], canon_na_reason="r")))
        ok("load_job: accepts valid owner_note/canon_na", common.load_job(pth)["canon_na"] == [2, "Exact text"])


def test_fill_queue_derives_north_south_from_east_master():
    """ARTPIPE_FACING_COHERENCE_1 §2's fill_queue half: a multi-facing row
    with an 'east' facing gets east as the fresh master; north/south carry
    `derive_from` pointing at it and gain the derivation prompt language;
    east itself never does. --no-derive-facings restores today's behavior."""
    row = {"id": "trioed", "rimflow_item_id": "SELFTEST_ARTPIPE",
           "prompt": "a six-legged desert beast", "canvas_w": 256, "canvas_h": 256,
           "facings": ["north", "south", "east"]}

    jobs = fill_queue.row_to_jobs(row, no_subject="selftest fixture")
    by_facing = {j["facing"]: j for j in jobs}
    ok("fill_queue derive: east carries no derive_from (it is the master)",
       "derive_from" not in by_facing["east"], by_facing["east"])
    ok("fill_queue derive: north derives from the east job id",
       by_facing["north"].get("derive_from") == "trioed_east", by_facing["north"])
    ok("fill_queue derive: south derives from the east job id",
       by_facing["south"].get("derive_from") == "trioed_east", by_facing["south"])
    ok("fill_queue derive: north's prompt gains the derivation language",
       by_facing["north"]["prompt"].startswith(fill_queue.DERIVE_PROMPT_PREFIX)
       and row["prompt"] in by_facing["north"]["prompt"], by_facing["north"]["prompt"])
    ok("fill_queue derive: east's prompt is untouched",
       by_facing["east"]["prompt"] == row["prompt"], by_facing["east"]["prompt"])

    jobs_off = fill_queue.row_to_jobs(row, derive_facings=False, no_subject="selftest fixture")
    ok("fill_queue derive: --no-derive-facings omits derive_from entirely",
       all("derive_from" not in j for j in jobs_off), jobs_off)

    # Every job produced this way must actually pass common.load_job — the
    # real chokepoint every route goes through, not just row_to_jobs' own
    # idea of a well-formed job.
    for j in jobs:
        p = Path(tempfile.mkstemp(suffix=".json")[1])
        try:
            p.write_text(json.dumps(j))
            p = p.rename(p.with_name(f"{j['id']}.json"))
            common.load_job(p)
            ok(f"fill_queue derive: {j['id']} passes common.load_job", True)
        except common.JobError as exc:
            ok(f"fill_queue derive: {j['id']} passes common.load_job", False, str(exc))
        finally:
            p.unlink(missing_ok=True)


class _PlantWorld:
    """A World that knows one plant, one beast and one plant with no text of its own (art/subject.World)."""
    defs = {"RM_Curtain": {}, "RM_Beast": {}, "RM_Mute": {}}
    tex_by_def = {}

    def identify(self, name, originals=()):
        return name, {o: "given" for o in originals or ()}

    def plant_text(self, name):
        return {"RM_Curtain": "A crossbeam of stiff branches carrying a curtain of ribbon-leaves.", "RM_Mute": ""}.get(name)


def test_fill_queue_orders_a_plant_from_its_own_text():
    """RIMMANDRAKE_REDRAW_THE_MAULITH_AS_A_PLANT_MEND_THE_REDRAW: enact_449ef76f_maulith_v1 carried a green placeholder disc, the
    words "match its anatomy, proportions, limb count" and nothing of the plant's text, and came back as a beast with four legs."""
    import subject
    from PIL import Image, ImageDraw
    base = {"rimflow_item_id": "SELFTEST_ARTPIPE", "prompt": "redraw it", "canvas_w": 256, "canvas_h": 256,
            "biome_neutral": "true"}
    nosize = type("NoSize", (), {"_def": lambda *a: None, "size": lambda *a: {"status": "unmeasured"}})()
    creature_words = ("limb", "anatomy", "species", "creature", "animal")
    real_resolve, subject.resolve_canon = subject.resolve_canon, lambda *a, **k: {"match": "none"}
    try:
        with tempfile.TemporaryDirectory() as td:
            painted, disc = Path(td) / "painted.png", Path(td) / "disc.png"
            im = Image.effect_noise((256, 256), 90).convert("RGBA")
            im.save(painted)
            im = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
            ImageDraw.Draw(im).ellipse((50, 50, 205, 205), fill=(90, 110, 70, 255), outline=(20, 20, 20, 255), width=5)
            im.save(disc)

            def one(**kw):
                return fill_queue.row_to_jobs(dict(base, **kw), world=_PlantWorld(), size_resolver=nosize, dry_run=True)[0]
            text = _PlantWorld().plant_text("RM_Curtain")
            for name, kw in (("alone", {}), ("with a guide picture", {"canon_reference": [str(painted)]}),
                             ("as an edit", {"reference": str(painted)}), ("derived", {"derive_from": "a_done_job"})):
                j = one(id="p", target_def="RM_Curtain", **kw)
                ok(f"a-plant-order-carries-the-plants-own-text ({name})", text in j["prompt"], j["prompt"])
                ok(f"a-plant-order-speaks-of-no-body ({name})",
                   not [w for w in creature_words if w in j["prompt"].lower()], j["prompt"])
                ok(f"the-text-beats-the-picture ({name})", bool(kw) == ("the text is right" in j["prompt"]), j["prompt"])
            j = one(id="p", target_def="RM_Curtain", **{"prompt": f"Draw it. {text}"})
            ok("a-plant-order-carries-the-plants-own-text (an order that holds it already says it once)",
               j["prompt"].count(text) == 1, j["prompt"])
            try:
                one(id="p", target_def="RM_Mute")
                ok("a-plant-with-no-text-is-refused", False, "accepted")
            except ValueError as exc:
                ok("a-plant-with-no-text-is-refused", "REPAIR" in str(exc) and "description" in str(exc), str(exc))
            j = one(id="b", target_def="RM_Beast", canon_reference=[str(painted)])
            ok("STAYS GREEN: a beast's order still asks for its anatomy", j["prompt"].startswith(fill_queue.CANON_PROMPT_PREFIX),
               j["prompt"])
            for target in ("RM_Curtain", "RM_Beast"):
                j = one(id="d", target_def=target, canon_reference=[str(disc)])
                ok(f"a-placeholder-guides-no-drawing ({target})",
                   not j.get("canon_reference") and "attached" not in j["prompt"].lower(), j)
    finally:
        subject.resolve_canon = real_resolve


def test_fill_queue_binds_every_job_to_its_subject():
    """ART_SUBJECT_RESOLVER_1: a row with no target_def is refused; a bound row's jobs carry
    target_def + original names + texPath + install_to; canon_reference rides as guidance (never
    `reference`), gets the canon prompt prefix, passes load_job, and is what the daemon attaches."""
    base = {"rimflow_item_id": "SELFTEST_ARTPIPE", "prompt": "a six-legged desert beast",
            "canvas_w": 256, "canvas_h": 256, "biome_neutral": "true"}
    try:
        fill_queue.row_to_jobs(dict(base, id="nosubj"), world=False)
        ok("fill_queue bind: a row with no target_def is refused", False, "accepted")
    except ValueError as exc:
        ok("fill_queue bind: a row with no target_def is refused", "target_def" in str(exc), str(exc))
    j = fill_queue.row_to_jobs(dict(base, id="glyph"), no_subject="a UI glyph", world=False)[0]
    ok("fill_queue bind: --no-subject records why on the job", j.get("no_subject") == "a UI glyph", j)
    with tempfile.TemporaryDirectory() as td:
        img = Path(td) / "canon_1.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n")
        row = dict(base, id="bound", target_def="RSW_Beast", target_original="Beast; canon:beast",
                   target_texpath="Things/Pawn/Animal/Beast/Beast", facings=["east", "north"],
                   install_to="src/RimStarWars/X/Textures/Things/Pawn/Animal/Beast/Beast_{facing}.png",
                   canon_reference=[str(img)])
        jobs = {x["facing"]: x for x in fill_queue.row_to_jobs(row, world=False)}
        e = jobs["east"]
        ok("fill_queue bind: target_def and BOTH original names ride on the job",
           e.get("target_def") == "RSW_Beast" and e.get("target_original") == ["Beast", "canon:beast"], e)
        ok("fill_queue bind: target_texpath rides on the job",
           e.get("target_texpath") == "Things/Pawn/Animal/Beast/Beast", e)
        ok("fill_queue bind: install_to substitutes the facing",
           e.get("install_to", "").endswith("Beast_east.png") and jobs["north"]["install_to"].endswith("Beast_north.png"), e)
        ok("fill_queue bind: canon images are canon_reference, never reference",
           e.get("canon_reference") == [str(img.resolve())] and e.get("reference") is None, e)
        ok("fill_queue bind: the east master's prompt says the attachment is a canon reference",
           e["prompt"].startswith(fill_queue.CANON_PROMPT_PREFIX), e["prompt"][:80])
        ok("fill_queue bind: a derived facing keeps the derivation prompt, not the canon one",
           jobs["north"]["prompt"].startswith(fill_queue.DERIVE_PROMPT_PREFIX), jobs["north"]["prompt"][:80])
        ok("daemon: canon_attachment returns the first existing canon image",
           common.canon_attachment(e) == img.resolve(), common.canon_attachment(e))
        free = fill_queue.row_to_jobs(dict(base, id="free", canon_reference=[str(img)]), no_subject="no def yet",
                                      world=False)[0]
        ok("fill_queue bind: a row with no subject keeps its canon_reference picture (it was drawn without it)",
           common.canon_attachment(free) == img.resolve(), free)
        p = Path(td) / "bound_east.json"
        p.write_text(json.dumps(e))
        try:
            common.load_job(p)
            ok("fill_queue bind: a bound job passes common.load_job", True)
        except common.JobError as exc:
            ok("fill_queue bind: a bound job passes common.load_job", False, str(exc))
        p.write_text(json.dumps(dict(e, target_original="Beast")))
        try:
            common.load_job(p)
            ok("load_job: target_original as a bare string is refused", False, "accepted")
        except common.JobError as exc:
            ok("load_job: target_original as a bare string is refused", "target_original" in str(exc), str(exc))
        try:
            fill_queue.row_to_jobs(dict(row, id="badcanon", canon_reference=[str(Path(td) / "nope.png")]),
                                   world=False)
            ok("fill_queue bind: a dangling canon_reference is refused", False, "accepted")
        except ValueError as exc:
            ok("fill_queue bind: a dangling canon_reference is refused", "canon_reference" in str(exc), str(exc))


# --------------------------------------------------------------------------
# in-process detector/helper unit checks — cheap, no subprocess needed
# --------------------------------------------------------------------------

def test_detector_meter_thresholds():
    """note_meters() now consumes codex_grumpiness.read_meters()'s own
    flattened return shape (`{"ok":.., "secondary_used_percent":..,
    "primary_used_percent":..}`), not a raw rate_limits object — see
    test_meters_flow_end_to_end for the real rollout-format proof; this is
    the pure threshold-logic check."""
    d = artpiped.Detector()
    just_above_warn = artpiped.WEEKLY_WARN + 1.0
    d.note_meters({"ok": True, "secondary_used_percent": just_above_warn, "primary_used_percent": 10.0})
    ok("detector: just above WEEKLY_WARN warns but does not block", not d.admission_blocked())
    ok("detector: warn is logged once", d.warn_logged)

    d2 = artpiped.Detector()
    just_above_refuse = artpiped.WEEKLY_REFUSE + 0.5
    d2.note_meters({"ok": True, "secondary_used_percent": just_above_refuse, "primary_used_percent": 10.0})
    ok("detector: just above WEEKLY_REFUSE refuses new claims", d2.admission_blocked() and d2.refuse_new)

    d3 = artpiped.Detector()
    just_above_stop = artpiped.WEEKLY_STOP + 0.1
    d3.note_meters({"ok": True, "secondary_used_percent": just_above_stop, "primary_used_percent": 10.0})
    ok("detector: just above WEEKLY_STOP is a full stop", d3.admission_blocked() and d3.stop_all)

    d4 = artpiped.Detector()
    just_above_drop_n1 = artpiped.FIVE_H_DROP_N1 + 1.0
    d4.note_meters({"ok": True, "secondary_used_percent": 5.0, "primary_used_percent": just_above_drop_n1})
    ok("detector: just above FIVE_H_DROP_N1 drops concurrency to 1", d4.current_n(3) == 1)

    d5 = artpiped.Detector()
    reset_at = time.time() + 9999
    just_above_sleep = artpiped.FIVE_H_SLEEP + 0.5
    d5.note_meters({"ok": True, "secondary_used_percent": 5.0,
                     "primary_used_percent": just_above_sleep, "primary_resets_at": reset_at})
    ok("detector: just above FIVE_H_SLEEP sleeps until resets_at",
       d5.admission_blocked() and d5.sleep_until == reset_at)

    d6 = artpiped.Detector()
    ok("detector: missing meter data blocks nothing (ignorance != 0%)",
       not d6.admission_blocked())
    d6.note_meters(None)
    ok("detector: None meters is a no-op", not d6.admission_blocked())
    d6.note_meters({"ok": False, "reason": "no rollout file found under this CODEX_HOME"})
    ok("detector: codex_grumpiness' own ok:False 'no data' shape is also a no-op",
       not d6.admission_blocked())


def test_meters_flow_end_to_end_through_codex_grumpiness():
    """Below-cap note honored via reuse: rather than re-implementing the
    rollout-parsing artpiped.py now imports
    generating-images/scripts/codex_grumpiness.py (MandrakeWorkflows) for it. This proves
    the WHOLE chain works with that module's REAL rollout shape: mock writes
    a rollout the way codex_grumpiness actually reads it
    (payload.rate_limits, not a bare top-level key) -> the daemon's
    read_meters() call parses it -> Detector.note_meters() reacts to it."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "meterjob", q.reference)
        # ARTPIPE_CONSOLE_REDESIGN_1: the old row-2 WARN-band print (fired at
        # bare WEEKLY_WARN, no ceiling) is gone entirely — a mid WARN..REFUSE
        # reading now produces no console line at all; only an actual
        # admission-affecting transition does (console._quota_diff_lines).
        # Overridden into the REFUSE band instead, so this still proves the
        # real value was read AND that it surfaces as a live console line —
        # the job itself was already claimed before this reading lands, so
        # refuse_new (which only blocks a NEW claim) never touches it.
        refuse_band_value = artpiped.WEEKLY_REFUSE + 0.5
        proc = q.run({"meterjob": {"behavior": "ok", "weekly": refuse_band_value}}, "--once", "--workers", "1")
        ok("meters e2e: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("meters e2e: job succeeds (a refuse-band weekly reading doesn't fail the job itself)",
           (q.done / "meterjob.json").is_file())

        manifest = q.done / "meterjob.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            after = m.get("meter_after") or {}
            ok("meters e2e: meter_after was actually read (ok:True) through codex_grumpiness",
               after.get("ok") is True, str(after))
            ok("meters e2e: secondary_used_percent reflects the mock's override",
               after.get("secondary_used_percent") == refuse_band_value, str(after))
        ok("meters e2e: the refuse-band transition surfaces as a 'codex: weekly' console line",
           "codex: weekly" in proc.stdout, proc.stdout)


def test_meter_after_never_reads_a_previous_jobs_rollout():
    """Below-cap note: meter_after used to read the newest rollout under a
    codex_home with NO floor — a worker that died before writing its own
    rollout would leave read_meters() reading whatever a PREVIOUS job on
    that reused slot last wrote, misattributing its meters to this job.
    Fixed by codex_grumpiness.read_meters(codex_home, after_mtime=...).
    Proven here directly at the read_meters level: an old rollout written
    before `after_mtime` must not be returned."""
    import codex_grumpiness
    with tempfile.TemporaryDirectory() as td:
        home = Path(td) / "codex_home"
        day_dir = home / "sessions" / "2026" / "01" / "01"
        day_dir.mkdir(parents=True)
        old_rollout = day_dir / "rollout-1-old.jsonl"
        old_rollout.write_text(json.dumps({
            "payload": {"type": "token_count", "info": {},
                        "rate_limits": {"primary": {"used_percent": 1.0},
                                        "secondary": {"used_percent": 1.0}}},
        }) + "\n")
        # Backdate it well before "job_started_at" below.
        old_time = time.time() - 100
        os.utime(old_rollout, (old_time, old_time))

        job_started_at = time.time()
        result = codex_grumpiness.read_meters(home, after_mtime=job_started_at)
        ok("meter_after: an old rollout (written before this job even started) "
           "is NOT returned for it", not result.get("ok"), str(result))

        # A rollout written AFTER job_started_at (simulating this job's own
        # worker actually producing one) IS returned.
        new_rollout = day_dir / "rollout-2-new.jsonl"
        new_rollout.write_text(json.dumps({
            "payload": {"type": "token_count", "info": {},
                        "rate_limits": {"primary": {"used_percent": 2.0},
                                        "secondary": {"used_percent": 3.0}}},
        }) + "\n")
        result2 = codex_grumpiness.read_meters(home, after_mtime=job_started_at)
        ok("meter_after: a rollout written by THIS job's own worker is returned",
           result2.get("ok") is True and result2.get("secondary_used_percent") == 3.0,
           str(result2))


def test_detector_wall_clock_halving():
    d = artpiped.Detector()
    slow = artpiped.BASELINE_WALL_CLOCK_S * artpiped.WALL_CLOCK_MULTIPLIER + 1
    for _ in range(2):
        d.note_wall_clock(slow, configured_n=4)
    ok("detector: two slow requests do not yet halve N", d.current_n(4) == 4)
    d.note_wall_clock(slow, configured_n=4)
    ok("detector: three consecutive >2x-baseline requests halve N", d.current_n(4) == 2)


def test_row6_timeout_language_never_reads_as_rate_limited():
    ok("row6: ordinary timeout text never matches the rate-limit detector",
       not artpiped._looks_rate_limited(
           "ERROR codex exec exceeded 150s after 151s and nothing new reached generated_images/"))
    ok("row6: an explicit TooManyRequests string DOES match",
       artpiped._looks_rate_limited("codex: TooManyRequests - rate limited"))
    # the image service's own words of 2026-12-22: missed, they burned three quick retries instead of a pause
    for text in ("error=image generation failed: http 429 Too Many Requests: Some(...)",
                 "Both image generation attempts failed with HTTP 429 rate_limit_exceeded. No PNG was produced.",
                 "Rate limit reached for gpt-image-2-codex (for limit gpt-image) on tokens per min (TPM)"):
        ok(f"row6: the image service's 429 words match: {text[:40]}", artpiped._looks_rate_limited(text))
    # the allowance's own words: unmatched, the job was filed in failed/ for good (22 jobs, 2026-09-18)
    for text in ("ERROR: You've hit your usage limit. Visit the settings page or try again at 2:14 PM.",
                 'error=image generation failed: Some("{\\"error\\": {\\"type\\": \\"usage_limit_reached\\"}}")'):
        ok(f"row6: a spent allowance pauses, it fails no job: {text[:40]}", artpiped._looks_rate_limited(text))


def test_a_safety_refusal_is_final():
    """The image service's safety system said no: one attempt, no firmer prompt, and a status that no requeue takes
    (requeue_flakes takes worker_error)."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "refusedjob", q.reference)
        proc = q.run({"refusedjob": "safety_refused"}, "--once", "--workers", "1")
        man = q.failed / "refusedjob.manifest.json"
        m = json.loads(man.read_text()) if man.is_file() else {}
        ok("safety: the refused job is failed after one attempt", m.get("daemon_attempts") == 1,
           str(m)[:400] or proc.stdout + proc.stderr)
        ok("safety: its status is one that no requeue takes", m.get("worker_status") == "worker_reported_fail",
           str(m.get("worker_status")))
        ok("safety: its note names the refusal", "safety system" in str(m.get("note")), str(m.get("note")))


def test_rate_limit_marker_strips_prompt_echo_but_not_real_refusals():
    """Finding: _looks_rate_limited used to substring-match the WHOLE
    combined output, which under --verbose (or any failure dump) includes
    up to 4000 chars of raw transcript that routinely echoes the prompt
    back verbatim — a benign prompt phrase could trigger a permanent
    account hard-stop. Pure unit check of the mitigation (see
    test_prompt_echo_does_not_cause_false_hard_stop for the same thing
    proven through the real daemon subprocess)."""
    prompt = "a rusted valve; note the valve was rate limited to reduce flow"
    transcript_with_echo_only = f"--- last codex output ---\n{prompt}\nOK saved"

    ok("marker: stripping the prompt suppresses its own echoed phrasing",
       not artpiped._looks_rate_limited(transcript_with_echo_only, prompt))
    # Sanity: without stripping, the SAME text really would have triggered —
    # proving the mitigation does something, not vacuously passing because
    # the tightened marker list alone already missed it.
    ok("marker: (sanity) the unstripped haystack really did contain the phrase",
       artpiped._looks_rate_limited(transcript_with_echo_only, None))

    real_refusal = transcript_with_echo_only + "\ncodex: TooManyRequests"
    ok("marker: a genuine refusal alongside the same prompt still triggers",
       artpiped._looks_rate_limited(real_refusal, prompt))


# --------------------------------------------------------------------------
# fresh-review fixes (cf488dd8 -> this pass): 9 findings + Gemini backend
# --------------------------------------------------------------------------















def test_requeued_job_leaves_status_in_flight():
    """ARTPIPED_STATUS_FIX_PHANTOM_INFLIGHT (2026-10-26): a COULD_NOT_START result goes back to pending/
    and skips finalize_job, so nothing popped its in-flight entry — the live status file showed
    artfeed_RUT_NeebrayMeat_v1 'in flight' for 21530 s with no worker. Console.job_requeued must clear it
    without counting an ok/failed result, and main()'s requeue branch must call it."""
    import console as console_mod
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        status = console_mod.StatusFile(tdp / "status", pid=4242)
        log = console_mod.RunLog.open(tdp / "logs")
        con = console_mod.Console(lambda: 1, 1, log, status, time.time())
        con.job_started("phantomjob", "generate", "codex", 300)
        con.tick(force=True)
        snap = json.loads(status.path.read_text())
        ok("requeue: instrument sees the job in flight before the requeue",
           [e.get("id") for e in snap.get("in_flight", [])] == ["phantomjob"], json.dumps(snap))
        con.job_requeued("phantomjob")
        con.tick(force=True)
        snap = json.loads(status.path.read_text())
        ok("requeue: status in_flight is empty after job_requeued", snap.get("in_flight") == [],
           json.dumps(snap))
        ok("requeue: counted as neither ok nor failed",
           snap.get("session", {}).get("ok") == 0 and snap.get("session", {}).get("failed") == 0,
           json.dumps(snap.get("session")))
        con.close()
    src = (HERE / "artpiped.py").read_text()
    branch = src[src.index("== COULD_NOT_START:"):]
    branch = branch[:branch.index("continue")]
    ok("requeue: main()'s COULD_NOT_START branch calls console_obj.job_requeued before continue",
       "console_obj.job_requeued(" in branch, branch[:400])




def test_reference_less_job_size_mismatch_is_caught():
    """Finding: a reference-less job used to accept ANY returned image as
    ok — validate_sprite.py is skipped entirely with no reference, and
    nothing else checked the size. The image tool is KNOWN to ignore
    requested size (design addendum §2.3) — this is the normal case."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "norefwrongsize"
        make_job(q.pending, job_id, None)  # no reference -> generate, validator skipped
        proc = q.run({job_id: "wrong_size"}, "--once", "--workers", "1")
        ok("size-check: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("size-check: a reference-less job with a size mismatch FAILS, never a silent ok",
           (q.failed / f"{job_id}.json").is_file())
        manifest = q.failed / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("size-check: worker_status is size_mismatch",
               m.get("worker_status") == "size_mismatch", str(m))
            ok("size-check: width/height recorded in the manifest",
               m.get("width") == 32 and m.get("height") == 32, str(m))


def test_oversized_same_aspect_is_downscaled_and_kept():
    """ARTPIPE_DOWNSCALE_INSTEAD_OF_REJECT_1: an oversized-but-same-aspect
    render (the image tool's real failure mode — returning its own native
    size for a job that asked for something smaller, same aspect ratio) is
    downscaled to the job's canvas and KEPT, not discarded. This is the bug
    the item was filed against: a real, paid-for render used to be thrown
    away for being the wrong size alone."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "oversizedsameaspect"
        make_job(q.pending, job_id, None)  # default canvas 64x64, no reference
        proc = q.run({job_id: "oversized_same_aspect"}, "--once", "--workers", "1")
        ok("oversize-downscale: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("oversize-downscale: the job is KEPT (done/), not discarded",
           (q.done / f"{job_id}.json").is_file(),
           "expected done/, found in failed/ instead" if (q.failed / f"{job_id}.json").is_file()
           else "not in done/ or failed/")
        manifest = q.done / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("oversize-downscale: status is ok", m.get("status") == "ok", str(m))
            ok("oversize-downscale: width/height recorded at the JOB's canvas, not the source",
               m.get("width") == 64 and m.get("height") == 64, str(m))
            ok("oversize-downscale: manifest records what it was downscaled from",
               m.get("downscaled_from") == "128x128", str(m))
        out_png = q.artsrc / job_id / f"{job_id}.png"
        if out_png.is_file():
            w, h, _ = pnglib.read_png(str(out_png))
            ok("oversize-downscale: the file AT out_png's path is now the target size",
               (w, h) == (64, 64), f"{w}x{h}")
        preserved = q.artsrc / job_id / f"{job_id}_source_128x128.png"
        ok("oversize-downscale: the oversized ORIGINAL is preserved alongside, never lost",
           preserved.is_file())
        if preserved.is_file():
            w, h, _ = pnglib.read_png(str(preserved))
            ok("oversize-downscale: the preserved original is really the full 128x128 render",
               (w, h) == (128, 128), f"{w}x{h}")


def test_oversized_wrong_aspect_still_rejected():
    """The downscale fix is narrow: an oversized render whose aspect ratio
    does not match the job's canvas is NOT auto-cropped or squashed — that
    would risk distorting the subject with no human looking. It still fails
    exactly as a size_mismatch always did."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "oversizedwrongaspect"
        make_job(q.pending, job_id, None)
        proc = q.run({job_id: "oversized_wrong_aspect"}, "--once", "--workers", "1")
        ok("oversize-wrong-aspect: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("oversize-wrong-aspect: still refused, not silently squashed to fit",
           (q.failed / f"{job_id}.json").is_file())
        manifest = q.failed / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("oversize-wrong-aspect: worker_status is size_mismatch",
               m.get("worker_status") == "size_mismatch", str(m))
            ok("oversize-wrong-aspect: real source dimensions recorded, not the canvas",
               m.get("width") == 128 and m.get("height") == 96, str(m))
        out_png = q.artsrc / job_id / f"{job_id}.png"
        if out_png.is_file():
            w, h, _ = pnglib.read_png(str(out_png))
            ok("oversize-wrong-aspect: the file on disk was never overwritten/resized",
               (w, h) == (128, 96), f"{w}x{h}")


def test_reference_less_job_correct_size_still_passes():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "norefrightsize"
        make_job(q.pending, job_id, None)
        proc = q.run({job_id: "ok"}, "--once", "--workers", "1")
        ok("size-check: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("size-check: a reference-less job with the RIGHT size still passes",
           (q.done / f"{job_id}.json").is_file())
        manifest = q.done / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("size-check: width/height recorded even on the happy path",
               m.get("width") == 64 and m.get("height") == 64, str(m))
            ok("size-check: validator is 'skipped' (no reference), not a silent PASS",
               m.get("validator") == "skipped", str(m))


def test_worker_self_report_folded_into_manifest_and_detects_row1():
    """Finding: the worker's --output-last-message file was never READ,
    only deleted. Its structured content must fold into the daemon's own
    manifest and participate in row 1 detection — the spec names "-o last
    message" as a detection source, not just the raw transcript."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "refusedinmanifest"
        make_job(q.pending, job_id, q.reference, refusals=artpiped.RATE_LIMIT_REQUEUES)
        proc = q.run({job_id: "refused_rate_limit_in_manifest"}, "--once", "--workers", "1")
        # Finding 5: this hard-stops the codex Detector, but nothing else
        # was queued behind it — pending/ drains clean, so the daemon
        # correctly exits 0 (a wedge that leaves no work behind is not
        # "abandoned work"; see test_row1_rate_limit_hard_stop for the
        # contrasting case where real work IS left pending).
        ok("self-report: daemon exits 0 — the hard stop happened but nothing "
           "was left pending behind it", proc.returncode == 0, proc.stdout + proc.stderr)
        # ARTPIPE_CONSOLE_REDESIGN_1: the old field-dump line ("hard_stop=True
        # ...") is gone; the equivalent honest surface is §4.3's own
        # transition line, fired the moment note_rate_limited() latches it.
        ok("self-report: the hard stop still surfaces honestly as a console line",
           "codex: TooManyRequests" in proc.stdout, proc.stdout)
        manifest = q.failed / f"{job_id}.manifest.json"
        ok("self-report: job fails", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("self-report: detector_row is 1 — caught via the -o last-message note, "
               "not the (clean) transcript", m.get("detector_row") == 1, str(m))
            wsr = m.get("worker_self_report") or {}
            ok("self-report: the worker's own manifest is folded into the daemon's",
               wsr.get("status") == "refused" and "TooManyRequests" in (wsr.get("note") or ""),
               str(wsr))


def test_detector_deescalates_after_fresh_healthy_reading():
    """Finding: one refuse-band weekly reading used to wedge
    refuse_new/n_override FOREVER, even after the window resets. Every
    threshold must be RECOMPUTED from the current reading — only row 1's
    pause outlasts a healthy reading."""
    d = artpiped.Detector()
    # A reading just above WEEKLY_STOP is the stop_all band, distinct from
    # the WEEKLY_REFUSE..WEEKLY_STOP refuse_new band a different assertion
    # below covers.
    just_above_stop = artpiped.WEEKLY_STOP + 0.1
    d.note_meters({"ok": True, "secondary_used_percent": just_above_stop, "primary_used_percent": 10.0})
    ok("deescalate: just above WEEKLY_STOP sets stop_all", d.stop_all and d.admission_blocked())

    d.note_meters({"ok": True, "secondary_used_percent": 1.0, "primary_used_percent": 1.0})
    ok("deescalate: a fresh 1% reading clears stop_all/refuse_new",
       not d.stop_all and not d.refuse_new and not d.admission_blocked())

    d1b = artpiped.Detector()
    refuse_band_value = (artpiped.WEEKLY_REFUSE + artpiped.WEEKLY_STOP) / 2.0
    d1b.note_meters({"ok": True, "secondary_used_percent": refuse_band_value, "primary_used_percent": 10.0})
    ok("deescalate: mid REFUSE..STOP band sets refuse_new, not stop_all",
       d1b.refuse_new and not d1b.stop_all and d1b.admission_blocked())
    d1b.note_meters({"ok": True, "secondary_used_percent": 1.0, "primary_used_percent": 1.0})
    ok("deescalate: a fresh 1% reading clears refuse_new too",
       not d1b.refuse_new and not d1b.admission_blocked())

    d2 = artpiped.Detector()
    just_above_drop_n1 = artpiped.FIVE_H_DROP_N1 + 1.0
    d2.note_meters({"ok": True, "secondary_used_percent": 5.0, "primary_used_percent": just_above_drop_n1})
    ok("deescalate: just above FIVE_H_DROP_N1 drops to N=1", d2.current_n(4) == 1)
    d2.note_meters({"ok": True, "secondary_used_percent": 5.0, "primary_used_percent": 5.0})
    ok("deescalate: a fresh low five-hour reading restores full N",
       d2.current_n(4) == 4 and d2.n_override is None and d2.sleep_until is None)

    d3 = artpiped.Detector()
    d3.note_rate_limited()
    ok("deescalate: hard_stop is set", d3.hard_stop)
    d3.note_meters({"ok": True, "secondary_used_percent": 1.0, "primary_used_percent": 1.0})
    ok("deescalate: a healthy meter reading does not end row 1's pause", d3.hard_stop and d3.admission_blocked())


def test_detector_resets_at_coercion_never_crashes():
    """Finding: an ISO-string resets_at would TypeError the main thread
    comparing `time.time() < sleep_until`; a seconds-remaining value would
    silently no-op the sleep forever. Anything not a plain numeric epoch is
    treated as unknown — logged, falls back to the milder N=1 action,
    never crashes."""
    # Must be >= FIVE_H_SLEEP so note_meters() actually enters the
    # resets_at-coercion branch under test — below it, the elif
    # FIVE_H_DROP_N1 branch would set n_override=1 unconditionally and the
    # assertions below would pass without ever exercising coercion at all.
    just_above_sleep = artpiped.FIVE_H_SLEEP + 0.5
    d = artpiped.Detector()
    d.note_meters({"ok": True, "secondary_used_percent": 5.0, "primary_used_percent": just_above_sleep,
                   "primary_resets_at": "2026-09-10T00:00:00Z"})
    ok("resets_at: an ISO string does not crash the detector — reaching this line IS the proof",
       True)
    ok("resets_at: an unusable resets_at falls back to N=1, never a trusted sleep",
       d.sleep_until is None and d.n_override == 1)

    d2 = artpiped.Detector()
    d2.note_meters({"ok": True, "secondary_used_percent": 5.0, "primary_used_percent": just_above_sleep,
                    "primary_resets_at": None})
    ok("resets_at: a missing resets_at falls back to N=1, never crashes",
       d2.sleep_until is None and d2.n_override == 1)

    d3 = artpiped.Detector()
    d3.note_meters({"ok": True, "secondary_used_percent": 5.0, "primary_used_percent": just_above_sleep,
                    "primary_resets_at": {"weird": "object"}})
    ok("resets_at: non-scalar garbage does not crash the detector, falls back",
       d3.sleep_until is None and d3.n_override == 1)

    d4 = artpiped.Detector()
    good_epoch = time.time() + 500
    d4.note_meters({"ok": True, "secondary_used_percent": 5.0, "primary_used_percent": just_above_sleep,
                    "primary_resets_at": good_epoch})
    ok("resets_at: a genuine numeric epoch IS trusted and used directly",
       d4.sleep_until == good_epoch and d4.n_override is None)


def test_detector_weekly_resets_at_self_heals_the_wedge():
    """ARTPIPE_QUOTA_RESET_WEDGE_1: note_meters()'s only OTHER caller is
    finalize_job of a COMPLETING codex job, but admission_blocked() refuses
    every NEW codex claim once refuse_new/stop_all is set -- so without some
    independent signal, nothing could ever write a fresh rollout (only a
    codex job running does that) and nothing could ever call note_meters()
    again either. The daemon's own idle refresh (DEFAULT_METER_REFRESH_
    INTERVAL_S) only re-reads whatever rollout already sits on disk, so it
    could poll forever and still see the same stale reading -- the wedge
    only ever cleared if an OUTSIDE process (a human's manual `codex exec`
    in the same leased codex_home) happened to refresh it, or on a daemon
    restart. codex_grumpiness.classify() already reports secondary_resets_at
    (the weekly window's own reset deadline, the same shape primary_resets_at
    already uses for row 3's sleep_until) in every reading -- note_meters()
    now remembers it, and admission_blocked() treats a remembered weekly
    reset time that has already passed as no longer worth blocking on, so
    the daemon can admit one job past its own known deadline and let that
    job's OWN completion produce a genuinely fresh reading. No extra API
    call, no guessed poll cadence -- just trusting the deadline Codex
    itself already reported."""
    d = artpiped.Detector()
    future_reset = time.time() + 9999
    just_above_stop = artpiped.WEEKLY_STOP + 0.1
    d.note_meters({"ok": True, "secondary_used_percent": just_above_stop,
                    "primary_used_percent": 10.0, "secondary_resets_at": future_reset})
    ok("weekly reset: still blocked while the remembered reset time is in the future",
       d.admission_blocked() and d.stop_all)

    d2 = artpiped.Detector()
    past_reset = time.time() - 5.0
    d2.note_meters({"ok": True, "secondary_used_percent": just_above_stop,
                     "primary_used_percent": 10.0, "secondary_resets_at": past_reset})
    ok("weekly reset: no longer blocked once the remembered weekly reset time has passed, "
       "even though stop_all itself is still the stale True left by the last real reading "
       "(only a fresh note_meters() call is allowed to actually clear it)",
       (not d2.admission_blocked()) and d2.stop_all)

    d3 = artpiped.Detector()
    just_above_refuse = artpiped.WEEKLY_REFUSE + 0.5
    d3.note_meters({"ok": True, "secondary_used_percent": just_above_refuse,
                     "primary_used_percent": 10.0, "secondary_resets_at": past_reset})
    ok("weekly reset: the same self-heal covers refuse_new, not only stop_all",
       (not d3.admission_blocked()) and d3.refuse_new)

    d4 = artpiped.Detector()
    d4.note_meters({"ok": True, "secondary_used_percent": just_above_stop,
                     "primary_used_percent": 10.0})
    ok("weekly reset: with no secondary_resets_at at all (e.g. an older codex_grumpiness, "
       "or a rollout that never carried one), the wedge is honestly unresolved rather than "
       "silently assumed clear -- this is the documented residual, not a regression",
       d4.admission_blocked() and d4.weekly_resets_at is None)

    d5 = artpiped.Detector()
    d5.note_meters({"ok": True, "secondary_used_percent": just_above_stop,
                     "primary_used_percent": 10.0, "secondary_resets_at": "not-a-number"})
    ok("weekly reset: garbage secondary_resets_at is coerced away, never trusted, "
       "same as the existing primary_resets_at coercion",
       d5.admission_blocked() and d5.weekly_resets_at is None)

    d6 = artpiped.Detector()
    d6.note_rate_limited()
    d6.note_meters({"ok": True, "secondary_used_percent": just_above_stop,
                     "primary_used_percent": 10.0, "secondary_resets_at": past_reset})
    ok("weekly reset: row 1's hard_stop is NEVER de-latched by this -- it stays "
       "blocked even past a passed weekly reset deadline, exactly as documented",
       d6.admission_blocked() and d6.hard_stop)


def test_exit_code_zero_on_clean_drain_with_healthy_meters():
    """The contrasting case to the row1/self-report tests above: a
    genuinely clean run — nothing wedged, nothing left behind — must still
    exit 0."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "healthyjob", q.reference)
        proc = q.run({"healthyjob": {"behavior": "ok", "weekly": 10.0}}, "--once", "--workers", "1")
        ok("exit-code: a genuinely clean drain exits 0", proc.returncode == 0,
           proc.stdout + proc.stderr)
        # ARTPIPE_CONSOLE_REDESIGN_1 §4.5: "CLEAN DRAIN" -> "clean drain"
        # inside the new "■ stopped — ..." summary line.
        ok("exit-code: the final line says clean drain", "clean drain" in proc.stdout, proc.stdout)


def test_per_job_scratch_directory_is_real_not_shared():
    """Each job's picture lives in its own folder, _artsrc/<job_id>/<job_id>.png."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "scratchA", q.reference)
        make_job(q.pending, "scratchB", q.reference)
        proc = q.run({"scratchA": "ok", "scratchB": "ok"}, "--once", "--workers", "2")
        ok("scratch: daemon exits 0", proc.returncode == 0, proc.stderr)
        a_png = q.artsrc / "scratchA" / "scratchA.png"
        b_png = q.artsrc / "scratchB" / "scratchB.png"
        ok("scratch: job A's output lives in ITS OWN per-job subdir", a_png.is_file())
        ok("scratch: job B's output lives in ITS OWN per-job subdir", b_png.is_file())
        ok("scratch: the two jobs do NOT share one flat directory — no <id>.png "
           "sitting directly in _artsrc/",
           not (q.artsrc / "scratchA.png").is_file() and not (q.artsrc / "scratchB.png").is_file())


def test_codex_one_retry_rescues_transient_failure():
    """Finding: row 1 spec requires ONE retry max on a failed request —
    none existed. fail_then_ok fails on invocation 1, succeeds on
    invocation 2; the mock's own invocation counter proves it was called
    exactly twice, never a third time."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "retryok"
        make_job(q.pending, job_id, q.reference)
        proc = q.run({job_id: "fail_then_ok"}, "--once", "--workers", "1")
        ok("retry: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("retry: the job succeeds after ONE retry", (q.done / f"{job_id}.json").is_file())
        manifest = q.done / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("retry: daemon_attempts is 2", m.get("daemon_attempts") == 2, str(m))
        counter = q.artsrc / job_id / f".{job_id}.invocations"
        ok("retry: the mock was invoked exactly twice, never a third time",
           counter.is_file() and counter.read_text().strip() == "2",
           counter.read_text() if counter.is_file() else "no counter file")


def test_no_image_failure_is_classified_retryable():
    """ARTPIPE_NO_IMAGE_RETRY: the classifier itself. Only a completed run
    with no PNG and codex_image.py's own 'no image produced' line is the
    retryable no-image class; a timeout, a clean exit or a run that left an
    image behind is not."""
    f = artpiped._is_no_image_failure
    err = "ERROR no image produced after 8s (exit 0).\n--- last codex output ---\n{...}"
    ok("no-image class: exit 1 + marker + no PNG", f(1, False, err, False))
    ok("no-image class: not on a timeout", not f(124, True, err, False))
    ok("no-image class: not on exit 0", not f(0, False, err, False))
    ok("no-image class: not when an image exists", not f(1, False, err, True))
    ok("no-image class: not on a generic tool error",
       not f(1, False, "codex: internal error — the sandbox setup step failed", False))
    ok("no-image: the firm line names the image tool and forbids text",
       "$imagegen" in artpiped.NO_IMAGE_RETRY_LINE and "Do not reply in text" in artpiped.NO_IMAGE_RETRY_LINE)
    ok("no-image: every prompt carries the no-preamble line",
       artpiped.NO_PREAMBLE_LINE in artpiped.build_job_prompt(
           {"id": "x", "prompt": "a rock", "canvas": {"width": 64, "height": 64}}))


def test_no_image_gets_two_firm_retries_end_to_end():
    """A job whose worker answers in prose twice and draws on the third,
    firm-prompted attempt passes; the manifest records 3 attempts, 2 no-image
    retries and the firm prompt. A job that never draws stops at exactly 3."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "proseok", q.reference)
        make_job(q.pending, "prosefail", q.reference)
        proc = q.run({"proseok": {"behavior": "no_image_prose", "ok_on": 3},
                      "prosefail": {"behavior": "no_image_prose"}},
                     "--once", "--workers", "1")
        ok("no-image e2e: daemon ran", proc.returncode in (0, 1), proc.stdout + proc.stderr)
        ok("no-image e2e: the third, firm attempt rescues the job",
           (q.done / "proseok.json").is_file(), proc.stdout)
        man = q.done / "proseok.manifest.json"
        m = json.loads(man.read_text()) if man.is_file() else {}
        ok("no-image e2e: daemon_attempts is 3", m.get("daemon_attempts") == 3, str(m)[:400])
        ok("no-image e2e: no_image_retries is 2", m.get("no_image_retries") == 2, str(m)[:400])
        ok("no-image e2e: firm_retry_prompt recorded", m.get("firm_retry_prompt") is True)
        ok("no-image e2e: attempt_log has 3 rows",
           len(m.get("attempt_log") or []) == 3, str(m.get("attempt_log")))
        prompts = (q.artsrc / "proseok" / ".proseok.prompts").read_text().splitlines()
        ok("no-image e2e: attempt 1 had no firm line, attempts 2-3 did",
           len(prompts) == 3 and "You must call the image tool" not in prompts[0]
           and all("You must call the image tool" in p for p in prompts[1:]), str(len(prompts)))
        fm = q.failed / "prosefail.manifest.json"
        f = json.loads(fm.read_text()) if fm.is_file() else {}
        ok("no-image e2e: a never-drawing job fails as worker_error after 3 attempts",
           f.get("worker_status") == "worker_error" and f.get("daemon_attempts") == 3, str(f)[:400])
        counter = q.artsrc / "prosefail" / ".prosefail.invocations"
        ok("no-image e2e: never a fourth invocation",
           counter.is_file() and counter.read_text().strip() == "3")


def test_codex_retry_never_applied_to_rate_limited():
    """The other half: a throttle refusal must go straight to the hard
    stop, never spend the one retry on it."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "noretryratelimit"
        make_job(q.pending, job_id, q.reference, refusals=artpiped.RATE_LIMIT_REQUEUES)
        proc = q.run({job_id: "rate_limited"}, "--once", "--workers", "1")
        # Finding 5: exit code tracks remaining PENDING work, not merely a
        # wedge — a single job hard-stopping with nothing queued behind it
        # exits 0. hard_stop is still reported honestly in the log line.
        ok("no-retry: daemon exits 0 — nothing was left pending behind the wedge",
           proc.returncode == 0, proc.stdout + proc.stderr)
        ok("no-retry: hard_stop is still reported honestly",
           "codex: TooManyRequests" in proc.stdout, proc.stdout)
        counter = q.artsrc / job_id / f".{job_id}.invocations"
        ok("no-retry: rate_limited is invoked EXACTLY ONCE — never retried",
           counter.is_file() and counter.read_text().strip() == "1",
           counter.read_text() if counter.is_file() else "no counter file")


def test_detector_wall_clock_uses_rolling_median_not_naive_last_three():
    """Finding: row 4 must be the ROLLING MEDIAN of the last 5 readings for
    3 consecutive calls — not "the last 3 readings were each individually
    slow". Sequence [200, 200, 1]: the naive "all of the last 3 above
    threshold" check would NOT fire (1 fails it), but the rolling median of
    [200, 200, 1] is 200, comfortably above 2x baseline — and this is the
    3rd consecutive call with a >threshold median, so it SHOULD fire. If
    this assertion fails, the old naive statistic crept back in."""
    d = artpiped.Detector()
    threshold = artpiped.BASELINE_WALL_CLOCK_S * artpiped.WALL_CLOCK_MULTIPLIER
    d.note_wall_clock(threshold + 76, configured_n=4)   # slow
    ok("median: 1 slow reading does not yet halve N", d.current_n(4) == 4)
    d.note_wall_clock(threshold + 76, configured_n=4)   # slow
    ok("median: 2 slow readings do not yet halve N", d.current_n(4) == 4)
    d.note_wall_clock(1.0, configured_n=4)              # a FAST outlier
    ok("median: a 3rd call whose window's ROLLING MEDIAN is still above "
       "threshold halves N, even though the raw 3rd reading itself was "
       "fast — proving this is the median statistic, not 'all of the last 3'",
       d.current_n(4) == 2)


def test_repair_completes_manifest_written_but_not_moved_crash():
    """Finding: reconcile() deliberately leaves this crash state (manifest
    written, job file never moved out of active/) for a human with no
    tool. --repair (folded into --reconcile-only) completes it."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "crashmidmove", q.reference)
        active_path = artpiped.claim_next(q.pending, q.active)
        ok("fixture: claimed via the real claim path", active_path is not None)
        # Simulate the crash: the manifest got written (as finalize_job's
        # FIRST step does) but the process died before moving the job file.
        common.atomic_write_json(q.done / "crashmidmove.manifest.json",
                                 {"id": "crashmidmove", "status": "ok", "channel": "codex"})
        ok("fixture: active/ file still sitting there (the crash state)", active_path.is_file())

        proc = q.run({}, "--reconcile-only", "--reconcile-min-age", "600")
        ok("repair: exits 0", proc.returncode == 0, proc.stderr)
        ok("repair: completed the move into done/", (q.done / "crashmidmove.json").is_file())
        ok("repair: active/ no longer holds the stuck file", not active_path.is_file())
        ok("repair: reported in the output", "repaired crashmidmove" in proc.stdout, proc.stdout)


def test_repair_leaves_genuinely_ambiguous_state_alone():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "ambiguous", q.reference)
        active_path = artpiped.claim_next(q.pending, q.active)
        common.atomic_write_json(q.done / "ambiguous.manifest.json",
                                 {"id": "ambiguous", "status": "ok"})
        common.atomic_write_json(q.failed / "ambiguous.manifest.json",
                                 {"id": "ambiguous", "status": "failed"})
        moved = artpiped.repair(q.active, q.done, q.failed)
        ok("repair: BOTH manifests existing is genuinely ambiguous — left alone",
           not any(jid == "ambiguous" for jid, _ in moved) and active_path.is_file())


def test_repair_discards_byte_identical_duplicate_id_collision():
    """Finding, live 2026-09-17: an id re-filed by hand straight into
    pending/ (bypassing fill_queue.py's cross-directory duplicate-id check)
    reused an id that ALREADY had a terminal manifest+job file in failed/
    from an earlier, separate attempt. reconcile() saw "a manifest exists
    for this id" and handed it to repair() as already-decided; repair()'s
    `dest.exists()` guard then refused to move it, since the OLD attempt's
    job file already occupied that name — leaving the active/ copy stuck
    forever, recovered by neither function. When the two copies are
    byte-identical (this queue's real 3-job incident), repair() must now
    discard the redundant active/ copy outright rather than leave it stuck."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "dupcollision"
        # The ORIGINAL attempt: claimed, failed, terminally filed.
        first = make_job(q.pending, job_id, q.reference)
        original_bytes = first.read_bytes()
        active_path = artpiped.claim_next(q.pending, q.active)
        common.atomic_write_json(q.failed / f"{job_id}.manifest.json",
                                 {"id": job_id, "status": "failed"})
        os.replace(active_path, q.failed / f"{job_id}.json")
        ok("fixture: original attempt terminally filed to failed/",
           (q.failed / f"{job_id}.json").is_file())

        # The SECOND filing: hand-copied back into pending/ under the exact
        # same id (never through fill_queue.py, never bumped to _r2) —
        # byte-identical to what's already sitting in failed/ — then
        # claimed and orphaned (crashed with no worker ever finishing it).
        (q.pending / f"{job_id}.json").write_bytes(original_bytes)
        second_active = artpiped.claim_next(q.pending, q.active)
        ok("fixture: second filing claimed into active/", second_active is not None)

        moved = artpiped.repair(q.active, q.done, q.failed)
        ok("repair: discarded the duplicate, reported it",
           any(jid == job_id for jid, _ in moved), moved)
        ok("repair: active/'s duplicate copy is gone", not second_active.is_file())
        ok("repair: failed/'s original attempt is untouched",
           (q.failed / f"{job_id}.json").read_bytes() == original_bytes)


def test_repair_leaves_differing_duplicate_id_collision_for_a_human():
    """Same collision shape as above, but the second filing under the reused
    id carries DIFFERENT content (a real second attempt, not a redundant
    copy) — clobbering failed/'s existing file would destroy it, so this
    must be left alone, exactly like the both-manifests-exist case."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "dupcollision2"
        make_job(q.pending, job_id, q.reference)
        first_active = artpiped.claim_next(q.pending, q.active)
        common.atomic_write_json(q.failed / f"{job_id}.manifest.json",
                                 {"id": job_id, "status": "failed"})
        os.replace(first_active, q.failed / f"{job_id}.json")
        original_bytes = (q.failed / f"{job_id}.json").read_bytes()

        # A genuinely different second attempt under the same id — e.g. a
        # re-prompted retry that reused the id instead of bumping to _r2.
        make_job(q.pending, job_id, q.reference, prompt="a completely different prompt")
        second_active = artpiped.claim_next(q.pending, q.active)
        ok("fixture: second filing differs from the first",
           second_active.read_bytes() != original_bytes)

        moved = artpiped.repair(q.active, q.done, q.failed)
        ok("repair: differing content is left for a human, not discarded",
           not any(jid == job_id for jid, _ in moved), moved)
        ok("repair: active/'s differing copy is untouched", second_active.is_file())
        ok("repair: failed/'s original attempt is untouched",
           (q.failed / f"{job_id}.json").read_bytes() == original_bytes)


def test_repair_standalone_flag_works_without_reconcile_only():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "repaironly", q.reference)
        active_path = artpiped.claim_next(q.pending, q.active)
        common.atomic_write_json(q.failed / "repaironly.manifest.json",
                                 {"id": "repaironly", "status": "failed"})
        proc = q.run({}, "--repair")
        ok("repair-only: exits 0", proc.returncode == 0, proc.stderr)
        ok("repair-only: completed the move into failed/", (q.failed / "repaironly.json").is_file())
        ok("repair-only: prints a repair-only summary", "repair-only" in proc.stdout, proc.stdout)
        ok("repair-only: active_path is gone", not active_path.is_file())


# --------------------------------------------------------------------------
# GEMINI_WORKER_BACKEND_1
# --------------------------------------------------------------------------

def test_gemini_channel_routes_and_records_cost():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "geminijob"
        make_job(q.pending, job_id, q.reference, channel="gemini")
        proc = q.run({job_id: "ok"}, "--once", "--workers", "1",
                     "--gemini-budget-usd", "10")
        ok("gemini: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("gemini: job succeeds via the mock gemini worker", (q.done / f"{job_id}.json").is_file())
        manifest = q.done / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("gemini: channel recorded as gemini", m.get("channel") == "gemini", str(m))
            ok("gemini: cost_usd matches gemini-3-pro-image's known price",
               m.get("cost_usd") == 0.134, str(m))
            ok("gemini: model recorded", m.get("model") == "gemini-3-pro-image", str(m))
            ok("gemini: validator ran and passed", m.get("validator") == "PASS", str(m))
        lines = [json.loads(l) for l in q.throughput_log.read_text().splitlines() if l.strip()]
        # A pre-flight billing-INTENT row (finding 2) also carries
        # channel="gemini" — filter it out to isolate the actual
        # completion row this test cares about.
        gemini_lines = [l for l in lines
                        if l.get("channel") == "gemini" and l.get("record") != "intent"]
        ok("gemini: throughput.jsonl carries the channel + cost",
           len(gemini_lines) == 1 and gemini_lines[0].get("cost_usd") == 0.134, lines)


def test_gemini_bad_image_is_caught_by_revalidation_and_still_billed():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "geminibad"
        make_job(q.pending, job_id, q.reference, channel="gemini")
        proc = q.run({job_id: "bad_image"}, "--once", "--workers", "1",
                     "--gemini-budget-usd", "10")
        ok("gemini-bad: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("gemini-bad: job fails", (q.failed / f"{job_id}.json").is_file())
        manifest = q.failed / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("gemini-bad: validator REJECT", m.get("validator") == "REJECT", str(m))
            ok("gemini-bad: still billed — the API call itself succeeded (exit 0)",
               m.get("cost_usd") == 0.134, str(m))


def test_gemini_api_error_never_billed():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "geminierror"
        make_job(q.pending, job_id, q.reference, channel="gemini")
        proc = q.run({job_id: "api_error"}, "--once", "--workers", "1",
                     "--gemini-budget-usd", "10")
        ok("gemini-error: daemon exits 0", proc.returncode == 0, proc.stderr)
        manifest = q.failed / f"{job_id}.manifest.json"
        ok("gemini-error: job fails", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("gemini-error: NOT billed — the API call itself never succeeded",
               m.get("cost_usd") == 0.0, str(m))


def test_gemini_wrong_size_caught_independent_of_validator():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "geminiwrongsize"
        make_job(q.pending, job_id, None, channel="gemini")  # no reference — validator skipped
        proc = q.run({job_id: "wrong_size"}, "--once", "--workers", "1",
                     "--gemini-budget-usd", "10")
        ok("gemini-size: daemon exits 0", proc.returncode == 0, proc.stderr)
        manifest = q.failed / f"{job_id}.manifest.json"
        ok("gemini-size: job fails on size, not a silent ok", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("gemini-size: worker_status is size_mismatch",
               m.get("worker_status") == "size_mismatch", str(m))


def test_gemini_budget_hard_stop():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "geminicap1", q.reference, priority=1, channel="gemini")
        make_job(q.pending, "geminicap2", q.reference, priority=2, channel="gemini")
        # gemini-3-pro-image costs $0.134/image — cap at one image's worth
        # so the second job is refused before it ever runs.
        proc = q.run({"geminicap1": "ok", "geminicap2": "ok"},
                     "--once", "--workers", "1", "--gemini-budget-usd", "0.134")
        ok("gemini-budget: daemon exits nonzero (a wedge, per finding 5)",
           proc.returncode != 0, proc.stdout + proc.stderr)
        ok("gemini-budget: the first job spends the budget and succeeds",
           (q.done / "geminicap1.json").is_file())
        ok("gemini-budget: the second job is NEVER claimed — still pending",
           (q.pending / "geminicap2.json").is_file())
        ok("gemini-budget: nothing claimed into active/ afterward",
           not any(q.active.glob("*.json")))


def test_gemini_budget_is_durable_across_restarts():
    """Cost is tracked in throughput.jsonl and the cap is read from it — a
    SECOND daemon invocation (simulating a restart) must inherit the spend
    already recorded, not start counting from zero."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "restart1", q.reference, channel="gemini")
        proc1 = q.run({"restart1": "ok"}, "--once", "--workers", "1",
                      "--gemini-budget-usd", "1000")
        ok("gemini-restart: first run succeeds", proc1.returncode == 0, proc1.stderr)
        ok("gemini-restart: first job done", (q.done / "restart1.json").is_file())

        make_job(q.pending, "restart2", q.reference, channel="gemini")
        proc2 = q.run({"restart2": "ok"}, "--once", "--workers", "1",
                      "--gemini-budget-usd", "0.10")
        ok("gemini-restart: second (fresh) run exits nonzero — already over budget",
           proc2.returncode != 0, proc2.stdout + proc2.stderr)
        ok("gemini-restart: second job never claimed", (q.pending / "restart2.json").is_file())
        # ARTPIPE_CONSOLE_REDESIGN_1 §9 (owner ruling 2, 2026-09-26): the
        # "gemini channel already at/over its budget" startup line is
        # REMOVED from the console outright, not reworded — the refusal
        # itself is already proven above (never claimed); what's left to
        # prove is ruling 2's own requirement that no gemini dollar figure
        # leaks onto the console surface at all.
        ok("gemini-restart: no gemini dollar figure leaks onto the console (ruling 2, §9)",
           "budget" not in proc2.stdout and "$" not in proc2.stdout, proc2.stdout)


def test_gemini_default_budget_is_zero_and_refuses_the_channel():
    """Owner, 2026-09-11: "Do not use Gemini anymore, only Codex please."
    artpiped.py enforces the ruling as DEFAULT_GEMINI_BUDGET_USD = 0.0 —
    with no explicit --gemini-budget-usd, a gemini job must never be
    claimed, and the daemon exits nonzero because real work stays pending.
    Every other gemini test here funds the channel EXPLICITLY, which is
    exactly the human act re-funding it is supposed to take."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "defaultblocked", q.reference, channel="gemini")
        proc = q.run({"defaultblocked": "ok"}, "--once", "--workers", "1")
        ok("gemini-default: daemon exits nonzero — the job stays pending",
           proc.returncode != 0, proc.stdout + proc.stderr)
        ok("gemini-default: job was never claimed — still in pending/",
           (q.pending / "defaultblocked.json").is_file())
        # ARTPIPE_CONSOLE_REDESIGN_1 §9: same removal as the restart test
        # above — no gemini dollar figure on the console at all any more.
        ok("gemini-default: no gemini dollar figure leaks onto the console (ruling 2, §9)",
           "budget" not in proc.stdout and "$" not in proc.stdout, proc.stdout)


def test_gemini_never_touches_codex_homes():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "onlygemini", q.reference, channel="gemini")
        proc = q.run({"onlygemini": "ok"}, "--once", "--workers", "2",
                     "--gemini-budget-usd", "10")
        ok("gemini-isolation: daemon exits 0", proc.returncode == 0, proc.stderr)
        ok("gemini-isolation: the job succeeds", (q.done / "onlygemini.json").is_file())
        ok("gemini-isolation: a gemini-only run leaves the sign-in folder as it was",
           [p.name for p in q.codex_home.iterdir()] == ["auth.json"], list(q.codex_home.iterdir()))


def test_mixed_channel_queue_codex_wedge_does_not_block_gemini():
    """A codex hard-stop must not stall gemini jobs sitting in the same
    queue, and vice versa — claim_next()'s channel_blocked filtering."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "codexratelimited", q.reference, priority=1, channel="codex",
                 refusals=artpiped.RATE_LIMIT_REQUEUES)
        make_job(q.pending, "geminihealthy", q.reference, priority=2, channel="gemini")
        proc = q.run({"codexratelimited": "rate_limited", "geminihealthy": "ok"},
                     "--once", "--workers", "1", "--gemini-budget-usd", "10")
        # Finding 5: both jobs are fully accounted for (one failed, one
        # done) and nothing is left pending — a clean drain, exit 0, even
        # though the codex channel genuinely wedged along the way.
        ok("mixed: daemon exits 0 — nothing left pending despite the codex wedge",
           proc.returncode == 0, proc.stdout + proc.stderr)
        ok("mixed: hard_stop is still reported honestly",
           "codex: TooManyRequests" in proc.stdout, proc.stdout)
        ok("mixed: the codex job hard-stopped", (q.failed / "codexratelimited.json").is_file())
        ok("mixed: the UNRELATED gemini job still got claimed and finished",
           (q.done / "geminihealthy.json").is_file())


def test_fill_queue_channel_flag_and_per_row_override():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        art_list = q.root / "mixed.json"
        art_list.write_text(json.dumps([
            {"id": "viagemini", "rimflow_item_id": "SELFTEST_ARTPIPE", "prompt": "x",
             "canvas_w": 64, "canvas_h": 64},
            {"id": "viacodexoverride", "rimflow_item_id": "SELFTEST_ARTPIPE", "prompt": "x",
             "canvas_w": 64, "canvas_h": 64, "channel": "codex"},
        ]))
        fill = [sys.executable, str(HERE / "fill_queue.py"), "--input", str(art_list), "--no-subject", "selftest fixture",
                "--pending-dir", str(q.pending), "--active-dir", str(q.active),
                "--done-dir", str(q.done), "--failed-dir", str(q.failed),
                "--channel", "gemini"]
        proc = subprocess.run(fill, capture_output=True, text=True, timeout=30)
        ok("fill_queue --channel: exits 0", proc.returncode == 0, proc.stdout + proc.stderr)
        job1 = json.loads((q.pending / "viagemini.json").read_text())
        ok("fill_queue --channel: --channel gemini applies when the row is silent",
           job1.get("channel") == "gemini", job1)
        job2 = json.loads((q.pending / "viacodexoverride.json").read_text())
        ok("fill_queue --channel: a row's own 'channel' overrides --channel",
           job2.get("channel") == "codex", job2)


# --------------------------------------------------------------------------
# third review (477dfb06 -> this pass): 7 confirmed findings + 4 lower notes
# --------------------------------------------------------------------------

def _write_stub_script(path: Path, body: str) -> Path:
    path.write_text("#!/usr/bin/env python3\n" + body)
    return path


def test_run_validator_never_raises_on_timeout_or_bad_exit():
    """Finding 1 (half): run_validator's bare subprocess.run(timeout=60)
    used to be able to raise TimeoutExpired straight into its caller — and
    ANY non-{0,1,2} exit used to be folded into "cannot_validate" (finding
    4), blaming the job's reference for the validator's own crash. Direct
    unit test of run_validator() itself, with real (fast) stub scripts —
    no need to actually wait out the real 60s timeout to prove the
    exception path is closed: a short custom timeout on a script that
    sleeps past it exercises the identical code path."""
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        sleepy = _write_stub_script(tdp / "sleepy_validator.py",
                                     "import time\ntime.sleep(5)\n")
        crashy = _write_stub_script(tdp / "crashy_validator.py",
                                     "import sys\nsys.exit(42)\n")
        ref = tdp / "ref.png"
        make_reference(ref)
        cand = tdp / "cand.png"
        make_reference(cand)

        verdict, findings = artpiped.run_validator(sleepy, str(ref), cand, timeout=0.5)
        ok("run_validator: a hung validator returns 'validator_error', never raises",
           verdict == "validator_error", (verdict, findings))
        ok("run_validator: the timeout is named in the findings", any("s" in f for f in findings),
           findings)

        verdict2, findings2 = artpiped.run_validator(crashy, str(ref), cand, timeout=10)
        ok("run_validator: an exit code outside 0/1/2 (a crash) is 'validator_error', "
           "NOT folded into 'cannot_validate' (finding 4)", verdict2 == "validator_error",
           (verdict2, findings2))
        ok("run_validator: the bad exit code is named", any("42" in f for f in findings2), findings2)

        missing = tdp / "does_not_exist.py"
        verdict3, findings3 = artpiped.run_validator(missing, str(ref), cand, timeout=10)
        ok("run_validator: a missing/non-executable validator script also "
           "returns 'validator_error', never raises", verdict3 == "validator_error",
           (verdict3, findings3))


def test_validator_crash_reported_as_validator_error_not_bad_reference_end_to_end():
    """Finding 4, end to end through the real daemon: point --validator-script
    at a script that exits a nonstandard code (simulating the validator
    itself being broken) against a job with a perfectly GOOD reference —
    the daemon must blame the validator, not the job's reference."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        tdp = Path(td)
        crashy = _write_stub_script(tdp / "crashy_validator.py", "import sys\nsys.exit(42)\n")
        job_id = "validatorcrash"
        make_job(q.pending, job_id, q.reference)
        proc = q.run({job_id: "ok"}, "--once", "--workers", "1",
                     "--validator-script", str(crashy))
        ok("validator-crash e2e: daemon exits 0", proc.returncode == 0, proc.stderr)
        manifest = q.failed / f"{job_id}.manifest.json"
        ok("validator-crash e2e: job fails", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("validator-crash e2e: worker_status is validator_could_not_run, "
               "NOT bad_reference_path", m.get("worker_status") == "validator_could_not_run",
               str(m))
            ok("validator-crash e2e: validator field is ERROR, not CANNOT_VALIDATE",
               m.get("validator") == "ERROR", str(m))


def test_gemini_validator_error_preserves_channel_and_bills_correctly():
    """Finding 1, end to end: a gemini job whose IMAGE generation genuinely
    succeeded (billable) but whose VALIDATION step then breaks (the
    validator itself crashes) must still land with channel=gemini and the
    correct cost recorded — not silently miscounted as codex."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        tdp = Path(td)
        crashy = _write_stub_script(tdp / "crashy_validator.py", "import sys\nsys.exit(42)\n")
        job_id = "geminivalidatorcrash"
        make_job(q.pending, job_id, q.reference, channel="gemini")
        proc = q.run({job_id: "ok"}, "--once", "--workers", "1",
                     "--gemini-budget-usd", "10",
                     "--validator-script", str(crashy))
        ok("gemini-validator-crash: daemon exits 0", proc.returncode == 0, proc.stderr)
        manifest = q.failed / f"{job_id}.manifest.json"
        ok("gemini-validator-crash: job fails", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("gemini-validator-crash: channel is STILL gemini, never defaulted to codex",
               m.get("channel") == "gemini", str(m))
            ok("gemini-validator-crash: the image WAS generated so this IS billed "
               "(the validator breaking afterward doesn't refund it)",
               m.get("cost_usd") == 0.134, str(m))
            ok("gemini-validator-crash: worker_status is validator_could_not_run",
               m.get("worker_status") == "validator_could_not_run", str(m))
        lines = [json.loads(l) for l in q.throughput_log.read_text().splitlines() if l.strip()]
        gemini_lines = [l for l in lines
                        if l.get("channel") == "gemini" and l.get("record") != "intent"]
        ok("gemini-validator-crash: throughput.jsonl correctly attributes the "
           "cost to gemini, not codex",
           len(gemini_lines) == 1 and gemini_lines[0].get("cost_usd") == 0.134, lines)


def test_process_job_exception_safety_net_preserves_gemini_channel_and_cost():
    """Direct pin of finding 1's exact original mechanism: an unexpected
    exception raised INSIDE process_gemini_job (run_validator's own
    subprocess.run used to be able to raise TimeoutExpired straight
    through it, before this whole review pass) must never surface as a
    result missing 'channel' — that is what let finalize_job default a
    REAL gemini job to "codex" and permanently under-count the durable
    budget. Proven by monkeypatching process_gemini_job to raise, in
    process, and calling process_job() directly — the cheapest, most
    precise way to pin this exact safety net without needing a real
    subprocess to misbehave."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "explodes"
        job_path = make_job(q.pending, job_id, q.reference, channel="gemini")

        class _CtxStub:
            artsrc_dir = q.artsrc

        def boom(*_a, **_k):
            raise RuntimeError("simulated unexpected failure deep inside process_gemini_job")

        original = artpiped.process_gemini_job
        artpiped.process_gemini_job = boom
        try:
            result = artpiped.process_job(job_path, _CtxStub())
        finally:
            artpiped.process_gemini_job = original

        ok("safety-net: the result from a raised exception still carries channel=gemini",
           result.get("channel") == "gemini", result)
        ok("safety-net: cost_usd is a safe 0.0, never missing/None",
           result.get("cost_usd") == 0.0, result)
        ok("safety-net: status is failed", result.get("status") == "failed", result)


def test_reconcile_ignores_worker_last_message_sidecar():
    """Finding 2: a naive `*.json` glob over active/ also matches
    <id>.worker_last_message.json (it ends in .json too) — reconcile()
    used to treat it as a phantom job (job_id = "foo.worker_last_message",
    a bogus id no manifest will ever exist for) and promote it to
    pending/, where it gets claimed, fails common.load_job's required-
    field check, and is written into throughput.jsonl as a fake failed
    job."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "orphanwithsidecar"
        make_job(q.pending, job_id, q.reference)
        claimed = artpiped.claim_next(q.pending, q.active)
        ok("fixture: claimed via the real claim path", claimed is not None)
        sidecar = q.active / f"{job_id}.worker_last_message.json"
        sidecar.write_text(json.dumps({"id": job_id, "status": "ok", "note": "x"}))
        old = time.time() - 1200
        os.utime(claimed, (old, old))
        os.utime(sidecar, (old, old))

        moved = artpiped.reconcile(q.active, q.pending, q.done, q.failed,
                                  q.throughput_log, min_age_s=600.0)
        ok("reconcile: the real orphaned job is reconciled back to pending",
           any(jid == job_id for jid, _ in moved), moved)
        ok("reconcile: the sidecar is NEVER promoted to pending as a phantom job",
           not (q.pending / f"{job_id}.worker_last_message.json").is_file())
        ok("reconcile: the sidecar itself is cleaned up, not left behind either",
           not sidecar.is_file())


def test_repair_ignores_worker_last_message_sidecar():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "repairsidecar"
        make_job(q.pending, job_id, q.reference)
        claimed = artpiped.claim_next(q.pending, q.active)
        sidecar = q.active / f"{job_id}.worker_last_message.json"
        sidecar.write_text(json.dumps({"id": job_id, "status": "ok"}))
        common.atomic_write_json(q.done / f"{job_id}.manifest.json",
                                 {"id": job_id, "status": "ok", "channel": "codex"})

        moved = artpiped.repair(q.active, q.done, q.failed)
        ok("repair: the real job is repaired (moved into done/)",
           any(jid == job_id for jid, _ in moved), moved)
        ok("repair: the sidecar is never treated as a phantom job needing repair",
           not (q.done / f"{job_id}.worker_last_message.json").is_file()
           and not (q.failed / f"{job_id}.worker_last_message.json").is_file())
        ok("repair: the sidecar itself is cleaned up too", not sidecar.is_file())


def test_retry_decision_reads_last_message_note_before_retrying():
    """Finding 3: the retry decision used to read ONLY stdout+stderr — a
    throttle visible ONLY in the -o last-message note (clean transcript,
    nonzero exit) would be RETRIED against an already-throttled account.
    rate_limited_note_only_nonzero_exit behaves identically on every
    invocation, so the mock's own invocation counter proves whether a
    (wasteful, wrong) retry happened."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "noteonlythrottle"
        make_job(q.pending, job_id, q.reference, refusals=artpiped.RATE_LIMIT_REQUEUES)
        proc = q.run({job_id: "rate_limited_note_only_nonzero_exit"}, "--once", "--workers", "1")
        ok("note-retry: daemon exits 0 (a lone hard-stopped job, nothing pending after)",
           proc.returncode == 0, proc.stdout + proc.stderr)
        manifest = q.failed / f"{job_id}.manifest.json"
        ok("note-retry: job fails", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("note-retry: detector_row is 1 — caught via the note", m.get("detector_row") == 1,
               str(m))
            ok("note-retry: daemon_attempts is 1 — NEVER retried against a throttled account",
               m.get("daemon_attempts") == 1, str(m))
        counter = q.artsrc / job_id / f".{job_id}.invocations"
        ok("note-retry: the mock was invoked exactly once — the old bug would show 2",
           counter.is_file() and counter.read_text().strip() == "1",
           counter.read_text() if counter.is_file() else "no counter file")


def test_reconcile_min_age_derives_from_timeout_edit():
    """Finding 6: a hardcoded 600s default had only 40s of margin over the
    real worst case at the DEFAULT --timeout-edit (560s), and didn't move
    at all if --timeout-edit was raised — silently reopening the double-
    claim race reconcile() exists to close."""
    default_220 = artpiped.default_reconcile_min_age(220)
    ok("reconcile-min-age: derived default at timeout_edit=220 has real margin "
       "over the hardcoded 600s's thin 40s cushion", default_220 > 600, default_220)

    default_400 = artpiped.default_reconcile_min_age(400)
    ok("reconcile-min-age: raising --timeout-edit raises the derived default too "
       "(a hardcoded value would not move at all)", default_400 > default_220,
       (default_220, default_400))

    args = artpiped.parse_args(["--timeout-edit", "300"])
    ok("reconcile-min-age: parse_args uses the DERIVED default when not overridden",
       args.reconcile_min_age == artpiped.default_reconcile_min_age(300), args.reconcile_min_age)

    args2 = artpiped.parse_args(["--timeout-edit", "300", "--reconcile-min-age", "42"])
    ok("reconcile-min-age: an explicit --reconcile-min-age still overrides the derivation",
       args2.reconcile_min_age == 42.0, args2.reconcile_min_age)


def test_agents_md_manifest_example_uses_absolute_path_wording():
    """Finding 7 (doc-only, no code path to pin — checked textually): the
    manifest example must say "absolute path", matching
    manifest.schema.json's own "out" description, not "the filename you
    saved" (which reads as a bare cwd-relative name)."""
    text = common.AGENTS_MD.read_text()
    ok("AGENTS.md: the manifest example's 'out' field says ABSOLUTE path",
       "ABSOLUTE path" in text or "absolute path" in text.lower())
    ok("AGENTS.md: no longer claims a crashed-with-nothing-captured run is "
       "reconciled to pending/ (the real code fails it to failed/ immediately)",
       "reconciles the job back to `pending/` for it" not in text)


def test_prune_old_scratch_dirs_removes_only_old_terminally_decided_jobs():
    """Lower note: _artsrc/<id>/ scratch dirs were never cleaned up at all.
    Pruned only when BOTH terminally decided (a manifest exists) AND that
    manifest is old — never a dir with no manifest (might still be
    pending/active, or not a real job at all)."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        undo = _art_store(td, b"x")

        old_done_dir = q.artsrc / "olddonejob"
        old_done_dir.mkdir(parents=True)
        (old_done_dir / "olddonejob.png").write_bytes(b"x")
        manifest = q.done / "olddonejob.manifest.json"
        common.atomic_write_json(manifest, {"id": "olddonejob", "status": "ok"})
        old_time = time.time() - 20 * 86400
        os.utime(manifest, (old_time, old_time))

        fresh_dir = q.artsrc / "freshdonejob"
        fresh_dir.mkdir(parents=True)
        (fresh_dir / "freshdonejob.png").write_bytes(b"x")
        common.atomic_write_json(q.done / "freshdonejob.manifest.json",
                                 {"id": "freshdonejob", "status": "ok"})

        orphan_dir = q.artsrc / "notdonejob"
        orphan_dir.mkdir(parents=True)
        (orphan_dir / "notdonejob.png").write_bytes(b"x")

        pruned = artpiped.prune_old_scratch_dirs(q.artsrc, q.done, q.failed, max_age_days=14.0)
        ok("prune: the old, terminally-decided job's scratch dir is removed",
           "olddonejob" in pruned and not old_done_dir.is_dir())
        ok("prune: a fresh terminally-decided job's scratch dir is left alone",
           "freshdonejob" not in pruned and fresh_dir.is_dir())
        ok("prune: a scratch dir with NO manifest at all is never touched",
           "notdonejob" not in pruned and orphan_dir.is_dir())

        pruned_disabled = artpiped.prune_old_scratch_dirs(q.artsrc, q.done, q.failed,
                                                            max_age_days=0)
        ok("prune: max_age_days<=0 disables pruning entirely", pruned_disabled == [])
        undo()


def _art_store(td: str, *pictures: bytes):
    """A store of its own for one test ($ARTSTORE), holding these pictures. -> an undo call."""
    import hashlib
    was = os.environ.get("ARTSTORE")
    os.environ["ARTSTORE"] = str(Path(td) / "artstore")
    for b in pictures:
        h = hashlib.sha256(b).hexdigest()
        p = Path(td) / "artstore" / h[:2] / f"{h}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    return lambda: os.environ.pop("ARTSTORE") if was is None else os.environ.__setitem__("ARTSTORE", was)


def test_prune_keeps_a_finished_picture_that_the_art_store_does_not_hold():
    """171 finished drawings of 2026-12-05 were deleted at 14 days, unjudged and with no other copy."""
    with tempfile.TemporaryDirectory() as td:
        q, undo = Queue(Path(td)), _art_store(td, b"stored")
        try:
            old = time.time() - 20 * 86400
            for job, data, where in (("onlycopy", b"unstored", q.done), ("storedjob", b"stored", q.done),
                                     ("nopicture", None, q.done), ("failedjob", b"unstored too", q.failed)):
                (q.artsrc / job).mkdir(parents=True)
                if data is not None:
                    (q.artsrc / job / f"{job}.png").write_bytes(data)
                m = where / f"{job}.manifest.json"
                common.atomic_write_json(m, {"id": job, "status": "ok"})
                os.utime(m, (old, old))
            pruned = artpiped.prune_old_scratch_dirs(q.artsrc, q.done, q.failed, max_age_days=14.0)
            ok("prune: the only copy of a finished picture stays", (q.artsrc / "onlycopy" / "onlycopy.png").is_file())
            ok("prune: a stored picture, a job with no picture and a failed job still go",
               sorted(pruned) == ["failedjob", "nopicture", "storedjob"], str(pruned))
        finally:
            undo()


def test_prune_wired_into_daemon_startup():
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        undo = _art_store(td, b"x")
        old_dir = q.artsrc / "staledonejob"
        old_dir.mkdir(parents=True)
        (old_dir / "staledonejob.png").write_bytes(b"x")
        manifest = q.done / "staledonejob.manifest.json"
        common.atomic_write_json(manifest, {"id": "staledonejob", "status": "ok"})
        old_time = time.time() - 20 * 86400
        os.utime(manifest, (old_time, old_time))

        # the master of a waiting job: as old, as finished and in the store too
        master = q.artsrc / "oldmaster"
        master.mkdir(parents=True)
        (master / "oldmaster.png").write_bytes(b"x")
        common.atomic_write_json(q.done / "oldmaster.manifest.json", {"id": "oldmaster", "status": "ok"})
        os.utime(q.done / "oldmaster.manifest.json", (old_time, old_time))
        common.atomic_write_json(q.pending / "waits.json", {"id": "waits", "derive_from": "oldmaster"})

        proc = q.run({}, "--reconcile-only", "--prune-scratch-days", "14")
        undo()
        ok("prune e2e: the master that a waiting job derives from stays, or the job is held for ever",
           (master / "oldmaster.png").is_file(), proc.stdout)
        ok("prune e2e: exits 0", proc.returncode == 0, proc.stderr)
        ok("prune e2e: the stale scratch dir is gone", not old_dir.is_dir())
        ok("prune e2e: reported in the output", "pruned old scratch dir for staledonejob"
           in proc.stdout, proc.stdout)


def test_gemini_cost_billed_only_on_genuine_success_not_exit_0_alone():
    """Lower note: cost used to be computed from `code == 0` alone, before
    ever checking an image actually existed — an exit-0-no-image no-op was
    billed even though nothing was generated."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "geminiexit0noimage"
        make_job(q.pending, job_id, q.reference, channel="gemini")
        proc = q.run({job_id: "ok_no_image"}, "--once", "--workers", "1",
                     "--gemini-budget-usd", "10")
        ok("no-image-billing: daemon exits 0", proc.returncode == 0, proc.stderr)
        manifest = q.failed / f"{job_id}.manifest.json"
        ok("no-image-billing: job fails (exit 0 but no image)", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("no-image-billing: cost_usd is 0.0 — never billed for a no-op",
               m.get("cost_usd") == 0.0, str(m))
        lines = [json.loads(l) for l in q.throughput_log.read_text().splitlines() if l.strip()]
        # lines[0] is now the pre-flight intent row (finding 2) — the
        # completion row (with the real cost_usd this test cares about) is
        # whichever row is NOT tagged record="intent".
        completion = [l for l in lines if l.get("record") != "intent"]
        ok("no-image-billing: throughput.jsonl agrees — 0.0, not the per-image price",
           completion and completion[0].get("cost_usd") == 0.0, lines)


def test_gemini_budget_reservation_prevents_concurrent_overshoot():
    """Lower note: admission was checked ONLY at claim time against
    spent_usd alone — with N workers, up to N gemini jobs could all be
    claimed in the SAME instant (none has reported cost back yet),
    collectively overshooting the cap by up to (N-1) jobs' worth.
    Reserving the conservative estimate AT claim time closes this: with 3
    gemini jobs queued, --workers 3, and a budget that fits exactly ONE
    image, only ONE should ever be claimed, not up to 3."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        for i in range(3):
            make_job(q.pending, f"reserve{i}", q.reference, priority=i, channel="gemini")
        control = {f"reserve{i}": "ok" for i in range(3)}
        proc = q.run(control, "--once", "--workers", "3", "--gemini-budget-usd", "0.134")
        ok("reservation: daemon exits nonzero — 2 of 3 jobs are still pending",
           proc.returncode != 0, proc.stdout + proc.stderr)
        done_ids = {p.stem for p in q.done.glob("reserve*.json") if not p.name.endswith(".manifest.json")}
        ok("reservation: exactly ONE of the three gemini jobs ran, not up to 3",
           len(done_ids) == 1, done_ids)
        ok("reservation: the other two were never even claimed — still pending",
           len(list(q.pending.glob("reserve*.json"))) == 2)
        ok("reservation: nothing left dangling in active/", not any(q.active.glob("*.json")))


def test_finalize_job_writes_throughput_before_manifest():
    """Lower note: a crash between writing the manifest and appending to
    throughput.jsonl used to lose the cost row forever (read_gemini_spend()
    only ever sums that file, never scans manifests). Mechanically pins
    the reordering fix by spying on both common functions and recording
    call order — append_jsonl (throughput) must run before
    atomic_write_json (the manifest)."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "orderingcheck"
        make_job(q.pending, job_id, q.reference, channel="gemini")
        claimed = artpiped.claim_next(q.pending, q.active)
        result = {"id": job_id, "channel": "gemini", "status": "ok",
                 "worker_status": "ok", "validator": "PASS", "cost_usd": 0.134,
                 "elapsed_s": 1.0, "model": "gemini-3-pro-image", "daemon_attempts": 1}

        call_order = []
        orig_append = common.append_jsonl
        orig_write = common.atomic_write_json

        def spy_append(*a, **k):
            call_order.append("throughput")
            return orig_append(*a, **k)

        def spy_write(*a, **k):
            call_order.append("manifest")
            return orig_write(*a, **k)

        artpiped.common.append_jsonl = spy_append
        artpiped.common.atomic_write_json = spy_write
        try:
            detector = artpiped.Detector()
            budget = artpiped.GeminiBudget(1000.0, q.throughput_log)
            artpiped.finalize_job(claimed, result, q.done, q.failed, q.active,
                                  q.throughput_log, detector, budget, 1)
        finally:
            artpiped.common.append_jsonl = orig_append
            artpiped.common.atomic_write_json = orig_write

        ok("ordering: throughput.jsonl is written BEFORE the manifest",
           call_order == ["throughput", "manifest"], call_order)
        lines = [json.loads(l) for l in q.throughput_log.read_text().splitlines() if l.strip()]
        ok("ordering: the throughput row itself carries the right channel/cost",
           lines and lines[0].get("channel") == "gemini" and lines[0].get("cost_usd") == 0.134,
           lines)


# --------------------------------------------------------------------------
# fourth review (de58a58f -> this pass): 4 confirmed findings + 2 lower notes
# --------------------------------------------------------------------------

def test_malformed_gemini_job_preserves_channel_and_releases_reservation():
    """Finding 1: a malformed GEMINI job used to hardcode channel="codex"
    in the JobError fallback, so finalize_job's gemini branch (which
    releases the claim-time reservation) never ran for it — the
    reservation leaked forever, and enough malformed gemini jobs would
    eventually block the whole channel at $0 real spend."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "malformedgemini"
        # channel=gemini but missing canvas/prompt/rimflow_item_id —
        # common.load_job raises JobError before ever seeing job.get("channel").
        # Queue healthygemini at lower priority BEFORE the single daemon run so
        # both share the same in-memory GeminiBudget.reserved_usd: if the
        # malformed job leaked its reservation, the same daemon would refuse
        # healthygemini even at $0 real spend.
        common.atomic_write_json(q.pending / f"{job_id}.json",
                                 {"id": job_id, "channel": "gemini", "priority": 1})
        make_job(q.pending, "healthygemini", q.reference, priority=2, channel="gemini")
        proc = q.run({"healthygemini": "ok"}, "--once", "--workers", "1",
                     "--gemini-budget-usd", "0.134")
        ok("malformed-gemini: daemon exits 0 (second healthy gemini job not blocked by a leaked reservation)",
           proc.returncode == 0, proc.stdout + proc.stderr)
        manifest = q.failed / f"{job_id}.manifest.json"
        ok("malformed-gemini: job fails", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("malformed-gemini: channel is gemini, NOT hardcoded codex",
               m.get("channel") == "gemini", str(m))
        ok("malformed-gemini: the healthy job actually ran in the same daemon process",
           (q.done / "healthygemini.json").is_file(), proc.stdout + proc.stderr)


def test_gemini_budget_spend_is_read_live_not_cached_at_construction():
    """Finding 2 core mechanism: N daemons each used to read spend ONCE at
    construction and cache it — so N daemons would each independently
    believe there was room for a full cap's worth. Two GeminiBudget
    objects sharing one throughput_log, neither ever told directly about
    the other's spend, must each see it live on their next check."""
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        throughput_log = tdp / "throughput.jsonl"
        budget_a = artpiped.GeminiBudget(0.134, throughput_log, spent_so_far=0.0)
        budget_b = artpiped.GeminiBudget(0.134, throughput_log, spent_so_far=0.0)
        ok("live-spend: both budgets start unblocked",
           not budget_a.admission_blocked() and not budget_b.admission_blocked())

        # Simulate a DIFFERENT process's job finishing for real.
        common.append_jsonl(throughput_log, {"id": "x", "channel": "gemini", "cost_usd": 0.134})

        ok("live-spend: budget_b sees the spend WITHOUT ever being told directly",
           budget_b.admission_blocked())
        ok("live-spend: budget_a also sees it on its own next check",
           budget_a.admission_blocked())


def test_gemini_budget_live_reread_sees_concurrent_external_spend_end_to_end():
    """Finding 2, end to end: while a SINGLE real daemon process is
    running (not just at its own startup), an EXTERNAL throughput row —
    simulating a DIFFERENT daemon's concurrent spend — lands on disk
    between this daemon's first and second claim attempts. The second
    must see it live, without this process's own gemini_budget ever
    being told about it directly."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        # job2 is deliberately NOT filed yet — with only job1 pending, a
        # fast mock could claim+finish it and go straight to idle-polling
        # well before this test's own poll loop even notices job1 is done,
        # racing the injection below for no reason. Filing job2 only AFTER
        # the injection removes that race entirely while still exercising
        # the real mechanism: the daemon's own poll loop discovering
        # newly-available work under an already-tightened budget.
        make_job(q.pending, "livereread1", q.reference, priority=1, channel="gemini")
        control_path = q.root / "control.json"
        control_path.write_text(json.dumps({"livereread1": "ok", "livereread2": "ok"}))
        env = dict(os.environ)
        env["ARTPIPE_LEGIBILITY_THRESHOLDS"] = ""  # synthetic fixtures are not art
        env["ARTPIPE_MOCK_CONTROL"] = str(control_path)

        proc = subprocess.Popen(
            q.daemon_args("--workers", "1", "--poll-interval", "0.1",
                         "--gemini-budget-usd", "0.268"),  # exactly 2 images' worth
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        try:
            deadline = time.time() + 15
            while time.time() < deadline and not (q.done / "livereread1.json").is_file():
                time.sleep(0.05)
            ok("live-reread e2e: job1 completed", (q.done / "livereread1.json").is_file())

            # The "other daemon's" spend, landing WHILE this process keeps
            # running — exhausts the remaining half of the cap BEFORE job2
            # ever exists for this daemon to find.
            common.append_jsonl(q.throughput_log, {"id": "external-other-daemon",
                                                    "channel": "gemini", "cost_usd": 0.134})
            make_job(q.pending, "livereread2", q.reference, priority=2, channel="gemini")
            time.sleep(1.0)  # several poll cycles for the running daemon to react

            ok("live-reread e2e: job2 was NEVER claimed after the external "
               "spend landed — still pending", (q.pending / "livereread2.json").is_file())
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)


def test_recovered_throttle_note_never_fails_a_successful_job():
    """Finding 3: _looks_rate_limited ran UNCONDITIONALLY on the -o note
    after the retry loop — a worker that recovered from an INTERNAL
    throttle (its own note honestly narrates "first attempt returned
    TooManyRequests; retried once and succeeded", exit 0, good image) got
    filed FAILED and latched the account hard-stop, punishing a success."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "recoveredjob"
        make_job(q.pending, job_id, q.reference)
        proc = q.run({job_id: "recovered_from_throttle"}, "--once", "--workers", "1")
        ok("recovered: daemon exits 0", proc.returncode == 0, proc.stdout + proc.stderr)
        ok("recovered: the job SUCCEEDS despite the note mentioning TooManyRequests",
           (q.done / f"{job_id}.json").is_file())
        manifest = q.done / f"{job_id}.manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("recovered: status is ok", m.get("status") == "ok", str(m))
            ok("recovered: detector_row is NOT 1 — no hard-stop for a success",
               m.get("detector_row") != 1, str(m))
        # ARTPIPE_CONSOLE_REDESIGN_1: no more "hard_stop=False" field dump —
        # the equivalent honest absence is that the hard-stop transition
        # line never fires at all for a job that recovered on its own retry.
        ok("recovered: hard_stop is NOT latched",
           "codex: TooManyRequests" not in proc.stdout, proc.stdout)


def test_detector_unwedges_via_direct_meter_reread_without_a_new_job():
    """Finding 4 core mechanism: note_meters()'s only OTHER caller is
    finalize_job of a COMPLETING codex job, but admission_blocked() then
    refuses to let any NEW codex job be claimed while wedged — a catch-22
    that used to last until restart. Re-reading meters DIRECTLY
    (codex_grumpiness.read_meters needs no job) and feeding note_meters
    must de-escalate exactly the way a job-triggered reading would."""
    with tempfile.TemporaryDirectory() as td:
        home = Path(td) / "codex_home"
        d = artpiped.Detector()
        just_above_stop = artpiped.WEEKLY_STOP + 0.1
        d.note_meters({"ok": True, "secondary_used_percent": just_above_stop, "primary_used_percent": 5.0})
        ok("unwedge: stop_all is set", d.stop_all and d.admission_blocked())

        day_dir = home / "sessions" / "2026" / "01" / "01"
        day_dir.mkdir(parents=True)
        (day_dir / "rollout-1-fresh.jsonl").write_text(json.dumps({
            "payload": {"type": "token_count", "info": {},
                        "rate_limits": {"primary": {"used_percent": 1.0},
                                        "secondary": {"used_percent": 1.0}}},
        }) + "\n")
        fresh = codex_grumpiness.read_meters(home)
        d.note_meters(fresh)
        ok("unwedge: a direct re-read (no job involved at all) clears stop_all",
           not d.stop_all and not d.admission_blocked())


def test_daemon_unwedges_codex_channel_without_restart_end_to_end():
    """Finding 4, end to end: a persistent (non---once) daemon wedges
    stop_all via job1, with job2 still pending. It must claim and finish
    job2 WITHOUT a restart once a fresh, healthy meter reading appears in
    the one sign-in folder — proving main()'s own periodic refresh
    is actually wired up, not just the Detector method in isolation."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "wedgejob1", q.reference, priority=1)
        make_job(q.pending, "wedgejob2", q.reference, priority=2)
        control_path = q.root / "control.json"
        control_path.write_text(json.dumps({
            "wedgejob1": {"behavior": "ok", "weekly": artpiped.WEEKLY_STOP + 0.1},
            "wedgejob2": "ok",
        }))
        env = dict(os.environ)
        env["ARTPIPE_LEGIBILITY_THRESHOLDS"] = ""  # synthetic fixtures are not art
        env["ARTPIPE_MOCK_CONTROL"] = str(control_path)

        proc = subprocess.Popen(
            q.daemon_args("--workers", "1", "--poll-interval", "0.1",
                         "--meter-refresh-interval", "0.1"),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        try:
            deadline = time.time() + 15
            while time.time() < deadline and not (q.done / "wedgejob1.json").is_file():
                time.sleep(0.05)
            ok("unwedge e2e: job1 completed (and wedged stop_all)",
               (q.done / "wedgejob1.json").is_file())

            time.sleep(0.3)
            ok("unwedge e2e: job2 is genuinely blocked right after the wedge",
               (q.pending / "wedgejob2.json").is_file())

            mock_codex_worker.write_rollout(q.codex_home, weekly=1.0, five_h=1.0)

            deadline2 = time.time() + 15
            while time.time() < deadline2 and not (q.done / "wedgejob2.json").is_file():
                time.sleep(0.05)
            ok("unwedge e2e: job2 is claimed and finished WITHOUT a restart, "
               "once a fresh healthy reading appeared",
               (q.done / "wedgejob2.json").is_file())
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)


def test_reconcile_never_requeues_gemini_orphan_with_existing_throughput_row():
    """Lower note: a crash between the throughput append and the manifest
    write used to let reconcile() silently requeue the orphan for a full
    fresh retry — for a GEMINI job that already spent real money before
    crashing, the retry could spend it again with no human ever told.
    Fixed: such an orphan is routed to failed/ with an
    ambiguous_billing_crash manifest, never auto-requeued."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "crashedgeminibilling"
        make_job(q.pending, job_id, q.reference, channel="gemini")
        claimed = artpiped.claim_next(q.pending, q.active)
        ok("fixture: claimed via the real claim path", claimed is not None)
        # Simulate the crash: throughput row exists (written FIRST, per
        # finalize_job's own ordering), but no manifest anywhere and the
        # job file is still sitting in active/ — exactly what a kill
        # between those two steps leaves behind.
        common.append_jsonl(q.throughput_log, {"id": job_id, "channel": "gemini",
                                                "cost_usd": 0.134, "status": "ok"})
        old = time.time() - 1200
        os.utime(claimed, (old, old))

        moved = artpiped.reconcile(q.active, q.pending, q.done, q.failed,
                                  q.throughput_log, min_age_s=600.0)
        ok("no-rebill: the job is NEVER requeued to pending",
           not (q.pending / f"{job_id}.json").is_file())
        ok("no-rebill: routed to failed/ instead", (q.failed / f"{job_id}.json").is_file())
        manifest = q.failed / f"{job_id}.manifest.json"
        ok("no-rebill: manifest exists", manifest.is_file())
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            ok("no-rebill: worker_status is ambiguous_billing_crash",
               m.get("worker_status") == "ambiguous_billing_crash", str(m))
        ok("no-rebill: reported in the moved list", any(jid == job_id for jid, _ in moved), moved)


def test_reconcile_still_requeues_codex_orphan_regardless_of_throughput_row():
    """Companion: a CODEX orphan (never billed, regardless) is unaffected
    by this check — still requeued to pending/ normally, even in the
    implausible case a throughput row already exists for it."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "crashedcodexnobilling"
        make_job(q.pending, job_id, q.reference, channel="codex")
        claimed = artpiped.claim_next(q.pending, q.active)
        common.append_jsonl(q.throughput_log, {"id": job_id, "channel": "codex", "status": "ok"})
        old = time.time() - 1200
        os.utime(claimed, (old, old))

        moved = artpiped.reconcile(q.active, q.pending, q.done, q.failed,
                                  q.throughput_log, min_age_s=600.0)
        ok("codex-unaffected: still requeued to pending normally",
           (q.pending / f"{job_id}.json").is_file())
        ok("codex-unaffected: NOT routed to failed/", not (q.failed / f"{job_id}.json").is_file())


def test_wall_clock_baseline_is_per_mode_not_pooled():
    """Lower note: 62.0s is the GENERATE median while edit timings (a
    220s default timeout) are a different population entirely — pooling
    them into one statistic would trip row 4 constantly for an edit-heavy
    workload under perfectly ordinary conditions. The SAME wall-clock
    value must be judged differently depending on which mode it came
    from."""
    edit_typical = 290.0  # under edit's OWN 2x-baseline (300s), over generate's (280s)

    d = artpiped.Detector()
    for _ in range(3):
        d.note_wall_clock(edit_typical, configured_n=4, mode="edit")
    ok("per-mode: edit-typical wall clocks do NOT halve N under edit's own baseline",
       d.current_n(4) == 4)

    d2 = artpiped.Detector()
    for _ in range(3):
        d2.note_wall_clock(edit_typical, configured_n=4, mode="generate")
    ok("per-mode: the SAME value DOES halve N when (deliberately, for this test) "
       "evaluated against generate's baseline — proving the two are genuinely "
       "separate histories, not a shared one", d2.current_n(4) == 2)


def test_finalize_job_feeds_per_attempt_not_summed_wall_clock():
    """Lower note: elapsed_s is the RETRY-SUMMED total (useful for
    reporting how long the whole job took, retries included);
    attempt_elapsed_s is the LAST attempt's own elapsed — what row 4
    should see. A job that used its one retry (e.g. 40s + 40s = 80s
    summed) must not look like an 80s single request to the detector."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "attemptcheck"
        make_job(q.pending, job_id, q.reference, channel="codex")
        claimed = artpiped.claim_next(q.pending, q.active)
        result = {"id": job_id, "channel": "codex", "status": "ok",
                 "worker_status": "ok", "validator": "PASS",
                 "elapsed_s": 80.0, "attempt_elapsed_s": 40.0, "mode": "generate",
                 "meter_before": None, "meter_after": None, "daemon_attempts": 2}
        detector = artpiped.Detector()
        budget = artpiped.GeminiBudget(1000.0, q.throughput_log)
        artpiped.finalize_job(claimed, result, q.done, q.failed, q.active,
                              q.throughput_log, detector, budget, 4)
        ok("per-attempt: the detector's generate history recorded 40.0 (the "
           "per-attempt value), not 80.0 (the retry-summed total)",
           detector.wall_clock_history.get("generate") == [40.0],
           detector.wall_clock_history)


def gemini_run_ctx(q: "Queue") -> artpiped.RunCtx:
    """A minimal RunCtx for calling process_gemini_job() directly, in
    process, without going through a whole daemon subprocess — the gemini
    path never touches ctx.slots/codex_home at all, so a placeholder
    empty Queue is enough."""
    return artpiped.RunCtx(
        worker_script=MOCK_WORKER, validator_script=VALIDATOR,
        manifest_schema=SCHEMA, artsrc_dir=q.artsrc, active_dir=q.active,
        codex_home=q.codex_home, workers_count=1,
        timeout_generate=60, timeout_edit=60, reasoning_effort="low",
        verbose=False, slots=queue.Queue(), gemini_worker_script=MOCK_GEMINI_WORKER,
        gemini_timeout=60, throughput_log=q.throughput_log)


def set_mock_control(root: Path, control: dict) -> None:
    """For tests that call process_gemini_job()/run_gemini_worker() directly
    (in-process), rather than through Queue.run()'s own subprocess — the
    mock worker is still a CHILD subprocess either way, and it reads
    $ARTPIPE_MOCK_CONTROL from whatever environment it inherits."""
    control_path = root / "control.json"
    control_path.write_text(json.dumps(control))
    os.environ["ARTPIPE_MOCK_CONTROL"] = str(control_path)


# --------------------------------------------------------------------------
# Round 5 (fifth review, 7e874fdd): budget/billing edge cases. Every
# existing gemini-budget test above uses a cap that is an EXACT MULTIPLE of
# GEMINI_RESERVE_ESTIMATE_USD (0.134) — 0.134, 1000.0, etc — so the "cap
# minus what's already committed" remainder is always either the full
# per-image cost or exactly zero. The fractional-cap tests below use caps
# that are NOT multiples, so a nonzero-but-insufficient remainder actually
# occurs — the exact window finding 1 was about.
# --------------------------------------------------------------------------

def test_gemini_budget_admission_and_reserve_share_predicate_with_fractional_cap():
    """Finding 1's precise bug: admission_blocked() and reserve() used to
    apply DIFFERENT thresholds (admission ignored the estimate entirely;
    reserve() didn't). A cap that is an exact multiple of the per-image
    cost can never show this — spent+reserved always lands EXACTLY on a
    boundary, never in the fractional gap between "some room" and "not
    quite enough room for one more". cap=0.2 sits between 1x (0.134) and
    2x (0.268) the per-image cost, so after one reservation the remainder
    (0.066) is real, nonzero, and still short of a second image."""
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        throughput_log = tdp / "throughput.jsonl"
        cap = 0.2  # deliberately NOT a multiple of 0.134
        est = artpiped.GEMINI_RESERVE_ESTIMATE_USD
        budget = artpiped.GeminiBudget(cap, throughput_log, spent_so_far=0.0)

        ok("fractional-cap: starts unblocked with nothing spent or reserved",
           not budget.admission_blocked())
        ok("fractional-cap: first reservation succeeds", budget.reserve(est))

        # Now spent=0, reserved=est=0.134, cap=0.2. A SECOND reservation
        # attempt must be refused by BOTH admission_blocked() and reserve()
        # — the old bug's whole failure mode was these two disagreeing.
        ok("fractional-cap: admission_blocked() now says no room for a second image",
           budget.admission_blocked())
        ok("fractional-cap: reserve() independently agrees — refuses the second slot",
           not budget.reserve(est))

        # The first job actually completes for its real, billed cost — a
        # REAL throughput row, since spend is always re-read live from
        # throughput_log (cross-process consistency), never trusted from
        # in-memory bookkeeping alone; see GeminiBudget._refresh_spent.
        common.append_jsonl(throughput_log, {"id": "j1", "channel": "gemini", "cost_usd": est})
        budget.release_reservation(est, est)
        remainder = cap - budget.spent_usd
        ok("fractional-cap: a real, nonzero remainder exists after the first job",
           0 < remainder < est, remainder)
        ok("fractional-cap: that remainder is still too small to admit another image "
           "— the window the review named actually opens, and admission still refuses",
           budget.admission_blocked())
        ok("fractional-cap: reserve() agrees post-release too",
           not budget.reserve(est))


def test_gemini_budget_never_overshoots_cap_with_concurrent_gemini_workers_end_to_end():
    """Finding 1, end to end against the real mock/daemon machinery: two
    gemini jobs, --workers 2, and a fractional cap (0.2) sized for exactly
    one image with a nonzero leftover. Before the reserve-or-return fix, a
    same-tick second claim could slip through on admission_blocked()
    alone and only get caught (too late) by reserve() — this proves the
    daemon now keeps the SECOND job in pending/ rather than ever billing
    past the cap."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "fraccap1", q.reference, priority=1, channel="gemini")
        make_job(q.pending, "fraccap2", q.reference, priority=2, channel="gemini")
        proc = q.run({"fraccap1": "ok", "fraccap2": "ok"},
                      "--once", "--workers", "2", "--gemini-budget-usd", "0.2")
        ok("no-overshoot: fraccap1 (fits the cap) completes",
           (q.done / "fraccap1.json").is_file(), proc.stdout + proc.stderr)
        ok("no-overshoot: fraccap2 is left in pending — never claimed, never billed",
           (q.pending / "fraccap2.json").is_file())
        spent, skipped = artpiped.read_gemini_spend(q.throughput_log)
        ok("no-overshoot: total recorded spend never exceeds the cap",
           spent <= 0.2 + 1e-9, spent)
        ok("no-overshoot: no unparseable throughput lines from this run", skipped == 0, skipped)


def test_gemini_intent_row_written_before_worker_runs_and_excluded_from_spend():
    """Finding 2's core mechanism: process_gemini_job() must journal a
    billing-INTENT row for this job id BEFORE the worker subprocess (the
    thing that actually spends real money) even runs — that's the ONLY
    record that survives a crash mid-API-call. Calling process_gemini_job()
    directly (never finalize_job(), which writes the separate completion
    row) isolates that this row exists purely from the pre-flight write,
    and that read_gemini_spend() must never count it as spend on its own."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "intentcheck"
        job = job_dict(job_id, q.reference, channel="gemini")
        set_mock_control(Path(td), {job_id: "ok"})
        ctx = gemini_run_ctx(q)
        out_png = q.artsrc / job_id / f"{job_id}.png"
        from unittest.mock import patch

        run_worker = artpiped.run_gemini_worker
        lines_at_launch = []

        def check_intent_then_run(*args, **kwargs):
            if q.throughput_log.is_file():
                lines_at_launch.extend(json.loads(line) for line in q.throughput_log.read_text().splitlines()
                                       if line.strip())
            return run_worker(*args, **kwargs)

        with patch.object(artpiped, "run_gemini_worker", side_effect=check_intent_then_run):
            result = artpiped.process_gemini_job(job, job_id, q.reference, out_png, ctx)
        ok("intent: process_gemini_job itself still reports success",
           result.get("status") == "ok", result)
        ok("intent: exactly one row for this job exists before the worker starts",
           len(lines_at_launch) == 1 and lines_at_launch[0].get("record") == "intent"
           and lines_at_launch[0].get("id") == job_id, lines_at_launch)

        spent, skipped = artpiped.read_gemini_spend(q.throughput_log)
        ok("intent: an intent-only row must NOT count as spend on its own "
           "(it carries no confirmed cost — see read_gemini_spend's docstring)",
           spent == 0.0 and skipped == 0, (spent, skipped))


def test_reconcile_catches_crash_during_gemini_api_call_via_intent_row():
    """Finding 2, end to end: the crash window this closes is DURING the
    API call itself — before finalize_job ever gets a chance to write
    anything. Simulated here by writing ONLY the intent row (as
    process_gemini_job does right before spawning the worker) and then
    killing the job with no completion row at all, exactly as a real kill
    -9 mid-call would leave things. reconcile() must treat this exactly
    like the already-covered post-completion crash: routed to failed/ as
    ambiguous_billing_crash, never silently requeued to retry (and
    potentially double-spend)."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        job_id = "midcallcrash"
        make_job(q.pending, job_id, q.reference, channel="gemini")
        claimed = artpiped.claim_next(q.pending, q.active)
        ok("mid-call-crash: fixture claimed the job via the real claim path",
           claimed is not None)

        # The ONLY thing a real mid-call crash would have produced: the
        # pre-flight intent row, written before the worker subprocess ever
        # ran — no completion row, no manifest, nothing else.
        artpiped._write_gemini_billing_intent(q.throughput_log, job_id)

        old = time.time() - 900
        os.utime(claimed, (old, old))

        moved = artpiped.reconcile(q.active, q.pending, q.done, q.failed,
                                    q.throughput_log, min_age_s=600.0)
        ok("mid-call-crash: never silently requeued to pending/",
           not (q.pending / f"{job_id}.json").is_file())
        ok("mid-call-crash: routed to failed/ instead",
           (q.failed / f"{job_id}.json").is_file())
        manifest_path = q.failed / f"{job_id}.manifest.json"
        if manifest_path.is_file():
            m = json.loads(manifest_path.read_text())
            ok("mid-call-crash: manifest flags it ambiguous_billing_crash",
               m.get("worker_status") == "ambiguous_billing_crash", m)


def test_default_reconcile_min_age_accounts_for_gemini_timeout_too():
    """Finding 3: min_age used to derive from --timeout-edit alone. A long
    --gemini-timeout with a short --timeout-edit used to compute a min_age
    far too small to protect a genuinely still-running gemini call from
    being falsely reconciled as an orphan mid-flight."""
    codex_only = artpiped.default_reconcile_min_age(60)
    with_long_gemini = artpiped.default_reconcile_min_age(60, gemini_timeout=2000)
    ok("reconcile-min-age: a long --gemini-timeout raises the computed min_age "
       "well past what --timeout-edit alone would give",
       with_long_gemini > codex_only * 2, (codex_only, with_long_gemini))
    ok("reconcile-min-age: a short gemini_timeout leaves the codex-driven "
       "worst case in charge (max(), not gemini overriding unconditionally)",
       artpiped.default_reconcile_min_age(600, gemini_timeout=10) >= codex_only,
       artpiped.default_reconcile_min_age(600, gemini_timeout=10))


def test_artreg_withdraw_retires_stale_queued_targets():
    """artreg `withdrawn`: only a currently-queued target may be withdrawn; the
    derived state is terminal-but-separate; a later `queued` re-opens it."""
    import artreg
    with tempfile.TemporaryDirectory() as td:
        reg = Path(td) / "registry.jsonl"
        lock = artreg.REGISTRY_LOCK
        artreg.REGISTRY_LOCK = Path(td) / "registry.jsonl.lock"
        orig_read = artreg.read_events
        artreg.read_events = lambda path=reg: orig_read(path)
        try:
            ev = lambda: orig_read(reg)
            st = lambda t: artreg.compute_target_states(ev())[t]["state"]
            for t in ("a/south", "b/south", "c/south"):
                artreg._append({"event": "registered", "target": t, "source": "x"}, reg)
            artreg._append({"event": "queued", "target": "a/south", "job_id": "ja"}, reg)
            artreg._append({"event": "queued", "target": "b/south", "job_id": "jb"}, reg)
            e = artreg.record_withdrawn("a/south", "stale", by="t", path=reg)
            ok("withdraw: queued target ok, event recorded", e["event"] == "withdrawn" and st("a/south") == "withdrawn")
            for t in ("c/south", "zzz/none", "a/south"):
                try:
                    artreg.record_withdrawn(t, "n", path=reg); raised = False
                except artreg.RegError:
                    raised = True
                ok(f"withdraw: refused on non-queued target {t}", raised)
            artreg._append({"event": "queued", "target": "a/south", "job_id": "ja2"}, reg)
            ok("withdraw: later queued re-opens target", st("a/south") == "queued")
            artreg.record_withdrawn("a/south", "again", path=reg)
            counts = artreg.build_status()["stateCounts"]
            ok("withdraw: counts show withdrawn=1 queued=1 separately",
               counts["withdrawn"] == 1 and counts["queued"] == 1, str(counts))
        finally:
            artreg.read_events = orig_read
            artreg.REGISTRY_LOCK = lock


def test_artreg_retired_verdict_events_never_move_state():
    """ART_VERSION_WRANGLING_1: owner verdicts live in the art ledger, not the
    registry. A legacy `verdict`/`committed`/`deployed`/`parked` row must be
    inert in the replay: it may not set accepted/committed/parked, nor count."""
    import artreg
    base = [{"event": "registered", "target": "x/south", "source": "s", "ts": 1},
            {"event": "queued", "target": "x/south", "job_id": "j", "ts": 2},
            {"event": "generated", "target": "x/south", "ts": 3}]
    want = artreg.compute_target_states(base)["x/south"]["state"]
    for kind in ("verdict", "committed", "deployed", "parked"):
        ev = {"event": kind, "target": "x/south", "verdict": "accept",
              "ts": 4, "sha": "abc", "source": "legacy"}
        got = artreg.compute_target_states(base + [ev])["x/south"]
        ok(f"artreg: retired '{kind}' event leaves state unchanged",
           got["state"] == want and got["renders"] == 1, str(got))


def test_dry_run_never_creates_queue_directories():
    """Finding 4: --dry-run promises to touch nothing. Before the fix,
    main() called ensure_queue_dirs() (mkdir's pending/active/done/failed/
    _artsrc) BEFORE checking args.dry_run at all — so even a pure
    --dry-run against a brand-new tree silently created every queue
    directory. This only proves anything if the directories provably do
    NOT exist beforehand — never use the Queue fixture here, it creates
    them itself."""
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        pending, active, done, failed, artsrc = (
            tdp / "pending", tdp / "active", tdp / "done", tdp / "failed", tdp / "_artsrc")
        ok("dry-run fixture: none of the queue dirs exist yet",
           not any(p.exists() for p in (pending, active, done, failed, artsrc)))

        proc = subprocess.run(
            [sys.executable, str(HERE / "artpiped.py"),
             "--pending-dir", str(pending), "--active-dir", str(active),
             "--done-dir", str(done), "--failed-dir", str(failed),
             "--artsrc-dir", str(artsrc), "--codex-home", str(tdp / "_codex_home"),
             "--throughput-log", str(tdp / "throughput.jsonl"),
             "--worker-script", str(MOCK_WORKER),
             "--gemini-worker-script", str(MOCK_GEMINI_WORKER),
             "--validator-script", str(VALIDATOR), "--manifest-schema", str(SCHEMA),
             "--dry-run"],
            capture_output=True, text=True, timeout=30)
        ok("dry-run: exits 0 with nothing pending", proc.returncode == 0, proc.stderr)
        ok("dry-run: STILL creates none of the queue directories",
           not any(p.exists() for p in (pending, active, done, failed, artsrc)),
           [str(p) for p in (pending, active, done, failed, artsrc) if p.exists()])


def test_read_gemini_spend_counts_skipped_unparseable_lines():
    """Finding 5, first half: a torn/unparseable throughput.jsonl line
    used to be silently invisible to read_gemini_spend() — total spend
    read back as though the line never existed at all, with no signal
    that the ledger itself might be incomplete."""
    with tempfile.TemporaryDirectory() as td:
        log = Path(td) / "throughput.jsonl"
        log.write_text(
            json.dumps({"id": "a", "channel": "gemini", "cost_usd": 0.134}) + "\n"
            + "{not valid json at all\n"
            + "\n"  # blank lines are NOT torn lines — must not be counted
            + json.dumps({"id": "b", "channel": "gemini", "cost_usd": 0.134}) + "\n"
        )
        spent, skipped = artpiped.read_gemini_spend(log)
        ok("skip-count: valid rows still sum correctly", abs(spent - 0.268) < 1e-9, spent)
        ok("skip-count: exactly the one torn line is counted, blank lines are not",
           skipped == 1, skipped)


def test_gemini_budget_ledger_strict_refuses_admission_on_torn_line():
    """Finding 5, second half: a torn line makes the ledger's TRUE spend
    unknown, never provably lower than what's readable — so under
    --gemini-ledger-strict (the default), any unparseable line must
    refuse gemini admission outright until a human looks, regardless of
    how much headroom the readable rows alone suggest. --no-gemini-
    ledger-strict is the documented opt-out back to the old, permissive
    behaviour."""
    with tempfile.TemporaryDirectory() as td:
        log = Path(td) / "throughput.jsonl"
        log.write_text("{not valid json\n")

        strict = artpiped.GeminiBudget(1000.0, log, ledger_strict=True)
        ok("ledger-strict: refuses admission on a torn line even with a huge cap "
           "and zero readable spend", strict.admission_blocked())

        lenient = artpiped.GeminiBudget(1000.0, log, ledger_strict=False)
        ok("ledger-lenient: --no-gemini-ledger-strict allows admission through "
           "the same torn line (documented opt-out)", not lenient.admission_blocked())


def test_read_gemini_spend_locked_caches_by_size_and_mtime():
    """Finding 5, third half: re-reading and re-summing the WHOLE
    throughput.jsonl on every single poll tick doesn't scale. Given a
    cache dict, read_gemini_spend_locked() must skip the actual re-read
    entirely when the file's (size, mtime) hasn't changed since the last
    call, and must re-read when it has."""
    with tempfile.TemporaryDirectory() as td:
        log = Path(td) / "throughput.jsonl"
        common.append_jsonl(log, {"id": "a", "channel": "gemini", "cost_usd": 0.134})

        calls = []
        orig = artpiped.read_gemini_spend

        def spy(path):
            calls.append(1)
            return orig(path)

        artpiped.read_gemini_spend = spy
        try:
            cache: dict = {}
            r1 = artpiped.read_gemini_spend_locked(log, cache)
            r2 = artpiped.read_gemini_spend_locked(log, cache)
            ok("cache: unchanged file does NOT trigger a second real read",
               len(calls) == 1, calls)
            ok("cache: both calls return the same, correct value", r1 == r2 == (0.134, 0))

            common.append_jsonl(log, {"id": "b", "channel": "gemini", "cost_usd": 0.134})
            r3 = artpiped.read_gemini_spend_locked(log, cache)
            ok("cache: a real change (new size/mtime) DOES trigger a fresh read",
               len(calls) == 2, calls)
            ok("cache: the fresh read reflects the new total", abs(r3[0] - 0.268) < 1e-9, r3)
        finally:
            artpiped.read_gemini_spend = orig


def test_looks_gemini_quota_error_detects_429_but_not_generic_error():
    """Finding 6's classifier, in isolation: must recognize the markers a
    real quota/429 exhaustion is expected to use, and must NOT
    mis-classify an ordinary, unrelated worker failure as one (a false
    positive there just costs one needless backoff sleep; a false
    negative burns real budget hammering a provider that already said
    no — but over-eager matching would make EVERY failure look like a
    quota error, which is just as useless)."""
    ok("quota-detect: recognizes a 429/RESOURCE_EXHAUSTED message",
       artpiped._looks_gemini_quota_error("API error 429 RESOURCE_EXHAUSTED: rate limit exceeded"))
    ok("quota-detect: recognizes bare 'quota exceeded' phrasing",
       artpiped._looks_gemini_quota_error("Quota Exceeded for this project"))
    ok("quota-detect: does not flag an unrelated worker error",
       not artpiped._looks_gemini_quota_error(
           "gemini_image.py: unexpected response shape from the API"))
    ok("quota-detect: does not flag empty/None text", not artpiped._looks_gemini_quota_error(""))


def test_process_gemini_job_marks_quota_error_worker_status_end_to_end():
    """Finding 6, end to end against the real mock subprocess: a quota/429
    failure must come back tagged worker_status="quota_error" (so
    finalize_job's gemini branch can drive GeminiBudget's backoff), while
    an ordinary worker fault must still come back as the pre-existing
    "worker_error" — the classifier must not blur the two."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))

        job_id = "quotafail"
        job = job_dict(job_id, q.reference, channel="gemini")
        set_mock_control(Path(td), {job_id: "api_error"})
        ctx = gemini_run_ctx(q)
        out_png = q.artsrc / job_id / f"{job_id}.png"
        result = artpiped.process_gemini_job(job, job_id, q.reference, out_png, ctx)
        ok("quota-error: status is failed", result.get("status") == "failed", result)
        ok("quota-error: worker_status is quota_error, not the generic worker_error",
           result.get("worker_status") == "quota_error", result)
        ok("quota-error: never billed", result.get("cost_usd") == 0.0, result)

        job_id2 = "genericfail"
        job2 = job_dict(job_id2, q.reference, channel="gemini")
        set_mock_control(Path(td), {job_id2: "generic_error"})
        out_png2 = q.artsrc / job_id2 / f"{job_id2}.png"
        result2 = artpiped.process_gemini_job(job2, job_id2, q.reference, out_png2, ctx)
        ok("generic-error: worker_status stays worker_error — not mis-classified as quota",
           result2.get("worker_status") == "worker_error", result2)


def test_gemini_budget_backs_off_after_quota_error_and_recovers():
    """Finding 6's backoff mechanics in isolation: consecutive quota
    errors must escalate the sleep (base, then doubled), and a single
    note_recovered() call must reset the streak back to the base delay —
    never leaving a transient quota bump escalating forever once the
    provider has actually recovered."""
    with tempfile.TemporaryDirectory() as td:
        log = Path(td) / "throughput.jsonl"
        budget = artpiped.GeminiBudget(1000.0, log)
        ok("backoff: unblocked before any quota error", not budget.admission_blocked())

        budget.note_quota_error()
        ok("backoff: admission blocked immediately after a quota error",
           budget.admission_blocked())
        delay1 = budget.backoff_sleep_until - time.time()
        ok("backoff: first sleep is ~= GEMINI_BACKOFF_BASE_S",
           8.0 <= delay1 <= artpiped.GEMINI_BACKOFF_BASE_S + 1.0, delay1)

        budget.note_quota_error()
        delay2 = budget.backoff_sleep_until - time.time()
        ok("backoff: a second consecutive quota error roughly doubles the sleep",
           18.0 <= delay2 <= 2 * artpiped.GEMINI_BACKOFF_BASE_S + 1.0, delay2)

        budget.note_recovered()
        budget.backoff_sleep_until = 0.0  # simulate the earlier sleep having elapsed
        ok("backoff: admission unblocked again once the wait elapses and streak resets",
           not budget.admission_blocked())

        budget.note_quota_error()
        delay3 = budget.backoff_sleep_until - time.time()
        ok("backoff: after note_recovered(), the NEXT quota error restarts at the "
           "base delay rather than continuing to escalate from before",
           8.0 <= delay3 <= artpiped.GEMINI_BACKOFF_BASE_S + 1.0, delay3)


def test_gemini_quota_error_backs_off_and_blocks_next_gemini_job_end_to_end():
    """Finding 6, full end to end through the real daemon subprocess: a
    quota-erroring gemini job must trip GeminiBudget's backoff, and a
    second, otherwise-healthy gemini job queued right behind it must be
    left untouched in pending/ for the duration of that backoff — never
    claimed and hammered against a provider that just said no."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "quotajob1", q.reference, priority=1, channel="gemini")
        make_job(q.pending, "quotajob2", q.reference, priority=2, channel="gemini")
        proc = q.run({"quotajob1": "api_error", "quotajob2": "ok"},
                      "--once", "--workers", "1", "--gemini-budget-usd", "1000")
        ok("quota-backoff: daemon exits nonzero — real work is still pending",
           proc.returncode != 0, proc.stdout + proc.stderr)
        ok("quota-backoff: quotajob1 failed with quota_error",
           (q.failed / "quotajob1.json").is_file())
        m_path = q.failed / "quotajob1.manifest.json"
        if m_path.is_file():
            m = json.loads(m_path.read_text())
            ok("quota-backoff: manifest records worker_status quota_error",
               m.get("worker_status") == "quota_error", m)
        ok("quota-backoff: quotajob2 was never claimed — still sitting in pending/",
           (q.pending / "quotajob2.json").is_file())
        ok("quota-backoff: quotajob2 was never billed", not (q.done / "quotajob2.json").is_file())


def test_legibility_gate_rejects_mud_passes_shipping_and_disables_cleanly():
    """ART_LEGIBILITY_GATE_1: the downscale-legibility gate must (a) reject the
    pilot's known-bad frostmite, (b) pass the known-good fixed one, (c) skip —
    never silently pass — when disabled by env, and (d) actually wire into
    _check_size_and_validate as a failure kind. Fixtures are the real pilot
    pair, committed under testdata/ (the _artsrc originals are gitignored)."""
    td = Path(__file__).resolve().parent / "testdata"
    bad = td / "legibility_known_bad_256.png"
    good = td / "legibility_known_good_256.png"
    thresholds = common.REPO_ROOT / "infrastructure" / "artpipe" / "legibility_thresholds.json"
    ok("legibility: fixtures + calibrated thresholds exist",
       bad.is_file() and good.is_file() and thresholds.is_file())

    saved = os.environ.get("ARTPIPE_LEGIBILITY_THRESHOLDS")
    saved_model = os.environ.get("ARTPIPE_LEGIBILITY_MODEL")
    try:
        os.environ["ARTPIPE_LEGIBILITY_THRESHOLDS"] = str(thresholds)
        os.environ["ARTPIPE_LEGIBILITY_MODEL"] = ""   # 2-band threshold mode first
        v_bad, f_bad = artpiped.run_legibility_gate(bad)
        v_good, f_good = artpiped.run_legibility_gate(good)
        ok("legibility: known-bad frostmite REJECTED", v_bad == "reject",
           "; ".join(f_bad))
        ok("legibility: reject names its weakest metric",
           any("weakest metric" in ln for ln in f_bad))
        ok("legibility: known-good frostmite PASSES", v_good == "pass",
           "; ".join(f_good))

        # fitted 3-band model mode (owner-graded, 2026-09-13): the bad
        # fixture regens, and the good one lands exactly where the OWNER
        # graded it — borderline, not pass.
        model = common.REPO_ROOT / "infrastructure" / "artpipe" / "legibility_model_fitted.json"
        if model.is_file():
            os.environ["ARTPIPE_LEGIBILITY_MODEL"] = str(model)
            v_bad3, _ = artpiped.run_legibility_gate(bad)
            v_good3, f_good3 = artpiped.run_legibility_gate(good)
            ok("legibility 3-band: known-bad is REJECT (regen band)", v_bad3 == "reject")
            ok("legibility 3-band: known-good is BORDERLINE — the owner's own grade",
               v_good3 == "borderline", "; ".join(f_good3))

            # the APPROVED borderline flow end-to-end (owner A/B, 2026-09-13):
            # borderline art gets the OUTSIDE stroke and promotes on a pass.
            # Run on a tmp copy — the flow REPLACES the candidate file.
            from PIL import Image as _Img
            with tempfile.TemporaryDirectory() as td2:
                cand = Path(td2) / "good.png"
                shutil.copy2(good, cand)
                w, h = _Img.open(cand).size
                job = {"canvas": {"width": w, "height": h}, "background": "transparent"}
                res = artpiped._check_size_and_validate({}, job, None, cand,
                                                         artpiped.LEGIBILITY_SCRIPT)
                ok("borderline flow: known-good promotes via the outside stroke",
                   res.get("status") == "ok" and res.get("legibility") == "REINFORCED_PASS",
                   f"{res.get('worker_status')}/{res.get('legibility')}")
                ok("borderline flow: pre-stroke original kept beside the output",
                   (Path(td2) / "good_prestroke.png").is_file())

                # deterministic margin failure: a sprite flush to the canvas
                # edge cannot take an outside stroke — exit 4 → its own status.
                flush = Path(td2) / "flush.png"
                imf = _Img.new("RGBA", (128, 128), (0, 0, 0, 0))
                for x in range(128):
                    for y in range(128):
                        imf.putpixel((x, y), (200, 140 + (x * 7 + y * 13) % 80, 150, 255))   # textured, not a flat placeholder
                imf.save(flush)
                jobf = {"canvas": {"width": 128, "height": 128}, "background": "transparent"}
                resf = artpiped._check_size_and_validate({}, jobf, None, flush,
                                                          artpiped.LEGIBILITY_SCRIPT)
                # owner rule 2026-10-07 22:33 PDT: a flat circle never reaches done/
                circ = Path(td2) / "circle.png"
                imc = _Img.new("RGBA", (128, 128), (0, 0, 0, 0))
                from PIL import ImageDraw as _Draw
                _Draw.Draw(imc).ellipse((14, 14, 114, 114), fill=(120, 80, 40, 255), outline=(10, 10, 10, 255), width=3)
                imc.save(circ)
                resc = artpiped._check_size_and_validate({}, jobf, None, circ, artpiped.LEGIBILITY_SCRIPT)
                ok("a geometric placeholder render fails as placeholder_output",
                   resc.get("status") == "failed" and resc.get("worker_status") == "placeholder_output",
                   f"{resc.get('status')}/{resc.get('worker_status')}")
                ok("borderline flow: edge-flush art fails as insufficient_margin "
                   "(or regen if it never reaches the stroke)",
                   resf.get("status") == "failed" and resf.get("worker_status")
                   in ("insufficient_margin", "legibility_below_gate"),
                   str(resf.get("worker_status")))
            os.environ["ARTPIPE_LEGIBILITY_MODEL"] = ""

        os.environ["ARTPIPE_LEGIBILITY_THRESHOLDS"] = ""
        v_off, f_off = artpiped.run_legibility_gate(bad)
        ok("legibility: env-disabled is SKIPPED, never a silent pass",
           v_off is None and any("skipped" in ln for ln in f_off))

        # (d) the daemon wiring: a size-correct, reference-less transparent
        # job must FAIL with the legibility failure kind on the bad fixture
        # and stay ok on the good one.
        from PIL import Image
        os.environ["ARTPIPE_LEGIBILITY_THRESHOLDS"] = str(thresholds)
        os.environ["ARTPIPE_LEGIBILITY_MODEL"] = ""   # wiring test in 2-band mode
        for fixture, want_fail in ((bad, True), (good, False)):
            w, h = Image.open(fixture).size
            job = {"canvas": {"width": w, "height": h}, "background": "transparent"}
            result = artpiped._check_size_and_validate(
                {}, job, None, fixture, artpiped.LEGIBILITY_SCRIPT)  # validator skips (no reference)
            if want_fail:
                ok("legibility wiring: bad fixture fails as legibility_below_gate",
                   result.get("status") == "failed"
                   and result.get("worker_status") == "legibility_below_gate",
                   str(result.get("worker_status")))
            else:
                ok("legibility wiring: good fixture stays ok with legibility PASS",
                   result.get("status") == "ok"
                   and result.get("legibility") == "PASS",
                   str(result.get("legibility")))
    finally:
        if saved is None:
            os.environ.pop("ARTPIPE_LEGIBILITY_THRESHOLDS", None)
        else:
            os.environ["ARTPIPE_LEGIBILITY_THRESHOLDS"] = saved
        if saved_model is None:
            os.environ.pop("ARTPIPE_LEGIBILITY_MODEL", None)
        else:
            os.environ["ARTPIPE_LEGIBILITY_MODEL"] = saved_model


def test_flora_never_gated_or_stroked_by_creature_model():
    """FLORA_LEGIBILITY_BAR_1's verify clause: 'no flora sprite ever routes
    through the creature stroke'. Reuse the known-BAD fixture — under the
    creature model it REJECTs (2-band) / regens (3-band fitted model) and,
    if borderline, would otherwise take the outside stroke — and confirm a
    job carrying art_class='flora' short-circuits before any of that: no
    call to run_legibility_gate, no *_prestroke/_reinforced sidecar, and a
    disclosed 'skipped (flora...)' note rather than a silent pass."""
    td = Path(__file__).resolve().parent / "testdata"
    bad = td / "legibility_known_bad_256.png"
    thresholds = common.REPO_ROOT / "infrastructure" / "artpipe" / "legibility_thresholds.json"
    model = common.REPO_ROOT / "infrastructure" / "artpipe" / "legibility_model_fitted.json"
    ok("flora-skip: bad fixture + calibrated thresholds exist", bad.is_file() and thresholds.is_file())

    saved = os.environ.get("ARTPIPE_LEGIBILITY_THRESHOLDS")
    saved_model = os.environ.get("ARTPIPE_LEGIBILITY_MODEL")
    try:
        from PIL import Image as _Img
        w, h = _Img.open(bad).size
        for model_env, label in (("", "2-band"), (str(model) if model.is_file() else "", "3-band")):
            os.environ["ARTPIPE_LEGIBILITY_THRESHOLDS"] = str(thresholds)
            os.environ["ARTPIPE_LEGIBILITY_MODEL"] = model_env
            with tempfile.TemporaryDirectory() as td2:
                cand = Path(td2) / "flora_bad.png"
                shutil.copy2(bad, cand)
                job = {"canvas": {"width": w, "height": h}, "background": "transparent",
                       "art_class": "flora"}
                res = artpiped._check_size_and_validate({}, job, None, cand,
                                                         artpiped.LEGIBILITY_SCRIPT)
                ok(f"flora-skip ({label}): a known-reject fixture still comes back status=ok",
                   res.get("status") == "ok", str(res))
                ok(f"flora-skip ({label}): the note discloses skip, never a silent pass",
                   "skipped (flora" in (res.get("legibility") or ""),
                   str(res.get("legibility")))
                ok(f"flora-skip ({label}): no prestroke sidecar was written",
                   not (Path(td2) / "flora_bad_prestroke.png").is_file())
                ok(f"flora-skip ({label}): no reinforced sidecar was written",
                   not (Path(td2) / "flora_bad_reinforced.png").is_file())
    finally:
        if saved is None:
            os.environ.pop("ARTPIPE_LEGIBILITY_THRESHOLDS", None)
        else:
            os.environ["ARTPIPE_LEGIBILITY_THRESHOLDS"] = saved
        if saved_model is None:
            os.environ.pop("ARTPIPE_LEGIBILITY_MODEL", None)
        else:
            os.environ["ARTPIPE_LEGIBILITY_MODEL"] = saved_model


def test_job_art_info_unset_art_class_does_not_fall_through_to_drawsize():
    """Wave-14 finding: fill_queue ALWAYS writes `drawsize`, so `art_class or
    drawsize` made every fill_queue job without an explicit art_class read as
    'creature' and never reach the flora exemption. Class and drawsize resolve
    independently: job field first, then the backfill by stem. Both the
    daemon and the flora sheet builder must agree."""
    import build_flora_legibility_sheet as bfls
    stems = {"glowcap": {"class": "flora", "drawsize": 2.0, "ds_source": "sizeBin"}}
    saved = dict(artpiped._backfill_cache)
    try:
        artpiped._backfill_cache.clear()
        artpiped._backfill_cache.update(stems)
        cls, ds = artpiped._job_art_info("glowcap_v1_east", {"drawsize": 1.5})
        ok("art-info (daemon): drawsize-only job takes its class from the backfill",
           cls == "flora", cls)
        ok("art-info (daemon): the job's own drawsize still wins", ds == 1.5, str(ds))
        cls, ds = artpiped._job_art_info("glowcap_v1", {"art_class": "creature"})
        ok("art-info (daemon): explicit art_class wins; drawsize from backfill",
           (cls, ds) == ("creature", 2.0), str((cls, ds)))
        cls, ds = artpiped._job_art_info("unknownthing", {"drawsize": 3.0})
        ok("art-info (daemon): unresolved class defaults to creature",
           (cls, ds) == ("creature", 3.0), str((cls, ds)))
    finally:
        artpiped._backfill_cache.clear()
        artpiped._backfill_cache.update(saved)
    cls, ds, src = bfls.job_art_info("glowcap_v1_east", {"drawsize": 1.5}, stems)
    ok("art-info (sheet): drawsize-only job takes its class from the backfill",
       (cls, ds, src) == ("flora", 1.5, "job-field"), str((cls, ds, src)))
    cls, ds, src = bfls.job_art_info("glowcap_v1", {"art_class": "creature"}, stems)
    ok("art-info (sheet): explicit art_class wins; drawsize+source from backfill",
       (cls, ds, src) == ("creature", 2.0, "sizeBin"), str((cls, ds, src)))


def _requeue_fixture(root: Path, with_pending: bool = True):
    for d in ("failed", "active", "done") + (("pending",) if with_pending else ()):
        (root / d).mkdir(parents=True, exist_ok=True)
    for jid, man in (("aa_bad", "{not json"), ("bb_good", json.dumps({"worker_status": "worker_error"}))):
        (root / "failed" / f"{jid}.json").write_text(json.dumps({"id": jid}))
        (root / "failed" / f"{jid}.manifest.json").write_text(man)


def _run_requeue(root: Path, argv):
    import io, contextlib
    import requeue_flakes
    import state_dir
    saved = state_dir.STATE_ROOT
    state_dir.STATE_ROOT = root
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            try:
                rc = requeue_flakes.main(argv)
            except SystemExit as e:
                rc = ("exit", str(e))
    finally:
        state_dir.STATE_ROOT = saved
    return rc, buf.getvalue()


def test_requeue_flakes_skips_and_reports_a_bad_manifest():
    """Wave-14 finding: one unparseable manifest aborted the whole pass. It
    is skipped, counted and named; the good job beside it is still requeued."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _requeue_fixture(root)
        rc, out = _run_requeue(root, [])
        ok("requeue: a bad manifest does not abort the pass", rc == 0, f"{rc} {out}")
        ok("requeue: the good job beside it is requeued",
           (root / "pending" / "bb_good.json").is_file(), out)
        ok("requeue: the bad job is left in failed/",
           (root / "failed" / "aa_bad.json").is_file() and (root / "failed" / "aa_bad.manifest.json").is_file())
        ok("requeue: the bad manifest is reported by name", "aa_bad" in out, out)


def test_requeue_flakes_refuses_without_pending_dir():
    """Wave-14 finding: require() checked done/ only, so a state dir missing
    pending/ failed at the rename mid-pass. Refuse up front, move nothing."""
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _requeue_fixture(root, with_pending=False)
        (root / "failed" / "aa_bad.manifest.json").unlink()
        rc, out = _run_requeue(root, [])
        ok("requeue: missing pending/ is refused up front (SystemExit)",
           isinstance(rc, tuple) and "pending" in rc[1], f"{rc} {out}")
        ok("requeue: nothing was moved",
           (root / "failed" / "bb_good.manifest.json").is_file()
           and not (root / "_requeued_manifests").exists())


def test_cancel_jobs_takes_pending_out_and_spares_running():
    """ART_SERIES_WIRE_STOP_AND_CANCEL: a pending job can be cancelled; one a worker holds cannot."""
    import io, contextlib
    import cancel_jobs
    import state_dir
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for d in ("pending", "active", "done", "failed"):
            (root / d).mkdir()
        for d, j in (("pending", "arteval_X_s1r2_north"), ("pending", "arteval_X_s1r2_south"),
                     ("pending", "arteval_Y_s1r1_north"), ("active", "arteval_X_s1r1_north")):
            (root / d / f"{j}.json").write_text("{}")
        saved = state_dir.STATE_ROOT
        state_dir.STATE_ROOT = root
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc_dry = cancel_jobs.main(["--dry-run", "arteval_X_*"])
                ok("cancel: dry-run moves nothing", (root / "pending" / "arteval_X_s1r2_north.json").is_file()
                   and not (root / "cancelled").exists() and rc_dry == 3)
                rc = cancel_jobs.main(["arteval_X_*"])
                rc_none = cancel_jobs.main(["nope_*"])
        finally:
            state_dir.STATE_ROOT = saved
        ok("cancel: both pending X jobs moved to cancelled/",
           all((root / "cancelled" / f"arteval_X_s1r2_{f}.json").is_file() for f in ("north", "south"))
           and not (root / "pending" / "arteval_X_s1r2_north.json").exists())
        ok("cancel: other def's pending job untouched", (root / "pending" / "arteval_Y_s1r1_north.json").is_file())
        ok("cancel: the running job is untouched and flagged (rc 3)",
           (root / "active" / "arteval_X_s1r1_north.json").is_file() and rc == 3
           and "RUNNING" in buf.getvalue(), buf.getvalue())
        ok("cancel: nothing matching exits 2", rc_none == 2)


def test_detector_selects_meter_by_declared_window_not_position():
    """ARTPIPE_METER_WINDOW_REMAP_1: the account's rate-limit report changed
    shape on 2026-09-26 — the weekly figure moved from the `secondary_*`
    slot into `primary_*` and `secondary_*` went null. Selecting by field
    NAME (old code: `weekly = secondary_used_percent`) reads the wrong
    window under the new shape; selecting by each slot's own declared
    `*_window_minutes` must get both the old and the new shape right."""
    old_shape_weekly = artpiped.WEEKLY_STOP + 0.1
    d_old = artpiped.Detector()
    d_old.note_meters({"ok": True, "primary_used_percent": 10.0, "primary_window_minutes": 300,
                        "secondary_used_percent": old_shape_weekly, "secondary_window_minutes": 10080})
    ok("meter-window (old shape): weekly comes from secondary_*, still triggers stop_all",
       d_old.stop_all and d_old.last_weekly_pct == old_shape_weekly)
    ok("meter-window (old shape): five-hour comes from primary_*, no N=1 drop",
       d_old.n_override is None)

    new_shape_weekly = artpiped.WEEKLY_STOP + 0.1
    d_new = artpiped.Detector()
    d_new.note_meters({"ok": True, "primary_used_percent": new_shape_weekly, "primary_window_minutes": 10080,
                        "secondary_used_percent": None, "secondary_window_minutes": None})
    ok("meter-window (new shape): weekly now arrives in primary_* and is still recognized as weekly",
       d_new.stop_all and d_new.last_weekly_pct == new_shape_weekly)
    ok("meter-window (new shape): no secondary window at all does not fabricate a five-hour reading",
       d_new.last_five_h_pct is None and d_new.n_override is None)

    warned = []
    d_bad = artpiped.Detector()
    d_bad.note_meters({"ok": True, "primary_used_percent": 5.0, "primary_window_minutes": 1440,
                        "secondary_used_percent": None, "secondary_window_minutes": None},
                       warn=warned.append)
    ok("meter-window: an unrecognized window value is disclosed via warn(), never guessed into a bucket",
       len(warned) == 1 and "1440" in warned[0])
    ok("meter-window: an unrecognized window leaves both buckets unread rather than picking one",
       d_bad.last_weekly_pct is None and d_bad.last_five_h_pct is None)


# --------------------------------------------------------------------------
# the one Codex door (design/specs/2026-11-24-art-daemon-over-the-one-door)
# --------------------------------------------------------------------------

def _start(q: "Queue", control: dict, *extra: str, **env_extra):
    (q.root / "control.json").write_text(json.dumps(control))
    env = dict(os.environ, ARTPIPE_LEGIBILITY_THRESHOLDS="", ARTPIPE_MOCK_CONTROL=str(q.root / "control.json"),
               ARTPIPE_HOUSEKEEPING_S="0.5", ARTPIPE_PREFLIGHT_RECHECK_S="0.5", **env_extra)
    log = q.root / "daemon.out"
    with open(log, "w") as fh:
        proc = subprocess.Popen(q.daemon_args("--workers", "1", *extra), stdout=fh, stderr=subprocess.STDOUT,
                                text=True, env=env)
    return proc, log


def _until(cond, s=25.0) -> bool:
    end = time.time() + s
    while time.time() < end and not cond():
        time.sleep(0.1)
    return bool(cond())


def _stop(proc) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proc.kill()


def test_could_not_start_spends_no_attempt():
    """A worker that could not start, or whose login is dead, returns the job to pending/ and turns the channel off."""
    for behavior in ("could_not_start", "queue_full", "dead_login"):
        with tempfile.TemporaryDirectory() as td:
            q = Queue(Path(td))
            make_job(q.pending, "held", q.reference, channel="codex")
            proc = q.run({"held": behavior}, "--once", "--workers", "1")
            ok(f"{behavior}: the job is back in pending/", (q.pending / "held.json").is_file(), proc.stdout + proc.stderr)
            ok(f"{behavior}: nothing in failed/ or done/", not any(q.failed.iterdir()) and not any(q.done.iterdir()))
            ok(f"{behavior}: the channel is off, by name", "codex channel disabled" in proc.stdout, proc.stdout)
            counter = q.artsrc / "held" / ".held.invocations"
            ok(f"{behavior}: one launch, no retry",
               counter.is_file() and counter.read_text().strip() == "1",
               counter.read_text() if counter.is_file() else "no counter file")


def test_bad_input_fails_the_job_not_the_channel():
    """A reference that is not there is the job's own fault: it fails, and the next job still renders."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "badref", q.reference, priority=1)
        make_job(q.pending, "goodone", q.reference, priority=2)
        proc = q.run({"badref": "bad_input", "goodone": "ok"}, "--once", "--workers", "1")
        ok("bad input: the job is in failed/", (q.failed / "badref.json").is_file(), proc.stdout + proc.stderr)
        ok("bad input: the channel stayed on and the next job rendered", (q.done / "goodone.json").is_file())


def test_home_without_signin_is_not_ready():
    """No sign-in: refused by name at startup, the job is never claimed, and gemini still runs."""
    for fault in ("absent", "torn"):
        with tempfile.TemporaryDirectory() as td:
            q = Queue(Path(td))
            (q.codex_home / "auth.json").unlink()
            if fault == "torn":
                (q.codex_home / "auth.json").write_text("{not json")
            make_job(q.pending, "waits", q.reference, channel="codex")
            make_job(q.pending, "gem", q.reference, channel="gemini")
            proc = q.run({"waits": "ok", "gem": "ok"}, "--once", "--workers", "1", "--gemini-budget-usd", "10")
            ok(f"{fault} sign-in: the codex job was never claimed", (q.pending / "waits.json").is_file(), proc.stdout)
            ok(f"{fault} sign-in: exits nonzero, work remains", proc.returncode != 0)
            ok(f"{fault} sign-in: the log names the state and the renew command",
               "codex channel disabled" in proc.stdout and "renew" in proc.stdout, proc.stdout)
            ok(f"{fault} sign-in: the gemini job in the same queue still ran", (q.done / "gem.json").is_file(), proc.stdout)


def test_channel_comes_back_without_a_restart():
    """ARTPIPED_UNSTICK_CODEX_LEFT_THE_BUILDING: the SAME daemon turns the channel on again when the sign-in is back."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        (q.codex_home / "auth.json").unlink()
        make_job(q.pending, "waitcodex", q.reference, channel="codex")
        proc, log = _start(q, {"waitcodex": "ok"})
        try:
            ok("re-enable: no sign-in turns the channel off", _until(lambda: "codex channel disabled" in log.read_text()))
            time.sleep(1.5)
            ok("re-enable: it stays off and the job waits while the sign-in is gone",
               "re-enabled" not in log.read_text() and (q.pending / "waitcodex.json").is_file() and proc.poll() is None)
            q.sign_in()
            ok("re-enable: the waiting job renders in the same process",
               _until(lambda: (q.done / "waitcodex.json").is_file()) and proc.poll() is None
               and "codex channel re-enabled" in log.read_text(), log.read_text())
            def _clear_inflight():
                cur = [json.loads(f.read_text()) for f in q.status_dir.glob("artpiped_*.json")]
                return bool(cur) and all(not (x.get("in_flight") or []) for x in cur)
            cleared = _until(_clear_inflight, s=5.0)
            snaps = [json.loads(f.read_text()) for f in q.status_dir.glob("artpiped_*.json")]
            ok("re-enable: no phantom in-flight job", cleared, snaps)
        finally:
            _stop(proc)


def test_dead_login_is_tried_once_per_interval_and_recovers():
    """The ready check reads a file, so it cannot see a dead login. The channel tries one job per interval, fails none,
    and renders when the login answers again."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        make_job(q.pending, "j0", q.reference, channel="codex", priority=0)
        dead = {f"j{i}": {"behavior": "dead_login", "sleep_s": 0.3} for i in range(4)}
        timeline = q.root / "timeline.jsonl"
        proc, log = _start(q, dead, "--workers", "3", ARTPIPE_MOCK_TIMELINE=str(timeline))
        try:
            ok("dead login: the channel goes off", _until(lambda: "codex channel disabled" in log.read_text()))
            for i in range(1, 4):
                make_job(q.pending, f"j{i}", q.reference, channel="codex", priority=i)

            def attempts():
                return [json.loads(line) for line in timeline.read_text().splitlines()]

            ok("dead login: recheck tries a waiting job", _until(lambda: len(attempts()) >= 2), log.read_text())
            time.sleep(1.0)
            starts = sorted(row["start"] for row in attempts())
            ok("dead login: at most one call starts per recheck interval with three workers",
               all(b - a >= 0.5 for a, b in zip(starts, starts[1:])), starts)
            ok("dead login: no job failed", not any(q.failed.iterdir()), list(q.failed.iterdir()))
            (q.root / "control.json").write_text(json.dumps({k: "ok" for k in dead}))
            ok("dead login: all four render once it answers", _until(
                lambda: len([p for p in q.done.glob("j*.json") if not p.name.endswith(".manifest.json")]) == 4), log.read_text())
        finally:
            _stop(proc)


def test_n_workers_share_one_home():
    """Seven jobs, three workers, one sign-in folder: they overlap and all finish."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))
        control = {}
        for i in range(7):
            make_job(q.pending, f"conc{i}", q.reference, priority=0)
            control[f"conc{i}"] = {"behavior": "ok", "sleep_s": 1.5}
        timeline_path = q.root / "timeline.jsonl"
        os.environ["ARTPIPE_MOCK_TIMELINE"] = str(timeline_path)
        try:
            proc = q.run(control, "--once", "--workers", "3", timeout=120)
        finally:
            os.environ.pop("ARTPIPE_MOCK_TIMELINE", None)
        ok("one home: daemon exits 0", proc.returncode == 0, proc.stderr[-2000:])
        runs = [json.loads(l) for l in timeline_path.read_text().splitlines()] if timeline_path.is_file() else []
        events = sorted([(x["start"], 1) for x in runs] + [(x["end"], -1) for x in runs])
        cur = peak = 0
        for _, d in events:
            cur += d
            peak = max(peak, cur)
        ok("one home: all 7 runs happened and 3 ran together", len(runs) == 7 and peak == 3, f"peak={peak} runs={len(runs)}")
        done_ids = {p.stem for p in q.done.glob("*.json") if not p.name.endswith(".manifest.json")}
        ok("one home: every job landed in done/", len(done_ids) == 7, sorted(done_ids))


def test_queue_order_is_priority_then_ruled_then_age():
    """B2 of the 2026-10-08 latency report: the old (priority, filename) key
    put a ruled redraw 174th behind alphabetically-earlier bulk jobs. Order
    is now priority (0 first), then owner_note-carrying (ruled) jobs, then
    oldest `created`, then file mtime for a job with no `created`."""
    with tempfile.TemporaryDirectory() as td:
        q = Queue(Path(td))

        def put(job_id, priority, created=None, owner_note=None, mtime=None):
            job = job_dict(job_id, q.reference, priority)
            if created is not None:
                job["created"] = created
            if owner_note is not None:
                job["owner_note"] = owner_note
            dest = q.pending / f"{job_id}.json"
            common.atomic_write_json(dest, job)
            if mtime is not None:
                os.utime(dest, (mtime, mtime))

        put("aaa_bulk_new", 0, created="2026-10-08T10:00:00Z")
        put("bbb_bulk_old", 0, created="2026-10-01T10:00:00Z")
        put("zzz_ruled_new", 0, created="2026-10-08T12:00:00Z", owner_note="make it less cute")
        put("yyy_ruled_old", 0, created="2026-10-05T12:00:00Z", owner_note="redraw H")
        put("ccc_bulk_nocreated", 0, mtime=datetime(2026, 10, 3, tzinfo=timezone.utc).timestamp())
        put("aaa_prio5_ruled", 5, created="2026-09-01T00:00:00Z", owner_note="ASAP")
        put("ddd_blank_note", 0, created="2026-10-02T00:00:00Z", owner_note="  ")

        order = []
        while True:
            claimed = artpiped.claim_next(q.pending, q.active)
            if claimed is None:
                break
            order.append(claimed.stem)
        want = ["yyy_ruled_old", "zzz_ruled_new", "bbb_bulk_old", "ddd_blank_note",
                "ccc_bulk_nocreated", "aaa_bulk_new", "aaa_prio5_ruled"]
        ok("order: priority, then ruled (owner_note), then oldest created/mtime — never alphabetical",
           order == want, f"got {order}")


def test_fill_queue_files_any_slot_kept_art_included_and_carries_provenance():
    """RIMMANDRAKE_REMOVE_ART_QUEUE_BLOCK_OF_OCTOBER_ON_HIS_WORD (owner 2026-12-05: "Remove my block on art from
    10-19."): fill_queue judges no art state. A row for a slot of owner-kept art, a slot already redrawn and a slot
    nobody can classify are all filed, exit 0, and no job carries an `eligibility` verdict. The provenance fields
    (source_run, owner_ruling, replaces_kept, install_by_card) ride on the job unchanged. Red on the gated parent:
    its real gate refuses every one of these synthetic defs (REFUSED_UNCONFIRMED) and exits 1."""
    import contextlib
    import io
    saved = fill_queue._WORLD
    fill_queue._WORLD = False                      # resolve nothing: the rows say everything
    try:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            q = Queue(td / "q")

            def row(i, dn, **kw):
                return dict({"id": i, "rimflow_item_id": "SELFTEST_ARTPIPE", "target_def": dn,
                             "target_texpath": f"Things/{dn}", "prompt": "a creature", "canvas_w": 256,
                             "canvas_h": 256, "biome_neutral": True}, **kw)
            rows = [row("kept_slot", "ST_Kept"),
                    row("redrawn_slot", "ST_Redrawn", facings=["east", "south", "north"]),
                    row("unknown_slot", "ST_Unknown"),
                    row("ae_kept", "ST_KeptAE", source_run="prod_r1", replaces_kept=True, install_by_card="card X"),
                    row("ruled", "ST_Ruled", owner_ruling={"by": "art.py enact", "decisions": "/nowhere.json",
                                                           "sheet": "s", "row": "ST_Ruled"})]
            art = td / "rows.json"
            art.write_text(json.dumps(rows))
            dirs = ["--pending-dir", str(q.pending), "--active-dir", str(q.active), "--done-dir", str(q.done),
                    "--failed-dir", str(q.failed)]
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                rc = fill_queue.main(["--input", str(art)] + dirs)
            filed = {p.stem for p in q.pending.glob("*.json")}
            want = {"kept_slot", "redrawn_slot_east", "redrawn_slot_south", "redrawn_slot_north", "unknown_slot",
                    "ae_kept", "ruled"}
            ok("any slot: every row is filed, kept and redrawn slots included", filed == want,
               f"filed={sorted(filed)} stderr={err.getvalue()[-1500:]}")
            ok("any slot: exit 0", rc == 0, f"rc={rc} stderr={err.getvalue()[-800:]}")
            jobs = {p.stem: json.loads(p.read_text()) for p in q.pending.glob("*.json")}
            ok("any slot: no job carries an eligibility verdict",
               not any("eligibility" in j for j in jobs.values()), sorted(jobs))
            j = jobs.get("ae_kept", {})
            ok("any slot: the kept-art install card and the art-eval run ride on the job",
               j.get("replaces_kept") is True and j.get("install_by_card") == "card X" and j.get("source_run") == "prod_r1", j)
            ok("any slot: the owner ruling rides on the job as provenance",
               (jobs.get("ruled", {}).get("owner_ruling") or {}).get("row") == "ST_Ruled", jobs.get("ruled"))
    finally:
        fill_queue._WORLD = saved


def _start_with_recheck(q: "Queue", control: dict, recheck_s: float, *extra: str, **env_extra):
    (q.root / "control.json").write_text(json.dumps(control))
    env = dict(os.environ, ARTPIPE_LEGIBILITY_THRESHOLDS="", ARTPIPE_MOCK_CONTROL=str(q.root / "control.json"),
               ARTPIPE_HOUSEKEEPING_S="0.5", ARTPIPE_PREFLIGHT_RECHECK_S="0.5", **env_extra)
    log = q.root / "daemon.out"
    runner = ("import sys; sys.path.insert(0, sys.argv[1]); import artpiped; "
              f"artpiped.LEAVE_LINE_RECHECK_S = {recheck_s!r}; sys.exit(artpiped.main(sys.argv[2:]))")
    cmd = [sys.executable, "-c", runner, str(HERE), *q.daemon_args("--workers", "1", *extra)[2:]]
    with open(log, "w") as fh:
        proc = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, text=True, env=env)
    return proc, log


def _plant_leave_frame(frame_path: Path, left, *, reset_h: float = 100.0,
                       state: str = "MEASURED", ok_flag: bool = True, why: str = "") -> None:
    now = time.time()
    payload = {"now": now, "live": "lukas", "runs": [], "rows": {}, "codex": {
        "left": left, "ok": ok_flag, "state": state, "reset": now + reset_h * 3600, "reset_passed": False,
        "age_min": 1.0, "last_left": left, "why": why, "burn_h": 0.5}}
    tmp = frame_path.with_name(frame_path.name + ".tmp")
    tmp.write_text(json.dumps(payload))
    os.replace(tmp, frame_path)


def test_no_new_picture_at_the_leave_line():
    """./acct plan's Codex leave line holds the daemon: at or under it no new codex job is claimed; running jobs finish
    while queued jobs wait in pending/; over the line or on Codex's reset day the job renders."""
    import copy
    import account_plan as AP
    keys = ("RM_ACCOUNT_PLAN_DIR", "RM_ACCOUNT_PLAN_FRAME", "RM_OPS_WATCH_DIR")
    before = {k: os.environ.get(k) for k in keys}
    try:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            for k, name in zip(keys, ("plan", "frame.json", "ops")):
                os.environ[k] = str(tmp / name)
            frame = tmp / "frame.json"
            plan = AP.first_plan()
            line = next(s["leave"] for s in plan["steps"] if s["use"] == "codex")
            AP.commit(lambda _old: copy.deepcopy(plan), {"why": "selftest", "create": True}, base=None)

            q = Queue(tmp / "q")
            make_job(q.pending, "reserve", q.reference)
            _plant_leave_frame(frame, line)
            proc = q.run({}, "--once", "--workers", "1")
            ok("leave line: at the line the codex job stays pending, never claimed",
               (q.pending / "reserve.json").is_file() and not (q.done / "reserve.json").exists()
               and not (q.failed / "reserve.json").exists(), proc.stdout + proc.stderr)
            ok("leave line: the daemon says why it holds", "leave line" in proc.stdout, proc.stdout)

            # On Codex's reset day (within reset_day.hours), the plan lifts the line even under `line`.
            _plant_leave_frame(frame, max(1, line - 5), reset_h=2.0)
            proc_reset = q.run({}, "--once", "--workers", "1")
            ok("leave line: on Codex's reset day the plan lifts the line and the job renders",
               (q.done / "reserve.json").is_file(), proc_reset.stdout + proc_reset.stderr)

            # Crossing under the line while a job is in flight lets the running job finish and holds the next job.
            q2 = Queue(tmp / "q2")
            _plant_leave_frame(frame, line + 30)
            make_job(q2.pending, "inflight", q2.reference, priority=1)
            live, log = _start_with_recheck(
                q2, {"inflight": {"behavior": "ok", "sleep_s": 1.8}, "queued_after": "ok"},
                0.3, "--workers", "2")
            try:
                ok("leave line: first job is claimed and running",
                   _until(lambda: (q2.active / "inflight.json").is_file()), log.read_text())
                _plant_leave_frame(frame, max(0, line - 5))
                time.sleep(0.45)  # past recheck_s so the running daemon sees the drop before queued_after arrives
                make_job(q2.pending, "queued_after", q2.reference, priority=2)
                ok("leave line: the already-running job finishes cleanly after the line is crossed",
                   _until(lambda: (q2.done / "inflight.json").is_file()), log.read_text())
                time.sleep(0.6)
                ok("leave line: the queued job waits in pending/ and is not claimed",
                   (q2.pending / "queued_after.json").is_file()
                   and not (q2.done / "queued_after.json").exists()
                   and not (q2.failed / "queued_after.json").exists()
                   and "codex held at its leave line" in log.read_text(), log.read_text())
            finally:
                _stop(live)
    finally:
        for k, v in before.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def test_the_line_is_reread_without_a_restart():
    """A running daemon asks again after LEAVE_LINE_RECHECK_S, so a crossed or lifted line takes effect with no
    restart; between two asks it does not read the meter again. An unreadable meter holds nothing."""
    import copy
    import account_plan as AP
    now, asked, said = [1000.0], [], []
    state = ["OK"]

    def ask():
        asked.append(1)
        return {"state": state[0], "why": "codex: test"}

    gate = artpiped.LeaveLine(ask=ask, say=said.append, clock=lambda: now[0])
    ok("leave line reread: over the line is not held", not gate.held())
    state[0] = "LINE"
    ok("leave line reread: inside the interval the meter is not read again", not gate.held() and len(asked) == 1)
    now[0] += artpiped.LEAVE_LINE_RECHECK_S
    ok("leave line reread: a crossed line holds with no restart", gate.held() and gate.held() and len(asked) == 2)
    state[0] = "OK"
    now[0] += artpiped.LEAVE_LINE_RECHECK_S
    ok("leave line reread: a lifted line frees the channel", not gate.held())
    ok("leave line reread: each change is said once", len(said) == 2, said)
    state[0] = "UNMEASURED"
    now[0] += artpiped.LEAVE_LINE_RECHECK_S
    ok("leave line reread: an unread meter holds nothing", not gate.held())

    keys = ("RM_ACCOUNT_PLAN_DIR", "RM_ACCOUNT_PLAN_FRAME", "RM_OPS_WATCH_DIR")
    before = {k: os.environ.get(k) for k in keys}
    try:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            for k, name in zip(keys, ("plan", "frame.json", "ops")):
                os.environ[k] = str(tmp / name)
            frame = tmp / "frame.json"
            plan = AP.first_plan()
            line = next(s["leave"] for s in plan["steps"] if s["use"] == "codex")
            AP.commit(lambda _old: copy.deepcopy(plan), {"why": "selftest", "create": True}, base=None)

            # Real running daemon: starts held at the line, then resumes and renders once frame.json rises, no restart.
            q = Queue(tmp / "q")
            _plant_leave_frame(frame, line)
            make_job(q.pending, "waits", q.reference)
            live, log = _start_with_recheck(q, {"waits": "ok"}, 0.3)
            try:
                ok("leave line reread e2e: running daemon holds at the leave line",
                   _until(lambda: "codex held at its leave line" in log.read_text()), log.read_text())
                time.sleep(0.5)
                ok("leave line reread e2e: job stays waiting while at the line",
                   (q.pending / "waits.json").is_file() and live.poll() is None, log.read_text())
                _plant_leave_frame(frame, line + 30)
                ok("leave line reread e2e: the same running daemon renders once the line lifts, no restart",
                   _until(lambda: (q.done / "waits.json").is_file())
                   and "codex leave line clear" in log.read_text() and live.poll() is None, log.read_text())
            finally:
                _stop(live)

            # Real unreadable meter cases (absent, torn JSON, UNMEASURED): real daemon holds nothing and renders.
            for kind in ("absent", "torn", "unmeasured"):
                q2 = Queue(tmp / f"q_{kind}")
                make_job(q2.pending, f"unread_{kind}", q2.reference)
                if kind == "absent":
                    frame.unlink(missing_ok=True)
                elif kind == "torn":
                    frame.write_text("{not valid json")
                else:
                    _plant_leave_frame(frame, None, state="UNMEASURED", ok_flag=False, why="meter unavailable")
                proc = q2.run({}, "--once", "--workers", "1")
                ok(f"leave line unread ({kind}): unreadable meter holds nothing, job renders",
                   proc.returncode == 0 and (q2.done / f"unread_{kind}.json").is_file(),
                   proc.stdout + proc.stderr)
    finally:
        for k, v in before.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def main() -> int:
    # Gate off by default for every in-process test — synthetic fixtures are
    # not art. The legibility test opts back in around its own calls.
    os.environ.setdefault("ARTPIPE_LEGIBILITY_THRESHOLDS", "")
    # fill_queue pins every reference into the art store: fixtures go to a throwaway store, never the real one
    import atexit
    artstore_tmp = tempfile.mkdtemp(prefix="selftest_artstore_")
    atexit.register(shutil.rmtree, artstore_tmp, True)
    os.environ["ARTSTORE"] = artstore_tmp
    for fn in (
        test_crash_reconciliation,
        test_orphan_wedge_housekeeping,
        test_legibility_gate_rejects_mud_passes_shipping_and_disables_cleanly,
        test_flora_never_gated_or_stroked_by_creature_model,
        test_claim_next_stamps_fresh_mtime_not_filing_time,
        test_row5_no_manifest_fails_request_not_account,
        test_row1_rate_limit_hard_stop,
        test_row1_refusal_is_a_pause_that_ends,
        test_row1_refused_job_goes_back_to_the_queue,
        test_prompt_echo_does_not_cause_false_hard_stop,
        test_stale_output_never_accepted_after_worker_failure,
        test_nonzero_exit_never_trusted_even_with_a_fresh_looking_image,
        test_validator_catches_bad_file,
        test_cannot_validate_distinguished_from_reject,
        test_fill_queue_verifies_reference_path_and_stores_absolute,
        test_fill_queue_pins_reference_so_it_outlives_its_clone,
        test_fill_queue_blank_priority_cell_does_not_crash,
        test_fill_queue_write_job_never_leaves_a_corrupt_id_blocking_file,
        test_two_concurrent_daemons_claim_atomically,
        test_dry_run_never_touches_the_queue,
        test_fill_queue_refuses_duplicate_id,
        test_fill_queue_refuses_contradicted_facing_prompt_at_filing,
        test_load_job_validates_value_shapes_not_just_key_presence,
        test_load_job_refuses_a_facing_job_whose_prompt_contradicts_the_stamp,
        test_building_facing_gets_the_top_down_building_clause,
        test_north_south_facing_clause_names_the_camera_and_the_swimmer_view,
        test_load_job_accepts_and_validates_derive_from,
        test_claim_next_holds_derived_job_until_master_resolves,
        test_claim_next_releases_derived_job_when_master_failed,
        test_derived_job_routes_to_failed_naming_the_master,
        test_derived_job_attaches_master_and_skips_reskin_validate_end_to_end,
        test_derivation_duplicate_gate_fails_exact_copy_passes_different_image,
        test_fill_queue_carries_owner_note_canon_na_and_warns_on_unknown,
        test_fill_queue_derives_north_south_from_east_master,
        test_fill_queue_binds_every_job_to_its_subject,
        test_fill_queue_orders_a_plant_from_its_own_text,
        test_detector_meter_thresholds,
        test_meters_flow_end_to_end_through_codex_grumpiness,
        test_meter_after_never_reads_a_previous_jobs_rollout,
        test_detector_wall_clock_halving,
        test_row6_timeout_language_never_reads_as_rate_limited,
        test_rate_limit_marker_strips_prompt_echo_but_not_real_refusals,
        test_requeued_job_leaves_status_in_flight,
        test_reference_less_job_size_mismatch_is_caught,
        test_oversized_same_aspect_is_downscaled_and_kept,
        test_oversized_wrong_aspect_still_rejected,
        test_reference_less_job_correct_size_still_passes,
        test_worker_self_report_folded_into_manifest_and_detects_row1,
        test_detector_deescalates_after_fresh_healthy_reading,
        test_detector_resets_at_coercion_never_crashes,
        test_detector_weekly_resets_at_self_heals_the_wedge,
        test_exit_code_zero_on_clean_drain_with_healthy_meters,
        test_per_job_scratch_directory_is_real_not_shared,
        test_codex_one_retry_rescues_transient_failure,
        test_codex_retry_never_applied_to_rate_limited,
        test_detector_wall_clock_uses_rolling_median_not_naive_last_three,
        test_repair_completes_manifest_written_but_not_moved_crash,
        test_repair_leaves_genuinely_ambiguous_state_alone,
        test_repair_discards_byte_identical_duplicate_id_collision,
        test_repair_leaves_differing_duplicate_id_collision_for_a_human,
        test_repair_standalone_flag_works_without_reconcile_only,
        test_gemini_channel_routes_and_records_cost,
        test_gemini_default_budget_is_zero_and_refuses_the_channel,
        test_gemini_bad_image_is_caught_by_revalidation_and_still_billed,
        test_gemini_api_error_never_billed,
        test_gemini_wrong_size_caught_independent_of_validator,
        test_gemini_budget_hard_stop,
        test_gemini_budget_is_durable_across_restarts,
        test_gemini_never_touches_codex_homes,
        test_could_not_start_spends_no_attempt,
        test_bad_input_fails_the_job_not_the_channel,
        test_home_without_signin_is_not_ready,
        test_channel_comes_back_without_a_restart,
        test_dead_login_is_tried_once_per_interval_and_recovers,
        test_n_workers_share_one_home,
        test_mixed_channel_queue_codex_wedge_does_not_block_gemini,
        test_fill_queue_channel_flag_and_per_row_override,
        test_run_validator_never_raises_on_timeout_or_bad_exit,
        test_validator_crash_reported_as_validator_error_not_bad_reference_end_to_end,
        test_gemini_validator_error_preserves_channel_and_bills_correctly,
        test_process_job_exception_safety_net_preserves_gemini_channel_and_cost,
        test_reconcile_ignores_worker_last_message_sidecar,
        test_repair_ignores_worker_last_message_sidecar,
        test_retry_decision_reads_last_message_note_before_retrying,
        test_reconcile_min_age_derives_from_timeout_edit,
        test_agents_md_manifest_example_uses_absolute_path_wording,
        test_prune_old_scratch_dirs_removes_only_old_terminally_decided_jobs,
        test_prune_keeps_a_finished_picture_that_the_art_store_does_not_hold,
        test_prune_wired_into_daemon_startup,
        test_gemini_cost_billed_only_on_genuine_success_not_exit_0_alone,
        test_gemini_budget_reservation_prevents_concurrent_overshoot,
        test_finalize_job_writes_throughput_before_manifest,
        test_malformed_gemini_job_preserves_channel_and_releases_reservation,
        test_gemini_budget_spend_is_read_live_not_cached_at_construction,
        test_gemini_budget_live_reread_sees_concurrent_external_spend_end_to_end,
        test_recovered_throttle_note_never_fails_a_successful_job,
        test_detector_unwedges_via_direct_meter_reread_without_a_new_job,
        test_daemon_unwedges_codex_channel_without_restart_end_to_end,
        test_reconcile_never_requeues_gemini_orphan_with_existing_throughput_row,
        test_reconcile_still_requeues_codex_orphan_regardless_of_throughput_row,
        test_wall_clock_baseline_is_per_mode_not_pooled,
        test_finalize_job_feeds_per_attempt_not_summed_wall_clock,
        test_gemini_budget_admission_and_reserve_share_predicate_with_fractional_cap,
        test_gemini_budget_never_overshoots_cap_with_concurrent_gemini_workers_end_to_end,
        test_gemini_intent_row_written_before_worker_runs_and_excluded_from_spend,
        test_reconcile_catches_crash_during_gemini_api_call_via_intent_row,
        test_default_reconcile_min_age_accounts_for_gemini_timeout_too,
        test_dry_run_never_creates_queue_directories,
        test_artreg_withdraw_retires_stale_queued_targets,
        test_artreg_retired_verdict_events_never_move_state,
        test_read_gemini_spend_counts_skipped_unparseable_lines,
        test_gemini_budget_ledger_strict_refuses_admission_on_torn_line,
        test_read_gemini_spend_locked_caches_by_size_and_mtime,
        test_looks_gemini_quota_error_detects_429_but_not_generic_error,
        test_process_gemini_job_marks_quota_error_worker_status_end_to_end,
        test_gemini_budget_backs_off_after_quota_error_and_recovers,
        test_gemini_quota_error_backs_off_and_blocks_next_gemini_job_end_to_end,
        test_job_art_info_unset_art_class_does_not_fall_through_to_drawsize,
        test_requeue_flakes_skips_and_reports_a_bad_manifest,
        test_requeue_flakes_refuses_without_pending_dir,
        test_cancel_jobs_takes_pending_out_and_spares_running,
        test_detector_selects_meter_by_declared_window_not_position,
        test_queue_order_is_priority_then_ruled_then_age,
        test_no_image_failure_is_classified_retryable,
        test_a_safety_refusal_is_final,
        test_no_image_gets_two_firm_retries_end_to_end,
        test_fill_queue_files_any_slot_kept_art_included_and_carries_provenance,
        test_no_new_picture_at_the_leave_line,
        test_the_line_is_reread_without_a_restart,
    ):
        print(f"--- {fn.__name__} ---")
        try:
            fn()
        except Exception as exc:  # a raised exception is a FAIL, not a crash of the suite
            FAILED.append(fn.__name__)
            print(f"FAIL  {fn.__name__} raised {type(exc).__name__}: {exc}")

    print()
    if FAILED:
        print(f"{len(FAILED)} FAILED: {', '.join(FAILED)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
