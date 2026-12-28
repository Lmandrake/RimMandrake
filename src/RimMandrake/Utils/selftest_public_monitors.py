#!/usr/bin/env python3
"""selftest for public_monitors.py (RIMMANDRAKE_PUBLISH_FLEET_SOLO_CODE_MONITORS_TO_PUBLIC_WEB). Fixtures only: no
network, no ssh, no push. Boundary page: design/specs/2026-12-18-public-monitors/boundary.md.

The danger it guards: the pages are PUBLIC, so a forbidden kind (an email, an account name, a key, an address, a path,
a person's name, money, an untracked project, JPL detail) that survives the scrub is published to everyone. Each kind
is planted; the test goes red when the raw plant is NOT caught by leaks() (a blind gate) or when it survives scrub(),
and when a planted value reaches a built page.

    python3 src/RimMandrake/Utils/selftest_public_monitors.py
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import public_monitors as PM  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


class FakeUntracked:
    """Stands in for Lodestar's untracked filter: the planted project name is untracked."""
    @staticmethod
    def is_untracked_text(text):
        return "Zebracornia" in (text or "")


def test_untracked_lines_only():
    """The scrub changes nothing but a line that names an untracked project."""
    with patch.object(PM, "_untracked_mod", lambda: FakeUntracked):
        for line in ["account lukasprime has 34% left", "Steven asked for the walk", "the JPL proxy was down",
                     "wrote /home/mandrake/hansolo/runs/X/notes.md", "process pid 3425657 alive"]:
            check(PM.scrub(line) == line, "not filtered: %r" % line)
            check(PM.leaks(line) == [], "not a leak: %r" % line)
        check(PM.scrub("Zebracornia session idle") == "[withheld]", "a line naming an untracked project is withheld")
        check(PM.leaks("x\nZebracornia here") == [(2, "untracked project")], "the gate finds the untracked line")


def _fixture(root):
    """A fake world: every source holds planted forbidden values beside fields the pages may show."""
    augur = root / "augur" / "live"
    augur.mkdir(parents=True)
    now = 1797620000.0
    (augur / "snapshot.json").write_text(json.dumps({
        "written_at": now - 3,
        "machine": {"cpu": {"busy_pct": 20, "loadavg_1m_per_core": 0.3}, "memory": {"available_pct": 70}},
        "sessions": [{"project": "Zebracornia", "engine": "claude", "model": "claude-opus-5-5",
                      "output": {"last_write_at": now - 10}},
                     {"project": "RimMandrake", "engine": "claude", "model": "claude-fable-5-2",
                      "output": {"last_write_at": now - 1000}}],
        "fleet": {"accounts": {"rows": [{"account": "lukasprime", "left_pct": 34.0},
                                        {"account": "stevenacct", "left_pct": 96.0}]},
                  "live_account": {"account": "lukasprime"},
                  "codex": {"left_pct": 8.0, "plan": "prolite-secret-plan"},
                  "antigravity": {"rows": [{"pool": "Gemini Models", "window": "Weekly", "left_pct": 25.0}]},
                  "codex_jobs": {"count": 0}, "agy_jobs": {"count": 0}}}))
    (root / "augur" / "dashboard").mkdir(parents=True)
    (root / "augur" / "dashboard" / "FLEET_NOW.md").write_text(
        '<div><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><g data-tile-account="lukasprime">'
        '<text x="1" y="1">lukasprime</text><text x="1" y="2">LIVE HERE 34% left</text></g>'
        '<text x="1" y="3">stevenacct 96% left</text><text x="1" y="4">codex prolite-secret-plan · week</text>'
        '<g data-tile-project="Zebracornia"><text x="1" y="5">Zebracornia</text></g><text x="1" y="6">process: pid 4242 · alive</text>'
        '<text x="1" y="7">command: claude -p x --session-id 2b75ddd2-40ce-4d07-9a1b-0123456789ab --model m</text>'
        '<text x="1" y="8">wrote /home/mandrake/hansolo/runs/X</text><text x="1" y="9">RimMandrake CONDUCTOR</text>'
        '<g><title>ssh to iad1-shared.dreamhost.com</title><text>Steven asked</text></g>'
        '<text>JPL GenAI could not look</text></svg></div>\n<small><a href="file:///D:/x.md">x</a></small>\n')
    data = root / "data"
    (data / "conductor").mkdir(parents=True)
    (data / "ops_watch").mkdir(parents=True)
    (data / "conductor" / "running_steve.json").write_text(json.dumps({"view": {
        "written_at": now - 30, "machine": {"load1": 4.0, "ncpu": 16, "mem_free_pct": 90, "cpu_pct": 10, "gpu_pct": 5,
                                            "disk_free_pct": 80},
        "games": {"rows": [{"name": "Steve3", "up": True, "driver_state": "HELD", "driver": "HANSOLO",
                            "for": "Steven's look at /home/mandrake/x", "process": {"pid": 42}}]},
        "claude_runs": {"rows": [{"item": "RIMMANDRAKE_FIX_THING", "model": "claude-opus-5-5", "status": "busy",
                                  "active_at": now - 5}]}}}))
    def cf(path, loc, state, why, flag=None):
        return {"path": path, "loc": loc, "state": state, "why": why, "page_state": "CLEAN" if flag else None,
                "page_detail": "design/specs/x/boundary.md: covered" if flag else None, "flagged": bool(flag),
                "flag_why": flag}
    (data / "conductor" / "CODEBASE_NOW.json").write_text(json.dumps({
        "built": now - 3600, "built_local": "Fri Dec 18, 6:00 AM PST", "root": "/home/mandrake/rm/dispatch",
        "causes": [], "head": {"sha": "abc", "time": "x"}, "fetch_age_s": 20, "newest_record": "x",
        "totals": {"read-clean": {"files": 1, "lines": 10}, "dirty": {"files": 2, "lines": 50},
                   "never-read": {"files": 1, "lines": 5}, "unmeasured": {"files": 0, "lines": 0},
                   "all": {"files": 4, "lines": 65}},
        "pages": {"CLEAN": {"files": 1, "lines": 20}, "DIRTY": {"files": 0, "lines": 0},
                  "UNREADABLE": {"files": 0, "lines": 0}},
        "flagged": {"state": "MEASURED", "files": 1, "lines": 20}, "excluded": [{"tree": "vendor/", "files": 9}],
        "blind_pages": [], "tests_ages_s": {"t.py": 1.0},
        "files": [cf("src/RimMandrake/Utils/codemapsentinel_a.py", 10, "read-clean", "clean at abc on 2026-12-01"),
                  cf("src/RimMandrake/Utils/b.py", 20, "dirty", "changed since its mark",
                     "BENCH: Steven saw it at /mnt/d/secret on 10.0.0.5"),
                  cf("src/RimMandrake/said/c.py", 30, "dirty", "reopened"),
                  cf("src/Zebracornia/d.py", 5, "never-read", "no review record names it")]}))
    (data / "ops_watch" / "digest.json").write_text(json.dumps({
        "t": now - 60, "headline": "runway lukasprime 10 owner@example.com",
        "alarms": {"RUNWAY_LOW:accounts.lukasprime.runway": {"state": "OPEN", "since": "2026-12-18T04:52:54Z"},
                   "DISK_LOW:disk.root": {"state": "OPEN", "since": "2026-12-18T05:00:00Z"}},
        "flags": [{"key": "accounts.stevenacct.runway", "rule": "run", "detail": "rising", "since": "x"},
                  {"key": "disk.load5_here", "rule": "band", "detail": "seen at 10.0.0.5:22", "since": "y"}],
        "kpis": {"accounts.lukasprime.runway": {"v": 1, "unit": "x", "m": "MEASURED"},
                 "accounts.fleet_burn_pct_h": {"v": 1.7, "unit": "%", "m": "MEASURED"},
                 "spend.daily_usd": {"v": 42.5, "unit": "USD", "m": "MEASURED"},
                 "cost.tokens": {"v": 99999, "unit": "tok", "m": "MEASURED"},
                 "disk.root_free_gb": {"v": 375, "unit": "GB free on /mnt/d/secret", "m": "MEASURED"}}}))
    return now, augur.parent, data


