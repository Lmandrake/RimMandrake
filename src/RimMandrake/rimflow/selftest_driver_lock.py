"""selftest_driver_lock.py - the driver lock is exclusive, keyed on process identity, and loud when unreadable
(BRIDGE_LOCK_HARDEN_ALIVE_MEANS_A_PID). Written failing-first. Temp lock path; liveness faked per case.
"""
# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_driver_lock_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import driver_lock as D  # noqa: E402
REAL_PROCESS_ALIVE = D.process_alive


def case(name, cond, detail=""):
    print("%-4s %s %s" % ("ok" if cond else "FAIL", name, detail))
    return bool(cond)


def ident(pid, start=100.0, boot="boot-1", platform="wsl"):
    return {"pid": pid, "start": start, "boot_id": boot, "platform": platform, "host": "archmagi"}


def owner_cases():
    from unittest.mock import patch
    good = []
    parents = {100: 50, 101: 51, 50: 20, 51: 20, 20: 10, 10: 1}
    for runner in ('claude', 'codex'):
        with patch.dict(os.environ, {}, clear=True), patch.object(D, '_ppid', side_effect=parents.get), \
             patch.object(D, '_comm', side_effect=lambda p: runner if p == 20 else 'shell'), \
             patch.object(D.os, 'getpid', return_value=100):
            a = D.owner_pid()
            with patch.object(D.os, 'getpid', return_value=101):
                b = D.owner_pid()
            good.append(case(runner + ' owns take and release across separate tool shells', a == b == 20))
            with patch.dict(os.environ, {'RM_DRIVER_PID': '77'}):
                good.append(case(runner + ' explicit driver identity still wins', D.owner_pid() == 77))
    with patch.dict(os.environ, {}, clear=True), patch.object(D, '_ppid', return_value=1), \
         patch.object(D.os, 'getppid', return_value=88):
        good.append(case('unrecognized launcher retains parent fallback', D.owner_pid() == 88))
    # an orphan (a waitalive job's process) whose parent is systemd --user: that parent is every detached run's ancestor and
    # never ends, so a take held by it is read as its own by every other detached run (2026-12-15 02:05, ArchBig)
    with patch.dict(os.environ, {}, clear=True), patch.object(D, '_ppid', side_effect={555: 292, 292: 1}.get), \
         patch.object(D, '_comm', side_effect=lambda p: 'systemd' if p == 292 else 'python3'), \
         patch.object(D.os, 'getppid', return_value=292), patch.object(D.os, 'getpid', return_value=555):
        good.append(case('an orphan under systemd owns its own take, never systemd', D.owner_pid() == 555))
    return good


