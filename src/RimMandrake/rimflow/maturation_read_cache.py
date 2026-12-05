"""Shared file reads for the maturation tick and its separately scheduled page.

Only a file on a slow drive is cached: a Windows drive under WSL (a 9p or drvfs mount), whose small-file reads the cache
exists to save. A file on ext4 is read and parsed in a few milliseconds; caching it held a parsed copy of every helper
clone's test tables in each tick (2,292 of 5,268 entries, 31 of 37 MB, 556 for files already gone; Archmagi
2026-12-05, RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG). An entry whose file is gone is not written back.
Page: design/specs/2026-12-05-read-cache-slow-drive-only/boundary.md.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
import json
import os
import re
import stat
import tempfile

from doorbell import state_dir  # noqa: F401  also read by the phone image manifest
from enomem_read import read_json as read_json_file
import probe_result as PR


_current = ContextVar("maturation_read_cache", default=None)
MAX_ENTRIES = 16384
SLOW_FS = ("9p", "drvfs", "v9fs")      # a Windows drive under WSL2 (9p, aname=drvfs) or WSL1 (drvfs)
_mounts = None


def _read_mounts():
    with open("/proc/mounts", encoding="utf-8", errors="replace") as f:
        return f.read()


def mount_table(read_mounts=None):
    """-> probe_result: value([(mount point, fstype)]), or could_not_look(why) when the table cannot be read (macOS, a
    sandbox). The live table is read once per process."""
    global _mounts
    if read_mounts is None and _mounts is not None:
        return _mounts
    try:
        got = PR.value(_parse_mounts((read_mounts or _read_mounts)()))
    except OSError as e:
        got = PR.could_not_look("mount table: %s: %s" % (type(e).__name__, e))
    if read_mounts is None:
        _mounts = got
    return got


def slow(path, read_mounts=None):
    """-> True when `path` lies on a slow drive: the longest mount point that holds it is a SLOW_FS mount. When the
    mount table could not be read, nothing is cached (False): the cache is optional, a read without it is only slower."""
    table = mount_table(read_mounts)
    if not table.ok:
        return False
    path = os.path.abspath(path)
    best, kind = "", None
    for point, fstype in table.value:
        if (path == point or path.startswith(point.rstrip("/") + "/")) and len(point) > len(best):
            best, kind = point, fstype
    return kind in SLOW_FS


def _parse_mounts(text):
    """-> [(mount point, fstype)] from /proc/mounts text (octal escapes such as \\040 decoded)."""
    out = []
    for ln in text.splitlines():
        parts = ln.split()
        if len(parts) >= 3:
            point = re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), parts[1])
            out.append((point, parts[2]))
    return out


def fingerprint(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def load(path):
    try:
        data = read_json_file(path)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(path, data):
    """An optional cache can go cold if it cannot be written. Readers see a whole file."""
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=os.path.dirname(path),
                                         prefix=".maturation-cache-", delete=False) as f:
            tmp = f.name
            json.dump(data, f, separators=(",", ":"))
        os.replace(tmp, path)
        tmp = None
    except OSError:
        pass
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


class FileReads:
    def __init__(self, path):
        self.path = path
        self.entries = load(path)
        self.dirty = False
        self.used = set()

    def read(self, path, parser, reader):
        if not slow(path):
            return reader(path)
        key = parser + ":" + os.path.abspath(path)
        try:
            info = os.stat(path)
        except OSError:
            return reader(path)
        if not stat.S_ISREG(info.st_mode):
            return reader(path)
        self.used.add(key)
        stamp = fingerprint(info)
        entry = self.entries.get(key)
        if isinstance(entry, list) and len(entry) == 2 and entry[0] == stamp:
            return deepcopy(entry[1])
        value = reader(path)
        try:
            unchanged = stamp == fingerprint(os.stat(path))
        except OSError:
            unchanged = False
        if unchanged:
            self.entries.pop(key, None)
            self.entries[key] = [stamp, deepcopy(value)]
            self.dirty = True
        return value

    def flush(self):
        if self.dirty:
            save(self.path, dict([(k, v) for k, v in self.entries.items() if self._kept(k)][-MAX_ENTRIES:]))

    def _kept(self, key):
        """An entry read in this run, or one whose file is still a slow-drive file, is written back."""
        if key in self.used:
            return True
        path = key.split(":", 1)[1] if ":" in key else ""
        return bool(path) and slow(path) and os.path.isfile(path)


@contextmanager
def reading():
    """One cache per tick or page. A nested page read uses the enclosing tick's cache."""
    if _current.get() is not None:
        yield
        return
    cache = FileReads(os.path.join(state_dir(), "maturation-file-reads-v1.json"))
    token = _current.set(cache)
    try:
        yield
    finally:
        _current.reset(token)
        cache.flush()


def read(path, parser, reader):
    cache = _current.get()
    return reader(path) if cache is None or not path else cache.read(path, parser, reader)


def read_json(path):
    return read(path, "json", read_json_file)
