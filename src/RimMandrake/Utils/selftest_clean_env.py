#!/usr/bin/env python3
"""selftest_clean_env.py — every selftest starts with a clean environment in all three runners.

Acceptance and unit tests for RIMMANDRAKE_ISOLATE_EVERY_SELFTEST_FROM_ALL_LIVE_STORES.
Boundary page: design/specs/2026-12-25-selftest-clean-env/boundary.md.

Plants a probe selftest that prints RM_ACCOUNT_ROUTE and RM_HOST_SWITCH_FILE (plus full observed env JSON),
runs it through run_selftests.py, the publish door (publish._run_tree_checks), and tip_check.py (tip_check.check)
with sentinel values set in the parent environment, and fails if any sentinel reaches the probe.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest import mock

HERE = Path(__file__).resolve().parent
RIMFLOW = HERE.parent / "rimflow"
for _p in (str(HERE), str(RIMFLOW)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import publish as P  # noqa: E402
import time_budget as TB  # noqa: E402
import tip_check as TC  # noqa: E402

FAILS = []

SENTINEL_ACCOUNT_ROUTE = "SENTINEL_ACCOUNT_ROUTE_LEAK_9f8e7d"
SENTINEL_HOST_SWITCH = "SENTINEL_HOST_SWITCH_LEAK_6c5b4a"
SENTINEL_CUSTOM_RM = "SENTINEL_CUSTOM_RM_LEAK_3a2b1c"
SENTINEL_NON_RM = {
    "GABP_SERVER_PORT": "59999",
    "GABP_TOKEN": "SENTINEL_GABP_TOKEN",
    "RIMFLOW_SEAT": "SENTINEL_SEAT",
    "RIMFLOW_LEDGER": "/sentinel/live/events.jsonl",
    "AUGUR_SNAPSHOT": "/sentinel/live/snapshot.json",
    "AUGUR_LIVE_DIR": "/sentinel/live/augur",
}
KEEP_SENTINELS = {
    "RM_STEAMAPPS": "/sentinel/keep/steamapps",
    "RM_NATIVE_DOTNET": "/sentinel/keep/dotnet",
    "SELFTEST_PLAIN_KEEP": "plain-non-rm-value",
}

PROBE_BODY = """#!/usr/bin/env python3
import json
import os
import sys
from pathlib import Path

out_file = os.environ.get("SELFTEST_PROBE_OUT")
payload = {
    "RM_ACCOUNT_ROUTE": os.environ.get("RM_ACCOUNT_ROUTE"),
    "RM_HOST_SWITCH_FILE": os.environ.get("RM_HOST_SWITCH_FILE"),
    "RM_CUSTOM_SENTINEL": os.environ.get("RM_CUSTOM_SENTINEL"),
    "TMPDIR": os.environ.get("TMPDIR"),
    "env": dict(os.environ),
}
print("PROBE RM_ACCOUNT_ROUTE=%r RM_HOST_SWITCH_FILE=%r" % (
    payload["RM_ACCOUNT_ROUTE"], payload["RM_HOST_SWITCH_FILE"]
))
if out_file:
    Path(out_file).write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