def main():
    good = owner_cases()
    path = os.path.join(tempfile.mkdtemp(), "DRIVER_LOCK.json")
    alive = {}
    D.process_alive = lambda i: alive.get((i.get("pid"), i.get("start")), False)
    real_boot = D.current_boot_id
    D.current_boot_id = lambda: "boot-1"
    D._local_host = lambda: "archmagi"      # ident() names host archmagi: on any other machine a foreign boot_id
    #                                         is never read as a reboot, and the boot case would read the holder alive

    A, B = ident(10), ident(20)
    alive[(10, 100.0)] = True
    alive[(20, 100.0)] = True
    r = D.acquire(path, "FOUNDRY", "probe", A)
    good.append(case("free lock is acquired", r["ok"] and r["generation"] == 1, r))
    r = D.acquire(path, "BENCH", "other", B)
    good.append(case("a live holder of another identity refuses the take", not r["ok"] and "alive" in r["why"], r))
    r = D.acquire(path, "FOUNDRY", "same seat other window", B)
    good.append(case("same SEAT, different process is still refused (two BENCH windows)", not r["ok"], r))
    r = D.acquire(path, "FOUNDRY", "again", A)
    good.append(case("re-take by the same process is idempotent", r["ok"] and r["generation"] == 1, r))

    alive[(10, 100.0)] = False
    r = D.acquire(path, "BENCH", "after death", B)
    good.append(case("a dead holder's lock is taken over, generation bumped", r["ok"] and r["generation"] == 2 and
                     r.get("broke"), r))

    # pid reuse: same pid, different start time is a different process
    alive[(20, 100.0)] = False
    alive[(20, 555.0)] = True
    r = D.acquire(path, "FOUNDRY", "pid reuse", ident(20, start=555.0))
    good.append(case("pid reused with a new start time does not inherit the lock as 'same process'",
                     r["ok"] and r["generation"] == 3 and r.get("broke"), r))

    r = D.release(path, "BENCH", B)
    good.append(case("release by a non-holder is refused", not r["ok"], r))
    r = D.release(path, "FOUNDRY", ident(20, start=555.0))
    good.append(case("release by the holder frees it", r["ok"] and not os.path.exists(path), r))

    with open(path, "w") as fh:
        fh.write("{not json")
    os.utime(path, (1, 1))
    r = D.acquire(path, "FOUNDRY", "x", A)
    good.append(case("an unreadable lock is an explicit failure, never 'free'", not r["ok"] and "UNREADABLE" in r["why"], r))
    r = D.acquire(path, "FOUNDRY", "x", A, force="owner said break it")
    good.append(case("force breaks an unreadable lock and records why", r["ok"] and r.get("broke"), r))
    with open(path) as fh:
        good.append(case("forced take records the override", "owner said" in json.load(fh).get("override", "")))

    # a holder on another boot (machine restarted) is dead without asking the process table
    D.process_alive = lambda i: True
    with open(path, "w") as fh:
        json.dump({"seat": "BENCH", "identity": ident(30, boot="boot-OLD"), "generation": 9, "acquired": "x",
                   "heartbeat": "x"}, fh)
    r = D.acquire(path, "FOUNDRY", "after reboot", A)
    good.append(case("holder from a previous boot is dead", r["ok"] and r["generation"] == 10, r))

    # O_EXCL: two acquirers see one winner
    os.remove(path)
    D.process_alive = lambda i: True
    r1 = D.acquire(path, "FOUNDRY", "a", A)
    # the race itself: B read the lock as FREE before A created it (stale first read), so only O_EXCL stands
    # between B and overwriting A. Sequential calls alone never reach _create (review 2026-10-26).
    real_read, stale = D._read, [True]

    def racy_read(p):
        if stale and p == path:
            stale.pop()
            return None, None
        return real_read(p)
    D._read = racy_read
    try:
        r2 = D.acquire(path, "BENCH", "b", B)
    finally:
        D._read = real_read
    with open(path) as fh:
        holder = json.load(fh).get("seat")
    good.append(case("exactly one of two racing acquirers wins (O_EXCL), and the winner's lock is intact",
                     r1["ok"] and not r2["ok"] and not stale and holder == "FOUNDRY", (r1, r2, holder)))

    D.current_boot_id = real_boot
    good.append(case("owner identity finds a real process", D.my_identity()["pid"] > 1, D.my_identity()))

    good += reserve_cases()
    good += fence_cases()
    good += win_probe_cases()
    good += darwin_cases()
    good += cli_cases()
    print("%d/%d" % (sum(good), len(good)))
    return 0 if all(good) else 1


