#!/usr/bin/env python3
"""selftest_units_one_folder.py - the promises of design/specs/2026-11-22-units-one-folder/boundary.md, one test each.

Fixtures only: temp folders stand for the one home and the install dir, and a fake systemctl records calls. Nothing
here reads or writes ~/.config/systemd/user or calls systemctl.

    python3 src/RimMandrake/Utils/selftest_units_one_folder.py
"""
import os
import socket
import sys
import tempfile
import time
import types
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
os.environ.pop("RM_OPS_DEPLOY", None)
import ops_clocks as OC  # noqa: E402
import selftest_own_dirs  # noqa: E402

FAILS = []
TIMER = "[Unit]\nDescription=x every 15 min\n\n[Timer]\nOnCalendar=*:03/15\nPersistent=true\n"
SERVICE = "[Unit]\nDescription=x\n\n[Service]\nType=oneshot\nExecStart=/home/mandrake/ClaudeWork/python/py /d/src/RimMandrake/Utils/x.py\n"
DROPIN = "[Service]\nEnvironment=RM_DATA_ROOT=/mnt/d/x\n"


def check(cond, msg, detail=""):
    print(("ok    " if cond else "FAIL  ") + msg + ("" if cond else "  %s" % (detail,)))
    if not cond:
        FAILS.append(msg)


def tree(files):
    """{relative name: text | "MASK"} -> a temp dir holding them (MASK: a symlink to /dev/null)."""
    d = Path(tempfile.mkdtemp(prefix="units_"))
    for n, t in files.items():
        p = d / n
        p.parent.mkdir(parents=True, exist_ok=True)
        if t == "MASK":
            p.symlink_to("/dev/null")
        else:
            p.write_text(t, encoding="utf-8")
    return d


def verdict(folder, inst):
    return OC.judge_units(OC.folder_units(tree(folder)), OC.installed_units(tree(inst)))


def same():
    return {"rm-x.service": SERVICE, "rm-x.timer": TIMER, "rm-x.service.d/root.conf": DROPIN}


def t_a_unit_installed_only_here_is_named():
    inst = dict(same(), **{"timer-guard.timer": TIMER, "rm-y.service.d/w.conf": DROPIN})
    v = verdict(same(), inst)
    check(len(v) == 2 and all("installed only on this machine" in p for p in v)
          and any(p.startswith("timer-guard.timer") for p in v) and any(p.startswith("rm-y.service.d/w.conf") for p in v),
          "a unit and a drop-in installed only here are each named", v)
    check(verdict(same(), same()) == [], "the folder equal to the install dir reads clean", verdict(same(), same()))
    check(verdict(same(), dict(same(), **{"hestia.service": SERVICE})) == [], "another project's unit is not judged")


def t_an_installed_text_that_differs_is_named():
    moved = dict(same(), **{"rm-x.timer": TIMER.replace("*:03/15", "*:04/15")})
    v = verdict(moved, same())
    check(len(v) == 1 and v[0].startswith("rm-x.timer: installed text differs")
          and "ops_clocks.py install rm-x.timer --apply" in v[0], "a changed OnCalendar in the folder reads red", v)
    v = verdict(same(), dict(same(), **{"rm-x.service.d/root.conf": DROPIN + "\n"}))
    check(len(v) == 1 and "differs" in v[0], "a drop-in that differs by one byte reads red", v)


def t_a_folder_unit_not_installed_is_named():
    v = verdict(dict(same(), **{"rm-z.timer": TIMER}), same())
    check(len(v) == 1 and v[0].startswith("rm-z.timer: in the folder, not installed"), "a folder unit not installed", v)


def t_a_mask_is_not_a_definition():
    check(verdict(same(), dict(same(), **{"rm-relentless.timer": "MASK"})) == [], "a masked retired unit is not judged")
    v = verdict(dict(same(), **{"rm-relentless.timer": TIMER}), dict(same(), **{"rm-relentless.timer": "MASK"}))
    check(len(v) == 1 and "masked here" in v[0], "a folder copy of a masked unit is dead and named", v)