"""


def check(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def _git(cwd, *args):
    r = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=TB.CALL_S,
        env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"),
    )
    if r.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), r.stderr.strip()))
    return r.stdout.strip()


def _parent_sentinels(out_file):
    env = {
        "SELFTEST_PROBE_OUT": str(out_file),
        "RM_UNDER_SELFTEST": "",  # empty, so a child that reads "1" got it from its runner
        "RM_ACCOUNT_ROUTE": SENTINEL_ACCOUNT_ROUTE,
        "RM_HOST_SWITCH_FILE": SENTINEL_HOST_SWITCH,
        "RM_CUSTOM_SENTINEL": SENTINEL_CUSTOM_RM,
        "RM_OPS_WATCH_DIR": "/sentinel/live/ops_watch",
        "RM_DISPATCHER_STATE": "/sentinel/live/dispatcher",
        "RM_CONDUCTOR_LOG": "/sentinel/live/conductor.md",
        "RIMFLOW_DRIVER_LOCK": "/sentinel/live/DRIVER_LOCK.json",
        "AUGUR_CLAUDE_STATUS_DIR": "/sentinel/live/augur_status",
        "AUGUR_HOME": "/sentinel/live/augur_home",
    }
    env.update(SENTINEL_NON_RM)
    env.update(KEEP_SENTINELS)
    return env


def _assert_no_sentinel_in_probe(payload, label):
    leaked = []
    if payload.get("RM_ACCOUNT_ROUTE") == SENTINEL_ACCOUNT_ROUTE:
        leaked.append("RM_ACCOUNT_ROUTE")
    if payload.get("RM_HOST_SWITCH_FILE") == SENTINEL_HOST_SWITCH:
        leaked.append("RM_HOST_SWITCH_FILE")
    if payload.get("RM_CUSTOM_SENTINEL") == SENTINEL_CUSTOM_RM:
        leaked.append("RM_CUSTOM_SENTINEL")
    return leaked


def _run_via_run_selftests(tmp):
    repo = tmp / "rs_repo"
    (repo / "src").mkdir(parents=True)
    probe = repo / "src" / "selftest_env_probe.py"
    probe.write_text(PROBE_BODY, encoding="utf-8")
    out_file = tmp / "rs_probe.json"
    env = dict(os.environ)
    env.update(_parent_sentinels(out_file))
    env.update({
        "RM_SELFTEST_REPO_ROOT": str(repo),
        "RM_SELFTEST_STATE_DIR": str(tmp / "rs_state"),
        "RM_SELFTEST_LOCK": str(tmp / "rs.lock"),
        "RM_SELFTEST_CACHE_DIR": str(tmp / "rs_cache"),
        "RM_SELFTEST_SKIP_DISK_GUARD": "1",
        "RM_SELFTEST_NO_HARNESS": "1",
        "RM_SELFTEST_KNOWN_RESULTS": "0",
    })
    env.pop("RM_SELFTEST_NESTED", None)
    r = subprocess.run(
        [sys.executable, str(HERE / "run_selftests.py"), "--only", "src/selftest_env_probe.py"],
        cwd=str(repo),
        env=env,
        capture_output=True,
        text=True,
        timeout=TB.CALL_S,
    )
    if r.returncode != 0 or not out_file.is_file():
        raise RuntimeError("run_selftests failed (rc=%s): %s" % (r.returncode, (r.stdout + r.stderr)[-400:]))
    return json.loads(out_file.read_text(encoding="utf-8"))


def _run_via_publish_door(tmp):
    tree = tmp / "pub_tree"
    tree.mkdir(parents=True)
    probe = tree / "selftest_env_probe.py"
    probe.write_text(PROBE_BODY, encoding="utf-8")
    out_file = tmp / "pub_probe.json"
    ctrl_db = tmp / "pub_ctrl.db"
    import control as C
    C.init(str(ctrl_db), seed_owner_holds=True)
    patch_env = _parent_sentinels(out_file)
    patch_env["RM_CONTROL_DB"] = str(ctrl_db)
    patch_env["RM_DOOR_CACHE_MODE"] = "off"
    patch_env["RM_DOOR_CHECK_NO_CGROUP"] = "1"
    buf = io.StringIO()
    with mock.patch.dict(os.environ, patch_env), \
            mock.patch.object(os, "getloadavg", return_value=(1.0, 1.0, 1.0)), \
            mock.patch.object(P, "RM_ROOT", str(tmp / "pub_rm_root")), \
            contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        os.makedirs(str(tmp / "pub_rm_root"), exist_ok=True)
        P._run_tree_checks(
            str(tree),
            {"timeout_s": TB.CALL_S, "checks": [{"test": "selftest_env_probe.py"}]},
            what="pipeline check",
            max_workers=1,
        )
    if not out_file.is_file():
        raise RuntimeError("publish door probe wrote no output: %s" % buf.getvalue()[-400:])
    return json.loads(out_file.read_text(encoding="utf-8"))


@contextlib.contextmanager
def _clone_rev(top, rev, base_dir):
    d = tempfile.mkdtemp(dir=str(base_dir), prefix="tip_tree_")
    try:
        _git(base_dir, "clone", "-q", "--shared", str(top), d)
        _git(d, "checkout", "-q", "--detach", rev)
        yield d
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _run_via_tip_check(tmp):
    origin = tmp / "tip_origin.git"
    clone = tmp / "tip_clone"
    tip_root = tmp / "tip_root"
    tip_root.mkdir(parents=True)
    _git(tmp, "init", "-q", "--bare", "-b", "main", str(origin))
    _git(tmp, "clone", "-q", str(origin), str(clone))
    _git(clone, "config", "user.email", "probe@test")
    _git(clone, "config", "user.name", "probe")
    _git(clone, "checkout", "-q", "-b", "main")
    (clone / "selftest_env_probe.py").write_text(PROBE_BODY, encoding="utf-8")
    (clone / "a.txt").write_text("v1\n", encoding="utf-8")
    cfg_path = clone / P.TREE_CHECKS
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(
        json.dumps({"checks": [{"test": "selftest_env_probe.py", "inputs": ["a.txt"]}]}),
        encoding="utf-8",
    )
    _git(clone, "add", "-A")
    _git(clone, "commit", "-qm", "initial")
    _git(clone, "push", "-q", "origin", "main")
    (clone / "a.txt").write_text("v2\n", encoding="utf-8")
    _git(clone, "commit", "-qam", "change")
    _git(clone, "push", "-q", "origin", "main")

    out_file = tmp / "tip_probe.json"
    ctrl_db = tmp / "tip_ctrl.db"
    import control as C
    C.init(str(ctrl_db), seed_owner_holds=True)
    patch_env = _parent_sentinels(out_file)
    patch_env["RM_CONTROL_DB"] = str(ctrl_db)
    patch_env["RM_DOOR_CACHE_MODE"] = "off"
    patch_env["RM_DOOR_CHECK_NO_CGROUP"] = "1"
    buf = io.StringIO()
    with mock.patch.dict(os.environ, patch_env), \
            mock.patch.object(os, "getloadavg", return_value=(1.0, 1.0, 1.0)), \
            mock.patch.object(P, "RM_ROOT", str(tip_root)), \
            mock.patch.object(P, "refresh_reds", return_value={}), \
            mock.patch.object(P, "full_head_tree", side_effect=lambda top, rev, **k: _clone_rev(top, rev, tmp)), \
            contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        TC.check(
            str(clone),
            root=str(tip_root),
            fetch=False,
            alarm_fn=lambda *a, **k: None,
            ticket_fn=lambda *a, **k: True,
            eject_hooks={"setting": lambda r: (False, "selftest")},
        )
    if not out_file.is_file():
        raise RuntimeError("tip_check probe wrote no output: %s" % buf.getvalue()[-400:])
    return json.loads(out_file.read_text(encoding="utf-8"))


_CACHED_PROBES = None


def _probes():
    global _CACHED_PROBES
    if _CACHED_PROBES is None:
        tmp = Path(tempfile.mkdtemp(prefix="selftest_clean_env_"))
        try:
            _CACHED_PROBES = {
                "run_selftests": _run_via_run_selftests(tmp),
                "publish_door": _run_via_publish_door(tmp),
                "tip_check": _run_via_tip_check(tmp),
            }
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return _CACHED_PROBES


def t_inherited_rm_variables_are_dropped_by_all_three_runners():
    probes = _probes()
    for runner, payload in probes.items():
        leaked = _assert_no_sentinel_in_probe(payload, runner)
        check(
            not leaked,
            "%s drops RM_ACCOUNT_ROUTE, RM_HOST_SWITCH_FILE, and RM_CUSTOM_SENTINEL (leaked: %s)"
            % (runner, leaked or "none"),
        )


def t_store_and_lock_variables_point_at_per_test_scratch():
    try:
        import selftest_env as SE
    except ImportError as exc:
        check(False, "selftest_env module missing: %s" % exc)
        return
    probes = _probes()
    for runner, payload in probes.items():
        env = payload["env"]
        tdir = payload.get("TMPDIR") or ""
        check(bool(tdir), "%s provides a per-test TMPDIR (%r)" % (runner, tdir))
        check(env.get("RM_UNDER_SELFTEST") == "1", "%s sets RM_UNDER_SELFTEST=1" % runner)
        bad = []
        for var in SE.STORE_VARS:
            val = env.get(var) or ""
            if not val or not tdir or not os.path.normpath(val).startswith(os.path.normpath(tdir) + os.sep):
                bad.append("%s=%r" % (var, val))
        check(
            not bad,
            "%s points every STORE_VARS entry inside per-test TMPDIR (bad: %s)"
            % (runner, ", ".join(bad[:5]) or "none"),
        )


def t_named_keep_list_variables_survive_unchanged():
    try:
        import selftest_env as SE
    except ImportError as exc:
        check(False, "selftest_env module missing: %s" % exc)
        return
    probes = _probes()
    for runner, payload in probes.items():
        env = payload["env"]
        missing = [
            "%s=%r (want %r)" % (k, env.get(k), v)
            for k, v in KEEP_SENTINELS.items()
            if env.get(k) != v
        ]
        check(
            not missing,
            "%s preserves named keep-list and ordinary non-RM_ variables (%s)"
            % (runner, "; ".join(missing) or "all kept"),
        )
    check(
        "RM_STEAMAPPS" in SE.KEEP_RM_VARS and "RM_NATIVE_DOTNET" in SE.KEEP_RM_VARS,
        "KEEP_RM_VARS names read-only install/toolchain locators",
    )


def t_non_rm_live_leaks_are_dropped():
    probes = _probes()
    for runner, payload in probes.items():
        env = payload["env"]
        leaked = [k for k, v in SENTINEL_NON_RM.items() if env.get(k) == v]
        check(
            not leaked,
            "%s drops inherited non-RM_ live state/lock variables (leaked: %s)"
            % (runner, leaked or "none"),
        )


def t_caches_ignore_per_test_store_paths():
    try:
        import selftest_env as SE
    except ImportError as exc:
        check(False, "selftest_env module missing: %s" % exc)
        return
    import door_result_cache as DRC
    import known_results as KR

    missing_drc = sorted(set(SE.STORE_VARS) - set(DRC.ENV_PER_RUN))
    missing_kr = sorted(set(SE.STORE_VARS) - set(KR.ENV_PER_RUN))
    check(
        not missing_drc,
        "door_result_cache.ENV_PER_RUN includes every STORE_VARS key (missing: %s)" % (missing_drc or "none"),
    )
    check(
        not missing_kr,
        "known_results.ENV_PER_RUN includes every STORE_VARS key (missing: %s)" % (missing_kr or "none"),
    )
    with mock.patch.dict(os.environ, {"RM_ACCOUNT_ROUTE": SENTINEL_ACCOUNT_ROUTE}):
        got = KR._env_value("RM_ACCOUNT_ROUTE")
    check(got is None, "known_results._env_value ignores dropped RM_ variables (got %r)" % (got,))


def t_probe_check_catches_leaked_sentinel():
    tmp = Path(tempfile.mkdtemp(prefix="selftest_clean_env_neg_"))
    try:
        probe = tmp / "selftest_env_probe.py"
        probe.write_text(PROBE_BODY, encoding="utf-8")
        out_file = tmp / "leaky_probe.json"
        env = dict(os.environ)
        env.update(_parent_sentinels(out_file))
        r = subprocess.run(
            [sys.executable, str(probe)],
            cwd=str(tmp),
            env=env,
            capture_output=True,
            text=True,
            timeout=TB.CALL_S,
        )
        check(r.returncode == 0 and out_file.is_file(), "negative-control uncleaned probe ran")
        payload = json.loads(out_file.read_text(encoding="utf-8"))
        leaked = _assert_no_sentinel_in_probe(payload, "uncleaned")
        check(
            "RM_ACCOUNT_ROUTE" in leaked and "RM_HOST_SWITCH_FILE" in leaked,
            "negative control catches both leaked sentinels when env is uncleaned (caught: %s)" % leaked,
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    for fn in (
        t_inherited_rm_variables_are_dropped_by_all_three_runners,
        t_store_and_lock_variables_point_at_per_test_scratch,
        t_named_keep_list_variables_survive_unchanged,
        t_non_rm_live_leaks_are_dropped,
        t_caches_ignore_per_test_store_paths,
        t_probe_check_catches_leaked_sentinel,
    ):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001
            check(False, "%s crashed: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("selftest_clean_env: %s (%d failure(s))" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
