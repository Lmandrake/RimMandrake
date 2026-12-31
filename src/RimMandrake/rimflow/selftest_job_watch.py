#!/usr/bin/env python3
"""Tests of job_watch.py, one or more for each promise of design/specs/2026-12-25-job-watcher/boundary.md."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import traceback
import types
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

NOW = 1798200000.0


def fake_long_wait():
    """The names of ~/hansolo/harness/long_wait.py that the watcher uses, small enough to read here."""
    import re
    m = types.ModuleType("long_wait")
    m.BLIND_SLEEP_S, m.HOUR_S, m.DAY = 600, 3600, 60000
    m.LOCK_WAIT = re.compile(r"wait_lock\.sh|CLAIMED")
    m.sleeps = lambda c: 0 if "while" in c or "&\n" in c else sum(float(x) for x in re.findall(r"\bsleep (\d+)", c))
    m.said = {"seconds": 0, "on": "", "lock": False, "tag": "t_s001"}
    m.waited = lambda run, now: dict(m.said)
    m.live = lambda run: True
    return m


LW = fake_long_wait()
sys.modules["long_wait"] = LW
import job_watch as W  # noqa: E402


ART = {"pending": 0, "active": 0, "feeder": "inactive", "back": "Sat 2:10 PM", "daemon": "active", "covered": None}
AWAY = {"pending": 9, "daemon": "active", "away": "active", "covered": None, "behind": 0}


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))


def read(*parts):
    with open(os.path.join(*parts)) as fh:
        return fh.read()


def transcript(folder, calls, name="t_s001.jsonl"):
    """calls: (start, end or None, command[, the call's own limit in seconds])."""
    p = os.path.join(folder, name)
    rows = []
    for i, (a, b, cmd, *limit) in enumerate(calls):
        rows.append((a, {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "id": "c%d" % i, "input": dict({"command": cmd}, **({"timeout": limit[0] * 1000} if limit else {}))}]}}))
        if b:
            rows.append((b, {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "c%d" % i}]}}))
    with open(p, "w") as fh:
        for t, d in sorted(rows, key=lambda r: r[0]):
            fh.write(json.dumps(dict(d, timestamp=iso(t))) + "\n")
    return p


class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="job_watch_")
        self.addCleanup(d.cleanup)
        self.d = d.name
        LW.said = {"seconds": 0, "on": "", "lock": False, "tag": "t_s001"}

    def run_of(self, calls, holds=True):
        return {"run": "Mod-1", "kind": "HanSolo", "path": transcript(self.d, calls), "holds": holds, "folder": None,
                "roots": set()}

    def kinds(self, calls, holds=True, ended=()):
        return [c["kind"] for c in W.wait_cases(self.run_of(calls, holds), NOW, dict(ended))]

    def stage(self, script):
        """A run root, and below it a shell with the mark of a Claude shell, its output opened for append."""
        out = open(os.path.join(self.d, "out"), "a")
        mark = os.path.join(self.d, "shell-snapshots")
        os.makedirs(mark)
        with open(os.path.join(mark, "s.sh"), "w") as fh:
            fh.write(script)
        root = subprocess.Popen(["bash", "-c", "bash %s/s.sh; true" % mark], stdout=out, stderr=out, start_new_session=True)
        self.addCleanup(lambda: subprocess.run(["pkill", "-9", "-s", str(root.pid)]))
        self.addCleanup(out.close)
        time.sleep(1)
        return root

    def sleep_case(self, root, cmd):
        now = time.time()
        s = dict(self.run_of([]), roots={root.pid}, folder=self.d)
        os.makedirs(os.path.join(self.d, "inbox"), exist_ok=True)
        return s, {"kind": "SLEEP", "began": now, "since": now, "cmd": cmd, "text": "x", "key": "k", "run": "Mod-1"}

    def fx(self, **k):
        self.told, self.started, self.moved, self.live = [], [], [], set()
        base = {"off": lambda: None, "here": lambda now: [], "far": lambda now: [], "art": lambda: ART, "away": lambda: AWAY,
                "accounts": lambda: {}, "queue": lambda: {"starved": [], "waiters": []},
                "move": self.move, "under_way": lambda unit: unit in self.live,
                "steps": lambda now: [], "torn": lambda: [], "hands": lambda now: [], "tell": lambda text, now: self.told.append(text),
                "start": lambda unit: self.started.append(unit)}
        return dict(base, **k)

    def move(self, run, game, unit, log):
        self.moved.append((run, game, unit, log))
        self.live.add(unit)

    def ended(self, text, i=-1):
        """The unit of the i-th move ends, and its output holds `text`."""
        _run, _game, unit, log = self.moved[i]
        with open(log, "w") as fh:
            fh.write(text)
        self.live.discard(unit)

    def queue_tick(self, now, *starved, waiters=None, **fx):
        """A tick in which shared_queue's look names these runs as starved, and these (else the same) as waiters."""
        view = {"starved": list(starved), "waiters": list(starved if waiters is None else waiters)}
        if not hasattr(self, "acts"):           # one set of acts for the test: what was told and moved adds up
            self.acts = self.fx(art=lambda: dict(ART, feeder="active"))
        return W.tick(now, dict(self.acts, **dict({"queue": lambda: view}, **fx)), self.d)

    def case(self, act="TOLD", key="WAIT Mod-1"):
        return {"kind": "WAIT", "run": "Mod-1", "key": key, "text": "Mod-1 waits", "since": NOW, "act": act}


def t_a_sleep_of_ten_minutes_is_a_case_after_ten_minutes(self):
    self.assertEqual(self.kinds([(NOW - 600, None, "sleep 600")]), ["SLEEP"])
    self.assertEqual(self.kinds([(NOW - 601, None, "sleep 2700; tail log")]), ["SLEEP"])
    self.assertEqual(self.kinds([(NOW - 599, None, "sleep 2700; tail log")]), [])
    self.assertEqual(self.kinds([(NOW - 900, None, "sleep 540; tail log")]), [])
    self.assertEqual(self.kinds([(NOW - 900, NOW - 5, "sleep 700")]), [], "the call has ended")
    self.assertEqual(self.kinds([(NOW - 900, None, "sleep 700")], holds=False), ["SLEEP"])


def t_a_line_of_another_shape_is_passed_over(self):
    s = self.run_of([(NOW - 700, None, "sleep 1500")])
    with open(s["path"], "a") as fh:
        for d in ({"type": "system", "message": "a \"tool_use\" word"}, {"type": "user", "message": {"content": "tool_result"}}, []):
            fh.write(json.dumps(dict(d, timestamp=iso(NOW - 600)) if d else d) + "\n")
    self.assertEqual([c["kind"] for c in W.wait_cases(s, NOW, {})], ["SLEEP"])


def t_a_call_whose_answer_was_lost_is_closed(self):
    """2026-12-27: a full disk lost the tool_result of a call, and GAME DAYS was told of a command that had ended 55 min before.
    The model writes its next message only after each call of the last one has its answer, so a later message of the same
    thread closes it. Calls of one message, and another thread's messages, close nothing."""
    def line(t, mid, thread, *body):
        return json.dumps({"type": "assistant", "timestamp": iso(t), "parent_tool_use_id": thread,
                           "message": {"id": mid, "content": list(body)}}) + "\n"

    def bash(cid):
        return {"type": "tool_use", "name": "Bash", "id": cid, "input": {"command": cid}}

    def still(*lines):
        p = os.path.join(self.d, "lost.jsonl")
        with open(p, "w") as fh:
            fh.write("".join(lines))
        return [c[0] for c in W.open_calls(p, NOW)]
    lost = line(NOW - 900, "m1", None, bash("lost"))
    self.assertEqual(still(lost), ["lost"])
    self.assertEqual(still(lost, line(NOW - 600, "m2", None, {"type": "text", "text": "The disk filled."})), [])
    self.assertEqual(still(lost, line(NOW - 600, "m2", None, bash("next"))), ["next"])
    self.assertEqual(still(lost, line(NOW - 899, "m1", None, bash("beside"))), ["lost", "beside"])
    self.assertEqual(still(lost, line(NOW - 899, "m1", None, bash("beside")),
                           line(NOW - 600, "m2", None, bash("next"))), ["next"])
    self.assertEqual(still(lost, line(NOW - 600, "s1", "toolu_agent", bash("sub"))), ["lost", "sub"])
    self.assertEqual(still(lost, line(NOW - 700, "s1", "toolu_agent", bash("sub")), line(NOW - 600, "m2", None, bash("next"))),
                     ["sub", "next"])
    self.assertEqual(still(lost, line(NOW - 700, "s1", "toolu_agent", bash("sub")),
                           line(NOW - 600, "s2", "toolu_agent", {"type": "text", "text": "The disk filled."})), ["lost"])


def t_a_wait_for_another_jobs_game_passes(self):
    self.assertEqual(self.kinds([(NOW - 900, None, "sleep 1200; grep CLAIMED wait.log")]), [])
    LW.said = {"seconds": 3000, "on": "x", "lock": True, "tag": "t_s001"}
    self.assertEqual(self.kinds([(NOW - 601, None, "until x")]), [])


def t_the_same_sleep_again_is_told_not_ended(self):
    first = W.wait_cases(self.run_of([(NOW - 700, None, "sleep 1500")]), NOW, {})[0]
    ended = {first["key"]: first["same"]}
    self.assertEqual(W.wait_cases(self.run_of([(NOW - 700, None, "sleep 1500")]), NOW + 300, ended), [], "the same call goes on")
    again = W.wait_cases(self.run_of([(NOW - 5000, NOW - 690, "x"), (NOW - 650, None, "sleep 1500")]), NOW + 60, ended)
    self.assertEqual([c["kind"] for c in again], ["SLEEP AGAIN"])


