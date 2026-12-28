#!/usr/bin/env python3
"""Tests of shared_append.py. Page: design/specs/2026-12-25-shared-append/boundary.md.

    python3 src/RimMandrake/Utils/selftest_shared_append.py

Four tests write to a scratch folder on the drive of the agent storage root, because only that drive (9p) loses records;
where the root is on another file system they still run, and the first line says so. The other tests need no drive."""
import fcntl
import json
import multiprocessing
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_append as S  # noqa: E402

MP = multiprocessing.get_context("fork")


def storage():
    r = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 and os.path.isdir(r.stdout.strip()) else tempfile.gettempdir()


ROOT = storage()
DRIVE = S.fs_type(os.stat(ROOT).st_dev)


def row(k, i):
    return json.dumps({"w": k, "i": i, "x": "y" * (i * 37 % 700)}) + "\n"


def write_rows(path, k, n):
    for i in range(n):
        S.append(path, row(k, i))


def read_on(path, stop):
    while not stop.is_set():
        try:
            with open(path, "rb") as f:
                f.read()
            os.stat(path)
        except OSError:
            pass


def rows(path):
    """-> (the set of (writer, number) that the file holds, how many lines do not parse)"""
    got, torn = [], 0
    with open(path, "rb") as f:
        for ln in f.read().split(b"\n"):
            try:
                if ln:
                    r = json.loads(ln)
                    got.append((r["w"], r["i"]))
            except (ValueError, TypeError):
                torn += 1
    return got, torn


class Case(unittest.TestCase):
    """One scratch folder: on the system's temp disk, or (`drive`) on the drive of the agent storage root."""

    def start(self, drive):
        where = os.path.join(ROOT, "scratch") if drive else None
        if drive:
            os.makedirs(where, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix="selftest_shared_append_", dir=where)
        self.addCleanup(shutil.rmtree, self.d, True)
        self.p = os.path.join(self.d, "f.jsonl")

    def many(self, start, writers, each):
        """`writers` at once write `each` rows while three programs read the file: every row is there, once."""
        stop = MP.Event()
        readers = [MP.Process(target=read_on, args=(self.p, stop)) for _ in range(3)]
        work = [start(target=write_rows, args=(self.p, k, each)) for k in range(writers)]
        for x in readers + work:
            x.start()
        for x in work:
            x.join()
        stop.set()
        for x in readers:
            x.join()
        got, torn = rows(self.p)
        expected = {(k, i) for k in range(writers) for i in range(each)}
        self.assertEqual(set(got), expected, "record keys")
        self.assertEqual((len(got), torn), (len(expected), 0), "lines and torn lines")

    def windows_drive(self):
        """The 9p path of the module on this disk: O_DIRECT is only the way past the kernel's copy, so it is 0 here."""
        for p in (mock.patch.object(S, "fs_type", lambda dev: "9p"), mock.patch.object(S, "O_DIRECT", 0)):
            p.start()
            self.addCleanup(p.stop)

    def kept_size(self, change):
        """The size that the kernel gives is not the real one."""
        real = os.fstat

        def fstat(fd):
            st = real(fd)
            return types.SimpleNamespace(st_size=change(st.st_size), st_dev=st.st_dev, st_ino=st.st_ino, st_mode=st.st_mode)
        return mock.patch.object(S.os, "fstat", fstat)


def t_no_record_is_lost_among_many_programs(self):
    self.many(MP.Process, 8, 60)


def t_no_record_is_lost_among_threads_of_one_program(self):
    self.many(threading.Thread, 6, 40)


def t_a_write_on_the_drive_passes_the_kernels_copy(self):
    if DRIVE != "9p":
        return
    seen, real = [], os.pwrite
    with mock.patch.object(S.os, "pwrite", lambda fd, part, at: seen.append(fcntl.fcntl(fd, fcntl.F_GETFL)) or real(fd, part, at)):
        S.append(self.p, row(1, 0))
    self.assertEqual([bool(x & os.O_DIRECT) for x in seen], [True])