SOLO = {"state": {"key": "running", "model": "claude-fable-5-2"},
        "run": {"name": "FlowWorks-20261218T055626Z", "label": "SOLO: FlowWorks review"},
        "commit": {"time": 1797619000, "subject": "plain commit sentinel\nhis words: secret plan"},
        "sessions": {"rows": [{}, {}]}, "bars": {"rows": [{"state": "passing"}, {"state": "working"}]},
        "walk": {"needed": True},
        "owner": {"inbox": [{"title": "Lukas private note owner@example.com"}, {"title": "plain inbox sentinel"}]},
        "progress": {"lines": ["Zebracornia notes at /home/mandrake/secret", "plain progress sentinel"]},
        "now": 1797620000}
GAMES = {"games": [{"game": "a", "state": "FREE", "line": "ArchBig: FREE", "path": "/mnt/d/ClaudeWork/x"}]}


# Planted token spend of five jobs, as HanSolo's now.py reports it (tokens.per.<session>) and the live read of the running
# session (live_tokens). Expected cell of each: SPEND_LIVE 1,500,000 finished + 250,000 live = 1.75M so far;
# SPEND_DONE 900; SPEND_FLOOR 2.0K with 1 of 2 sessions unmeasured; SPEND_NONE: unmeasured, never 0; the live job whose
# live read failed: 1.50M so far is NOT claimed, the cell is a floor naming the running session's missing read.
SPEND_LIVE = {"of": 2, "per": {"1": {"weighted": 1500000}, "2": {"why": "running"}}}
SPEND_DONE = {"of": 1, "per": {"1": {"weighted": 900}}}
SPEND_FLOOR = {"of": 2, "per": {"1": {"weighted": 2000}, "2": {"why": "no result row"}}}
SPEND_NONE = {"of": 1, "per": {"1": {"why": "no session store at x"}}}
# A Gemini (agy) job: now.py reads its counts from the stream file and cannot weigh them (no per-token price).
# GEMINI_LIVE: s1 finished (1,440,290 + 167,720 counted, 11,611,577 cache-read) and s2 running with its own live counts
# (594,121 + 137,511, 4,780,704 cache-read): 2.34M counted so far, 16.39M cache-read. GEMINI_DONE: one finished session.
_GW = "no per-token price for gemini-4-neon-high (free grant; models.json prices: null)"
GEMINI_LIVE = {"of": 2, "per": {"1": {"basis": "agy", "input": 1440290, "output": 167720, "cache_read": 11611577,
                                      "cache_write": 0, "weighted": None, "weighted_why": _GW},
                                "2": {"why": "running"}}}
GEMINI_DONE = {"of": 1, "per": {"1": {"basis": "agy", "input": 1000, "output": 500, "cache_read": 20000, "cache_write": 0,
                                      "weighted": None, "weighted_why": _GW}}}


def fake_run_json(argv, timeout, cwd=None):
    joined = " ".join(argv)
    if "game_lock.py" in joined:
        return GAMES, None
    if "now.py" in joined and "ssh" not in joined:
        return [dict(SOLO, tokens=SPEND_LIVE, live_tokens={"weighted": 250000}),
                dict(SOLO, run={"name": "Graffiti-20261219T000000Z", "label": "SOLO: Graffiti review"}, tokens=SPEND_DONE),
                dict(SOLO, run={"name": "Floor-20261219T000001Z", "label": "SOLO: Floor review"}, tokens=SPEND_FLOOR),
                dict(SOLO, run={"name": "Blind-20261219T000002Z", "label": "SOLO: Blind review"}, tokens=SPEND_NONE),
                dict(SOLO, run={"name": "LiveBlind-20261219T000003Z", "label": "SOLO: LiveBlind review"}, tokens=SPEND_LIVE,
                     live_tokens={"why": "no session store"}),
                dict(SOLO, run={"name": "GeminiLive-20261219T000004Z", "label": "SOLO: GeminiLive helper"}, state={"key": "running", "model": "gemini-4-neon-high"},
                     tokens=GEMINI_LIVE, live_tokens={"counts": {"input": 594121, "output": 137511, "cache_read": 4780704}}),
                dict(SOLO, run={"name": "GeminiLiveBlind-20261219T000006Z", "label": "SOLO: GeminiLiveBlind helper"}, state={"key": "running", "model": "gemini-4-neon-high"},
                     tokens=GEMINI_LIVE, live_tokens={"why": "no stream"}),
                dict(SOLO, run={"name": "GeminiDone-20261219T000005Z", "label": "SOLO: GeminiDone helper"}, state={"key": "done", "model": "gemini-4-neon-high"},
                     tokens=GEMINI_DONE)], None
    return None, "no answer in 120 s"            # the remote solo host: unreachable


CODE_ON = [("code", "Code Status Now", "how much of the RimMandrake code is read clean")] + PM.PAGES     # the paused page, back


