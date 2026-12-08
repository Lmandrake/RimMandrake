#!/usr/bin/env python3
"""Discrete events around the production Router and launch guards. No live effects."""
import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import shlex
import sys
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import work_router as R  # noqa: E402
import control as C  # noqa: E402
import start_check as SC  # noqa: E402

AP, AU, CL, LD = R.AP, R.AU, R.CL, R.LD
ARCH, STEVE = R.ARCH, R.STEVE
EPOCH = AP.stamp("2026-12-01T09:30:00-08:00")
DAY = 86400
HOURS5 = 5 * 3600
LIVE = {"sending", "running", "unknown", "saving", "hung"}

_BASE_CFG = None
_ROUTES_TABLE = None


# Every piece of logic copied by the simulator instead of calling live I/O-bound production helpers.
# Each entry is listed in `day` output and checked against the real production code by `verify_copied_logic()`.
COPIED_LOGIC = (
    {
        "name": "capacity_check",
        "sim_fn": "Simulation.capacity",
        "real_fn": "work_router.machines_of (free_slots = min(max_live - live, pool_more))",
        "why": "computes free host slots and clone pool room in memory without live systemd or clone-pool disk reads",
        "check_case": "clone-room / live-and-built-slots",
    },
    {
        "name": "wait_reason_projection",
        "sim_fn": "Simulation.wait_reason",
        "real_fn": "list_dispatch.lane_hold + start_check.check_facts",
        "why": "projects hold, lane_hold, dependency, dated-wait and claim gates over in-memory tickets without live ledger reads",
        "check_case": "desktop-take-and-parked-tickets",
    },
    {
        "name": "account_gate_follower",
        "sim_fn": "Simulation.account_gate",
        "real_fn": "account_plan.can_use + account_plan.notice_refusal",
        "why": "evaluates follower machine account notices in memory without reading live account_notice.json from disk",
        "check_case": "follower-drain-and-fresh-notice",
    },
)


def _sim_load_cfg():
    """Load list_dispatch defaults from the frozen settings fixture without touching any live control store."""
    global _BASE_CFG
    if _BASE_CFG is not None:
        return deepcopy(_BASE_CFG)
    import settings_source as SS

    fixture = SS.PIPELINE_FIXTURE / "rimflow" / "list_dispatch.json"
    _BASE_CFG = json.loads(fixture.read_text(encoding="utf-8"))
    return deepcopy(_BASE_CFG)


def _load_routes_table():
    """Read handoff_routes.json once (read-only repo data)."""
    global _ROUTES_TABLE
    if _ROUTES_TABLE is None:
        import handoff_record as HR
        _ROUTES_TABLE = HR.load_routes()
    return _ROUTES_TABLE


def parse_setting_value(raw):
    """Parse a CLI `--set key=value` string into bool, int, float or str."""
    if not isinstance(raw, str):
        return raw
    s = raw.strip()
    low = s.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if low in ("none", "null"):
        return None
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


def parse_sets(pairs):
    """Parse a list of `key=value` strings into a dict."""
    out = {}
    for pair in pairs or ():
        if "=" not in pair:
            raise ValueError(f"--set expects key=value, got {pair!r}")
        key, val = pair.split("=", 1)
        key = key.strip()
        if not key:
            raise ValueError(f"--set key cannot be empty in {pair!r}")
        out[key] = parse_setting_value(val)
    return out


def _default_model_and_effort(provider, model=None, effort=None, kind="plain"):
    import effort as EF
    prov = str(provider or "").strip().lower()
    if prov == "gemini":
        if not model:
            start = EF.route_start("gemini", 1)
            model = start[0] if start else "gemini-4-neon-high"
            effort = effort or (start[1] if start else "high")
        elif not effort:
            rt = EF.route("gemini", model, None)
            effort = rt[2] if rt else "high"
        return model, effort
    if prov == "codex":
        if not model:
            start = EF.route_start("codex", 1)
            model = start[0] if start else "gpt-6.1-sol"
            effort = effort or (start[1] if start else "high")
        else:
            effort = effort or "high"
        return model, effort
    if prov == "claude":
        if not model:
            model = "sonnet" if kind == "test" else "opus"
        effort = effort or EF.level(model)
        return model, effort
    return model, effort


@dataclass
class Pool:
    weekly: float
    short: float
    reset: float
    short_reset: float
    sample: dict | None = None


@dataclass
class Machine:
    account: str
    cores: int
    load: float | None = 1
    clones: int = 6
    slots: int = 2
    up: bool = True
    skew: int = 0
    gemini: bool = False
    codex: bool = False
    control: set = field(default_factory=set)
    views: dict = field(default_factory=dict)
    follows: bool = False
    notice: dict | None = None
    stopped: set = field(default_factory=set)


@dataclass
class Attempt:
    id: int
    host: str
    provider: str
    pool: str
    members: tuple
    game: str | None
    state: str
    end: bool = False
    unseen_end: str | None = None
    model: str | None = None
    effort: str | None = None
    started_at: float = 0.0
    ended_at: float | None = None
    climbed: bool = False
    handoff: dict | None = None
    climb_decision: dict | None = None


