#!/usr/bin/env python3
"""Run every selftest in the repo in parallel and print an explicit N/N summary.

Replaces the serial `for f in $(find src -name selftest_*.py); do python3 "$f" ...`
loop, which was silently truncated by the 120s tool timeout once the sweep grew past
it (SELFTEST_SWEEP_EXCEEDS_COMMIT_BUDGET_1) — a killed run printed only the FAILs it
had reached so far, indistinguishable from a real all-pass.

selftest_render.py carries its own hard wall-clock budget (bench() targets 100ms) and
goes flaky under the CPU/IO contention of a parallel sweep — it runs ISOLATED, after
the parallel pool, with nothing else in flight. Nothing else in the suite has a
timing-sensitive assertion (checked 2026-09-03); if a future one does, add its
basename to SEQUENTIAL_ISOLATED rather than raising the worker count to paper over it.

VERDICTS (owner card 2026-10-08): every test is exactly one of PASS / FAIL / UNMEASURED /
CRASH / SKIPPED, each reported as N/N. GREEN iff FAIL + CRASH == 0. A test that prints the
unmeasured phrase is UNMEASURED even at exit 0 — it skipped its own check; listed loudly.

TIERS. `--tier default` (the default) runs every unit test; tests tagged
`# selftest-tier: deployed` are live-install checks (the deployed Steam Mods tree, vanilla
Data) and print SKIPPED there. Run `--tier deployed` after a deploy, a game update, or a
mod subscribe/unsubscribe — that is when their answer can change. `--tier all` runs both.

QUICK. `--quick` (a fast pre-commit check; it began as a retired loop's pre-pass check) is the default-tier
run minus the slow tests that are SAFE to skip: a test is skipped only when ALL of (i) its last run (the quick-state
file beside the timings, written by every run) was PASS, (ii) the hash of its source and dependencies (the test file,
every file in its directory, and the repo .py files it imports or names, transitively) is the hash recorded at that
PASS (hashes are taken only by --quick runs; any other run records none, so only a quick run's PASS can
license a later skip), and (iii) that run took longer than `$RM_SELFTEST_QUICK_S` seconds (default 20). A changed, never-run,
unhashable or last-red test always runs. Each skipped test is printed `SKIPPED(quick)` and counted in the SKIPPED
denominator, and the RESULT line ends `QUICK: N skipped (pre-check only, not a full-suite green)` even when N is 0,
so a quick green can never be read as a full GREEN. Refused with --only.

LOCK. A full suite (anything but --only) holds an flock on /home/mandrake/rm/.selftest-suite.lock
shared by every clone on the machine; a second suite waits and prints who holds it.

🔑 Discovery is `selftest*.py` — NOT `selftest_*.py` — over SEARCH_ROOTS. The narrower
glob silently skipped every selftest named plainly `selftest.py` (rimbench's and
rimplace's), and the `src/`-only root silently skipped all nine `.claude/hooks/`
selftests: 12 files, 10 of them green and runnable, that "run every selftest before a
commit" was never running. A selftest that cannot run as bare `python3 <file>` is named
in NOT_STANDALONE with its real invocation, so it is a VISIBLE `SKIPPED` line rather
than a glob miss nobody can see.

🔴 MEMORY PEN (2026-10-08, SEAT_MEMORY_CLONES_DRIVES_1). Every test runs in its OWN
transient scope inside `rm-harness.slice` (bounded, a sibling of claude.slice — never inside
the Claude seat that launched the run), with a per-test MemoryMax and no swap. A
16-worker in-seat fan-out repeatedly filled the seat's 10G cap and the kernel killed
Claude itself. The runner FAILS CLOSED: a probe must land under rm-harness.slice with a
numeric memory.max, and every test's wrapper re-checks /proc/self/cgroup before it runs
the test at all. If containment is unavailable, the run drops to ONE worker in the
caller and the summary says NOT CONTAINED. A test killed by its cap is KILLED, never a
pass. Admission reads the slice's live memory (memory.current minus reclaimable
inactive file cache) plus the recorded memory.peak of what is starting — never a lock
file or counter, which leaks on SIGKILL (design doc §8 #10).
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


# Tiers. A test declares a non-default tier in its first 40 lines, e.g.
#   # selftest-tier: deployed
# DEPLOYED = a live-install check (reads the deployed Steam Mods tree / vanilla Data on drvfs), not a unit test:
# it answers "is the installed world consistent", which only changes after a deploy, a game update or a mod
# subscribe, so it runs then (`--tier deployed`), not on every commit. The default tier SKIPS it visibly.
_TIER_TAG = re.compile(r"^#\s*selftest-tier:\s*(\w+)", re.M)
TIERS = ("default", "deployed")
TIER_WHEN = {"deployed": "live-install check — run `run_selftests.py --tier deployed` after a deploy, "
                         "a game update or a mod subscribe/unsubscribe"}


def _head(path: Path) -> str:
    with path.open(encoding="utf-8", errors="replace") as header:
        return "".join(itertools.islice(header, 40))


def tier_of(path: Path) -> str:
    m = _TIER_TAG.search(_head(path))
    return m.group(1) if m else "default"


def select_tier(tests, tier: str):
    """(to run, [(path, why skipped)]) for --tier default|deployed|all. Unknown or unreadable tags are errors."""
    run, skipped, bad = [], [], []
    for t in tests:
        try:
            tt = tier_of(t)
        except OSError as exc:
            bad.append(f"{t}: could not read selftest header: {exc}")
            continue
        if tt not in TIERS:
            bad.append(f"{_rel(t) or t}: unknown selftest-tier {tt!r} (known: {', '.join(TIERS)})")
        elif tier == "all" or tt == tier:
            run.append(t)
        else:
            skipped.append((t, f"tier {tt}, not run in --tier {tier}" + (f" ({TIER_WHEN[tt]})" if tt in TIER_WHEN else "")))
    if bad:
        raise ValueError("; ".join(bad))
    return run, skipped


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
               "selftest_coldstorage.py", "selftest_vexxith_uses.py", "selftest_spire_one_building.py",
               # RIMMANDRAKE_INSTALL_VV_MATRIX_CLOCK_WRITTEN_NOT_RUNNING: builds and runs the matrix's negative control
               "selftest_vv_negative_control.py"}


def _lane_of(path: Path):
    """The serial lane a test belongs to, or None."""
    if path.name in MEMORY_HEAVY:
        return "heavy"
    return "dotnet" if path.name in DOTNET_LANE else None


# Per-test wall times from the previous run (path -> seconds). Used ONLY to start the
# slowest tests first (longest-processing-time scheduling), so the long pole overlaps
# everything else instead of starting last. Never read for a verdict. Lives in /tmp:
# a program reads it, not a human.
TIMINGS_FILE = Path(os.environ.get("SELFTEST_TIMINGS_FILE",
                                   Path(os.environ.get("TMPDIR", "/tmp")) / "selftest_timings.json"))
# Per-test memory.peak (bytes) from the previous contained run, beside the timings. Sizes
# admission and each test's cap; never read for a verdict.
PEAKS_FILE = TIMINGS_FILE.with_name("selftest_peaks.json")
# Contained worker count. MEASURED 2026-10-08 from a BENCH seat: 338 tests, 6 workers 298 s,
# 8 workers 307 s (the one-at-a-time heavy lane and modcheck's ~106 s are the pole, not width).
# Outside the slice it is ALWAYS 1: the seat's 10G must hold Claude, not a test fan-out.
DEFAULT_WORKERS = 6

HARNESS_SLICE = "rm-harness.slice"
GiB = 1 << 30
CAP_UNKNOWN = 6 * GiB       # a test with no recorded peak
CAP_MIN, CAP_MAX = 3 * GiB, 10 * GiB   # known peak p -> clamp(2p)
CAP_ISOLATED = 10 * GiB     # one-at-a-time tests get nearly the whole pen
EST_UNKNOWN = 1 * GiB       # admission estimate for a test with no recorded peak (most use <100 MB)
EST_HEAVY_UNKNOWN = 6 * GiB  # ...and for a MEMORY_HEAVY one (single tests reach 5.1 GB)
HEADROOM = 2 * GiB          # admit only while projected use <= slice max - this
_MARKER = "@@RM_HARNESS "   # the wrapper's one-line JSON report on stderr
_PLACEMENT_RC = 97          # wrapper refused: not under rm-harness.slice


def load_peaks() -> dict:
    try:
        return json.loads(PEAKS_FILE.read_text())
    except (OSError, ValueError):
        return {}


def load_timings() -> dict:
    try:
        return json.loads(TIMINGS_FILE.read_text())
    except (OSError, ValueError):
        return {}


def save_timings(results) -> None:
    old = load_timings()
    for path, status, elapsed, _ in results:
        rel = _rel(path)                              # '' for a named file outside the repo: nothing to key it by
        if rel and status in ("PASS", "FAIL", "UNMEASURED"):  # a TIMEOUT time is the cap, not a measurement
            old[rel] = round(elapsed, 1)
    try:
        TIMINGS_FILE.write_text(json.dumps(old, indent=0, sort_keys=True))
    except OSError:
        pass
SEARCH_ROOTS = ("src", ".claude/hooks", "skills", "infrastructure/stevedesktop")
SELFTEST_GLOB = "selftest*.py"

# Selftests that exist and are real, but cannot be run as bare `python3 <file>`.
# Excluding one here is a deliberate, VISIBLE act — it prints as SKIPPED with this
# reason. A key naming no discovered file is a hard error, so a rename cannot quietly
# turn an exclusion into a permanent disappearance.
NOT_STANDALONE: dict[str, str] = {}

# Lints the suite must always carry: a rename or move that drops one out of discovery is a hard error.
# selftest_placeholder_lint.py — no shipped def draws a geometric placeholder (owner rule 2026-10-07 22:33 PDT).
# selftest_plant_glow_halfset.py — no plant sets growMinGlow 0 with growOptimalGlow > 0 (dies in the dark; DARK_FLORA_FIX_WILTS_WITHOUT_A_SUN).
# selftest_proof_restore_check.py — no live proof leaves a def/setting poke behind on a throw, or restores a fixed default.
REQUIRED = {"src/RimMandrake/Utils/art/selftest_placeholder_lint.py",
            "src/RimMandrake/Utils/selftest_plant_glow_halfset.py",
            "src/RimMandrake/Utils/selftest_proof_restore_check.py"}
if os.environ.get("RM_SELFTEST_REPO_ROOT"):
    REQUIRED = set()   # a fixture repo (selftest_run_selftests_evidence.py) carries no shipped lints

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


def _certificate_red_seen(root=None):
    # its --red-seen mode reruns the first ticket's clauses with the red_seen clause built
    # (RIMMANDRAKE_RECORD_RED_SEEN_PER_TEST_OR_PASSED_GREEN); the bare mode is the superseded "red_seen only warns" contract
    root = Path(root or REPO_ROOT)
    return [sys.executable, str(root / "src/RimMandrake/rimflow/acceptance/guard_judge_certificate_accept.py"),
            "--red-seen"], root


SPECIAL_INVOCATIONS = {
    "src/RimMandrake/rimflow/acceptance/guard_judge_certificate_accept.py": _certificate_red_seen,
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


def find_selftests() -> tuple[list[Path], list[tuple[Path, str]]]:
    """Return (runnable, [(path, why_skipped)]) — every selftest file, classified."""
    found: set[Path] = set()
    for root in SEARCH_ROOTS:
        found.update((REPO_ROOT / root).rglob(SELFTEST_GLOB))
    runnable, excluded = [], []
    for path in sorted(found):
        why = NOT_STANDALONE.get(path.relative_to(REPO_ROOT).as_posix())
        (excluded.append((path, why)) if why else runnable.append(path))
    return runnable, excluded


# --- the memory pen ---------------------------------------------------------------
# _HARNESS is None when uncontained (fallback / Mac / selftest fixtures), else a dict:
# {"slice_cg": "/sys/fs/cgroup/.../rm.slice/rm-harness.slice", "max": bytes}.
_HARNESS = None
_RUNNING: dict = {}          # Popen pid -> (estimate bytes) for tests in flight
_PEAK_SEEN: dict = {}        # rel path -> memory.peak bytes reported by its wrapper
# One counter for scope unit names and evidence trace dirs, read ONCE per use: `_SEQ[0] += 1` then a later
# `_SEQ[0]` read let two pool threads interleave and both read the same value (duplicate unit -> systemd-run
# refuses -> CRASH; duplicate trace dir -> one test's clear_trace wipes the other's trace). next() is atomic.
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
    env = None
    if argv and os.environ.get("RM_SELFTEST_ARM"):
        import known_results as K       # the measurement starts at the test: this wrapper is not one of its dependencies
        env = K.armed()
    rc = subprocess.call(argv, env=env) if argv else 0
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


def estimate(path: Path, peaks: dict) -> int:
    p = peaks.get(_rel(path))
    if p:
        return int(p * 1.25)
    return EST_HEAVY_UNKNOWN if path.name in MEMORY_HEAVY else EST_UNKNOWN


def cap_for(path: Path, peaks: dict, isolated: bool) -> int:
    if isolated:
        return min(CAP_ISOLATED, _HARNESS["max"])
    p = peaks.get(_rel(path))
    return max(CAP_MIN, min(CAP_MAX, 2 * p)) if p else CAP_UNKNOWN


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
    elif env is not None and env.get("RM_SELFTEST_ARM"):
        import known_results as K
        env = K.armed(env)
    deadline = (_NIGHTLY[0] or {}).get("deadline")
    if deadline is not None and time.monotonic() >= deadline:
        raise subprocess.TimeoutExpired("nightly mod test (hour ended before launch)", 0)
    p = subprocess.Popen(argv, cwd=cwd, text=True, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         start_new_session=True)
    _RUNNING[p.pid] = est
    try:
        if deadline is None:
            out, err = progress_guard.communicate(p, cap_s=timeout)
        else:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired("nightly mod test (hour ended at launch)", 0)
            cap_s = min(timeout, remaining)
            out, err = progress_guard.communicate(p, cap_s=cap_s, poll_s=min(0.25, cap_s))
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


# Evidence context for skip-when-unchanged (suite_evidence.py); None when skipping is off.
_EVID = None
# The known-result ledger (known_results.py): {"led", "shim", "unrecorded": {why: count}, "recorded": n}; None = off.
_KNOWN = None


def run_one(path: Path, cap: int = 0, est: int = 0) -> tuple[Path, str, float, str]:
    """(path, state, seconds, detail), recording evidence for an eligible test (PASS writes a record,
    anything else deletes it)."""
    ev = _EVID
    rel = _rel(path)
    skip_ev = ev is None or not rel or path not in ev["eligible"]
    cov = _cov_clone(path)          # coverage trace: only where close evidence can count (an isolated checkout)
    kn = _KNOWN if rel and not cov else None
    if skip_ev and not cov and not kn:
        return _run_one(path, cap, est)
    seq = next(_SEQ)
    tdir = Path(os.environ.get("RM_SELFTEST_CACHE_DIR") or STATE_DIR) / "trace" / f"{os.getpid()}-{seq}"
    import suite_evidence as E
    began = time.time()
    try:
        if kn:
            import known_results as K
            env = K.arm_env(tdir, kn["shim"])
        else:
            env = (ev["store"] if ev else E.Store(REPO_ROOT, STATE_DIR)).trace_env(tdir)
        r = _run_one(path, cap, est, env=env)
        if kn:
            _known_record(kn, rel, r, tdir, began)
        elif cov and _KNOWN and rel:
            _known_false_hit(_KNOWN, rel, r)    # traced runs record nothing there, but a contradiction still counts
        if cov:
            _note_covers(path, cov, tdir)
        if not skip_ev:
            if r[1] == "PASS":
                ok, why = ev["store"].record(rel, tdir, r[2])
                (ev["recorded"] if ok else ev["unrecorded"]).append((rel, why))
            else:
                ev["store"].forget(rel)
        return r
    finally:
        E.clear_trace(tdir)


def _own_tmp(env) -> tuple[dict, str]:
    """(env, dir): a clean environment with a TMPDIR and scratch stores of the test's own. Selftests mkdtemp at import
    and never remove it: 65,000 dirs stood under ~/.seat-tmp on 2026-11-01. "" = could not make one; the test still
    runs with inherited RM_ variables dropped."""
    try:
        tdir = tempfile.mkdtemp(prefix="selftest_run_")
    except OSError:
        return selftest_env.clean_env(env, None, extra={"RM_UNDER_SELFTEST": "1"}), ""
    if env is not None and env.get("RM_SELFTEST_ARM"):
        (Path(json.loads(env["RM_SELFTEST_ARM"])["trace"]) / "own_tmp").write_text(tdir)    # exempt from the manifest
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


def _run_one(path: Path, cap: int = 0, est: int = 0, env=None) -> tuple[Path, str, float, str]:
    """(path, state, seconds, detail). detail's first line is the reason for any non-PASS."""
    for attempt in range(INTEROP_RERUNS + 1):
        use, tdir = _own_tmp(env)
        try:
            r = _run_one_in(path, cap, est, use)
        finally:
            _drop_tmp(tdir)
        if r[1] == "PASS" or INTEROP_DROP not in r[3] or attempt == INTEROP_RERUNS:
            return r
        deadline = (_NIGHTLY[0] or {}).get("deadline")
        if deadline is not None and time.monotonic() + INTEROP_WAIT_S >= deadline:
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
            if rep.get("peak"):
                _PEAK_SEEN[_rel(path)] = rep["peak"]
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