def t_a_rewrite_loses_no_record_of_a_writer(self):
    """Six programs append while another takes the rows of writer 0 out again and again: every other row stays."""
    for i in range(30):
        S.append(self.p, row(0, i))
    work = [MP.Process(target=write_rows, args=(self.p, k, 40)) for k in range(1, 7)]
    for x in work:
        x.start()
    n = 0
    while n < 30 and any(x.is_alive() for x in work):
        def drop_zero(old):
            out = []
            for ln in old.split(b"\n"):
                if not ln:
                    continue
                r = json.loads(ln)
                if (r["w"], r["i"]) != (0, n):
                    out.append(ln + b"\n")
            return b"".join(out)
        n += S.rewrite(self.p, drop_zero)
    for x in work:
        x.join()
    self.assertEqual([x.exitcode for x in work], [0] * len(work), "every writer finished cleanly")
    got, torn = rows(self.p)
    self.assertGreater(n, 2, "rewrites during the appends")
    self.assertEqual((torn, len(got)), (0, len(set(got))))
    self.assertEqual(set(got), {(k, i) for k in range(1, 7) for i in range(40)} | {(0, i) for i in range(n, 30)})
    with open(self.p, "rb") as f:
        before = f.read()
    self.assertRaises(RuntimeError, S.rewrite, self.p, lambda old: (_ for _ in ()).throw(RuntimeError("boom")))
    with open(self.p, "rb") as f:
        self.assertEqual(f.read(), before, "a crash in change leaves the old file")
    with mock.patch.object(S.os, "write", side_effect=OSError("disk full")):
        self.assertRaises(OSError, S.rewrite, self.p, lambda old: b"new\n")
    with open(self.p, "rb") as f:
        self.assertEqual(f.read(), before, "a crash while writing leaves the old file")


def t_a_rewrite_waits_out_a_file_that_is_briefly_gone(self):
    """On 9p an open without O_CREAT, right after a replace, can say that there is no file (measured 2026-12-28)."""
    S.append(self.p, row(1, 0))
    real, gone = os.open, [3]

    def briefly(path, flags, *rest):
        if path == self.p and gone[0]:
            gone[0] -= 1
            raise FileNotFoundError(2, "No such file or directory", path)
        return real(path, flags, *rest)
    with mock.patch.object(S.os, "open", briefly):
        self.assertTrue(S.rewrite(self.p, lambda old: old + row(1, 1).encode()))
    self.assertEqual(rows(self.p), ([(1, 0), (1, 1)], 0))
    self.assertRaises(FileNotFoundError, S.rewrite, os.path.join(self.d, "none.jsonl"), lambda old: old)


def t_a_size_that_lags_covers_no_record(self):
    self.windows_drive()
    for i in range(5):
        S.append(self.p, row(1, i))
    for change in (lambda n: 0, lambda n: n - 40, lambda n: n + 500):
        with self.kept_size(change):
            S.append(self.p, row(2, len(rows(self.p)[0])))
    self.assertEqual(rows(self.p), ([(1, i) for i in range(5)] + [(2, 5), (2, 6), (2, 7)], 0))
    with open(self.p, "rb") as f:
        self.assertNotIn(b"\0", f.read())


def t_a_read_goes_to_the_real_end(self):
    self.windows_drive()
    S.append(self.p, row(1, 0) + row(1, 1))
    with self.kept_size(lambda n: 5):
        self.assertEqual(S.read(self.p).decode(), row(1, 0) + row(1, 1))


def t_torn_lines_are_counted_once_and_taken_out(self):
    with open(self.p, "wb") as f:
        f.write(row(1, 0).encode() + b'98}\n}\n127}\n\xff\n' + b"\0" * 9 + row(1, 1).encode() + row(1, 2).encode() + b'{"at wo')
    n, at, _start = S.torn_since(self.p)
    self.assertEqual((n, S.torn_since(self.p, at)), (5, (0, at, at)), "the last line has no end yet, so its writer may still work")
    S.append(self.p, row(1, 3))
    self.assertEqual(S.torn_since(self.p, at)[0], 1, "now it is torn")
    with open(self.p, "rb") as f:
        was = f.read()
    found, copy = S.drop_torn(self.p)
    self.assertEqual((len(found), rows(self.p)), (6, ([(1, 0), (1, 1), (1, 2), (1, 3)], 0)))
    with open(copy, "rb") as f:
        self.assertEqual(f.read(), was)
    self.assertEqual(S.torn_since(self.p, at), (0, os.path.getsize(self.p), 0), "a file that was written new is counted from its start")
    self.assertEqual((S.drop_torn(self.p), len(os.listdir(self.d))), (([], None), 2), "a clean file is left alone")


def t_the_command_line_adds_what_comes_in(self):
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shared_append.py")
    for text in ("\none —\n", "two\n"):
        subprocess.run([sys.executable, tool, "add", self.p], input=text.encode(), check=True)
    with open(self.p, encoding="utf-8") as f:
        self.assertEqual(f.read(), "\none —\ntwo\n")
    r = subprocess.run([sys.executable, tool, "torn", self.p], capture_output=True, text=True, check=True)
    self.assertTrue(r.stdout.startswith("2 torn line(s)"), r.stdout)


