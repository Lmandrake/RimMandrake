"""modcheck.selftest -- offline proof of the floor/chain/status/report
contracts. No socket, no game -- see rimdrive/selftest.py's own docstring
for why this discipline exists; modcheck inherits it.

    python3 src/RimMandrake/Utils/modcheck/selftest.py

Picked up automatically by run_selftests.py (glob `selftest*.py` under src/).
"""
# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
# t_floor_triage_positive_counts (floor.triage over the REAL deployed mod tree, ~110 s of drvfs IO)
# moved to selftest_deployed_floor.py on 2026-10-08: it is a live-install check, run by
# `run_selftests.py --tier deployed`, not on every commit.
import os
import shutil
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_UTILS = os.path.dirname(_HERE)
for p in (_HERE, _UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)

import floor  # noqa: E402
import report  # noqa: E402
import runner  # noqa: E402
import status  # noqa: E402
from suite import Suite, TestContext, PASS, FAIL, UNMEASURED, ExpectationFailed  # noqa: E402
from rimdrive import UNVERIFIED  # noqa: E402
from rimdrive.session import Session  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    if cond:
        print("  ok   %s" % name)
    else:
        print("  FAIL %s  %s" % (name, detail))
        FAILURES.append(name)


# ------------------------------------------------------------------- floor

def t_floor_uncovered():
    toggles = ["pitsEnabled", "spikesEnabled"]
    components = [{"toggle": "pitsEnabled", "beyond_toggle": False},
                 {"toggle": None, "beyond_toggle": True}]
    missing = floor.uncovered(toggles, components)
    check("floor: an uncovered toggle is reported", missing == ["spikesEnabled"],
         missing)


def t_floor_met_when_every_toggle_has_a_component():
    missing = floor.uncovered(["a"], [{"toggle": "a", "beyond_toggle": False}])
    check("floor: fully covered toggles report nothing missing", missing == [])


# ------------------------------------------------------------ suite/chain

def _fake_session():
    """A bare Session (no socket) with a scripted `.call`, matching
    rimdrive/selftest.py's own `_bare_session` pattern -- reimplemented here
    rather than imported, since it is a test fixture, not library surface."""
    s = Session.__new__(Session)
    s.strict = True
    s.quiet = True
    s.calls = 0
    s.mutations = 0
    s.no_ops = []
    s.unverified = []
    s.litter = []
    s.call = lambda tool, **p: {"success": True}
    return s


def t_chain_happy_path_is_pass():
    suite = Suite("t_mod")

    @suite.chain("c1")
    def c1(t):
        with t.component("comp_a", beyond_toggle=True):
            pass   # no verbs at all -- still a valid, trivially-passing component

    session = _fake_session()
    result = runner.run_suite(suite, session)
    verdicts = [c["verdict"] for chain in result["chains"] for c in chain["components"]]
    check("chain: a clean component passes", verdicts == [PASS], verdicts)
    check("chain: all_green true with no failures", result["all_green"] is True)


def t_empty_suite_is_not_green():
    suite = Suite("t_mod")

    @suite.chain("c1")
    def c1(t):
        pass            # opens no component: nothing was measured

    result = runner.run_suite(suite, _fake_session())
    check("chain: a suite that recorded no component is not all_green (all() of nothing is True)",
         result["all_green"] is False, result["all_green"])


def t_chain_failure_marks_downstream_unmeasured_and_continues():
    suite = Suite("t_mod")
    order = []

    @suite.chain("c1")
    def c1(t):
        with t.component("first_ok", beyond_toggle=True):
            order.append("first_ok body ran")
        with t.component("second_fails", beyond_toggle=True):
            order.append("second_fails body ran")
            raise RuntimeError("boom")
        with t.component("third_unreachable_state", beyond_toggle=True):
            order.append("third body ran")   # runs, but every t.* verb no-ops
            t.wait_ticks(60)                  # must be a no-op: upstream_failed

    session = _fake_session()
    bridge_calls = []      # _fake_session's `.calls` int is never incremented by the scripted lambda: count here
    session.call = lambda tool, **p: bridge_calls.append(tool) or {"success": True}
    result = runner.run_suite(suite, session)
    verdicts = [c["verdict"] for c in result["chains"][0]["components"]]
    check("chain: first component still passes", verdicts[0] == PASS, verdicts)
    check("chain: the raising component is FAIL", verdicts[1] == FAIL, verdicts)
    check("chain: a component after a failure is UNMEASURED",
         verdicts[2] == UNMEASURED, verdicts)
    check("chain: the run continues past a failure (all three bodies ran)",
         order == ["first_ok body ran", "second_fails body ran", "third body ran"],
         order)
    # run_suite itself makes housekeeping calls (map_info ...); the no-op wait_ticks must have moved no game time
    moved = [c for c in bridge_calls if c in ("rimworld/step_game_ticks", "jawa/safe_advance")]
    check("chain: a no-op verb after upstream_failed moved no game time",
         moved == [], bridge_calls)
    check("chain: a failure is not silently dropped -- it's marked FAIL, not PASS",
         not result["all_green"])
    check("chain: the failing component was handed to on_finding",
         len(result["findings"]) == 1 and result["findings"][0].name == "second_fails")


def t_script_declared_unmeasured_is_not_a_fail():
    suite = Suite("t_mod")

    @suite.chain("c1")
    def c1(t):
        with t.component("needs_fresh_map", beyond_toggle=True):
            raise ExpectationFailed("UNMEASURED: needs a FRESH Scald map")
        with t.component("real_fail", beyond_toggle=True):
            raise ExpectationFailed("defs missing")

    result = runner.run_suite(suite, _fake_session())
    verdicts = [c["verdict"] for c in result["chains"][0]["components"]]
    check("unmeasured: a script-declared UNMEASURED is UNMEASURED, not FAIL", verdicts[0] == UNMEASURED, verdicts)
    check("unmeasured: it files no finding", result["findings"] == [], result["findings"])
    # control: a plain ExpectationFailed still FAILs
    suite2 = Suite("t_mod")

    @suite2.chain("c1")
    def c2(t):
        with t.component("plain", beyond_toggle=True):
            raise ExpectationFailed("defs missing")

    r2 = runner.run_suite(suite2, _fake_session())
    check("unmeasured control: a plain ExpectationFailed is still FAIL", r2["chains"][0]["components"][0]["verdict"] == FAIL)


def t_unverified_write_taints_pass_but_is_not_a_failure():
    suite = Suite("t_mod")

    @suite.chain("c1")
    def c1(t):
        with t.component("channel_less_write", beyond_toggle=True):
            t._record("some write with no read-back", UNVERIFIED)

    session = _fake_session()
    result = runner.run_suite(suite, session)
    verdict = result["chains"][0]["components"][0]["verdict"]
    check("UNVERIFIED: component still passes overall",
         str(verdict).startswith("PASS"), verdict)
    check("UNVERIFIED: the count is visible in the verdict, never hidden",
         verdict == "PASS(UNVERIFIED 1)", verdict)
    check("UNVERIFIED: an unverified pass still counts toward all_green",
         result["all_green"] is True)


def t_expect_pawn_despawned():
    suite = Suite("t_mod")

    @suite.chain("c1")
    def c1(t):
        with t.component("captured", beyond_toggle=True):
            t.expect_pawn_despawned("Pawn_1")

    session = _fake_session()
    session.call = lambda tool, **p: (
        {"pawns": []} if tool == "jawa/list_pawns" else {"success": True})
    result = runner.run_suite(suite, session)
    check("expect_pawn_despawned: passes when the pawn is gone from list_pawns",
         result["all_green"] is True)

    session2 = _fake_session()
    session2.call = lambda tool, **p: (
        {"pawns": [{"id": "Pawn_1", "x": 5, "z": 5}]}
        if tool == "jawa/list_pawns" else {"success": True})
    result2 = runner.run_suite(suite, session2)
    verdict = result2["chains"][0]["components"][0]["verdict"]
    check("expect_pawn_despawned: fails when the pawn is still on the map",
         verdict == FAIL, verdict)