def t_embedded_unit_text_in_code_is_red():
    src = 'X = 1\nUNIT = """[Unit]\nDescription=y\n\n[Service]\nExecStart=/bin/true\n"""\n'
    check(OC.embedded_units(src) == [2], "a module string with a [Service] section is found at its line",
          OC.embedded_units(src))
    check(OC.embedded_units('T = "[Timer]\\nOnCalendar=daily\\n"\n') == [1], "a one-line [Timer] string is found")
    check(OC.embedded_units('D = "[Unit]\\nConditionPathExists=/p\\n"\n') == [], "a [Unit]-only drop-in text is not a unit")
    check(OC.embedded_units('# [Service]\nx = 1\n') == [], "a comment naming a section is not unit text")
    check(OC.embedded_units('s = "see the [Service] section"\n') == [], "a section name inside prose is not unit text")
    root = tree({"src/RimMandrake/Utils/inst.py": src, "src/RimMandrake/Utils/selftest_inst.py": src,
                 "src/RimMandrake/Utils/tests/fixture.py": src, "src/RimMandrake/Utils/clean.py": "x = 1\n"})
    v = OC.embedded_in_tree(root / "src/RimMandrake")
    check(len(v) == 1 and v[0].startswith("src/RimMandrake/Utils/inst.py:2:"), "only the non-test source is named", v)
    v = OC.embedded_in_tree(HERE.parent)
    check(v == [], "no source of this tree holds unit text", v)


def t_an_unreadable_install_dir_is_could_not_look():
    gone = Path(tempfile.mkdtemp(prefix="units_")) / "absent"
    inst = OC.installed_units(gone)
    v = OC.judge_units(OC.folder_units(tree(same())), inst, str(gone))
    check(inst is None and len(v) == 1 and "could not read" in v[0], "a missing install dir is one could-not-look", v)


class FakeSC:
    def __init__(self, rc=0):
        self.calls, self.rc = [], rc

    def __call__(self, *argv):
        self.calls.append(list(argv))
        return types.SimpleNamespace(returncode=self.rc, stderr="")


def t_install_writes_only_what_differs_and_never_over_a_mask():
    folder = tree(dict(same(), **{"rm-x.timer": TIMER.replace("03/15", "05/15"), "rm-dead.timer": TIMER}))
    dest = tree(dict(same(), **{"rm-dead.timer": "MASK"}))
    out, sc = [], FakeSC()
    check(OC.install(["rm-x"], apply=False, folder_dir=folder, dest=dest, sc=sc, out=out.append) == 0
          and sc.calls == [] and (dest / "rm-x.timer").read_text() == TIMER, "a plan writes nothing and calls nothing", out)
    check(any(l.startswith("would write") and l.endswith("rm-x.timer") for l in out)
          and any(l.startswith("unchanged") and l.endswith("rm-x.service") for l in out),
          "the plan says which file it would write and which is unchanged", out)
    out, sc = [], FakeSC()
    unchanged = dest / "rm-x.service"
    os.utime(unchanged, (1_700_000_000, 1_700_000_000))
    before = unchanged.stat().st_mtime_ns
    rc = OC.install(["rm-x"], apply=True, folder_dir=folder, dest=dest, sc=sc, out=out.append)
    check(unchanged.stat().st_mtime_ns == before, "apply does not rewrite the unchanged service")
    check(rc == 0 and "05/15" in (dest / "rm-x.timer").read_text() and sc.calls == [["daemon-reload"]],
          "apply writes the file that differs and reloads once, enabling nothing", (rc, sc.calls))
    out, sc = [], FakeSC()
    rc = OC.install(["rm-x"], apply=True, enable=True, folder_dir=folder, dest=dest, sc=sc, out=out.append)
    check(rc == 0 and sc.calls == [["enable", "--now", "rm-x.timer"]],
          "nothing differs: no reload; --enable starts only the named timer", sc.calls)
    out, sc = [], FakeSC()
    rc = OC.install(["rm-dead"], apply=True, folder_dir=folder, dest=dest, sc=sc, out=out.append)
    check(rc == 2 and (dest / "rm-dead.timer").is_symlink() and sc.calls == [], "a masked name is refused, untouched", out)
    try:
        OC.install(["rm-nope"], folder_dir=folder, dest=dest, sc=FakeSC(), out=out.append)
        check(False, "a name not in the folder is refused")
    except SystemExit as e:
        check("not in" in str(e), "a name not in the folder is refused", e)
    rc = OC.install(["rm-x.timer"], apply=True, folder_dir=tree({"rm-x.timer": TIMER + "#\n"}), dest=dest,
                    sc=FakeSC(rc=1), out=out.append)
    check(rc == 1, "a failed daemon-reload fails the install")


