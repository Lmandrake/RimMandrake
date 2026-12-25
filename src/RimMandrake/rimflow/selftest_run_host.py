#!/usr/bin/env python3
"""selftest_run_host.py: one test per promise of design/specs/2026-11-24-run-on-steve/boundary.md. Offline.

The second half (wsl_door .. host_account_gate) was written red first for
RIMMANDRAKE_FINISH_STEVE_HOST_LAUNCH_NEVER_RAN_ON_REAL_MACHINE: the measured live read of 2026-11-24 10:06 AM PST read
no fact at all (Windows door, no login PATH, a brief path on Archmagi, a clone nobody made, account names in code).
"""
import json
import os
import re
import subprocess
import sys
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_host as R

os.environ.pop("RM_PICKED_ACCOUNT", None)      # a detached run that runs this test hands on its own account; the fixtures name theirs

GOOD = {"reachable": True, "claude": "2", "account": "a", "picked_account": "a", "push": True, "launcher": True,
        "clone": "~/rm/runs/clones/X.det", "free_gb": 9}


def P(facts=GOOD, **kw):
    kw.setdefault("budget", 5)
    return R.plan("stevedesktop", "X", "/b", facts, **kw)


def t_refused_by_name():
    assert R.plan("steve9", "X", "/b", GOOD, budget=5)["verdict"] == "REFUSED"
    assert P(dict(GOOD, account="b"))["verdict"] == "REFUSED"
    assert P(dict(GOOD, push=False))["verdict"] == "REFUSED"
    assert P(dict(GOOD, launcher=False))["verdict"] == "REFUSED"
    assert P(dict(GOOD, clone="~/rm/runner"))["verdict"] == "REFUSED"
    assert P(budget=None)["verdict"] == "REFUSED", "no spend cap is no launch, as on this machine"
    # the probe's own answer decides "no push route" (measured on SteveDesktop 2026-11-29: an alias that the host's ssh
    # config lacks prints "Could not resolve hostname <alias>"); only an answer that names neither stays unknown
    for said, want in (("git@github.com: Permission denied (publickey).", False),
                       ("ssh: Could not resolve hostname github-rimmandrake-write: Name or service not known", False),
                       ("ssh: Could not resolve hostname github.com: Temporary failure in name resolution", None)):
        host = [(p, o) for p, o in HOST if "github-rimmandrake-write" not in p] + [(r"github-rimmandrake-write", said)]
        facts = R.read_facts("SteveDesktop", "X", None, runner=Fake(host))
        assert facts["push"] is want, (said, facts["push"])
        v = R.plan("SteveDesktop", "X", "/b", facts, budget=5)["verdict"]
        assert v == ("REFUSED" if want is False else "COULD NOT LOOK"), (said, v)


def t_could_not_look_named():
    for k in GOOD:
        r = P(dict(GOOD, **{k: None}))
        assert r["verdict"] == "COULD NOT LOOK" and k in r["why"], (k, r)


def t_no_spend_stated():
    assert "max-budget-usd" not in " ".join(P()["argv"])


def t_wsl_door():
    """HOSTS goes through the WSL door; the bare alias lands in Windows PowerShell (measured 2026-11-24)."""
    door = R.HOSTS["stevedesktop"]
    assert door.endswith("stevedesktop-wsl"), door
    assert P()["argv"][:1] == ["ssh"] and door in P()["argv"]


class Fake:
    """A host: answers each ssh command by the first pattern that matches it; records every argv."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, argv, **kw):
        self.calls.append(argv)
        cmd = argv[-1]
        for pat, out in self.answers:
            if re.search(pat, cmd):
                rc, text = out if isinstance(out, tuple) else (0, out)
                return subprocess.CompletedProcess(argv, rc, text, "")
        return subprocess.CompletedProcess(argv, 127, "", "not found")


HOST = [(r"echo up", "up"), (r"claude --version", "2.1.0 (Claude Code)"),
        (r"claude-account --json status", json.dumps({"ok": True, "live": "acct1"})),
        (r"github-rimmandrake-write", "Hi! You've successfully authenticated"), (r"test -f", "yes"),
        (r"df ", "120")]


def t_login_path():
    """Every fact command runs with ~/.local/bin on PATH (claude is there only in a login shell)."""
    f = Fake(HOST)
    R.read_facts("SteveDesktop", "X", None, runner=f)
    for argv in f.calls:
        assert ".local/bin" in argv[-1], argv
        assert R.HOSTS["stevedesktop"] in argv, argv


def t_every_fact_reads():
    facts = R.read_facts("SteveDesktop", "X", None, runner=Fake(HOST))
    unread = [k for k in R.FACTS if facts.get(k) is None]
    assert not unread, unread
    assert facts["account"] == "acct1" and facts["picked_account"] == "acct1", facts
    assert facts["clone"] == "~/rm/runs/clones/X.det" and facts["launcher"] is True and facts["free_gb"] == 120
    assert R.plan("SteveDesktop", "X", "/b", facts, budget=5)["verdict"] == "REMOTE"


def t_account_from_the_machine():
    """The account is the machine's own JSON reading; the code names no account."""
    facts = R.read_facts("SteveDesktop", "X", "other", runner=Fake(HOST))
    assert facts["account"] == "acct1" and R.plan("SteveDesktop", "X", "/b", facts, budget=5)["verdict"] == "REFUSED"
    bad = Fake([(p, o) for p, o in HOST if "claude-account" not in p] + [(r"claude-account", "not json")])
    assert R.read_facts("SteveDesktop", "X", None, runner=bad)["account"] is None
    src = open(R.__file__, encoding="utf-8").read().lower()
    for name in ("lukas", "steven", "'system'"):
        assert name not in src, name


def t_launch_argv():
    """argv sends the brief over stdin and runs the host's own launcher, with the call's model and cap."""
    pl = P(model="opus", budget=12, seat="BENCH", next_act_owner="list_dispatch")
    assert pl["verdict"] == "REMOTE" and pl["stdin_path"] == "/b", pl
    cmd = pl["argv"][-1]
    for want in (".local/bin", "~/rm/list_briefs/X.md", "cd ~/rm/bench", "detached_helper.py launch", "--item X",
                 "--model opus", "--budget-usd 12", "--seat BENCH", "--next-act-owner list_dispatch", "--brief-file"):
        assert want in cmd, (want, cmd)
    assert "--model sonnet" not in cmd and "claude -p" not in cmd
    assert R.parse_unit("x\nDETACHED rm-detached-bench-x-1\n  item X") == "rm-detached-bench-x-1"
    assert R.parse_unit("REFUSED: no") is None


def t_a_remote_launch_carries_its_caller():
    """Line RIMMANDRAKE_THE_CONDUCTOR_S_LAUNCH_ORDER_OF_5A1EF942F55E: an ssh login carries none of this machine's
    environment, so the host's launcher read every `--seat BENCH` launch as the Conductor window's and gave a launched
    run's launch the Conductor's launch order. A launched run's RM_ROLE_UNIT is set on the host's launcher; the
    Conductor window's launch sets none. Red on the parent: plan() takes no role_unit."""
    pl = P(seat="BENCH", role_unit="rm-detached-bench-caller-1")
    cmd = pl["argv"][-1]
    launcher = cmd.rsplit(" && ", 1)[-1]
    assert launcher.startswith("RM_ROLE_UNIT=rm-detached-bench-caller-1 python3 "), launcher
    assert "./sync" not in launcher, launcher
    cmd = P(seat="BENCH")["argv"][-1]
    assert "RM_ROLE_UNIT" not in cmd, cmd
    assert "RM_ROLE_UNIT" not in P(seat="BENCH", role_unit="  ")["argv"][-1]
    odd = P(seat="BENCH", role_unit="x; rm -rf ~")["argv"][-1]
    assert "RM_ROLE_UNIT='x; rm -rf ~' python3" in odd, odd