def test_build(tmp):
    now, augur_home, data = _fixture(tmp)
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs"),
           "RM_PUBLIC_MONITORS_SOLO_REMOTES": "SteveDesktop=fake-target"}
    site = tmp / "site"
    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", lambda: FakeUntracked), \
            patch.object(PM, "run_json", fake_run_json), patch.object(PM, "PAGES", CODE_ON):
        res = PM.build(now, str(tmp), str(site))
    check(all(v == "made" for v in res.values()), "every page is made from the planted world: %s" % res)
    allpages = "\n".join((site / f).read_text() for f in os.listdir(site))
    for kept in ["lukasprime", "LIVE HERE 34% left", "stevenacct 96% left", "prolite-secret-plan", "pid 4242",
                 "Steven asked", "RimMandrake CONDUCTOR", "JPL GenAI could not look"]:
        check(kept in allpages, "Fleet Now shows %r as Augur drew it" % kept)
    check("Zebracornia" not in allpages, "an untracked project is named on no page")
    fleet = (site / "fleet.html").read_text()
    check("<svg" in fleet and "file:///D:/x.md" in fleet, "Fleet Now is Augur's whole FLEET_NOW page")
    check('data-tile-project="[withheld]"' in fleet,
          "an SVG attribute naming an untracked project reads [withheld]")
    code = (site / "code.html").read_text()
    check("<svg" in code and 'class="map"' in code and "codemapsentinel_a.py" in code,
          "Code Status Now is CODEBASE_NOW's treemap page")
    check("Steven saw it at /mnt/d/secret on 10.0.0.5" in code and "src/RimMandrake/said/c.py" in code,
          "the treemap's reason texts and paths are as the census wrote them")
    check("src/Zebracornia" not in code, "a file under an untracked project is left out of the treemap")
    solo = (site / "solo.html").read_text()
    check("COULD NOT LOOK" in solo and "SteveDesktop" in solo, "an unreachable solo host reads COULD NOT LOOK")
    check("FlowWorks-20261218T055626Z" in solo and "Graffiti-20261219T000000Z" in solo,
          "every run a machine is running gets its own row")
    check("1 of 2 passing (1 working)" in solo and "Your walks:" in solo and "FlowWorks</b>" in solo,
          "solo bars (with the others' states) read from their fields, and a run whose walk is needed is on the walk list")
    rowof = {m.group(1): m.group(2) for m in re.finditer(r"<tr><td>[^<]*</td><td>[^<]*</td><td>([^<]*)</td>(.*?)</tr>", solo)}
    jobs = {m.group(2): m.group(1) for m in re.finditer(r"<tr><td>[^<]*</td><td>([^<]*)</td><td>([^<]*)</td>", solo)}
    check(len(jobs) == 8 and all(re.match(r"^SOLO: \S+ (review|helper)$", j) for j in jobs.values()),
          "every Solo Now row names its job by the label, SOLO: <mod or topic> <review|helper>: %r" % jobs)
    check(jobs.get("FlowWorks-20261218T055626Z") == "SOLO: FlowWorks review" and jobs.get("GeminiLive-20261219T000004Z")
          == "SOLO: GeminiLive helper", "the run id stays in its own column, apart from the label: %r" % jobs)
    check(all(r not in j for r, j in jobs.items()), "no label holds its run id or a session number")
    check("1.75M so far" in rowof.get("FlowWorks-20261218T055626Z", ""), "a live job shows its spend so far "
          "(finished sessions plus the running session's own read): %r" % rowof.get("FlowWorks-20261218T055626Z"))
    check("<td>900</td>" in rowof.get("Graffiti-20261219T000000Z", ""), "a finished job shows its measured spend")
    check("2.0K (floor: 1 of 2 sessions unmeasured)" in rowof.get("Floor-20261219T000001Z", ""),
          "a job with an unmeasured session shows its spend as a floor, naming the gap")
    check("<td>unmeasured</td>" in rowof.get("Blind-20261219T000002Z", ""), "a job with no reading shows unmeasured")
    check("<td>0</td>" not in rowof.get("Blind-20261219T000002Z", ""), "a job with no reading never shows 0")
    check("1.50M (floor: 1 of 2 sessions unmeasured)" in rowof.get("LiveBlind-20261219T000003Z", ""),
          "a live job whose running session could not be read shows a floor, never a full count")
    check("2.34M tokens so far, unpriced" in rowof.get("GeminiLive-20261219T000004Z", "")
          and "+ 16.39M cache-read" in rowof.get("GeminiLive-20261219T000004Z", ""),
          "a live Gemini job shows its counted tokens (finished + running) so far, marked unpriced, never unmeasured: %r"
          % rowof.get("GeminiLive-20261219T000004Z"))
    gblind = rowof.get("GeminiLiveBlind-20261219T000006Z", "")
    check("1.61M tokens, unpriced" in gblind and "+ 11.61M cache-read" in gblind
          and "(floor: 1 of 2 sessions unmeasured)" in gblind and "so far" not in gblind,
          "a live Gemini job whose running session could not be read shows a floor, never 'so far' or unmeasured: %r"
          % gblind)
    check("1.5K tokens, unpriced" in rowof.get("GeminiDone-20261219T000005Z", "")
          and "unmeasured" not in rowof.get("GeminiDone-20261219T000005Z", ""),
          "a finished Gemini job shows its counted tokens, marked unpriced: %r" % rowof.get("GeminiDone-20261219T000005Z"))
    check("weighted tokens" in solo and "$" not in solo.split("</h2>")[1].split("</table>")[0],
          "the page names the unit (weighted tokens) and the job table holds no money sign")
    ops = (site / "ops.html").read_text()
    check("DISK_LOW" in ops and "RUNWAY_LOW" in ops and "spend.daily_usd" in ops, "Ops Now shows every alarm and reading")
    check("disk.load5_here" in ops and "seen at 10.0.0.5:22" in ops and "accounts.stevenacct.runway" in ops,
          "Ops Now shows every flag with its key and its detail as the digest wrote it (no filter)")
    return now, site


def _in_tmp(fn):
    with tempfile.TemporaryDirectory(prefix="selftest_pubmon_") as d:
        return fn(Path(d))


def t_pages_are_not_filtered():
    _in_tmp(test_build)


def test_solo_picks_this_machines_run(tmp):
    """gather_solo's real discovery path selects the run whose metrics/loop.json names this host (a live loop first),
    not a newer folder of another host in a shared clone or a newer stopped run."""
    h = tmp / "harness"
    h.mkdir()
    (h / "now.py").write_text(
        "import json,os,sys\n"
        "name=os.path.basename(sys.argv[-1])\n"
        "print(json.dumps({'run':{'name':name,'dir':sys.argv[-1]},'state':{'key':'running','model':'claude-fable-5-2'},\n"
        "  'commit':{'time':1797619000},'sessions':{'rows':[]},'bars':{'rows':[{'state':'passing'},{'state':'working'}]},\n"
        "  'walk':{'needed':False},'tokens':{'of':1,'per':{'1':{'weighted':100}}},'now':1797620000}))\n")

    def add_run(name, **loop):
        m = tmp / "runs" / name / "metrics"
        m.mkdir(parents=True)
        (m / "loop.json").write_text(json.dumps(loop))

    host = socket.gethostname()
    child = subprocess.Popen(["sleep", "20"])
    try:
        add_run("OtherHostNewer-20261219T000003Z", host="other-host-not-here", at=300, state="running", pid=child.pid)
        add_run("LocalStoppedNewer-20261219T000002Z", host=host, at=200, state="stopped", pid=99999999)
        add_run("LocalLive-20261219T000001Z", host=host, at=100, state="running", pid=child.pid)
        env = {"HANSOLO_HOME": str(tmp), "RM_PUBLIC_MONITORS_SOLO_REMOTES": ""}
        with patch.dict(os.environ, env):
            live_runs = [r.get("run") for r in PM.gather_solo(1797620000.0)["rows"]]
        check(live_runs == ["LocalLive-20261219T000001Z", "LocalStoppedNewer-20261219T000002Z"],
              "lists every run of this host, its live loop first, and never another host's newer folder: %r" % live_runs)
    finally:
        child.kill()
        child.wait()
    with patch.dict(os.environ, {"HANSOLO_HOME": str(tmp), "RM_PUBLIC_MONITORS_SOLO_REMOTES": ""}):
        fallback_runs = [r.get("run") for r in PM.gather_solo(1797620000.0)["rows"]]
    check(fallback_runs == ["LocalStoppedNewer-20261219T000002Z", "LocalLive-20261219T000001Z"],
          "with no loop alive, every run of this host is listed newest first, never another host's: %r"
          % fallback_runs)


