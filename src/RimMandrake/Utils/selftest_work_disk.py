#!/usr/bin/env python3
"""selftest_work_disk.py -- a job type decides its disk, in one place, and the disk floor reads that disk.

Page: design/specs/2026-12-11-stevedesktop-two-disks/boundary.md. Line RIMMANDRAKE_STEVEDESKTOP_TWO_DISKS_MEASURE_THEN_PLACE.
The instance: on 2026-12-11 the pool floor of SteveDesktop's 80 GiB fast disk refused every new run for a morning while
its large volume had 894 GB free, and the router worded the refusal "no free Claude slots".

Two pool roots are made in a temporary directory. Which filesystem a path is on is the one machine fact, and only
work_disk._dev and scratch_clone.root_free_bytes are patched for it."""
import json
import os
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
import work_disk as WD          # noqa: E402
import scratch_clone as SC      # noqa: E402
import detached_helper as DH    # noqa: E402
import list_dispatch as LD      # noqa: E402
import work_router as WR        # noqa: E402

FAILS = []
ENV_KEYS = ("RM_BIG_ROOT", "RM_BIG_KINDS", "RM_DETACHED_POOL", "RM_POOL_ROOT", "RM_SCRATCH_ROOT", "RM_POOL_FLOOR_GB",
            "RM_POOL_MAX_CLONES", "RM_CHECK_TMPDIR", "TMPDIR")


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


class Fixture:
    """A fast root F and a big root B in a temporary directory, the modules pointed at them."""

    def __init__(self, td, kinds="helper"):
        self.F, self.B = Path(td) / "fast", Path(td) / "big"
        for p in (self.F / "runs" / "clones", self.B / "runs" / "clones"):
            p.mkdir(parents=True)
        self.saved = [(WD, "FAST_ROOT", WD.FAST_ROOT), (WD, "_dev", WD._dev), (SC, "pool_root", SC.pool_root),
                      (SC, "RM", SC.RM), (SC, "root_free_bytes", SC.root_free_bytes), (DH, "pool_root", DH.pool_root)]
        self.env = {k: os.environ.get(k) for k in ENV_KEYS}
        for k in ENV_KEYS:
            os.environ.pop(k, None)
        WD.FAST_ROOT = self.F
        WD._dev = lambda p: 2 if str(Path(p)).startswith(str(self.B)) else 1
        SC.pool_root = lambda: self.F / "runs" / "clones"
        SC.RM = self.F
        DH.pool_root = lambda: str(self.F / "runs")
        os.environ["RM_BIG_ROOT"] = str(self.B)
        os.environ["RM_BIG_KINDS"] = kinds

    def clone(self, root, name):
        c = root / "runs" / "clones" / name
        (c / ".git").mkdir(parents=True)
        return c

    def close(self):
        for mod, attr, v in self.saved:
            setattr(mod, attr, v)
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def t_a_kind_on_the_big_list_goes_to_the_big_root(fx):
    w = "a-kind-on-the-big-list-goes-to-the-big-root: "
    check(Path(DH.pool_root_for(False)) == fx.B / "runs", w + "a helper's pool root is <RM_BIG_ROOT>/runs")
    check(Path(DH.pool_root_for(True)) == fx.F / "runs", w + "a mod run's pool root stays the fast one")
    check(Path(DH.clone_dest("ITEM.det", False)) == fx.B / "runs" / "clones" / "ITEM.det",
          w + "a new helper clone's path is under the big root's clones")
    check(SC.pool_root_for("helper") == fx.B / "runs" / "clones" and SC.pool_root_for("mod") == fx.F / "runs" / "clones",
          w + "scratch_clone names the same roots")
    os.environ["RM_BIG_KINDS"] = "helper,scratch"
    check(SC.scratch_root() == fx.B / "scratch", w + "with scratch on the list, scratch trees go to <RM_BIG_ROOT>/scratch")


