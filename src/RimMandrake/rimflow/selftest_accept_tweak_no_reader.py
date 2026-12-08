#!/usr/bin/env python3
"""Acceptance test (RIMMANDRAKE_APPLY_FIVE_PIPELINE_RULINGS_FOURTEEN_DOC_CLASHES, ruling 2 — user override):
a Tweak asks for no blind reader and starts no read, with a code path and without one, and its receipt is accepted
with no reader; a Tweak that changes a mod's C# file marks that file unread on its receipt, and gemini_scan_census.py
counts that file as left until it is read at its current bytes.

Offline, temporary git repo and control.db, fake provider shims on PATH.
"""
from contextlib import contextmanager
import hashlib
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

import code_review_status
import control as C
import control_settings as S
import gemini_scan_census as GSC
import tweak as T

MOD = "Example"
CONCEPT = f"design/concepts/{MOD}"
SOURCE = f"src/RimMandrake/{MOD}"
DEF = f"{SOURCE}/Defs/Rate.xml"
PY_CODE = f"{SOURCE}/Source/rate.py"
CS_CODE = f"{SOURCE}/Source/RateCalc.cs"
DLL = f"{SOURCE}/Assemblies/Example.dll"
SRCHASH = f"{SOURCE}/Assemblies/Example.dll.srchash"
TEST_DEF = f"{SOURCE}/selftest_rate_def.py"
TEST_PY = f"{SOURCE}/Source/selftest_rate_code.py"
TEST_CS = f"{SOURCE}/selftest_rate_cs.py"
TABLE = f"{CONCEPT}/version/test_table.json"
STAGE = f"{CONCEPT}/version/stage_record.json"
VERSION = f"{CONCEPT}/version/VERSION.json"
EXAM = f"{CONCEPT}/exam.json"


def put(root, rel, data):
    target = Path(root) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        target.write_bytes(data)
    else:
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
        f"entry = {{'provider': {provider!r}, 'exe': {exe_name!r}, 'argv': sys.argv[1:]}}\n"
        "with open(log_path, 'a', encoding='utf-8') as fh:\n"
        "    fh.write(json.dumps(entry) + '\\n')\n"
        "print(json.dumps({'decision': 'pass'}))\n"
    )
    path = Path(bin_dir) / exe_name
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


