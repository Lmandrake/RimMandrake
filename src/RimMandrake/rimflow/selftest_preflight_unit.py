#!/usr/bin/env python3
"""selftest_preflight_unit.py -- the promises of design/specs/2026-12-06-preflight-own-unit/boundary.md, by name.

Item RIMMANDRAKE_FIX_NEW_VERSION_RUNS_ITS_PREFLIGHT_NOT_WAIT_FOR_HAND (and
RIMMANDRAKE_RUN_PREFLIGHT_PROGRAM_WHEN_RECORD_NAMES_OLD_VERSION). Runs in an isolated temporary root and temporary
control.db (no real systemd-run, no live state, no game).

    python3 src/RimMandrake/rimflow/selftest_preflight_unit.py      exit 0: every check passes
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_DISPATCHER_STATE"] = tempfile.mkdtemp(prefix="preflight_unit_disp_")
os.environ["RM_MATURATION_DISPATCH_DIR"] = tempfile.mkdtemp(prefix="preflight_unit_sdir_")
os.environ["RM_CONTROL_DB"] = os.path.join(tempfile.mkdtemp(prefix="preflight_unit_ctrl_"), "control.db")

import control as C                 # noqa: E402
import control_settings as CS       # noqa: E402
import maturation as M              # noqa: E402
import maturation_autonomy as AUT   # noqa: E402
import maturation_dispatch as MD    # noqa: E402

FAILS = []
CLOCK = 1_796_550_000.0
LAUNCH_TRIES = 3
REAL_RUN = subprocess.run


def check(cond, msg):
    if cond:
        print("PASS ", msg)
    else:
        print("FAIL ", msg)
        FAILS.append(msg)


def _write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)


def _write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _make_next_version_root(mod="PF"):
    """Create a temp repo with a passed 0.1.0 mod, an old 0.1.0 preflight.json, and locked 0.2.0 design files,
    then open 0.2.0 with maturation.next_version() so stage_record.json sits at preflight with the old record."""
    root = tempfile.mkdtemp(prefix="preflight_unit_root_")
    ver = os.path.join(root, "design", "concepts", mod, "version")
    os.makedirs(ver, exist_ok=True)
    _write_text(
        os.path.join(root, "infrastructure", "state", "ledger", "events", "OWNER.jsonl"),
        json.dumps({"tsn": 1796542554096423798, "id": "RIMMANDRAKE_TEST_OPEN_NEXT", "ownerSaid": "open 0.2.0"}) + "\n",
    )
    _write_text(os.path.join(root, "src", "RimMandrake", mod, "selftest_ok.py"),
                "print('PASS ok')\n")
    _write_text(os.path.join(root, "src", "RimMandrake", mod, "Core.cs"),
                "namespace RimMandrake { class Core {} }\n")
    _write_json(os.path.join(ver, "stage_record.json"), {
        "schema": 1, "mod": mod, "version": "0.1.0", "stage": "passed",
        "stage_label": M.label("passed"), "since": M.iso(CLOCK - 3600), "since_from": "test",
        "at_door": False, "cycles": {"visit": 0, "total": 0}, "pre_human_arrivals": 0, "spend": [], "moves": [],
    })
    _write_json(os.path.join(ver, "preflight.json"), {
        "mod": mod, "version": "0.1.0", "verdict": "pass", "exit_passes": True, "refusals": [],
    })
    _write_json(os.path.join(ver, "VERSION.json"), {
        "mod": mod, "version": "0.2.0", "state": "locked", "locked_by": "owner",
        "scope_answer": "OWNER:1796542554096423798",
    })
    _write_json(os.path.join(ver, "locked_bars.json"), {
        "mod": mod, "version": "0.2.0", "ids": ["bar_one"],
    })
    _write_json(os.path.join(ver, "test_table.json"), {
        "mod": mod, "version": "0.2.0",
        "tests": {
            "T_ONE": {
                "stage": "3", "kind": "offline",
                "file": "src/RimMandrake/%s/selftest_ok.py" % mod,
                "reads": ["src/RimMandrake/%s/Core.cs" % mod],
                "command": "python3 src/RimMandrake/%s/selftest_ok.py" % mod,
            }
        },
        "bars": [{"id": "bar_one", "decides": ["T_ONE"], "proves_at": "3",
                  "every_decider_runnable_today": True, "offline_green_today": True,
                  "any_test_runnable_today": True}],
    })
    res = M.next_version(root, mod, "BENCH", "open 0.2.0 in selftest")
    assert res.get("ok"), "next_version failed in setup: %r" % (res,)
    return root


def _tick_step(root, mod, st, *, now=CLOCK, pf_unit=None, pf_active=None, pf_result=None, pf_tree=None, autoexit=None):
    """Run one tick's resolve + execute on a single mod standing at preflight."""
    rec = M.load(root, mod)
    cfg = {"advancing": [mod], "seat": "BENCH", "launch_tries": LAUNCH_TRIES, "max_live": 2, "cap_tokens": 1_000_000}
    facts = {
        mod: {
            "mod": mod, "stage": rec["stage"], "version": rec["version"], "live_units": [],
            "owed": "steward", "exit": {"state": "not_met", "why": ["-"]}, "arrived": {},
        }
    }
    rows = [{"mod": mod, "stage": rec["stage"], "version": rec["version"], "decision": "not_offline",
             "why": "stands at preflight", "owed": "steward", "live": []}]
    fx = {
        "known": lambda: set(),
        "open_items": lambda: {},
        "endings": lambda m: {},
        "designer_unit": lambda m: None,
        "designer_chain": lambda m: None,
        "exam_gate": lambda m: None,
        "evidence": lambda r, m: [],
        "version_bugs": lambda r, m: [],
        "walk_owed": lambda r, m, v: None,
        "walk_prep": lambda r, m: [],
        "cards_states": lambda r, m, v: {},
        "live_plan": lambda r, m: None,
        "ticket_runs": lambda i: [],
        "cannot_start": lambda i: None,
        "preflight_unit": pf_unit or MD.preflight_unit,
        "unit_active": pf_active or (lambda u: False),
        "preflight_result": pf_result or MD.preflight_result,
        "tree_holds": pf_tree or (lambda r, sha: True),
        "autoexit": autoexit or (lambda r, m, s, to, w: "moved %s -> %s" % (s, to)),
    }
    rows, launches = AUT.resolve(root, cfg, st, facts, rows, [], now, fx=fx)
    AUT.execute(root, cfg, st, rows, launches, now, fx=fx)
    return rows[0]