def t_record_names_host_unit_item():
    rec = R.record("SteveDesktop", "X", "rm-u", "opus", 12, 100.0)
    assert rec["host"] == "SteveDesktop" and rec["unit"] == "rm-u" and rec["item"] == "X" and rec["status"] == "running"


def t_live_until_the_host_says_ended():
    """An unreadable host holds the item, and the end state comes from the host's own record."""
    import detached_helper as DH

    rec = R.record("SteveDesktop", "X", "rm-u", "opus", 12, 100.0)
    down = Fake([])
    assert R.remote_status(rec, runner=down)[0] == DH.UNIT_COULD_NOT_LOOK
    assert DH.live_status(rec, runner=down) == "running"
    up = Fake([(r"rm-u", json.dumps({"active": "active", "record": {"status": "running"}}))])
    assert R.remote_status(rec, runner=up)[0] == "running"
    done = Fake([(r"rm-u", json.dumps({"active": "inactive", "record": {"status": "finished", "outcome": "success"}}))])
    st, host_rec = R.remote_status(rec, runner=done)
    assert st == "finished" and host_rec["outcome"] == "success", (st, host_rec)
    gone = Fake([(r"rm-u", json.dumps({"active": "inactive", "record": None}))])
    assert R.remote_status(rec, runner=gone)[0] == "dead"
    assert ".local/bin" in down.calls[0][-1] and R.HOSTS["stevedesktop"] in down.calls[0]


def t_stop_runs_the_hosts_pipe():
    rec = R.record("SteveDesktop", "X", "rm-u", "opus", 12, 100.0)
    argv = R.stop_argv(rec, "kill", "he said stop it")
    assert argv[0] == "ssh" and R.HOSTS["stevedesktop"] in argv
    cmd = argv[-1]
    assert "cd ~/rm/bench" in cmd and "./pipe stop rm-u" in cmd and "--kill" in cmd and "he said stop it" in cmd, cmd
    assert "--at-easy-spot" in R.stop_argv(rec, "at_easy_spot", "w")[-1]
    try:
        R.stop_argv({"host": "nowhere", "unit": "u"}, "kill", "w")
        assert False, "an unknown host is refused"
    except ValueError:
        pass


def t_pipe_stop_routes_a_remote_unit():
    """`./pipe stop <unit>` on a unit whose record names a host runs that host's stop, and nothing here."""
    import tempfile
    import control
    import detached_helper as DH
    d = tempfile.mkdtemp(prefix="rh_selftest_")
    rec = R.record("SteveDesktop", "X", "rm-detached-remote-1", "opus", 12, 100.0)
    os.makedirs(os.path.join(d, "detached"), exist_ok=True)
    DH.write_record(rec, root=d)
    ran = []

    def runner(argv, **kw):
        ran.append(argv)
        return subprocess.CompletedProcess(argv, 0, "unit:rm-detached-remote-1 stop --kill (named): dead", "")
    out = control.remote_stop("rm-detached-remote-1", "kill", "w", root=d, runner=runner)
    assert out and out[0] == 0 and ran and "./pipe stop rm-detached-remote-1" in ran[0][-1], (out, ran)
    assert control.remote_stop("rm-not-remote", "kill", "w", root=d, runner=runner) is None


def t_host_room_for_the_lane():
    """list_dispatch places on a host only under its max_live and while its account has more than min_left_pct."""
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import list_dispatch as LD
    cfg = {"hosts": {"SteveDesktop": {"max_live": 6, "min_left_pct": 5}}}
    assert LD.host_room(cfg, {"SteveDesktop": {"live": 5, "left": 40.0}}, 0)[0] == "SteveDesktop"
    assert LD.host_room(cfg, {"SteveDesktop": {"live": 5, "left": 40.0}}, 1)[0] is None, "a same-tick launch counts"
    assert LD.host_room(cfg, {"SteveDesktop": {"live": 6, "left": 40.0}}, 0)[0] is None
    assert LD.host_room(cfg, {"SteveDesktop": {"live": 0, "left": 5.0}}, 0)[0] is None
    assert LD.host_room(cfg, {"SteveDesktop": {"live": 0, "left": None}}, 0)[0] is None, "unread left is no room"
    assert LD.host_room(cfg, {"SteveDesktop": {"live": None, "left": 50}}, 0)[0] is None, "unread live is no room"
    assert LD.host_room({}, {"SteveDesktop": {"live": 0, "left": 50}}, 0)[0] is None, "no host configured"


def t_status_reads_a_remote_run_from_its_host():
    """`detached_helper.py status` on Archmagi reads a remote run's state from its host, never from local systemd
    (measured 2026-11-24 6:33 PM PST: a live SteveDesktop run read "DEAD ... finish never ran" on Archmagi)."""
    import detached_helper as DH
    rec = R.record("SteveDesktop", "X", "rm-detached-remote-2", "opus", 12, 100.0)

    def runner(argv, **kw):
        if argv[0] == "ssh":
            return subprocess.CompletedProcess(argv, 0, json.dumps({"active": "active", "record": {"status": "running"}}), "")
        return subprocess.CompletedProcess(argv, 0, "inactive\n", "")   # local systemd has no such unit
    keep = DH.all_records
    DH.all_records = lambda *a, **k: iter([dict(rec)])
    try:
        out = DH.status(runner=runner)
        unknown = DH.status(runner=Fake([(r"rm-detached-remote-2", json.dumps({"active": "unknown"}))]))
    finally:
        DH.all_records = keep
    line = out.splitlines()[0]
    assert "DEAD" not in line and "running" in line and "Guardian" in line, line
    assert "COULD NOT LOOK" in unknown and "running" not in unknown, unknown


def t_host_live_counts_every_claude_run_there():
    """The host's live count is its own count of live rm-detached units, every run there, not only the lane runs this
    machine recorded (measured 2026-11-24 7:32 PM PST: 9 Claude runs on SteveDesktop, max_live 6, load 25 on 18 cores);
    a count that cannot be read is no room."""
    import list_dispatch as LD
    units = "\n".join("rm-detached-bench-x%d.service loaded active running x" % i for i in range(9))
    units += "\nrm-detached-bench-x0-return.service loaded active running finish"
    assert R.live_units("SteveDesktop", runner=Fake([(r"list-units", units)])) == 9
    assert R.live_units("SteveDesktop", runner=Fake([])) is None, "unreachable is could not look"
    cfg = {"hosts": {"SteveDesktop": {"max_live": 6, "min_left_pct": 5}}}
    host = Fake([(r"list-units", units), (r"claude-account", json.dumps({"live": "a"}))])
    f = LD.host_facts(cfg, {"SteveDesktop": 2}, runner=host)["SteveDesktop"]
    assert f["live"] == 9, f
    assert LD.host_room(cfg, {"SteveDesktop": dict(f, left=50.0)}, 0)[0] is None
    f = LD.host_facts(cfg, {"SteveDesktop": 2}, runner=Fake([]))["SteveDesktop"]
    assert f["live"] is None, f


