#!/usr/bin/env python3
"""Selftest of cgroup containment for ./publish's door checks (door_cgroup.py, rm-door-checks.slice, publish.py).
Page: design/specs/2026-12-09-door-checks-cgroup/boundary.md. One test per promise, named as the promise.

    python3 src/RimMandrake/Utils/selftest_door_cgroup.py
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
import time
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
sys.dont_write_bytecode = True

os.environ.setdefault("RM_UNDER_SELFTEST", "1")
for _k in ("RM_PUBLISH_CHECK_SLOT_HELD", "RM_TREECHECK_SLOT_HELD", "RM_PUBLISH_CHECK_SLOTS",
           "RM_PUBLISH_LOAD_GATE", "RM_DOOR_CHECK_NO_CGROUP", "RM_DOOR_CHECK_SLICE", "RM_DOOR_CHECK_MEMORY_MAX"):
    os.environ.pop(_k, None)

import publish as P          # noqa: E402
import test_budget as TB     # noqa: E402
import treecheck_slots as TS # noqa: E402
import time_budget           # noqa: E402

try:
    import door_cgroup as DC
except ImportError:
    DC = None

FAILS = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        FAILS.append(what)


def _events(log):
    out = []
    if os.path.isfile(log):
        for ln in open(log, encoding="utf-8"):
            parts = ln.split()
            if len(parts) >= 3:
                out.append((float(parts[2]), parts[0], parts[1]))
    return sorted(out, key=lambda e: (e[0], e[1] not in ("out", "end")))


def _max_overlap(evs):
    cur = top = 0
    for _t, k, _n in evs:
        if k in ("in", "start"):
            cur += 1
            top = max(top, cur)
        elif k in ("out", "end"):
            cur -= 1
    return top


@contextlib.contextmanager
def _throwaway_slice(name, cpu_quota="400%", mem_max="128M", swap_max="0", io_weight="50"):
    """Install a temporary rm-probe-*.slice (exempted by ops_clocks.THROWAWAY), reload systemd, and remove it after."""
    udir = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "systemd" / "user"
    udir.mkdir(parents=True, exist_ok=True)
    path = udir / name
    text = (
        "[Unit]\nDescription=throwaway selftest door slice\n\n"
        "[Slice]\n"
        f"CPUQuota={cpu_quota}\n"
        "MemoryAccounting=yes\n"
        f"MemoryMax={mem_max}\n"
        f"MemorySwapMax={swap_max}\n"
        "IOAccounting=yes\n"
        f"IOWeight={io_weight}\n"
    )
    path.write_text(text, encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True, capture_output=True, timeout=time_budget.CALL_S)
    try:
        yield name
    finally:
        # stop the slice before its file goes: a started slice whose file is gone stays loaded and active for ever
        # (2026-12-14: 924 rm-probe-door-*.slice units stood active on Archmagi, six left by each run of this selftest)
        subprocess.run(["systemctl", "--user", "stop", name], check=False, capture_output=True, timeout=time_budget.CALL_S)
        path.unlink(missing_ok=True)
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False, capture_output=True, timeout=time_budget.CALL_S)


def _systemd_available():
    return sys.platform.startswith("linux") and Path("/sys/fs/cgroup/cgroup.controllers").exists() and bool(shutil.which("systemd-run"))


def t_slice_defines_cpu_memory_and_io_bounds(tmp):
    """rm-door-checks.slice defines CPUQuota, MemoryAccounting, MemoryMax, IOAccounting and IOWeight, and
    ops_clocks.json classifies rm-door-checks under outside."""
    unit = HERE / "systemd" / "rm-door-checks.slice"
    if not unit.is_file():
        check(False, "slice-defines-cpu-memory-and-io-bounds: missing %s" % unit)
        return
    txt = unit.read_text(encoding="utf-8")
    need = ("CPUQuota=", "MemoryAccounting=yes", "MemoryMax=", "IOAccounting=yes", "IOWeight=")
    missing = [k for k in need if k not in txt]
    conf = json.loads((HERE / "systemd" / "ops_clocks.json").read_text(encoding="utf-8"))
    classified = "rm-door-checks" in conf.get("outside", {})
    check(not missing and classified,
          "slice-defines-cpu-memory-and-io-bounds: missing=%r classified=%s" % (missing, classified))


def t_checks_run_at_checks_n_over_planted_load_average(tmp):
    """Acceptance test part 1: under a planted load average over both the launch line and the alarm line with
    processors idle, a publish's checks run at checks_n() at once (including checks_n() > 6), inside the slice."""
    if not _systemd_available():
        check(True, "checks-run-at-checks-n-over-planted-load-average: skipped (no Linux cgroup v2 / systemd-run)")
        return
    if DC is None:
        check(False, "checks-run-at-checks-n-over-planted-load-average: door_cgroup module missing")
        return
    slice_name = "rm-probe-door-load-%d.slice" % os.getpid()
    tree = Path(tmp) / "tree"
    tree.mkdir()
    log = str(Path(tmp) / "events.log")
    cg_log = str(Path(tmp) / "cgroups.log")
    (tree / "probe.py").write_text(
        "import os, sys, time\n"
        "log = os.environ['DC_LOG']\n"
        "cg = ''\n"
        "for ln in open('/proc/self/cgroup'):\n"
        "    if ln.startswith('0::'): cg = ln[3:].strip()\n"
        "with open(os.environ['DC_CG_LOG'], 'a') as f: f.write(cg + '\\n')\n"
        "with open(log, 'a') as f: f.write('start %d %.6f\\n' % (os.getpid(), time.time()))\n"
        "time.sleep(float(sys.argv[1]))\n"
        "with open(log, 'a') as f: f.write('end %d %.6f\\n' % (os.getpid(), time.time()))\n"
        "print('ok')\n",
        encoding="utf-8",
    )
    import machine_line as ML
    # Plant load 40 on 14 cores (over both launch line 14 and alarm line 28) with processors 90% idle.
    # Also set RM_PUBLISH_CHECK_SLOTS=7 (> 6) to prove max_workers matches checks_n().
    n_slots = 7
    with _throwaway_slice(slice_name, cpu_quota="700%", mem_max="1G", swap_max="0"):
        env_patch = {
            "PUBLISH_RM_ROOT": tmp,
            "RM_PUBLISH_CHECK_SLOTS": str(n_slots),
            "RM_DOOR_CHECK_SLICE": slice_name,
            "DC_LOG": log,
            "DC_CG_LOG": cg_log,
        }
        old_rm_root = P.RM_ROOT
        P.RM_ROOT = tmp
        DC.reset_cache()
        try:
            with patch.dict(os.environ, env_patch, clear=False), \
                    patch.object(ML, "read_local", return_value={"load1": 40.0, "load5": 40.0, "load15": 40.0, "cores": 14}), \
                    patch.object(TS, "_LANE_CFG", [{"machine_load_per_core": 1.0, "alarm_load_per_core": 2.0}]), \
                    patch.object(TS, "read_cpu_idle", return_value=(0.90, None)), \
                    patch.object(TS, "read_mem_available", return_value=(16.0, None)):
                os.environ.pop("RM_PUBLISH_LOAD_GATE", None)
                os.environ.pop("RM_DOOR_CHECK_NO_CGROUP", None)
                os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
                checks = [{"test": "probe.py", "args": ["1.2", str(i)], "fix": "f"} for i in range(n_slots)]
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    P._run_tree_checks(str(tree), {"timeout_s": 120, "checks": checks})
        finally:
            P.RM_ROOT = old_rm_root
            DC.reset_cache()
    evs = _events(log)
    top = _max_overlap(evs)
    ends = sum(1 for e in evs if e[1] == "end")
    cgs = [ln.strip() for ln in open(cg_log, encoding="utf-8") if ln.strip()] if os.path.isfile(cg_log) else []
    in_slice = len(cgs) == n_slots and all(f"/{slice_name}/" in cg + "/" for cg in cgs)
    check(ends == n_slots and top == n_slots and in_slice,
          "checks-run-at-checks-n-over-planted-load-average: top=%d (want %d), ends=%d, in_slice=%s (%r)"
          % (top, n_slots, ends, in_slice, cgs[:2]))