def t_every_folder_clock_runs_from_the_deploy():
    conf = OC.load_conf()
    dep = conf["deploy"]
    folder = OC.folder_units()
    for name in sorted(conf["clocks"]):
        text = folder.get(name + ".service")
        drops = "".join(folder[k] for k in sorted(folder) if k.startswith(name + ".service.d/"))
        check(text is not None and OC.judge(text + drops, dep) == [],
              "the folder %s.service runs from the deploy" % name, text and OC.judge(text + drops, dep))
    check(OC.judge(SERVICE.replace("/d/", "/home/mandrake/rm/bench/"), "/d") != [],
          "a folder service that runs from a seat clone reads red")


def t_stevedesktop_installs_the_shared_timer_and_its_own_service_settings():
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        sc = FakeSC()
        old_host = socket.gethostname
        socket.gethostname = lambda: "SteveDesktop"
        try:
            rc = OC.install(["rm-scratch-reap"], apply=True, enable=True, dest=dest, sc=sc, out=lambda _: None)
            problems = [p for p in OC.units_problems(inst_dir=dest) if p.startswith("rm-scratch-reap.")]
            check(not problems, "the unit check accepts the installed SteveDesktop units", problems)
        finally:
            socket.gethostname = old_host
        drop = dest / "rm-scratch-reap.service.d/90-stevedesktop.conf"
        check(rc == 0 and drop.is_file(), "stevedesktop installs the shared timer and its own service settings")
        if drop.is_file():
            service = OC.effective((dest / "rm-scratch-reap.service").read_text() + drop.read_text())
            check(service["WorkingDirectory"][-1] == "%h/rm/runner"
                  and not any(e.startswith("SCRATCH_REAP_KEEP_UNLANDED=") for e in service["Environment"])
                  and any(e.startswith("SCRATCH_REAP_ROOTS=") and "%h/rmbig/seat-tmp" in e.split("=", 1)[1].split(":")
                          for e in service["Environment"])     # SEAT_TMP_ROOT of testcentre_env.sh
                  and "LEFTOVERS_ARCHIVE_ROOT=/mnt/d/ClaudeWork/backups/leftovers" in service["Environment"],
                  "the SteveDesktop service uses the runner and archives unlanded clones on the mounted D: (a kept "
                  "clone filled the work disk, 2026-12-02)", service)
            pressure = [e for e in service["Environment"] if e.startswith("SCRATCH_REAP_PRESSURE_GB=")]
            check(pressure[-1:] == ["SCRATCH_REAP_PRESSURE_GB=12"],
                  "SteveDesktop reaps largest first below the 12 GB pool floor", pressure)
            startup = service.get("ExecStartPre", [])
            check(startup[:2] == [
                "/usr/bin/mountpoint -q /mnt/d",
                "/usr/bin/mkdir -p /mnt/d/ClaudeWork/backups/leftovers",
            ], "SteveDesktop checks the D: mount before creating the archive directory", startup)
        check((dest / "rm-scratch-reap.timer").read_text() == (OC.UNIT_DIR / "rm-scratch-reap.timer").read_text()
              and sc.calls == [["daemon-reload"], ["enable", "--now", "rm-scratch-reap.timer"]],
              "the shared timer text is installed and only that timer starts", sc.calls)
    with tempfile.TemporaryDirectory() as tmp:
        arch_dest = Path(tmp)
        old_host = socket.gethostname
        socket.gethostname = lambda: "Archmagi"
        try:
            arch_rc = OC.install(["rm-scratch-reap"], apply=True, dest=arch_dest, sc=FakeSC(), out=lambda _: None)
        finally:
            socket.gethostname = old_host
        check(arch_rc == 0 and (arch_dest / "rm-scratch-reap.service").is_file()
              and not (arch_dest / "rm-scratch-reap.service.d/90-stevedesktop.conf").exists(),
              "Archmagi installs the base rm-scratch-reap service without SteveDesktop's drop-in")


