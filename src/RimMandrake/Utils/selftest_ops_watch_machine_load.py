#!/usr/bin/env python3
"""selftest_ops_watch_machine_load.py -- ops watch rings when a machine's load stays over its line.

Page: design/specs/2026-11-29-machine-load-watch/boundary.md (item
RIMMANDRAKE_WATCH_MACHINE_LOAD_OPS_MEASURES_NONE_HAND_LAUNCHES_SKIP). Each case stands in every machine's reading
(RM_OPS_LOADAVG: what `cat /proc/loadavg; nproc` prints), runs the real `ops_watch.py run --family disk` CLI into a temp
store on the rules fixture, and reads what the pass wrote. Nothing is filed: alarms.json holds a crossing as PENDING.
The loads are set from distinct launch and alarm lines in a typed temporary control store. No ssh runs."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
import ops_watch as OW  # noqa: E402
import machine_line as ML  # noqa: E402
import control as C  # noqa: E402
import control_settings as CS  # noqa: E402

_TEMP = tempfile.TemporaryDirectory(prefix="selftest_ops_load_")
TMP = Path(_TEMP.name)
# Each disk CLI and in-process reader sees the same typed fixture, independent of live steering.
os.environ["RM_CONTROL_DB"] = str(TMP / "control.db")
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ.pop("RM_CONTROL_SNAPSHOT", None)
C.init(seed_settings=False)
CS.seed_fixture_store(os.environ["RM_CONTROL_DB"])
CS.set_values({"ticket_lane.machine_load_per_core": 1.0, "ticket_lane.alarm_load_per_core": 2.0},
              "stage separate launch and alarm lines for the load-watch selftest")
FAILS = []
KEY = OW.LOAD_KEY
RULES = json.loads((FIXTURE_ROOT / "Utils/ops_watch_rules.json").read_text(encoding="utf-8"))
TG = [t for t in RULES["targets"] if isinstance(t, dict) and t.get("key") == KEY]
LAUNCH_PER = float(ML.line_of(14)[1])
PER = float(ML.alarm_line_of(14)[1])
# the hosts as Archmagi reads them: on a host itself (this test on SteveDesktop) its own name is "here", not a host
import socket  # noqa: E402
_real_hostname = socket.gethostname
socket.gethostname = lambda: "archmagi-selftest"
try:
    HOSTS = [k for k, _n, _t in OW.load_hosts() if k != "here"]
    DOORS = {k: t for k, _n, t in OW.load_hosts() if k != "here"}
finally:
    socket.gethostname = _real_hostname
ENV = {"RM_POOL_ROOT": str(TMP / "pool"), "RM_SCRATCH_ROOT": str(TMP / "scratch"), "RM_OBJSTORE_STATE": str(TMP / "objstore"),
       "RM_SESSION_GLOB": str(TMP / "none/*"), "RM_OPS_DISKS": "root=/", "RM_OPS_WHEA_EVENTS": str(TMP / "whea.txt")}
(TMP / "pool").mkdir()
(TMP / "scratch").mkdir()
(TMP / "whea.txt").write_text("END|0\r\n", encoding="utf-8")


def check(name, cond, detail=""):
    print(("PASS  " if cond else "FAIL  ") + name + ("" if cond else "  %s" % str(detail)[:600]))
    if not cond:
        FAILS.append(name)


def text(l1, l5, l15, cores):
    return "%.2f %.2f %.2f 3/900 12345\n%d\n" % (l1, l5, l15, cores)


def quiet(cores):
    return text(0.5, 0.5, 0.5, cores)


def cli_pass(name, readings):
    """readings: {machine key: text}; a key left out reads blind. -> (the pass's points from status.json, alarms.json,
    digest_blind.md)."""
    d = TMP / name
    d.mkdir()
    (d / "runs.jsonl").write_text("")
    ops = d / "ops"
    env = {**os.environ, **ENV, "RM_SCRATCH_REAP_RUNS": str(d / "runs.jsonl"), "RM_OPS_WATCH_DIR": str(ops),
           "RM_OPS_LOADAVG": json.dumps(readings)}
    env.pop("METRONOME_DEADLINE", None)
    r = subprocess.run([sys.executable, str(HERE / "ops_watch.py"), "run", "--family", "disk"], env=env,
                       capture_output=True, text=True, timeout=600)   # hang guard: a disk pass reads in seconds
    assert r.returncode == 0, r.stderr[-800:]
    pts = json.loads((ops / "status.json").read_text())["points"]
    kpis = json.loads((ops / "digest.json").read_text())["kpis"]
    check("%s: the digest holds the pass's load points" % name, all(k in kpis for k in pts if k.startswith("disk.load")),
          sorted(kpis)[:20])
    blind = (ops / "digest_blind.md").read_text() if (ops / "digest_blind.md").exists() else ""
    return pts, json.loads((ops / "alarms.json").read_text()), blind


def alarms_for(al):
    return [a for k, a in al.items() if KEY in k and isinstance(a, dict)]


def all_quiet():
    return dict({"here": quiet(14)}, **{h: quiet(18) for h in HOSTS})


def t_a_load_that_stays_over_the_line_rings_one_alarm():
    line = PER * 14
    k, al, _b = cli_pass("over", dict(all_quiet(), here=text(line + 9, line + 6, line + 2, 14)))
    pt = k.get(KEY) or {}
    check("over: disk.load_over_line reads 1, MEASURED", pt.get("m") == "MEASURED" and pt.get("v") == 1, pt)
    cause = str((pt.get("x") or {}).get("cause"))
    check("over: the cause names the machine, its loads and the line",
          (socket.gethostname() or "this machine") in cause
          and all("%d min %.1f" % (minutes, line + offset) in cause for minutes, offset in ((1, 9), (5, 6), (15, 2)))
          and ("alarm line of %g" % line) in cause, cause)
    check("over: the alarms file holds the alarm", len(alarms_for(al)) == 1, al)


def t_a_burst_that_has_not_stayed_rings_nothing():
    line = PER * 14
    k, al, _b = cli_pass("burst", dict(all_quiet(), here=text(line + 9, line + 3, line - 4, 14)))
    pt = k.get(KEY) or {}
    check("burst: 5 min over, 15 min under reads 0, MEASURED", pt.get("m") == "MEASURED" and pt.get("v") == 0, pt)
    check("burst: no alarm", not alarms_for(al), al)


def t_a_machine_that_cannot_be_read_is_unmeasured_never_zero():
    k, al, _b = cli_pass("blind_all", {})
    pt = k.get(KEY) or {}
    check("blind: no machine read -> disk.load_over_line UNMEASURED", pt.get("m") == "UNMEASURED", pt)
    check("blind: no machine read -> disk.load5_here UNMEASURED", (k.get("disk.load5_here") or {}).get("m") == "UNMEASURED",
          k.get("disk.load5_here"))
    check("blind: no alarm from a blind reading", not alarms_for(al), al)
    k, al, _b = cli_pass("blind_bad", {"here": "garbage\n"})
    check("blind: a reading that does not parse is UNMEASURED, not 0",
          (k.get("disk.load5_here") or {}).get("m") == "UNMEASURED", k.get("disk.load5_here"))
    def no_proc():
        raise OSError("no /proc")
    check("blind: machine_line.read_local says an unreadable load",
          "could_not_look" in ML.read_local(getloadavg=no_proc, cpu_count=lambda: 4))


def in_process(readings):
    """load_reading on this process's clock with every reading stood in and this machine named as Archmagi is."""
    old = os.environ.get("RM_OPS_LOADAVG")
    os.environ["RM_OPS_LOADAVG"] = json.dumps(readings)
    socket.gethostname = lambda: "archmagi-selftest"
    try:
        return OW.load_reading(0)
    finally:
        socket.gethostname = _real_hostname
        if old is None:
            del os.environ["RM_OPS_LOADAVG"]
        else:
            os.environ["RM_OPS_LOADAVG"] = old


