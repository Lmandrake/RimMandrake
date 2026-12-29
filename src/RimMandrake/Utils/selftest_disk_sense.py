#!/usr/bin/env python3
"""selftest_disk_sense.py -- the disk sense reads only; the seat tidy lands in its own unit
(design/specs/2026-11-22-disk-sense-reads-only/boundary.md). Hermetic: a temp seat clone with its bare origin, empty
role, pool and scratch roots, and ops_watch's store in a temp dir. Alarm filing is stubbed: nothing is filed,
fetched from the network or landed on a real remote."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
TMP = Path(tempfile.mkdtemp(prefix="selftest_disk_sense_"))
SEAT = TMP / "seat"
ORIGIN = TMP / "origin.git"
ROLES = TMP / "roles"
os.environ.update({
    "RM_SEAT_CLONE": str(SEAT), "RM_ROLE_CLONE_ROOT": str(ROLES),
    "RM_OPS_WATCH_DIR": str(TMP / "ops"), "RM_OPS_DISKS": "root=%s" % TMP,
    "RM_SCRATCH_REAP_RUNS": str(TMP / "reap.jsonl"), "RM_POOL_ROOT": str(TMP / "pool"),
    "RM_OBJSTORE_STATE": str(TMP / "objstate"), "RM_SCRATCH_ROOT": str(TMP / "scr"),
    "RM_SESSION_GLOB": str(TMP / "nosession*"), "SCRATCH_REAP_MIRRORS": str(ORIGIN),
    "RM_DATA_ROOT": str(TMP / "data"), "RM_TESTING_METRICS_DIR": str(TMP / "no_testing_metrics"),
    "METRONOME_DIR": str(TMP / "metronome"),
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
})
sys.path.insert(0, str(HERE))
import seat_dirt  # noqa: E402
import ops_watch as OW  # noqa: E402
OW.CENSUS_MAX_AGE_S = -1        # these cases read the censuses in the pass (the census record is selftest_ops_watch_census.py's)

FAILS = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def sh(*a, cwd=None):
    subprocess.run(list(a), cwd=cwd, check=True, capture_output=True)


def write(rel, text, age_s=0):
    p = SEAT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    if age_s:
        t = time.time() - age_s
        os.utime(p, (t, t))


def seat_with_landable_dirt():
    """The seat clone of 11:02 PST 2026-11-22: a conversation record, settled, that the tidy would land."""
    if not SEAT.exists():
        ROLES.mkdir(parents=True)
        sh("git", "init", "-q", "--bare", "-b", "main", str(ORIGIN))
        sh("git", "init", "-q", "-b", "main", str(SEAT))
        sh("git", "-C", str(SEAT), "remote", "add", "origin", str(ORIGIN))
        write("tracked.txt", "one\n")
        sh("git", "-C", str(SEAT), "add", "-A")
        sh("git", "-C", str(SEAT), "commit", "-q", "-m", "base")
        sh("git", "-C", str(SEAT), "push", "-q", "origin", "main")
    write("conversations/2026-11-22-1102-x.md", "record\n", age_s=(seat_dirt.SETTLE_MIN + 5) * 60)


class Spy:
    """Records every git fetch, land.sh and tidy the code under test starts, and lets none of them run."""

    def __init__(self):
        self.acts = []

    def __enter__(self):
        self.git, self.tidy, self.srun = seat_dirt.git, seat_dirt.tidy, seat_dirt.subprocess.run

        def git(clone, *a, **kw):
            if a and a[0] in ("fetch", "push", "pull"):
                self.acts.append("git " + a[0])
                return ""
            return self.git(clone, *a, **kw)

        def tidy(clone=None, *a, **kw):
            self.acts.append("tidy %s" % clone)
            return "nothing to land"

        def run(argv, *a, **kw):
            git_args = argv[1:] if argv and argv[0] == "git" else ()
            while git_args and git_args[0] == "-C":
                git_args = git_args[2:]
            is_fetch = bool(git_args and git_args[0] == "fetch")
            if is_fetch or any(str(x).endswith("land.sh") for x in argv):
                self.acts.append("run " + " ".join(map(str, argv[:3])))
                return subprocess.CompletedProcess(argv, 0, "", "")
            return self.srun(argv, *a, **kw)
        seat_dirt.git, seat_dirt.tidy, seat_dirt.subprocess.run = git, tidy, run
        return self

    def __exit__(self, *e):
        seat_dirt.git, seat_dirt.tidy, seat_dirt.subprocess.run = self.git, self.tidy, self.srun


def t_the_disk_sense_starts_no_fetch_and_no_landing():
    """The beat's own argv (metronome_phases.json sense: run --compose --file-alarms --metronome-gen N --family disk)
    with landable dirt in the seat clone: the disk collector reads the dirt and starts no fetch, land.sh or tidy."""
    seat_with_landable_dirt()
    import metronome
    from unittest.mock import patch

    # A recent flow record keeps this on the disk-only compose beat.
    OW.append(OW.COMPOSE_ALARM_FAMILY, {"t": time.time(), "points": {}})
    real_run = OW.run

    def replay_run(*a, **kw):
        if INSTANCE == "tidy-in-sense":
            seat_dirt.tidy(str(SEAT))
        result = real_run(*a, **kw)
        if INSTANCE == "fetch-in-sense":
            subprocess.run(["git", "fetch", "origin"], cwd=SEAT, check=True, capture_output=True)
        return result

    with Spy() as spy, patch.object(OW, "real_filer", return_value={}), \
            patch.object(metronome, "may_act", return_value=(True, "")):
        argv = ["run", "--compose", "--file-alarms", "--metronome-gen", "7", "--family", "disk"]
        if INSTANCE in ("tidy-in-sense", "fetch-in-sense"):
            with patch.object(OW, "run", replay_run):
                rc = OW.main(argv)
        else:
            rc = OW.main(argv)
    status = OW.read_json(OW.ops_dir() / "status.json") or {}
    sd = status.get("points", {}).get("disk.seat_dirt", {})
    check(rc == 0 and sd.get("m") == "MEASURED" and sd.get("v") == 0,
          "the-disk-sense-starts-no-fetch-and-no-landing: the reading is measured (rc %s, %s)" % (rc, sd))
    check(spy.acts == [], "the-disk-sense-starts-no-fetch-and-no-landing: no fetch, land or tidy (%s)" % spy.acts)


def t_the_seat_tidy_runs_in_its_own_unit():
    """`seat_dirt.py tidy --all --apply` tidies every clone; rm-seat-tidy.service runs it from the deploy, its timer
    exists, and ops_clocks.json names the timer as a clock."""
    seat_with_landable_dirt()
    (ROLES / "Designer" / ".git").mkdir(parents=True, exist_ok=True)
    seen, real = [], seat_dirt.tidy

    def tidy(clone=None, *a, **kw):
        seen.append(clone)
        if clone == str(SEAT):
            raise RuntimeError("land.sh exited 1: planted refusal")
        return "nothing to land"
    seat_dirt.tidy = tidy
    try:
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = seat_dirt.main(["tidy", "--all", "--apply"])
    finally:
        seat_dirt.tidy = real
    check(seen == [str(SEAT), str(ROLES / "Designer")],
          "the-seat-tidy-runs-in-its-own-unit: --all tidies every clone, past one that fails (%s)" % seen)
    check(rc != 0 and "planted refusal" in out.getvalue(),
          "the-seat-tidy-runs-in-its-own-unit: a failed clone exits non-zero and is named (rc %s)" % rc)
    sysd = HERE / "systemd"
    svc = (sysd / "rm-seat-tidy.service").read_text() if (sysd / "rm-seat-tidy.service").exists() else ""
    conf = json.loads((sysd / "ops_clocks.json").read_text())
    check("ExecStart=/home/mandrake/ClaudeWork/python/py %s/src/RimMandrake/Utils/seat_dirt.py tidy --all --apply" % conf["deploy"] in svc
          and (sysd / "rm-seat-tidy.timer").exists() and conf["clocks"].get("rm-seat-tidy") == "rm-seat-tidy.timer",
          "the-seat-tidy-runs-in-its-own-unit: the unit runs it from the deploy and is a clock")


def t_a_safe_path_the_tidy_left_counts_as_dirt():
    """A landable path older than TIDY_LATE_MIN counts in the reading's stale (a dead tidy unit alarms through
    disk.seat_dirt); a landable path younger than it does not."""
    seat_with_landable_dirt()
    late = getattr(seat_dirt, "TIDY_LATE_MIN", None)
    if late is None:
        check(False, "a-safe-path-the-tidy-left-counts-as-dirt: seat_dirt has no TIDY_LATE_MIN")
        return
    write("conversations/2026-11-22-1102-x.md", "record\n", age_s=(late + 5) * 60)
    r = seat_dirt.reading(str(SEAT))
    check(r["stale"] == 1 and r["landable"] == 1, "a-safe-path-the-tidy-left-counts-as-dirt: late -> stale (%s)" % r)
    write("conversations/2026-11-22-1102-x.md", "record\n", age_s=(seat_dirt.SETTLE_MIN + 5) * 60)
    r = seat_dirt.reading(str(SEAT))
    check(r["stale"] == 0 and r["landable"] == 1, "a-safe-path-the-tidy-left-counts-as-dirt: settled, not late (%s)" % r)


def t_a_closed_items_leftover_copy_is_removed_not_landed():
    """An untracked items/<ID>.md whose item origin has filed and closed (items/closed/<ID>.md on origin): a byte-identical
    copy is removed by the tidy and never landed (origin's check refuses it, and the refusal sank the whole land on
    2026-11-22); a copy that differs is not a safe class."""
    seat_with_landable_dirt()
    iid, jid = "RIMMANDRAKE_PLANT_CLOSED_LEFTOVER_SAME", "RIMMANDRAKE_PLANT_CLOSED_LEFTOVER_DIFFERS"
    wt = TMP / "origin_wt"
    if not wt.exists():
        sh("git", "clone", "-q", str(ORIGIN), str(wt))
    for i in (iid, jid):
        (wt / "infrastructure/state/items/closed").mkdir(parents=True, exist_ok=True)
        (wt / "infrastructure/state/items/closed" / (i + ".md")).write_text("# %s\nprose\n" % i)
    (wt / "infrastructure/state/ledger/events").mkdir(parents=True, exist_ok=True)
    (wt / "infrastructure/state/ledger/events/BENCH.jsonl").write_text(
        "".join(json.dumps({"event": "file", "id": i}) + "\n" for i in (iid, jid)))
    sh("git", "-C", str(wt), "add", "-A")
    sh("git", "-C", str(wt), "commit", "-q", "-m", "closed items")
    sh("git", "-C", str(wt), "push", "-q", "origin", "HEAD:main")
    sh("git", "-C", str(SEAT), "fetch", "-q", "origin")
    (SEAT / "conversations/2026-11-22-1102-x.md").unlink()
    write("infrastructure/state/items/%s.md" % iid, "# %s\nprose\n" % iid, age_s=2 * 3600)
    write("infrastructure/state/items/%s.md" % jid, "# %s\nedited prose\n" % jid, age_s=2 * 3600)
    c = seat_dirt.classify(str(SEAT))
    same, differs = "infrastructure/state/items/%s.md" % iid, "infrastructure/state/items/%s.md" % jid
    check(same not in c["landable"] and differs not in c["landable"],
          "a-closed-items-leftover-copy-is-removed-not-landed: neither copy is landable (%s)" % c)
    lands, real = [], seat_dirt.subprocess.run

    def run(argv, *a, **kw):
        if any(str(x).endswith("land.sh") for x in argv):
            lands.append(argv)
            return subprocess.CompletedProcess(argv, 0, "PUBLISHED x\n", "")
        return real(argv, *a, **kw)
    seat_dirt.subprocess.run = run
    try:
        r = seat_dirt.tidy(str(SEAT))
    finally:
        seat_dirt.subprocess.run = real
    check(not (SEAT / same).exists() and (SEAT / differs).exists() and not lands,
          "a-closed-items-leftover-copy-is-removed-not-landed: the identical copy is gone, the edited one stays, "
          "nothing landed (%s, lands %s)" % (r, len(lands)))
    (SEAT / differs).unlink()


def t_the_disk_reads_overlap():
    """The pool walk, the stranded-clone scan and each clone's seat_dirt reading wait on subprocesses: c_disk overlaps
    them, so its wall time is the slowest read, not their sum (the reads took 21-29 s in series at load 45 on
    2026-11-22, past the 15 s kill). Each stub read here sleeps 1 s: five of them in series would take 5 s."""
    import scratch_clone
    real = (scratch_clone.pool_reading, scratch_clone.scratch_stranded, seat_dirt.clones, seat_dirt.reading)

    def slow(v):
        def f(*a, **kw):
            time.sleep(1.0)
            return v
        return f
    calls = []

    def pool(*a, **kw):
        calls.append(kw)
        return slow_pool(*a, **kw)
    slow_pool = slow({"count": 0, "max_clones": 16, "gb": 0.0, "margin_gb": 300.0, "floor_gb": 210.0,
                                       "root_free_gb": 500.0, "oldest_h": 0.0, "breach": 0, "stranded": [],
                                       "unpushed": []})
    scratch_clone.pool_reading = pool
    scratch_clone.scratch_stranded = slow({"stranded": []})
    seat_dirt.clones = lambda *a, **kw: ["/x/a", "/x/b", "/x/c"]
    seat_dirt.reading = slow({"stale": 0, "fresh": 0, "landable": 0, "stale_paths": [], "tidy_late": 0})
    # c_disk also waits for two ssh readings of other hosts. Unstubbed, this timed the network (3.7 s, 2026-12-29).
    ssh = (OW.load_reading, OW.rimworld_version_reading)
    OW.load_reading = OW.rimworld_version_reading = lambda *a, **kw: {}
    try:
        t0 = time.time()
        d = OW.c_disk(time.time(), OW.load_rules(), {})
        wall = time.time() - t0
    finally:
        scratch_clone.pool_reading, scratch_clone.scratch_stranded, seat_dirt.clones, seat_dirt.reading = real
        OW.load_reading, OW.rimworld_version_reading = ssh
    check(d["disk.pool_breach"]["m"] == "MEASURED" and d["disk.pool_breach"]["v"] == 0
          and d["disk.seat_dirt"]["v"] == 0, "the-disk-reads-overlap: the readings still read (%s, %s)"
          % (d["disk.pool_breach"], d["disk.seat_dirt"]))
    check(wall < 2.5, "the-disk-reads-overlap: five 1 s reads took %.1f s (in series: 5 s)" % wall)
    check(calls == [{"cached_sizes": True}], "the-disk-reads-overlap: the pool is read with its recent sizes (%s)" % calls)


def _shard_test(fn, promise, *a):
    """Run one function of selftest_seat_dirt_ledger_append and take its fails as this promise's."""
    import selftest_seat_dirt_ledger_append as S
    S.FAILS.clear()
    getattr(S, fn)(*a)
    check(not S.FAILS, "%s: %s%s" % (promise, fn, (" %s" % S.FAILS) if S.FAILS else ""))


