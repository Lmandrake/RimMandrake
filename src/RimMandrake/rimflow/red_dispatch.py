#!/usr/bin/env python3
"""red_dispatch.py: hands each nightly red's fix item to ONE capped detached fixer. No model, no tokens of its own.

Item RIMMANDRAKE_ROUTE_NIGHTLY_REDS_RAISED_INTO_A_RETIRED_POOL. Measured 2026-11-15: the build cop (ops_watch, every 10 min
on rm-ops-reds.timer) files one SELFTEST_FIX_* / NIGHTLY_COP_FIX_* item per red root cause and raises it, but its fix step
was "first in relentless pool_order", and Relentless was retired 2026-11-13; no builder started or closed one since.

    python3 src/RimMandrake/rimflow/red_dispatch.py tick [--apply]     one pass; launches only with --apply
    python3 src/RimMandrake/rimflow/red_dispatch.py status             the last reading, one line per red item
    python3 src/RimMandrake/rimflow/red_dispatch.py clear ITEM --why "..."   the Conductor lifts a stop (one more try)
    python3 src/RimMandrake/rimflow/red_dispatch.py started [--hours 24]
            acceptance test (B): every red item this step launched on has a `start` by a builder (a detached unit's
            role_unit; never OWNER or the Conductor's window) within --hours of its alarm filing; exit 1 names the rest

Runs on rm-red-dispatch.timer (every 10 min, from the dispatch clone). Settings: red_dispatch.json beside this file.
Input: the build cop's OPEN NIGHTLY_RED alarms (ops_watch alarms.json: item and tests), the ledger (state, and its park by start_check), the
detached-run records (live units) and the night's output (each test's last status and its detail lines for the brief).
Per red item, in due order, one decision:
  closed | blocked | claimed   the item is done/dropped, parked (a block that holds or a dated wait ahead:
                start_check), or someone holds it (state doing, no run of ours)
  live          a detached run is live on the item: nothing
  role_live     a Dispatcher role run (an Operations alarm run) works the item: the Dispatcher's runs.json shows it
                running, and its record's `seen` (every alarm key it was launched on) or its item names this item.
                Nothing while it lives, no rerun. A registry that cannot be read reads blind; no registry is no role
                run (RIMMANDRAKE_CLAIM_ALARM_AT_ONCE_LANE_FIXED_IT_TWICE: a second fixer, 2026-11-30)
  bundle        a launching, live or restarting work bundle of this machine's store lists the item as a member: the
                bundle claims only its lead, so its other members read proposed; nothing while it lives, no rerun. A store
                that cannot be read reads blind (boundary a-red-that-a-live-work-bundle-holds-starts-no-fixer: three
                second fixers on one bundle's members, 2026-12-14)
  green         every test of the group passed on the last night: nothing (the build cop clears the alarm)
  attempted     this night's one attempt was made: nothing
  system_wait   the last try never started or died of a system cause: it spends no attempt; the next waits SYSTEM_WAIT_S
  stopped       an attempt since the item's last close ended on its own merits and the item is still open: nothing, ever, until `clear`; one Needs Conductor line in
                the Conductor log, once. There is no automatic reject-and-retry loop (the owner's condition, 2026-11-14).
  held          no mod has a passed Design Version yet (nightly_scope.py; owner by card 2026-11-15): no fixer at all
  in_build      a test of the group is in a mod whose own run (a build, a blind cycle, a visit; never a red fix) is live:
                the red is that run's work in progress. No fixer while it lives; one note on the run's item, once a run
                (item RIMMANDRAKE_SKIP_NIGHTLY_ON_MOD_IN_BUILD_TWO_FOUND_NOTHING). Unreadable run records: blind.
  night_cap | slots_full | account_hold | disabled   caps: max_launches_per_night, max_live, the Dispatcher's account pick
  rerun_green   before a launch, the tests run again (run_selftests.py --only) at this clone's HEAD, which must be
                origin/main; every test PASS closes the item with no model (`rimflow close --no-code`, seat BENCH,
                role_unit rm-red-dispatch.service). A red or unmeasured rerun goes on to launch. One rerun a tick
                (rerun_next); a refused close is not sent again: the next tick launches the fixer.
  launch        write the brief, detached_helper.py launch it (sonnet when the red selftest proves the fix, opus when an
                opus_if rule matches; that model's cap). The fixer's first step is `rimflow start <item> --seat BENCH`
                (RUNNER, this step's filing seat, may not `start`: model.RUNNER_VERBS).
Reading: <RM_DISPATCHER_STATE>/red_dispatch/reading.json (RM_RED_DISPATCH_DIR overrides). Selftest: selftest_red_dispatch.py.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
if __package__:
    from .settings_source import settings_path
else:
    from settings_source import settings_path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import failure_class as FC  # noqa: E402

ITEM = "RIMMANDRAKE_ROUTE_NIGHTLY_REDS_RAISED_INTO_A_RETIRED_POOL"
CFG_PATH = os.path.join(HERE, "red_dispatch.json")
_DEFAULT_CFG_PATH = CFG_PATH
_RED_SOURCE = "src/RimMandrake/rimflow/red_dispatch.json"
PREFIXES = ("SELFTEST_FIX_", "NIGHTLY_COP_FIX_")
ALARM_PREFIX = "NIGHTLY_RED:testing.red_"
CLOSED = ("done", "dropped", "superseded")
# after a try that did not count (it never started, or died of a system cause): the danger is a launch sent again every
# 10 min into the same refusal (the night of 2026-11-20, maturation_dispatch.REPAIR_LAUNCH_MOST)
# budget: danger=a launch is sent again every tick into the same refusal (the night of 2026-11-20); ends no work: a wait before
# budget: the next try
SYSTEM_WAIT_S = 3600
PAC = dt.timezone(dt.timedelta(hours=-8), "PST")
NIGHT_START_H = 3


def _load_json_file(path):
    with open(settings_path(path), encoding="utf-8") as f:
        return json.load(f)


def load_cfg(path=None):
    if path is not None:
        return _load_json_file(path)
    raw = _load_json_file(_DEFAULT_CFG_PATH)
    import control_settings as S
    out = S.overlay_step("holds-and-pauses", raw, source=_RED_SOURCE)
    return S.overlay_step("caps-and-limits", out, source=_RED_SOURCE)


def sdir():
    d = os.environ.get("RM_RED_DISPATCH_DIR")
    if not d:
        import doorbell
        d = os.path.join(doorbell.state_dir(), "red_dispatch")
    os.makedirs(d, exist_ok=True)
    return d


def _read(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(p, obj):
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def pac(t):
    return dt.datetime.fromtimestamp(t, PAC).strftime("%Y-%m-%d %I:%M %p %Z").replace(" 0", " ")


def night_of(t):
    """The night a moment belongs to: the Pacific date of the last 03:00 (the nightly sweep's start)."""
    return (dt.datetime.fromtimestamp(t, PAC) - dt.timedelta(hours=NIGHT_START_H)).date().isoformat()


def pick_model(cfg, tests, said):
    """-> (model, why). Sonnet unless an opus_if rule matches."""
    o = cfg.get("opus_if") or {}
    if len(tests) >= int(o.get("min_tests", 2)):
        return "opus", "%d tests share one first error line (a shared cause)" % len(tests)
    if o.get("said_regex") and re.search(o["said_regex"], said or ""):
        return "opus", "the error line matches %s" % o["said_regex"]
    hit = [t for t in tests if o.get("test_path_regex") and re.search(o["test_path_regex"], t)]
    if hit:
        return "opus", "%s lives in a mod's own tree" % hit[0]
    return "sonnet", "one test, its own selftest proves the fix"


# ---- what is true now -----------------------------------------------------------------------------------------------

def red_alarms(alarms):
    """ops_watch alarms.json -> [{item, key, tests, said, due, filed}] for the OPEN build-cop groups that name an item."""
    out = []
    for aid, a in sorted((alarms or {}).items()):
        if not aid.startswith(ALARM_PREFIX) or not isinstance(a, dict) or a.get("state") != "OPEN":
            continue
        item = a.get("item") or a.get("name")
        if not item or not item.startswith(PREFIXES):
            continue
        noted = [str(n) for n in a.get("noted") or []]
        tests = [n.split(" (due ")[0] for n in noted]
        # the build cop may name the tests only in the spec's must-fail line (`--only <path>...`, nothing noted): a red
        # with no test read is no mod's, so its fixer would pass the game work pause (the noon rehearsal, 2026-12-03)
        for line in str(a.get("spec") or "").splitlines():
            if line.startswith("must-fail:") and " --only " in line:
                tests += [t for t in line.split(" --only ", 1)[1].split() if t.endswith(".py") and t not in tests]
        dues = [m.group(1) for m in (re.search(r"\(due (\S+?)\)", n) for n in noted) if m]
        out.append({"item": item, "key": aid.split(":", 1)[1], "tests": tests, "said": a.get("title") or "",
                    "due": min(dues) if dues else None, "filed": a.get("filed")})
    return sorted(out, key=lambda r: (r["due"] or "9", r["item"]))


def close_times(events, ids):
    """-> {item: epoch of its last `close` event}. A closed item that a later night reopened is a red that came back."""
    out = {}
    for e in events:
        if e.get("event") == "close" and e.get("id") in ids:
            try:
                t = dt.datetime.strptime(str(e.get("ts")), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc).timestamp()
            except ValueError:
                continue
            out[e["id"]] = max(t, out.get(e["id"], t))
    return out


def ledger_items(ids):
    import model as LM
    events = LM.read()
    return ledger_items_of(LM.replay(events), ids, close_times(events, set(ids)), time.time())


def ledger_items_of(w, ids, closed, now):
    """-> {id: {state, owner, closed_t, and start_check.facts: waits_on, blocked, wait_until, ...}} over world `w`;
    None for an id the ledger does not hold. Pure. decide reads the park with start_check.check_facts, the one answer of
    every launcher (design/specs/2026-11-30-one-start-check/boundary.md)."""
    import start_check as SC
    out = {}
    for i in ids:
        it = w.items.get(i)
        out[i] = None if it is None else dict(SC.facts(w.items, it, now), state=it.state, owner=it.owner,
                                              closed_t=closed.get(i))
    return out


def detached_runs(ids, records=None):
    """-> {item: {"live": [units], "ended": [units]}} from the detached-run records (live_status, never a stale record)."""
    import control as C
    import detached_helper as DH
    import run_void as RV
    out = {}
    voids = RV.active()
    for rec in DH.all_records() if records is None else records:
        if rec.get("item") not in ids:
            continue
        st = DH.live_status(rec)
        r = out.setdefault(rec["item"], {"live": [], "ended": []})
        unit = rec["unit"]
        if st in ("launching", "running"):
            r["live"].append(unit)
            continue
        r["ended"].append(unit)
        if unit in voids:
            r.setdefault("system", {})[unit] = "VOID (%s)" % voids[unit]["why"]
            continue
        fc = FC.of_run(rec, stop=C.run_stop(unit))
        if not fc.counts:
            r.setdefault("system", {})[unit] = "%s (%s)" % (fc.word, fc.why)
    return out


# The Dispatcher stops a role run at its run_max_s, so a record still `running` past that plus this grace is stale.
# budget: danger=a Dispatcher that stopped saving leaves runs.json `running` for ever, and every red it names waits for ever; ends no work: past it the record holds no red, and the red launches as before
ROLE_STALE_GRACE_S = 1800


def read_role_registry(root=None):
    """-> the Dispatcher's run registry ({"roles": {role: {"runs": [...]}}}, dispatcher.save writes it beside state.json).
    No file: {"roles": {}} (no Dispatcher saves here, so no role run). An OSError when the file is there and cannot
    be read or is not a registry: could not look."""
    if root is None:
        import doorbell
        root = doorbell.state_dir()
    p = os.path.join(root, "runs.json")
    if not os.path.exists(p):
        return {"roles": {}}
    try:
        with open(p, encoding="utf-8") as f:
            reg = json.load(f)
    except (OSError, ValueError) as e:
        raise OSError("%s cannot be read: %s: %s" % (p, type(e).__name__, e))
    if not isinstance(reg, dict) or not isinstance(reg.get("roles"), dict):
        raise OSError("%s is not a run registry (no roles map)" % p)
    return reg


def role_works(registry, ids, now):
    """-> {item: [units]}: the Dispatcher role runs the registry shows running that work one of `ids`: an id among the
    run's `seen` (each alarm key its launch covered, role_launch) or its `item`. A run older than its run_max_s plus
    ROLE_STALE_GRACE_S holds nothing (the Dispatcher stops a run at that age); a record that names no run_max_s holds,
    as one whose start cannot be read does (no code default stands in for the role's bound: control store role-caps).
    Pure."""
    ids = set(ids)
    out = {}
    for rs in ((registry or {}).get("roles") or {}).values():
        for r in (rs.get("runs") or []) if isinstance(rs, dict) else []:
            if not isinstance(r, dict) or r.get("state") != "running" or not isinstance(r.get("unit"), str):
                continue
            try:
                age, most = now - float(r.get("at")), float(r.get("run_max_s") or "inf")
            except (TypeError, ValueError):
                age, most = 0.0, float("inf")      # when it began cannot be read: it holds
            if age > most + ROLE_STALE_GRACE_S:
                continue
            seen = r.get("seen") if isinstance(r.get("seen"), list) else []
            for i in sorted(ids & ({str(k) for k in seen} | {str(r.get("item"))})):
                out.setdefault(i, []).append(r["unit"])
    return out


def night_details():
    """-> {test path: (status, [detail lines])} merged across nightly and weekly .last outputs (newer mtime wins per
    test), or None when neither can be read."""
    import known_reds as KR
    return KR.latest_details()


def concept_mods(root=REPO):
    """-> the mod names: the folders of design/concepts (a `_` folder is no mod)."""
    croot = os.path.join(root, "design", "concepts")
    return sorted(f for f in os.listdir(croot) if not f.startswith("_") and os.path.isdir(os.path.join(croot, f)))


def test_mod(test, mods):
    """-> the mod a selftest belongs to, by nightly_scope.mod_tests' rule (src/<tier>/<Mod>/..., or
    src/RimMandrake/Utils/selftest_<mod>.py and selftest_<mod>_*.py), else None (pipeline machinery is no mod's)."""
    t = str(test or "").replace("\\", "/")
    m = re.match(r"src/[^/]+/([^/]+)/", t)
    if m and m.group(1) in mods:
        return m.group(1)
    if t.startswith("src/RimMandrake/Utils/"):
        base = os.path.basename(t)
        for mod in mods:
            low = mod.lower()
            if base == "selftest_%s.py" % low or base.startswith("selftest_%s_" % low):
                return mod
    return None


def mod_runs(mods, records=None, status=None):
    """-> {mod: [{"unit", "item"}]}: the live runs of each mod's own work (a build, a blind cycle, a visit), placed as
    maturation_now places a run (its launch's RM_CONTROL_MOD, else the mod its item id names; a ticket-lane run is on
    no mod). A red-fix run is never a mod's run: it is this step's own. An OSError when the records cannot be read,
    the folder or any one record: a torn record may be a live run on the mod, so no fixer starts beside it."""
    import detached_helper as DH
    import maturation_nonmod as MNM
    from item_identity import item_mod
    if records is None:
        torn = []
        records = list(DH.all_records(unreadable=torn.append))
        if torn:
            raise OSError("run record(s) that cannot be read: %s" % ", ".join(sorted(torn)))
    status = status or DH.live_status
    out = {}
    for rec in records:
        item = str(rec.get("item") or "")
        if item.startswith(PREFIXES) or MNM.lane_launched(rec):
            continue
        said = (rec.get("env") or {}).get("RM_CONTROL_MOD")
        mod = (said if said in mods else None) if said else item_mod(item, mods)
        if not mod or status(rec) not in ("launching", "running"):
            continue
        out.setdefault(mod, []).append({"unit": rec.get("unit"), "item": item})
    return out


def game_pause_fact():
    """-> the owner's game work pause through the ticket lane's own reader (list_dispatch._game_pause_setting): its
    setting, None when it has none, or {"could_not_look": why}. A pause that cannot be read is never "off"."""
    import list_dispatch as LD
    try:
        return LD._game_pause_setting()
    except Exception as e:  # noqa: BLE001
        return {"could_not_look": "could not look whether game work is paused: %s: %s" % (type(e).__name__, e)}


def game_paused(iid, tests, mods, gp):
    """-> why the game work pause holds the fixer of red `iid`, or None. Pure. A red whose tests are in a mod outside the
    pause's advancing list is that mod's game work (list_dispatch.game_work, the lane's own rule); a red of pipeline
    machinery is no mod's. A pause that could not be read holds a mod's red, and says so."""
    in_mods = sorted({m for m in (test_mod(t, mods or []) for t in tests) if m})
    if not in_mods or not gp:
        return None
    if gp.get("could_not_look"):
        return "%s; the red is in %s, so no fixer starts" % (gp["could_not_look"], ", ".join(in_mods))
    if not gp.get("on"):
        return None
    import list_dispatch as LD
    game, why = LD.game_work(iid, {"home": None, "live": False,
                                   "mod_work": {"mod": in_mods[0] if len(in_mods) == 1 else None, "names": in_mods}},
                             gp.get("advancing_mods") or [])
    return "%s%s; %s; lift: %s" % (LD.GAME_PAUSE_PREFIX, gp.get("reason") or "no reason written", why,
                                    LD.GAME_LIFT) if game else None


def bundle_holds(ids, bundles):
    """-> {item: why} for each of `ids` that a launching, live or restarting work bundle (`bundles`, {id: record} as
    work_bundle.all_bundles reads them) lists as a member. Pure over its inputs."""
    import work_bundle as WB
    want, out = set(ids), {}
    for r in bundles.values():
        if r.get("state") not in WB.LIVE_STATES:
            continue
        for i in want.intersection(r.get("members") or []):
            units = ", ".join(u.get("unit") or "?" for u in r.get("units") or []) or "its run is starting"
            out.setdefault(i, "the work bundle %s (%s) holds it as a member: %s" % (r.get("id"), r.get("state"), units))
    return out


def gather():
    import ops_watch as OW
    alarms = _read(os.path.join(str(OW.ops_dir()), "alarms.json"), None)
    reds = red_alarms(alarms) if isinstance(alarms, dict) else None
    ids = [r["item"] for r in reds or []]
    facts = {"reds": reds, "items": ledger_items(ids) if ids else {}, "runs": {}, "night": night_details()}
    if ids:
        try:    # the run records are read here first: one that cannot be read reads blind, never a crashed tick
            import detached_helper as DH
            torn = []
            records = list(DH.all_records(unreadable=torn.append))
            facts["runs"] = detached_runs(set(ids), records=records)
            mods = concept_mods()
            facts["mods"] = mods
            if torn:
                raise OSError("run record(s) that cannot be read: %s" % ", ".join(sorted(torn)))
            facts["mod_runs"] = mod_runs(mods, records=records)
        except Exception as e:  # noqa: BLE001  could not look: no fixer launches on a mod's red (decide: blind)
            facts["mods"], facts["mod_runs"] = None, None
            facts["mod_runs_why"] = "%s: %s" % (type(e).__name__, e)
        facts["game_pause"] = game_pause_fact()
        try:    # the work bundles: a bundle claims only its lead, so its other members read proposed; could not look reads blind
            import work_bundle as WB
            facts["bundles"] = bundle_holds(ids, WB.all_bundles())
        except Exception as e:  # noqa: BLE001
            facts["bundles"], facts["bundles_why"] = None, "%s: %s" % (type(e).__name__, e)
        try:    # the Dispatcher's role runs (an Operations alarm run fixes reds too); could not look reads blind
            facts["role_runs"] = role_works(read_role_registry(), ids, time.time())
        except Exception as e:  # noqa: BLE001
            facts["role_runs"], facts["role_runs_why"] = None, "%s: %s" % (type(e).__name__, e)
    return facts


# The rerun: before a fixer starts, its red tests run again at the dispatch clone's HEAD, which must be origin/main.
# budget: danger=a hung run_selftests holds the tick until systemd kills it (TimeoutStartSec 1920 s) and a killed tick
# budget: writes no state; longest=47.3s (three Pyrelands red tests rerun, SteveDesktop, 2026-11-28)
RERUN_S = 1500
# One rerun a tick: two reruns of tests that carry a 900 s timeout tag would pass the service's 1920 s (the danger above).
RERUNS_PER_TICK = 1


def _git_head(root, ref, runner=subprocess.run):
    r = runner(["git", "-C", root, "rev-parse", ref], capture_output=True, text=True, timeout=1800,  # budget: class=call
                       stdin=subprocess.DEVNULL)
    return r.stdout.strip() if r.returncode == 0 else None


def rerun(tests, root=REPO, runner=subprocess.run):
    """-> (verdict, sha, text): verdict green | red | unmeasured. Runs `run_selftests.py --only` on the red tests here.
    Green only when the run's RESULT line reads GREEN, it exits 0, and HEAD is origin/main (a clone that lags could have
    a green the main line lacks); anything else that is not a RESULT: RED line with exit 1 is unmeasured."""
    head, main = _git_head(root, "HEAD", runner), _git_head(root, "origin/main", runner)
    if not head or head != main:
        return "unmeasured", head, "this clone's HEAD %s is not origin/main %s" % (head, main)
    argv = [sys.executable, os.path.join(root, "src", "RimMandrake", "Utils", "run_selftests.py"), "--only"] + list(tests)
    try:
        r = runner(argv, cwd=root, capture_output=True, text=True, errors="replace", timeout=RERUN_S,
                   stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "unmeasured", head, "the rerun ran past its %d s hang guard" % RERUN_S
    except OSError as e:
        return "unmeasured", head, "the rerun could not start: %s" % e
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    res = next((ln for ln in reversed(out.splitlines()) if ln.startswith("RESULT:")), "")
    tally = next((m for m in (re.match(r"PASS (\d+)/(\d+)\s", ln) for ln in reversed(out.splitlines())) if m), None)
    passed = tally is not None and int(tally.group(1)) == int(tally.group(2)) == len(tests)
    if r.returncode == 0 and res.startswith("RESULT: GREEN") and passed:   # GREEN alone lets an UNMEASURED test through
        return "green", head, "%s; %s" % (tally.group(0).strip(), res)
    if r.returncode == 1 and res.startswith("RESULT: RED"):
        return "red", head, res
    return "unmeasured", head, "exit %s, %s" % (r.returncode, res or "no RESULT line")


def account_gate():
    import maturation_dispatch as MD
    return MD.account_gate()


# ---- the decision ---------------------------------------------------------------------------------------------------

def decide(cfg, st, facts, now, account=(True, ""), rerun_fn=None):
    """-> (rows, launches). Pure over (cfg, st, facts) and rerun_fn (the rerun, or None: none runs); mutates st. One row
    per OPEN red item."""
    import start_check as SC
    import report_cards as RC
    rows, launches = [], []
    reruns = 0
    mods, mruns = facts.get("mods"), facts.get("mod_runs")
    night = night_of(now)
    items = st.setdefault("items", {})
    reds = facts.get("reds")
    if reds is None:
        return [{"item": "-", "decision": "blind", "why": "ops_watch alarms.json cannot be read; nothing launches"}], []
    runs = facts.get("runs") or {}
    live_total = sum(len(r.get("live") or []) for r in runs.values())
    tonight = sum(1 for s in items.values() for a in s.get("attempts") or [] if a.get("night") == night)
    details = facts.get("night")
    import pipeline_pause as PP     # noqa: E402  a pause-all starts no red fixer; an unreadable pause store reads paused
    paused = PP.blocks(None, now)
    for red in reds:
        iid = red["item"]
        s = items.setdefault(iid, {})
        led = (facts.get("items") or {}).get(iid)
        run = runs.get(iid) or {}
        row = {"item": iid, "tests": red["tests"], "due": red["due"]}
        rows.append(row)

        def put(decision, why):
            row["decision"], row["why"] = decision, why

        if led is None:
            put("blind", "the ledger has no %s yet (its filing has not reached this clone)" % iid)
            continue
        if led["state"] in CLOSED:
            put("closed", "the item is %s" % led["state"])
            continue
        hold = RC.ticket_switch(iid, mods=mods, check_item=True)
        if hold:
            put("switch_wait", hold)
            continue
        pk = SC.check_facts(led, now)       # a block that holds, or a dated wait ahead (start_check)
        if pk is not None:
            put("blocked", "the item is parked: %s" % pk.why)
            continue
        if "mod_runs" in facts and (mods is None or mruns is None):    # no live run, attempt or mod run is known
            put("blind", "the run records or the mods cannot be read (%s), so a run could be live on it or in its mod"
                % (facts.get("mod_runs_why") or "unreadable"))
            continue
        if run.get("live"):
            put("live", "%s is live on it" % ", ".join(run["live"]))
            continue
        if "bundles" in facts:
            bh = facts["bundles"]
            if bh is None:
                put("blind", "the work bundle store cannot be read (%s), so a bundle could hold it"
                    % (facts.get("bundles_why") or "unreadable"))
                continue
            if bh.get(iid):
                put("bundle", "%s; no fixer while it lives" % bh[iid])
                continue
        if "role_runs" in facts:    # a role run that works it lands its close at its end, not at its start
            rr = facts["role_runs"]
            if rr is None:
                put("blind", "the Dispatcher's role runs cannot be read (%s), so a role run could be working it"
                    % (facts.get("role_runs_why") or "unreadable"))
                continue
            if rr.get(iid):
                put("role_live", "the Dispatcher's role run %s works it; no fixer while it runs" % ", ".join(rr[iid]))
                continue
        # an attempt made before the item's last close ended with the item closed: it answered an earlier red, so it is
        # not the failed attempt of this one (RIMMANDRAKE_STAFF_A_RED_THAT_RETURNS_AFTER_ITS_FIX)
        since_close = led.get("closed_t")
        att = [a for a in s.get("attempts") or [] if since_close is None or (a.get("at") or 0) > since_close]
        died = None
        if att and not s.get("cleared_after_attempt"):
            last = att[-1]
            if last.get("night") == night and not last.get("failed") and last.get("unit") not in (run.get("ended") or []):
                put("attempted", "tonight's attempt %s is recorded and its unit is not seen ended yet" % last.get("unit"))
                continue
            fc = FC.of_launch(last["failed"]) if last.get("failed") else None
            died = "%s (%s)" % (fc.word, fc.why) if fc and not fc.counts else (run.get("system") or {}).get(last.get("unit"))
            if died:        # it spends no attempt (failure_class): the next try waits, and the night cap still binds
                since = last.setdefault("died_at", last.get("at") if last.get("failed") else now)
                if now < (since or 0) + SYSTEM_WAIT_S:
                    put("system_wait", "its last try did not count (%s); the next one from %s" % (
                        died, pac((since or 0) + SYSTEM_WAIT_S)))
                    n_died = sum(1 for a in att if a.get("died_at") is not None)
                    if n_died >= 3 and not s.get("told"):
                        row["need"] = "%s: %d tries ended without a fixer's answer; the last: %s" % (iid, n_died, died)
                    continue
        if att and not s.get("cleared_after_attempt") and not died:
            last = att[-1]
            why = ("the automatic launch on %s failed: %s" % (last.get("night"), last.get("failed")) if last.get("failed")
                   else "attempt %s (%s, %s) ended and the item is still %s" % (last.get("unit"), last.get("model"),
                                                                                last.get("night"), led["state"]))
            put("stopped", why)
            if not s.get("told"):
                row["need"] = ("%s: %s; red_dispatch launches no second automatic try (tests: %s). Read the run's note "
                               "on the item, then fix by hand, park it (known_reds.py add), or `red_dispatch.py clear %s "
                               "--why ...` for one more try" % (iid, why, ", ".join(red["tests"][:3]), iid))
            continue
        if led["state"] == "doing" and not att:
            put("claimed", "the item is doing under %s and no run of ours is on it" % led["owner"])
            continue
        if details is not None and red["tests"] and all((details.get(t) or ("?",))[0] == "PASS" for t in red["tests"]):
            put("green", "every test of the group passed on the last night; the build cop clears it")
            continue
        if not cfg.get("enabled"):
            put("disabled", "red_dispatch.json has enabled: false")
            continue
        if paused:      # the pipeline's pause (pipeline_pause.py; RIMMANDRAKE_ADD_PAUSE_ALL_AND_UP_NEXT_HOLD_LEAKED)
            put("pipeline_paused", paused)
            continue
        # his game work pause: the red of a mod that does not advance is that mod's game work, and waits
        # (RIMMANDRAKE_CENSUS_WORK_STARTERS_EACH_READS_WHAT_BINDS_IT)
        gpw = game_paused(iid, red["tests"], mods, facts.get("game_pause"))
        if gpw:
            put("game_paused", gpw)
            continue
        # a red in a mod whose own run is live is that run's work in progress: no second writer in the mod, one note on
        # the run's item (RIMMANDRAKE_SKIP_NIGHTLY_ON_MOD_IN_BUILD_TWO_FOUND_NOTHING: 3 fixers on Pyrelands 2026-11-27)
        if "mod_runs" in facts:
            in_mods = sorted({m for m in (test_mod(t, mods) for t in red["tests"]) if m})
            live = [r for m in in_mods for r in mruns.get(m) or []]
            if live:
                told = s.setdefault("told_runs", [])
                row["notes"] = [(r["item"], r["unit"], note_text(red, iid, r)) for r in live
                                if r.get("unit") not in told and r.get("item")]
                put("in_build", "%s is live in %s: the red is its work in progress; no fixer while it lives" % (
                    ", ".join(r["unit"] for r in live), ", ".join(in_mods)))
                continue
        if tonight >= int(cfg.get("max_launches_per_night", 6)):
            put("night_cap", "%d launches tonight, the most is %s" % (tonight, cfg.get("max_launches_per_night")))
            continue
        if not account[0]:
            put("account_hold", account[1])
            continue
        if live_total >= int(cfg.get("max_live", 2)):
            put("slots_full", "%d live red-fix runs, the most is %s" % (live_total, cfg.get("max_live", 2)))
            continue
        model, mwhy = pick_model(cfg, red["tests"], red["said"])
        cap = cfg.get("%s_cap_usd" % model)
        if not (isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0):
            put("no_cap", "red_dispatch.json has no positive %s_cap_usd; nothing launches without a cap" % model)
            continue
        # the red runs again on origin/main first: a green closes the item with no model (two of 2026-11-27's three
        # fixers found their red already fixed). A close refused once is not sent again: the fixer takes the item.
        refused = s.get("close_refused") or {}
        if rerun_fn is not None and red["tests"] and not (refused and (since_close is None
                                                                       or (refused.get("at") or 0) > since_close)):
            if reruns >= RERUNS_PER_TICK:
                put("rerun_next", "this tick's one rerun is spent (RERUNS_PER_TICK); it reruns on the next tick")
                continue
            reruns += 1
            verdict, sha, said = rerun_fn(red["tests"])
            row["rerun"] = {"verdict": verdict, "sha": sha, "said": said}
            if verdict == "green":
                put("rerun_green", "its tests rerun GREEN at %s (%s): the item closes, no fixer" % (
                    (sha or "?")[:12], said))
                continue
        live_total += 1
        tonight += 1
        row.update(model=model, cap=cap, model_why=mwhy, said=red["said"])
        put("launch", "%s at USD %g: %s%s" % (model, cap, mwhy, "; its rerun read %s (%s)" % (
            row["rerun"]["verdict"], row["rerun"]["said"]) if row.get("rerun") else ""))
        launches.append(iid)
    return rows, launches


# ---- the acts -------------------------------------------------------------------------------------------------------

def brief_text(row, details, cfg):
    tests = row["tests"]
    lines = []
    for t in tests:
        stt, det = (details or {}).get(t, ("UNMEASURED", []))
        lines.append("  %s  %s" % (stt, t))
        lines += ["      " + d for d in det[: int(cfg.get("detail_lines", 60))]]
    return """Fix ledger item {item}: a nightly red the build cop filed (offline only: no bridge, no game, no ModsConfig).

Alarm: {said}
Red tests and the night's detail lines (Transient/selftests_nightly.last in /home/mandrake/rm/bench):
{detail}

Steps:
0. Start the item, before anything else (--publish lands the shard it wrote):
   python3 src/RimMandrake/rimflow/cli.py start {item} --seat BENCH --why "detached red fix (red_dispatch.py)" --publish
1. Run the red test(s) here first: python3 src/RimMandrake/Utils/run_selftests.py --only {only}
   (foreground, with a timeout). If it is GREEN at origin/main, the red is gone: say so with the output in a note and close
   the item (step 4) on HEAD's sha.
2. Find the root cause (a rollback first when one commit broke it: git log on the test and the code it exercises).
3. Fix the CODE the test checks. Never weaken an assertion, delete a check, or edit a north-star bar. When the test itself
   is wrong (it asserts a retired thing), fix the test and say why in the commit. Rerun step 1's command to GREEN.
4. Land with ./publish -m "{item}: <what>" <explicit paths>, then
   python3 src/RimMandrake/rimflow/cli.py close {item} --sha <published sha> --seat BENCH --why "detached red fix: <test> GREEN at <sha>"
   (a refused close: put the refusal in the note, do not fight the gate).
5. Cannot fix it within the cap: write what you found and the one next action in the note; do not park the red yourself.
   This is the only automatic attempt: nothing retries it, the Conductor reads your note.
""".format(item=row["item"], said=row.get("said") or "-", detail="\n".join(lines) or "  (no detail read)",
           only=" ".join(os.path.basename(t) for t in tests))


def note_text(red, iid, run):
    """The one note on a live mod run's item about a red in its mod."""
    return ("red_dispatch: the nightly red %s (tests: %s; alarm: %s) is in this run's mod, where %s is live. No separate "
            "fixer starts while this run lives: when the red is this run's work in progress, make the tests green before "
            "the run lands. When the run ends and the red stays, red_dispatch reruns the tests and then starts a fixer."
            % (iid, ", ".join(red["tests"][:5]), red.get("said") or "-", run.get("unit")))


ROLE_UNIT = "rm-red-dispatch.service"


def _rimflow(argv):
    """One rimflow write as this step's act: seat BENCH, role_unit rm-red-dispatch.service, never a window's session.
    -> (rc, output)."""
    env = dict(os.environ)
    env["RM_ROLE_UNIT"] = os.environ.get("RM_ROLE_UNIT") or ROLE_UNIT
    env["RIMFLOW_SEAT"] = "BENCH"
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
        env.pop(k, None)
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py")] + argv, cwd=REPO, env=env, capture_output=True,
                           text=True, errors="replace", timeout=21600, stdin=subprocess.DEVNULL)  # budget: class=publish
    except (OSError, subprocess.TimeoutExpired) as e:
        return 99, "%s: %s" % (type(e).__name__, e)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def close_item(item, text):
    """`rimflow close ITEM --no-code TEXT` on a rerun's green. An item already done reads closed (rc 0)."""
    rc, said = _rimflow(["close", item, "--no-code", text, "--seat", "BENCH", "--reason", text,
                         "--why", "red_dispatch: the red tests rerun GREEN on origin/main; no fixer", "--publish"])
    if rc and ("%s is already `done`" % item) in said:
        return 0, said
    return rc, said


def note_item(item, text):
    """`rimflow note ITEM --text TEXT`. -> (rc, output)."""
    return _rimflow(["note", item, "--text", text, "--seat", "BENCH", "--why", "red_dispatch: nightly red launch decision",
                     "--publish"])


def launch(item, model, cap, brief, seat):
    d = os.path.join(sdir(), "briefs")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "%s-%d.md" % (item, int(time.time())))
    with open(path, "w", encoding="utf-8") as f:
        f.write(brief)
    argv = [sys.executable, os.path.join(HERE, "detached_helper.py"), "launch", "--by-program", "red_dispatch", "--seat", seat, "--item", item,
            "--brief-file", path, "--model", model, "--budget-usd", "%g" % cap]
    r = subprocess.run(argv, capture_output=True, text=True, timeout=10800, stdin=subprocess.DEVNULL)  # budget: class=launch
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    m = re.search(r"^DETACHED (\S+)", r.stdout or "", re.M)
    return r.returncode, out, (m.group(1) if m and not r.returncode else None)


