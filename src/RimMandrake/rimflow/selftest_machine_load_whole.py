#!/usr/bin/env python3
"""selftest_machine_load_whole.py - the machine load is the whole machine's, not WSL's alone (machine_line.py).

The harm it guards: /proc/loadavg sees only WSL. On 2026-12-10 it read SteveDesktop at 0.35 per CPU while the machine
was 46% busy with two games on the Windows side, and it read Archmagi at 1.20 per CPU (over the launch line most of
the evening) while WSL used 7 of 14 CPUs. The user: "We need total machine load now just wsl load."

Files and pure functions only: no Windows read, no ssh, no live state.
"""
import io
import json
import os
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import machine_line as M  # noqa: E402

FAILS = []


def check(ok, name):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        FAILS.append(name)


def near(a, b):
    return abs(a - b) < 1e-6


LOADAVG = "6.31 6.24 7.12 4/619 308836"
PRESSURE = "some avg10=10.00 avg60=9.40 avg300=11.68 total=1"
IO_FULL = "full avg10=49.47 avg60=68.12 avg300=68.68 total=1"
W = getattr(M, "DISK_WEIGHT", 1.0)

# the machine's load from its parts
check(near(M.machine_load(46.1, 0.33, 18), 46.1 / 100 * 18 + 0.33), "busy CPUs plus Windows' queue")
check(near(M.machine_load(50, 0, 14, 10.0, 14), 7.0 + 1.4), "WSL's CPU pressure adds its share of WSL's CPUs")
# the disk: SteveDesktop, 2026-12-12 about 11:15 AM PST, read 0.78 per CPU with /proc/pressure/io full avg60=68.12 and 51
# tasks blocked on the disk; the launch count gave it room for 4 more runs
check(near(M.machine_load(50, 0, 14, 10.0, 14, 50.0), 7.0 + 1.4 + 7.0 * W),
      "WSL's disk stall (io full) adds its share of WSL's CPUs: CPUs that no task can use")
check(near(M.machine_load(50, 0, 14, 10.0, 7, 50.0), 7.0 + 0.7 + 3.5 * W),
      "WSL's CPU pressure and disk stall scale by WSL's CPUs, not Windows' CPUs")
check(near(M.machine_load(50, 0, 14, 0.0, 7, 50.0), 7.0 + 3.5 * W)
      and near(M.machine_load(50, 0, 14, None, 7, 50.0), 7.0 + 3.5 * W),
      "WSL's disk stall still adds its share when WSL CPU wait is zero or absent")
# a jammed disk leaves the CPUs idle, so the stall must close the launch line by itself. SteveDesktop, 2026-12-12
# 12:13 PM PST: Windows 20.05% busy, io full avg60=68.01, Windows disk queue 16 to 54, 16 Codex jobs live, and the
# unweighted sum read 16.0 against the launch line of 22.5: the lane launched four more jobs between 11:39 and 11:57.
check(M.machine_load(20.05, 0.0, 18, 1.16, 18, 68.01) >= 22.5,
      "SteveDesktop's jam of 12:13 PM, CPUs idle, reads at or over its launch line of 22.5")
check(M.machine_load(0, 0, 18, 0.0, 18, 50.0) >= 22.5,
      "a disk stalled half of the last minute reads at the launch line with no CPU busy at all")
check(M.machine_load(60, 0, 14, 0.0, 14, 5.27) < 17.5,
      "a working disk (Archmagi, io full 5.27 with tree checks running, 60% busy) stays under its launch line of 17.5")
check(M.machine_load(77.67, 0, 18, 3.3, 18, 68.12) > 22.5,
      "SteveDesktop's jam of 2026-12-12 reads over its launch line of 22.5")
check(near(M.machine_load(50, 0, 14, 10.0, 14, None), 8.4) and near(M.machine_load(50, 0, 14, 10.0, 14, 140.0), 8.4),
      "a disk figure that is absent or out of range adds nothing")
check(M._pressure_pct(IO_FULL, "full", "avg60") == 68.12 and M._pressure_pct(IO_FULL) is None
      and M._pressure_pct(PRESSURE, "full", "avg60") is None, "the disk reading is the full line's avg60, no other line")
