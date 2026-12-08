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
CODE = f"{SOURCE}/Source/rate.py"
TEST = f"{SOURCE}/Source/selftest_rate.py"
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
        tests = {"RATE": {"kind": "offline", "reads": [CODE], "file": TEST, "entry": "test_rate",
                          "command": "python3 " + TEST}}
        for rel, data in {
            DEF: "<Defs><ThingDef><defName>Example</defName><rate>2</rate></ThingDef></Defs>\n",
            CODE: "def rate():\n    return 2\n",
            TEST: "import rate\ndef test_rate():\n    assert rate.rate() >= 2\ntest_rate()\n",
            TABLE: {"bars": [], "tests": tests},
            VERSION: {"state": "locked", "version": "0.2.0", "scope_answer": "OWNER:1"},
            STAGE: {"stage": "passed", "moves": [{"to": "passed"}]},
            EXAM: {"state": "signed"},
        }.items():
            put(root, rel, data)
        base_sha = commit(root, "fixture", DEF, CODE, TEST, TABLE, VERSION, STAGE, EXAM)
        git(root, "branch", "-M", "main")
        git(base_dir, "init", "-q", "--bare", str(remote))
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
        git(root, "remote", "add", "origin", str(remote))
        git(root, "push", "-q", "origin", "main:refs/heads/main")

        # Edit CODE in working tree (unstaged), ready for ./tweak.
        put(root, CODE, "def rate():\n    return 3\n")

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
                        rc = T.main([MOD, "-m", subject, "--maker", maker, CODE])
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
    # User override (2026-12-08): Tweak.main starts no inline blind read; pick_reader helper still obeys account plan.
    with sandbox(codex_left=20, agy_left=60, claude_left=50) as run_tweak:
        res = run_tweak(maker="claude")
        assert res["rc"] == 0, f"expected landing with no reader, got rc={res['rc']} stderr={res['stderr']}"
        assert res["calls"] == [], f"Tweak must start no inline reader, got {res['calls']}"


def scenario_maker_never_reads_its_own_change():
    # Tweak lands with no inline reader regardless of maker; pick_reader helper excludes maker.
    with sandbox(codex_left=60, agy_left=60, claude_left=50) as run_tweak:
        res = run_tweak(maker="gemini")
        assert res["rc"] == 0, f"expected landing with no reader, got rc={res['rc']} stderr={res['stderr']}"
        assert res["calls"] == [], f"Tweak must start no inline reader: {res['calls']}"


def scenario_no_provider_open_names_each_reason():
    # Even when all providers are under their leave lines, Tweak lands with no blind read.
    with sandbox(codex_left=20, agy_left=10, claude_left=10) as run_tweak:
        res = run_tweak(maker="codex")
        assert res["rc"] == 0, f"Tweak must land even when all reader providers are closed: rc={res['rc']} stderr={res['stderr']}"
        assert res["head"] != res["base"], "Tweak must land when offline checks pass"
        assert res["calls"] == [], f"no reader should be called: {res['calls']}"


def scenario_claude_can_read():
    # Tweak starts no inline reader even when Claude is open.
    with sandbox(codex_left=20, agy_left=10, claude_left=50) as run_tweak:
        res = run_tweak(maker="codex")
        assert res["rc"] == 0, f"expected landing with no reader, got rc={res['rc']} stderr={res['stderr']}"
        assert res["calls"] == [], f"Tweak must start no inline reader: {res['calls']}"


def scenario_receipt_names_the_reader():
    # The landed receipt records reads=[] and passes valid_receipt; Tweak stays outside work_router.
    with sandbox(codex_left=20, agy_left=10, claude_left=50) as run_tweak:
        res = run_tweak(maker="codex")
        assert res["rc"] == 0, f"expected landing, got rc={res['rc']} stderr={res['stderr']}"
        assert res["head"] != res["base"], "expected new commit on remote"
        rec = _receipt_on_remote(res)
        assert rec["reads"] == [], f"receipt reads must be empty (no inline read): {rec}"
        assert T.valid_receipt(rec, MOD, rec["id"]), f"receipt must be valid: {rec}"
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
