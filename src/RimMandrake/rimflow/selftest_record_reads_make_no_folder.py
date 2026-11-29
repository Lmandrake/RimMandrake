#!/usr/bin/env python3
"""selftest_record_reads_make_no_folder.py - a read of a detached run record makes no folder.

Page: design/specs/2026-11-28-record-reads-make-no-folder/boundary.md. Measured 2026-11-28 on Archmagi (a one-hour
audit-hook census, design/specs/2026-11-26-slow-actions/wsl_move.md): one dry pipeline tick called os.mkdir on the
Windows drive 3,983 times, all from detached_helper.runs_dir() under record_path(), one for each record it read; the
hour held about 654,000 such calls across the tick, the status page, the ticket lane and account-plan. Offline: a temp
state folder, an audit hook that counts os.mkdir.
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import detached_helper as DH  # noqa: E402

FAILS = []
MKDIRS = []
WATCH = []


def ok(cond, msg):
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        FAILS.append(msg)


def _hook(event, args):
    if event == "os.mkdir" and WATCH and args and isinstance(args[0], (str, bytes)) \
            and os.fsdecode(args[0]).startswith(WATCH[0]):
        MKDIRS.append(os.fsdecode(args[0]))


sys.addaudithook(_hook)


def _root():
    r = tempfile.mkdtemp(prefix="rec_reads_")
    WATCH[:] = [r]
    return r


def t_a_record_read_makes_no_folder():
    root = _root()
    try:
        DH.write_record({"unit": "rm-detached-x-1", "state": "running"}, root)
        del MKDIRS[:]
        got = [DH.read_record("rm-detached-x-1", root) for _ in range(50)]
        paths = {DH.record_path("rm-detached-y-%d" % i, root) for i in range(50)}
        ok(not MKDIRS, "a-record-read-makes-no-folder: 50 reads and 50 record paths made %d mkdir calls" % len(MKDIRS))
        ok(all(g and g.get("state") == "running" for g in got) and len(paths) == 50,
           "a-record-read-makes-no-folder: the reads still return the record, and each unit has its own path")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_write_lands_after_its_folder_is_gone():
    root = _root()
    try:
        DH.write_record({"unit": "rm-detached-x-1", "state": "running"}, root)
        shutil.rmtree(os.path.join(root, "detached"))
        DH.write_record({"unit": "rm-detached-x-1", "state": "done"}, root)
        ok((DH.read_record("rm-detached-x-1", root) or {}).get("state") == "done",
           "a-write-lands-after-its-folder-is-gone: a record written after the detached folder was removed lands")
        shutil.rmtree(os.path.join(root, "detached"))
        unit = DH.reserve_record({"seat": "BENCH", "item": "RIMMANDRAKE_X", "at": 1000, "state": "reserved"}, root)
        ok((DH.read_record(unit, root) or {}).get("state") == "reserved",
           "a-write-lands-after-its-folder-is-gone: a record reserved after the detached folder was removed lands")
        fresh = os.path.join(root, "other")
        ok(DH.runs_dir(fresh) == os.path.join(fresh, "detached") and os.path.isdir(os.path.join(fresh, "detached")),
           "a-write-lands-after-its-folder-is-gone: runs_dir of a state folder not seen before still makes its folder")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    t_a_record_read_makes_no_folder()
    t_a_write_lands_after_its_folder_is_gone()
    print("selftest_record_reads_make_no_folder: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
