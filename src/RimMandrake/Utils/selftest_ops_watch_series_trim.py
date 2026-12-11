#!/usr/bin/env python3
"""A series file holds the window the pass reads, not its whole life (design/specs/2026-12-11-waste-reads/ops_watch.md,
"unbounded-growth": 127 MB parsed on every pass, 25 % of its lines inside series_days).

A pass trims a family's file when it appends: the rows older than series_days + 1 are dropped once the oldest row is a
further day older than that, so a file is rewritten about once a day and not every pass. What the pass reads is the
same before and after. A read that fails during a trim leaves the file as it was.
Fixture-only: stub collectors, a temp store."""
import errno
import json
import os
import shutil
import sys
import tempfile as _tf
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
_TMP = Path(_tf.mkdtemp(prefix="selftest_ops_watch_series_trim_"))
os.environ["RM_OPS_WATCH_DIR"] = str(_TMP / "ops")
os.environ["RM_OPS_WATCH_LIVE_DIR"] = str(_TMP / "live_elsewhere")
os.environ.pop("METRONOME_DEADLINE", None)
import ops_watch as OW  # noqa: E402

FAILS = []
DAY = 86400.0
NOW = float(int(time.time()))
FAM = "tps"


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  %s" % (detail,)))
    if not cond:
        FAILS.append(name)


OW.COLLECTORS[FAM] = lambda now, rules, ctx: {FAM + ".stub": OW.M(1, "n")}
RULES = {"series_days": 8, "targets": [], "alarm": {"clone": "x", "parent": "y"}}


def row(age_days, n=1):
    t = NOW - age_days * DAY
    return json.dumps({"schema": OW.SCHEMA, "t": t, "at": OW.iso(t), "family": FAM,
                       "points": {FAM + ".stub": {"v": n, "m": "MEASURED"}}}, sort_keys=True)


def seed(ages, torn=False):
    p = OW.series_path(FAM)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = [row(a, i) for i, a in enumerate(ages)]
    if torn:
        lines.insert(1, '{"torn')
    p.write_text("".join(ln + "\n" for ln in lines), encoding="utf-8")
    return p


def ages(p):
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(round((NOW - json.loads(ln)["t"]) / DAY, 1))
        except ValueError:
            out.append("torn")
    return out


def one_pass():
    OW.run(now=NOW, rules=dict(RULES), families={FAM})


# an old file: the rows past series_days + 1 go, the rows inside stay, byte for byte, and the pass reads the same
p = seed([30.0, 20.0, 10.5, 9.5, 8.9, 7.0, 1.0], torn=True)
since = NOW - 8 * DAY
before_read = OW.read_series(FAM, since)
kept_lines = [ln for ln in p.read_text().splitlines() if ln.startswith("{\"at")][4:]
one_pass()
check("trim: the rows older than series_days + 1 are gone", ages(p) == [8.9, 7.0, 1.0, 0.0], ages(p))
check("trim: the kept rows are byte for byte the same", p.read_text().splitlines()[:3] == kept_lines,
      p.read_text()[:200])
check("trim: the pass reads the same window as before", OW.read_series(FAM, since)[:-1] == before_read,
      (before_read, OW.read_series(FAM, since)))

# a file whose oldest row is inside series_days + 2 is appended to, never rewritten (about one rewrite a day)
p = seed([9.5, 8.9, 1.0])
ino = p.stat().st_ino
one_pass()
check("no rewrite before the oldest row is a day past the window", ages(p) == [9.5, 8.9, 1.0, 0.0]
      and p.stat().st_ino == ino, (ages(p), p.stat().st_ino == ino))

# a read that fails during the trim leaves the file as it was, and the new record is still there
p = seed([30.0, 1.0])
real_open = open


def flaky_open(f, mode="r", *a, **k):
    if str(f) == str(p) and mode == "rb" and k.get("buffering") is None:
        raise OSError(errno.ENOMEM, "Cannot allocate memory")
    return real_open(f, mode, *a, **k)


OW.open = flaky_open
try:
    one_pass()
finally:
    del OW.open
check("a failed trim read keeps every row", ages(p) == [30.0, 1.0, 0.0], ages(p))
check("a failed trim leaves no temp file", sorted(x.name for x in p.parent.iterdir()) == [p.name],
      sorted(x.name for x in p.parent.iterdir()))
# Fail after a kept row reaches the temporary copy.
p = seed([30.0, 2.0, 1.0])
interrupted = []


class InterruptedTrim:
    def __init__(self, f):
        self.f = f

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.f.close()

    def readline(self):
        return self.f.readline()

    def seek(self, offset):
        return self.f.seek(offset)

    def __iter__(self):
        yield next(self.f)
        yield next(self.f)
        interrupted.append(True)
        raise OSError(errno.EIO, "trim read interrupted")


def interrupted_open(f, mode="r", *a, **k):
    opened = real_open(f, mode, *a, **k)
    if str(f) == str(p) and mode == "rb" and k.get("buffering") is None:
        return InterruptedTrim(opened)
    return opened


OW.open = interrupted_open
try:
    one_pass()
finally:
    del OW.open
check("a partial trim read keeps every row", interrupted and ages(p) == [30.0, 2.0, 1.0, 0.0], ages(p))
check("a partial trim leaves no temp file", sorted(x.name for x in p.parent.iterdir()) == [p.name])

shutil.rmtree(_TMP, ignore_errors=True)
print("\n%d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