def t_an_idle_hansolo_clone_expires():
    text = (OC.UNIT_DIR / "stevedesktop/rm-scratch-reap.service.d/90-stevedesktop.conf").read_text()
    env = dict(e.split("=", 1) for e in OC.effective(text)["Environment"])
    roots, mirrors = env["SCRATCH_REAP_ROOTS"].split(":"), env["SCRATCH_REAP_MIRRORS"].split(":")
    check("%h/rmbig/runs/hansolo_idle_clones" in roots and mirrors[-1] == "%h/hansolo" and mirrors[0] == "%h/rm/runner"
          and "%h/rmbig/cdr_old" in env.get("SCRATCH_REAP_CLONES", "").split(":"),
          "an-idle-hansolo-clone-expires: proved against HanSolo's own main, with RimMandrake's mirror still first "
          "(51 GB stood on ~/rmbig when it read 0 MB free, 2026-12-27)", env)
    named = env.get("SCRATCH_REAP_CLONES", "").split(":")
    check("%h/rmbig/hansolo/lander-?" in named,
          "an-idle-hansolo-clone-expires: one pattern names each lander clone, for its folder holds the live runs and is no "
          "root (lander-a to lander-g held 71 GB and ~/rmbig fell to 18.7 GB free, 2026-12-28)", named)
    check(not any("%h/rmbig/runs/clones".startswith(r) or r.startswith("%h/rmbig/hansolo") for r in roots),
          "an-idle-hansolo-clone-expires: no root holds the live pool clones or the HanSolo runs", roots)


def t_the_old_seat_temp_is_swept():
    text = (OC.UNIT_DIR / "stevedesktop/rm-scratch-reap.service.d/90-stevedesktop.conf").read_text()
    env = dict(e.split("=", 1) for e in OC.effective(text)["Environment"])
    roots = env["SCRATCH_REAP_ROOTS"].split(":")
    check("%h/.seat-tmp" in roots and "%h/rmbig/seat-tmp" in roots,
          "the-old-seat-temp-is-swept: both seat temp folders are roots (17,813 entries stayed in ~/.seat-tmp on the hard "
          "disk and the borrower walk of each run read them, 2026-12-31)", roots)


def _gb(v):
    return float(v[:-1]) if v.endswith("G") else None


def t_every_tmux_run_is_bounded():
    """2026-12-22 15:03 PST: one HanSolo run's validation.py started itself without end; 1036 dotnet lines took 58 GB and
    Guardian's Linux was dead for 40 min. Every tmux run gets a memory and a process bound, on both machines."""
    name = "tmux-spawn-.scope.d/50-run-bound.conf"
    for host in ("SteveDesktop", "Archmagi"):
        with tempfile.TemporaryDirectory() as tmp:
            old_host, socket.gethostname = socket.gethostname, lambda: host
            try:
                rc = OC.install([], apply=True, dest=Path(tmp), sc=FakeSC(), out=lambda _: None)
                lost = OC.installed_units(tmp)
            finally:
                socket.gethostname = old_host
            text = lost.get(name) or ""
            headers = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("[")]
            check("[Scope]" in headers and "[Service]" not in headers,
                  "a tmux scope drop-in on %s sets its limits under [Scope], not [Service]" % host, headers)
            eff = OC.effective(text)
            mem, swap = _gb(eff.get("MemoryMax", ["0"])[-1]), _gb(eff.get("MemorySwapMax", ["0"])[-1])
            check(rc == 0 and mem and swap and mem + swap <= 14 and int(eff.get("TasksMax", ["0"])[-1]) >= 3480,
                  "a tmux run on %s may take at most half of the 28 GB machine, and 10 times its measured tasks" % host, eff)
            check(eff.get("OOMPolicy", [])[-1:] == ["continue"], "a run past its bound loses a process, not the run", eff)