def t_host_room_reads_the_hosts_own_account_gate():
    """The lane gives a host room only while the host's own `./acct can-use` lets a new run start there. Measured
    2026-11-26 3:38 AM to 7:11 AM PST: 27 bundle launches on SteveDesktop read launch_failed, each refused by the host's
    own gate ("the account steven is draining"), while the lane read 50% left over its 5% line and sent one again each
    tick. A gate that cannot be read is no room."""
    import list_dispatch as LD
    drain = ("NO: the account steven is draining (notice since 2026-11-26T03:13:24-08:00): live runs finish on it and "
             "no new run starts until the switch")
    assert R.host_gate("SteveDesktop", runner=Fake([(r"acct can-use", "yes: the notice refuses nothing")])) == (
        True, "yes: the notice refuses nothing")
    no = R.host_gate("SteveDesktop", runner=Fake([(r"acct can-use", (1, drain))]))
    assert no[0] is False and "draining" in no[1], no
    cnl = R.host_gate("SteveDesktop", runner=Fake([(r"acct can-use", (2, "COULD NOT LOOK: no notice"))]))
    assert cnl[0] is None and "COULD NOT LOOK" in cnl[1], cnl
    assert R.host_gate("SteveDesktop", runner=Fake([]))[0] is None, "unreachable is could not look"
    cfg = {"hosts": {"SteveDesktop": {"max_live": 6, "min_left_pct": 5}}}
    host = Fake([(r"list-units", ""), (r"claude-account", json.dumps({"live": "steven"})), (r"acct can-use", (1, drain))])
    f = LD.host_facts(cfg, {}, runner=host)["SteveDesktop"]
    assert f.get("gate") is False and "draining" in (f.get("gate_why") or ""), f
    got = LD.host_room(cfg, {"SteveDesktop": dict(f, live=0, left=50.0)}, 0)
    assert got[0] is None and "draining" in got[1], got
    got = LD.host_room(cfg, {"SteveDesktop": {"live": 0, "left": 50.0, "gate": None, "gate_why": "COULD NOT LOOK: x"}}, 0)
    assert got[0] is None and "could not be read" in got[1], got
    assert LD.host_room(cfg, {"SteveDesktop": {"live": 0, "left": 50.0, "gate": True}}, 0)[0] == "SteveDesktop"


def _host_home(sync_rc):
    """A fake host home: ~/rm/bench with a `sync` that exits sync_rc and a launcher that leaves a marker file."""
    import tempfile
    home = tempfile.mkdtemp(prefix="selftest_run_host_")
    bench = os.path.join(home, "rm", "bench")
    os.makedirs(os.path.join(bench, os.path.dirname(R.LAUNCHER)))
    with open(os.path.join(bench, "sync"), "w") as fh:
        fh.write("#!/bin/sh\necho 'REFUSED: the clone is dirty'\nexit %d\n" % sync_rc if sync_rc else
                 "#!/bin/sh\necho 'SYNCED aaa -> bbb'\nexit 0\n")
    os.chmod(os.path.join(bench, "sync"), 0o755)
    with open(os.path.join(bench, R.LAUNCHER), "w") as fh:
        fh.write("import sys\nopen(%r, 'w').write(' '.join(sys.argv))\nprint('DETACHED rm-detached-x-1')\n"
                 % os.path.join(home, "launched"))
    return home


def _run_remote_cmd(home, pl, brief="the brief"):
    """Run the plan's remote command in a local shell whose HOME is the fake host (the ssh door itself stripped)."""
    return subprocess.run(["bash", "-c", pl["argv"][-1]], input=brief, capture_output=True, text=True,
                          env=dict(os.environ, HOME=home))


def t_remote_launch_runs_origin_main():
    """A remote launch syncs the host's seat clone, then runs its launcher; a sync that fails runs no launcher and says
    so by name (measured 2026-11-25 2:05 PM PST: a launch ran SteveDesktop's launcher from a clone an hour behind
    origin: `unrecognized arguments: --effort high`). The brief reaches the host either way; a local launch has no
    argv."""
    cmd = P()["argv"][-1]
    assert cmd.index("cat > ") < cmd.index("./sync") < cmd.index("detached_helper.py launch"), cmd
    assert cmd.index("cd ~/rm/bench") < cmd.index("./sync"), cmd
    home = _host_home(0)
    r = _run_remote_cmd(home, P())
    assert r.returncode == 0 and "DETACHED rm-detached-x-1" in r.stdout, (r.returncode, r.stdout, r.stderr)
    assert "--item X" in open(os.path.join(home, "launched")).read()
    assert open(os.path.join(home, "rm", "list_briefs", "X.md")).read() == "the brief"
    home = _host_home(1)
    r = _run_remote_cmd(home, P())
    assert r.returncode == R.SYNC_RC and R.SYNC_FAILED in r.stdout, (r.returncode, r.stdout, r.stderr)
    assert "DETACHED" not in r.stdout and not os.path.exists(os.path.join(home, "launched")), "a launcher ran unsynced"
    assert open(os.path.join(home, "rm", "list_briefs", "X.md")).read() == "the brief", "the brief still reaches the host"
    assert R.plan("archmagi", "X", "/b", GOOD, budget=5) == {"verdict": "LOCAL", "why": "this machine", "argv": []}


def t_a_failed_sync_is_could_not_launch():
    """launch_on_host reports a sync failure as `could not launch` with its cause, rc 5 (could not look), and keeps no
    run record: it is a fault of the host's clone, not of the run or the item."""
    import argparse
    import contextlib
    import io
    import detached_helper as DH
    args = argparse.Namespace(host="stevedesktop", item="X", model="sonnet", budget_usd=5, seat="bench",
                              next_act_owner=None, effort=None)
    import tempfile
    work = tempfile.TemporaryDirectory()

    def runner(argv, **kw):
        return subprocess.CompletedProcess(argv, R.SYNC_RC, "REFUSED: the clone is dirty\n" + R.SYNC_FAILED + "\n", "")
    buf = io.StringIO()
    with work as root, patch.dict(os.environ, {"RM_DISPATCHER_STATE": root}):
        with contextlib.redirect_stdout(buf):
            rc = DH.launch_on_host(args, "brief", {}, runner=runner, reader=lambda *a: GOOD)
        remaining = DH.record_units()
    out = buf.getvalue().lower()
    assert rc == 5 and not remaining, (rc, remaining)
    assert "could not launch" in out and "seat clone could not sync" in out and "the clone is dirty" in out, out


def t_both_remote_launchers_share_the_sync():
    """The bundle path (work_bundle.remote_argv) builds its command through run_host.in_bench, the same text."""
    import work_bundle as WB
    cmd = WB.remote_argv("stevedesktop", ["A"], "w")[-1]
    assert R.in_bench("./pipe bundle A --why w") in cmd, cmd
    assert cmd.index("./sync") < cmd.index("./pipe bundle"), cmd


def t_host_ends_reach_the_conductor_log():
    """A run that ended on the host gets ONE DETACHED RUN ENDED line in this machine's Conductor log: the host's own line
    text when its record holds one, else one made from the record. A unit that already has a line gets no second one; a
    host that cannot be read writes nothing and says could not look (RIMMANDRAKE_LOG_STEVE_RUN_ENDS_FOR_CONDUCTOR_EIGHT_UNREAD:
    35 SteveDesktop ends, 2026-11-24/25, none reached the log, because the host's finish writes a path it does not have)."""
    import tempfile
    now = 2000000.0
    ends = [{"unit": "rm-old", "item": "IT_OLD", "seat": "BENCH", "status": "finished", "at": now - 900, "ended": now - 600,
             "result": "success (0 -)", "tokens": 1234, "out": "/h/rm-old.out.json", "tail": "did the old thing"},
            {"unit": "rm-new", "item": "IT_NEW", "seat": "BENCH", "status": "finished", "at": now - 500, "ended": now - 60,
             "conductor_text": "rm-new on IT_NEW (BENCH seat): the host's own words"},
            {"unit": "rm-seen", "item": "IT_SEEN", "seat": "BENCH", "status": "finished", "at": now - 500,
             "ended": now - 60, "result": "success (0 -)"}]
    with tempfile.TemporaryDirectory() as d:
        log = os.path.join(d, "log.md")
        with open(log, "w") as f:
            f.write("\n2026 - DETACHED RUN ENDED: rm-seen on IT_SEEN (BENCH seat): already here\n")
            f.write("\n2026 - DETACHED RUN ENDED: rm-old-2 on IT_OLD (BENCH seat): a different run\n")
        host = Fake([(r"all_records", json.dumps(ends))])
        rc, text = R.relay_ends("stevedesktop", now=now, runner=host, log_path=log)
        lines = [ln for ln in open(log).read().splitlines() if "DETACHED RUN ENDED" in ln]
        assert rc == 0, (rc, text)
        assert sum("DETACHED RUN ENDED: rm-old on " in ln for ln in lines) == 1, lines
        assert sum("rm-new" in ln for ln in lines) == 1, lines
        assert sum("rm-seen" in ln for ln in lines) == 1, "a unit with a line gets no second one: %r" % lines
        old = [ln for ln in lines if "DETACHED RUN ENDED: rm-old on " in ln][0]
        for want in ("IT_OLD", "Guardian", "success", "1,234", "did the old thing", "rimflow show IT_OLD"):
            assert want in old, (want, old)
        assert "the host's own words" in [ln for ln in lines if "rm-new" in ln][0]
        assert ".local/bin" in host.calls[0][-1] and R.HOSTS["stevedesktop"] in host.calls[0]
        rc, _ = R.relay_ends("SteveDesktop", now=now, runner=host, log_path=log)
        assert rc == 0 and len([ln for ln in open(log).read().splitlines() if "DETACHED RUN ENDED" in ln]) == 4, \
            "a second beat writes nothing new"
        before = open(log).read()
        rc, text = R.relay_ends("SteveDesktop", now=now, runner=Fake([]), log_path=log)
        assert rc == 5 and "COULD NOT LOOK" in text and open(log).read() == before, (rc, text)
        rc, text = R.relay_ends("steve9", now=now, runner=host, log_path=log)
        assert rc == 2 and open(log).read() == before, (rc, text)