def t_the_tidy_lands_a_shards_lines_never_the_whole_shard():
    _shard_test("race", "the-tidy-lands-a-shards-lines-never-the-whole-shard", "exit 0")
    _shard_test("race", "the-tidy-lands-a-shards-lines-never-the-whole-shard",
                "echo 'pre-push REFUSED (ledger_lint) on x: NOT_APPEND' >&2; exit 1")


def t_a_ring_names_its_paths():
    _shard_test("names", "a-ring-names-its-paths")


# `tidy-in-sense` replays the instance (RIMMANDRAKE_SKIP_SEAT_DIRT_FETCH_IN_CLEAN_CLONE, 2026-11-22: the sense fetched and
# landed inside its 15 s kill on every beat) and fails. `fetch-in-sense` plants a direct fetch with cwd set to the clone.
# With no argument the real code is checked.
INSTANCE = sys.argv[1] if len(sys.argv) > 1 else ""


def t_the_censuses_are_carried_with_their_age():
    """The census record and its clock live in their own guard file, which keeps its own store; this check runs it whole
    and also holds that the clock's unit is in the folder and named in ops_clocks.json."""
    r = subprocess.run([sys.executable, str(HERE / "selftest_ops_watch_census.py")], capture_output=True, text=True,
                       timeout=600)     # danger: a hung child holds the door; longest: under 2 s
    last = (r.stdout.strip().splitlines() or [""])[-1]
    check(r.returncode == 0 and last.endswith("0 failed"), "the-censuses-are-carried-with-their-age: the guard passes (rc %s, %s)"
          % (r.returncode, "; ".join(ln for ln in r.stdout.splitlines() if ln.startswith("FAIL"))[:400]))
    units = HERE / "systemd"
    clocks = json.loads((units / "ops_clocks.json").read_text())["clocks"]
    check((units / "rm-ops-census.service").is_file() and (units / "rm-ops-census.timer").is_file()
          and clocks.get("rm-ops-census") == "rm-ops-census.timer",
          "the-censuses-are-carried-with-their-age: rm-ops-census's service and timer exist and ops_clocks.json names the timer")