def t_guardian_keeps_memory_for_its_system():
    f = OC.UNIT_DIR.parents[3] / "infrastructure/stevedesktop/user_bound/50-rm-user-bound.conf"
    eff = OC.effective(f.read_text()) if f.is_file() else {}
    mem = _gb(eff.get("MemoryMax", ["0"])[-1])
    check(mem and mem <= 25, "all runs of Guardian together leave 3 GB of its 28 GB to ssh and the system", eff)


def t_guardian_refresh_runs_blind_tests_rarely():
    f = OC.UNIT_DIR / "stevedesktop/rm-door-reads-refresh.service.d/90-stevedesktop.conf"
    env = OC.effective(f.read_text()).get("Environment", []) if f.is_file() else []
    check("RM_REFRESH_BLIND_EVERY_S=21600" in env, "Guardian's refresh runs the blind tests at most every 6 h", env)


def t_archmagi_refresh_runs_blind_tests_rarely():
    folder = OC.folder_units()
    env = OC.effective(folder["rm-door-reads-refresh.service"]).get("Environment", [])
    check("RM_REFRESH_BLIND_EVERY_S=21600" in env, "the refresh of every machine runs the blind tests at most every 6 h", env)


def t_refresh_survives_a_test_oom_kill():
    name = "rm-door-reads-refresh.service"
    folder = OC.folder_units()
    drops = "".join(folder[k] for k in sorted(folder) if k.startswith(name + ".d/"))
    policy = OC.effective(folder[name] + drops).get("OOMPolicy", [])[-1:]
    check(policy == ["continue"],
          "the refresh stays running when the slice OOM-kills a test", policy or "systemd default")


def t_a_sync_at_start_outlasts_its_git_guard():
    """rm-artpiped (2026-12-04): systemd's 90 s start default killed `./sync` in its git fetch 27 times in a row (a
    10-day catch-up fetch measured 243 s), leaving 22 GB of tmp packs, while seat_sync's own per-call guard waits
    longer. A unit whose start runs the sync must let seat_sync's guard decide."""
    folder = OC.folder_units()
    seen = []
    for name in sorted(n for n in folder if n.endswith(".service")):
        drops = "".join(folder[k] for k in sorted(folder) if k.startswith(name + ".d/"))
        eff = OC.effective(folder[name] + drops)
        pre = " ".join(eff.get("ExecStartPre", []))
        if "./sync" not in pre and "seat_sync.py" not in pre:
            continue
        seen.append(name)
        start = OC.span_s((eff.get("TimeoutStartSec") or ["90"])[-1])
        env = dict(e.split("=", 1) for v in eff.get("Environment", []) for e in v.split() if "=" in e)
        guard = float(env.get("SEAT_SYNC_GIT_TIMEOUT", "300"))
        check(start is not None and start > guard,
              "%s: its start limit outlasts seat_sync's git guard" % name, (start, guard))
    check("rm-artpiped.service" in seen, "the census finds the art daemon's sync at start", seen)


def t_test_throwaway_units_are_not_judged():
    inst = dict(same(), **{"testq-selftestthrow-123.timer": TIMER, "rm-probe-r1-.service.d/50-p.conf": DROPIN})
    check(verdict(same(), inst) == [], "a selftest's throwaway unit and drop-in are not judged", verdict(same(), inst))


