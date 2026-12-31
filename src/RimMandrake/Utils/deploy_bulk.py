#!/usr/bin/env python3
"""The bulk copy of a deploy: many small files go to the Windows drive, and are read back from it, through tar.exe.

One file at a time over the WSL mount of a Windows drive costs about 32 ms to write (31 files a second, measured
2026-12-31): each open, write, time and close is its own trip through the mount. Windows' own tar.exe unpacks a stream
beside the disk instead: 38,772 files in 9 s with eight at a time. Reading them back the same way took 19 s, against
minutes one by one.

A file counts as carried only when the bytes that came BACK from the target have the sha256 of the bytes that were sent.
The exit code of tar.exe decides nothing. Every other file is the caller's to write one by one, so a bulk copy that
failed in part can be slow, and is never taken for a success. Page: design/specs/2026-12-31-deploy-bulk-copy/boundary.md.
"""
import hashlib
import io
import os
import re
import subprocess
import tarfile
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

from game_paths import wsl_to_win

TAR = "/mnt/c/Windows/System32/tar.exe"
#: Fewer files than this go one by one: they take two seconds, and the plan needs no Windows process.
MIN_FILES = 64
#: tar.exe processes at a time. One read 38,772 fresh files back in 154 s, four in 37 s, eight in 19 s.
WORKERS = 8
#: Guards one danger: a tar.exe that never ends holds the game's claim and the mod's lock for ever. The longest
#: measured process took 154 s.
LIMIT_S = 3600
# What a line of `tar -T` and a Windows file name both take as plain text. A name outside this goes one by one.
_PLAIN = re.compile(r"[A-Za-z0-9_.(][\x20-\x7e]*\Z")
_NOT_PLAIN = re.compile(r'[\\:*?"<>|\[\]]')


def windows_path(path):
    """The Windows form of a folder on a Windows drive, or None for a folder that tar.exe cannot name."""
    win = wsl_to_win(os.path.abspath(path))
    return win if win != os.path.abspath(path) else None


def fit(folder, rels):
    """The rels that the bulk way takes for this folder; [] when it is not a Windows drive, or the files are few."""
    if len(rels) < MIN_FILES or os.name == "nt" or not windows_path(folder) or not os.path.isfile(TAR):
        return []
    out = [r for r in rels if _PLAIN.match(r) and not _NOT_PLAIN.search(r)]
    return out if len(out) >= MIN_FILES else []


def _shards(rels):
    rels = sorted(rels)
    n = max(1, -(-len(rels) // WORKERS))
    return [rels[i:i + n] for i in range(0, len(rels), n)]


def _start(args, err, **pipes):
    return subprocess.Popen(["timeout", "-k", "10", str(LIMIT_S), TAR] + args, stderr=err, cwd=os.path.dirname(TAR),
                            **pipes)


def _said(proc, err):
    """What a finished tar.exe said about a fault, or None."""
    if not proc.returncode:
        return None
    err.seek(0)
    text = err.read().decode("utf-8", "replace").strip().splitlines()
    why = "stopped at its limit of %d s" % LIMIT_S if proc.returncode in (124, 137) else "exit %d" % proc.returncode
    return "tar.exe %s%s" % (why, ": " + text[0][:300] if text else "")      # cut-ok: one line of the deploy output names the fault


def _send(src, dst, rels):
    """Unpack rels of src under dst -> ({rel: sha256 of the bytes sent}, fault or None)."""
    sent, fault = {}, None
    with tempfile.TemporaryFile() as err:
        proc = _start(["-xf", "-", "-C", windows_path(dst)], err, stdin=subprocess.PIPE)
        try:
            with tarfile.open(fileobj=proc.stdin, mode="w|", format=tarfile.PAX_FORMAT) as out:
                for rel in rels:
                    try:
                        with open(os.path.join(src, rel), "rb") as fh:
                            body, st = fh.read(), os.fstat(fh.fileno())
                    except OSError as e:                 # the source file went away: the caller's own copy names it
                        fault = fault or str(e)
                        continue
                    info = tarfile.TarInfo(rel.replace(os.sep, "/"))
                    info.size, info.mtime, info.mode = len(body), int(st.st_mtime), 0o644
                    out.addfile(info, io.BytesIO(body))
                    sent[rel] = hashlib.sha256(body).hexdigest()
        except (OSError, tarfile.TarError) as e:         # tar.exe ended before it had everything
            fault = fault or "the stream to tar.exe broke: %s" % e
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass
            proc.wait()
        return sent, _said(proc, err) or fault


def _mtime_ns(member):
    """The member's time in ns, exact: the float of tarfile loses the last digits of a Windows time."""
    whole, _, part = str(member.pax_headers.get("mtime", int(member.mtime))).partition(".")
    return int(whole) * 10 ** 9 + int((part + "0" * 9)[:9])


def _read(folder, rels):
    """Read rels under folder -> ({rel: (sha256, size, mtime_ns)}, fault or None). A file that is not there, or did not
    come whole, has no row."""
    got, fault = {}, None
    with tempfile.TemporaryFile() as err:
        proc = _start(["--format", "pax", "-cf", "-", "-C", windows_path(folder), "-T", "-"], err,
                      stdin=subprocess.PIPE, stdout=subprocess.PIPE)

        def names():                                     # its own thread: tar.exe writes before it has read every name
            try:
                with proc.stdin as fh:
                    fh.write("".join(r.replace(os.sep, "/") + "\n" for r in rels).encode("ascii"))
            except OSError:
                pass
        feeder = threading.Thread(target=names, daemon=True)
        feeder.start()
        try:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as back:
                for m in back:
                    if not m.isfile():
                        continue
                    h, n, fh = hashlib.sha256(), 0, back.extractfile(m)
                    while True:
                        b = fh.read(1 << 20)
                        if not b:
                            break
                        h.update(b)
                        n += len(b)
                    if n == m.size:
                        got[m.name.replace("/", os.sep)] = (h.hexdigest(), n, _mtime_ns(m))
        except (OSError, tarfile.TarError) as e:
            fault = "the stream from tar.exe broke: %s" % e
        finally:
            proc.stdout.close()
            proc.wait()
            feeder.join()
        return got, _said(proc, err) or fault


def _each(fn, rels):
    """fn(shard) for every shard at the same time -> its results, in order. A process that cannot start is a fault."""
    def safe(shard):
        try:
            return fn(shard)
        except OSError as e:
            return {}, "tar.exe could not run: %s" % e
    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(safe, _shards(rels)))


def read_back(folder, rels):
    """-> ({rel: (sha256, size, mtime_ns)}, [faults]) of the bytes that are in folder now."""
    rows, faults = {}, []
    for got, fault in _each(lambda s: _read(folder, s), rels):
        rows.update(got)
        faults += [fault] if fault else []
    return rows, faults


def carry(src, dst, rels):
    """Copy rels (as `fit` gave them) from src to dst -> ({rel: (sha256, size, mtime_ns)}, [faults]). Only a file whose
    bytes came back from dst equal to the bytes sent is in the rows."""
    os.makedirs(dst, exist_ok=True)
    sent, faults = {}, []
    for part, fault in _each(lambda s: _send(src, dst, s), rels):
        sent.update(part)
        faults += [fault] if fault else []
    rows, unread = read_back(dst, list(sent)) if sent else ({}, [])
    return {r: row for r, row in rows.items() if sent.get(r) == row[0]}, faults + unread
