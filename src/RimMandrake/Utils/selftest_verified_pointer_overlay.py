#!/usr/bin/env python3
"""selftest_verified_pointer_overlay.py -- new files since the verified pointer are held out of the overlay,
`verified_pointer show` names overlaid paths, and the tick's `stale_clone` line names the sync refusal cause.

Ticket: RIMMANDRAKE_FIX_POINTER_OVERLAY_NEW_FILE_STALLS_DISPATCH_CLONE.
"""
import ast
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.abspath(os.path.join(HERE, "..", "rimflow"))
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import seat_sync  # noqa: E402
import time_budget as TB  # noqa: E402
import verified_pointer as VP  # noqa: E402

FAILS = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def git(repo, *a):
    r = subprocess.run(
        ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
        capture_output=True, text=True, check=True, timeout=TB.CALL_S, stdin=subprocess.DEVNULL,
    )
    return r.stdout.strip()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def quiet(fn, *a, **kw):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        res = fn(*a, **kw)
    return res, buf.getvalue()


def make_fixture(tmp):
    origin = os.path.join(tmp, "origin.git")
    work = os.path.join(tmp, "work")
    runner = os.path.join(tmp, "runner")
    rm_root = os.path.join(tmp, "rm_root")
    os.makedirs(rm_root, exist_ok=True)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", origin],
                   check=True, timeout=TB.CALL_S, stdin=subprocess.DEVNULL)
    subprocess.run(["git", "clone", "-q", origin, work],
                   check=True, capture_output=True, timeout=TB.CALL_S, stdin=subprocess.DEVNULL)
    git(work, "checkout", "-q", "-B", "main")
    write(os.path.join(work, "README.md"), "fixture\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", "init")
    git(work, "push", "-q", "origin", "main")
    subprocess.run(["git", "clone", "-q", origin, runner],
                   check=True, capture_output=True, timeout=TB.CALL_S, stdin=subprocess.DEVNULL)
    git(runner, "config", VP.MARK_KEY, "true")

    def land(files, msg):
        for rel, text in files.items():
            write(os.path.join(work, rel), text)
        git(work, "add", "-A")
        git(work, "commit", "-qm", msg)
        git(work, "push", "-q", "origin", "main")
        return git(work, "rev-parse", "HEAD")

    return origin, work, runner, rm_root, land