def t_no_big_root_changes_nothing(fx):
    w = "no-big-root-changes-nothing: "
    os.environ.pop("RM_BIG_ROOT")
    os.environ["RM_BIG_KINDS"] = "helper,tip"  # stale placement from a two-disk setup
    check(all(WD.root_for(k) == fx.F for k in WD.KINDS), w + "every kind reads the fast root")
    check([Path(r) for r in DH.pool_roots()] == [fx.F / "runs"], w + "one pool root")
    check(Path(DH.pool_root_for(False)) == fx.F / "runs", w + "a helper's clone stays on the fast pool")
    check(SC.scratch_root() == fx.F / "scratch", w + "scratch stays at <RM>/scratch")
    os.environ["RM_BIG_KINDS"] = "helper"
    os.environ["RM_BIG_ROOT"] = str(fx.F / "runs")      # a big root on the fast disk is no second disk
    check(WD.big_root()[0] is None and "same filesystem" in WD.big_root()[1], w + "a big root on the same disk places nothing")


def t_an_unknown_kind_is_refused(fx):
    w = "an-unknown-kind-is-refused: "
    try:
        WD.root_for("tip")
        check(False, w + "root_for('tip') raised")
    except WD.UnknownKind as e:
        check("helper" in str(e) and "mod" in str(e), w + "root_for('tip') raises and names the kinds")
    os.environ["RM_BIG_KINDS"] = "helper,tip"
    try:
        WD.big_kinds()
        check(False, w + "a bad RM_BIG_KINDS raised")
    except WD.UnknownKind as e:
        check("tip" in str(e), w + "a bad RM_BIG_KINDS raises, naming the bad kind")


def _free(fx, fast_gb, big_gb):
    SC.root_free_bytes = lambda path=None: int((big_gb if str(path or "").startswith(str(fx.B)) else fast_gb) * 1e9)


def t_the_floor_reads_the_disk_the_clone_goes_to(fx):
    w = "the-floor-reads-the-disk-the-clone-goes-to: "
    os.environ["RM_POOL_FLOOR_GB"] = "12"
    fx.clone(fx.F, "A.det")
    _free(fx, fast_gb=3, big_gb=800)
    big_new = fx.B / "runs" / "clones" / "NEW.det"
    fast_new = fx.F / "runs" / "clones" / "NEW.det"
    check(SC.pool_admit(big_new) is None, w + "a clone on the big root is admitted while the fast disk is under its floor")
    why = SC.pool_admit(fast_new) or ""
    check(why.startswith("disk floor") and str(fast_new.parent) in why,
          w + "a clone on the fast disk is refused by the fast disk's floor, naming that disk (%s)" % why[:80])
    _free(fx, fast_gb=300, big_gb=3)
    why = SC.pool_admit(big_new) or ""
    check(why.startswith("disk floor") and str(big_new.parent) in why,
          w + "the big root's own room refuses a clone there, the fast disk's room aside")


def t_the_floor_reserves_the_largest_clone(fx):
    w = "the-floor-reads-the-disk-the-clone-goes-to: "
    os.environ["RM_POOL_FLOOR_GB"] = "12"
    b = fx.clone(fx.B, "B.det")
    (b / "work").write_bytes(b"x" * 1024 * 1024)
    _free(fx, fast_gb=300, big_gb=12.0005)
    why = SC.pool_admit(b.parent / "NEW.det") or ""
    check(why.startswith("disk floor") and str(b.parent) in why,
          w + "500 KB over the floor cannot reserve space for the 1 MiB clone (%s)" % why)


def t_the_count_cap_counts_both_roots(fx):
    w = "the-count-cap-counts-both-roots: "
    os.environ["RM_POOL_FLOOR_GB"] = "1"
    os.environ["RM_POOL_MAX_CLONES"] = "2"
    _free(fx, fast_gb=300, big_gb=800)
    fx.clone(fx.F, "A.det")
    fx.clone(fx.B, "B.det")
    why = SC.pool_admit(fx.B / "runs" / "clones" / "NEW.det") or ""
    check(why.startswith("pool full: 2 clones"), w + "one clone on each disk fills a cap of 2 (%s)" % why[:60])


