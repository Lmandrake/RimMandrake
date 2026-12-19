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


# (kind, planted line, the secret part that must not survive)
PLANTS = [
    ("email", "mail sent to someone.private@example.org today", "someone.private"),
    ("url", "see https://internal.example.net/a?b=c for more", "a?b=c"),
    ("ipv4", "reached at 192.168.1.37 over the LAN", "192.168.1.37"),
    ("ipv6", "addr fe80:0:0:0:202:b3ff:fe1e:8329 bound", "fe80:0:0:0:202"),
    ("ipv6", "addr fe80::202:b3ff:fe1e:8329 bound", "fe80::202"),
    ("host", "ssh to iad1-shared-e1-34.dreamhost.com worked", "dreamhost.com"),
    ("port", "Steve1 stopped port 5174 now", "5174"),
    ("port", "listening on myhost:8443 since noon", "8443"),
    ("secret", "key sk-ant-api03-abcdefghijklmnop1234 in env", "sk-ant-api03-abcdefghijklmnop1234"),
    ("secret", "token ghp_aBcDeFgHiJkLmNoPqRsT12345 leaked", "ghp_aBcDeFgHiJkLmNoPqRsT12345"),
    ("uuid", "session 2b75ddd2-40ce-4d07-9a1b-0123456789ab ended", "2b75ddd2-40ce-4d07-9a1b-0123456789ab"),
    ("longtoken", "blob Zm9vYmFyYmF6cXV4MTIzNDU2Nzg5MGFiY2RlZg== here", "Zm9vYmFyYmF6cXV4MTIzNDU2Nzg5MGFiY2RlZg=="),
    ("path", "wrote /home/mandrake/hansolo/runs/X/notes.md", "/home/mandrake"),
    ("path", r"opened D:\Luke\dev\Hestia\secrets in Explorer", r"D:\Luke"),
    ("money", "renewal is $359.76 every two years", "359.76"),
    ("money", "it costs 1,200 USD a year", "1,200"),
    ("phone", "call (626) 555-0142 after five", "555-0142"),
    ("person", "Steven asked for the walk", "Steven"),
    ("person", "Steve said yes", "Steve "),
    ("person", "copied to sjlewis home", "sjlewis"),
    ("withheld word", "the JPL proxy was down", "JPL"),
    ("withheld word", "the unfunded proposal Moonbeam is due", "Moonbeam"),
    ("withheld word", "waiting on funding approval for next quarter", "funding"),
    ("withheld word", "his words: make it public", "make it public"),
    ("withheld word", "he said: keep this internal", "keep this internal"),
    ("untracked project", "Zebracornia session idle", "Zebracornia"),
    ("account name", "account lukasprime has 34% left", "lukasprime"),
    ("pid", "process pid 3425657 alive", "3425657"),
    ("budget", "the budget is forty thousand a year", "forty thousand"),
]


def test_each_kind():
    with patch.object(PM, "_untracked_mod", lambda: FakeUntracked):
        PM.set_account_words(["lukasprime"])
        for kind, line, secret in PLANTS:
            raw_hits = PM.leaks(line)
            check(bool(raw_hits), "gate sees a raw %s plant (%r): %s" % (kind, line, raw_hits))
            out = PM.scrub(line)
            check(secret not in out, "scrub removes the %s plant: %r -> %r" % (kind, line, out))
            check(PM.leaks(out) == [], "the scrubbed %s line passes the gate: %r -> %s" % (kind, out, PM.leaks(out)))


def test_no_false_alarms():
    """Ordinary page text must survive whole: a gate that withholds every page publishes nothing."""
    with patch.object(PM, "_untracked_mod", lambda: FakeUntracked):
        for line in ["Made at Fri Dec 18, 10:55 AM PT", "since 2026-12-18T04:52:54Z", "SteveDesktop | Steve3 | up",
                     "Graffiti Framework | 0.1.0 | passed | 47 of 47", "load 0.43/core, 74% free",
                     "RIMMANDRAKE_PUBLISH_FLEET_SOLO_CODE_MONITORS_TO_PUBLIC_WEB", "src/RimMandrake/Utils | 903 | 378",
                     "FlowWorks-20261218T055626Z | running | Fable | 24"]:
            check(PM.scrub(line) == line, "plain text kept: %r -> %r" % (line, PM.scrub(line)))
            check(PM.leaks(line) == [], "plain text is not a leak: %r %s" % (line, PM.leaks(line)))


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
        '<text x="1" y="5">Zebracornia</text><text x="1" y="6">process: pid 4242 · alive</text>'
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


