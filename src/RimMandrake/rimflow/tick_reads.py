#!/usr/bin/env python3
"""tick_reads.py: what one DRY Dispatch tick reads, and what it costs.

Page: design/specs/2026-12-11-dispatch-tick-reads/boundary.md. Item (direct line):
RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND.

    python3 src/RimMandrake/rimflow/tick_reads.py [--root R] [--top N] [--json]

Runs `maturation_dispatch.tick(root, load_cfg(), apply=False)` twice, each in a child process of its own:
  - an untraced pass, for the wall seconds, the opens and megabytes of each file, the whole-ledger scans, the
    `model.replay` and `model.read` calls, the subprocesses and the peak RSS;
  - a pass under tracemalloc, for the peak traced Python memory (tracing slows the tick, so its wall is not the one
    reported).
A dry tick launches nothing and writes no state.json, reading.json or ticks.jsonl (maturation_dispatch._tick writes
those only with apply). It reads the live state of this machine's dispatcher directory.

"Megabytes opened" is the size of each file at the moment it is opened, summed over its opens: a file opened and read
to its end costs that much; one opened and only seeked into costs less. A whole-ledger scan is one open of every ledger
file (model.ledger_files()); the count printed is the opens of the least-opened ledger file, and the most-opened one is
printed beside it.

Exit 0: both passes ran and printed their reading. Exit 2: a pass did not end with a reading (its error is printed):
the tick was not measured, which is no finding about the tick.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MARK = "TICK_READS_JSON "


def _wrap(mod, name, counts, secs):
    """Count calls and seconds of mod.name (module attribute: callers that call it through the module see the wrap)."""
    fn = getattr(mod, name, None)
    if fn is None:
        return
    key = "%s.%s" % (mod.__name__, name)
    counts[key] = 0
    secs[key] = 0.0

    def wrapped(*a, **k):
        counts[key] += 1
        t = time.time()
        try:
            return fn(*a, **k)
        finally:
            secs[key] += time.time() - t
    setattr(mod, name, wrapped)


class Reads:
    """The audit-hook accounting: opens and megabytes of each path opened for reading, and the subprocesses started.
    hook() is what sys.addaudithook takes; a selftest calls it by hand."""

    def __init__(self):
        self.opens = collections.Counter()
        self.mb = collections.Counter()
        self.procs = []
        self._busy = False

    def hook(self, event, args):
        if self._busy:
            return
        if event == "open":
            path, mode = args[0], args[1]
            if isinstance(path, int) or path is None:
                return
            if isinstance(mode, str) and any(c in mode for c in "wax+"):
                return
            if mode is None and isinstance(args[2], int) and args[2] & (os.O_WRONLY | os.O_RDWR):
                return
            self._busy = True
            try:
                p = os.path.abspath(os.fsdecode(path))
                self.opens[p] += 1
                try:
                    self.mb[p] += os.stat(p).st_size / 1048576.0
                except OSError:
                    pass
            finally:
                self._busy = False
        elif event == "subprocess.Popen":
            self.procs.append(" ".join(str(x) for x in (args[1] or [])[:3]) if isinstance(args[1], (list, tuple))
                              else str(args[1])[:80])

    def ledger(self, files):
        """-> {ledger_files, ledger_opens, ledger_scans_min, ledger_scans_max} over these ledger files: a whole scan
        opens each of them once, so the least-opened file's count is the count of whole scans."""
        n = [self.opens.get(os.path.abspath(f), 0) for f in files]
        return {"ledger_files": len(n), "ledger_opens": sum(n), "ledger_scans_min": min(n) if n else None,
                "ledger_scans_max": max(n) if n else None}


def _load1():
    """The 1-minute load at the end of the tick, through the one load reader (machine_line.loadavg). Under the door's
    flag the live load is not read: the result is nan, which text() prints as "nan" (no reading), never as a load."""
    import machine_line
    import test_process
    try:
        return machine_line.loadavg()[0]
    except test_process.TestReadLiveState:
        return float("nan")


def one(root, trace, profile=0):
    """-> the reading of one dry tick in this process (a dict). profile: also the top `profile` functions by
    cumulative seconds (cProfile), in "profile"."""
    sys.path.insert(0, HERE)
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    rr = Reads()
    opens, mb, procs = rr.opens, rr.mb, rr.procs
    sys.addaudithook(rr.hook)
    if trace:
        import tracemalloc
        tracemalloc.start()
    t0 = time.time()
    import maturation_dispatch as MD
    import model
    import ledger_index as LI
    import maturation_now as MN
    import maturation as M
    import fleet_mods as FM
    counts, secs = {}, {}
    for mod, name in ((model, "replay"), (model, "read"), (model, "read_clone"), (MN, "gather"),
                      (MN, "add_ingame"), (MN, "live_facts"), (FM, "ledger"), (MD, "gather"),
                      (M, "ledger_items_caused_by"), (M, "build_facts")):
        _wrap(mod, name, counts, secs)
    t_import = time.time() - t0
    prof = None
    if profile:
        import cProfile
        prof = cProfile.Profile()
        prof.enable()
    import resource
    t1 = time.time()
    c0 = resource.getrusage(resource.RUSAGE_SELF)
    k0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    rd = MD.tick(root, MD.load_cfg(), False)
    wall = time.time() - t1
    c1 = resource.getrusage(resource.RUSAGE_SELF)
    k1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = (c1.ru_utime + c1.ru_stime) - (c0.ru_utime + c0.ru_stime)
    cpu_children = (k1.ru_utime + k1.ru_stime) - (k0.ru_utime + k0.ru_stime)
    top = None
    if prof is not None:
        prof.disable()
        import io
        import pstats
        buf = io.StringIO()
        pstats.Stats(prof, stream=buf).sort_stats("cumulative").print_stats(profile)
        top = buf.getvalue()
    peak = None
    if trace:
        import tracemalloc
        peak = tracemalloc.get_traced_memory()[1] / 1048576.0
        tracemalloc.stop()
    decisions = {m: (r or {}).get("decision") for m, r in sorted((rd.get("mods") or {}).items())
                 if isinstance(r, dict)}
    return {"root": root, "trace": trace, "wall_s": round(wall, 2), "import_s": round(t_import, 2),
            "cpu_s": round(cpu, 2), "cpu_children_s": round(cpu_children, 2), "load": _load1(),
            "peak_traced_mb": round(peak, 1) if peak is not None else None,
            "maxrss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1),
            "paths": len(opens), "opens": sum(opens.values()), "mb_opened": round(sum(mb.values()), 1),
            **rr.ledger(model.ledger_files(LI.head_path(root))),
            "calls": counts, "call_s": {k: round(v, 2) for k, v in secs.items()},
            "subprocesses": len(procs), "subprocess_heads": collections.Counter(procs).most_common(8),
            "files": sorted(([p, opens[p], round(mb[p], 1)] for p in opens), key=lambda x: -x[2]),
            "decisions": decisions, "launched": rd.get("launched"), "profile": top}