def t_a_torn_tail_stays_alone_on_its_line(self):
    for way in ("this disk", "9p"):
        if way == "9p":
            self.windows_drive()
        with open(self.p, "wb") as f:
            f.write(row(1, 0).encode() + b'{"half": ')
        S.append(self.p, row(1, 1))
        self.assertEqual(rows(self.p), ([(1, 0), (1, 1)], 1), way)
        with open(self.p, "ab") as f:
            f.write(b"half")
        S.append(self.p, "\nnoon: a line that brings its own line end\n")
        with open(self.p, "rb") as f:
            self.assertTrue(f.read().endswith(b"half\nnoon: a line that brings its own line end\n"), way)


def t_a_replaced_file_gets_the_record(self):
    S.append(self.p, row(1, 0))
    real, moved = S.fcntl.flock, []

    def flock(fd, how):
        real(fd, how)
        if not moved:                   # another program renames the file while this one waits for the lock
            moved.append(os.rename(self.p, self.p + ".1"))
            with open(self.p, "w", encoding="utf-8"):
                pass
    with mock.patch.object(S.fcntl, "flock", flock):
        S.append(self.p, row(1, 1))
    self.assertEqual((rows(self.p)[0], rows(self.p + ".1")[0]), ([(1, 1)], [(1, 0)]))


def t_a_write_that_is_cut_short_goes_on(self):
    write, pwrite, n = os.write, os.pwrite, 0
    for way in ("this disk", "9p"):
        if way == "9p":
            self.windows_drive()
        with mock.patch.object(S.os, "write", lambda fd, part: write(fd, bytes(part[:7]))), \
                mock.patch.object(S.os, "pwrite", lambda fd, part, at: pwrite(fd, bytes(part[:7]), at)):
            S.append(self.p, row(1, n))
        n += 1
        self.assertEqual(rows(self.p), ([(1, i) for i in range(n)], 0), way)
        with mock.patch.object(S.os, "write", lambda fd, part: 0), mock.patch.object(S.os, "pwrite", lambda fd, part, at: 0):
            self.assertRaises(OSError, S.append, self.p, row(1, 21))


def t_a_file_and_its_folder_are_made(self):
    p = os.path.join(self.d, "a", "b", "log.md")
    S.append(p, "\nnoon: one é\n")
    S.append(p, b"two\n", sync=True)
    S.append(p, "")
    with open(p, encoding="utf-8") as f:
        self.assertEqual(f.read(), "\nnoon: one é\ntwo\n")


def t_every_writer_of_the_conductor_log_goes_this_way(self):
    """No function that asks the log's guard about a file then opens that file itself to append."""
    top = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    own = re.compile(r"\.refuse_if_test\(([\w.]+)\)(?:(?!\ndef ).)*?open\(\1, [\"']a|open\((?:conductor_log\(\)|[\w.]*REAL_LOG), [\"']a|cat >>[^\n]*REAL_LOG",
                     re.S)
    bare, seen = [], 0
    for folder in ("rimflow", "Utils"):
        for name in sorted(os.listdir(os.path.join(top, folder))):
            if name.endswith(".py") and not name.startswith("selftest"):
                with open(os.path.join(top, folder, name), encoding="utf-8") as f:
                    text = f.read()
                seen += bool(re.search(r"(?:conductor_log_guard|CLG|conductor_guard\(\))\.append\(", text))
                bare += [name] if own.search(text) else []
    self.assertGreater(seen, 6, "the writers were found")
    self.assertEqual(bare, [])


def write_rolled(path, k, n, most):
    for i in range(n):
        S.append_rolled(path, row(k, i), most)


def both(path):
    """-> (the rows of `path` and `path.1`, the torn lines)"""
    got, torn = [], 0
    for part in S.parts(path):
        g, t = rows(part)
        got, torn = got + g, torn + t
    return got, torn


