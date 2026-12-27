#!/usr/bin/env python3
"""selftest_idle_upkeep_cadence.py — acceptance checks for RIMMANDRAKE_CUT_IDLE_UPKEEP_CPU_TICKS_RECOMPUTE_UNCHANGED_FACTS.

Verifies all three cadence rulings from 2026-12-07 plus the idle-tick gather skip:
  1. Maturation tick skips gather() on a second pass when all mods are quiet and no commit,
     ledger file, control store revision, run record, live mod unit, or pause expiry changed;
     and recomputes immediately when any one of those inputs changes.
  2. Maturation tick (when a full pass changes state) and control acts request a non-blocking
     rm-maturation-page.service build without launching maturation_now.py inside the tick's cgroup.
  3. rm-codebase-now.timer runs once a day, codebase_now.STALE_S is over one day, and
     deadman_check.moved() raises rm-codebase-now.timer max_age=1h above one day.
  4. rm-maturation-page.timer falls back to OnUnitInactiveSec=15min, owner_queue.VIEW_FRESH_S
     matches the new cadence, and deadman_check.moved() raises 5m/30m promises to >= 45m while
     leaving longer limits (1h, 6h) untouched.

Runs offline in isolated temp directories; leaves the repo ledger untouched.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
SYSTEMD = os.path.join(UTILS, "systemd")

TMP = tempfile.mkdtemp(prefix="idle_upkeep_cadence_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "disp")
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "mstate")
os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(TMP, "list_disp")
os.environ["RM_REFUSAL_DIR"] = os.path.join(TMP, "refusals")
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(TMP, "ops")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(TMP, "wb")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ["RM_OWNER_HOLD_FILE"] = os.path.join(TMP, "mod_owner_hold.json")
os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "control.sqlite")
os.environ["RM_CONTROL_MODS"] = "Alpha"
os.environ["MATURATION_NOW_OUT"] = os.path.join(TMP, "page")
os.environ["RM_STAGE_LAND"] = "1"
for _sub in ("disp", "mstate", "list_disp", "refusals", "ops", "wb", "page"):
    os.makedirs(os.path.join(TMP, _sub), exist_ok=True)

for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import codebase_now as CN         # noqa: E402
import control as CTL           # noqa: E402
import deadman_check as DM      # noqa: E402
import detached_helper as DH    # noqa: E402
import live_line as LL          # noqa: E402
import machine_line as MLN      # noqa: E402
import maturation_dispatch as MD  # noqa: E402
import owner_queue as OQ        # noqa: E402
import pipeline_pause as PP     # noqa: E402

NOW = 1796700000.0
FAILS, SEEN = [], []


def ok(name, cond, why=""):
    SEEN.append(name)
    print("%s  %s%s" % ("ok   " if cond else "FAIL ", name, "" if cond else ": %s" % (why,)))
    if not cond:
        FAILS.append(name)
    return cond


def _sh(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def _make_repo(name):
    root = os.path.join(TMP, name)
    os.makedirs(os.path.join(root, "infrastructure", "state", "ledger", "events"), exist_ok=True)
    os.makedirs(os.path.join(root, "design", "concepts"), exist_ok=True)
    with open(os.path.join(root, "infrastructure", "state", "ledger", "events", "BENCH.jsonl"), "w", encoding="utf-8") as f:
        f.write('{"event":"note","id":"TEST_1","ts":"2026-12-07T00:00:00Z"}\n')
    with open(os.path.join(root, "README.md"), "w", encoding="utf-8") as f:
        f.write("seed\n")
    _sh(root, "init", "-q", "-b", "main")
    _sh(root, "add", "-A")
    _sh(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "seed")
    return root


def _reset_mstate(tag):
    d = os.path.join(TMP, "mstate_" + tag)
    os.makedirs(d, exist_ok=True)
    os.environ["RM_MATURATION_DISPATCH_DIR"] = d
    db = os.path.join(TMP, "control_" + tag + ".sqlite")
    if os.path.exists(db):
        os.remove(db)
    os.environ["RM_CONTROL_DB"] = db
    CTL.init(db)
    with open(os.environ["RM_OWNER_HOLD_FILE"], "w", encoding="utf-8") as f:
        json.dump({"holds": []}, f)
    return d


def _tick_with_spy(root, cfg, fx, now, gather_calls, facts_body=None):
    real_gather = MD.gather

    def spy_gather(r, c, live=True):
        gather_calls.append(1)
        if facts_body is not None:
            return facts_body()
        return {"Alpha": {"mod": "Alpha", "stage": "offline_build", "live_units": []}}

    MD.gather = spy_gather
    try:
        return MD.tick(root, cfg, True, fx=fx, now=now)
    finally:
        MD.gather = real_gather


def _base_fx(page_calls, live_units_fn=None):
    return {
        "autonomy": False,
        "account": lambda: (True, "ok"),
        "releases": lambda: {},
        "pins": lambda: {},
        "build_provider": "claude",
        "steward_provider": "claude",
        "drain": lambda now: None,
        "code": lambda: "deadbeef1234",
        "sync_clone": lambda: {"ok": True},
        "clone": lambda: (0, 0),
        "clone_head": lambda: None,
        "pipe_off_end": lambda now: ([], None),
        "convergence": lambda root, rd: None,
        "hands": {"events": lambda: [], "known": set, "lane_units": set},
        "live_mod_units": live_units_fn or (lambda: []),
        "machine_load": lambda: MLN.read_local(getloadavg=lambda: (1.0, 1.0, 1.0)),     # a test's own load
        "page_trigger": lambda: (page_calls.append(1), "page build started")[1],
    }


def t_second_idle_tick_skips_gather():
    d = _reset_mstate("skip")
    root = _make_repo("repo_skip")
    CTL.switch("mod:Alpha", True, "held for idle test")
    gather_calls, page_calls = [], []
    fx = _base_fx(page_calls)
    cfg = {"enabled": True, "advancing": ["Alpha"]}

    rd1 = _tick_with_spy(root, cfg, fx, NOW, gather_calls)
    ok("first idle tick runs gather once", len(gather_calls) == 1 and not rd1.get("skipped_gather"),
       {"gather_calls": len(gather_calls), "skipped": rd1.get("skipped_gather")})

    rd2 = _tick_with_spy(root, cfg, fx, NOW + 60, gather_calls)
    ok("second tick on unchanged quiet state skips gather",
       len(gather_calls) == 1 and rd2.get("skipped_gather") is True,
       {"gather_calls": len(gather_calls), "skipped": rd2.get("skipped_gather")})
    ok("skipped tick refreshes reading.json timestamp and keeps mod decisions",
       rd2.get("at") == NOW + 60 and (rd2.get("mods") or {}).get("Alpha", {}).get("decision") == "owner_hold",
       {"at": rd2.get("at"), "alpha": (rd2.get("mods") or {}).get("Alpha")})
    ticks = open(os.path.join(d, "ticks.jsonl"), encoding="utf-8").read().splitlines()
    ok("skipped tick still appends ticks.jsonl heartbeat", len(ticks) == 2, len(ticks))


def t_idle_tick_recomputes_on_each_change_source():
    _reset_mstate("changes")
    root = _make_repo("repo_changes")
    CTL.switch("mod:Alpha", True, "held for change test")
    gather_calls, page_calls = [], []
    live_box = [[]]
    fx = _base_fx(page_calls, live_units_fn=lambda: list(live_box[0]))
    cfg = {"enabled": True, "advancing": ["Alpha"]}

    t = NOW
    _tick_with_spy(root, cfg, fx, t, gather_calls)
    _tick_with_spy(root, cfg, fx, t + 60, gather_calls)
    ok("baseline: unchanged second tick stays at 1 gather", len(gather_calls) == 1, len(gather_calls))

    # 1. New commit changes HEAD
    with open(os.path.join(root, "README.md"), "a", encoding="utf-8") as f:
        f.write("commit2\n")
    _sh(root, "add", "README.md")
    _sh(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "change")
    t += 120
    rd = _tick_with_spy(root, cfg, fx, t, gather_calls)
    ok("new commit forces recompute", len(gather_calls) == 2 and not rd.get("skipped_gather"),
       {"gather_calls": len(gather_calls), "skipped": rd.get("skipped_gather")})

    # 2. New ledger line forces recompute
    with open(os.path.join(root, "infrastructure", "state", "ledger", "events", "BENCH.jsonl"), "a", encoding="utf-8") as f:
        f.write('{"event":"note","id":"TEST_2","ts":"2026-12-07T00:05:00Z"}\n')
    t += 60
    rd = _tick_with_spy(root, cfg, fx, t, gather_calls)
    ok("new ledger line forces recompute", len(gather_calls) == 3 and not rd.get("skipped_gather"),
       {"gather_calls": len(gather_calls), "skipped": rd.get("skipped_gather")})

    # 3. Control store revision bump forces recompute
    CTL.switch("mod:Alpha", True, "updated reason bumps rev")
    t += 60
    rd = _tick_with_spy(root, cfg, fx, t, gather_calls)
    ok("control store revision bump forces recompute", len(gather_calls) == 4 and not rd.get("skipped_gather"),
       {"gather_calls": len(gather_calls), "skipped": rd.get("skipped_gather")})

    # 4. Run record write (run end) forces recompute
    DH.write_record({"unit": "rm-detached-bench-alpha-1", "item": "ALPHA_1", "ended_at": t + 10})
    t += 60
    rd = _tick_with_spy(root, cfg, fx, t, gather_calls)
    ok("run record change forces recompute", len(gather_calls) == 5 and not rd.get("skipped_gather"),
       {"gather_calls": len(gather_calls), "skipped": rd.get("skipped_gather")})

    # 5. Live mod systemd unit forces recompute
    live_box[0] = ["rm-detached-bench-alpha-2.service"]
    t += 60
    rd = _tick_with_spy(root, cfg, fx, t, gather_calls)
    ok("live mod run forces recompute", len(gather_calls) == 6 and not rd.get("skipped_gather"),
       {"gather_calls": len(gather_calls), "skipped": rd.get("skipped_gather")})

    # 6. Once live run ends and nothing else changes, tick skips again after one fresh pass
    live_box[0] = []
    t += 60
    _tick_with_spy(root, cfg, fx, t, gather_calls)
    t += 60
    rd = _tick_with_spy(root, cfg, fx, t, gather_calls)
    ok("after live run clears, second unchanged tick skips gather again",
       len(gather_calls) == 7 and rd.get("skipped_gather") is True,
       {"gather_calls": len(gather_calls), "skipped": rd.get("skipped_gather")})

    # 7. Pause with an expiring --until forces recompute when now passes until
    PP.pause("all", "brief pause", "BENCH", until=t + 30, now=t)
    t += 10
    _tick_with_spy(root, cfg, fx, t, gather_calls)      # pause active (gather 8)
    t += 40                                      # now > until
    rd = _tick_with_spy(root, cfg, fx, t, gather_calls)  # pause expires -> must recompute (gather 9)
    ok("expired pause forces recompute", len(gather_calls) == 9 and not rd.get("skipped_gather"),
       {"gather_calls": len(gather_calls), "skipped": rd.get("skipped_gather")})


def t_non_quiet_decision_never_skips():
    _reset_mstate("nonquiet")
    root = _make_repo("repo_nonquiet")
    # Alpha is NOT held: account hold is time-sensitive so the tick must keep checking
    gather_calls, page_calls = [], []
    fx = _base_fx(page_calls)
    fx["account"] = lambda: (False, "account weekly cap")
    cfg = {"enabled": True, "advancing": ["Alpha"]}
    facts_body = lambda: {"Alpha": {"mod": "Alpha", "stage": "offline_build", "owed": "build", "live_units": []}}

    _tick_with_spy(root, cfg, fx, NOW, gather_calls, facts_body=facts_body)
    rd2 = _tick_with_spy(root, cfg, fx, NOW + 60, gather_calls, facts_body=facts_body)
    ok("non-quiet decision (account_hold) never skips gather",
       len(gather_calls) == 2 and not rd2.get("skipped_gather"),
       {"gather_calls": len(gather_calls), "skipped": rd2.get("skipped_gather"),
        "decision": (rd2.get("mods") or {}).get("Alpha", {}).get("decision")})


def t_tick_and_control_trigger_page_on_change():
    _reset_mstate("page_trigger")
    root = _make_repo("repo_page")
    CTL.switch("mod:Alpha", True, "held for page trigger test")
    gather_calls, page_calls = [], []
    fx = _base_fx(page_calls)
    cfg = {"enabled": True, "advancing": ["Alpha"]}

    _tick_with_spy(root, cfg, fx, NOW, gather_calls)
    ok("initial tick triggers page build once", len(page_calls) == 1, page_calls)
    _tick_with_spy(root, cfg, fx, NOW + 60, gather_calls)
    ok("unchanged skipped tick does not trigger page build", len(page_calls) == 1, page_calls)

    # New commit that does NOT change any mod decision/state should not trigger page build
    with open(os.path.join(root, "README.md"), "a", encoding="utf-8") as f:
        f.write("unrelated\n")
    _sh(root, "add", "README.md")
    _sh(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "unrelated")
    _tick_with_spy(root, cfg, fx, NOW + 120, gather_calls)
    ok("full tick whose decisions did not change does not trigger page build", len(page_calls) == 1, page_calls)

    # Lifting hold changes decision -> triggers page build
    CTL.switch("mod:Alpha", False, "resume alpha")
    fx["account"] = lambda: (False, "account cap")
    _tick_with_spy(root, cfg, fx, NOW + 180, gather_calls)
    ok("tick whose decision changed triggers page build", len(page_calls) == 2, page_calls)

    # control.page_now() calls systemctl start --no-block on the configured page unit
    seen_ctl = []
    real_sc = CTL._systemctl
    old_pu = os.environ.get("RM_CONTROL_PAGE_UNIT")
    os.environ["RM_CONTROL_PAGE_UNIT"] = "rm-maturation-page.service"
    try:
        CTL._systemctl = lambda argv, timeout=5: (seen_ctl.append(list(argv)), (0, ""))[1]
        has_page_now = hasattr(CTL, "page_now")
        res = CTL.page_now() if has_page_now else None
    finally:
        CTL._systemctl = real_sc
        if old_pu is None:
            os.environ.pop("RM_CONTROL_PAGE_UNIT", None)
        else:
            os.environ["RM_CONTROL_PAGE_UNIT"] = old_pu
    ok("control.page_now requests non-blocking rm-maturation-page.service start",
       has_page_now and seen_ctl == [["start", "--no-block", "rm-maturation-page.service"]] and bool(res),
       {"has": has_page_now, "seen": seen_ctl, "res": res})


def t_page_trigger_ignores_a_game_lock_clock():
    """The page builds on a change of what the tick decided, not on the minutes a game lock has been held: the `why` of
    a mod waiting on a busy game reads "HELD by BENCH since 23:39 PST (121 min)", whose count grew each tick and so
    started a 33 s page build every minute (measured 2026-12-13 1:00 to 1:43 AM PST: 45 builds in an hour, 0.47 CPU)."""
    held = ("no game is free: ArchBig: HELD by BENCH since 23:39 PST (%d min), for: a visit [holder process pid 7 alive]; "
            "ArchSmall: HELD by BENCH since 00:48 PST (%d min), for: a rehearsal")

    def rd(a, b, decision="wait"):
        return {"enabled": True, "mods": {"Alpha": {"stage": 6, "decision": decision, "why": held % (a, b)}}}

    ok("a game lock held one minute longer leaves the page trigger's sig unchanged",
       MD._reading_change_sig(rd(121, 52)) == MD._reading_change_sig(rd(122, 53)),
       {"a": MD._reading_change_sig(rd(121, 52)), "b": MD._reading_change_sig(rd(122, 53))})
    # the same cause in two more texts of a `why`/`status`: a closed machine's live load figure and a run's age
    closed = "pinned machine Archmagi is closed: Archmagi: %s per CPU (load %s, 14 CPUs) is at or over the machine's line of 17.5 (1.25 per core)"
    gone = "a run ended %d s ago; in-game visit 1 is read 180 s after the end"
    sig = lambda why, status=None: MD._reading_change_sig({"mods": {"Alpha": {"decision": "wait", "why": why, "status": status or why}}})
    ok("a machine load figure read again leaves the page trigger's sig unchanged",
       sig(closed % ("1.31", "18.35")) == sig(closed % ("1.60", "22.47")), sig(closed % ("1.31", "18.35")))
    ok("a run's age in seconds leaves the page trigger's sig unchanged", sig(gone % 65) == sig(gone % 151), sig(gone % 65))
    ok("a closed machine that opens still changes the page trigger's sig",
       sig(closed % ("1.31", "18.35")) != sig("no free Claude slots"))
    ok("a changed decision still changes the page trigger's sig",
       MD._reading_change_sig(rd(121, 52)) != MD._reading_change_sig(rd(121, 52, "launch")))
    ok("a different game lock holder still changes the page trigger's sig",
       MD._reading_change_sig(rd(121, 52)) != MD._reading_change_sig(
           {"enabled": True, "mods": {"Alpha": {"stage": 6, "decision": "wait",
                                                "why": (held % (121, 52)).replace("BENCH", "OTHER")}}}))


def t_codebase_now_daily_cadence_and_promises():
    section = None
    triggers = []
    with open(os.path.join(SYSTEMD, "rm-codebase-now.timer"), encoding="utf-8") as timer:
        for line in timer:
            line = line.strip()
            if line.startswith("[") and line.endswith("]"):
                section = line
            key, sep, value = line.partition("=")
            if section == "[Timer]" and sep and key.strip().startswith("On"):
                triggers.append((key.strip(), value.strip()))

    daily = False
    if len(triggers) == 1:
        key, value = triggers[0]
        if key == "OnCalendar":
            daily = value == "daily" or bool(re.fullmatch(
                r"\*-\*-\* +(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d", value))
        elif key in ("OnUnitActiveSec", "OnUnitInactiveSec"):
            daily = value in ("24h", "1d")
    ok("rm-codebase-now.timer has one daily trigger", daily, triggers)
    ok("codebase_now.STALE_S is over one day (> 86400 s)", CN.STALE_S > 86400, CN.STALE_S)
    old_line = "unit=rm-codebase-now.timer reading=/mnt/d/ClaudeWork/rimmandrake/conductor/CODEBASE_NOW.html max_age=1h"
    moved_line = DM.moved(old_line)
    parsed = LL.parse(moved_line)
    ok("deadman_check.moved raises rm-codebase-now.timer max_age=1h over one day",
       parsed["max_age_s"] > 86400, {"moved": moved_line, "max_age_s": parsed["max_age_s"]})


def t_maturation_page_15min_cadence_and_promises():
    tmr_lines = [ln.strip() for ln in open(os.path.join(SYSTEMD, "rm-maturation-page.timer"), encoding="utf-8")
                 if ln.strip() and not ln.strip().startswith("#")]
    tmr = "\n".join(tmr_lines)
    ok("rm-maturation-page.timer uses OnUnitInactiveSec=15min",
       "OnUnitInactiveSec=15min" in tmr and "OnUnitInactiveSec=60s" not in tmr, tmr)
    ok("owner_queue.VIEW_FRESH_S fits 15min fallback (>= 1800 s)", OQ.VIEW_FRESH_S >= 1800, OQ.VIEW_FRESH_S)
    v_line = DM.moved("unit=rm-maturation-page.timer reading=/mnt/d/ClaudeWork/rimmandrake/dispatcher/owner_view/view.json max_age=5m")
    m_line = DM.moved("unit=rm-maturation-page.timer reading=/mnt/d/ClaudeWork/rimmandrake/conductor/MATURATION_NOW.md max_age=30m")
    h_line = DM.moved("unit=rm-maturation-page.timer reading=/mnt/d/ClaudeWork/rimmandrake/conductor/MATURATION_NOW.md max_age=1h")
    ok("deadman_check.moved raises maturation-page 5m and 30m promises to >= 45m and preserves 1h",
       LL.parse(v_line)["max_age_s"] >= 2700 and LL.parse(m_line)["max_age_s"] >= 2700 and LL.parse(h_line)["max_age_s"] == 3600,
       {"view": v_line, "md": m_line, "hour": h_line})

    long_line = DM.moved(
        "unit=rm-maturation-page.timer reading=/mnt/d/ClaudeWork/rimmandrake/conductor/MATURATION_NOW.md max_age=6h")
    ok("deadman_check.moved preserves the maturation-page 6h promise",
       LL.parse(long_line)["max_age_s"] == 21600, long_line)


def t_stopped_count_makes_a_full_pass_every_ten_minutes():
    """a_stopped_count_makes_a_full_pass_at_most_every_ten_minutes: with the count of mods at once at 0 nothing can
    start, so a landing, a ledger line or another run's live unit buys no full pass inside STOPPED_FULL_EVERY_S; an act
    on the control store does at once, and a count over 0 leaves the tick as it was."""
    _reset_mstate("stopped")
    root = _make_repo("repo_stopped")
    gather_calls, page_calls = [], []
    fx = dict(_base_fx(page_calls, lambda: ["rm-detached-other.service"]), mods_at_once=0)
    cfg = {"enabled": True, "advancing": ["Alpha"]}
    facts = lambda: {"Alpha": {"mod": "Alpha", "stage": "offline_build", "owed": "build", "live_units": []}}

    def step(at):
        with open(os.path.join(root, "README.md"), "a", encoding="utf-8") as f:     # a landing before each tick
            f.write("x\n")
        _sh(root, "add", "README.md")
        _sh(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "landing")
        return _tick_with_spy(root, cfg, fx, at, gather_calls, facts_body=facts)

    rd1 = step(NOW)
    ok("stopped count: the first tick is a full pass", len(gather_calls) == 1 and not rd1.get("skipped_gather"), gather_calls)
    rd2 = step(NOW + 60)
    ok("stopped count: a landing and a live unit of other work buy no full pass", len(gather_calls) == 1
       and rd2.get("skipped_gather") is True and rd2["at"] == NOW + 60, (len(gather_calls), rd2.get("skipped_gather")))
    before_due = step(NOW + 599)
    ok("stopped count: no full pass just before ten minutes",
       len(gather_calls) == 1 and before_due.get("skipped_gather") is True, len(gather_calls))
    due = step(NOW + 600)
    ok("stopped count: a full pass comes at ten minutes",
       len(gather_calls) == 2 and not due.get("skipped_gather"), len(gather_calls))
    ok("stopped count: no pass asks for a page build; the page timer builds it", not page_calls, page_calls)
    CTL.switch("mod:Alpha", True, "an act on the store")
    step(NOW + 660)
    ok("stopped count: an act on the control store buys a full pass at once", len(gather_calls) == 3, len(gather_calls))
    PP.pause(None, "brief stopped-count pause", "BENCH", until=NOW + 810, now=NOW + 720)
    step(NOW + 720)
    active = step(NOW + 780)
    ok("stopped count: an unchanged active pause allows a skipped pass",
       len(gather_calls) == 4 and active.get("skipped_gather") is True, len(gather_calls))
    expired = step(NOW + 840)
    ok("stopped count: a due pause buys a full pass before the next periodic pass",
       len(gather_calls) == 5 and not expired.get("skipped_gather"), len(gather_calls))

    fx["mods_at_once"] = 1
    CTL.switch("mod:Alpha", False, "lifted")
    step(NOW + 900)
    step(NOW + 960)
    ok("a count over 0 keeps the pass of every tick", len(gather_calls) == 7, len(gather_calls))


def _ledger_digest():
    h = hashlib.sha256()
    d = os.path.join(REPO, "infrastructure", "state", "ledger", "events")
    for nm in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        p = os.path.join(d, nm)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                h.update(nm.encode() + b"\0" + f.read())
    return h.hexdigest()


def main():
    before = _ledger_digest()
    try:
        t_second_idle_tick_skips_gather()
        t_idle_tick_recomputes_on_each_change_source()
        t_non_quiet_decision_never_skips()
        t_tick_and_control_trigger_page_on_change()
        t_page_trigger_ignores_a_game_lock_clock()
        t_stopped_count_makes_a_full_pass_every_ten_minutes()
        t_codebase_now_daily_cadence_and_promises()
        t_maturation_page_15min_cadence_and_promises()
        ok("the run left infrastructure/state/ledger/events/ unchanged", _ledger_digest() == before)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("%d of %d checks failed" % (len(FAILS), len(SEEN)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