def conductor_need(text, now, path=None):
    """One Needs Conductor line in the Conductor log (the guards detached_helper.conductor_line uses)."""
    import detached_helper as DH
    import doorbell
    import conductor_log_guard
    path = path or DH.conductor_log_path()
    if (os.path.abspath(path) == os.path.abspath(DH.REAL_LOG)
            and os.environ.get("RM_DISPATCHER_STATE", doorbell.DEFAULT_STATE) != doorbell.DEFAULT_STATE):
        raise RuntimeError("refusing to write the REAL conductor log from a test process: " + path)
    conductor_log_guard.refuse_if_test(path)
    import handoff_record as HR
    m_item = re.search(r"\b((?:[A-Z][A-Z0-9]*_){2,}[A-Z0-9]+)\b", text)
    rec, _ = HR.shadow_write({"writer": "red_dispatch", "ticket": m_item.group(1) if m_item else "none",
                              "about": "run:red_dispatch", "kind": "fix attempt ended, red item still ready",
                              "outcome": "failed", "reason": "fix-unknown", "evidence": "red_dispatch",
                              "text": "NEEDS CONDUCTOR (red_dispatch): " + text}, now=now)
    if HR.old_line_owed(rec):         # a live writer whose record a program takes writes no line (§7 step 3)
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n%s — NEEDS CONDUCTOR (red_dispatch): %s\n" % (DH.iso(now), text))
    return path