check(M.machine_load("x", 0, 14) is None and M.machine_load(50, 0, 0) is None and M.machine_load(140, 0, 14) is None
      and M.machine_load(50, -1, 14) is None, "figures out of range are no load, never 0")

# a host's answer with Windows' line: the whole machine
r = M.parse("%s\n46.10 0.33 18\n%s\n18\n%s\n" % (M.WIN_MARK, LOADAVG, PRESSURE))
check(r.get("source") == "machine" and r["cores"] == 18 and near(r["load1"], 46.1 / 100 * 18 + 0.33 + 1.8)
      and r["load1"] == r["load5"] == r["load15"] and near(r["wsl_load1"], 6.31),
      "a reading with Windows' line is the whole machine's load (the games' CPUs are in it)")
check(r["load1"] > 6.31, "SteveDesktop's case: the machine reads busier than WSL's 6.31")

# a host's answer with the disk line: the stall is in the load, and the reading names it
r_io = M.parse("%s\n46.10 0.33 18\n%s\n18\n%s\n%s\n" % (M.WIN_MARK, LOADAVG, PRESSURE, IO_FULL))
check(near(r_io["load1"], 46.1 / 100 * 18 + 0.33 + 1.8 + 0.6812 * 18 * W) and r_io.get("io_full_pct") == 68.12,
      "a reading with the disk line adds the disk stall and keeps its percent")
check("io_full_pct" not in r, "a host that prints no disk line reads as before")
check("/proc/pressure/io" in M.REMOTE_CMD, "the remote command reads the disk pressure")
r_split = M.parse("%s\n46.10 0.33 18\n%s\n7\n%s\n%s\n" % (M.WIN_MARK, LOADAVG, PRESSURE, IO_FULL))
check(r_split.get("cores") == 18 and near(r_split["load1"], 46.1 / 100 * 18 + 0.33 + 0.10 * 7 + 0.6812 * 7 * W)
      and r_split.get("io_full_pct") == 68.12,
      "parse scales WSL CPU pressure and disk stall by WSL's nproc while keeping Windows' core count")

# Windows could not be read on the host: WSL's averages, and the reading says so
r2 = M.parse("%s\n%s\n18\n%s\n" % (M.WIN_MARK, LOADAVG, PRESSURE))
check(r2 == {"load1": 6.31, "load5": 6.24, "load15": 7.12, "cores": 18, "source": "wsl"},
      "with no Windows line the reading is WSL's, marked source wsl")
# Windows could not be read on a host whose disk is jammed: the stall that WSL reads itself is a floor under the 1 minute
# load. Guardian 2026-12-23 11:28Z: io full avg60=71.90, WSL load 21.31, Windows' line empty; it read under its launch line.
JAM = "21.31 21.36 23.66 4/998 3434043\n18\nsome avg10=0.00 avg60=0.00 avg300=0.27 total=1\nfull avg10=71.65 avg60=71.90 avg300=68.65 total=1\n"
r_jam = M.parse("%s\n%s" % (M.WIN_MARK, JAM))
check(near(r_jam["load1"], 0.7190 * 18 * W) and r_jam["load1"] > 22.5 and r_jam.get("source") == "wsl",
      "a jammed disk reads over the launch line of 22.5 when Windows cannot be read")
check((r_jam["load5"], r_jam["load15"]) == (21.36, 23.66) and r_jam.get("io_full_pct") == 71.90,
      "the stand-in keeps WSL's 5 and 15 minute averages and names the stall")
r_calm = M.parse("%s\n%s\n18\n%s\n%s\n" % (M.WIN_MARK, LOADAVG, PRESSURE, IO_FULL.replace("68.12", "2.00")))
check(r_calm["load1"] == 6.31, "a working disk leaves WSL's own load as the stand-in")
# an older host that prints the two old lines still parses
r3 = M.parse("%s\n18\n" % LOADAVG)
check(r3.get("source") == "wsl" and r3["load5"] == 6.24, "the old two-line answer still parses")
check("could_not_look" in M.parse("") and "could_not_look" in M.parse("%s\n" % M.WIN_MARK)
      and "could_not_look" in M.parse("nonsense\n18\n"), "an empty or broken answer is could not look")
