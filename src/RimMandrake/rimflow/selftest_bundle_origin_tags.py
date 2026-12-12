#!/usr/bin/env python3
"""run_store.bundle_clone leaves out commits that origin holds under a tag.

Danger guarded: a pool clone holds origin's refs/tags/archive/* tags. Their commits are on origin as tags but on no
remote branch, so `rev-list --tags --not --remotes` counted them as "work no remote had". Each returned clone then wrote
them into commits.bundle (469 MB, SteveDesktop bundle 20261212T165914Z-RIMMANDRAKE_READY_THE_FLOWWORKS_0_2_0_REWALK_FOR_HIM.det;
133 such bundles over 300 MB = 61 GB there, 15 on Archmagi), and the ledger note said the run "left work no remote had".

Cases (red on the old code: 1 and 2 return a bundle):
  1. the only extra commits are an origin-held tag's -> no bundle at all.
  2. the same, plus an ignored file -> a bundle with ignored.tar and no commits.bundle; inspect_bundle reads empty.
  3. a commit that only the clone has (a branch) is still bundled, tag commits stay out of it.
  4. a tag that only the clone has is still bundled.
  5. a local tag with origin's name but another commit is still bundled.
  6. origin unreadable (remote url broken) -> bundled as before (never lose work to be tidy).
Offline: temporary git repos only; never reads or writes live state.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, ".."))
for _p in (HERE, SRC, os.path.join(SRC, "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
os.environ["RM_UNDER_SELFTEST"] = "1"

import run_store as RS  # noqa: E402


def _git(cwd, *args):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd, check=True,
                       capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    return r.stdout.strip()


def _commit(repo, name, text):
    with open(os.path.join(repo, name), "w") as f:
        f.write(text)
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", text)
    return _git(repo, "rev-parse", "HEAD")


def _clone(tmp, name):
    """origin: main plus tag archive/old on a commit that is on no branch (as origin's archive tags are)."""
    origin = os.path.join(tmp, name + "_origin")
    os.makedirs(origin)
    _git(origin, "init", "-q", "-b", "main")
    _commit(origin, "README", "init\n")
    _git(origin, "checkout", "-q", "--detach")
    _commit(origin, "archived.txt", "archived\n" * 2000)
    _git(origin, "tag", "archive/old")
    _git(origin, "tag", "-a", "-m", "annotated", "archive/note")
    _git(origin, "checkout", "-q", "main")
    c = os.path.join(tmp, "clones", name)
    _git(tmp, "clone", "-q", origin, c)
    _git(c, "fetch", "-q", "origin", "refs/tags/*:refs/tags/*")
    assert _git(c, "tag", "-l", "archive/*").split() == ["archive/note", "archive/old"]
    return c


def _heads(bundle):
    cb = os.path.join(bundle, "commits.bundle")
    if not os.path.exists(cb):
        return None
    out = subprocess.run(["git", "bundle", "list-heads", cb], capture_output=True, text=True, timeout=60).stdout
    return sorted(l.split()[1] for l in out.splitlines() if l.strip())


def main():
    tmp = tempfile.mkdtemp(prefix="rm-bundle-origin-tags-")
    fails = []
    try:
        store = RS.Effects(RS.rules(), RS.Store(os.path.join(tmp, "pool")))

        c = _clone(tmp, "tagonly")
        out = store.bundle_clone("ITEM_TAGONLY", c)
        if out is not None:
            fails.append("1: origin's own tags made a bundle: %s %s" % (sorted(os.listdir(out)), _heads(out)))

        c = _clone(tmp, "ignored")
        with open(os.path.join(c, "scratch.out"), "w") as f:
            f.write("x")
        _git(c, "config", "core.excludesFile", os.path.join(tmp, "ex"))
        with open(os.path.join(tmp, "ex"), "w") as f:
            f.write("*.out\n")
        out = store.bundle_clone("ITEM_IGNORED", c)
        if not out:
            fails.append("2: an ignored file made no bundle")
        else:
            if os.path.exists(os.path.join(out, "commits.bundle")):
                fails.append("2: commits.bundle written for origin's tags: %s" % _heads(out))
            info = RS.inspect_bundle(out)
            if info["status"] != "empty" or not info["ignored_only"]:
                fails.append("2: inspect_bundle read %s (%s), want empty, ignored only" % (info["status"], info["why"]))

        c = _clone(tmp, "branch")
        archived = _git(c, "rev-parse", "refs/tags/archive/old")
        receiver = os.path.join(tmp, "branch_receiver")
        _git(tmp, "clone", "-q", "--no-local", "--no-tags", _git(c, "remote", "get-url", "origin"), receiver)
        mine = _commit(c, "mine.txt", "only here\n")
        _git(c, "checkout", "-q", "-b", "work")
        out = store.bundle_clone("ITEM_BRANCH", c)
        if not out:
            fails.append("3: a commit only the clone has was not bundled")
        else:
            heads = _heads(out) or []
            if not any(h in ("HEAD", "refs/heads/work", "refs/heads/main") for h in heads):
                fails.append("3: commits.bundle heads %s hold no branch" % heads)
            if any(h.startswith("refs/tags/archive/") for h in heads):
                fails.append("3: commits.bundle still carries origin's tags: %s" % heads)
            if RS.inspect_bundle(out)["status"] != "unlanded":
                fails.append("3: inspect_bundle must read unlanded")
            bundle = os.path.join(out, "commits.bundle")
            _git(receiver, "bundle", "unbundle", bundle)
            objects = _git(receiver, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
            if mine not in objects:
                fails.append("3: commits.bundle does not hold the clone's own commit")
            if archived in objects:
                fails.append("3: commits.bundle packs origin's archived commit")

        c = _clone(tmp, "mytag")
        _commit(c, "tagged.txt", "tagged\n")
        _git(c, "tag", "mine/only")
        _git(c, "reset", "-q", "--hard", "origin/main")    # the commit is now reachable from the clone's tag alone
        out = store.bundle_clone("ITEM_MYTAG", c)
        if not out:
            fails.append("4: a tag only the clone has was not bundled")
        else:
            heads = _heads(out) or []
            if "refs/tags/mine/only" not in heads:
                fails.append("4: commits.bundle heads %s lack refs/tags/mine/only" % heads)

        c = _clone(tmp, "moved")
        _commit(c, "moved.txt", "moved\n")
        _git(c, "tag", "-f", "archive/old")        # same name as origin's tag, another commit
        _git(c, "reset", "-q", "--hard", "origin/main")
        out = store.bundle_clone("ITEM_MOVED", c)
        if not out or "refs/tags/archive/old" not in (_heads(out) or []):
            fails.append("5: a moved tag with origin's name was dropped: %s" % (_heads(out) if out else None))

        c = _clone(tmp, "blind")
        _git(c, "remote", "set-url", "origin", os.path.join(tmp, "no_such_origin"))
        out = store.bundle_clone("ITEM_BLIND", c)
        if not out or not _heads(out):
            fails.append("6: origin unreadable must bundle as before, got %s" % out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for f in fails:
        print("FAIL", f)
    print("%s selftest_bundle_origin_tags (%d fail)" % ("FAIL" if fails else "PASS", len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