def _with_fake_systemd(fn):
    """Run fn() with real control.launch_unit + real control.admit, intercepting only systemd-run."""
    seen = []

    class FakeProc:
        def __init__(self, argv):
            self.args = list(argv)
            self.returncode = 0
            self.stdout = ""
            self.stderr = ""

    def fake_run(argv, **kw):
        seen.append((list(argv), kw))
        return FakeProc(argv)

    was_sub = subprocess.run
    was_ctrl = C.subprocess.run
    subprocess.run = fake_run
    C.subprocess.run = fake_run
    try:
        return fn(seen), seen
    finally:
        subprocess.run = was_sub
        C.subprocess.run = was_ctrl


def _fresh_control_db():
    db = os.path.join(tempfile.mkdtemp(prefix="preflight_unit_db_"), "control.db")
    os.environ["RM_CONTROL_DB"] = db
    C.init(db)
    CS.set_values({"mod_pipeline.advancing": ["PF"]}, "selftest advancing mod", p=db)
    return db


def t_the_unit_is_admitted_by_control():
    db = _fresh_control_db()
    check("preflight" in C.FAMILIES,
          "the-unit-is-admitted-by-control: 'preflight' is registered in control.FAMILIES")
    (rc, text, unit), seen = _with_fake_systemd(lambda _s: MD.preflight_unit("PF", now=5))
    argv = seen[0][0] if seen else []
    tail = argv[argv.index("--") + 1:] if "--" in argv else []
    check(rc == 0 and unit == "rm-preflight-pf-5" and len(seen) == 1
          and any("RuntimeMaxSec=%d" % MD.PREFLIGHT_MAX_S in x for x in argv)
          and "preflight-unit" in tail and "PF" in tail,
          "the-unit-is-admitted-by-control: preflight_unit passes control.launch_unit with hang guard (%s, %s)"
          % (rc, text[:120]))
    # pipe off family:preflight refuses the launch before systemd-run
    if "preflight" in C.FAMILIES:
        C.switch("family:preflight", True, "test hold", p=db)
        (rc2, text2, unit2), seen2 = _with_fake_systemd(lambda _s: MD.preflight_unit("PF", now=6))
        check(rc2 != 0 and unit2 is None and not seen2 and "off" in text2.lower(),
              "the-unit-is-admitted-by-control: family:preflight off refuses without starting systemd-run (%s, %s)"
              % (rc2, text2[:120]))
    else:
        check(False, "the-unit-is-admitted-by-control: family:preflight cannot be switched off until registered")


