#!/usr/bin/env python3
"""selftest_steve_reading.py: one test per promise on design/specs/2026-11-24-fleet-now-stevedesktop/boundary.md.

Offline, on fixtures: no ssh, no Windows, no /mnt/d.
    python3 src/RimMandrake/Utils/selftest_steve_reading.py      exit 0 all pass, 1 a test failed
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import steve_reading as R  # noqa: E402

NOW = 1793741698.0


def iso(t):
    return R.time.strftime("%Y-%m-%dT%H:%M:%SZ", R.time.gmtime(t))


def lockrow(g, state, seat=None, purpose=None, **kw):
    return dict({"game": g, "state": state, "seat": seat, "purpose": purpose, "line": state}, **kw)


def good():
    return {"up": "20000", "load": "0.5", "cores": "18", "ram": "1000 64000", "disk": "900 1000", "game": "1", "claude": "2",
            "gpu": "NVIDIA GeForce RTX 2080 Ti, 27, 4400, 11264", "stat": "cpu 10 0 10 80 0 0 0 0 0 0",
            "locks_json": json.dumps({"out": json.dumps({"games": [lockrow("a", "HELD", "RUNNER", "testq J-run0.a1"), lockrow("b", "FREE")]})}),
            "game_process_json": json.dumps({"out": json.dumps({"a": {"state": "ALIVE", "pid": 7, "cmd": "game_lock.py run", "elapsed_s": 60.0, "run": "tmux x"}})}),
            "status_json": json.dumps({"out": "Steve1 running pid 29576 port 5174\nSteve2 stopped port 5175\n"}),
            "services_json": json.dumps({"out": "testq-J-run0_a1.service loaded active running lane\ndbus.service loaded active running dbus\n"
                                                "list-item-FlowWorks.service loaded active running item\n"}),
            "unit_jobs_json": json.dumps({"out": json.dumps({"observed_at": NOW, "rows": []})}),
            "unit_sessions_json": json.dumps({"out": json.dumps({"observed_at": NOW, "rows": []})}),
            "host_rows_json": json.dumps({"out": json.dumps(AGENTS)})}


AGENTS = {"observed_at": NOW - 3, "snapshot": {"written_at": NOW - 3, "fleet": {"sessions": {"observed_at": NOW - 3, "rows": [
    {"id": "s-hs", "pid": 1816755, "status": "busy", "kind": "session", "context": 104065, "replies": True,
     "hansolo_run": "FlowWorks-20261218T055626Z"}]}}}, "detail": {"detail": {"names": {"sessions": {"s-hs": "HANSOLO FlowWorks s27"}}}}}


def job(i, **kw):
    return dict({"id": i, "mod": "FlowWorks", "purpose": "guard", "selector": {"chains": ["water", "power"]}, "submitted": iso(NOW - 120)}, **kw)


class Fake(R.Env):
    """Every door to the world is shut unless the fixture opens it."""

    def __init__(self):
        self.clock, self.calls, self.fail, self.reading = NOW, [], False, good()
        self.told, self.log_broken, self.lan, self.pong = [], False, None, None
        self.files = {R.TESTQ + "/running/r0.json": {"job": job("J-run0"), "sent": iso(NOW - 60), "attempt": "J-run0.a1", "host": "stevedesktop"},
                      R.TESTQ + "/running/r9.json": {"job": job("J-arch"), "sent": iso(NOW - 60), "attempt": "J-arch.a1", "host": "archmagi"},
                      R.TESTQ + "/pending/p0.json": job("J-wait0", lane="stevedesktop")}
        self.dirs = {R.TESTQ + "/running": ["r0.json", "r9.json"], R.TESTQ + "/pending": ["p0.json"]}

    def now(self):
        return self.clock

    def run(self, argv, timeout=20):
        raise R.Unmeasured("no commands in a selftest: %s" % argv[0])

    def tailscale_status(self):
        raise R.Unmeasured("no tailscale in a selftest")

    def port_open(self, host, port=22):
        return not self.fail if self.lan is None else self.lan

    def linux_pong(self):
        self.calls.append("linux_pong")
        if self.pong is None:
            raise R.Unmeasured("no pong")
        return self.pong

    def tell(self, text, now):
        if self.log_broken:
            raise OSError("the log is not there")
        self.told.append(text)

    def read_json(self, path):
        if path not in self.files:
            raise OSError("no such file " + path)
        return self.files[path]

    def listdir(self, path):
        if path not in self.dirs:
            raise OSError("no dir " + path)
        return self.dirs[path]

    def steve_probe(self):
        self.calls.append("ssh")
        if self.fail:
            raise R.Unmeasured("ssh exited 255: no route")
        return "\n".join("%s=%s" % kv for kv in self.reading.items()) + "\n"

    def write_atomic(self, path, data):
        self.files[path] = json.loads(data)


def view_of(env):
    """The view one due probe writes."""
    env.files.get(R.STEVE_CACHE, {}).pop("t", None) if isinstance(env.files.get(R.STEVE_CACHE), dict) else None
    R.probe_steve(env)
    return env.files[R.STEVE_CACHE]["view"]


def game(view, name):
    return {r["name"]: r for r in view["games"]["rows"]}[name]


def t_steve_games_up_and_driver():
    v = view_of(Fake())
    a, b = game(v, "Steve1"), game(v, "Steve2")
    assert a["up"] is True and a["driver"] == "RUNNER" and a["for"] == "testq J-run0.a1", a
    assert a["job"] == "FlowWorks guard; chains water,power", a
    assert a["process"]["state"] == "ALIVE" and a["process"]["pid"] == 7 and b["process"] is None, "a held game carries its process, a free one none"
    e = Fake()
    e.reading.pop("game_process_json")      # a probe cache from before this reading: UNREAD with the cause, never blank or alive
    p = game(view_of(e), "Steve1")["process"]
    assert p["state"] == "UNREAD" and p["why"], p
    e = Fake()
    e.reading["game_process_json"] = json.dumps({"why": "python3 exited 1: no module"})
    assert "no module" in game(view_of(e), "Steve1")["process"]["why"]
    e = Fake()
    e.reading["game_process_json"] = json.dumps({"out": json.dumps({})})
    assert game(view_of(e), "Steve1")["process"]["state"] == "UNREAD", "a process reading that omits the held game is UNREAD"
    assert b["up"] is False and b["driver_state"] == "FREE" and b["driver"] is None, b
    e = Fake()
    e.reading["locks_json"] = json.dumps({"out": "{broken JSON"})
    v = view_of(e)
    assert all(g["driver_state"] is None and "JSON" in g["driver_why"] for g in v["games"]["rows"]), v["games"]
    assert game(v, "Steve1")["up"] is True and v["machine"]["load1"] == 0.5, "the machine and process readings survive a broken lock reading"
    e = Fake()
    e.reading["status_json"] = json.dumps({"out": "Steve1 running pid 29576 port 5174\n"})
    assert game(view_of(e), "Steve2")["up"] is False, "a game a successful status omits is down"


def t_steve_games_send_the_hold_length_and_the_line_of_waiters():
    """FLEET_NOW says how long a game has been held and which runs stand in its line; a broken value is left out, never drawn."""
    e = Fake()
    e.reading["locks_json"] = json.dumps({"out": json.dumps({"games": [
        lockrow("a", "HELD", "HANSOLO", "SOLO: Warscar review - x", held_s=284, waiting=[
            {"seat": "BENCH", "purpose": "SOLO: Abyss review - y", "since": "2026-12-23T05:25:59Z"}, "junk"]),
        lockrow("b", "HELD", "BENCH", "z", held_s="soon", waiting="soon")]})})
    v = view_of(e)
    a, b = game(v, "Steve1"), game(v, "Steve2")
    assert a["held_s"] == 284 and a["waiting"] == [{"seat": "BENCH", "purpose": "SOLO: Abyss review - y"}], a
    assert b["held_s"] is None and b["waiting"] == [], b


def t_steve_third_game_is_read_and_shown():
    """The real probe of 2026-12-14 returned a lock row for game c (Steve3); the reader refused the whole lock list as broken
    and showed Steve1 and Steve2 with no driver. Every game the registry lists for SteveDesktop is read, and an unregistered
    game letter is still a broken reading."""
    import game_names
    e = Fake()
    e.reading["locks_json"] = json.dumps({"out": json.dumps({"games": [
        lockrow("a", "FREE"), lockrow("b", "HELD", "BENCH", "stage scenes"), lockrow("c", "HELD", "BENCH", "stage DirectSun")]})})
    e.reading["status_json"] = json.dumps({"out": "Steve1     stopped    port 5174  | Steve1: FREE\nSteve2     running pid 4568  port 5175  | x\n"
                                                  "Steve3     running pid 12608  port 5176  | x\n"})
    v = view_of(e)
    names = [r["name"] for r in v["games"]["rows"]]
    assert names == [game_names.show(l, "stevedesktop") for l in game_names.letters_on("stevedesktop")] and "Steve3" in names, names
    a, b, c = game(v, "Steve1"), game(v, "Steve2"), game(v, "Steve3")
    assert a["up"] is False and a["driver_state"] == "FREE" and a["driver_why"] is None, a
    assert b["up"] is True and b["driver"] == "BENCH" and b["driver_state"] == "HELD", b
    assert c["up"] is True and c["driver"] == "BENCH" and c["for"] == "stage DirectSun", c
    e = Fake()
    e.reading["locks_json"] = json.dumps({"out": json.dumps({"games": [lockrow("a", "FREE"), lockrow("q", "FREE")]})})
    assert all("broken game lock JSON" in g["driver_why"] for g in view_of(e)["games"]["rows"]), "a game the registry does not list is still broken"


def t_steve_jobs_by_name():
    v = view_of(Fake())["jobs"]
    assert v["running"] == [{"name": "FlowWorks guard; chains water,power", "where": "Steve1", "since": NOW - 60, "id": "J-run0"}], v
    assert [(r["name"], r["where"], r["since"], r["id"]) for r in v["queued"]] == [
        ("FlowWorks guard; chains water,power", "either game", NOW - 120, "J-wait0"),
    ], v
    for lane, word in (("any", "any machine"), (None, "lane UNMEASURED")):
        e = Fake()
        e.files[R.TESTQ + "/pending/p0.json"]["lane"] = lane
        assert [r["where"] for r in view_of(e)["jobs"]["queued"]] == [word], (lane, word)
    e = Fake()
    e.dirs = {R.TESTQ + "/running": [], R.TESTQ + "/pending": []}
    v = view_of(e)["jobs"]
    assert v["running"] == [] and v["queued"] == [] and v["running_why"] is None and v["queued_why"] is None, v


def t_steve_services_in_view():
    v = view_of(Fake())
    assert v["services"] == ["list-item-FlowWorks.service"] and v["services_why"] is None, v["services"]
    for text, want, why in ((json.dumps({"out": "dbus.service loaded active running bus\n"}), [], None),
                            (json.dumps({"why": "systemctl exited 1: no bus"}), None, "no bus"),
                            (json.dumps({"out": None}), None, "readable services_json"),
                            (json.dumps({"out": "what is this\n"}), None, "broken systemctl")):
        e = Fake()
        e.reading["services_json"] = text
        v = view_of(e)
        assert v["services"] == want and ((why or "") in (v["services_why"] or "")) and bool(why) == bool(v["services_why"]), (text, v["services"], v["services_why"])


DETACHED_LINE = ("rm-detached-bench-rimmandrake-finish-steve-host-launch-nev-1795566993.service loaded active running [systemd-run] "
                 "/usr/bin/python3 /x/spend_watchdog.py --cap-usd 30 -- /x/claude_bounded.sh -p --model opus "
                 "--name \"DETACHED BENCH RIMMANDRAKE_FINISH_STEVE_HOST_LAUNCH_NEVER_RAN_ON_REAL_MACHINE\" --output-format json\n")


def t_steve_claude_runs_by_unit_and_item():
    e = Fake()
    e.reading["services_json"] = json.dumps({"out": DETACHED_LINE + "rm-detached-bench-odd-1795567095-2.service loaded active running [systemd-run] x\n"
                                                    "dbus.service loaded active running dbus\n"})
    c = view_of(e)["claude_runs"]
    assert c["observed_at"] == NOW and len(c["rows"]) == 2, c
    b, a = c["rows"]          # sorted by unit name
    assert {k: a[k] for k in ("unit", "item", "seat", "model", "since")} == {
        "unit": "rm-detached-bench-rimmandrake-finish-steve-host-launch-nev-1795566993.service",
        "item": "RIMMANDRAKE_FINISH_STEVE_HOST_LAUNCH_NEVER_RAN_ON_REAL_MACHINE", "seat": "BENCH", "model": "opus",
        "since": 1795566993}, a
    assert b["item"] is None and b["model"] is None and b["seat"] is None and b["since"] == 1795567095, b
    e = Fake()          # the lane fixture runs no Claude: a read list with no detached unit is [], never unknown
    assert view_of(e)["claude_runs"] == {"observed_at": NOW, "rows": []}, view_of(e)["claude_runs"]
    e = Fake()
    e.reading["services_json"] = json.dumps({"why": "systemctl exited 1: no bus"})
    c = view_of(e)["claude_runs"]
    assert set(c) == {"unknown"} and "no bus" in c["unknown"], c


def t_steve_unit_jobs_with_detail():
    # Red before fix: view must carry unit_jobs with item, model, started_at, and newest progress line.
    e = Fake()
    e.reading["unit_jobs_json"] = json.dumps({"out": json.dumps({
        "observed_at": NOW - 2,
        "rows": [{
            "unit": "rm-codex-job-remote_launch_attempt.service",
            "engine": "codex",
            "name": "remote_launch_attempt",
            "started_at": NOW - 1800,
            "started_why": None,
            "item": "RIMMANDRAKE_FIX_REFUSED_REMOTE_LAUNCH_LEAVES_LIVE_ATTEMPT_BLOCKS_ITEM",
            "item_why": None,
            "model": "gpt-5.4",
            "progress": "2026-12-01 17:45:40 PST Close refused remote launch repair",
            "progress_why": None,
        }],
    })})
    u = view_of(e)["unit_jobs"]
    assert u["observed_at"] == NOW and len(u["rows"]) == 1, u
    row = u["rows"][0]
    assert row["name"] == "remote_launch_attempt"
    assert row["item"] == "RIMMANDRAKE_FIX_REFUSED_REMOTE_LAUNCH_LEAVES_LIVE_ATTEMPT_BLOCKS_ITEM"
    assert row["model"] == "gpt-5.4"
    assert row["started_at"] == NOW - 1800
    assert "Close refused remote launch repair" in row["progress"]
    # Empty list when probe ran cleanly with zero live unit jobs
    e = Fake()
    e.reading["unit_jobs_json"] = json.dumps({"out": json.dumps({"observed_at": NOW, "rows": []})})
    assert view_of(e)["unit_jobs"] == {"observed_at": NOW, "rows": []}
    # Unread / failed / missing / broken unit_jobs_json must report unknown ('could not look'), never []
    for bad_val, want in (
        (None, "could not look"),
        (json.dumps({"why": "python3 exited 1: no module"}), "no module"),
        (json.dumps({"out": "{broken"}), "could not look"),
        (json.dumps({"out": json.dumps({"observed_at": NOW, "unknown": "could not look: systemctl no bus"})}), "no bus"),
    ):
        e = Fake()
        if bad_val is None:
            e.reading.pop("unit_jobs_json", None)
        else:
            e.reading["unit_jobs_json"] = bad_val
        u = view_of(e)["unit_jobs"]
        assert set(u) == {"unknown"} and "could not look" in u["unknown"].lower() and want in u["unknown"], (bad_val, u)



def t_steve_every_reading_has_its_time():
    v = view_of(Fake())
    assert (v["written_at"] == NOW and v["machine"]["observed_at"] == NOW and v["games"]["observed_at"] == NOW
            and v["jobs"]["observed_at"] == NOW and v["unit_jobs"]["observed_at"] == NOW)


def t_steve_unread_is_unknown_with_cause():
    # a failed ssh keeps the last good numbers in the cache, and the view withholds them once they are old
    e = Fake()
    view_of(e)
    e.fail, e.clock = True, NOW + R.STEVE_STALE + 1
    v = view_of(e)
    c = e.files[R.STEVE_CACHE]
    assert c["good"]["load"] == "0.5" and c["routes"]["wsl"] is False and "no route" in c["why"], c
    assert "no route" in v["machine"]["unknown"] and v["machine"]["last_at"] == NOW and "load1" not in v["machine"], v["machine"]
    assert "unknown" in v["games"] and v["services"] is None and v["services_why"] and len(v["jobs"]["running"]) == 1, v
    e.fail = False
    e.clock += R.PROBE_EVERY + 1
    v = view_of(e)
    assert "why" not in e.files[R.STEVE_CACHE] and v["machine"]["load1"] == 0.5, "a returning ssh clears the failure"
    # a status or lock reading of the wrong shape is never DOWN, FREE or empty
    for output in ({"out": ""}, {"out": "unexpected output"}, {"why": "process list denied"}):
        e = Fake()
        e.reading["status_json"] = json.dumps(output)
        v = view_of(e)
        assert all(g["up"] is None and g["up_why"] for g in v["games"]["rows"]), (output, v["games"])
    for games in ("broken shape", [lockrow("a", "FREE"), lockrow("a", "FREE")], [lockrow("a", "ODD")]):
        e = Fake()
        e.reading["locks_json"] = json.dumps({"out": json.dumps({"games": games})})
        assert all(g["driver_state"] is None and "broken game lock JSON" in g["driver_why"] for g in view_of(e)["games"]["rows"]), games
    e = Fake()
    e.reading["locks_json"] = json.dumps({"out": json.dumps({"games": [lockrow("a", "UNKNOWN", cause="unreadable lock")]})})
    v = view_of(e)
    assert game(v, "Steve1")["driver_why"] == "unreadable lock" and "omitted" in game(v, "Steve2")["driver_why"], v["games"]
    # a lane folder that is missing, or holds a broken job, is null with its cause, never an empty list
    e = Fake()
    del e.dirs[R.TESTQ + "/pending"]
    e.files[R.TESTQ + "/running/r0.json"] = {"job": "broken"}
    v = view_of(e)["jobs"]
    assert v["queued"] is None and "no dir" in v["queued_why"] and v["running"] is None and "broken job record" in v["running_why"], v
    e.reading = good()
    assert "UNMEASURED" in game(view_of(e), "Steve1")["job"], "an unreadable lane leaves the driver's job UNMEASURED"
    # unreadable figures are left out and named, never 0
    e = Fake()
    e.reading.update(ram="garbage", gpu="none", load="x")
    m = view_of(e)["machine"]
    assert not {"mem_free_pct", "gpu_pct", "load1"} & set(m) and {"ram", "gpu", "load", "cpu_pct"} <= {x.split()[0] for x in m["issues"]}, m
    # a broken cache file is replaced, not trusted
    e = Fake()
    e.files[R.STEVE_CACHE] = ["broken cache"]
    assert view_of(e)["machine"]["load1"] == 0.5
    # the game count is omitted when the process list fails
    assert "if t=$(timeout 5" in R.STEVE_SCRIPT and "</dev/null" in R.STEVE_SCRIPT


UNIT_A = "rm-detached-bench-rimmandrake-finish-steve-host-launch-nev-1795566993.service"


def t_steve_claude_runs_carry_activity_and_context():
    """Each detached run carries its newest write time, hook state and context from SteveDesktop's own Augur session
    reading (augur.dashboard.unit_sessions), matched by unit; a reading that could not be taken says so on each row."""
    def view(block):
        e = Fake()
        e.reading["services_json"] = json.dumps({"out": DETACHED_LINE})
        if block is None:
            e.reading.pop("unit_sessions_json")      # a writer probe from before this reading
        else:
            e.reading["unit_sessions_json"] = block
        return view_of(e)["claude_runs"]["rows"][0]
    row = view(json.dumps({"out": json.dumps({"observed_at": NOW - 5, "rows": [
        {"unit": "rm-detached-other-1.service", "status": "idle", "last_at": NOW - 900, "context": 5, "context_window": None, "replies": True},
        {"unit": UNIT_A, "status": "busy", "last_at": NOW - 40, "context": 120573, "context_window": 1000000, "replies": True}]})}))
    assert (row["active_at"], row["status"], row["context"], row["window"], row["active_why"]) == (NOW - 40, "busy", 120573, 1000000, None), row
    assert row["item"] == "RIMMANDRAKE_FINISH_STEVE_HOST_LAUNCH_NEVER_RAN_ON_REAL_MACHINE", row
    row = view(json.dumps({"out": json.dumps({"observed_at": NOW - 5, "rows": [
        {"unit": UNIT_A, "status": "idle", "last_at": None, "context": 9, "context_window": None, "replies": False}]})}))
    assert row["active_at"] is None and row["active_why"] == "no write yet" and row["context"] is None, row
    row = view(json.dumps({"out": json.dumps({"observed_at": NOW - 5, "rows": []})}))
    assert row["active_at"] is None and "no Augur session" in row["active_why"] and row["context"] is None, row
    for block in (None, json.dumps({"why": "python3 exited 1: No module named augur.dashboard.unit_sessions"}),
                  json.dumps({"out": json.dumps({"unknown": "sessions reading 9m old"})}), json.dumps({"out": "[]"}),
                  json.dumps({"out": json.dumps({"observed_at": NOW, "rows": "x"})})):
        row = view(block)
        assert row["active_at"] is None and row["context"] is None and row["active_why"].startswith("could not look"), (block, row)


def t_steve_agents_for_augur():
    """The view carries SteveDesktop's own Augur agent rows (augur.dashboard.host_rows) as "agents"; a reading that
    could not be taken is could-not-look with its cause, never an empty list (owner 2026-12-18 7:22 PM PST)."""
    e = Fake()
    assert view_of(e)["agents"] == AGENTS
    for block, word in ((None, "probe did not report readable host_rows_json"),
                        (json.dumps({"why": "python3 exited 1: No module named augur.dashboard.host_rows"}), "No module named"),
                        (json.dumps({"out": json.dumps({"unknown": "could not look: Augur stopped writing"})}), "Augur stopped writing"),
                        (json.dumps({"out": "[]"}), "broken host_rows_json"),
                        (json.dumps({"out": "{broken"}), "JSON")):
        e = Fake()
        if block is None:
            e.reading.pop("host_rows_json")
        else:
            e.reading["host_rows_json"] = block
        v = view_of(e)
        a = v["agents"]
        assert list(a) == ["unknown"] and a["unknown"].startswith("could not look:") and word in a["unknown"], (block, a)
        assert v["machine"]["load1"] == 0.5, "machine reading survives unreadable host_rows_json"
    e = Fake()
    view_of(e)                                  # a good probe, then only failed ones past STEVE_STALE: no old rows sent
    e.fail, e.clock = True, e.clock + R.STEVE_STALE + R.PROBE_EVERY + 1
    a = view_of(e)["agents"]
    assert list(a) == ["unknown"] and "STEVE_STALE" in a["unknown"], a


def t_steve_one_ssh_per_probe():
    e = Fake()
    R.probe_steve(e)
    e.clock += R.PROBE_EVERY - 1
    R.probe_steve(e)
    assert e.calls == ["ssh"], "no second ssh inside PROBE_EVERY: %s" % e.calls
    e.clock += 2
    R.probe_steve(e)
    assert e.calls == ["ssh", "ssh"], e.calls
    e.fail = True
    e.clock += R.PROBE_EVERY
    R.probe_steve(e)
    e.clock += R.PROBE_EVERY - 1
    R.probe_steve(e)
    assert e.calls == ["ssh", "ssh", "ssh"], "no second ssh inside PROBE_EVERY after a failed probe: %s" % e.calls
    assert not re.search(r"^\s*ssh\b", R.STEVE_SCRIPT, re.M), "the probe opens no further ssh"
    assert all(w in R.STEVE_SCRIPT for w in ("game_lock.py", "game_instance.py", "services_json", "unit_jobs_json", "unit_sessions_json", "game_process_json", "host_rows_json", "RM_HOST", "~/rm/runner"))
    # the Python body of the probe, run here with fixture programs on PATH
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(d + "/rm/runner")
        os.makedirs(d + "/dev/MandrakeWorkflows/augur")
        python_fixture = """import json, sys