def t_host_end_wakes_the_conductor_here_once():
    """A Conductor-seat run that ended on the host, whose own finish found no live window there, posts ONE run-end wake
    on this machine, carrying the host's WHOLE last message (its result file is not on this machine); a second beat
    posts none, and a scan run or a run whose host window took the wake posts none
    (RIMMANDRAKE_WAKE_CONDUCTOR_ON_STEVEDESKTOP_RUN_END_FOUR_UNSEEN: four SteveDesktop ends, 2026-11-29, unseen by the wake)."""
    import tempfile
    import run_end_wake as RW
    now = 2000000.0
    whole = "LAST MESSAGE " + "x" * 5000 + " END OF IT"
    ends = [{"unit": "rm-a", "item": "IT_A", "seat": "BENCH", "status": "finished", "at": now - 900, "ended": now - 60,
             "result": "success (exited 0)", "out": "/h/rm-a.out.json", "conductor_text": "rm-a on IT_A (BENCH seat): ok",
             "wake_step": "wake none: no live Conductor window (the log line stands)", "owed_close": "close IT_A"},
            {"unit": "rm-woken", "item": "IT_W", "seat": "BENCH", "status": "finished", "at": now - 900, "ended": now - 60,
             "result": "success (exited 0)", "conductor_text": "rm-woken on IT_W (BENCH seat): ok",
             "wake_step": "wake /h/run_end_wake/pending/rm-woken.json"},
            {"unit": "rm-scan", "item": "IT_S", "seat": "BENCH", "status": "finished", "at": now - 900, "ended": now - 60,
             "result": "success (exited 0)", "conductor_text": "rm-scan on IT_S (BENCH seat): ok",
             "wake_step": "wake: none for a scan run (the log line stands)"},
            {"unit": "rm-other", "item": "IT_O", "seat": "SKETCH", "status": "finished", "at": now - 900,
             "ended": now - 60, "result": "success (exited 0)", "conductor_text": "rm-other on IT_O (SKETCH seat): ok",
             "wake_step": "wake: not the Conductor's seat"},
            {"unit": "rm-stale", "item": "IT_T", "seat": "BENCH", "status": "finished", "at": now - 90000,
             "ended": now - R.WAKE_WINDOW_S - 60, "result": "success (exited 0)", "conductor_text": "rm-stale: ok",
             "wake_step": "wake none: no live Conductor window (the log line stands)"}]
    reports = {"rm-a": {"status": "value", "text": whole, "why": ""}}
    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"RM_HANDOFF_JOURNAL": os.path.join(d, "journal.jsonl")}):
        log, state = os.path.join(d, "log.md"), os.path.join(d, "state")
        host = Fake([(r"report_of", json.dumps(reports)), (r"all_records", json.dumps(ends))])

        def waker(unit, st, out, item, owed, report=None):
            return RW.post(unit, st, out, item, owed, root=state, alive=lambda pid: True, now=now, report=report)
        os.makedirs(RW.wake_dir(state))
        with open(RW.armed_path(state), "w") as f:
            json.dump({"pid": 1, "window_pid": 2}, f)
        rc, text = R.relay_ends("stevedesktop", now=now, runner=host, log_path=log, waker=waker)
        pend = os.path.join(RW.wake_dir(state), "pending")
        got = sorted(os.listdir(pend)) if os.path.isdir(pend) else []
        assert rc == 0 and got == ["rm-a.json"], (rc, text, got)
        logged = open(log).read()
        assert "DETACHED RUN ENDED: rm-woken on IT_W" in logged, logged
        assert "rm-stale" in logged, "an end too old to wake still gets its log line"
        rec = json.load(open(os.path.join(pend, "rm-a.json")))
        shown = RW.render([rec], state_block="")
        assert whole in shown and "Guardian" in shown and "close IT_A" in shown, shown[:600]
        assert "COULD NOT LOOK" not in shown, shown[:600]
        os.remove(os.path.join(pend, "rm-a.json"))      # the window took it
        rc, text = R.relay_ends("SteveDesktop", now=now, runner=host, log_path=log, waker=waker)
        assert rc == 0 and os.listdir(pend) == [], ("a second beat posts no wake", text, os.listdir(pend))
        # the host's report cannot be read: the wake still goes, and says COULD NOT LOOK with the host's path
        ends2 = [dict(ends[0], unit="rm-b", conductor_text="rm-b on IT_B (BENCH seat): ok")]
        blind = Fake([(r"report_of", (255, "")), (r"all_records", json.dumps(ends2))])
        rc, text = R.relay_ends("SteveDesktop", now=now, runner=blind, log_path=log, waker=waker)
        assert rc == 0 and os.listdir(pend) == ["rm-b.json"], (text, os.listdir(pend))
        shown = RW.render([json.load(open(os.path.join(pend, "rm-b.json")))], state_block="")
        assert "COULD NOT LOOK" in shown and "Guardian:/h/rm-a.out.json" in shown, shown[:600]


def _window(d, log):
    """A Conductor window whose Stop hook is armed at every moment: look() is one poll of its waiter, with the real code.
    -> (look, wakes, post)."""
    import run_end_wake as RW
    state, wakes = os.path.join(d, "state"), []
    open(log, "a").close()
    RW.init_log_cursor(log, state)

    def look():
        ticks = iter((0.0, 0.0, 0.0, 0.0, 9.0, 9.0, 9.0)).__next__
        code, text = RW.wait("S", 2, root=state, me=1, clock=ticks, sleep=lambda s: None, max_wait=5,  # budget: fixture
                             alive=lambda pid: True, log_path=log)
        if code == 2:
            wakes.append(text)

    def post(unit, st, out, item, owed, report=None):
        RW.doorbell._write_json_atomic(RW.armed_path(state), {"pid": 1, "window_pid": 2})
        got = RW.post(unit, st, out, item, owed, root=state, alive=lambda pid: True, report=report)
        look()                  # the window takes the wake before the relay does anything more
        return got
    return look, wakes, post


def _host_end(unit, item, now, **kw):
    return dict({"unit": unit, "item": item, "seat": "BENCH", "status": "finished", "at": now - 900, "ended": now - 60,
                 "result": "success (exited 0)", "out": "/h/%s.out.json" % unit,
                 "conductor_text": "%s on %s (BENCH seat): success (exited 0), 840 s, 5 weighted tokens. cut head" % (unit, item),
                 "wake_step": "wake none: no live Conductor window (the log line stands)"}, **kw)


