#!/usr/bin/env python3
"""selftest_door_result_cache.py - complete-input-key reuse for isolated whole-tree publish checks.

Item RIMMANDRAKE_KEY_TEST_RESULTS_BY_COMPLETE_INPUTS_NOT_BYTES_ALONE (plan 03-merged.md B2; 02-gpt.md B2).
Page: design/specs/2026-12-09-complete-input-key-reuse/boundary.md.

Acceptance test (fixture, shadow mode first):
  1. shadow_mode_verifies_and_evicts_disagreement
  2. missing_probed_file_appearing_invalidates
  3. listed_directory_gaining_member_invalidates
  4. env_or_interpreter_change_invalidates
  5. lost_executable_bit_invalidates
  6. concurrent_publishes_share_one_run
  7. dead_lease_worker_reads_miss_not_green
  8. artifact_producing_check_not_reused_without_artifact
  9. publish_retries_isolated_whole_tree_checks
 10. lookup_fingerprints_each_input_once

Offline: temporary trees and real Python subprocesses only. Exit 0 = all pass, 1 = a case failed.
"""
import contextlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import publish as P  # noqa: E402
import door_result_cache as C  # noqa: E402

# Keep publish's machine-wide locks and cache in a temp root, never touching the live machine.
os.makedirs(os.path.expanduser("~/.cache/publish-selftest"), exist_ok=True)
P.RM_ROOT = os.environ["PUBLISH_RM_ROOT"] = tempfile.mkdtemp(
    prefix="cachetest-", dir=os.path.expanduser("~/.cache/publish-selftest"))
__import__("atexit").register(shutil.rmtree, P.RM_ROOT, True)