def execute(cfg, st, rows, launches, now, details, fx=None):
    import report_cards as RC
    fx = fx or {}
    do_launch = fx.get("launch", launch)
    do_need = fx.get("need", conductor_need)
    do_close = fx.get("close", close_item)
    do_note = fx.get("note", note_item)
    night = night_of(now)

    def write_wait(item, words):
        rc, said = do_note(item, words)
        return rc in (0, 4), said

    for row in rows:
        s = (st.get("items") or {}).get(row["item"])
        if row["item"] in launches:
            hold = RC.ticket_switch(row["item"], check_item=True)
            if hold:
                row.update(decision="switch_wait", why=hold)
        if row.get("decision") == "switch_wait":
            ok, said = RC.note_switch_wait(row["item"], row["why"], write_wait)
            if not ok:
                row["note_failed"] = [said]
            continue
        for run_item, unit, text in row.get("notes") or []:
            rc, said = do_note(run_item, text)
            if rc in (0, 4):        # 4: written, its landing failed; the note stands (ledger_landing.py)
                s.setdefault("told_runs", []).append(unit)
            else:
                row.setdefault("note_failed", []).append("%s: rc %s: %s" % (run_item, rc, said))
        if row.get("decision") == "rerun_green" and s is not None:
            r = row["rerun"]
            rc, said = do_close(row["item"], "red_dispatch rerun: %s GREEN at %s (%s)" % (
                ", ".join(row["tests"]), r.get("sha"), r.get("said")))
            if rc in (0, 4):
                row.update(decision="closed_by_rerun")
            else:
                s["close_refused"] = {"at": now, "sha": r.get("sha"), "said": said}
                row.update(decision="close_refused", why="rimflow close refused (rc %s): %s; the next tick starts "
                                                         "the fixer" % (rc, said))
        if row.get("need") and s is not None:
            try:
                do_need(row["need"], now)
                s["told"] = now
            except Exception as e:  # noqa: BLE001 -- the line stays owed and is said on the row
                row["need_failed"] = "%s: %s" % (type(e).__name__, e)
        if row["item"] not in launches:
            continue
        rc, text, unit = do_launch(row["item"], row["model"], row["cap"], brief_text(row, details, cfg),
                                   cfg.get("seat", "BENCH"))
        ok_launch = rc == 0 and bool(unit)
        s.pop("cleared_after_attempt", None)
        s.pop("told", None)
        s.setdefault("attempts", []).append({"night": night, "at": now, "unit": unit, "model": row["model"],
                                             "cap": row["cap"],
                                             "failed": None if ok_launch else (text or "rc %s" % rc)})
        if ok_launch:
            row.update(decision="launched", unit=unit)
        else:
            row.update(decision="launch_failed", why=(text or "rc %s" % rc))


