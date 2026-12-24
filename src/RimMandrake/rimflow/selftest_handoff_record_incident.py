#!/usr/bin/env python3
"""selftest_handoff_record_incident.py - design.md §5.6: incidents go first to Operations, not the Conductor.

Item: RIMMANDRAKE_ACK_INCIDENTS_BY_THEIR_PROGRAM_NOT_BY_HAND (ticket 8 of 10).
Acceptance: a new incident gives an Operations run and no Conductor record; a run end with a plan acknowledges the
incident (and the incident clerk watches its trigger line); an incident that returns to normal before the first run
closes with no record to anyone; a refused Operations run gives one Conductor record.

Offline: every file (ops_watch, dispatcher state, hand-off journal, Conductor log, alarm_routes copy) lives in a temp
directory; the real journal, told ledger and Conductor log are never touched. Exit 0 all pass; 1 a test failed.
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

TMP = tempfile.mkdtemp(prefix="selftest_handoff_record_incident_")
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ["RM_OPS_WATCH_DIR"] = os.path.join(TMP, "ops")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(TMP, "handoffs.jsonl")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.makedirs(os.environ["RM_OPS_WATCH_DIR"], exist_ok=True)
os.makedirs(os.environ["RM_DISPATCHER_STATE"], exist_ok=True)

sys.path[:0] = [HERE, os.path.join(HERE, "..", "Utils"), os.path.join(HERE, "..", "Utils", "ops_core")]
import dispatcher as D  # noqa: E402
import handoff_record as H  # noqa: E402
import incident as IN  # noqa: E402
import ops_watch as OW  # noqa: E402

FAILS = []
H_SEC, M_SEC = 3600, 60
T0 = float(int(time.time()))

SHIPPED = IN.load_table(IN.ROUTES)
PINNED_POLICY = dict(ack_within_min=30, recover_min=60, sustain_min=60, event_quiet_min=420, relapse_h=6,
                     tame_relapses=2, tame_window_h=24, min_step_min=15, status_max_age_min=45, runs_per_hour=2,
                     owner_revisit_min=240, revisit_batch_min=30, revisit_quiet_max_min=1440,
                     revisit_clock_slack_min=2, deep_read_local=None,
                     ladder={"emergency": [45, 60], "distressed": [60, 240]})
PINNED_ROUTES = os.path.join(TMP, "alarm_routes.json")
with open(PINNED_ROUTES, "w", encoding="utf-8") as _f:
    json.dump(dict(SHIPPED, policy=dict(SHIPPED["policy"], **PINNED_POLICY)), _f)
IN.ROUTES = PINNED_ROUTES
os.environ["RIMFLOW_ROUTES"] = PINNED_ROUTES

RULES = OW.load_rules()
OPS_LOG = os.path.join(TMP, "ops_conductor.md")
for _tg in RULES["targets"]:
    if _tg.get("conductor_log"):
        _tg["conductor_log"] = OPS_LOG
BASE = {"accounts.acct.runway": 9.0, "accounts.acct.week_left_pct": 90.0}
SANE = {"seats.idle_with_work_min": 0, "seats.blind": 0, "seats.distressed": 0, "seats.paused": 0, "disk.pool_breach": 0}
SANE.update({t["key"]: 0 for t in RULES["targets"] if t.get("alarm") and t["key"].endswith("blind")})


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  %s" % (detail,)))
    if not cond:
        FAILS.append(name)


class Rig:
    def __init__(self, name):
        self.root = os.path.join(TMP, name)
        os.makedirs(self.root + "/ops", exist_ok=True)
        os.makedirs(self.root + "/state", exist_ok=True)
        self.journal = os.path.join(self.root, "handoffs.jsonl")
        self.log = os.path.join(self.root, "conductor.md")
        open(self.log, "w", encoding="utf-8").close()
        os.environ["RM_OPS_WATCH_DIR"] = self.root + "/ops"
        os.environ["RM_DISPATCHER_STATE"] = self.root + "/state"
        os.environ["RM_HANDOFF_JOURNAL"] = self.journal
        os.environ["RM_CONDUCTOR_LOG"] = self.log
        D.state_root = lambda apply: self.root + "/state"
        self.runs = []
        self.live_window = None
        real = json.load(open(str(FIXTURE_ROOT / "rimflow/dispatcher_schedule.json"), encoding="utf-8"))
        self.sch = dict(real, seats={}, ledger_notes=False, publish=False,
                        signal_watch={"enabled": False}, no_handoff={"conductor_log": self.log},
                        seat_restart={"enabled": False},
                        roles=[dict(r, runs_local=[], quick_checks_local=[], economy_local=None)
                               for r in real["roles"] if r["name"] in ("Operations", "Conductor")])
        self.points, self.ledger = dict(SANE), []
        self.sch["ops_status"] = self.root + "/ops/status.json"
        self.sch.pop("account_pick", None)
        self.sch["helper_budget"] = {"enabled": False}

    def plant(self, now, **points):
        vals = dict(BASE, **self.points)
        vals.update({k.replace("__", "."): v for k, v in points.items()})
        self.points = {k: v for k, v in vals.items() if k not in BASE}

        def one(n, r, c):
            c["known_ids"] = {"X"}
            return {k: (OW.M(v) if not isinstance(v, dict) else v) for k, v in vals.items()}
        for f in OW.ORDER:
            OW.COLLECTORS[f] = lambda n, r, c: {}
        OW.COLLECTORS[OW.ORDER[0]] = one
        OW.run(now=now, rules=RULES, filer=lambda todo, conf: {a["name"]: None for a in todo})

    def obs(self):
        ro = {"ops": lambda: json.load(open(self.sch["ops_status"], encoding="utf-8")), "account": lambda: "acct",
              "unit_state": lambda u: "inactive", "result": lambda r: None, "off": lambda p: None,
              "scope": lambda u: None, "procs": lambda u: [], "ledger": lambda: {"events": [], "world": None},
              "pending_stores": lambda: None, "window_live": lambda n: (n == self.live_window, "test window")}
        inc = D.incident_obs(self.sch)
        inc["events"] = lambda: self.ledger
        return {"paused": None, "agents": {"state": "MEASURED", "sessions": []}, "peek": lambda s: None,
                "events": lambda s, since: [], "consumed": lambda s, r: None, "armed": lambda s: None,
                "alive": lambda p: False, "long_helpers": lambda: [], "roles": ro, "seat_restart": None,
                "login": None, "signals": None, "incident": inc}

    def tick(self, now, plant=True, **points):
        if plant:
            self.plant(now, **points)
        fx = {"role_launch": lambda *a: (True, "launched", {}), "lock": lambda: None,
              "note": lambda *a: (True, ""), "publish": lambda n: None,
              "paused": lambda: None, "off": lambda p: None, "verdicts_append": lambda *a: None}
        acts = D.tick(self.sch, True, obs=self.obs(), now=now, fx=fx)
        self.runs += [a for a in acts if a["do"] == "role_launch"]
        return acts

    def rows(self):
        return [r for r in (IN.read_rows() or []) if r.get("cause") != "roles"
                and not str(r.get("kind")).startswith("role:") and not str(r.get("id")).startswith("roles-")]

    def inc(self):
        return list(IN.fold(self.rows())[0].values())

    def state(self):
        return json.load(open(self.root + "/state/state.json", encoding="utf-8"))

    def asked(self, role):
        r = self.state().get("roles", {}).get(role) or {}
        return r.get("run_now") or r.get("run_now_last")

    def conductor_records(self, now=None):
        t = dt.datetime.fromtimestamp(now or T0, tz=dt.timezone.utc)
        return H.inbox("Conductor", path=self.journal, now=t)

    def ops_records(self, now=None):
        t = dt.datetime.fromtimestamp(now or T0, tz=dt.timezone.utc)
        return H.inbox("Operations", path=self.journal, now=t)


def test_new_incident_gives_operations_run_and_no_conductor_record():
    r = Rig("new_incident")
    r.tick(T0, seats__idle_with_work_min=40)
    incs = r.inc()
    check("new incident opens with Operations as reader",
          len(incs) == 1 and incs[0]["reader"] == "Operations", incs)
    check("new incident launches an Operations run at rung 0",
          any(x["role"] == "Operations" for x in r.runs), r.runs)
    check("no Conductor run and no Conductor record on open",
          not any(x["role"] == "Conductor" for x in r.runs) and not r.conductor_records(T0),
          (r.runs, r.conductor_records(T0)))

    # Past ack_within_min unacked: rung 1 is a fresh Operations run, NOT the Conductor.
    r.tick(T0 + 30 * M_SEC, seats__idle_with_work_min=70)
    x = r.inc()[0]
    iid = x["id"]
    asked_ops = r.asked("Operations")
    asked_cond = r.asked("Conductor")
    check("unacked at 30 min escalates to rung 1 (Operations:fresh), not Conductor",
          x["rung"] == 1 and IN.chain_of(IN.load_table(), x)[1] == "Operations:fresh",
          (x, IN.chain_of(IN.load_table(), x)))
    check("unacked escalation asks a fresh Operations run naming the incident",
          bool(asked_ops) and iid in (asked_ops.get("ids") or []), asked_ops)
    check("unacked escalation asks no Conductor run and writes no Conductor log line",
          asked_cond is None and not any(run["role"] == "Conductor" for run in r.runs)
          and "INCIDENT" not in open(r.log, encoding="utf-8").read(),
          (asked_cond, r.runs, open(r.log, encoding="utf-8").read()))
    check("unacked escalation writes an Operations hand-off record and zero Conductor records",
          len(r.conductor_records(T0 + 30 * M_SEC)) == 0
          and any(rec["about"] == "incident:" + iid and rec["to"] == "Operations"
                  for rec in r.ops_records(T0 + 30 * M_SEC)),
          (r.conductor_records(T0 + 30 * M_SEC), r.ops_records(T0 + 30 * M_SEC)))


def test_self_healing_incident_closes_with_no_record_to_anyone():
    r = Rig("self_heal")
    r.live_window = "test Operations window"
    next(role for role in r.sch["roles"] if role["name"] == "Operations")["window_name"] = r.live_window
    acts = r.tick(T0, seats__idle_with_work_min=40)
    incs = r.inc()
    check("incident opens while its first Operations run is held",
          len(incs) == 1 and incs[0]["state"] == "open" and not r.runs
          and any(a["do"] == "role_hold" and a["role"] == "Operations" and "test window" in a["why"] for a in acts),
          (incs, acts))
    r.tick(T0 + 10 * M_SEC, seats__idle_with_work_min=0)
    r.tick(T0 + 35 * M_SEC, seats__idle_with_work_min=0)
    r.tick(T0 + 75 * M_SEC, seats__idle_with_work_min=0)
    x = r.inc()[0]
    mine = [e for e in H.read_events(r.journal) if e.get("about") == "incident:" + x["id"]]
    check("incident whose readings return to normal before the first run closes with no hand-off record to anyone",
          x["state"] == "closed" and not r.runs and mine == [] and r.conductor_records(T0 + 75 * M_SEC) == [],
          (x, r.runs, mine, r.conductor_records(T0 + 75 * M_SEC)))


def test_ops_run_end_record_acknowledges_and_clerk_watches_trigger():
    r = Rig("ops_end_ack")
    r.tick(T0, seats__idle_with_work_min=40)
    r.tick(T0 + 30 * M_SEC, seats__idle_with_work_min=70)
    iid = r.inc()[0]["id"]
    res = IN.record_read(
        iid, outcome="done",
        plan="restarting stuck seat worker; watch idle minutes",
        trigger="seats.idle_with_work_min > 120",
        unit="rm-role-operations-1001",
        now=T0 + 32 * M_SEC,
        journal=r.journal,
        conductor_log=r.log,
    )
    x = r.inc()[0]
    check("Operations end record has writer Operations, kind 'incident read', outcome done -> to nobody",
          res["record"]["writer"] == "Operations" and res["record"]["kind"] == "incident read"
          and res["record"]["outcome"] == "done" and res["record"]["to"] == "nobody",
          res["record"])
    check("run end with a plan acknowledges the incident with its plan and trigger (no hand ack)",
          x.get("acked_t") == T0 + 32 * M_SEC and x.get("ack_by") == "Operations"
          and x.get("plan") == "restarting stuck seat worker; watch idle minutes"
          and x.get("trigger") == "seats.idle_with_work_min > 120"
          and x.get("auto_ack") is False and x.get("handoff_key") == res["record"]["key"],
          x)
    check("run end with a plan gives zero Conductor records and settles the unacked Operations record",
          r.conductor_records(T0 + 32 * M_SEC) == [] and r.ops_records(T0 + 32 * M_SEC) == [],
          (r.conductor_records(T0 + 32 * M_SEC), r.ops_records(T0 + 32 * M_SEC)))

    # Incident clerk watches the trigger line at owner rung: held while <= 120, crossed at > 120.
    t_owner = T0 + 5 * H_SEC
    IN.append([{"ev": "escalated", "id": iid, "at": IN.iso(t_owner), "t": t_owner, "rung": IN.OWNER_RUNG,
                "rung_t": t_owner, "acked_t": None, "ack_by": None, "plan": None, "recover_by": None,
                "recover_by_t": None, "was_acked": True, "ack_cleared_t": t_owner,
                "revisit_t": t_owner, "revisit_seen_t": t_owner,
                "revisit_read": {"seats.idle_with_work_min": [True, "distressed", 70, True, 0, None]}}])
    IN.record_read(iid, outcome="done", plan="monitoring idle minutes", trigger="seats.idle_with_work_min > 120",
                   unit="rm-role-operations-1002", now=t_owner + 60, journal=r.journal, conductor_log=r.log)
    rows_now = [row for row in (IN.read_rows() or []) if row.get("id") == iid]
    t_due = t_owner + 245 * M_SEC
    st_held = {"t": t_due, "points": {"seats.idle_with_work_min": {"m": "MEASURED", "v": 80, "class": "distressed"}},
               "alarms": {}}
    out_held = IN.step(IN.load_table(), rows_now, st_held, t_due)
    check("incident clerk holds the trigger line from the Operations end record when not crossed",
          any(e.get("ev") == "revisit_quiet" and e.get("clerk") is True for e in out_held["rows"])
          and not out_held["rings"],
          out_held)
    st_cross = {"t": t_due + 60, "points": {"seats.idle_with_work_min": {"m": "MEASURED", "v": 150, "class": "emergency"}},
                "alarms": {}}
    out_cross = IN.step(IN.load_table(), rows_now, st_cross, t_due + 60)
    check("incident clerk triggers a fresh Operations run when the trigger line crosses",
          any(e.get("ev") == "revisited" for e in out_cross["rows"])
          and any(g["how"] == "fresh_run" for g in out_cross["rings"]),
          out_cross)


def test_direct_handoff_record_write_acknowledges_on_next_tick():
    r = Rig("direct_handoff_ack")
    r.tick(T0, seats__idle_with_work_min=40)
    iid = r.inc()[0]["id"]
    rec, what = H.write({
        "writer": "Operations", "ticket": "none", "kind": "incident read", "outcome": "done",
        "about": "incident:" + iid,
        "next_act": IN.format_read_act("drain backlog on worker", "seats.idle_with_work_min > 180"),
        "evidence": "run:rm-role-operations-2001",
    }, path=r.journal, now=dt.datetime.fromtimestamp(T0 + 5 * M_SEC, tz=dt.timezone.utc), conductor_log=r.log)
    check("direct handoff write for Operations incident read routes to nobody",
          what == "new" and rec["to"] == "nobody", (what, rec))
    r.tick(T0 + 10 * M_SEC, seats__idle_with_work_min=50)
    x = r.inc()[0]
    check("next tick consumes the Operations end record from handoffs.jsonl as the ack",
          x.get("acked_t") is not None and x.get("ack_by") == "Operations"
          and x.get("plan") == "drain backlog on worker"
          and x.get("trigger") == "seats.idle_with_work_min > 180"
          and x.get("handoff_key") == rec["key"],
          x)
    check("direct handoff ack produces zero Conductor records",
          r.conductor_records(T0 + 10 * M_SEC) == [], r.conductor_records(T0 + 10 * M_SEC))

    # A second Operations incident read on the same incident (stored as a repeat event after a revisit)
    # still acknowledges with the newer plan and trigger.
    t_rev = T0 + 20 * M_SEC
    IN.append([{"ev": "revisited", "id": iid, "at": IN.iso(t_rev), "t": t_rev, "rung": IN.OWNER_RUNG,
                "rung_t": t_rev, "acked_t": None, "ack_by": None, "plan": None, "trigger": None,
                "recover_by": None, "recover_by_t": None, "ack_cleared_t": t_rev, "revisit_t": t_rev,
                "revisit_seen_t": t_rev}])
    rec2, what2 = H.write({
        "writer": "Operations", "ticket": "none", "kind": "incident read", "outcome": "done",
        "about": "incident:" + iid,
        "next_act": IN.format_read_act("second plan after revisit", "seats.idle_with_work_min > 240"),
        "evidence": "run:rm-role-operations-2002",
    }, path=r.journal, now=dt.datetime.fromtimestamp(t_rev + 60, tz=dt.timezone.utc), conductor_log=r.log)
    r.tick(t_rev + 120, seats__idle_with_work_min=60)
    x2 = r.inc()[0]
    check("a repeat Operations incident read after a revisit acknowledges with the newer plan and trigger",
          what2 == "repeat" and rec2["key"] == rec["key"]
          and x2.get("plan") == "second plan after revisit"
          and x2.get("trigger") == "seats.idle_with_work_min > 240",
          (what2, rec2, x2))


def test_the_runs_own_ack_stands_over_the_ticks_copy_of_it():
    """2026-12-24T03:12Z, accounts-20261123022952: a tick that read told.jsonl between the run's record and the run's ack
    wrote its own ack of that record after it, and the default hour replaced the run's day."""
    r = Rig("ack_race")
    r.tick(T0, seats__idle_with_work_min=40)
    iid = r.inc()[0]["id"]
    before = IN.read_rows()
    res = IN.record_read(iid, outcome="done", plan="wait for the reset", trigger="seats.idle_with_work_min > 180",
                         recover_min=1500, unit="rm-role-operations-3001", now=T0 + 5 * M_SEC, journal=r.journal,
                         conductor_log=r.log)
    late = IN.step(IN.load_table(), before, None, T0 + 5 * M_SEC, handoffs=H.read_events(r.journal))["rows"]
    late = [x for x in late if x.get("ev") == "acked"]
    check("the tick that raced the run did write a copy of its ack", len(late) == 1, late)
    IN.append(late)
    x = r.inc()[0]
    check("the run's own recover_by stands over the tick's later copy",
          x.get("recover_by_t") == res["ack"]["recover_by_t"] == T0 + 1505 * M_SEC, x)
    IN.append([dict(res["ack"], recover_by_t=T0 + 9 * H_SEC)])
    check("a run's own ack after a tick's copy is applied", r.inc()[0].get("recover_by_t") == T0 + 9 * H_SEC, r.inc()[0])