def t_a_wait_on_a_held_game_is_named_once(self):
    LW.said = {"seconds": 1801, "on": "until grep", "lock": False, "tag": "t_s001"}
    sits = [(NOW - 601, None, "until grep -q DONE log; do sleep 20; done")]
    a, = W.wait_cases(self.run_of(sits), NOW, {})
    b, = W.wait_cases(self.run_of(sits), NOW + 3600, {})
    self.assertEqual((a["kind"], a["key"]), ("WAIT", b["key"]))
    later, = W.wait_cases(self.run_of([(NOW - 900, NOW - 700, "ls")] + sits), NOW, {})
    self.assertEqual(later["key"], a["key"], "a later long command of the same session adds no second row")
    self.assertEqual(self.kinds(sits, holds=False), [])
    self.assertEqual(self.kinds([]), [], "its turn has ended and its script works on: the session waits for nothing")
    self.assertEqual(self.kinds([(NOW - 599, None, "until x")]), [])
    LW.said["on"] = "nothing, its turn had ended"
    self.assertEqual(self.kinds(sits), [])
    LW.said.update(seconds=1800, on="until grep")
    self.assertEqual(self.kinds(sits), [])


def watch_a_wait(self, row, ended=True):
    """Every look of the watcher at one long command, as job_watch_cases.json holds it. -> [(time, case)]."""
    LW.said = {"seconds": row["waited_min"] * 60, "on": "x", "lock": False, "tag": "t_s001"}
    mem, out = {}, []
    path = transcript(self.d, [(row["began"], row["ended"] if ended else None, row["cmd"], row["limit_s"])])
    s = {"run": row["run"], "kind": "HanSolo", "path": path, "holds": True, "games": ["j"], "folder": None, "roots": set()}
    for t, frm, to, ticks, wrote, sign, *clock in row["looks"]:
        facts = {"tally": {"j": [frm, to, ticks, wrote]}, "clock": {"j": clock} if clock else {}, "files": {"out": [sign % 1000, sign]}, "output": True}
        out += [(t, c) for c in W.wait_cases(s, t, {}, W.follow(s, t, mem, lambda s: facts))]
    return out


def recorded(run):
    with open(os.path.join(HERE, "acceptance", "job_watch_cases.json")) as fh:
        return next(r for r in json.load(fh)["waits"] if r["run"].startswith(run + "-"))


def t_the_five_waits_of_december_26_replay(self):
    """None of them calls: the longest, IgnitionReview003, played the two days that the brief of a review orders."""
    for run in ("IgnitionReview003", "Ignition", "SharedBiomeEngineReview002", "ExpertOffersReview007", "SmallThings"):
        got = watch_a_wait(self, recorded(run))
        self.assertEqual({(c["kind"], c["act"]) for _, c in got}, {("WAIT", "NOTED")}, run)
    t, c = next(x for x in watch_a_wait(self, recorded("IgnitionReview003")) if "1.7 game days" in x[1]["text"])
    self.assertEqual(t, recorded("IgnitionReview003")["told"], "it was told at this look then")


def t_the_ordered_days_of_play_wake_nobody(self):
    """Six runs were told on 2026-12-26 and 27 for 1.2 to 2.4 days; the longest plays among them were the three days of the brief."""
    LW.said = {"seconds": 3000, "on": "x", "lock": False, "tag": "t_s001"}
    s = self.run_of([(NOW - 3000, None, "python3 -u tools/meals3.py", 9000)])
    for ticks, kind in ((180502, "WAIT"), (3.5 * LW.DAY, "WAIT"), (3.6 * LW.DAY, "GAME DAYS")):      # 180,502: quiet3, 2026-12-26
        c, = W.wait_cases(s, NOW, {}, {"c0": {"ticks": ticks, "silent": 0, "why": None}})
        self.assertEqual(c["kind"], kind, ticks)
    self.assertIn("3.6 game days", c["text"])
    self.assertEqual(c["act"], "TOLD")
    s = self.run_of([(NOW - 3600, NOW - 3400, "ls"), (NOW - 3000, None, "python3 -u tools/meals4.py", 9000)])      # c1, the same session
    later, = W.wait_cases(s, NOW + 300, {}, {"c1": {"ticks": 5 * LW.DAY, "silent": 0, "why": None}})
    self.assertEqual((later["kind"], later["key"]), ("GAME DAYS", c["key"]), "one line per session of the run")


def t_a_game_that_plays_by_its_speed_is_alive(self):
    """2026-12-27 5:40 AM: week5.py played two days by set_time_speed. It counted no step, printed at its end, and the log was full."""
    row = recorded("FirstLanding")
    got = watch_a_wait(self, row)
    self.assertEqual({(c["kind"], c["act"]) for _, c in got}, {("WAIT", "NOTED")})
    self.assertIn("1.1 game days", got[-1][1]["text"], "the days that its clock ran are counted too")
    last = row["looks"][-1]
    frozen = [[last[0] + 300 * i] + last[1:7] + [last[7] + 300 * i] for i in range(1, 5)]
    dead = [[last[0] + 300 * i] + last[1:] for i in range(1, 5)]
    for more, why in ((frozen, "calls are answered, but the clock stands: frozen, or a loop that asks a paused game"),
                      (dead, "the script is dead: no call reads the clock any more, though the game may run on")):
        told = [(t, c["kind"]) for t, c in watch_a_wait(self, dict(row, looks=row["looks"] + more), ended=False) if c["act"] == "TOLD"]
        self.assertEqual(told[0], (last[0] + 900, "WAIT HANGS"), why)


def t_a_wait_that_hangs_is_told_once(self):
    row = dict(recorded("SmallThings"), limit_s=3600)
    last = row["looks"][-1]
    row["looks"] = row["looks"] + [[last[0] + 300 * i] + last[1:] for i in range(1, 4)]
    got = watch_a_wait(self, row, ended=False)
    told = [(t, c) for t, c in got if c["act"] == "TOLD"]
    self.assertEqual({(c["kind"], c["key"]) for _, c in told}, {("WAIT HANGS", "WAIT HANGS %s c0" % row["run"])}, "one key: one line")
    self.assertEqual(told[0][0], last[0] + 300, "the first look after 15 minutes with no sign")
    self.assertIn("changed for 19 min", told[0][1]["text"])
    self.assertEqual([c for _, c in watch_a_wait(self, dict(row, looks=row["looks"][:4], limit_s=1300), ended=False) if c["act"] == "TOLD"], [],
                     "its own limit gives the command back to the run before the next look")
    steps = [[t, a, b + i, n + i, t - 1, sign] for i, (t, a, b, n, _, sign) in enumerate(row["looks"])]
    grows = [x[:5] + [x[0] - 60] for x in row["looks"]]
    for looks, why in ((steps, "the game steps"), (grows, "the output or the log grows")):
        self.assertEqual([c for _, c in watch_a_wait(self, dict(row, looks=looks), ended=False) if c["act"] == "TOLD"], [], why)


def t_an_unread_wait_is_never_called(self):
    LW.said = {"seconds": 3000, "on": "x", "lock": False, "tag": "t_s001"}
    s = self.run_of([(NOW - 3000, None, "python3 long.py", 9000)])
    old = [0, 900000, 900000, NOW - 9000]                         # days that passed before this command began
    for facts, says in (({"tally": {"j": None}, "files": {}, "output": False}, "game time could not be read"),
                        ({"tally": {"j": old}, "files": {}, "output": False}, "game time could not be read"),
                        ({"tally": {"j": old}, "files": {"log": [1, NOW - 60]}, "output": True}, "last sign of work 1 min ago")):
        mem = {}
        for t in (NOW - 2400, NOW):
            now_ = dict(facts, files={p: [t, t - 60] for p in facts["files"]})
            c, = W.wait_cases(s, t, {}, W.follow(s, t, mem, lambda s: now_))
        self.assertEqual((c["kind"], c["act"]), ("WAIT", "NOTED"))
        self.assertIn(says, c["text"])
    self.assertIn("could not be read", W.wait_cases(s, NOW, {})[0]["text"], "a look with no reading at all")

    def broken(s):
        raise OSError("the drive is gone")
    c, = W.wait_cases(s, NOW, {}, W.follow(s, NOW, {}, broken))
    self.assertEqual(c["act"], "NOTED")
    self.assertIn("the drive is gone", c["text"])


