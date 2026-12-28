#!/usr/bin/env python3
"""Run selftests and print an explicit N/N summary: `run_selftests.py --only <tests>`, or every unit test when no name is given.

VERDICTS (owner card 2026-10-08): every test is exactly one of PASS / FAIL / UNMEASURED / CRASH / SKIPPED, each reported
as N/N. GREEN iff FAIL + CRASH == 0. A test that prints the unmeasured phrase is UNMEASURED even at exit 0: it skipped
its own check, and the summary lists it loudly.

DEPLOYED TIER. A test tagged `# selftest-tier: deployed` in its first 40 lines reads the installed game (the Steam Mods
tree, vanilla Data), so its answer changes only after a deploy, a game update or a mod subscribe. A run with no --only
prints it SKIPPED; name it with --only to run it.

Discovery is `selftest*.py` (not `selftest_*.py`: that glob missed every file named plainly `selftest.py`) over SEARCH_ROOTS.

MEMORY PEN (SEAT_MEMORY_CLONES_DRIVES_1). Every test runs in its OWN transient scope inside `rm-harness.slice` (bounded, a
sibling of claude.slice, never inside the Claude seat that launched the run), with a per-test MemoryMax and no swap. A
16-worker in-seat fan-out repeatedly filled the seat's 10G cap and the kernel killed Claude itself. The runner FAILS
CLOSED: a probe must land under rm-harness.slice with a numeric memory.max, and every test's wrapper re-checks
/proc/self/cgroup before it runs the test. Without containment the run drops to ONE worker and says NOT CONTAINED.
Admission reads the slice's live memory (memory.current minus the inactive file cache), never a lock file or a counter,
which leaks on SIGKILL. harness_run.py runs the image judges' `claude -p` calls in the same pen.
"""
import argparse
import contextlib
import errno
import itertools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import progress_guard  # noqa: E402
import selftest_env  # noqa: E402

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

# RM_SELFTEST_REPO_ROOT exists for the runner's own fixture selftests only (a fake repo in scratch).
REPO_ROOT = Path(os.environ.get("RM_SELFTEST_REPO_ROOT") or Path(__file__).resolve().parents[3]).resolve()
# One hang guard for every test, never a speed bar: its danger, evidence and value are the LIMITS entry of
# design/specs/2026-11-22-selftest-deadline/boundary.md. Speed is not this: --slowest names the slow tests.
# It is the backstop for a test that spins: a test that does nothing ends sooner (progress_guard.SILENCE_S).
# budget: danger=a test in an endless loop holds a worker, and the run, with no end; evidence=the page's LIMITS entry;
# budget: longest=599s (selftest_maturation_autonomy.py PASS at load 45, 2026-11-24)
PER_TEST_TIMEOUT_S = 6000
# A test that is slower than that declares a higher deadline in its first 40 lines, e.g.
#   # selftest-timeout: 9000
# A tag only raises the deadline; one at or below the default has no effect.
_TIMEOUT_TAG = re.compile(r"^#\s*selftest-timeout:\s*(\d+)", re.M)
_TIER_TAG = re.compile(r"^#\s*selftest-tier:\s*deployed", re.M)


def _head(path: Path) -> str:
    with path.open(encoding="utf-8", errors="replace") as header:
        return "".join(itertools.islice(header, 40))


def per_test_timeout(path: Path) -> int:
    try:
        head = _head(path)
    except OSError:
        return PER_TEST_TIMEOUT_S
    m = _TIMEOUT_TAG.search(head)
    return max(PER_TEST_TIMEOUT_S, int(m.group(1))) if m else PER_TEST_TIMEOUT_S
# The phrase a child prints when it could not run at all (a toolchain this
# machine lacks, a game that is not up) rather than when something is wrong,
# and the exit status that says the same to the door and the tip check: one
# home, unmeasured_exit.py (grep the phrase before changing it).
from unmeasured_exit import UNMEASURED_PHRASE, could_not_look  # noqa: E402
_FAIL_WORD = re.compile(r"(?<![A-Za-z0-9_])FAIL")
SEQUENTIAL_ISOLATED = {"selftest_render.py"}
# Tests that load the large def dump: each passes alone but several at once (plus the
# 16-worker pool) get SIGKILLed by the OOM killer with no output (SELFTEST_RUNNER_SILENT_OOM_1).
# Serializing them among themselves was measured NOT enough (the Utinni one still died at ~17 s beside the
# 16-worker pool) IN A SEAT. Contained in rm-harness.slice they run one at a time in a lane beside the
# admission-gated pool (peaks 2.1-4.4 GB, 2026-10-08); uncontained they run after it, alone.
MEMORY_HEAVY = {"selftest_starwarspatches_semantics.py", "selftest_utinnipatches_dump.py",
                "selftest_mandrakepatches.py"}