def t_each_host_is_read_at_its_own_line():
    check("hosts: list_dispatch.json names at least one host, each with an ssh door", bool(HOSTS) and all(DOORS.values()),
          DOORS)
    if not HOSTS:
        return
    h = HOSTS[0]
    line = PER * 18
    k = in_process(dict(all_quiet(), **{h: text(line + 5, line + 4, line + 1, 18)}))
    check("hosts: a host over its own line (18 cores) counts while here is quiet", (k.get(KEY) or {}).get("v") == 1, k)
    hp = k.get("disk.load5_%s" % h) or {}
    check("hosts: the host's point carries its cores and distinct launch and alarm lines",
          (hp.get("x") or {}).get("cores") == 18
          and (hp.get("x") or {}).get("line") == LAUNCH_PER * 18
          and (hp.get("x") or {}).get("alarm_line") == line, hp)
    mid = PER * 14 + 1      # over 14 cores' line, under 18 cores' line
    k = in_process(dict(all_quiet(), **{h: text(mid, mid, mid, 18)}))
    check("hosts: a load over 14 cores' line but under the host's own 18 cores' line counts nothing",
          (k.get(KEY) or {}).get("v") == 0, k.get(KEY))
    k = in_process({"here": quiet(14)})
    pt = k.get(KEY) or {}
    check("hosts: a host that cannot be read is named under unread, the rest still measured",
          pt.get("m") == "MEASURED" and pt.get("v") == 0 and len((pt.get("x") or {}).get("unread") or []) == len(HOSTS)
          and (k.get("disk.load5_%s" % h) or {}).get("m") == "UNMEASURED", pt)
    socket.gethostname = lambda: h
    try:
        here_is_host = [x for x, _n, _t in OW.load_hosts()]
    finally:
        socket.gethostname = _real_hostname
    check("hosts: on the host itself, the host is read once, as here", here_is_host == ["here"], here_is_host)