def t_deadman_rechecks_units_every_pass():
    import deadman_check as DM
    d = Path(tempfile.mkdtemp(prefix="units_"))
    os.environ["RM_OPS_WATCH_DIR"] = str(d)
    import json
    r = DM.units_arm(lambda: [])
    check(r == {"units": None} and json.loads((d / "units.json").read_text())["status"] == "ok",
          "a clean pass: no fault, reading ok", r)
    r = DM.units_arm(lambda: ["rm-x.timer: installed text differs from the folder"])
    rd = json.loads((d / "units.json").read_text())
    check(r["units"] and "rm-x.timer" in r["units"] and rd["status"] == "alarm" and rd["problems"],
          "a problem is a broken arm, and the reading says alarm", (r, rd))

    def boom():
        raise OSError("disk gone")
    r = DM.units_arm(boom)
    check(r["units"] and "could not look" in r["units"].lower(), "a measurer that fails is a broken arm, never clean", r)
    rows = [x for x in DM.sweep(0, None, {}, [], r, checker=lambda *a: (True, ""), sees=True)["broken"]
            if x["item"] == "LIVE_RESTORE_UNITS"]
    check(len(rows) == 1, "the broken arm is the one fixed item LIVE_RESTORE_UNITS", rows)
    src = (HERE / "deadman_check.py").read_text(encoding="utf-8")
    check("arms.update(units_arm())" in src, "every `run` pass calls the arm")


def t_a_just_landed_unit_text_waits_one_deployer_cycle():
    """2026-12-19 23:48Z: 05901b197b changed 65 unit texts; the Dispatch tick moved its clone to it at 23:47:52Z, the
    deadman read the folder at 23:48:24Z, before rm-deploy-update's next pass (every 10 min) installed anything, and
    filed LIVE_RESTORE_UNITS_5B47353D (a fixer run) for drift that no one could have repaired sooner. A text that
    landed within two deployer periods waits; an older one, or one that is wrong in another way, still alarms."""
    import json
    import deadman_check as DM
    d = Path(tempfile.mkdtemp(prefix="units_"))
    os.environ["RM_OPS_WATCH_DIR"] = str(d)
    probs = ["rm-x.timer: installed text differs from the folder: ops_clocks.py install rm-x.timer --apply",
             "rm-y.service: in the folder, not installed: ops_clocks.py install rm-y.service --apply",
             "rm-z.service: installed only on this machine: its text belongs in src/RimMandrake/Utils/systemd"]
    r = DM.units_arm(lambda: probs[:2], fresh=lambda: {"rm-x.timer", "rm-y.service"})
    rd = json.loads((d / "units.json").read_text())
    check(r == {"units": None} and rd["status"] == "ok" and len(rd["waiting"]) == 2,
          "a text that just landed waits for the deployer: no fault, the reading names it waiting", (r, rd))
    r = DM.units_arm(lambda: probs, fresh=lambda: {"rm-x.timer", "rm-y.service", "rm-z.service"})
    check(r["units"] and r["units"].startswith("1 unit") and "rm-z.service" in r["units"],
          "a unit installed only here alarms even when its name just landed", r)
    r = DM.units_arm(lambda: probs[:2], fresh=lambda: {"rm-y.service"})
    check(r["units"] and "rm-x.timer" in r["units"], "a drift older than the wait alarms", r)

    def blind():
        raise OSError("git gone")
    r = DM.units_arm(lambda: probs[:1], fresh=blind)
    check(r["units"] and "rm-x.timer" in r["units"], "when the landing times cannot be read, nothing waits", r)
    root = Path(tempfile.mkdtemp(prefix="units_repo_"))
    sysd = root / "src/RimMandrake/Utils/systemd"
    sysd.mkdir(parents=True)
    (sysd / "rm-deploy-update.timer").write_text("[Timer]\nOnUnitActiveSec=10min\n", encoding="utf-8")
    (sysd / "rm-old.timer").write_text(TIMER, encoding="utf-8")
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
               GIT_COMMITTER_EMAIL="t@t")
    import subprocess
    git = lambda *a, **kw: subprocess.run(["git", "-C", str(root)] + list(a), check=True, capture_output=True,
                                          env=dict(env, **kw))
    git("init", "-q")
    git("add", "-A")
    old = "@%d +0000" % (time.time() - 3 * 3600)
    git("commit", "-qm", "old", GIT_AUTHOR_DATE=old, GIT_COMMITTER_DATE=old)
    (sysd / "rm-new.service.d").mkdir()
    (sysd / "rm-new.service.d/a.conf").write_text(DROPIN, encoding="utf-8")
    git("add", "-A")
    now = int(time.time())
    recent = "@%d +0000" % (now - 15 * 60)
    git("commit", "-qm", "new", GIT_AUTHOR_DATE=old, GIT_COMMITTER_DATE=recent)
    check(OC.deployer_period_s(OC.folder_units(sysd)) == 600, "the wait is read from the deployer's own timer")
    got = OC.landed_within(1200, root=root, now=now)
    check(got == {"rm-new.service.d/a.conf"}, "only the folder files of a recent landing wait", got)
    drift = probs[0].replace("rm-x.timer", "rm-new.service.d/a.conf")
    with patch.multiple(OC, HERE=sysd.parent, UNIT_DIR=sysd):
        r = DM.units_arm(lambda: [drift], now=now)
    rd = json.loads((d / "units.json").read_text())
    check(r == {"units": None} and rd["status"] == "ok" and rd["waiting"] == [drift],
          "15 minutes after landing, drift still waits during the second 10-minute deployer period", (r, rd))