CHILD_LIMIT_S = 3600


def run_child(root, trace, profile=0):
    """-> (reading, None) | (None, why): one pass in a child process (its own memory and its own imports).
    CHILD_LIMIT_S guards a pass that never returns: it would hold this instrument, and any test that calls it, with
    no reading. The limit is over 10 times the longest dry tick measured (115 s traced, 2026-12-11). A pass that
    meets it is UNMEASURED, with the limit named as the cause."""
    cmd = [sys.executable, os.path.abspath(__file__), "--one", "--root", root] + (["--trace"] if trace else []) + (
        ["--profile", str(profile)] if profile else [])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=CHILD_LIMIT_S)
    except subprocess.TimeoutExpired:
        return None, "UNMEASURED: pass %s met the limit of %d s (CHILD_LIMIT_S) and was stopped" % (
            "traced" if trace else "untraced", CHILD_LIMIT_S)
    for ln in reversed((r.stdout or "").splitlines()):
        if ln.startswith(MARK):
            return json.loads(ln[len(MARK):]), None
    return None, "pass %s exited %s with no reading: %s" % ("traced" if trace else "untraced", r.returncode,
                                                             ((r.stderr or "") + (r.stdout or ""))[-2000:])  # cut-ok: the tail of a failed pass's output names its fault


def text(plain, traced, top):
    out = ["dry tick of %s" % plain["root"],
           "wall: %.1f s (untraced; imports %.1f s more); CPU %.1f s in the tick, %.1f s in its subprocesses; load "
           "average %.1f at its end" % (plain["wall_s"], plain["import_s"], plain["cpu_s"], plain["cpu_children_s"],
                                        plain["load"]),
           "peak traced memory: %s MB (tracemalloc pass); peak RSS %s MB (untraced pass)" % (
               traced["peak_traced_mb"] if traced else "UNMEASURED", plain["maxrss_mb"]),
           "opened: %d paths, %d opens, %.0f MB" % (plain["paths"], plain["opens"], plain["mb_opened"]),
           "whole-ledger scans: %s (least-opened of %d ledger files; most-opened %s; %d ledger opens)" % (
               plain["ledger_scans_min"], plain["ledger_files"], plain["ledger_scans_max"], plain["ledger_opens"]),
           "model.replay calls: %s; model.read calls: %s" % (plain["calls"].get("model.replay"),
                                                            plain["calls"].get("model.read")),
           "subprocesses: %d" % plain["subprocesses"],
           "calls (count, seconds):"]
    for k in sorted(plain["calls"]):
        out.append("  %-40s %4d  %7.2f s" % (k, plain["calls"][k], plain["call_s"].get(k, 0.0)))
    out.append("files by megabytes opened (opens, MB):")
    for p, n, m in plain["files"][:top]:
        out.append("  %5d  %8.1f  %s" % (n, m, p))
    out.append("decisions: %s" % json.dumps(plain["decisions"], sort_keys=True))
    if plain.get("profile"):
        out.append(plain["profile"])
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=REPO)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--one", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--trace", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--profile", type=int, default=0, help="also print the top N functions by cumulative seconds "
                    "(cProfile, in the untraced pass: its wall then includes the profiler's cost)")
    ap.add_argument("--untraced-only", action="store_true", help="skip the tracemalloc pass")
    o = ap.parse_args(argv)
    root = os.path.abspath(o.root)
    if o.one:
        print(MARK + json.dumps(one(root, o.trace, o.profile)), flush=True)
        return 0
    plain, why = run_child(root, False, o.profile)
    if plain is None:
        print("UNMEASURED: " + why)
        return 2
    traced = None
    if not o.untraced_only:
        traced, why = run_child(root, True)
        if traced is None:
            print("UNMEASURED (traced pass): " + why)
    if o.json:
        print(json.dumps({"untraced": plain, "traced": traced}, indent=1))
    else:
        print(text(plain, traced, o.top))
    return 0 if (traced or o.untraced_only) else 2


if __name__ == "__main__":
    sys.exit(main())