def t_check_past_slice_memory_is_contained_unmeasured_and_others_go_on(tmp):
    """Acceptance test part 2: a check that spawns children past its slice's memory is contained (killed, read
    UNMEASURED, never refused — even if the parent catches the child's death and exits 1) and the other checks go on."""
    if not _systemd_available():
        check(True, "check-past-slice-memory-is-contained-unmeasured-and-others-go-on: skipped (no Linux cgroup v2)")
        return
    if DC is None:
        check(False, "check-past-slice-memory-is-contained-unmeasured-and-others-go-on: door_cgroup module missing")
        return
    slice_name = "rm-probe-door-oom-%d.slice" % os.getpid()
    tree = Path(tmp) / "tree"
    tree.mkdir()
    ok_log = str(Path(tmp) / "ok.log")
    # Runaway check spawns 3 children, each touching 70 MiB (~210 MiB total > 128 MiB slice MemoryMax),
    # and deliberately prints FAIL + exits 1 if a child dies: cgroup OOM must still read UNMEASURED, never FAIL.
    (tree / "bomb.py").write_text(
        "import subprocess, sys\n"
        "code = 'a = bytearray(70 * 1024 * 1024)\\nfor i in range(0, len(a), 4096): a[i] = 1\\nimport time; time.sleep(5)\\n'\n"
        "ps = [subprocess.Popen([sys.executable, '-c', code]) for _ in range(3)]\n"
        "rcs = [p.wait() for p in ps]\n"
        "if any(rc != 0 for rc in rcs):\n"
        "    print('FAIL child died: %r' % (rcs,))\n"
        "    sys.exit(1)\n",
        encoding="utf-8",
    )
    (tree / "good.py").write_text(
        "import os, sys, time\n"
        "time.sleep(0.8)\n"
        "with open(os.environ['DC_OK_LOG'], 'a') as f: f.write(sys.argv[1] + '\\n')\n"
        "print('good ' + sys.argv[1])\n",
        encoding="utf-8",
    )
    with _throwaway_slice(slice_name, cpu_quota="400%", mem_max="128M", swap_max="0"):
        env_patch = {
            "PUBLISH_RM_ROOT": tmp,
            "RM_PUBLISH_CHECK_SLOTS": "4",
            "RM_DOOR_CHECK_SLICE": slice_name,
            "DC_OK_LOG": ok_log,
        }
        old_rm_root = P.RM_ROOT
        P.RM_ROOT = tmp
        DC.reset_cache()
        refused = None
        unmeasured = set()
        buf = io.StringIO()
        try:
            with patch.dict(os.environ, env_patch, clear=False):
                os.environ.pop("RM_DOOR_CHECK_NO_CGROUP", None)
                os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
                checks = [
                    {"test": "good.py", "args": ["g1"], "fix": "f"},
                    {"test": "bomb.py", "args": [], "fix": "f"},
                    {"test": "good.py", "args": ["g2"], "fix": "f"},
                    {"test": "good.py", "args": ["g3"], "fix": "f"},
                ]
                with contextlib.redirect_stdout(buf):
                    try:
                        P._run_tree_checks(str(tree), {"timeout_s": 60, "checks": checks}, unmeasured=unmeasured)
                    except P.Refuse as exc:
                        refused = str(exc)
        finally:
            P.RM_ROOT = old_rm_root
            DC.reset_cache()
    out = buf.getvalue()
    done = sorted(ln.strip() for ln in open(ok_log, encoding="utf-8")) if os.path.isfile(ok_log) else []
    check(refused is None and "bomb.py" in unmeasured and "UNMEASURED" in out and done == ["g1", "g2", "g3"],
          "check-past-slice-memory-is-contained-unmeasured-and-others-go-on: refused=%r unmeasured=%r done=%r out=%r"
          % (refused, unmeasured, done, out.strip()[-300:]))