def t_a_pass_off_the_live_store_never_reaches_a_real_host():
    if not HOSTS:
        check("off-live: (no host to read)", False, HOSTS)
        return
    ran, real_run = [], OW.subprocess.run
    old = {k: os.environ.get(k) for k in ("RM_OPS_LOADAVG", "RM_OPS_WATCH_DIR")}
    os.environ.pop("RM_OPS_LOADAVG", None)
    os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "off_live")
    OW.subprocess.run = lambda *a, **k: ran.append(a) or (_ for _ in ()).throw(AssertionError("ssh ran"))
    socket.gethostname = lambda: "archmagi-selftest"
    try:
        with patch.object(os, "getloadavg", return_value=(0.5, 0.5, 0.5)):
            k = OW.load_reading(0)
    finally:
        OW.subprocess.run, socket.gethostname = real_run, _real_hostname
        for n, v in old.items():
            if v is None:
                os.environ.pop(n, None)
            else:
                os.environ[n] = v
    hp = k.get("disk.load5_%s" % HOSTS[0]) or {}
    check("off-live: a pass on a temp store runs no ssh and reads the host UNMEASURED, saying why",
          not ran and hp.get("m") == "UNMEASURED" and "not the live store" in str(hp.get("why")), (ran, hp))
    check("off-live: this machine is still read", (k.get("disk.load5_here") or {}).get("m") == "MEASURED",
          k.get("disk.load5_here"))


def t_the_load_series_reaches_the_digest():
    k, _al, blind = cli_pass("digest", all_quiet())
    check("digest: disk.load5_here and disk.load_over_line are KPIs of the pass",
          (k.get("disk.load5_here") or {}).get("m") == "MEASURED" and (k.get(KEY) or {}).get("v") == 0, k.get(KEY))
    check("digest: the token-blind allow-list names the load keys",
          {KEY, "disk.load5_here"} <= OW.BLIND_KEYS and all("disk.load5_%s" % h in OW.BLIND_KEYS for h in HOSTS), HOSTS)
    check("digest: the blind digest shows the load", "load here 0.5 (5 min), machines over their load line 0" in blind,
          blind[:400])


def t_the_line_is_the_lanes_own():
    check("line: per core times cores", ML.line_of(14, {"machine_load_per_core": 1})[0] == 14.0
          and ML.line_of(18, {"machine_load_per_core": 2})[0] == 36.0)
    check("line: the shipped key is the lane gate's key (list_dispatch.machine_load reads machine_load_per_core)",
          "machine_load_per_core" in (HERE.parent / "rimflow" / "list_dispatch.py").read_text(encoding="utf-8")
          and ML.line_of(14)[0] == LAUNCH_PER * 14, ML.line_of(14))
    for bad in ({}, {"machine_load_per_core": 0}, {"machine_load_per_core": "two"}):
        ln, _p, why = ML.line_of(14, bad)
        check("line: %r is no line, with its cause" % (bad,), ln is None and why, why)
    ln, _p, why = ML.line_of(None, {"machine_load_per_core": 1})
    check("line: no core count is no line, with its cause", ln is None and "core" in why, why)
    over, _w = ML.sustained_over({"load1": 1, "load5": 14, "load15": 14, "cores": 14}, {"machine_load_per_core": 1})
    check("line: at the line counts as over (the lane gate's >=)", over is True)