def t_a_clone_is_found_in_either_root(fx):
    w = "a-clone-is-found-in-either-root: "
    b = fx.clone(fx.B, "ITEM.det")
    f = fx.clone(fx.F, "OTHER.det")
    check(DH.find_clone("ITEM.det") == str(b), w + "a clone on the big root is found")
    check(DH.find_clone("OTHER.det") == str(f), w + "a clone on the fast root is found")
    check(DH.find_clone("NONE.det") is None, w + "no clone: None")
    check(DH.clone_dest("ITEM.det", True) == str(b), w + "a clone that stands is used where it stands")


def t_a_run_owns_its_clone_in_either_root(fx):
    w = "a-run-owns-its-clone-in-either-root: "
    b = fx.clone(fx.B, "ITEM.det")
    check(DH.owns_clone({"item": "ITEM", "clone": str(b), "clone_how": "made " + str(b)}),
          w + "a made clone on the big root is the run's own")
    check(not DH.owns_clone({"item": "ITEM", "clone": str(fx.B / "elsewhere" / "ITEM.det"), "clone_how": "made x"}),
          w + "a clone outside both pools is not")
    check(DH.clone_lock_path(str(b)) == str(fx.F / "runs" / "clones" / "ITEM.det.lock"),
          w + "one lock per name, on the fast pool")
    import run_store as R
    seen = {}

    class FakeEffects:
        def __init__(self, rules, store):
            seen["store"] = store.root
            self.clones_dir = None

        def remove_clone(self, st, before=None):
            seen["clones_dir"] = self.clones_dir
            return None
    saved = R.Effects, R.rules
    R.Effects, R.rules = FakeEffects, (lambda: {})
    try:
        DH.evict_clone("ITEM", str(b))
    finally:
        R.Effects, R.rules = saved
    check(Path(seen.get("store", "")) == fx.F / "runs" and Path(seen.get("clones_dir") or "") == fx.B / "runs" / "clones",
          w + "the return evicts through the one store, in the clone's own root (%s)" % seen)


def t_the_refusal_names_the_disk(fx):
    w = "the-refusal-names-the-disk: "
    host = {"live_account": "lukas", "load_open": True, "gate": True, "free_slots": 0, "slots_stale": False,
            "pool_wait": "SteveDesktop, read now: disk floor: 3.2 GB free on the filesystem for /x"}
    quota = {"left": 50, "line": 10, "session": {}}
    said = WR._claude_wait_reason("SteveDesktop", host, quota, {}, None) or ""
    check("disk floor" in said and "no free Claude slots" not in said, w + "the wait text is the disk floor (%s)" % said)
    host2 = dict(host, free_slots=2, pool_wait=None, pool_more_mod=0,
                 pool_why_mod="SteveDesktop, read now: disk floor: 3 GB free on the filesystem for /home/mandrake/rm/runs/clones")
    said = WR._claude_wait_reason("SteveDesktop", host2, quota, {"mod": "Pyrelands"}, None) or ""
    check("disk floor" in said and "/home/mandrake/rm" in said, w + "a mod run waits on the fast disk's floor (%s)" % said[:70])
    check(WR._claude_wait_reason("SteveDesktop", host2, quota, {}, None) is None, w + "a helper still starts then")
    probe = {"refusal": None, "margin_bytes": int(40e9), "refusal_mod": "disk floor: 3 GB free on the filesystem for /f",
             "margin_bytes_mod": -1, "timer": {"new_clone_gb": 2.0}}
    fake = lambda argv, **kw: types.SimpleNamespace(returncode=0, stdout=json.dumps(probe), stderr="")  # noqa: E731
    pr = LD.pool_room("SteveDesktop", runner=fake)
    v = pr.value if pr.ok else {}
    check(v.get("more") == 21 and v.get("more_mod") == 0 and "disk floor" in (v.get("why_mod") or ""),
          w + "the host probe reads the helper disk and the mod disk apart (%s)" % v)