def t_only_the_days_of_this_command_count(self):
    LW.said = {"seconds": 3000, "on": "x", "lock": False, "tag": "t_s001"}
    s = self.run_of([(NOW - 3000, None, "python3 long.py", 9000)])

    def days(*ticks):
        """The longest stretch of the command; a row is (to, ticks), one each 5 minutes, all counted in the command."""
        mem = {}
        for i, (to, n) in enumerate(ticks):
            t = NOW - 2700 + 300 * i
            seen = W.follow(s, t, mem, lambda s: {"tally": {"j": [0, to, n, t - 1]}, "files": {}, "output": True})
        return seen["c0"]["ticks"]
    self.assertEqual(days((300000, 300000), (340000, 340000)), 40000, "a stretch that stood at the first look counts from there")
    self.assertEqual(days((300000, 300000), (70000, 70000)), 70000, "a stretch that began after it counts whole")
    self.assertEqual(days((9000, 9000), (59000, 50000), (5000, 5000), (59000, 51000)), 51000, "short scenes are not added up")

    def clock(*reads, tally=None):
        mem = {}
        for i, (tick, at) in enumerate(reads):
            seen = W.follow(s, NOW, mem, lambda s: {"tally": {"j": tally}, "clock": {"j": [tick, NOW - 2700 + at]}, "files": {}, "output": True})
        return seen["c0"]["ticks"]
    self.assertEqual(clock((900000, 0), (930000, 300), (960000, 600)), 60000, "a clock that no step moved: from its first reading")
    self.assertEqual(clock((900, 0), (30900, 300), (5000000, 600), (5000600, 900)), 30000, "a load of a later save is no time that passed")
    self.assertEqual(clock((900, 0), (30900, 300), (700, 600), (20700, 900)), 30000, "a new map begins a new stretch")
    self.assertEqual(clock((900, 0), (90900, 300), tally=[0, 9000, 9000, NOW - 1]), 0, "counted steps are read before the clock")
    self.assertIsNone(clock((900, -900)), "the clock was read before this command began")
    mem = {}
    W.follow(s, NOW, mem, lambda s: {"tally": {}, "files": {}, "output": False})
    self.assertEqual(len(mem), 1)
    W.follow(self.run_of([]), NOW, mem, lambda s: {})
    self.assertEqual(mem, {}, "a command that ended is forgotten")


def t_a_quiet_wait_wakes_nobody(self):
    note = dict(self.case("NOTED"), note="its game time could not be read")
    fx = self.fx(here=lambda now: [note], art=lambda: dict(ART, feeder="active"))
    r = W.tick(NOW, fx, self.d)
    self.assertEqual((self.told, r["quiet"]), ([], {"Mod-1": note["note"]}), "the state screen reads it here")
    self.assertIn("NOTED", read(self.d, "cases.md"))
    W.tick(NOW + 300, self.fx(here=lambda now: [self.case(key="GAME DAYS Mod-1")], art=lambda: dict(ART, feeder="active")), self.d)
    self.assertEqual(len(self.told), 1, "a wait that was quiet first is still told when it turns bad")
    self.assertEqual(json.loads(read(self.d, "reading.json"))["quiet"], {})


def t_the_signs_of_a_live_command_are_read(self):
    """The real reader, on a real shell: the file that the command writes, the game's log and the count of its steps."""
    import game_instance as GI
    root = self.stage("sleep 60 > %s/child.log 2> %s/tmp.BVSwy0IoI2; echo x" % (self.d, self.d))
    log, count = os.path.join(self.d, "Player.log"), os.path.join(self.d, "count")
    os.makedirs(count)
    for p, text in ((log, "x"), (os.path.join(count, "%d.json" % GI.port("j")), '{"from": 1, "to": 601, "ticks": 600}')):
        with open(p, "w") as fh:
            fh.write(text)
    s = {"roots": {root.pid}, "games": ["j", "k"]}
    calls = os.path.join(count, "port_%d" % GI.port("j"))
    os.makedirs(calls)
    for name, text in (("20261227T130001_1_000001.json", '{"ticks": {"last": 500}, "ended": 11.0}'), ("20261227T130002_1_000001.json", '{"ticks": {"last": 900}, "ended": 12.5}'),
                       ("20261227T130003_1_000001.json", '{"ticks": {"last": null}, "ended": 13.0}'), ("20261227T130004_1_000001.json", '{"tic'),
                       ("20261227T130005_1_000001.json.tmp", '{"ticks": {"last": 7}, "ended": 14.0}')):
        with open(os.path.join(calls, name), "w") as fh:
            fh.write(text)
    f = W.facts(s, counts=count, log_of=lambda letter: log if letter == "j" else os.path.join(self.d, "none"), calls=count)
    self.assertEqual(f["clock"], {"j": [900, 12.5]}, "the newest call that read the game's clock; game k has no call")
    self.assertEqual((f["tally"]["j"][:3], f["tally"]["k"]), ([1, 601, 600], None))
    self.assertEqual(f["files"][log][0], 1)
    self.assertIn(os.path.join(self.d, "child.log"), f["files"])
    self.assertIn(os.path.join(self.d, "out"), f["files"])
    self.assertNotIn(os.path.join(self.d, "tmp.BVSwy0IoI2"), f["files"], "rb.sh makes a new mktemp file at each call: a loop of them that hangs is no sign of work")
    self.assertFalse(f["output"], "the log of one held game could not be read, so silence proves nothing")
    self.assertTrue(W.facts(dict(s, games=["j"]), counts=count, log_of=lambda letter: log)["output"])
    self.assertFalse(W.facts(dict(s, games=["j"], roots={1 << 30}), counts=count, log_of=lambda letter: log)["output"], "no shell of the run was found")
    above = W.table()                   # the run was started by another shell, whose command waits for a lock
    above[root.pid] = (1 << 30,) + above[root.pid][1:]
    above[1 << 30] = (0, 9999, "bash /x/shell-snapshots/outer.sh; grep %s wait.log" % "CLAIMED")
    with unittest.mock.patch.object(W, "table", lambda: above):
        self.assertIn(os.path.join(self.d, "child.log"), W.facts(dict(s, games=["j"]), counts=count, log_of=lambda letter: log)["files"],
                      "a shell above the run's process is not its command")
    with unittest.mock.patch.object(W, "cpu_of", side_effect=PermissionError("denied")):
        f = W.facts(dict(s, games=["j"]), counts=count, log_of=lambda letter: log, calls=count)
    self.assertIsNone(f["work"], "a process that could not be read leaves the work unread")
    self.assertIn("denied", f["unread"])


def looks_at(self, script, n=3, gap=0.5):
    """`script` under a real shell of a run that holds a game, seen by the real reader at `n` looks, `gap` seconds apart,
    with a hang after `gap` seconds: the case of the last look. The floor is raised: over half a second the true floor is
    under one clock tick, where over the 300 s of the timer it is 300 ticks."""
    root = self.stage(script)
    log = os.path.join(self.d, "Player.log")
    with open(log, "w") as fh:
        fh.write("x")
    LW.said = {"seconds": 3000, "on": "x", "lock": False, "tag": "t_s001"}
    s = dict(self.run_of([(time.time() - 3000, None, script, 9000)]), roots={root.pid}, games=["j"])
    mem = {}
    with unittest.mock.patch.object(W, "HANG_S", gap), unittest.mock.patch.object(W, "WORK_CORE", 0.1):
        for i in range(n):
            time.sleep(gap if i else 0)
            t = time.time()
            seen = W.follow(s, t, mem, lambda s: W.facts(s, counts=self.d, log_of=lambda g: log, calls=self.d))
        c, = W.wait_cases(s, t, {}, seen)
    return c


def t_a_silent_worker_is_alive(self):
    """2026-12-31 11:52 AM PST: a deploy copied some 30 files a second, its output in a file that it wrote at its end, and was
    told as a hang. The files here are under mktemp names, which the reader of files passes over, so only the work speaks."""
    worker = ("import tempfile, os\nwhile True:\n    fd, p = tempfile.mkstemp(dir=%r)\n"
              "    os.write(fd, b'x' * 2000000); os.close(fd); os.remove(p)\n" % self.d)
    with open(os.path.join(self.d, "copy.py"), "w") as fh:
        fh.write(worker)
    c = looks_at(self, "python3 %s/copy.py" % self.d)
    self.assertEqual((c["kind"], c["act"]), ("WAIT", "NOTED"), c["text"])


def t_a_poller_that_does_nothing_is_still_told(self):
    """A light check, and a check that takes much processor time in a new process each time: measured 2026-12-31, a loop of
    `./game` took more of the processor than a deploy did."""
    for i, script in enumerate(("touch q; until grep -q DONE q; do sleep 0.2; done",
                                "until python3 -c 'import sys; sys.exit(sum(range(3000000)) > 0)'; do sleep 0.1; done")):
        one = Case()
        one.setUp()
        self.addCleanup(one.doCleanups)
        c = looks_at(one, "cd %s; %s" % (one.d, script))
        self.assertEqual((c["kind"], c["act"]), ("WAIT HANGS", "TOLD"), c["text"])


def after_looks(self, *readings):
    """The case at the last of the looks, one each 5 minutes; no file and no log changes. A reading is the reader's `work`:
    {process: seconds of processor time it used itself}, or None for one that could not be read."""
    LW.said = {"seconds": 3000, "on": "x", "lock": False, "tag": "t_s001"}
    s = self.run_of([(NOW - 3000, None, "python3 long.py", 9000)])
    mem = {}
    for i, work in enumerate(readings):
        t = NOW - 300 * (len(readings) - 1 - i)
        f = {"tally": {}, "files": {"log": [1, NOW - 3000]}, "output": True, "work": work, "unread": None if work else "no /proc here"}
        seen = W.follow(s, t, mem, lambda s: f)
    c, = W.wait_cases(s, NOW, {}, seen)
    return c