def reading(rows, now, night):
    return {"schema": 1, "at": now, "at_pac": pac(now), "night": night,
            "launched": [{"item": r["item"], "unit": r.get("unit"), "model": r.get("model")} for r in rows
                         if r.get("decision") == "launched"],
            "needs_conductor": [r["need"] for r in rows if r.get("need")],
            "items": {r["item"]: {k: r.get(k) for k in ("decision", "why", "tests", "due", "model", "unit")}
                      for r in rows}}


def nightly_held():
    """The owner, by card 2026-11-15 ("Pause nightly and fixers until a mod passes"): no fixer launches while no mod has
    a passed Design Version (nightly_scope.py): while timers_guard's finished-mod hold waits. Unreadable -> held: a
    fixer is never the default."""
    try:
        sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
        import timers_guard
        return timers_guard.hold_waits("finished-mod")
    except Exception:  # noqa: BLE001
        return True


def tick(cfg, apply, fx=None, now=None):
    held = fx["held"]() if fx and "held" in fx else (not fx and nightly_held())   # injected facts: the test says
    fx = fx or {}
    now = now or time.time()
    d = sdir()
    st = _read(os.path.join(d, "state.json"), {})
    facts = fx["facts"]() if "facts" in fx else gather()
    account = fx["account"]() if "account" in fx else account_gate()
    # the rerun runs only on a pass that may act (--apply, not held); injected facts with no rerun run none
    rerun_fn = (fx["rerun"] if "rerun" in fx else (None if fx else rerun)) if apply and not held else None
    rows, launches = decide(cfg, st, facts, now, account, rerun_fn)
    if held:
        for r in rows:
            if r["item"] in launches:
                r["decision"] = "held"
        launches = []
    if not apply:
        for r in rows:
            if r["item"] in launches:
                r["decision"] = "would_launch"
            r.pop("need", None)
        launches = []
    else:
        execute(cfg, st, rows, launches, now, facts.get("night"), fx)
    rd = reading(rows, now, night_of(now))
    for r in rows:      # what the rerun and the notes did, on the reading
        for k in ("rerun", "note_failed"):
            if r.get(k):
                rd["items"][r["item"]][k] = r[k]
    if apply:
        st.setdefault("live_since", now)     # acceptance B counts only items filed after this step went live
        _write(os.path.join(d, "state.json"), st)
        _write(os.path.join(d, "reading.json"), rd)
        with open(os.path.join(d, "ticks.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": now, "decisions": {r["item"]: r.get("decision") for r in rows},
                                "launched": rd["launched"]}) + "\n")
    return rd