def t_a_scratch_clone_is_returned_from_either_root(fx):
    w = "a-scratch-clone-is-returned-from-either-root: "
    check(WD.scratch_roots() == [fx.F / "scratch", fx.B / "scratch"], w + "both scratch folders are scratch roots")
    os.environ["RM_SCRATCH_ROOT"] = str(fx.F / "own")
    check(WD.scratch_roots() == [fx.F / "own"], w + "a named RM_SCRATCH_ROOT is the only one")
    os.environ.pop("RM_SCRATCH_ROOT")
    import job_clone_return as J
    c = fx.B / "scratch" / "CODEX" / "cx-job1"
    (c / ".git").mkdir(parents=True)
    job = fx.F / "jobs" / "job1"
    job.mkdir(parents=True)
    r = J.return_clone(str(c), job, item="ITEM")
    check("outside the job's scratch clones" not in str(r.get("reason", "")),
          w + "a Codex job clone in the big scratch root passes the return's place guard (%s)" % str(r)[:120])
    import clone_park
    import outside_reviewer_keeper as ORK
    import run_store as R
    rev_big = fx.B / "scratch" / "BENCH" / "gemini-outside-reviewer-1"
    rev_fast = fx.F / "scratch" / "BENCH" / "gemini-outside-reviewer-2"
    rev_out = fx.B / "elsewhere" / "gemini-outside-reviewer-3"
    for p in (rev_big, rev_fast, rev_out):
        (p / ".git").mkdir(parents=True)
    removed = []

    class FakeEffects:
        def __init__(self, rules, store):
            pass

        def bundle_clone(self, unit, path, upstream="origin/main"):
            return None

    saved = R.Effects, R.Store, clone_park.remove_tree
    R.Effects, R.Store, clone_park.remove_tree = FakeEffects, (lambda: None), (lambda p: removed.append(p) or None)
    try:
        rb = ORK._default_return_clone(str(rev_big), "unit-big")
        rf = ORK._default_return_clone(str(rev_fast), "unit-fast")
        ro = ORK._default_return_clone(str(rev_out), "unit-out")
    finally:
        R.Effects, R.Store, clone_park.remove_tree = saved
    check(rb.get("status") == "freed" and str(rev_big.resolve()) in removed,
          w + "outside_reviewer_keeper accepts a scratch clone in the big root (%s)" % rb)
    check(rf.get("status") == "freed" and str(rev_fast.resolve()) in removed,
          w + "outside_reviewer_keeper accepts a scratch clone in the fast root (%s)" % rf)
    check(ro.get("status") == "kept" and "outside scratch clones" in str(ro.get("reason", "")),
          w + "outside_reviewer_keeper still refuses a clone outside both scratch roots (%s)" % ro)


def t_a_check_writes_its_temp_files_on_the_fast_disk(fx):
    w = "a-check-writes-its-temp-files-on-the-fast-disk: "
    import publish as P
    os.environ["TMPDIR"] = str(fx.B / "seat-tmp")
    check(P.door_env().get("TMPDIR") == str(fx.B / "seat-tmp"), w + "with no RM_CHECK_TMPDIR a check keeps the seat's TMPDIR")
    want = fx.F / "scratch" / "check-tmp"
    os.environ["RM_CHECK_TMPDIR"] = str(want)
    check(P.door_env().get("TMPDIR") == str(want) and want.is_dir(),
          w + "with RM_CHECK_TMPDIR a check's TMPDIR is that folder, made when missing")


def main():
    tests = (t_a_kind_on_the_big_list_goes_to_the_big_root, t_no_big_root_changes_nothing, t_an_unknown_kind_is_refused,
             t_the_floor_reads_the_disk_the_clone_goes_to, t_the_floor_reserves_the_largest_clone,
             t_the_count_cap_counts_both_roots,
             t_a_clone_is_found_in_either_root, t_a_run_owns_its_clone_in_either_root, t_the_refusal_names_the_disk,
             t_a_check_writes_its_temp_files_on_the_fast_disk, t_a_scratch_clone_is_returned_from_either_root)
    for t in tests:
        with tempfile.TemporaryDirectory(prefix="selftest_work_disk_") as td:
            fx = Fixture(td)
            try:
                t(fx)
            except Exception as e:  # noqa: BLE001 - a crash is a FAIL line, never a silent stop
                check(False, "%s crashed: %s: %s" % (t.__name__, type(e).__name__, e))
            finally:
                fx.close()
    print("FAILED: %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