def test_refused_operations_run_gives_one_conductor_record():
    r = Rig("ops_refused")
    r.tick(T0, seats__idle_with_work_min=40)
    r.tick(T0 + 30 * M_SEC, seats__idle_with_work_min=70)
    iid = r.inc()[0]["id"]
    res = IN.record_read(
        iid, outcome="refused", reason="no-tool",
        why="SteveDesktop is offline over Tailscale; Operations cannot inspect its unit",
        unit="rm-role-operations-3001",
        now=T0 + 33 * M_SEC,
        journal=r.journal,
        conductor_log=r.log,
    )
    x = r.inc()[0]
    cond = r.conductor_records(T0 + 33 * M_SEC)
    log = open(r.log, encoding="utf-8").read()
    check("refused Operations run matches row operations-refused -> to Conductor",
          res["record"]["to"] == "Conductor" and res["record"]["route_row"] == "operations-refused",
          res["record"])
    check("refused Operations run gives exactly one Conductor record in the journal inbox",
          len(cond) == 1 and cond[0]["key"] == res["record"]["key"]
          and cond[0]["about"] == "incident:" + iid,
          cond)
    check("refused Operations run writes the bridge line to the Conductor log while conductor_reads_journal is false",
          "NEEDS CONDUCTOR (handoff Operations)" in log and iid in log, log)
    check("refused Operations run does NOT acknowledge the incident",
          x.get("acked_t") is None and x.get("plan") is None, x)
    check("refused Operations run settles the unacked Operations inbox record",
          r.ops_records(T0 + 33 * M_SEC) == [], r.ops_records(T0 + 33 * M_SEC))