def reserve_cases():
    """A deploy's game is kept for the mod it served (old-pipeline:design/specs/2026-11-24-game-deploy-own-unit/boundary.md,
    a-deployed-game-is-kept-for-the-mod-it-served): the lock layer's half, on real files."""
    good = []
    keep = {k: os.environ.pop(k, None) for k in ("RM_CONTROL_MOD",)}
    path = os.path.join(tempfile.mkdtemp(), "DRIVER_LOCK.json")
    me = D.my_identity()
    other = ident(4242 if me["pid"] != 4242 else 4243, boot=D.current_boot_id())
    was_alive, D.process_alive = D.process_alive, (lambda i: True)
    try:
        if not hasattr(D, "reserve"):
            return [case("reserve: driver_lock has no reserve(): a free game is open to the first waiting driver", False)]
        purpose = "FlowWorks in-game acceptance visit 1"
        D.reserve(path, "FlowWorks", purpose)
        rec = D.reservation(path)
        good.append(case("reserve: the record names the mod, the purpose and its end",
                         rec and rec["mod"] == "FlowWorks" and rec.get("purpose") == purpose
                         and rec["until"] > rec["at"] and not rec["expired"], rec))
        r = D.acquire(path, "BENCH", "Pyrelands visit", other, for_mod="Pyrelands")
        good.append(case("reserve: another mod's take is refused, naming the mod it is kept for",
                         not r["ok"] and "kept for FlowWorks" in r["why"] and not os.path.exists(path), r))
        os.environ["RM_CONTROL_MOD"] = "Pyrelands"
        r = D.acquire(path, "BENCH", "Pyrelands visit by its env", other)
        good.append(case("reserve: a driver is known by its RM_CONTROL_MOD", not r["ok"] and "kept for FlowWorks" in r["why"], r))
        good.append(case("reserve: refusal() (bridge idle) agrees with the take",
                         "kept for FlowWorks" in (D.refusal(path, other) or ""), D.refusal(path, other)))
        r = D.acquire(path, "OWNER", "his look", other)
        good.append(case("reserve: his OWNER take passes it", r["ok"], r))
        blocked = D.acquire(path, "BENCH", "FlowWorks visit while OWNER holds", me, for_mod="FlowWorks")
        good.append(case("reserve: a refused take by the served mod leaves its reservation intact",
                         not blocked["ok"] and (D.reservation(path) or {}).get("mod") == "FlowWorks", blocked))
        D.release(path, "OWNER", other)
        r = D.acquire(path, "BENCH", "forced", other, force="a test")
        good.append(case("reserve: a take with --force passes it", r["ok"], r))
        D.release(path, "BENCH", other, force="a test")
        os.environ.pop("RM_CONTROL_MOD")
        r = D.acquire(path, "BENCH", "a hand take", other)
        good.append(case("reserve: a take by a run with no mod (hand, Conductor) passes it", r["ok"], r))
        D.release(path, "BENCH", other, force="a test")
        r = D.acquire(path, "BENCH", "FlowWorks visit", other, for_mod="FlowWorks")
        good.append(case("reserve: the served mod's take is granted and consumes the reservation",
                         r["ok"] and D.reservation(path) is None, r))
        D.release(path, "BENCH", other, force="a test")
        D.reserve(path, "FlowWorks", "late", now=time.time() - D.RESERVE_S - 5)
        rec = D.reservation(path)
        r = D.acquire(path, "BENCH", "Pyrelands visit", other, for_mod="Pyrelands")
        good.append(case("reserve: past its end it is expired and no longer refuses",
                         rec["expired"] and r["ok"], (rec, r)))
        D.release(path, "BENCH", other, force="a test")
        D.unreserve(path, "FlowWorks")
        with open(path + ".reserved", "w") as fh:
            fh.write("{not json")
        r = D.acquire(path, "BENCH", "Pyrelands visit", other, for_mod="Pyrelands")
        good.append(case("reserve: a corrupt record holds nothing (a courtesy never keeps a game for good)", r["ok"], r))
    finally:
        D.process_alive = was_alive
        for k, v in keep.items():
            if v is not None:
                os.environ[k] = v
    return good


def _holder(path):
    try:
        with open(path) as fh:
            d = json.load(fh)
        return d.get("seat"), d.get("generation")
    except FileNotFoundError:
        return None, None