def _log_session(line_after_mark, line_at_mark=None):
    """A session whose drain_log is empty (or `line_at_mark`) when the chain-start mark is read and then holds `line_after_mark`."""
    session = _fake_session()
    n = {"drain": 0}

    def call(tool, **p):
        if tool != "jawa/drain_log":
            return {"success": True}
        n["drain"] += 1
        if n["drain"] == 1:                       # the runner's chain-start mark
            return {"messages": [{"text": line_at_mark}] if line_at_mark else []}
        return {"messages": [{"text": line_after_mark}]}
    session.call = call
    return session


def t_expect_log_contains():
    suite = Suite("t_mod")

    @suite.chain("c1")
    def c1(t):
        with t.component("scan", beyond_toggle=True):
            t.expect_log_contains("RMPitsDebug", field="sprung", value="True")

    good = "[RMPitsDebug] SCAN_DONE RM_OpenPit_Bare covered=True sprung=True"
    result = runner.run_suite(suite, _log_session(good))
    check("expect_log_contains: passes when a line written AFTER the mark matches field=value",
         result["all_green"] is True)

    bad = "[RMPitsDebug] SCAN_DONE RM_OpenPit_Bare covered=True sprung=False"
    result2 = runner.run_suite(suite, _log_session(bad))
    verdict = result2["chains"][0]["components"][0]["verdict"]
    check("expect_log_contains: fails when the log shows the wrong value", verdict == FAIL, verdict)

    # CAN-FAIL: the matching line was already in the buffer at the chain-start mark (a stale line from an earlier
    # chain or run) and nothing new was written -- the row must go red, not pass on the old line.
    result3 = runner.run_suite(suite, _log_session(good, line_at_mark=good))
    verdict3 = result3["chains"][0]["components"][0]["verdict"]
    check("expect_log_contains: a STALE line present at the chain-start mark does not pass", verdict3 == FAIL, verdict3)

    # an unreadable mark withholds the verdict (UNMEASURED), it never reads as stale-OK
    s4 = _fake_session()
    s4.call = lambda tool, **p: ({"success": False, "message": "boom"} if tool == "jawa/drain_log" else {"success": True})
    result4 = runner.run_suite(suite, s4)
    verdict4 = result4["chains"][0]["components"][0]["verdict"]
    check("expect_log_contains: an unreadable chain-start mark is UNMEASURED", verdict4 == UNMEASURED, verdict4)


def t_set_setting():
    suite = Suite("t_mod")

    @suite.chain("c1")
    def c1(t):
        with t.component("toggle_off", toggle="fooEnabled"):
            t.set_setting("some.mod.Settings", {"fooEnabled": False})

    session = _fake_session()

    def _call_takes(tool, **p):
        if tool == "jawa/mod_settings_field":
            if p.get("action") == "get":
                return {"success": True, "value": "False"}
            return {"success": True, "valueAfter": "False"}
        return {"success": True}
    session.call = _call_takes
    result = runner.run_suite(suite, session)
    check("set_setting: passes when the read-back matches",
         result["all_green"] is True)

    session2 = _fake_session()

    def _call_does_not_take(tool, **p):
        if tool == "jawa/mod_settings_field":
            if p.get("action") == "get":
                return {"success": True, "value": "True"}   # did not take
            return {"success": True, "valueAfter": "True"}
        return {"success": True}
    session2.call = _call_does_not_take
    result2 = runner.run_suite(suite, session2)
    verdict = result2["chains"][0]["components"][0]["verdict"]
    check("set_setting: fails when the setting did not actually take",
         verdict == FAIL, verdict)

    session3 = _fake_session()

    def _call_set_refused(tool, **p):
        if tool == "jawa/mod_settings_field" and p.get("action") == "set":
            return {"success": False, "message": "no such field"}
        return {"success": True}
    session3.call = _call_set_refused
    result3 = runner.run_suite(suite, session3)
    verdict3 = result3["chains"][0]["components"][0]["verdict"]
    check("set_setting: fails when the setter itself reports failure",
         verdict3 == FAIL, verdict3)

    suite_persist = Suite("t_mod")

    @suite_persist.chain("c1")
    def c1_persist(t):
        with t.component("toggle_off", toggle="fooEnabled"):
            t.set_setting("some.mod.Settings", {"fooEnabled": False},
                         persist=True)

    session4 = _fake_session()
    session4.call = lambda tool, **p: {"success": True}
    result4 = runner.run_suite(suite_persist, session4)
    verdict4 = result4["chains"][0]["components"][0]["verdict"]
    check("set_setting: persist=True is refused, never silently ignored",
         verdict4 == FAIL, verdict4)


def t_precondition_from_outside_the_script_is_refused():
    # spec §1: "a component whose preconditions came from outside the script
    # is a lint error" -- modelled here as the chain itself raising
    # Precondition before any component opens; the runner does not catch
    # that specially, so it propagates as a script bug, same as any other
    # exception raised outside a `with t.component()` block.
    from suite import Precondition
    suite = Suite("t_mod")

    @suite.chain("c1")
    def c1(t):
        raise Precondition("this chain assumed a pawn already existed")

    session = _fake_session()
    try:
        runner.run_suite(suite, session)
        check("a Precondition violation outside any component propagates", False)
    except Precondition:
        check("a Precondition violation outside any component propagates", True)


# ------------------------------------------------------------------ status

def t_mod_hash_changes_with_content():
    d = tempfile.mkdtemp()
    try:
        with open(os.path.join(d, "Foo.xml"), "w") as f:
            f.write("<A/>")
        h1 = status.mod_hash(d)
        with open(os.path.join(d, "Foo.xml"), "w") as f:
            f.write("<B/>")
        h2 = status.mod_hash(d)
        check("mod_hash: changes when a file's content changes", h1 != h2)
    finally:
        shutil.rmtree(d)


def t_mod_hash_ignores_validation_py():
    d = tempfile.mkdtemp()
    try:
        with open(os.path.join(d, "Foo.xml"), "w") as f:
            f.write("<A/>")
        h1 = status.mod_hash(d)
        with open(os.path.join(d, "validation.py"), "w") as f:
            f.write("from modcheck import Suite\n")
        h2 = status.mod_hash(d)
        check("mod_hash: unaffected by validation.py (editing the test "
             "harness is not a mod behaviour change)", h1 == h2)
    finally:
        shutil.rmtree(d)


def t_status_registry_roundtrip_and_staleness():
    d = tempfile.mkdtemp()
    real_log, real_lock = status.LOG_PATH, status.LOCK_PATH
    status.LOG_PATH = os.path.join(d, "modcheck_status.json")
    status.LOCK_PATH = status.LOG_PATH + ".lock"
    try:
        mod_dir = os.path.join(d, "mod")
        os.makedirs(mod_dir)
        with open(os.path.join(mod_dir, "Foo.xml"), "w") as f:
            f.write("<A/>")
        check("status: NEVER RUN before any record", status.check("T", mod_dir) == "NEVER RUN")
        status.record_run("T", mod_dir, "run1", all_green=True)
        check("status: GREEN right after a clean run", status.check("T", mod_dir) == "GREEN")
        with open(os.path.join(mod_dir, "Foo.xml"), "w") as f:
            f.write("<B/>")
        check("status: an undeclared edit goes STALE", status.check("T", mod_dir) == "STALE")
        try:
            status.declare_minor("U", mod_dir, "typo fix")
            check("status: declare_minor refuses a mod never run green", False)
        except RuntimeError:
            check("status: declare_minor refuses a mod never run green", True)
        status.declare_minor("T", mod_dir, "typo fix")
        check("status: declare_minor re-greens at the new hash",
             status.check("T", mod_dir) == "GREEN")
    finally:
        status.LOG_PATH, status.LOCK_PATH = real_log, real_lock
        shutil.rmtree(d)