FAILS = []
FIXTURE_TIMEOUT_S = 30  # budget: fixture


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def _write(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    if mode is not None:
        os.chmod(path, mode)


def _make_runner(tree, test_rel, args=(), interpreter=None):
    """Run a check script as a real Python subprocess inside `tree`, returning (rc, output, elapsed_s)."""
    exe = interpreter or sys.executable

    def runner(_trace_dir, run_env):
        t0 = time.monotonic()
        cmd = [exe, os.path.join(tree, test_rel)] + [str(a) for a in args]
        r = subprocess.run(cmd, cwd=tree, env=run_env, capture_output=True, text=True, timeout=FIXTURE_TIMEOUT_S)
        return r.returncode, (r.stdout or "") + (r.stderr or ""), time.monotonic() - t0

    return runner


def _clean_env(extra=None):
    env = dict(os.environ)
    for k in (C.TRACE_ENV, "RM_DOOR_READS", "RM_DOOR_READS_ROOT", "RM_TEST_LIVE_SETTINGS_REPORT"):
        env.pop(k, None)
    if extra:
        env.update(extra)
    return env


def t_shadow_mode_verifies_and_evicts_disagreement():
    """Shadow mode (default) runs would-be hits, compares verdict + deps, and evicts on disagreement."""
    with tempfile.TemporaryDirectory(prefix="drc_shadow_") as tmp:
        tree = os.path.join(tmp, "tree")
        store = os.path.join(tmp, "store")
        _write(os.path.join(tree, "data.txt"), "hello\n")
        _write(os.path.join(tree, "chk.py"), """import os
with open("data.txt") as f:
    assert f.read().strip() == "hello"
print("ok")
""")
        cache = C.DoorResultCache(store, mode="shadow")
        env = _clean_env()
        # Run 1: miss -> records complete manifest
        out1 = cache.run_with_cache("chk.py", (), tree, env, _make_runner(tree, "chk.py"))
        check(out1.rc == 0 and out1.status == "recorded",
              f"shadow run 1 records green ({out1.status}, {out1.reason})")

        # Run 2: would-be hit -> STILL runs in shadow mode and agrees
        calls = [0]
        base_runner = _make_runner(tree, "chk.py")

        def counting_runner(td, re_env):
            calls[0] += 1
            return base_runner(td, re_env)

        out2 = cache.run_with_cache("chk.py", (), tree, env, counting_runner)
        check(out2.rc == 0 and out2.status == "shadow_agree" and calls[0] == 1,
              f"shadow run 2 runs check anyway and agrees (status={out2.status}, calls={calls[0]})")

        # Now plant a disagreement: store a record for a script, then have the runner return red
        # (simulating an unmeasured nondeterministic failure) -> shadow_disagree and record evicted!
        def red_runner(td, re_env):
            calls[0] += 1
            return 1, "FAIL nondeterministic red\n", 0.01

        out3 = cache.run_with_cache("chk.py", (), tree, env, red_runner)
        check(out3.rc == 1 and out3.status == "shadow_disagree",
              f"shadow mode catches verdict disagreement ({out3.status}, {out3.reason})")

        # After eviction, lookup must read miss
        st, rec, _why = cache.lookup("chk.py", (), tree, env)
        check(st == "miss" and rec is None, f"shadow disagreement evicted stored record ({st})")

        # Verify shadow.jsonl logged shadow_agree and shadow_disagree
        events = cache.read_events()
        kinds = [e.get("kind") for e in events]
        check("shadow_agree" in kinds and "shadow_disagree" in kinds,
              f"shadow log records agree and disagree ({kinds})")

        # Corrupt cache record file must be treated as a miss, never crashing or returning green
        rec_dir = os.path.join(store, "records")
        os.makedirs(rec_dir, exist_ok=True)
        for name in os.listdir(rec_dir):
            with open(os.path.join(rec_dir, name), "w", encoding="utf-8") as fh:
                fh.write("{corrupt-json")
        st_corrupt, rec_corrupt, _why_c = cache.lookup("chk.py", (), tree, env)
        check(st_corrupt == "miss" and rec_corrupt is None,
              f"corrupt cache record reads as miss ({st_corrupt})")

        # A syntactically valid record may still have a damaged manifest.
        clean = cache.run_with_cache("chk.py", (), tree, env, _make_runner(tree, "chk.py"))
        assert clean.status == "recorded", clean
        bucket = cache._bucket_path("chk.py", (), C.platform_fingerprint())
        record, = cache._load_bucket(bucket)
        record["manifest"]["files"] = None
        C._atomic_write_json(bucket, [record])
        assert cache.lookup("chk.py", (), tree, env)[0] == "miss"

        # Shadow dependency disagreement: record a clean run, then shadow re-run observes an extra file read
        _write(os.path.join(tree, "extra_dep.txt"), "extra\n")
        _write(os.path.join(tree, "chk_extra.py"), """with open("data.txt") as f:
    assert f.read().strip() == "hello"
with open("extra_dep.txt") as f:
    assert f.read().strip() == "extra"
print("ok extra")
""")
        r_clean = cache.run_with_cache("chk.py", (), tree, env, _make_runner(tree, "chk.py"))
        check(r_clean.status == "recorded", f"shadow dep-diff setup recorded ({r_clean.status})")
        dep_out = cache.run_with_cache("chk.py", (), tree, env, _make_runner(tree, "chk_extra.py"))
        check(dep_out.rc == 0 and dep_out.status == "shadow_disagree" and "dep_mismatch" in dep_out.reason,
              f"shadow mode catches newly observed dependency disagreement ({dep_out.status}, {dep_out.reason})")


def t_missing_probed_file_appearing_invalidates():
    """A stored green is NOT reused when a previously missing file the test probed now exists."""
    with tempfile.TemporaryDirectory(prefix="drc_missing_") as tmp:
        tree = os.path.join(tmp, "tree")
        store = os.path.join(tmp, "store")
        _write(os.path.join(tree, "check_override.py"), """import pathlib, sys
p = pathlib.Path("emergency_override")
if p.exists():
    print("FAIL override present")
    sys.exit(1)
print("ok normal")
""")
        env = _clean_env()

        # First in shadow mode: run 1 records; creating emergency_override must read MISS (not shadow hit)
        shadow = C.DoorResultCache(store + "_shadow", mode="shadow")
        r1 = shadow.run_with_cache("check_override.py", (), tree, env, _make_runner(tree, "check_override.py"))
        check(r1.rc == 0 and r1.status == "recorded", f"missing-file shadow run 1 recorded ({r1.status})")
        _write(os.path.join(tree, "emergency_override"), "boom\n")
        st_s, _rec, why_s = shadow.lookup("check_override.py", (), tree, env)
        check(st_s == "miss" and "emergency_override" in why_s,
              f"shadow lookup misses when probed missing file appears ({st_s}: {why_s})")
        os.unlink(os.path.join(tree, "emergency_override"))

        # Now in enforce mode: run 1 records, run 2 reuses, creating file invalidates and runs (fails red!)
        enforce = C.DoorResultCache(store + "_enforce", mode="enforce")
        calls = [0]
        base = _make_runner(tree, "check_override.py")

        def run_cnt(td, re_env):
            calls[0] += 1
            return base(td, re_env)

        e1 = enforce.run_with_cache("check_override.py", (), tree, env, run_cnt)
        e2 = enforce.run_with_cache("check_override.py", (), tree, env, run_cnt)
        check(e1.rc == 0 and e2.rc == 0 and e2.status == "hit" and calls[0] == 1,
              f"enforce reuses before missing file exists (status={e2.status}, calls={calls[0]})")

        _write(os.path.join(tree, "emergency_override"), "boom\n")
        e3 = enforce.run_with_cache("check_override.py", (), tree, env, run_cnt)
        check(e3.rc == 1 and e3.status != "hit" and calls[0] == 2,
              f"enforce does NOT reuse when probed missing file appears (rc={e3.rc}, status={e3.status}, calls={calls[0]})")

        # Also test failed open() of a missing file
        os.unlink(os.path.join(tree, "emergency_override"))
        _write(os.path.join(tree, "check_open_miss.py"), """import sys
try:
    with open("optional.cfg") as f:
        print("FAIL optional appeared: " + f.read())
        sys.exit(1)
except FileNotFoundError:
    print("ok absent")
""")
        base2 = _make_runner(tree, "check_open_miss.py")
        c2 = [0]

        def run_cnt2(td, re_env):
            c2[0] += 1
            return base2(td, re_env)

        o1 = enforce.run_with_cache("check_open_miss.py", (), tree, env, run_cnt2)
        o2 = enforce.run_with_cache("check_open_miss.py", (), tree, env, run_cnt2)
        check(o1.rc == 0 and o2.status == "hit" and c2[0] == 1,
              f"failed-open check caches while file absent (status={o2.status}, calls={c2[0]})")
        _write(os.path.join(tree, "optional.cfg"), "bad\n")
        o3 = enforce.run_with_cache("check_open_miss.py", (), tree, env, run_cnt2)
        check(o3.rc == 1 and o3.status != "hit" and c2[0] == 2,
              f"failed-open check misses when missing file appears (rc={o3.rc}, calls={c2[0]})")


def t_listed_directory_gaining_member_invalidates():
    """A stored green is NOT reused when a listed directory gains a member."""
    with tempfile.TemporaryDirectory(prefix="drc_dir_") as tmp:
        tree = os.path.join(tmp, "tree")
        store = os.path.join(tmp, "store")
        _write(os.path.join(tree, "items", "good.txt"), "ok\n")
        _write(os.path.join(tree, "check_dir.py"), """import os, sys
names = sorted(os.listdir("items"))
if "bad.txt" in names:
    print("FAIL bad.txt appeared")
    sys.exit(1)
print("ok", len(names))
""")
        env = _clean_env()
        cache = C.DoorResultCache(store, mode="enforce")
        calls = [0]
        base = _make_runner(tree, "check_dir.py")

        def run_cnt(td, re_env):
            calls[0] += 1
            return base(td, re_env)

        r1 = cache.run_with_cache("check_dir.py", (), tree, env, run_cnt)
        r2 = cache.run_with_cache("check_dir.py", (), tree, env, run_cnt)
        check(r1.rc == 0 and r2.status == "hit" and calls[0] == 1,
              f"dir-listing check reuses when dir unchanged (status={r2.status}, calls={calls[0]})")

        _write(os.path.join(tree, "items", "bad.txt"), "nope\n")
        st, _rec, why = cache.lookup("check_dir.py", (), tree, env)
        check(st == "miss" and "items" in why, f"lookup misses when listed dir gains member ({st}: {why})")
        r3 = cache.run_with_cache("check_dir.py", (), tree, env, run_cnt)
        check(r3.rc == 1 and r3.status != "hit" and calls[0] == 2,
              f"dir-listing check re-runs and fails when member added (rc={r3.rc}, calls={calls[0]})")

        # Also test glob / Path.iterdir
        os.unlink(os.path.join(tree, "items", "bad.txt"))
        _write(os.path.join(tree, "check_iterdir.py"), """import pathlib, sys
names = sorted(p.name for p in pathlib.Path("items").iterdir())
if len(names) > 1:
    print("FAIL extra file")
    sys.exit(1)
print("ok")
""")
        base2 = _make_runner(tree, "check_iterdir.py")
        c2 = [0]

        def run_cnt2(td, re_env):
            c2[0] += 1
            return base2(td, re_env)

        i1 = cache.run_with_cache("check_iterdir.py", (), tree, env, run_cnt2)
        i2 = cache.run_with_cache("check_iterdir.py", (), tree, env, run_cnt2)
        check(i1.rc == 0 and i2.status == "hit" and c2[0] == 1,
              f"iterdir check reuses when dir unchanged (status={i2.status}, calls={c2[0]})")
        _write(os.path.join(tree, "items", "extra.txt"), "x\n")
        i3 = cache.run_with_cache("check_iterdir.py", (), tree, env, run_cnt2)
        check(i3.rc == 1 and i3.status != "hit" and c2[0] == 2,
              f"iterdir check misses when member added (rc={i3.rc}, calls={c2[0]})")


def t_env_or_interpreter_change_invalidates():
    """A stored green is NOT reused when an environment variable or interpreter differs."""
    with tempfile.TemporaryDirectory(prefix="drc_env_interp_") as tmp:
        tree = os.path.join(tmp, "tree")
        store = os.path.join(tmp, "store")
        _write(os.path.join(tree, "check_env.py"), """import os, sys
if os.environ.get("DRC_STRICT_FLAG") == "1":
    print("FAIL strict mode rejected")
    sys.exit(1)
print("ok")
""")
        cache = C.DoorResultCache(store, mode="enforce")
        env_a = _clean_env({"DRC_STRICT_FLAG": "0"})
        env_b = _clean_env({"DRC_STRICT_FLAG": "1"})
        calls = [0]
        base = _make_runner(tree, "check_env.py")

        def run_cnt(td, re_env):
            calls[0] += 1
            return base(td, re_env)

        r1 = cache.run_with_cache("check_env.py", (), tree, env_a, run_cnt)
        r2 = cache.run_with_cache("check_env.py", (), tree, env_a, run_cnt)
        check(r1.rc == 0 and r2.status == "hit" and calls[0] == 1,
              f"env check reuses when env matches (status={r2.status}, calls={calls[0]})")

        st_env, _rec, why_env = cache.lookup("check_env.py", (), tree, env_b)
        check(st_env == "miss" and "DRC_STRICT_FLAG" in why_env,
              f"lookup misses when read env var differs ({st_env}: {why_env})")
        r3 = cache.run_with_cache("check_env.py", (), tree, env_b, run_cnt)
        check(r3.rc == 1 and r3.status != "hit" and calls[0] == 2,
              f"env check re-runs and fails when env var differs (rc={r3.rc}, calls={calls[0]})")

        # Interpreter differs: pass a different interpreter descriptor (or symlinked/alternate executable)
        alt_interp = C.interpreter_fingerprint(
            executable="/usr/local/bin/python-other", version="3.99.0-alt")
        st_i, _rec, why_i = cache.lookup("check_env.py", (), tree, env_a, interpreter=alt_interp)
        check(st_i == "miss" and "interpreter" in why_i,
              f"lookup misses when interpreter differs ({st_i}: {why_i})")

        r4 = cache.run_with_cache("check_env.py", (), tree, env_a, run_cnt, interpreter=alt_interp)
        check(r4.status != "hit" and calls[0] == 3,
              f"check re-runs when interpreter differs (status={r4.status}, calls={calls[0]})")


def t_lost_executable_bit_invalidates():
    """A stored green is NOT reused when a script loses its executable bit."""
    with tempfile.TemporaryDirectory(prefix="drc_exec_") as tmp:
        tree = os.path.join(tmp, "tree")
        store = os.path.join(tmp, "store")
        script_a = os.path.join(tree, "tool_a.sh")
        _write(script_a, "#!/bin/sh\necho ok\n", mode=0o755)
        _write(os.path.join(tree, "check_access.py"), """import os, sys
if not os.access("tool_a.sh", os.X_OK):
    print("FAIL tool_a.sh lost +x")
    sys.exit(1)
print("ok exec")
""")
        cache = C.DoorResultCache(store, mode="enforce")
        env = _clean_env()
        calls = [0]
        base = _make_runner(tree, "check_access.py")

        def run_cnt(td, re_env):
            calls[0] += 1
            return base(td, re_env)

        r1 = cache.run_with_cache("check_access.py", (), tree, env, run_cnt)
        r2 = cache.run_with_cache("check_access.py", (), tree, env, run_cnt)
        check(r1.rc == 0 and r2.status == "hit" and calls[0] == 1,
              f"exec-bit access check reuses while +x set (status={r2.status}, calls={calls[0]})")

        os.chmod(script_a, 0o644)
        st, _rec, why = cache.lookup("check_access.py", (), tree, env)
        check(st == "miss" and "tool_a.sh" in why, f"lookup misses when script loses +x ({st}: {why})")
        r3 = cache.run_with_cache("check_access.py", (), tree, env, run_cnt)
        check(r3.rc == 1 and r3.status != "hit" and calls[0] == 2,
              f"exec-bit access check re-runs and fails after chmod -x (rc={r3.rc}, calls={calls[0]})")

        # Also test direct execution of an executable Python script whose +x bit is removed!
        py_helper = os.path.join(tree, "helper_exec.py")
        _write(py_helper, f"#!{sys.executable}\nprint('helper ok')\n", mode=0o755)
        _write(os.path.join(tree, "check_launch.py"), """import os, subprocess, sys
r = subprocess.run([os.path.abspath("helper_exec.py")], capture_output=True, text=True, timeout=15)
assert r.returncode == 0 and "helper ok" in r.stdout
print("ok launch")
""")
        calls2 = [0]
        base2 = _make_runner(tree, "check_launch.py")

        def run_cnt2(td, re_env):
            calls2[0] += 1
            return base2(td, re_env)

        l1 = cache.run_with_cache("check_launch.py", (), tree, env, run_cnt2)
        l2 = cache.run_with_cache("check_launch.py", (), tree, env, run_cnt2)
        check(l1.rc == 0 and l2.status == "hit" and calls2[0] == 1,
              f"direct-exec python script check reuses while +x set (status={l2.status}, calls={calls2[0]})")

        os.chmod(py_helper, 0o644)
        l3 = cache.run_with_cache("check_launch.py", (), tree, env, run_cnt2)
        check(l3.rc != 0 and l3.status != "hit" and calls2[0] == 2,
              f"direct-exec python script misses and fails after chmod -x (rc={l3.rc}, calls={calls2[0]})")


def t_concurrent_publishes_share_one_run():
    """Two concurrent publishes asking the same key share ONE execution via the per-key lease."""
    with tempfile.TemporaryDirectory(prefix="drc_conc_") as tmp:
        tree = os.path.join(tmp, "tree")
        store = os.path.join(tmp, "store")
        started_flag = os.path.join(tmp, "started")
        release_flag = os.path.join(tmp, "release")
        run_log = os.path.join(tmp, "runs.log")
        _write(os.path.join(tree, "data.txt"), "same\n")
        _write(os.path.join(tree, "slow_chk.py"), """with open("data.txt") as f:
    assert f.read().strip() == "same"
print("ok shared")
""")
        worker_script = os.path.join(tmp, "worker.py")
        _write(worker_script, f"""import json, os, subprocess, sys, time
sys.path.insert(0, {HERE!r})
import door_result_cache as C

tree, store, started_flag, release_flag, run_log, who = sys.argv[1:7]
cache = C.DoorResultCache(store, mode="enforce")
env = dict(os.environ)
for k in (C.TRACE_ENV, "RM_DOOR_READS", "RM_DOOR_READS_ROOT", "RM_TEST_LIVE_SETTINGS_REPORT"):
    env.pop(k, None)

def runner(_td, re_env):
    with open(run_log, "a") as f:
        f.write(who + "\\n")
    with open(started_flag, "w") as f:
        f.write(who)
    deadline = time.monotonic() + 15
    while not os.path.exists(release_flag) and time.monotonic() < deadline:
        time.sleep(0.02)
    r = subprocess.run([sys.executable, os.path.join(tree, "slow_chk.py")],
                       cwd=tree, env=re_env, capture_output=True, text=True, timeout=15)
    return r.returncode, r.stdout + r.stderr, 0.1

out = cache.run_with_cache("slow_chk.py", (), tree, env, runner)
print(json.dumps({{"who": who, "rc": out.rc, "status": out.status, "reason": out.reason}}))
""")
        p1 = subprocess.Popen([sys.executable, worker_script, tree, store, started_flag, release_flag, run_log, "pub1"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        # Wait until pub1 holds the lease and has started the check
        t0 = time.monotonic()
        while not os.path.exists(started_flag) and time.monotonic() - t0 < 10:
            time.sleep(0.02)
        check(os.path.exists(started_flag), "concurrent sanity: pub1 started executing under lease")

        # Launch pub2 while pub1 is still running on the exact same key
        p2 = subprocess.Popen([sys.executable, worker_script, tree, store, started_flag, release_flag, run_log, "pub2"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(0.2)
        check(p2.poll() is None, "concurrent sanity: pub2 waits on pub1's execution lease")

        # Release pub1 so it finishes green
        _write(release_flag, "go\n")
        o1, e1 = p1.communicate(timeout=FIXTURE_TIMEOUT_S)
        o2, e2 = p2.communicate(timeout=FIXTURE_TIMEOUT_S)
        check(p1.returncode == 0 and p2.returncode == 0,
              f"both concurrent publishes exited 0 (p1={p1.returncode} {e1!r}, p2={p2.returncode} {e2!r})")
        j1 = json.loads(o1.strip().splitlines()[-1])
        j2 = json.loads(o2.strip().splitlines()[-1])
        ran = open(run_log).read().splitlines()
        check(len(ran) == 1 and j1["rc"] == 0 and j2["rc"] == 0,
              f"two concurrent publishes shared ONE run (ran={ran}, j1={j1}, j2={j2})")
        check(j2["status"] in ("shared_hit", "hit"),
              f"second publish reused first publish's lease result (j2={j2})")


def t_dead_lease_worker_reads_miss_not_green():
    """When the worker running a leased key dies (SIGKILL), the key reads a miss, not green."""
    with tempfile.TemporaryDirectory(prefix="drc_dead_") as tmp:
        tree = os.path.join(tmp, "tree")
        store = os.path.join(tmp, "store")
        started_flag = os.path.join(tmp, "started")
        _write(os.path.join(tree, "data.txt"), "alive\n")
        _write(os.path.join(tree, "chk.py"), """with open("data.txt") as f:
    assert f.read().strip() == "alive"
print("ok")
""")
        dying_script = os.path.join(tmp, "dying.py")
        _write(dying_script, f"""import os, sys, time
sys.path.insert(0, {HERE!r})
import door_result_cache as C

tree, store, started_flag = sys.argv[1:4]
cache = C.DoorResultCache(store, mode="enforce")
env = dict(os.environ)
for k in (C.TRACE_ENV, "RM_DOOR_READS", "RM_DOOR_READS_ROOT", "RM_TEST_LIVE_SETTINGS_REPORT"):
    env.pop(k, None)

def runner(_td, _re_env):
    with open(started_flag, "w") as f:
        f.write(str(os.getpid()))
    time.sleep(30)
    return 0, "never reached", 30.0

cache.run_with_cache("chk.py", (), tree, env, runner)
""")
        p1 = subprocess.Popen([sys.executable, dying_script, tree, store, started_flag],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        t0 = time.monotonic()
        while not os.path.exists(started_flag) and time.monotonic() - t0 < 10:
            time.sleep(0.02)
        check(os.path.exists(started_flag), "dead-worker sanity: worker acquired lease and started")

        # Kill the worker hard with SIGKILL (no finally/atexit runs!)
        p1.send_signal(signal.SIGKILL)
        p1.wait(timeout=FIXTURE_TIMEOUT_S)

        cache = C.DoorResultCache(store, mode="enforce")
        env = _clean_env()
        lkey = cache.lease_key("chk.py", (), tree, env)
        lst, _meta = cache.lease_status(lkey)
        check(lst == "dead_worker", f"lease reports dead_worker after SIGKILL ({lst})")

        # Lookup MUST read miss, NOT green!
        st, rec, why = cache.lookup("chk.py", (), tree, env)
        check(st == "miss" and rec is None, f"dead worker key reads miss, not green ({st}: {why})")

        # A second publish takes over cleanly and runs the check itself
        calls = [0]
        base = _make_runner(tree, "chk.py")

        def run_cnt(td, re_env):
            calls[0] += 1
            return base(td, re_env)

        out2 = cache.run_with_cache("chk.py", (), tree, env, run_cnt)
        check(out2.rc == 0 and out2.status == "recorded" and calls[0] == 1,
              f"second publish after worker death runs check cleanly (status={out2.status}, calls={calls[0]})")


def t_artifact_producing_check_not_reused_without_artifact():
    """A test whose run made an artifact the next check needs is NOT reused without the artifact."""
    with tempfile.TemporaryDirectory(prefix="drc_art_") as tmp:
        tree1 = os.path.join(tmp, "tree1")
        tree2 = os.path.join(tmp, "tree2")
        tree3 = os.path.join(tmp, "tree3")
        store = os.path.join(tmp, "store")
        src_producer = """with open("seed.txt") as f:
    val = f.read().strip()
with open("generated.art", "w") as out:
    out.write("ART:" + val + "\\n")
print("ok produced")
"""
        src_consumer = """import sys
with open("generated.art") as f:
    got = f.read().strip()
if got != "ART:v1":
    print("FAIL bad artifact:", got)
    sys.exit(1)
print("ok consumed")
"""
        for t in (tree1, tree2, tree3):
            _write(os.path.join(t, "seed.txt"), "v1\n")
            _write(os.path.join(t, "producer.py"), src_producer)
            _write(os.path.join(t, "consumer.py"), src_consumer)

        env = _clean_env()
        cache = C.DoorResultCache(store, mode="enforce", restore_artifacts=True)

        # Run 1 in tree1: producer creates generated.art, consumer passes
        p1 = cache.run_with_cache("producer.py", (), tree1, env, _make_runner(tree1, "producer.py"))
        c1 = _make_runner(tree1, "consumer.py")(None, env)
        check(p1.rc == 0 and p1.status == "recorded" and c1[0] == 0,
              f"artifact run 1 produced artifact and consumer passed (status={p1.status}, c1={c1[0]})")

        # Case A: clean tree2 with artifact blob intact -> producer reuses AND restores artifact, consumer passes!
        calls_a = [0]
        base_a = _make_runner(tree2, "producer.py")

        def run_a(td, re_env):
            calls_a[0] += 1
            return base_a(td, re_env)

        p2 = cache.run_with_cache("producer.py", (), tree2, env, run_a)
        c2 = _make_runner(tree2, "consumer.py")(None, env)
        check(p2.rc == 0 and p2.status == "hit" and calls_a[0] == 0
              and os.path.isfile(os.path.join(tree2, "generated.art")) and c2[0] == 0,
              f"clean tree with intact artifact store restores artifact on hit (status={p2.status}, calls={calls_a[0]}, c2={c2[0]})")

        # Case B: delete/corrupt stored artifact blobs -> clean tree3 MUST NOT reuse without artifact!
        art_dir = os.path.join(store, "artifacts")
        if os.path.isdir(art_dir):
            shutil.rmtree(art_dir)
        st_b, _rec, why_b = cache.lookup("producer.py", (), tree3, env)
        check(st_b == "miss" and "artifact" in why_b,
              f"lookup misses when stored artifact is absent ({st_b}: {why_b})")

        calls_b = [0]
        base_b = _make_runner(tree3, "producer.py")

        def run_b(td, re_env):
            calls_b[0] += 1
            return base_b(td, re_env)

        p3 = cache.run_with_cache("producer.py", (), tree3, env, run_b)
        c3 = _make_runner(tree3, "consumer.py")(None, env)
        check(p3.rc == 0 and p3.status == "recorded" and calls_b[0] == 1 and c3[0] == 0,
              f"without artifact blob, producer re-runs to recreate artifact and consumer passes (status={p3.status}, calls={calls_b[0]}, c3={c3[0]})")

        # Case C: restore_artifacts=False on a clean tree -> MUST NOT reuse without artifact!
        tree4 = os.path.join(tmp, "tree4")
        _write(os.path.join(tree4, "seed.txt"), "v1\n")
        _write(os.path.join(tree4, "producer.py"), src_producer)
        _write(os.path.join(tree4, "consumer.py"), src_consumer)
        no_restore = C.DoorResultCache(store, mode="enforce", restore_artifacts=False)
        st_c, _rec, why_c = no_restore.lookup("producer.py", (), tree4, env)
        check(st_c == "miss" and "artifact" in why_c,
              f"restore_artifacts=False misses on clean tree without artifact ({st_c}: {why_c})")

        # Case D: external artifact written outside tree -> deleting it causes a miss so producer recreates it!
        ext_dir = os.path.join(tmp, "shared_out")
        os.makedirs(ext_dir, exist_ok=True)
        ext_art = os.path.join(ext_dir, "out.stamp")
        _write(os.path.join(tree4, "ext_prod.py"), f"""with open({ext_art!r}, "w") as out:
    out.write("STAMP_OK\\n")
print("ok ext")
""")
        calls_d = [0]
        base_d = _make_runner(tree4, "ext_prod.py")

        def run_d(td, re_env):
            calls_d[0] += 1
            return base_d(td, re_env)

        d1 = cache.run_with_cache("ext_prod.py", (), tree4, env, run_d)
        check(d1.rc == 0 and d1.status == "recorded" and os.path.isfile(ext_art),
              f"external artifact run 1 recorded ({d1.status})")
        os.unlink(ext_art)
        d2 = cache.run_with_cache("ext_prod.py", (), tree4, env, run_d)
        check(d2.rc == 0 and d2.status != "hit" and calls_d[0] == 2 and os.path.isfile(ext_art),
              f"deleted external artifact is NOT reused without artifact (status={d2.status}, calls={calls_d[0]})")


def t_publish_retries_isolated_whole_tree_checks():
    """First slice: publish.tree_checks retries isolated whole-tree checks (shadow default, enforce reuses)."""
    with tempfile.TemporaryDirectory(prefix="drc_pub_") as tmp:
        tree = os.path.join(tmp, "repo")
        cache_dir = os.path.join(tmp, "door_cache")
        os.makedirs(os.path.join(tree, os.path.dirname(P.TREE_CHECKS)), exist_ok=True)
        _write(os.path.join(tree, "spec.txt"), "clean\n")
        _write(os.path.join(tree, "unrelated.txt"), "v1\n")
        _write(os.path.join(tree, "iso_check.py"), """with open("spec.txt") as f:
    assert f.read().strip() == "clean"
print("ok iso")
""")
        # Unisolated check: spawns an opaque non-Python child (true/sh) -> must refuse caching
        _write(os.path.join(tree, "opaque_check.py"), """import subprocess
r = subprocess.run(["/bin/sh", "-c", "echo hi"], capture_output=True, text=True, timeout=10)
assert r.returncode == 0
print("ok opaque")
""")
        cfg = {
            "timeout_s": 30,
            "skip_when_only": [],
            "checks": [
                {"test": "iso_check.py", "fix": "fix-iso", "inputs": ["spec.txt"]},
                {"test": "opaque_check.py", "fix": "fix-opaque", "inputs": ["spec.txt"]},
            ],
        }
        _write(os.path.join(tree, P.TREE_CHECKS), json.dumps(cfg))

        def call_tree(mode):
            old_mode = os.environ.get(C.CACHE_MODE_ENV)
            old_dir = os.environ.get(C.CACHE_DIR_ENV)
            os.environ[C.CACHE_MODE_ENV] = mode
            os.environ[C.CACHE_DIR_ENV] = cache_dir
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    P.tree_checks(tree, ["spec.txt"])
                return None, buf.getvalue()
            except P.Refuse as exc:
                return str(exc), buf.getvalue()
            finally:
                if old_mode is None:
                    os.environ.pop(C.CACHE_MODE_ENV, None)
                else:
                    os.environ[C.CACHE_MODE_ENV] = old_mode
                if old_dir is None:
                    os.environ.pop(C.CACHE_DIR_ENV, None)
                else:
                    os.environ[C.CACHE_DIR_ENV] = old_dir

        # Default shadow mode: run 1 records iso_check, refuses opaque_check; run 2 shadow_agrees on iso_check
        err1, out1 = call_tree("shadow")
        check(err1 is None and "2 green" in out1, f"publish shadow run 1 passes ({err1!r}, {out1.strip()!r})")
        err2, out2 = call_tree("shadow")
        check(err2 is None and "2 green" in out2, f"publish shadow run 2 passes ({err2!r}, {out2.strip()!r})")

        events = C.DoorResultCache(cache_dir, mode="shadow").read_events()
        iso_kinds = [e.get("kind") for e in events if e.get("test") == "iso_check.py"]
        opaque_kinds = [e.get("kind") for e in events if e.get("test") == "opaque_check.py"]
        check("recorded" in iso_kinds and "shadow_agree" in iso_kinds,
              f"publish shadow records and agrees on isolated check ({iso_kinds})")
        check("uncacheable" in opaque_kinds and "recorded" not in opaque_kinds,
              f"publish refuses caching opaque non-Python child check ({opaque_kinds})")

        # Unrelated file edit + enforce mode retry: iso_check reuses (hit), opaque_check still runs!
        _write(os.path.join(tree, "unrelated.txt"), "v2\n")
        err3, out3 = call_tree("enforce")
        check(err3 is None and "2 green" in out3 and "reused" in out3,
              f"publish enforce retry reuses isolated check across unrelated edit ({err3!r}, {out3.strip()!r})")

        # Mutate spec.txt -> iso_check MUST miss and refuse!
        _write(os.path.join(tree, "spec.txt"), "broken\n")
        err4, _out4 = call_tree("enforce")
        check(err4 is not None and "iso_check.py" in err4,
              f"publish enforce misses and refuses when input changes ({err4!r})")

        # A selftest_* whole-tree check (armed with RM_TEST_LIVE_SETTINGS_REPORT by publish.py) must not inherit
        # live_settings_guard's startup probes of fleet settings files or ~/.local/state/rimmandrake/ live files.
        _write(os.path.join(tree, "spec.txt"), "clean\n")
        unrelated_settings = os.path.join(tree, "src", "RimMandrake", "rimflow", "dispatcher_schedule.json")
        _write(unrelated_settings, '{"v": 1}\n')
        _write(os.path.join(tree, "selftest_iso_check.py"), """with open("spec.txt") as f:
    assert f.read().strip() == "clean"
print("ok selftest iso")
""")
        cfg_st = {
            "timeout_s": 30,
            "skip_when_only": [],
            "checks": [
                {"test": "selftest_iso_check.py", "fix": "fix-st", "inputs": ["spec.txt"]},
            ],
        }
        _write(os.path.join(tree, P.TREE_CHECKS), json.dumps(cfg_st))
        err_s1, out_s1 = call_tree("shadow")
        check(err_s1 is None and "1 green" in out_s1,
              f"publish shadow records selftest_* check ({err_s1!r}, {out_s1.strip()!r})")
        bpath_st = C.DoorResultCache(cache_dir, mode="shadow")._bucket_path(
            "selftest_iso_check.py", (), C.platform_fingerprint()
        )
        recs_st = C.DoorResultCache(cache_dir, mode="shadow")._load_bucket(bpath_st)
        m_st = recs_st[0]["manifest"] if recs_st else {}
        bad_probes = [
            k for k in list(m_st.get("probes", {})) + list(m_st.get("absent", ()))
            if "dispatcher_schedule.json" in k or ".local/state/rimmandrake" in k
        ]
        check(bool(recs_st) and not bad_probes,
              f"selftest_* check manifest excludes live_settings_guard startup probes (leaked={bad_probes[:4]})")
        # Editing an unrelated fleet settings file must still reuse selftest_iso_check.py in enforce mode
        _write(unrelated_settings, '{"v": 2, "extra": "changed-size"}\n')
        err_s2, out_s2 = call_tree("enforce")
        check(err_s2 is None and "1 reused" in out_s2,
              f"publish enforce reuses selftest_* check after unrelated fleet settings change ({err_s2!r}, {out_s2.strip()!r})")

        # Running under another checkout's door_reads_hook on PYTHONPATH (as tip_check / ./publish checktree runs do)
        # must strip the foreign door_reads_hook in _arm_env and must never ping-pong recurse in sitecustomize._chain().
        other_hook = os.path.join(tmp, "other_clone", "door_reads_hook")
        shutil.copytree(C.HOOK_DIR, other_hook)
        armed = C.DoorResultCache._arm_env({"PYTHONPATH": other_hook}, os.path.join(tmp, "tr_arm"), tree)
        armed_pp = armed.get("PYTHONPATH", "").split(os.pathsep)
        check(C.HOOK_DIR in armed_pp and other_hook not in armed_pp,
              f"_arm_env replaces foreign door_reads_hook on PYTHONPATH (got={armed_pp})")

        # Even if a caller puts two door_reads_hook directories on PYTHONPATH directly, sitecustomize._chain() must not
        # ping-pong recurse or stack duplicate door_cache_tracer audit hooks.
        tr_two = os.path.join(tmp, "tr_two")
        os.makedirs(tr_two, exist_ok=True)
        env_two = _clean_env({
            "PYTHONPATH": os.pathsep.join([C.HOOK_DIR, other_hook]),
            C.TRACE_ENV: tr_two,
            "RM_DOOR_READS_ROOT": tree,
        })
        t_two = time.monotonic()
        r_two = subprocess.run(
            [sys.executable, "-c", "import subprocess; print('ok_two')"],
            cwd=tree, env=env_two, capture_output=True, text=True, timeout=FIXTURE_TIMEOUT_S,
        )
        dt_two = time.monotonic() - t_two
        check(r_two.returncode == 0 and "ok_two" in r_two.stdout and dt_two < 1.5,
              f"two door_reads_hook dirs on PYTHONPATH do not ping-pong recurse (rc={r_two.returncode}, dt={dt_two:.2f}s)")


def t_lookup_fingerprints_each_input_once():
    """One lookup over a bucket of records that share inputs fingerprints each input path once, not once per record
    (waste read 31: Archmagi's live store took 10,943 fingerprints of 1,406 paths, 501 MB hashed for 63.6 MB)."""
    with tempfile.TemporaryDirectory(prefix="drc_memo_") as tmp:
        tree = os.path.join(tmp, "tree")
        store = os.path.join(tmp, "store")
        for i in range(5):
            _write(os.path.join(tree, f"in{i}.txt"), f"v{i}\n")
        _write(os.path.join(tree, "probed.txt"), "probe\n")
        _write(os.path.join(tree, "chk.py"), """import os
for i in range(5):
    with open(f"in{i}.txt") as f:
        f.read()
os.path.exists("missing_probe.txt")
os.stat("probed.txt")
os.listdir(".")
with open("out.art", "w") as out:
    out.write("art\\n")
print("ok")
""")
        cache = C.DoorResultCache(store, mode="shadow")
        env = _clean_env()
        out = cache.run_with_cache("chk.py", (), tree, env, _make_runner(tree, "chk.py"))
        check(out.status == "recorded", f"memo setup recorded ({out.status}, {out.reason})")
        bpath = cache._bucket_path("chk.py", (), C.platform_fingerprint())
        base = cache._load_bucket(bpath)[0]
        n_files = len(base["manifest"]["files"])
        n_absent = len(base["manifest"]["absent"])
        n_probes = len(base["manifest"]["probes"])
        n_dirs = len(base["manifest"]["dirs"])
        n_idirs = len(base["manifest"]["import_dirs"])
        n_arts = len(base["manifest"]["artifacts"])
        check(n_absent >= 1 and n_probes >= 1 and n_dirs >= 1 and n_arts >= 1,
              f"memo manifest covers all path kinds (files={n_files}, absent={n_absent}, probes={n_probes}, dirs={n_dirs}, arts={n_arts})")
        bucket = []
        for i in range(C.MAX_RECORDS_PER_BUCKET):     # miss only at the final stage (artifact target) so every earlier stage runs across all records
            rec = json.loads(json.dumps(base))
            rec["id"] = f"old{i}"
            art = rec["manifest"]["artifacts"]["out.art"]
            art["fingerprint"] = dict(art["fingerprint"], sha256=f"{i:064d}")
            art["captured"] = False
            bucket.append(rec)
        C._atomic_write_json(bpath, bucket)
        calls = {"file": 0, "probe": 0, "list": 0, "lexists": 0}
        real_ff, real_pf, real_lf, real_lexists = (
            C.file_fingerprint, C.probe_fingerprint, C.listing_fingerprint, C.os.path.lexists
        )

        def ff(path):
            calls["file"] += 1
            return real_ff(path)

        def pf(path):
            calls["probe"] += 1
            return real_pf(path)

        def lf(path, names_filter=None):
            calls["list"] += 1
            return real_lf(path, names_filter)

        def lx(path):
            calls["lexists"] += 1
            return real_lexists(path)

        C.file_fingerprint, C.probe_fingerprint, C.listing_fingerprint = ff, pf, lf
        C.os.path.lexists = lx
        try:
            st, rec, why = cache.lookup("chk.py", (), tree, env)
        finally:
            C.file_fingerprint, C.probe_fingerprint, C.listing_fingerprint = real_ff, real_pf, real_lf
            C.os.path.lexists = real_lexists
        check(st == "miss" and why.startswith("missing_uncaptured_artifact:"),
              f"memo bucket misses on the mismatched artifact target ({st}, {why})")
        check(calls["file"] == n_files + n_arts,
              f"lookup fingerprints each of {n_files} files + {n_arts} artifact target once (took {calls['file']})")
        check(calls["lexists"] == n_absent,
              f"lookup checks each of {n_absent} absent path(s) once (took {calls['lexists']})")
        check(calls["probe"] == n_probes,
              f"lookup fingerprints each of {n_probes} probe(s) once (took {calls['probe']})")
        check(calls["list"] == n_dirs + n_idirs,
              f"lookup lists each of {n_dirs} dir(s) + {n_idirs} import dir(s) once (took {calls['list']})")
        bucket[3] = base                                # one matching record still hits, with the shared readings
        C._atomic_write_json(bpath, bucket)
        st2, rec2, _w = cache.lookup("chk.py", (), tree, env)
        check(st2 == "hit" and rec2["id"] == base["id"], f"memo lookup still finds the matching record ({st2})")
        _write(os.path.join(tree, "in0.txt"), "changed\n")
        st3, _r3, why3 = cache.lookup("chk.py", (), tree, env)
        check(st3 == "miss", f"a later lookup sees an input changed since the last one ({st3}, {why3})")


def main():
    t_shadow_mode_verifies_and_evicts_disagreement()
    t_missing_probed_file_appearing_invalidates()
    t_listed_directory_gaining_member_invalidates()
    t_env_or_interpreter_change_invalidates()
    t_lost_executable_bit_invalidates()
    t_concurrent_publishes_share_one_run()
    t_dead_lease_worker_reads_miss_not_green()
    t_artifact_producing_check_not_reused_without_artifact()
    t_publish_retries_isolated_whole_tree_checks()
    t_lookup_fingerprints_each_input_once()
    print(f"{'FAIL' if FAILS else 'ok'}: selftest_door_result_cache - {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