def t_only_a_process_that_stood_at_the_last_look_shows_work(self):
    """The floor, and the processes that count."""
    after = lambda *r: after_looks(self, *r)  # noqa: E731
    floor = W.WORK_CORE * 300
    idle = [{"9:1": 5.0}] * 5
    self.assertEqual(after(*idle)["kind"], "WAIT HANGS")
    self.assertEqual(after(*idle[:4], {"9:1": 5.0 + floor * 1.1})["kind"], "WAIT", "it worked between the last two looks")
    self.assertEqual(after(*idle[:4], {"9:1": 5.0 + floor * 0.9})["kind"], "WAIT HANGS", "below the floor: a loop's own turns")
    self.assertEqual(after(*idle[:4], {"9:1": 5.0, "10:2": 200.0})["kind"], "WAIT HANGS", "a new process is compared with nothing")
    self.assertEqual(after(*idle[:4], {"9:2": 200.0})["kind"], "WAIT HANGS", "the same number, another process")
    self.assertEqual(after({"9:1": 5.0})["kind"], "WAIT", "one reading compares with nothing: the silence is counted from it")
    self.assertEqual(after(*idle[:2])["kind"], "WAIT", "5 min after the first reading is still under the hang line")
    self.assertEqual(after(*idle[:3])["kind"], "WAIT", "10 min after the first reading is still under the hang line")
    self.assertEqual(after(*idle[:4])["kind"], "WAIT HANGS", "15 min after the first reading crosses the hang line")


def t_unread_processor_time_is_not_no_work(self):
    c = after_looks(self, *[{"9:1": 5.0}] * 4, None)
    self.assertEqual((c["kind"], c["act"]), ("WAIT", "NOTED"), "could not read is not no work")
    self.assertIn("processor time of its command could not be read (no /proc here)", c["text"])

    real = W.cpu_of
    self.assertIsNone(real(2 ** 31 - 2), "a process that ended")
    with unittest.mock.patch("builtins.open", side_effect=PermissionError("denied")):
        self.assertRaises(OSError, real, os.getpid())


def t_a_long_sleep_ends_and_the_run_lives(self):
    cmd = "sleep 733; echo NEXT PART RAN; sleep 3 && echo LAST"
    root = self.stage(cmd)
    s, c = self.sleep_case(root, cmd)
    got = W.end_sleep(s, c, time.time())
    self.assertEqual(got["act"], "ENDED", got)
    self.assertEqual(root.wait(timeout=20), 0)
    out = read(self.d, "out")
    self.assertIn("JOB WATCHER ended", out)
    self.assertIn("project", out)
    self.assertIn("NEXT PART RAN", out)
    self.assertIn("LAST", out)
    note, = os.listdir(os.path.join(self.d, "inbox"))
    self.assertIn("project", read(self.d, "inbox", note))
    procs = lambda args: {10: (1, 5, "bash /tmp/shell-snapshots/s.sh"), 11: (10, 5, args)}  # noqa: E731
    self.assertEqual(W.find_sleep(procs("sleep 10"), {10}, 5, "sleep 733; sleep 10"), [])
    self.assertEqual(W.find_sleep(procs("sleep 15"), {10}, 5, "sleep 15m; ./check.sh"), [])
    self.assertEqual(W.find_sleep(procs("sleep 600"), {10}, 5, "sleep 600m; ./check.sh"), [])
    self.assertEqual(W.find_sleep(procs("sleep 15m"), {10}, 5, "sleep 15m; ./check.sh"), [11])
    hold = {10: (1, 5, "bash /tmp/shell-snapshots/s.sh"), 11: (10, 5, "python3 hs_game_lock.py run Steve1 -- bash -c exec sleep 3600"),
            12: (11, 5, "sleep 3600")}
    self.assertEqual(W.find_sleep(hold, {10}, 5, "hs_game_lock.py run Steve1 -- bash -c 'exec sleep 3600'"), [], "this sleep holds a game")


def t_each_long_sleep_of_one_command_ends(self):
    root = self.stage("sleep 731; sleep 732; echo DONE")
    s, c = self.sleep_case(root, "sleep 731; sleep 732; echo DONE")
    self.assertEqual(W.end_sleep(s, c, time.time())["act"], "ENDED")
    self.assertEqual(root.wait(timeout=20), 0)


def t_an_unsure_sleep_is_never_ended(self):
    root = self.stage("sleep 734 & sleep 735; echo x")
    s, c = self.sleep_case(root, "sleep 734 & sleep 735; echo x")
    self.assertEqual(W.end_sleep(s, c, time.time())["act"], "TOLD")
    self.assertIsNone(root.poll())
    s, c = self.sleep_case(root, "sleep 733; long_work")
    self.assertIsNone(W.end_sleep(s, dict(c, began=c["began"] - 740), time.time()), "its sleep is over and its next part works: no case")
    s, c = self.sleep_case(root, "sleep 999")
    self.assertEqual(W.end_sleep(s, c, time.time())["act"], "TOLD")
    s, c = self.sleep_case(root, "sleep 735; x")
    c["began"] -= 4000                       # the call is an hour older than this shell: another call's sleep
    self.assertIsNone(W.end_sleep(s, c, time.time()))
    self.assertIsNone(root.poll())


def t_a_sleep_of_another_call_is_never_ended(self):
    """The shell is far younger than the call, and the call's sleep is not over: the matching sleep is another call's."""
    root = self.stage("sleep 7350; echo x")
    s, c = self.sleep_case(root, "sleep 7350; echo x")
    got = W.end_sleep(s, dict(c, began=c["began"] - 4000), time.time())
    self.assertEqual(got and got["act"], "TOLD")
    self.assertIsNone(root.poll(), "the sleep goes on")


def t_an_empty_art_queue_names_its_stopped_feeder(self):
    seen = {}
    self.assertEqual(W.art_cases(ART, seen, NOW), [])
    self.assertEqual(W.art_cases(ART, seen, NOW + 599), [])
    c, = W.art_cases(ART, seen, NOW + 600)
    self.assertEqual(c["kind"], "ART QUEUE EMPTY")
    self.assertIn("Sat 2:10 PM", c["text"])
    for other in ({"pending": 1}, {"active": 1}, {"feeder": "active"}):
        s2 = {}
        W.art_cases(dict(ART, **other), s2, NOW)
        self.assertEqual(W.art_cases(dict(ART, **other), s2, NOW + 9999), [], other)


def t_a_lost_record_is_named(self):
    import shared_append
    reg, gone, fine = (os.path.join(self.d, x) for x in ("registry.jsonl", "gone.jsonl", "fine.jsonl"))

    def add(path, text):
        with open(path, "a") as fh:
            fh.write(text)
    add(reg, '{"a": 1}\n{"a": 2}\n')
    s0 = os.path.getsize(reg)
    add(fine, '{"a": 1}\n')
    fx, quiet = self.fx(torn=lambda: [reg, gone, fine], art=lambda: dict(ART, feeder="active")), {}
    seen_at = []
    real_torn_since = shared_append.torn_since

    def spy_torn_since(path, at=0):
        seen_at.append((path, at))
        return real_torn_since(path, at)

    with unittest.mock.patch.object(shared_append, "torn_since", side_effect=spy_torn_since):
        self.assertEqual(W.tick(NOW, fx, self.d)["blind"], {}, "a file that is not there is no blind look")
        self.assertEqual(self.told, [])
        add(reg, 'tail of a longer one"}\n{"a": 3}\n')
        s1 = os.path.getsize(reg)
        for i in range(1, 4):
            W.tick(NOW + 300 * i, fx, self.d)
        self.assertEqual(len(self.told), 1, "one line for one loss")
        self.assertIn("registry.jsonl holds 1 torn line", self.told[0])
        self.assertIn("artreg.py restore --apply", self.told[0])
        self.assertIn("shared_append.py drop-torn " + reg, self.told[0])
        add(reg, 'x"}\ny"}\n')
        s2 = os.path.getsize(reg)
        W.tick(NOW + 1500, fx, self.d)
        self.assertIn("holds 3 torn lines", self.told[1])
        with open(reg, "w") as fh:
            fh.write('{"a": 1}\n')
        s3 = os.path.getsize(reg)
        W.tick(NOW + 1800, fx, self.d)
        self.assertEqual(len(self.told), 2, "a repaired file is no case")
        add(fine, 'x"}\n')
        W.tick(NOW + 2100, fx, self.d)
        self.assertNotIn("restore", self.told[2], "only the registry can be restored by a program")
    self.assertEqual(W.torn_cases([reg], quiet, NOW), [], "a repaired file is no case")
    self.assertEqual([at for p, at in seen_at if p == reg], [0, s0, s1, s1, s1, s2, s3],
                     "each tick reads only what came after the last one")


def t_a_filled_queue_starts_the_clock_again(self):
    seen = {}
    W.art_cases(ART, seen, NOW)
    W.art_cases(dict(ART, pending=3), seen, NOW + 300)
    self.assertEqual(W.art_cases(ART, seen, NOW + 700), [])