check("procs_running" not in M.REMOTE_CMD and "/proc/pressure/cpu" in M.REMOTE_CMD and "'" not in M.REMOTE_CMD
      and '"' not in M.REMOTE_CMD, "the remote command carries no quote character (it crosses ssh and wsl)")

# smoothing
check(M.smooth(None, 10, None) == (10, 10, 10), "the first reading starts all three averages")
a = M.smooth((10.0, 10.0, 10.0), 20.0, 60.0)
check(10 < a[2] < a[1] < a[0] < 20, "a new reading moves the 1 minute average most and the 15 minute average least")
check(M.smooth((10.0, 10.0, 10.0), 20.0, 3600.0) == (20.0, 20.0, 20.0), "a reading after a long gap starts again")

real_io = M._wsl_io_full_pct
M._wsl_io_full_pct = lambda: PR.could_not_look("not read in this test")
# the local reader: cache, smoothing, and the WSL stand-in when Windows cannot be read
d = tempfile.mkdtemp()
path = os.path.join(d, "machine_load.json")
calls = []


import probe_result as PR  # noqa: E402


def win_ok():
    calls.append(1)
    return PR.value((50.0, 1.0, 14))


real_wait = M._wsl_wait_pct
M._wsl_wait_pct = lambda: PR.value(0.0)
try:
    first = M.machine_loadavg(now=1000.0, read_windows=win_ok, path=path)
    check(all(near(v, 8.0) for v in first) and len(calls) == 1, "the first local reading is busy CPUs plus the queue")
    again = M.machine_loadavg(now=1000.0 + M.CACHE_S - 1, read_windows=win_ok, path=path)
    check(again == first and len(calls) == 1, "inside the cache time Windows is not read again")
    later = M.machine_loadavg(now=1000.0 + M.CACHE_S + 30, read_windows=lambda: PR.value((100.0, 0.0, 14)), path=path)
    check(8.0 < later[2] < later[1] < later[0] < 14.0, "a later reading is smoothed into the three averages")
    rec = json.load(open(path))
    check(rec.get("source") == "machine" and rec.get("cpus") == 14, "the cache file names its source and CPUs")
    real_get = os.getloadavg
    os.getloadavg = lambda: (1.0, 2.0, 3.0)
    try:
        fall = M.machine_loadavg(now=5000.0, read_windows=lambda: PR.could_not_look("no powershell"), path=path)
    finally:
        os.getloadavg = real_get
    check(fall == (1.0, 2.0, 3.0), "when Windows cannot be read, WSL's averages stand in")
    os.getloadavg = lambda: (1.0, 2.0, 3.0)
    try:
        with patch.object(M, "_wsl_io_full_pct", return_value=PR.value(50.0)), patch.object(M.os, "cpu_count", return_value=14):
            fall_jam = M.machine_loadavg(now=5000.0, read_windows=lambda: PR.could_not_look("no powershell"), path=path)
    finally:
        os.getloadavg = real_get
    check(near(fall_jam[0], 7.0 * W) and fall_jam[1:] == (2.0, 3.0),
          "the local stand-in has the disk stall as a floor under its 1 minute load (got %r)" % (fall_jam,))
    kept = json.load(open(path))
    check(kept.get("source") == "machine" and kept.get("stand_in_why") == "no powershell" and kept.get("at") != 5000.0,
          "a stand-in reading is not written as the machine's, and the cache keeps why Windows was not read")
    os.getloadavg = lambda: (6.0, 5.0, 4.0)
    try:
        with patch.object(M, "_wsl_io_full_pct", return_value=PR.value(2.0)), patch.object(M.os, "cpu_count", return_value=14), \
                tempfile.TemporaryDirectory() as calm_dir:
            fall_calm = M.machine_loadavg(now=5000.0, read_windows=lambda: PR.could_not_look("no powershell"),
                                          path=os.path.join(calm_dir, "machine_load.json"))
    finally:
        os.getloadavg = real_get
    check(fall_calm == (6.0, 5.0, 4.0),
          "a working disk leaves WSL's own load as the local stand-in (got %r)" % (fall_calm,))
