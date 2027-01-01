#!/usr/bin/python3 -I
"""hold_files: keep in memory the files that each ssh login on Guardian reads, so a busy hard disk cannot hold a login.

Guardian's Linux has its programs and its swap on the hard disk. Under load, memory pressure drops the files of `bash` and
`tailscaled` from memory, and the next login waits for the disk: 34 s on 2026-12-31, with the disk pressure at 85%.
Page: design/specs/2026-12-31-home-path/boundary.md. Run by rm-ssh-ready.service as root; `--list` prints the files and ends.
"""
import argparse
import ctypes
import glob
import mmap
import os
import re
import shutil
import subprocess
import sys
import time

PROGRAMS = ("tailscaled", "bash", "sh", "getent", "ssh", "python3", "env", "cat", "test", "true", "tail", "hostname")
OTHER = ("/etc/passwd", "/etc/group", "/etc/nsswitch.conf", "/etc/ld.so.cache", "/usr/lib/locale/C.utf8/**",
         "/usr/lib/x86_64-linux-gnu/gconv/gconv-modules.cache", "/usr/lib/x86_64-linux-gnu/libnss_systemd.so.2",
         "/home/*/.local/bin/rm-home-path", "/home/*/.ssh/config", "/home/*/.ssh/known_hosts")
# what rm-home-path (src/RimMandrake/Utils/home_path.py) imports: each ssh from Guardian to Archmagi starts it
MODULES = ("import hashlib, json, os, queue, re, socket, subprocess, sys, threading, time, encodings.utf_8\n"
           "for m in list(sys.modules.values()):\n"
           "    for p in (getattr(m, '__file__', None), getattr(m, '__cached__', None)):\n"
           "        if p: print(p)")
AGAIN_S = 600     # a package upgrade puts a new file at the same path: the new one is held from the next look on


def files():
    """-> the real path of each program, of each library it loads, and of each login file that is there."""
    out = set()
    for name in PROGRAMS:
        p = shutil.which(name, path="/usr/sbin:/usr/bin")
        if p:
            out.add(p)
            r = subprocess.run(["ldd", p], capture_output=True, text=True)     # a static program: no library, exit 1
            out.update(re.findall(r"(/\S+) \(0x", r.stdout))
    r = subprocess.run(["/usr/bin/python3", "-I", "-c", MODULES], capture_output=True, text=True)
    out.update(r.stdout.split())
    for pattern in OTHER:
        out.update(glob.glob(pattern, recursive=True))
    return sorted({os.path.realpath(p) for p in out if os.path.isfile(p)})


def the_libc():
    libc = ctypes.CDLL(None, use_errno=True)
    libc.mmap.restype = ctypes.c_void_p
    libc.mmap.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long)
    libc.mlock.argtypes = libc.munmap.argtypes = (ctypes.c_void_p, ctypes.c_size_t)
    return libc


def lock(path, libc):
    """-> (address, size) of a locked mapping of the whole file; None for an empty one. Raises OSError."""
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        if not size:
            return None
        m = libc.mmap(None, size, mmap.PROT_READ, mmap.MAP_SHARED, f.fileno(), 0)
    if m == ctypes.c_void_p(-1).value:
        raise OSError(ctypes.get_errno(), "mmap", path)
    if libc.mlock(m, size):
        err = ctypes.get_errno()
        libc.munmap(m, size)
        raise OSError(err, "mlock", path)
    return m, size


def refresh(held, libc, paths):
    """Hold each of PATHS as it is now and let go of a replaced or vanished one. HELD is {path: (identity, mapping)}.
    -> the count of changes. A file that cannot be held is named on stderr and tried again at the next look."""
    now, changes = {}, 0
    for p in paths:
        try:
            st = os.stat(p)
        except FileNotFoundError:
            continue
        now[p] = (st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size)
    for p in [p for p in held if now.get(p) != held[p][0]]:
        mapping = held.pop(p)[1]
        if mapping:
            libc.munmap(*mapping)
        changes += 1
    for p in now:
        if p not in held:
            try:
                held[p] = (now[p], lock(p, libc))
                changes += 1
            except OSError as e:
                print("not held: %s: %s" % (p, e), file=sys.stderr, flush=True)
    return changes


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--list", action="store_true", help="print the files and hold none")
    if ap.parse_args().list:
        print("\n".join(files()))
        return
    libc, held = the_libc(), {}
    while True:
        if refresh(held, libc, files()):
            print("held in memory: %d files, %.0f MB" % (len(held), sum(h[1][1] for h in held.values() if h[1]) / 1e6), flush=True)
        time.sleep(AGAIN_S)


if __name__ == "__main__":
    main()