def test_launcher_refused_ops_run_also_writes_conductor_record():
    r = Rig("launcher_refused")
    r.tick(T0, seats__idle_with_work_min=40)
    iid = r.inc()[0]["id"]
    st = r.state()
    st.setdefault("roles", {}).setdefault("Operations", {})["run_now_last"] = {
        "by": "DISPATCHER", "ids": [iid], "decided": T0 + 60, "outcome": "refused: daily cap",
    }
    a = {"rows": [], "rings": [], "cursor": len(IN.read_rows() or []),
         "snapshot": {"t": T0 + 61, "at": IN.iso(T0 + 61), "fresh": True, "open": [], "owner": []}}
    pinged = []
    D.incident_execute(a, r.sch, st, r.root + "/state", T0 + 61, lambda *x: None,
                       lambda sc, ev, n: pinged.append(ev))
    cond = r.conductor_records(T0 + 61)
    check("launcher-refused Operations run writes an operations-refused Conductor record",
          len(cond) == 1 and cond[0]["writer"] == "Operations" and cond[0]["outcome"] == "refused"
          and cond[0]["route_row"] == "operations-refused" and cond[0]["about"] == "incident:" + iid,
          (cond, pinged))


def test_cli_incident_read_works_end_to_end():
    r = Rig("cli_read")
    r.tick(T0, seats__idle_with_work_min=40)
    iid = r.inc()[0]["id"]
    cli = os.path.join(HERE, "cli.py")
    env = dict(os.environ, RIMFLOW_SEAT="BENCH", RM_ROLE_UNIT="rm-role-operations-4001",
               RM_OPS_WATCH_DIR=r.root + "/ops", RM_DISPATCHER_STATE=r.root + "/state",
               RM_HANDOFF_JOURNAL=r.journal, RM_CONDUCTOR_LOG=r.log, RIMFLOW_ROUTES=PINNED_ROUTES)
    p1 = subprocess.run(
        [sys.executable, cli, "incident-read", iid, "--plan", "cleaned pool", "--trigger", "disk.pool_breach > 0"],
        cwd=REPO, env=env, capture_output=True, text=True, timeout=30,
    )
    x = r.inc()[0]
    check("rimflow incident-read --plan --trigger acknowledges the incident with no Conductor record",
          p1.returncode == 0 and x.get("plan") == "cleaned pool" and x.get("trigger") == "disk.pool_breach > 0"
          and r.conductor_records(T0 + 60) == [],
          (p1.returncode, p1.stdout, p1.stderr, x, r.conductor_records(T0 + 60)))

    # And refused via CLI on a second incident:
    r2 = Rig("cli_refused")
    r2.tick(T0, seats__idle_with_work_min=40)
    iid2 = r2.inc()[0]["id"]
    env2 = dict(env, RM_OPS_WATCH_DIR=r2.root + "/ops", RM_DISPATCHER_STATE=r2.root + "/state",
                RM_HANDOFF_JOURNAL=r2.journal, RM_CONDUCTOR_LOG=r2.log)
    p2 = subprocess.run(
        [sys.executable, cli, "incident-read", iid2, "--refused", "fix-unknown", "--why", "could not isolate cause"],
        cwd=REPO, env=env2, capture_output=True, text=True, timeout=30,
    )
    cond2 = r2.conductor_records(T0 + 60)
    check("rimflow incident-read --refused writes one Conductor record and does not ack",
          p2.returncode == 0 and len(cond2) == 1 and cond2[0]["route_row"] == "operations-refused"
          and r2.inc()[0].get("acked_t") is None,
          (p2.returncode, p2.stdout, p2.stderr, cond2, r2.inc()))