def _parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=None,
                    help=f"contained default {DEFAULT_WORKERS}; forced to 1 when NOT CONTAINED")
    ap.add_argument("--timings", action="store_true",
                    help="print the 10 slowest tests after the summary")
    ap.add_argument("--only", nargs="+", action="extend", metavar="PATH",
                    help="run just these selftest files (spaces or commas; a repeated --only adds its paths), whatever their tier (still contained, still N/N; no suite lock)")
    ap.add_argument("--tier", choices=TIERS + ("all",), default="default",
                    help="default: every unit test (deployed-tier tests print SKIPPED). deployed: only the "
                         "live-install checks — run after a deploy, a game update or a mod subscribe. all: both")
    ap.add_argument("--full", "--no-skip", dest="full", action="store_true",
                    help="run every selected test even where an evidence record says its inputs are unchanged "
                         "(still records fresh evidence on PASS). Needs --because")
    ap.add_argument("--no-cache", dest="no_cache", action="store_true",
                    help="ignore every stored answer (known results, declared cache) and run every test; a PASS still "
                         "refreshes its entry. Needs --because. --full implies it")
    ap.add_argument("--because", metavar="WHAT_COULD_DIFFER",
                    help="what you expect could differ from the stored answer: rerunning known results is an "
                         "accusation against the instrument, so it has to say what it suspects. Logged. Also clears "
                         "a false-hit quarantine for a test that passes")
    ap.add_argument("--nightly", action="store_true",
                    help="the nightly sweep: stored answers stand, except a fixed sampled share "
                         "(known_results.AUDIT_RATE) that runs for real; a PASS that comes back anything else is a "
                         "false hit: an alarm and a red run. Runs the full publish door on the clean main checkout, "
                         "then the tests of mods with a passed Design Version (nightly_scope.py).")
    ap.add_argument("--remainder", action="store_true",
                    help="with --nightly: the weekly remainder pass, only the checks the last nightly left out "
                         "(test_budget.py; design/specs/2026-12-04-test-time-budgets/boundary.md)")
    ap.add_argument("--quick", action="store_true",
                    help="leave out slow tests (last run > $RM_SELFTEST_QUICK_S s, default 20) ONLY when their "
                         "last run PASSED and their source/dependency hash is unchanged since; each is printed "
                         "SKIPPED(quick) and RESULT says 'QUICK: N skipped'. Not with --only")
    return ap


