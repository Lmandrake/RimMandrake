#!/usr/bin/env python3
"""selftest_run_tmp.py — the per-run TMPDIR (run_tmp.py, TMP_SCRATCH_ENFORCE_MUTANTS_CLEAN_UP) on a temp root only.

Proves: prepare makes a fresh 0700 dir; the launch argv carries TMPDIR/TMP/TEMP; a dead unit's dir goes, an active or
unknown one stays, a young one stays, a dir some process of ours uses (env or cwd) stays, a dead dir with a .git stays
as work, a crash's .reaping pin goes, a pid-name dir stays while its pid lives and goes after, drop(mine=True) frees
the owner's own dir.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FAILS = []


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


class R:
    def __init__(self, rc, out):
        self.returncode, self.stdout, self.stderr = rc, out, ""


def fake_systemctl(states):
    def run(argv, **kw):
        units = argv[argv.index("--") + 1:]
        return R(0, "\n\n".join("Id=%s\nActiveState=%s" % (u, states.get(u, "inactive")) for u in units) + "\n")
    return run


def old(d, s=3600):
    """ctime cannot be set back, so the sweeps below look from LATER (now=LATER()) instead; the young dir is made last."""
    t = time.time() - s
    os.utime(d, (t, t))


def LATER():
    return time.time() + 3600


def main():
    base = tempfile.mkdtemp(prefix="selftest_run_tmp_")
    os.environ["RM_RUN_TMP_ROOT"] = os.path.join(base, "runs")
    import run_tmp
    rt = run_tmp.root()
    try:
        d = run_tmp.prepare("rm-detached-work-abc-g1")
        ok(os.path.isdir(d) and (os.stat(d).st_mode & 0o777) == 0o700, "prepare makes a 0700 dir")
        open(os.path.join(d, "junk"), "w").close()
        d2 = run_tmp.prepare("rm-detached-work-abc-g1", runner=fake_systemctl({}))
        ok(d2 == d and os.listdir(d) == [], "prepare again starts empty (a relaunch inherits nothing)")
        try:
            run_tmp.path("../x")
            ok(False, "a name with a slash is refused")
        except ValueError:
            ok(True, "a name with a slash is refused")

        import role_launch
        argv = role_launch.launch_argv({"seat": "BENCH", "model": "m", "name": "R", "clone": base, "run_max_s": 1800}, "u1", "msg", "o", "e",
                                       "claude", tmpdir=d)
        sets = [argv[i + 1] for i, x in enumerate(argv[:argv.index("--")]) if x == "--setenv"]
        ok(all(("%s=%s" % (k, d)) in sets for k in ("TMPDIR", "TMP", "TEMP", "RM_RUN_TMP")),
           "launch argv sets TMPDIR/TMP/TEMP/RM_RUN_TMP before the command")
        argv = role_launch.launch_argv({"seat": "BENCH", "model": "m", "name": "R", "clone": base, "run_max_s": 1800}, "u1", "msg", "o", "e",
                                       "claude")
        ok(not any(x.startswith("TMPDIR=") for x in argv), "no tmpdir, no TMPDIR (a fake runner's launch)")

        names = {"dead": "rm-detached-work-dead-g1", "active": "rm-detached-work-live-g1",
                 "unk": "rm-detached-work-unk-g1", "young": "rm-detached-work-young-g1",
                 "env": "rm-detached-work-env-g1", "cwd": "rm-detached-work-cwd-g1",
                 "work": "rm-detached-work-repo-g1"}
        for n in names.values():
            run_tmp.prepare(n)
        os.makedirs(os.path.join(rt, names["work"], "clone", ".git"))
        pin = os.path.join(rt, ".reaping-999999999-gone")
        os.makedirs(os.path.join(pin, "x"))
        for k, n in names.items():
            if k != "young":
                old(os.path.join(rt, n))
        states = {names["active"] + ".service": "active"}

        def runner(argv, **kw):
            r = fake_systemctl(states)(argv, **kw)
            if names["unk"] + ".service" in argv:       # systemd cannot say for this one: a mismatched Id
                r.stdout = r.stdout.replace("Id=%s.service" % names["unk"], "Id=other.service")
            return r
        p_env = subprocess.Popen(["sleep", "30"], env=dict(os.environ, TMPDIR=os.path.join(rt, names["env"])))
        p_cwd = subprocess.Popen(["sleep", "30"], cwd=os.path.join(rt, names["cwd"]))
        try:
            time.sleep(0.2)
            out = run_tmp.sweep(now=LATER(), runner=runner)
        finally:
            p_env.kill()
            p_cwd.kill()
            p_env.wait()
            p_cwd.wait()
        left = set(os.listdir(rt))
        ok(names["dead"] not in left and names["dead"] in out["removed"], "a dead unit's dir is removed")
        ok(names["active"] in left, "an active unit's dir stays")
        ok(names["unk"] in left, "a unit systemd cannot report on stays")
        ok(names["young"] not in left, "a dead dir is removed once out of the grace window")
        ok(names["env"] in left, "a dir a process names in TMPDIR stays")
        ok(names["cwd"] in left, "a dir a process has as cwd stays")
        ok(names["work"] in left and names["work"] in out["work"], "a dead dir holding a git repo stays as work")
        ok(".reaping-999999999-gone" not in left, "a crash's .reaping pin of a dead pid is removed")
        ok(not out["errors"] and out["blind"] == 0, "the sweep saw every process (%s)" % out["errors"][:1])

        out = run_tmp.sweep(now=LATER(), runner=runner)
        left = set(os.listdir(rt))
        ok(names["env"] not in left and names["cwd"] not in left, "once the users exit their dirs go next sweep")

        run_tmp.prepare("rm-fresh-g1")
        out = run_tmp.sweep(runner=runner)
        ok("rm-fresh-g1" in os.listdir(rt) and out["young"] >= 1, "a dir inside the grace window stays (a launch in flight)")

        def failing(argv, **kw):
            return R(1, "")
        run_tmp.prepare("rm-x-g1")
        old(os.path.join(rt, "rm-x-g1"))
        run_tmp.sweep(now=LATER(), runner=failing)
        ok("rm-x-g1" in os.listdir(rt), "systemctl failing keeps every unit dir")

        child = subprocess.Popen(["sleep", "30"])
        pn = run_tmp.pid_name("tick", child.pid)
        run_tmp.prepare(pn)
        old(run_tmp.path(pn))
        run_tmp.sweep(now=LATER(), runner=runner)
        ok(run_tmp.dir_name(pn) in os.listdir(rt), "a pid-name dir stays while its process runs")
        child.kill()
        child.wait()
        run_tmp.sweep(now=LATER(), runner=runner)
        ok(run_tmp.dir_name(pn) not in os.listdir(rt), "a pid-name dir goes after its process ends")

        mine = run_tmp.pid_name("tick")
        run_tmp.prepare(mine)
        r = run_tmp.drop(mine, runner=runner)
        ok(run_tmp.dir_name(mine) in os.listdir(rt), "drop without mine keeps the caller's own live pid dir (%s)" % (r or {}).get("live"))
        run_tmp.drop(mine, runner=runner, mine=True)
        ok(run_tmp.dir_name(mine) not in os.listdir(rt), "drop(mine=True) frees the owner's own dir")
        ok(run_tmp.drop(None) is None and run_tmp.drop("nope") is None, "drop of nothing is a no-op")

        # review fixes (GPT 2026-11-03): a reused live name, a pin's original name, an mmap-only user, a bare repo
        ln = "rm-detached-work-reuse-g1"
        run_tmp.prepare(ln)
        open(os.path.join(rt, ln, "keep"), "w").close()
        try:
            run_tmp.prepare(ln, runner=fake_systemctl({ln + ".service": "active"}))
            ok(False, "prepare refuses a name whose unit is still active")
        except FileExistsError:
            ok(os.path.exists(os.path.join(rt, ln, "keep")), "prepare refuses a name whose unit is still active, and keeps its dir")

        pin2 = os.path.join(rt, ".reaping-999999999-origname")
        os.makedirs(pin2)
        old(pin2)
        kid = subprocess.Popen(["sleep", "30"], env=dict(os.environ, TMPDIR=os.path.join(rt, "origname")))
        try:
            time.sleep(0.2)
            run_tmp.sweep(now=LATER(), runner=runner)
            ok(os.path.isdir(pin2), "a crash's pin stays while a process names its ORIGINAL dir")
        finally:
            kid.kill()
            kid.wait()
        run_tmp.sweep(now=LATER(), runner=runner)
        ok(not os.path.exists(pin2), "the pin goes once that process ends")

        mm = "rm-detached-work-mmap-g1"
        run_tmp.prepare(mm)
        with open(os.path.join(rt, mm, "blob"), "wb") as f:
            f.write(b"z" * 4096)
        old(os.path.join(rt, mm))
        code = ("import mmap,os,sys,time\nf=open(sys.argv[1],'r+b')\nm=mmap.mmap(f.fileno(),0)\nf.close()\n"
                "print('ready',flush=True)\ntime.sleep(30)\n")
        env = {k: v for k, v in os.environ.items() if k not in ("TMPDIR", "TMP", "TEMP")}
        kid = subprocess.Popen([sys.executable, "-c", code, os.path.join(rt, mm, "blob")], cwd="/", env=env,
                               stdout=subprocess.PIPE, text=True)
        try:
            kid.stdout.readline()
            run_tmp.sweep(now=LATER(), runner=runner)
            ok(mm in os.listdir(rt), "a dir only mmapped (no fd, no cwd, no TMPDIR) stays")
        finally:
            kid.kill()
            kid.wait()

        bare = "rm-detached-work-bare-g1"
        run_tmp.prepare(bare)
        for sub in ("objects", "refs"):
            os.makedirs(os.path.join(rt, bare, "b.git", sub))
        open(os.path.join(rt, bare, "b.git", "HEAD"), "w").close()
        old(os.path.join(rt, bare))
        out = run_tmp.sweep(now=LATER(), runner=runner)
        ok(bare in os.listdir(rt) and bare in out["work"], "a dead dir holding a bare repo stays as work")
        # RIMMANDRAKE_GUARDIAN_S_SCRATCH_REAPER_RUNS_FOR_HOURS_FIND: claude_bounded.sh wrote the seat TMPDIR over the
        # run's own, so no run's temp folders were ever removed with the run (6,439 under ~/.seat-tmp/BENCH on Guardian).
        long = "rm-detached-bench-rimmandrake-guardian-s-scratch-reaper-ru-1798775652"
        ld = run_tmp.prepare(long)
        ok(len(os.path.basename(ld)) <= run_tmp.SHORT and ld == run_tmp.path(long),
           "a long unit name gets a short dir: AF_UNIX takes 107 bytes of TMPDIR plus socket (%s)" % os.path.basename(ld))
        ok(run_tmp.env(ld).get("RM_RUN_TMP") == ld, "env() marks the run's own TMPDIR for claude_bounded.sh")
        old(ld)
        run_tmp.sweep(now=LATER(), runner=fake_systemctl({long + ".service": "active"}))
        ok(os.path.isdir(ld), "a short dir is held while the unit of its FULL name is active")
        run_tmp.sweep(now=LATER(), runner=fake_systemctl({}))
        ok(not os.path.exists(ld), "and removed once that unit is over")
        ld = run_tmp.prepare(long)
        run_tmp.drop(long, runner=fake_systemctl({}))
        ok(not os.path.exists(ld), "drop(unit) finds the short dir by the unit name")
        ld = run_tmp.prepare(long)
        os.unlink(os.path.join(ld, run_tmp.UNIT_FILE))
        old(ld)
        run_tmp.sweep(now=LATER(), runner=fake_systemctl({}))
        ok(os.path.isdir(ld), "a short dir that lost its unit file is kept: nobody can say its run is over")

        keep = {k: os.environ.pop(k, None) for k in ("RM_RUN_TMP_ROOT", "SEAT_TMP_ROOT")}
        try:
            ok(run_tmp.root() == os.path.expanduser("~/.seat-tmp/runs"), "the run root defaults to ~/.seat-tmp/runs")
            os.environ["SEAT_TMP_ROOT"] = "/fast/seat-tmp"
            ok(run_tmp.root() == "/fast/seat-tmp/runs", "a machine's SEAT_TMP_ROOT (its fast disk) holds the run dirs too")
        finally:
            os.environ.pop("SEAT_TMP_ROOT", None)
            os.environ.update({k: v for k, v in keep.items() if v is not None})

        # claude_bounded.sh, with claude and systemd stubbed, on a copy that has none of its helpers beside it
        box = os.path.join(base, "box")
        os.makedirs(os.path.join(box, "bin"))
        script = os.path.join(box, "claude_bounded.sh")
        shutil.copy(os.path.join(HERE, "..", "Utils", "claude_bounded.sh"), script)
        for nm, body in (("claude", 'echo "TMPDIR=$TMPDIR"; echo "CC=$CLAUDE_CODE_TMPDIR"'),
                         ("systemctl", "exit 0"),
                         ("systemd-run", 'while [ $# -gt 0 ] && [ "$1" != -- ]; do shift; done; shift; [ "$1" = true ] && exit 0; exec "$@"')):
            with open(os.path.join(box, "bin", nm), "w") as f:
                f.write("#!/bin/bash\n%s\n" % body)
            os.chmod(os.path.join(box, "bin", nm), 0o755)
        seat_root = os.path.join(box, "seat-tmp")
        runtmp = os.path.join(box, "runs", "r-abc")
        os.makedirs(runtmp)

        def launch(extra):
            env = {"PATH": os.path.join(box, "bin") + os.pathsep + os.environ["PATH"], "HOME": box, "AGENT_SEAT": "T",
                   "SEAT_TMP_ROOT": seat_root, "CLAUDE_CODE_TOOL_MEMORY_LIMIT": "none"}
            env.update(extra)
            r = subprocess.run(["bash", script, "-p", "x", "--effort", "low"], env=env, capture_output=True, text=True,
                               timeout=120)
            return dict(ln.split("=", 1) for ln in r.stdout.splitlines() if "=" in ln), r.stderr

        seat = os.path.join(seat_root, "T")
        got, err = launch(run_tmp.env(runtmp))
        ok(got.get("TMPDIR") == runtmp, "claude_bounded keeps the run's own TMPDIR (%s; %s)" % (got.get("TMPDIR"), err[-200:]))
        ok(got.get("CC") == seat, "Claude's own files (task output) stay in the seat's folder (%s)" % got.get("CC"))
        got, err = launch({"TMPDIR": "/somewhere/else"})
        ok(got.get("TMPDIR") == seat, "with no run TMPDIR the seat's folder is used, as before (%s)" % got.get("TMPDIR"))
        got, err = launch({"TMPDIR": "/somewhere/else", "RM_RUN_TMP": runtmp})
        ok(got.get("TMPDIR") == seat, "a stale RM_RUN_TMP that is not the TMPDIR is not taken (%s)" % got.get("TMPDIR"))

        # A lock kept under TMPDIR stops being one lock once each run has a TMPDIR of its own.
        utils = os.path.join(HERE, "..", "Utils")
        code = ("import sys; sys.path[:0] = [%r, %r]; import ledger_publish, mod_owner_hold; "
                "print(ledger_publish.repo_lock_path()); print(mod_owner_hold.lock_path('/x/hold.json'))" % (utils, HERE))
        seen = []
        for t in ("one", "two"):
            os.makedirs(os.path.join(base, t))
            r = subprocess.run([sys.executable, "-c", code], env=dict(os.environ, TMPDIR=os.path.join(base, t)),
                               capture_output=True, text=True, timeout=120)
            seen.append(r.stdout.split() or [r.stderr[-300:]])
        ok(len(seen[0]) == 2 and seen[0] == seen[1] and not seen[0][0].startswith(base),
           "the clone lock and the hold-file lock are the same file whatever a run's TMPDIR is (%s)" % seen)

        # A selftest's own repos inside a run's TMPDIR are disposable, as the same folder is in a seat's TMPDIR.
        for n, made in (("rm-fix-g1", "selftest_cards_x/repo/.git"), ("rm-cen-g1", "census_tmp_abcd1234/repo/.git"),
                        ("rm-save-g1", "selftest_cards_x/save"), ("rm-near-g1", "mine/selftest_cards_x/.git")):
            run_tmp.prepare(n)
            os.makedirs(os.path.join(rt, n, made))
        open(os.path.join(rt, "rm-save-g1", "selftest_cards_x", "save", "colony.rws"), "w").close()
        out = run_tmp.sweep(now=LATER(), runner=fake_systemctl({}))
        left = set(os.listdir(rt))
        ok("rm-fix-g1" not in left and "rm-cen-g1" not in left,
           "a dead run's dir goes with its selftest and census repos (%s, %s)" % (sorted(left), out))
        ok("rm-save-g1" in left, "a savegame keeps the dir wherever it stands")
        ok("rm-near-g1" in left, "only a folder of the run's own top counts as a selftest's")

        a, b = os.path.join(base, "ra"), os.path.join(base, "rb")
        open(a, "w").write("pin")
        open(b, "w").write("new")
        ok(not run_tmp.restore(a, b) and open(b).read() == "new" and os.path.exists(a),
           "restore never replaces a name that exists again")
        os.unlink(b)
        ok(run_tmp.restore(a, b) and open(b).read() == "pin" and not os.path.exists(a), "restore renames when the name is free")
        ok(run_tmp.mounts_under("/") and not run_tmp.mounts_under(os.path.join(rt, bare)),
           "mounts_under sees / and finds nothing under a plain dir")

        # A zombie (exited, not yet reaped) reads EACCES on /proc/<pid>/environ; it holds no dir, so it is not blindness.
        # Before this, any zombie on the machine made prepare() refuse a relaunch (the 2026-11-14 nightly CRASH).
        kid = os.fork()
        if kid == 0:
            os._exit(0)
        try:
            for _ in range(100):
                if run_tmp._state("/proc/%d" % kid) == "Z":
                    break
                time.sleep(0.02)
            ok(run_tmp._state("/proc/%d" % kid) == "Z", "the fixture made a zombie")
            _used, blind = run_tmp.users(rt)
            ok(not [b for b in blind if b.startswith("pid %d " % kid)], "a zombie is not a blind process (%s)" % blind[:2])
        finally:
            os.waitpid(kid, 0)

        # Past the deadline no further removal starts: the run-dir loop alone, then with a crash's pin (the pin loop
        # returns early, so one fixture cannot prove both).
        keep_root = os.environ["RM_RUN_TMP_ROOT"]
        os.environ["RM_RUN_TMP_ROOT"] = os.path.join(base, "late")
        try:
            late = run_tmp.prepare("rm-late-g1")
            out = run_tmp.sweep(now=LATER(), deadline=time.time() - 1, runner=fake_systemctl({}))
            ok(os.path.isdir(late) and not out["removed"], "past the deadline a dead run's dir stays (%s)" % out["removed"])
            latepin = os.path.join(run_tmp.root(), ".reaping-999999999-late")
            os.makedirs(latepin)
            out = run_tmp.sweep(now=LATER(), deadline=time.time() - 1, runner=fake_systemctl({}))
            ok(os.path.isdir(latepin) and not out["removed"], "past the deadline a crash's pin stays (%s)" % out["removed"])
        finally:
            os.environ["RM_RUN_TMP_ROOT"] = keep_root
    finally:
        subprocess.run(["rm", "-rf", base])
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