def t_status_rename_key_moves_entry_and_refuses_collision():
    d = tempfile.mkdtemp()
    real_log, real_lock = status.LOG_PATH, status.LOCK_PATH
    status.LOG_PATH = os.path.join(d, "modcheck_status.json")
    status.LOCK_PATH = status.LOG_PATH + ".lock"
    try:
        mod_dir = os.path.join(d, "mod")
        os.makedirs(mod_dir)
        with open(os.path.join(mod_dir, "Foo.xml"), "w") as f:
            f.write("<A/>")
        status.record_run("OldName", mod_dir, "run1", all_green=True)

        try:
            status.rename_key("NoSuchKey", "New", "test")
            check("rename_key: refuses when the old key has no entry", False)
        except RuntimeError:
            check("rename_key: refuses when the old key has no entry", True)

        entry = status.rename_key("OldName", "NewName", "renamed for test")
        data = status.load()
        check("rename_key: old key is gone", "OldName" not in data, data)
        check("rename_key: new key holds the moved entry",
             data.get("NewName", {}).get("run_id") == "run1", data)
        check("rename_key: returns the moved entry",
             entry.get("run_id") == "run1", entry)

        status.record_run("Collider", mod_dir, "run2", all_green=True)
        try:
            status.rename_key("NewName", "Collider", "test")
            check("rename_key: refuses to clobber an existing destination key",
                 False)
        except RuntimeError:
            check("rename_key: refuses to clobber an existing destination key",
                 True)
        data = status.load()
        check("rename_key: a refused rename leaves both keys untouched",
             "NewName" in data and "Collider" in data, data)

        try:
            status.forget_key("NoSuchKey", "test")
            check("forget_key: refuses when the key has no entry", False)
        except RuntimeError:
            check("forget_key: refuses when the key has no entry", True)

        status.forget_key("NewName", "test cleanup")
        data = status.load()
        check("forget_key: the key is gone", "NewName" not in data, data)
        check("forget_key: an unrelated key is untouched",
             "Collider" in data, data)
    finally:
        status.LOG_PATH, status.LOCK_PATH = real_log, real_lock
        shutil.rmtree(d)


# ------------------------------------------------------------------ report

def t_report_renders_verdict_and_mod_name():
    summary = {"all_green": False, "chains": [
        {"name": "c1", "components": [
            {"name": "comp_a", "toggle": None, "beyond_toggle": True,
            "verdict": "FAIL", "detail": "boom", "evidence": [], "screenshots": []}]}]}
    out = report.render("RM_PitTraps", summary)
    check("report: mod name appears", "RM_PitTraps" in out)
    check("report: RED shown for a non-green run", "RED" in out)
    check("report: the failing component's name appears", "comp_a" in out)
    check("report: is well-formed enough to open (has html/body tags)",
         "<html>" in out and "</html>" in out)


# ------------------------------------------------------------------ runner

def t_run_dry_run_never_calls_subprocess():
    import subprocess
    calls = []
    real_run = subprocess.run
    subprocess.run = lambda *a, **k: calls.append(a) or real_run(
        ["true"] if os.name != "nt" else ["cmd", "/c", "exit 0"],
        capture_output=True)
    try:
        results = runner.run([("NoSuchMod", "SOME_ITEM_1")], dry_run=True)
        check("runner: dry_run makes no subprocess calls", calls == [], calls)
        check("runner: dry_run still returns a per-mod result shape",
             "NoSuchMod" in results and results["NoSuchMod"]["dry_run"] is True)
    finally:
        subprocess.run = real_run


def t_restore_full_runs_even_when_a_mod_load_fails():
    """The `finally: restore_full()` in `run()` is the load-bearing safety
    property here: a mod that fails to even LOAD (bad validation.py, no
    suite) must not leave the owner's list on MINIMAL."""
    import subprocess
    from unittest.mock import patch
    calls = []
    real_run = subprocess.run

    def fake_run(cmd, **kw):
        calls.append(cmd)
        class R:
            returncode = 0
            stdout = ""
            stderr = ""
        return R()

    subprocess.run = fake_run
    try:
        with patch.dict(os.environ, {"MODCHECK_STALE_KEEP_COMPOSED": ""}):
            try:
                runner.run([("Definitely_Not_A_Real_Mod_Folder", "X_1")], dry_run=False)
            except RuntimeError:
                pass
        restore_calls = [c for c in calls if "--restore" in c]
        check("runner: restore_full is called even after a load failure",
             len(restore_calls) == 1, calls)
    finally:
        subprocess.run = real_run


def t_a_caller_that_owns_its_game_is_left_on_the_composed_list():
    """MODCHECK_STALE_KEEP_COMPOSED=1 (the SteveDesktop worker, which owns its game): run() never writes FULL back.
    The owner's ruling of 2026-10-24 says there is no restore step. FULL.LATEST is the old 1.6 wide list, and its
    Workshop mods with no 1.7 rang disk.rimworld_version_off after every Steve job (6 on Steve2, 2026-12-07)."""
    import subprocess
    from unittest.mock import patch
    calls = []
    real_run = subprocess.run

    def fake_run(cmd, **kw):
        calls.append(cmd)
        class R:
            returncode = 0
            stdout = ""
            stderr = ""
        return R()

    subprocess.run = fake_run
    try:
        with patch.dict(os.environ, {"MODCHECK_STALE_KEEP_COMPOSED": "1"}):
            try:
                runner.run([("Definitely_Not_A_Real_Mod_Folder", "X_1")], dry_run=False)
            except RuntimeError:
                pass
        restore_calls = [c for c in calls if "--restore" in c]
        check("runner: a caller that owns its game (MODCHECK_STALE_KEEP_COMPOSED=1) gets no FULL restore",
              not restore_calls, calls)
    finally:
        subprocess.run = real_run


def t_windows_python_shells_posix_scripts_through_wsl():
    real = os.name
    check("runner: D:\\ path maps to /mnt/d", runner._wsl_path("D:\\Luke\\dev\\x.py") == "/mnt/d/Luke/dev/x.py")
    check("runner: POSIX path unchanged", runner._wsl_path("/tmp/a.py") == "/tmp/a.py")
    cmd = runner.py_cmd("/x/modlist_swap.py", "--restore", "--apply")
    if real != "nt":
        check("runner: py_cmd is plain python3 off Windows", cmd == ["python3", "/x/modlist_swap.py", "--restore", "--apply"], cmd)
    else:
        check("runner: py_cmd goes through wsl.exe on Windows", cmd[:2] == ["wsl.exe", "python3"], cmd)


