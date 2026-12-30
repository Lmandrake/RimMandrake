#!/usr/bin/env python3
"""selftest for host_memory.py: one check per host-memory-* promise of design/specs/2026-12-30-archmagi-upkeep/memory_boundary.md.
Offline: stand-in readings and holders, a temporary folder; no PowerShell, no Conductor log."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import host_memory as H  # noqa: E402

FAILS = []
ROWS = [("WSL", 1, 27 * H.GB), ("RimWorld", 2, 12 * H.GB), ("chrome", 48, 5 * H.GB)]


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def passes(d, frees, step=140, ask=lambda: ROWS, start=1000.0, age=30):
    """-> [(said, cause)] of one pass each `step` seconds, and the lines told."""
    told, got = [], []
    for i, free in enumerate(frees):
        now = start + i * step

        def read(now, free=free):
            if free is None:
                raise OSError("no file")
            return free, 63.4, now - age
        got.append(H.watch(now, d, read, ask, lambda line, now: told.append(line)))
    return got, told


def t_host_memory_names_the_holders_once(d):
    got, told = passes(d, [5.0, 4.8, 4.6, 4.5, 4.5, 7.0, 5.0, 5.0, 5.0, 5.0])
    check(len(told) == 1 and got[2][0] is None and got[3][0], "one line, after 5 minutes under the line, for one shortage: %s" % told)
    check("4.5 GB free of 63" in told[0] and "WSL 27.0 GB (" in told[0] and "RimWorld 12.0 GB in 2 processes" in told[0],
          "it names the free memory and the holders with sizes: %s" % told[0])
    _, told = passes(d, [9.0, 5.0, 5.0, 5.0, 5.0], start=2400.0)     # 140 s after the last pass: no gap, only the clear reading
    check(len(told) == 1, "a new shortage after a clear reading gives a new line: %s" % told)
    _, told = passes(d, [5.0, None, 5.0, 5.0, 5.0, 5.0], start=3100.0)
    check(told == [], "a missed reading gives no second line for the same shortage: %s" % told)


def t_host_memory_a_short_dip_says_nothing(d):
    _, told = passes(d, [1.0, 1.0, 7.0, 1.0, 1.0, 9.0])
    check(told == [], "a dip of under 5 minutes gives no line: %s" % told)
    _, told = passes(d, [5.0, None, None, None, 5.0], start=5000.0)
    check(told == [], "minutes that were not read are not counted as short: %s" % told)
    _, told = passes(d, [5.0, None, 5.0], step=150, start=20000.0)
    check(told == [], "one missed pass breaks the count too: %s" % told)
    _, told = passes(d, [5.0, 5.0, 5.0], step=450, start=30000.0)
    check(told == [], "passes 7.5 minutes apart leave minutes unread: no line: %s" % told)
    _, told = passes(d, [5.0, 5.0], step=340, start=40000.0)
    check(len(told) == 1, "the slow passes of a busy machine still count: %s" % told)


def t_host_memory_a_missing_reading_is_unmeasured(d):
    check(H.SILENT_S == 3600, "a missing reading is a fault after one hour: %s s" % H.SILENT_S)
    got, told = passes(d, [9.0, None])
    check(got[1][0] == ["UNMEASURED: no file"] and got[1][1] is None and not told, "one missing reading is said, and is no fault: %s" % (got[1],))
    got, _ = passes(d, [None], start=1000.0 + H.SILENT_S + 1)
    check(got[0][1], "a reading that is missing for an hour is a fault: %s" % (got[0],))
    check(json.load(open(os.path.join(d, "host_memory.json")))["at"] == 1000.0, "the record keeps the age of the last good reading")
    got, told = passes(d, [2.0] * 5, start=9000.0, age=600)
    check(not told and "10 min old" in got[0][0][0], "an old reading is unmeasured: %s" % (got[0],))


def t_host_memory_a_failed_list_is_tried_again(d):
    def broken():
        raise OSError("no answer")
    got, told = passes(d, [5.0] * 4, ask=broken)
    check(not told and "no answer" in got[3][1], "a list that failed is a fault with its cause: %s" % (got[3],))
    _, told = passes(d, [5.0], start=1000.0 + 4 * 140)
    check(len(told) == 1, "the next pass gives the line: %s" % told)


def t_host_memory_reads_windows_and_linux(d):
    R = subprocess.CompletedProcess([], 0, stdout="chrome|3|300\r\nvmmemWSL|1|900\r\nbad line\r\n", stderr="")
    check(H.holders(lambda *a, **k: R) == [("WSL", 1, 900), ("chrome", 3, 300)], "the holders, largest first")
    try:
        H.holders(lambda *a, **k: subprocess.CompletedProcess([], 1, stdout="", stderr="denied"))
        check(False, "an empty list raises")
    except OSError as e:
        check("denied" in str(e), "an empty list is an error with its cause, never no holders: %s" % e)
    try:
        H.holders(lambda *a, **k: subprocess.CompletedProcess([], 0, stdout="", stderr=""))
        check(False, "a list that is empty at exit 0 raises")
    except OSError as e:
        check("exit 0" in str(e), "a list that is empty at exit 0 is an error too: %s" % e)
    p = os.path.join(d, "meminfo")
    with open(p, "w") as f:
        f.write("MemTotal: 100 kB\nBuffers: 1 kB\nCached: 20 kB\nShmem: 7 kB\nSReclaimable: 4 kB\n")
    check(H.linux_cache(p) == 18 * 1024, "the disk cache of Linux leaves shared memory out: %s" % H.linux_cache(p))
    p = os.path.join(d, "windows-host.json")
    for text in ("{", '{"cpu_pct": 1}'):
        with open(p, "w") as f:
            f.write(text)
        try:
            H.free_now(0, p)
            check(False, "a torn reading raises")
        except OSError as e:
            check("does not read" in str(e), "a torn reading is an error: %s" % e)


def main():
    for t in (t_host_memory_names_the_holders_once, t_host_memory_a_short_dip_says_nothing,
              t_host_memory_a_missing_reading_is_unmeasured, t_host_memory_a_failed_list_is_tried_again,
              t_host_memory_reads_windows_and_linux):
        with tempfile.TemporaryDirectory() as d:
            t(d)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
