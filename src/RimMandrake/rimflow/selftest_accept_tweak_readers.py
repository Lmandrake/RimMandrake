#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_TWEAK_READERS_OBEY_ACCOUNT_PLAN_ANY_PROVIDER.

Runs real tweak.py and real account_plan.py against a temporary git repo,
fake remote, temporary control.db, fake clock/frame, and fake launcher shims
(codex, agy, claude) on PATH. Never reads or writes live state and never
starts a real LLM call.
"""
from contextlib import contextmanager
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(UTILS))

import account_plan as AP
import code_review_status
import control as C
import control_settings as S
import tweak as T


MOD = "Example"
CONCEPT = f"design/concepts/{MOD}"
SOURCE = f"src/RimMandrake/{MOD}"
DEF = f"{SOURCE}/Defs/Rate.xml"
TEST = f"{SOURCE}/selftest_rate.py"
TABLE = f"{CONCEPT}/version/test_table.json"
STAGE = f"{CONCEPT}/version/stage_record.json"
VERSION = f"{CONCEPT}/version/VERSION.json"
EXAM = f"{CONCEPT}/exam.json"
NOW = 1796700000.0
RESET = NOW + 4 * 86400.0


def put(root, rel, data):
    target = Path(root) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def commit(root, subject, *paths):
    git(root, "add", "--", *paths)
    git(root, "commit", "-qm", subject)
    return git(root, "rev-parse", "HEAD")


def _write_shim(bin_dir, exe_name, provider, log_path):
    script = (
        f"#!{sys.executable}\n"
        "import json, sys\n"
        f"log_path = {str(log_path)!r}\n"
        "stdin_text = sys.stdin.read() if not sys.stdin.isatty() else ''\n"
        f"entry = {{'provider': {provider!r}, 'exe': {exe_name!r}, 'argv': sys.argv[1:], 'stdin': stdin_text}}\n"
        "with open(log_path, 'a', encoding='utf-8') as fh:\n"
        "    fh.write(json.dumps(entry) + '\\n')\n"
        "print(json.dumps({'decision': 'pass'}))\n"
    )
    path = Path(bin_dir) / exe_name
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _seed_account_plan(db_path, plan_dir, switch_dir, frame_path, *, codex_left, agy_left, claude_left):
    """Write a self-contained account plan to the temp control.db and frame file."""
    plan = AP.first_plan()
    plan["accounts"]["agy"] = {"kind": "meter"}
    plan["steps"] = [
        {"name": "steven", "use": "steven", "leave": 30, "why": "acceptance fixture"},
        {"name": "codex", "use": "codex", "leave": 25, "why": "acceptance fixture"},
        {"name": "agy", "use": "agy", "leave": 15, "why": "acceptance fixture"},
    ]
    env = {
        "RM_CONTROL_DB": str(db_path),
        "RM_ACCOUNT_PLAN_DIR": str(plan_dir),
        "RM_SWITCH_PLAN_DIR": str(switch_dir),
        "RM_ACCOUNT_PLAN_NOW": str(NOW),
        "RM_ACCOUNT_PLAN_FRAME": str(frame_path),
    }
    codex_row = {"source": "MEASURED", "stale": False, "week_pct_left": codex_left, "week_resets_at": AP.iso(RESET)}
    agy_row = {"source": "MEASURED", "stale": False, "week_pct_left": agy_left, "week_resets_at": AP.iso(RESET)}
    steven_row = {"source": "MEASURED", "stale": False, "week_pct_left": claude_left, "week_resets_at": AP.iso(RESET)}
    frame = {
        "now": NOW,
        "live": "steven",
        "rows": {"steven": steven_row},
        "codex": AP.reading(codex_row, NOW),
        "agy": AP.reading(agy_row, NOW),
        "notice": None,
        "published": None,
        "runs": [],
        "markers": [],
        "switches": [],
        "series": [],
        "burn_h": 1.0,
    }
    Path(frame_path).write_text(json.dumps(frame), encoding="utf-8")
    with patch.dict(os.environ, env):
        AP.commit(lambda _old: plan, {"by": "selftest", "why": "acceptance fixture", "create": True})
    return env


@contextmanager
def sandbox(*, codex_left, agy_left, claude_left):
    with tempfile.TemporaryDirectory(prefix="rm-accept-tweak-readers-") as tmp:
        base_dir = Path(tmp)
        root = base_dir / "clone"
        remote = base_dir / "origin.git"
        db_path = base_dir / "control.db"
        plan_dir = base_dir / "account_plan"
        switch_dir = base_dir / "switch_plan"
        frame_path = base_dir / "frame.json"
        bin_dir = base_dir / "bin"
        log_path = base_dir / "reader_calls.jsonl"
        for d in (root, plan_dir, switch_dir, bin_dir):
            d.mkdir(parents=True, exist_ok=True)

        git(root, "init", "-q")
        git(root, "config", "user.name", "Acceptance")
        git(root, "config", "user.email", "acceptance@example.invalid")
        tests = {"RATE": {"kind": "offline", "reads": [DEF], "file": TEST, "command": "python3 " + TEST}}
        for rel, data in {
            DEF: "<Defs><ThingDef><defName>Example</defName><rate>2</rate></ThingDef></Defs>\n",
            TEST: "assert True\n",
            TABLE: {"bars": [], "tests": tests},
            VERSION: {"state": "locked", "version": "0.2.0", "scope_answer": "OWNER:1"},
            STAGE: {"stage": "passed", "moves": [{"to": "passed"}]},
            EXAM: {"state": "signed"},
        }.items():
            put(root, rel, data)
        base_sha = commit(root, "fixture", DEF, TEST, TABLE, VERSION, STAGE, EXAM)
        git(root, "branch", "-M", "main")
        git(base_dir, "init", "-q", "--bare", str(remote))
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
        git(root, "remote", "add", "origin", str(remote))
        git(root, "push", "-q", "origin", "main:refs/heads/main")

        # Edit DEF in working tree (unstaged), ready for ./tweak.
        put(root, DEF, (root / DEF).read_text().replace(">2<", ">3<"))

        C.init(str(db_path))
        S.set_values({"mod_pipeline.advancing": [MOD]}, "acceptance fixture", p=str(db_path))
        acct_env = _seed_account_plan(
            db_path, plan_dir, switch_dir, frame_path,
            codex_left=codex_left, agy_left=agy_left, claude_left=claude_left,
        )

        _write_shim(bin_dir, "codex", "codex", log_path)
        _write_shim(bin_dir, "agy", "gemini", log_path)
        _write_shim(bin_dir, "claude", "claude", log_path)
        acct_env["PATH"] = f"{bin_dir}:{os.environ.get('PATH', '')}"

        def make_scratch(_mod):
            work = base_dir / f"work-{os.getpid()}"
            git(base_dir, "clone", "-q", str(remote), str(work))
            git(work, "config", "user.name", "Acceptance")
            git(work, "config", "user.email", "acceptance@example.invalid")
            return work

        def run_tweak(maker="codex", subject="Tune rate"):
            old_cwd = os.getcwd()
            out_buf, err_buf = io.StringIO(), io.StringIO()
            os.chdir(root)
            try:
                with patch.dict(os.environ, acct_env), \
                        patch.object(T, "scratch_checkout", side_effect=make_scratch), \
                        patch.object(T, "pipeline_at", return_value={}), \
                        patch.object(T.P, "pipeline_cfg", return_value={}), \
                        patch.object(T.P, "RM_ROOT", str(base_dir)), \
                        patch.object(T.P, "toplevel", return_value=str(root)), \
                        patch.object(code_review_status, "flags", return_value=set()), \
                        patch.object(sys, "stdout", out_buf), \
                        patch.object(sys, "stderr", err_buf):
                    try:
                        rc = T.main([MOD, "-m", subject, "--maker", maker, DEF])
                    except SystemExit as exc:
                        rc = exc.code if isinstance(exc.code, int) else 2
            finally:
                os.chdir(old_cwd)
            calls = []
            if log_path.exists():
                calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
            remote_head = git(remote, "rev-parse", "refs/heads/main")
            return {
                "rc": rc,
                "stdout": out_buf.getvalue(),
                "stderr": err_buf.getvalue(),
                "calls": calls,
                "base": base_sha,
                "head": remote_head,
                "remote": remote,
                "root": root,
            }

        yield run_tweak


def _receipt_on_remote(res):
    git(res["root"], "fetch", "-q", "origin", "main")
    changed = T.changes(res["root"], res["base"], res["head"])
    prefix = f"{CONCEPT}/version/tweaks/"
    recs = [p for p in changed if p.startswith(prefix) and p.endswith(".json")]
    assert len(recs) == 1, f"expected 1 receipt on remote, got {recs} (changed={changed})"
    return json.loads(T.blob(res["root"], res["head"], recs[0]))


def scenario_codex_under_line_gemini_reads():
    # Codex is under its 25% leave line (20%); Gemini (60% > 15%) and Claude (50% > 30%) are open.
    # Maker is claude, so Codex would be preferred first if open, but Gemini must read and Codex must not be called.
    with sandbox(codex_left=20, agy_left=60, claude_left=50) as run_tweak:
        res = run_tweak(maker="claude")
        assert res["rc"] == 0, f"expected landing, got rc={res['rc']} stderr={res['stderr']}"
        called = [c["provider"] for c in res["calls"]]
        assert called == ["gemini"], f"expected only gemini to be called, got {called}"
        assert "codex" not in called, "Codex must not be called when under its leave line"


def scenario_maker_never_reads_its_own_change():
    # Change made by Gemini; Codex is open (60% > 25%), Gemini is open (60% > 15%).
    # Another provider (not Gemini) must read.
    with sandbox(codex_left=60, agy_left=60, claude_left=50) as run_tweak:
        res = run_tweak(maker="gemini")
        assert res["rc"] == 0, f"expected landing, got rc={res['rc']} stderr={res['stderr']}"
        called = [c["provider"] for c in res["calls"]]
        assert called and "gemini" not in called, f"maker gemini must never read its own change: {called}"


def scenario_no_provider_open_names_each_reason():
    # All three providers under their leave lines: codex 20% <= 25%, agy 10% <= 15%, steven 10% <= 30%.
    with sandbox(codex_left=20, agy_left=10, claude_left=10) as run_tweak:
        res = run_tweak(maker="codex")
        assert res["rc"] != 0, f"expected refusal when all readers closed, got rc={res['rc']}"
        assert res["head"] == res["base"], "Tweak must not land when no reader is allowed"
        assert res["calls"] == [], f"no reader should be called when all are closed: {res['calls']}"
        msg = res["stderr"]
        for needle in ("codex", "gemini", "claude", "./tweak"):
            assert needle in msg, f"expected {needle!r} in refusal message: {msg!r}"
        # Each closed reader must have its account-plan reason shown.
        assert "agy" in msg and "15%" in msg, f"expected Gemini account-plan reason in: {msg!r}"
        assert "steven" in msg, f"expected Claude account-plan reason in: {msg!r}"


def scenario_claude_can_read():
    # Codex (20% <= 25%) and Gemini (10% <= 15%) closed; Claude (50% > 30%) open; maker is codex.
    with sandbox(codex_left=20, agy_left=10, claude_left=50) as run_tweak:
        res = run_tweak(maker="codex")
        assert res["rc"] == 0, f"expected Claude to read and land, got rc={res['rc']} stderr={res['stderr']}"
        called = [c["provider"] for c in res["calls"]]
        assert called == ["claude"], f"expected claude to read, got {called}"
        # Claude must be invoked headless with no tools and explicit effort.
        argv = res["calls"][0]["argv"]
        assert "-p" in argv and "--tools" in argv and "" in argv, f"bad claude argv: {argv}"
        assert "--effort" in argv, f"missing --effort in claude argv: {argv}"
        assert "--bare" not in argv, f"--bare must never be used: {argv}"


def scenario_receipt_names_the_reader():
    # With Claude reading, the landed receipt must pass valid_receipt and name claude.
    with sandbox(codex_left=20, agy_left=10, claude_left=50) as run_tweak:
        res = run_tweak(maker="codex")
        assert res["rc"] == 0, f"expected landing, got rc={res['rc']} stderr={res['stderr']}"
        assert res["head"] != res["base"], "expected new commit on remote"
        rec = _receipt_on_remote(res)
        assert rec["reads"] == ["claude"], f"receipt reads must name claude: {rec}"
        assert T.valid_receipt(rec, MOD, rec["id"]), f"receipt must be valid: {rec}"
    # And confirm Tweak stays outside work_router.
    assert "work_router" not in sys.modules, "Tweak must stay outside work_router"


SCENARIOS = (
    ("codex_under_line_gemini_reads", scenario_codex_under_line_gemini_reads),
    ("maker_never_reads_its_own_change", scenario_maker_never_reads_its_own_change),
    ("no_provider_open_names_each_reason", scenario_no_provider_open_names_each_reason),
    ("claude_can_read", scenario_claude_can_read),
    ("receipt_names_the_reader", scenario_receipt_names_the_reader),
)


def main():
    failed = 0
    for name, fn in SCENARIOS:
        try:
            fn()
            print(f"PASS {name}", flush=True)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