def t_ensure_playing_map():
    class C:
        def __init__(self, st): self.st = st
        def call(self, tool, p): return {"programState": self.st}
    check("runner: playing map left alone", runner.ensure_playing_map(_client=C("Playing"),
          _starter=lambda: (_ for _ in ()).throw(AssertionError("started"))) == "playing")
    class R: returncode = 0; stdout = ""; stderr = ""
    ok_gate = lambda: {"ok": True, "problems": []}   # noqa: E731
    check("runner: no map -> starter runs", runner.ensure_playing_map(_client=C("Entry"), _starter=lambda: R(), _gate=ok_gate) == "started")
    try:
        runner.ensure_playing_map(_client=C("Entry"), _gate=lambda: {"ok": False, "problems": ["1 missing RimMandrake type(s): X"]},
                                  _starter=lambda: (_ for _ in ()).throw(AssertionError("started a map on a broken load")))
        check("runner: launch gate refuses to start a map when RimMandrake types are missing", False)
    except RuntimeError as e:
        check("runner: launch gate refuses to start a map when RimMandrake types are missing", "launch gate" in str(e))
    R.returncode = 1
    try:
        runner.ensure_playing_map(_client=C("Entry"), _starter=lambda: R(), _gate=ok_gate)
        check("runner: failed starter raises", False)
    except RuntimeError:
        check("runner: failed starter raises", True)
    check("runner: dry-run skips", runner.ensure_playing_map(dry_run=True) == "dry-run")

    class Slow:     # a game still loading: two timeouts, then it answers
        def __init__(self, fails): self.fails, self.n = fails, 0
        def call(self, tool, p):
            if tool != "rimworld/get_ui_state":
                return {}      # the roster read on a Playing map: unread, so the map is kept
            self.n += 1
            if self.n <= self.fails:
                raise TimeoutError("timed out after 30.0s")
            return {"programState": "Playing"}
    c = Slow(2)
    check("runner: a loading game that answers late is waited for",
          runner.ensure_playing_map(_client=c, _sleep=lambda s: None) == "playing" and c.n == 3)
    try:
        runner.ensure_playing_map(_client=Slow(99), _patience_s=-1, _sleep=lambda s: None)
        check("runner: a bridge that never answers still raises", False)
    except RuntimeError as e:
        check("runner: a bridge that never answers still raises", "cannot ask the bridge for programState" in str(e))

    # RUNNER_COLONY_REVIVE_NOBODY_HOME: a Playing map with zero live colonists was reused forever (canary red twice,
    # testq lane paused 2026-10-29). It is no usable map: main menu, then a fresh quicktest.
    class Dead:
        def __init__(self, live, after, ok=True):
            self.live, self.after, self.ok, self.calls = live, after, ok, []
        def call(self, tool, p):
            self.calls.append(tool)
            if tool == "rimworld/get_ui_state":
                return {"programState": "Playing"}
            if tool == "jawa/list_pawns":
                return {"success": self.ok, "pawns": [{"isPlayer": True, "intelligence": "Humanlike", "dead": False}]
                        * self.live + [{"isPlayer": True, "intelligence": "Humanlike", "dead": True}]}
            return {"success": True}
    R.returncode = 0
    d = Dead(0, 3)
    def start():
        d.calls.append("starter"); d.live = d.after; return R()
    check("runner: a Playing map with no live colonist (only a corpse) goes to the menu and restarts a quicktest",
          runner.ensure_playing_map(_client=d, _starter=start, _gate=ok_gate) == "restarted"
          and d.calls.index("rimworld/go_to_main_menu") < d.calls.index("starter"), d.calls)
    d = Dead(2, 2)
    check("runner: a Playing map with live colonists is left alone",
          runner.ensure_playing_map(_client=d, _starter=lambda: (_ for _ in ()).throw(AssertionError("started")))
          == "playing" and "rimworld/go_to_main_menu" not in d.calls, d.calls)
    d = Dead(0, 0, ok=False)
    check("runner: an unreadable roster on a Playing map is never read as empty",
          runner.ensure_playing_map(_client=d, _starter=lambda: (_ for _ in ()).throw(AssertionError("started")))
          == "playing" and "rimworld/go_to_main_menu" not in d.calls, d.calls)
    d = Dead(0, 0)
    try:
        runner.ensure_playing_map(_client=d, _starter=lambda: R(), _gate=ok_gate)
        check("runner: a fresh quicktest that still has no colonist raises", False)
    except RuntimeError as e:
        check("runner: a fresh quicktest that still has no colonist raises", "no live colonist" in str(e), e)


def t_preflight_accepts_restarted_map():
    # RUNNER_COLONY_REVIVE_NOBODY_HOME: the testq preflight runs before the canary; if its map check refused
    # 'restarted', the very restart this item asks for would still pause the lane.
    lq = os.path.join(_HERE, "live_queue")
    if lq not in sys.path:
        sys.path.insert(0, lq)
    import preflight

    class J:
        dry_run = False
        def __init__(self): self.checks = []
        def check(self, name, ok, detail=""): self.checks.append((name, bool(ok))); return bool(ok)
        def note(self, k, v): pass

    class Stop(Exception):
        pass

    def tool_stop(s, t):
        raise Stop()

    real_epm, real_tp = runner.ensure_playing_map, preflight.tool_present
    try:
        preflight.tool_present = tool_stop      # stop right after the map check: nothing past it is under test
        verdicts = {}
        for state in ("restarted", "playing", "started", "colonists_zero"):
            runner.ensure_playing_map = lambda st=state: st
            j = J()
            try:
                preflight.body(None, j)
            except Stop:
                pass
            maps = [ok for name, ok in j.checks if name.startswith("a Playing map exists")]
            verdicts[state] = maps[0] if len(maps) == 1 else None
    finally:
        runner.ensure_playing_map, preflight.tool_present = real_epm, real_tp
    check("preflight: a map restarted for zero colonists passes the map check", verdicts["restarted"] is True)
    check("preflight: playing/started still pass", verdicts["playing"] is True and verdicts["started"] is True)
    check("preflight: an unknown map state fails the map check (the instrument can say no)",
          verdicts["colonists_zero"] is False)