def fence_cases():
    """DRIVER_LOCK_FIX_UNFENCED_WRITES: a holder that read its lock, then lost it to a newer generation, must not
    overwrite (heartbeat) or delete (release) the replacement; a takeover must judge the whole lock it renames, not
    just its generation. Failing-first: each race is staged by a hook in the holder's read."""
    good = []
    path = os.path.join(tempfile.mkdtemp(), "DRIVER_LOCK.json")
    real_read, real_boot, real_wait = D._read, D.current_boot_id, D.FENCE_WAIT_S
    D.current_boot_id = lambda: "boot-1"
    D.FENCE_WAIT_S = 0.3
    alive = {}
    D.process_alive = lambda i: alive.get(i.get("pid"), False)
    A, B = ident(41), ident(42)
    try:
        for verb in ("heartbeat", "release"):
            if os.path.exists(path):
                os.remove(path)
            alive.update({41: True, 42: True})
            D.acquire(path, "BENCH", "A holds", A)
            got = {}

            def racing_read(p, _fired=[]):
                snap = real_read(p)
                if p == path and not _fired:        # A has read its own lock; now A's process dies and B takes over
                    _fired.append(1)
                    alive[41] = False
                    got["b"] = D.acquire(path, "FOUNDRY", "B takes over", B)
                return snap
            D._read = racing_read
            try:
                a_ok = D.heartbeat(path, A) if verb == "heartbeat" else D.release(path, "BENCH", A)["ok"]
            finally:
                D._read = real_read
            seat, gen = _holder(path)
            b_ok = got.get("b", {}).get("ok")
            # never both: if B was told it holds the lock, the lock on disk must still be B's
            good.append(case("a superseded holder's %s cannot %s the newer generation's lock" % (
                verb, "overwrite" if verb == "heartbeat" else "delete"),
                "b" in got and (not b_ok or (seat == "FOUNDRY" and gen == got["b"]["generation"])),
                (verb, a_ok, got.get("b"), seat, gen)))

        # a takeover whose rename catches a heartbeat renewed after its check (same generation) puts it back
        if os.path.exists(path):
            os.remove(path)
        alive.update({41: True, 42: True})
        a_gen = D.acquire(path, "BENCH", "A holds", A)["generation"]
        alive[41] = False                           # A reads as gone at the check...

        real_rename = os.rename

        def renewing_rename(src, dst, _fired=[]):
            if src == path and not _fired:          # ...and renews its heartbeat between the check and the rename
                _fired.append(1)                    # (outside any fence: an older clone), same generation
                alive[41] = True
                with open(path) as fh:
                    d = dict(json.load(fh), heartbeat="2099-01-01T00:00:00Z")
                with open(path, "w") as fh:
                    json.dump(d, fh)
            return real_rename(src, dst)
        os.rename = renewing_rename
        try:
            r = D.acquire(path, "FOUNDRY", "takeover", B)
        finally:
            os.rename = real_rename
        seat, gen = _holder(path)
        good.append(case("a takeover that renamed a renewed (same-generation) lock puts it back and re-judges",
                         not r["ok"] and seat == "BENCH" and gen == a_gen, (r, seat, gen)))

        # the liveness probe (a Windows one may take 30 s) never runs while the fence is held
        seen = []
        D.process_alive = lambda i: seen.append(os.path.exists(D._fence_path(path))) or False
        r = D.acquire(path, "FOUNDRY", "probe outside", B)
        good.append(case("liveness is judged outside the fence (a slow probe cannot age it into 'stale')",
                         r["ok"] and seen and not any(seen), (r, seen)))
        D.process_alive = lambda i: alive.get(i.get("pid"), False)
        D.release(path, "FOUNDRY", B)
        a_gen = D.acquire(path, "BENCH", "A holds", A)["generation"]
        r = D.release(path, "FOUNDRY", B, force="repair an unreadable lock", expect=None)
        good.append(case("a force judged on an unreadable lock cannot clear a newly readable holder",
                         not r["ok"] and _holder(path) == ("BENCH", a_gen), r))
        if not os.path.exists(path):
            D.acquire(path, "BENCH", "A holds", A)
        # a crashed process's fence is broken after FENCE_STALE_S; a fresh one is waited on
        with open(D._fence_path(path), "w") as fh:
            fh.write("crashed")
        r = D.release(path, "BENCH", A)
        good.append(case("a live fence makes a release wait, then refuse - never act unfenced",
                         not r["ok"] and "contended" in r["why"] and os.path.exists(path), r))
        os.utime(D._fence_path(path), (1, 1))
        r = D.release(path, "BENCH", A)
        good.append(case("a stale fence (crashed holder) is broken and the release goes through",
                         r["ok"] and not os.path.exists(path) and not os.path.exists(D._fence_path(path)), r))
    finally:
        D._read, D.current_boot_id, D.FENCE_WAIT_S = real_read, real_boot, real_wait
    return good