def t_one_host_run_end_makes_one_wake():
    """One run end on the host makes ONE wake here, with the whole last message, wherever the window's poll falls: while
    the report is read over ssh, between the wake and the log line, and after the relay. Seen four times on 2026-12-25,
    2:14 AM to 3:15 AM PST: the log line was written first, so the window woke for the cut line and again for the message
    (RIMMANDRAKE_WAKE_THE_CONDUCTOR_ONCE_NOT_TWICE_FOR_THE_END)."""
    import tempfile
    import time
    now = time.time()
    whole = "LAST MESSAGE " + "x" * 5000 + " END OF IT"
    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"RM_HANDOFF_JOURNAL": os.path.join(d, "journal.jsonl")}):
        log = os.path.join(d, "log.md")
        look, wakes, post = _window(d, log)
        host = Fake([(r"report_of", json.dumps({"rm-a": {"status": "value", "text": whole, "why": ""}})),
                     (r"all_records", json.dumps([_host_end("rm-a", "IT_A", now)]))])

        def runner(argv, **kw):
            look()
            return host(argv, **kw)
        rc, text = R.relay_ends("stevedesktop", now=now, runner=runner, log_path=log, waker=post)
        look()
        look()
        assert rc == 0 and "DETACHED RUN ENDED: rm-a on IT_A" in open(log).read(), (rc, text)
        assert len(wakes) == 1 and whole in wakes[0], [w[:200] for w in wakes]
        # stays: a line that is not about that run end wakes the window as before
        with open(log, "a") as f:
            f.write("\n2026-12-25T10:00:00Z \u2014 NEEDS CONDUCTOR (door): SOMETHING_ELSE\n")
        look()
        assert len(wakes) == 2 and "SOMETHING_ELSE" in wakes[1] and "rm-a" not in wakes[1], wakes[1:]


def t_a_host_message_not_fetched_still_wakes_once():
    """The host cannot be read for the whole message: ONE wake still comes. It holds the short log line, names the
    machine, and says that the fetch failed. A wake that cannot be posted leaves the log line, which wakes the window and
    names the machine in the part that the window shows."""
    import tempfile
    import time
    now = time.time()
    with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"RM_HANDOFF_JOURNAL": os.path.join(d, "journal.jsonl")}):
        log = os.path.join(d, "log.md")
        look, wakes, post = _window(d, log)
        blind = Fake([(r"report_of", (255, "")), (r"all_records", json.dumps([_host_end("rm-b", "IT_B", now)]))])
        rc, text = R.relay_ends("stevedesktop", now=now, runner=blind, log_path=log, waker=post)
        look()
        look()
        assert rc == 0 and len(wakes) == 1, (text, [w[:200] for w in wakes])
        for want in ("COULD NOT LOOK", "could not be read over ssh", "rm-b on IT_B (BENCH seat) on Guardian: success", "cut head"):
            assert want in wakes[0], (want, wakes[0])

        def broken(*a, **k):
            raise OSError("no room")
        long_end = _host_end("rm-c", "IT_C", now, conductor_text="rm-c on IT_C (BENCH seat): success (exited 0), " + "y" * 2000)
        rc, text = R.relay_ends("stevedesktop", now=now, log_path=log, waker=broken, runner=Fake(
            [(r"report_of", json.dumps({})), (r"all_records", json.dumps([long_end]))]))
        look()
        look()
        assert rc == 0 and "wake rm-c FAILED" in text and len(wakes) == 2, (text, [w[:200] for w in wakes])
        assert "DETACHED RUN ENDED: rm-c on IT_C (BENCH seat) on Guardian: success" in wakes[1], wakes[1]


def _one_run_world(recs):
    """A run-record folder and a clone pool of their own, holding `recs`. -> (state dir, pool, undo)."""
    import tempfile
    import detached_helper as DH
    tmp = tempfile.mkdtemp(prefix="selftest_one_run_")
    keep = {k: os.environ.get(k) for k in ("RM_DISPATCHER_STATE", "RM_DETACHED_POOL")}
    os.environ["RM_DISPATCHER_STATE"], os.environ["RM_DETACHED_POOL"] = os.path.join(tmp, "state"), os.path.join(tmp, "pool")
    for rec in recs:
        DH.write_record(dict(rec, state=os.environ["RM_DISPATCHER_STATE"]))

    def undo():
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return tmp, undo


def t_one_item_one_live_run_across_machines():
    """One item has one live run, whichever machine runs it. Seen 2026-11-30: the Conductor's run
    rm-detached-bench-rimmandrake-redraw-smelter-pristine-from-1796103086 went live on Archmagi (its record landed 28 s
    after its launch time, once its clone was made), and 63 s after its launch the lane started
    rm-detached-bench-rimmandrake-redraw-smelter-pristine-from-1796103149 on SteveDesktop on the same item: the lane's
    tick had read the records before that record landed, and the remote launch read none. (a) A launch on a host is
    refused while a run on this machine is live on the item, before any ssh; (b) a launch here is refused while a run
    this machine launched on a host is live on the item; (c) a launch on an item that no live run holds goes on."""
    import argparse
    import contextlib
    import io
    import time
    import detached_helper as DH
    item, now = "RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE", time.time()
    here = {"seat": "BENCH", "item": item, "unit": "rm-detached-bench-rimmandrake-redraw-smelter-pristine-from-1796103086",
            "model": "opus", "budget_usd": 100.0, "at": now - 28, "status": "launching"}
    _, undo = _one_run_world([here])
    try:        # (a) the incident: the lane's launch on SteveDesktop, 63 s after the Conductor's launch here
        args = argparse.Namespace(host="SteveDesktop", item=item, model="opus", budget_usd=120, seat="bench",
                                  next_act_owner="list_dispatch", effort=None, by_program="list_dispatch")
        host = Fake([(r"detached_helper.py launch", "DETACHED rm-detached-bench-second\n")])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = DH.launch_on_host(args, "brief", {}, runner=host, reader=lambda *a: GOOD)
        out = buf.getvalue()
        assert rc == 2 and DH.ONE_RUN in out and here["unit"] in out, (rc, out)
        assert not [c for c in host.calls if c and c[0] == "ssh"], host.calls
        assert DH.read_record("rm-detached-bench-second") is None
    finally:
        undo()
    there = dict(R.record("SteveDesktop", item, "rm-detached-bench-on-steve", "opus", 120.0, now - 30),
                 next_act_owner="list_dispatch")
    tmp, undo = _one_run_world([there])
    clone = os.path.join(tmp, "given")
    os.makedirs(os.path.join(clone, "src", "RimMandrake", "Utils"))
    open(os.path.join(clone, "src", "RimMandrake", "Utils", "claude_bounded.sh"), "w").close()
    def run(argv, **kw):        # origin/main files each item; the host says its run is live
        if argv[:2] == ["git", "grep"]:
            iid = argv[argv.index("-e") + 1]
            return subprocess.CompletedProcess(argv, 0, json.dumps({"seat": "BENCH", "event": "file", "id": iid,
                                                                    "title": "t", "for": "BENCH"}), "")
        if argv[0] == "ssh":
            return subprocess.CompletedProcess(argv, 0, json.dumps({"active": "active", "record": {"status": "running"}}), "")
        return subprocess.CompletedProcess(argv, 0, "", "")

    class Started(Exception):
        pass

    def started(*a, **k):
        raise Started()
    keep = DH.reserve_record
    DH.reserve_record = started     # past the guard a launch writes its record: here, that is the second run starting
    try:        # (b) the other order: the lane's run is live on SteveDesktop, and the Conductor launches here
        try:
            rc, text = DH.launch("BENCH", item, "brief", "opus", None, 100, now=now, runner=run, known={item}, clone=clone)
        except Started:
            rc, text = 0, "the second run started"
        assert rc == 2 and DH.ONE_RUN in text and there["unit"] in text and "Guardian" in text, (rc, text)
        try:    # (c) another item: nothing holds it, and the launch reaches its record
            rc, text = DH.launch("BENCH", "SOME_OTHER_ITEM", "brief", "opus", None, 100, now=now, runner=run,
                                 known={"SOME_OTHER_ITEM"}, clone=clone)
            reached = text
        except Started:
            reached = True
        assert reached is True, "a launch on an item that no live run holds never reached its record: %s" % (reached,)
    finally:
        DH.reserve_record = keep
        undo()