def t_real_red_check_still_refuses_inside_slice(tmp):
    """A normal non-zero failure inside the slice (no OOM kill) still raises Refuse."""
    if not _systemd_available():
        check(True, "real-red-check-still-refuses-inside-slice: skipped (no Linux cgroup v2)")
        return
    if DC is None:
        check(False, "real-red-check-still-refuses-inside-slice: door_cgroup module missing")
        return
    slice_name = "rm-probe-door-red-%d.slice" % os.getpid()
    tree = Path(tmp) / "tree"
    tree.mkdir()
    (tree / "red.py").write_text("import sys; print('FAIL real assertion'); sys.exit(1)\n", encoding="utf-8")
    with _throwaway_slice(slice_name, cpu_quota="400%", mem_max="256M", swap_max="0"):
        old_rm_root = P.RM_ROOT
        P.RM_ROOT = tmp
        DC.reset_cache()
        refused = None
        unmeasured = set()
        try:
            with patch.dict(os.environ, {"PUBLISH_RM_ROOT": tmp, "RM_PUBLISH_CHECK_SLOTS": "2",
                                         "RM_DOOR_CHECK_SLICE": slice_name}, clear=False):
                os.environ.pop("RM_DOOR_CHECK_NO_CGROUP", None)
                os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
                with contextlib.redirect_stdout(io.StringIO()):
                    try:
                        P._run_tree_checks(str(tree), {"timeout_s": 60, "checks": [{"test": "red.py", "fix": "f"}]},
                                           unmeasured=unmeasured)
                    except P.Refuse as exc:
                        refused = str(exc)
        finally:
            P.RM_ROOT = old_rm_root
            DC.reset_cache()
    check(refused is not None and "red.py" in refused and not unmeasured,
          "real-red-check-still-refuses-inside-slice: refused=%r unmeasured=%r" % (refused, unmeasured))