def t_a_roll_loses_no_row_of_many_programs(self):
    """The bound is passed once while eight programs write: `.1` and the file together hold every row."""
    writers, each = 8, 60
    total = sum(len(row(k, i)) for k in range(writers) for i in range(each))
    for turn in range(3):
        p = os.path.join(self.d, "r%d.jsonl" % turn)
        work = [MP.Process(target=write_rolled, args=(p, k, each, total * 6 // 10)) for k in range(writers)]
        for x in work:
            x.start()
        for x in work:
            x.join()
        got, torn = both(p)
        self.assertEqual((len(set(got)), len(got), torn), (writers * each, writers * each, 0), turn)
        self.assertTrue(os.path.exists(p + ".1"), "the bound was passed")
        self.assertIsNone(S.dropped_before(p), "one roll drops nothing")


def t_a_rolled_log_stays_bounded_and_names_what_it_dropped(self):
    start = 1_700_000_000
    for i in range(200):
        S.append_rolled(self.p, row(1, i), 2000)
        os.utime(self.p, (start + i, start + i))
    sizes = [os.path.getsize(x) for x in S.parts(self.p)]
    self.assertEqual(len(sizes), 2)
    self.assertLess(max(sizes), 2000 + 800, sizes)
    got = sorted(both(self.p)[0])
    self.assertEqual(got, [(1, i) for i in range(200 - len(got), 200)], "the newest rows, each once")
    self.assertEqual(S.parts(self.p), [self.p, self.p + ".1"], "the live file is read first: a roll in between repeats rows")
    newest_dropped = start + got[0][1] - 1
    self.assertEqual(S.dropped_before(self.p), time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(newest_dropped)))


def t_a_lock_that_a_dead_writer_left_does_not_stop_the_log(self):
    open(self.p + ".lock", "w").close()
    with mock.patch.object(S, "LOCK_STALE_S", 0.05):
        S.append_rolled(self.p, row(1, 0), 10 ** 6)
    self.assertEqual((rows(self.p)[0], os.path.exists(self.p + ".lock")), ([(1, 0)], False))


def t_a_lock_that_stays_held_costs_no_row(self):
    S.append(self.p, row(1, 0))
    open(self.p + ".lock", "w").close()
    with mock.patch.object(S, "LOCK_STALE_S", 60.0), mock.patch.object(S, "LOCK_WAIT_S", 0.05):
        S.append_rolled(self.p, row(1, 1), 10)
    self.assertEqual((rows(self.p)[0], os.path.exists(self.p + ".1"), os.path.exists(self.p + ".lock")),
                     ([(1, 0), (1, 1)], False, True), "appended, not rolled, and the other's lock is left")


def t_a_roll_that_the_system_refuses_costs_no_row(self):
    """Windows refuses to rename a file that another program holds open."""
    S.append_rolled(self.p, row(1, 0), 10)
    with mock.patch.object(S.os, "replace", side_effect=PermissionError("held open")):
        S.append_rolled(self.p, row(1, 1), 10)
    self.assertEqual(rows(self.p)[0], [(1, 0), (1, 1)])


def main():
    print("the drive of the agent storage root: %s, file system %s%s" % (
        ROOT, DRIVE or "unknown", "" if DRIVE == "9p" else ": UNMEASURED on a Windows drive, which is the one that loses records"))
    bad = 0
    for drive, f in ((True, t_no_record_is_lost_among_many_programs),
                     (True, t_no_record_is_lost_among_threads_of_one_program),
                     (True, t_a_write_on_the_drive_passes_the_kernels_copy),
                     (True, t_a_rewrite_loses_no_record_of_a_writer),
                     (False, t_a_rewrite_waits_out_a_file_that_is_briefly_gone),
                     (False, t_a_size_that_lags_covers_no_record),
                     (False, t_a_read_goes_to_the_real_end),
                     (False, t_torn_lines_are_counted_once_and_taken_out),
                     (False, t_the_command_line_adds_what_comes_in),
                     (False, t_a_torn_tail_stays_alone_on_its_line),
                     (False, t_a_replaced_file_gets_the_record),
                     (False, t_a_write_that_is_cut_short_goes_on),
                     (False, t_a_file_and_its_folder_are_made),
                     (False, t_every_writer_of_the_conductor_log_goes_this_way),
                     (True, t_a_roll_loses_no_row_of_many_programs),
                     (False, t_a_rolled_log_stays_bounded_and_names_what_it_dropped),
                     (False, t_a_lock_that_a_dead_writer_left_does_not_stop_the_log),
                     (False, t_a_lock_that_stays_held_costs_no_row),
                     (False, t_a_roll_that_the_system_refuses_costs_no_row)):
        c = Case()
        c.start(drive)
        try:
            f(c)
            print("PASS " + f.__name__)
        except Exception:  # noqa: BLE001
            bad += 1
            print("FAIL " + f.__name__ + "\n" + traceback.format_exc())
        finally:
            c.doCleanups()
    print("%d failed" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