class Simulation:
    def __init__(self, epoch=EPOCH, settings=None):
        self.epoch = self.now = epoch
        self.policy = AP.first_plan()
        self.cfg = _sim_load_cfg()
        self.hosts = {
            # Gemini starts off by default so Dec 1 Claude/Codex scenarios test those pools unless a case turns Gemini on.
            ARCH: Machine("system", 14, slots=self.cfg["max_live"], gemini=False, codex=True),
            STEVE: Machine("system", 18, slots=self.cfg["hosts"][STEVE]["max_live"]),
        }
        self.games = {"ArchBig": ARCH, "ArchSmall": ARCH, "Steve1": STEVE, "Steve2": STEVE}
        self.pools = {
            name: Pool(75, 100, epoch + (3600 if name == "codex" else 2 * DAY), epoch + HOURS5)
            for name in ("system", "lukas", "steven", "codex")
        }
        self.tickets = {}
        self.offers = {}
        self.attempts = {}
        self.attempt_history = {}
        self.decisions = []
        self.stop_evidence = []
        self.holds = set()
        self.pauses = set()
        self.game_holders = {}
        self.ending = set()
        self.trace = []
        self.starts = 0
        self.waited = {}
        self.erased = Counter()
        self.usable_erased = Counter()
        self.burn_rates = {}
        self.overspent = Counter()
        self.violations = []
        self.codex_state = {}
        # New-shape state (2026-12-07 one-decider): bound lanes, lane_hold, handoff records, climb, day metrics.
        self.settings = {"router.binds": False}
        self.router_binds = False
        self.route_marks_on = True
        self.route_marks = []
        self.desktop_takes = set()
        self.handoff_records = []
        self.conductor_records = []
        self.climb_history = []
        self.duplicate_starts = 0
        self.plan_disagreements = 0
        self.landed_first_start = 0
        self.landed_after_climb = 0
        self.failed_runs = 0
        self.idle_machine_s = {ARCH: 0.0, STEVE: 0.0}
        self.idle_account_s = {name: 0.0 for name in ("system", "lukas", "steven", "codex", "agy")}
        self.lane_state = {"items": {}, "codex_lane": {"items": {}}}
        self._last_wait_reasons = {}
        self._claude_pause_override = None
        self._bundle_hold_h_override = None
        for pool in self.pools:
            self.sample(pool)
        if settings:
            for k, v in settings.items():
                self.set_setting(k, v)

    def set_setting(self, key, value):
        val = parse_setting_value(value) if isinstance(value, str) else value
        self.settings[key] = val
        if key == "router.binds":
            self.router_binds = bool(val)
        elif key == "router.route_marks":
            self.route_marks_on = bool(val)
        elif key in ("machine_load_per_core", "load_line", "load.line", "load_per_core"):
            self.cfg["machine_load_per_core"] = float(val)
        elif key == "max_live":
            self.cfg["max_live"] = int(val)
            self.hosts[ARCH].slots = int(val)
        elif key in ("codex_lane.max_live", "codex.max_live"):
            self.cfg.setdefault("codex_lane", {})["max_live"] = int(val)
        elif key in ("codex_lane.climb", "climb"):
            self.cfg.setdefault("codex_lane", {})["climb"] = bool(val)
        elif key == "bundle_hold_h":
            self._bundle_hold_h_override = float(val)
            self.cfg["bundle_hold_h"] = float(val)
        elif key == "claude_pause":
            self._claude_pause_override = bool(val)
            self.cfg["claude_pause"] = {"on": bool(val)}
        elif key.startswith("hosts."):
            parts = key.split(".")
            if len(parts) == 3 and parts[1] in self.hosts:
                hname, attr = parts[1], parts[2]
                if attr == "max_live":
                    self.hosts[hname].slots = int(val)
                    self.cfg.setdefault("hosts", {}).setdefault(hname, {})["max_live"] = int(val)
                elif attr in ("load", "clones", "slots", "up", "gemini", "codex", "account"):
                    setattr(self.hosts[hname], attr, val)

    def set(self, key, value):
        self.set_setting(key, value)
        self.record("set", value, key)

    def record(self, action, value, item):
        self.trace.append([self.now - self.epoch, action, value, item])

    def _ticket_lane_item(self, iid, host=ARCH):
        t = self.tickets[iid]
        dep = t["depends"]
        dep_open = bool(dep and not self.tickets.get(dep, {}).get("done"))
        off = self._ticket_off(iid, host)
        effect = t.get("effect")
        if effect is None and t.get("has_check", True):
            effect = "cmd:selftest_case.py" if t["kind"] == "test" else "path-has:design/sim.md::ok"
        return {
            "state": "done" if t["done"] else "open",
            "title": t["title"],
            "home": t["home"],
            "needs": t["needs"],
            "provider": t["provider"],
            "effect": effect,
            "verdict": "holds" if t["done"] else "fails",
            "off": off,
            "held": False,
            "blocked": dep_open,
            "waits_on": [dep] if dep_open else [],
            "wait_until": t["until"],
            "direct": t.get("direct"),
            "claimed": t.get("claimed"),
            "kind": t.get("ledger_kind"),
            "model": t.get("model"),
            "effort": t.get("effort"),
            "reserved": t.get("reserved"),
            "events": 3,
            "depth": 0,
            "mod_work": {"mod": None},
        }

    def _ticket_off(self, iid, host=ARCH):
        t = self.tickets[iid]
        m = self.hosts[host]
        if iid in m.stopped:
            return "stopped"
        if {"pipe", f"item:{iid}", t["home"]} & m.control or t["kind"] in self.pauses:
            return "held"
        return None

    def _lane_hold_reason(self, iid, host=ARCH):
        it = self._ticket_lane_item(iid, host)
        return LD.lane_hold(iid, it, takes=self.desktop_takes)

    def _can_use_host(self, iid, host_name):
        t = self.tickets[iid]
        m = self.hosts[host_name]
        if not m.up or m.load is None:
            return False
        if t.get("host_no", {}).get(host_name):
            return False
        if LD.machine_load(self.cfg, m.load, m.cores)[0]:
            return False
        if t["needs"] != "offline" and host_name != ARCH:
            return False
        want = t.get("provider")
        if want == "codex":
            return bool(m.codex) and self._clone_room(host_name) > 0
        if want == "gemini":
            return bool(m.gemini) and self._clone_room(host_name) > 0
        if want == "claude":
            return self.capacity(host_name) > 0
        return self.capacity(host_name) > 0 or ((m.gemini or m.codex) and self._clone_room(host_name) > 0)

    def _can_use_account(self, iid, pool_name):
        t = self.tickets[iid]
        want = t.get("provider")
        if pool_name == "codex":
            if want not in (None, "codex"):
                return False
            if t["needs"] != "offline":
                return False
            return any(m.up and m.codex and not LD.machine_load(self.cfg, m.load, m.cores)[0]
                       for m in self.hosts.values())
        if pool_name == "agy":
            if want not in (None, "gemini"):
                return False
            if t["needs"] != "offline":
                return False
            return any(m.up and m.gemini and not LD.machine_load(self.cfg, m.load, m.cores)[0]
                       for m in self.hosts.values())
        # Claude account pools: system, lukas, steven
        if want not in (None, "claude"):
            return False
        return any(m.up and m.account == pool_name and self.capacity(h) > 0
                   and not LD.machine_load(self.cfg, m.load, m.cores)[0]
                   for h, m in self.hosts.items())

    def _account_open(self, pool_name):
        if pool_name == "agy":
            return any(m.up and m.gemini for m in self.hosts.values())
        frame, stale = self.facts(ARCH)
        if pool_name == "codex":
            if stale:
                return False
            gate, _ = AP.can_use(self.policy, frame, "codex")
            return gate == AP.OK
        for h, m in self.hosts.items():
            if m.up and m.account == pool_name:
                f, _ = self.facts(h)
                gate, _ = self.account_gate(h, f, pool_name)
                if gate == AP.OK:
                    return True
        return False

    def _accumulate_idle(self, dt):
        if dt <= 0 or not self.tickets:
            return
        waiting_ready = [iid for iid in self.tickets if self.wait_reason(iid, ARCH) is None]
        if not waiting_ready:
            return
        live_by_host = Counter(a.host for a in self.attempts.values() if a.state in LIVE)
        live_by_pool = Counter(a.pool for a in self.attempts.values() if a.state in LIVE)
        for hname, m in self.hosts.items():
            if live_by_host[hname] == 0 and any(self._can_use_host(iid, hname) for iid in waiting_ready):
                self.idle_machine_s[hname] = self.idle_machine_s.get(hname, 0.0) + dt
        for pname in list(self.idle_account_s):
            if live_by_pool[pname] == 0 and self._account_open(pname):
                if any(self._can_use_account(iid, pname) for iid in waiting_ready):
                    self.idle_account_s[pname] += dt

    def advance(self, at):
        if at < self.now:
            raise ValueError("events must arrive in time order")
        if at > self.now:
            self._accumulate_idle(at - self.now)
        self.now = at
        for name, pool in self.pools.items():
            while pool.reset <= at:
                self.erased[name] += pool.weekly
                line = AP.line_in_force(self.policy, name, pool.reset - 1, pool.reset)
                if line is not None:
                    self.usable_erased[name] += max(0, pool.weekly - line)
                pool.weekly, pool.reset = 100, pool.reset + AP.WEEK
            while pool.short_reset <= at:
                pool.short, pool.short_reset = 100, pool.short_reset + HOURS5

    def meter(self, pool, weekly, short=100, reset=None, short_reset=None):
        p = self.pools[pool]
        p.weekly, p.short = weekly, short
        if reset is not None:
            p.reset = self.epoch + reset
        if short_reset is not None:
            p.short_reset = self.epoch + short_reset

    def sample(self, pool, age=0, wrong=None, missing=False, host=ARCH, source="MEASURED", frame_age=0):
        p = self.pools[pool]
        at = self.now - age + self.hosts[host].skew
        weekly = p.weekly if wrong is None else wrong
        p.sample = None if missing else {
            "ts": AP.iso(self.now - frame_age), "measured_at": AP.iso(at), "source": source, "week_pct_used": 100 - weekly,
            "published_at": self.now - frame_age,
            "week_resets_at": AP.iso(p.reset), "session_pct_used": 100 - p.short,
            "session_resets_at": AP.iso(p.short_reset),
        }

    def codex(self):
        sample = self.pools["codex"].sample
        if sample is None:
            return AP.reading(None, self.now), False
        at = sample["published_at"]
        measured = sample["source"] == "MEASURED"
        left = 100 - sample["week_pct_used"]
        row = dict(left=left, last_left=left, age_min=(at - AP.stamp(sample["measured_at"])) / 60,
                   reset=AP.stamp(sample["week_resets_at"]), ok=measured, state=sample["source"],
                   burn_h=self.burn_rates.get("codex"))
        timed = dict(at=at, codex=row)
        with patch.object(R, "object_file", return_value=timed), \
                patch.object(R.AS, "read_codex", return_value=None):
            return R.codex_reading(self.now)

    def facts(self, host):
        m = self.hosts[host]
        raw = {name: AU.derive_record(p.sample, self.now) for name, p in self.pools.items()
               if name != "codex" and p.sample is not None}
        codex, stale = self.codex()
        frame = dict(now=self.now, live=m.account, rows=raw, codex=codex, load=m.load,
                     ncpu=m.cores, notice=m.notice, burn_h=self.burn_rates.get(m.account),
                     runs=[a for a in self.attempts.values() if a.host == host and a.state in LIVE] if m.up else None)
        return frame, stale

    def notice(self, host, state="normal", drain=False, account_end=False, blind=False):
        m = self.hosts[host]
        m.follows = True
        m.notice = dict(at=AP.iso(self.now + m.skew), account=m.account, state=state, drain=drain,
                        account_end=account_end, could_not_look=blind, rev=self.policy["rev"])

    def account_gate(self, host, frame, pool):
        m = self.hosts[host]
        if not m.up:
            return AP.COULD_NOT_LOOK, R.CNL
        if pool == m.account and m.follows:
            if not AP.fresh_record(m.notice, self.now) or m.notice.get("account") != pool:
                return AP.COULD_NOT_LOOK, f"{R.CNL}: account notice is missing or stale"
            refusal = AP.notice_refusal(m.notice, self.now)
            if refusal:
                return AP.NO, refusal
        return AP.can_use(self.policy, frame, pool)

    def _clone_room(self, host):
        m = self.hosts[host]
        runs = [a for a in self.attempts.values() if a.host == host]
        return max(0, m.clones - sum(a.state in LIVE | {"built"} for a in runs))

    def capacity(self, host):
        m = self.hosts[host]
        runs = [a for a in self.attempts.values() if a.host == host]
        slots = m.slots - sum(a.state in LIVE for a in runs)
        clones = m.clones - sum(a.state in LIVE | {"built"} for a in runs)
        return max(0, min(slots, clones))

    def host_facts(self, name):
        m = self.hosts[name]
        if not m.up:
            return {}
        frame, _ = self.facts(name)
        gate, reason = self.account_gate(name, frame, m.account)
        count = sum(a.host == name and a.state in LIVE for a in self.attempts.values())
        clones = max(0, m.clones - sum(a.host == name and a.state in LIVE | {"built"} for a in self.attempts.values()))
        return dict(live=count, max_live=m.slots, pool_more=clones, gate=gate == AP.OK, gate_why=reason,
                    load=m.load, cores=m.cores, left=AP.readings_of(frame).get(m.account, {}).get("left"),
                    codex=dict(load=m.load, cores=m.cores, tools=m.codex, pool=m.codex and clones > 0))

    def snapshot(self, host=ARCH, item=None, bundles=None):
        import gemini_lane
        import test_process
        import whole_jobs

        frame, stale = self.facts(ARCH)
        errors = {}
        accounts = R.account_rows(self.policy, frame, frame["rows"], frame["codex"], stale, self.now, errors, agy={})
        arch, steve = self.hosts[ARCH], self.hosts[STEVE]
        dispatch = dict(at=self.now, machines={name: self.host_facts(name) for name in self.hosts},
                        items={})
        notice = steve.notice if steve.follows else {"at": AP.iso(self.now), "account": steve.account}
        load = R.PR.value(arch.load) if arch.up and arch.load is not None else R.PR.could_not_look("load unavailable")
        remote = R.PR.value(notice) if steve.up else R.PR.could_not_look("SteveDesktop unreachable")
        gemini = R.PR.value("agy") if arch.up and arch.gemini else R.PR.empty()
        lane = {"items": {iid: {"state": "sent", "kind": "gemini", "host": None if a.host == ARCH else a.host}
                          for iid, a in self.attempts.items() if a.state in LIVE and a.provider == "Gemini"}}
        steve_room = ({"load": steve.load, "cores": steve.cores, "why": None}
                      if steve.up and steve.gemini else {"why": "Gemini CLI or sign-in marker is missing"})
        with patch.object(LD, "load_now", return_value=load), \
                patch.object(R, "object_file", return_value=remote), \
                patch.object(R, "gemini_account", return_value=gemini), \
                patch.object(R.CL, "saved_status", return_value=lane), \
                patch.object(R.CL, "desktop_landed", return_value={}), \
                patch.object(gemini_lane, "desktop_room", return_value={"why": "Work Desktop not simulated"}), \
                patch.object(test_process, "under_test", return_value=False), \
                patch.object(whole_jobs, "read_room", return_value=steve_room):
            machines = R.machines_of(dispatch, self.cfg, frame if arch.up else None, self.policy, self.now, errors)
        candidates, items, waits = {}, {}, []
        for iid, ticket in sorted(self.tickets.items(), key=lambda pair: (pair[1]["priority"], pair[1]["filed"], pair[0])):
            if item is not None and iid != item:
                continue
            status = self.wait_reason(iid, host)
            if status:
                waits.append(dict(item=iid, state=status, why=status, until=ticket.get("until")))
                continue
            view = self.hosts[host].views.get(iid)
            if view is None:
                continue
            it = R.model.Item(iid, 0)
            it.title, it.provider = view["title"], view["provider"]
            it.home, it.needs = {"home": view["home"]}, view["needs"]
            it.effect = "cmd:selftest_case.py" if view["kind"] == "test" else None
            items[iid] = it
            candidates[iid] = {"decision": "judge" if view.get("blind_judge") else "launch",
                               "stage": "ready", "model": view.get("model"),
                               "host_no": view["host_no"]}

        def prose(iid, _module):
            return "Work: read-only" if self.hosts[host].views[iid]["kind"] == "read" else ""

        with patch.object(R.order_signals, "prose_text", side_effect=prose), \
                patch.object(R.MW, "mods", return_value=set()), \
                patch.object(R.MW, "reading", side_effect=R.MW.of), \
                patch.object(LD, "_game_pause_setting", return_value={"on": False, "reason": "", "advancing_mods": []}), \
                patch.object(CL, "desktop_takes", return_value=set(self.desktop_takes)):
            projected = R.offer_rows(items, {"items": candidates}, {}, self.cfg, self.now, errors)
        by_item = {row["item"]: row for row in projected}
        offers = []
        for iid in candidates:
            if iid not in by_item:
                continue
            extra = {k: self.tickets[iid][k] for k in ("role", "reserved", "climb", "routes_tried", "effort")
                     if self.tickets[iid].get(k) is not None}
            lh = self._lane_hold_reason(iid, host)
            if lh:
                extra["lane_hold"] = lh
            offers.append(dict(by_item[iid], picture=self.tickets[iid]["kind"] == "graphical", **extra))
        cx = Counter(a.provider for a in self.attempts.values() if a.state in LIVE)
        snap = dict(schema=1, at=self.now, accounts=accounts, machines=machines, offers=offers, waits=waits,
                    burn_mode=AP.burn_mode(self.policy, frame),
                    route_marks=list(self.route_marks) if self.route_marks_on else [],
                    runs=[], errors=errors, lanes={
                        "Codex": {"slots": {"build": max(0, CL.lane_cfg(self.cfg)["max_live"] - cx["Codex"])},
                                  "states": {}, "tickets": {}},
                        "Claude": {"ready": len(offers), "running": cx["Claude"]}, "Outside reviewer": {"open": 0},
                    })
        if bundles is not None:
            snap["bundles"] = bundles
        return snap

    def file(self, item, kind="plain", provider=None, title="Ready work", needs="offline",
             home="pipeline:simulator", depends=None, until=None, priority=0, hosts=None, host_no=None, pilot=False,
             model=None, blind_judge=False, role=None, reserved=None, climb=None, routes_tried=None,
             effort=None, desktop_take=False, direct=None, claimed=None, ledger_kind=None,
             effect=None, has_check=True):
        self.tickets[item] = dict(kind=kind, title=title, provider=provider, needs=needs, home=home,
                                  depends=depends, until=None if until is None else self.epoch + until,
                                  priority=priority, filed=self.now, done=False, host_no=host_no or {}, pilot=pilot,
                                  model=model, blind_judge=blind_judge, role=role, reserved=reserved,
                                  climb=climb, routes_tried=list(routes_tried) if routes_tried else None,
                                  effort=effort, direct=direct, claimed=claimed, ledger_kind=ledger_kind,
                                  effect=effect, has_check=has_check)
        if desktop_take:
            self.desktop_takes.add(item)
        else:
            self.desktop_takes.discard(item)
        for name in hosts if hosts is not None else self.hosts:
            self.sync(name, item)

    def burn(self, pool, rate):
        self.burn_rates[pool] = rate
        frame, _ = self.facts(ARCH)
        self.record("burn", AP.burn_mode(self.policy, frame)["accounts"][pool]["state"], pool)

    def block(self, item, depends, hosts=()):
        self.tickets[item]["depends"] = depends
        for host in hosts:
            self.sync(host, item)

    def codex_slots(self, build):
        self.cfg["codex_lane"]["max_live"] = build

    def priority(self, item, priority):
        self.tickets[item]["priority"] = priority

    def order(self, item, provider, hosts=()):
        self.tickets[item]["provider"] = provider
        for name in hosts:
            self.sync(name, item)

    def sync(self, host, item):
        self.hosts[host].views[item] = dict(self.tickets[item])

    def line(self, pool, leave=None, schedule=None, unconditional=False, until=None):
        step = next(s for s in self.policy["steps"] if s["use"] == pool)
        if until is not None:
            step = dict(name=f'{pool}.T{self.policy["rev"] + 1}', use=pool, leave=leave,
                        **{"from": AP.iso(self.now), "ends": AP.iso(self.epoch + until)})
            self.policy["steps"].insert(0, step)
        if schedule is None:
            step["leave"] = leave
            step.pop("schedule", None)
        else:
            AP.put_schedule(self.policy, step, schedule)
        if unconditional:
            step.pop("when", None)
        self.policy["rev"] += 1

    def host(self, host, **changes):
        for key, value in changes.items():
            if key not in ("account", "load", "clones", "slots", "up", "skew", "gemini", "codex"):
                raise ValueError(f"unknown machine fact {key}")
            setattr(self.hosts[host], key, value)

    def hold(self, scope, on, hosts=None):
        if on:
            self.holds.add(scope)
        else:
            self.holds.discard(scope)
        for name in self.hosts if hosts is None else hosts:
            m = self.hosts[name]
            if not m.up:
                continue
            if on:
                m.control.add(scope)
            else:
                m.control.discard(scope)
                if scope.startswith("item:"):
                    m.stopped.discard(scope.removeprefix("item:"))

    def pause(self, kind, on):
        self.pauses.add(kind) if on else self.pauses.discard(kind)

    def check_passed(self, item):
        self.tickets[item]["done"] = True

    def wait_reason(self, item, host=ARCH, parks=True, claim=True):
        ticket = self.tickets[item]
        if ticket["done"]:
            return "closed"
        if claim and any(item in a.members and a.state in LIVE | {"built"} for a in self.attempts.values()):
            return "claimed"
        if item in self.ending:
            return "stop"
        if item in self.hosts[host].stopped:
            return "held"
        if {"pipe", f"item:{item}", ticket["home"]} & self.hosts[host].control or ticket["kind"] in self.pauses:
            return "held"
        if self._lane_hold_reason(item, host):
            return "held"
        if parks and ticket["depends"] and not self.tickets.get(ticket["depends"], {}).get("done"):
            return "dependency"
        if parks and ticket["until"] is not None and self.now < ticket["until"]:
            return "dated wait"
        return None

    def plan(self, item=None, host=ARCH):
        snap = self.snapshot(host, item)
        for wait in snap["waits"]:
            self.record("plan", wait["state"], wait["item"])
        for row in R.plan(snap):
            self.offers[row["item"]] = row
            self.decisions.append(dict(row, at=self.now))
            self.record("plan", row["provider"] or "wait", row["item"])

    def _lane_cfg_for_tick(self):
        c = deepcopy(self.cfg)
        c["enabled"] = True
        c["max_live"] = self.hosts[ARCH].slots
        c.setdefault("hosts", {}).setdefault(STEVE, {})["max_live"] = self.hosts[STEVE].slots
        if self._claude_pause_override is not None:
            c["claude_pause"] = {"on": self._claude_pause_override}
        else:
            c["claude_pause"] = {"on": False}
        if self._bundle_hold_h_override is not None:
            c["bundle_hold_h"] = self._bundle_hold_h_override
        else:
            c["bundle_hold_h"] = 0
        c.setdefault("codex_lane", {})["enabled"] = True
        return c

    def _build_lane_inputs(self, host=ARCH):
        items, systems, runs = {}, {}, {}
        bundles_live = {}
        codex_held = set()
        for iid, a in self.attempts.items():
            if a.state in LIVE | {"built"}:
                bundle_id = iid if len(a.members) > 1 else None
                for member in a.members:
                    runs[member] = {"live": [str(a.id)], "bundle": bundle_id}
                    if a.provider in ("Codex", "Gemini"):
                        codex_held.add(member)
                if bundle_id and iid in self.tickets:
                    bundles_live[self.tickets[iid]["home"]] = bundle_id
        for iid, t in sorted(self.tickets.items(), key=lambda pair: (pair[1]["priority"], pair[1]["filed"], pair[0])):
            if t["done"]:
                continue
            items[iid] = self._ticket_lane_item(iid, host)
            systems[iid] = t["home"]
        m = self.hosts[host]
        frame, _ = self.facts(host)
        gate, gate_why = self.account_gate(host, frame, m.account)
        account = (gate == AP.OK, gate_why)
        facts = {
            "items": items,
            "systems": systems,
            "bundles_live": bundles_live,
            "runs": runs if m.up else None,
            "load": m.load,
            "cores": m.cores,
            "pool_more": self._clone_room(host),
            "hosts": {STEVE: self.host_facts(STEVE)},
        }
        cst_items = {}
        for iid, t in self.tickets.items():
            if t.get("routes_tried") or t.get("climb"):
                cst_items[iid] = {
                    "state": "whole_returned",
                    "routes_tried": list(t.get("routes_tried") or ()),
                    "climb": deepcopy(t.get("climb")),
                }
        self.lane_state["codex_lane"] = {"items": cst_items}
        return facts, self.lane_state, account, codex_held

    def tick(self, host=ARCH):
        """Run one simulated lane tick through real list_dispatch + work_router + codex_lane code."""
        lane_cfg = self._lane_cfg_for_tick()
        facts, st, account, codex_held = self._build_lane_inputs(host)
        fx_binds = {"router_binds": lambda: self.router_binds}
        binds_on, _ = LD.router_binds_on(fx_binds)
        no_game_pause = {"on": False, "reason": "", "advancing_mods": []}

        if binds_on:
            with patch.object(LD, "switch_refuses", return_value=None), \
                    patch.object(LD, "_shipped", return_value=lane_cfg), \
                    patch.object(LD, "_game_pause_setting", return_value=no_game_pause):
                bundles, held_map, member_to_bundle, bundle_keys = LD.ready_bundles(
                    lane_cfg, st, facts, self.now, takes=self.desktop_takes, codex_held=codex_held,
                )
            # Preserve explicit simulated model/effort overrides on member offers.
            for b in bundles:
                for mo in b.get("member_offers") or ():
                    t = self.tickets.get(mo["item"])
                    if t:
                        if t.get("model"):
                            mo["model"] = t["model"]
                        if t.get("effort"):
                            mo["effort"] = t["effort"]
                        if t.get("blind_judge"):
                            mo["blind_judge"] = True

            def _sim_router_plan(b_arg=None):
                snap = self.snapshot(host, bundles=b_arg if b_arg is not None else bundles)
                return {"rows": R.plan(snap)}

            fx_plan = {"router_binds": lambda: True, "router_plan": _sim_router_plan}
            routes, _reading = LD.router_reading(st, fx_plan, self.now, apply=False, only=None, bundles=bundles)
            routes = routes or {}
            for iid, row in routes.items():
                self.offers[iid] = row
                self.decisions.append(dict(row, at=self.now))
                self.record("plan", row["provider"] or "wait", iid)
            lane_facts = dict(
                facts,
                router_routes=routes,
                router_bundles=bundles,
                router_held=held_map,
                router_member_bundle=member_to_bundle,
                router_bundle_keys=bundle_keys,
            )
            with patch.object(LD, "switch_refuses", return_value=None), \
                    patch.object(LD, "_shipped", return_value=lane_cfg), \
                    patch.object(LD, "_game_pause_setting", return_value=no_game_pause):
                rows, _launches = LD.decide(lane_cfg, st, lane_facts, self.now, account)
            for iid, why in held_map.items():
                self._last_wait_reasons[iid] = why
            for row in rows:
                iid = row["item"]
                dec = row["decision"]
                if dec in ("launch", "router_send"):
                    route = routes.get(iid)
                    if not route or not route.get("provider"):
                        self._last_wait_reasons[iid] = row.get("why") or "router_waits"
                        continue
                    b = row.get("bundle")
                    members = tuple(m for m in (b["members"] if b else (iid,)) if m != iid)
                    chosen_host = (row.get("host") or host) if dec == "launch" else (route.get("machine") or host)
                    self.pickup(
                        iid,
                        host=chosen_host,
                        provider=route["provider"],
                        bundle=members,
                        model=route.get("model"),
                        effort=route.get("effort"),
                    )
                else:
                    self._last_wait_reasons[iid] = row.get("why") or dec
            self.record("tick", "bound", host)
            return rows

        # Unbound (shadow) mode: shadow plan runs for comparison, while lanes use their own rules.
        snap = self.snapshot(host)
        for row in R.plan(snap):
            self.offers[row["item"]] = row
            self.decisions.append(dict(row, at=self.now))
            self.record("plan", row["provider"] or "wait", row["item"])

        frame, _ = self.facts(host)
        codex_gate, codex_why = AP.can_use(self.policy, frame, "codex")
        cl_items = {}
        for iid, it in facts["items"].items():
            if self._lane_hold_reason(iid, host):
                continue
            cl_items[iid] = dict(it, off=it.get("off") or (self.wait_reason(iid, host, parks=False) or None))
        cl_facts = dict(facts, items=cl_items)
        cl_state = {"items": {}}
        with patch.object(LD, "switch_refuses", return_value=None), \
                patch.object(LD, "_shipped", return_value=lane_cfg), \
                patch.object(LD, "_game_pause_setting", return_value=no_game_pause):
            cx_out = CL.plan(lane_cfg, cl_state, cl_facts, self.now, (CL.AMPLE, "fixture"),
                             (codex_gate == AP.OK, codex_why), account, lambda unit: None)
        taken = set()
        for iid in cx_out.get("send") or ():
            kind = (cx_out.get("kinds") or {}).get(iid, "build")
            prov = "Gemini" if str(kind).startswith("gemini") else "Codex"
            self.pickup(iid, host=host, provider=prov)
            taken.add(iid)
        for r in cx_out.get("rows") or ():
            if r["item"] not in taken:
                self._last_wait_reasons[r["item"]] = r.get("why") or r.get("decision")

        rem_items = {iid: it for iid, it in facts["items"].items()
                     if iid not in taken and not self._lane_hold_reason(iid, host)}
        for iid in facts["items"]:
            lh = self._lane_hold_reason(iid, host)
            if lh:
                self._last_wait_reasons[iid] = lh
        rem_facts = dict(facts, items=rem_items)
        with patch.object(LD, "switch_refuses", return_value=None), \
                patch.object(LD, "_shipped", return_value=lane_cfg), \
                patch.object(LD, "_game_pause_setting", return_value=no_game_pause):
            rows, _launches = LD.decide(lane_cfg, st, rem_facts, self.now, account)
        for row in rows:
            iid = row["item"]
            if row["decision"] == "launch":
                b = row.get("bundle")
                members = tuple(m for m in (b["members"] if b else (iid,)) if m != iid)
                self.pickup(iid, host=row.get("host") or host, provider="Claude", bundle=members)
            else:
                self._last_wait_reasons[iid] = row.get("why") or row["decision"]
        self.record("tick", "unbound", host)
        return rows

    def pickup(self, item, host=None, provider=None, bundle=(), game=None, lose_ack=False, synced=True, resume=False,
               model=None, effort=None):
        row = self.offers.get(item) or {}
        binds_on, _ = LD.router_binds_on({"router_binds": lambda: self.router_binds})
        if binds_on and not resume:
            dec, _why = LD.router_check(self.offers, item)
            if dec == "router_waits":
                self.record("pickup", "router_waits", item)
                return
            if provider and row.get("provider") and provider != row["provider"]:
                self.record("pickup", "plan_disagreement", item)
                return
            if dec == "router_send" and host and row.get("machine") and host != row["machine"]:
                self.record("pickup", "plan_disagreement", item)
                return
        target = host or row.get("machine")
        provider = provider or row.get("provider")
        if not target or not provider:
            self.record("pickup", "no route", item)
            return
        members = (item, *bundle)
        m = self.hosts[target]
        for iid in members:
            why = self.wait_reason(iid, target, parks=False)
            if not why:
                if synced:
                    self.sync(target, iid)
                view = m.views.get(iid)
                if view is None:
                    self.record("pickup", R.CNL, item)
                    return
                dep = view["depends"]
                predecessor = m.views.get(dep, {})
                if synced and dep in self.tickets:
                    self.sync(target, dep)
                    predecessor = m.views[dep]
                park = SC.check_facts(dict(provider=view["provider"], wait_until=view["until"],
                                           waits_on=[dep] if dep and not predecessor.get("done") else []),
                                      self.now, provider)
                why = "dependency" if park and park.kind == "waits_on" else park.kind if park else None
            if why:
                self.record("pickup", why, item)
                return
        if not m.up or m.load is None:
            self.record("pickup", R.CNL, item)
            return
        load_over = LD.machine_load(self.cfg, m.load, m.cores)[0]
        if binds_on and provider in ("Codex", "Gemini"):
            room_ok = not load_over and self._clone_room(target) > 0
        else:
            room_ok = not load_over and self.capacity(target) > 0
        if not room_ok:
            self.record("pickup", "host room", item)
            return
        needs = self.tickets[item]["needs"]
        if needs != "offline" and not game:
            self.record("pickup", "game required", item)
            return
        if game and (self.games[game] != target or f"game:{game}" in m.control or game in self.game_holders):
            self.record("pickup", "game held", item)
            return
        if provider == "Codex":
            active = sum(a.provider == "Codex" and a.state in LIVE for a in self.attempts.values())
            if active >= CL.lane_cfg(self.cfg)["max_live"]:
                self.record("pickup", "Codex slot", item)
                return
        frame, stale = self.facts(target)
        pool = {"Codex": "codex", "Claude": m.account, "Gemini": "agy"}[provider]
        prior = self.attempts.get(item)
        if resume and (prior is None or (target, provider, pool) != (prior.host, prior.provider, prior.pool)):
            self.record("pickup", "session pinned", item)
            return
        if pool == "agy":
            if binds_on:
                if not m.gemini:
                    self.record("pickup", "Gemini quota unknown", item)
                    return
                gem_cap = int(CL.lane_cfg(self.cfg).get("gemini_max_live", CL.GEMINI_MAX_LIVE))
                active_g = sum(a.host == target and a.provider == "Gemini" and a.state in LIVE
                               for a in self.attempts.values())
                if active_g >= gem_cap:
                    self.record("pickup", "Gemini slot", item)
                    return
            else:
                if not self.tickets[item]["pilot"] or not m.gemini:
                    self.record("pickup", "Gemini quota unknown", item)
                    return
                if any(a.pool == pool and a.state in LIVE for a in self.attempts.values()):
                    self.record("pickup", "Gemini pilot occupied", item)
                    return
        else:
            reading = frame["rows"].get(pool) or {}
            gate, _ = self.account_gate(target, frame, pool)
            if gate == AP.COULD_NOT_LOOK and m.follows:
                self.record("pickup", R.CNL, item)
                return
            if gate != AP.OK or (pool == "codex" and stale) or (reading and reading["stale"]):
                self.record("pickup", "account gate", item)
                return
        if any(any(mid in existing.members and existing.state in LIVE | {"built"}
                   for existing in self.attempts.values()) for mid in members):
            self.duplicate_starts += 1
        if row and row.get("provider") and (
                row.get("provider") != provider
                or (row.get("provider") != "Claude" and row.get("machine") and row.get("machine") != target)):
            self.plan_disagreements += 1
        t = self.tickets[item]
        eff_model, eff_effort = _default_model_and_effort(
            provider,
            model=model or row.get("model") or t.get("model"),
            effort=effort or row.get("effort") or t.get("effort"),
            kind=t["kind"],
        )
        climbed = bool(t.get("routes_tried") or t.get("climb"))
        a = Attempt(
            self.starts + 1, target, provider, pool, members, game,
            "unknown" if lose_ack else "running",
            model=eff_model, effort=eff_effort, started_at=self.now, climbed=climbed,
        )
        self.attempts[item] = a
        self.attempt_history[a.id] = a
        if game:
            self.game_holders[game] = item
        for iid in members:
            if {"pipe", f"item:{iid}", self.tickets[iid]["home"]} & self.holds:
                self.violations.append(f"{iid} started under an unsynced hold")
            wanted = self.tickets[iid]["provider"]
            if wanted and wanted != provider.lower():
                self.violations.append(f"{iid} ordered to {wanted}, started {provider}")
            self.waited[iid] = self.now - self.tickets[iid]["filed"]
        if pool in self.pools:
            actual = self.pools[pool]
            line = AP.line_in_force(self.policy, pool, self.now, actual.reset)
            if line is not None and actual.weekly <= line:
                self.violations.append(f"{item} started at or below the true {pool} line")
            if actual.short <= 0:
                self.violations.append(f"{item} started with the short {pool} window exhausted")
        if t.get("climb") and not t["climb"].get("started_at"):
            t["climb"] = dict(t["climb"], started_at=self.now)
            for h in self.hosts:
                self.sync(h, item)
        self.starts += 1
        self.record("pickup", a.state, item)

    def reconciliation(self, item, started, attempt):
        a = self.attempts.get(item)
        if a is None:
            self.record("reconciliation", "not running", item)
            return
        if a.id != attempt:
            self.record("reconciliation", "old receipt", item)
            return
        if a.state not in {"sending", "unknown"}:
            return
        if a.unseen_end is not None:
            self.finish(item, a.unseen_end, attempt=a.id)
            a.unseen_end = None
        elif started:
            a.state = "running"
        else:
            self.finish(item, "void", attempt=a.id)
        self.record("reconciliation", a.state, item)

    def spend(self, item, points, short=0, attempt=None):
        a = self.attempts.get(item) if attempt is None else self.attempt_history.get(attempt)
        if a is None:
            self.record("spend", "not running", item)
            return
        if a.pool not in self.pools:
            raise ValueError(f"no meter unit for {a.pool}")
        p = self.pools[a.pool]
        line = AP.line_in_force(self.policy, a.pool, self.now, p.reset)
        if line is not None:
            self.overspent[a.pool] += min(points, max(0, line - (p.weekly - points)))
        p.weekly = max(0, p.weekly - points)
        p.short = max(0, p.short - short)

    def _make_handoff_record(self, item, attempt, outcome, *, refused=(), finding=(), unlanded=None, direct=False, sha=None):
        import detached_helper as DH
        import handoff_record as HR
        import left_open_continue as LOC

        unit = f"sim-{attempt.provider.lower()}-{attempt.id}"
        rec_stub = {"unit": unit, "item": item, "direct": bool(direct)}
        now_dt = HR.dt.datetime.fromtimestamp(self.now, HR.dt.timezone.utc)
        check_val = "not read"
        ended_by = "done"

        if outcome in ("landed", "closed"):
            st_text = "success (exited 0)"
            got = {"state": "done", "rest": {"sha": sha or f"sim{attempt.id:04x}", "unit": unit}}
            left_open, restart = False, False
            unlanded_str = "none" if unlanded is None else unlanded
            check_val = "holds"
        elif outcome in ("clone_unlanded", "built"):
            st_text = "success (exited 0)"
            got = {"state": "open"}
            left_open, restart = False, False
            unlanded_str = unlanded or f"1 commit(s) ahead of origin/main, 1 changed file(s) in sim-clone-{attempt.id}"
            check_val = "not read"
        elif outcome == "failed_check":
            st_text = "success (exited 0)"
            got = {"state": "open"}
            left_open, restart = False, False
            unlanded_str = "none" if unlanded is None else unlanded
            check_val = "fails"
        elif outcome == "left_open":
            st_text = "success (exited 0)"
            got = {"state": "open"}
            left_open, restart = True, False
            unlanded_str = "none" if unlanded is None else unlanded
            ended_by = "left_open"
        elif outcome in ("killed_system", "void", "killed"):
            st_text = "killed: signal (killed 9)"
            got = {"state": "open"}
            left_open, restart = False, True
            unlanded_str = "none" if unlanded is None else unlanded
            ended_by = "killed"
        elif outcome == "no_end_record":
            st_text = "unknown (- -)"
            got = None
            left_open, restart = False, False
            unlanded_str = "COULD NOT LOOK (no end record)" if unlanded is None else unlanded
            ended_by = "unknown"
        else:
            st_text = "exit-code (exited 1)"
            got = {"state": "open"}
            left_open, restart = False, False
            unlanded_str = "none" if unlanded is None else unlanded
            ended_by = "error"

        raw = DH.end_raw(rec_stub, st_text, got, list(refused), left_open, False, restart,
                         unlanded_str, "simulated end", self.now)
        # Include the real climb evidence string so codex_lane.climb_routed / left_open_continue.climb_for_end
        # reads the exact route and check verdict from the hand-off record.
        climb_ev = LOC.end_evidence(
            unit, ended_by, attempt.provider.lower(), attempt.model, attempt.effort,
            check=check_val, refused=refused, finding=finding,
        )
        raw["evidence"] = f"{raw['evidence']}; {climb_ev}"
        table = _load_routes_table()

        def fake_ledger_state(iid):
            t = self.tickets.get(iid)
            if t is None:
                return None
            return "done" if t["done"] else "open"

        norm, notes = HR.normalise(raw, table, now=now_dt, state_of=fake_ledger_state)
        to, act, row_id = HR.route(norm, table)
        norm["to"] = to
        norm["next_act"] = act
        norm["route_row"] = row_id
        norm["notes"] = notes
        return norm

    def _run_climb(self, item, attempt, handoff):
        import effort as EF

        t = self.tickets[item]
        prov = attempt.provider.lower()
        cst = {
            "items": {
                item: {
                    "unit": f"sim-{prov}-{attempt.id}",
                    "request": {
                        "provider": prov,
                        "model": attempt.model,
                        "effort": attempt.effort,
                        "brief": "",
                        "paths": [],
                    },
                    "routes_tried": list(t.get("routes_tried") or ()),
                    "voids": 0,
                }
            }
        }

        def sim_usable(p):
            p = str(p or "").lower()
            if p == "gemini":
                return self._account_open("agy")
            if p == "codex":
                return self._account_open("codex")
            return any(self._account_open(m.account) for m in self.hosts.values() if m.up)

        def sim_order(iid, _frm, to_prov, _reason):
            self.tickets[iid]["provider"] = to_prov
            for h in self.hosts:
                self.sync(h, iid)
            return 0, "ok"

        def sim_to_claude(iid, _reason):
            return sim_order(iid, None, "claude", _reason)

        def sim_conductor(run, decision, now):
            rec = {
                "writer": "left_open_continue",
                "ticket": item,
                "about": f"run:{run.get('unit')}",
                "kind": "continue limit reached",
                "outcome": "failed",
                "reason": "fix-unknown",
                "to": "Conductor",
                "route_row": "climb-ended",
                "tried": list(decision.get("tried") or ()),
                "why": decision.get("why"),
                "at": now,
            }
            self.conductor_records.append(rec)

        fx = {
            "enabled": lambda: self.cfg.get("codex_lane", {}).get("climb", True) is not False,
            "usable": sim_usable,
            "provider_order": sim_order,
            "to_claude": sim_to_claude,
            "conductor": sim_conductor,
        }
        decision = CL.climb_routed(cst, item, {"handoff": handoff}, self.now, fx=fx)
        attempt.climb_decision = decision
        if decision.get("act") == "climb":
            rec = cst["items"][item]
            t["routes_tried"] = list(rec.get("routes_tried") or decision.get("tried") or ())
            t["climb"] = deepcopy(rec.get("climb"))
            t["provider"] = decision["provider"]
            t["model"] = decision["model"]
            t["effort"] = decision["effort"]
            for h in self.hosts:
                self.sync(h, item)
            route_k = EF.route_key(decision["provider"], decision["model"], decision["effort"])
            self.climb_history.append({"at": self.now, "item": item, "step": decision.get("step"),
                                       "to": route_k, "tried": list(t["routes_tried"])})
            self.record("climb", route_k, item)
        elif decision.get("act") == "conductor":
            t["routes_tried"] = list(decision.get("tried") or ())
            for h in self.hosts:
                self.sync(h, item)
            self.climb_history.append({"at": self.now, "item": item, "step": "conductor",
                                       "to": "Conductor", "tried": list(t["routes_tried"])})
            self.record("climb", "conductor", item)
        return decision

    def finish(self, item, outcome, attempt=None, *, refused=(), finding=(), unlanded=None, direct=False, sha=None):
        a = self.attempts.get(item)
        if a is None:
            self.record("finish", "not running", item)
            return
        if attempt is not None and (a.id != attempt or a.state not in LIVE | {"built"}):
            self.record("finish", "old receipt", item)
            return
        if attempt is None and a.state not in LIVE | {"built"}:
            self.record("finish", "not running", item)
            return
        if outcome == "saving":
            a.state = "saving"
            self.record("finish", outcome, item)
            return
        if outcome in ("landed", "closed"):
            a.state = "closed"
            for member in a.members:
                self.check_passed(member)
            if a.climbed or self.tickets[item].get("routes_tried"):
                self.landed_after_climb += 1
            else:
                self.landed_first_start += 1
        elif outcome in ("clone_unlanded", "built"):
            a.state = "built"
        elif outcome == "no_end_record":
            a.state = "unknown"
        elif outcome == "failed_check":
            a.state = "failed_check"
            self.failed_runs += 1
        elif outcome in ("killed_system", "void", "killed"):
            a.state = "void" if outcome == "void" else "killed_system"
        else:
            a.state = outcome
        a.ended_at = self.now
        if a.game and a.state not in LIVE:
            self.game_holders.pop(a.game, None)
        handoff = self._make_handoff_record(
            item, a, outcome, refused=refused, finding=finding, unlanded=unlanded, direct=direct, sha=sha,
        )
        a.handoff = handoff
        self.handoff_records.append(handoff)
        if handoff["to"] == "Conductor":
            self.conductor_records.append(handoff)
        self.record("finish", outcome, item)
        if outcome == "failed_check":
            self._run_climb(item, a, handoff)

    def land(self, item):
        attempt = self.attempts.get(item)
        if attempt is None or attempt.state != "built":
            self.record("land", "wait", item)
            return
        out = self.lane(built=[item])
        if item not in out["land"]:
            self.record("land", "wait", item)
            return
        self.record("land", out.get("landing_hosts", {}).get(item, ARCH), item)
        self.finish(item, "closed", attempt=attempt.id)

    def stop(self, item, mode="kill", end=False, lost_reply=False, origin=ARCH):
        if mode == "kill" and end:
            raise ValueError("end applies to a writing stop")
        if end:
            self.ending.add(item)

        def local_stop(host, target, requested_mode, terminate, observed=True):
            self.hosts[host].stopped.add(target)
            matches = [(iid, a) for iid, a in self.attempts.items() if target in a.members
                       and a.host == host and a.state in LIVE]
            for iid, a in matches:
                a.end |= terminate
                result = "void" if requested_mode == "kill" else "saving"
                if observed:
                    self.finish(iid, result, attempt=a.id)
                else:
                    a.state, a.unseen_end = "unknown", result
            return "stopped" if matches else "no run live"

        def transport(argv, **kwargs):
            other = STEVE if origin == ARCH else ARCH
            if not self.hosts[other].up:
                return SimpleNamespace(returncode=255, stdout="", stderr="link down")
            tokens = shlex.split(argv[-1])
            idx = tokens.index("stop")
            target = tokens[idx + 1].removeprefix("item:")
            remote_mode = tokens[idx + 2].removeprefix("--").replace("-", "_")
            result = local_stop(other, target, remote_mode, "--end" in tokens, observed=not lost_reply)
            if lost_reply:
                raise TimeoutError("reply lost after remote action")
            return SimpleNamespace(returncode=0, stdout=result, stderr="")

        local = local_stop(origin, item, mode, end)
        with patch.object(C.socket, "gethostname", return_value=origin):
            ok, lines = C.host_stops(f"item:{item}", mode, "simulated order", end=end, runner=transport, env={})
        self.stop_evidence.append(dict(at=self.now, item=item, local=local, remote=lines))
        result = R.CNL if not ok else "stopped" if local == "stopped" or any(l.endswith(": stopped") for l in lines) else local
        self.record("stop", result, item)

    def probe(self):
        meter, stale = self.codex()
        advice = (False, CL.READING_BLIND) if stale else (meter["ok"], "meter")
        effects = dict(codex_stale=lambda: stale, codex_probe=lambda: self.sample("codex"),
                       codex_advice=lambda: {"state": "OK", "why": "fresh sample delivered"})
        CL.refresh(self.codex_state, self.now, advice, effects)
        self.record("probe", "asked" if self.codex_state.get("probe", {}).get("at") == self.now else "idle", "codex")

    def lane(self, built=(), see_remote=True):
        """Feed a saved Workshop tick's candidate and in-flight result facts to the Codex lane."""
        m = self.hosts[ARCH]
        frame, _ = self.facts(ARCH)
        gate, why = AP.can_use(self.policy, frame, "codex")
        items = {
            iid: dict(title=t["title"], verdict="fails", home=t["home"], provider=t["provider"],
                      needs=t["needs"], effect="cmd:selftest_case.py" if t["kind"] == "test" else None,
                      off=self.wait_reason(iid, parks=False, claim=iid not in built),
                      wait_until=t["until"],
                      waits_on=[t["depends"]] if t["depends"] and not self.tickets.get(t["depends"], {}).get("done") else [])
            for iid, t in self.tickets.items() if not t["done"]
        }
        runs = {} if m.up else None
        if runs is not None:
            for iid, attempt in self.attempts.items():
                if attempt.state in LIVE:
                    bundle = iid if attempt.members[1:] else None
                    for member in attempt.members:
                        runs[member] = {"live": [str(attempt.id)], "bundle": bundle}
        facts = dict(items=items, load=m.load, cores=m.cores, runs=runs,
                     hosts={STEVE: self.host_facts(STEVE)} if see_remote else {})
        state = {"items": {iid: {"state": "built"} for iid in built}}
        account, reason = AP.can_use(self.policy, frame, m.account)
        with patch.object(LD, "switch_refuses", return_value=None), \
                patch.object(LD, "_shipped", return_value=self.cfg):
            output = CL.plan(self.cfg, state, facts, self.now, (CL.AMPLE, "fixture"), (gate == AP.OK, why),
                             (account == AP.OK, reason), lambda unit: None)
        for row in output["rows"]:
            self.record("lane", row["decision"], row["item"])
        return output

    def account_line(self, pool):
        row = self.snapshot()["accounts"][pool]
        self.record("account_line", row["line"], pool)

    def page(self, fragment):
        page = R.render(self.snapshot())
        self.record("page", fragment in page, fragment)


