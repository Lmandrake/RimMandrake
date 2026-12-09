#!/usr/bin/env python3
"""door_cgroup.py: run each publish door check in its own transient scope inside rm-door-checks.slice.

Page: design/specs/2026-12-09-door-checks-cgroup/boundary.md.
Item: RIMMANDRAKE_BOUND_DOOR_CHECKS_BY_CGROUP_NOT_LOAD_AVERAGE (plan 03-merged.md A4).

The operating system enforces the door's share of the machine (CPUQuota, MemoryMax, IOWeight on rm-door-checks.slice,
plus a per-check MemoryMax with no swap on each check's scope) in place of the load-average cap on check slots.
A check that spawns children past its memory limit is killed inside its scope, its surviving descendants are reaped,
and the door reads it as UNMEASURED while sibling checks go on.
"""
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import threading

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import progress_guard  # noqa: E402
import time_budget     # noqa: E402

SLICE = "rm-door-checks.slice"
VERIFIER_SLICE = "rm-verifier.slice"
SLICE_ENV = "RM_DOOR_CHECK_SLICE"
NO_CGROUP_ENV = "RM_DOOR_CHECK_NO_CGROUP"
MEMORY_MAX_ENV = "RM_DOOR_CHECK_MEMORY_MAX"

GiB = 1 << 30
# budget: danger=a single runaway check or its children exhaust the slice's 8 GiB and kill sibling checks;
# budget: evidence=largest of 33 selftest processes held 275 MiB (Archmagi 2026-12-02 5:48 PM PST); 2 GiB is >7x that
# budget: peak and stays well inside the slice's 8 GiB (clamped to the slice's memory.max when smaller)
PER_CHECK_MEMORY_MAX = 2 * GiB

_MARKER = "@@RM_DOOR_CHECK "
_PLACEMENT_RC = 97
_REFUSED_PREFIX = "Failed to start transient scope unit"
_SEQ = itertools.count(1)
_CACHE_LOCK = threading.Lock()
_CACHE = {}

_SIZE_RX = re.compile(r"^\s*(\d+)\s*([KkMmGgTt]?)[Bb]?\s*$")
_SIZE_UNIT = {"": 1, "K": 1 << 10, "M": 1 << 20, "G": 1 << 30, "T": 1 << 40}


def _parse_size(raw, default):
    if not raw:
        return default
    m = _SIZE_RX.match(str(raw))
    if not m:
        return default
    n = int(m.group(1)) * _SIZE_UNIT[m.group(2).upper()]
    return n if n > 0 else default


def _cgroup_of(pid="self"):
    """-> (unified-hierarchy cgroup path, None), or (None, why) when unreadable."""
    try:
        with open("/proc/%s/cgroup" % pid, encoding="utf-8") as fh:
            for ln in fh:
                if ln.startswith("0::"):
                    return ln[3:].strip(), None
    except OSError as exc:
        return None, str(exc)
    return None, "no 0:: line in /proc/%s/cgroup" % pid


def _in_slice(cg, slice_name):
    return bool(cg) and ("/%s/" % slice_name) in (cg + "/")


def in_verifier_slice():
    """True when this process already runs in rm-verifier.slice (door_reads_refresh / tip_check)."""
    if os.environ.get("RM_PUBLISH_CHECK_SLOT_HELD", "").strip() == VERIFIER_SLICE:
        return True
    cg, _why = _cgroup_of("self")
    return _in_slice(cg, VERIFIER_SLICE)


def _read_int(path):
    """-> (int, None), or (None, why) when missing, unreadable or non-numeric."""
    try:
        v = Path(path).read_text(encoding="utf-8").strip()
    except OSError as exc:
        return None, str(exc)
    return (int(v), None) if v.isdigit() else (None, "%s is %r, not a number" % (path, v))


def _read_kv(path):
    """-> (dict[str, int], None), or (None, why) when unreadable."""
    try:
        data = {k: int(v) for k, v in (ln.split() for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip())}
        return data, None
    except (OSError, ValueError) as exc:
        return None, str(exc)


def _read_cpu_max(path):
    """-> ((quota_us, period_us), None) when bounded (numeric quota), else (None, why)."""
    try:
        parts = Path(path).read_text(encoding="utf-8").strip().split()
    except OSError as exc:
        return None, str(exc)
    if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit() and int(parts[0]) > 0 and int(parts[1]) > 0:
        return (int(parts[0]), int(parts[1])), None
    return None, "%s is %r (unbounded)" % (path, " ".join(parts))


def _slice_oom_kills(slice_cg):
    ev, _why = _read_kv(slice_cg + "/memory.events")
    if ev is None:
        return None
    return ev.get("oom_kill", 0) + ev.get("oom_group_kill", 0)