@patch("control.socket.gethostname", return_value="Archmagi")
def t_a_scope_stop_reaches_each_host_run(_hostname):
    """`./pipe stop item:<ID> --kill` on Archmagi answered "no run live" on 2026-12-01 (act ct_000415) while the bundle
    run rm-detached-bench-rimmandrake-hunt-old-ruling-contradictio-1796149170 lived 19 more minutes on SteveDesktop: that
    run had no record here (a bundle on a host keeps only its marker) and no row in this machine's store. A stop of an
    item or a scope now sends each host's own stop of that scope, and says what each host reached or that it could
    not look."""
    import argparse
    import tempfile
    import control
    d = tempfile.mkdtemp(prefix="rh_scope_stop_")
    os.environ["RM_CONTROL_DB"] = os.path.join(d, "c.db")
    control.init(os.environ["RM_CONTROL_DB"])
    ran = []
    U = "rm-detached-bench-x-1796149170"

    def host_ok(argv, **kw):
        ran.append(argv)
        return subprocess.CompletedProcess(argv, 0, "item:X stop --kill (named): %s dead in 40 ms\nact ct_000017" % U, "")

    def host_down(argv, **kw):
        ran.append(argv)
        return subprocess.CompletedProcess(argv, 255, "", "ssh: connect to host stevedesktop-wsl port 22: timed out")

    def o(target, idem=None):
        return argparse.Namespace(target=target, why="his order: this runs on Codex", write_now=False,
                                  at_easy_spot=False, kill=True, end=False, deadline=None, owner_said=None,
                                  per_ruling=None, idem=idem)
    real = getattr(control, "HOST_RUNNER", None)
    try:
        control.HOST_RUNNER = host_ok
        code, lines = control.cmd_stop(o("item:X"))
        cmd = ran[0][-1] if ran else ""
        assert ran and R.HOSTS["stevedesktop"] in ran[0], "no host stop was sent: %r" % (lines,)
        assert "./pipe stop item:X --kill" in cmd and "RM_STOP_HERE=1" in cmd and "his order" in cmd, cmd
        text = "\n".join(lines)
        assert "Guardian" in text and U in text, "the run that the host stop reached is not named: %s" % text
        assert code == control.OK, (code, text)
        del ran[:]
        control.HOST_RUNNER = host_down
        code, lines = control.cmd_stop(o("item:X"))
        text = "\n".join(lines)
        assert "Guardian" in text and "COULD NOT LOOK" in text and code != control.OK, (code, text)
        del ran[:]
        control.HOST_RUNNER = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "", "")
        code, lines = control.cmd_stop(o("item:SILENT"))
        assert code != control.OK and "Guardian: COULD NOT LOOK" in "\n".join(lines), lines
        control.HOST_RUNNER = lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "SURVIVED: pids [1]", "")
        code, lines = control.cmd_stop(o("item:FAIL"))
        text = "\n".join(lines)
        assert code != control.OK and "NOT DONE" in text and "SURVIVED: pids [1]" in text, (code, lines)
        control.HOST_RUNNER = host_down
        code, lines = control.cmd_stop(o("item:RETRY", idem="retry-stop"))
        assert code != control.OK and ran and "COULD NOT LOOK" in "\n".join(lines), lines
        del ran[:]
        control.HOST_RUNNER = host_ok
        code, lines = control.cmd_stop(o("item:RETRY", idem="retry-stop"))
        assert code == control.OK and ran and "Guardian" in "\n".join(lines), lines
        assert "--idem=retry-stop" in ran[0][-1] and "--kill" in ran[0][-1] and "--end" not in ran[0][-1], ran
        del ran[:]
        control.switch("item:RETRY", False, "the owner lifted the stop")
        code, lines = control.cmd_stop(o("item:RETRY", idem="retry-stop"))
        assert code == control.OK and not ran and "lifted or replaced" in "\n".join(lines), lines
        with patch.object(control.socket, "gethostname", return_value="SteveDesktop"):
            code, lines = control.cmd_stop(o("item:REVERSE"))
        assert code == control.OK and ran and "archmagi-wsl" in ran[0], lines
        assert "Archmagi" in "\n".join(lines), lines
        del ran[:]
        os.environ["RM_STOP_HERE"] = "1"          # the host's own stop that a scope stop sent: no stop goes on from it
        control.HOST_RUNNER = host_ok
        control.cmd_stop(o("item:X"))
        assert not ran, "a host's own stop sent another host stop: %r" % ran
    finally:
        os.environ.pop("RM_STOP_HERE", None)
        os.environ.pop("RM_CONTROL_DB", None)
        control.HOST_RUNNER = real


def _stop_world(tmp):
    import detached_helper as DH
    os.environ["RM_DISPATCHER_STATE"] = tmp
    os.environ["RM_CONTROL_DB"] = os.path.join(tmp, "c.db")
    import control
    control.init(os.environ["RM_CONTROL_DB"])
    return control, DH


def t_a_stop_by_attempt_id_reaches_the_hosts_unit():
    """2026-12-09, 9:18 to 9:22 PM PST: `./pipe stop rm-attempt-<key> --kill` printed `stop on SteveDesktop: done` and
    `nothing was running in it` while the unit it stood for lived on SteveDesktop. The host must be asked about the UNIT the
    attempt began, and `done` is printed only for a kill that killed."""
    import argparse
    from functools import partial
    import tempfile
    UNIT = "rm-detached-bench-x-1796879812"
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}):
        control, DH = _stop_world(tmp)
        try:
            marker = dict(R.record("SteveDesktop", "X", "rm-attempt-k01", "opus", 5, 100.0, attempt="k01"),
                          status="launching", pending_receipt=True)
            DH.write_record(marker)
            ran = []

            def host(stop_said, stop_rc=0, lookup=None, lookup_rc=0, stop_err=""):
                def runner(argv, **kw):
                    ran.append(argv[-1])
                    if "keys=" in argv[-1]:     # the attempt lookup
                        return subprocess.CompletedProcess(argv, lookup_rc, json.dumps(lookup) if lookup_rc == 0 else "",
                                                           "ssh lost" if lookup_rc else "")
                    return subprocess.CompletedProcess(argv, stop_rc, stop_said, stop_err)
                return runner
            found = {"unit": UNIT, "attempt": "k01", "account": "a", "status": "running"}
            stopped = host("unit:%s stop --kill (named): %s dead in 40 ms" % (UNIT, UNIT), lookup=found)
            args = argparse.Namespace(target="rm-attempt-k01", why="w", write_now=False, at_easy_spot=False,
                                      kill=True, end=False, deadline=None, owner_said=None, per_ruling=None, idem=None)
            with patch.object(control, "remote_stop", partial(control.remote_stop, runner=stopped)), \
                    patch.object(control, "stop", side_effect=AssertionError("attempt stop fell through to a local stop")):
                code, lines = control.cmd_stop(args)
            text = "\n".join(lines)
            assert ran and "keys=" in ran[0] and "k01" in ran[0], ran
            stops = [c for c in ran if "./pipe stop" in c]
            assert stops and UNIT in stops[0] and "rm-attempt-k01" not in stops[0], (stops, text)
            assert code == control.OK and "done" in text and "NOT RUNNING" not in text, (code, text)
            del ran[:]
            code, lines = control.remote_stop("rm-attempt-k01", "kill", "w", runner=host(
                "unit:%s stop --kill (named): %s nothing was running in it" % (UNIT, UNIT), lookup=found))
            text = "\n".join(lines)
            assert "WAS NOT RUNNING" in text and ": done" not in text and "host" in text, text
            del ran[:]
            code, lines = control.remote_stop("rm-attempt-k01", "kill", "w", runner=host("", lookup=None))
            text = "\n".join(lines)
            assert "WAS NOT RUNNING" in text and "k01" in text and not [c for c in ran if "./pipe stop" in c], (ran, text)
            del ran[:]
            code, lines = control.remote_stop("rm-attempt-k01", "kill", "w", runner=host("", lookup_rc=255))
            text = "\n".join(lines)
            assert code != control.OK and "COULD NOT LOOK" in text and "WAS NOT RUNNING" not in text, (code, text)
            del ran[:]
            code, lines = control.remote_stop("rm-attempt-k01", "kill", "w", runner=host(
                "", stop_rc=255, lookup=found, stop_err="ssh: connect to host stevedesktop-wsl port 22: timed out"))
            text = "\n".join(lines)
            assert code != control.OK and "COULD NOT LOOK" in text and "NOT DONE" not in text, (code, text)
            code, lines = control.remote_stop("rm-attempt-k01", "kill", "w", runner=host(
                "SURVIVED: pids [1]", stop_rc=1, lookup=found))
            assert code != control.OK and "NOT DONE" in "\n".join(lines), lines
        finally:
            os.environ.pop("RM_CONTROL_DB", None)