def t_the_worker_writes_new_version_preflight_and_names_failure():
    _fresh_control_db()
    root = _make_next_version_root("PF")
    try:
        # Before the pipeline's step: stage_record is at preflight 0.2.0, preflight.json still carries 0.1.0
        ok_before, why_before = M.read_preflight_exit(root, "PF", "0.2.0")
        check((not ok_before) and "another version" in why_before,
              "next-version opens at preflight with old preflight.json (%s)" % why_before)

        # Tick 1: starts the preflight unit through REAL MD.preflight_unit + REAL control.launch_unit
        st = {"mods": {"PF": {}}}
        row1, seen = _with_fake_systemd(lambda _s: _tick_step(root, "PF", st, now=CLOCK))
        unit = row1.get("waits_on")
        check(row1.get("decision") == "live" and bool(unit) and len(seen) == 1,
              "pipeline step 1: tick starts preflight unit through control (%s, unit=%s, %s)"
              % (row1.get("decision"), unit, str(row1.get("why"))[:120]))

        # Worker body: runs REAL preflight.py run PF --write in the temporary root; fakes only land.sh
        def worker_runner(argv, **kw):
            if os.path.basename(str(argv[0])) == "land.sh":
                class Landed:
                    returncode = 0
                    stdout = "PUBLISHED deadbeef1234\n"
                    stderr = ""
                return Landed()
            cmd = list(argv)
            if len(cmd) >= 2 and cmd[1].endswith("preflight.py"):
                cmd[1] = os.path.join(HERE, "preflight.py")
                cmd += ["--root", kw["cwd"]]
            return REAL_RUN(cmd, **kw)

        res = MD.preflight_worker("PF", unit or "rm-preflight-pf-fallback", runner=worker_runner,
                                  take=lambda _item: (root, "temp"), now=lambda: CLOCK + 30)
        pf, err = M.read_json(root, "PF", "version/preflight.json")
        ok_after, why_after = M.read_preflight_exit(root, "PF", "0.2.0")
        check(res["state"] == "ok" and res["sha"] == "deadbeef1234"
              and isinstance(pf, dict) and pf.get("version") == "0.2.0" and pf.get("verdict") == "pass"
              and ok_after,
              "pipeline step 2: worker wrote preflight.json for 0.2.0 with verdict pass (%s, %s, %s)"
              % (res.get("state"), (pf or {}).get("version"), why_after))

        # Tick 2: reads the new preflight.json and runs autoexit to offline_build
        exits = []
        row2 = _tick_step(root, "PF", st, now=CLOCK + 60,
                          autoexit=lambda r, m, s, to, w: (exits.append((m, s, to)), "ok")[1])
        check(row2.get("decision") == "launched" and ("PF", "preflight", "offline_build") in exits,
              "pipeline step 3: next tick reads 0.2.0 preflight.json and advances to offline_build (%s, %s)"
              % (row2.get("decision"), exits))

        # Failure path: preflight cannot run (a test_table.json that does not parse -> exit 2; an absent table is a
        # Stage 2 refusal since RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_RUN_THREE)
        _write_text(os.path.join(root, "design", "concepts", "PF", "version", "test_table.json"), "{not json")
        record = Path(root, "design", "concepts", "PF", "version", "preflight.json")
        _write_json(record, {"mod": "PF", "version": "0.1.0", "verdict": "pass"})
        before_failure = record.read_bytes()
        st_bad = {"mods": {"PF": {}}}
        row_bad1, _ = _with_fake_systemd(lambda _s: _tick_step(root, "PF", st_bad, now=CLOCK + 120))
        bad_unit = row_bad1.get("waits_on") or "rm-preflight-pf-bad"
        res_bad = MD.preflight_worker("PF", bad_unit, runner=worker_runner,
                                      take=lambda _item: (root, "temp"), now=lambda: CLOCK + 150)
        ok_bad, why_bad = M.read_preflight_exit(root, "PF", "0.2.0")
        check(res_bad["state"] == "fail" and "preflight.py exit 2" in res_bad["text"]
              and "test_table.json" in res_bad["text"] and not ok_bad,
              "a preflight that cannot run says so by name and does not read as a pass (%s, %s)"
              % (res_bad.get("state"), res_bad.get("text")[:140]))
        check(record.is_file() and record.read_bytes() == before_failure,
              "an exit-2 worker leaves the old preflight.json untouched")
        exits_bad = []
        row_bad2 = _tick_step(root, "PF", st_bad, now=CLOCK + 180,
                              autoexit=lambda r, m, s, to, w: (exits_bad.append((m, s, to)), "ok")[1])
        check(row_bad2.get("decision") == "launch_failed" and "preflight.py exit 2" in str(row_bad2.get("why"))
              and not exits_bad,
              "next tick after failed preflight reads as tried naming the error and does not advance (%s, %s)"
              % (row_bad2.get("decision"), str(row_bad2.get("why"))[:140]))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _stage_sequence():
    """The six tick-level promises of design/specs/2026-12-06-preflight-own-unit/boundary.md."""
    _fresh_control_db()
    root = _make_next_version_root("PF")
    try:
        st = {"mods": {"PF": {}}}
        started = []
        active = [False]
        tree_ok = [True]
        result = [None]
        exits = []

        def fake_start(mod, seat="BENCH"):
            started.append(mod)
            return 0, "STARTED rm-preflight-pf-1", "rm-preflight-pf-1"

        # 1. an-old-record-starts-the-preflight-unit
        r1 = _tick_step(root, "PF", st, now=CLOCK, pf_unit=fake_start,
                        pf_active=lambda u: active[0], pf_result=lambda m: result[0],
                        pf_tree=lambda r, s: tree_ok[0])
        check(started == ["PF"] and r1.get("decision") == "live",
              "an-old-record-starts-the-preflight-unit (%s)" % r1.get("decision"))

        # 2. the-mod-reads-live-while-the-unit-runs
        active[0] = True
        r2 = _tick_step(root, "PF", st, now=CLOCK + 60, pf_unit=fake_start,
                        pf_active=lambda u: active[0], pf_result=lambda m: result[0],
                        pf_tree=lambda r, s: tree_ok[0])
        check(started == ["PF"] and r2.get("decision") == "live"
              and "rm-preflight-pf-1" in str(r2.get("waits_on")),
              "the-mod-reads-live-while-the-unit-runs (%s, %s)" % (r2.get("decision"), r2.get("waits_on")))

        # 3. an-unsynced-landing-reads-settling
        active[0] = False
        tree_ok[0] = False
        result[0] = {"unit": "rm-preflight-pf-1", "state": "ok", "sha": "abc1234", "text": "landed"}
        r3 = _tick_step(root, "PF", st, now=CLOCK + 120, pf_unit=fake_start,
                        pf_active=lambda u: active[0], pf_result=lambda m: result[0],
                        pf_tree=lambda r, s: tree_ok[0])
        check(started == ["PF"] and r3.get("decision") == "settling",
              "an-unsynced-landing-reads-settling (%s)" % r3.get("decision"))

        # 4. the-landed-record-is-read-and-moves-the-mod
        tree_ok[0] = True
        _write_json(os.path.join(root, "design", "concepts", "PF", "version", "preflight.json"),
                    {"mod": "PF", "version": "0.2.0", "verdict": "pass"})
        r4 = _tick_step(root, "PF", st, now=CLOCK + 180, pf_unit=fake_start,
                        pf_active=lambda u: active[0], pf_result=lambda m: result[0],
                        pf_tree=lambda r, s: tree_ok[0],
                        autoexit=lambda r, m, s, to, w: (exits.append((m, s, to)), "moved")[1])
        check(started == ["PF"] and ("PF", "preflight", "offline_build") in exits,
              "the-landed-record-is-read-and-moves-the-mod (%s, %s)" % (r4.get("decision"), exits))

        # 5. a-failed-unit-is-read-as-tried
        _write_json(os.path.join(root, "design", "concepts", "PF", "version", "preflight.json"),
                    {"mod": "PF", "version": "0.1.0", "verdict": "pass"})
        st2 = {"mods": {"PF": {}}}
        started2 = []
        _tick_step(root, "PF", st2, now=CLOCK + 240,
                   pf_unit=lambda m, seat="BENCH": (started2.append(m), (0, "STARTED", "rm-preflight-pf-2"))[1])
        r5 = _tick_step(root, "PF", st2, now=CLOCK + 300,
                        pf_unit=lambda m, seat="BENCH": (started2.append(m), (0, "STARTED", "rm-preflight-pf-3"))[1],
                        pf_active=lambda u: False,
                        pf_result=lambda m: {"unit": "rm-preflight-pf-2", "state": "fail", "text": "preflight.py exit 2"})
        check(started2 == ["PF"] and r5.get("decision") == "launch_failed"
              and "preflight.py exit 2" in str(r5.get("why")),
              "a-failed-unit-is-read-as-tried (%s, %s)" % (r5.get("decision"), str(r5.get("why"))[:120]))

        def start_unit(mod, seat="BENCH"):
            unit = "rm-preflight-pf-%d" % (len(attempts) + 1)
            attempts.append(unit)
            return 0, "STARTED " + unit, unit

        attempts = []
        no_result_state = {"mods": {"PF": {}}}
        _tick_step(root, "PF", no_result_state, pf_unit=start_unit)
        no_result = _tick_step(root, "PF", no_result_state, now=CLOCK + 6 * 3600,
                               pf_unit=start_unit, pf_result=lambda m: None)
        check(len(attempts) == 1 and no_result.get("decision") == "launch_failed"
              and "no result" in str(no_result.get("why")),
              "a-failed-unit-is-read-as-tried: a unit that ends without a result reads as tried (%s)"
              % no_result.get("why"))

        attempts = []
        retry_state = {"mods": {"PF": {}}}
        _tick_step(root, "PF", retry_state, pf_unit=start_unit)
        fault = "land.sh exit 1: index.lock already exists"
        for attempt in range(1, LAUNCH_TRIES + 1):
            failure = {"unit": attempts[-1], "state": "fail", "text": fault}
            retry = _tick_step(root, "PF", retry_state, now=CLOCK + 60 * attempt,
                               pf_unit=start_unit, pf_result=lambda m: failure)
            if attempt < LAUNCH_TRIES:
                check(len(attempts) == attempt + 1 and retry.get("decision") == "live",
                      "a-failed-unit-is-read-as-tried: transient failure retries after try %d (%s)"
                      % (attempt, retry.get("decision")))
        why = str(retry.get("why"))
        check(len(attempts) == LAUNCH_TRIES and retry.get("decision") == "launch_failed"
              and fault in why and "maturation_dispatch.py clear PF" in why,
              "a-failed-unit-is-read-as-tried: the retry limit names the fault and repair route (%s)" % why)

        # 6. an-unlocked-version-starts-nothing
        _write_json(os.path.join(root, "design", "concepts", "PF", "version", "VERSION.json"),
                    {"mod": "PF", "version": "0.2.0", "state": "draft"})
        st3 = {"mods": {"PF": {}}}
        started3 = []
        r6 = _tick_step(root, "PF", st3, now=CLOCK + 360,
                        pf_unit=lambda m, seat="BENCH": (started3.append(m), (0, "STARTED", "rm-preflight-pf-4"))[1])
        check(not started3 and r6.get("decision") == "blocked",
              "an-unlocked-version-starts-nothing (%s)" % r6.get("decision"))
    finally:
        shutil.rmtree(root, ignore_errors=True)