def t_a_dead_art_daemon_starts_again(self):
    dead = dict(ART, pending=5, daemon="failed")
    seen = {}
    W.art_cases(dead, seen, NOW)
    c, = W.art_cases(dead, seen, NOW + 600)
    self.assertEqual((c["kind"], c["start"]), ("ART QUEUE STOPPED", "rm-artpiped.service"))
    seen = {}
    held = dict(dead, covered="stop family art")
    W.art_cases(held, seen, NOW)
    self.assertEqual(W.art_cases(held, seen, NOW + 9999), [])

    for sub in ("pending", "active"):
        os.makedirs(os.path.join(self.d, "artpipe", sub), exist_ok=True)
    open(os.path.join(self.d, "artpipe", "pending", "one.json"), "w").close()
    old_data, old_ctl, old_tg = W.DATA, sys.modules.get("control"), sys.modules.get("timers_guard")
    self.addCleanup(lambda: setattr(W, "DATA", old_data))
    self.addCleanup(lambda: sys.modules.__setitem__("control", old_ctl) if old_ctl is not None else sys.modules.pop("control", None))
    self.addCleanup(lambda: sys.modules.__setitem__("timers_guard", old_tg) if old_tg is not None else sys.modules.pop("timers_guard", None))
    W.DATA = self.d
    ctl, tg = types.ModuleType("control"), types.ModuleType("timers_guard")
    sys.modules["control"], sys.modules["timers_guard"] = ctl, tg

    def runner(a, *r, **k):
        unit = a[-1]
        out = "active" if unit == "timer-resume-1.timer" else "inactive"
        return subprocess.CompletedProcess(a, 0, out + "\n", "")

    art_fn = W.real_fx(runner, act=False)["art"]
    ctl.blocked = lambda spec: None
    tg.load_pauses = lambda: {}
    tg.load_held = lambda: {W.DAEMON: {"until": "stop:family:x", "why": "hold"}}
    f = art_fn()
    self.assertTrue(f["covered"], "a recorded hold on DAEMON must cover it")
    seen = {}
    W.art_cases(f, seen, NOW)
    self.assertEqual(W.art_cases(f, seen, NOW + 9999), [])

    tg.load_held = lambda: {}
    tg.load_pauses = lambda: {"timer-resume-1.timer": [W.DAEMON]}
    self.assertTrue(art_fn()["covered"], "an active pause on DAEMON must cover it")

    tg.load_pauses = lambda: {}
    ctl.blocked = lambda spec: "unit stopped" if spec.get("unit") == W.DAEMON else None
    self.assertTrue(art_fn()["covered"], "a pipe stop on DAEMON must cover it")

    ctl.blocked = lambda spec: None
    self.assertFalse(art_fn()["covered"])


def t_a_dead_away_service_starts_again(self):
    dead, seen = dict(AWAY, away="failed"), {}
    self.assertEqual(W.away_cases(dead, seen, NOW), [])
    c, = W.away_cases(dead, seen, NOW + 600)
    self.assertEqual((c["kind"], c["start"]), ("GUARDIAN DRAWS NOTHING", "rm-art-away.service"))
    c, = W.away_cases(dead, seen, NOW + 1200)
    self.assertNotIn("start", c, "a start that did not help is told")
    for fine in ({"covered": "stop"}, {"pending": 0}, {"away": "active"}, {"away": "activating"}):
        s2 = {}
        W.away_cases(dict(dead, **fine), s2, NOW)
        self.assertEqual(W.away_cases(dict(dead, **fine), s2, NOW + 9999), [], fine)
    ran = []
    W.real_fx(lambda a, *r, **k: ran.append(a) or subprocess.CompletedProcess(a, 0, "", ""))["start"](W.AWAY)
    self.assertEqual((ran[0][0], "systemctl --user start rm-art-away.service" in ran[0][-1]), ("ssh", True), "it starts on Guardian")
    seen = {"art guardian": NOW - 600, "art stopped": NOW - 600}
    W.write_json(os.path.join(self.d, "seen.json"), seen)

    def blind():
        raise OSError("Guardian did not answer")
    r = W.tick(NOW, self.fx(away=blind, art=lambda: dict(ART, pending=5, daemon="failed")), self.d)
    self.assertEqual(list(r["blind"]), ["the drawing on Guardian"], "the daemon on Archmagi is still looked at")
    self.assertEqual(self.started, ["rm-artpiped.service"], "a blind Guardian never hides Archmagi's dead daemon")


OLD_ROW = b'{"key": "OLD", "kind": "WAIT", "run": "r", "act": "TOLD", "text": "t", "at": 1798000000}'


def t_a_damaged_state_file_does_not_stop_the_watch(self):
    for name, bad in (("seen.json", b"\0\0"), ("cases.jsonl", OLD_ROW + b'\n\0\0\0\n{"key": "CU')):
        with open(os.path.join(self.d, name), "wb") as fh:
            fh.write(bad)
    r = W.tick(NOW, self.fx(art=lambda: dict(ART, pending=5, daemon="failed")), self.d)
    self.assertEqual(r["blind"], {})
    self.assertEqual([c["key"] for c in W.cases(self.d)], ["OLD"], "the readable cases stay")
    self.assertIn("art stopped", json.loads(read(self.d, "seen.json")), "the count starts again")
    done = []
    with unittest.mock.patch.object(os, "fsync", lambda fd: done.append("on disk")), \
            unittest.mock.patch.object(os, "replace", lambda a, b: done.append("in place")):
        W.write_json(os.path.join(self.d, "seen.json"), {})
    self.assertEqual(done, ["on disk", "in place"], "a crash of the machine leaves the old file or the new one")


def t_a_guardian_that_draws_nothing_is_named(self):
    seen = {}
    W.away_cases(dict(AWAY, behind=60), seen, NOW)
    c, = W.away_cases(dict(AWAY, behind=75), seen, NOW + 600)
    self.assertEqual((c["kind"], c.get("start")), ("GUARDIAN DRAWS NOTHING", None))
    self.assertIn("75 pictures", c["text"])
    for fine in ({"behind": 59}, {"daemon": "inactive"}, {"pending": 0}, {"covered": "stop"}):
        s2 = {}
        W.away_cases(dict(AWAY, **dict({"behind": 75}, **fine)), s2, NOW)
        self.assertEqual(W.away_cases(dict(AWAY, **dict({"behind": 75}, **fine)), s2, NOW + 9999), [], fine)
    log = os.path.join(self.d, "throughput.jsonl")
    with open(log, "w") as fh:
        for on in (None, "stevedesktop-wsl", None, None):
            fh.write(json.dumps({"channel": "codex", "status": "ok", "drawn_on": on}) + "\n")
        fh.write("{torn\n" + json.dumps({"channel": "codex", "status": "failed", "drawn_on": "stevedesktop-wsl"}) + "\n")
    self.assertEqual(W.behind(log), 2)


def t_quota_near_its_reset_is_named(self):
    a = {"state": "on", "ends": "2026-12-26T18:00:00-08:00", "at_risk_pts": 5.0}
    near = lambda **k: W.account_cases({"agy": dict(a, **k)}, NOW)  # noqa: E731
    self.assertEqual([c["kind"] for c in near()], ["ACCOUNT"])
    self.assertIn("about 5 points", near()[0]["text"])
    self.assertEqual(near(state="off"), [])
    self.assertEqual(near(state="unmeasured", at_risk_pts=None), [])
    self.assertEqual(near()[0]["key"], near(ends="2026-12-26T18:01:40-08:00")[0]["key"], "one reset, one line")
    ran = []
    out = json.dumps({"accounts": {"agy": a}})
    fx = W.real_fx(lambda v, *r, **k: ran.append(v) or subprocess.CompletedProcess(v, 0, out, ""), act=False)
    self.assertEqual(fx["accounts"](), {"agy": a})
    verbs = subprocess.run([ran[0][0], "--help"], capture_output=True, text=True, timeout=120).stdout
    self.assertIn(ran[0][1], re.findall(r"[\w-]+", verbs), "acct has the command that the watcher asks for")


def waiter(run="Mod-1", since="2026-12-25T18:00:00Z", games=("ArchBig",), **k):
    """A row of shared_queue.look's waiters; as a starved one it also names the free games."""
    return dict({"run": run, "since": since, "waited_s": 3600, "machine": "stevedesktop", "on": ["Steve1"],
                 "targets": [{"game": g} for g in games]}, **k)


def rows(self):
    return [(c["kind"], c["act"]) for c in W.cases(self.d)]


def t_a_starved_run_is_moved_once(self):
    w = waiter()
    for i in range(3):                  # the move is under way, and the look still names the run as it stood
        self.queue_tick(NOW + 300 * i, w)
    self.assertEqual([m[:2] for m in self.moved], [("Mod-1", "ArchBig")])
    self.assertEqual((rows(self), self.told), ([], []), "a move under way is no case")
    self.ended("PLAN: move Mod-1\nMOVED: Mod-1 is on archmagi now (snapshot x; note y)\n")
    for i in range(3, 6):
        self.queue_tick(NOW + 300 * i)
    self.assertEqual((rows(self), self.told), ([("MOVED", "MOVED")], []), "one quiet line with what was moved")
    text = W.cases(self.d)[0]["text"]
    for word in ("Mod-1", "ArchBig", "60 min"):
        self.assertIn(word, text)
    self.queue_tick(NOW + 3000)
    self.assertEqual(json.loads(read(self.d, "moves.json")), {}, "the run got its game: the record goes")
    self.queue_tick(NOW + 9000, waiter(since="2026-12-25T20:00:00Z"))
    self.assertEqual(len(self.moved), 2, "a later wait of the same run is a new one")


def t_one_move_for_a_game_at_a_time(self):
    a, b, c = waiter("Mod-1"), waiter("Mod-2", games=("ArchBig", "ArchSmall")), waiter("Mod-3")
    self.queue_tick(NOW, a, b, c)
    self.assertEqual([m[:2] for m in self.moved], [("Mod-1", "ArchBig"), ("Mod-2", "ArchSmall")])
    self.assertEqual(len({m[2] for m in self.moved}), 2, "each move is a unit of its own")
    self.queue_tick(NOW + 300, c)
    self.assertEqual(len(self.moved), 2, "ArchBig is taken by a move that is under way")
    self.ended("MOVED: Mod-1 is on archmagi now\n", 0)
    self.queue_tick(NOW + 600, c)
    self.assertEqual([m[:2] for m in self.moved][2:], [("Mod-3", "ArchBig")], "its game is offered again by the look")