def t_a_persistent_interval_timer_arms_on_enable():
    """A Persistent= timer loads its last firing from a stamp, so after a boot OnBootSec= counts as spent; with the
    service not yet run, OnUnitActiveSec= has no base and the timer elapses never (rm-defdump-db.timer, 2026-12-29,
    enabled again after the park). OnActiveSec= (or a calendar) arms it."""
    timer = "[Timer]\nPersistent=true\nOnUnitActiveSec=30min\n"
    misplaced = timer + "[Install]\nOnActiveSec=8min\nWantedBy=timers.target\n"
    check(not _persistent_interval_timer_arms(misplaced),
          "OnActiveSec outside [Timer] does not arm a persistent interval timer")
    stuck = [f.name for f in sorted((HERE / "systemd").glob("*.timer"))
             if not _persistent_interval_timer_arms(f.read_text(encoding="utf-8"))]
    check(not stuck, "every Persistent= interval timer arms when it is enabled after a boot", stuck)


def _persistent_interval_timer_arms(text):
    keys = {}
    section = ""
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line
        elif section == "[Timer]" and line and not line.startswith(("#", ";")):
            key, sep, value = line.partition("=")
            if sep:
                keys[key.strip()] = value.strip()
    return (keys.get("Persistent") != "true" or "OnUnitActiveSec" not in keys
            or "OnActiveSec" in keys or "OnCalendar" in keys)


def main():
    selftest_own_dirs.own_dir_for_run("units_one_folder")     # every temp folder below goes with it
    t_a_unit_installed_only_here_is_named()
    t_an_installed_text_that_differs_is_named()
    t_a_folder_unit_not_installed_is_named()
    t_a_mask_is_not_a_definition()
    t_embedded_unit_text_in_code_is_red()
    t_an_unreadable_install_dir_is_could_not_look()
    t_install_writes_only_what_differs_and_never_over_a_mask()
    t_every_folder_clock_runs_from_the_deploy()
    t_stevedesktop_installs_the_shared_timer_and_its_own_service_settings()
    t_every_tmux_run_is_bounded()
    t_guardian_keeps_memory_for_its_system()
    t_guardian_refresh_runs_blind_tests_rarely()
    t_archmagi_refresh_runs_blind_tests_rarely()
    t_refresh_survives_a_test_oom_kill()
    t_a_sync_at_start_outlasts_its_git_guard()
    t_test_throwaway_units_are_not_judged()
    t_deadman_rechecks_units_every_pass()
    t_a_just_landed_unit_text_waits_one_deployer_cycle()
    t_an_idle_hansolo_clone_expires()
    t_the_old_seat_temp_is_swept()
    t_a_persistent_interval_timer_arms_on_enable()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