def quick_s() -> float:
    try:
        return float(os.environ.get("RM_SELFTEST_QUICK_S", "20"))
    except ValueError:
        return 20.0


QUICK_FILE = TIMINGS_FILE.with_name("selftest_quick.json")
QUICK_TAG = "quick:"                     # a SKIPPED detail starting with this prints as SKIPPED(quick)
_IMPORT_DIRS = ("src/RimMandrake/Utils", "src/RimMandrake/rimflow")
_PY_PATH_RE = re.compile(r"""["']([\w./-]+\.py)["']""")


_DIRECT: dict = {}       # memo: .py file -> the repo .py files it imports or names (one parse per file per run)
_FHASH: dict = {}        # memo: file -> sha256 of its bytes (one read per file per run)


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


def _dep_files(test: Path, root: Path) -> set:
    """The files a test's verdict is taken to depend on: the test, every file in its directory, and (transitively)
    every repo .py module it imports or names as a path string. Conservative, never exact: an input it reads by a
    computed path is not seen (so --quick is a pre-check, never a full green)."""
    root = root.resolve()
    t = test.resolve()
    out, parsed, todo = {t}, set(), [t]
    try:
        out |= {f.resolve() for f in t.parent.iterdir() if f.is_file()}
    except OSError:
        pass
    while todo:
        f = todo.pop()
        if f in parsed:
            continue
        parsed.add(f)
        out.add(f)
        todo += [c for c in _direct_deps(f, root) if c not in parsed]
    return out


def dep_hash(test: Path, root: Path = None) -> str | None:
    """sha256 over (path, content) of _dep_files; None when any of them cannot be read (then it never skips)."""
    import hashlib
    root = (root or REPO_ROOT).resolve()
    h = hashlib.sha256()
    try:
        for f in sorted(_dep_files(Path(test), root)):
            if f not in _FHASH:
                _FHASH[f] = hashlib.sha256(f.read_bytes()).hexdigest()
            h.update(str(f).encode() + b"\0" + _FHASH[f].encode() + b"\n")
    except OSError:
        return None
    return h.hexdigest()