# Tests that drive dotnet.exe (a Windows-side build + run). Several at once starve each other:
# the 2026-10-31 nightly had 12 of them CRASH [timeout] under 6 workers, some even past their
# 600/720 s tags, while sun_heat alone takes 111 s. They run ONE at a time (a lane beside the
# rest of the pool), so each gets the machine's dotnet to itself and the timeout means what it says.
DOTNET_LANE = {"selftest_atmosphericbase_kernel.py", "selftest_flowworks_kernel_oracle.py",
               "selftest_empire_ladder.py", "selftest_emitter_field.py", "selftest_flowworks_stock.py",
               "selftest_flowworks_trench_cover.py", "selftest_gimmesomeslack.py", "selftest_pit_lip_cover.py",
               "selftest_property_fabric.py", "selftest_reclamation_trigger.py",
               "selftest_seashores.py", "selftest_south_draws_front_scenarios.py", "selftest_stun_scaling.py", "selftest_sun_heat.py",
               "selftest_gss_mast_behind_tall_south_picture.py",  # compiles the SouthDrawsFront kernel probe (net8)
               "selftest_swim_shore_reach.py", "selftest_track_grid.py", "selftest_wasterun_kernel.py",
               # SELFTEST_FIX_SIX_TIMEOUTS_AT_240S: 4 s / 122 s / 22 s alone, CRASH [timeout] beside the lane
               # (coldstorage and spire build C#; vexxith runs flowworks_stock and the Cauldron fuzz).
               "selftest_coldstorage.py", "selftest_vexxith_uses.py", "selftest_spire_one_building.py"}


def _lane_of(path: Path):
    """The serial lane a test belongs to, or None."""
    if path.name in MEMORY_HEAVY:
        return "heavy"
    return "dotnet" if path.name in DOTNET_LANE else None


# Contained worker count. MEASURED 2026-10-08 from a BENCH seat: 338 tests, 6 workers 298 s,
# 8 workers 307 s (the one-at-a-time heavy lane and modcheck's ~106 s are the pole, not width).
# Outside the slice it is ALWAYS 1: the seat's 10G must hold Claude, not a test fan-out.
DEFAULT_WORKERS = 6

HARNESS_SLICE = "rm-harness.slice"
GiB = 1 << 30
CAP, CAP_HEAVY = 6 * GiB, 10 * GiB      # a one-at-a-time test gets nearly the whole pen
EST, EST_HEAVY = 1 * GiB, 6 * GiB       # what admission reserves (most use <100 MB; single heavy tests reach 5.1 GB)
HEADROOM = 2 * GiB          # admit only while projected use <= slice max - this
_MARKER = "@@RM_HARNESS "   # the wrapper's one-line JSON report on stderr
_PLACEMENT_RC = 97          # wrapper refused: not under rm-harness.slice
SEARCH_ROOTS = ("src", ".claude/hooks", "skills", "infrastructure/stevedesktop")
SELFTEST_GLOB = "selftest*.py"

RIMLUA_PY = Path.home() / ".local/venvs/rimlua/bin/python"
# a hard-edged sprite: the semi-transparent case proves nothing against soft art (Pyrinth_a.png, redrawn with soft
# alpha, failed it every night from 2026-11-04). The selftest's own no-argument default is the same file.
SPRITE_REFERENCE = "src/RimMandrake/CrackedLands/Textures/Things/Item/RM_ZennaqFilament.png"

# Selftests that cannot run as bare `python3 <file>` from the repo root: rel path (to the TESTED checkout) ->
# argv builder(root) -> (argv, cwd), `root` being the checkout the test lives in (review AD1: an isolated checkout's
# test must build and read that checkout, never this instrument clone). A missing prerequisite is a visible FAIL.
def _rimplace(root=None):
    root = Path(root or REPO_ROOT)
    python = str(RIMLUA_PY) if RIMLUA_PY.is_file() else sys.executable
    return [python, str(root / "src/RimMandrake/Utils/rimplace/selftest.py")], root


def _sprite(root=None):
    root = Path(root or REPO_ROOT)
    ref = root / SPRITE_REFERENCE
    if not ref.exists():
        raise FileNotFoundError(f"committed reference PNG missing: {ref}")
    return [sys.executable, str(root / "skills/generating-rimworld-sprites/scripts/selftest.py"),
            "--reference", str(ref)], root


SPECIAL_INVOCATIONS = {
    "src/RimMandrake/Utils/rimplace/selftest.py": _rimplace,
    "skills/generating-rimworld-sprites/scripts/selftest.py": _sprite,
}


def _only_names(entries: list[str]) -> list[str]:
    """--only entries, split on commas: a,b means a b. An entry that is a real file stays whole."""
    return [n for e in entries for n in ([e] if _is_file(e) else e.split(",")) if n]


def _is_file(entry: str) -> bool:
    """Is this --only entry one real file? A comma list too long to be a name (ENAMETOOLONG) is plainly not a file; any
    other reason the question could not be asked (a loop, a parent we may not read) refuses by name and errno, and is
    never read as "not a file" (which would split a real path into nonsense names)."""
    try:
        return Path(entry).is_file()
    except OSError as err:
        if err.errno == errno.ENAMETOOLONG and "," in entry:
            return False
        sys.exit("--only %.80r: could not tell whether it is a file (%s, errno %s)" % (entry, err.strerror, err.errno))