def t_driver_that_kills_the_colony_is_named_and_the_map_restored():
    """STEVE_LANE_FIX_DEAD_COLONY_CANARY_RED: droid_dig_live left zero colonists, the canary after the drivers read red
    and voided the job (and the next jobs on the kept game). A driver that leaves none is named and a fresh map started;
    one whose fresh map still has none raises (the canary then reads red naming it); an unreadable roster is never 0."""
    import validity as _V
    class C:
        def __init__(self, live_before, live_after, ok=True, dead_before=1, dead_after=0, campaign_reads=0):
            self.live, self.after, self.ok, self.calls = live_before, live_after, ok, []
            self.dead, self.dead_after, self.campaign_reads = dead_before, dead_after, campaign_reads
        def call(self, tool, p):
            self.calls.append(tool)
            if tool == "rimworld/start_debug_game_ready":
                self.live, self.dead = self.after, self.dead_after
            if tool == "rimworld/get_ui_state":
                return {"programState": "Playing"}
            if tool == "rimworld/get_game_info":
                return {"mapCount": 1}
            if tool == "rimbridge/get_bridge_status":
                return {"state": {"automationReady": True, "longEventPending": False}}
            if tool == "jawa/companion_handshake":
                self.campaign_reads -= 1
                return {"effectiveProfile": "campaign" if self.campaign_reads >= 0 else "test"}
            if tool == "jawa/list_pawns":
                return {"success": self.ok, "pawns": [{"isPlayer": True, "intelligence": "Humanlike", "dead": False}] * self.live
                        + [{"isPlayer": True, "intelligence": "Humanlike", "dead": True}] * self.dead}
            return {"success": True}
    del _V.COLONY_BREAKERS[:]
    c = C(2, 2, dead_before=0)
    rec = {"driver": "lines_proof"}
    check("runner: a driver that leaves colonists and no colonist corpse is left alone",
          runner.ensure_live_colony(rec, _client=c) == "ok" and rec["colony"] == {"live": 2}
          and "rimworld/start_debug_game_ready" not in c.calls and not _V.COLONY_BREAKERS, (rec, c.calls))
    c = C(0, 3)
    rec = {"driver": "droid_dig_live"}
    check("runner: a driver that leaves no live colonist (only a corpse) is named and a fresh map started",
          runner.ensure_live_colony(rec, _client=c) == "restored" and rec["colony"].get("left_no_colonist")
          and rec["colony"].get("restored_live") == 3 and _V.COLONY_BREAKERS == ["droid_dig_live"]
          and "rimworld/start_debug_game_ready" in c.calls, (rec, c.calls))
    # HARNESS_REPAIR_CAUSE_4AFBF8A2_3 (testq J20261124T073045Z-a73766): suspension_bridge_proof --fresh-map left 24 live
    # colonists AND a colonist corpse; the first site hold read "dead colonists" and every chain of the job was UNMEASURED
    _breakers = list(_V.COLONY_BREAKERS)
    c = C(24, 3, dead_before=1)
    rec = {"driver": "suspension_bridge_proof"}
    check("runner: a driver that leaves a colonist corpse beside live colonists gets a fresh map before the first hold",
          runner.ensure_live_colony(rec, _client=c) == "restored" and rec["colony"].get("left_dead") == 1
          and rec["colony"].get("restored_live") == 3 and rec["colony"].get("restored_dead") == 0
          and "rimworld/start_debug_game_ready" in c.calls and _V.COLONY_BREAKERS == _breakers, (rec, c.calls))
    # J20261125T082455Z-f27001: the fresh map was started, and ensure_test_profile read 'campaign' at once ("the TPS
    # lifecycle has not entered this game (still loading ...)"): the restore waits for a ready map and a TEST profile
    c = C(24, 3, dead_before=1, campaign_reads=2)
    check("runner: a restored map is waited on until the companion reads the TEST profile",
          runner.ensure_live_colony({"driver": "suspension_bridge_proof"}, _client=c, _sleep=lambda s: None) == "restored"
          and c.calls.count("jawa/companion_handshake") == 3
          and c.calls.index("rimworld/start_debug_game_ready") < c.calls.index("rimworld/get_game_info"), c.calls)
    try:
        runner.ensure_live_colony({"driver": "w"}, _client=C(24, 3, campaign_reads=10 ** 6), _sleep=lambda s: None,
                                  _patience_s=0)
        check("runner: a restored map whose profile never reads TEST raises", False)
    except RuntimeError as e:
        check("runner: a restored map whose profile never reads TEST raises", "profile" in str(e), e)
    try:
        runner.ensure_live_colony({"driver": "z"}, _client=C(2, 2, dead_before=1, dead_after=1))
        check("runner: a fresh map that still holds a colonist corpse raises", False)
    except RuntimeError as e:
        check("runner: a fresh map that still holds a colonist corpse raises", "corpse" in str(e), e)
    try:
        runner.ensure_live_colony({"driver": "x"}, _client=C(0, 0))
        check("runner: a fresh map that still has no colonist raises", False)
    except RuntimeError as e:
        check("runner: a fresh map that still has no colonist raises", "no live colonist" in str(e), e)
    rec = {"driver": "y"}
    check("runner: an unreadable roster is recorded, not read as 0",
          runner.ensure_live_colony(rec, _client=C(0, 0, ok=False)) == "unread" and rec["colony"]["live"] is None, rec)

    class S:
        def call(self, tool, **kw):
            if tool == "rimworld/get_ui_state":
                return {"programState": "Playing"}
            if tool == "jawa/list_pawns":
                return {"success": True, "pawns": []}
            return {"success": True}
    real = _V._program_state
    _V._program_state = lambda s: "Playing"
    try:
        res = _V.canary(S(), (10, 10))
    finally:
        _V._program_state = real
    check("validity: the red canary names the driver that killed the colony",
          any("no live colonist" in p and "droid_dig_live" in p for p in res["problems"]), res["problems"])
    del _V.COLONY_BREAKERS[:]


def t_ensure_test_profile():
    """Night 2026-10-16: a companion in the CAMPAIGN profile made every safe_advance a 'surprise'; the run must stop.
    An old expiresUtc in the grant file does not stop it: the companion ignores expiry since f3c90ff50c."""
    import json
    class C:
        def __init__(self, r): self.r = r
        def call(self, tool, p): return self.r
    pf = os.path.join(tempfile.mkdtemp(), "companion_profile.json")
    with open(pf, "w", encoding="utf-8") as fh:
        json.dump({"profile": "test", "expiresUtc": "2020-01-01T00:00:00Z"}, fh)
    check("runner: live test profile passes, an old expiresUtc included", runner.ensure_test_profile(
        _client=C({"effectiveProfile": "test", "profileFile": pf})) == "test")
    try:
        runner.ensure_test_profile(_client=C({"effectiveProfile": "campaign", "profileWhy": "canonical save loaded",
                                              "profileFile": pf}))
        check("runner: campaign profile refuses the run", False)
    except RuntimeError as e:
        check("runner: campaign profile refuses the run", "profile" in str(e) and pf in str(e), str(e))


# --------------------------------------------------------- deploy skip rule

def t_deploy_tool_already_skips_python_files():
    """Spec §1: 'validation.py ... Never deployed -- deploy_custom_mods.py
    must skip it by name.' Found, not built: `.py` is already in that
    tool's wholesale EXCLUDE_EXTS -- this locks the finding in as a
    regression guard rather than adding redundant logic."""
    sys.path.insert(0, _UTILS)
    import deploy_custom_mods
    check("deploy_custom_mods.py already excludes .py wholesale "
         "(validation.py needs no special-case rule)",
         ".py" in deploy_custom_mods.EXCLUDE_EXTS)


def t_compose_test_list_appends_once_and_reads_back():
    """`compose_test_list` appends each mod under test to <activeMods>
    exactly once (an id already live is left alone), writes atomically,
    and FAILS LOUDLY if the read-back is missing an id -- it edits the
    owner's live ModsConfig, so it earns its own test against a temp file."""
    import tempfile
    import zoom_guard   # compose_test_list adds a zoom mod to a list with none: the fixture holds one already
    xml = ("<ModsConfigData><activeMods>\n"
           "    <li>ludeon.rimworld</li>\n"
           "    <li>%s</li>\n"
           "    <li>mandrake.rm.pits</li>\n"
           "  </activeMods></ModsConfigData>" % zoom_guard.ZOOM)
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False,
                                     encoding="utf-8") as f:
        f.write(xml)
        path = f.name
    try:
        added = runner.compose_test_list(
            ["mandrake.rm.pits", "mandrake.rut.antiquities"], config_path=path)
        check("compose: only the missing id is appended",
             added == ["mandrake.rut.antiquities"], added)
        with open(path, encoding="utf-8") as f:
            out = f.read()
        check("compose: no duplicate for an already-live id",
             out.count("mandrake.rm.pits") == 1, out)
        check("compose: appended id sits inside activeMods",
             out.index("mandrake.rut.antiquities") < out.index("</activeMods>"))
    finally:
        os.unlink(path)


