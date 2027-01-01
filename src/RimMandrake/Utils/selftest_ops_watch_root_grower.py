#!/usr/bin/env python3
"""selftest_ops_watch_root_grower.py -- disk.root_fall_gb (GROWER_ALARM_WIRE_NOBODY_READS_IT), by planted faults.

Each case plants growth.jsonl and growth_capture.json where disk_grower writes them (the folder RM_SCRATCH_REAP_RUNS
names) and runs the real `ops_watch.py run` CLI on the disk family into a temp dir, then reads what the pass wrote.
Nothing is filed: alarms.json holds the crossing as PENDING. One case makes the planted files with disk_grower.tick
itself, over a fake /proc, so the two halves agree on the shape. The line comes from the shipped rules and is held to
disk_grower's own capture line."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import disk_grower as DG  # noqa: E402
import ops_watch as OW  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="selftest_ops_root_grower_"))
FAILS = []
KEY, HOT, BLIND = "disk.root_fall_gb", "disk.root_fall_distressed", "disk.root_fall_blind"
NAME, BLIND_NAME = "OPS_ROOT_GROWER_MEASURE_CAUGHT_WRITING", "OPS_ROOT_GROWTH_RESTORE_GONE_QUIET"
RULES = json.loads((FIXTURE_ROOT / "Utils/ops_watch_rules.json").read_text(encoding="utf-8"))
RANGE = RULES["ranges"][KEY]
MAX_MIN = RANGE["max_age_min"]
ENV = {"RM_POOL_ROOT": str(TMP / "pool"), "RM_SCRATCH_ROOT": str(TMP / "scratch"), "RM_OBJSTORE_STATE": str(TMP / "objstore"),
       "RM_SESSION_GLOB": str(TMP / "none/*"), "RM_OPS_DISKS": "root=/"}
(TMP / "pool").mkdir()
(TMP / "scratch").mkdir()
WRITER = {"pid": 4242, "unit": "rm-hog.service", "cwd": "/home/mandrake/rm/hog", "cmd": "python3 fill_the_disk.py --forever",
          "gb": 33.1, "gb_per_min": 3.31}


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else "  %s" % str(detail)[:400]))
    if not cond:
        FAILS.append(name)


def row(fall, age_min=2.0, free=140.0):
    t = time.time() - age_min * 60
    return {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)), "t": t, "free_gb": free, "fall_gb": fall,
            "window_min": 30.0, "readable": 90, "blind": 70, "top_writer_gb": 33.1, "captured": fall >= DG.FALL_GB}


def capture(r, writers=(WRITER,), open_big=()):
    return {"ts": r["ts"], "why": ["root fell %s GB within 30 min" % r["fall_gb"]], "free_gb": r["free_gb"],
            "fall_gb": r["fall_gb"], "since_last_sample_s": 600, "writers": list(writers), "open_big": list(open_big),
            "open_scan_finished": True, "readable": 90, "blind": 70}


def plant(name, growth, cap=None):
    """growth: a list of rows (or raw text, or None for no file)."""
    d = TMP / name
    d.mkdir()
    (d / "runs.jsonl").write_text("")
    if growth is not None:
        (d / "growth.jsonl").write_text(growth if isinstance(growth, str) else "".join(json.dumps(x) + "\n" for x in growth))
    if cap is not None:
        (d / "growth_capture.json").write_text(json.dumps(cap))
    return d


def cli_pass(d):
    ops = d / "ops"
    env = {**os.environ, **ENV, "RM_SCRATCH_REAP_RUNS": str(d / "runs.jsonl"), "RM_OPS_WATCH_DIR": str(ops)}
    r = subprocess.run([sys.executable, str(HERE / "ops_watch.py"), "run", "--family", "disk"], env=env, capture_output=True,
                       text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-600:]
    dg = json.loads((ops / "digest.json").read_text())
    return dg["kpis"], json.loads((ops / "alarms.json").read_text())


def alarm(alarms, key):
    return [a for k, a in alarms.items() if key in k and isinstance(a, dict)]


# Sanity probe: a quiet root reads its small fall, sane, so a distressed reading below is the fault, not a blind instrument.
q = row(9.3, free=558.6)
k, al = cli_pass(plant("quiet", [row(0.0, age_min=12), q]))
check("a quiet root reads its fall of 9.3 GB, sane", k[KEY]["m"] == "MEASURED" and k[KEY]["v"] == 9.3 and k[KEY]["class"] == "sane", k[KEY])
check("a quiet root alarms nothing", k[HOT]["v"] == 0 and k[BLIND]["v"] == 0 and not alarm(al, HOT) and not alarm(al, BLIND), al)
check("the reading names its owner and age", k[KEY]["owner"] == "Operations" and k[KEY]["max_age_min"] == MAX_MIN, k[KEY])

# The fault of the item: the 2026-11-04 fall, ~33 GB a tick, with the writer caught in the capture.
f = row(66.2)
gone = {"path": "/home/mandrake/rm/hog/big.bin", "deleted": True, "alloc_gb": 40.0, "pids": [4242]}
k, al = cli_pass(plant("fast_fall", [row(30.0, age_min=12), f], capture(f, open_big=[gone])))
a = alarm(al, HOT)
txt = json.dumps(a)
check("a fast fall reads distressed", k[KEY]["v"] == 66.2 and k[KEY]["class"] == "distressed" and k[HOT]["v"] == 1, k[KEY])
check("its alarm is raised on this pass, under its fixed item", a and NAME in txt, al)
check("the alarm names the writer: pid, unit, cwd, command", all(s in txt for s in ("4242", "rm-hog.service", "/home/mandrake/rm/hog",
                                                                                    "fill_the_disk.py")), txt[:600])
# The title is cut at 160 characters, so the full cause and the writers are read off the point itself.
pt = OW.root_growth(TMP / "fast_fall", time.time(), RULES)[HOT]["x"]
check("the full cause names the open deleted file", "big.bin" in pt["cause"], pt["cause"])
check("the writers ride on the reading", pt["writers"][0]["pid"] == 4242, pt)

# The fall holds a tick before it alarms (2026-12-31): the clone that took 54 GB was in the capture of the tick before,
# and the alarm named a smaller writer of the ringing tick. Every capture of the fall window names its writers.
first, ring = row(58.0, age_min=12), row(33.1)
clone = {**WRITER, "pid": 5555, "unit": "clone.scope", "gb": 57.25}
later = {**WRITER, "pid": 6666, "unit": "bystander.scope", "gb": 15.96}
before = {**WRITER, "pid": 7777, "unit": "old.scope", "gb": 99.0}
d = plant("held_fall", [row(0.0, age_min=50), first, ring], capture(ring, writers=[later]))
(d / "growth_captures.jsonl").write_text("".join(json.dumps(x) + "\n" for x in (
    capture(row(40.0, age_min=50), writers=[before]), capture(first, writers=[clone, later | {"gb": 1.0}]),
    capture(ring, writers=[later]))) + '{"ts": "torn')
pt = OW.root_growth(d, time.time(), RULES)[HOT]["x"]
got = [(w["pid"], w["gb"]) for w in pt["writers"]]
check("the writers of the whole fall window are named, biggest first, once each", got == [(5555, 57.25), (6666, 15.96)], got)
check("the title's first writer is the one that filled the disk", pt["cause"].startswith("pid 5555 "), pt["cause"][:200])

# A fast fall whose capture is from another tick (or absent) still alarms, and says the writer is unnamed.
old = row(40.0, age_min=40)
k, al = cli_pass(plant("stale_capture", [f], capture(old)))
check("a capture from another tick: still distressed, writer unnamed", k[HOT]["v"] == 1 and "writer unnamed" in json.dumps(alarm(al, HOT)), al)
k, al = cli_pass(plant("no_capture", [f]))
check("no capture at all: still distressed, writer unnamed", k[HOT]["v"] == 1 and "writer unnamed" in json.dumps(alarm(al, HOT)), al)
k, al = cli_pass(plant("no_writers", [f], capture(f, writers=())))
check("a capture with no readable writer says so", k[HOT]["v"] == 1 and "no readable writer" in json.dumps(alarm(al, HOT)), al)

# Under the line only (free low, no fall) is disk.root_free_gb's business, not this alarm.
k, al = cli_pass(plant("low_not_falling", [row(0.0, free=100.0)]))
check("low but not falling is not a grower", k[HOT]["v"] == 0 and not alarm(al, HOT), k[KEY])

# Line edges, held to disk_grower's capture line.
line = RANGE["classes"]["distressed"]["at_least"]
check("the distressed line is disk_grower.FALL_GB", line == DG.FALL_GB, (line, DG.FALL_GB))
check("sane under the line, distressed on it", OW.base_class(RANGE, line - 0.1) == "sane" and OW.base_class(RANGE, line) == "distressed")

# Every way of not seeing: UNMEASURED and alarmed, never sane. A stale fast fall must not read as sane either.
for name, body, says in (("missing", None, "No such file"), ("empty", "", "no row"), ("torn", '{"ts": "2026', "growth record"),
                         ("not_object", "[1]\n", "no row"), ("stale_quiet", [row(0.0, age_min=MAX_MIN + 5)], "frozen"),
                         ("stale_fall", [row(66.0, age_min=MAX_MIN + 5)], "frozen"), ("future", [row(0.0, age_min=-30)], "ahead"),
                         ("no_stamp", [{"fall_gb": 0.0}], "no stamp"), ("no_fall", [{k2: v for k2, v in row(0).items() if k2 != "fall_gb"}], "no fall_gb"),
                         ("neg_fall", [row(-1.0)], "no fall_gb"), ("bool_fall", [row(0) | {"fall_gb": True}], "no fall_gb")):
    k, al = cli_pass(plant("blind_" + name, body))
    check("%s: reads UNMEASURED, not sane" % name, k[KEY]["m"] == "UNMEASURED" and k[KEY].get("class") is None
          and says in (k[KEY].get("why") or ""), k[KEY])
    check("%s: the blind alarm stands under its own item" % name, k[BLIND]["v"] == 1 and k[BLIND]["class"] == "distressed"
          and BLIND_NAME in json.dumps(alarm(al, BLIND)), al)
    check("%s: no false grower alarm" % name, not alarm(al, HOT), al)

# A range taken out of the rules: a limit that is missing reads blind.
cut = json.loads(json.dumps(RULES))
del cut["ranges"][KEY]
p = OW.root_growth(plant("no_range", [f], capture(f)), time.time(), cut)
check("no range reads blind, never sane", p[KEY]["m"] == "UNMEASURED" and p[BLIND]["v"] == 1, p)

# The two halves agree: disk_grower.tick over a fake /proc writes what ops_watch reads.
proc = TMP / "proc"
pid = proc / "4242"
pid.mkdir(parents=True)
(pid / "stat").write_text("4242 (python3) S " + " ".join(["0"] * 18) + " 777 0 0\n")
(pid / "cgroup").write_text("0::/user.slice/user@1000.service/app.slice/rm-hog.service\n")
(pid / "cmdline").write_text("python3\0fill_the_disk.py\0")
sd = TMP / "real_tick"
sd.mkdir()
(sd / "runs.jsonl").write_text("")
os.environ["DISK_GROWER_PROC"] = str(proc)
now = time.time()


def ticks(sd, frees, gb_per_tick=33):
    """disk_grower.tick once per 10 min over frees (oldest first), the hog writing gb_per_tick each; -> the rows."""
    out = []
    for i, fr in enumerate(frees):
        (pid / "io").write_text("write_bytes: %d\n" % (1000 + i * gb_per_tick * 10 ** 9))
        out.append(DG.tick(sd, fr, 210.0, now=now - 600 * (len(frees) - 1 - i)))
    return out


# A real fill holds: 2026-11-04 fell ~33 GB every tick. The first tick's fall is captured but has not held yet; the
# second tick's has, and alarms naming the writer.
gs = ticks(sd, [578.0, 545.0, 512.0])
check("a fill's first falling tick captures, held_fall_gb 0", gs[1]["captured"] and gs[1]["fall_gb"] == 33.0
      and gs[1]["held_fall_gb"] == 0.0, gs[1])
check("its next tick holds the fall: held_fall_gb 33", gs[2]["held_fall_gb"] == 33.0, gs[2])
k, al = cli_pass(sd)
check("a real tick's capture reaches the alarm: distressed and naming pid 4242", gs[2]["captured"] and k[HOT]["v"] == 1
      and "4242" in json.dumps(alarm(al, HOT)) and "rm-hog.service" in json.dumps(alarm(al, HOT)), (gs[2], alarm(al, HOT)))
check("the reading keeps the raw fall beside the held one", k[KEY]["v"] == 33.0, k[KEY])

# OPS_ROOT_GROWER_MEASURE_CAUGHT_WRITING_QMOX: the measured 2026-11-06 sawtooth, Relentless's walled boxes made and
# reaped within a tick (growth.jsonl 10:50..11:20Z). Each dip is captured (the writer is still named in the record) but
# none held, so nothing alarms.
saw = TMP / "sawtooth"
saw.mkdir()
(saw / "runs.jsonl").write_text("")
gs = ticks(saw, [750.1, 704.4, 750.0, 708.6])
check("the sawtooth dips are captured", gs[1]["captured"] and gs[3]["captured"] and gs[3]["fall_gb"] == 41.5, gs)
check("no dip of the sawtooth held (750.1 -> 750.0 is the 0.1 left)", [g["held_fall_gb"] for g in gs] == [0.0, 0.0, 0.1, 0.1],
      [g["held_fall_gb"] for g in gs])
k, al = cli_pass(saw)
check("the sawtooth reads sane and alarms nothing", k[KEY]["m"] == "MEASURED" and k[KEY]["class"] == "sane"
      and k[HOT]["v"] == 0 and not alarm(al, HOT), (k[KEY], alarm(al, HOT)))
# ...and a dip that is still down a tick later alarms after all
saw2 = TMP / "sawtooth_held"
saw2.mkdir()
gs = ticks(saw2, [750.1, 704.4, 750.0, 708.6, 705.0])
check("the same dip, still down a tick later, holds 41.4", gs[-1]["held_fall_gb"] == 41.4, gs[-1])

# The two halves agree on growth_captures.jsonl: tick 1's big writer exits before tick 2, so tick 2's held-fall
# capture overwrites growth_capture.json with only a smaller bystander; ops_watch still names tick 1's hog first.
proc_held = TMP / "proc_held"


def put_proc(root, pid_num, start, unit, cmd, write_bytes):
    p = root / str(pid_num)
    p.mkdir(parents=True, exist_ok=True)
    (p / "stat").write_text("%d (proc) S %s %d 0 0\n" % (pid_num, " ".join(["0"] * 18), start))
    (p / "cgroup").write_text("0::/user.slice/user@1000.service/app.slice/%s\n" % unit)
    (p / "cmdline").write_text(cmd)
    (p / "io").write_text("write_bytes: %d\n" % write_bytes)


sd_held = TMP / "real_tick_held"
sd_held.mkdir()
(sd_held / "runs.jsonl").write_text("")
os.environ["DISK_GROWER_PROC"] = str(proc_held)
put_proc(proc_held, 5555, 777, "clone.scope", "git\0checkout\0main\0", 1000)
put_proc(proc_held, 6666, 888, "bystander.scope", "python3\0small_work.py\0", 1000)
DG.tick(sd_held, 600.0, 210.0, now=now - 1200)
put_proc(proc_held, 5555, 777, "clone.scope", "git\0checkout\0main\0", 1000 + 54 * 10 ** 9)
put_proc(proc_held, 6666, 888, "bystander.scope", "python3\0small_work.py\0", 1000 + 1 * 10 ** 9)
g1 = DG.tick(sd_held, 546.0, 210.0, now=now - 600)
shutil.rmtree(proc_held / "5555")
put_proc(proc_held, 6666, 888, "bystander.scope", "python3\0small_work.py\0", 1000 + 16 * 10 ** 9)
g2 = DG.tick(sd_held, 531.0, 210.0, now=now)
latest_pids = [w["pid"] for w in json.loads((sd_held / "growth_capture.json").read_text())["writers"]]
check("real tick 2 overwrote growth_capture.json with only the bystander", g1["captured"] and g2["captured"]
      and latest_pids == [6666], (g1, g2, latest_pids))
k, al = cli_pass(sd_held)
pt = OW.root_growth(sd_held, time.time(), RULES)[HOT]["x"]
got = [(w["pid"], w["gb"]) for w in pt["writers"]]
check("real disk_grower ticks carry tick 1's departed hog through growth_captures.jsonl to ops_watch",
      k[HOT]["v"] == 1 and got == [(5555, 54.0), (6666, 15.0)] and pt["cause"].startswith("pid 5555 ")
      and "5555" in json.dumps(alarm(al, HOT)) and "clone.scope" in json.dumps(alarm(al, HOT)),
      (got, pt["cause"][:200], alarm(al, HOT)))

# A planted row: held_fall_gb rules the class when present; a broken one is blind, never sane.
k, al = cli_pass(plant("held_quiet", [row(45.7) | {"held_fall_gb": 0.0}]))
check("a big fall that did not hold reads its held 0, sane", k[KEY]["v"] == 0.0 and k[HOT]["v"] == 0 and not alarm(al, HOT), k[KEY])
k, al = cli_pass(plant("held_bad", [row(45.7) | {"held_fall_gb": None}]))
check("a held_fall_gb that is no number reads UNMEASURED", k[KEY]["m"] == "UNMEASURED" and k[BLIND]["v"] == 1
      and not alarm(al, HOT), k[KEY])

if not FAILS:
    shutil.rmtree(TMP, ignore_errors=True)
print("%s: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
sys.exit(1 if FAILS else 0)