finally:
    M._wsl_wait_pct = real_wait

# The first local reading includes CPUs waiting on the WSL side.
with patch.object(M, "_wsl_wait_pct", return_value=PR.value(10.0)), patch.object(M.os, "cpu_count", return_value=14):
    with tempfile.TemporaryDirectory() as pressure_dir:
        pressured = M.machine_loadavg(now=1000.0, read_windows=win_ok,
                                      path=os.path.join(pressure_dir, "machine_load.json"))
with patch.object(M, "_wsl_wait_pct", return_value=PR.value(10.0)), patch.object(M.os, "cpu_count", return_value=14), \
        patch.object(M, "_wsl_io_full_pct", return_value=PR.value(50.0)):
    with tempfile.TemporaryDirectory() as io_dir:
        io_path = os.path.join(io_dir, "machine_load.json")
        jammed = M.machine_loadavg(now=1000.0, read_windows=win_ok, path=io_path)
        with open(io_path, encoding="utf-8") as fh:
            io_rec = json.load(fh)
check(all(near(v, 9.4 + 7.0 * W) for v in jammed) and io_rec.get("wsl_io_full") == 50.0,
      f"a 50% disk stall lifts the first local averages above 9.4 by its weighted share, and the cache keeps it (got {jammed!r})")
check(len(pressured) == 3 and all(near(v, 9.4) for v in pressured),
      f"10% WSL CPU pressure lifts the first local averages from 8.0 to 9.4 (got {pressured!r})")
with patch.object(M, "_wsl_wait_pct", return_value=PR.value(10.0)), patch.object(M.os, "cpu_count", return_value=7), \
        patch.object(M, "_wsl_io_full_pct", return_value=PR.value(50.0)):
    with tempfile.TemporaryDirectory() as split_dir:
        split_jammed = M.machine_loadavg(now=1000.0, read_windows=win_ok,
                                         path=os.path.join(split_dir, "machine_load.json"))
check(len(split_jammed) == 3 and all(near(v, 8.0 + 0.7 + 3.5 * W) for v in split_jammed),
      f"local reading scales WSL CPU pressure and disk stall by os.cpu_count() (7), not Windows' 14 (got {split_jammed!r})")

# the-disk-counts-only-beside-a-jam. Guardian, 2026-12-25 about 6:50 PM PST, line 22.5: Windows' deepest disk queue was
# 0.9 and WSL's load average 7, and the stall of one waiting git or cp added 6 to 9 to a machine with seven idle CPUs.
LINE = 22.5
CALM = [(64.0, 2.3, 13.7), (62.0, 0.0, 13.4), (56.0, 0.0, 20.4)]     # busy percent, processor queue, io full avg60


def text_of(busy, queue, dq, load1, io_full, cpus=18):
    win = "%.2f %.2f %d" % (busy, queue, cpus) + ("" if dq is None else " %.2f" % dq)
    return "%s\n%s\n%.2f %.2f %.2f 4/998 3434043\n%d\nsome avg10=0.00 avg60=0.00 avg300=0.27 total=1\nfull avg10=41.00 avg60=%.2f avg300=11.00 total=1\n" % (
        M.WIN_MARK, win, load1, load1, load1, cpus, io_full)


for busy, queue, stall in CALM:
    got = M.parse(text_of(busy, queue, 0.9, 7.0, stall)).get("load1", 99.0)
    check(near(got, busy / 100 * 18 + queue) and got < LINE,
          "calm: %.0f%% busy, stall %.1f, disk queue 0.9, WSL load 7: the disk adds nothing (got %.2f)" % (busy, stall, got))
