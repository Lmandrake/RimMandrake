#!/usr/bin/env python3
"""One simulated day of the decider's whole path: queue, router choice, launch, run end, journal line, hand-off, climb.

It runs the REAL code of list_dispatch.tick (the Workshop lane, the Codex and Gemini lane, the plan, the bundles, the
climb), whole_jobs.record_end, gemini_lane.run, control (route marks, alarms), route_journal and handoff_record, against
a fake clock, fake machines, fake meters and fake launchers, in a temporary state folder. It never starts a run, never
writes the live ledger or control store, and never rings a real alarm.

What it copies and does not run (named in every report, `COPIES`):
 - the launch of a Claude run: the real `list_dispatch.launch` starts `detached_helper.py launch` (a systemd unit). The
   fake door runs the real route-journal start line of detached_helper (`_journal_detached_start`) and nothing else;
 - the end of a Claude run: the fake door calls the real `_journal_detached_end` and writes the hand-off record with the
   real `handoff_record.write`, but with the fields that detached_helper's end code states (a copy of those fields);
 - the model's work: each run has a scripted fate (lands, fails its check, is killed, is left open, cannot start).

Usage:  python3 router_day.py day <scenario> [--binds on|off] [--json]      (scenarios: ordinary, gemini_down,
        account_line, climb_up, climb_top, bundle_member_fails)
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Isolation first: every state folder the real code writes is a temporary one. A selftest process refuses live paths.
_TMP = os.environ.get("RM_ROUTER_DAY_DIR") or tempfile.mkdtemp(prefix="router_day_")
os.environ["RM_UNDER_SELFTEST"] = "1"
for _k, _v in (("RM_LIST_DISPATCH_DIR", "list_dispatch"), ("RM_DISPATCHER_STATE", "dispatcher"),
               ("RM_OPS_WATCH_DIR", "ops_watch"), ("RM_WORK_BUNDLE_DIR", "work_bundles"),
               ("RM_REFUSAL_DIR", "refusal")):
    os.environ[_k] = os.path.join(_TMP, _v)
    os.makedirs(os.environ[_k], exist_ok=True)
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(_TMP, "conductor.md")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(_TMP, "handoffs.jsonl")
os.environ["RM_ROUTE_JOURNAL"] = os.path.join(_TMP, "route_journal.jsonl")
os.environ["RM_CONTROL_DB"] = os.path.join(_TMP, "control.db")

import codex_lane as CL  # noqa: E402
import control as C  # noqa: E402
import effort as EF  # noqa: E402
import gemini_lane as GL  # noqa: E402
import handoff_record as HR  # noqa: E402
import left_open_continue as LOC  # noqa: E402
import list_dispatch as LD  # noqa: E402
import refusal_contract as RC  # noqa: E402
import route_journal as RJ  # noqa: E402
import work_router as R  # noqa: E402

PAC = dt.timezone(dt.timedelta(hours=-8))
T0 = dt.datetime(2026, 12, 8, 8, 0, tzinfo=PAC).timestamp()
ARCH, STEVE = R.ARCH, R.STEVE
CHECK = "cmd:python3 src/RimMandrake/rimflow/selftest_some_tool.py"

DEFAULT_BINDS = [True]
DEFAULT_CLIMB = [True]
COPIES = [
    "the launch of a Claude run (a fake door runs detached_helper._journal_detached_start, not the systemd launch)",
    "the end of a Claude run (a fake door runs detached_helper._journal_detached_end and writes the hand-off record with "
    "handoff_record.write; the fields are a copy of what detached_helper's end code states)",
    "the model's work (each run has a scripted fate)",
    "the ledger state of a ticket (handoff_record.ledger_state is replaced by a reading of the sim's own open and closed "
    "tickets: open until the sim closes it; live reads the ledger's events)",
    "the account meters and the load of each machine (fixed numbers a scenario sets; work_router.plan and "
    "list_dispatch.decide read them through the same door as live)",
]


def hhmm(t):
    return dt.datetime.fromtimestamp(t, PAC).strftime("%H:%M")


def make_item(**kw):
    d = {"state": "open", "effect": CHECK, "verdict": "fails", "out": "FAIL t_x", "title": "Fix the tool",
         "mod_work": {"mod": None}, "mod": None, "off": False, "held": False, "blocked": False, "wait_until": None,
         "claimed": None, "home": "pipeline:tools", "events": 3, "depth": 0, "needs": "offline"}
    d.update(kw)
    return d


def meter(left, line=None, state="MEASURED"):
    return dict(state=state, left=left, stale=False, periods=[], session={}, **({"line": line} if line is not None else {}))


class Day:
    """The fake world and the real tick."""

    def __init__(self, name, binds=None, climb=None):
        binds = DEFAULT_BINDS[0] if binds is None else binds
        climb = DEFAULT_CLIMB[0] if climb is None else climb
        self.name, self.binds, self.climb = name, binds, climb
        self.now = T0
        self.items = {}          # iid -> facts item
        self.fate = {}           # iid -> function(run) -> scripted end
        self.live = {}           # unit -> run
        self.runs = {}           # iid -> {"live": [unit], "ended": [unit], "system": {}}
        self.all_runs = []       # every run, in start order
        self.steps = []          # plain-words narrative lines
        self.needs = []          # lines that reached the Conductor through the lane's own door
        self.alarms = []
        self.accounts = {"steven": meter(80.0, 20.0), "codex": meter(80.0, 25.0), GL.POOL: meter(85.0, 60.0)}
        self.claude_account = "steven"
        self.load = 1.0
        self.agy_present = True
        self.gemini_room = True
        self.codex_room = True
        self.unit_seq = 0
        self.tick_no = 0
        self.slots = {ARCH: 4, STEVE: 2}
        self.conductor_lines = []
        self.job_check = {}      # iid -> function(run)->(verdict, detail) read at a whole job's end
        self.closed = set()
        self.takes = set()
        self.member_fate = {}
        self.last_rd = None
        self._last = {}
        self.ended_units = {}
        self.agy_runner_ok = True
        self.reset_state()
        HR.ledger_state = lambda iid, *a, **k: (None if iid not in self.items else "done" if iid in self.closed else "open")
        self.idle_s = 0.0
        self._tick_at = None
        C.init(os.environ["RM_CONTROL_DB"])
        self.cfg = self._cfg()
        self.writers_live()

    # ---- the world ------------------------------------------------------------------------------------------------
    def reset_state(self):
        """Each Day starts from empty state folders and empty journals (all of them under the temporary folder)."""
        for k in ("RM_LIST_DISPATCH_DIR", "RM_DISPATCHER_STATE", "RM_OPS_WATCH_DIR", "RM_WORK_BUNDLE_DIR", "RM_REFUSAL_DIR"):
            shutil.rmtree(os.environ[k], ignore_errors=True)
            os.makedirs(os.environ[k], exist_ok=True)
        os.makedirs(os.path.join(os.environ["RM_DISPATCHER_STATE"], "detached"), exist_ok=True)    # detached_helper's root
        for k in ("RM_CONDUCTOR_LOG", "RM_HANDOFF_JOURNAL", "RM_ROUTE_JOURNAL", "RM_CONTROL_DB"):
            for suffix in ("", "-wal", "-shm", ".lock"):
                try:
                    os.remove(os.environ[k] + suffix)
                except OSError:
                    pass
        for name in ("handoff_writers.json",):
            try:
                os.remove(os.path.join(os.path.dirname(os.environ["RM_HANDOFF_JOURNAL"]), name))
            except OSError:
                pass

    def writers_live(self):
        """Live Archmagi has every hand-off writer `live` (its handoff_writers.json, read 2026-12-07 22:55 PST: 21 writers
        switched to live by hand, none back to shadow). The sim's own writers file starts from the table's shadow state,
        so each writer is switched live in it, as live."""
        table = HR.load_routes()
        for writer in table["writers"]:
            if table["writers"][writer] != "live":
                HR.set_writer(writer, "live", "the sim mirrors live: every writer is live", "router_day", table=table)

    def _cfg(self):
        c = LD.load_cfg()
        c["codex_lane"] = dict(c.get("codex_lane") or {}, enabled=True, gemini=True, climb=self.climb)
        c["hosts"] = {}
        c["claude_pause"] = {"on": False}
        c["max_live"] = 6
        c["bundle_hold_h"] = 0
        return c

    def file(self, iid, **kw):
        self.items[iid] = make_item(**kw)

    def say(self, text):
        self.steps.append("%s  %s" % (hhmm(self.now), text))

    # ---- the doors the real tick calls -----------------------------------------------------------------------------
    def snapshot(self, bundles):
        """The router's snapshot, in the shape work_router.snapshot gives. A copy of that shape: checked against one
        live reading by `check_snapshot_shape`."""
        arch_ok = self.gate_ok()
        gemini_ok = self.gemini_room and self.agy_present
        arch = dict(live_account=self.claude_account, free_slots=self.slots[ARCH], gate=arch_ok[0],
                    gate_why=None if arch_ok[0] else arch_ok[1], load=self.load, load_open=True, slots_stale=False,
                    gemini_account=GL.POOL if self.gemini_room else None,
                    gemini_why=None if self.gemini_room else "Archmagi Gemini slots are full")
        steve = dict(live_account=self.claude_account, free_slots=self.slots[STEVE], gate=arch_ok[0],
                     gate_why=None if arch_ok[0] else arch_ok[1], load=self.load, load_open=True, slots_stale=False,
                     gemini_account=None, gemini_why="Gemini CLI or sign-in marker is missing")
        accounts = {"codex": dict(self.accounts["codex"], provider="Codex"),
                    self.claude_account: dict(self.accounts[self.claude_account], provider="Claude"),
                    GL.POOL: dict(self.accounts[GL.POOL], provider="Gemini")}
        snap = dict(schema=1, at=self.now, accounts=accounts, machines={ARCH: arch, STEVE: steve},
                    lanes={"Codex": {"slots": {"build": 4 if self.codex_room else 0, "review": 2}, "states": {}, "tickets": {}},
                           "Claude": {"ready": len(bundles), "running": 0}, "Outside reviewer": {"open": 0}},
                    offers=[], bundles=bundles, waits=[], runs=[], errors={})
        del gemini_ok
        return snap

    def gate_ok(self):
        left = self.accounts[self.claude_account]["left"]
        line = self.accounts[self.claude_account]["line"]
        if left <= line:
            return False, "NO: %s has %.0f%% left, at or under its %.0f%% line" % (self.claude_account, left, line)
        return True, "yes: %s has %.0f%% left" % (self.claude_account, left)

    def fx(self):
        day = self

        def router_plan(bundles):
            rows = R.plan(day.snapshot(bundles))
            day.last_plan = rows
            return {"rows": rows}

        def claude_launch(iid, model, cap, brief, seat, mod, **kw):
            return day.start_claude(iid, model, kw.get("effort"), kw.get("host") or ARCH, brief)

        def whole_launch(iid, job_dir):
            return day.start_whole(iid, job_dir)

        def facts(st):
            return day.facts()

        def codex_alive(unit):
            run = day.live.get(unit)
            return True if run else False

        def whole_unit_end(unit):
            run = day.ended_units.get(unit)
            return run["end"] if run else {"result": "?", "ended_at": day.now}

        def end_check(iid):
            fn = day.job_check.get(iid)
            return fn(iid) if fn else ("fails", "FAIL t_x")

        return {
            "facts": facts, "account": lambda: day.gate_ok(), "launch": claude_launch,
            "codex_notice": lambda: {}, "codex_advice": lambda: {"state": "OK", "why": "yes: codex has room"} if day.codex_room else {"state": "NO", "why": "NO: codex is at its line"},
            "codex_launch": whole_launch, "codex_alive": codex_alive, "whole_unit_end": whole_unit_end,
            "codex_remote_launch": lambda host, packet: (1, "no remote in the sim", None),
            "codex_remote_read": lambda host, attempt: None,
            "patch_check": lambda path: (True, ""), "need": lambda text, now: (day.needs.append(text), LD.conductor_need(text, now)),
            "gemini_first": lambda: True, "gemini_advice": lambda: {"state": "OK", "why": "yes: agy has room"} if day.gemini_room else {"state": "NO", "why": "NO: agy is at its line"},
            "claude_for_mod_builds": lambda: False, "gemini_available": lambda: day.gemini_room,
            "agy_pools": lambda now: {}, "gemini_desktop_takes": lambda: set(day.takes),
            "whole_room": lambda host, provider: dict(load=day.load, cores=14), "whole_records": lambda: ([], {}),
            "routed_files": lambda iid, paths, take: None, "owned_paths": lambda iid, brief: [],
            "note": lambda iid, text: 0, "router_binds": lambda: day.binds, "router_plan": router_plan,
            "end_check": end_check, "enabled": lambda: day.climb,
            "usable": lambda provider: day.provider_usable(provider),
            "to_claude": lambda iid, why: (day.say("the climb hands %s to the Claude lane: %s" % (iid, why[:90])) or (0, "ok")),
            "conductor": lambda *a: day.conductor_lines.append("EFFORT LADDER: %s" % (a[1].get("why") if len(a) > 1 and isinstance(a[1], dict) else a)),
            "provider_order": lambda iid, frm, to, why: (0, "ordered %s" % to),
            "control_db": os.environ["RM_CONTROL_DB"], "alarm_fn": lambda *a, **k: day.alarms.append((hhmm(day.now), a[:2] if a else k)),
            "clear_alarm_fn": lambda *a, **k: None, "sync": lambda: (True, "IN SYNC"),
            "route_probe": lambda mark: C.probe_route(mark, runner=day.probe_runner, stat_fn=lambda _p: True),
        }

    def probe_runner(self, argv, **kw):
        import subprocess
        if self.agy_present:
            return subprocess.CompletedProcess(argv, 0, stdout="agy 1.5.25\n", stderr="")
        raise FileNotFoundError(2, "No such file or directory", argv[0])

    def members_of(self, iid):
        try:
            data = json.load(open(os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json"), encoding="utf-8"))
            rec = ((data.get("codex_lane") or {}).get("items") or {}).get(iid) or {}
            return list((rec.get("request") or {}).get("bundle_members") or rec.get("bundle_members") or [iid])
        except (OSError, ValueError):
            return [iid]

    def provider_usable(self, provider):
        if provider == "codex":
            return self.codex_room
        if provider == "gemini":
            return self.gemini_room
        return True

    def facts(self):
        return {"items": {i: dict(v) for i, v in self.items.items() if i not in self.closed},
                "runs": {i: dict(r) for i, r in self.runs.items()}, "other_live": 0,
                "systems": {i: v.get("home") for i, v in self.items.items()}, "bundles_live": {}, "join": {},
                "onboard": None, "load": self.load, "cores": 14, "recent": None, "hosts": {}, "pool": None, "games": None}

    # ---- starts -------------------------------------------------------------------------------------------------------
    def new_unit(self, prefix):
        self.unit_seq += 1
        return "%s-%s-%03d" % (prefix, hhmm(self.now).replace(":", ""), self.unit_seq)

    def start_claude(self, iid, model, effort, host, brief):
        import detached_helper as DH
        unit = self.new_unit("rm-detached")
        rec = dict(item=iid, model=model, effort=effort, account=self.claude_account, by_program="list_dispatch",
                   env={"RM_WORK_KIND": "build"}, at=self.now, why_chosen="the Workshop lane")
        DH._journal_detached_start(rec, unit, self.now, machine=host)
        run = dict(unit=unit, item=iid, provider="claude", model=model, effort=effort, host=host, started=self.now,
                   rec=rec, n=sum(1 for r in self.all_runs if r["item"] == iid) + 1)
        self.live[unit] = run
        self.all_runs.append(run)
        self.runs[iid] = {"live": [unit], "ended": [], "system": {}}
        self.say("START  %s on Claude %s/%s on %s (unit %s)" % (iid, model, effort or "default", host, unit))
        return 0, "DETACHED " + unit, unit

    def start_whole(self, iid, job_dir):
        with open(os.path.join(job_dir, "job.json"), encoding="utf-8") as f:
            packet = json.load(f)
        prov = packet.get("provider") or "codex"
        unit = self.new_unit("rm-whole")
        run = dict(unit=unit, item=iid, provider=prov, model=packet.get("model"), effort=packet.get("effort"),
                   host=ARCH, started=self.now, job=job_dir, packet=packet,
                   n=sum(1 for r in self.all_runs if r["item"] == iid) + 1)
        if prov == "gemini" and not self.agy_present:
            run["duration"] = 60      # the program is missing: the unit fails within a minute of its start
        self.live[unit] = run
        self.all_runs.append(run)
        self.max_live_gemini = max(getattr(self, "max_live_gemini", 0),
                                   sum(1 for r in self.live.values() if r["provider"] == "gemini"))
        self.say("START  %s on %s %s/%s (whole job, unit %s)" % (iid, prov.capitalize(), run["model"], run["effort"] or "default", unit))
        return 0, "ok", unit



    # ---- the end of a run ---------------------------------------------------------------------------------------------
    DURATION = {"claude": 40 * 60, "gemini": 30 * 60, "codex": 25 * 60}

    def due(self):
        return [r for r in list(self.live.values())
                if self.now - r["started"] >= (r.get("duration") or self.DURATION.get(r["provider"], 1800))]

    def fate_of(self, run):
        fn = self.fate.get(run["item"]) or self.fate.get("*")
        return fn(run) if fn else "lands"

    def finish_due(self):
        for run in self.due():
            self.end_run(run, self.fate_of(run))

    def result_block(self, iid, status, sha=None, nxt="none"):
        sample = open(os.path.join(REPO, "Transient", "result_sample.txt")).read() if False else SAMPLE_RESULT
        text = sample.replace("RIMMANDRAKE_A_ONE", iid)
        if status != "DONE":
            text = text.replace("STATUS: DONE", "STATUS: " + status).replace("LANDED: 1234567abcdef", "LANDED: none")
            text = text.replace("NEXT: none", "NEXT: " + nxt)
            text = text.replace("GREEN at 1234567abcdef", "RED at 89abcde0123456")
        return text

    def end_run(self, run, fate):
        iid, unit = run["item"], run["unit"]
        self.live.pop(unit, None)
        run["ended"] = self.now
        if run["provider"] == "claude":
            self.end_claude(run, fate)
        else:
            self.end_whole(run, fate)

    def end_whole(self, run, fate):
        import gemini_lane as GL_
        iid, unit, job = run["item"], run["unit"], run["job"]
        if run["provider"] == "gemini" and not self.agy_present:
            fate = "void_agy"
        end = {"result": "success", "ended_at": self.now}
        result = None
        if fate in ("lands", "check_fails", "left_open"):
            status = "DONE" if fate == "lands" else "LEFT OPEN"
            with open(os.path.join(job, "RESULT.md"), "w", encoding="utf-8") as f:
                f.write(self.result_block(iid, status))
            # the real work() writes outcome "done" for a routed (direct) job, and the lane's own check verdict ("holds" | "fails")
            # for a list-first Gemini job (GL.run's record): the sim writes each as the real code does
            try:
                direct = bool(json.load(open(os.path.join(job, "job.json"), encoding="utf-8")).get("direct"))
            except (OSError, ValueError):
                direct = True
            oc = "done" if (direct or run["provider"] != "gemini") else ("holds" if fate == "lands" else "fails")
            result = dict(item=iid, state="whole_returned", outcome=oc, at=self.now,
                          why="%s finished in %s" % (run["provider"].capitalize(), job), result_path=job)
            self.job_check[iid] = (lambda _i, _f=fate: ("holds", "") if _f == "lands" else ("fails", "FAIL t_x"))
            for member in self.members_of(iid)[1:]:
                mf = self.member_fate.get(member, "lands")
                if mf == "lands":
                    self.closed.add(member)
                    self.say("END    member %s of the bundle led by %s: its check holds; closed" % (member, iid))
                else:
                    self.say("END    member %s of the bundle led by %s: its check still fails; it stays open" % (member, iid))
            if fate == "lands":
                self.closed.add(iid)
                self.say("END    %s on %s: the check holds, the work landed, the ticket closes" % (iid, run["provider"].capitalize()))
            else:
                self.say("END    %s on %s %s/%s: the run ended and the check still FAILS" % (iid, run["provider"].capitalize(), run["model"] or "default", run["effort"] or "default"))
        elif fate == "killed":
            end = {"result": "signal/killed", "ended_at": self.now, "state": "killed"}
            self.say("END    %s on %s: the unit was killed by the system" % (iid, run["provider"].capitalize()))
        elif fate == "void_agy":
            clone = os.path.join(_TMP, "clone_" + unit)
            os.makedirs(clone, exist_ok=True)

            def missing(argv, **kw):
                raise FileNotFoundError(2, "No such file or directory", argv[0])
            result = GL_.run(clone, "work " + iid, run["model"] or GL_.DEFAULT_MODEL, job, "cmd:true", runner=missing,
                             canary=lambda c: {"ok": True, "harness": "agy", "host": ARCH}, machine=ARCH,
                             control_db=os.environ["RM_CONTROL_DB"], now=self.now,
                             alarm_fn=lambda *a, **k: self.alarms.append((hhmm(self.now), "route alarm")))
            result = dict(result, item=iid, at=self.now)
            self.say("END    %s on Gemini: the program agy was not found; the run is void" % iid)
        else:
            raise ValueError("unknown fate " + fate)
        if result is not None:
            with open(os.path.join(job, "result.json"), "w", encoding="utf-8") as f:
                json.dump(result, f)
            self.journal_lane_end(run, job, result)
        self.ended_units[unit] = {"end": end, "run": run}

    def journal_lane_end(self, run, job, result):
        """COPY of codex_lane.work()'s done(): a list-first (not direct) job writes its own route-journal end line;
        a routed (direct) job's end line comes from whole_jobs.record_end, which the real lane tick calls. Checked
        against the live journal by selftest_accept_router_sim_shapes.copy_matches_live_reading."""
        import gemini_lane as GL_
        import job_result as JR
        import route_journal as RJ
        try:
            packet = json.load(open(os.path.join(job, "job.json"), encoding="utf-8"))
        except (OSError, ValueError):
            return
        if packet.get("direct") or result.get("state") == "void":
            return
        prov = run["provider"]
        jmodel = run["model"] or (GL_.DEFAULT_MODEL if prov == "gemini" else None)
        rf = JR.read_for_end(job_dir=job)
        oc, cause, sha = RJ.classify_lane_end(packet, result["state"], result.get("why"), more=result, result_fields=rf)
        RJ.safe_record_end(unit=run["unit"], job=run["item"], kind=packet.get("kind") or "build", machine=ARCH,
                           harness="agy" if prov == "gemini" else prov, provider=prov, model=jmodel,
                           effort=packet.get("effort"), account=GL_.pool_of(jmodel) if prov == "gemini" else "codex",
                           outcome=oc, cause=cause, landed_sha=sha, usage=RJ.read_job_usage(job), launch_source="codex_lane",
                           now=self.now)

    def end_claude(self, run, fate):
        import detached_helper as DH
        iid, unit = run["item"], run["unit"]
        rec = dict(run["rec"], unit=unit, status="done", result="success (simulated)", model=run["model"],
                   effort=run["effort"], host=run["host"], at=run["started"])
        if fate == "lands":
            st, got = "success (simulated)", {"state": "done", "rest": {"unit": unit, "sha": "abc1234def"}}
            self.closed.add(iid)
            left_open = False
        elif fate in ("check_fails", "left_open"):
            st, got = "success (simulated)", {"state": "open", "notes": []}
            left_open = fate == "left_open"
        elif fate == "killed":
            st, got = "killed (SIGKILL)", {"state": "open"}
            left_open = False
        else:
            raise ValueError("unknown fate " + fate)
        raw = DH.end_raw(rec, st, got, [], left_open, False, None, "none", "simulated final message", self.now)
        DH.write_end_record(raw, self.now, result_text=self.result_block(iid, "DONE" if fate == "lands" else "LEFT OPEN"))
        DH._journal_detached_end(rec, unit, st, got, [], left_open, False, None, "", None, self.now,
                                 rep_full=self.result_block(iid, "DONE" if fate == "lands" else "LEFT OPEN"))
        runs = self.runs.setdefault(iid, {"live": [], "ended": [], "system": {}})
        runs["live"] = [u for u in runs["live"] if u != unit]
        runs["ended"].append(unit)
        if fate == "killed":
            runs["system"][unit] = "killed (the machine stopped the unit)"
        stp = os.path.join(os.environ["RM_LIST_DISPATCH_DIR"], "state.json")
        try:
            data = json.load(open(stp, encoding="utf-8"))
            for a in (data.get("items") or {}).get(iid, {}).get("attempts") or []:
                if a.get("unit") == unit and left_open:
                    a["next"] = "LEFT OPEN: the check still fails"
                elif a.get("unit") == unit:
                    a["next"] = None
            LD._write(stp, data)
        except (OSError, ValueError):
            pass
        word = {"lands": "the check holds and the ticket closes", "check_fails": "the check still fails",
                "left_open": "the run left the work open", "killed": "the system killed the run"}[fate]
        self.say("END    %s on Claude %s/%s: %s" % (iid, run["model"], run["effort"] or "default", word))

    # ---- the loop ---------------------------------------------------------------------------------------------------------
    def tick(self):
        self.finish_due()
        self.tick_no += 1
        rd = LD.tick(self.cfg, True, fx=self.fx(), now=self.now)
        for iid, row in sorted((rd.get("items") or {}).items()):
            key = (row.get("decision"), (row.get("why") or "")[:100])    # cut-ok: a repeat-suppression key, never stored
            if self._last.get(iid) != key:
                self._last[iid] = key
                if row.get("decision") not in ("launched", "codex_sent", "gemini_sent", "router_sent"):
                    self.say("WAIT   %s: %s: %s" % (iid, row.get("decision"), (row.get("why") or "")[:150]))    # cut-ok: a console line of the day simulation
                else:
                    self.say("PLAN   %s: %s: %s" % (iid, row.get("decision"), (row.get("why") or "")[:170]))    # cut-ok: a console line of the day simulation
        self.last_rd = rd
        started_now = any(r["started"] == self.now for r in self.all_runs)
        waiting = [i for i in self.items if i not in self.closed]
        if self._tick_at is not None and waiting and not self.live and not started_now:
            self.idle_s += self.now - self._tick_at
        self._tick_at = self.now
        return rd

    def run_for(self, hours, step_min=10):
        end = self.now + hours * 3600
        while self.now < end:
            self.tick()
            self.now += step_min * 60

    # ---- the readings -------------------------------------------------------------------------------------------------
    def readings(self):
        j = RJ.read_entries()
        hs = HR.read_events() if os.path.exists(os.environ["RM_HANDOFF_JOURNAL"]) else []
        recs = [e for e in hs if isinstance(e, dict)]
        starts = [e for e in j]
        # Each later launch overlaps any earlier run of the ticket that had yet to end.
        prior_runs = {}
        dups = 0
        for run in self.all_runs:
            prior = prior_runs.setdefault(run["item"], [])
            dups += sum("ended" not in other or run["started"] < other["ended"] for other in prior)
            prior.append(run)
        outs = [str(e.get("outcome")) for e in starts]
        real = [r for r in recs if r.get("writer") != "handoff_assess"]
        reasons = {}
        for iid, row in sorted(((self.last_rd or {}).get("items") or {}).items()):
            if iid not in self.closed and not any(r["item"] == iid and r["unit"] in self.live for r in self.all_runs):
                reasons[iid] = "%s: %s" % (row.get("decision"), (row.get("why") or "")[:120])    # cut-ok: a console line of the day simulation
        return dict(jobs_started=len(self.all_runs),
                    landed_at_first_start=outs.count("landed at first start"),
                    landed_after_a_climb=outs.count("landed after a climb"),
                    failed=outs.count("failed"),
                    waiting_with_reasons=reasons,
                    idle_hours=round(self.idle_s / 3600.0, 2),
                    conductor_bound_records=sum(1 for r in real if r.get("to") in HR.KEEPS_OLD_LINE),
                    max_live_gemini=getattr(self, "max_live_gemini", 0),
                    starts=len(self.all_runs), journal_lines=len(starts),
                    journal_outcomes=sorted({str(e.get("outcome")) for e in starts}),
                    handoff_records=len(real), duplicate_starts=dups,
                    alarms=len(self.alarms), conductor_lines=len(self.conductor_lines),
                    waiting=sorted(i for i in self.items if i not in self.closed and not any(r["item"] == i for r in self.all_runs)),
                    closed=sorted(self.closed))


SAMPLE_RESULT = """RESULT: RIMMANDRAKE_A_ONE
STATUS: DONE
SUMMARY: The ticket lane now reads the hold of a ticket from one function.
LANDED: 1234567abcdef
ACCEPTANCE: python3 src/RimMandrake/rimflow/selftest_some_tool.py | RED at before the change | GREEN at 1234567abcdef
UNIT: src/RimMandrake/rimflow/selftest_some_tool.py::t_hold_is_read | the promise that the lane reads one hold | RED FIRST: yes
STAYS GREEN: src/RimMandrake/rimflow/selftest_some_tool.py::t_plain_ticket_starts | a ticket with no hold still starts
PROMISE PAGE: design/specs/x/boundary.md | 1
CHANGED: src/RimMandrake/rimflow/some_tool.py | the hold is read from one function
SWITCH: none | SHIPPED: none | ON: none | OFF: git revert 1234567abcdef
LIVE: python3 src/RimMandrake/rimflow/some_tool.py status | the hold is read | 8:30 AM PST
NOT SEEN LIVE: a hold on a second machine | READ IT WITH: python3 src/RimMandrake/rimflow/some_tool.py status --host SteveDesktop
UNTESTED: none
DIFFERENT FROM THE TICKET: none
FRESH READ: SEALED src/RimMandrake/rimflow/some_tool.py
IF IT BREAKS: a held ticket starts anyway; the most costly wrong result is a start on a held mod | LOOK AT: src/RimMandrake/rimflow/some_tool.py
NEXT: none
"""


# ---- the scenarios ---------------------------------------------------------------------------------------------------------
PRESENT_QUEUE = [
    # (id, what it is, how the live lane held it at 22:45 PST 2026-12-07 (Archmagi reading.json)
    ("OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC", "take"), ("OPS_SENSE_FAMILY_READING_RESTORE_XAOE", "take"),
    ("RIMMANDRAKE_FIX_LOOK_SCOPING_UNTOUCHED_PASSED_ITEMS", "take"),
    ("RIMMANDRAKE_SPEED_PIPE_WHY_PYTHON_PARSE_THREE_SECONDS_OF_SIX", "take"),
    ("RIMMANDRAKE_ENACT_GPT_STREAMLINE_REVIEW_TRUST_NOT_SUSPICION", "owed"),
    ("RIMMANDRAKE_SORT_OLD_BUILT_ITEMS_CHECK_REVERTS_BEFORE_CLOSING_212", "owed"),
    ("RIMMANDRAKE_REVIEW_RULE_FILE_LENGTH_CEILING_HE_LEFT_OFF", "owed"),
    ("RIMMANDRAKE_AUTOBUILD_PYRELANDS_SIX_BARS_LEFT", "stage3"), ("RIMMANDRAKE_AUTOBUILD_FLOWWORKS_FOUR_BARS_LEFT", "stage3"),
    ("RIMMANDRAKE_DRAIN_ROOT_CLAUDE_MD_BACK_TO_RULE_LINES", "owed"),
    ("RIMMANDRAKE_CLEAR_BLOCK_ON_FINISHED_TICKET_BY_PROGRAM", "plain"),
    ("RIMMANDRAKE_QUIET_CLONE_RETURN_NOTICE_WITH_NOTHING_LEFT", "plain"),
]


def present_queue(day):
    """The tickets of the live queue at 22:45 PST 2026-12-07 that the lane could start or must hold, with the hold that
    the live lane gave each (a copy of that reading: the ids and their holds, not their text)."""
    for iid, what in PRESENT_QUEUE:
        if what == "take":
            day.file(iid, home="pipeline:" + iid[:12])
            day.takes.add(iid)
        elif what == "owed":
            day.file(iid, kind="owed", home="pipeline:" + iid[:12])
        else:
            day.file(iid, home="pipeline:" + iid[:12])


def arrivals(day, hours=12, every_min=45):
    """New ready tickets through the day (an assumed arrival: one every 45 minutes; the measured hand dispatches per day
    were 20, 10, 13 and 24 on 12-04 to 12-07, so 16 in 12 hours is in that range [guess ~60%])."""
    kinds = ["plain", "plain", "gemini", "path", "plain", "plain", "path", "gemini"]
    t, n = 0, 0
    out = []
    while t < hours * 60:
        out.append((t, "RIMMANDRAKE_DAY_TICKET_%02d" % n, kinds[n % len(kinds)]))
        n += 1
        t += every_min
    return out


def fate_for(seed):
    """A fixed fate by ticket number and run number: lands at the first run (6 of 8), the check fails once then lands
    (1 of 8), the run is killed by the system once then lands (1 of 8) [guess ~50%: the measured share of jobs landed at
    the first start was 4 of 6, 21 of 41 and 36 of 97 on 12-05, 12-06 and 12-07]."""
    def f(run):
        n = int(run["item"][-2:]) if run["item"][-2:].isdigit() else 0
        if run["n"] > 1:
            return "lands"
        return {1: "check_fails", 5: "killed"}.get(n % 8, "lands")
    return f


def scenario_ordinary(binds=None):
    d = Day("ordinary", binds=binds)
    d.cfg["claude_pause"] = {"on": True, "reason": "his order of about 12:05 AM PST 2026-12-06: shift the majority of the work to Gemini now"}
    d.accounts["steven"] = meter(33.0, 30.0)
    d.accounts["codex"] = meter(19.0, 25.0)
    d.accounts[GL.POOL] = meter(62.2, 0.0)
    d.codex_room = False
    present_queue(d)
    d.fate["*"] = fate_for(1)
    plan = arrivals(d)
    t0 = d.now
    pending = list(plan)
    while d.now < t0 + 12 * 3600:
        while pending and t0 + pending[0][0] * 60 <= d.now:
            _, iid, kind = pending.pop(0)
            kw = dict(home="pipeline:" + iid[-2:])
            if kind == "gemini":
                kw["provider"] = "gemini"
            if kind == "path":
                kw["effect"] = "path-has:design/x.md::y"
            d.file(iid, **kw)
        d.tick()
        d.now += 10 * 60
    return d


def scenario_gemini_down(claude_pause=True):
    d = Day("gemini_down")
    d.cfg["claude_pause"] = {"on": claude_pause, "reason": "the pause of 12-06"}
    d.accounts["steven"] = meter(60.0, 30.0)
    d.accounts[GL.POOL] = meter(62.2, 0.0)
    d.codex_room = False
    d.fate["*"] = lambda run: "lands"
    t0 = d.now
    for n in range(12):
        d.items  # arrivals
    plan = [(i * 30, "RIMMANDRAKE_DOWN_TICKET_%02d" % i, "gemini" if i in (3, 7) else "plain") for i in range(12)]
    pending = list(plan)
    while d.now < t0 + 8 * 3600:
        if abs(d.now - (t0 + 2 * 3600)) < 1:
            d.agy_present = False
            d.say("EVENT  the program agy goes missing on Archmagi (its PATH loses ~/.local/bin)")
        if abs(d.now - (t0 + 5 * 3600)) < 1:
            d.agy_present = True
            d.say("EVENT  the program agy is back on Archmagi")
        while pending and t0 + pending[0][0] * 60 <= d.now:
            _, iid, kind = pending.pop(0)
            d.file(iid, home="pipeline:" + iid[-2:], **({"provider": "gemini"} if kind == "gemini" else {}))
        d.tick()
        d.now += 10 * 60
    return d


SCENARIOS = {"ordinary": scenario_ordinary, "gemini_down": scenario_gemini_down}


def _drive(d, hours, arrivals_=(), events=(), step_min=10, spend_claude=0.0):
    """Tick the day. arrivals_: (minute, id, kwargs). events: (minute, text, fn). spend_claude: points that one Claude
    start takes off the live account (a copy of the meter's fall; the live rate was 1.4 points an hour at 22:50)."""
    t0 = d.now
    pend, evs = sorted(arrivals_, key=lambda a: a[0]), sorted(events, key=lambda e: e[0])
    seen_starts = 0
    while d.now < t0 + hours * 3600:
        while evs and t0 + evs[0][0] * 60 <= d.now:
            _, text, fn = evs.pop(0)
            d.say("EVENT  " + text)
            fn()
        while pend and t0 + pend[0][0] * 60 <= d.now:
            _, iid, kw = pend.pop(0)
            d.file(iid, **kw)
        d.tick()
        new_claude = sum(1 for r in d.all_runs[seen_starts:] if r["provider"] == "claude")
        seen_starts = len(d.all_runs)
        if new_claude and spend_claude:
            acct = d.accounts[d.claude_account]
            acct["left"] = max(0.0, acct["left"] - spend_claude * new_claude)
            d.say("METER  %s has %.0f%% left (line %.0f%%)" % (d.claude_account, acct["left"], acct["line"]))
        d.now += step_min * 60
    return d


def scenario_account_line():
    """One Claude account reaches its leave line while work waits. The Gemini pool is at its line and Codex is under
    its line, so Claude is the only open route; the account falls 3 points for each Claude start."""
    d = Day("account_line")
    d.cfg["claude_pause"] = {"on": False}
    d.accounts["steven"] = meter(37.0, 30.0)
    d.accounts[GL.POOL] = meter(0.0, 0.0)
    d.accounts["codex"] = meter(19.0, 25.0)
    d.gemini_room = False
    d.codex_room = False
    d.fate["*"] = lambda run: "lands"
    arr = [(0, "RIMMANDRAKE_LINE_TICKET_%02d" % i, dict(home="pipeline:L%02d" % i)) for i in range(8)]

    def reset():
        d.accounts["steven"] = meter(95.0, 30.0)
    _drive(d, 6, arr, [(240, "the steven account resets to 95% left (its reset)", reset)], spend_claude=3.0)
    return d


def scenario_climb(top=False, claude_fate="check_fails"):
    """A stuck run climbs one step and succeeds (top=False), or fails at each level to the top (top=True)."""
    d = Day("climb_top" if top else "climb_once")
    d.cfg["claude_pause"] = {"on": False}
    d.accounts["steven"] = meter(80.0, 30.0)
    d.accounts[GL.POOL] = meter(85.0, 0.0)
    d.accounts["codex"] = meter(19.0, 25.0)
    d.codex_room = False       # Codex is under its leave line (19% left, line 25%), as live
    iid = "RIMMANDRAKE_CLIMB_TICKET_00"
    if top:
        d.fate["*"] = lambda run: ("check_fails" if run["provider"] != "claude" else claude_fate)
    else:
        d.fate["*"] = lambda run: "check_fails" if run["n"] == 1 else "lands"
    d.file(iid)
    _drive(d, 14, [], [])
    return d


def scenario_bundle(lead_fails=False):
    """A work bundle of five tickets of one system, started as one Gemini job; one member fails its check."""
    d = Day("bundle_lead_fails" if lead_fails else "bundle_member_fails")
    d.cfg["claude_pause"] = {"on": True, "reason": "the pause of 12-06"}
    d.accounts[GL.POOL] = meter(85.0, 0.0)
    d.codex_room = False
    ids = ["RIMMANDRAKE_BUNDLE_TICKET_%02d" % i for i in range(5)]
    for i in ids:
        d.file(i, home="pipeline:bundle")
    failing = ids[0] if lead_fails else ids[3]
    d.member_fate[failing] = "check_fails"
    d.fate["*"] = lambda run: ("check_fails" if (run["item"] == failing and run["n"] == 1) else "lands")
    d.fate_member_first = failing
    _drive(d, 6, [], [])
    return d


def scenario_burst():
    """Twelve Gemini tickets wait at one moment and the Gemini route is open: how many Gemini jobs run at once."""
    d = Day("burst")
    d.cfg["claude_pause"] = {"on": True, "reason": "the pause of 12-06"}
    d.accounts[GL.POOL] = meter(85.0, 0.0)
    d.codex_room = False
    d.fate["*"] = lambda run: "lands"
    for i in range(12):
        d.file("RIMMANDRAKE_BURST_TICKET_%02d" % i, home="pipeline:b%02d" % i)
    _drive(d, 2, [], [])
    return d


SCENARIOS.update({"burst": scenario_burst, "account_line": scenario_account_line, "climb_once": lambda: scenario_climb(False),
                  "climb_top": lambda: scenario_climb(True), "climb_top_left_open": lambda: scenario_climb(True, "left_open"),
                  "bundle_member_fails": lambda: scenario_bundle(False), "bundle_lead_fails": lambda: scenario_bundle(True)})


SETTINGS = ("router.binds", "climb")


def report(d, out=sys.stdout, steps=True):
    if steps:
        out.write("\n".join(d.steps) + "\n")
    r = d.readings()
    out.write("jobs started: %d\n" % r["jobs_started"])
    out.write("landed at first start: %d\n" % r["landed_at_first_start"])
    out.write("landed after a climb (the next attempt used a stronger model or another provider): %d\n" % r["landed_after_a_climb"])
    out.write("failed: %d\n" % r["failed"])
    out.write("waiting at the end: %d\n" % len(r["waiting_with_reasons"]))
    for iid, why in r["waiting_with_reasons"].items():
        out.write("  %s: %s\n" % (iid, why))
    out.write("idle hours (something waits and nothing runs): %s\n" % r["idle_hours"])
    out.write("records that go to the Conductor: %d\n" % r["conductor_bound_records"])
    out.write("duplicate starts (two runs of one ticket at once): %d\n" % r["duplicate_starts"])
    out.write("most Gemini jobs at once: %d\n" % r["max_live_gemini"])
    out.write("COPIES the simulation holds instead of running real code:\n")
    for c in COPIES:
        out.write("  - %s\n" % c)
    return r


def parse_settings(pairs):
    """--set key=value -> {key: bool}; a key outside SETTINGS is refused by name."""
    out = {}
    for pair in pairs or ():
        key, _, value = pair.partition("=")
        if key not in SETTINGS or value not in ("on", "off", "true", "false"):
            raise SystemExit("--set takes one of %s as key=on|off, got %r" % (", ".join(SETTINGS), pair))
        out[key] = value in ("on", "true")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    day = sub.add_parser("day")
    day.add_argument("cases", nargs="+", choices=sorted(SCENARIOS))
    day.add_argument("--binds", choices=("on", "off"), default=None)
    day.add_argument("--set", dest="settings", action="append", default=[], metavar="KEY=on|off")
    day.add_argument("--quiet", action="store_true", help="print the readings, not the steps")
    day.add_argument("--json", action="store_true", help="print the reports as a JSON array")
    a = ap.parse_args(argv)
    st = parse_settings(a.settings)
    if a.binds is not None:
        st.setdefault("router.binds", a.binds == "on")
    binds = st.get("router.binds", True)
    saved_binds, saved_climb = DEFAULT_BINDS[0], DEFAULT_CLIMB[0]
    DEFAULT_BINDS[0], DEFAULT_CLIMB[0] = binds, st.get("climb", True)
    reports = []
    try:
        for name in a.cases:
            d = SCENARIOS[name]()
            if a.json:
                row = dict(d.readings(), scenario=name, router_binds=d.binds, climb=d.climb, copies=COPIES)
                if not a.quiet:
                    row["steps"] = d.steps
                reports.append(row)
            else:
                print("== %s (router.binds %s)" % (name, "on" if d.binds else "off"))
                report(d, out=sys.stdout, steps=not a.quiet)
    finally:
        DEFAULT_BINDS[0], DEFAULT_CLIMB[0] = saved_binds, saved_climb
    if a.json:
        print(json.dumps(reports))
    return 0


if __name__ == "__main__":
    sys.exit(main())