def day_readings(sim):
    """Return the structured readings for one simulated day."""
    waiting = Counter()
    for iid, t in sim.tickets.items():
        if t["done"]:
            continue
        if any(iid in a.members and a.state in LIVE | {"built"} for a in sim.attempts.values()):
            continue
        lh = sim._lane_hold_reason(iid, ARCH)
        reason = lh or sim._last_wait_reasons.get(iid) or sim.wait_reason(iid, ARCH) or (
            (sim.offers.get(iid) or {}).get("why") if (sim.offers.get(iid) or {}).get("provider") is None else None
        ) or "waiting"
        waiting[reason] += 1
    return {
        "settings": dict(sim.settings),
        "jobs_started": sim.starts,
        "landed_first_start": sim.landed_first_start,
        "landed_after_climb": sim.landed_after_climb,
        "failed": sim.failed_runs,
        "waiting": dict(sorted(waiting.items())),
        "idle_machine_hours": {h: round(sim.idle_machine_s.get(h, 0.0) / 3600.0, 4) for h in sorted(sim.hosts)},
        "idle_account_hours": {a: round(sim.idle_account_s.get(a, 0.0) / 3600.0, 4) for a in sorted(sim.idle_account_s)},
        "conductor_records": len(sim.conductor_records),
        "duplicate_starts": sim.duplicate_starts,
        "plan_disagreements": sim.plan_disagreements,
        "copied_logic": [c["name"] for c in COPIED_LOGIC],
    }