def _only_path(name: str, tests: list[Path]) -> Path:
    """An --only entry as a path. A bare stem (selftest_foo, or foo as an item's verify line says it) means the one
    discovered test of that name; none, or two, stays the missing path it is, so main() refuses it by name."""
    path = Path(name)
    if len(path.parts) == 1 and not path.is_file():
        hits = [t for t in tests if t.stem in (name, "selftest_" + name) or t.name == name]
        if len(hits) == 1:
            return hits[0].resolve()
    return path.resolve()


def find_selftests() -> list[Path]:
    return sorted({p for root in SEARCH_ROOTS for p in (REPO_ROOT / root).rglob(SELFTEST_GLOB)})


# --- the memory pen ---------------------------------------------------------------
# _HARNESS is None when uncontained (fallback / Mac / selftest fixtures), else a dict:
# {"slice_cg": "/sys/fs/cgroup/.../rm.slice/rm-harness.slice", "max": bytes}.
_HARNESS = None
_RUNNING: dict = {}          # Popen pid -> (estimate bytes) for tests in flight
# The scope unit names' counter, read ONCE per use: next() is atomic, so two pool threads never share a unit name
# (a duplicate unit -> systemd-run refuses -> CRASH).
_SEQ = itertools.count(1)


def _rel(path: Path, root=None) -> str:
    try:
        return Path(path).relative_to(root or REPO_ROOT).as_posix()
    except ValueError:  # a fixture outside the repo (selftest_run_selftests.py)
        return ""


