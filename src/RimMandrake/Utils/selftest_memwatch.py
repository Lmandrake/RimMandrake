#!/usr/bin/env python3
"""Selftest for memwatch.py against a FAKE cgroup tree (no real cgroup, no toast).

Planted breaks it must catch: an oom_kill increment in a seat's tool cgroup, a shmem
crossing, a first-run baseline that must stay silent, a new seat scope compared against
zero, edge-triggering (no repeat while over, re-arm after dropping), and harness-slice
events recorded but never toastable.
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import memwatch  # noqa: E402

GB = 1024 ** 3
FAILS = []


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def make_cg(d: Path, oom_kill=0, mx=0, shmem=0, anon=1000):
    d.mkdir(parents=True, exist_ok=True)
    (d / "memory.events").write_text(f"low 0\nhigh 0\nmax {mx}\noom {oom_kill}\noom_kill {oom_kill}\noom_group_kill 0\n")
    (d / "memory.current").write_text(f"{anon + shmem}\n")
    (d / "memory.peak").write_text(f"{anon + shmem}\n")
    (d / "memory.max").write_text("max\n")
    (d / "memory.swap.current").write_text("0\n")
    (d / "memory.stat").write_text(f"anon {anon}\nfile {shmem}\nshmem {shmem}\nfile_dirty 0\nfile_writeback 0\n")
    (d / "memory.pressure").write_text("some avg10=1.50 avg60=0 avg300=0 total=0\nfull avg10=0.00 avg60=0 avg300=0 total=0\n")


def host_tests():
    """Host sampling is retired (design 08 P5): the flag and argument are still accepted, nothing is sampled."""
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        seats = t / "claude-seats.slice"
        make_cg(seats)
        state = t / "state"
        calls = []
        memwatch.check([seats], [], state, 2.0, False, now=1000.0, host_fn=lambda ps: calls.append(1))
        ok(not calls, "host_fn is ignored")
        lines = (state / "samples.jsonl").read_text().splitlines()
        ok(all("host" not in json.loads(x) for x in lines), "no host block in sample lines")
        ok(memwatch.main(["host", "--state-dir", str(state)]) == 0, "host subcommand still exits 0")


def fleet_tests():
    """The seat windows' presence stamp: alive -> stamped with names; only a -p run -> no stamp; none but a plan stop
    -> stamped, excused. Danger guarded: the 2026-12-21 08:00 PST fleet stop went unseen until the owner looked."""
    import subprocess as sp
    import time as _t
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        seats, state, notice = td / "claude-seats.slice", td / "state", td / "notice.json"
        run = sp.Popen([sys.executable, "-c", "import time; time.sleep(60)", "-p", "--model", "x"])
        win = sp.Popen([sys.executable, "-c", "import time; time.sleep(60)", "--remote-control", "CONDUCTOR"])
        try:
            (seats / "claude-seat-BENCH-rm-detached-x-1.scope").mkdir(parents=True)
            (seats / "claude-seat-BENCH-rm-detached-x-1.scope" / "cgroup.procs").write_text("%d\n" % run.pid)
            _t.sleep(0.3)
            ok(memwatch.record_fleet(seats, state, 1.0, notice) is None and not (state / memwatch.FLEET_FILE).exists(),
               "fleet: a detached -p run is no window; with no plan stop nothing is stamped (the stamp ages)")
            notice.write_text(json.dumps({"state": "stop", "why": "no account can take over"}))
            r = memwatch.record_fleet(seats, state, 2.0, notice)
            ok(r and r["windows"] == [] and "no account" in r.get("excused", ""), f"fleet: a plan stop is stamped, excused: {r}")
            notice.write_text(json.dumps({"state": "normal"}))
            r = memwatch.record_fleet(seats, state, 2.5, notice)
            on_disk = json.loads((state / memwatch.FLEET_FILE).read_text())
            ok(r is None and on_disk["t"] == 2.0,
               f"fleet: non-stop notice with no window stamps nothing (existing stamp ages): {r}, {on_disk}")
            (seats / "claude-seat-unknown-2.scope" / "seat").mkdir(parents=True)
            (seats / "claude-seat-unknown-2.scope" / "seat" / "cgroup.procs").write_text("%d\n" % win.pid)
            r = memwatch.record_fleet(seats, state, 3.0, notice)
            on_disk = json.loads((state / memwatch.FLEET_FILE).read_text())
            ok(r and r["windows"] == ["CONDUCTOR"] and on_disk["t"] == 3.0 and "excused" not in on_disk,
               f"fleet: a --remote-control window in a nested cgroup is found by name and stamped: {on_disk}")
        finally:
            run.kill()
            win.kill()


def run_tests():
    """The tmux runs (HanSolo) are watched beside the seats: on 2026-12-22 one took 58 GB and no reading named it."""
    ok(any(str(r).endswith("/app.slice/app-tmux.slice") for r in memwatch.DEFAULT_ROOTS), "the tmux runs' slice is a default root")


def main():
    run_tests()
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        seats = t / "claude-seats.slice"
        harness = t / "rm-harness.slice"
        tmpfs = t / "fake_tmp"
        (tmpfs / "sub").mkdir(parents=True)
        (tmpfs / "sub" / "big.bin").write_bytes(b"x" * 300_000)
        (tmpfs / "small.txt").write_bytes(b"x" * 10)
        state = t / "state"
        scope = seats / "claude-seat-BENCH-111.scope"
        make_cg(seats, oom_kill=24)
        make_cg(scope, oom_kill=5)
        make_cg(scope / "claude-code-bash", oom_kill=5)
        make_cg(scope / "seat")
        make_cg(harness, oom_kill=3)
        roots, mounts = [seats, harness], [str(tmpfs)]

        ev = memwatch.check(roots, mounts, state, 2.0, False)
        ok(ev == [], "first run baselines silently despite historical counts")
        ok((state / "state.json").exists() and (state / "samples.jsonl").exists(), "state and sample written")

        ev = memwatch.check(roots, mounts, state, 2.0, False)
        ok(ev == [], "no change -> no events")

        make_cg(scope / "claude-code-bash", oom_kill=6, mx=10)
        make_cg(scope, oom_kill=6, mx=10)
        make_cg(seats, oom_kill=25, mx=10)
        ev = memwatch.check(roots, mounts, state, 2.0, False)
        kills = [e for e in ev if e["kind"] == "oom_kill"]
        ok(len(kills) == 3 and all(e["delta"] == 1 and e["toast"] for e in kills),
           f"oom_kill +1 seen on tool cgroup, scope and slice, all toastable ({len(kills)})")
        ok(any(e["cgroup"].endswith("/claude-code-bash") and e["seat"] == "BENCH" for e in kills),
           "tool cgroup event names seat BENCH")
        maxes = [e for e in ev if e["kind"] == "max"]
        ok(maxes and not any(e["toast"] for e in maxes), "max increments recorded, not toasted")
        top = kills[0].get("top_tmpfs") or []
        ok(top and top[0]["path"].endswith("sub/big.bin"), f"largest tmpfs file named first ({top[:1]})")

        make_cg(scope, oom_kill=6, mx=10, shmem=3 * GB)
        ev = memwatch.check(roots, mounts, state, 2.0, False)
        sh = [e for e in ev if e["kind"] == "shmem"]
        ok(len(sh) == 1 and sh[0]["shmem_gb"] == 3.0 and sh[0]["toast"], "shmem crossing 2 GB alerts once")
        ev = memwatch.check(roots, mounts, state, 2.0, False)
        ok(not [e for e in ev if e["kind"] == "shmem"], "shmem still over -> no repeat (edge-triggered)")
        make_cg(scope, oom_kill=6, mx=10, shmem=0)
        memwatch.check(roots, mounts, state, 2.0, False)
        make_cg(scope, oom_kill=6, mx=10, shmem=3 * GB)
        ev = memwatch.check(roots, mounts, state, 2.0, False)
        ok(len([e for e in ev if e["kind"] == "shmem"]) == 1, "re-armed after dropping below")

        new = seats / "claude-seat-FOUNDRY-222.scope"
        make_cg(new, oom_kill=1)
        ev = memwatch.check(roots, mounts, state, 2.0, False)
        ok(any(e["cgroup"].endswith("FOUNDRY-222.scope") and e["kind"] == "oom_kill" for e in ev),
           "new seat scope compared against zero")

        make_cg(harness, oom_kill=4)
        ev = memwatch.check(roots, mounts, state, 2.0, False)
        h = [e for e in ev if e["cgroup"] == "rm-harness.slice"]
        ok(h and not any(e["toast"] for e in h), "harness oom_kill recorded, never toasted")

        lines = (state / "events.jsonl").read_text().splitlines()
        ok(all(json.loads(x)["ts"] for x in lines), f"events.jsonl parses ({len(lines)} lines)")

        ok(memwatch.main(["--root", str(seats), "--tmpfs", str(tmpfs), "--state-dir", str(state), "--no-toast", "--no-host"]) == 0,
           "CLI runs")
    host_tests()
    fleet_tests()
    print(f"{'FAIL' if FAILS else 'PASS'} selftest_memwatch: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