def _aggregate_day_readings(runs, settings):
    waiting = Counter()
    idle_m = Counter()
    idle_a = Counter()
    out = {
        "settings": dict(settings),
        "cases": len(runs),
        "jobs_started": 0,
        "landed_first_start": 0,
        "landed_after_climb": 0,
        "failed": 0,
        "waiting": {},
        "idle_machine_hours": {},
        "idle_account_hours": {},
        "conductor_records": 0,
        "duplicate_starts": 0,
        "plan_disagreements": 0,
        "copied_logic": [c["name"] for c in COPIED_LOGIC],
    }
    for r in runs:
        for k in ("jobs_started", "landed_first_start", "landed_after_climb", "failed",
                  "conductor_records", "duplicate_starts", "plan_disagreements"):
            out[k] += r[k]
        for k, v in r["waiting"].items():
            waiting[k] += v
        for k, v in r["idle_machine_hours"].items():
            idle_m[k] += v
        for k, v in r["idle_account_hours"].items():
            idle_a[k] += v
    out["waiting"] = dict(sorted(waiting.items()))
    out["idle_machine_hours"] = {k: round(v, 4) for k, v in sorted(idle_m.items())}
    out["idle_account_hours"] = {k: round(v, 4) for k, v in sorted(idle_a.items())}
    return out