def win_probe_cases():
    """DRIVER_LOCK_FIX_UNFENCED_WRITES: a failed inspection of a Windows holder is 'cannot inspect' (the heartbeat
    decides), never 'dead'; only a definite no-such-process is dead."""
    import subprocess
    good = []
    real_run, real_host, real_pa = D.subprocess.run, D._local_host, D.process_alive
    D.process_alive = REAL_PROCESS_ALIVE
    D._local_host = lambda: "archmagi"
    w = ident(77, start=123.0, platform="nt")

    def fake(result):
        def run(*a, **k):
            if isinstance(result, Exception):
                raise result
            return subprocess.CompletedProcess(a[0], result[0], stdout=result[1], stderr="")
        return run
    try:
        for label, res, want in (
                ("a PowerShell timeout", subprocess.TimeoutExpired("powershell.exe", 30), None),
                ("no powershell.exe", FileNotFoundError("powershell.exe"), None),
                ("unparseable output (StartTime refused)", (1, ""), None),
                ("a definite no-such-process", (0, "GONE\r\n"), False),
                ("the same start time", (0, "123000\r\n"), True),
                ("a reused pid (other start time)", (0, "999000\r\n"), False)):
            D.subprocess.run = fake(res)
            got = D.process_alive(w)
            good.append(case("windows holder, %s -> %s" % (label, want), got is want, got))
        D.subprocess.run = fake(subprocess.TimeoutExpired("powershell.exe", 30))
        fresh = {"seat": "BENCH", "identity": w, "heartbeat": D._now(), "generation": 3}
        alive, how = D._alive(fresh)
        good.append(case("a live-looking Windows holder whose inspection timed out is held on its fresh heartbeat",
                         alive and "not inspectable" in how, how))
        path = os.path.join(tempfile.mkdtemp(), "DRIVER_LOCK.json")
        with open(path, "w") as fh:
            json.dump(fresh, fh)
        r = D.acquire(path, "FOUNDRY", "ordinary take", ident(78))
        good.append(case("an ordinary take does not break it", not r["ok"] and _holder(path)[0] == "BENCH", r))
    finally:
        D.subprocess.run, D._local_host, D.process_alive = real_run, real_host, real_pa
    return good