if sys.argv[1] == '-m':
    print(json.dumps({'observed_at': 1, 'rows': [], 'module': sys.argv[2]}))
elif 'game_lock.py' in sys.argv[1]:
    print(json.dumps({'games': []}))
else:
    print('Steve1 stopped port 5174')
"""
        for name, body in (("python3", python_fixture),
                           ("systemctl", "print('dbus.service loaded active running bus')\n")):
            with open(d + "/" + name, "w") as f:
                f.write("#!" + sys.executable + "\n" + body)
            os.chmod(d + "/" + name, 0o755)
        body = R.STEVE_SCRIPT.split("python3 - <<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
        body = body.replace("os.path.expanduser('~/rm/runner')", repr(d + "/rm/runner"))
        body = body.replace("os.path.expanduser('~/dev/MandrakeWorkflows/augur')", repr(d + "/dev/MandrakeWorkflows/augur"))
        run = lambda: R.parse_probe(subprocess.run([sys.executable, "-c", body], env=dict(os.environ, PATH=d), capture_output=True, text=True).stdout)  # noqa: E731
        got = run()
        assert all("out" in json.loads(got.get(k, "{}")) for k in ("locks_json", "status_json", "services_json", "unit_jobs_json", "unit_sessions_json")), got
        for field, module in (("unit_jobs_json", "augur.dashboard.unit_jobs"),
                              ("unit_sessions_json", "augur.dashboard.unit_sessions"),
                              ("host_rows_json", "augur.dashboard.host_rows")):
            payload = json.loads(json.loads(got[field])["out"])
            assert payload["module"] == module, (field, payload)
        os.rmdir(d + "/rm/runner")
        got = run()
        assert all("why" in json.loads(got[k]) for k in ("locks_json", "status_json")) and all("out" in json.loads(got[k]) for k in ("services_json", "unit_jobs_json", "unit_sessions_json", "host_rows_json")), got
        os.rmdir(d + "/dev/MandrakeWorkflows/augur")
        got = run()
        assert all("why" in json.loads(got[k]) for k in ("unit_jobs_json", "unit_sessions_json", "host_rows_json")), got


def t_steve_view_for_augur():
    e = Fake()
    v = view_of(e)
    m = v["machine"]
    assert v["schema"] == "augur.remote_host/1" and v["host"] == "SteveDesktop" and e.files[R.STEVE_CACHE]["view"] == v
    assert m["load1"] == 0.5 and m["ncpu"] == 18 and abs(m["mem_free_pct"] - 98.4) < 0.1 and m["gpu_pct"] == 27.0 and m["agents"] == 2, m
    assert m["cpu_pct"] is None and any("cpu_pct" in x for x in m["issues"]), "one sample is no CPU rate"
    # I/O wait is not busy; guest time is inside user time
    e = Fake()
    e.reading["stat"] = "cpu 100 0 0 0 0 0 0 0 0 0"
    view_of(e)
    e.clock += R.PROBE_EVERY + 1
    e.reading["stat"] = "cpu 110 0 0 0 90 0 0 0 10 0"
    assert view_of(e)["machine"]["cpu_pct"] == 10
    real, R.collect_steve_games = R.collect_steve_games, lambda *a, **k: 1 / 0
    try:
        e = Fake()
        v = view_of(e)
    finally:
        R.collect_steve_games = real
    assert "ZeroDivisionError" in v["unknown"] and e.files[R.STEVE_CACHE]["t"] == NOW, "the probe still writes its file"


def t_steve_check_tells_old_unread_and_decoded_apart():
    with tempfile.TemporaryDirectory() as d:
        p = d + "/s.json"
        out = subprocess.run
        run = lambda: out([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import steve_reading as R; sys.exit(R.check(%r))" % (HERE, p)], capture_output=True, text=True)  # noqa: E731
        r = run()
        assert r.returncode == 1 and "UNMEASURED" in r.stdout, r
        with open(p, "w") as f:
            json.dump({"view": {"machine": {"load1": 1}}}, f)
        r = run()
        assert r.returncode == 0 and "decoded" in r.stdout, r
        os.utime(p, (1, 1))
        r = run()
        assert r.returncode == 1 and "STALE" in r.stdout, r
        with open(p, "w") as f:
            json.dump({"view": {"machine": {"unknown": "no route"}}}, f)
        r = run()
        assert r.returncode == 1 and "no route" in r.stdout, r

        for malformed in ({"view": ["broken"]}, {"view": []}, {"view": {"machine": ["broken"]}}, {"view": {"machine": []}}):
            with open(p, "w") as f:
                json.dump(malformed, f)
            r = run()
            assert r.returncode == 1 and "UNMEASURED" in r.stdout and "expected an object" in r.stdout, r
        for unreadable in (json.dumps(["broken"]), "{broken"):
            with open(p, "w") as f:
                f.write(unreadable)
            r = run()
            assert r.returncode == 1 and "UNMEASURED" in r.stdout and "decoded" not in r.stdout and not r.stderr, r
        with open(p, "w") as f:
            json.dump({"view": {"unknown": "ZeroDivisionError: division by zero"}}, f)
        r = run()
        assert r.returncode == 1 and "UNMEASURED" in r.stdout and "ZeroDivisionError" in r.stdout and "decoded" not in r.stdout, r


def t_steve_silent_linux_rings_once():
    """2026-12-22 15:06 to 15:45 PST Guardian's Linux was dead with Windows up; the Conductor log got one line about a publish
    reading. Two failed probes in a row, more than SILENT_S after the last answer, write one line; the answer after it one more."""
    e = Fake()
    R.probe_steve(e)
    assert e.told == [], e.told
    e.fail, e.lan = True, True
    e.clock += R.PROBE_EVERY
    R.probe_steve(e)
    assert e.told == [], "one failed probe is not a dead machine: %s" % e.told
    e.clock += R.PROBE_EVERY
    e.log_broken = True
    R.probe_steve(e)
    assert e.told == [], e.told
    e.log_broken = False
    e.clock += R.PROBE_EVERY
    R.probe_steve(e)         # the log could not be written the first time: the line is still owed
    assert len(e.told) == 1 and "Windows answers" in e.told[0] and "9 min" in e.told[0] and "no route" in e.told[0], e.told
    e.clock += R.PROBE_EVERY
    R.probe_steve(e)
    assert len(e.told) == 1, "one silence is one line: %s" % e.told
    e.fail = False
    e.log_broken = True
    e.clock += R.PROBE_EVERY
    R.probe_steve(e)
    assert len(e.told) == 1, "a recovery line that could not be written stays owed: %s" % e.told
    e.log_broken = False
    e.clock += R.PROBE_EVERY
    R.probe_steve(e)
    assert len(e.told) == 2 and "answers again" in e.told[1], e.told
    e.clock += R.PROBE_EVERY
    R.probe_steve(e)
    assert len(e.told) == 2, e.told
    e.fail, e.lan = True, False
    for _ in range(2):
        e.clock += R.PROBE_EVERY
        R.probe_steve(e)
    assert len(e.told) == 3 and "Windows does not answer" in e.told[2], e.told
    e = Fake()                # the timer was off for an hour: its first failed probe is one failed probe
    R.probe_steve(e)
    e.fail = True
    e.clock += 3600
    R.probe_steve(e)
    assert e.told == [], e.told
    e = Fake()                # a good probe resets a prior single failure: non-consecutive failures never ring
    R.probe_steve(e)
    e.fail = True
    e.clock += R.PROBE_EVERY
    R.probe_steve(e)
    e.fail = False
    e.clock += R.PROBE_EVERY
    R.probe_steve(e)
    e.fail = True
    e.clock += 3600
    R.probe_steve(e)
    assert e.told == [], "non-consecutive failures must not ring: %s" % e.told


def t_steve_silent_line_tells_a_slow_path_from_a_dead_linux():
    """2026-12-30 19:38 to 19:50 PST the log called Guardian's Linux "dead or starved" while its timers ran and it took files over
    ssh: only the path was slow (a Tailscale relay, 10 MB in 94 s). A Linux that answers a Tailscale ping is not called dead."""
    def line(pong, lan=True):
        e = Fake()
        R.probe_steve(e)
        e.fail, e.lan, e.pong = True, lan, pong
        for _ in range(2):
            e.clock += R.PROBE_EVERY
            R.probe_steve(e)
        assert len(e.told) == 1, e.told
        return e.told[0], e
    slow, e_slow = line("via DERP(lax) in 730ms")
    assert "via DERP(lax) in 730ms" in slow and "dead" not in slow and "Linux runs" in slow, slow
    assert e_slow.calls.count("linux_pong") == 1, e_slow.calls
    dead, e_dead = line(None)
    assert "dead or starved" in dead and "no pong" in dead, dead
    assert e_dead.calls.count("linux_pong") == 1, e_dead.calls
    down, e_down = line("via DERP(lax) in 730ms", lan=False)
    assert "Windows does not answer" in down and "dead" not in down and "Linux runs" not in down, down
    assert "linux_pong" not in e_down.calls, e_down.calls

    class PingEnv(R.Env):
        def __init__(self, reply):
            self.reply, self.argvs = reply, []

        def run(self, argv, timeout=20):
            self.argvs.append(argv)
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply

    for raw, want in (
        ("pong from stevedesktop-wsl (100.64.0.2) via DERP(lax) in 730ms\n", "via DERP(lax) in 730ms"),
        ("pong from stevedesktop-wsl (100.64.0.2) via 192.168.86.62:41641 in 2ms\n", "via 192.168.86.62:41641 in 2ms"),
    ):
        pe = PingEnv((0, raw))
        assert pe.linux_pong() == want, (raw, pe.argvs)
        assert len(pe.argvs) == 1, pe.argvs
        argv = pe.argvs[0]
        assert argv[:2] == ["tailscale", "ping"] and R.STEVE_SSH in argv, argv
        assert any(argv[i:i + 2] in (["--c", "1"], ["-c", "1"]) for i in range(len(argv))) or "--c=1" in argv or "-c=1" in argv, argv

    for bad_reply in ((0, "timed out waiting for pong\n"), (0, ""),
                      (1, "pong from stevedesktop-wsl (100.64.0.2) via DERP(lax) in 730ms\n"),
                      R.Unmeasured("tailscale ping timed out")):
        pe = PingEnv(bad_reply)
        try:
            got = pe.linux_pong()
            raise AssertionError("expected Unmeasured for %r, got %r" % (bad_reply, got))
        except R.Unmeasured:
            pass


def main():
    bad = 0
    tests = [t_steve_games_up_and_driver, t_steve_games_send_the_hold_length_and_the_line_of_waiters, t_steve_third_game_is_read_and_shown, t_steve_jobs_by_name, t_steve_services_in_view, t_steve_claude_runs_by_unit_and_item,
             t_steve_claude_runs_carry_activity_and_context, t_steve_agents_for_augur,
             t_steve_unit_jobs_with_detail, t_steve_every_reading_has_its_time,
             t_steve_unread_is_unknown_with_cause, t_steve_one_ssh_per_probe, t_steve_view_for_augur,
             t_steve_check_tells_old_unread_and_decoded_apart, t_steve_silent_linux_rings_once,
             t_steve_silent_line_tells_a_slow_path_from_a_dead_linux]
    for t in tests:
        try:
            t()
            print("PASS %s" % t.__name__)
        except Exception as e:  # noqa: BLE001 - a crash of one promise's test is that promise's failure
            bad += 1
            print("FAIL %s %s: %s" % (t.__name__, type(e).__name__, e))
    print("FAILED %d" % bad if bad else "ALL PASS (%d)" % len(tests))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