def _table_steward_tick(root, mod, st, launched):
    """Run the resolve and execute steps with filing and the steward launcher stubbed."""
    rec = M.load(root, mod)
    cfg = {"advancing": [mod], "seat": "BENCH", "launch_tries": LAUNCH_TRIES, "max_live": 2, "cap_tokens": 1_000_000,
           "steward_cap_tokens": 100_000}
    facts = {mod: {"mod": mod, "stage": rec["stage"], "version": rec["version"], "live_units": [],
                   "owed": "steward", "exit": {"state": "not_met", "why": ["-"]}, "arrived": {}}}
    rows = [{"mod": mod, "stage": rec["stage"], "version": rec["version"], "decision": "not_offline",
             "why": "stands at preflight", "owed": "steward", "live": []}]
    fx = {"known": lambda: set(), "open_items": lambda *a, **k: {}, "endings": lambda m: {},
          "designer_unit": lambda m: None, "designer_chain": lambda m: None, "exam_gate": lambda m: None,
          "evidence": lambda r, m: [], "version_bugs": lambda r, m: [], "walk_owed": lambda r, m, v: None,
          "walk_prep": lambda r, m: [], "cards_states": lambda r, m, v: {}, "live_plan": lambda r, m: None,
          "ticket_runs": lambda i: [], "cannot_start": lambda i: None,
          "preflight_unit": lambda m, seat="BENCH": (_ for _ in ()).throw(AssertionError("no unit is owed"))}
    def launch(item, brief, model, cap, seat, **kwargs):
        launched.append((item, brief))
        return 0, "STARTED rm-table-test", "rm-table-test"

    fx.update(file=lambda *a, **k: (True, "filed"), launch_brief=launch,
              publish=lambda item: (True, "published"))
    rows, launches = AUT.resolve(root, cfg, st, facts, rows, [], CLOCK, fx=fx)
    AUT.execute(root, cfg, st, rows, launches, CLOCK, fx=fx)
    return rows[0]