def darwin_cases():
    """RIMMANDRAKE_RUN_SELFTEST_CLI_BRIDGE_CASES_GREEN_ON_THE_MAC: on macOS (sys.platform == 'darwin', no /proc),
    driver_lock identifies processes via ps -o lstart= / ppid= / comm= and sysctl kern.bootsessionuuid so live holders
    refuse takes from other clones, reused/dead processes are broken, unreadable ps defers to heartbeat, and foreign
    platform identities are never falsely declared rebooted."""
    import subprocess
    from unittest.mock import patch
    good = []
    real_run, real_host, real_pa = D.subprocess.run, D._local_host, D.process_alive
    D.process_alive = REAL_PROCESS_ALIVE
    D._local_host = lambda: "macbook"
    boot_u1 = "11111111-2222-3333-4444-555555555555"
    boot_u2 = "AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE"
    lstart_a = "Thu Jan  1 21:30:12 2027\n"
    lstart_a_plus1 = "Thu Jan  1 21:30:13 2027\n"
    lstart_b = "Thu Jan  1 21:35:00 2027\n"
    start_a = float(D.calendar.timegm(time.strptime("Thu Jan 1 21:30:12 2027", "%a %b %d %H:%M:%S %Y")))

    def fake_ps(lstarts, boot=boot_u1, comms=None, ppids=None, boom=None, ps_rc=None):
        def run(argv, **k):
            if boom and argv[0] == "ps":
                raise boom
            if argv[:2] == ["sysctl", "-n"]:
                if isinstance(boot, Exception):
                    raise boot
                return subprocess.CompletedProcess(argv, 0 if boot is not None else 1,
                                                   stdout=(boot + "\n") if boot else "", stderr="")
            if argv[0] == "ps":
                fmt = argv[argv.index("-o") + 1]
                pid = int(argv[argv.index("-p") + 1])
                if fmt == "lstart=":
                    val = lstarts.get(pid)
                    rc = ps_rc if ps_rc is not None else (0 if val is not None else 1)
                    return subprocess.CompletedProcess(argv, rc, stdout=val or "", stderr="")
                if fmt == "comm=":
                    val = (comms or {}).get(pid, "")
                    return subprocess.CompletedProcess(argv, 0 if val else 1, stdout=val + ("\n" if val else ""), stderr="")
                if fmt == "ppid=":
                    val = (ppids or {}).get(pid)
                    return subprocess.CompletedProcess(argv, 0 if val is not None else 1,
                                                       stdout=("%d\n" % val) if val is not None else "", stderr="")
            return subprocess.CompletedProcess(argv, 1, stdout="", stderr="unexpected")
        return run

    dead_pids = {999}

    def fake_kill(p, s):
        if p in dead_pids:
            raise ProcessLookupError()
        if p == 777:
            raise PermissionError()
        if p == 888:
            raise OSError("unexpected")
        return None

    try:
        with patch.object(D.sys, "platform", "darwin"), \
             patch.object(D.os, "name", "posix"), \
             patch.object(D.socket, "gethostname", return_value="macbook"), \
             patch.object(D.os, "kill", side_effect=fake_kill), \
             patch.dict(os.environ, {"RM_DRIVER_PID": "101"}), \
             patch.object(D, "_DARWIN_STARTS", {}), \
             patch.object(D, "_DARWIN_BOOT_ID", None):
            D.subprocess.run = fake_ps({101: lstart_a, 202: lstart_b, 777: lstart_a})
            id_a = D.my_identity()
            good.append(case("darwin: my_identity sets platform='darwin', numeric start, and bootsessionuuid",
                             id_a["platform"] == "darwin" and id_a["pid"] == 101
                             and id_a["start"] == start_a and id_a["boot_id"] == boot_u1, id_a))
            with patch.object(D.os, "getpid", return_value=202):
                f_id = D._fence_identity()
                # Second call uses _DARWIN_STARTS cache (no second ps spawn).
                D.subprocess.run = fake_ps({}, boom=AssertionError("_fence_identity should use _DARWIN_STARTS cache"))
                f_id2 = D._fence_identity()
            good.append(case("darwin: _fence_identity sets platform='darwin' and caches start",
                             f_id == f_id2 and f_id["platform"] == "darwin" and f_id["start"] is not None, f_id))
            D.subprocess.run = fake_ps({101: lstart_a, 202: lstart_b, 777: lstart_a})
            good.append(case("darwin: live holder with matching lstart reads alive (True)",
                             D.process_alive(id_a) is True, D.process_alive(id_a)))
            # EPERM from os.kill proceeds to ps (process alive under another user); other OSError -> None.
            good.append(case("darwin: EPERM from os.kill proceeds to ps -> True",
                             D.process_alive(dict(id_a, pid=777)) is True))
            good.append(case("darwin: unexpected OSError from os.kill -> None",
                             D.process_alive(dict(id_a, pid=888)) is None))
            # Reused pid 1 second later reads dead (False) with < 0.5 tolerance.
            D.subprocess.run = fake_ps({101: lstart_a_plus1})
            good.append(case("darwin: reused pid 1 s later reads dead (False)",
                             D.process_alive(id_a) is False, D.process_alive(id_a)))
            # ProcessLookupError reads dead (False) without spawning ps.
            id_dead = dict(id_a, pid=999)
            D.subprocess.run = fake_ps({}, boom=AssertionError("os.kill ESRCH should not spawn ps"))
            good.append(case("darwin: ESRCH from os.kill reads dead (False) immediately",
                             D.process_alive(id_dead) is False))
            # ps failure when process exits mid-probe -> False; while still alive -> None.
            D.subprocess.run = fake_ps({}, ps_rc=1)
            good.append(case("darwin: ps non-zero while pid still exists -> None", D.process_alive(id_a) is None))
            calls = [0]

            def vanish_on_second(p, s):
                calls[0] += 1
                if calls[0] >= 2:
                    raise ProcessLookupError()
            with patch.object(D.os, "kill", side_effect=vanish_on_second):
                good.append(case("darwin: ps non-zero + second os.kill ESRCH -> False", D.process_alive(id_a) is False))
            # Unreadable ps (timeout / missing ps / unparseable) while pid exists reads None (heartbeat decides).
            for lbl, run_fn in (
                    ("ps timeout", fake_ps({}, boom=subprocess.TimeoutExpired("ps", 15))),
                    ("no ps", fake_ps({}, boom=FileNotFoundError("ps"))),
                    ("unparseable lstart", fake_ps({101: "not-a-date\n"}))):
                D.subprocess.run = run_fn
                got = D.process_alive(id_a)
                good.append(case("darwin: %s -> None (never false dead)" % lbl, got is None, got))
            # _alive() falls back to fresh vs stale heartbeat when ps is unreadable.
            D.subprocess.run = fake_ps({}, boom=subprocess.TimeoutExpired("ps", 15))
            alive_f, why_f = D._alive({"identity": id_a, "heartbeat": D._now()})
            alive_s, why_s = D._alive({"identity": id_a, "heartbeat": "2020-01-01T00:00:00Z"})
            good.append(case("darwin: _alive defers to fresh/stale heartbeat on unreadable ps",
                             alive_f and "not inspectable" in why_f and not alive_s, (alive_f, why_f, alive_s, why_s)))
            # Unreadable sysctl boot_id returns None and does not declare live holder dead.
            D.subprocess.run = fake_ps({101: lstart_a}, boot="")
            with patch.object(D, "_DARWIN_BOOT_ID", None):
                ua, uwhy = D._alive({"identity": id_a, "heartbeat": D._now()})
                good.append(case("darwin: unreadable sysctl boot_id returns None without false death",
                                 D._darwin_boot_id() is None and D.current_boot_id() is None
                                 and D.process_alive(id_a) is True and ua, (ua, uwhy)))
            # Reboot (different bootsessionuuid) reads dead with reboot message in _alive().
            D.subprocess.run = fake_ps({101: lstart_a}, boot=boot_u2)
            with patch.object(D, "_DARWIN_BOOT_ID", None):
                ra, rwhy = D._alive({"identity": id_a, "heartbeat": D._now()})
                good.append(case("darwin: holder from previous boot reads dead with reboot reason",
                                 not ra and "rebooted" in rwhy, (ra, rwhy)))
            # Hostless wsl identity inspected on darwin is NOT falsely declared rebooted (defers to heartbeat).
            D.subprocess.run = fake_ps({101: lstart_a}, boot=boot_u1)
            wsl_hostless = {"pid": 101, "start": 50.0, "boot_id": "wsl-uuid-1", "platform": "wsl", "host": ""}
            wa, wwhy = D._alive({"identity": wsl_hostless, "heartbeat": D._now()})
            good.append(case("darwin: hostless wsl identity defers to heartbeat, never false reboot",
                             wa and "not inspectable" in wwhy, (wa, wwhy)))
            # owner_pid walks ps ppid/comm to find claude ancestor, and treats launchd/tmux (pid > 1) as session managers.
            with patch.dict(os.environ, {}, clear=True), \
                 patch.object(D.os, "getpid", return_value=300), \
                 patch.object(D.os, "getppid", return_value=250):
                D.subprocess.run = fake_ps({}, comms={250: "/bin/zsh", 200: "/usr/local/bin/claude"},
                                           ppids={300: 250, 250: 200, 200: 1})
                good.append(case("darwin: owner_pid walks ps ancestors to find claude", D.owner_pid() == 200, D.owner_pid()))
            for mgr_pid, mgr_path in ((50, "/sbin/launchd"), (51, "/opt/homebrew/bin/tmux")):
                with patch.dict(os.environ, {}, clear=True), \
                     patch.object(D.os, "getpid", return_value=301), \
                     patch.object(D.os, "getppid", return_value=mgr_pid):
                    D.subprocess.run = fake_ps({}, comms={mgr_pid: mgr_path}, ppids={301: mgr_pid, mgr_pid: 1})
                    good.append(case("darwin: %s parent (pid %d > 1) does not own orphan take" % (mgr_path, mgr_pid),
                                     D.owner_pid() == 301, D.owner_pid()))
            # End-to-end acquire / refuse / release (non-holder + holder) / break dead & reused pid on darwin.
            D.subprocess.run = fake_ps({101: lstart_a, 202: lstart_b})
            path = os.path.join(tempfile.mkdtemp(), "DARWIN_LOCK.json")
            with patch.dict(os.environ, {"RM_DRIVER_PID": "202"}), \
                 patch.object(D, "_DARWIN_STARTS", {}), \
                 patch.object(D, "_DARWIN_BOOT_ID", None):
                id_b = D.my_identity()
            r1 = D.acquire(path, "BENCH", "clone A", id_a)
            r2 = D.acquire(path, "FOUNDRY", "clone B", id_b)
            rel_bad = D.release(path, "FOUNDRY", id_b)
            good.append(case("darwin: second live clone refused and non-holder release refused",
                             r1["ok"] and not r2["ok"] and "alive" in r2["why"] and not rel_bad["ok"],
                             (r1, r2, rel_bad)))
            # Break when holder pid is reused (different lstart).
            D.subprocess.run = fake_ps({101: lstart_a_plus1, 202: lstart_b})
            r3 = D.acquire(path, "FOUNDRY", "after reuse", id_b)
            good.append(case("darwin: reused-pid holder lock is broken cleanly",
                             r3["ok"] and r3.get("broke") and r3["generation"] == 2, r3))
            # Holder release frees lock.
            rel_ok = D.release(path, "FOUNDRY", id_b)
            good.append(case("darwin: holder release frees lock", rel_ok["ok"] and not os.path.exists(path), rel_ok))
            # Break dead holder (ESRCH).
            D.subprocess.run = fake_ps({202: lstart_b})
            r4 = D.acquire(path, "BENCH", "dying", id_dead)
            r5 = D.acquire(path, "FOUNDRY", "after death", id_b)
            good.append(case("darwin: dead holder lock is broken cleanly",
                             r4["ok"] and r5["ok"] and r5.get("broke"), (r4, r5)))
        # Outside darwin, a darwin identity cannot be inspected -> None (never false dead).
        with patch.object(D.sys, "platform", "linux"):
            good.append(case("non-darwin host inspecting darwin identity -> None",
                             D.process_alive(id_a) is None, D.process_alive(id_a)))
    finally:
        D.subprocess.run, D._local_host, D.process_alive = real_run, real_host, real_pa
    return good