def format_day_readings(readings):
    settings_str = ", ".join(f"{k}={json.dumps(v)}" for k, v in sorted(readings["settings"].items()))
    waiting_str = ", ".join(f"{k}={v}" for k, v in readings["waiting"].items()) or "none"
    idle_m_str = ", ".join(f"{k}={v:.2f}h" for k, v in readings["idle_machine_hours"].items())
    idle_a_str = ", ".join(f"{k}={v:.2f}h" for k, v in readings["idle_account_hours"].items())
    copies_str = ", ".join(readings["copied_logic"]) or "none"
    lines = [
        f"settings: {settings_str}",
        f"jobs_started: {readings['jobs_started']}",
        f"landed_first_start: {readings['landed_first_start']}",
        f"landed_after_climb: {readings['landed_after_climb']}",
        f"failed: {readings['failed']}",
        f"waiting: {waiting_str}",
        f"idle_machine_hours: {idle_m_str}",
        f"idle_account_hours: {idle_a_str}",
        f"conductor_records: {readings['conductor_records']}",
        f"duplicate_starts: {readings['duplicate_starts']}",
        f"plan_disagreements: {readings['plan_disagreements']}",
        f"copied_logic: {copies_str}",
    ]
    return "\n".join(lines)


def verify_copied_logic():
    """Verify every named copy of logic in COPIED_LOGIC against the real production code on a recorded case."""
    results = []

    # 1. capacity_check: Simulation.capacity vs real work_router.machines_of free_slots.
    sim_cap = Simulation(EPOCH)
    sim_cap.host(ARCH, slots=4, clones=6)
    sim_cap.file("c1", model="opus")
    sim_cap.file("c2", model="opus")
    sim_cap.file("c3", model="opus")
    sim_cap.pickup("c1", host=ARCH, provider="Claude")
    sim_cap.pickup("c2", host=ARCH, provider="Claude")
    sim_cap.pickup("c3", host=ARCH, provider="Claude")
    sim_cap.finish("c3", "built")
    sim_val = sim_cap.capacity(ARCH)
    real_val = sim_cap.snapshot()["machines"][ARCH]["free_slots"]
    results.append({
        "name": "capacity_check",
        "ok": sim_val == real_val,
        "sim_value": sim_val,
        "real_value": real_val,
        "case": "clone-room / live-and-built-slots",
    })

    # 2. wait_reason_projection: Simulation.wait_reason vs real list_dispatch.lane_hold + start_check.check_facts.
    sim_wait = Simulation(EPOCH)
    sim_wait.file("take-item", desktop_take=True)
    sim_wait.file("later-item", until=3600)
    sim_wait.file("dep-parent")
    sim_wait.file("dep-child", depends="dep-parent")
    sim_reasons = {
        "take": sim_wait.wait_reason("take-item") is not None,
        "until": sim_wait.wait_reason("later-item") == "dated wait",
        "dep": sim_wait.wait_reason("dep-child") == "dependency",
    }
    real_reasons = {
        "take": LD.lane_hold("take-item", sim_wait._ticket_lane_item("take-item"), takes=sim_wait.desktop_takes) is not None,
        "until": getattr(SC.check_facts(sim_wait._ticket_lane_item("later-item"), sim_wait.now), "kind", None) == "waiting",
        "dep": getattr(SC.check_facts(sim_wait._ticket_lane_item("dep-child"), sim_wait.now), "kind", None) == "waits_on",
    }
    results.append({
        "name": "wait_reason_projection",
        "ok": sim_reasons == real_reasons,
        "sim_value": sim_reasons,
        "real_value": real_reasons,
        "case": "desktop-take-and-parked-tickets",
    })

    # 3. account_gate_follower: Simulation.account_gate vs real account_plan.can_use + account_plan.notice_refusal.
    sim_gate = Simulation(EPOCH)
    sim_gate.notice(STEVE, drain=True)
    frame_drain, _ = sim_gate.facts(STEVE)
    sim_drain = sim_gate.account_gate(STEVE, frame_drain, "system")[0]
    real_drain = AP.NO if AP.notice_refusal(sim_gate.hosts[STEVE].notice, sim_gate.now) else AP.can_use(
        sim_gate.policy, frame_drain, "system")[0]
    sim_gate.notice(STEVE, state="normal", drain=False)
    frame_ok, _ = sim_gate.facts(STEVE)
    sim_ok = sim_gate.account_gate(STEVE, frame_ok, "system")[0]
    real_ok = AP.NO if AP.notice_refusal(sim_gate.hosts[STEVE].notice, sim_gate.now) else AP.can_use(
        sim_gate.policy, frame_ok, "system")[0]
    results.append({
        "name": "account_gate_follower",
        "ok": (sim_drain, sim_ok) == (real_drain, real_ok),
        "sim_value": (sim_drain, sim_ok),
        "real_value": (real_drain, real_ok),
        "case": "follower-drain-and-fresh-notice",
    })

    return results