def t_dependency_closure_and_composed_folders():
    """`mod_dependency_ids` returns the hard deps (not Ludeon.*, not the mod itself, lowercased, once each);
    `composed_into` maps a folded dev folder to its composed mod's id and leaves an ordinary mod alone."""
    d = tempfile.mkdtemp()
    try:
        os.makedirs(os.path.join(d, "About"))
        with open(os.path.join(d, "About", "About.xml"), "w", encoding="utf-8") as f:
            f.write("<ModMetaData><packageId>Mandrake.Test.Mod</packageId><modDependencies>"
                    "<li><packageId>Ludeon.RimWorld.Biotech</packageId></li>"
                    "<li><packageId>Some.DonorMod</packageId></li>"
                    "<li><packageId>some.donormod</packageId></li>"
                    "<li><packageId>mandrake.test.mod</packageId></li>"
                    "</modDependencies><loadAfter><li>not.a.dependency</li></loadAfter></ModMetaData>")
        check("deps: donor kept, DLC/self/duplicate/loadAfter dropped",
             runner.mod_dependency_ids(d) == ["some.donormod"], runner.mod_dependency_ids(d))
        with open(os.path.join(d, "About", "About.xml"), "w", encoding="utf-8") as f:
            f.write("<ModMetaData><packageId>a.b</packageId></ModMetaData>")
        check("deps: no <modDependencies> block -> empty", runner.mod_dependency_ids(d) == [])
    finally:
        shutil.rmtree(d)
    c = runner.composed_into("Pyrelands")
    check("composed: Pyrelands ships inside mandrake.rm.biomes",
         c == ("biomes", "mandrake.rm.biomes"), c)
    check("composed: an ordinary mod is not folded", runner.composed_into("Droidworks") is None)
    t = runner.tier_package_ids("Pyrelands")
    check("composed: Pyrelands tier closure names biomes, patches and bestiary",
         all(x in t for x in ("mandrake.rm.biomes", "mandrake.rut.patches", "mandrake.rsw.swbestiary")), t)
    check("composed: a mod with no tier has no closure", runner.tier_package_ids("NoSuchTierMod") == [])
    # GIZKA_STOWAWAY_UNMEASURED_ROWS_1: an ordinary mod's tier is composed only when it opts in
    g = runner.closure_ids("GizkaStowaway", None)
    check("closure: GizkaStowaway's opted-in tier brings SWBestiary", "mandrake.rsw.swbestiary" in g, g)
    # RIMMANDRAKE_COMPOSE_UNFINISHEDLINE_WITH_UTINNI_PATCHES_FACTIONS: its Enclave and Hive FactionDefs live in
    # mandrake.rut.patches, a loadAfter only, so J20261122T020721Z-3f70a7 read defs/all_defs_resolve FAIL
    u = runner.composed_ids("UnfinishedLine")
    check("closure: UnfinishedLine composes mandrake.rut.patches (its Enclave and Hive factions)",
          "mandrake.rut.patches" in u and "mandrake.rut.unfinishedline" in u, u)
    check("closure: an ordinary mod whose tier does not opt in composes nothing extra",
          runner.closure_ids("Bacta", None) == [] and runner.tier_package_ids("Bacta") != [], runner.closure_ids("Bacta", None))
    check("closure: a folded mod still gets its tier", runner.closure_ids("Pyrelands", ("biomes", "x")) == t)


def t_fixture_declared_without_watch():
    """MODCHECK_SITE_FIX_RAIDS_KILL_THE_RUN: both live FlowWorks runs of 2026-10-24 ran with no --situational, so no
    Watch existed and c59c4ed212 (declare via Watch.expect_fixture only) never fired: every own-Pirate arrival stopped
    safe_advance (run4: declared=False). A pawn the test spawns must be declared to clockgate WITHOUT a watch too, and
    withdrawn when the suite ends."""
    import clockgate as cg
    suite = Suite("t_mod")
    seen = {}

    @suite.chain("c1")
    def c1(t):
        with t.component("spawns_its_own_pirate", beyond_toggle=True):
            t.bridge_call("jawa/spawn_pawn", kind="Pirate", x=10, z=10, faction="Pirate")
            seen["ids"] = set(cg.FIXTURE_IDS)

    session = _fake_session()
    session.call = lambda tool, **p: ({"success": True, "pawns": [{"id": "Human4263", "name": "Worm"}]}
                                      if tool == "jawa/spawn_pawn" else {"success": True})
    runner.run_suite(suite, session)
    check("fixture: a pawn spawned with no watch is declared to the safe_advance stop rule",
          4263 in seen.get("ids", ()), seen)
    check("fixture: the suite withdraws its no-watch declarations at its end", 4263 not in cg.FIXTURE_IDS,
          sorted(cg.FIXTURE_IDS))


def t_site_held_between_chains_without_watch():
    """MODCHECK_SITE_FIX_MECHS_WAKE_MID_RUN: without --situational nothing held the site quiet (storyteller on, no
    hostile/mech/wildlife/threat-structure sweep), and a Pikeman+Scyther at tick 4801 voided 21 rows. With hold_site
    (what run() passes) every chain starts from prepare_bland_map under one suite-wide settings transaction; a hold
    that reports problems makes the chain UNMEASURED, never a mod verdict; hold_site off keeps the old behaviour."""
    import inspect
    import helpers as H
    calls = []

    class Tx(object):
        def __init__(self, session):
            calls.append("tx_init")

        def __enter__(self):
            calls.append("tx_enter")
            return self

        def __exit__(self, *a):
            calls.append("tx_exit")

    class Rep(object):
        def __init__(self, problems):
            self.problems = problems

        def as_dict(self):
            return {"bland": not self.problems, "problems": self.problems, "notes": [], "steps": []}

    problems = []

    def fake_prepare(session, tx, expected_ids=(), kill=True, resurrect=False):
        calls.append(("hold", kill, resurrect))
        return Rep(list(problems))

    def make_suite():
        suite = Suite("t_mod")
        for n in ("c1", "c2"):
            def body(t, n=n):
                calls.append("chain_" + n)
                with t.component("comp_" + n, beyond_toggle=True):
                    pass
            suite.chains.append((n, body))
        return suite

    class Res(object):
        def as_dict(self):
            return {"name": "kill_hostiles"}

    def fake_kill(session, expected_ids=()):
        calls.append(("kill_all_hostiles", tuple(expected_ids)))
        return Res()

    import testenv_guards as TG
    real_fog = TG.clear_map_fog     # the hold's unfog (HARNESS_REPAIR_CAUSE_3EA971C0): stubbed like every other hold helper
    TG.clear_map_fog = lambda s, sweep=None: {"verified": True, "releasedByUnfog": [], "hostilesAfter": [], "error": None}
    real = (H.prepare_bland_map, H.SettingsTransaction, H.kill_hostiles, runner.load_fixtures, runner.save_fixtures)
    H.prepare_bland_map, H.SettingsTransaction, H.kill_hostiles = fake_prepare, Tx, fake_kill
    runner.load_fixtures = lambda *a, **k: set()           # never read or overwrite the live fixture ledger
    runner.save_fixtures = lambda *a, **k: calls.append("save_fixtures")
    try:
        r = runner.run_suite(make_suite(), _fake_session(), hold_site=True)
        check("hold: one transaction around the suite, a bland-map hold before every chain",
              calls == ["tx_init", "tx_enter", ("kill_all_hostiles", ()), ("hold", True, False), "chain_c1",
                        ("kill_all_hostiles", ()), ("hold", True, False), "chain_c2", "tx_exit"]
              + (["save_fixtures"] if "save_fixtures" in calls else []), calls)
        check("hold: every chain carries its hold receipt",
              all((ch.get("site_hold") or {}).get("bland") is True for ch in r["chains"]), r["chains"])
        del calls[:]
        problems.append("1 hostile pawn(s) present: Mech_Pikeman")
        r = runner.run_suite(make_suite(), _fake_session(), hold_site=True)
        verdicts = [c["verdict"] for ch in r["chains"] for c in ch["components"]]
        check("hold: a site that could not be held quiet makes the chain UNMEASURED, not PASS/FAIL",
              verdicts and all(v == UNMEASURED for v in verdicts) and not r["findings"], verdicts)
        check("hold: a chain whose site was not held is not run at all", "chain_c1" not in calls, calls)
        del calls[:]
        runner.run_suite(make_suite(), _fake_session())
        check("hold: off by default (offline/fake runs unchanged)", calls == ["chain_c1", "chain_c2"], calls)

        def bad_enter(self):
            raise RuntimeError("storyteller read refused")
        Tx.__enter__ = bad_enter
        r = runner.run_suite(make_suite(), _fake_session(), hold_site=True)
        verdicts = [c["verdict"] for ch in r["chains"] for c in ch["components"]]
        check("hold: settings that cannot be opened make every chain UNMEASURED, never a crash",
              verdicts and all(v == UNMEASURED for v in verdicts), verdicts)
        # testq J20261026T152116Z-162d96: the restore raised (bridge IndeterminateError) and the whole sheet was lost.
        # Can-fail: before the fix this run_suite raised; now the measured rows stand and the sheet names the restore.
        del problems[:]

        def ok_enter(self):
            calls.append("tx_enter")
            return self

        def bad_exit(self, *a):
            raise RuntimeError("IndeterminateError: a mutating call's outcome is unknown")
        Tx.__enter__, Tx.__exit__ = ok_enter, bad_exit
        try:
            r = runner.run_suite(make_suite(), _fake_session(), hold_site=True)
        except Exception as e:     # noqa: BLE001
            r = {"raised": repr(e)}
        verdicts = [c["verdict"] for ch in r.get("chains", ()) for c in ch["components"]]
        check("hold: a settings restore that raises keeps the sheet (rows stand, hold_restore_error names it)",
              "raised" not in r and verdicts and all(v == PASS for v in verdicts)
              and "IndeterminateError" in (r.get("hold_restore_error") or ""), r)
    finally:
        (H.prepare_bland_map, H.SettingsTransaction, H.kill_hostiles, runner.load_fixtures,
         runner.save_fixtures) = real
        TG.clear_map_fog = real_fog
    check("hold: the live entry point run() turns the hold on",
          "hold_site=True" in inspect.getsource(runner.run))
    check("a profile check that fails after the drivers writes a refused sheet carrying their receipts, never a crash",
          '"refused": why,' in inspect.getsource(runner.run) and '"drivers": drv}' in inspect.getsource(runner.run))