def _log_firsts(path):
    """The first paragraph of each Conductor log entry after its time, newlines as spaces (measure.log_entries' shape)."""
    out = []
    for e in open(path, encoding="utf-8").read().split("\n\n"):
        e = e.strip("\n")
        if " \u2014 " in e:
            out.append(" ".join(e.split(" \u2014 ", 1)[1].split()))
    return out


def test_conductor_rung_escalation_writes_its_incident_record():
    # RIMMANDRAKE_MOVE_WRITERS_TO_HANDOFF_FORM_SINGLY: a rung-0 incident whose reader is the Conductor (refusals-*)
    # wrote the old DISPATCHER ESCALATION line with no hand-off record (2026-12-08T06:27:43Z and 20:24:22Z on Archmagi),
    # so the daily assessment put writer `incident` back to shadow. Its record must carry the line's text, go to the
    # Conductor (so the old line stays while the Conductor reads the log), and keep the line when the writer is live.
    r = Rig("conductor_rung")
    with open(os.path.join(r.root, "handoff_writers.json"), "w", encoding="utf-8") as f:
        json.dump({"writers": {"incident": {"state": "live", "since": "2026-01-01T00:00:00Z", "why": "t", "by": "t"}},
                   "last": {}}, f)
    iid = "refusals-20261208202422"
    ring = {"id": iid, "how": "quick_run", "reader": "Conductor", "seat": None, "cause": "refusals",
            "metrics": ["refusals.nothing_could_pass"],
            "text": "INCIDENT %s (distressed, rung 0, Conductor): REFUSAL_NOTHING_COULD_EVER_PASS. rimflow incidents; "
                    "rimflow ack %s --plan \"<next>\"." % (iid, iid)}
    st = {"incident": {"held": []}}
    real_run = D.incident_run
    D.incident_run = lambda *a, **k: "launched"
    try:
        D._incident_rings({"rings": [ring]}, r.sch, st, T0, D.conductor_log, None, [], [], [], {})
    finally:
        D.incident_run = real_run
    recs = [x for x in H.state(H.read_events(r.journal)).values() if x["writer"] == "incident"]
    check("a Conductor-rung incident escalation writes one incident record", len(recs) == 1, recs)
    firsts = [f for f in _log_firsts(r.log) if f.startswith("DISPATCHER ESCALATION (incident:%s)" % iid)]
    check("the old Conductor line is still written (the record goes to the Conductor)", len(firsts) == 1,
          open(r.log, encoding="utf-8").read())
    if recs and firsts:
        x = recs[0]
        check("the record is about the incident, routes to the Conductor, not a gap",
              x["about"] == "incident:" + iid and x["to"] == "Conductor" and x.get("route_row") not in ("gap", None), x)
        check("the record's kind is the Conductor-escalation kind (not unacked: that row goes to Operations)",
              x["kind"] == D.INCIDENT_ESC_KIND and x["route_row"] == "incident-to-conductor", x)
        evs = [e for e in H.read_events(r.journal) if e.get("key") == x["key"] and e.get("text")]
        check("the record carries the old line's text, so census matches the line",
              any(" ".join(e["text"].split()) == firsts[0] for e in evs), (evs, firsts))
    # an escalation about the incident machinery itself (no ring) is also the incident writer's line
    D.conductor_log(r.sch, {"kind": "incident:denied", "why": "Operations run for x refused",
                            "raise_first": "An incident run was denied."}, T0 + 60)
    recs = [x for x in H.state(H.read_events(r.journal)).values() if x["writer"] == "incident"]
    check("an incident:denied escalation writes an incident record too", len(recs) == 2, recs)


def main():
    try:
        for fn in (
            test_new_incident_gives_operations_run_and_no_conductor_record,
            test_self_healing_incident_closes_with_no_record_to_anyone,
            test_ops_run_end_record_acknowledges_and_clerk_watches_trigger,
            test_direct_handoff_record_write_acknowledges_on_next_tick,
            test_the_runs_own_ack_stands_over_the_ticks_copy_of_it,
            test_refused_operations_run_gives_one_conductor_record,
            test_launcher_refused_ops_run_also_writes_conductor_record,
            test_cli_incident_read_works_end_to_end,
            test_conductor_rung_escalation_writes_its_incident_record,
        ):
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                FAILS.append("%s: %s: %s" % (fn.__name__, type(e).__name__, e))
                print("FAIL %s: %s: %s" % (fn.__name__, type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED (%d): %s" % (len(FAILS), "; ".join(FAILS)))
        return 1
    print("ALL PASS (%s)" % os.path.basename(__file__))
    return 0


if __name__ == "__main__":
    sys.exit(main())
