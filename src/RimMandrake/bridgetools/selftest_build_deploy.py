#!/usr/bin/env python3
"""build.py's deploy step is atomic, held and read back (RIMMANDRAKE_MAKE_COMPANION_DEPLOY_ATOMIC_HELD).

Offline: a temp GAME_ROOT/DEPLOY_DIR, the game-process and bridge-hold probes stubbed. Checks:
  identical bytes copy nothing; a failed replace leaves the old DLL byte-identical and no temp file behind;
  a readback mismatch exits non-zero and never says "deployed"; a running game or a foreign bridge hold refuses
  before any byte is written, and --ignore-bridge-hold passes the hold; the bytes written are the verified bytes;
  --clean waits for the stage lock a peer build holds (x.B4); a tree inside a foreign checkout that TRACKS the
  companion sources reads that checkout's status, and one that tracks none is an export (x.B6).
BUILD_PY=<path> runs it against another copy of build.py placed in THIS directory (build.py finds the repo from
its own path); that is how it was watched failing on the base: 6 of 8 checks FAIL there (2026-11-15), and the
four x.B4/x.B6 checks added 2026-11-19: 3 FAIL on the base build.py (the untracked-export case already passed).
"""
import argparse
import contextlib
import importlib.util
import io
import os
import shutil
import sys
from unittest.mock import patch
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
fails = []


def check(ok, name, why=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(why)))
    if not ok:
        fails.append(name)