def t_hold_bridge_timeout_reprobes_the_game():
    """HARNESS_REPAIR_CAUSE_0CA2BE29 (testq J20261031T195557Z-deb97a.a1): canary GREEN, then every chain's site hold
    raised 'timed out after 30.0s waiting for the bridge' and each filed a site_hold fault. A hold that times out on the
    bridge re-asks the canary; a dead game turns this chain and every later live chain into one canary-red row."""
    import helpers as H
    import validity as V
    from suite import UNMEASURED
    calls = []
    timeout = RuntimeError("RimBridgeError: timed out after 30.0s waiting for the bridge; RimWorld may be in a long "
                           "event or the call may be frame-bound")

    class Tx(object):
        def __init__(self, session):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    def raising_kill(session, expected_ids=()):
        calls.append("hold")
        raise timeout

    def make_suite():
        suite = Suite("t_mod")
        for n in ("c1", "c2", "c3"):
            def body(t, n=n):
                calls.append("chain_" + n)
                with t.component("comp_" + n, beyond_toggle=True):
                    pass
            suite.chains.append((n, body))
        return suite

    probe = {"ok": False}

    def fake_canary(session, anchor):
        calls.append("canary")
        return ({"ok": True, "problems": [], "steps": ["programState Playing"]} if probe["ok"] else
                {"ok": False, "problems": ["RimBridgeError: timed out after 30.0s waiting for the bridge"], "steps": []})

    real = (H.SettingsTransaction, H.kill_hostiles, V.canary, runner.load_fixtures, runner.save_fixtures)
    H.SettingsTransaction, H.kill_hostiles, V.canary = Tx, raising_kill, fake_canary
    runner.load_fixtures = lambda *a, **k: set()
    runner.save_fixtures = lambda *a, **k: None
    try:
        r = runner.run_suite(make_suite(), _fake_session(), hold_site=True, anchor=(10, 10))
        rows = [(ch["name"], c["name"], c["verdict"], c.get("detail") or "") for ch in r["chains"] for c in ch["components"]]
        check("hold: a bridge timeout re-probes the game; a dead game spends ONE hold and ONE probe, no body runs",
              calls == ["hold", "canary"], calls)
        check("hold: a bridge timeout on a dead game makes every chain one canary-red HARNESS row naming the stop",
              len(rows) == 3 and all(n == V.CANARY_ROW and v == UNMEASURED and "canary red" in d
                                     and "stopped answering the bridge" in d for _, n, v, d in rows), rows)
        del calls[:]
        probe["ok"] = True
        r = runner.run_suite(make_suite(), _fake_session(), hold_site=True, anchor=(10, 10))
        rows = [(c["verdict"], c.get("detail") or "") for ch in r["chains"] for c in ch["components"]]
        check("hold: a bridge timeout on a live game keeps the site_hold row per chain and goes on",
              calls == ["hold", "canary"] * 3 and len(rows) == 3
              and all(v == UNMEASURED and "could not hold the site quiet" in d for v, d in rows), (calls, rows))
        check("hold: only a bridge timeout re-probes (the regex)",
              runner.BRIDGE_TIMEOUT.search(str(timeout)) and runner.BRIDGE_TIMEOUT.search("DeadlineError: x")
              and not runner.BRIDGE_TIMEOUT.search("PauseUnverified: could not verify the game is paused"))
        # HARNESS_REPAIR_CAUSE_E0B6DA41 (testq J20261104T053450Z-f699f6.a1): the hold raised PauseUnverified, not the
        # timeout itself; the REAL ensure_paused against a game that stopped answering must still re-probe the canary.
        import clockgate as CG

        def pausing_kill(session, expected_ids=()):
            calls.append("hold")
            CG.ensure_paused(_Dead(), tries=1, sleep=lambda s: None)

        class _Dead(object):
            def call(self, tool, **p):
                raise timeout
        H.kill_hostiles = pausing_kill
        del calls[:]
        probe["ok"] = False
        r = runner.run_suite(make_suite(), _fake_session(), hold_site=True, anchor=(10, 10))
        rows = [(c["name"], c["verdict"], c.get("detail") or "") for ch in r["chains"] for c in ch["components"]]
        check("hold: a PauseUnverified hiding a bridge timeout re-probes the game; a dead game is canary-red rows",
              calls == ["hold", "canary"] and len(rows) == 3
              and all(n == V.CANARY_ROW and v == UNMEASURED and "stopped answering the bridge" in d
                      for n, v, d in rows), (calls, rows))
    finally:
        (H.SettingsTransaction, H.kill_hostiles, V.canary, runner.load_fixtures, runner.save_fixtures) = real


