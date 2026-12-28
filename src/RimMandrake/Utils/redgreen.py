#!/usr/bin/env python3
"""redgreen.py - run one test on the parent commit, the working tree, and planted faults in one call.

Boundary page: design/specs/2026-11-23-one-test-call/boundary.md
Acceptance:    design/specs/2026-11-23-agent-work-to-code/acceptance/rank4_one_test_call_accept.py
Item:          RIMMANDRAKE_BUILD_ONE_TEST_CALL_PARENT_FIX_AND_FAULT

plant_and_run plants the fault and restores the tree, also after a signal (plant_record.py).

CLI:
    python3 src/RimMandrake/Utils/redgreen.py [--root DIR] [--parent REF] [--overlay PATH]...
        [--fault PATCH]... [--reads-build PATH]... [--deadline S] [--live-check] -- <command...>
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.abspath(os.path.join(HERE, "..", "rimflow"))
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import plant_record as PR  # noqa: E402

# what a game loads only from a build and a deploy, never from the tree (red_seen refuses an in-game check planted there)
GAME_LOADED_EXT = (".cs", ".csproj", ".xml", ".dll")


# budget: danger=a hung git apply holds red-seen with its fault planted; longest=1s (a one-file plant and its reverse,
# budget: the selftest fixtures, 2026-11-27)
GIT_APPLY_TIMEOUT_S = 60


def _patch_paths(root, patch):
    """-> (the repo-relative paths the patch touches, None) or (None, why); NUL-delimited, so no path is quoted."""
    r = subprocess.run(["git", "apply", "--numstat", "-z", patch], cwd=root, capture_output=True, timeout=60)  # budget: danger=a git apply that hangs; evidence=a hung git call on the Windows drive (2 s a status there); longest=1s (one measured run)
    if r.returncode != 0:
        return None, "the patch does not parse: %s" % (r.stderr.decode("utf-8", "replace").strip()
                                                       or "rc %s" % r.returncode)
    paths, recs = [], r.stdout.decode("utf-8", "surrogateescape").split("\0")
    i = 0
    while i < len(recs):
        rec = recs[i]
        if rec.count("\t") >= 2:
            name = rec.split("\t", 2)[2]
            if name:
                paths.append(name)
            else:                       # a rename: "added\tdeleted\t" then the old and new paths
                paths += [x for x in recs[i + 1:i + 3] if x]
                i += 2
        i += 1
    return (sorted(set(paths)), None) if paths else (None, "the patch touches no file")


def _snapshot(root, paths):
    out = {}
    for p in paths:
        fp = os.path.join(root, p)
        if os.path.isfile(fp):
            with open(fp, "rb") as fh:
                out[p] = fh.read()
        else:
            out[p] = None
    return out


def _snapshot_changes(root, before):
    """-> [(path, its bytes before)] for every snapshotted path whose bytes differ now."""
    now = _snapshot(root, list(before))
    return [(p, old) for p, old in before.items() if now[p] != old]


def _hold_signals():
    """SIGTERM and SIGHUP raise SystemExit(128 + n) until _release_signals; {} off the main thread (no handler can be set)."""
    import signal as _sig

    def _raise(n, _frame):
        raise SystemExit(128 + n)
    held = {}
    for s in (_sig.SIGTERM, _sig.SIGHUP):
        try:
            held[s] = _sig.signal(s, _raise)
        except (ValueError, OSError):
            pass
    return held


def _release_signals(held):
    import signal as _sig
    for s, h in held.items():
        try:
            _sig.signal(s, h)
        except (ValueError, OSError):
            pass


def plant_and_run(root, patch, run_fn, *, mod="", test_id="", watched=None, git_timeout_s=GIT_APPLY_TIMEOUT_S):
    """Plant a fault, run, restore.
    Records original bytes in `plant_record`, guards SIGTERM/SIGHUP, applies `patch`, executes `run_fn()`,
    reverses `patch` in `finally`, byte-restores any watched file that still differs, and clears `plant_record`.
    -> {"applied", "apply_err", "result", "restored_by_hand", "rev_rc", "paths", "patch_text"}."""
    abs_patch = os.path.abspath(patch)
    with open(abs_patch, encoding="utf-8", errors="replace") as fh:
        patch_text = fh.read()
    paths, perr = _patch_paths(root, abs_patch)
    if paths is None:
        return {"applied": False, "apply_err": perr, "result": None, "restored_by_hand": [],
                "rev_rc": None, "paths": None, "patch_text": patch_text}
    watch = sorted(set(watched or ()) | set(paths))
    before = _snapshot(root, watch)
    try:
        rec = PR.write(root, mod, test_id, patch_text, {p: before.get(p) for p in paths})
    except (OSError, PR.Unreadable) as e:
        return {"applied": False, "apply_err": "the plant record cannot be written before the plant: %s" % e,
                "result": None, "restored_by_hand": [], "rev_rc": None, "paths": paths, "patch_text": patch_text}
    held = _hold_signals()
    try:
        a = subprocess.run(["git", "apply", abs_patch], cwd=root, capture_output=True, text=True, timeout=git_timeout_s)
    except (OSError, subprocess.TimeoutExpired) as e:
        PR.clear(root, rec)
        _release_signals(held)
        return {"applied": False, "apply_err": "git apply could not run: %s" % e,
                "result": None, "restored_by_hand": [], "rev_rc": None, "paths": paths, "patch_text": patch_text}
    if a.returncode != 0:
        PR.clear(root, rec)
        _release_signals(held)
        return {"applied": False, "apply_err": "the fault does not apply: %s" % a.stderr.strip(),
                "result": None, "restored_by_hand": [], "rev_rc": None, "paths": paths, "patch_text": patch_text}
    rev_rc = None
    bad = []
    res = None
    try:
        res = run_fn()
    finally:
        try:
            rev = subprocess.run(["git", "apply", "-R", abs_patch], cwd=root, capture_output=True, text=True,
                                 timeout=git_timeout_s)
            rev_rc = rev.returncode
        except (OSError, subprocess.TimeoutExpired):
            rev_rc = -1
        for p, old in _snapshot_changes(root, before):  # not restored (the reverse, or the test's own writes): by hand
            fp = os.path.join(root, p)
            if old is None:
                if os.path.exists(fp):
                    os.remove(fp)
            else:
                os.makedirs(os.path.dirname(fp) or ".", exist_ok=True)
                with open(fp, "wb") as fh:
                    fh.write(old)
            bad.append(p)
        PR.clear(root, rec)     # every watched file holds its bytes from before: the plant is gone
        _release_signals(held)
    return {"applied": True, "apply_err": "", "result": res, "restored_by_hand": bad,
            "rev_rc": rev_rc, "paths": paths, "patch_text": patch_text}


# budget: danger=a hung test holds the caller and leaves a planted fault in the tree; evidence=rank4_one_test_call_accept.py contract deadline_s=600; longest=5s (single offline Python selftest run, 2026-12-18)
DEFAULT_DEADLINE_S = 600
# budget: danger=a hung git rev-parse or git archive blocks redgreen; evidence=local git export in tests and repo; longest=5s (local repo export)
GIT_TIMEOUT_S = 120
MAX_FAIL_LINES = 40
FAIL_LINE_RX = re.compile(
    r"\b(?:FAIL|FAILED|ERROR|RED|AssertionError|Traceback|Exception)\b|Error:|assert\b",
    re.IGNORECASE,
)


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_builds(tree_dir, reads_build):
    """Map each declared built file path to its SHA-256 hex digest in `tree_dir`, or 'absent'."""
    out = {}
    for rel in reads_build or ():
        target = rel if os.path.isabs(rel) else os.path.join(tree_dir, rel)
        if os.path.isfile(target):
            try:
                out[rel] = _sha256_file(target)
            except OSError:
                out[rel] = "absent"
        else:
            out[rel] = "absent"
    return out


def _extract_failing_lines(stdout, stderr, verdict):
    if verdict == "green":
        return []
    combined = [ln.rstrip("\r\n") for ln in ((stdout or "") + "\n" + (stderr or "")).splitlines() if ln.strip()]
    if not combined:
        return []
    hits = [ln for ln in combined if FAIL_LINE_RX.search(ln)]
    if hits:
        return hits[:MAX_FAIL_LINES]
    return combined[-min(10, MAX_FAIL_LINES):]


def _run_leg(tree_dir, tree_label, command, reads_build, deadline_s):
    """Execute `command` in `tree_dir` with PYTHONDONTWRITEBYTECODE=1 and classify exit code strictly."""
    builds = _read_builds(tree_dir, reads_build)
    absent = [p for p, h in builds.items() if h == "absent"]
    if absent:
        return {
            "verdict": "could_not_look",
            "rc": None,
            "tree": tree_label,
            "build": builds,
            "lines": [],
            "why": "absent build file(s): %s" % ", ".join(absent),
        }

    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    argv = list(command) if isinstance(command, (list, tuple)) else [command]
    try:
        proc = subprocess.run(
            argv,
            cwd=tree_dir,
            capture_output=True,
            text=True,
            timeout=deadline_s,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        out_s = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err_s = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return {
            "verdict": "could_not_look",
            "rc": None,
            "tree": tree_label,
            "build": builds,
            "lines": _extract_failing_lines(out_s, err_s, "could_not_look"),
            "why": "hung: test timed out after %gs" % deadline_s,
        }
    except OSError as exc:
        return {
            "verdict": "could_not_look",
            "rc": None,
            "tree": tree_label,
            "build": builds,
            "lines": [],
            "why": "could not start command: %s" % exc,
        }

    rc = proc.returncode
    if rc == 0:
        verdict = "green"
        why = "exit 0"
    elif rc == 1:
        verdict = "red"
        why = "exit 1"
    else:
        verdict = "could_not_look"
        why = "non-verdict exit %d (only exit 1 is red and exit 0 is green)" % rc
    return {
        "verdict": verdict,
        "rc": rc,
        "tree": tree_label,
        "build": builds,
        "lines": _extract_failing_lines(proc.stdout, proc.stderr, verdict),
        "why": why,
    }


def _export_parent(root, parent_sha, dest_dir):
    """Export `parent_sha` cleanly into `dest_dir` via a temporary index (zero RAM tar buffering, never touches root's index)."""
    idx_fd, tmp_idx = tempfile.mkstemp(prefix="redgreen_idx_")
    os.close(idx_fd)
    os.remove(tmp_idx)  # git read-tree creates a fresh index file cleanly when absent
    env = dict(os.environ, GIT_INDEX_FILE=tmp_idx)
    prefix = dest_dir.rstrip(os.sep) + os.sep
    try:
        rt = subprocess.run(
            ["git", "-C", root, "read-tree", parent_sha],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_S,
            env=env,
        )
        if rt.returncode != 0:
            raise RuntimeError(rt.stderr.strip() or ("git read-tree rc %d" % rt.returncode))
        co = subprocess.run(
            ["git", "-C", root, "checkout-index", "-a", "-f", "--prefix=" + prefix],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_S,
            env=env,
        )
        if co.returncode != 0:
            raise RuntimeError(co.stderr.strip() or ("git checkout-index rc %d" % co.returncode))
    finally:
        if os.path.exists(tmp_idx):
            os.remove(tmp_idx)


def _apply_overlay(root, dest_dir, overlay):
    """Copy repo-relative `overlay` files from `root` onto `dest_dir`."""
    missing = []
    for rel in overlay or ():
        src = os.path.join(root, rel)
        if not os.path.isfile(src):
            missing.append(rel)
            continue
        dst = os.path.join(dest_dir, rel)
        os.makedirs(os.path.dirname(dst) or dest_dir, exist_ok=True)
        shutil.copy2(src, dst)
    return missing


def _run_work_snapshot(root, tree_label, command, reads_build, deadline_s, patch=None):
    """Run a work or fault leg against a private copy of the caller's files."""
    with tempfile.TemporaryDirectory(prefix="redgreen_work_") as tree:
        try:
            shutil.copytree(root, tree, symlinks=True, dirs_exist_ok=True,
                            ignore=lambda directory, names: {".git"} if directory == root else ())
        except (OSError, shutil.Error) as exc:
            return {"verdict": "could_not_look", "rc": None, "tree": tree_label,
                    "build": _read_builds(root, reads_build), "lines": [],
                    "why": "could not copy working tree: %s" % exc}
        if patch is None:
            return _run_leg(tree, tree_label, command, reads_build, deadline_s)
        planted = plant_and_run(tree, patch, lambda: _run_leg(tree, tree_label, command, reads_build, deadline_s),
                                mod="redgreen", test_id=os.path.basename(patch))
        if planted["applied"]:
            return planted["result"]
        return {"verdict": "could_not_look", "rc": None, "tree": tree_label,
                "build": _read_builds(tree, reads_build), "lines": [], "why": planted["apply_err"]}


def redgreen(root, command, parent="HEAD", overlay=(), faults=(), reads_build=(), deadline_s=DEFAULT_DEADLINE_S, live_check=False):
    """Run `command` on `parent` (clean export + `overlay`), on `root` (work), and on each patch in `faults`.
    Returns {"answer", "why", "parent": leg, "work": leg, "faults": [leg + "patch"]}."""
    abs_root = os.path.abspath(root)
    builds_list = tuple(reads_build or ())
    overlay_list = tuple(overlay or ())
    faults_list = tuple(faults or ())

    # 0. Check for leftover plant record from a prior SIGKILL before touching the tree.
    pl = PR.check(abs_root)
    if pl["state"] in PR.STOPS:
        empty_leg = {
            "verdict": "could_not_look",
            "rc": None,
            "tree": "work:%s" % abs_root,
            "build": _read_builds(abs_root, builds_list),
            "lines": [],
            "why": pl["line"],
        }
        return {
            "answer": "COULD_NOT_LOOK",
            "why": pl["line"],
            "parent": dict(empty_leg, tree="parent:%s" % parent),
            "work": empty_leg,
            "faults": [],
        }

    # 1. Resolve parent commit SHA.
    try:
        rp = subprocess.run(
            ["git", "-C", abs_root, "rev-parse", parent],
            capture_output=True,
            text=True,
            timeout=GIT_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        rp = None
        parent_err = "git rev-parse failed: %s" % exc
    else:
        parent_err = "" if rp.returncode == 0 else (rp.stderr.strip() or "cannot resolve parent %r" % parent)

    if rp is None or rp.returncode != 0:
        parent_leg = {
            "verdict": "could_not_look",
            "rc": None,
            "tree": "parent:%s" % parent,
            "build": {p: "absent" for p in builds_list},
            "lines": [],
            "why": parent_err,
        }
    else:
        parent_sha = rp.stdout.strip()
        parent_label = "parent:%s" % parent_sha
        with tempfile.TemporaryDirectory(prefix="redgreen_parent_") as tmp_parent:
            try:
                _export_parent(abs_root, parent_sha, tmp_parent)
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
                parent_leg = {
                    "verdict": "could_not_look",
                    "rc": None,
                    "tree": parent_label,
                    "build": {p: "absent" for p in builds_list},
                    "lines": [],
                    "why": "could not export parent %s: %s" % (parent_sha[:10], exc),
                }
            else:
                missing_ov = _apply_overlay(abs_root, tmp_parent, overlay_list)
                if missing_ov:
                    parent_leg = {
                        "verdict": "could_not_look",
                        "rc": None,
                        "tree": parent_label,
                        "build": _read_builds(tmp_parent, builds_list),
                        "lines": [],
                        "why": "overlay path(s) missing in working tree: %s" % ", ".join(missing_ov),
                    }
                else:
                    parent_leg = _run_leg(tmp_parent, parent_label, command, builds_list, deadline_s)

    # 2. Run on working tree.
    work_label = "work:%s" % abs_root
    work_leg = _run_work_snapshot(abs_root, work_label, command, builds_list, deadline_s)

    # 3. Run each planted fault on the working tree with plant_and_run.
    fault_legs = []
    for patch_path in faults_list:
        if not patch_path or not os.path.isfile(patch_path):
            fault_legs.append({
                "patch": patch_path,
                "verdict": "could_not_look",
                "rc": None,
                "tree": "fault:%s" % patch_path,
                "build": _read_builds(abs_root, builds_list),
                "lines": [],
                "why": "fault patch file not found: %s" % patch_path,
            })
            continue
        if live_check:
            paths, perr = _patch_paths(abs_root, os.path.abspath(patch_path))
            unloaded = [p for p in (paths or ()) if os.path.splitext(p)[1].lower() in GAME_LOADED_EXT]
            if perr or unloaded:
                fault_legs.append({
                    "patch": patch_path,
                    "verdict": "could_not_look",
                    "rc": None,
                    "tree": "fault:%s" % patch_path,
                    "build": _read_builds(abs_root, builds_list),
                    "lines": [],
                    "why": perr or ("live check refuses fault touching game-loaded files: %s" % ", ".join(unloaded)),
                })
                continue

        leg = _run_work_snapshot(abs_root, "fault:%s" % os.path.basename(patch_path),
                                 command, builds_list, deadline_s, patch=os.path.abspath(patch_path))
        fault_legs.append(dict(leg, patch=patch_path))

    # 4. Compute overall answer and why.
    cnl_reasons = []
    if parent_leg["verdict"] == "could_not_look":
        cnl_reasons.append("parent: %s" % parent_leg["why"])
    if work_leg["verdict"] == "could_not_look":
        cnl_reasons.append("work: %s" % work_leg["why"])
    for fl in fault_legs:
        if fl["verdict"] == "could_not_look":
            cnl_reasons.append("fault %s: %s" % (os.path.basename(str(fl.get("patch") or "")), fl["why"]))

    if cnl_reasons:
        ans = "COULD_NOT_LOOK"
        why = "; ".join(cnl_reasons)
    elif parent_leg["verdict"] == "green":
        ans = "GREEN_ON_PARENT"
        why = "test passed on parent %s (did not see the fault)" % parent_leg["tree"]
    elif work_leg["verdict"] == "red":
        ans = "RED_ON_WORK"
        why = "test failed on working tree (rc %s)" % work_leg["rc"]
    elif any(fl["verdict"] == "green" for fl in fault_legs):
        green_faults = [os.path.basename(str(fl["patch"])) for fl in fault_legs if fl["verdict"] == "green"]
        ans = "GREEN_ON_FAULT"
        why = "planted fault stayed green (proves nothing): %s" % ", ".join(green_faults)
    else:
        ans = "RED_THEN_GREEN"
        why = "red on %s, green on work%s" % (
            parent_leg["tree"],
            ", caught %d fault(s)" % len(fault_legs) if fault_legs else "",
        )

    return {
        "answer": ans,
        "why": why,
        "parent": parent_leg,
        "work": work_leg,
        "faults": fault_legs,
    }


def _format_leg(name, leg):
    builds = " ".join("%s=%s" % (k, v[:12] if v != "absent" else "absent") for k, v in sorted((leg.get("build") or {}).items()))
    lines = ["  %-8s verdict=%-14s rc=%-4s tree=%s%s (%s)" % (
        name,
        leg["verdict"],
        leg["rc"],
        leg["tree"],
        (" build=[" + builds + "]") if builds else "",
        leg["why"],
    )]
    for ln in leg.get("lines") or ():
        lines.append("    | %s" % ln)
    return "\n".join(lines)


def build_parser():
    """-> the parser of the command (brief_commands.py fills each detached brief's redgreen line from it)."""
    ap = argparse.ArgumentParser(description="Run one test on parent, working tree, and planted faults.")
    ap.add_argument("--root", default=os.getcwd())
    ap.add_argument("--parent", default="HEAD")
    ap.add_argument("--overlay", action="append", default=[])
    ap.add_argument("--fault", action="append", default=[])
    ap.add_argument("--reads-build", action="append", default=[])
    ap.add_argument("--deadline", type=float, default=DEFAULT_DEADLINE_S)
    ap.add_argument("--live-check", action="store_true")
    ap.add_argument("command", nargs=argparse.REMAINDER)
    return ap


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    cmd = list(args.command)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        ap.error("provide the test command after --")
    res = redgreen(
        args.root,
        cmd,
        parent=args.parent,
        overlay=args.overlay,
        faults=args.fault,
        reads_build=args.reads_build,
        deadline_s=args.deadline,
        live_check=args.live_check,
    )
    print("%s: %s" % (res["answer"], res["why"]))
    print(_format_leg("parent", res["parent"]))
    print(_format_leg("work", res["work"]))
    for idx, fl in enumerate(res["faults"], start=1):
        print(_format_leg("fault#%d" % idx, fl))
    if res["answer"] == "RED_THEN_GREEN":
        return 0
    if res["answer"] == "COULD_NOT_LOOK":
        return 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