def load():
    path = os.environ.get("BUILD_PY") or os.path.join(HERE, "build.py")
    sys.path.insert(0, HERE)
    spec = importlib.util.spec_from_file_location("build_under_test", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run(B, dll, apply_it=True, **kw):
    """-> (exit code or None, stdout)."""
    out = io.StringIO()
    code = None
    with contextlib.redirect_stdout(out):
        try:
            B.plan_deploy(dll, apply_it, **kw)
        except SystemExit as e:
            code = e.code if e.code is not None else 0
            out.write("\nEXIT %s" % e.code)
    return code, out.getvalue()


def clean_waits_for_stage_lock(B, tmp):
    """x.B4: --clean must not wipe the shared stage while a peer build holds its stage lock."""
    import threading
    import time
    W = getattr(B, "winbuild", None)
    if W is None or not B.STAGED:
        check(False, "clean_waits_for_stage_lock", "build.py is not on the staged route here (needs WSL)")
        return
    saved = (W.BUILD_ROOT, W.LOCK_DIR, W.stage_build, B.ARTIFACT_DIR, B.src_hash_prop, B.REPO_ROOT, B.TARGET)
    try:
        W.BUILD_ROOT, W.LOCK_DIR = os.path.join(tmp, "stage_root"), os.path.join(tmp, "locks")
        B.REPO_ROOT = tmp
        B.ARTIFACT_DIR = os.path.join(tmp, "clone_art")          # never the clone's real artifacts
        B.src_hash_prop = lambda: "-p:JawaSrcHash=selftest"
        B.TARGET = "1.7"
        calls = []
        W.stage_build = lambda *a, **k: (calls.append(k.get("dry_run")), (0, {}))[1]
        rel_art = os.path.relpath(B.ARTIFACT_DIR, B.REPO_ROOT)
        stage_art = os.path.join(W.BUILD_ROOT, "JawaBench", rel_art)
        os.makedirs(stage_art)
        os.makedirs(B.ARTIFACT_DIR)
        if not hasattr(W, "stage_lock"):
            check(False, "clean_waits_for_stage_lock", "winbuild has no stage_lock")
            return
        with patch.dict(os.environ, {"RM_DOTNET10": sys.executable}):
            with W.stage_lock("JawaBench"):                       # a peer build mid-compile
                t = threading.Thread(target=lambda: B.build_staged(True, False), daemon=True)
                t.start()
                time.sleep(0.5)
                survived = os.path.isdir(stage_art)
            t.join(10)
        check(survived and not os.path.isdir(stage_art) and not os.path.isdir(B.ARTIFACT_DIR) and calls,
              "clean_waits_for_stage_lock", (survived, os.path.isdir(stage_art), calls))
    finally:
        W.BUILD_ROOT, W.LOCK_DIR, W.stage_build, B.ARTIFACT_DIR, B.src_hash_prop, B.REPO_ROOT, B.TARGET = saved


def foreign_checkout_status(B, tmp):
    """x.B6: REPO_ROOT inside a foreign git checkout."""
    import subprocess
    saved = (B.REPO_ROOT, B.PROJECT)
    top = os.path.join(tmp, "foreign")
    root = os.path.join(top, "sub")
    proj_dir = os.path.join(root, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools")
    os.makedirs(proj_dir)
    open(os.path.join(top, "README"), "w").write("x")
    cs = os.path.join(proj_dir, "A.cs")
    open(cs, "w").write("class A {}")
    g = lambda *a: subprocess.run(["git", "-C", top] + list(a), capture_output=True, text=True)
    g("init", "-q")
    g("-c", "user.name=t", "-c", "user.email=t@t", "add", "README")
    g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x")
    try:
        B.REPO_ROOT, B.PROJECT = root, os.path.join(proj_dir, "JawaBench.BridgeTools.csproj")
        got = B.source_dirty()
        check(got is None, "foreign_checkout_untracked_is_export", got)
        g("-c", "user.name=t", "-c", "user.email=t@t", "add", "sub")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "y")
        got = B.source_dirty()
        check(got == [], "foreign_checkout_tracked_clean_reads_clean", got)
        open(cs, "a").write("// a peer's edit")
        got = B.source_dirty()
        check(bool(got) and any("A.cs" in ln for ln in got), "foreign_checkout_tracked_dirty_reads_dirty", got)
    finally:
        B.REPO_ROOT, B.PROJECT = saved


def build_compiles_against_the_game_it_deploys_to(B, tmp):
    """A build for a named game compiles against that game's own install (its Assembly-CSharp), never Steam's: on
    2026-12-03 Steam replaced ArchBig's install with 1.7 and `build.py --apply --instance ArchSmall` failed with
    "Assembly-CSharp.dll not found" in Steam's folder (RIMMANDRAKE_CLASSIFY_FLIGHT_FRAME_GAPS_OFF_CAMERA). Game a too
    names its own install (Steam's, RM_STEAMAPPS's when set), never the csproj's default: the test lane's game a build
    failed on it the same way (RIMMANDRAKE_FIX_COMPANION_BUILD_FAILS_ON_ARCHBIG_ONE_SEVEN)."""
    W = getattr(B, "winbuild", None)
    if W is None or not B.STAGED:
        check(False, "build_compiles_against_the_game_it_deploys_to", "build.py is not on the staged route here (needs WSL)")
        return
    root_b = os.path.join(tmp, "game_b")
    steamapps = os.path.join(tmp, "steamapps")
    root_a = os.path.join(steamapps, "common", "RimWorld")
    for root in (root_a, root_b):
        os.makedirs(root)
        with open(os.path.join(root, "Assembly-CSharp.dll"), "wb") as f:
            f.write(b"MZ")

    check(B.TARGETS == ("1.7",), "companion_targets_one_seven_only", B.TARGETS)
    refused_16 = False
    try:
        B.dotnet_for("1.6")
    except SystemExit:
        refused_16 = True
    check(refused_16, "dotnet_for_refuses_one_six", "dotnet_for('1.6') returned instead of refusing")

    for configured in (False, True):
        with patch.dict(os.environ):
            for env, _, _, _ in B._REFERENCE_DIRS:
                os.environ.pop(env, None)
            os.environ["RM_DOTNET10"] = sys.executable
            if configured:
                os.environ["RM_STEAMAPPS"] = steamapps
            else:
                os.environ.pop("RM_STEAMAPPS", None)
            for game, root in (("b", root_b), ("a", root_a)):
                # TARGET: what version_refusal sets before a build; these fake installs are 1.7's layout
                with patch.multiple(B, GAME=game, GAME_ROOT=root, TARGET="1.7",
                                    src_hash_prop=lambda: "-p:JawaSrcHash=selftest"):
                    with patch.object(W, "stage_build", return_value=(0, {"stage": tmp})) as stage:
                        B.build_staged(False, False)
                    staged_args = stage.call_args.args[2]

                    with patch.multiple(B, STAGED=False, WSL=False), \
                         patch.object(B, "sh", return_value=B.subprocess.CompletedProcess([], 0, "", "")) as dotnet:
                        B.build(False, False)
                    windows_args = dotnet.call_args.args[0]

                for route, args, expected_root in (("staged", staged_args, W.win(root)),
                                                    ("Windows", windows_args, root)):
                    want = ["-p:RimWorldDir=%s" % expected_root]
                    got = [arg for arg in args if arg.startswith("-p:RimWorldDir=")]
                    check(got == want, "compile target: %s, %s, RM_STEAMAPPS %s"
                          % (route, "ArchSmall" if game == "b" else "ArchBig", "set" if configured else "unset"),
                          (got, want))


def game_a_deploy_ignores_game_b(B):
    """A game-b process never maps game a's companion (each game has its own install and BridgeTools), so with game b up
    and game a down, game a's deploy is not refused (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_FOUR: the
    in-game launch's companion repair stops game a only). A game a row, or a row nobody can attribute, still counts."""
    real = load()

    class GI:
        rows = []

        def games(self):
            return self.rows

        def running(self, name=None):
            return any(g["instance"] in (name, None) for g in self.rows)
    gi = GI()
    real._gi, real.GAME = (lambda: gi), "a"
    got = []
    for rows in ([{"instance": "b"}], [{"instance": "a"}, {"instance": "b"}], [{"instance": None}], []):
        gi.rows = rows
        got.append(real.game_running())
    check(got == [False, True, True, False], "game_a_deploy_ignores_game_b",
          "b only / a+b / unattributed / none read %s, want [False, True, True, False]" % got)


def own_take_is_no_hold(B):
    """RIMMANDRAKE_REPAIR_PYRELANDS_FORM_REFUSAL_AT_THE_RUN_EIGHT: the in-game visit's repair holds game a's lock and
    runs this build as its child, under the take it exported (RM_HOST_GUARD_GEN). Its own take is no hold; another live
    process's BENCH hold still is (every detached run is BENCH, so a seat name cannot tell them apart)."""
    import subprocess
    import tempfile as T
    real = load()
    real.GAME = "a"
    rf = os.path.join(os.path.dirname(HERE), "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import game_lock as GL
    import driver_lock as DL
    path = os.path.join(T.mkdtemp(prefix="selftest_build_lock_"), "DRIVER_LOCK.json")
    keys = ("RIMFLOW_DRIVER_LOCK", "RM_GAME_INSTANCE", "RM_HOST_GUARD_GEN", "RM_DRIVER_PID")
    was = {k: os.environ.get(k) for k in keys}
    os.environ["RIMFLOW_DRIVER_LOCK"] = path
    for k in keys[1:]:
        os.environ.pop(k, None)
    sleeper = subprocess.Popen(["sleep", "60"])
    got = []
    try:
        # the take of a parent run (a process that is not this one or an ancestor), exported to this child
        r = GL.claim("a", "repair", seat="BENCH", identity=dict(DL.my_identity(), pid=sleeper.pid,
                                                                  start=DL._proc_start(sleeper.pid)), path=path)
        os.environ["RM_HOST_GUARD_GEN"] = str(r.get("generation"))
        got.append(real.bridge_holder())
        os.environ.pop("RM_HOST_GUARD_GEN")
        got.append(real.bridge_holder())
        # his walk's set-up holds the game as OWNER and puts the current companion in (companion_guard.py install)
        GL.release("a", force="the walk's take is next", path=path)
        r = GL.claim("a", "his walk", seat="OWNER", identity=dict(DL.my_identity(), pid=sleeper.pid,
                                                                     start=DL._proc_start(sleeper.pid)), path=path)
        os.environ["RM_HOST_GUARD_GEN"] = str(r.get("generation"))
        got.append(real.bridge_holder())
        os.environ.pop("RM_HOST_GUARD_GEN")
        got.append(real.bridge_holder())
    finally:
        sleeper.kill()
        sleeper.wait()
        for k, v in was.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    check(r.get("ok") and got == [None, "BENCH", None, "OWNER"], "own_take_is_no_hold",
          "a BENCH take then an OWNER take, each under the exported take / without it, read %s, want [None, 'BENCH', "
          "None, 'OWNER'] (%s)" % (got, r.get("line")))


def gm_tools_by_default(B):
    """A bare build.py includes the GM tools and --no-gm leaves them out; the csproj's own default agrees. (A bare build
    once planned a DLL with 50 tools fewer than the game's copy, to guard a game that nobody plays.)"""
    class Stop(Exception):
        pass
    seen = []
    keep = B.build, B.source_dirty, B.aim, getattr(B, "version_refusal", None)

    def spy(clean, gm):
        seen.append(gm)
        raise Stop()
    # the game's version is selftest_game_version_guard's (a-companion-build-for-a-game-of-another-version-is-refused)
    B.build, B.source_dirty, B.aim, B.version_refusal = spy, (lambda: []), (lambda *a, **k: None), (lambda: None)
    try:
        for argv in ([], ["--gm"], ["--no-gm"]):
            try:
                B.main(argv)
            except Stop:
                pass
            except SystemExit as e:
                seen.append("exit %s" % e.code)
    finally:
        B.build, B.source_dirty, B.aim, B.version_refusal = keep
    check(seen == [True, True, False], "gm_tools_by_default", seen)
    proj = open(os.path.join(os.path.dirname(os.path.abspath(B.__file__)), "JawaBench.BridgeTools",
                             "JawaBench.BridgeTools.csproj"), encoding="utf-8").read()
    check("""Condition="'$(JawaGmTools)' == ''">true</JawaGmTools>""" in proj, "csproj_gm_tools_by_default")


def committed_tool_removal(tmp):
    """RIMMANDRAKE_REPAIR_DIRECTSUN_FORM_REFUSAL_AT_THE_RUN_TWO: when the game's DLL and the new build are both clean
    builds of commits in git history with the game's commit a strict ancestor of ours and --gm on, tools absent from
    the new build were deleted in committed history. build.py repairs the form refusal automatically (NOTE (form,
    repaired): ...) and deploys. Any unproven removal (--no-gm, older checkout, unrelated branch, dirty game/built DLL,
    missing stamp, same commit) still refuses with a REPAIR: line unless --allow-tool-removal is passed."""
    import subprocess
    real = load()
    CI = real.companion_identity
    repo = os.path.join(tmp, "tool_removal_repo")
    proj_dir = os.path.join(repo, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools")
    os.makedirs(proj_dir)
    cs = os.path.join(proj_dir, "Tools.cs")

    def git(*args):
        r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, check=True, timeout=60)
        return r.stdout.strip()

    git("init", "-q")
    open(cs, "w").write('// c1: jawa/bill_add_legacy, jawa/canal_dig, jawa/kept\n')
    git("-c", "user.name=t", "-c", "user.email=t@t", "add", ".")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c1")
    c1 = git("rev-parse", "HEAD")
    h1 = CI.srchash_at(repo, c1)

    open(cs, "w").write('// c2: jawa/kept only\n')
    git("-c", "user.name=t", "-c", "user.email=t@t", "add", ".")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c2")
    c2 = git("rev-parse", "HEAD")
    h2 = CI.srchash_at(repo, c2)

    git("checkout", "-q", "-b", "other", c1)
    open(cs, "w").write('// other branch: jawa/other_branch, jawa/kept\n')
    git("-c", "user.name=t", "-c", "user.email=t@t", "add", ".")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "c_other")
    c_other = git("rev-parse", "HEAD")
    h_other = CI.srchash_at(repo, c_other)
    git("checkout", "-q", c2)

    def make_dll(tag, sha, srchash):
        p = os.path.join(tmp, "dll_%s.dll" % tag)
        CI.write_fixture(p, srchash)
        with open(p, "ab") as f:
            if sha:
                f.write(("0.1.0+%s" % sha).encode("utf-8"))
            f.write(("|" + tag).encode("utf-8"))
        return open(p, "rb").read()

    def flip(h):
        return h[:-1] + ("0" if h[-1] != "0" else "1")

    dll_c1 = make_dll("c1", c1, h1)
    dll_c2 = make_dll("c2", c2, h2)
    dll_c1_smaller = make_dll("c1_smaller", c1, h1)
    dll_c1_dirty = make_dll("c1_dirty", c1, flip(h1))
    dll_c2_dirty = make_dll("c2_dirty", c2, flip(h2))
    dll_c1_unstamped = make_dll("c1_unstamped", None, h1)
    dll_c_other = make_dll("c_other", c_other, h_other)

    surfaces = {
        dll_c1: {"jawa/bill_add_legacy", "jawa/canal_dig", "jawa/kept"},
        dll_c2: {"jawa/kept"},
        dll_c1_smaller: {"jawa/kept"},
        dll_c1_dirty: {"jawa/bill_add_legacy", "jawa/canal_dig", "jawa/kept"},
        dll_c2_dirty: {"jawa/kept"},
        dll_c1_unstamped: {"jawa/bill_add_legacy", "jawa/canal_dig", "jawa/kept"},
        dll_c_other: {"jawa/other_branch", "jawa/kept"},
    }

    class FakeGI:
        def hold_refusal(self, *a, **k):
            return None

        def running(self, *a, **k):
            return False

    game_root = os.path.join(tmp, "tool_removal_game")
    deploy_dir = os.path.join(game_root, "BridgeTools", "JawaBench")
    os.makedirs(deploy_dir)
    target = os.path.join(deploy_dir, real.DLL_NAME)
    built = os.path.join(tmp, "tool_removal_built.dll")

    real.REPO_ROOT = repo
    real.GAME = "b"
    real.GAME_ROOT = game_root
    real.DEPLOY_DIR = deploy_dir
    real._gi = lambda: FakeGI()
    real._game_name = lambda: "ArchSmall"
    real.game_running = lambda: False
    real.bridge_holder = lambda: None
    real.tool_surface = lambda blob: surfaces[blob]

    def run_case(theirs_bytes, ours_bytes, apply_it=True, **kw):
        open(target, "wb").write(theirs_bytes)
        open(built, "wb").write(ours_bytes)
        try:
            return run(real, built, apply_it=apply_it, **kw)
        except TypeError as e:
            return "TypeError", str(e)

    # 1. Committed forward deletion with --gm (default): auto-repairs and deploys with NOTE (form, repaired):
    code, out = run_case(dll_c1, dll_c2, apply_it=True, allow_removal=False)
    check(code is None and open(target, "rb").read() == dll_c2
          and "NOTE (form, repaired):" in out
          and "jawa/bill_add_legacy" in out and "jawa/canal_dig" in out,
          "committed_tool_removal_deploys_with_note", (code, out[-300:]))

    # 2. Plan-only mode on committed deletion notes committed history and touches nothing
    code, out = run_case(dll_c1, dll_c2, apply_it=False, allow_removal=False)
    check(code is None and open(target, "rb").read() == dll_c1
          and "DELETED IN COMMITTED HISTORY (%s..%s)" % (c1[:12], c2[:12]) in out
          and "--allow-tool-removal" not in out
          and "jawa/bill_add_legacy" in out and "jawa/canal_dig" in out,
          "committed_tool_removal_plan_notes_history", (code, out[-300:]))

    # 3. --no-gm (gm=False) still refuses even on a clean descendant commit, and names its REPAIR:
    code, out = run_case(dll_c1, dll_c2, apply_it=True, allow_removal=False, gm=False)
    check(code not in (None, 0) and open(target, "rb").read() == dll_c1
          and "REFUSING TO DEPLOY: it would remove" in str(code) + out
          and "REPAIR:" in str(code) + out and "--gm --apply" in str(code) + out,
          "no_gm_tool_removal_still_refuses_with_repair", (code, out[-300:]))

    # 4. Older checkout (theirs is descendant of ours) still refuses and names its REPAIR:
    surfaces_older = dict(surfaces)
    surfaces_older[dll_c2] = {"jawa/new_tool", "jawa/kept"}
    surfaces_older[dll_c1] = {"jawa/kept"}
    real.tool_surface = lambda blob: surfaces_older[blob]
    code, out = run_case(dll_c2, dll_c1, apply_it=True, allow_removal=False)
    real.tool_surface = lambda blob: surfaces[blob]
    check(code not in (None, 0) and open(target, "rb").read() == dll_c2
          and "REFUSING TO DEPLOY: it would remove" in str(code) + out
          and "REPAIR:" in str(code) + out and "--allow-tool-removal" in str(code) + out,
          "older_checkout_tool_removal_still_refuses_with_repair", (code, out[-300:]))

    # 5. Unrelated branch commit still refuses
    code, out = run_case(dll_c_other, dll_c2, apply_it=True, allow_removal=False)
    check(code not in (None, 0) and open(target, "rb").read() == dll_c_other
          and "REFUSING TO DEPLOY: it would remove" in str(code) + out,
          "unrelated_branch_tool_removal_still_refuses", (code, out[-300:]))

    # 6. Dirty deployed game DLL still refuses (protects experimental game copy)
    code, out = run_case(dll_c1_dirty, dll_c2, apply_it=True, allow_removal=False)
    check(code not in (None, 0) and open(target, "rb").read() == dll_c1_dirty,
          "dirty_game_dll_tool_removal_still_refuses", (code, out[-300:]))

    # 7. Dirty built DLL still refuses (protects against uncommitted accidental deletion)
    code, out = run_case(dll_c1, dll_c2_dirty, apply_it=True, allow_removal=False)
    check(code not in (None, 0) and open(target, "rb").read() == dll_c1,
          "dirty_built_dll_tool_removal_still_refuses", (code, out[-300:]))

    # 8. Unstamped game DLL still refuses
    code, out = run_case(dll_c1_unstamped, dll_c2, apply_it=True, allow_removal=False)
    check(code not in (None, 0) and open(target, "rb").read() == dll_c1_unstamped,
          "unstamped_game_dll_tool_removal_still_refuses", (code, out[-300:]))

    # 9. Same commit with reduced tool surface still refuses
    code, out = run_case(dll_c1, dll_c1_smaller, apply_it=True, allow_removal=False)
    check(code not in (None, 0) and open(target, "rb").read() == dll_c1,
          "same_commit_tool_removal_still_refuses", (code, out[-300:]))

    # 10. Explicit --allow-tool-removal still deploys even when not committed
    code, out = run_case(dll_c1_dirty, dll_c2, apply_it=True, allow_removal=True, gm=False)
    check(code is None and open(target, "rb").read() == dll_c2,
          "explicit_allow_tool_removal_still_deploys", (code, out[-300:]))


def main():
    B = load()
    tmp = tempfile.mkdtemp(prefix="selftest_build_deploy_")
    try:
        B.GAME_ROOT = os.path.join(tmp, "game")
        B.DEPLOY_DIR = os.path.join(B.GAME_ROOT, "Mods", "JawaBench")
        os.makedirs(B.DEPLOY_DIR)
        target = os.path.join(B.DEPLOY_DIR, B.DLL_NAME)
        dll = os.path.join(tmp, "built.dll")
        new, old = b"MZ new build bytes " * 50, b"MZ old deployed bytes " * 50
        B.tool_surface = lambda data: set()                 # surfaces are build.py's other guard, not this test's
        B.build_stamp = lambda data: None
        game = {"up": False}
        hold = {"holder": None}
        B.game_running = lambda: game["up"]                 # absent on the base: the base never asks
        B.bridge_holder = lambda: hold["holder"]

        def reset():
            open(dll, "wb").write(new)
            open(target, "wb").write(old)

        # 1. identical bytes: nothing copied
        open(dll, "wb").write(new)
        open(target, "wb").write(new)
        before = os.stat(target).st_mtime_ns
        os.utime(target, ns=(before - 10 ** 9, before - 10 ** 9))
        stamp = os.stat(target).st_mtime_ns
        code, out = run(B, dll)
        check(code is None and os.stat(target).st_mtime_ns == stamp and "identical" in out.lower(),
              "identical_bytes_copy_nothing", out[-300:])

        # 2. a failing replace leaves the old DLL and no temp file
        reset()
        real_replace, real_copy2 = os.replace, shutil.copy2

        def boom(*a, **k):
            e = OSError(22, "a file with a user-mapped section open")
            e.winerror = 1224
            raise e
        os.replace = boom
        shutil.copy2 = boom
        try:
            code, out = run(B, dll)
        finally:
            os.replace, shutil.copy2 = real_replace, real_copy2
        left = sorted(os.listdir(B.DEPLOY_DIR))
        check(code not in (None, 0) and open(target, "rb").read() == old and left == [B.DLL_NAME],
              "failed_replace_keeps_old_dll_and_no_temp", (code, left, out[-200:]))

        # 3. readback mismatch exits non-zero, never "deployed"
        reset()

        def corrupting(src, dst, *a, **k):
            real_replace(src, dst)
            open(dst, "ab").write(b"!")
        os.replace = corrupting
        shutil.copy2 = lambda s, d, *a, **k: (real_copy2(s, d), open(d, "ab").write(b"!"))
        try:
            code, out = run(B, dll)
        finally:
            os.replace, shutil.copy2 = real_replace, real_copy2
        check(code not in (None, 0) and "\ndeployed" not in out, "readback_mismatch_exits_nonzero", (code, out[-200:]))

        # 4. a running game refuses before any write
        reset()
        game["up"] = True
        code, out = run(B, dll)
        game["up"] = False
        check(code not in (None, 0) and open(target, "rb").read() == old and "RUNNING" in out + str(code),
              "running_game_refuses_before_write", (code, out[-200:]))

        # 5. a foreign bridge hold refuses; the flag passes it
        reset()
        hold["holder"] = "BENCH"
        with patch.dict(os.environ, {"RIMFLOW_SEAT": "BENCH"}):
            code, out = run(B, dll)
        check(code is not None and open(target, "rb").read() == old, "another BENCH process cannot deploy", out[-300:])

        hold["holder"] = "OWNER"
        code, out = run(B, dll)
        check(code not in (None, 0) and open(target, "rb").read() == old, "foreign_bridge_hold_refuses", (code, out[-200:]))
        code, out = run(B, dll, ignore_hold=True)
        check(code is not None and open(target, "rb").read() == old, "OWNER cannot be bypassed by deploy")
        hold["holder"] = "BENCH"
        try:
            code, out = run(B, dll, ignore_hold=True)
        except TypeError as e:
            code, out = "TypeError", str(e)
        check(code is None and open(target, "rb").read() == new and "deployed" in out, "ignore_bridge_hold_deploys", (code, out[-200:]))
        hold["holder"] = None

        # 6. the bytes written are the verified bytes, not a re-read of the path (x.B3)
        reset()
        replacement = b"MZ peer build bytes " * 50

        def replace_source_after_read(data):
            if data == new:
                peer = os.path.join(tmp, "peer.dll")
                with open(peer, "wb") as f:
                    f.write(replacement)
                os.replace(peer, dll)
            return set()

        with patch.object(B, "tool_surface", side_effect=replace_source_after_read):
            code, out = run(B, dll)
        check(code is None and open(dll, "rb").read() == replacement
              and open(target, "rb").read() == new, "deploys_the_built_bytes", (code, out[-200:]))

        # 7. a stale sibling in the deploy dir is named in the plan (x.B9)
        open(os.path.join(B.DEPLOY_DIR, "JawaBench.Old.dll"), "wb").write(b"MZ stale")
        code, out = run(B, dll, apply_it=False)
        check("JawaBench.Old.dll" in out, "plan_names_stale_siblings", out[-200:])
        clean_waits_for_stage_lock(B, tmp)
        build_compiles_against_the_game_it_deploys_to(B, tmp)
        foreign_checkout_status(B, tmp)
        game_a_deploy_ignores_game_b(B)
        own_take_is_no_hold(B)
        gm_tools_by_default(B)
        committed_tool_removal(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("build deploy: %d failure(s)" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--committed-tool-removal", action="store_true",
                        help="run the tool-removal fixture without the staged build checks")
    if parser.parse_args().committed_tool_removal:
        with tempfile.TemporaryDirectory(prefix="selftest_tool_removal_") as tmp:
            committed_tool_removal(tmp)
        sys.exit(1 if fails else 0)
    sys.exit(main())