@contextmanager
def sandbox(*, edit_kind):
    with tempfile.TemporaryDirectory(prefix="rm-accept-tweak-no-reader-") as tmp:
        base_dir = Path(tmp)
        root = base_dir / "clone"
        remote = base_dir / "origin.git"
        db_path = base_dir / "control.db"
        bin_dir = base_dir / "bin"
        log_path = base_dir / "reader_calls.jsonl"
        for d in (root, bin_dir):
            d.mkdir(parents=True, exist_ok=True)

        git(root, "init", "-q")
        git(root, "config", "user.name", "Acceptance")
        git(root, "config", "user.email", "acceptance@example.invalid")
        tests = {
            "RATE_DEF": {"kind": "offline", "reads": [DEF], "file": TEST_DEF, "command": "python3 " + TEST_DEF},
            "RATE_PY": {"kind": "offline", "reads": [PY_CODE], "file": TEST_PY, "entry": "test_rate",
                        "command": "python3 " + TEST_PY},
            "RATE_CS": {"kind": "offline", "reads": [CS_CODE], "file": TEST_CS, "command": "python3 " + TEST_CS},
        }
        cs_old = "namespace RimMandrake.Example {\n    public static class RateCalc {\n        public static int Value() { return 2; }\n    }\n}\n"
        cs_new = "namespace RimMandrake.Example {\n    public static class RateCalc {\n        public static int Value() { return 3; }\n    }\n}\n"
        for rel, data in {
            DEF: "<Defs><ThingDef><defName>Example</defName><rate>2</rate></ThingDef></Defs>\n",
            PY_CODE: "def rate():\n    return 2\n",
            CS_CODE: cs_old,
            DLL: b"DLL-V1",
            SRCHASH: "v1\n",
            TEST_DEF: "assert True\n",
            TEST_PY: "import rate\ndef test_rate():\n    assert rate.rate() >= 2\ntest_rate()\n",
            TEST_CS: "assert True\n",
            TABLE: {"bars": [], "tests": tests},
            VERSION: {"state": "locked", "version": "0.2.0", "scope_answer": "OWNER:1"},
            STAGE: {"stage": "passed", "moves": [{"to": "passed"}]},
            EXAM: {"state": "signed"},
        }.items():
            put(root, rel, data)
        base_sha = commit(root, "fixture", DEF, PY_CODE, CS_CODE, DLL, SRCHASH, TEST_DEF, TEST_PY, TEST_CS,
                          TABLE, VERSION, STAGE, EXAM)
        git(root, "branch", "-M", "main")
        git(base_dir, "init", "-q", "--bare", str(remote))
        git(remote, "symbolic-ref", "HEAD", "refs/heads/main")
        git(root, "remote", "add", "origin", str(remote))
        git(root, "push", "-q", "origin", "main:refs/heads/main")

        if edit_kind == "def":
            put(root, DEF, (root / DEF).read_text().replace(">2<", ">3<"))
            edited = [DEF]
        elif edit_kind == "py":
            put(root, PY_CODE, "def rate():\n    return 3\n")
            edited = [PY_CODE]
        else:
            put(root, CS_CODE, cs_new)
            put(root, DLL, b"DLL-V2")
            put(root, SRCHASH, "v2\n")
            edited = [CS_CODE, DLL, SRCHASH]

        C.init(str(db_path))
        S.set_values({"mod_pipeline.advancing": [MOD]}, "acceptance fixture", p=str(db_path))

        _write_shim(bin_dir, "codex", "codex", log_path)
        _write_shim(bin_dir, "agy", "gemini", log_path)
        _write_shim(bin_dir, "claude", "claude", log_path)
        env = {
            "RM_CONTROL_DB": str(db_path),
            "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
        }

        def make_scratch(_mod):
            work = base_dir / f"work-{os.getpid()}"
            git(base_dir, "clone", "-q", "--shared", str(root), str(work))
            git(work, "remote", "set-url", "origin", str(remote))
            git(work, "config", "user.name", "Acceptance")
            git(work, "config", "user.email", "acceptance@example.invalid")
            return work

        def run_tweak(maker="codex", subject="Tune"):
            old_cwd = os.getcwd()
            out_buf, err_buf = io.StringIO(), io.StringIO()
            os.chdir(root)
            try:
                with patch.dict(os.environ, env), \
                        patch.object(T, "scratch_checkout", side_effect=make_scratch), \
                        patch.object(T, "pipeline_at", return_value={}), \
                        patch.object(T.P, "pipeline_cfg", return_value={}), \
                        patch.object(T.P, "RM_ROOT", str(base_dir)), \
                        patch.object(T.P, "toplevel", return_value=str(root)), \
                        patch.object(T, "scoped_checks", return_value=None), \
                        patch.object(code_review_status, "flags", return_value=set()), \
                        patch.object(sys, "stdout", out_buf), \
                        patch.object(sys, "stderr", err_buf):
                    try:
                        rc = T.main([MOD, "-m", subject, "--maker", maker, *edited])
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
                "root": root,
            }

        yield run_tweak


def _receipt_on_remote(res):
    git(res["root"], "fetch", "-q", "origin", "main")
    changed = T.changes(res["root"], res["base"], res["head"])
    prefix = f"{CONCEPT}/version/tweaks/"
    recs = [p for p in changed if p.startswith(prefix) and p.endswith(".json")]
    assert len(recs) == 1, f"expected 1 receipt on remote, got {recs}"
    return recs[0], json.loads(T.blob(res["root"], res["head"], recs[0]))


def t_def_tweak_starts_no_read():
    with sandbox(edit_kind="def") as run_tweak:
        res = run_tweak(maker="codex", subject="Tune def scalar")
        assert res["rc"] == 0, f"def Tweak should land with no reader: rc={res['rc']} stderr={res['stderr']}"
        assert res["calls"] == [], f"def Tweak must call no reader: {res['calls']}"
        _, rec = _receipt_on_remote(res)
        assert rec["reads"] == [], f"expected reads=[] on def receipt: {rec}"
        assert not rec.get("unread"), f"def receipt must not mark unread C# files: {rec}"
        assert T.valid_receipt(rec, MOD, rec["id"]), f"def receipt with no reader must be valid: {rec}"