def t_door_reads_hook_is_clean_inside_slice(tmp):
    """Running a pipeline check inside the slice records the check's reads without polluting door_reads with door_cgroup.py."""
    if not _systemd_available():
        check(True, "door-reads-hook-is-clean-inside-slice: skipped (no Linux cgroup v2)")
        return
    if DC is None:
        check(False, "door-reads-hook-is-clean-inside-slice: door_cgroup module missing")
        return
    slice_name = "rm-probe-door-reads-%d.slice" % os.getpid()
    tree = Path(tmp) / "repo"
    tree.mkdir()
    (tree / "data.txt").write_text("hello\n", encoding="utf-8")
    (tree / "chk.py").write_text("import os; open(os.path.join(os.path.dirname(__file__), 'data.txt')).read(); print('ok')\n",
                                 encoding="utf-8")
    for cmd in (["git", "init", "-q", "-b", "main"],
                ["git", "config", "user.name", "t"], ["git", "config", "user.email", "t@example.invalid"],
                ["git", "config", "core.hooksPath", "/dev/null"],
                ["git", "add", "-A"], ["git", "commit", "-q", "-m", "init"]):
        subprocess.run(cmd, cwd=tree, check=True, capture_output=True, timeout=time_budget.CALL_S)
    with _throwaway_slice(slice_name, cpu_quota="400%", mem_max="256M", swap_max="0"):
        old_rm_root = P.RM_ROOT
        P.RM_ROOT = tmp
        DC.reset_cache()
        try:
            with patch.dict(os.environ, {"PUBLISH_RM_ROOT": tmp, "RM_PUBLISH_CHECK_SLOTS": "2",
                                         "RM_DOOR_CHECK_SLICE": slice_name}, clear=False):
                os.environ.pop("RM_DOOR_CHECK_NO_CGROUP", None)
                os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
                with contextlib.redirect_stdout(io.StringIO()):
                    P._run_tree_checks(str(tree), {"timeout_s": 60, "checks": [{"test": "chk.py", "fix": "f"}]},
                                       what="pipeline check")
        finally:
            P.RM_ROOT = old_rm_root
            DC.reset_cache()
    store = Path(tmp) / P.DOOR_READS
    files = list(store.rglob("*.json")) if store.is_dir() else []
    doc = json.loads(files[0].read_text(encoding="utf-8")) if files else {}
    raw = json.dumps(doc)
    check("data.txt" in raw and "door_cgroup.py" not in raw and not doc.get("unknown"),
          "door-reads-hook-is-clean-inside-slice: data.txt=%s door_cgroup=%s unknown=%r files=%d"
          % ("data.txt" in raw, "door_cgroup.py" in raw, doc.get("unknown"), len(files)))


