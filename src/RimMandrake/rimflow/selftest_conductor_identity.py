#!/usr/bin/env python3
"""selftest_conductor_identity.py — the BENCH tile wakes as the v3 Conductor (V3_ROLES_BUILD_EIGHT_CHAIRS_ONE_TABLE).

Owner, 2026-10-28 ~17:20 PDT: "Please build all the components of the v3 system at this time. ... I need to know we
can proceed with a real trial tonight." Design of record: design/RimMandrake/dispatcher_design_2026-10-26.md (Conductor row:
absorbs Bench; quick mode / session mode; session-only helpers; the one voice to him) and
src/RimMandrake/rimflow/roles/conductor.md. Tonight's path (delegated, v3 build): the BENCH tile stays seat BENCH
(the ledger has no CONDUCTOR seat) and wakes with the Conductor identity. Since CONDUCTOR_RCNAME_RENAME_DISPATCHER_ALIAS
(owner 2026-10-29: "So it's called bench again instead of conductor.") its session is launched and shown as CONDUCTOR,
and every matcher also accepts the pre-rename "AGENT BENCH" (dispatcher_schedule seats.BENCH.session_aliases).
Covered, all on files and in memory (nothing launched, nothing written):
  identity    infrastructure/agents/CONDUCTOR.md exists and is the whole identity (item
              RIMMANDRAKE_REWRITE_CONDUCTOR_IDENTITY_AND_SPLIT_ROLE_FILE_INTO_CARDS): the single voice to him, reply
              first, progress to an observed outcome, design with him, his acts and holds, the three kinds of
              record, numbers never from memory, the cards; the goals file and the log live in their cards
  folded      the workshop identity file (agents/BENCH.md) is gone, folded into CONDUCTOR.md (SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP)
  ready       `rimflow seat ready` as BENCH says "CONDUCTOR is ready [seat BENCH]", both write seat CONDUCTOR on disk (key BENCH),
              and handoff.py reads the seat KEY back out of either form (CONDUCTOR_NAME_RENAME_BENCH_STEPS_ASIDE)
  injection   the SessionStart hook injects CONDUCTOR.md, once, for a BENCH role; titles say CONDUCTOR
  helper      a launched run (RM_ROLE_UNIT set: detached helper or Dispatcher role run) gets no seat identity file and
              no doctrine delta at SessionStart, and its start does not advance the seat's whats_new marker; the
              Conductor window (no RM_ROLE_UNIT) still gets CONDUCTOR.md (RIMMANDRAKE_STRIP_CONDUCTOR_IDENTITY_HELPERS_TOLD_DELEGATE)
  tile        the WT tile is named CONDUCTOR (profile + tabTitle + launch_fleet.ps1), --name/--remote-control CONDUCTOR
  wake        the BENCH tile's first prompt runs seat_restart.py wake once, orders no status report, is shell-safe
  report      a headless quick check has one place to report: the scheduled-check card names the Conductor log
  window      the Dispatcher's BENCH names are CONDUCTOR + alias AGENT BENCH; the role hold matches neither
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
import install_wt_seat_profiles as W  # noqa: E402

FAILS = []
CONDUCTOR = os.path.join(ROOT, "infrastructure", "agents", "CONDUCTOR.md")
BENCH = os.path.join(ROOT, "infrastructure", "agents", "BENCH.md")
ROLE = os.path.join(ROOT, "src", "RimMandrake", "rimflow", "roles", "conductor.md")
CARDS = os.path.join(ROOT, "src", "RimMandrake", "rimflow", "roles", "conductor_cards")
SCHED = os.path.join(HERE, "fixtures/settings/rimflow/dispatcher_schedule.json")
SAFE = re.compile(r"[A-Za-z0-9 .,:/_\-]+")
LOG = r"D:\ClaudeWork\rimmandrake\conductor\log.md"


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def read(p):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


ROLE = os.path.join(ROOT, "src", "RimMandrake", "rimflow", "roles", "conductor.md")


def test_identity():
    # CONDUCTOR.md is the whole identity; the role file is an index of the cards (owner's card 2026-12-04)
    check(bool(read(CONDUCTOR)), "CONDUCTOR.md exists")
    low = " ".join(read(CONDUCTOR).lower().split())   # prose wraps: match across line breaks
    # "him"/"his" became "the user" (the user's ruling, 2026-12-06): the probes on those rules are regexes that take both
    E = re.escape
    for needle, what in ((r"the only voice to (him|the user)", "the single voice to the user"),
                         (r"the first line of each reply answers (his|the user's) message", "the reply-first rule"),
                         (E("progress through to an observed outcome"), "progress to an observed outcome"),
                         (r"you and (he|the user) do the divergent part of design", "design with the user"),
                         (r"(his|the user's) acts", "the user's acts"),
                         (r"every hold and stop of (his|the user's)", "the user's holds and stops"),
                         (r"(his|the user's) current instruction, before any general authority",
                          "the user's current instruction first"),
                         (E("with no `--per-ruling`"), "a delegated call takes no ruling flag"),
                         (E("never a number from memory"), "numbers never from memory"),
                         (E("src/rimmandrake/rimflow/roles/conductor_cards/"), "the cards")):
        check(re.search(needle, low) is not None, "CONDUCTOR.md states %s" % what)
    for bad in ("report and wait", "wait for him", "nominal", "interactive mode", "v3", "never done in-window"):
        check(bad not in low, "CONDUCTOR.md no longer says %r" % bad)
    goals = " ".join(read(os.path.join(CARDS, "pipeline.md")).lower().split())
    check("infrastructure/state/conductor_goals.md" in goals, "the pipeline card names the goals file")


def test_pointer():
    check(not os.path.exists(BENCH), "BENCH.md is gone, folded into CONDUCTOR.md")


def test_wake():
    p = W.WAKE_PROMPT.get("BENCH", "")
    check(p.lower().startswith("wake"), "BENCH wake prompt opens with wake")
    check("seat_restart.py wake --seat CONDUCTOR once" in p, "BENCH wake prompt runs the wake of seat_restart.py once")
    check("Write no status report" in p and "report in a few lines" not in p and "v3" not in p,
          "BENCH wake prompt orders no status report")
    check("next --seat" not in p, "BENCH wake prompt does not pull the queue")
    check(SAFE.fullmatch(p) is not None, "BENCH wake prompt is shell/JSON-safe")


def test_report():
    check(LOG in read(os.path.join(CARDS, "scheduled_check.md")),
          "the scheduled-check card names the Conductor log as the quick check's report")


def test_window():
    with open(SCHED, encoding="utf-8") as f:
        sch = json.load(f)
    sys.path.insert(0, HERE)
    import session_match as SM
    bench = sch["seats"]["BENCH"]
    check(W.session_name_for("BENCH") == "CONDUCTOR" == bench["session_name"],
          "the tile's --name and the Dispatcher's BENCH session_name are both CONDUCTOR")
    check(SM.names_of(bench) == ["CONDUCTOR", "AGENT BENCH"] and SM.seat_names("BENCH") == ["CONDUCTOR", "AGENT BENCH"],
          "seat BENCH answers to CONDUCTOR, then the pre-rename alias AGENT BENCH")
    check(SM.seat_names("FOUNDRY") == ["AGENT FOUNDRY"], "FOUNDRY keeps its one name")
    role = [r for r in sch["roles"] if r.get("name") == "Conductor"][0]
    check(role.get("enabled") is True and role.get("seat") == "BENCH", "the Conductor role is enabled, as seat BENCH")
    # the quick-check hold keys on window_name: it must NOT match any name of the BENCH tile, or no scheduled check
    # would ever run while the tile is open (nothing else prompts the window at 08:00/20:00)
    hold = role.get("window_name")
    for seat, cfg in sch["seats"].items():
        for n in SM.names_of(cfg):
            check(not SM.name_matches(n, hold) and not SM.name_matches(n + " \u25b6 ITEM_X", hold)
                  and not SM.name_matches(hold, SM.names_of(cfg)),
                  "the quick-check hold %r does not fire on seat %s's window %r" % (hold, seat, n))
    sys.path.insert(0, HERE)
    import role_launch as RL
    # token_aware since the owner's 2026-10-31 ruling ("Conductor accesses everything"), so its launch reads a reading
    reading = {"runway": 3.0, "runway_m": "MEASURED", "week_left": 40.0, "week_left_m": "MEASURED", "at": "t"}
    m = RL.prompt(role, "quick", "20:00", reading, 0, 0, 0, "u")
    check("then stop" in m and role["instructions"] in m and role["instructions"].endswith("conductor_cards/scheduled_check.md"),
          "a headless quick launch reads the scheduled-check card and stops")


CLI = os.path.join(HERE, "cli.py")


def _ready(seat):
    """-> (rc, stdout, [seat of each event written]) for `rimflow seat ready` on a throwaway ledger."""
    d = tempfile.mkdtemp(prefix="rf_conductor_")
    try:
        e = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID")}
        e.update(RIMFLOW_LEDGER=os.path.join(d, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(d, "items"),
                 RIMFLOW_PROBE="no-reading", RIMFLOW_SEAT=seat)
        p = subprocess.run([sys.executable, CLI, "seat", "ready"], env=e, capture_output=True, text=True,
                           timeout=60)
        seats = []
        for dp, _, fs in os.walk(d):
            for f in fs:
                if f.endswith(".jsonl"):
                    for line in open(os.path.join(dp, f), encoding="utf-8"):
                        if line.strip():
                            ev = json.loads(line)
                            if ev.get("event") == "seat":
                                seats.append(ev.get("seat"))
        return p.returncode, p.stdout, seats
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_ready():
    rc, out, seats = _ready("BENCH")
    check(rc == 0 and out.startswith("CONDUCTOR is ready [seat BENCH]"), "seat ready as BENCH says Conductor: %r" % out[:60])
    # step 2 of SEAT_BENCH_RENAME_WORD_OUTLIVED_ITS_WORKSHOP: the in-memory key stays BENCH, a new event on disk says CONDUCTOR
    check(seats == ["CONDUCTOR"], "seat ready as BENCH writes seat CONDUCTOR on disk, got %r" % seats)
    rc, out, seats = _ready("CONDUCTOR")
    check(rc == 0 and out.startswith("CONDUCTOR is ready [seat BENCH]") and seats == ["CONDUCTOR"],
          "CONDUCTOR is accepted and written as seat CONDUCTOR (%r, %r)" % (out[:40], seats))
    rc, out, _ = _ready("FOUNDRY")
    check(rc == 0 and out.startswith("FOUNDRY is ready") and "[seat" not in out, "FOUNDRY's line is unchanged")
    import handoff as H
    for line, want in (("CONDUCTOR is ready [seat BENCH]\n", "BENCH"), ("CONDUCTOR is ready\n", "BENCH"),
                       ("BENCH is ready\n", "BENCH"), ("FOUNDRY is ready (x)\n", "FOUNDRY"), ("nope", None)):
        check(H.seat_from_ready(line) == want, "handoff reads %r as %r" % (line.strip(), want))


def _hook():
    spec = importlib.util.spec_from_file_location(
        "set_session_title", os.path.join(ROOT, ".claude", "hooks", "set_session_title.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_injection():
    old = os.environ.get("CLAUDE_PROJECT_DIR")
    unit = os.environ.pop("RM_ROLE_UNIT", None)     # the Conductor window's view, even when a launched run tests
    os.environ["CLAUDE_PROJECT_DIR"] = ROOT
    try:
        H = _hook()
        body = H.read_identity("AGENT BENCH", "sid") or ""
        cond = read(CONDUCTOR).strip()
        check(body == cond, "the hook injects CONDUCTOR.md, once and alone, for a BENCH role")
        check(len(body) <= 2 * H.MAX_IDENTITY_BYTES, "the combined identity stays bounded")
        check(not H.read_identity("AGENT FOUNDRY", "sid") and not os.path.exists(os.path.join(ROOT, "infrastructure", "agents", "FOUNDRY.md")),
              "a FOUNDRY window gets no identity: the seat is retired and its file is gone")
        sw = subprocess.run(["bash", os.path.join(ROOT, "src", "RimMandrake", "Utils", "set_agent_window.sh"), "FOUNDRY"],
                            capture_output=True, text=True,     # no session id and a temp project: it records nothing real
                            env={**{k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_SESSION_ID"},
                                 "CLAUDE_PROJECT_DIR": tempfile.mkdtemp(prefix="sw-"), "AGENT_WINDOW_NO_COLOUR": "1"})
        check(sw.returncode == 2 and "FOUNDRY" not in sw.stderr.split("\n")[0], "set_agent_window.sh refuses the retired seat (%r)" % sw.stderr[:120])
        check(H.display_title("AGENT BENCH") == "CONDUCTOR", "the BENCH conversation title says CONDUCTOR")
        check(H.display_title("AGENT BENCH — x") == "CONDUCTOR — x", "a detail suffix survives the rename")
        check(H.display_title("AGENT FOUNDRY") == "AGENT FOUNDRY", "FOUNDRY's title is unchanged")
        check(H.seat_of("AGENT BENCH") == "BENCH", "the recorded role still keys seat BENCH")
        sys.path.insert(0, HERE)
        import session_match as SM
        import dispatcher as DP
        check(H.display_title("AGENT BENCH \u25b6 ITEM_X") == "CONDUCTOR \u25b6 ITEM_X", "the item suffix survives too")
        names = SM.seat_names("BENCH")
        for live in ("CONDUCTOR", "CONDUCTOR \u25b6 ITEM_X", "AGENT BENCH", "AGENT BENCH \u25b6 ITEM_X"):
            check(DP.find_session([{"name": live}], {"session_name": names[0], "session_aliases": names[1:]})
                  is not None, "dispatcher.find_session finds BENCH's window named %r" % live)
        for other in ("CONDUCTORX", "AGENT CONDUCTOR", "AGENT CONDUCTOR \u25b6 ITEM_X", "AGENT BENCHX"):
            check(DP.find_session([{"name": other}], {"session_name": names[0], "session_aliases": names[1:]})
                  is None, "dispatcher.find_session does not take %r for BENCH" % other)
        check(SM.name_matches("AGENT BENCH", "AGENT BENCH"), "plain seat name matches")
        check(SM.name_matches("AGENT BENCH \u25b6 ITEM_X", "AGENT BENCH"), "name + title suffix matches")
        check(not SM.name_matches("AGENT BENCHX", "AGENT BENCH"), "AGENT BENCHX does not match")
        check(not SM.name_matches("AGENT BENCH \u25b6", "AGENT BENCH"), "bare separator without item still needs the space")
        check(DP.find_session([{"name": "AGENT BENCH \u25b6 ITEM_X"}], {"session_name": "AGENT BENCH"}) is not None,
              "dispatcher.find_session finds the suffixed window")
        check(DP.find_session([{"name": "AGENT BENCHX"}], {"session_name": "AGENT BENCH"}) is None,
              "dispatcher.find_session rejects AGENT BENCHX")
        # the title the hook EMITS is the live session name: it must keep matching the schedule's names
        with open(SCHED, encoding="utf-8") as f:
            seats = json.load(f)["seats"]
        tmp = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(tmp, ".claude", "session_roles"))
            for seat in ("BENCH",):  # FOUNDRY retired 2026-11-02
                sid = "sid-" + seat.lower()
                with open(os.path.join(tmp, ".claude", "session_roles", sid), "w") as fh:
                    fh.write("AGENT " + seat)
                env = dict(os.environ, CLAUDE_PROJECT_DIR=tmp)
                r = subprocess.run([sys.executable, os.path.join(ROOT, ".claude", "hooks", "set_session_title.py")],
                                   input=json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": sid}),
                                   capture_output=True, text=True, env=env, timeout=60)
                st = json.loads(r.stdout)["hookSpecificOutput"]["sessionTitle"] if r.stdout.strip() else ""
                want = seats[seat]["session_name"]
                check(st == want or st.startswith(want + " "),
                      "hook sessionTitle for %s ('%s') is the schedule session_name '%s'" % (seat, st, want))
                check(SM.name_matches(st, SM.names_of(seats[seat])), "the Dispatcher matches the emitted %r" % st)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    finally:
        if unit is not None:
            os.environ["RM_ROLE_UNIT"] = unit
        if old is None:
            os.environ.pop("CLAUDE_PROJECT_DIR", None)
        else:
            os.environ["CLAUDE_PROJECT_DIR"] = old


def _session_start(env_extra, drop=()):
    """-> the additionalContext of one SessionStart hook run as seat BENCH, in a temp project holding a copy of
    infrastructure/agents (no whats_new.py there, so no delta: the delta is checked through read_delta)."""
    tmp = tempfile.mkdtemp(prefix="hs-")
    try:
        shutil.copytree(os.path.join(ROOT, "infrastructure", "agents"), os.path.join(tmp, "infrastructure", "agents"))
        os.makedirs(os.path.join(tmp, ".claude", "session_roles"))
        env = {k: v for k, v in os.environ.items() if k not in ("RM_ROLE_UNIT",) + tuple(drop)}
        env.update(CLAUDE_PROJECT_DIR=tmp, AGENT_SEAT="BENCH", **env_extra)
        r = subprocess.run([sys.executable, os.path.join(ROOT, ".claude", "hooks", "set_session_title.py")],
                           input=json.dumps({"hook_event_name": "SessionStart", "session_id": "probe-identity-0001",
                                             "source": "startup", "cwd": tmp}),
                           capture_output=True, text=True, env=env, timeout=60)
        check(r.returncode == 0, "SessionStart exited %d (stderr: %s)" % (r.returncode, r.stderr.strip()))
        if r.returncode:
            return ""
        out = json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else {}
        return out.get("additionalContext") or ""
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_helper_start():
    ctx = _session_start({"RM_ROLE_UNIT": "rm-detached-bench-probe-1"})
    check("# CONDUCTOR" not in ctx and "You are this session's seat" not in ctx,
          "a launched run (RM_ROLE_UNIT set) gets no seat identity file at SessionStart (%r)" % ctx[:80])
    ctx = _session_start({})
    check("# CONDUCTOR" in ctx, "the Conductor window (no RM_ROLE_UNIT) still gets CONDUCTOR.md at SessionStart")
    # the doctrine delta: a launched run never runs whats_new for the seat, so it neither sees nor consumes it
    old = {k: os.environ.get(k) for k in ("CLAUDE_PROJECT_DIR", "RM_ROLE_UNIT")}
    H = _hook()
    calls = []
    real = H.subprocess.run
    H.subprocess.run = lambda *a, **k: calls.append(a[0]) or real(["true"])
    try:
        os.environ["CLAUDE_PROJECT_DIR"] = ROOT
        os.environ["RM_ROLE_UNIT"] = "rm-detached-bench-probe-1"
        check(H.read_delta("AGENT BENCH") is None and not any("whats_new.py" in " ".join(c) for c in calls),
              "a launched run does not run whats_new --seat BENCH, so the seat's delta is not marked read")
        os.environ.pop("RM_ROLE_UNIT")
        H.read_delta("AGENT BENCH")
        check(any("whats_new.py" in " ".join(c) for c in calls), "the Conductor window still gathers its delta")
    finally:
        H.subprocess.run = real
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_tile():
    prof, _ = W.build("BENCH")
    check(prof["name"] == "CONDUCTOR" and prof["tabTitle"] == "CONDUCTOR", "the WT tile is named CONDUCTOR")
    check("--name 'CONDUCTOR'" in prof["commandline"] and "--remote-control 'CONDUCTOR'" in prof["commandline"],
          "the session --name and --remote-control name are CONDUCTOR (what the phone / claude.ai list shows)")
    check("AGENT BENCH" not in prof["commandline"] and "AGENT CONDUCTOR" not in prof["commandline"],
          "the BENCH launch line names neither AGENT BENCH nor the hold's AGENT CONDUCTOR")
    # FOUNDRY retired (owner by card 2026-11-02): the schedule has no FOUNDRY seat, so no tile is built for it
    check(prof["guid"] == W.seat_guid("BENCH"), "the profile guid still derives from the seat key (updates in place)")
    ps1 = read(os.path.join(ROOT, "src", "RimMandrake", "Utils", "launch_fleet.ps1"))
    check("BENCH     = 'CONDUCTOR'" in ps1, "launch_fleet.ps1 opens and waits for the CONDUCTOR tile")
    check("CONDUCTOR" in W.WAKE_PROMPT["BENCH"].split(":")[0], "the wake prompt names the window CONDUCTOR")


if __name__ == "__main__":
    for fn in (test_identity, test_pointer, test_wake, test_report, test_window, test_ready, test_injection,
               test_helper_start, test_tile):
        fn()
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    sys.exit(1 if FAILS else 0)