worst = M.parse(text_of(64.0, 2.3, 0.9, 7.0, 20.4)).get("load1", 99.0)
check(worst < LINE, "calm: the worst figure of each of the three readings together leaves Guardian open (got %.2f)" % worst)
one_cp = M.parse(text_of(30.0, 0.0, 1.25, 2.0, 95.0)).get("load1", 99.0)
check(one_cp < LINE, "calm: one copy that waits on the disk nearly all the time does not close an idle machine (got %.2f)" % one_cp)
# the jam of 2026-12-12: closed on each evidence alone
for dq in (16.0, 54.0):
    got = M.parse(text_of(20.05, 0.0, dq, 7.0, 68.01)).get("load1", 0.0)
    check(got >= LINE, "jam: 12:13 PM, 20%% busy, stall 68, disk queue %.0f closes the line (got %.2f)" % (dq, got))
got = M.parse(text_of(20.05, 0.0, 0.9, 51.0 + 3.6, 68.01)).get("load1", 0.0)
check(got >= LINE, "jam: 51 blocked tasks close the line even beside a short disk queue (got %.2f)" % got)
got = M.parse(text_of(20.05, 0.0, None, 7.0, 68.01)).get("load1", 0.0)
check(got >= LINE, "jam: a disk queue that could not be read is no calm disk: the stall counts (got %.2f)" % got)
# tasks that run are not tasks that wait: a WSL load that the busy CPUs explain is no jam
got = M.parse(text_of(90.0, 0.0, 0.9, 19.0, 12.0)).get("load1", 99.0)
check(near(got, 16.2), "busy: a WSL load of 19 beside 16 busy CPUs is work, not blocked tasks (got %.2f)" % got)
r_dq = M.parse(text_of(64.0, 2.3, 0.9, 7.0, 13.7))
check(r_dq.get("disk_queue") == 0.9 and r_dq.get("cores") == 18, "the reading names the disk queue")


def local_jam(dq, load1):
    """The local reader on one sample: 20% busy, stall 68, this disk queue and this WSL load average."""
    keep = os.getloadavg
    os.getloadavg = lambda: (load1, load1, load1)
    try:
        with patch.object(M, "_wsl_wait_pct", return_value=PR.value(0.0)), patch.object(M.os, "cpu_count", return_value=18), \
                patch.object(M, "_wsl_io_full_pct", return_value=PR.value(68.01)), tempfile.TemporaryDirectory() as jd:
            pth = os.path.join(jd, "machine_load.json")
            v = M.machine_loadavg(now=1000.0, read_windows=lambda: PR.value((20.05, 0.0, 18, dq)), path=pth)
            with open(pth, encoding="utf-8") as fh:
                return v[0], json.load(fh)
    finally:
        os.getloadavg = keep


calm_v, calm_rec = local_jam(0.9, 7.0)
check(near(calm_v, 0.2005 * 18) and calm_rec.get("disk_queue") == 0.9 and calm_rec.get("wsl_load1") == 7.0,
      "local: a stall beside a calm disk adds nothing, and the cache keeps the evidence (got %.2f, %r)" % (calm_v, calm_rec))
check(local_jam(16.0, 7.0)[0] >= LINE and local_jam(0.9, 55.0)[0] >= LINE,
      "local: a deep disk queue, or many blocked tasks, closes the line")
check("PhysicalDisk" in M.WIN_SCRIPT and "processor queue length" in M.WIN_SCRIPT,
      "Windows' read takes the disk queue, and its processor queue filter does not take the disk's counter")

# the local disk reader itself, on a faked file: which file, which line, which average
opened = []


def fake_open(name, *a, **k):
    opened.append(name)
    return io.StringIO("some avg10=80.00 avg60=81.00 avg300=82.00 total=1\n" + IO_FULL + "\n")


with patch.object(M, "open", fake_open, create=True):
    disk = real_io()
check(opened == ["/proc/pressure/io"] and disk.ok and disk.value == 68.12,
      f"the local disk reading is /proc/pressure/io's full line's avg60 (opened {opened!r}, got {disk!r})")

# a test's own load still passes straight through loadavg()
real_get = os.getloadavg
os.getloadavg = lambda: (4.0, 5.0, 6.0)
try:
    check(M.loadavg() == (4.0, 5.0, 6.0), "a stubbed os.getloadavg is returned as it is (a test's own load)")
finally:
    os.getloadavg = real_get

print(("FAIL %d" % len(FAILS)) if FAILS else "PASS selftest_machine_load_whole")
sys.exit(1 if FAILS else 0)