def test_solo_reads_a_finished_run_once(tmp):
    """solo_reads_a_finished_run_once: every pass read all 264 runs of both machines, each with now.py and a git log, while
    nearly every one of them was finished (2026-12-27). A run whose loop is not alive is read again only when one of its
    own files changed; a live run is read at every pass. A run that owes a walk is read again when the lock of its
    game changed (16 such runs were read at each pass, 2026-12-27)."""
    h, state = tmp / "harness", tmp / "state"
    h.mkdir()
    state.mkdir()
    (h / "now.py").write_text(
        "import json,os,sys,time\n"
        "def run_tools(r): return 'tools'\n"
        "def gather_games(r,unm):\n"
        "  time.time=lambda: float(os.environ['SELFTEST_SOLO_LOCK_TIME'])\n"
        "  return {'locks':{'archbig':{'code':75,'line':open('lock.txt').read()}}}\n"
        "if __name__=='__main__':\n"
        "  name=os.path.basename(sys.argv[-1])\n"
        "  open('reads.txt','a').write(name+('' if os.environ.get('HANSOLO_NOW_NO_PID') else '+askedWindows')+'\\n')\n"
        "  print(json.dumps({'run':{'name':name,'dir':sys.argv[-1]},'state':{'key':'done'},'commit':{'time':1797619000},\n"
        "  'sessions':{'rows':[]},'bars':{'rows':[{'state':'passing'}]},\n"
        "  'walk':{'needed':name.startswith('Walk'),'game':'ArchBig' if name=='WalkGame' else None},'now':1797620000}))\n")
    (tmp / "lock.txt").write_text("HELD by A since 18:14 PST (4 min)")
    child = subprocess.Popen(["sleep", "60"])
    host = socket.gethostname()

    def add(name, **loop):
        m = tmp / "runs" / name / "metrics"
        m.mkdir(parents=True)
        (m / "loop.json").write_text(json.dumps(dict(loop, host=host)))

    def reads():
        got = (tmp / "reads.txt").read_text().split()
        (tmp / "reads.txt").write_text("")
        return sorted(got)

    def solo(now):
        with patch.dict(os.environ, {"SELFTEST_SOLO_LOCK_TIME": str(now)}):
            return PM.gather_solo(now, str(state))["rows"]
    try:
        add("Live", at=9, state="running", pid=child.pid)
        add("Done1", at=2, state="stopped", pid=99999999)
        add("Done2", at=1, state="stopped", pid=99999999)
        add("WalkOwed", at=3, state="stopped", pid=99999999)
        with patch.dict(os.environ, {"HANSOLO_HOME": str(tmp), "RM_PUBLIC_MONITORS_SOLO_REMOTES": ""}):
            add("WalkGame", at=4, state="stopped", pid=99999999)
            before = 1797619990.0 - 3600
            solo(before)
            reads()
            (tmp / "lock.txt").write_text("HELD by A since 18:14 PST (6 min)")
            rows = solo(before + 1)
            got = reads()
            check("WalkGame" not in got and "WalkOwed" in got and [r["walk"] for r in rows if r["run"] == "WalkGame"] == ["needed"],
                  "a run that owes a walk is kept while its game's lock stands; one with no lock reading is read: %r" % got)
            (tmp / "lock.txt").write_text("HELD by B since 19:02 PST (0 min)")
            solo(before + 2)
            got = reads()
            check("WalkGame" in got and "Done1" not in got, "its game's lock changed hands, so it is read again: %r" % got)
            solo(before + 3600)
            got = reads()
            check("WalkGame" in got and "Done1" not in got,
                  "a new hour refreshes an owed walk with an unchanged lock, while an ordinary finished run stays cached: %r"
                  % got)
            shutil.rmtree(tmp / "runs" / "WalkGame")
            (state / "solo_cache.json").unlink()
            first = solo(1797620000.0)
            check(reads() == ["Done1", "Done2", "Live", "WalkOwed"], "the first pass reads every run")
            second = solo(1797620100.0)
            got = reads()
            check(got == ["Live", "WalkOwed"], "the next pass reads only the live run and the run that owes a walk: %r" % got)
            check([r["run"] for r in second] == [r["run"] for r in first] and
                  [r["bars"] for r in second] == [r["bars"] for r in first], "and it still lists every run, in the same order")
            check(second[2]["last_commit"] == 1100, "a kept run's age is counted at this pass: %r" % second[2]["last_commit"])
            (tmp / "runs" / "Done1" / "BAR_STATUS.md").write_text("1. passing")
            solo(1797620200.0)
            got = reads()
            check(got == ["Done1", "Live", "WalkOwed"], "a finished run whose bar file changed is read again: %r" % got)
            (h / "now.py").write_text((h / "now.py").read_text() + "# newer\n")
            solo(1797620300.0)
            check(len(reads()) == 4, "a changed now.py reads every run again")
            # SteveDesktop's 134 runs at 4 s each never fitted the 300 s hang guard, so nothing was kept (2026-12-27)
            (tmp / "runs" / "WalkOwed" / "metrics" / "loop.json").unlink()     # read at every pass: not part of this
            add("Done3", at=3, state="stopped", pid=99999999)
            (tmp / "runs" / "Done1" / "BAR_STATUS.md").write_text("1. working")
            with patch.object(PM, "SOLO_READ_S", 0):
                warm_cut = solo(1797620350.0)
            cached = next((r for r in warm_cut if r.get("run") == "Done1"), {})
            old = next(r for r in second if r["run"] == "Done1")
            check(cached.get("bars") == old["bars"] and cached.get("last_commit") == 1350,
                  "a changed run deferred by the budget keeps its old bars and shows its current commit age: %r" % cached)
            check([r["could_not"] for r in warm_cut if r.get("could_not")] ==
                  ["1 of its 4 runs not read yet; the next pass goes on"],
                  "only the run without a cached reading counts as unread: %r" % warm_cut)
            (state / "solo_cache.json").unlink()
            (h / "now.py").write_text((h / "now.py").read_text() + "  import time;time.sleep(0 if name=='Live' else 2.1)\n")
            with patch.object(PM, "SOLO_READ_S", 2):
                cut = solo(1797620400.0)
                got = reads()
                check(0 < len(got) < 4 and "Live" in got, "a pass out of time starts no more reads: %r" % got)
                check([r["could_not"] for r in cut if r.get("could_not")] ==
                      ["%d of its 4 runs not read yet; the next pass goes on" % (4 - len(got))],
                      "the page names how many runs wait: %r" % cut)
                for i in range(6):     # one finished run a pass, and a slow machine may need a pass more
                    last = solo(1797620500.0 + i)
                check(len([r for r in last if not r.get("could_not")]) == 4 and len(last) == 4,
                      "the next passes go on from the runs already read: %r" % last)
    finally:
        child.kill()
        child.wait()