def t_site_reloaded_after_a_chain_kills_its_colonist():
    """RIMMANDRAKE_RELOAD_SITE_AFTER_A_CHAIN_KILLS_ITS_COLONIST: run_suite's use of reload_spoiled_site, and what
    _load_site_again loads. The site is fake: `site` holds the ids dead on it, and a load puts `loads_with` back."""
    import helpers as H
    import test_site_saves as T
    calls, site, state = [], {"dead": []}, {"loads_with": []}

    class Tx(object):
        def __init__(self, session):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    class Rep(object):
        def as_dict(self):
            dead = list(site["dead"])
            p = ["dead colonists: %s" % dead] if dead else []
            return {"bland": not p, "problems": p, "dead": dead, "notes": [], "steps": []}

    class Res(object):
        def as_dict(self):
            return {}

    def prepare(session, tx, expected_ids=(), kill=True, resurrect=False):
        calls.append(("hold", tuple(sorted(expected_ids))))
        return Rep()

    def load(session):
        calls.append("load")
        if isinstance(state["loads_with"], Exception):
            raise state["loads_with"]
        site["dead"] = list(state["loads_with"])
        return "save S"

    def make_suite(killers):
        suite = Suite("t_mod")
        for n in ("c1", "c2", "c3"):
            def body(t, n=n):
                calls.append(n)
                with t.component("comp_" + n, beyond_toggle=True):
                    if n == "c1":
                        t.fixture_ids.add("Human9")
                if n in killers:
                    site["dead"] = ["H1"]
            suite.chains.append((n, body))
        return suite

    def go(killers, start=(), loads_with=()):
        del calls[:]
        site["dead"], state["loads_with"] = list(start), loads_with
        r = runner.run_suite(make_suite(killers), _fake_session(), hold_site=True, anchor=(10, 10))
        return r, [c for c in calls if not isinstance(c, tuple)]

    import testenv_guards as TG
    real_fog = TG.clear_map_fog     # the hold's unfog (HARNESS_REPAIR_CAUSE_3EA971C0): stubbed like every other hold helper
    TG.clear_map_fog = lambda s, sweep=None: {"verified": True, "releasedByUnfog": [], "hostilesAfter": [], "error": None}
    real = (H.prepare_bland_map, H.SettingsTransaction, H.kill_hostiles, runner.load_fixtures, runner.save_fixtures,
            runner._load_site_again)
    H.prepare_bland_map, H.SettingsTransaction, H.kill_hostiles = prepare, Tx, (lambda s, e=(): Res())
    runner.load_fixtures, runner.save_fixtures = (lambda *a, **k: set()), (lambda *a, **k: None)
    runner._load_site_again = load
    try:
        r, c = go({"c1"})
        notes = [(ch.get("site_reload") or {}) for ch in r["chains"]]
        check("reload: the chain after the killer loads the site once and every later chain runs",
              c == ["c1", "load", "c2", "c3"] and not notes[0] and notes[1].get("loaded") == "save S"
              and "H1" in notes[1].get("note", "") and not notes[2], (c, notes))
        check("reload: the record keeps the fresh hold, and the verdicts stand",
              all((ch["site_hold"] or {}).get("bland") for ch in r["chains"]), [ch["site_hold"] for ch in r["chains"]])
        holds = [x for x in calls if isinstance(x, tuple)]
        check("reload: the old game's fixture ids exempt nobody in the loaded one",
              len(holds) == 4 and holds[2] == ("hold", ()), holds)
        r, c = go({"c1", "c2"})
        check("reload: a second chain that kills spoils the site again, and it is loaded again",
              c == ["c1", "load", "c2", "load", "c3"], c)
        r, c = go(set(), start=["H1"])
        check("reload: a colonist dead at the run's first hold is never a reload", c == [], c)
        r, c = go({"c1"}, loads_with=["H1"])
        check("reload: a site that loads with its colonist dead is loaded once, not before every chain",
              c == ["c1", "load"] and [x["verdict"] for ch in r["chains"][1:] for x in ch["components"]]
              == [UNMEASURED] * 2, c)
        r, c = go({"c1"}, loads_with=RuntimeError("boom"))
        d = [x.get("detail") or "" for ch in r["chains"][1:] for x in ch["components"]]
        check("reload: a load that raises is named on the chain, never clean, and is not tried again",
              c == ["c1", "load"] and "boom" in d[0] and len(d) == 2 and "dead colonists" in d[1], (c, d))
        runner._load_site_again = real[5]
        reg = T.read_registry()["pyrelands"]
        here = {"success": True, "tile": reg["tile"], "mapId": reg["mapId"], "mapBiome": reg["biome"]}
        check("reload: the current map names its registered site; another map on that tile does not",
              T.registered_site(here) == "pyrelands" and T.registered_site(dict(here, mapId=0)) is None
              and T.registered_site({}) is None and T.registered_site({"tile": None}) is None)
        seen = []
        real_rr, real_menu = T.reload_registered, T._to_main_menu
        T.reload_registered = lambda s, name: seen.append(name) or "SAVE"
        T._to_main_menu = lambda *a, **k: seen.append("menu")
        try:
            s = _fake_session()
            s.call = lambda tool, **p: here if tool == "jawa/map_info" else {"success": True}
            check("reload: a registered site goes through its own loader",
                  runner._load_site_again(s) == "save SAVE" and seen == ["pyrelands"], seen)
            del seen[:]
            # the map is not ready when the start answers (live J20261124T203948Z-2d68ea): three reads say so first
            late = {"n": 3}

            def slow(tool, **p):
                if tool == "rimworld/get_ui_state":
                    late["n"] -= 1
                    return {"programState": "Playing" if late["n"] < 0 else "MapInitializing"}
                seen.append(tool)
                started = tool == "jawa/map_info" and "rimworld/start_debug_game_ready" in seen
                return ({"success": False, "message": "No current map"} if started and late["n"] >= 0
                        else {"success": True, "tile": 7, "mapId": 0, "mapBiome": "Tundra"})
            s.call = slow
            real_poll, T.POLL_S = T.POLL_S, 0.0
            try:
                got = runner._load_site_again(s)
            except RuntimeError as e:
                got = str(e)
            finally:
                T.POLL_S = real_poll
            check("reload: a map that no save made goes to the menu and a fresh debug map, waited for until it answers",
                  "fresh debug map" in got and late["n"] < 0
                  and seen[:3] == ["jawa/map_info", "menu", "rimworld/start_debug_game_ready"], (got, seen))
            s.call = lambda tool, **p: {"success": False, "message": "No current map"}
            try:
                raised = runner._load_site_again(s)
            except RuntimeError as e:
                raised = e
            check("reload: an unreadable map raises, it never guesses a site", isinstance(raised, RuntimeError), raised)
        finally:
            T.reload_registered, T._to_main_menu = real_rr, real_menu
    finally:
        (H.prepare_bland_map, H.SettingsTransaction, H.kill_hostiles, runner.load_fixtures, runner.save_fixtures,
         runner._load_site_again) = real
        TG.clear_map_fog = real_fog


TESTS = [
    t_fixture_declared_without_watch,
    t_site_held_between_chains_without_watch,
    t_hold_bridge_timeout_reprobes_the_game,
    t_site_reloaded_after_a_chain_kills_its_colonist,
    t_dependency_closure_and_composed_folders,
    t_floor_uncovered,
    t_compose_test_list_appends_once_and_reads_back,
    t_floor_met_when_every_toggle_has_a_component,
    t_chain_happy_path_is_pass,
    t_empty_suite_is_not_green,
    t_chain_failure_marks_downstream_unmeasured_and_continues,
    t_script_declared_unmeasured_is_not_a_fail,
    t_unverified_write_taints_pass_but_is_not_a_failure,
    t_expect_pawn_despawned,
    t_expect_log_contains,
    t_set_setting,
    t_precondition_from_outside_the_script_is_refused,
    t_mod_hash_changes_with_content,
    t_mod_hash_ignores_validation_py,
    t_status_registry_roundtrip_and_staleness,
    t_status_rename_key_moves_entry_and_refuses_collision,
    t_report_renders_verdict_and_mod_name,
    t_run_dry_run_never_calls_subprocess,
    t_windows_python_shells_posix_scripts_through_wsl,
    t_ensure_playing_map,
    t_preflight_accepts_restarted_map,
    t_driver_that_kills_the_colony_is_named_and_the_map_restored,
    t_ensure_test_profile,
    t_restore_full_runs_even_when_a_mod_load_fails,
    t_a_caller_that_owns_its_game_is_left_on_the_composed_list,
    t_deploy_tool_already_skips_python_files,
]


def main():
    failed_tests = 0
    for t in TESTS:
        before = len(FAILURES)
        t()
        failed_tests += len(FAILURES) > before
    passed = len(TESTS) - failed_tests
    print("\nSELFTEST %s -- %d/%d passed"
         % ("FAILED" if FAILURES else "OK", passed, len(TESTS)))
    if FAILURES:
        print("  failed: %s" % ", ".join(FAILURES))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
