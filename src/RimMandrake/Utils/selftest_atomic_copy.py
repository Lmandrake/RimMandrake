#!/usr/bin/env python3
"""selftest_atomic_copy.py -- offline selftest for atomic_copy.py.

Verifies the module's core promises:
1. Exact copy + metadata preservation (copystat) + no stray .tmp.* files on success.
2. Short-write resilience: partial os.write() returns never silently truncate dst to a prefix.
3. Cleanup on failure at EVERY stage (missing src, copystat error, os.replace error):
   no stray .tmp.* file is left behind and an existing dst stays intact.
4. Per-call unique temp naming even when time.time_ns() returns the same timestamp.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atomic_copy as ac  # noqa: E402

FAILS = []
CHECKED = [0]


def check(label, cond, detail=""):
    CHECKED[0] += 1
    if cond:
        print("  ok   %s" % label)
    else:
        print("  FAIL %s%s" % (label, ("  -- " + str(detail)) if detail else ""))
        FAILS.append(label)


def _strays(directory):
    return [n for n in os.listdir(directory) if ".tmp." in n]


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        src = os.path.join(td, "src.xml")
        dst = os.path.join(td, "dst.xml")
        payload = b"<ModsConfigData>" + (b"0123456789abcdef" * 200) + b"</ModsConfigData>\n"
        with open(src, "wb") as f:
            f.write(payload)
        old_mtime = 1_700_000_000
        os.utime(src, (old_mtime, old_mtime))

        # 1. Happy path
        ret = ac.atomic_copy(src, dst)
        check("happy path returns dst", ret == dst, ret)
        check("happy path copies exact bytes", open(dst, "rb").read() == payload)
        check("happy path preserves mtime via copystat",
              abs(os.stat(dst).st_mtime - old_mtime) < 2, os.stat(dst).st_mtime)
        check("happy path leaves no stray tmp files", not _strays(td), _strays(td))

        # 2. Short-write resilience (POSIX os.write may return < len(buf))
        dst_short = os.path.join(td, "short.xml")
        real_write = os.write
        calls = [0]

        def short_write(fd, data):
            calls[0] += 1
            return real_write(fd, data[:13])

        os.write = short_write
        try:
            ac.atomic_copy(src, dst_short)
        finally:
            os.write = real_write
        got = open(dst_short, "rb").read()
        check("short os.write() loops until all bytes are written (no silent prefix truncation)",
              got == payload and calls[0] > 1,
              f"got {len(got)} of {len(payload)} bytes in {calls[0]} calls")

        # 3. Missing src leaves no stray tmp and keeps existing dst intact
        orig_dst = b"KEEP_ME_INTACT"
        with open(dst, "wb") as f:
            f.write(orig_dst)
        raised = False
        try:
            ac.atomic_copy(os.path.join(td, "missing.xml"), dst)
        except FileNotFoundError:
            raised = True
        check("missing src raises FileNotFoundError, preserves dst, leaves no stray tmp",
              raised and open(dst, "rb").read() == orig_dst and not _strays(td),
              (_strays(td), open(dst, "rb").read()))

        # 4. os.replace failure (dst is a directory) leaves NO stray tmp
        dir_dst = os.path.join(td, "as_dir")
        os.mkdir(dir_dst)
        raised = False
        try:
            ac.atomic_copy(src, dir_dst)
        except OSError:
            raised = True
        strays_after_replace = _strays(td)
        check("os.replace failure raises OSError and unlinks stray tmp",
              raised and not strays_after_replace, strays_after_replace)
        for s in strays_after_replace:
            os.unlink(os.path.join(td, s))

        # 5. shutil.copystat failure leaves NO stray tmp and keeps existing dst intact
        real_copystat = shutil.copystat

        def fail_copystat(s, d):
            raise PermissionError("simulated copystat refusal")

        shutil.copystat = fail_copystat
        raised = False
        try:
            ac.atomic_copy(src, dst)
        except PermissionError:
            raised = True
        finally:
            shutil.copystat = real_copystat
        strays_after_stat = _strays(td)
        check("copystat failure raises, preserves dst, and unlinks stray tmp",
              raised and open(dst, "rb").read() == orig_dst and not strays_after_stat,
              strays_after_stat)
        for s in strays_after_stat:
            os.unlink(os.path.join(td, s))

        real_close = os.close
        closed = []

        def close_reports_delayed_io_error(fd):
            closed.append(fd)
            real_close(fd)
            raise OSError("close reported a delayed write error")

        os.close = close_reports_delayed_io_error
        try:
            ac.atomic_copy(src, dst)
        except OSError as exc:
            delayed = str(exc)
        else:
            delayed = ""
        finally:
            os.close = real_close
        check("close error preserves dst and unlinks temp without a second close",
              len(closed) == 1 and "delayed write error" in delayed and not _strays(td)
              and open(dst, "rb").read() == orig_dst,
              (len(closed), delayed, _strays(td)))
        for stray in _strays(td):
            os.unlink(os.path.join(td, stray))

        # 6. Same-nanosecond timestamp collision does not fail with FileExistsError
        dst_col = os.path.join(td, "collide.xml")
        real_time_ns = time.time_ns
        time.time_ns = lambda: 123456789
        pre_existing = "%s.tmp.%d.%d" % (dst_col, os.getpid(), 123456789)
        with open(pre_existing, "wb") as f:
            f.write(b"other_thread")
        try:
            ac.atomic_copy(src, dst_col)
            ok_col = open(dst_col, "rb").read() == payload
        except FileExistsError as exc:
            ok_col = False
            detail_col = repr(exc)
        else:
            detail_col = ""
        finally:
            time.time_ns = real_time_ns
            if os.path.exists(pre_existing):
                os.unlink(pre_existing)
        check("same-nanosecond temp collision does not fail with FileExistsError",
              ok_col, detail_col)

        # 7. Native Windows compatibility: works with fcntl=None and passes O_BINARY when present
        dst_win = os.path.join(td, "win.xml")
        real_fcntl = ac.fcntl
        real_open = os.open
        had_obinary = hasattr(os, "O_BINARY")
        real_obinary = getattr(os, "O_BINARY", None)
        seen_flags = []
        FAKE_OBINARY = real_obinary if had_obinary else 0x8000

        def spy_open(path, flags, mode=0o777):
            seen_flags.append(flags)
            # strip the fake bit on POSIX before delegating to the real os.open
            pass_flags = flags if had_obinary else (flags & ~FAKE_OBINARY)
            return real_open(path, pass_flags, mode)

        ac.fcntl = None
        if not had_obinary:
            os.O_BINARY = FAKE_OBINARY
        os.open = spy_open
        try:
            ac.atomic_copy(src, dst_win)
            win_ok = (open(dst_win, "rb").read() == payload and not _strays(td)
                      and bool(seen_flags) and bool(seen_flags[0] & FAKE_OBINARY))
            win_detail = (seen_flags, _strays(td))
        except Exception as exc:
            win_ok = False
            win_detail = repr(exc)
        finally:
            ac.fcntl = real_fcntl
            os.open = real_open
            if not had_obinary and hasattr(os, "O_BINARY"):
                delattr(os, "O_BINARY")
        check("atomic_copy works without fcntl and passes O_BINARY when defined (native Windows python.exe)",
              win_ok, win_detail)

    print("\n%d assertion(s) checked, %d failed" % (CHECKED[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