def t_new_file_held_out_of_overlay():
    """Acceptance test: an overlay with a new file that imports a new attribute of an overlaid file syncs with no
    refusal and the new file absent; advancing the pointer restores it; a hand caller importing a removed module still
    refuses."""
    tmp = tempfile.mkdtemp(prefix="vp_new_file_")
    try:
        _, _, runner, rm_root, land = make_fixture(tmp)
        ops_dir = os.path.join(rm_root, "ops_watch")
        os.makedirs(ops_dir, exist_ok=True)
        beside_rel = "src/RimMandrake/rimflow/fresh_read_beside.py"
        gemini_rel = "src/RimMandrake/rimflow/fresh_read_gemini.py"
        reader_rel = "src/RimMandrake/rimflow/fresh_reader.py"

        v1 = land({
            beside_rel: "def read_fix():\n    return 'v1'\n",
            reader_rel: "import fresh_read_beside as beside\n\ndef go():\n    return beside.read_fix()\n",
        }, "v1 pointer")
        VP.write(v1, rm_root)

        env = {"PUBLISH_RM_ROOT": rm_root, "RM_OPS_WATCH_DIR": ops_dir,
               "RM_DISPATCHER_STATE": os.path.join(rm_root, "state"), "RM_UNDER_SELFTEST": "1"}
        with mock.patch.dict(os.environ, env):
            rc0, out0 = quiet(seat_sync.main, ["--repo", runner])
            ok(rc0 == 0, "new_file_held_out_of_overlay: runner syncs to v1: %s" % out0[-200:])

            # v2 adds fresh_read_gemini.py importing three new attributes of fresh_read_beside.py.
            v2 = land({
                beside_rel: ("def read_fix():\n    return 'v2'\n\n"
                             "def finish_repair():\n    return 'ok'\n\n"
                             "def repair_findings():\n    return []\n\n"
                             "def repair_prompt():\n    return ''\n"),
                gemini_rel: ("from fresh_read_beside import finish_repair, repair_findings, repair_prompt\n\n"
                             "def run():\n    return (finish_repair(), repair_findings(), repair_prompt())\n"),
            }, "v2 adds fresh_read_gemini importing new fresh_read_beside attributes")

            rc2, out2 = quiet(seat_sync.main, ["--repo", runner])
            ok(rc2 == 0 and "REFUSED" not in out2,
               "new_file_held_out_of_overlay: sync passes with no refusal: rc=%s out=%s" % (rc2, out2[-300:]))
            ok(git(runner, "rev-parse", "HEAD") == v2,
               "new_file_held_out_of_overlay: runner HEAD advances to v2")
            ok(not os.path.lexists(os.path.join(runner, gemini_rel)),
               "new_file_held_out_of_overlay: new file is absent on disk while pointer is before its commit")
            ok("finish_repair" not in read(os.path.join(runner, beside_rel)),
               "new_file_held_out_of_overlay: overlaid file holds pointer bytes")
            ok(gemini_rel in VP.laid_paths(runner) and beside_rel in VP.laid_paths(runner),
               "new_file_held_out_of_overlay: both paths are tracked in laid_paths: %s" % sorted(VP.laid_paths(runner)))

            # Stays green: a hand-edited caller importing the absent new file is still refused.
            quiet(VP.give_back, runner)
            ov = VP.plan_overlay(seat_sync.Git(runner), v2, v2, rm_root)
            write(os.path.join(runner, reader_rel), "import fresh_read_gemini\n")
            refused = None
            try:
                quiet(ov.apply)
            except VP.OverlayRefused as exc:
                refused = exc
            ok(refused is not None and reader_rel in str(refused) and gemini_rel in str(refused),
               "new_file_held_out_of_overlay: hand caller importing held-out module still refuses: %r" % (refused,))
            git(runner, "checkout", "-q", "--", reader_rel)
            quiet(VP.lay, runner, rm_root)

            # Advancing pointer past v2 restores the new file and updates the overlaid file cleanly.
            VP.write(v2, rm_root)
            rc3, out3 = quiet(seat_sync.main, ["--repo", runner])
            ok(rc3 == 0 and os.path.isfile(os.path.join(runner, gemini_rel))
               and "finish_repair" in read(os.path.join(runner, beside_rel)),
               "new_file_held_out_of_overlay: pointer advance restores new file and updates overlaid file: %s" % out3[-200:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_verified_pointer_show_names_overlaid_paths():
    """verified_pointer show prints the names of overlaid paths for each runner clone, marks held-absent paths,
    prints none when zero paths are overlaid, and prints COULD NOT LOOK when an overlay record is unreadable."""
    tmp = tempfile.mkdtemp(prefix="vp_show_")
    try:
        _, _, runner, rm_root, land = make_fixture(tmp)
        ops_dir = os.path.join(rm_root, "ops_watch")
        os.makedirs(ops_dir, exist_ok=True)
        beside_rel = "src/RimMandrake/rimflow/fresh_read_beside.py"
        gemini_rel = "src/RimMandrake/rimflow/fresh_read_gemini.py"

        v1 = land({beside_rel: "def read_fix():\n    return 'v1'\n"}, "v1")
        VP.write(v1, rm_root)
        env = {"PUBLISH_RM_ROOT": rm_root, "RM_OPS_WATCH_DIR": ops_dir,
               "RM_DISPATCHER_STATE": os.path.join(rm_root, "state"), "RM_UNDER_SELFTEST": "1"}
        with mock.patch.dict(os.environ, env):
            quiet(seat_sync.main, ["--repo", runner])
            v2 = land({
                beside_rel: "def read_fix():\n    return 'v2'\n\ndef finish_repair():\n    return 'ok'\n",
                gemini_rel: "from fresh_read_beside import finish_repair\n",
            }, "v2")
            rc2, _ = quiet(seat_sync.main, ["--repo", runner])
            ok(rc2 == 0, "show fixture synced to v2")

            rc_show, out_show = quiet(VP.main, ["show"])
            ok(rc_show == 0 and beside_rel in out_show and gemini_rel in out_show,
               "verified_pointer show names both overlaid paths: %s" % out_show)
            ok("held absent" in out_show,
               "verified_pointer show marks newly-added held-out path as held absent: %s" % out_show)

            # Corrupt overlay record -> COULD NOT LOOK, never none.
            ov_path = VP._overlay_path(runner)
            saved_ov = read(ov_path)
            write(ov_path, "{corrupt json\n")
            rc_bad, out_bad = quiet(VP.main, ["show"])
            ok(rc_bad == 0 and "COULD NOT LOOK" in out_bad
               and f"overlaid ({os.path.realpath(runner)}): none" not in out_bad,
               "verified_pointer show prints COULD NOT LOOK on unreadable overlay record: %s" % out_bad)
            write(ov_path, saved_ov)

            # Advance pointer -> 0 overlaid paths -> show says overlaid (<runner>): none.
            VP.write(v2, rm_root)
            quiet(seat_sync.main, ["--repo", runner])
            rc_clean, out_clean = quiet(VP.main, ["show"])
            ok(rc_clean == 0 and f"overlaid ({os.path.realpath(runner)}): none" in out_clean
               and beside_rel not in out_clean and gemini_rel not in out_clean,
               "verified_pointer show prints none when no paths are overlaid: %s" % out_clean)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_stale_clone_names_sync_cause():
    """The tick's stale_clone line (in needs_conductor and the mod row why) names the import mismatch / sync refusal
    as its cause, and stays clean when clone_sync is absent."""
    import maturation_dispatch as MD
    clone = {"measured": True, "behind": 5, "ahead": 0, "behind_min": 36.2, "level_pac": "2:50 PM"}
    mismatch = (
        "sync: REFUSED: overlay files do not import together (1 mismatch(es)): "
        "src/RimMandrake/rimflow/fresh_read_gemini.py -> src/RimMandrake/rimflow/fresh_read_beside.py: "
        "cannot import name 'finish_repair'"
    )
    fn = getattr(MD, "stale_clone_line", None)
    ok(callable(fn), "maturation_dispatch.stale_clone_line exists")
    if callable(fn):
        line = fn(clone, mismatch)
        ok(line.startswith("stale_clone:") and "overlay files do not import together" in line
           and "fresh_read_gemini.py" in line and "fresh_read_beside.py" in line,
           "stale_clone_line names the import mismatch as its cause: %s" % line)
        plain = fn(clone, None)
        ok(plain.startswith("stale_clone:") and "cause:" not in plain,
           "stale_clone_line omits cause clause when clone_sync is absent: %s" % plain)

    # Full tick() check: both needs_conductor's stale_clone line and FlowWorks's stale_clone why carry the mismatch.
    tmp = tempfile.mkdtemp(prefix="vp_stale_tick_")
    try:
        import control as C
        sd = os.path.join(tmp, "state")
        clog = os.path.join(tmp, "conductor.log")
        cdb = os.path.join(tmp, "control.db")
        os.makedirs(sd, exist_ok=True)
        C.init(cdb)
        clock = 1796858000.0
        with open(os.path.join(sd, "state.json"), "w", encoding="utf-8") as fh:
            json.dump({"clone": {"behind_since": clock - 600}}, fh)
        cfg = {
            "enabled": True, "advancing": ["FlowWorks"], "max_live": 2,
            "idle_alarm_min": 60, "settle_s": 180, "stalled_min": 10,
            "cap_tokens": 15000000, "stage_ceiling_tokens": 30000000,
            "blind_cap_tokens": 20000000, "ingame_cap_tokens": 30000000,
            "steward_cap_tokens": 8000000, "fix_cap_tokens": 10000000,
            "blind_auto_cycles_per_visit": 3, "ingame_auto_runs_per_visit": 1,
            "steward_max_per_version": 12, "build_batch_bars": 6, "launch_tries": 3,
            "model": "sonnet", "seat": "BENCH",
        }
        fx = {
            "autonomy": False,
            "convergence": lambda r, rd: rd,
            "conductor_log": clog,
            "rescue": {"conductor_log": clog},
            "shortfall": {"conductor_log": clog},
            "account": lambda: (True, "test KEEP"),
            "known": lambda: set(),
            "clone": lambda: (5, 0),
            "clone_head": lambda: "a" * 40,
            "sync_clone": lambda: mismatch,
            "holds": lambda r: {},
            "pause": lambda n: {},
            "facts": lambda: {"FlowWorks": {"stage": "3", "klass": "build", "live_units": [],
                                            "last_end": None, "stage_runs": {}, "run_tokens": {}}},
            "record_spend": lambda r, f: "ok",
            "ledger_runs": lambda r, s, f, n: "ok",
        }
        env = {
            "RM_MATURATION_DISPATCH_DIR": sd,
            "RM_CONDUCTOR_LOG": clog,
            "RM_CONTROL_DB": cdb,
            "RM_OPS_WATCH_DIR": os.path.join(tmp, "ops_watch"),
            "RM_UNDER_SELFTEST": "1",
        }
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(MD, "decide", lambda *a, **kw: (
                    [{"mod": "FlowWorks", "klass": "build", "stage": "3", "decision": "launch", "why": "ready"}],
                    ["FlowWorks"],
                )):
            rd = MD.tick(tmp, cfg, True, fx=fx, now=clock, page=False)
        nc = [x for x in rd.get("needs_conductor") or [] if x.startswith("stale_clone")]
        ok(len(nc) == 1 and "overlay files do not import together" in nc[0]
           and "fresh_read_gemini.py" in nc[0],
           "tick needs_conductor stale_clone line names the import mismatch: %r" % (nc,))
        fw = (rd.get("mods") or {}).get("FlowWorks") or {}
        ok(fw.get("decision") == "stale_clone" and "overlay files do not import together" in (fw.get("why") or ""),
           "tick mod row stale_clone why names the import mismatch: %r" % (fw,))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_park_hand_batches_tree_reads():
    """Steady overlays need no tree reads; new hand bytes are parked and restored with bounded reads."""
    with tempfile.TemporaryDirectory(prefix="vp_park_batch_") as tmp:
        _, _, runner, root, land = make_fixture(tmp)
        paths = [f"src/RimMandrake/rimflow/held_{i}.py" for i in range(8)]
        pointer = land({p: "value = 'pointer'\n" for p in paths}, "pointer")
        head = land({p: "value = 'head'\n" for p in paths}, "head")
        git(runner, "fetch", "-q", "origin")
        git(runner, "checkout", "-q", head)
        VP.write(pointer, root)
        entries = {}
        for p in paths:
            mode, blob = VP._tree_entry(runner, pointer, p)
            entries[p] = {"mode": mode, "p": blob}
            write(os.path.join(runner, p), "value = 'pointer'\n")
        VP._write_json(VP._overlay_path(runner), {"pointer": pointer, "paths": entries})
        with mock.patch.object(VP, "_git", wraps=VP._git) as calls:
            parked = VP.park_hand_paths(runner, head, head, root, say=lambda _: None)
        trees = sum(c.args[1] == "ls-tree" for c in calls.call_args_list)
        ok(parked == [] and all(read(os.path.join(runner, p)) == "value = 'pointer'\n" for p in paths),
           "park_hand_batches_tree_reads: steady overlay bytes preserved")
        ok(trees == 0, f"park_hand_batches_tree_reads: steady ls-tree calls={trees}, expected 0")
        for p in paths:
            write(os.path.join(runner, p), "value = 'hand'\n")
        with mock.patch.object(VP, "_git", wraps=VP._git) as calls:
            parked = VP.park_hand_paths(runner, head, head, root, say=lambda _: None)
        trees = sum(c.args[1] == "ls-tree" for c in calls.call_args_list)
        parks = [p for p in os.listdir(VP._gitdir(runner)) if p.startswith(VP.HAND_PARK)]
        ok(set(parked) == set(paths) and len(parks) == 1
           and all(read(os.path.join(runner, p)) == "value = 'head'\n" for p in paths)
           and all(read(os.path.join(VP._gitdir(runner), parks[0], p)) == "value = 'hand'\n" for p in paths),
           "park_hand_batches_tree_reads: all hand bytes saved and HEAD restored")
        ok(trees <= 2, f"park_hand_batches_tree_reads: hand ls-tree calls={trees}, expected <=2 distinct revisions")


def t_overlay_imports_batches_blobs():
    """Read overlay and incoming blobs together while preserving compatible and incompatible decisions."""
    with tempfile.TemporaryDirectory(prefix="vp_blob_batch_") as tmp:
        _, _, repo, root, land = make_fixture(tmp)
        mods = [f"src/RimMandrake/rimflow/callee_{i}.py" for i in range(8)]
        caller = "src/RimMandrake/rimflow/caller.py"
        good = "".join(f"from callee_{i} import stable\n" for i in range(8))
        pointer = land(dict({p: "stable = 1\n" for p in mods}, **{caller: good}), "pointer")
        head = land(dict({p: "stable = 1\nnew = 2\n" for p in mods}, **{caller: good + "# incoming\n"}), "head")
        git(repo, "fetch", "-q", "origin")
        git(repo, "checkout", "-q", pointer)
        desired = {p: "%s %s" % VP._tree_entry(repo, pointer, p) for p in mods}
        # Include a real incoming caller, not yet on disk at target_rev.
        with mock.patch.object(VP.subprocess, "run", wraps=VP.subprocess.run) as calls:
            problems = VP.check_overlay_imports(repo, pointer, head, desired, set(mods))
        cats = sum("cat-file" in c.args[0] for c in calls.call_args_list)
        ok(problems == [], "overlay_imports_batches_blobs: compatible result preserved")
        ok(cats == 1, f"overlay_imports_batches_blobs: cat-file processes={cats}, expected 1")
        write(os.path.join(repo, caller), good + "from callee_0 import new\n")
        problems = VP.check_overlay_imports(repo, pointer, head, desired, set(mods), hand_paths=[caller])
        ok(problems == [(caller, mods[0], "cannot import name 'new'")],
           "overlay_imports_batches_blobs: hand source wins over incoming blob; dropped name refused")
        # A missing on-disk callee must still load from the target tree.
        missing = mods[-1]
        os.remove(os.path.join(repo, missing))
        problems = VP.check_overlay_imports(repo, pointer, head, {mods[0]: desired[mods[0]]}, {mods[0]}, [caller])
        ok(problems == [(caller, mods[0], "cannot import name 'new'")],
           "overlay_imports_batches_blobs: absent worktree source loads from target")


def t_overlay_imports_grep_reads_only_python_callers():
    """The import search must not read mod assets or selftests that never enter the compatibility decision."""
    with tempfile.TemporaryDirectory(prefix="vp_grep_scope_") as tmp:
        _, _, repo, root, land = make_fixture(tmp)
        callee = "src/RimMandrake/rimflow/callee.py"
        # Without literal pathspecs this caller also selects the excluded selftest below.
        caller = "src/RimMandrake/rimflow/self[t]est_unused.py"
        ignored = ["src/RimMandrake/rimflow/asset.bin", "src/RimMandrake/rimflow/selftest_unused.py"]
        head = land({callee: "stable = 1\n", caller: "from callee import missing\n",
                     **{"src/RimMandrake/rimflow/unused_%d.py" % n: "pass\n" for n in range(1200)},
                     **{p: "from callee import decoy\n" for p in ignored}}, "import search fixture")
        git(repo, "fetch", "-q", "origin")
        git(repo, "checkout", "-q", head)
        desired = {callee: VP._file_entry(repo, callee)}
        matches = set()
        real_git = VP._git

        def record_matches(repo, command, *args, **kwargs):
            result = real_git(repo, command, *args, **kwargs)
            if command == "grep":
                matches.update(result.stdout.splitlines())
            return result

        with mock.patch.object(VP, "_git", wraps=record_matches) as calls:
            problems = VP.check_overlay_imports(repo, head, head, desired, {callee})
        searched, batches = set(), []
        for c in calls.call_args_list:
            args = c.args[1:]
            if args and args[0] == "grep":
                paths = args[args.index("--") + 1:]
                batches.append(len(paths))
                searched.update(git(repo, "--literal-pathspecs", "ls-files", "--", *paths).splitlines())
        ok(problems == [(caller, callee, "cannot import name 'missing'")],
           "overlay_imports_grep_reads_only_python_callers: incompatible caller still refuses; decoys decide nothing")
        ok(matches == {caller},
           f"overlay_imports_grep_reads_only_python_callers: literal grep matches={sorted(matches)}")
        ok(bool(searched) and not searched.intersection(ignored),
           "overlay_imports_grep_reads_only_python_callers: irrelevant search paths=%r, expected none" % sorted(searched.intersection(ignored)))
        ok(len(searched) == 1201 and len(batches) == 3 and max(batches) <= 500,
           "overlay_imports_grep_reads_only_python_callers: 1201 possible callers searched in bounded batches %r" % batches)


def t_overlay_imports_checks_dotted_modules():
    """An unaliased dotted import checks the submodule but binds the package name."""
    with tempfile.TemporaryDirectory(prefix="vp_dotted_") as tmp:
        _, _, repo, root, land = make_fixture(tmp)
        mod = "src/RimMandrake/rimflow/new_mod.py"
        pkg = "src/RimMandrake/rimflow/__init__.py"
        caller = "src/RimMandrake/rimflow/caller.py"
        head = land({mod: "value = 1\n", pkg: "pkg_fn = 1\n",
                     caller: "import rimflow.new_mod\nrimflow.pkg_fn\n"}, "dotted import")
        git(repo, "fetch", "-q", "origin")
        git(repo, "checkout", "-q", head)
        current = VP._file_entry(repo, mod)
        env = {"RM_UNDER_SELFTEST": "1", "RM_OPS_WATCH_DIR": os.path.join(root, "ops_watch")}
        with mock.patch.dict(os.environ, env):
            ov = VP.Overlay(repo, root, head, head, {mod: {"p": None}}, {mod: current},
                            {mod: current}, [], None)
            refused = None
            try:
                quiet(ov.apply)
            except VP.OverlayRefused as exc:
                refused = str(exc)
            ok(refused is not None and caller in refused and mod in refused and "removed" in refused,
               f"overlay_imports_checks_dotted_modules: deleted dotted import refused: {refused}")
        ok(os.path.isfile(os.path.join(repo, mod)),
           "overlay_imports_checks_dotted_modules: refusal leaves module bytes untouched")
        # Restore the red fixture if the checker let deletion through.
        if not os.path.exists(os.path.join(repo, mod)):
            write(os.path.join(repo, mod), "value = 1\n")
        bad = land({mod: "def broken(\n"}, "invalid module")
        git(repo, "fetch", "-q", "origin")
        desired = {mod: "%s %s" % VP._tree_entry(repo, bad, mod)}
        problems = VP.check_overlay_imports(repo, head, head, desired, {mod})
        ok(any(c == caller and m == mod and "cannot parse" in d for c, m, d in problems),
           f"overlay_imports_checks_dotted_modules: invalid dotted module refused: {problems}")
        desired = {mod: current, pkg: VP._file_entry(repo, pkg)}
        ok(VP.check_overlay_imports(repo, head, head, desired, {mod, pkg}) == [],
           "overlay_imports_checks_dotted_modules: valid dotted import binds top-level package")
        write(os.path.join(repo, caller), "try:\n    import rimflow.new_mod\nexcept ImportError:\n    pass\n")
        ok(VP.check_overlay_imports(repo, head, head, {mod: None}, {mod}, [caller]) == [],
           "overlay_imports_checks_dotted_modules: optional deleted import stays compatible")


def t_overlay_imports_checks_relative_init():
    """Discover relative package callers from disk, hand paths, and incoming commits."""
    with tempfile.TemporaryDirectory(prefix="vp_relative_") as tmp:
        _, _, repo, root, land = make_fixture(tmp)
        pkg = "src/RimMandrake/rimflow/pkg/__init__.py"
        caller = "src/RimMandrake/rimflow/pkg/caller.py"
        nested = "src/RimMandrake/rimflow/pkg/sub/caller.py"
        pointer = land({pkg: "stable = 1\n", caller: "from . import stable\n"}, "pointer")
        head = land({pkg: "stable = 1\nnew_fn = 2\n", caller: "from . import new_fn\n",
                     nested: "from .. import new_fn\n"}, "head")
        git(repo, "fetch", "-q", "origin")
        git(repo, "checkout", "-q", head)
        desired = {pkg: "%s %s" % VP._tree_entry(repo, pointer, pkg)}
        expected = [(c, pkg, "cannot import name 'new_fn'") for c in (caller, nested)]
        for mode in ("disk", "hand", "incoming"):
            problems = VP.check_overlay_imports(repo, pointer if mode == "incoming" else head, head,
                                                desired, {pkg}, [caller, nested] if mode == "hand" else [])
            ok(problems == sorted(expected),
               f"overlay_imports_checks_relative_init: {mode} relative callers refused: {problems}")
        write(os.path.join(repo, caller), "from . import stable\n")
        write(os.path.join(repo, nested), "from .. import stable\n")
        ok(VP.check_overlay_imports(repo, head, head, desired, {pkg}) == [],
           "overlay_imports_checks_relative_init: existing package exports stay compatible")


def t_collect_import_refs_scopes_guards_once():
    """Nested scopes do not repeatedly walk descendants or borrow sibling hasattr guards."""
    mod = "src/RimMandrake/rimflow/callee.py"
    caller = "src/RimMandrake/rimflow/caller.py"
    source = "import callee as M\n"
    for depth in range(12):
        source += "    " * depth + f"def f_{depth}():\n"
    source += "    " * 12 + "return M.stable\n"
    node_count = sum(1 for _ in ast.walk(ast.parse(source)))
    visits = []
    walk = ast.walk

    def counted(node):
        for child in walk(node):
            visits.append(child)
            yield child

    with mock.patch.object(VP.ast, "walk", counted):
        imported, refs, gone = VP._collect_import_refs(caller, source, {mod}, {"callee": [mod]}, set(), {})
    ok(imported == {mod} and refs == [(mod, "stable", "attr")] and not gone,
       "collect_import_refs_scopes_guards_once: nested import and attribute result preserved")
    ok(len(visits) <= node_count,
       f"collect_import_refs_scopes_guards_once: ast.walk visits={len(visits)}, AST nodes={node_count}")
    source = ("import callee as M\n"
              "def guarded():\n    if hasattr(M, 'new'):\n        return M.new()\n"
              "def unguarded():\n    return M.new()\n")
    _, refs, _ = VP._collect_import_refs(caller, source, {mod}, {"callee": [mod]}, set(), {})
    ok(refs == [(mod, "new", "attr")],
       f"collect_import_refs_scopes_guards_once: sibling access keeps its required export: {refs}")
    source = ("import callee as M\n"
              "if not hasattr(M, 'new'):\n    pass\nelse:\n    M.new()\n")
    _, refs, _ = VP._collect_import_refs(caller, source, {mod}, {"callee": [mod]}, set(), {})
    ok(refs == [], "collect_import_refs_scopes_guards_once: guarded else access is optional")
    source += "hasattr(M, 'new')\nM.new()\n"
    _, refs, _ = VP._collect_import_refs(caller, source, {mod}, {"callee": [mod]}, set(), {})
    ok(refs == [(mod, "new", "attr")],
       "collect_import_refs_scopes_guards_once: only the guarded branch suppresses the reference")


def t_collect_import_refs_skips_unbound_expressions():
    """Without a bound module alias no expression can add an attribute reference; imports still decide exports."""
    mod = "src/RimMandrake/rimflow/callee.py"
    source = ("from callee import stable\nvalues = [" + ",".join(["'irrelevant'"] * 1000) + "]\n"
              "def caller():\n    from callee import required\n    return stable(values)\n")
    visits = []
    children = VP.ast.iter_child_nodes

    def counted(node):
        visits.append(node)
        return children(node)

    with mock.patch.object(VP.ast, "iter_child_nodes", counted):
        imported, refs, gone = VP._collect_import_refs(
            "src/RimMandrake/rimflow/caller.py", source, {mod}, {"callee": [mod]}, set(), {})
    ok(imported == {mod} and refs == [(mod, "stable", "import"), (mod, "required", "import")] and not gone,
       "collect_import_refs_skips_unbound_expressions: direct and nested imports retain their required exports")
    ok(not visits, "collect_import_refs_skips_unbound_expressions: expression child walks=%d, expected 0" % len(visits))


def t_collect_import_refs_keeps_conditional_guards():
    """Keep the optional-module idiom used by control.py:3831 compatible after guard scoping."""
    mod = "src/RimMandrake/rimflow/callee.py"
    caller = "src/RimMandrake/rimflow/caller.py"
    for expression in ("M.new() if hasattr(M, 'new') else None",
                       "hasattr(M, 'new') and M.new()",
                       "not hasattr(M, 'new') or M.new()"):
        _, refs, _ = VP._collect_import_refs(caller, "import callee as M\n" + expression + "\n",
                                             {mod}, {"callee": [mod]}, set(), {})
        ok(refs == [], f"collect_import_refs_keeps_conditional_guards: {expression}: {refs}")


def t_pointer_code_paths_batches_tree_reads():
    """Recovery recognizes both pointer revisions without starting Git per path."""
    with tempfile.TemporaryDirectory(prefix="vp_pointer_batch_") as tmp:
        _, _, repo, root, land = make_fixture(tmp)
        paths = [f"src/RimMandrake/rimflow/tool_{i}.py" for i in range(8)]
        old = land({p: "value = 1\n" for p in paths}, "old pointer")
        new = land({p: "value = 2\n" for p in paths}, "new pointer")
        head = land({p: "value = 3\n" for p in paths}, "head")
        git(repo, "fetch", "-q", "origin")
        git(repo, "checkout", "-q", head)
        VP.write(new, root)
        VP._write_json(VP._overlay_path(repo), {"pointer": old})
        for i, p in enumerate(paths):
            write(os.path.join(repo, p), "value = 1\n" if i < 4 else "value = 2\n")
        absent = "src/RimMandrake/rimflow/absent.py"
        link = "src/RimMandrake/rimflow/link.py"
        os.symlink(os.path.join(repo, paths[0]), os.path.join(repo, link))
        with mock.patch.object(VP, "_git", wraps=VP._git) as calls:
            held = VP.pointer_code_paths(repo, paths + [absent, link, "README.md"], root)
        trees = sum(c.args[1] == "ls-tree" for c in calls.call_args_list)
        ok(held == set(paths) | {absent},
           "pointer_code_paths_batches_tree_reads: both pointers and held absence recognized, symlink and data excluded")
        ok(trees <= 2, f"pointer_code_paths_batches_tree_reads: ls-tree calls={trees}, expected <=2")
        write(os.path.join(repo, paths[0]), "value = 'hand'\n")
        ok(paths[0] not in VP.pointer_code_paths(repo, paths, root),
           "pointer_code_paths_batches_tree_reads: hand bytes are not recognized as verified")


def t_overlay_reuses_unchanged_restoration_check():
    """A restored snapshot already at target does not invalidate an identical pre-move import check."""
    with tempfile.TemporaryDirectory(prefix="vp_sig_") as tmp:
        _, _, repo, root, land = make_fixture(tmp)
        stay = "src/RimMandrake/rimflow/stay.py"
        restored = "src/RimMandrake/rimflow/restored.py"
        pointer = land({stay: "value = 1\n", restored: "value = 1\n"}, "pointer")
        middle = land({stay: "value = 2\n", restored: "value = 2\n"}, "both changed")
        head = land({restored: "value = 1\n"}, "upstream reverts restored path")
        git(repo, "fetch", "-q", "origin")
        git(repo, "checkout", "-q", head)
        VP.write(pointer, root)
        entry = {"mode": "100644", "p": VP._tree_entry(repo, pointer, restored)[1]}
        write(os.path.join(repo, restored), "value = 1\n")
        VP._write_json(VP._overlay_path(repo), {"pointer": pointer, "head": middle, "paths": {restored: entry}})
        ov = VP.plan_overlay(seat_sync.Git(repo), head, head, root)
        with mock.patch.object(VP, "check_overlay_imports", wraps=VP.check_overlay_imports) as checks:
            ov.check_or_refuse()
            quiet(ov.apply)
        ok(checks.call_count == 1,
           f"overlay_reuses_unchanged_restoration_check: import checks={checks.call_count}, expected 1")
        ok(read(os.path.join(repo, stay)) == "value = 1\n" and read(os.path.join(repo, restored)) == "value = 1\n"
           and VP.laid_paths(repo) == {stay},
           "overlay_reuses_unchanged_restoration_check: held bytes and restoration record preserved")
        # A caller edited after precheck changes the effective hand set and must be checked again.
        git(repo, "checkout", "-q", "--", stay)
        VP._write_json(VP._overlay_path(repo), {"pointer": pointer, "head": middle, "paths": {restored: entry}})
        ov = VP.plan_overlay(seat_sync.Git(repo), head, head, root)
        with mock.patch.object(VP, "check_overlay_imports", wraps=VP.check_overlay_imports) as checks:
            ov.check_or_refuse()
            write(os.path.join(repo, restored), "value = 'hand'\n")
            quiet(ov.apply)
        ok(checks.call_count == 2 and read(os.path.join(repo, restored)) == "value = 'hand'\n",
           "overlay_reuses_unchanged_restoration_check: new hand edit rechecked and preserved")


def main():
    t_overlay_imports_grep_reads_only_python_callers()
    t_collect_import_refs_skips_unbound_expressions()
    t_collect_import_refs_keeps_conditional_guards()
    t_overlay_reuses_unchanged_restoration_check()
    t_pointer_code_paths_batches_tree_reads()
    t_collect_import_refs_scopes_guards_once()
    t_overlay_imports_checks_relative_init()
    t_overlay_imports_checks_dotted_modules()
    t_overlay_imports_batches_blobs()
    t_park_hand_batches_tree_reads()
    t_new_file_held_out_of_overlay()
    t_verified_pointer_show_names_overlaid_paths()
    t_stale_clone_names_sync_cause()
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