def t_a_table_refusal_starts_a_table_steward():
    """RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_RUN_THREE: a record of this version whose refusals route to
    Stage 2 (an absent or faulty test table) starts one steward run that repairs the table; a Stage 1 refusal stays
    blocked; the same refusals read again spend the same key (never the same input twice)."""
    _fresh_control_db()
    root = _make_next_version_root("PF")
    pf = os.path.join(root, "design", "concepts", "PF", "version", "preflight.json")
    try:
        refs = [{"check": "table_present", "line": "version/test_table.json", "evidence": "absent",
                 "smallest_fix": "write the table", "route": "Stage 2"},
                {"check": "owed_to_the_build", "line": "test T_NEW", "evidence": "new", "smallest_fix": "build it",
                 "route": "Stage 3"}]
        _write_json(pf, {"mod": "PF", "version": "0.2.0", "verdict": "refuse", "exit_passes": False,
                         "refusals": refs})
        st = {"mods": {"PF": {}}}
        launched = []
        row = _table_steward_tick(root, "PF", st, launched)
        key = str(row.get("steward_key"))
        check(len(launched) == 1 and row.get("decision") == "launched"
              and row.get("steward_kind") == "preflight_table" and key.startswith("0.2.0|preflight|preflight_table|"),
              "a-table-refusal-starts-a-table-steward: Stage 2 refusals route to a table steward (%s, %s, %s)"
              % (row.get("decision"), row.get("steward_kind"), key))
        name, brief = launched[0] if launched else ("", "")
        check("version/test_table.json" in brief and "preflight.py run PF --write" in brief
              and "table_present" in brief,
              "a-table-refusal-starts-a-table-steward: the brief names the table, the refusals and the rerun (%s)"
              % brief[:160])
        check(bool(name) and "TABLE" in name, "a-table-refusal-starts-a-table-steward: its item has a name (%s)" % name)
        # the same refusals after the run ended: the same key, so the gate reads it spent (no second run on it)
        again = _table_steward_tick(root, "PF", st, launched)
        check(len(launched) == 1 and again.get("steward_key") == key and again.get("decision") == "steward_spent",
              "a-table-refusal-starts-a-table-steward: the same refusals read again spend the key (%s)"
              % again.get("decision"))
        changed_build = [refs[0], dict(refs[1], evidence="still owed to the build")]
        _write_json(pf, {"mod": "PF", "version": "0.2.0", "verdict": "refuse", "exit_passes": False,
                         "refusals": changed_build})
        build_row = _table_steward_tick(root, "PF", st, launched)
        check(len(launched) == 1 and build_row.get("steward_key") == key
              and build_row.get("decision") == "steward_spent",
              "a-table-refusal-starts-a-table-steward: a changed Stage 3 refusal leaves the key spent (%s)"
              % build_row.get("decision"))
        changed = [dict(refs[0], evidence="a missing deciding test"), refs[1]]
        _write_json(pf, {"mod": "PF", "version": "0.2.0", "verdict": "refuse", "exit_passes": False,
                         "refusals": changed})
        next_row = _table_steward_tick(root, "PF", st, launched)
        check(len(launched) == 2 and next_row.get("decision") == "launched"
              and next_row.get("steward_key") != key,
              "a-table-refusal-starts-a-table-steward: a changed Stage 2 refusal earns a new run (%s)"
              % next_row.get("decision"))
        # a Stage 1 refusal: the design is wrong; no table steward
        _write_json(pf, {"mod": "PF", "version": "0.2.0", "verdict": "refuse", "exit_passes": False,
                         "refusals": refs + [{"check": "pins_current", "line": "x", "evidence": "blob",
                                              "smallest_fix": "re-pin", "route": "Stage 1"}]})
        s1 = _table_steward_tick(root, "PF", st, launched)
        check(len(launched) == 2 and s1.get("decision") == "blocked" and s1.get("steward_kind") is None,
              "a-table-refusal-starts-a-table-steward: a Stage 1 refusal stays blocked (%s)" % s1.get("decision"))
    finally:
        shutil.rmtree(root, ignore_errors=True)


t_an_old_record_starts_the_preflight_unit = _stage_sequence
t_the_mod_reads_live_while_the_unit_runs = _stage_sequence
t_an_unsynced_landing_reads_settling = _stage_sequence
t_the_landed_record_is_read_and_moves_the_mod = _stage_sequence
t_a_failed_unit_is_read_as_tried = _stage_sequence
t_an_unlocked_version_starts_nothing = _stage_sequence


def main():
    _stage_sequence()
    t_a_table_refusal_starts_a_table_steward()
    t_the_unit_is_admitted_by_control()
    t_the_worker_writes_new_version_preflight_and_names_failure()
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS)))
        return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
