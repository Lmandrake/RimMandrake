#!/usr/bin/env python3
"""run_store.bundle_clone writes a clone's untracked files once when none of them is pool noise.

Danger guarded: real_untracked.tar used to be a second tar of the same files as untracked.tar whenever no untracked
path was under POOL_NOISE, so the cap check counted the work twice. A finished run's clone with 2.4 GB of untracked walk
captures then read as 4.8 GB, over BUNDLE_MAX (3 GB): rm-clone-return.service kept the clone and failed every hour
(clone RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_TWO_RUN_TWO.det, incident timers-20261210222334, run store journal
bundle_failed 2026-12-10T21:50Z and 22:51Z). real.patch already shares diff.patch's bytes by a hard link; the tar does
the same now.

Red on the planted fault: with the second tar restored, case 1 raises "over the bundle cap"; without cleanup on
failure, case 3 reports a half bundle; without the non-empty guard on the hard link, case 4 fails with
FileNotFoundError.
Offline: temporary git repos only; never reads or writes live state.
"""
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, ".."))
for _p in (HERE, SRC, os.path.join(SRC, "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ["RM_UNDER_SELFTEST"] = "1"

import run_store as RS  # noqa: E402


def _git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd, check=True,
                   capture_output=True, stdin=subprocess.DEVNULL, timeout=60)


def _clone(tmp, name):
    origin = os.path.join(tmp, name + "_origin")
    os.makedirs(origin)
    _git(origin, "init", "-q", "-b", "main")
    with open(os.path.join(origin, "README"), "w") as f:
        f.write("x\n")
    _git(origin, "add", "README")
    _git(origin, "commit", "-q", "-m", "init")
    c = os.path.join(tmp, "clones", name)
    _git(tmp, "clone", "-q", origin, c)
    return c


def _put(c, rel, n):
    p = os.path.join(c, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(os.urandom(n))     # incompressible, like a PNG capture


def _members(tar):
    with tarfile.open(tar) as tf:
        return sorted(m.name for m in tf.getmembers() if not m.isdir())


def main():
    tmp = tempfile.mkdtemp(prefix="rm-bundle-untracked-once-")
    saved = RS.BUNDLE_MAX
    fails = []
    try:
        store = RS.Effects(RS.rules(), RS.Store(os.path.join(tmp, "pool")))

        # 1. Untracked work only, none of it noise: one copy fits the cap, two would not.
        RS.BUNDLE_MAX = 200 * 1000
        c = _clone(tmp, "plain")
        _put(c, "design/evidence/walk/station_01.png", 120 * 1000)
        try:
            out = store.bundle_clone("ITEM_PLAIN", c)
        except RuntimeError as e:
            fails.append("1: untracked work under the cap once was refused: %s" % e)
            out = None
        if out:
            a, b = (os.path.join(out, x) for x in ("untracked.tar", "real_untracked.tar"))
            if not (os.path.isfile(a) and os.path.isfile(b)):
                fails.append("1: both tars must exist (restore and orphan_bundles read real_untracked.tar): %s"
                             % sorted(os.listdir(out)))
            elif not os.path.samefile(a, b):
                fails.append("1: real_untracked.tar is a second copy, not untracked.tar's bytes")
            elif _members(b) != ["design/evidence/walk/station_01.png"]:
                fails.append("1: real_untracked.tar members %s" % _members(b))
            if RS.bundle_bytes(out) > RS.BUNDLE_MAX:
                fails.append("1: bundle_bytes %d over the cap" % RS.bundle_bytes(out))

        # 2. Noise beside real work: real_untracked.tar still leaves the noise out (two different tars).
        RS.BUNDLE_MAX = saved
        c = _clone(tmp, "noisy")
        _put(c, "src/new_tool.py", 100)
        _put(c, "conversations/talk.jsonl", 100)
        out = store.bundle_clone("ITEM_NOISY", c)
        a, b = (os.path.join(out, x) for x in ("untracked.tar", "real_untracked.tar"))
        if os.path.samefile(a, b):
            fails.append("2: a noisy clone's real_untracked.tar must not be untracked.tar")
        if _members(b) != ["src/new_tool.py"]:
            fails.append("2: real_untracked.tar members %s, want only src/new_tool.py" % _members(b))
        if _members(a) != ["conversations/talk.jsonl", "src/new_tool.py"]:
            fails.append("2: untracked.tar members %s" % _members(a))

        # 3. Untracked work over the cap even once is still refused, and leaves no half bundle.
        RS.BUNDLE_MAX = 50 * 1000
        c = _clone(tmp, "big")
        _put(c, "design/evidence/big.png", 120 * 1000)
        bundles_dir = os.path.join(tmp, "pool", "store", "orphans", "bundles")
        before = set(os.listdir(bundles_dir)) if os.path.isdir(bundles_dir) else set()
        try:
            store.bundle_clone("ITEM_BIG", c)
            fails.append("3: work over the cap once was bundled")
        except RuntimeError as e:
            if "over the bundle cap" not in str(e):
                fails.append("3: wrong refusal: %s" % e)
        after = set(os.listdir(bundles_dir)) if os.path.isdir(bundles_dir) else set()
        if after != before:
            fails.append("3: refused bundle left half bundle(s) behind: %s" % sorted(after - before))

        # 4. Tracked edit only, no untracked files (untracked == real_untracked == []): no tar created, no crash.
        RS.BUNDLE_MAX = saved
        c = _clone(tmp, "tracked")
        with open(os.path.join(c, "README"), "a") as f:
            f.write("edited\n")
        try:
            out = store.bundle_clone("ITEM_TRACKED", c)
        except Exception as e:  # noqa: BLE001
            fails.append("4: tracked-only clone failed to bundle: %r" % (e,))
        else:
            if not out:
                fails.append("4: tracked-only edit returned no bundle")
            else:
                tars = [x for x in ("untracked.tar", "real_untracked.tar") if os.path.exists(os.path.join(out, x))]
                if tars:
                    fails.append("4: tracked-only clone wrote unexpected tar(s): %s" % tars)
    finally:
        RS.BUNDLE_MAX = saved
        shutil.rmtree(tmp, ignore_errors=True)
    for f in fails:
        print("FAIL", f)
    print("%s selftest_bundle_untracked_once (%d fail)" % ("FAIL" if fails else "PASS", len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