def load_quick() -> dict:
    try:
        d = json.loads(QUICK_FILE.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_quick(results, hashes: dict) -> None:
    """After EVERY run: per test that ran, its state and the dependency hash taken BEFORE it ran (a source edited
    during the run therefore never matches)."""
    if _OUTER[0] is False:
        return
    old = load_quick()
    for path, status, elapsed, _ in results:
        rel = _rel(path)
        if rel:
            old[rel] = {"state": status, "secs": round(elapsed, 1), "hash": hashes.get(rel)}
    try:
        QUICK_FILE.write_text(json.dumps(old, indent=0, sort_keys=True))
    except OSError:
        pass


def quick_select(tests, state: dict, limit: float, rel=None, hash_of=None, jail=()):
    """--quick: -> (kept, skipped[(test, why)]). A test is skipped ONLY when its recorded last run was PASS, took
    longer than `limit`, and its current dependency hash equals the one recorded at that PASS. A `jail` (quarantined) test
    is never skipped. Never-run, last-red
    (FAIL/CRASH/UNMEASURED/TIMEOUT), changed or unhashable tests are kept."""
    rel = rel or _rel
    hash_of = hash_of or dep_hash
    kept, skipped = [], []
    for t in tests:
        e = state.get(rel(t)) if rel(t) else None
        if rel(t) in jail:
            kept.append(t)
            continue
        secs = e.get("secs") if isinstance(e, dict) else None
        slow = isinstance(secs, (int, float)) and not isinstance(secs, bool) and secs > limit
        if not (slow and e.get("state") == "PASS" and isinstance(e.get("hash"), str)):
            kept.append(t)
            continue
        h = hash_of(t)
        if h is None or h != e["hash"]:
            kept.append(t)
            continue
        skipped.append((t, "%s last run PASS in %.1fs > %gs and its source/dependency hash is unchanged" % (
            QUICK_TAG, secs, limit)))
    return kept, skipped


# --- the machine-wide suite lock -------------------------------------------------------
# Three full suites at once (two seat clones + a helper) took 30+ min instead of ~3 x 5 (audit §8 #7): each
# runner's memory admission only sees its own tests. So a full suite holds an flock on an ext4 path shared by every
# clone on this machine; a second one WAITS, and says on whom. --only runs and nested runs take no lock.
SUITE_LOCK = Path(os.environ.get("RM_SELFTEST_LOCK", "/home/mandrake/rm/.selftest-suite.lock"))


class suite_lock:
    def __init__(self, path: Path = None, poll_s: float = 2.0, say_every_s: float = 60.0, out=sys.stderr):
        self.path, self.poll_s, self.say_every_s, self.out = path or SUITE_LOCK, poll_s, say_every_s, out
        self.fd = None
        self.waited = 0.0

    def holder(self) -> str:
        try:
            return self.path.read_text().strip() or "an unknown holder (no note written yet)"
        except OSError:
            return "an unknown holder"

    def __enter__(self):
        import fcntl
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        start, said = time.monotonic(), None
        while True:
            try:
                fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                now = time.monotonic()
                if said is None or now - said >= self.say_every_s:
                    print(f"WAITING for the selftest suite lock {self.path} ({now - start:.0f}s so far) — held by "
                          f"{self.holder()}", file=self.out, flush=True)
                    said = now
                time.sleep(self.poll_s)
        self.waited = time.monotonic() - start
        note = (f"pid {os.getpid()} seat {os.environ.get('AGENT_SEAT', '?')} repo {REPO_ROOT} "
                f"since {time.strftime('%H:%M:%S')} argv {' '.join(sys.argv[1:]) or '(full suite)'}")
        os.ftruncate(self.fd, 0)
        os.pwrite(self.fd, note.encode(), 0)
        if self.waited > 1:
            print(f"got the selftest suite lock after waiting {self.waited:.0f}s", file=self.out, flush=True)
        return self

    def __exit__(self, *exc):
        import fcntl
        try:
            os.ftruncate(self.fd, 0)
            fcntl.flock(self.fd, fcntl.LOCK_UN)
        finally:
            os.close(self.fd)


# A killed run never reaches run_cache.__exit__, so its run-cache-<pid> dir stays; 180 of them held 19 GB of the root
# disk on 2026-12-17 (RIMMANDRAKE_CENSUS_WHAT_HOLDS_THE_ARCHMAGI_ROOT_DISK_FLAG). The age guards the one danger of the
# sweep: a runner in another pid namespace, whose pid this /proc does not show, still writing its cache. 24 h is the
# scratch reaper's TTL for the same doubt. Test: selftest_run_cache_sweep.py.
RUN_CACHE_LEAK_AGE_S = 24 * 3600
_RUN_CACHE_RE = re.compile(r"run-cache-(\d+)")


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except (PermissionError, OverflowError, ValueError):
        return pid > 0 and not isinstance(pid, bool)   # another user's process runs; a bad pid is no process
    return True


def _newest_mtime(path):
    newest = os.lstat(path).st_mtime
    for dp, dn, fn in os.walk(path):
        for n in dn + fn:
            try:
                newest = max(newest, os.lstat(os.path.join(dp, n)).st_mtime)
            except OSError:
                pass
    return newest


def sweep_dead_run_caches(state_dir, mine=None, alive=pid_alive, now=None):
    """Remove each run-cache-<pid> dir under state_dir whose pid does not run and in which nothing changed for
    RUN_CACHE_LEAK_AGE_S. Returns [(name, bytes freed)]. Any error leaves that dir alone."""
    now = time.time() if now is None else now
    out = []
    try:
        entries = list(os.scandir(state_dir))
    except OSError:
        return out
    for e in entries:
        m = _RUN_CACHE_RE.fullmatch(e.name)
        if not m or (mine is not None and os.path.abspath(e.path) == os.path.abspath(mine)):
            continue
        try:
            if not e.is_dir(follow_symlinks=False) or alive(int(m.group(1))):
                continue
            if now - _newest_mtime(e.path) < RUN_CACHE_LEAK_AGE_S:
                continue
            size = sum(os.lstat(os.path.join(dp, n)).st_size for dp, dn, fn in os.walk(e.path) for n in fn)
            shutil.rmtree(e.path)
        except OSError:
            continue
        out.append((e.name, size))
    return out


class run_cache:
    """A per-run scratch dir on ext4 (never /tmp tmpfs) that tests may share derived indexes through, exported as
    RM_SELFTEST_CACHE_DIR; removed when the run ends. A nested runner reuses its parent's. An outer runner's start
    removes the dirs killed runs left (sweep_dead_run_caches)."""
    def __enter__(self):
        self.mine = None
        if not os.environ.get("RM_SELFTEST_CACHE_DIR"):
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            self.mine = STATE_DIR / f"run-cache-{os.getpid()}"
            self.mine.mkdir(exist_ok=True)
            os.environ["RM_SELFTEST_CACHE_DIR"] = str(self.mine)
            gone = sweep_dead_run_caches(STATE_DIR, mine=self.mine)
            if gone:
                print("run cache: removed %d dir(s) that killed runs left (%.1f MB)"
                      % (len(gone), sum(b for _, b in gone) / 2 ** 20), file=sys.stderr)
        return self

    def __exit__(self, *exc):
        if self.mine:
            import shutil
            shutil.rmtree(self.mine, ignore_errors=True)
            os.environ.pop("RM_SELFTEST_CACHE_DIR", None)


_OUTER = [None]   # False inside a nested runner (or a fixture): it must not overwrite the outer run's records


# nightly_fits_one_hour (design/specs/2026-12-04-test-time-budgets/boundary.md): the plan of this nightly, set by
# nightly_plan(): None (no budget: today's nightly), or {"deadline", "door", "mods", "results"}.
_NIGHTLY = [None]
_T0 = time.monotonic()      # this runner's start: the nightly's hour counts from here (nightly_fits_one_hour)


def nightly_plan(root, args):
    """Fit the nightly's door checks and mod tests into its hour (test_budget.NIGHTLY_BUDGET_S), in record order, and
    write the left-out list. --remainder runs only the last left-out list, with no budget. Off (the one setting):
    None, today's nightly."""
    import publish
    import test_budget as TB
    import nightly_scope
    if getattr(args, "remainder", False):
        doc, why = TB.read_left_out()
        if not doc:
            print("weekly remainder pass: no left-out list (%s): nothing to run" % why)
            return {"deadline": None, "door": set(), "mods": set(), "results": {}}
        print("weekly remainder pass: %d door check(s), %d mod test(s) the nightly left out at %s"
              % (len(doc.get("door") or ()), len(doc.get("mods") or ()), doc.get("at")))
        return {"deadline": None, "door": set(doc.get("door") or ()), "mods": set(doc.get("mods") or ()),
                "results": {}}
    on, why = TB.setting()
    if not on:
        print("nightly budget: off (%s): every check runs" % why)
        return None
    door = sorted({c["test"] for c in publish.nightly_door_list(str(root)).values()}) \
        if (root / publish.TREE_CHECKS).is_file() else []
    _scope = nightly_scope.tests_for(str(root))
    import maturation_tests_off
    maturation_tests_off.say(len(_scope.get("switched_off", ())), "the nightly sweep")
    mods = list(_scope["tests"])
    rec = TB.record(str(root))
    # the hour counts from this runner's start, less the reserve for what runs after the checks (NIGHTLY_TAIL_S); the
    # door checks fit on the machine's check line now (workers_now), the mod tests on this runner's pool
    deadline = _T0 + TB.NIGHTLY_BUDGET_S - TB.NIGHTLY_TAIL_S
    left_s = max(0.0, deadline - time.monotonic())
    door_w, wwhy = TB.workers_now()
    mod_w = getattr(args, "workers", None) or DEFAULT_WORKERS
    # EVER RED OR CHEAP (design/specs/2026-12-11-tests-earn-their-place/boundary.md, part 5): the checks the day's
    # landings left to the nightly go first
    ll, llwhy = TB.read_landing_left()
    first = sorted(ll.get("tests") or {}) if isinstance(ll.get("tests"), dict) else []
    print("nightly budget: %d check(s) the day's landings left to the nightly go first%s"
          % (len(first), "" if not llwhy else " (%s)" % llwhy))
    dk, mk, dl, ml = TB.nightly_plan(door, mods, rec, budget_s=left_s, door_workers=door_w, mod_workers=mod_w,
                                     first=first)
    TB.write_left_out(dl, ml, "did not fit the nightly's %d s by the record rule" % TB.NIGHTLY_BUDGET_S)
    print("nightly budget: %d s (%d s left for checks, %d s kept for the end); door checks on %d at once (%s), mod "
          "tests on %d; runs %d of %d door checks and %d of %d mod tests; left out for the weekly remainder pass: %d "
          "door, %d mod" % (TB.NIGHTLY_BUDGET_S, left_s, TB.NIGHTLY_TAIL_S, door_w, wwhy, mod_w, len(dk), len(door),
                            len(mk), len(mods), len(dl), len(ml)))
    return {"deadline": deadline, "door": set(dk), "mods": set(mk), "results": {}, "rec": rec}


def nightly_publish_door(root):
    """The nightly wrapper already refreshed this clone to main before invoking the runner."""
    import publish
    if not (root / publish.TREE_CHECKS).is_file():
        return 0, None
    plan = _NIGHTLY[0]
    if plan is None:
        return publish.nightly_door_checks(str(root))
    rec = plan.get("rec")
    typical = rec.typical_s() if rec is not None else None
    got = publish.nightly_door_checks(str(root), only=plan["door"], deadline=plan["deadline"],
                                      results=plan["results"],
                                      estimate=(lambda t: rec.median_s(t, typical)) if rec is not None else None)
    # the day's left list: every check the nightly ran leaves it; a red the list held is alarmed with the day's range
    import test_budget as TB
    plan["fired"] = TB.settle_landing_left(set(plan["results"]), (got[1][1] if got and got[1] else ()))
    late = set(plan["door"]) - set(plan["results"])
    if late and plan["deadline"] is not None:      # the hour ended before these started: the weekly pass takes them
        import test_budget as TB
        doc, _why = TB.read_left_out()
        TB.write_left_out(set(doc.get("door") or ()) | late, doc.get("mods") or (),
                          "did not fit the nightly's hour, or the hour ended first")
        print("nightly budget: %d door check(s) not started in the hour go to the weekly remainder pass" % len(late))
    return got


def _nightly_left(queue):
    """The tests the nightly's hour ended before: added to the left-out list for the weekly remainder pass."""
    import test_budget as TB
    doc, _why = TB.read_left_out()
    mods = sorted(set(doc.get("mods") or ()) | {_rel(t) for t in queue})
    TB.write_left_out(doc.get("door") or (), mods, "did not fit the nightly's hour, or the hour ended first")
    print("nightly budget: the hour ended; %d test(s) not started go to the weekly remainder pass" % len(queue),
          file=sys.stderr, flush=True)


def _room_to_start(n_inflight):
    """-> True when the mod pool may start one more test beside n_inflight running ones. In a nightly the machine's
    launch line decides past the first (nightly_room: nightly_yields_to_the_machine_line); otherwise the pool's own
    width does."""
    if _NIGHTLY[0] is None:
        return True
    import nightly_room
    return nightly_room.shared().may_start(n_inflight)


def _hour_too_short(path):
    """True when the nightly's hour has less left than this test's median run. Starting it would only end it at the
    hour (UNMEASURED, and a red alarm for a test that nothing was wrong with: selftest_flowworks_stock, 2026-12-06,
    started with 59 s left). It is deferred to the weekly remainder pass instead. A test with no record starts."""
    plan = _NIGHTLY[0]
    if not plan or plan.get("deadline") is None or plan.get("rec") is None:
        return False
    median = plan["rec"].median_s(_rel(path))
    return median is not None and plan["deadline"] - time.monotonic() < median


def nightly_publish_alarm(root, reading, env):
    import publish
    if reading is None:
        return
    up = (env or {}).get("RM_NIGHTLY_ALARM_OUT")
    if up:      # this process and all it starts are test processes and may write nothing live: nightly_scope files it
        with open(up, "w") as f:
            json.dump({"sha": reading[0], "red": list(reading[1]), "left": (_NIGHTLY[0] or {}).get("fired") or {}}, f)
        print("Nightly door alarm handed to nightly_scope to file.", flush=True)
        return
    publish.nightly_red_alarm(str(root), *reading, env, left=(_NIGHTLY[0] or {}).get("fired") or {})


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


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    # taken out of the environment before any check runs: a door check that runs the runner must never write it
    alarm_up = os.environ.pop("RM_NIGHTLY_ALARM_OUT", None)
    nested = bool(os.environ.get("RM_SELFTEST_NESTED"))
    if not nested and not os.environ.get("RM_SELFTEST_SKIP_DISK_GUARD"):
        tmp = os.environ.get("TMPDIR", "/tmp")
        free = shutil.disk_usage(tmp).free
        if free < 2 * 1024 ** 3:      # 2026-11-02: a full 18G /tmp tmpfs turned ~43 tests into OSError ENOSPC crashes/fails
            print(f"REFUSED: {tmp} has only {free / 1024 ** 2:.0f} MB free (<2 GB); every test that writes a fixture would "
                  f"die ENOSPC and read as a false RED. Clear agent scratch (du -sm {tmp}/* | sort -rn | head) and rerun; "
                  "RM_SELFTEST_SKIP_DISK_GUARD=1 overrides.", file=sys.stderr)
            return 2
    _OUTER[0] = not nested
    import contextlib
    lock = contextlib.nullcontext() if (args.only or nested) else suite_lock()
    with lock:
        # Run the full door before the mod RESULT line that the catch-up treats as completion.
        _NIGHTLY[0] = nightly_plan(REPO_ROOT, args) if args.nightly and not nested else None
        door_rc, door_alarm = nightly_publish_door(REPO_ROOT) if args.nightly and not nested else (0, None)
        nightly_env = dict(os.environ) if door_alarm is not None else None
        if nightly_env is not None and alarm_up:
            nightly_env["RM_NIGHTLY_ALARM_OUT"] = alarm_up
        os.environ["RM_UNDER_SELFTEST"] = "1"      # rimflow/test_process.py: every mod test child is a test process
        os.environ["RM_SELFTEST_NESTED"] = "1"   # a test that runs the runner must not wait on our own lock
        try:
            with run_cache(), launch_pick_cleared():
                code = _suite(args)
            if door_rc:
                nightly_publish_alarm(REPO_ROOT, door_alarm, nightly_env)
                print("RESULT: RED (nightly publish door red, see the checked commit above)")
            return door_rc or code
        finally:
            if not nested:
                os.environ.pop("RM_SELFTEST_NESTED", None)


def _known_start():
    """The ledger context for this run, or None (nothing is measured and everything simply runs). Off inside another
    run, and on a fixture repo unless the fixture asks. Never fails the run."""
    want = os.environ.get("RM_SELFTEST_KNOWN_RESULTS")
    if want == "0" or (want != "1" and (_OUTER[0] is False or os.environ.get("RM_SELFTEST_REPO_ROOT"))):
        return None
    try:
        import known_results as K
        shim = K.build_shim(STATE_DIR)
        if shim is None:
            return None
        return {"led": K.Ledger(REPO_ROOT, STATE_DIR), "shim": shim, "mod": K, "unrecorded": {}, "recorded": 0,
                "expected": {}, "false_hits": [], "known_red": 0}
    except Exception as exc:  # noqa: BLE001 - the ledger is an optimisation: never let it break a run
        print(f"known results unavailable ({type(exc).__name__}: {exc}) - running everything", file=sys.stderr)
        return None


def _known_false_hit(kn, rel, r) -> bool:
    """A run that contradicts the ledger's stored answer (or its PASS on the same inputs): forget it, quarantine it."""
    K, led, state = kn["mod"], kn["led"], r[1]
    stored = kn["expected"].get(rel)
    if stored is None and state != "PASS":
        try:
            rec, _ = led.lookup(rel)
            stored = rec["state"] if rec else None
        except Exception:  # noqa: BLE001 - no reading: nothing to contradict
            stored = None
    if stored and K.false_hit(stored, state):
        why = f"stored {stored}, ran {state}: {str(r[3]).splitlines()[0] if r[3] else ''}"
        kn["false_hits"].append((rel, why))
        led.forget(rel)
        led.quarantine(rel, why)
        return True
    return False


def _known_record(kn, rel, r, tdir, began) -> None:
    """After a real run: write down what it measured, and compare it with what the ledger said it would be."""
    K, led, state = kn["mod"], kn["led"], r[1]
    try:
        if _known_false_hit(kn, rel, r):
            return
        own = Path(tdir, "own_tmp").read_text() if Path(tdir, "own_tmp").is_file() else ""
        ok, why = led.record(rel, state, r[2], Path(tdir), own, began, r[0])
        if ok:
            kn["recorded"] += 1
        elif state in ("PASS", "FAIL"):
            bucket = why.split(":")[0]
            kn["unrecorded"].setdefault(bucket, []).append(rel)
        if kn.get("clears") and state == "PASS":
            led.clear_quarantine(rel)
    except Exception as exc:  # noqa: BLE001
        kn["unrecorded"].setdefault(f"ledger error {type(exc).__name__}", []).append(rel)


def _known_select(kn, tests, args):
    """Split `tests` by what the ledger knows. Returns (still to run, stored answers). Audited and forced tests stay
    in the run with their stored answer remembered: a run on the same inputs that disagrees is a false hit either way."""
    K, led = kn["mod"], kn["led"]
    forced = args.no_cache or args.full
    kn["clears"] = forced
    jail = led.quarantined()
    day = time.strftime("%Y-%m-%d")
    rate = K.AUDIT_RATE
    if os.environ.get("RM_SELFTEST_REPO_ROOT"):     # a fixture may set its own; the real sweep's rate is not a knob
        rate = float(os.environ.get("RM_SELFTEST_AUDIT_RATE", rate))
    keep, known = [], []
    kn["ran_why"] = {}
    for t in tests:
        rel = _rel(t)
        if not rel:
            keep.append(t)
            continue
        if rel in jail:
            print(f"QUARANTINED {rel}: {jail[rel]} - runs until a passing --because run clears it", flush=True)
            keep.append(t)
            continue
        rec, why = led.lookup(rel)
        if rec is None:
            kn["ran_why"].setdefault("no record" if why == "no record" else "an input changed", []).append((rel, why))
            keep.append(t)
        elif rec["state"] != "PASS":
            kn["known_red"] += 1
            print(f"KNOWN RED {rel}: failed on these same inputs at {rec['date']} ({rec['sha']}); reds always rerun",
                  flush=True)
            keep.append(t)
        elif forced or (args.nightly and K.audit_sample(rel, day, rate)):
            kn["expected"][rel] = "PASS"
            keep.append(t)
        else:
            print(f"KNOWN PASS {rel} inputs unchanged since {rec['date']} ({rec['sha']}), {rec['secs']:.1f}s not spent",
                  flush=True)
            known.append((t, "PASS", 0.0, "cached"))
            led.run["saved_s"] += rec["secs"]
    led.hash.save()
    return keep, known


def _known_summary(kn, known, n_run, wall) -> int:
    """Print the ledger's line, log the run, raise the alarm. The exit code this run owes: 1 on a false hit."""
    led = kn["led"]
    asked = len(known) + n_run
    share = len(known) / asked if asked else 0.0
    print(f"known results: {len(known)}/{asked} answered from the ledger (selftests.cache_hit_share {share:.3f}), "
          f"{led.run['saved_s']:.0f}s not spent; {n_run} ran, {kn['recorded']} recorded, "
          f"{len(kn['expected'])} checked against a stored PASS, {kn['known_red']} known red")
    for why, rows in sorted(kn.get("ran_why", {}).items()):
        print(f"  ran ({len(rows)}): {why}" + (": " + "; ".join(f"{r} <- {w}" for r, w in rows[:3])
                                               if why != "no record" else ""))
    for why, rels in sorted(kn["unrecorded"].items(), key=lambda kv: -len(kv[1])):
        print(f"  not recordable ({len(rels)}): {why}: " + ", ".join(sorted(rels)[:4]) + (" ..." if len(rels) > 4 else ""))
    try:
        led.hash.save()
        led.note_run({"answered": len(known), "ran": n_run, "share": round(share, 4), "saved_s": round(led.run["saved_s"], 1),
                      "wall_s": round(wall, 1), "recorded": kn["recorded"], "checked": len(kn["expected"]),
                      "false_hits": [r for r, _ in kn["false_hits"]],
                      "unrecorded": {w: len(r) for w, r in kn["unrecorded"].items()}})
    except OSError as exc:
        print(f"known results: could not log the run: {exc}", file=sys.stderr)
    if not kn["false_hits"]:
        return 0
    for rel, why in kn["false_hits"]:
        print(f"!!! FALSE HIT {rel}: {why}")
    print("!!! the ledger held a PASS that a real run contradicted: those records are deleted and the tests quarantined; "
          "a hidden dependency is likely. Reproduce with --no-cache --because \"<what you suspect>\"")
    _known_alarm(kn["false_hits"])
    return 1


def _known_alarm(hits) -> None:
    if _OUTER[0] is False or os.environ.get("RM_SELFTEST_REPO_ROOT"):
        return
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rimflow"))
        import incident as IN
        IN.signal({"incident": {"enabled": True}}, "selftest_false_hit",
                  f"known-result ledger false hit: {', '.join(r for r, _ in hits)}", time.time())
    except Exception as exc:  # noqa: BLE001 - the red run still stands
        print(f"!!! could not raise the incident ({type(exc).__name__}: {exc})", file=sys.stderr)


def _suite(args) -> int:
    global _HARNESS, _KNOWN
    if (args.no_cache or args.full) and not (args.because or "").strip():
        print("REFUSED: --no-cache/--full rerun what is already known. Say what you expect could differ: "
              "--because \"<what could differ>\"")
        return 2
    _HARNESS, why_not = probe_harness()
    if _HARNESS:
        workers = args.workers or DEFAULT_WORKERS
        contain_note = (f"contained in {HARNESS_SLICE} (max {_HARNESS['max'] / GiB:.0f}G), "
                        f"{workers} workers")
    else:
        workers = 1
        contain_note = (f"NOT CONTAINED ({why_not}) — ran in the caller's cgroup with 1 worker"
                        + (f", --workers {args.workers} IGNORED" if (args.workers or 1) > 1 else ""))
    print(contain_note, file=sys.stderr, flush=True)
    peaks = load_peaks()

    tests, excluded = find_selftests()
    if not tests:
        print(f"no {SELFTEST_GLOB} found under {', '.join(SEARCH_ROOTS)} — "
              "that itself is suspicious")
        return 1

    if args.only:
        want = {_only_path(o, tests) for o in _only_names(args.only)}
        if not want:                    # `--only "$empty"` or `--only ,`: naming nothing is not a green 0/0
            print("--only names no test (an empty selection)")
            return 1
        absent = sorted(str(w) for w in want if not w.is_file())
        if absent:
            # A typo used to yield a green 0/0 (audit §6): naming nothing is an error.
            print("--only names no such file: " + ", ".join(absent))
            return 1
        tests = [t for t in tests if t.resolve() in want]
        # a file outside discovery (e.g. a planted fixture) is still run when named
        tests += sorted(w for w in want if w.is_file() and w not in {t.resolve() for t in tests})
        excluded = []
    elif args.nightly:
        # the owner, by card 2026-11-15: the nightly checks mods with a passed Design Version only (nightly_scope.py)
        import nightly_scope
        _scope = nightly_scope.tests_for(str(REPO_ROOT))
        import maturation_tests_off
        maturation_tests_off.say(len(_scope.get("switched_off", ())), "the nightly sweep")
        want = {(REPO_ROOT / t).resolve() for t in _scope["tests"]}
        if not want:
            print(nightly_scope.nothing_line())
            return 0
        if _NIGHTLY[0] is not None:     # nightly_fits_one_hour: only the mod tests the hour keeps
            keep = {(REPO_ROOT / t).resolve() for t in _NIGHTLY[0]["mods"]}
            want = {w for w in want if w in keep}
        tests = [t for t in tests if t.resolve() in want]
        excluded = [(p, why) for p, why in excluded if p.resolve() in want]
    _evidence_start(tests)
    missing = set() if (args.only or args.nightly) else REQUIRED - {p.resolve().as_posix()[len(str(REPO_ROOT.resolve())) + 1:] for p in tests}
    if missing:
        print("REQUIRED lint selftest(s) not discovered: " + ", ".join(sorted(missing)))
        return 1

    if not args.only:
        try:
            tests, off_tier = select_tier(tests, args.tier)
        except ValueError as exc:
            print(f"selftest-tier error: {exc}")
            return 1
    else:
        off_tier = []
    _KNOWN = kn = _known_start()
    if kn and (args.no_cache or args.full):
        kn["led"].note_forced(args.because, len(tests), sys.argv[1:])
    try:        # a quarantined test runs until a passing --because run clears it: no earlier layer may skip it, --quick included
        jail = set(kn["led"].quarantined()) if kn else set()
    except Exception:  # noqa: BLE001 - _known_select reads it again and says why
        jail = set()
    if args.quick:
        if args.only:
            print("--quick and --only do not mix: --only already names exactly what runs")
            return 1
        if args.no_cache or args.full:  # a forced rerun skips nothing on a stored answer, the quick state included
            quick_skipped = []
        else:
            tests, quick_skipped = quick_select(tests, load_quick(), quick_s(), jail=jail)
        print(f"--quick: {len(quick_skipped)} test(s) SKIPPED(quick) (last run PASS, slower than {quick_s():g}s, "
              f"source unchanged); a green quick run is a pre-check, not a full-suite green", flush=True)
    else:
        quick_skipped = None
    # hashed only under --quick (about 10 s for the whole suite): a run without the flag records hash None, which
    # never matches, so its PASS can never be the one a later --quick skips on; the plain run costs nothing extra.
    run_hashes = {_rel(t): dep_hash(t) for t in tests if _rel(t)} if args.quick else {}

    stale = set() if args.only else set(NOT_STANDALONE) - {p.relative_to(REPO_ROOT).as_posix()
                                   for p, _ in excluded}
    if stale:
        print("NOT_STANDALONE names files that no longer exist — a rename would "
              "otherwise silently drop or re-add a selftest: " + ", ".join(sorted(stale)))
        return 1

    # Contained, MEMORY_HEAVY joins the admission-gated pool as a one-at-a-time lane with
    # its peak reserved and a near-whole-pen cap: its isolation was only ever about memory,
    # and admission now provides that (serial tail was ~200 s of a ~6 min run).
    # SEQUENTIAL_ISOLATED is about CPU timing, so it still runs alone at the end.
    # Skip-when-unchanged: only on evidence (suite_evidence.py). Decided before anything runs.
    global _EVID
    import suite_evidence as E
    store = E.Store(REPO_ROOT, STATE_DIR)
    try:
        elig = {t: why for t in tests if _rel(t) and (why := E.eligible(t, _head(t)))}
    except OSError as exc:
        print(f"selftest header error: {exc}", file=sys.stderr)
        return 1
    _EVID = {"store": store, "eligible": elig, "recorded": [], "unrecorded": [], "mod": E}
    reused = []
    if not (args.full or args.no_cache):        # --no-cache ignores every stored answer, evidence records included
        keep = []
        day = time.strftime("%Y-%m-%d")
        for t in tests:
            ok, why = store.unchanged(_rel(t)) if (t in elig and _rel(t) not in jail) else (False, "")
            if ok and kn and args.nightly and kn["mod"].audit_sample(_rel(t), day):   # the sample covers this layer too
                kn["expected"][_rel(t)] = "PASS"
                ok = False
            (reused.append((t, why)) if ok else keep.append(t))
        tests = keep

    # Declared-input PASS cache (selftest_cache.py): a hit prints CACHED PASS and the test does not run.
    cache_keys, cached_res = {}, []
    try:
        import selftest_cache as SC
    except Exception as exc:  # the cache is an optimisation: never let it break a run
        SC = None
        print(f"selftest cache unavailable ({type(exc).__name__}: {exc}) - running everything", file=sys.stderr)
    if SC is not None and not os.environ.get("RM_SELFTEST_REPO_ROOT"):
        use = not (args.no_cache or args.full or args.nightly or os.environ.get("RM_SELFTEST_NO_CACHE"))
        keep = []
        for t in tests:
            rel = _rel(t)
            try:
                ck = SC.compute_key(rel, REPO_ROOT) if rel and rel in SC.DECLS else None
                rec = SC.lookup(rel, ck[0]) if (ck and use and rel not in jail) else None
            except Exception as exc:
                print(f"selftest cache: {rel}: {type(exc).__name__}: {exc} - running it", file=sys.stderr)
                ck = rec = None
            if ck:
                cache_keys[t] = ck[0]
            if rec:
                print(SC.hit_line(rel, ck[0], rec), flush=True)
                cached_res.append((t, "PASS", 0.0, "cached"))
            else:
                keep.append(t)
        tests = keep

    known_res = []
    if kn:
        audited = [t for t in tests if _rel(t) in kn["expected"]]       # the evidence layer's sample: nothing to look up
        rest = [t for t in tests if _rel(t) not in kn["expected"]]
        rest, known_res = _known_select(kn, rest, args)
        tests = audited + rest

    ISOLATED = SEQUENTIAL_ISOLATED | (set() if _HARNESS else MEMORY_HEAVY)
    pooled = [t for t in tests if t.name not in ISOLATED]
    isolated = [t for t in tests if t.name in ISOLATED]

    # Slowest-first (from last run's timings); unknown tests go first too, so a new
    # slow test cannot become the tail.
    prior = load_timings()
    pooled.sort(key=lambda t: -prior.get(_rel(t), 1e9))   # _rel: a named file outside the repo has no timing

    results = []
    wall_start = time.monotonic()
    total = len(tests)

    deferred = []

    def _defer(paths):
        _nightly_left(paths)
        deferred.extend((t, "SKIPPED", 0.0, "nightly hour ended before launch") for t in paths)

    def _progress(r):
        # Live line per finished test (flushed) so a long run is never silent.
        results.append(r)
        if r[0] in cache_keys:      # PASS refreshes the cache entry; anything else drops it (failures always rerun)
            try:
                (SC.store_pass(_rel(r[0]), cache_keys[r[0]], r[2], REPO_ROOT) if r[1] == "PASS" else SC.forget(_rel(r[0])))
            except Exception as exc:
                print(f"selftest cache: could not update {_rel(r[0])}: {exc}", file=sys.stderr)
        print(f"[{len(results)}/{total}] {r[1]:10s} {r[2]:6.1f}s  "
              f"{_show(r[0])}", file=sys.stderr, flush=True)

    if _HARNESS:
        # Admission-gated pool: start the first queued test (slowest-first) whose
        # recorded peak fits the pen's LIVE headroom; with nothing of ours running,
        # always start one so a test bigger than the budget still runs, alone.
        queue = list(pooled)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            inflight, lane = set(), {}
            while queue or inflight:
                end = (_NIGHTLY[0] or {}).get("deadline")
                short = [t for t in queue if _hour_too_short(t)]
                if short:
                    _defer(short)
                    queue = [t for t in queue if t not in short]
                while queue and len(inflight) < workers:
                    if end is not None and time.monotonic() >= end:
                        _defer(queue)
                        queue.clear()
                        break
                    if not _room_to_start(len(inflight)):    # the machine is at its line: no second test now
                        break
                    busy = {lane[f] for f in inflight}
                    pick = next((t for t in queue
                                 if _lane_of(t) not in busy - {None}
                                 and admit(estimate(t, peaks))), None)
                    if pick is None:
                        break
                    queue.remove(pick)
                    est = estimate(pick, peaks)
                    fut = pool.submit(run_one, pick,
                                      cap_for(pick, peaks, pick.name in MEMORY_HEAVY), est)
                    lane[fut] = _lane_of(pick)
                    inflight.add(fut)
                    time.sleep(0.05)  # let the scope register before the next admit() reads
                # budget: danger=the runner reads the memory only when a test ends; ends no work: a poll; the loop waits again
                done, inflight = wait(inflight, timeout=1.0, return_when=FIRST_COMPLETED)
                for fut in done:
                    _progress(fut.result())
    else:
        for i, t in enumerate(pooled):
            end = (_NIGHTLY[0] or {}).get("deadline")
            if end is not None and time.monotonic() >= end:     # the nightly's hour ended
                _defer(pooled[i:])
                break
            if _hour_too_short(t):
                _defer([t])
                continue
            _progress(run_one(t))
    for i, t in enumerate(isolated):
        end = (_NIGHTLY[0] or {}).get("deadline")
        if end is not None and time.monotonic() >= end:         # the nightly's hour ended
            _defer(isolated[i:])
            break
        if _hour_too_short(t):
            _defer([t])
            continue
        _progress(run_one(t, cap_for(t, peaks, True) if _HARNESS else 0, estimate(t, peaks)))
    wall_elapsed = time.monotonic() - wall_start

    save_timings(results)
    if _NIGHTLY[0] is not None:
        import test_budget as TB
        rows = dict(_NIGHTLY[0]["results"])
        rows.update({_rel(r[0]): (r[1], r[2]) for r in results if r[1] in ("PASS", "FAIL")})
        TB.write_nightly_record(rows)
    save_quick(results, run_hashes)
    if _PEAK_SEEN:
        try:
            PEAKS_FILE.write_text(json.dumps({**load_peaks(), **_PEAK_SEEN}, indent=0, sort_keys=True))
        except OSError:
            pass
    skipped = [(path, "SKIPPED", 0.0, why) for path, why in excluded + off_tier + reused + (quick_skipped or [])]
    skipped.extend(deferred)
    _evidence_summary(_EVID, reused, len(elig), args.full)
    print(f"cache: {len(cached_res)} CACHED PASS, {len(cache_keys) - len(cached_res)} declared test(s) ran")
    alarm = _known_summary(kn, known_res, len(tests), wall_elapsed) if kn else 0
    rc = report(results + cached_res + known_res, skipped, len(tests) + len(cached_res) + len(known_res) + len(skipped) - len(deferred),
                wall_elapsed, contain_note, ISOLATED, args.timings,
                quick=None if quick_skipped is None else len(quick_skipped))
    return rc or alarm


def _evidence_summary(ev, reused, n_elig, full) -> None:
    unrec = ev["unrecorded"]
    print(f"evidence: {n_elig} eligible, {len(reused)} SKIPPED as unchanged"
          + (" (--full: records ignored)" if full else "")
          + f", {len(ev['recorded'])} PASS recorded, {len(unrec)} PASS not recordable — runner {ev['mod'].RUNNER_VERSION}")
    if unrec:
        why = {}
        for rel, w in unrec:
            why.setdefault(w if len(w) < 90 else w[:90] + "...", []).append(rel)
        for w, rels in sorted(why.items(), key=lambda kv: -len(kv[1])):
            print(f"  not recordable ({len(rels)}): {w}: " + ", ".join(sorted(rels)[:6]) + (" ..." if len(rels) > 6 else ""))


def _show(p: Path) -> str:
    try:
        return str(p.relative_to(REPO_ROOT))
    except ValueError:
        return str(p)


def report(results, skipped, discovered, wall_elapsed, contain_note, isolated=frozenset(),
           timings=False, quick=None) -> int:
    """Print every result and the per-state N/N; return the exit code. Green iff
    FAIL + CRASH == 0 and every discovered test is accounted for. `quick` (a --quick run: the number of tests it
    skipped) marks the RESULT line `QUICK: N skipped` so a quick green is never read as a full green."""
    allr = sorted(results + skipped, key=lambda r: str(r[0]))
    by = {s: [r for r in allr if r[1] == s] for s in STATES}
    for path, status, elapsed, detail in allr:
        note = "  (isolated)" if path.name in isolated else (
            "  (heavy lane)" if path.name in MEMORY_HEAVY else "")
        if status == "SKIPPED":
            shown = "SKIPPED(quick)" if str(detail).startswith(QUICK_TAG) else status
            print(f"{shown:10s} {'':6s}   {_show(path)}  — {detail}")
            continue
        print(f"{status:10s} {elapsed:6.1f}s  {_show(path)}{note}")
        if status != "PASS" and detail:
            for line in detail.splitlines():
                print(f"             {line}")
    _write_last_run(allr, wall_elapsed)
    _record_evidence(allr, discovered)

    # Denominator is what was DISCOVERED, not what came back — so a dropped result
    # shrinks every numerator and shows, instead of shrinking both and reading green.
    n = discovered
    counts = "  ".join(f"{s} {len(by[s])}/{n}" for s in STATES)
    green = not by["FAIL"] and not by["CRASH"] and len(allr) == n
    print(f"\n{counts}  (wall {wall_elapsed:.1f}s) — {contain_note}")
    if timings:
        for path, status, elapsed, _ in sorted(results, key=lambda r: -r[2])[:10]:
            print(f"  slow: {elapsed:6.1f}s {status:10s} {_show(path)}")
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
    print("RESULT: " + ("GREEN" if green else "RED") + " (green = FAIL 0 and CRASH 0)"
          + ("" if quick is None else " QUICK: %d skipped (pre-check only, not a full-suite green)" % quick))
    return 0 if green else 1


STATE_DIR = Path(os.environ.get("RM_SELFTEST_STATE_DIR", Path.home() / ".local/state/rm-selftests"))


def _write_last_run(allr, wall) -> None:
    """Machine-readable copy of the run (a program reads it, so it is not in the repo)."""
    if _OUTER[0] is False:
        return
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = STATE_DIR / f".last_run.{os.getpid()}.json"
        tmp.write_text(json.dumps({"repo": str(REPO_ROOT), "wall": round(wall, 1), "at": time.time(),
                                   "results": [{"path": _show(p), "state": s, "secs": round(e, 2),
                                                "reason": (d.splitlines()[0] if d else "")}
                                               for p, s, e, d in allr]}, indent=0))
        os.replace(tmp, STATE_DIR / "last_run.json")
    except OSError:
        pass


_EV_START: dict = {}     # {clone: close_evidence.snapshot} taken when the suite starts (review Z F2)
# Source coverage (evidence_covers.py, SELFTEST_EVIDENCE_FIX_COVERS_TESTS_ONLY): clones whose tests run traced, and
# per test the sources it provably loaded or declares. Traced only where a record can count -- a clone that is an
# isolated checkout of its start sha -- or everywhere under COVERS_ENV (selftests, diagnosis).
COVERS_ENV = "RM_SELFTEST_TRACE_COVERS"
_COV_ON: set = set()
_COVERS: dict = {}


def _cov_clone(path):
    if not _COV_ON:
        return None
    try:
        import close_evidence as ce
        c = _clone_for(path, ce)
    except Exception:  # noqa: BLE001
        return None
    return c if c in _COV_ON else None


def _note_covers(path, clone, tdir) -> None:
    """Remember what this test run covers (never fails the run: a coverage error only covers less)."""
    try:
        import close_evidence as ce
        import evidence_covers as EC
        rel = ce._rel(path, clone)
        loaded = EC.traced(tdir, clone)
        _COVERS[str(Path(path).resolve())] = loaded | EC.declared(rel, clone, loaded)
    except Exception as exc:  # noqa: BLE001
        print(f"!!! coverage trace unreadable for {path} ({type(exc).__name__}: {exc}); it covers only itself",
              file=sys.stderr)


def _evidence_on() -> bool:
    return _OUTER[0] is True and not os.environ.get("RM_SELFTEST_REPO_ROOT")


def _clone_for(path, ce):
    p = Path(path).resolve()
    root = REPO_ROOT.resolve()
    return str(root) if p == root or root in p.parents else ce.clone_of(p)


def _evidence_start(tests) -> None:
    """Snapshot every clone the selected tests live in BEFORE any runs: a commit landing mid-run must not turn into a
    PASS for a sha that was never tested (review Z F2). Never fails the run."""
    _EV_START.clear()
    if not _evidence_on():
        return
    try:
        import close_evidence as ce
        for c in {_clone_for(t, ce) for t in tests}:
            if c:
                _EV_START[c] = ce.snapshot(c)
        _COVERS.clear()
        _COV_ON.clear()
        _COV_ON.update(c for c, st in _EV_START.items()
                       if os.environ.get(COVERS_ENV) == "1" or ce.isolated_ok(c, (st or {}).get("sha")))
    except Exception as exc:  # noqa: BLE001
        print(f"!!! CLOSE-EVIDENCE start snapshot failed ({type(exc).__name__}: {exc}); this run will not count",
              file=sys.stderr)


def _covers_of(clone, rs, ce):
    """(covers as absolute paths, covers_by {source rel: [test rels]}) for one clone's results: each test that RAN
    contributes its traced + declared sources. A cached PASS never reaches here (review AD2: it did not run)."""
    per = {}
    try:
        import evidence_covers as EC
    except Exception:  # noqa: BLE001
        EC = None
    for p, _s, _t, _d in rs:
        rel = ce._rel(p, clone)
        per[rel] = set(_COVERS.get(str(Path(p).resolve())) or ())
    if EC is None:
        return [os.path.join(clone, t) for t in sorted(per)], {}
    covers, by = EC.merge(per)
    return [os.path.join(clone, c) for c in covers], by


def _record_evidence(allr, discovered=None) -> None:
    """One close-evidence line per outer run and clone (CLOSE_EVIDENCE_BUILD_GATES_CAN_DECIDE): the tests that reached a
    verdict, keyed by the clone's HEAD and dirty flag at START and END. SKIPPED tests are not evidence and are left out.
    A run where results were DROPPED (fewer came back than were discovered) is UNMEASURED, never PASS (review Z F5);
    a test file in another clone is recorded under that clone's sha, not this one's (F9)."""
    if not _evidence_on():
        return
    # review AD2: a CACHED PASS did not run here -- it is never fresh close evidence (not in paths, not in covers).
    # The run that filled the cache wrote its own record, with its own provenance, when it ran.
    cached = [r for r in allr if r[1] == "PASS" and r[3] == "cached"]
    ran = [r for r in allr if r[1] != "SKIPPED" and r not in cached]
    if not ran:
        return
    try:
        import close_evidence
    except Exception as exc:  # noqa: BLE001 -- evidence never fails the run
        print(f"!!! CLOSE-EVIDENCE unavailable ({type(exc).__name__}: {exc}); this run is not recorded",
              file=sys.stderr)
        return
    dropped = discovered is not None and len(allr) != discovered
    groups: dict = {}
    for r in ran:
        groups.setdefault(_clone_for(r[0], close_evidence), []).append(r)
    for clone, rs in groups.items():
        states = {s for _, s, _, _ in rs}
        result = ("FAIL" if states & {"FAIL", "CRASH"} else "UNMEASURED" if dropped
                  else "PASS" if states == {"PASS"} else "UNMEASURED")
        covers, covers_by = _covers_of(clone, rs, close_evidence)
        close_evidence.record("selftest", result, [p for p, *_ in rs], clone=clone, force=True,
                              start=_EV_START.get(clone), covers=covers,
                              detail={"states": {_show(p): s for p, s, _, d in rs}, "covers_by": covers_by,
                                      "not_run_cached": sorted(close_evidence._rel(p, clone) for p, *_ in cached
                                                               if _clone_for(p, close_evidence) == clone),
                                      "dropped": ({"discovered": discovered, "returned": len(allr)}
                                                  if dropped else None)})

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--_harness-child":
        raise SystemExit(_harness_child(sys.argv[3:] if sys.argv[2:3] == ["--"] else sys.argv[2:]))
    raise SystemExit(main())