def cli_cases():
    """rimflow bridge take/release consult the driver lock: two windows of the SAME seat are told apart."""
    import importlib
    import shutil
    import subprocess
    importlib.reload(D)
    here = os.path.dirname(os.path.abspath(__file__))
    cli = os.path.join(here, "cli.py")
    tmp = tempfile.mkdtemp(prefix="rf_dlock_")
    os.makedirs(os.path.join(tmp, "items"))
    a = subprocess.Popen(["sleep", "120"])
    b = subprocess.Popen(["sleep", "120"])
    base = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID")}
    import control
    ctl_db = os.path.join(tmp, "control.sqlite")
    control.init(ctl_db, seed_settings=True)
    base.update(RIMFLOW_LEDGER=os.path.join(tmp, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(tmp, "items"),
                RIMFLOW_PROBE="no-reading", RM_HOST="archmagi",    # the host-less take locks only on Archmagi
                RIMFLOW_DRIVER_LOCK=os.path.join(tmp, "DRIVER_LOCK.json"), RM_CONTROL_DB=ctl_db)

    def rf(seat, pid, *args):
        e = dict(base, RIMFLOW_SEAT=seat, RM_DRIVER_PID=str(pid))
        return subprocess.run([sys.executable, cli] + list(args), env=e, capture_output=True, text=True)
    good = []
    try:
        r = rf("BENCH", a.pid, "bridge", "take", "--for", "window A")
        good.append(case("cli: BENCH window A takes", r.returncode == 0, r.stdout + r.stderr))
        r = rf("BENCH", b.pid, "bridge", "take", "--for", "window B")
        good.append(case("cli: BENCH window B (same seat, other process) is refused", r.returncode != 0 and
                         "driver lock" in (r.stdout + r.stderr), (r.stdout + r.stderr)[-200:]))
        r = rf("BENCH", b.pid, "bridge", "idle", "--for", "a relentless stage")
        good.append(case("cli: `bridge idle` agrees with the take: B of the same seat reads NOT TAKEABLE",
                         r.returncode == 1 and "driver lock held by" in r.stdout, (r.stdout + r.stderr)[-200:]))
        r = rf("BENCH", a.pid, "bridge", "idle", "--for", "window A itself")
        good.append(case("cli: `bridge idle` from the holder's own process reads TAKEABLE",
                         r.returncode == 0 and r.stdout.startswith("TAKEABLE"), (r.stdout + r.stderr)[-200:]))
        r = rf("BENCH", b.pid, "bridge", "release")
        good.append(case("cli: window B's release leaves A's driver lock in place",
                         os.path.exists(base["RIMFLOW_DRIVER_LOCK"]), (r.stdout + r.stderr)[-200:]))
        a.kill()
        a.wait()
        r = rf("FOUNDRY", b.pid, "bridge", "take", "--for", "after A died")
        good.append(case("cli: once A's process is gone, the next take wins", r.returncode == 0,
                         (r.stdout + r.stderr)[-200:]))
        r = rf("FOUNDRY", b.pid, "bridge", "release")
        good.append(case("cli: holder release frees the driver lock", r.returncode == 0 and
                         not os.path.exists(base["RIMFLOW_DRIVER_LOCK"]), (r.stdout + r.stderr)[-200:]))
    finally:
        for p in (a, b):
            if p.poll() is None:
                p.kill()
        shutil.rmtree(tmp, ignore_errors=True)
    return good


if __name__ == "__main__":
    sys.exit(main())