def real_queue(self, games, closed=None):
    """real_fx's `queue` over the real shared_queue.look of ~/hansolo, with the two machines' answers given here: a run of
    Guardian that waits on Steve1, and `games` {name: state} on Archmagi, as game_lock.query gives them."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("shared_queue", os.path.join(W.HANSOLO, "harness", "shared_queue.py"))
    sq = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sq)
    held = [{"name": "Steve1", "state": "HELD", "purpose": "SOLO: Other review - x",
             "waiting": [{"purpose": "SOLO: Mod review - y", "since": "2026-12-25T18:00:00Z"}]}]
    answers = {"archmagi": {"ok": True, "closed": closed, "runs": [],
                            "games": [{"name": n, "state": s, "purpose": None} for n, s in games.items()]},
               "stevedesktop": {"ok": True, "closed": None, "games": held, "runs": [
                   {"run": "Mod-1", "label": "SOLO: Mod review", "host": "SteveDesktop", "state": "running", "done": False}]}}
    sq.probe = lambda m, verb, args: answers[m["name"]]
    sq.load_machines = lambda: [{"name": "archmagi", "hostname": "Archmagi", "root": "~/hansolo"},
                                {"name": "stevedesktop", "hostname": "SteveDesktop", "root": "~/hansolo"}]
    old = sys.modules.get("shared_queue")
    self.addCleanup(lambda: sys.modules.__setitem__("shared_queue", old) if old is not None else sys.modules.pop("shared_queue", None))
    sys.modules["shared_queue"] = sq
    return W.real_fx(lambda a, *r, **k: subprocess.CompletedProcess(a, 0, "", ""), act=False)["queue"]


def t_no_run_is_moved_onto_a_held_game(self):
    """His OWNER hold and his ./pipe stop both read HIS_HOLD; a machine that is closed offers nothing."""
    for games, closed in (({"ArchBig": "HIS_HOLD", "ArchSmall": "HELD"}, None), ({"ArchBig": "UNKNOWN"}, None),
                          ({"ArchBig": "FREE"}, "the machine is closed")):
        self.queue_tick(NOW, queue=real_queue(self, games, closed))
        self.assertEqual(self.moved, [], (games, closed))
    self.queue_tick(NOW + 300, queue=real_queue(self, {"ArchBig": "HIS_HOLD", "ArchSmall": "FREE"}))
    self.assertEqual([m[:2] for m in self.moved], [("Mod-1", "ArchSmall")])


def t_a_failed_move_rings_with_its_cause(self):
    w = waiter()
    self.queue_tick(NOW, w)
    self.ended("PLAN: move\nNOT MOVED: the start on archmagi failed: no loop is alive. The keep is dropped.\n"
               "TOLD THE CONDUCTOR: x\n")
    for i in range(1, 9):               # 40 minutes: the run waits on, on the same wait
        self.queue_tick(NOW + 300 * i, w)
    self.assertEqual((len(self.moved), len(self.told), rows(self)), (1, 1, [("MOVE FAILED", "TOLD")]),
                     "one line, and no second try for the same wait")
    for word in ("Mod-1", "ArchBig", "the start on archmagi failed", self.moved[0][3]):
        self.assertIn(word, self.told[0])
    self.queue_tick(NOW + 3000, waiter(since="2026-12-25T21:00:00Z"))
    self.assertEqual(len(self.moved), 2)
    self.ended("")
    self.queue_tick(NOW + 3300)
    self.assertIn("wrote nothing", self.told[-1], "a unit that ended with no word is a failed move")


def t_a_move_that_cannot_start_rings(self):
    def refused(*a):
        raise OSError("systemd-run exit 1: no bus")
    w = waiter()
    for i in range(3):
        self.queue_tick(NOW + 300 * i, w, move=refused)
    self.assertEqual(len(self.told), 1)
    self.assertIn("no bus", self.told[0])


def t_a_line_of_a_failed_move_that_cannot_be_written_is_owed(self):
    def bad(text, now):
        raise OSError("full")
    w = waiter()
    self.queue_tick(NOW, w)
    self.ended("NOT MOVED: x\n")
    self.queue_tick(NOW + 300, w, tell=bad)
    self.assertEqual(rows(self), [])
    self.queue_tick(NOW + 600, w)
    self.assertEqual(len(self.told), 1)


def t_a_refusal_of_a_run_that_waits_no_more_wakes_nobody(self):
    """Between the look and the move the run got its game: shared_queue refuses before it touches anything."""
    self.queue_tick(NOW, waiter())
    self.ended("REFUSED: Mod-1 is no HanSolo run waiting for a game now\n")
    self.queue_tick(NOW + 300)
    self.assertEqual((self.told, rows(self)), ([], [("MOVE NOT NEEDED", "REFUSED")]))
    self.assertEqual(json.loads(read(self.d, "moves.json")), {})


def t_a_game_taken_before_the_move_is_tried_again_and_wakes_nobody(self):
    """2026-12-31 10:52 AM PST: another job took Steve4 between the look and the move, and the starved Ignition got no second try."""
    w = waiter()
    for i, said in enumerate(("REFUSED: ArchBig is no free game offered to Mod-1 (it is held, kept, waited for, or on the run's own machine)",
                              "PLAN: x\nNOT MOVED: ArchBig could not be kept: not free for a move now: ArchBig: HELD by BENCH")):
        self.queue_tick(NOW + 600 * i, w)
        self.assertEqual(len(self.moved), i + 1)
        self.ended(said + "\n")
        self.queue_tick(NOW + 600 * i + 300, waiters=[dict(w, targets=[], why_not="no free game on the other machine")])
        self.assertEqual((self.told, rows(self)[i:]), ([], [("GAME TAKEN", "REFUSED")]))
    self.queue_tick(NOW + 1200, w)
    self.assertEqual(len(self.moved), 3, "the next free game gets its move")
    self.ended("REFUSED: Mod-1 stays where it is: no account of archmagi can run it\n")
    self.queue_tick(NOW + 1500, w)
    self.assertEqual((len(self.told), len(self.moved)), (1, 3), "any other refusal still rings, once")


def t_a_run_still_starved_20_minutes_after_its_move_rings(self):
    w = waiter()
    self.queue_tick(NOW, w)
    self.ended("MOVED: Mod-1 is on archmagi now\n")
    moved_at = NOW + 300
    still_waiting = dict(w, targets=[], why_not="no free game on the other machine")
    self.queue_tick(moved_at, waiters=[still_waiting])
    self.queue_tick(moved_at + 1199, waiters=[still_waiting])
    self.assertEqual(self.told, [])
    for i in range(3):
        self.queue_tick(moved_at + 1200 + 300 * i, waiters=[still_waiting])
        self.assertEqual((len(self.told), len(self.moved)), (1, 1), "told once, and the run is not moved again")
    self.assertEqual(rows(self), [("MOVED", "MOVED"), ("STILL STARVED", "TOLD")])
    for word in ("Mod-1", "ArchBig", "still waits"):
        self.assertIn(word, self.told[0])
    self.queue_tick(moved_at + 3000, waiter(since="2026-12-25T21:00:00Z"))
    self.assertEqual(len(self.moved), 2)


def t_a_moved_run_that_holds_a_game_wakes_nobody(self):
    w = waiter()
    self.queue_tick(NOW, w)
    self.ended("MOVED: Mod-1 is on archmagi now\n")
    self.queue_tick(NOW + 300)
    self.queue_tick(NOW + 1500, waiters=[dict(w, why_not="it holds a game")])
    self.assertEqual(self.told, [])


def t_a_look_moves_nothing(self):
    view = {"starved": [waiter()], "waiters": [waiter()]}
    r = W.tick(NOW, self.fx(queue=lambda: view), self.d, dry=True)
    self.assertEqual((self.moved, os.path.exists(os.path.join(self.d, "moves.json"))), ([], False))
    self.assertEqual(r["would_move"], {"Mod-1": "ArchBig"})


def t_the_move_is_a_unit_of_its_own(self):
    """Through control's one launch door, with no time limit, and a tmux server that start_run.sh starts outlives it."""
    import control as C
    self.assertNotEqual(C.db_path(), C.DEFAULT_DB, "a test never writes the live store")
    ran = []
    fx = W.real_fx(lambda a, *r, **k: ran.append(a) or subprocess.CompletedProcess(a, 0, "", ""), act=True)
    log = os.path.join(self.d, "m.log")
    fx["move"]("Mod-1", "ArchBig", "rm-job-watch-move-Mod-1-1", log)
    argv, = ran
    self.assertEqual(argv[0], "systemd-run")
    self.assertEqual(argv[argv.index("--unit") + 1], "rm-job-watch-move-Mod-1-1")
    for prop in ("KillMode=process", "StandardOutput=append:" + log):
        self.assertIn(prop, argv)
    self.assertFalse([a for a in argv if a.startswith(("RuntimeMaxSec", "TimeoutStartSec"))], "shared_queue: no timeout in front")
    payload = argv[argv.index("--") + 1:]
    self.assertEqual(payload[1:], [os.path.join(W.HANSOLO, "harness", "shared_queue.py"), "move", "Mod-1", "--to", "ArchBig", "--apply"])
    failing = W.real_fx(lambda a, *r, **k: subprocess.CompletedProcess(a, 1, "", "no bus"), act=True)
    with self.assertRaisesRegex(OSError, "no bus"):
        failing["move"]("Mod-1", "ArchBig", "rm-job-watch-move-Mod-1-2", log)


