#!/usr/bin/env python3
"""shared_append.py: append whole records to a file that several programs append to, and lose none.

Page: design/specs/2026-12-25-shared-append/boundary.md. Tests: selftest_shared_append.py.

A Windows drive in WSL (/mnt/d, file system 9p) has no atomic O_APPEND. The kernel takes the end of the file from a size
that it keeps itself, so two writers can both write at the same place: the second record covers the first. Measured on
2026-12-25 (measure_loss.py in the page's folder): 8 programs that wrote 1200 records lost 909. A lock around the write is
not enough: a program that only READS the file at that moment can set the kept size back, and then 1200 records under a lock
lost 10 to 15. So on 9p this module holds the lock, asks Windows itself where the file ends (a read past the kept size, with
O_DIRECT, which passes the kernel's copy), and writes at that place.

    import shared_append
    shared_append.append(path, json.dumps(row) + "\\n")      # one record or several, each with its line end
    shared_append.append_rolled(path, record, max_bytes)     # a log with a bound: `path` and `path.1`
    python3 src/RimMandrake/Utils/shared_append.py add|torn|drop-torn <file>
"""
import argparse
import json
import os
import random
import sys
import time

try:
    import fcntl
except ImportError:                     # Windows Python: see append()
    fcntl = None

O_DIRECT = getattr(os, "O_DIRECT", 0)     # the way past the copy of the file that the kernel keeps
BLOCK = 1 << 18                         # one read
_FS = {}                                # st_dev -> file system type
# One lock file that stays the same this long is taken away; it ends no work.
# budget: danger=a writer that died holding a rolled log's lock stops its roll and slows each record; evidence=a holder writes one record; longest=0.182s (mean time of a record with 8 writers on /mnt/d, 2026-12-28)
LOCK_STALE_S = 5.0
# Past this wait the record is appended without the lock; it ends no work.
# budget: danger=a program held back by its own log; evidence=it must outlast LOCK_STALE_S; longest=0.182s (mean time of a record with 8 writers on /mnt/d, 2026-12-28)
LOCK_WAIT_S = 10.0


def fs_type(st_dev):
    """The file system type of a device number, or "" when /proc does not name it."""
    if st_dev not in _FS:
        kind = ""
        try:
            with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
                for line in f:
                    left, _, right = line.partition(" - ")
                    if left.split()[2] == "%d:%d" % (os.major(st_dev), os.minor(st_dev)):
                        kind = right.split()[0]
        except (OSError, IndexError):
            pass
        _FS[st_dev] = kind
    return _FS[st_dev]


def _read_from(fd, at):
    """Every byte of the file from `at` on, read from the file itself."""
    parts = []
    while True:
        got = os.pread(fd, BLOCK, at)
        if not got:
            return b"".join(parts)
        parts.append(got)
        at += len(got)


def _end(fd):
    """(where the file ends, its last byte): the size the kernel keeps is only the first guess."""
    at = max(0, os.fstat(fd).st_size - 1)
    tail = _read_from(fd, at)
    if not tail and at:                 # the kept size lies past the real end: look from the start of the file
        at, tail = 0, _read_from(fd, 0)
    return at + len(tail), tail[-1:]


def _open_locked(path, flags):
    """The file now at `path`, open under its exclusive lock: a file that was replaced while we waited is opened again."""
    missing = 0
    while True:
        try:
            fd = os.open(path, flags, 0o644)
        except FileNotFoundError:
            # on 9p, os.replace(tmp, path) can briefly make an open, with or without O_CREAT, return ENOENT;
            # budget: danger=an infinite spin on a broken mount (a real 9p replace finishes in milliseconds)
            if missing >= 50 or not os.path.isdir(os.path.dirname(os.path.abspath(path))):
                raise
            missing += 1
            time.sleep(0.01)
            continue
        missing = 0
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            st = os.fstat(fd)
            try:
                now = os.stat(path)
            except FileNotFoundError:
                now = None
            if now is not None and (now.st_dev, now.st_ino) == (st.st_dev, st.st_ino):
                return fd, st
        except BaseException:
            os.close(fd)
            raise
        os.close(fd)


def _past_the_copy(fd, st):
    """On 9p, make this open file read and write past the kernel's copy (and drop O_APPEND). -> is it 9p"""
    if fs_type(st.st_dev) != "9p":
        return False
    fcntl.fcntl(fd, fcntl.F_SETFL, O_DIRECT)
    return True