def _unit_memory_setting(text, key):
    """-> (bytes or None, the contiguous # comment block immediately above `key=...`)."""
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        m = re.fullmatch(r"%s=(\d+)([KMG]?)\s*" % re.escape(key), ln)
        if m:
            above = []
            for prev in reversed(lines[:i]):
                if not prev.startswith("#"):
                    break
                above.append(prev)
            return int(m.group(1)) * {"": 1, "K": 1 << 10, "M": 1 << 20, "G": 1 << 30}[m.group(2)], "\n".join(above)
    return None, ""


def t_the_census_unit_reclaims_cache_below_its_hard_limit():
    """OPS_TIMER_COST_OVER_LINE_FHMA (2026-12-15): rm-ops-census.service reads 26 git clones (257 MiB anon, 7.4 GiB
    reclaimable page cache and slab uncapped). With hard MemoryMax=2G and no MemoryHigh, every run hit 2G, swapped
    up to 91 MiB, and transiently overshot MemoryMax by 184 KiB (2147672064 > 2147483648) under cgroup v2 batching."""
    text = (HERE / "systemd" / "rm-ops-census.service").read_text(encoding="utf-8")
    hi, hi_why = _unit_memory_setting(text, "MemoryHigh")
    mx, mx_why = _unit_memory_setting(text, "MemoryMax")
    check(hi is not None and (1 << 30) <= hi <= (4 << 30),
          "the-census-unit-reclaims-cache-below-its-hard-limit: MemoryHigh=%s between 1G and 4G" % (hi,))
    check("danger=" in hi_why,
          "the-census-unit-reclaims-cache-below-its-hard-limit: MemoryHigh names danger= beside it")
    check(mx is not None and hi is not None and mx >= hi + (1 << 30),
          "the-census-unit-reclaims-cache-below-its-hard-limit: MemoryMax=%s at least 1G above MemoryHigh=%s" % (mx, hi))
    check("danger=" in mx_why,
          "the-census-unit-reclaims-cache-below-its-hard-limit: MemoryMax names danger= beside it")
    # Also confirm the parser rejects a bare MemoryMax=2G unit (the pre-fix bug).
    bad_hi, _ = _unit_memory_setting("[Service]\nMemoryMax=2G\n", "MemoryHigh")
    bad_mx, bad_why = _unit_memory_setting("[Service]\nMemoryMax=2G\n", "MemoryMax")
    check(bad_hi is None and bad_mx == (2 << 30) and "danger=" not in bad_why,
          "the-census-unit-reclaims-cache-below-its-hard-limit: bare MemoryMax=2G without MemoryHigh/danger= is detected")


def main():
    for t in (t_the_disk_sense_starts_no_fetch_and_no_landing, t_the_censuses_are_carried_with_their_age,
              t_the_census_unit_reclaims_cache_below_its_hard_limit, t_the_seat_tidy_runs_in_its_own_unit,
              t_a_safe_path_the_tidy_left_counts_as_dirt, t_a_closed_items_leftover_copy_is_removed_not_landed,
              t_the_disk_reads_overlap, t_the_tidy_lands_a_shards_lines_never_the_whole_shard, t_a_ring_names_its_paths):
        try:
            t()
        except (Exception, SystemExit) as e:  # noqa: BLE001  a test that raises (argparse exits) is a red, named
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("selftest_disk_sense: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