def t_a_kill_by_unit_name_asks_the_hosts_when_nothing_here_held_it():
    import argparse
    import tempfile
    UNIT = "rm-detached-bench-x-1796879812"
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}):
        control, DH = _stop_world(tmp)
        ran = []

        def host(argv, **kw):
            ran.append(argv[-1])
            return subprocess.CompletedProcess(argv, 0, "unit:%s stop --kill (named): %s dead in 40 ms" % (UNIT, UNIT), "")
        real = getattr(control, "HOST_RUNNER", None)
        try:
            control.HOST_RUNNER = host
            o = argparse.Namespace(target=UNIT, why="w", write_now=False, at_easy_spot=False, kill=True, end=False,
                                   deadline=None, owner_said=None, per_ruling=None, idem=None)
            code, lines = control.cmd_stop(o)
            text = "\n".join(lines)
            assert code == control.OK, (code, text)
            assert any("./pipe stop %s" % UNIT in c and "--kill" in c and "RM_STOP_HERE=1" in c for c in ran), (ran, text)
            assert "dead in 40 ms" in text and "THIS machine" in text, text
            assert [l for l in lines if l.startswith("on ") and "dead in 40 ms" in l], lines
            del ran[:]
            DH.write_record(dict(R.record("SteveDesktop", "X", "rm-detached-bench-held-1", "opus", 5, 100.0), host=""))
            o.target = "rm-detached-bench-held-1"
            control.cmd_stop(o)
            assert not ran, "a unit this machine holds a record of sent a host stop: %r" % ran
            del ran[:]
            o.target = "rm-detached-bench-killed-here-1"
            killed_here = lambda units, **kw: [{"unit": u, "dead": True, "ms": 5, "survivors": [], "said": "dead in 5 ms"}
                                               for u in units]
            with patch.object(control, "kill_units", side_effect=killed_here):
                code, lines = control.cmd_stop(o)
            assert code == control.OK and not ran, ("a unit killed locally sent a host stop", code, ran, lines)
            del ran[:]
            # the record here cannot be read: that is neither "held here" nor "not held here" (could-not-look), the hosts
            # are asked and the stop says what it could not see
            o.target = "rm-detached-bench-unreadable-1"
            held = control._unit_held_here({"scope": "unit:" + o.target, "cancelled": [], "units": []})
            assert not isinstance(held, bool), ("an unreadable record read as a plain answer", held)
            with patch.object(DH, "read_record", side_effect=OSError("record unreadable")):
                held = control._unit_held_here({"scope": "unit:" + o.target, "cancelled": [], "units": []})
                assert getattr(held, "kind", None) == "could_not_look" and "unreadable" in held.cause, held
            reads = []

            def unreadable_after_remote_stop(*a, **k):     # remote_stop's own read comes first and finds no record
                reads.append(1)
                if len(reads) == 1:
                    return None
                raise OSError("record unreadable")
            with patch.object(DH, "read_record", side_effect=unreadable_after_remote_stop):
                code, lines = control.cmd_stop(o)
            text = "\n".join(lines)
            assert ran and any(o.target in c for c in ran), ("an unreadable record did not ask the hosts", ran, text)
            assert "COULD NOT LOOK at this machine's record" in text and o.target in text, text
            del ran[:]
            o.target = UNIT
            with patch.dict(os.environ, {"RM_STOP_HERE": "1"}):
                code, lines = control.cmd_stop(o)
            assert code == control.OK and not ran, ("RM_STOP_HERE=1 sent a host stop", code, ran, lines)
            del ran[:]
            control.HOST_RUNNER = lambda argv, **kw: (ran.append(argv[-1]), subprocess.CompletedProcess(
                argv, 255, "", "ssh: connect to host stevedesktop-wsl port 22: timed out"))[1]
            code, lines = control.cmd_stop(o)
            text = "\n".join(lines)
            assert ran and code != control.OK and "COULD NOT LOOK" in text, (code, ran, text)
        finally:
            control.HOST_RUNNER = real
            os.environ.pop("RM_CONTROL_DB", None)


def t_launchers_bind_the_picked_account_and_stamp_the_run():
    assert R.bind_account("system", lambda: "steven")[0] is None
    assert "steven" in R.bind_account("system", lambda: "steven")[1]
    assert R.bind_account("steven", lambda: "steven") == ("steven", None)
    remote = R.record("SteveDesktop", "TEST", "unit", "sonnet", 0, account="steven", attempt="k01")
    assert (remote["account"], remote["attempt"]) == ("steven", "k01")


def t_a_lost_ssh_reply_is_reconciled_by_attempt():
    import json
    import subprocess

    answer = {"unit": "once", "attempt": "k01", "account": "steven", "status": "running"}

    def runner(argv, **kwargs):
        assert "k01" in argv[-1]
        return subprocess.CompletedProcess(argv, 0, json.dumps(answer), "")

    assert R.lookup_attempt("SteveDesktop", "k01", runner=runner).value == answer

    def failed(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 255, "", "connection lost")

    assert R.lookup_attempt("SteveDesktop", "k01", runner=failed).kind == "could_not_look"

    import argparse
    import contextlib
    import io
    import tempfile
    import detached_helper as DH

    args = argparse.Namespace(host="SteveDesktop", item="RECEIPT_TEST", model="sonnet", seat="BENCH",
                              budget_usd=0, next_act_owner=None, effort=None)
    calls = []

    def launched_but_lost_reply(argv, **kwargs):
        calls.append(argv)
        if "detached_helper.py launch" in argv[-1]:
            assert "RM_ATTEMPT_ID=k01" in argv[-1]
            assert DH.read_record("rm-attempt-k01")["pending_receipt"]
            return subprocess.CompletedProcess(argv, 255, "", "connection lost after start")
        return runner(argv, **kwargs)

    with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"RM_DISPATCHER_STATE": state}):
        facts = dict(GOOD, account="steven", picked_account="steven")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert DH._launch_on_host(args, "fixture brief", {"RM_ATTEMPT_ID": "k01"},
                                      launched_but_lost_reply, lambda *a: facts) == 0
        assert "DETACHED once" in out.getvalue() and len(calls) == 2, out.getvalue()
        assert DH.record_units() == ["once"]
        assert DH.read_record("once")["account"] == "steven"


