import re
p='src/RimMandrake/Utils/run_selftests.py'
L=open(p,encoding='utf-8').read().split('\n')
def ix(prefix, start=0):
    for i in range(start,len(L)):
        if L[i].startswith(prefix): return i
    raise SystemExit('no '+prefix)
def seg(a,b): # from line starting with a up to line starting with b
    i=ix(a); return '\n'.join(L[i:ix(b,i+1)]).rstrip('\n')+'\n'
doc='''#!/usr/bin/env python3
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

'''
o=doc
o+=seg('# RM_SELFTEST_REPO_ROOT exists','# Tiers. A test').rstrip()+'\n'
o+='''_TIER_TAG = re.compile(r"^#\\s*selftest-tier:\\s*deployed", re.M)


'''
o+=seg('def _head','def tier_of')+'\n\n'
o+=seg('def per_test_timeout','# Per-test wall times').rstrip()+'\n\n\n'
o+=seg('# Contained worker count','DEFAULT_WORKERS')
o=o.rstrip('\n')+'\nDEFAULT_WORKERS = 6\n\n'
o+='''HARNESS_SLICE = "rm-harness.slice"
GiB = 1 << 30
CAP, CAP_HEAVY = 6 * GiB, 10 * GiB      # a one-at-a-time test gets nearly the whole pen
EST, EST_HEAVY = 1 * GiB, 6 * GiB       # what admission reserves (most use <100 MB; single heavy tests reach 5.1 GB)
HEADROOM = 2 * GiB          # admit only while projected use <= slice max - this
_MARKER = "@@RM_HARNESS "   # the wrapper's one-line JSON report on stderr
_PLACEMENT_RC = 97          # wrapper refused: not under rm-harness.slice
SEARCH_ROOTS = ("src", ".claude/hooks", "skills", "infrastructure/stevedesktop")
SELFTEST_GLOB = "selftest*.py"

'''
o+=seg('RIMLUA_PY','def _certificate_red_seen')
o=o.rstrip()+'''


SPECIAL_INVOCATIONS = {
    "src/RimMandrake/Utils/rimplace/selftest.py": _rimplace,
    "skills/generating-rimworld-sprites/scripts/selftest.py": _sprite,
}


'''
o+=seg('def _only_names','def find_selftests').rstrip()+'''


def find_selftests() -> list[Path]:
    return sorted({p for root in SEARCH_ROOTS for p in (REPO_ROOT / root).rglob(SELFTEST_GLOB)})


'''
o+='''# --- the memory pen ---------------------------------------------------------------
# _HARNESS is None when uncontained (fallback / Mac / selftest fixtures), else a dict:
# {"slice_cg": "/sys/fs/cgroup/.../rm.slice/rm-harness.slice", "max": bytes}.
_HARNESS = None
_RUNNING: dict = {}          # Popen pid -> (estimate bytes) for tests in flight
# The scope unit names' counter, read ONCE per use: next() is atomic, so two pool threads never share a unit name
# (a duplicate unit -> systemd-run refuses -> CRASH).
_SEQ = itertools.count(1)


'''
o+=seg('def _rel','def estimate').rstrip()+'\n\n\n'
o+=seg('def admit','# Evidence context').rstrip()+'\n\n\n'
o+=seg('def _own_tmp','def _parser').rstrip()+'\n\n\n'
o=o.replace('_run_one(path: Path','run_one(path: Path').replace('def run_one_in','def _run_one_in')
o+=seg('_IMPORT_DIRS','_FHASH').rstrip()+'\n\n\n'
o+=seg('def _direct_deps','def _dep_files').rstrip()+'\n\n\n'
o+=seg("# A launched run's own",'def main').rstrip()+'\n\n\n'
o+='''def _parser():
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


'''
o+=seg('def _show','def report')+'\n\n'
r=seg('def report','STATE_DIR')
o+=r.rstrip()+'\n\n\n'
o+='\n'.join(L[ix('if __name__ =='):])
open(p,'w',encoding='utf-8').write(o)