def _install_slice(slice_name):
    """Copy the shipped default slice unit into ~/.config/systemd/user when missing or changed."""
    if slice_name != SLICE:
        return None
    src = HERE / "systemd" / SLICE
    dst = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "systemd" / "user" / SLICE
    try:
        if src.is_file() and (not dst.is_file() or dst.read_bytes() != src.read_bytes()):
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
            subprocess.run(["systemctl", "--user", "daemon-reload"], timeout=time_budget.CALL_S,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    return None


def _scope_argv(slice_name, mem_max, cap_s, inner):
    seq = next(_SEQ)
    # budget: danger=if the publisher is SIGKILLed, systemd still reaps the scope after its backstop;
    # budget: evidence=cap_s is CHECK_CAP_S (6000 s) or the budget deadline; +60 s lets progress_guard win first
    runtime_s = max(60, int(cap_s) + 60)
    return [
        "systemd-run", "--user", "--scope", "--quiet", "--collect", "--expand-environment=no",
        "--slice=" + slice_name,
        "--unit=rm-door-check-%d-%d" % (os.getpid(), seq),
        "-p", "MemoryAccounting=yes",
        "-p", "MemoryMax=%d" % mem_max,
        "-p", "MemorySwapMax=0",
        "-p", "OOMPolicy=continue",
        "-p", "RuntimeMaxSec=%d" % runtime_s,
        "--", sys.executable, "-I", str(Path(__file__).resolve()), "--_child", slice_name, "--", *inner,
    ]


def _split_marker(err):
    """-> (stderr without the wrapper marker line, report dict or None)."""
    rep, keep = None, []
    for ln in err.splitlines(keepends=True):
        idx = ln.find(_MARKER)
        if idx >= 0:
            try:
                rep = json.loads(ln[idx + len(_MARKER):])
                if ln[:idx]:
                    keep.append(ln[:idx] + "\n")
            except ValueError:
                keep.append(ln)
        else:
            keep.append(ln)
    return "".join(keep), rep


def _disabled():
    return os.environ.get(NO_CGROUP_ENV, "").strip() not in ("", "0")


def target_slice():
    return os.environ.get(SLICE_ENV, "").strip() or SLICE


def probe(slice_name=None):
    """-> (info_dict, None) if a probe scope really lands inside a bounded slice (numeric memory.max and cpu.max),
    else (None, why). Fails closed."""
    if _disabled():
        return None, "%s set" % NO_CGROUP_ENV
    if not sys.platform.startswith("linux") or not Path("/sys/fs/cgroup/cgroup.controllers").exists():
        return None, "no Linux cgroup v2 here"
    if not shutil.which("systemd-run"):
        return None, "systemd-run unavailable"
    name = slice_name or target_slice()
    _install_slice(name)
    try:
        p = subprocess.run(_scope_argv(name, 256 << 20, 30, []), capture_output=True, text=True,
                           timeout=time_budget.CALL_S, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, "systemd-run probe failed (%s: %s)" % (type(exc).__name__, exc)
    _, rep = _split_marker(p.stderr)
    if not rep:
        return None, "probe scope did not report (rc %d: %s)" % (p.returncode, p.stderr.strip())
    if not rep.get("ok"):
        return None, "probe landed outside %s: %s" % (name, rep.get("placement"))
    slice_cg = "/sys/fs/cgroup" + rep["placement"].rsplit("/", 1)[0]
    mx, mx_why = _read_int(slice_cg + "/memory.max")
    if not mx:
        return None, "%s/memory.max unbounded (%s)" % (slice_cg, mx_why)
    cpu_max, cpu_why = _read_cpu_max(slice_cg + "/cpu.max")
    if cpu_max is None:
        return None, "%s/cpu.max unbounded (%s)" % (slice_cg, cpu_why)
    per_check = _parse_size(os.environ.get(MEMORY_MAX_ENV), PER_CHECK_MEMORY_MAX)
    return {
        "slice": name,
        "slice_cg": slice_cg,
        "slice_memory_max": mx,
        "per_check_memory_max": min(per_check, mx),
        "cpu_max": cpu_max,
    }, None


def reset_cache():
    with _CACHE_LOCK:
        _CACHE.clear()


def bounded_info():
    """Cached probe() keyed by slice/disable/memory env settings so env changes in tests re-probe cleanly."""
    key = (target_slice(), _disabled(), os.environ.get(MEMORY_MAX_ENV, "").strip())
    with _CACHE_LOCK:
        if key in _CACHE:
            return _CACHE[key]
    val = probe(key[0])
    with _CACHE_LOCK:
        _CACHE[key] = val
    return val


def _kill_cgroup(cg, slice_name):
    if cg and _in_slice(cg, slice_name):
        try:
            Path("/sys/fs/cgroup" + cg + "/cgroup.kill").write_text("1", encoding="ascii")
        except OSError:
            pass


def _fmt_bytes(n):
    if n is None:
        return "?"
    if n >= GiB:
        return "%.1f GiB" % (n / float(GiB))
    return "%.0f MiB" % (n / float(1 << 20))


def run(argv, info, cap_s, cwd=None, env=None, silence_s=progress_guard.SILENCE_S):
    """Run `argv` inside a transient scope under info['slice'] with progress_guard monitoring.
    -> (CompletedProcess, wrapper_report_or_None, oom_reason_or_None).
    When the scope or slice OOM-kills the check or its children, oom_reason names the containment cause so the
    caller reads the check as UNMEASURED (never red)."""
    slice_name = info["slice"]
    slice_cg = info["slice_cg"]
    mem_max = info["per_check_memory_max"]
    oom_before = _slice_oom_kills(slice_cg)
    scoped = _scope_argv(slice_name, mem_max, cap_s, argv)
    p = subprocess.Popen(scoped, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = progress_guard.communicate(p, silence_s=silence_s, cap_s=cap_s)
    except BaseException:
        cg, _why = _cgroup_of(p.pid)
        _kill_cgroup(cg, slice_name)
        progress_guard.kill_session(p)
        raise
    err_clean, rep = _split_marker(err)
    if rep is None and p.returncode and err_clean.lstrip().startswith(_REFUSED_PREFIX):
        # Transient scope start failed before the check ran: run once in place, never twice.
        plain = progress_guard.run(argv, cwd=cwd, env=env, silence_s=silence_s, cap_s=cap_s)
        return plain, None, None
    oom_why = None
    if rep is not None:
        kills = (rep.get("oom_kill") or 0) + (rep.get("oom_group_kill") or 0)
        if kills > 0:
            oom_why = ("contained by %s: killed by cgroup memory limit (oom_kill=%d, peak=%s, cap=%s)"
                       % (slice_name, kills, _fmt_bytes(rep.get("peak")), _fmt_bytes(rep.get("cap") or mem_max)))
    elif p.returncode in (137, -9):
        oom_after = _slice_oom_kills(slice_cg)
        if oom_before is not None and oom_after is not None and oom_after > oom_before:
            oom_why = ("contained by %s: killed by cgroup memory limit (slice oom_kill +%d, cap=%s)"
                       % (slice_name, oom_after - oom_before, _fmt_bytes(mem_max)))
    return subprocess.CompletedProcess(argv, p.returncode, out, err_clean), rep, oom_why


def _raise_oom_score_adj():
    """Raise the check's oom_score_adj (inherited by its children) so the OOM killer always prefers the check over the
    tiny reporting wrapper in the same scope."""
    try:
        Path("/proc/self/oom_score_adj").write_text("200", encoding="ascii")
    except OSError:
        pass


def _reap_other_procs(cg):
    """SIGKILL every surviving descendant in this scope except our own wrapper PID so no orphan holds a pipe open."""
    me = os.getpid()
    try:
        raw = Path("/sys/fs/cgroup" + cg + "/cgroup.procs").read_text(encoding="utf-8")
    except OSError:
        return
    for tok in raw.split():
        if tok.isdigit():
            pid = int(tok)
            if pid != me:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass


def _child_main(slice_name, argv):
    """Runs inside the check's transient scope (invoked with `python3 -I` so door_reads_hook does not record this
    wrapper while the child inherits the full environment)."""
    cg, _why = _cgroup_of("self")
    if not _in_slice(cg, slice_name):
        print(_MARKER + json.dumps({"ok": False, "placement": cg or ""}), file=sys.stderr, flush=True)
        return _PLACEMENT_RC
    if not argv:
        print(_MARKER + json.dumps({"ok": True, "placement": cg}), file=sys.stderr, flush=True)
        return 0
    proc = subprocess.Popen(argv, preexec_fn=_raise_oom_score_adj)
    rc = proc.wait()
    base = "/sys/fs/cgroup" + cg
    ev, _ev_why = _read_kv(base + "/memory.events")
    ev = ev or {}
    oom_kill = ev.get("oom_kill", 0)
    oom_group_kill = ev.get("oom_group_kill", 0)
    if oom_kill > 0 or oom_group_kill > 0:
        _reap_other_procs(cg)
    peak, _ = _read_int(base + "/memory.peak")
    cap, _ = _read_int(base + "/memory.max")
    rep = {
        "ok": True,
        "placement": cg,
        "oom_kill": oom_kill,
        "oom_group_kill": oom_group_kill,
        "max_events": ev.get("max", 0),
        "peak": peak,
        "cap": cap,
        "rc": rc,
    }
    print(_MARKER + json.dumps(rep), file=sys.stderr, flush=True)
    return rc if rc >= 0 else 128 - rc


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--_child" and sys.argv[3] == "--":
        sys.exit(_child_main(sys.argv[2], sys.argv[4:]))
    info, why = probe()
    print(json.dumps(info if info is not None else {"unbounded": why}, sort_keys=True))
    sys.exit(0 if info is not None else 1)