def _test_root(path) -> Path:
    """The checkout a test runs FROM (its cwd, and the root its special invocation is built for): REPO_ROOT for a test
    inside it, else the git toplevel holding the test -- a private checkout runs this clone's
    runner over ITS files (review AD1), and a test using relative paths must read and build that tree. A path in no
    clone at all (a scratch fixture) keeps REPO_ROOT."""
    p = Path(path).resolve()
    root = REPO_ROOT.resolve()
    if p == root or root in p.parents:
        return REPO_ROOT
    try:
        r = subprocess.run(["git", "-C", str(p.parent), "rev-parse", "--show-toplevel"], capture_output=True,
                           text=True, timeout=30, env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
    except (OSError, subprocess.SubprocessError):
        return REPO_ROOT
    top = r.stdout.strip()
    return Path(top) if r.returncode == 0 and top else REPO_ROOT


def _read_int(p: str):
    try:
        v = open(p).read().strip()
        return int(v) if v.isdigit() else None
    except OSError:
        return None


def _kv(p: str) -> dict:
    try:
        return {k: int(v) for k, v in (ln.split() for ln in open(p) if ln.strip())}
    except (OSError, ValueError):
        return {}


def _cgroup_of(pid) -> str:
    """The unified-hierarchy cgroup path of pid, or '' if unreadable."""
    try:
        for ln in open(f"/proc/{pid}/cgroup"):
            if ln.startswith("0::"):
                return ln[3:].strip()
    except OSError:
        pass
    return ""


def _in_harness(cg: str) -> bool:
    return f"/{HARNESS_SLICE}/" in cg + "/"


def _harness_child(argv: list) -> int:
    """Runs INSIDE a test's scope: refuse unless placed in the pen, run the test, then
    report the scope's own memory.events/peak on stderr so the runner can tell a cap kill
    from a failure. The scope dies with us, so this is the only moment that can be read."""
    cg = _cgroup_of("self")
    if not _in_harness(cg):
        print(_MARKER + json.dumps({"placement": cg, "ok": False}), file=sys.stderr, flush=True)
        return _PLACEMENT_RC
    rc = subprocess.call(argv) if argv else 0
    base = "/sys/fs/cgroup" + cg
    ev = _kv(base + "/memory.events")
    rep = {"ok": True, "placement": cg, "oom_kill": ev.get("oom_kill"),
           "max_events": ev.get("max", 0), "peak": _read_int(base + "/memory.peak"),
           "cap": _read_int(base + "/memory.max"), "rc": rc}
    print(_MARKER + json.dumps(rep), file=sys.stderr, flush=True)
    return rc if rc >= 0 else 128 - rc


def _split_marker(err: str):
    """(stderr without the wrapper's line, its report dict or None)."""
    rep, keep = None, []
    for ln in err.splitlines(keepends=True):
        i = ln.find(_MARKER)    # not only at line start: a test's unterminated stderr line precedes the report
        if i >= 0:
            try:
                rep = json.loads(ln[i + len(_MARKER):])
                if ln[:i]:
                    keep.append(ln[:i] + "\n")
            except ValueError:
                keep.append(ln)
        else:
            keep.append(ln)
    return "".join(keep), rep


def _install_slice() -> None:
    src = Path(__file__).resolve().parent / "systemd" / HARNESS_SLICE   # the one home of unit texts
    dst = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "systemd/user" / HARNESS_SLICE
    try:
        if src.is_file() and (not dst.is_file() or dst.read_bytes() != src.read_bytes()):
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
            subprocess.run(["systemctl", "--user", "daemon-reload"], timeout=30,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        pass  # the probe below decides; a failed install just means NOT CONTAINED


def _scope_argv(cap: int, timeout: int, inner: list) -> list:
    seq = next(_SEQ)
    return ["systemd-run", "--user", "--scope", "--quiet", f"--slice={HARNESS_SLICE}",
            f"--unit=rm-harness-{os.getpid()}-{seq}",
            "-p", "MemoryAccounting=yes", "-p", f"MemoryMax={cap}", "-p", "MemorySwapMax=0",
            # continue: an OOM kill of the test must not stop the scope and take the
            # wrapper (our only reporter) with it. RuntimeMaxSec: if this runner is
            # SIGKILLed, systemd still reaps the orphan at its timeout.
            "-p", "OOMPolicy=continue", "-p", f"RuntimeMaxSec={timeout + 60}",
            "--", sys.executable, str(Path(__file__).resolve()), "--_harness-child", "--", *inner]


def probe_harness():
    """Return (harness dict, None) if a scope really lands in a BOUNDED rm-harness.slice,
    else (None, why). Fails closed: anything unexpected is a reason, not a guess."""
    if os.environ.get("RM_SELFTEST_NO_HARNESS"):
        return None, "RM_SELFTEST_NO_HARNESS set"
    if not Path("/sys/fs/cgroup/cgroup.controllers").exists():
        return None, "no cgroup v2 here"
    _install_slice()
    try:
        # budget: danger=a hung systemd-run holds the runner before its first test; never reached in the 14 days to 2026-11-24;
        # budget: no record of its run
        p = subprocess.run(_scope_argv(256 << 20, 30, []), capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        return None, f"systemd-run unavailable ({type(exc).__name__}: {exc})"
    _, rep = _split_marker(p.stderr)
    if not rep:
        return None, f"probe scope did not start (rc {p.returncode}: {p.stderr.strip()})"
    if not rep.get("ok"):
        return None, f"probe landed OUTSIDE {HARNESS_SLICE}: {rep.get('placement')}"
    slice_cg = "/sys/fs/cgroup" + rep["placement"].rsplit("/", 1)[0]
    mx = _read_int(slice_cg + "/memory.max")
    if not mx:
        return None, f"{slice_cg}/memory.max is not a number — the slice is UNBOUNDED"
    return {"slice_cg": slice_cg, "max": mx}, None


def _slice_in_use() -> int | None:
    """Live working set of the whole pen (ours AND any other runner's): memory.current
    minus inactive file cache, which the kernel reclaims before it OOM-kills."""
    cur = _read_int(_HARNESS["slice_cg"] + "/memory.current")
    if cur is None:
        return None
    return max(0, cur - _kv(_HARNESS["slice_cg"] + "/memory.stat").get("inactive_file", 0))


def admit(est: int) -> bool:
    """Room for one more test of size est? Always yes when nothing of ours is running."""
    if not _RUNNING:
        return True
    pending = 0
    for pid, e in list(_RUNNING.items()):
        cg = _cgroup_of(pid)
        cur = _read_int(f"/sys/fs/cgroup{cg}/memory.current") if cg else None
        pending += max(0, e - (cur or 0))  # reserved but not yet touched
    # Take the slice reading after reservations so it includes memory used while we read them.
    in_use = _slice_in_use()
    return in_use is not None and in_use + pending + est <= _HARNESS["max"] - HEADROOM


def _run_capped(path: Path, timeout: int, cap: int = 0, est: int = 0, env=None):
    """subprocess.run, but a timeout kills the child's whole scope / PROCESS GROUP.

    Plain subprocess.run(timeout=) kills only the direct child; a grandchild (a grep,
    a dotnet, a nested python) keeps the stdout pipe open and communicate() then blocks
    until IT exits -- so a "240 s" timeout could silently take far longer.
    Returns (CompletedProcess, wrapper report or None).
    """
    root = _test_root(path)
    special = SPECIAL_INVOCATIONS.get(_rel(path, root))
    argv, cwd = special(root) if special else ([sys.executable, str(path)], root)
    if _HARNESS:
        argv = _scope_argv(cap, timeout, argv)
    p = subprocess.Popen(argv, cwd=cwd, text=True, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         start_new_session=True)
    _RUNNING[p.pid] = est
    try:
        out, err = progress_guard.communicate(p, cap_s=timeout)
    except subprocess.TimeoutExpired:
        cg = _cgroup_of(p.pid)
        if _HARNESS and _in_harness(cg):
            try:
                Path(f"/sys/fs/cgroup{cg}/cgroup.kill").write_text("1")
            except OSError:
                pass
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            pass
        try:
            # Bounded: a descendant that escaped the group can still hold the pipe, and an
            # unbounded communicate() here hung the whole runner (audit §7).
            # budget: danger=a descendant that escaped the group holds the pipe, and the whole runner (audit 7); ends no work:
            # budget: the test has ended; its pipe is closed and its result stands
            p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            for f in (p.stdout, p.stderr):
                try:
                    f.close()
                except OSError:
                    pass
        raise
    finally:
        _RUNNING.pop(p.pid, None)
    err, rep = _split_marker(err)
    return subprocess.CompletedProcess(p.args, p.returncode, out, err), rep


# --- verdicts ------------------------------------------------------------------------
# Every result is exactly ONE of these. A run is green only if FAIL + CRASH == 0 (and
# nothing was dropped); UNMEASURED never fails a run but is always listed by name, and
# is never a PASS — a check that could not run proved nothing (owner card 2026-10-08).
#   PASS        exit 0, the unmeasured phrase never printed, no cap kill
#   FAIL        the test ran to a verdict and the verdict is failure
#   UNMEASURED  the test printed UNMEASURED_PHRASE (at ANY exit code) and no FAIL line, or
#               printed it and exited unmeasured_exit.UNMEASURED_RC (FAIL lines or not)
#   CRASH       no verdict was reached: signal death, memory-cap kill, an
#               uncaught non-assertion exception, or a harness error/refusal. The
#               reason is the detail's first line (CRASH_REASONS).
#   SKIPPED     not run: excluded by name, outside the selected tier, or reused from
#               an evidence record (step 4) — always printed with its reason.
STATES = ("PASS", "FAIL", "UNMEASURED", "CRASH", "SKIPPED")
# The last traceback in the output ends in "<ExcType>: msg" or a bare "<ExcType>".
_EXC_LINE = re.compile(r"^(?:[\w.]+\.)?(\w+(?:Error|Exception|Interrupt|Exit|Warning)|KeyboardInterrupt)\b(?::|$)", re.M)


def _signal_code(rc: int) -> bool:
    """128+N for a real signal N: a shell's (or the pen wrapper's) report of a signal death."""
    import signal
    try:
        return 128 < rc <= 192 and bool(signal.Signals(rc - 128))
    except ValueError:
        return False


def classify(rc: int, out: str, rep=None, cap: int = 0) -> tuple[str, str]:
    """(state, reason) for a finished child. Pure: no I/O, so the runner's own selftest
    can pin every branch. `out` is stdout+stderr; `rep` the memory-pen wrapper report."""
    if rep is not None and rep.get("oom_kill"):
        return "CRASH", (f"memory cap: oom_kill={rep['oom_kill']} in its scope, peak "
                         f"{(rep.get('peak') or 0) / GiB:.2f} GiB, cap {(rep.get('cap') or cap) / GiB:.2f} GiB, rc {rc}")
    wrapped = rep.get("rc") if rep is not None else None     # the test's own rc, as the memory-pen wrapper saw it
    if isinstance(wrapped, int) and wrapped < 0 and rc >= 0:
        rc = wrapped                    # the wrapper turned a signal death into 128+N: read the death, not the code
    if rc < 0 or _signal_code(rc):
        # A signal death is never a verdict — not even when the child had already
        # printed the unmeasured phrase (it used to fall through into UNMEASURED).
        # 128+N for any real signal (SIGABRT 134, SIGKILL 137, SIGPIPE 141, SIGTERM 143 …): the same deaths, reported.
        sig = -rc if rc < 0 else rc - 128
        return "CRASH", (f"signal {sig} (rc={rc}) - SIGKILL(9) is almost always the OOM killer; "
                         "rerun this test alone before believing it is a real failure")
    # rc != 0: the old guard, unchanged — any FAIL in the output means the non-zero exit
    # may be a real failure, so the phrase may not launder it. rc == 0: nothing claimed a
    # failure, so the phrase alone decides.
    # FAIL as a word start, never inside an identifier: a path such as
    # .../NIGHTLY_REDS_FIX_REMAINING_REAL_FAILS/... once turned an UNMEASURED test into FAIL.
    # The could-not-look exit (unmeasured_exit.py): the child itself says it ran no check to a verdict, so an "ok" line
    # that names the word FAIL does not turn it red (selftest_game_version_guard.py, 2026-12-15).
    if could_not_look(rc, out):
        return "UNMEASURED", "exited with the could-not-look status and printed the unmeasured phrase"
    if UNMEASURED_PHRASE in out and (rc == 0 or not _FAIL_WORD.search(out)):
        # Exit code is NOT consulted: a test that prints the phrase and exits 0 skipped
        # the very check it exists for, so it is not a pass (selftest_deployed_biome_refs.py
        # did exactly that). The FAIL guard keeps an unmeasured sub-check from masking a
        # genuine failure in the same output.
        return "UNMEASURED", "printed the unmeasured phrase" + (" and exited 0" if rc == 0 else f" (rc {rc})")
    if rc == 0:
        if rep is not None and rep.get("oom_kill", 0) is None:
            return "CRASH", "harness error: could not read oom_kill from memory.events"
        return "PASS", ""
    tb = out.rfind("Traceback (most recent call last)")
    if tb >= 0:
        m = None
        for m in _EXC_LINE.finditer(out[tb:]):
            pass
        exc = m.group(1) if m else "?"
        if exc not in ("AssertionError", "SystemExit"):
            return "CRASH", f"uncaught {exc} (rc {rc}) - the test died before reaching a verdict"
    return "FAIL", f"rc {rc}"


def _own_tmp(env) -> tuple[dict, str]:
    """(env, dir): a clean environment with a TMPDIR and scratch stores of the test's own. Selftests mkdtemp at import
    and never remove it: 65,000 dirs stood under ~/.seat-tmp on 2026-11-01. "" = could not make one; the test still
    runs with inherited RM_ variables dropped."""
    try:
        tdir = tempfile.mkdtemp(prefix="selftest_run_")
    except OSError:
        return selftest_env.clean_env(env, None, extra={"RM_UNDER_SELFTEST": "1"}), ""
    return selftest_env.clean_env(env, tdir, extra={"RM_UNDER_SELFTEST": "1"}), tdir


def _drop_tmp(tdir: str) -> None:
    if not tdir:
        return
    shutil.rmtree(tdir, ignore_errors=True)
    if os.path.lexists(tdir):               # a test that chmods its fixtures read-only
        subprocess.run(["chmod", "-R", "u+rwx", tdir], capture_output=True)
        shutil.rmtree(tdir, ignore_errors=True)


# WSL interop can drop the launch of a Windows exe under load ("UtilAcceptVsock: accept4 failed 110"), and the test reads
# that as its own failure: nothing was measured. Such a red alone runs again, whole; only a real PASS turns it green, and
# the summary counts them so a rising rate stays visible (NIGHTLY_COP_FIX_RED_HMGHDI_RQAA).
INTEROP_DROP, INTEROP_RERUNS, INTEROP_WAIT_S = "UtilAcceptVsock", 2, 15
_INTEROP_RERUN: dict = {}


def run_one(path: Path, cap: int = 0, est: int = 0, env=None) -> tuple[Path, str, float, str]:
    """(path, state, seconds, detail). detail's first line is the reason for any non-PASS."""
    for attempt in range(INTEROP_RERUNS + 1):
        use, tdir = _own_tmp(env)
        try:
            r = _run_one_in(path, cap, est, use)
        finally:
            _drop_tmp(tdir)
        if r[1] == "PASS" or INTEROP_DROP not in r[3] or attempt == INTEROP_RERUNS:
            return r
        _INTEROP_RERUN[_rel(path)] = attempt + 1
        time.sleep(INTEROP_WAIT_S)


def _run_one_in(path: Path, cap: int = 0, est: int = 0, env=None) -> tuple[Path, str, float, str]:
    start = time.monotonic()
    try:
        proc, rep = _run_capped(path, per_test_timeout(path), cap, est, env)
        elapsed = time.monotonic() - start
        out = proc.stdout + proc.stderr
        tail = out.strip().splitlines()[-40:]
        if _HARNESS:
            if not rep:
                return path, "CRASH", elapsed, ("harness error: contained run gave no wrapper report (rc "
                                                f"{proc.returncode}): {proc.stderr.strip()}")
            if not rep.get("ok"):
                return path, "CRASH", elapsed, (f"harness refused to run it: landed in {rep.get('placement')}, "
                                                f"not {HARNESS_SLICE}")
        state, why = classify(proc.returncode, out, rep if _HARNESS else None, cap)
        if state == "PASS":
            return path, "PASS", elapsed, ("" if out.strip() else "silent: printed nothing at all")
        shown = tail[-20 if state == "CRASH" else -40:]
        # A FAIL above the tail is the only record of what failed; after the tail, so known_reds' first error is unmoved.
        cut = out.strip().splitlines()[:-len(shown)]
        lost = [ln.strip() for ln in cut if ln.lstrip().startswith("FAIL")][:10]
        return path, state, elapsed, "\n".join([why] + shown + lost)
    except subprocess.TimeoutExpired as exc:
        elapsed = time.monotonic() - start
        # out of time is not a verdict: it never reads FAIL, and never turns the run red as a CRASH does
        return path, "UNMEASURED", elapsed, f"deadline: {exc}"
    except Exception as exc:  # harness-side failure: OSError, ENOMEM, bad interpreter
        # Never let this escape into as_completed — one raised future would abort the
        # whole loop and print NO summary at all, which is the truncation this file
        # exists to prevent. Report it as a named non-PASS instead.
        elapsed = time.monotonic() - start
        return path, "CRASH", elapsed, f"harness error: {type(exc).__name__}: {exc}"


_IMPORT_DIRS = ("src/RimMandrake/Utils", "src/RimMandrake/rimflow")
_PY_PATH_RE = re.compile(r"""["']([\w./-]+\.py)["']""")


_DIRECT: dict = {}       # memo: .py file -> the repo .py files it imports or names (one parse per file per run)


def _direct_deps(f: Path, root: Path, missing=(), *, strict=False) -> set:
    key = f, root, strict, frozenset(missing)       # the answer reads `missing`: a key without it could not be kept for it
    if key in _DIRECT:
        return _DIRECT[key]
    import ast
    deps = set()
    try:
        src = f.read_text(errors="replace")
        tree = ast.parse(src)
    except (OSError, SyntaxError, ValueError):
        if strict:
            raise
        _DIRECT[key] = deps
        return deps
    names, rel_cands = set(), []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.level:      # `from . import helper`, `from ..pkg import x`
            base = f.parents[n.level - 1] if n.level - 1 < len(f.parents) else None
            if base is not None:
                mod = base.joinpath(*n.module.split(".")) if n.module else base
                if n.module:                                    # from .a.b import x runs a/__init__ first
                    mp = n.module.split(".")
                    rel_cands += [base.joinpath(*mp[:i]) / "__init__.py" for i in range(1, len(mp))]
                rel_cands.append(mod.with_suffix(".py") if n.module else mod / "__init__.py")
                rel_cands.append(mod / "__init__.py")
                for a in n.names:
                    rel_cands += [mod / (a.name + ".py"), mod / a.name / "__init__.py"]
        elif isinstance(n, ast.ImportFrom) and n.module:
            names.add(n.module)
            names |= {"%s.%s" % (n.module, a.name) for a in n.names}
    dirs = [f.parent, f.parent.parent] + [root / d for d in _IMPORT_DIRS]
    cands = list(rel_cands)
    for nm in names:
        parts = nm.split(".")
        rel = Path(*parts)
        for d in dirs:
            cands += [d / (str(rel) + ".py"), d / rel / "__init__.py"]
            cands += [d.joinpath(*parts[:i]) / "__init__.py" for i in range(1, len(parts))]   # pkg/__init__ of pkg.child
    for m in _PY_PATH_RE.findall(src):
        cands += [root / m, f.parent / m]
    for c in cands:
        try:
            c = c.resolve()
        except OSError:
            continue
        if c.suffix == ".py" and c.is_relative_to(root) and (c.is_file() or c.relative_to(root).as_posix() in missing):
            deps.add(c)
    _DIRECT[key] = deps
    return deps


# A launched run's own account pick: detached_helper reads it from os.environ, so a suite started inside a detached run
# handed it to every test, and a test's local launch was refused "live account UNMEASURED is not the picked account
# steven" (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_NINE). The suite's children start without it.
LAUNCH_PICK_VARS = ("RM_PICKED_ACCOUNT", "RM_RUN_ACCOUNT")


@contextlib.contextmanager
def launch_pick_cleared():
    """os.environ without LAUNCH_PICK_VARS while the suite runs; each comes back after."""
    was = {k: os.environ.pop(k) for k in LAUNCH_PICK_VARS if k in os.environ}
    try:
        yield
    finally:
        os.environ.update(was)


def _parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help="forced to 1 when NOT CONTAINED")
    ap.add_argument("--only", nargs="+", action="extend", metavar="PATH",
                    help="run just these selftests (paths or names; spaces or commas; a repeated --only adds its paths)")
    return ap


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    nested = bool(os.environ.get("RM_SELFTEST_NESTED"))
    if not nested and not os.environ.get("RM_SELFTEST_SKIP_DISK_GUARD"):
        tmp = os.environ.get("TMPDIR", "/tmp")
        free = shutil.disk_usage(tmp).free
        if free < 2 * 1024 ** 3:      # 2026-11-02: a full 18G /tmp tmpfs turned ~43 tests into OSError ENOSPC crashes/fails
            print(f"REFUSED: {tmp} has only {free / 1024 ** 2:.0f} MB free (<2 GB); every test that writes a fixture would "
                  f"die ENOSPC and read as a false RED. Clear agent scratch (du -sm {tmp}/* | sort -rn | head) and rerun; "
                  "RM_SELFTEST_SKIP_DISK_GUARD=1 overrides.", file=sys.stderr)
            return 2
    set_env = {"RM_UNDER_SELFTEST": "1",        # rimflow/test_process.py: every mod test child is a test process
               "RM_SELFTEST_NESTED": "1"}
    # tests of one run share derived indexes here (lint_modpack_defs); the prefix is the scratch reaper's, for a killed run
    cache = None if os.environ.get("RM_SELFTEST_CACHE_DIR") else tempfile.mkdtemp(prefix="selftest_run_cache_")
    if cache:
        set_env["RM_SELFTEST_CACHE_DIR"] = cache
    was = {k: os.environ.get(k) for k in set_env}
    os.environ.update(set_env)
    try:
        with launch_pick_cleared():
            return _suite(args)
    finally:
        for k, v in was.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        if cache:
            shutil.rmtree(cache, ignore_errors=True)


def _select(only):
    """-> (tests to run, [(deployed test, "SKIPPED", 0.0, why)]); a string is the refusal."""
    tests = find_selftests()
    if only is None:
        off = [t for t in tests if _TIER_TAG.search(_head(t))]
        return ([t for t in tests if t not in off],
                [(t, "SKIPPED", 0.0, "reads the installed game: name it with --only after a deploy or a game update")
                 for t in off]) if tests else f"no {SELFTEST_GLOB} found under {', '.join(SEARCH_ROOTS)}"
    want = {_only_path(o, tests) for o in _only_names(only)}
    if not want:                    # `--only "$empty"` or `--only ,`: naming nothing is not a green 0/0
        return "--only names no test (an empty selection)"
    absent = sorted(str(w) for w in want if not w.is_file())
    if absent:
        return "--only names no such file: " + ", ".join(absent)
    return sorted(want), []         # a file outside discovery (a planted fixture) is run when named


def _suite(args) -> int:
    global _HARNESS
    picked = _select(args.only)
    if isinstance(picked, str):
        print(picked)
        return 1
    tests, skipped = picked
    _HARNESS, why_not = probe_harness()
    workers = args.workers if _HARNESS else 1
    note = (f"contained in {HARNESS_SLICE} (max {_HARNESS['max'] / GiB:.0f}G), {workers} workers" if _HARNESS else
            f"NOT CONTAINED ({why_not}) — ran in the caller's cgroup with 1 worker")
    print(note, file=sys.stderr, flush=True)
    results, total, start = [], len(tests), time.monotonic()

    def progress(r):        # a live line per finished test, so a long run is never silent
        results.append(r)
        print(f"[{len(results)}/{total}] {r[1]:10s} {r[2]:6.1f}s  {_show(r[0])}", file=sys.stderr, flush=True)

    # SEQUENTIAL_ISOLATED is about CPU timing, so it runs alone at the end; uncontained, the memory-heavy ones do too.
    alone = SEQUENTIAL_ISOLATED | (set() if _HARNESS else MEMORY_HEAVY)
    queue = [t for t in tests if t.name not in alone]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        inflight, lane = set(), {}
        while queue or inflight:
            while queue and len(inflight) < workers:
                busy = {lane[f] for f in inflight} - {None}
                pick = next((t for t in queue if _lane_of(t) not in busy and
                             (not _HARNESS or admit(_size(t)[1]))), None)
                if pick is None:
                    break
                queue.remove(pick)
                fut = pool.submit(run_one, pick, *_size(pick))
                lane[fut] = _lane_of(pick)
                inflight.add(fut)
                time.sleep(0.05)  # let the scope register before the next admit() reads
            # budget: danger=the runner reads the memory only when a test ends; ends no work: a poll; the loop waits again
            done, inflight = wait(inflight, timeout=1.0, return_when=FIRST_COMPLETED)
            for fut in done:
                progress(fut.result())
    for t in tests:
        if t.name in alone:
            progress(run_one(t, *_size(t)))
    return report(results, skipped, total + len(skipped), time.monotonic() - start, note)


def _size(path):
    """(memory cap, admission estimate) for one test."""
    heavy = path.name in MEMORY_HEAVY or path.name in SEQUENTIAL_ISOLATED
    return (min(CAP_HEAVY, _HARNESS["max"]) if _HARNESS else 0, EST_HEAVY) if heavy else (CAP, EST)


def _show(p: Path) -> str:
    try:
        return str(p.relative_to(REPO_ROOT))
    except ValueError:
        return str(p)


def report(results, skipped, discovered, wall_elapsed, contain_note) -> int:
    """Print every result and the per-state N/N; return the exit code. Green iff
    FAIL + CRASH == 0 and every discovered test is accounted for."""
    allr = sorted(results + skipped, key=lambda r: str(r[0]))
    by = {s: [r for r in allr if r[1] == s] for s in STATES}
    for path, status, elapsed, detail in allr:
        if status == "SKIPPED":
            print(f"{status:10s} {'':6s}   {_show(path)}  — {detail}")
            continue
        print(f"{status:10s} {elapsed:6.1f}s  {_show(path)}")
        if status != "PASS" and detail:
            for line in detail.splitlines():
                print(f"             {line}")

    # Denominator is what was DISCOVERED, not what came back — so a dropped result
    # shrinks every numerator and shows, instead of shrinking both and reading green.
    n = discovered
    counts = "  ".join(f"{s} {len(by[s])}/{n}" for s in STATES)
    green = not by["FAIL"] and not by["CRASH"] and len(allr) == n
    print(f"\n{counts}  (wall {wall_elapsed:.1f}s) — {contain_note}")
    silent = [r for r in by["PASS"] if r[3].startswith("silent")]
    if silent:
        print(f"SILENT PASS ({len(silent)}) — exited 0 printing NOTHING; check each is a real test: "
              + ", ".join(_show(p) for p, *_ in silent))
    if by["UNMEASURED"]:
        print(f"🔴 UNMEASURED ({len(by['UNMEASURED'])}/{n}) — did NOT run their check; not failures, "
              "and NOT passes: " + ", ".join(_show(p) for p, *_ in by["UNMEASURED"]))
    if by["CRASH"]:
        print(f"CRASH ({len(by['CRASH'])}/{n}) — reached no verdict: " + ", ".join(
            f"{_show(p)} [{d.splitlines()[0].split(':')[0] if d else '?'}]" for p, _, _, d in by["CRASH"]))
    if by["FAIL"]:
        print(f"FAIL ({len(by['FAIL'])}/{n}): " + ", ".join(_show(p) for p, *_ in by["FAIL"]))
    if len(allr) != n:
        print(f"DROPPED: discovered {n} selftests but only {len(allr)} results came back "
              "— the sweep is NOT a clean signal")
    if _INTEROP_RERUN:
        print(f"interop: {len(_INTEROP_RERUN)} test(s) ran again after WSL dropped a launch: "
              + ", ".join(f"{t} x{n}" for t, n in sorted(_INTEROP_RERUN.items())))
    print("RESULT: " + ("GREEN" if green else "RED") + " (green = FAIL 0 and CRASH 0)")
    return 0 if green else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--_harness-child":
        raise SystemExit(_harness_child(sys.argv[3:] if sys.argv[2:3] == ["--"] else sys.argv[2:]))
    raise SystemExit(main())