def t_the_alarm_reads_its_own_line():
    """Its cases live in selftest_ops_alarm_line.py (the outcome check of RELAPSE_DISK_FIX_DIED_TWICE); run whole here."""
    r = subprocess.run([sys.executable, str(HERE / "selftest_ops_alarm_line.py")], capture_output=True, text=True,
                       timeout=900)   # hang guard: its one disk pass reads in seconds
    check("alarm line: selftest_ops_alarm_line.py passes", r.returncode == 0,
          "\n".join(ln for ln in (r.stdout + r.stderr).splitlines() if not ln.startswith("PASS"))[-600:])


def t_the_alarm_name_mints():
    check("target: one alarm target on disk.load_over_line, > 0, MEASURED only",
          len(TG) == 1 and TG[0].get("alarm") is True and TG[0]["op"] == ">" and TG[0]["value"] == 0
          and TG[0].get("marks") == ["MEASURED"], TG)
    why = TG[0].get("why", "") if TG else ""
    check("target: the fixture explanation names the alarm setting and its launch-line fallback",
          why.find("alarm_load_per_core") >= 0
          and why.find("alarm_load_per_core") < why.find("machine_load_per_core"), why)
    if TG:
        import ops_ledger as PC
        n = "%s_%s" % (TG[0]["name"], OW.alarm_twist(TG[0]["name"]))
        probs = PC._model().mint_problems(n, set())
        check("target: its item name mints as filed (%s)" % n, not probs, probs)


def t_one_windows_spike_on_a_host_rings_nothing_but_a_held_load_does():
    """A host's Windows-side reading is one sample; the 5 and 15 minute loads smooth it across passes
    (ops_watch._smooth_machine_reading). SteveDesktop 2026-12-13: one 36-45 sample rang MACHINE_LOAD three times."""
    if not HOSTS:
        check("spike: a host exists", False, HOSTS)
        return
    h = HOSTS[0]
    old_dir = os.environ.get("RM_OPS_WATCH_DIR")
    os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "spike_ops")

    def win(busy, queue):
        return "WIN\n%.2f %.2f 18\n0.10 0.10 0.10 1/1 1\n18\n" % (busy, queue)
    try:
        def at(t, busy, queue):
            return in_process_at(dict(all_quiet(), **{h: win(busy, queue)}), t)
        k = at(1000.0, 5.0, 0.0)
        check("spike: a quiet first pass reads 0", (k.get(KEY) or {}).get("v") == 0, k.get(KEY))
        k = at(1600.0, 100.0, 22.0)
        pt = k.get("disk.load5_%s" % h) or {}
        check("spike: one sample far over the line rings nothing", (k.get(KEY) or {}).get("v") == 0, k.get(KEY))
        check("spike: the point keeps the instant sample as load1, over the alarm line",
              (pt.get("x") or {}).get("load1", 0) >= (pt.get("x") or {}).get("alarm_line", 1e9), pt)
        for t in (2200.0, 2800.0, 3400.0, 4000.0):
            k = at(t, 100.0, 22.0)
        check("spike: the same load held over several passes rings", (k.get(KEY) or {}).get("v") == 1, k.get(KEY))
    finally:
        if old_dir is None:
            os.environ.pop("RM_OPS_WATCH_DIR", None)
        else:
            os.environ["RM_OPS_WATCH_DIR"] = old_dir


