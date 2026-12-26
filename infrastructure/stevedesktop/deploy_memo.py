#!/usr/bin/env python3
"""deploy_memo.py - skip the deploy plan and the attest hashing when nothing changed since the lane's previous job.

RIMMANDRAKE_TESTQ_DEPLOY_MEMO_SKIP_UNCHANGED. A job's fixed cost is deploy (the plan alone ~42 s with no drift) + attest (sha256 of
every file of every deployed mod) before the load. Of the 73 jobs since 2026-11-06 that deployed mods, 28 followed a job
on the same lane that had deployed the same mods from the same source: 3477 of 9363 s (37%) of deploy+attest was repeat.

The memo is ONE file (TESTQ_HOME/deploy_memo.json), the last job's entry:
  key  - mods deployed (after composed-folding), the git tree id of each mod's source directory at the job's source_sha
         (the whole fold for a composed target), the blob ids of deploy_custom_mods.py and src/DEPLOY_HOLD.txt, and prune=True;
  sig  - a signature of the GAME's copy: every file's (relative path, size, mtime_ns) under each deployed mod folder;
  mods - the attest record (dll_sha256, defs_sha256, files) the previous attest computed from those very files.
A hit needs the key AND the signature equal. Anything else - a different mod, a commit that touched a mod's source, a
file in the game folder written, added or removed by anyone (the game, a hand edit, another deploy) - is a miss, and the
job deploys and attests exactly as before. The companion DLL check is not memoised (it is cheap and has its own verdict).
Off unless TESTQ_DEPLOY_MEMO=1 or the lane's TESTQ_HOME has a deploy_memo.on file; TESTQ_DEPLOY_MEMO=0, or neither, behaves as the code did before this module.
"""
import errno
import hashlib
import json
import os
import stat
import subprocess
import time

DEPLOY_TOOL = "src/RimMandrake/Utils/deploy_custom_mods.py"
DEPLOY_HOLD = "src/DEPLOY_HOLD.txt"
# HARNESS_REPAIR_CAUSE_78CDF8FD: WSL2 9p drvfs transient ENOMEM schedule (matches worker.ENOMEM_WAITS / deploy_listing).
ENOMEM_WAITS = (0.5, 1, 2, 4, 8)


def _retry_enomem(fn, *args, **kwargs):
    """Run one drvfs file/directory operation, waiting out transient ENOMEM; persistent ENOMEM or other errors raise."""
    for wait in ENOMEM_WAITS + (None,):
        try:
            return fn(*args, **kwargs)
        except OSError as e:
            if e.errno != errno.ENOMEM or wait is None:
                raise
            time.sleep(wait)


def _scandir_list(path):
    with os.scandir(path) as it:
        return list(it)


def _walk_topdown(root):
    """Top-down walk matching os.walk(root) sorted order, retrying transient drvfs ENOMEM; raises on persistent error."""
    stack = [root]
    while stack:
        dp = stack.pop()
        entries = _retry_enomem(_scandir_list, dp)
        dn, recurse, fn = [], [], []
        for e in entries:
            if _retry_enomem(e.is_dir):
                dn.append(e.name)
                if not _retry_enomem(e.is_symlink):
                    recurse.append(e.name)
            else:
                fn.append(e.name)
        dn.sort()
        recurse.sort()
        fn.sort()
        yield dp, dn, fn
        for name in reversed(recurse):
            stack.append(os.path.join(dp, name))


def enabled(env=None, home=None):
    """TESTQ_DEPLOY_MEMO=1 turns it on, =0 off; unset: on only while the lane has a `deploy_memo.on` file in its
    TESTQ_HOME (a lane switch that outlives the ssh sessions the worker is started from; delete the file to stop)."""
    v = (os.environ if env is None else env).get("TESTQ_DEPLOY_MEMO")
    if v in ("0", "1"):
        return v == "1"
    if not home:
        return False
    try:
        return stat.S_ISREG(_retry_enomem(os.stat, os.path.join(home, "deploy_memo.on")).st_mode)
    except OSError:
        return False


def _git(clone, *a):
    r = subprocess.run(["git", "-C", clone] + list(a), capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def _source_dirs(name, S, src_root):
    """-> repo-relative paths whose content decides what deploying `name` writes, or None when unknown."""
    known, folded, composed = S.deploy_catalog(src_root)
    if name in composed or name in folded:
        out = ["src/RimMandrake/Biomes.compose.json"]
        for t in S._SRC_TIERS:
            for src in sorted(folded):
                if os.path.isdir(os.path.join(src_root, t, src)):
                    out.append("src/%s/%s" % (t, src))
        return out
    for t in S._SRC_TIERS:
        if os.path.isdir(os.path.join(src_root, t, name)):
            return ["src/%s/%s" % (t, name)]
    return None


def key_for(S, clone, sha, mods, src_root):
    """-> a JSON-able key, or None when any piece cannot be read (a memo must never guess)."""
    _, folded, _c = S.deploy_catalog(src_root)
    names = sorted({folded.get(m, m) for m in mods})
    trees = {}
    for m in names:
        dirs = _source_dirs(m, S, src_root)
        if not dirs:
            return None
        for d in dirs:
            t = _git(clone, "rev-parse", "%s:%s" % (sha, d))
            if not t:
                return None
            trees[d] = t
    tool = _git(clone, "rev-parse", "%s:%s" % (sha, DEPLOY_TOOL))
    if not tool:
        return None
    hold_line = _git(clone, "ls-tree", sha, "--", DEPLOY_HOLD)
    if hold_line is None:
        return None
    parts = hold_line.split()
    if hold_line and len(parts) < 3:
        return None
    hold = parts[2] if hold_line else ""
    return {"mods": names, "trees": trees, "deploy_tool": tool, "deploy_hold": hold, "prune": True}


def game_sig(mods_dir, names):
    """-> sha256 over (rel path, size, mtime_ns) of every file under each mod folder; None when a folder is absent
    or any directory/file cannot be read after ENOMEM retries (never returns a partial-tree signature)."""
    h = hashlib.sha256()
    for m in sorted(names):
        root = os.path.join(mods_dir, m)
        try:
            st_root = _retry_enomem(os.stat, root)
        except OSError:
            return None
        if not stat.S_ISDIR(st_root.st_mode):
            return None
        h.update(b"\0mod\0" + m.encode())
        try:
            for dp, _dn, fn in _walk_topdown(root):
                for f in fn:
                    full = os.path.join(dp, f)
                    st = _retry_enomem(os.stat, full)
                    h.update(("%s\0%d\0%d\n" % (os.path.relpath(full, root).replace(os.sep, "/"), st.st_size,
                                                st.st_mtime_ns)).encode())
        except OSError:
            return None
    return h.hexdigest()


def load(path):
    def _read():
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    try:
        m = _retry_enomem(_read)
        return m if isinstance(m, dict) else None
    except (OSError, ValueError):
        return None


def save(path, key, sig, dep_mods, job_id=None):
    payload = json.dumps({"key": key, "sig": sig, "mods": dep_mods, "job": job_id})
    tmp = path + ".tmp"

    def _write():
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp, path)

    _retry_enomem(_write)


def lookup(path, key, sig):
    """-> (attest mods record, previous job id) on a hit, else None."""
    m = load(path)
    if key is None or sig is None or not m or m.get("key") != key or m.get("sig") != sig or not m.get("mods"):
        return None
    return m["mods"], m.get("job")


def forget(path):
    try:
        os.remove(path)
    except OSError:
        pass