def t_under_way_is_read_from_systemd(self):
    for state, way in (("active", True), ("activating", True), ("deactivating", True), ("inactive", False), ("failed", False)):
        fx = W.real_fx(lambda a, *r, **k: subprocess.CompletedProcess(a, 0, state + "\n", ""), act=False)
        self.assertEqual(fx["under_way"]("u"), way, state)
    blind = W.real_fx(lambda a, *r, **k: subprocess.CompletedProcess(a, 1, "", "no bus"), act=False)
    self.assertRaises(OSError, blind["under_way"], "u")


def t_a_step_or_claim_left_standing_is_named(self):
    def row(**k):
        return dict({"mod": "M", "builder": "M-1", "step": "fix", "key": "fix:1", "why": "refused", "due": NOW - 1801}, **k)
    got = lambda signs=None, **k: [c["kind"] for c in W.step_cases([row(**k)], lambda b, t: signs, NOW)]  # noqa: E731
    self.assertEqual(got(state="person"), ["STEP NOT TAKEN"])
    self.assertEqual(got(state="person", due=NOW - 1799), [])
    self.assertEqual(got(state="later", due=NOW + 60), [])
    self.assertEqual(got(state="inactive"), [])
    self.assertEqual(got(state="started"), [])
    self.assertEqual(got(state="claimed", claimed_at=NOW - 10801), ["CLAIM SILENT"])
    self.assertEqual(got(state="claimed", claimed_at=NOW - 10799), [])
    self.assertEqual(got(signs=NOW - 600, state="claimed", claimed_at=NOW - 20000), [])
    self.assertEqual(got(signs=NOW - 10801, state="claimed", claimed_at=NOW - 20000), ["CLAIM SILENT"])
    text = W.step_cases([row(state="claimed", claimed_at=NOW - 10801)], lambda b, t: None, NOW)[0]["text"]
    self.assertIn("no sign in the shared records", text)


def t_a_sign_of_work_is_a_commit_outside_the_inbox(self):
    g = lambda *a, **k: subprocess.run(["git", "-C", self.d] + list(a), check=True, capture_output=True, env=dict(  # noqa: E731
        os.environ, GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x", GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x", **k))
    g("init", "-q")
    for f, t in (("runs/M-1/src/a", 1798100000), ("runs/M-1/inbox/n.md", 1798190000), ("runs/N-1/a", 1798191000)):
        os.makedirs(os.path.dirname(os.path.join(self.d, f)), exist_ok=True)
        open(os.path.join(self.d, f), "w").close()
        g("add", f)
        g("commit", "-qm", f, GIT_COMMITTER_DATE="%d +0000" % t)
    self.assertEqual(W.last_sign("M-1", 1798000000, self.d), 1798100000)
    self.assertIsNone(W.last_sign("M-1", 1798150000, self.d))


def t_each_case_is_told_once(self):
    fx = self.fx(here=lambda now: [self.case()], art=lambda: dict(ART, feeder="active"))
    for i in range(4):
        W.tick(NOW + 300 * i, fx, self.d)
    self.assertEqual(len(self.told), 1)
    self.assertEqual(len(W.cases(self.d)), 1)


def t_an_ended_sleep_is_recorded_and_wakes_nobody(self):
    c, = W.wait_cases(self.run_of([(NOW - 700, None, "cat > x.py <<E; sleep 1500; tail log")]), NOW, {})
    self.assertIn("`sleep 1500; tail log`", c["text"], "the line shows the sleep, not the head of the command")
    r = W.tick(NOW - 300, self.fx(far=lambda now: [dict(c, act="ENDED")], art=lambda: dict(ART, feeder="active")), self.d)
    self.assertEqual((r["blind"], self.told, [x["key"] for x in W.cases(self.d)]), ({}, [], [c["key"]]))
    os.remove(os.path.join(self.d, "cases.jsonl"))
    W.tick(NOW, self.fx(far=lambda now: [self.case("ENDED")], art=lambda: dict(ART, feeder="active")), self.d)
    self.assertEqual((self.told, len(W.cases(self.d))), ([], 1))


def t_a_line_that_cannot_be_written_is_owed(self):
    def bad(text, now):
        raise OSError("full")
    W.tick(NOW, self.fx(here=lambda now: [self.case()], tell=bad), self.d)
    self.assertEqual(W.cases(self.d), [])
    W.tick(NOW + 300, self.fx(here=lambda now: [self.case()]), self.d)
    self.assertEqual(len(self.told), 1)


def t_a_blind_look_is_said(self):
    def blind(now):
        raise OSError("ssh: no route")
    fx = self.fx(far=blind, here=lambda now: [self.case()], art=lambda: dict(ART, feeder="active"))
    r = W.tick(NOW, fx, self.d)
    self.assertIn("COULD NOT LOOK", json.dumps(r["blind"]))
    self.assertEqual(len(self.told), 1, "the other looks go on")
    self.assertFalse(os.path.exists(os.path.join(self.d, "ok.json")))
    for i in range(1, 6):
        W.tick(NOW + 300 * i, fx, self.d)
    self.assertEqual([t for t in self.told if "COULD NOT LOOK" in t], [], "blind is told only after 30 min")
    W.tick(NOW + 1800, fx, self.d)
    self.assertEqual(len([t for t in self.told if "COULD NOT LOOK" in t]), 1)
    for i in range(7, 12):
        W.tick(NOW + 300 * i, fx, self.d)
    self.assertEqual(len([t for t in self.told if "COULD NOT LOOK" in t]), 1)
    W.tick(NOW + 9000, self.fx(), self.d)
    self.assertTrue(os.path.exists(os.path.join(self.d, "ok.json")))


def t_a_dead_daemon_is_started_once(self):
    fx = self.fx(art=lambda: dict(ART, pending=5, daemon="failed"))
    for i in range(4):
        W.tick(NOW + 300 * i, fx, self.d)
    self.assertEqual(self.started, ["rm-artpiped.service"])
    self.assertEqual(W.cases(self.d)[0]["act"], "STARTED")


def t_the_switch_stops_every_act(self):
    called = []                     # tick takes a look that raises for a blind one, so the raise alone proves nothing

    def never(key):
        def fake(*a):
            called.append(key)
            raise AssertionError("looked while off")
        return fake
    fx = {k: never(k) for k in self.fx()}
    fx["off"] = lambda: "off by the Conductor"
    self.assertIn("off by", W.tick(NOW, fx, self.d)["off"])
    self.assertEqual(called, [], "while off a tick looks at nothing, ends nothing and tells nothing")
    self.assertIn("off by", read(self.d, "ok.json"))


def t_the_real_readers_ask_the_switch(self):
    """`off` and `away` of real_fx, against a switch store that holds only the stops named here."""
    stopped = []
    ctl = types.ModuleType("control")
    ctl.blocked = lambda spec: "stopped" if spec in stopped else None

    def runner(a, *r, **k):
        return subprocess.CompletedProcess(a, 0, "inactive\n", "")
    for sub in ("pending", "active"):
        os.makedirs(os.path.join(self.d, "artpipe", sub))
    open(os.path.join(self.d, "artpipe", "throughput.jsonl"), "w").close()
    with unittest.mock.patch.dict(sys.modules, {"control": ctl}), unittest.mock.patch.object(W, "DATA", self.d):
        fx = W.real_fx(runner, act=False)
        self.assertFalse(fx["off"]())
        self.assertFalse(fx["away"]()["covered"])
        stopped.append({"family": "job_watch"})
        self.assertTrue(fx["off"](), "./pipe off family:job_watch")
        stopped[:] = [{"unit": "rm-art-away.service"}]
        self.assertTrue(fx["away"]()["covered"], "a ./pipe stop of Guardian's drawing service")


def t_a_held_repaint_waits_for_no_painter(self):
    """`art` and `away` of real_fx: a picture that art:vanilla holds is not one that waits."""
    sys.path.append(os.path.join(W.REPO, "src/RimMandrake/Utils/artpipe"))
    import vanilla_hold
    ctl, tg = types.ModuleType("control"), types.ModuleType("timers_guard")
    ctl.blocked = lambda spec: None
    tg.load_pauses = lambda: {}
    tg.load_held = lambda: {}
    for sub in ("pending", "active"):
        os.makedirs(os.path.join(self.d, "artpipe", sub))
    for name in ("artpipe/throughput.jsonl", "artpipe/pending/vrp_0001_bench.json", "artpipe/pending/wish_lamp.json"):
        open(os.path.join(self.d, name), "w").close()

    def runner(a, *r, **k):
        return subprocess.CompletedProcess(a, 0, "inactive\n", "")
    with unittest.mock.patch.dict(sys.modules, {"control": ctl, "timers_guard": tg}), unittest.mock.patch.object(W, "DATA", self.d):
        fx = W.real_fx(runner, act=False)
        for why, n in ((None, 2), ("held", 1)):
            with unittest.mock.patch.object(vanilla_hold, "why", lambda: why):
                self.assertEqual(fx["art"]()["pending"], n, "art: the hold says %s" % why)
                self.assertEqual(fx["away"]()["pending"], n, "away: the hold says %s" % why)