def t_one_sample_over_the_line_rings_nothing():
    """Guardian 2026-12-25: 25.9 at 15:40:28Z (15 min 25.87), then one sample of 47.0 at 15:51:53Z rang: a pass comes
    about every 11 minutes, so that one sample lifted the 5 minute load to 44.7 and the 15 minute load to 37.1."""
    if not HOSTS:
        check("spike: a host exists", False, HOSTS)
        return
    h = HOSTS[0]
    old_dir = os.environ.get("RM_OPS_WATCH_DIR")
    os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "one_sample_ops")

    def at(t, busy, queue):
        return in_process_at(dict(all_quiet(), **{h: "WIN\n%.2f %.2f 18\n0.10 0.10 0.10 1/1 1\n18\n" % (busy, queue)}), t)
    try:
        at(10000.0, 100.0, 8.0)
        at(10600.0, 100.0, 8.0)
        k = at(11285.0, 100.0, 29.0)
        pt = k.get("disk.load5_%s" % h) or {}
        check("spike: the averages over the line on one sample from a busy host under it ring nothing",
              (k.get(KEY) or {}).get("m") == "MEASURED" and (k.get(KEY) or {}).get("v") == 0
              and (pt.get("x") or {}).get("load15", 0) >= (pt.get("x") or {}).get("alarm_line", 1e9)
              and (pt.get("x") or {}).get("over") is False, (k.get(KEY), pt))
        k = at(11900.0, 100.0, 29.0)
        check("spike: the next sample over the line rings: the load held", (k.get(KEY) or {}).get("v") == 1, k.get(KEY))
    finally:
        if old_dir is None:
            os.environ.pop("RM_OPS_WATCH_DIR", None)
        else:
            os.environ["RM_OPS_WATCH_DIR"] = old_dir


def t_one_sample_after_a_gap_rings_nothing():
    """The averages restart at one sample after a gap over 15 minutes; that sample rings only beside an earlier one."""
    if not HOSTS:
        check("gap: a host exists", False, HOSTS)
        return
    h = HOSTS[0]
    old_dir = os.environ.get("RM_OPS_WATCH_DIR")
    os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "gap_ops")

    def at(t, busy, queue):
        return in_process_at(dict(all_quiet(), **{h: "WIN\n%.2f %.2f 18\n0.10 0.10 0.10 1/1 1\n18\n" % (busy, queue)}), t)
    try:
        at(4000.0, 100.0, 22.0)
        k = at(9000.0, 100.0, 22.0)
        check("gap: one sample over the line after a gap over HELD_GAP_MAX_S rings nothing (no sample beside it says it held)",
              (k.get(KEY) or {}).get("m") == "MEASURED" and (k.get(KEY) or {}).get("v") == 0, k.get(KEY))
        k = at(9600.0, 100.0, 22.0)
        check("gap: the next sample over the line rings: the load held", (k.get(KEY) or {}).get("v") == 1, k.get(KEY))
        # Guardian 2026-12-23: 34.2 at 10:17:58Z, Windows unread at 10:27Z, 45.1 at 10:39:31Z rang on that one sample
        at(20000.0, 100.0, 16.2)
        k = at(21293.0, 100.0, 27.1)
        pt = k.get("disk.load5_%s" % h) or {}
        check("gap: 34.2, a pass with no Windows reading, then 45.1 rings nothing", (k.get(KEY) or {}).get("v") == 0, k.get(KEY))
        check("gap: the machine's point says over False too, and keeps the sample", (pt.get("x") or {}).get("over") is False
              and round((pt.get("x") or {}).get("load1", 0), 1) == 45.1, pt)
        # a jam that takes every other Windows reading still rings: the samples on both sides of the gap are over the line
        k = at(22600.0, 100.0, 27.1)
        check("gap: samples over the line on both sides of a 22 minute gap ring", (k.get(KEY) or {}).get("v") == 1, k.get(KEY))
        os.remove(TMP / "gap_ops" / "load_smooth.json")
        k = at(30000.0, 100.0, 27.1)
        check("gap: the first sample ever, over the line, rings nothing", (k.get(KEY) or {}).get("v") == 0, k.get(KEY))
    finally:
        if old_dir is None:
            os.environ.pop("RM_OPS_WATCH_DIR", None)
        else:
            os.environ["RM_OPS_WATCH_DIR"] = old_dir