SOLO = {"state": {"key": "running", "model": "claude-fable-5-2"}, "run": {"name": "FlowWorks-20261218T055626Z"},
        "commit": {"time": 1797619000, "subject": "plain commit sentinel\nhis words: secret plan"},
        "sessions": {"rows": [{}, {}]}, "bars": {"rows": [{"state": "passing"}, {"state": "working"}]},
        "walk": {"needed": True},
        "owner": {"inbox": [{"title": "Lukas private note owner@example.com"}, {"title": "plain inbox sentinel"}]},
        "progress": {"lines": ["Zebracornia notes at /home/mandrake/secret", "plain progress sentinel"]},
        "now": 1797620000}
MATS = {"mods": [{"label": "Graffiti Framework", "version": "0.1.0", "column": "passed", "status": "waiting",
                  "stage_text": "x", "bars_met": 47, "bars_total": 47, "held": False, "last_move": "Sun Dec 6",
                  "questions": "plain question sentinel\nhis words: plant me", "tokens": 9223164}]}
GAMES = {"games": [{"game": "a", "state": "FREE", "line": "ArchBig: FREE", "path": "/mnt/d/ClaudeWork/x"}]}


def fake_run_json(argv, timeout, cwd=None):
    joined = " ".join(argv)
    if "game_lock.py" in joined:
        return GAMES, None
    if "maturation_now.py" in joined:
        return MATS, None
    if "now.py" in joined and "ssh" not in joined:
        return SOLO, None
    return None, "no answer in 120 s"            # the remote solo host: unreachable


def test_build(tmp):
    now, augur_home, data = _fixture(tmp)
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs"),
           "RM_PUBLIC_MONITORS_SOLO_REMOTES": "SteveDesktop=fake-target"}
    site = tmp / "site"
    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", lambda: FakeUntracked), \
            patch.object(PM, "run_json", fake_run_json):
        PM._ACCOUNT_WORDS.clear()
        res = PM.build(now, str(tmp), str(site))
    check(all(v == "made" for v in res.values()), "every page is made from the planted world: %s" % res)
    allpages = "\n".join((site / f).read_text() for f in os.listdir(site))
    for bad in ["lukasprime", "stevenacct", "Zebracornia", "owner@example.com", "/home/mandrake", "/mnt/d",
                "10.0.0.5", "prolite", "secret plan", "plain commit sentinel", "plant me", "plain question sentinel",
                "plain progress sentinel", "plain inbox sentinel", "9223164", "Steven", "pid 42", "Lukas private",
                "spend.daily_usd", "cost.tokens", "99999"]:
        check(bad not in allpages, "planted %r is on no page" % bad)
    fleet = (site / "fleet.html").read_text()
    check("<svg" in fleet and "RimMandrake CONDUCTOR" in fleet and "LIVE HERE 34% left" in fleet,
          "Fleet Now is Augur's FLEET_NOW card as drawn")
    check("an account" in fleet and "a plan" in fleet and "--session-id [id]" in fleet and "pid 4242" not in fleet,
          "the card's account names, plan, session id and pid are scrubbed in text and attributes")
    check("file:///" not in fleet, "the card's local links are left off")
    code = (site / "code.html").read_text()
    check("<svg" in code and 'class="map"' in code and "codemapsentinel_a.py" in code,
          "Code Status Now is CODEBASE_NOW's treemap with the public repo's file paths")
    check("src/Zebracornia" not in code and "Steven" not in code and "the dispatch clone" in code,
          "an untracked tree is dropped, reason texts are scrubbed, the clone path is not shown")
    check("src/RimMandrake/said/c.py" in code or '"said"' in code,
          "a public repo path with a withheld word in it (said/) is kept, not withheld")
    solo = (site / "solo.html").read_text()
    check("COULD NOT LOOK" in solo and "SteveDesktop" in solo, "an unreachable solo host reads COULD NOT LOOK")
    check("1 of 2 passing (1 working)" in solo and "needed" in solo, "solo bars (with the others' states) and walk "
          "read from their fields")
    ops = (site / "ops.html").read_text()
    check("DISK_LOW" in ops and "RUNWAY_LOW" not in ops, "a per-account alarm is left off, a machine alarm shown")
    check("runway" not in ops and "rising" not in ops and "an account" not in ops,
          "per-account flags, KPI readings and headline are left off (not merely scrubbed)")
    check("accounts.fleet_burn_pct_h" in ops, "a fleet-wide accounts reading (no name) is kept")
    return now, site


def _in_tmp(fn):
    with tempfile.TemporaryDirectory(prefix="selftest_pubmon_") as d:
        return fn(Path(d))


def t_pages_show_allowlisted_fields_only():
    _in_tmp(test_build)


def t_fleet_is_augurs_card():
    _in_tmp(test_build)
    _in_tmp(test_leak_withholds_page)


def t_code_is_the_treemap():
    _in_tmp(test_build)
    _in_tmp(test_leak_withholds_page)


def t_solo_reads_the_run_each_machine_runs():
    _in_tmp(test_build)