def append(path, data, sync=False):
    """Append `data` (str or bytes: whole records, each with its line end) to `path`; make the file and its folder when they
    are absent. A record never joins the torn tail of an earlier one: a missing line end is added first. `sync`: on the disk
    before the return. The lock is on the file itself, so a caller must not hold an flock on `path` (a `.lock` file beside
    it is free). It raises OSError when the record was not written whole."""
    path = os.fspath(path)
    data = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    if not data:
        return
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    if fcntl is None:                   # Windows Python has no flock: one plain append, as before this module
        with open(path, "ab") as f:
            f.write(data)
        return
    fd, st = _open_locked(path, os.O_RDWR | os.O_CREAT | os.O_APPEND)
    try:
        on_9p = _past_the_copy(fd, st)
        end, last = _end(fd)
        if last not in (b"", b"\n") and data[:1] != b"\n":
            data = b"\n" + data
        # elsewhere O_APPEND puts the record at the end, also beside a writer that takes no lock
        _write_all(data, (lambda part, at: os.pwrite(fd, part, at)) if on_9p else (lambda part, _at: os.write(fd, part)), end)
        if sync:
            os.fsync(fd)
    finally:
        os.close(fd)                    # closing drops the lock


def _write_all(data, write, at):
    left = memoryview(data)
    while left:
        n = write(left, at)
        if n <= 0:
            raise OSError("short write (%d of %d bytes left)" % (n, len(left)))
        left, at = left[n:], at + n


def read(path, at=0):
    """The bytes of the file from `at` on, up to its real end. A reader that decides something from the file reads it here:
    the ordinary read stops at the size that the kernel keeps, which can lag behind the last records."""
    if fcntl is None:
        with open(path, "rb") as f:
            f.seek(at)
            return f.read()
    fd = os.open(path, os.O_RDONLY)
    try:
        _past_the_copy(fd, os.fstat(fd))
        return _read_from(fd, at)
    finally:
        os.close(fd)


def rewrite(path, change):
    """Put change(all bytes of the file) in the place of the file, under the same lock as append(), so no record that
    arrives meanwhile is lost: its writer waits, sees another file at `path` and appends to that one. The new file takes the
    place in one step. None or the same bytes from `change` leaves the file alone. -> was it changed"""
    fd, st = _open_locked(path, os.O_RDWR)
    try:
        _past_the_copy(fd, st)
        old = _read_from(fd, 0)
        new = change(old)
        if new is None or new == old:
            return False
        tmp = "%s.rewrite.%d" % (path, os.getpid())
        out = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, st.st_mode & 0o777)
        try:
            _write_all(new, lambda part, _at: os.write(out, part), 0)
            os.fsync(out)
        finally:
            os.close(out)
        os.replace(tmp, path)
        return True
    finally:
        os.close(fd)


def _take(lock):
    """Make the lock file, which Windows Python and Linux both honour (flock does not cross from one to the other). -> held"""
    begin = time.monotonic()
    seen, since = None, begin
    while True:
        try:
            os.close(os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644))
            return True
        except (FileExistsError, PermissionError):     # PermissionError: Windows, the last holder's file is still going away
            pass
        except OSError:
            return False
        try:
            stamp = os.stat(lock).st_mtime_ns
        except OSError:
            stamp = None
        now = time.monotonic()
        if stamp != seen:                              # another holder since the last look. No clock of the file is read:
            seen, since = stamp, now                   # the Windows and the Linux clock can differ
        elif now - since > LOCK_STALE_S:
            if stamp is None:                          # no lock file and none can be made: the folder refuses
                return False
            try:
                os.remove(lock)
            except OSError:
                pass
            seen = None
        if now - begin > LOCK_WAIT_S:
            return False
        time.sleep(random.uniform(0.001, 0.005))


def _release(lock):
    for _ in range(100):                               # Windows refuses while another program looks at the file
        try:
            os.remove(lock)
            return
        except FileNotFoundError:
            return
        except OSError:
            time.sleep(0.002)