def t_hung_check_reaps_its_entire_cgroup(tmp):
    """A check that spawns a detached descendant and hits its timeout has its whole cgroup killed and reads UNMEASURED."""
    if not _systemd_available():
        check(True, "hung-check-reaps-its-entire-cgroup: skipped (no Linux cgroup v2)")
        return
    if DC is None:
        check(False, "hung-check-reaps-its-entire-cgroup: door_cgroup module missing")
        return
    slice_name = "rm-probe-door-hang-%d.slice" % os.getpid()
    tree = Path(tmp) / "tree"
    tree.mkdir()
    pid_file = Path(tmp) / "orphan.pid"
    (tree / "hang.py").write_text(
        "import os, subprocess, sys, time\n"
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)\n"
        "with open(os.environ['DC_PID_FILE'], 'w') as f:\n"
        "    f.write(str(p.pid))\n"
        "time.sleep(60)\n",
        encoding="utf-8",
    )
    with _throwaway_slice(slice_name, cpu_quota="400%", mem_max="256M", swap_max="0"):
        old_rm_root = P.RM_ROOT
        P.RM_ROOT = tmp
        DC.reset_cache()
        unmeasured = set()
        try:
            with patch.dict(os.environ, {"PUBLISH_RM_ROOT": tmp, "RM_PUBLISH_CHECK_SLOTS": "2",
                                         "RM_DOOR_CHECK_SLICE": slice_name, "DC_PID_FILE": str(pid_file)}, clear=False):
                os.environ.pop("RM_DOOR_CHECK_NO_CGROUP", None)
                os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
                with contextlib.redirect_stdout(io.StringIO()):
                    P._run_tree_checks(str(tree), {"timeout_s": 4, "checks": [{"test": "hang.py", "fix": "f"}]},
                                       unmeasured=unmeasured)
        finally:
            P.RM_ROOT = old_rm_root
            DC.reset_cache()
    time.sleep(0.3)
    orphan_pid = int(pid_file.read_text(encoding="utf-8").strip()) if pid_file.is_file() else None
    alive = False
    if orphan_pid is not None:
        try:
            os.kill(orphan_pid, 0)
            alive = True
            os.kill(orphan_pid, 9)
        except ProcessLookupError:
            alive = False
    check("hang.py" in unmeasured and orphan_pid is not None and not alive,
          "hung-check-reaps-its-entire-cgroup: unmeasured=%r orphan_pid=%r alive=%s" % (unmeasured, orphan_pid, alive))