def t_a_jammed_disk_holds_launches_when_windows_cannot_be_read():
    """Guardian 2026-12-23 11:28Z: no Windows line, WSL load 21.31, io full avg60=71.90; its launch line was 22.5."""
    jam = ("WIN\n21.31 21.36 23.66 4/998 1\n18\nsome avg10=0.00 avg60=0.00 avg300=0.27 total=1\n"
           "full avg10=71.65 avg60=71.90 avg300=68.65 total=1\n")
    cfg = {"machine_load_per_core": 1.25}
    over, why = ML.over_line(ML.parse(jam), cfg)
    check("jam: a host whose disk is jammed reads over the launch line with no Windows reading", over is True, why)
    held, _note = ML.hand_hold(ML.parse(jam), cfg)
    check("jam: a hand launch there holds", bool(held), held)
    over, why = ML.over_line(ML.parse(jam.replace("avg60=71.90", "avg60=3.00")), cfg)
    check("jam: the same answer with a working disk is under the line", over is False, why)


def _host_text(busy, queue, disk_queue, load1, io_full):
    """What machine_line.REMOTE_CMD prints on an 18 CPU host with these readings."""
    return ("WIN\n%.2f %.2f 18 %.2f\n%.2f %.2f %.2f 4/998 1\n18\nsome avg10=0.00 avg60=0.00 avg300=0.27 total=1\n"
            "full avg10=41.00 avg60=%.2f avg300=12.00 total=1\n" % (busy, queue, disk_queue, load1, load1, load1, io_full))


def t_a_stall_beside_a_calm_disk_adds_nothing():
    """Guardian, 2026-12-25 about 6:50 PM PST: no hand launch holds on its three readings, nor on the worst of each."""
    cfg = {"machine_load_per_core": 1.25}
    for busy, queue, stall in ((64.0, 2.3, 13.7), (62.0, 0.0, 13.4), (56.0, 0.0, 20.4), (64.0, 2.3, 20.4)):
        r = ML.parse(_host_text(busy, queue, 0.9, 7.0, stall))
        held, _note = ML.hand_hold(r, cfg)
        check("calm disk: %.0f%% busy with a stall of %.1f reads as its busy CPUs and queue, and holds nothing" % (busy, stall),
              held is None and abs(r["load1"] - (busy * 0.18 + queue)) < 1e-6, (r, held))


def t_a_jammed_disk_closes_the_line_with_idle_cpus():
    """SteveDesktop, 2026-12-12 12:13 PM PST: 20% busy, stall 68, disk queue 16 to 54; 51 tasks blocked at 11:15 AM."""
    cfg = {"machine_load_per_core": 1.25}
    for name, dq, load1 in (("disk queue 16", 16.0, 7.0), ("disk queue 54", 54.0, 7.0), ("51 blocked tasks", 0.9, 54.6)):
        held, _note = ML.hand_hold(ML.parse(_host_text(20.05, 0.0, dq, load1, 68.01)), cfg)
        check("jammed disk: %s with idle CPUs holds a hand launch" % name, bool(held), held)


def in_process_at(readings, now):
    old = os.environ.get("RM_OPS_LOADAVG")
    os.environ["RM_OPS_LOADAVG"] = json.dumps(readings)
    socket.gethostname = lambda: "archmagi-selftest"
    try:
        return OW.load_reading(now)
    finally:
        socket.gethostname = _real_hostname
        if old is None:
            del os.environ["RM_OPS_LOADAVG"]
        else:
            os.environ["RM_OPS_LOADAVG"] = old


def main():
    t_a_load_that_stays_over_the_line_rings_one_alarm()
    t_a_burst_that_has_not_stayed_rings_nothing()
    t_a_machine_that_cannot_be_read_is_unmeasured_never_zero()
    t_each_host_is_read_at_its_own_line()
    t_one_windows_spike_on_a_host_rings_nothing_but_a_held_load_does()
    t_one_sample_after_a_gap_rings_nothing()
    t_one_sample_over_the_line_rings_nothing()
    t_a_jammed_disk_holds_launches_when_windows_cannot_be_read()
    t_a_stall_beside_a_calm_disk_adds_nothing()
    t_a_jammed_disk_closes_the_line_with_idle_cpus()
    t_a_pass_off_the_live_store_never_reaches_a_real_host()
    t_the_load_series_reaches_the_digest()
    t_the_line_is_the_lanes_own()
    t_the_alarm_reads_its_own_line()
    t_the_alarm_name_mints()
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