def t_pages_refresh_and_go_stale():
    def run(tmp):
        now, site = test_build(tmp)
        for key in ("index", "fleet", "solo", "code", "mods", "ops"):
            t = (site / (key + ".html")).read_text()
            check('http-equiv="refresh" content="%d"' % PM.CADENCE_S in t, "%s: reloads itself at the cadence" % key)
            check("var G=%d,C=%d,K=%d" % (int(now), PM.CADENCE_S, PM.STALE_CADENCES) in t,
                  "%s: STALE clock armed" % key)
            check("Made by a program (no model) at <b>" in t, "%s: states its generation time" % key)
        st = json.loads((site / "status.json").read_text())
        check(st["gen"] == int(now), "status.json carries this pass's stamp for the read-back")
    _in_tmp(run)


def t_crawlers_are_asked_to_stay_out():
    def run(tmp):
        _now, site = test_build(tmp)
        for key in ("index", "fleet", "solo", "code", "mods", "ops"):
            check('content="noindex,nofollow"' in (site / (key + ".html")).read_text(), "%s: noindex meta" % key)
        check((site / "robots.txt").read_text() == "User-agent: *\nDisallow: /\n", "robots.txt keeps crawlers out")
        ht = (site / ".htaccess").read_text()
        check("X-Robots-Tag" in ht and "-Indexes" in ht, ".htaccess sets noindex and no listing")
    _in_tmp(run)


def test_missing_source(tmp):
    now, augur_home, data = _fixture(tmp)
    (data / "conductor" / "CODEBASE_NOW.json").unlink()
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs")}
    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", lambda: FakeUntracked), \
            patch.object(PM, "run_json", fake_run_json):
        PM.build(now, str(tmp), str(tmp / "site"))
    code = (tmp / "site" / "code.html").read_text()
    check("COULD NOT LOOK" in code and "file missing" in code, "a missing source reads COULD NOT LOOK with its cause")


def test_leak_withholds_page(tmp):
    """Mutate the checker's subject: with scrub() a no-op the gate must withhold the page, never publish it."""
    now, augur_home, data = _fixture(tmp)
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs")}
    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", lambda: FakeUntracked), \
            patch.object(PM, "run_json", fake_run_json), patch.object(PM, "scrub", lambda s: str(s)):
        PM._ACCOUNT_WORDS.clear()
        try:
            res = PM.build(now, str(tmp), str(tmp / "site"))
        except SystemExit:
            res = {"index": "refused"}
    ops = (tmp / "site" / "ops.html").read_text()
    check(res.get("ops", "").startswith("withheld") and "/mnt/d/secret" not in ops,
          "with the scrub off, the page holding a planted path is withheld: %s" % res.get("ops"))
    check("COULD NOT LOOK" in ops, "the withheld page says COULD NOT LOOK and why")
    code = (tmp / "site" / "code.html").read_text()
    check(res.get("code", "").startswith("withheld") and "10.0.0.5" not in code and "Steven" not in code,
          "with the scrub off, the treemap holding a planted reason text is withheld: %s" % res.get("code"))
    fleet = (tmp / "site" / "fleet.html").read_text()
    check(res.get("fleet", "").startswith("withheld") and "lukasprime" not in fleet,
          "with the scrub off, the fleet card holding an account name is withheld: %s" % res.get("fleet"))


def test_index_leak_writes_nothing(tmp):
    now, augur_home, data = _fixture(tmp)
    env = {"AUGUR_HOME": str(augur_home), "RM_DATA_ROOT": str(data), "HANSOLO_HOME": str(tmp / "hs")}
    site = tmp / "site"
    site.mkdir()
    (site / "fleet.html").write_text("OLD_FLEET_CONTENT")
    raised = False
    with patch.dict(os.environ, env), patch.object(PM, "_untracked_mod", lambda: FakeUntracked), \
            patch.object(PM, "run_json", fake_run_json):
        PM._ACCOUNT_WORDS.clear()
        PM.set_account_words(["monitors"])
        try:
            PM.build(now, str(tmp), str(site))
        except SystemExit:
            raised = True
        finally:
            PM._ACCOUNT_WORDS.clear()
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
        PM._ACCOUNT_WORDS.clear()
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
        PM._ACCOUNT_WORDS.clear()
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


def t_every_forbidden_kind_is_scrubbed():
    test_each_kind()


def t_ordinary_text_is_kept():
    test_no_false_alarms()


def t_a_page_with_a_leak_is_withheld():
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
    t_every_forbidden_kind_is_scrubbed()
    t_ordinary_text_is_kept()
    t_pages_show_allowlisted_fields_only()
    t_fleet_is_augurs_card()
    t_code_is_the_treemap()
    t_solo_reads_the_run_each_machine_runs()
    t_a_page_with_a_leak_is_withheld()
    t_unreadable_source_reads_could_not_look()
    t_pages_refresh_and_go_stale()
    t_crawlers_are_asked_to_stay_out()
    t_published_means_read_back()
    t_the_untracked_filter_must_load()
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
