#!/usr/bin/env python3
"""selftest_maturation_read_cache.py: the tick's and page's shared file reads hold only what a slow drive costs, so the
tick's memory does not grow with the files of every clone it ever read (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG).

The instance, Archmagi 2026-12-05 1:30 AM PST: maturation-file-reads-v1.json held 5,268 entries (37 MB on the Windows
drive): 2,292 of them (31 MB) parsed copies of ext4 files, mostly test tables of helper and tree-check clones, 556 of
them for files already gone. Every tick loaded the whole file (82 MB of the dry tick's 432 MB traced peak), held it to
its end, and wrote it back to the Windows drive.

Cases (page: design/specs/2026-12-05-read-cache-slow-drive-only/boundary.md):
  cache-holds-no-fast-drive-file      a read of a file on a fast drive is not stored, so the cache file does not grow
                                       with the number of such files (10 files and 100 files leave the same cache).
  cache-reuses-slow-drive-reads       a second reading of an unchanged slow-drive file opens nothing (the cache's own
                                       promise, kept).
  cache-drops-gone-files              an entry whose file is gone is not written back.
  slow-reads-the-mount-table          slow() is True for a path on a 9p or drvfs mount (the longest mount point that
                                       holds it), False for ext4 or tmpfs, and False when the table cannot be read.

    python3 src/RimMandrake/rimflow/selftest_maturation_read_cache.py
"""
import contextlib
import json
import os
import sys
import tempfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maturation_read_cache as RC     # noqa: E402

FAILS = []


def ok(cond, what):
    print("  %s %s" % ("PASS" if cond else "FAIL", what))
    if not cond:
        FAILS.append(what)


def _files(d, n):
    paths = []
    for i in range(n):
        p = os.path.join(d, "rec%04d.json" % i)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"unit": "u%d" % i, "rows": ["x" * 200] * 20}, f)
        paths.append(p)
    return paths


def _cache_after(n, slow=None):
    """-> (entries, bytes) of the cache file after one reading of n fresh files."""
    with tempfile.TemporaryDirectory() as d:
        state, recs = os.path.join(d, "state"), os.path.join(d, "recs")
        os.makedirs(state)
        os.makedirs(recs)
        paths = _files(recs, n)
        env = mock.patch.dict(os.environ, {"RM_DISPATCHER_STATE": state})
        with env, (mock.patch.object(RC, "slow", slow) if slow else contextlib.nullcontext()):
            with RC.reading():
                for p in paths:
                    RC.read_json(p)
        cache = os.path.join(state, "maturation-file-reads-v1.json")
        if not os.path.exists(cache):
            return 0, 0
        with open(cache, encoding="utf-8") as f:
            return len(json.load(f)), os.path.getsize(cache)


def t_cache_holds_no_fast_drive_file():
    few, many = _cache_after(10), _cache_after(100)
    ok(few == many, "cache_holds_no_fast_drive_file: 10 and 100 fast-drive files leave the same cache (%r vs %r)"
       % (few, many))
    ok(many[0] == 0, "cache_holds_no_fast_drive_file: no fast-drive file is stored (%d entries)" % many[0])


def t_cache_reuses_slow_drive_reads():
    with tempfile.TemporaryDirectory() as d:
        state, recs = os.path.join(d, "state"), os.path.join(d, "recs")
        os.makedirs(state)
        os.makedirs(recs)
        paths = _files(recs, 5)
        with mock.patch.dict(os.environ, {"RM_DISPATCHER_STATE": state}), \
                mock.patch.object(RC, "slow", lambda p: True):
            with RC.reading():
                first = [RC.read_json(p) for p in paths]
            opened = []
            real = open

            def counting(path, *a, **k):
                if isinstance(path, str) and path.startswith(recs):
                    opened.append(path)
                return real(path, *a, **k)
            with mock.patch("builtins.open", side_effect=counting), RC.reading():
                again = [RC.read_json(p) for p in paths]
        ok(again == first, "cache_reuses_slow_drive_reads: the cached values equal the files")
        ok(opened == [], "cache_reuses_slow_drive_reads: an unchanged slow-drive file is not opened again (%d)"
           % len(opened))


def t_cache_drops_gone_files():
    with tempfile.TemporaryDirectory() as d:
        state, recs = os.path.join(d, "state"), os.path.join(d, "recs")
        os.makedirs(state)
        os.makedirs(recs)
        keep, gone = _files(recs, 2)
        cache = os.path.join(state, "maturation-file-reads-v1.json")
        with mock.patch.dict(os.environ, {"RM_DISPATCHER_STATE": state}), \
                mock.patch.object(RC, "slow", lambda p: True):
            with RC.reading():
                RC.read_json(keep)
                RC.read_json(gone)
            os.unlink(gone)
            os.utime(keep, None)        # a changed file: the next reading stores it again, so the cache is written
            with open(keep, "a", encoding="utf-8") as f:
                f.write(" ")
            with RC.reading():
                RC.read_json(keep)
        with open(cache, encoding="utf-8") as f:
            keys = list(json.load(f))
        ok(not any(gone in k for k in keys), "cache_drops_gone_files: the gone file's entry is not written back (%r)"
           % keys)
        ok(any(keep in k for k in keys), "cache_drops_gone_files: the live file's entry stays")


def t_slow_reads_the_mount_table():
    table = ("/dev/sdd / ext4 rw 0 0\n"
             "C:\\134 /mnt/c 9p rw,aname=drvfs 0 0\n"
             "D:\\134 /mnt/d 9p rw,aname=drvfs 0 0\n"
             "tmpfs /mnt/d/ram tmpfs rw 0 0\n"
             "drvfs /mnt/e drvfs rw 0 0\n"
             "v9fs /mnt/f v9fs rw 0 0\n"
             "drive /mnt/Équipe\\040Partagée 9p rw 0 0\n")
    reads = lambda: table      # noqa: E731
    ok(RC.slow("/mnt/d/ClaudeWork/x.json", reads) is True, "slow_reads_the_mount_table: a 9p path is slow")
    ok(RC.slow("/mnt/e/x.json", reads) is True, "slow_reads_the_mount_table: a drvfs path is slow")
    ok(RC.slow("/mnt/f/x.json", reads) is True, "slow_reads_the_mount_table: a v9fs path is slow")
    ok(RC.slow("/mnt/Équipe Partagée/x.json", reads) is True,
       "slow_reads_the_mount_table: an escaped space preserves the rest of the mount point")
    ok(RC.slow("/home/mandrake/rm/x.json", reads) is False, "slow_reads_the_mount_table: an ext4 path is fast")
    ok(RC.slow("/mnt/d/ram/x.json", reads) is False,
       "slow_reads_the_mount_table: the longest mount point decides (tmpfs under /mnt/d)")
    ok(RC.slow("/mnt/dx/x.json", reads) is False,
       "slow_reads_the_mount_table: /mnt/dx is not under /mnt/d")

    def blind():
        raise OSError("no /proc/mounts")
    ok(RC.slow("/mnt/d/x.json", blind) is False,
       "slow_reads_the_mount_table: an unreadable table caches nothing (a cache is optional)")


def main():
    for t in (t_cache_holds_no_fast_drive_file, t_cache_reuses_slow_drive_reads, t_cache_drops_gone_files,
              t_slow_reads_the_mount_table):
        try:
            t()
        except Exception as e:      # noqa: BLE001  a case that raises is a FAIL with its cause, never a crash
            ok(False, "%s raised %s: %s" % (t.__name__[2:], type(e).__name__, e))
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