def account_replay(packet):
    """Project the recorded account passes using the last meter rows delivered to each pass."""
    for row in packet["passes"]:
        at = AP.stamp(row["at"])
        plan = packet["plans"][row["rev"]]
        raw = {pool: AU.derive_record(packet["samples"][sample], at) for pool, sample in row["samples"].items()}
        runs = None if row["runs"] is None else ["recorded run"] * row["runs"]
        decision = AP.decide(plan, dict(now=at, live=row["account"], runs=runs, rows=raw))
        yield row, {key: decision.get(key) for key in row["recorded"]}


def replay(events, epoch=EPOCH, settings=None):
    simulation = Simulation(epoch, settings=settings)
    for offset, action, data in events:
        if action not in {
            "meter", "sample", "burn", "file", "block", "priority", "order", "sync", "line", "host", "hold", "pause", "check_passed",
            "codex_slots", "set", "tick",
            "plan", "pickup", "reconciliation", "spend", "finish", "land", "stop", "probe", "lane", "page", "notice",
            "account_line",
        }:
            raise ValueError(f"invalid event {action}")
        simulation.advance(epoch + offset)
        getattr(simulation, action)(**deepcopy(data))
    return simulation


def simulate_day(target, settings=None, fixtures=None):
    """Run a simulated day from a JSON file, a case ID, comma-separated IDs, or 'all'."""
    settings = dict(settings or {})
    fixtures_path = Path(fixtures) if fixtures else Path(__file__).with_name("router_sim_cases.json")
    tpath = Path(target)
    if tpath.is_file():
        loaded = json.loads(tpath.read_text(encoding="utf-8"))
        if isinstance(loaded, dict) and "events" in loaded:
            sim = replay(loaded["events"], loaded.get("epoch", EPOCH), settings=settings)
            return day_readings(sim)
        if isinstance(loaded, dict) and "cases" in loaded:
            cases_list = loaded["cases"]
        elif isinstance(loaded, list):
            cases_list = loaded
        else:
            raise ValueError(f"unrecognized day file shape in {target}")
        runs = [day_readings(replay(c["events"], c.get("epoch", EPOCH), settings=settings)) for c in cases_list]
        return runs[0] if len(runs) == 1 else _aggregate_day_readings(runs, settings)
    all_cases = json.loads(fixtures_path.read_text(encoding="utf-8"))
    if target == "all":
        selected = all_cases
    else:
        wanted = [x.strip() for x in str(target).split(",") if x.strip()]
        by_id = {c["id"]: c for c in all_cases}
        missing = [w for w in wanted if w not in by_id]
        if missing:
            raise ValueError(f"unknown day case(s): {', '.join(missing)}")
        selected = [by_id[w] for w in wanted]
    runs = [day_readings(replay(c["events"], c.get("epoch", EPOCH), settings=settings)) for c in selected]
    return runs[0] if len(runs) == 1 else _aggregate_day_readings(runs, settings)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    os.environ.setdefault("RM_UNDER_SELFTEST", "1")
    if argv and argv[0] == "day":
        parser = argparse.ArgumentParser(prog="router_sim.py day", description="Run a simulated day under chosen settings.")
        parser.add_argument("target", help="path to a recorded day or cases JSON, a case ID, or 'all'")
        parser.add_argument("--set", dest="sets", action="append", default=[], help="override a setting (key=value)")
        parser.add_argument("--fixtures", type=Path, default=Path(__file__).with_name("router_sim_cases.json"))
        parser.add_argument("--json", dest="as_json", action="store_true", help="print readings as JSON")
        opts = parser.parse_args(argv[1:])
        settings = parse_sets(opts.sets)
        readings = simulate_day(opts.target, settings=settings, fixtures=opts.fixtures)
        if opts.as_json:
            print(json.dumps(readings, indent=2))
        else:
            print(format_day_readings(readings))
        return

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", help="scenario ID in the supplied fixture file")
    parser.add_argument("--fixtures", type=Path, default=Path(__file__).with_name("router_sim_cases.json"))
    parser.add_argument("--set", dest="sets", action="append", default=[], help="override a setting (key=value)")
    opts = parser.parse_args(argv)
    settings = parse_sets(opts.sets)
    for case in json.loads(opts.fixtures.read_text(encoding="utf-8")):
        if case["id"] == opts.case:
            sim = replay(case["events"], case.get("epoch", EPOCH), settings=settings)
            print(json.dumps(dict(trace=sim.trace, waited=sim.waited, erased=sim.erased,
                                  usable_erased=sim.usable_erased, overspent=sim.overspent, violations=sim.violations,
                                  decisions=sim.decisions, stops=sim.stop_evidence,
                                  day=day_readings(sim)), indent=2))
            return
    parser.error(f"unknown case {opts.case}")


if __name__ == "__main__":
    main()
