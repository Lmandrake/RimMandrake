#!/usr/bin/env python3
"""Discrete events around the production Router and launch guards. No live effects."""
import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
import json
from pathlib import Path
import shlex
from types import SimpleNamespace
from unittest.mock import patch

import work_router as R
import control as C
import game_names as GN
import start_check as SC

AP, AU, CL, LD = R.AP, R.AU, R.CL, R.LD
ARCH, STEVE = R.ARCH, R.STEVE
EPOCH = AP.stamp("2026-12-01T09:30:00-08:00")
DAY = 86400
HOURS5 = 5 * 3600
LIVE = {"sending", "running", "unknown", "saving", "hung"}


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


class Simulation:
    def __init__(self, epoch=EPOCH):
        self.epoch = self.now = epoch
        self.policy = AP.first_plan()
        self.cfg = LD.load_cfg()
        self.hosts = {
            # Gemini starts off by default so Dec 1 Claude/Codex scenarios test those pools unless a case turns Gemini on.
            ARCH: Machine("system", 14, slots=self.cfg["max_live"], gemini=False, codex=True),
            STEVE: Machine("system", 18, slots=self.cfg["hosts"][STEVE]["max_live"]),
        }
        self.games = {n: ARCH if m == "archmagi" else STEVE for n, _k, m, _l in GN.GAMES}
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
        for pool in self.pools:
            self.sample(pool)

    def record(self, action, value, item):
        self.trace.append([self.now - self.epoch, action, value, item])

    def advance(self, at):
        if at < self.now:
            raise ValueError("events must arrive in time order")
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

    def snapshot(self, host=ARCH, item=None):
        import gemini_lane
        import whole_jobs

        frame, stale = self.facts(ARCH)
        errors = {}
        accounts = R.account_rows(self.policy, frame, frame["rows"], frame["codex"], stale, self.now, errors, agy={})
        arch, steve = self.hosts[ARCH], self.hosts[STEVE]
        dispatch = dict(at=self.now, machines={name: self.host_facts(name) for name in self.hosts},
                        items={})
        notice = steve.notice if steve.follows else {"at": AP.iso(self.now), "account": steve.account}
        load = R.PR.value(arch.load) if arch.up and arch.load is not None else R.PR.could_not_look("load unavailable")
        steve_load = (R.PR.value({"load": steve.load, "cores": steve.cores})
                      if steve.up and steve.load is not None and steve.cores else R.PR.could_not_look("SteveDesktop unreachable"))
        remote = R.PR.value(notice) if steve.up else R.PR.could_not_look("SteveDesktop unreachable")
        gemini = R.PR.value("agy") if arch.up and arch.gemini else R.PR.empty()
        lane = {"items": {iid: {"state": "sent", "kind": "gemini", "host": None if a.host == ARCH else a.host}
                          for iid, a in self.attempts.items() if a.state in LIVE and a.provider == "Gemini"}}
        steve_room = ({"load": steve.load, "cores": steve.cores, "why": None}
                      if steve.up and steve.gemini else {"why": "Gemini CLI or sign-in marker is missing"})
        with patch.object(LD, "load_now", return_value=load), \
                patch.object(LD, "host_load", return_value=steve_load), \
                patch.object(R, "object_file", return_value=remote), \
                patch.object(R, "gemini_account", return_value=gemini), \
                patch.object(R.CL, "saved_status", return_value=lane), \
                patch.object(gemini_lane, "desktop_room", return_value={"why": "Work Desktop not simulated"}), \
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
                patch.object(R.MW, "reading", side_effect=R.MW.of):
            projected = R.offer_rows(items, {"items": candidates}, {}, self.cfg, self.now, errors)
        by_item = {row["item"]: row for row in projected}
        offers = [dict(by_item[iid], picture=self.tickets[iid]["kind"] == "graphical",
                       **{k: self.tickets[iid][k] for k in ("role", "reserved", "climb", "routes_tried", "audio",
                                                            "effort", "keep_model", "pins", "maker_session",
                                                            "owner_hold", "pipe_stop", "game_lock_wait")
                          if self.tickets[iid].get(k) is not None})
                  for iid in candidates if iid in by_item]
        cx = Counter(a.provider for a in self.attempts.values() if a.state in LIVE)
        # codex_stop: the simulation holds no Codex stop; without the key work_router.codex_stop_of reads the live store
        return dict(schema=1, at=self.now, codex_stop=None, accounts=accounts, machines=machines, offers=offers, waits=waits,
                    burn_mode=AP.burn_mode(self.policy, frame),
                    runs=[], errors=errors, lanes={
                        "Codex": {"slots": {"build": max(0, CL.lane_cfg(self.cfg)["max_live"] - cx["Codex"])},
                                  "states": {}, "tickets": {}},
                        "Claude": {"ready": len(offers), "running": cx["Claude"]}, "Outside reviewer": {"open": 0},
                    })

    def file(self, item, kind="plain", provider=None, title="Ready work", needs="offline",
             home="pipeline:simulator", depends=None, until=None, priority=0, hosts=None, host_no=None, pilot=False,
             model=None, blind_judge=False, role=None, reserved=None, climb=None, routes_tried=None,
             audio=None, effort=None, keep_model=None, pins=None, maker_session=None,
             owner_hold=None, pipe_stop=None, game_lock_wait=None):
        self.tickets[item] = dict(kind=kind, title=title, provider=provider, needs=needs, home=home,
                                  depends=depends, until=None if until is None else self.epoch + until,
                                  priority=priority, filed=self.now, done=False, host_no=host_no or {}, pilot=pilot,
                                  model=model, blind_judge=blind_judge, role=role, reserved=reserved,
                                  climb=climb, routes_tried=routes_tried, audio=audio, effort=effort,
                                  keep_model=keep_model, pins=pins, maker_session=maker_session,
                                  owner_hold=owner_hold, pipe_stop=pipe_stop, game_lock_wait=game_lock_wait)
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

    def pickup(self, item, host=None, provider=None, bundle=(), game=None, lose_ack=False, synced=True, resume=False):
        row = self.offers.get(item) or {}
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
        if LD.machine_load(self.cfg, m.load, m.cores)[0] or not self.capacity(target):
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
        a = Attempt(self.starts + 1, target, provider, pool, members, game, "unknown" if lose_ack else "running")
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
        self.starts += 1
        self.record("pickup", a.state, item)

    def reconciliation(self, item, started, attempt):
        a = self.attempts[item]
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
        a = self.attempts[item] if attempt is None else self.attempt_history[attempt]
        if a.pool not in self.pools:
            raise ValueError(f"no meter unit for {a.pool}")
        p = self.pools[a.pool]
        line = AP.line_in_force(self.policy, a.pool, self.now, p.reset)
        if line is not None:
            self.overspent[a.pool] += min(points, max(0, line - (p.weekly - points)))
        p.weekly = max(0, p.weekly - points)
        p.short = max(0, p.short - short)

    def finish(self, item, outcome, attempt=None):
        a = self.attempts[item]
        if attempt is not None and (a.id != attempt or a.state not in LIVE | {"built"}):
            self.record("finish", "old receipt", item)
            return
        a.state = outcome
        if a.game and outcome not in LIVE:
            self.game_holders.pop(a.game, None)
        if outcome == "closed":
            for member in a.members:
                self.check_passed(member)
        self.record("finish", outcome, item)

    def land(self, item):
        attempt = self.attempts[item]
        if attempt.state != "built":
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
        with patch.object(LD, "switch_refuses", return_value=None):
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