def t_unbounded_fallback_uses_load_cap_and_verifier_stays_in_its_slice(tmp):
    """With RM_DOOR_CHECK_NO_CGROUP=1 or an unavailable systemd-run, bounded_info returns (None, why) and
    workers_now uses load_cap; when bounded, workers_now ignores load_cap; inside rm-verifier.slice,
    in_verifier_slice() is True."""
    if DC is None:
        check(False, "unbounded-fallback-uses-load-cap-and-verifier-stays-in-its-slice: door_cgroup module missing")
        return
    DC.reset_cache()
    with patch.dict(os.environ, {"RM_DOOR_CHECK_NO_CGROUP": "1"}, clear=False):
        info, why = DC.bounded_info()
    check(info is None and "NO_CGROUP" in (why or ""),
          "unbounded-fallback-uses-load-cap-and-verifier-stays-in-its-slice: NO_CGROUP -> (%r, %r)" % (info, why))
    DC.reset_cache()
    # Pass the Linux/cgroup-v2 gate so the systemd-run branch is the one tested on any host (macOS read it first).
    with patch.object(DC.sys, "platform", "linux"), patch.object(DC.Path, "exists", return_value=True), \
            patch.object(DC.shutil, "which", return_value=None):
        info2, why2 = DC.probe("rm-door-checks.slice")
    check(info2 is None and "systemd-run" in (why2 or ""),
          "unbounded-fallback-uses-load-cap-and-verifier-stays-in-its-slice: no systemd-run -> (%r, %r)" % (info2, why2))
    # workers_now: when bounded (and no explicit cap_fn), ignores load_cap and uses checks_n() capped by WORKERS
    with patch.object(DC, "bounded_info", return_value=({"slice": "rm-door-checks.slice"}, None)), \
            patch.object(TS, "load_cap", side_effect=AssertionError("load_cap must not run when bounded")):
        w_bounded, why_b = TB.workers_now(n_fn=lambda: 7)
    check(w_bounded == TB.WORKERS and "rm-door-checks.slice" in why_b,
          "unbounded-fallback-uses-load-cap-and-verifier-stays-in-its-slice: bounded workers_now=%r (%r)" % (w_bounded, why_b))
    # workers_now: when unbounded (and no explicit cap_fn), falls back to load_cap
    with patch.object(DC, "bounded_info", return_value=(None, "no cgroup")), \
            patch.object(TS, "load_cap", return_value=(1, "fake alarm")):
        w_unbounded, _ = TB.workers_now(n_fn=lambda: 7)
    check(w_unbounded == 1,
          "unbounded-fallback-uses-load-cap-and-verifier-stays-in-its-slice: unbounded workers_now=%r (want 1)" % w_unbounded)
    # in_verifier_slice: True when RM_PUBLISH_CHECK_SLOT_HELD=rm-verifier.slice or cgroup is under rm-verifier.slice
    with patch.dict(os.environ, {"RM_PUBLISH_CHECK_SLOT_HELD": "rm-verifier.slice"}, clear=False):
        v_env = DC.in_verifier_slice()
    with patch.dict(os.environ, {}, clear=False), \
            patch.object(DC, "_cgroup_of", return_value=("/user.slice/rm.slice/rm-verifier.slice/rm-tip-check.service", None)):
        os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
        v_cg = DC.in_verifier_slice()
    with patch.dict(os.environ, {}, clear=False), \
            patch.object(DC, "_cgroup_of", return_value=("/user.slice/app.slice/other.service", None)):
        os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
        v_no = DC.in_verifier_slice()
    check(v_env and v_cg and not v_no,
          "unbounded-fallback-uses-load-cap-and-verifier-stays-in-its-slice: verifier=%s/%s/%s" % (v_env, v_cg, v_no))
    # Inside rm-verifier.slice: without RM_DOOR_CHECK_SLICE, _run_tree_checks stays in rm-verifier.slice;
    # with an explicit RM_DOOR_CHECK_SLICE (e.g. a selftest running under tip_check), _run_tree_checks honors it.
    if _systemd_available():
        vtree = Path(tmp) / "vtree"
        vtree.mkdir()
        vcg_log = Path(tmp) / "vcg.log"
        (vtree / "cg.py").write_text(
            "import os\n"
            "cg = ''\n"
            "for ln in open('/proc/self/cgroup'):\n"
            "    if ln.startswith('0::'): cg = ln[3:].strip()\n"
            "with open(os.environ['DC_VCG_LOG'], 'w') as f: f.write(cg + '\\n')\n"
            "print('ok')\n",
            encoding="utf-8",
        )
        # Without RM_DOOR_CHECK_SLICE, in_verifier_slice() keeps the check out of door_cgroup.run()
        old_rm_root = P.RM_ROOT
        P.RM_ROOT = tmp
        DC.reset_cache()
        try:
            with patch.dict(os.environ, {"PUBLISH_RM_ROOT": tmp, "DC_VCG_LOG": str(vcg_log)}, clear=False), \
                    patch.object(DC, "in_verifier_slice", return_value=True), \
                    patch.object(DC, "run", side_effect=AssertionError("verifier without slice override must not use door_cgroup.run")):
                os.environ.pop("RM_DOOR_CHECK_SLICE", None)
                os.environ.pop("RM_DOOR_CHECK_NO_CGROUP", None)
                os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
                with contextlib.redirect_stdout(io.StringIO()):
                    P._run_tree_checks(str(vtree), {"timeout_s": 30, "checks": [{"test": "cg.py", "fix": "f"}]})
            stayed_ok = True
        except AssertionError:
            stayed_ok = False
        finally:
            P.RM_ROOT = old_rm_root
            DC.reset_cache()
        check(stayed_ok,
              "unbounded-fallback-uses-load-cap-and-verifier-stays-in-its-slice: verifier without RM_DOOR_CHECK_SLICE stays in slice")
        # With explicit RM_DOOR_CHECK_SLICE, _run_tree_checks enters that slice even when in_verifier_slice() is True
        vslice = "rm-probe-door-verif-%d.slice" % os.getpid()
        with _throwaway_slice(vslice, cpu_quota="400%", mem_max="256M", swap_max="0"):
            old_rm_root = P.RM_ROOT
            P.RM_ROOT = tmp
            DC.reset_cache()
            try:
                with patch.dict(os.environ, {"PUBLISH_RM_ROOT": tmp, "RM_PUBLISH_CHECK_SLOTS": "2",
                                             "RM_DOOR_CHECK_SLICE": vslice, "DC_VCG_LOG": str(vcg_log)}, clear=False), \
                        patch.object(DC, "in_verifier_slice", return_value=True):
                    os.environ.pop("RM_DOOR_CHECK_NO_CGROUP", None)
                    os.environ.pop("RM_PUBLISH_CHECK_SLOT_HELD", None)
                    with contextlib.redirect_stdout(io.StringIO()):
                        P._run_tree_checks(str(vtree), {"timeout_s": 30, "checks": [{"test": "cg.py", "fix": "f"}]})
            finally:
                P.RM_ROOT = old_rm_root
                DC.reset_cache()
        vcg = vcg_log.read_text(encoding="utf-8").strip() if vcg_log.is_file() else ""
        check(f"/{vslice}/" in vcg + "/",
              "unbounded-fallback-uses-load-cap-and-verifier-stays-in-its-slice: explicit RM_DOOR_CHECK_SLICE enters slice inside verifier (got=%r)" % vcg)


def main():
    base = tempfile.mkdtemp(prefix="doorcg-")
    try:
        for fn in (
            t_slice_defines_cpu_memory_and_io_bounds,
            t_checks_run_at_checks_n_over_planted_load_average,
            t_check_past_slice_memory_is_contained_unmeasured_and_others_go_on,
            t_real_red_check_still_refuses_inside_slice,
            t_door_reads_hook_is_clean_inside_slice,
            t_hung_check_reaps_its_entire_cgroup,
            t_unbounded_fallback_uses_load_cap_and_verifier_stays_in_its_slice,
        ):
            sub = tempfile.mkdtemp(prefix=fn.__name__[2:20] + "-", dir=base)
            try:
                fn(sub)
            except Exception as exc:  # noqa: BLE001 - report crash as a red of this promise
                check(False, "%s crashed: %r" % (fn.__name__[2:].replace("_", "-"), exc))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print("%s: %d red" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