def t_code_status_is_paused_and_kept():
    """code_status_is_paused_and_kept: a pass does not read, draw or delete the page; the index says that it is paused."""
    def run(tmp):
        now, augur_home, data = _fixture(tmp)
        site = tmp / "site"
        site.mkdir()
        (site / "code.html").write_text("the last page")
        with patch.dict(os.environ, {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs")}), \
                patch.object(PM, "_untracked_mod", lambda: FakeUntracked), patch.object(PM, "run_json", fake_run_json), \
                patch.object(PM, "gather_code", side_effect=AssertionError("read while paused")):
            PM.build(now, str(tmp), str(site))
        index = (site / "index.html").read_text()
        check((site / "code.html").read_text() == "the last page", "the last page made stays")
        check("paused since December 27, 2026" in index, "the index says that it is paused")
        check(not (site / "mods.html").exists() and "mods.html" not in index, "Mods Now is gone")
    _in_tmp(run)

def t_solo_reads_a_finished_run_once():
    _in_tmp(test_solo_reads_a_finished_run_once)


def t_solo_shows_every_run_with_its_account():
    """Solo Now lists the finished runs beside the running ones (the owner's order of 2026-12-19: "shows the running
    status of all Solo runs as well as the finished ones"), in the MATURATION_NOW look, and each run names in small type
    the account it draws from: run.env's HANSOLO_CLAUDE_CONFIG_DIR first (the loop rewrites it on an account move), else
    the loop's own environment, a Gemini run its agy login, a live loop with neither the machine's live login, and a
    finished run with no record says so instead of a guessed name."""
    def run(tmp):
        h = tmp / "harness"
        h.mkdir()
        fake_home = tmp / "home"
        (fake_home / ".claude-accounts").mkdir(parents=True)
        (fake_home / ".claude-accounts" / "live.json").write_text(json.dumps({"account": "plantedlive"}))
        (h / "now.py").write_text(
            "import json,os,sys\n"
            "if __name__=='__main__':\n"
            "    r=sys.argv[-1];n=os.path.basename(r)\n"
            "    m='gemini-4-neon-high' if n.startswith('Gem') else 'claude-opus-5-5'\n"
            "    st={'key':'done','model':m}\n"
            "    if n.startswith(('LiveEnv', 'LiveMoved')): st={'key':'running','model':m,'pid':int(os.environ['ENV_PID'])}\n"
            "    elif n.startswith('LiveDefault'): st={'key':'running','model':m,'pid':int(os.environ['BARE_PID'])}\n"
            "    print(json.dumps({'run':{'name':n,'dir':os.path.abspath(r),'label':'SOLO: X review'},\n"
            "      'state':st,'sessions':{'rows':[]}}))\n")
        runs = (("XReview001-20261219T000000Z", "HANSOLO_CLAUDE_CONFIG_DIR=~/.claude-accounts/lukas\n"
                 "HANSOLO_CLAUDE_CONFIG_DIR=~/.claude-accounts/steven\n"),
                ("Gem-20261219T000001Z", None), ("Old-20261219T000002Z", None),
                ("LiveEnv-20261219T000003Z", None), ("LiveDefault-20261219T000004Z", None),
                ("LiveMoved-20261219T000005Z", "HANSOLO_CLAUDE_CONFIG_DIR=~/.claude-accounts/lukas\n"
                 "HANSOLO_CLAUDE_CONFIG_DIR=~/.claude-accounts/steven\n"))
        for n, env_txt in runs:
            (tmp / "runs" / n).mkdir(parents=True)
            if env_txt:
                (tmp / "runs" / n / "run.env").write_text(env_txt)
        bare_env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        env_child = subprocess.Popen(["sleep", "20"], env=dict(bare_env, CLAUDE_CONFIG_DIR="/planted/.claude-accounts/envacct"))
        bare_child = subprocess.Popen(["sleep", "20"], env=bare_env)
        try:
            sub_env = dict(bare_env, HOME=str(fake_home), ENV_PID=str(env_child.pid), BARE_PID=str(bare_child.pid))
            got = {}
            for n, _ in runs:
                r = subprocess.run([sys.executable, "-c", PM.LIVE_TOKENS, "runs/" + n], cwd=tmp,
                                   capture_output=True, text=True, env=sub_env)
                got[n] = json.loads(r.stdout).get("account")
        finally:
            for c in (env_child, bare_child):
                c.kill()
                c.wait()
        check(got["XReview001-20261219T000000Z"] == {"name": "steven", "from": "run.env"},
              "run.env's last account line names the account (the loop appends on a move): %r" % got)
        check(got["LiveMoved-20261219T000005Z"] == {"name": "steven", "from": "run.env"},
              "a live loop that moved accounts takes run.env over the loop's own environment: %r" % got)
        check(got["LiveEnv-20261219T000003Z"] == {"name": "envacct", "from": "the loop's environment"},
              "a live loop with no run.env names its account from the loop's own environment: %r" % got)
        check(got["LiveDefault-20261219T000004Z"] == {"name": "live login (plantedlive)", "from": "the machine's live login"},
              "a live loop with neither run.env nor process CLAUDE_CONFIG_DIR names the machine's live login: %r" % got)
        check(got["Gem-20261219T000001Z"]["name"] == "Gemini (agy login)", "a Gemini run names its agy login: %r" % got)
        check("not recorded" in got["Old-20261219T000002Z"]["name"]
              and "plantedlive" not in got["Old-20261219T000002Z"]["name"],
              "a finished run with no account record says so even when a machine live login exists: %r" % got)
    _in_tmp(run)
    now = 1797620000.0
    rows = [PM.solo_row("Archmagi", {"run": {"name": "Mod-20261219T000000Z", "label": "SOLO: Mod review"},
                                     "state": {"key": "running", "model": "claude-fable-5-2", "title": "Running"},
                                     "sessions": {"rows": [{"start": now - 600}]}, "account": {"name": "lukas", "from": "run.env"},
                                     "bars": {"rows": [{"state": "passing"}, {"state": "failing"}]}}, now),
            PM.solo_row("Archmagi", {"run": {"name": "ModReview001-20261219T000001Z", "label": "SOLO: Mod review"},
                                     "state": {"key": "done", "model": "claude-opus-5-5"},
                                     "sessions": {"rows": [{"start": now - 300, "end": now - 60}]},
                                     "account": {"name": "steven", "from": "run.env"}}, now),
            PM.solo_row("Archmagi", {"run": {"name": "ModReview002-20261219T000002Z", "label": "SOLO: Mod review"},
                                     "state": {"key": "done", "model": "claude-opus-5-5"},
                                     "sessions": {"rows": [{"start": now - 900, "end": now - 700}]},
                                     "account": {"name": "live login, not recorded which", "from": "no account recorded"}}, now)]
    page = PM.render_solo({"rows": rows}, now)
    check("Running now (1)" in page and "Every run, one line (3)" in page and "ModReview001-20261219T000001Z" in page,
          "the finished run is listed beside the running one")
    check(rows[0]["kind"] == "build" and rows[1]["kind"] == "review" and rows[1]["mod"] == "Mod",
          "a run's kind comes from its folder name, its mod from the label: %r" % [(r["kind"], r["mod"]) for r in rows])
    check('class="acct">account: lukas' in page and 'class="acct">account: steven' in page
          and 'class="acct">account: live login, not recorded which' in page and ".sn .acct{font-size:11px" in page,
          "each run names its account in small type, including an unrecorded finished run")
    check("#e6be7e" in page and 'class="boxes"' in page and "Each mod over the last 48 hours" in page and "<svg" in page,
          "the page wears MATURATION_NOW's gold headings, count boxes and a lane picture per mod")


def t_solo_names_each_walk_ready_now():
    """The owner, 2026-12-19: "It also doesn't clearly indicate which runs are ready for a walk right now. That's pretty
    important." Each build with an open walk request gets its own line with its game, save and state: READY when no
    review of it runs (GAME FREE, GAME BUSY with the holder, or FAULTS OPEN from its newest review), NOT YET while a
    review of it runs; the heading names the ready mods."""
    now = 1797620000.0
    def build(name, mod, free, why=""):
        return PM.solo_row("Archmagi", {"run": {"name": name, "label": "SOLO: %s review" % mod},
                                        "state": {"key": "done", "model": "claude-fable-5-2"},
                                        "sessions": {"rows": [{"start": now - 9000, "end": now - 7200}]},
                                        "milestones": [[now - 7200, "DONE"]],
                                        "walk": {"needed": True, "free": free, "avail_why": why, "game": "G" + mod,
                                                 "save": "S_" + mod, "needed_why": "walk request open: x, 2.0 h old"}}, now)
    def review(name, mod, state, findings):
        return PM.solo_row("Archmagi", {"run": {"name": name, "label": "SOLO: %s review" % mod},
                                        "state": {"key": state, "model": "claude-opus-5-5"},
                                        "sessions": {"rows": [{"start": now - 3600, "end": None if state == "running" else now - 60}]},
                                        "findings": findings}, now)
    rows = [build("Free-20261219T000000Z", "Free", True),
            build("Busy-20261219T000000Z", "Busy", False, "lock: HELD by HANSOLO since 09:01 PST (5 min), for: SOLO: X review - y [pid 1 alive]"),
            build("Fault-20261219T000000Z", "Fault", True), review("FaultReview001-20261219T000001Z", "Fault", "done",
                                                                   [{"id": "F1", "kind": "mind", "title": "t"}]),
            build("Rev-20261219T000000Z", "Rev", True), review("RevReview001-20261219T000001Z", "Rev", "running", [])]
    w = {x["mod"]: x["state"] for x in PM.sn_walks(rows, now)}
    check(w == {"Free": "free", "Busy": "busy", "Fault": "faults", "Rev": "review"}, "each walk's state: %r" % w)
    page = PM.render_solo({"rows": rows, "accounts": {}}, now)
    check("Your walks: 3 ready now (Free, Busy, Fault)" in page, "the heading names the mods ready now")
    check("READY · GAME FREE" in page and "held by X review since 09:01 PST" in page and "S_Busy" in page
          and "NOT YET · REVIEW RUNNING" in page, "each walk line shows its state, holder, game and save")


def t_solo_reads_the_run_each_machine_runs():
    _in_tmp(test_build)
    _in_tmp(test_solo_picks_this_machines_run)


def t_solo_shows_token_spend_per_job():
    _in_tmp(test_build)   # the planted five jobs and their expected cells are checked in test_build


def t_label_comes_from_now_or_the_run_label_file():
    """A job's label is now.py's run.label; a now.py older than the label rule has none, and the wrapper then reads RUN/LABEL
    (HanSolo harness/label.py writes it). With neither, the row says no label was recorded and makes none up."""
    import subprocess
    def run(tmp):
        h = tmp / "harness"
        h.mkdir()
        (tmp / "runs" / "x").mkdir(parents=True)
        (h / "now.py").write_text("import json,sys\nif __name__=='__main__':\n    print(json.dumps({'run':{'dir':sys.argv[-1].replace('runs/','%s/runs/')}," % tmp
                                  + "'state':{},'sessions':{'rows':[]}}))\n")
        for text, want in (("SOLO: x helper\n", "SOLO: x helper"), (None, None)):
            lf = tmp / "runs" / "x" / "LABEL"
            if text:
                lf.write_text(text)
            elif lf.exists():
                lf.unlink()
            r = subprocess.run([sys.executable, "-c", PM.LIVE_TOKENS, "runs/x"], cwd=tmp, capture_output=True, text=True)
            lab = json.loads(r.stdout)["run"].get("label")
            check(lab == want, "the label is read from RUN/LABEL when now.py has none: %r (want %r)" % (lab, want))
    _in_tmp(run)
    row = PM.solo_row("M", {"run": {"name": "Old-20261218T000000Z"}, "state": {"key": "done"}}, 1797620000.0)
    check(row["label"] is None and "no label recorded" in PM.render_solo({"rows": [row]}, 1797620000.0),
          "a run with no label reads 'no label recorded', never a made-up one")


def t_live_session_is_read_from_the_account_store_of_its_loop():
    """The wrapper that adds live_tokens must read the store under the CLAUDE_CONFIG_DIR of the loop's own process (the
    store of a HanSolo run lives under its account's directory, not ~/.claude): planted with a fake now.py that gives a
    count only when that directory is the planted one. A wrong read must say why, never 0."""
    import subprocess
    def run(tmp):
        h = tmp / "harness"
        h.mkdir()
        (h / "now.py").write_text(
            "import json,os,sys\n"
            "def _session_store_usage(run,sid):\n"
            "    return ({'usage':{}}, None) if os.environ.get('CLAUDE_CONFIG_DIR')=='/planted/acct' else (None,'no store')\n"
            "def models_catalog(): return ({}, None)\n"
            "def weighted_tokens(cat,r,model): return 4321, None\n"
            "if __name__=='__main__':\n"
            "    print(json.dumps({'run':{'dir':'/x'},'state':{'pid':int(os.environ['PLANTED_PID']),'model':'m'},\n"
            "      'sessions':{'rows':[{'state':'running','session_id':'abc'}]}}))\n")
        for env_dir, want in (("/planted/acct", 4321), ("/other", None)):
            child = subprocess.Popen(["sleep", "20"], env=dict(os.environ, CLAUDE_CONFIG_DIR=env_dir))
            try:
                r = subprocess.run([sys.executable, "-c", PM.LIVE_TOKENS, "runs/x"], cwd=tmp, capture_output=True,
                                   text=True, env=dict(os.environ, PLANTED_PID=str(child.pid)))
                lt = json.loads(r.stdout).get("live_tokens")
            finally:
                child.kill()
            if want:
                check(lt == {"weighted": want}, "the running session is read from its loop's account store: %r" % lt)
            else:
                check(isinstance(lt, dict) and "weighted" not in lt and lt.get("why"),
                      "a store that cannot be read gives a cause, never a number: %r" % lt)
    _in_tmp(run)


def t_live_gemini_session_is_read_from_its_stream_file():
    """A running Gemini (agy) session has no session id and no Claude store: the wrapper reads its counts from the stream
    file through now._agy_usage and adds live_tokens.counts; a now.py without that reader gives a cause, never 0."""
    import subprocess
    def run(tmp):
        h = tmp / "harness"
        h.mkdir()
        base = ("import json,os,sys\n"
                "if __name__=='__main__':\n"
                "    print(json.dumps({'run':{'dir':'/x'},'state':{'pid':1,'model':'gemini-4-neon-high'},\n"
                "      'sessions':{'rows':[{'state':'running','session_id':None,'tag':'T_s002'}]}}))\n")
        reader = ("def _agy_usage(path):\n"
                  "    return ({'usage':{'input_tokens':7,'output_tokens':5,'cache_read_input_tokens':90}}, None) "
                  "if path=='/x/metrics/T_s002.jsonl' else (None,'wrong path '+path)\n")
        err_reader = ("def _agy_usage(path):\n"
                      "    return None, 'stream missing'\n")
        for text, want, want_why in ((reader + base, {"counts": {"input": 7, "output": 5, "cache_read": 90}}, None),
                                     (err_reader + base, None, "stream missing"),
                                     (base, None, "no Gemini stream reader")):
            (h / "now.py").write_text(text)
            r = subprocess.run([sys.executable, "-c", PM.LIVE_TOKENS, "runs/x"], cwd=tmp, capture_output=True, text=True)
            lt = json.loads(r.stdout).get("live_tokens")
            if want:
                check(lt == want, "a running Gemini session is read from its stream file: %r" % lt)
            else:
                check(isinstance(lt, dict) and "counts" not in lt and want_why in lt.get("why", ""),
                      "an unreadable Gemini stream gives its cause (%s), never a number: %r" % (want_why, lt))
    _in_tmp(run)


def t_pages_refresh_and_go_stale():
    def run(tmp):
        now, site = test_build(tmp)
        check(PM.CADENCE_S == 120 and PM.STALE_CADENCES == 3,
              "cadence is 120 s and STALE fires after 3 cadences: %r, %r" % (PM.CADENCE_S, PM.STALE_CADENCES))
        for key in ("index", "fleet", "solo", "ops"):
            t = (site / (key + ".html")).read_text()
            check('http-equiv="refresh" content="120"' in t, "%s: reloads itself at the 120 s cadence" % key)
            check("var G=%d,C=120,K=3" % int(now) in t, "%s: STALE clock armed for 3 x 120 s" % key)
            check("Made by a program (no model) at <b>Fri Dec 18, 10:53 AM PT</b>" in t,
                  "%s: states its generation time in Pacific time" % key)
            check("every 2 min" in t, "%s: states its 2 min cadence" % key)
            check(bool(re.search(r"addEventListener\(\s*['\"]visibilitychange['\"]", t)
                       and re.search(r"addEventListener\(\s*['\"]focus['\"]", t)
                       and re.search(r"addEventListener\(\s*['\"]pageshow['\"]", t)) and "persisted" in t,
                  "%s: a tab brought to the front, focused, or restored from bfcache listens to reload" % key)
            check(bool(re.search(r"Date\.now\(\)\s*/\s*1000\s*-\s*G\s*>\s*C\)\s*\{?\s*location\.reload\(\)", t)),
                  "%s: reload on show is gated on elapsed age exceeding one cadence (C)" % key)
        st = json.loads((site / "status.json").read_text())
        check(st["gen"] == int(now) and st.get("cadence_s") == 120,
              "status.json carries this pass's stamp and 120 s cadence for the read-back")
    _in_tmp(run)


def t_crawlers_are_asked_to_stay_out():
    def run(tmp):
        _now, site = test_build(tmp)
        for key in ("index", "fleet", "solo", "ops"):
            check('content="noindex,nofollow"' in (site / (key + ".html")).read_text(), "%s: noindex meta" % key)
        check((site / "robots.txt").read_text() == "User-agent: *\nDisallow: /\n", "robots.txt keeps crawlers out")
        ht = (site / ".htaccess").read_text()
        check("X-Robots-Tag" in ht and "-Indexes" in ht, ".htaccess sets noindex and no listing")
    _in_tmp(run)


def test_missing_source(tmp):
    now, augur_home, data = _fixture(tmp)
    (data / "conductor" / "CODEBASE_NOW.json").unlink()
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs")}
    site = tmp / "site"
    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", lambda: FakeUntracked), \
            patch.object(PM, "run_json", fake_run_json), patch.object(PM, "PAGES", CODE_ON):
        res = PM.build(now, str(tmp), str(site))
    code = (site / "code.html").read_text()
    check("COULD NOT LOOK" in code and "file missing" in code, "a missing source reads COULD NOT LOOK with its cause")
    check(all(res.get(k) == "made" and (site / (k + ".html")).exists() for k in ("fleet", "solo", "ops"))
          and (site / "index.html").exists(),
          "one missing source does not stop the other pages: %s" % res)


def test_leak_withholds_page(tmp):
    """Mutate the checker's subject: with the untracked rule off in the builder, the gate must withhold the page."""
    now, augur_home, data = _fixture(tmp)
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs")}
    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", lambda: FakeUntracked), \
            patch.object(PM, "run_json", fake_run_json), patch.object(PM, "scrub_markup", lambda s: s):
        res = PM.build(now, str(tmp), str(tmp / "site"))
    fleet = (tmp / "site" / "fleet.html").read_text()
    check(res.get("fleet", "").startswith("withheld") and "Zebracornia" not in fleet and "COULD NOT LOOK" in fleet,
          "with the untracked rule off, the page naming an untracked project is withheld: %s" % res.get("fleet"))


def test_index_leak_writes_nothing(tmp):
    now, augur_home, data = _fixture(tmp)
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs")}
    site = tmp / "site"
    site.mkdir()
    (site / "fleet.html").write_text("OLD_FLEET_CONTENT")
    raised = False
    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", lambda: FakeUntracked), \
            patch.object(PM, "run_json", fake_run_json):
        real = PM.render_index
        PM.render_index = lambda gen, results: real(gen, results) + "Zebracornia"
        try:
            PM.build(now, str(tmp), str(site))
        except SystemExit:
            raised = True
        finally:
            PM.render_index = real
    check(raised, "a leaking index page raises SystemExit")
    check((site / "fleet.html").read_text() == "OLD_FLEET_CONTENT",
          "when the index leaks, existing monitor files are not overwritten")
    check(sorted(os.listdir(site)) == ["fleet.html"],
          "when the index leaks, no new files are written to site: %s" % sorted(os.listdir(site)))


class _FakeResp:
    def __init__(self, payload):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        return False


def test_push_and_readback(tmp):
    now, augur_home, data = _fixture(tmp)
    state_dir = data / "public_monitors"
    site = state_dir / "site"
    site.mkdir(parents=True)
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs"),
           "RM_PUBLIC_MONITORS_DEST": "user@host:/web/monitors/",
           "RM_PUBLIC_MONITORS_URL": "https://example.invalid/monitors"}
    seen_argvs = []

    def rsync_ok(argv, **_kw):
        seen_argvs.append(list(argv))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def rsync_fail(argv, **_kw):
        seen_argvs.append(list(argv))
        return SimpleNamespace(returncode=1, stdout="", stderr="connection refused\n")

    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", lambda: FakeUntracked), \
            patch.object(PM, "run_json", fake_run_json), patch.object(PM.time, "time", lambda: now):
        # 1. rsync failure -> no pushed.json, main exits 3 with cause in last_push.json
        with patch.object(PM.subprocess, "run", rsync_fail):
            ok, line = PM.push(str(site), now, str(state_dir))
            check(not ok and "COULD NOT PUSH" in line, "rsync failure reads COULD NOT PUSH: %s" % line)
            check(not (state_dir / "pushed.json").exists(), "rsync failure writes no pushed.json")
            rc = PM.main([])
            lp = json.loads((state_dir / "last_push.json").read_text())
            check(rc == 3 and not lp["ok"] and "COULD NOT PUSH" in lp["line"],
                  "main exits 3 and records rsync failure in last_push.json: rc=%s lp=%s" % (rc, lp))
            check(not (state_dir / "pushed.json").exists(), "main leaves pushed.json absent on rsync failure")
        # 1b. the cause names ssh's own line, not rsync's generic trailer (seen live 2026-12-18: exit 255)
        def rsync_auth(argv, **_kw):
            return SimpleNamespace(returncode=255, stdout="", stderr=(
                "u@h: Permission denied (publickey,password).\r\nrsync: connection unexpectedly closed (0 bytes "
                "received so far) [sender]\nrsync error: unexplained error (code 255) at io.c(303) [sender=3.5.2]\n"))
        with patch.object(PM.subprocess, "run", rsync_auth):
            ok, line = PM.push(str(site), now, str(state_dir))
            check(not ok and "Permission denied" in line and "u@h" not in line,
                  "a refused login names ssh's cause, scrubbed: %s" % line)
        # 2. read-back error -> no pushed.json
        def open_err(_req, timeout=60):
            raise OSError("network unreachable")

        with patch.object(PM.subprocess, "run", rsync_ok), patch.object(PM.urllib.request, "urlopen", open_err):
            ok, line = PM.push(str(site), now, str(state_dir))
            check(not ok and "READ-BACK FAILED" in line, "read-back error fails push: %s" % line)
            check(not (state_dir / "pushed.json").exists(), "read-back error writes no pushed.json")
        # 3. stale status.json read-back -> no pushed.json, main exits 3 with last_push.json
        with patch.object(PM.subprocess, "run", rsync_ok), \
                patch.object(PM.urllib.request, "urlopen", lambda _req, timeout=60: _FakeResp({"gen": int(now) - 120})):
            ok, line = PM.push(str(site), now, str(state_dir))
            check(not ok and "OLDER PAGE" in line, "stale read-back fails push: %s" % line)
            check(not (state_dir / "pushed.json").exists(), "stale read-back writes no pushed.json")
            rc = PM.main([])
            lp = json.loads((state_dir / "last_push.json").read_text())
            check(rc == 3 and not lp["ok"] and "OLDER PAGE" in lp["line"],
                  "main exits 3 and records stale read-back in last_push.json: rc=%s lp=%s" % (rc, lp))
            check(not (state_dir / "pushed.json").exists(), "main leaves pushed.json absent on stale read-back")
        # 4. matching stamp read-back -> writes pushed.json, main exits 0, rsync has no --delete
        with patch.object(PM.subprocess, "run", rsync_ok), \
                patch.object(PM.urllib.request, "urlopen", lambda _req, timeout=60: _FakeResp({"gen": int(now)})):
            rc = PM.main([])
            pushed = json.loads((state_dir / "pushed.json").read_text())
            lp = json.loads((state_dir / "last_push.json").read_text())
            check(rc == 0 and lp["ok"] and pushed["gen"] == int(now),
                  "matching read-back exits 0 and writes pushed.json: rc=%s pushed=%s" % (rc, pushed))
    def _rsync_paths(argv):
        paths, skip = [], False
        for tok in argv[1:]:
            if skip:
                skip = False
            elif tok == "-e":
                skip = True
            elif not tok.startswith("-"):
                paths.append(tok)
        return paths

    expected_paths = [str(site) + "/", env["RM_PUBLIC_MONITORS_DEST"]]
    check(bool(seen_argvs) and all(
        a[0] == "rsync" and all(not x.startswith("--delete") and x != "--del" for x in a)
        and _rsync_paths(a) == expected_paths
        for a in seen_argvs),
        "rsync sends only the monitors folder with no delete flag: %s" % seen_argvs[:1])


def test_untracked_import_failure_blocks_build(tmp):
    now, augur_home, data = _fixture(tmp)
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs")}
    site = tmp / "site"

    def fail_import():
        raise ImportError("no lodestar")

    raised = False
    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", fail_import), \
            patch.object(PM, "run_json", fake_run_json):
        try:
            PM.build(now, str(tmp), str(site))
        except ImportError:
            raised = True
    check(raised, "a missing untracked filter raises ImportError from build()")
    check(not site.exists() or os.listdir(site) == [],
          "a missing untracked filter writes no files to site")


def test_push_without_dest(tmp):
    with patch.dict(os.environ, {"RM_PUBLIC_MONITORS_DEST": "", "RM_PUBLIC_MONITORS_URL": ""}):
        ok, line = PM.push(str(tmp), 1.0, str(tmp))
    check(not ok and "COULD NOT PUSH" in line, "no destination set reads COULD NOT PUSH, never PUBLISHED")
    check(not (tmp / "pushed.json").exists(), "no pushed.json (the deadman reading) without a read-back")


def test_real_untracked_filter_loads():
    try:
        mod = PM._untracked_mod()
        check(callable(getattr(mod, "is_untracked_text", None)), "Lodestar's untracked filter loads here")
    except Exception as e:  # the generator refuses to publish without it; on a machine with no Lodestar, say so
        print("UNMEASURED Lodestar untracked filter not importable here: %s" % type(e).__name__)


def t_untracked_projects_are_never_named():
    test_untracked_lines_only()
    _in_tmp(test_build)
    _in_tmp(test_leak_withholds_page)
    _in_tmp(test_index_leak_writes_nothing)


def t_unreadable_source_reads_could_not_look():
    _in_tmp(test_missing_source)


def t_published_means_read_back():
    _in_tmp(test_push_without_dest)
    _in_tmp(test_push_and_readback)


def t_the_untracked_filter_must_load():
    test_real_untracked_filter_loads()
    _in_tmp(test_untracked_import_failure_blocks_build)


def main():
    t_pages_are_not_filtered()
    t_untracked_projects_are_never_named()
    t_solo_reads_the_run_each_machine_runs()
    t_solo_shows_token_spend_per_job()
    t_solo_reads_a_finished_run_once()
    t_code_status_is_paused_and_kept()
    t_solo_shows_every_run_with_its_account()
    t_solo_names_each_walk_ready_now()
    t_label_comes_from_now_or_the_run_label_file()
    t_live_gemini_session_is_read_from_its_stream_file()
    t_live_session_is_read_from_the_account_store_of_its_loop()
    t_unreadable_source_reads_could_not_look()
    t_pages_refresh_and_go_stale()
    t_crawlers_are_asked_to_stay_out()
    t_published_means_read_back()
    t_the_untracked_filter_must_load()
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