# ---- acceptance test (B) --------------------------------------------------------------------------------------------

def builder_start(e):
    """Is this start event a builder's, not a hand step? A BENCH event is written on disk as CONDUCTOR
    (model.write_name), so a detached fixer's start reads seat CONDUCTOR; its role_unit (rm-detached-...) is what tells it
    from the Conductor's window. OWNER never counts; any other seat (RUNNER aside, which cannot start) does."""
    seat = str(e.get("seat")).upper()
    if seat == "OWNER":
        return False
    if seat in ("CONDUCTOR", "BENCH"):
        return str(e.get("role_unit") or "").startswith("rm-detached-")
    return True


def started_check(hours=24, now=None, events=None, st=None, since=None):
    """-> (rc, lines). Every item this step launched on has a builder's `start` event (builder_start), at
    most `hours` after its alarm was filed (the ledger's file/spawn ts). Items filed before `since` (default the state's
    live_since, the first applied tick) predate this step and are listed, not counted. rc 0 when all counted do, 1
    naming the rest, 2 blind (nothing counted)."""
    import model as LM
    now = now or time.time()
    st = st if st is not None else _read(os.path.join(sdir(), "state.json"), {})
    ours = [i for i, s in (st.get("items") or {}).items() if s.get("attempts")]
    if not ours:
        return 2, ["UNMEASURED: red_dispatch has launched on no item yet (state %s)" % os.path.join(sdir(), "state.json")]
    evs = events if events is not None else LM.read()
    filed, starts = {}, {}
    for e in evs:
        i = e.get("name") if e.get("event") == "spawn" else e.get("id")     # a spawn names its item in `name`
        if i not in ours:
            continue
        t = LM.epoch(e.get("ts")) if e.get("ts") else None
        if e.get("event") in ("file", "spawn") and i not in filed:
            filed[i] = t
        elif e.get("event") == "start" and builder_start(e):
            starts.setdefault(i, []).append((t, e.get("role_unit") or e.get("seat")))
    since = since if since is not None else st.get("live_since")
    bad, lines, counted = [], [], 0
    for i in sorted(ours):
        f0 = filed.get(i)
        if since is not None and f0 is not None and f0 < since:
            lines.append("BEFORE  %s  filed before this step went live (%s); not counted" % (i, pac(since)))
            continue
        counted += 1
        ok = [s for s in starts.get(i, []) if f0 is not None and s[0] is not None and s[0] - f0 <= hours * 3600]
        lines.append("%s  %s  %s" % ("PASS" if ok else "FAIL", i, ("start by %s %.1f h after filing" % (
            ok[0][1], (ok[0][0] - f0) / 3600.0)) if ok else "no start by a builder seat within %g h" % hours))
        if not ok:
            bad.append(i)
    lines.append("%d of %d launched red items filed since this step went live started within %g h" % (
        counted - len(bad), counted, hours))
    if not counted:
        return 2, lines + ["UNMEASURED: no launched item was filed after the step went live yet"]
    return (1 if bad else 0), lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tick")
    t.add_argument("--apply", action="store_true", help="launch and write state; without it, a dry pass")
    sub.add_parser("status")
    c = sub.add_parser("clear")
    c.add_argument("item")
    c.add_argument("--why", required=True)
    s = sub.add_parser("started")
    s.add_argument("--hours", type=float, default=24)
    o = ap.parse_args(argv)
    cfg = load_cfg()
    if o.cmd == "tick":
        rd = tick(cfg, o.apply)
        for iid, r in rd["items"].items():
            print("%-48s %-13s %s" % (iid, r["decision"], r["why"]))
        print("night %s; launched %d; needs conductor %d" % (rd["night"], len(rd["launched"]), len(rd["needs_conductor"])))
        return 0
    if o.cmd == "status":
        rd = _read(os.path.join(sdir(), "reading.json"), None)
        if not rd:
            print("no reading yet")
            return 1
        print("reading at %s (night %s)" % (rd["at_pac"], rd["night"]))
        for iid, r in rd["items"].items():
            print("%-48s %-13s %s" % (iid, r["decision"], r["why"]))
        return 0
    if o.cmd == "clear":
        p = os.path.join(sdir(), "state.json")
        st = _read(p, {})
        s = st.setdefault("items", {}).setdefault(o.item, {})
        s["cleared_after_attempt"] = True
        s.pop("told", None)
        s.setdefault("cleared", []).append({"at": time.time(), "why": o.why})
        _write(p, st)
        print("CLEARED %s: the next tick may launch one more attempt" % o.item)
        return 0
    if o.cmd == "started":
        rc, lines = started_check(o.hours)
        print("\n".join(lines))
        return rc
    return 2


if __name__ == "__main__":
    sys.exit(main())