def t_code_tweak_starts_no_read():
    with sandbox(edit_kind="py") as run_tweak:
        res = run_tweak(maker="codex", subject="Fix python rate")
        assert res["rc"] == 0, f"code Tweak should land with no reader: rc={res['rc']} stderr={res['stderr']}"
        assert res["calls"] == [], f"code Tweak must call no reader: {res['calls']}"
        _, rec = _receipt_on_remote(res)
        assert rec["reads"] == [], f"expected reads=[] on code receipt: {rec}"
        assert T.valid_receipt(rec, MOD, rec["id"]), f"code receipt with no reader must be valid: {rec}"


def t_csharp_tweak_marks_unread_and_census_counts_until_read():
    with sandbox(edit_kind="cs") as run_tweak:
        res = run_tweak(maker="codex", subject="Fix C# rate")
        assert res["rc"] == 0, f"C# Tweak should land with no reader: rc={res['rc']} stderr={res['stderr']}"
        assert res["calls"] == [], f"C# Tweak must call no reader: {res['calls']}"
        rec_path, rec = _receipt_on_remote(res)
        assert rec["reads"] == [], f"expected reads=[] on C# receipt: {rec}"
        assert rec.get("unread") == [CS_CODE], f"C# receipt must mark {CS_CODE} unread: {rec}"
        assert T.valid_receipt(rec, MOD, rec["id"]), f"C# receipt must be valid: {rec}"

        # Checkout landed commit into root and add minimal pipeline_files row so gemini_scan_census runs on it.
        root = res["root"]
        git(root, "reset", "--hard", "-q", res["head"])
        put(root, "src/RimMandrake/Utils/pipeline_tests.d/pipeline_files/row0.json", {"glob": "pipe/*"})
        put(root, "pipe/a.py", "x = 1\n")
        git(root, "add", "src/RimMandrake/Utils/pipeline_tests.d/pipeline_files/row0.json", "pipe/a.py")

        env = dict(os.environ, CODE_REVIEW_STATUS_ROOT=str(root))
        p1 = subprocess.run([sys.executable, str(HERE / "gemini_scan_census.py"), "--root", str(root), "--list"],
                            capture_output=True, text=True, env=env, timeout=60)
        assert p1.returncode == 1, (p1.returncode, p1.stdout, p1.stderr)
        assert CS_CODE in p1.stdout.splitlines(), f"census must list unread Tweak C# file {CS_CODE}:\n{p1.stdout}"

        # Now record a review of CS_CODE at its current bytes (and pipe/a.py): census must drop to 0 left.
        cs_sha = hashlib.sha256((root / CS_CODE).read_bytes()).hexdigest()
        py_sha = hashlib.sha256((root / "pipe/a.py").read_bytes()).hexdigest()
        records = [
            {"path": CS_CODE, "sha256": cs_sha, "seat": "OUTSIDE_REVIEWER", "ts": "2026-12-08T18:00:00Z",
             "verdict": "clean", "sha": res["head"],
             "reviewer": {"seat": "OUTSIDE_REVIEWER", "agent": "outside-reviewer", "kind": "agent"}},
            {"path": "pipe/a.py", "sha256": py_sha, "seat": "OUTSIDE_REVIEWER", "ts": "2026-12-08T18:00:00Z",
             "verdict": "clean", "sha": res["head"],
             "reviewer": {"seat": "OUTSIDE_REVIEWER", "agent": "outside-reviewer", "kind": "agent"}},
        ]
        put(root, "infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl",
            "".join(json.dumps(r) + "\n" for r in records))
        p2 = subprocess.run([sys.executable, str(HERE / "gemini_scan_census.py"), "--root", str(root), "--list"],
                            capture_output=True, text=True, env=env, timeout=60)
        assert p2.returncode == 0, (p2.returncode, p2.stdout, p2.stderr)
        assert CS_CODE not in p2.stdout.splitlines(), f"read C# file must leave census:\n{p2.stdout}"


def main():
    failed = 0
    for fn in (
        t_def_tweak_starts_no_read,
        t_code_tweak_starts_no_read,
        t_csharp_tweak_marks_unread_and_census_counts_until_read,
    ):
        try:
            fn()
            print(f"PASS {fn.__name__}", flush=True)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {fn.__name__}: {type(exc).__name__}: {exc}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