def account_replay(packet):
    """Project the recorded account passes using the last meter rows delivered to each pass."""
    for row in packet["passes"]:
        at = AP.stamp(row["at"])
        plan = packet["plans"][row["rev"]]
        raw = {pool: AU.derive_record(packet["samples"][sample], at) for pool, sample in row["samples"].items()}
        runs = None if row["runs"] is None else ["recorded run"] * row["runs"]
        decision = AP.decide(plan, dict(now=at, live=row["account"], runs=runs, rows=raw))
        yield row, {key: decision.get(key) for key in row["recorded"]}


def replay(events, epoch=EPOCH):
    simulation = Simulation(epoch)
    for offset, action, data in events:
        if action not in {
            "meter", "sample", "burn", "file", "block", "priority", "order", "sync", "line", "host", "hold", "pause", "check_passed",
            "codex_slots",
            "plan", "pickup", "reconciliation", "spend", "finish", "land", "stop", "probe", "lane", "page", "notice",
            "account_line",
        }:
            raise ValueError(f"invalid event {action}")
        simulation.advance(epoch + offset)
        getattr(simulation, action)(**deepcopy(data))
    return simulation


def main():
    import sys
    if sys.argv[1:2] == ["day"]:     # the day simulation (router_day.py) runs in a clean process: it sets its own state paths first
        import os
        os.execv(sys.executable, [sys.executable, str(Path(__file__).with_name("router_day.py")), *sys.argv[1:]])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", help="scenario ID in the supplied fixture file")
    parser.add_argument("--fixtures", type=Path, default=Path(__file__).with_name("router_sim_cases.json"))
    opts = parser.parse_args()
    for case in json.loads(opts.fixtures.read_text(encoding="utf-8")):
        if case["id"] == opts.case:
            sim = replay(case["events"], case.get("epoch", EPOCH))
            print(json.dumps(dict(trace=sim.trace, waited=sim.waited, erased=sim.erased,
                                  usable_erased=sim.usable_erased, overspent=sim.overspent, violations=sim.violations,
                                  decisions=sim.decisions, stops=sim.stop_evidence), indent=2))
            return
    parser.error(f"unknown case {opts.case}")


if __name__ == "__main__":
    main()