def _past(path, at):
    """Is there a byte at `at`? The file is read: the size that the kernel keeps can be of the file before the last roll."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    try:
        if fcntl is not None:
            _past_the_copy(fd, os.fstat(fd))
        os.lseek(fd, at, os.SEEK_SET)
        return bool(os.read(fd, 1))
    finally:
        os.close(fd)


def _roll(path, max_bytes):
    """Move `path` to `path.1` once it is past `max_bytes`; only the holder of the lock calls it. It never raises: a roll
    that the system refuses (Windows, another program holds the file open) is made by a later record."""
    old = path + ".1"
    try:
        # the size is the cheap look, at each record; the read confirms it, at the roll alone (a kept size that is too
        # large would move a new file over the full `.1`)
        if os.path.getsize(path) <= max_bytes or not _past(path, max_bytes):
            return
        try:
            newest = os.stat(old).st_mtime             # the records of the old `.1` go away: note how new they were
        except FileNotFoundError:
            newest = None
        os.replace(path, old)
        if newest is not None:
            with open(path + ".trimmed", "w", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(newest)) + "\n")
    except OSError:
        pass


def append_rolled(path, data, max_bytes):
    """append() to a log with a bound: past `max_bytes` the file moves to `path.1` (which replaces the earlier `.1`), so
    the log holds at most about twice `max_bytes`. Every writer of the log must use this function: the lock file beside the
    log is what keeps a roll and the records of Windows and Linux writers apart. It raises OSError when the record was not
    written; a lock or a roll that fails never raises."""
    path = os.fspath(path)
    if os.path.dirname(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    lock = path + ".lock"
    held = _take(lock)
    try:
        if held:
            _roll(path, max_bytes)
        append(path, data)
    finally:
        if held:
            _release(lock)


def parts(path):
    """The files of a rolled log that exist, the live one first: what a reader reads. In that order a roll between the two
    reads gives it some records twice; in the other order it would miss them."""
    return [p for p in (path, path + ".1") if os.path.exists(p)]


def dropped_before(path):
    """The time up to which a rolled log has dropped records (UTC, YYYY-MM-DDTHH:MM:SSZ), or None when it has dropped none.
    A reader of an earlier span has not measured it."""
    try:
        with open(path + ".trimmed", encoding="utf-8") as f:
            return f.read().strip() or None
    except FileNotFoundError:
        return None


def split_torn(data):
    """-> (the whole lines, the torn ones) of JSON-lines bytes: a line is torn when it is no JSON object. A run of zero
    bytes before a whole record is a torn line too, where another record was lost; the record after it is kept."""
    whole, torn = [], []
    for line in data.split(b"\n"):
        if line.strip():
            record = line.lstrip(b"\0")
            try:
                ok = isinstance(json.loads(record), dict)
            except ValueError:          # bad JSON, and bytes that are no UTF-8
                ok = False
            if ok:
                whole.append(record)
            if not ok or record != line:
                torn.append(line)
    return whole, torn


def torn_since(path, at=0):
    """-> (how many torn lines the file holds from byte `at` on, the byte after its last whole line, the byte it began at).
    A last line with no line end is not counted yet: its writer may still be at work. `at` is the end that an earlier call
    gave; where no line ends there now, the file was written new and is counted from its start."""
    data = read(path, max(0, at - 1))
    if at and data[:1] != b"\n":
        at, data = 0, read(path)
    elif at:
        data = data[1:]
    end = data.rfind(b"\n") + 1
    return len(split_torn(data[:end])[1]), at + end, at


def drop_torn(path):
    """Take the torn lines out of a JSON-lines file. The file as it was stays beside it. -> (the torn lines, the copy)"""
    found, copy = [], "%s.before_drop_torn_%s" % (path, time.strftime("%Y%m%d_%H%M%S"))

    def change(old):
        whole, torn = split_torn(old)
        if not torn:
            return None
        found.extend(torn)
        with open(copy, "xb") as f:
            f.write(old)
            f.flush()
            os.fsync(f.fileno())
        return b"".join(line + b"\n" for line in whole)
    rewrite(path, change)
    return found, copy if found else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="verb", required=True)
    for verb, what in (("add", "append what stands on stdin to the file"), ("torn", "count the torn lines of a JSON-lines file"),
                       ("drop-torn", "take the torn lines out; the file as it was stays beside it")):
        sub.add_parser(verb, help=what).add_argument("path")
    a = ap.parse_args(argv)
    if a.verb == "add":
        append(a.path, sys.stdin.buffer.read())
    elif a.verb == "torn":
        print("%d torn line(s) in %s" % (torn_since(a.path)[0], a.path))
    else:
        found, copy = drop_torn(a.path)
        for line in found:
            print("TORN %d bytes: %s" % (len(line), line[-120:].decode("utf-8", "backslashreplace")))      # cut-ok: a display; the copy holds it whole
        print("%d torn line(s) taken out of %s%s" % (len(found), a.path, "; the file as it was: %s" % copy if found else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