def t_a_refused_remote_launch_leaves_the_item_free():
    import argparse
    import contextlib
    import io
    import tempfile
    import detached_helper as DH

    item = "TEST_REFUSED_FABLE_LAUNCH"
    args = argparse.Namespace(host="SteveDesktop", item=item, model="fable", seat="BENCH",
                              budget_usd=0, next_act_owner=None, effort=None)
    refusal = "refused: model 'fable': ANTHROPIC_DEFAULT_FABLE_MODEL is unset"
    host = Fake([(r"detached_helper.py launch", (2, refusal)), (r"all_records", "null")])
    with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {
            "RM_DISPATCHER_STATE": os.path.join(root, "state"), "RM_DETACHED_POOL": os.path.join(root, "pool")}):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = DH.launch_on_host(args, "fixture brief", {"RM_ATTEMPT_ID": "refused"}, host, lambda *a: GOOD)

        shown = DH.status(show_all=True, runner=host)
        assert "running on Guardian" not in " ".join(shown.split()), shown
        assert not DH.item_holders(item, runner=host), "a refused launch still holds the item"
        assert rc == 2 and refusal in out.getvalue(), (rc, out.getvalue())

        refused_receipt = {"unit": "rm-detached-refused", "attempt": "lost", "status": "refused", "why": refusal}
        lost = Fake([(r"detached_helper.py launch", (255, "connection lost")),
                     (r"all_records", json.dumps(refused_receipt))])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = DH.launch_on_host(args, "fixture brief", {"RM_ATTEMPT_ID": "lost"}, lost, lambda *a: GOOD)
        assert rc == 2 and refusal in out.getvalue(), (rc, out.getvalue())
        assert not DH.item_holders(item, runner=lost), "a recovered refusal still holds the item"

        clone = os.path.join(root, "clone")
        utils = os.path.join(clone, "src", "RimMandrake", "Utils")
        os.makedirs(utils)
        open(os.path.join(utils, "claude_bounded.sh"), "w").close()
        filing = json.dumps({"seat": "BENCH", "event": "file", "id": item, "title": "fixture", "for": "BENCH"})

        def local_retry(argv, **kwargs):
            if argv[0] == "git":
                return subprocess.CompletedProcess(argv, 0, filing if argv[1] == "grep" else "", "")
            return host(argv, **kwargs)

        with patch.object(DH, "reserve_record", side_effect=InterruptedError("at local launch record")) as reserve:
            try:
                rc, why = DH.launch("BENCH", item, "local retry", "opus", None, 0,
                                    runner=local_retry, known={item}, clone=clone)
            except InterruptedError:
                pass
            else:
                raise AssertionError((rc, why))
        reserve.assert_called_once()


def t_status_reconciles_an_old_attempt_with_no_host_receipt():
    import tempfile
    import time
    import detached_helper as DH

    now = time.time()
    rec = dict(R.record("SteveDesktop", "X", "rm-attempt-stale", "fable", 0, now - 1800, attempt="stale"),
               pending_receipt=True)
    empty = Fake([(r"all_records", "null")])
    down = Fake([(r"all_records", (255, ""))])

    with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"RM_DISPATCHER_STATE": root}):
        DH.write_record(rec)
        shown = DH.status(show_all=True, runner=down)
        assert "COULD NOT LOOK" in shown and "running" not in shown, shown
        assert DH.item_holders("X", runner=down), "an unreadable host still holds the item"
        shown = DH.status(show_all=True, runner=empty)
        assert "launch_failed" in shown and "running" not in shown, shown
        saved = DH.read_record(rec["unit"])
        assert saved is None or saved["status"] not in ("launching", "running"), saved
        assert not DH.item_holders("X", runner=down), "the confirmed end persists even if the host goes down"

        fresh = dict(rec, at=now)
        DH.write_record(fresh)
        assert DH.item_holders("X", runner=empty), "a launch can still be writing its first receipt"



def t_a_failed_host_clone_ends_launch_failed():
    """The host's launcher exits 1 before it writes any record (its pool refused the clone), and its attempt lookup reads
    empty: this machine's attempt record reads launch_failed at once, with the host's line, and holds the item no longer,
    inside the launch grace too. Seen 7:16 AM PST 2026-12-04: the record stayed `launching` and refused the next launch
    on the item until the Conductor killed it (RIMMANDRAKE_RESTORE_STEVEDESKTOP_CLONE_ROOM_POOL_REFUSES_NEW_RUNS)."""
    import argparse
    import contextlib
    import io
    import tempfile
    import detached_helper as DH

    item = "TEST_HOST_CLONE_FAILED"
    args = argparse.Namespace(host="SteveDesktop", item=item, model="sonnet", seat="BENCH",
                              budget_usd=0, next_act_owner=None, effort=None)
    why = ("clone failed: POOL REFUSED: disk floor: 14.86 GB free on the filesystem for /home/mandrake/rm/runs/clones, "
           "less the largest clone (6.11 GB), is under the 12 GB floor")
    host = Fake([(r"detached_helper.py launch", (1, why)), (r"all_records", "null")])
    with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {
            "RM_DISPATCHER_STATE": os.path.join(root, "state"), "RM_DETACHED_POOL": os.path.join(root, "pool")}):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = DH.launch_on_host(args, "fixture brief", {"RM_ATTEMPT_ID": "clonefail"}, host, lambda *a: GOOD)
        rec = DH.read_record("rm-attempt-clonefail") or {}
        assert rc == 1 and "LAUNCH_FAILED" in out.getvalue() and why in out.getvalue(), (rc, out.getvalue())
        assert rec.get("status") == "launch_failed" and why in (rec.get("why") or ""), rec
        assert not DH.item_holders(item, runner=host), "a launch whose host clone failed still holds the item"
        shown = DH.status(show_all=True, runner=host)
        assert "launching" not in shown and "launch_failed" in shown, shown

        # a host that cannot be read after the failed launch says nothing of the attempt: COULD NOT LOOK, pending kept
        blind = Fake([(r"detached_helper.py launch", (1, why)), (r"all_records", (255, ""))])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = DH.launch_on_host(args, "fixture brief", {"RM_ATTEMPT_ID": "blindfail"}, blind, lambda *a: GOOD)
        assert rc == 5 and (DH.read_record("rm-attempt-blindfail") or {}).get("pending_receipt"), (rc, out.getvalue())

        # A lost reply can come before the host writes its receipt, even when the first lookup answers.
        empty = Fake([(r"detached_helper.py launch", (255, "connection lost")), (r"all_records", "null")])
        args.item = "TEST_HOST_REPLY_LOST"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = DH.launch_on_host(args, "fixture brief", {"RM_ATTEMPT_ID": "lostempty"}, empty, lambda *a: GOOD)
        rec = DH.read_record("rm-attempt-lostempty") or {}
        assert rc == 5 and rec.get("pending_receipt") and rec.get("status") == "launching", (rc, rec, out.getvalue())
        assert DH.item_holders(args.item, runner=empty), "a lost reply and empty lookup must keep the item held"


def main():
    tests = (t_refused_by_name, t_could_not_look_named, t_no_spend_stated, t_wsl_door, t_login_path, t_every_fact_reads,
             t_launchers_bind_the_picked_account_and_stamp_the_run, t_a_lost_ssh_reply_is_reconciled_by_attempt, t_account_from_the_machine, t_launch_argv, t_a_remote_launch_carries_its_caller, t_record_names_host_unit_item, t_live_until_the_host_says_ended,
             t_stop_runs_the_hosts_pipe, t_pipe_stop_routes_a_remote_unit, t_host_room_for_the_lane, t_host_room_reads_the_hosts_own_account_gate,
             t_status_reads_a_remote_run_from_its_host, t_host_live_counts_every_claude_run_there,
             t_remote_launch_runs_origin_main, t_a_failed_sync_is_could_not_launch,
             t_both_remote_launchers_share_the_sync, t_host_ends_reach_the_conductor_log,
             t_host_end_wakes_the_conductor_here_once, t_one_host_run_end_makes_one_wake,
             t_a_host_message_not_fetched_still_wakes_once, t_one_item_one_live_run_across_machines,
             t_a_scope_stop_reaches_each_host_run, t_a_refused_remote_launch_leaves_the_item_free,
             t_a_stop_by_attempt_id_reaches_the_hosts_unit, t_a_kill_by_unit_name_asks_the_hosts_when_nothing_here_held_it,
             t_status_reconciles_an_old_attempt_with_no_host_receipt, t_a_failed_host_clone_ends_launch_failed)
    bad = 0
    for f in tests:
        try:
            f()
            print("ok  ", f.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("FAIL", f.__name__, type(e).__name__, str(e)[:300])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