def t_monolith_is_never_reached(self):
    argv, seen_machines = [], []
    old_sq = sys.modules.get("shared_queue")
    self.addCleanup(lambda: sys.modules.__setitem__("shared_queue", old_sq) if old_sq is not None else sys.modules.pop("shared_queue", None))
    sq = types.ModuleType("shared_queue")
    sq.load_machines = lambda: [{"name": "archmagi"}, {"name": "stevedesktop"}, {"name": "monolith"}, {"name": "mt-515497"}]

    def fake_look(ms):
        seen_machines.extend(m["name"] for m in ms)
        return {"machines": {}, "starved": [], "waiters": []}
    sq.look = fake_look
    sys.modules["shared_queue"] = sq

    def runner(a, *r, **k):
        argv.append(" ".join(a) if isinstance(a, (list, tuple)) else a)
        return subprocess.CompletedProcess(a, 0, "[]", "")
    fx = W.real_fx(runner, act=False)
    for part in ("far", "art", "accounts", "queue", "steps"):
        try:
            fx[part](*([NOW] if part in ("far", "steps") else []))
        except Exception:  # noqa: BLE001  the fake answers are not real ones; only the commands are judged
            pass
    self.assertEqual(seen_machines, ["archmagi", "stevedesktop"])
    self.assertTrue(any("stevedesktop" in a for a in argv), argv)
    for word in ("monolith", "mt-515497", "nomad", "mt-400028"):
        self.assertFalse([a for a in argv if word in a.lower()], word)
    self.assertEqual(W.MACHINES, ("archmagi", "stevedesktop"))


def t_a_person_reads_the_record(self):
    W.tick(NOW, self.fx(here=lambda now: [self.case()]), self.d)
    self.assertEqual(W.main(["right", "WAIT Mod-1", "no", "--why", "a map load"], root=self.d), 0)
    page = read(self.d, "cases.md")
    for word in ("Mod-1 waits", "WAIT", "no: a map load"):
        self.assertIn(word, page)
    self.assertEqual(W.main(["right", "nothing like it", "yes"], root=self.d), 1)


def t_a_repeated_sleep_marks_the_end_wrong(self):
    end = dict(self.case("ENDED", "SLEEP a"), kind="SLEEP", same="Mod-1 77")
    W.tick(NOW, self.fx(here=lambda now: [end]), self.d)
    again = dict(self.case(key="SLEEP AGAIN Mod-1 77"), kind="SLEEP AGAIN", same="Mod-1 77")
    W.tick(NOW + 300, self.fx(here=lambda now: [again]), self.d)
    self.assertIn("no: ", W.cases(self.d)[0]["right"])


def t_hand_starts_are_recorded(self):
    import detached_helper as DH
    recs = [{"unit": "u%d" % i, "item": "RIMMANDRAKE_X", "at": at} for i, at in enumerate((None, NOW - 60, NOW + 9e6))]
    keep, W.DATA, W.ROOT, DH.all_records = (W.DATA, W.ROOT, DH.all_records), self.d, self.d, lambda *a, **k: recs + [
        dict(recs[1], by_program="job_watch", unit="u9")]
    self.addCleanup(lambda: (setattr(W, "DATA", keep[0]), setattr(W, "ROOT", keep[1]), setattr(DH, "all_records", keep[2])))
    got = W.real_fx(lambda a, *r, **k: subprocess.CompletedProcess(a, 1, "", ""), act=False)["hands"](NOW)
    self.assertEqual([(h["unit"], h["router"]) for h in got], [("u1", "no")])
    row = {"job": "RIMMANDRAKE_X", "kind": "hand_launch", "machine": "Archmagi", "unit": "u", "started_at": iso(NOW)[:19] + "Z"}
    self.assertEqual(W.hand_row(row, NOW - 1201)["router"], "yes")
    self.assertEqual(W.hand_row(row, NOW - 5)["router"], "no")
    self.assertEqual(W.hand_row(row, None)["router"], "no")
    W.tick(NOW, self.fx(hands=lambda now: [W.hand_row(row, NOW - 1201)]), self.d)
    W.tick(NOW + 300, self.fx(hands=lambda now: [W.hand_row(row, NOW - 1201)]), self.d)
    with open(os.path.join(self.d, "hand_starts.jsonl")) as fh:
        self.assertEqual(len(fh.readlines()), 1)
    self.assertIn("Starts by hand", read(self.d, "cases.md"))


def t_the_week_replays(self):
    """The three cases that the user found by hand on 2026-12-25, from their records: each is named within 15 minutes."""
    import re
    with open(os.path.join(HERE, "acceptance", "job_watch_cases.json")) as fh:
        rec = json.load(fh)

    def first(calls, kind):
        path, cmds = transcript(self.d, calls), [(a, b) for a, b, _ in calls]
        spent = lambda now: sum(max(0, min(b, now) - max(a, now - 3600)) for a, b in cmds)  # noqa: E731
        LW.waited = lambda run, now: {"seconds": spent(now), "on": "x", "lock": False}
        LW.sleeps = lambda c: 0 if re.search(r"\b(for|while|until)\b", c) else sum(float(x) for x in re.findall(r"\bsleep (\d+)", c))
        crossed = next(t for t in range(calls[0][0], calls[-1][1], 60) if spent(t) > 1800)
        for t in range(calls[0][0] // 300 * 300, calls[-1][1], 300):
            for c in W.wait_cases({"run": "M-1", "kind": "HanSolo", "path": path, "holds": True}, t, {}):
                if c["kind"] == kind:
                    return t, crossed if kind == "WAIT" else c["since"]
    keep = LW.waited, LW.sleeps
    try:
        for run, kind in (("Contagion", "WAIT"), ("Contagion", "SLEEP"), ("ExpertOffers", "WAIT"), ("ExpertOffers", "SLEEP")):
            named, waste = first(rec[run], kind)
            self.assertLessEqual(named - waste, 900, (run, kind, named, waste))
    finally:
        LW.waited, LW.sleeps = keep
    seen, t = {}, rec["art_last_drawing"]
    while not W.art_cases(ART, seen, t):
        t += 300
    self.assertLessEqual(t - rec["art_last_drawing"], 900)


def main():
    bad = 0
    for f in (t_a_sleep_of_ten_minutes_is_a_case_after_ten_minutes,
              t_a_line_of_another_shape_is_passed_over,
              t_a_call_whose_answer_was_lost_is_closed,
              t_a_wait_for_another_jobs_game_passes,
              t_the_same_sleep_again_is_told_not_ended,
              t_a_wait_on_a_held_game_is_named_once,
              t_the_five_waits_of_december_26_replay,
              t_the_ordered_days_of_play_wake_nobody,
              t_a_game_that_plays_by_its_speed_is_alive,
              t_a_wait_that_hangs_is_told_once,
              t_an_unread_wait_is_never_called,
              t_only_the_days_of_this_command_count,
              t_a_quiet_wait_wakes_nobody,
              t_the_signs_of_a_live_command_are_read,
              t_a_silent_worker_is_alive,
              t_a_poller_that_does_nothing_is_still_told,
              t_only_a_process_that_stood_at_the_last_look_shows_work,
              t_unread_processor_time_is_not_no_work,
              t_a_long_sleep_ends_and_the_run_lives,
              t_each_long_sleep_of_one_command_ends,
              t_an_unsure_sleep_is_never_ended,
              t_a_sleep_of_another_call_is_never_ended,
              t_an_empty_art_queue_names_its_stopped_feeder,
              t_a_lost_record_is_named,
              t_a_filled_queue_starts_the_clock_again,
              t_a_dead_art_daemon_starts_again,
              t_quota_near_its_reset_is_named,
              t_a_starved_run_is_moved_once,
              t_one_move_for_a_game_at_a_time,
              t_no_run_is_moved_onto_a_held_game,
              t_a_failed_move_rings_with_its_cause,
              t_a_move_that_cannot_start_rings,
              t_a_line_of_a_failed_move_that_cannot_be_written_is_owed,
              t_a_refusal_of_a_run_that_waits_no_more_wakes_nobody,
              t_a_game_taken_before_the_move_is_tried_again_and_wakes_nobody,
              t_a_run_still_starved_20_minutes_after_its_move_rings,
              t_a_moved_run_that_holds_a_game_wakes_nobody,
              t_a_look_moves_nothing,
              t_the_move_is_a_unit_of_its_own,
              t_under_way_is_read_from_systemd,
              t_a_step_or_claim_left_standing_is_named,
              t_a_sign_of_work_is_a_commit_outside_the_inbox,
              t_each_case_is_told_once,
              t_an_ended_sleep_is_recorded_and_wakes_nobody,
              t_a_line_that_cannot_be_written_is_owed,
              t_a_dead_away_service_starts_again,
              t_a_damaged_state_file_does_not_stop_the_watch,
              t_a_guardian_that_draws_nothing_is_named,
              t_a_blind_look_is_said,
              t_a_dead_daemon_is_started_once,
              t_the_switch_stops_every_act,
              t_the_real_readers_ask_the_switch,
              t_a_held_repaint_waits_for_no_painter,
              t_monolith_is_never_reached,
              t_a_person_reads_the_record,
              t_a_repeated_sleep_marks_the_end_wrong,
              t_hand_starts_are_recorded,
              t_the_week_replays,):
        c = Case()
        c.setUp()
        try:
            f(c)
            print("PASS " + f.__name__)
        except Exception:  # noqa: BLE001
            bad += 1
            print("FAIL " + f.__name__ + "\n" + traceback.format_exc())
        finally:
            c.doCleanups()
    print("%d failed" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
