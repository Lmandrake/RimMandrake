#!/usr/bin/env python3
"""mirror.py writes only what a move of origin/main changed, and once a day looks at every file.

Danger: a `checkout -f` of the whole tree looks at each of the export's 96,000 files over the Windows mount, 60 s of
processor time a sync, for the few that changed (Archmagi, 2026-12-27). A delta that leaves the export different from
origin/main is worse: agents read the export as main. Git only, in a temp folder; no live mirror is read."""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
TMP = tempfile.mkdtemp(prefix="selftest_mirror_delta_")
ORIGIN, TARGET = os.path.join(TMP, "origin"), os.path.join(TMP, "export")
os.environ.update(MIRROR_GIT_DIR=os.path.join(TMP, "mirror.git"), MIRROR_LOCK=os.path.join(TMP, "lock"),
                  MIRROR_TARGET=TARGET, MIRROR_ORIGIN=ORIGIN)
import mirror as M  # noqa: E402

FAILS = []


def check(ok, what, seen=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", what, "" if ok else "  -- %s" % (seen,)))
    if not ok:
        FAILS.append(what)


def g(*a):
    return subprocess.run(["git", "-C", ORIGIN, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True,
                          capture_output=True, text=True).stdout.strip()


def put(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def land(msg):
    g("add", "-A")
    g("commit", "-q", "-m", msg)


def export():
    out = {}
    for at, _dirs, files in os.walk(TARGET):
        for n in files:
            p = os.path.join(at, n)
            with open(p, encoding="utf-8") as f:
                out[os.path.relpath(p, TARGET)] = f.read()
    return {k: v for k, v in out.items() if k not in (M.HEAD_FILE, M.STALE)}


def main_tree():
    names = [n for n in g("ls-tree", "-r", "-z", "--name-only", "main").split("\0") if n]
    return {n: subprocess.run(["git", "-C", ORIGIN, "show", "main:" + n], check=True, capture_output=True,
                              text=True).stdout for n in names}


def full_looks(fn):
    """-> (what fn returned, the number of whole-tree checkouts it made)"""
    real, calls = M.git, []

    def spy(*a, **k):
        if a[0] == "checkout" and "--detach" in a:
            calls.append(a)
        return real(*a, **k)
    M.git = spy
    try:
        return fn(), len(calls)
    finally:
        M.git = real


def t_a_sync_writes_only_what_changed():
    rc, n = full_looks(lambda: M.sync(TARGET, create=True))
    check(rc == 0 and n == 1 and export() == main_tree(), "the first sync writes the whole tree", (rc, n))
    put(TARGET, "kept.txt", "a hand's edit")
    put(ORIGIN, "a b [1].txt", "changed\n")
    put(ORIGIN, "new/deep/é.txt", "new\n")
    os.remove(os.path.join(ORIGIN, "gone", "x.txt"))
    g("mv", "case.txt", "Case.txt")
    shutil.rmtree(os.path.join(ORIGIN, "folder"))
    put(ORIGIN, "folder", "a file now\n")
    os.remove(os.path.join(ORIGIN, "file"))
    put(ORIGIN, "file/now", "a folder now\n")
    land("two")
    rc, n = full_looks(lambda: M.sync(TARGET))
    want = dict(main_tree(), **{"kept.txt": "a hand's edit"})
    check(rc == 0 and n == 0 and export() == want, "a sync writes, moves and deletes what changed, and looks at no other file",
          (rc, n, {k for k in set(want) ^ set(export())}))
    check(not os.path.exists(os.path.join(TARGET, "gone")), "a folder that the change left empty goes")
    check(M.git("rev-parse", "HEAD") == g("rev-parse", "main") and M.status(TARGET) == 0, "HEAD and MIRROR_HEAD name the new commit")
    check(M.git("diff", "--cached", "--name-only", M.REF, target=TARGET) == "", "the index holds the new tree")


def t_a_whole_look_comes_back_each_day_and_when_the_delta_cannot_be_trusted():
    put(TARGET, "kept.txt", "a hand's edit while main is idle")
    os.utime(M.full_mark(TARGET), (1, 1))
    rc, n = full_looks(lambda: M.sync(TARGET))
    check(rc == 0 and n == 1 and export() == main_tree(), "after FULL_EVERY_S a sync repairs a hand's edit even when main is unchanged", (rc, n))
    put(ORIGIN, "a b [1].txt", "once more\n")
    land("four")
    M.stamp(TARGET, M.STALE, "the last sync failed\n")
    rc, n = full_looks(lambda: M.sync(TARGET))
    check(rc == 0 and n == 1 and export() == main_tree(), "after a failed sync the next one looks at every file", (rc, n))
    put(ORIGIN, ".gitattributes", "*.txt text eol=lf\n")
    land("five")
    rc, n = full_looks(lambda: M.sync(TARGET))
    check(rc == 0 and n == 1, "a change of .gitattributes, which can change any file's bytes, looks at every file", (rc, n))


def main():
    try:
        os.makedirs(ORIGIN)
        g("init", "-q", "-b", "main")
        for n in ("kept.txt", "a b [1].txt", "gone/x.txt", "case.txt", "folder/one", "folder/two", "file"):
            put(ORIGIN, n, n + "\n")
        land("one")
        t_a_sync_writes_only_what_changed()
        t_a_whole_look_comes_back_each_day_and_when_the_delta_cannot_be_trusted()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("FAILED %d" % len(FAILS) if FAILS else "selftest_mirror_delta: OK")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
