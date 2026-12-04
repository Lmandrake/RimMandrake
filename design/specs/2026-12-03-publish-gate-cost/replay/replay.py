#!/usr/bin/env python3
"""A discrete-event replay of the publish door's own timing records: slot counts, fixed machine roles and routing.

Item RIMMANDRAKE_REPLAY_PUBLISH_RECORDS_SLOTS_AND_ROUTING. The answer page is answer.md beside this file.

    python3 replay.py extract <door_arch.jsonl> <door_steve.jsonl>   writes records.json.gz (the committed input)
    python3 replay.py validate                                       step 2: does the replay reproduce the past?
    python3 replay.py cases                                          steps 3 and 4: every case on the same arrivals
    python3 replay.py all                                            both: the text that answer.md quotes

THE INPUT (one door record line per publish, door_timing.py). MEASURED: the record holds it. DERIVED: computed here.
- machine        MEASURED  which machine's record file the line came from
- start          MEASURED  the publish's start (door_timing.begin), whole seconds UTC
- total_s        MEASURED  the publish's wall time
- slot_wait_s    MEASURED  its wait for a wide slot. A publish killed while it waited records 0 (the door adds the wait
                           after the take returns): such a publish (result ERROR, no check ran) has its wait UNMEASURED,
                           holds no slot here, and is left out of the error figures.
- lane           MEASURED  "wide" (took the gate), "independent" or "none"
- checks         MEASURED  each door check: kind, test, s (its own wall seconds), wait_s (its wait for a check slot)
- result         MEASURED  "PUBLISHED <sha>", "REFUSED: ..." or "ERROR: ..."
- request        DERIVED   start + PRE_S: when the publish asks for the slot. PRE_S is half of the gap measured around
                           the slot (median_gap_s); a constant shift, so it changes no order and no wait.
- hold           DERIVED   how long the publish held its slot: the makespan of its recorded checks (each check's
                           wait_s + s, six workers taking them in order, tree checks then pipeline checks: the door's
                           ThreadPoolExecutor(6)) plus CHECKOUT_S, one constant for the checkout of the kept tree, the
                           one fitted number (validate prints the error at other values). total_s - slot_wait_s is
                           NOT the hold: the push and its retries come after the slot is dropped.
- check work     MEASURED  as wall seconds of each check under that moment's load. Processor seconds are not in the
                           record; nothing here is processor time.

TWO MEASURED CORRECTIONS TO THE PAST (validate prints the error without each):
- the record starts with the queue already full: the first SteveDesktop publishes waited 40-53 min behind publishes
  that began before the record. Each slot is seeded busy until the measured take of the first publish that waited.
- the trial run RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT published at 7:25 and 8:01 PM PST with two
  slots before the 8:25 PM commit made two slots the machine's count: its holds overlap another holder's.

THE MODEL. Level 1 (the gate): first come first served on each machine's wide slots, with the door's reach rule
(treecheck_slots.py: a waiter takes the lowest free slot under its own count; a publish keeps the count it began with),
holds as derived. Level 2 (the checks): each hold is rebuilt from its checks (s only), six workers per publish, each
check holding one of the machine's check slots (checks_n = cores / 2) first come first served across every publish of
the machine, independent-lane publishes included, plus a fixed part per publish calibrated so that level 2 at the past's
slot counts gives the level-1 holds. The fixed part holds the checkout and every check-slot wait the model does not
make itself (on Archmagi mostly the load-average veto). Level 2 is what lets a case add slots or move publishes: more
holders share the same check slots.

WHAT IT CANNOT SHOW: memory, disk and I/O pressure; a check that runs slower because more checks run beside it (check
seconds are as recorded, or a stated per-test figure of the other machine); arrivals that would come earlier when waits
are shorter (arrivals are fixed, open loop); publishes killed before their record line was written; the transfer of a
candidate to another machine (a fetch of a few commits, seconds, not modelled).
"""
import gzip
import heapq
import json
import os
import statistics
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
RECORDS = os.path.join(HERE, "records.json.gz")
CORES = {"Archmagi": 14, "SteveDesktop": 18}
CHECK_SLOTS = {m: max(2, c // 2) for m, c in CORES.items()}       # treecheck_slots.checks_n(): half the cores
WORKERS = 6                                                         # publish._run_tree_checks: ThreadPoolExecutor(6)
STEVE_SECOND_SLOT = datetime.fromisoformat("2026-12-04T04:25:00+00:00").timestamp()   # commit a33e061e6f9, 8:25 PM PST
TRIAL_RUN = "open-gate-capacity-and-tip-v"     # its publishes carried two slots before that commit (overlap measured)
MACHINES = ("Archmagi", "SteveDesktop")
CHECKOUT_S = 0.0     # fitted: validate() shows the error at 0, 30 and 60 s
SEED = True
TRIAL_TWO = True


def real_slots(machine, t, p=None):
    """The wide slot count that a publish asking at t got (MEASURED: the brief, commit a33e061e6f9, the overlaps)."""
    if machine == "Archmagi":
        return 2
    if TRIAL_TWO and p is not None and TRIAL_RUN in (p.get("run") or "") and p["m"] == "SteveDesktop":
        return 2
    return 2 if t >= STEVE_SECOND_SLOT else 1


# ---------------------------------------------------------------- input


def extract(arch_path, steve_path, out=RECORDS):
    """Keep the fields the replay reads; write them gzipped beside this file."""
    keep = []
    for path, m in ((arch_path, "Archmagi"), (steve_path, "SteveDesktop")):
        with open(path, errors="replace") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                keep.append({"m": m, "start": r["start"], "total_s": r.get("total_s") or 0.0,
                             "slot_wait_s": r.get("slot_wait_s") or 0.0, "lane": r.get("lane"),
                             "result": str(r.get("result"))[:120], "run": r.get("run"),
                             "checks": [[c.get("kind"), c.get("test"), c.get("s") or 0.0, c.get("wait_s") or 0.0]
                                        for c in r.get("checks", ())]})
    with gzip.open(out, "wt") as f:
        json.dump(keep, f, separators=(",", ":"))
    return len(keep)


def load(path=RECORDS):
    with gzip.open(path, "rt") as f:
        recs = json.load(f)
    for r in recs:
        r["t0"] = datetime.fromisoformat(r["start"]).timestamp()
    recs.sort(key=lambda r: r["t0"])
    return recs


def makespan(durs, workers=WORKERS):
    """Wall time of `durs` run in order by `workers` workers, each taking the next when it is free (Executor.map)."""
    if not durs:
        return 0.0
    h = [0.0] * workers
    for d in durs:
        heapq.heappush(h, heapq.heappop(h) + d)
    return max(h)


def check_makespan(checks, with_wait=True):
    tc = [s + (w if with_wait else 0) for k, _t, s, w in checks if k == "tree check"]
    pc = [s + (w if with_wait else 0) for k, _t, s, w in checks if k != "tree check"]
    return makespan(tc) + makespan(pc)


def median_gap_s(recs, machine):
    """MEASURED: at one slot, E_prev - (S + W) for each waiter, the end nearest its take (within 300 s): the time a
    publish spends around its hold (before the ask, after the drop)."""
    wide = [r for r in recs if r["m"] == machine and r["lane"] == "wide"]
    gaps = []
    for r in wide:
        if r["slot_wait_s"] <= 0 or (machine == "SteveDesktop" and r["t0"] >= STEVE_SECOND_SLOT):
            continue
        a = r["t0"] + r["slot_wait_s"]
        ends = [x["t0"] + x["total_s"] for x in wide if x is not r and abs(x["t0"] + x["total_s"] - a) < 300]
        if ends:
            gaps.append(min(ends, key=lambda e: abs(e - a)) - a)
    return statistics.median(gaps) if gaps else 0.0


def prepare(recs, checkout_s=None):
    """-> the publishes that run checks (wide and independent), with request and hold DERIVED (module doc)."""
    checkout_s = CHECKOUT_S if checkout_s is None else checkout_s
    gap = {m: median_gap_s(recs, m) for m in MACHINES}
    seen = set()
    for r in sorted(recs, key=lambda r: r["t0"] + r["total_s"]):
        x = r["result"]
        r["noop"] = r["lane"] == "wide" and x.startswith("PUBLISHED") and x.split()[1] in seen
        if x.startswith("PUBLISHED"):
            seen.add(x.split()[1])
    pubs = []
    for r in recs:
        if r["lane"] not in ("wide", "independent"):
            continue
        killed_waiting = r["result"].startswith("ERROR") and not r["checks"]
        pubs.append({"id": len(pubs), "m": r["m"], "t0": r["t0"], "wide": r["lane"] == "wide", "run": r["run"],
                     "request": r["t0"] + gap[r["m"]] / 2,
                     "hold": 0.0 if killed_waiting else checkout_s + check_makespan(r["checks"]),
                     "wait": r["slot_wait_s"], "measured": not killed_waiting, "noop": r["noop"],
                     "checks": [(k, t, s) for k, t, s, _w in r["checks"]],
                     "check_wait": sum(w for _k, _t, _s, w in r["checks"])})
    return pubs, gap


def seeds(pubs):
    """-> {machine: [busy-until per slot]}: each slot of the machine busy until the measured take of the first
    publish that waited, when that publish is among the first to take a slot (the queue the record did not see)."""
    out = {}
    for m in MACHINES:
        ws = sorted((p for p in pubs if p["wide"] and p["m"] == m and p["measured"]),
                    key=lambda p: p["request"] + p["wait"])
        n = real_slots(m, ws[0]["request"], ws[0]) if ws else 0
        out[m] = [p["request"] + p["wait"] for p in ws[:n] if p["wait"] > 60] if SEED else []
    return out


# ---------------------------------------------------------------- the event loop (levels 1 and 2)


def replay(pubs, slots_of, route=None, hold_of=None, dur=None, fixed=None, leave=None, seed=None, checks=False):
    """One run of the doors on both machines.

    slots_of(machine, t, pub) -> the slot count a publish asking at t gets.
    route(pub, state) -> the machine whose gate a wide publish queues at (default: its own).
    checks=False (level 1): a holder holds hold_of(pub, machine) (default its derived hold).
    checks=True (level 2): a holder's hold is fixed[id] + its checks, dur(test, s, from, to) seconds each, six workers,
    each check holding one of CHECK_SLOTS[machine] machine-wide check slots, first come first served.
    leave[id] -> a time at which a still-waiting publish leaves the gate unserved (its work is on main).
    seed[machine] -> busy-until times of slots held at the start.
    -> (results {id: dict(m, wait, acquire, release)}, peak running checks per machine, peak wanted checks).
    """
    hold_of = hold_of or (lambda p, m: p["hold"])
    dur = dur or (lambda t, s, a, b: s)
    fixed = fixed or {}
    leave = leave or {}
    held = {m: {} for m in MACHINES}             # slot index -> True while held
    waiting = {m: [] for m in MACHINES}
    cq = {m: [] for m in MACHINES}
    running = {m: 0 for m in MACHINES}
    active = {m: [] for m in MACHINES}
    peak = {m: 0 for m in MACHINES}
    wanted = {m: 0 for m in MACHINES}
    out, events, seq = {}, [], [0]

    def push(t, order, kind, x):
        heapq.heappush(events, (t, order, seq[0], kind, x))
        seq[0] += 1

    for m, ts in (seed or {}).items():
        for i, t in enumerate(ts):
            held[m][i] = True
            push(t, 0, "unseed", (m, i))
    for p in pubs:
        if p["wide"] or checks:
            push(p["request"], 2, "arrive", p)
        if p["wide"] and p["id"] in leave:
            push(leave[p["id"]], 3, "leave", p)

    def finish(st, now):
        m = st["m"]
        out[st["p"]["id"]] = {"m": m, "wait": st["acquire"] - st["p"]["request"], "acquire": st["acquire"],
                              "release": now, "left": False}
        if st["slot"] is not None:
            held[m][st["slot"]] = False
            serve(m, now)

    def begin_hold(st, now):
        if not checks:
            push(now + hold_of(st["p"], st["m"]), 1, "end", st)
        else:
            push(now + fixed.get(st["p"]["id"], 0.0), 1, "phase", st)

    def serve(m, now):
        still = []
        for st, reach in waiting[m]:
            got = next((i for i in range(reach) if not held[m].get(i)), None)
            if got is None:
                still.append((st, reach))
                continue
            held[m][got] = True
            st["slot"], st["acquire"] = got, now
            begin_hold(st, now)
        waiting[m] = still

    def dispatch(m, now):
        while cq[m] and running[m] < CHECK_SLOTS[m]:
            st, (_k, test, s) = cq[m].pop(0)
            running[m] += 1
            push(now + dur(test, s, st["p"]["m"], m), 1, "done", st)
        peak[m] = max(peak[m], running[m])

    def feed(st, now):
        m = st["m"]
        while st["todo"] and st["out"] < WORKERS:
            cq[m].append((st, st["todo"].pop(0)))
            st["out"] += 1
        wanted[m] = max(wanted[m], sum(min(WORKERS, len(a["todo"]) + a["out"]) for a in active[m]))
        dispatch(m, now)

    while events:
        now, _o, _s, kind, x = heapq.heappop(events)
        if kind == "unseed":
            m, i = x
            held[m][i] = False
            serve(m, now)
        elif kind == "arrive":
            p = x
            m = route(p, {"now": now, "held": held, "waiting": waiting, "slots_of": slots_of}) \
                if (route and p["wide"]) else p["m"]
            st = {"p": p, "m": m, "todo": [], "out": 0, "slot": None, "acquire": now,
                  "phases": [[c for c in p["checks"] if c[0] == "tree check"],
                             [c for c in p["checks"] if c[0] != "tree check"]]}
            if p["wide"]:
                waiting[m].append((st, slots_of(m, now, p)))
                serve(m, now)
            else:
                begin_hold(st, now)
        elif kind == "leave":
            for m in MACHINES:
                for w in list(waiting[m]):
                    if w[0]["p"] is x:
                        waiting[m].remove(w)
                        out[x["id"]] = {"m": m, "wait": now - x["request"], "acquire": now, "release": now,
                                        "left": True}
        elif kind == "end":
            finish(x, now)
        elif kind == "phase":
            st = x
            if st not in active[st["m"]]:
                active[st["m"]].append(st)
            while st["phases"] and not st["phases"][0]:
                st["phases"].pop(0)
            if st["phases"]:
                st["todo"] = list(st["phases"].pop(0))
                feed(st, now)
            else:
                active[st["m"]].remove(st)
                finish(st, now)
        elif kind == "done":
            st = x
            m = st["m"]
            running[m] -= 1
            st["out"] -= 1
            if st["todo"]:
                feed(st, now)
            elif st["out"] == 0:
                push(now, 1, "phase", st)
            dispatch(m, now)
    return out, peak, wanted


def calibrate(pubs, seed, rounds=6):
    """-> fixed[id] so that level 2 at the past's slot counts gives each publish its level-1 hold (a fixed point)."""
    fixed = {p["id"]: 0.0 for p in pubs}
    for _ in range(rounds):
        got, _pk, _w = replay(pubs, real_slots, fixed=fixed, seed=seed, checks=True)
        for p in pubs:
            r = got[p["id"]]
            span = r["release"] - r["acquire"] - fixed[p["id"]]
            fixed[p["id"]] = max(0.0, p["hold"] - span)
    return fixed


# ---------------------------------------------------------------- per-test seconds on each machine


def q(xs, f):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(f * len(xs)))] if xs else None


def make_dur(pubs, mode):
    """-> dur(test, s, from, to), and the median per-test ratio of seconds between the machines (MEASURED).
    'loaded': a check on its own machine takes its recorded seconds; moved, it is scaled by the ratio of the test's
    medians on the two machines. 'quiet' (an ESTIMATE of a machine that runs no agents): the smaller of that and the
    test's 25th percentile on the machine where it runs. A test never seen on the target machine: the median ratio."""
    ts = {}
    for p in pubs:
        for _k, t, s in p["checks"]:
            ts.setdefault((p["m"], t), []).append(s)
    med = {k: statistics.median(v) for k, v in ts.items()}
    p25 = {k: q(v, 0.25) for k, v in ts.items()}
    ratios = {}
    for a in MACHINES:
        for b in MACHINES:
            rs = [med[(b, t)] / max(0.05, v) for (m, t), v in med.items() if m == a and (b, t) in med]
            ratios[(a, b)] = statistics.median(rs) if rs else 1.0

    def dur(test, s, a, b):
        if a == b:
            moved = s
        elif (a, test) in med and (b, test) in med:
            moved = s * med[(b, test)] / max(0.05, med[(a, test)])
        else:
            moved = s * ratios[(a, b)]
        if mode == "quiet" and (b, test) in p25:
            return min(moved, p25[(b, test)])
        return moved
    return dur, ratios


def ratio_at(pubs, f, min_n=5, min_s=2.0):
    """MEASURED: the median over tests (seen at least min_n times on each machine) of the ratio of the test's f-th
    percentile seconds, SteveDesktop over Archmagi. At f=0.1 both readings are the least loaded ones."""
    ts = {}
    for p in pubs:
        for _k, t, s in p["checks"]:
            ts.setdefault((p["m"], t), []).append(s)
    rs = [q(ts[("SteveDesktop", t)], f) / q(v, f) for (m, t), v in ts.items()
          if m == "Archmagi" and len(v) >= min_n and len(ts.get(("SteveDesktop", t), ())) >= min_n and q(v, f) > min_s]
    return statistics.median(rs) if rs else float("nan")


# ---------------------------------------------------------------- reports


def errors(pubs, got, m):
    ws = [p for p in pubs if p["wide"] and p["m"] == m and p["measured"]]
    meas = sum(p["wait"] for p in ws) / 3600
    sim = sum(got[p["id"]]["wait"] for p in ws) / 3600
    err = [abs(got[p["id"]]["wait"] - p["wait"]) / 60 for p in ws]
    return {"n": len(ws), "meas_h": meas, "sim_h": sim, "rel": (sim - meas) / max(meas, 1e-9),
            "err_med": statistics.median(err), "err_p90": q(err, 0.9),
            "med_meas": statistics.median([p["wait"] for p in ws]) / 60,
            "med_sim": statistics.median([got[p["id"]]["wait"] for p in ws]) / 60,
            "p95_meas": q([p["wait"] for p in ws], 0.95) / 60,
            "p95_sim": q([got[p["id"]]["wait"] for p in ws], 0.95) / 60}


def validate(recs=None, out=sys.stdout):
    """Step 2. -> {(variant, machine): errors}."""
    global SEED, TRIAL_TWO
    recs = recs or load()
    say = lambda *a: print(*a, file=out)
    pubs, gap = prepare(recs)
    say("STEP 2: the replay against the past (wide publishes; the past's slot counts)")
    say("  time around the hold, MEASURED (median of E_prev - (S+W)): " +
        ", ".join("%s %.0f s" % (m, gap[m]) for m in MACHINES))
    say("  killed while waiting (wait UNMEASURED, left out): " + ", ".join(
        "%s %d" % (m, sum(1 for p in pubs if p["wide"] and p["m"] == m and not p["measured"])) for m in MACHINES))
    say("  variant | machine | n | wait hours measured -> replayed | per-publish error median / 90th pct, min | "
        "median wait measured -> replayed | 95th pct measured -> replayed, min")
    rows = {}
    variants = [("level 1, checkout 0 s, both corrections", 0.0, True, True),
                ("level 1, checkout 30 s", 30.0, True, True),
                ("level 1, checkout 60 s", 60.0, True, True),
                ("level 1, no seed", 0.0, False, True),
                ("level 1, no trial-run correction", 0.0, True, False)]
    for name, co, sd, tt in variants:
        SEED, TRIAL_TWO = sd, tt
        pv, _ = prepare(recs, co)
        got, _pk, _w = replay(pv, real_slots, seed=seeds(pv))
        for m in MACHINES:
            e = errors(pv, got, m)
            rows[(name, m)] = e
            say("  %-38s | %-12s | %2d | %5.1f -> %5.1f (%+4.0f%%) | %4.1f / %5.1f | %5.1f -> %5.1f | %5.1f -> %5.1f" % (
                name, m, e["n"], e["meas_h"], e["sim_h"], 100 * e["rel"], e["err_med"], e["err_p90"],
                e["med_meas"], e["med_sim"], e["p95_meas"], e["p95_sim"]))
    SEED, TRIAL_TWO = True, True
    seed = seeds(pubs)
    fixed = calibrate(pubs, seed)
    got, peak, wanted = replay(pubs, real_slots, fixed=fixed, seed=seed, checks=True)
    for m in MACHINES:
        e = errors(pubs, got, m)
        rows[("level 2", m)] = e
        ws = [p for p in pubs if p["wide"] and p["m"] == m and p["measured"]]
        herr = [abs(got[p["id"]]["release"] - got[p["id"]]["acquire"] - p["hold"]) / 60 for p in ws]
        say("  %-38s | %-12s | %2d | %5.1f -> %5.1f (%+4.0f%%) | %4.1f / %5.1f | %5.1f -> %5.1f | %5.1f -> %5.1f" % (
            "level 2 (holds rebuilt from checks)", m, e["n"], e["meas_h"], e["sim_h"], 100 * e["rel"], e["err_med"],
            e["err_p90"], e["med_meas"], e["med_sim"], e["p95_meas"], e["p95_sim"]))
        say("      hold error median %.1f / 90th pct %.1f min; fixed part median %.1f min; peak checks %d of K=%d" % (
            statistics.median(herr), q(herr, 0.9), statistics.median([fixed[p["id"]] / 60 for p in ws]), peak[m],
            CHECK_SLOTS[m]))
    return rows


def route_free_slot(slots):
    """A wide publish goes to a machine with a free slot (its own first); with none free, to the shorter queue per
    slot (its own on a tie)."""
    def route(p, s):
        best = None
        for m in sorted(MACHINES, key=lambda m: m != p["m"]):
            n = slots(m, s["now"], p)
            free = sum(1 for i in range(n) if not s["held"][m].get(i))
            if free > len(s["waiting"][m]):
                return m
            key = (len(s["waiting"][m]) - free + 1) / max(1, n)
            if best is None or key < best[0]:
                best = (key, m)
        return best[1]
    return route


def case_stats(pubs, got, span):
    ws = [p for p in pubs if p["wide"] and p["measured"]]
    w = [got[p["id"]]["wait"] for p in ws]
    t_first = min(p["request"] for p in ws)
    last = max(got[p["id"]]["release"] for p in ws)
    return {"median_min": statistics.median(w) / 60, "p95_min": q(w, 0.95) / 60, "wait_h": sum(w) / 3600,
            "per_hour": len(ws) / (max(span, last - t_first) / 3600), "last_h": (last - t_first) / 3600,
            "share": {m: sum(1 for p in ws if got[p["id"]]["m"] == m) for m in MACHINES}}


def case_list(pubs):
    two = lambda **kw: (lambda m, t, p=None: kw.get(m, 2))
    to = lambda m: (lambda p, s: m)
    noop_leave = {p["id"]: p["request"] + 0.001 for p in pubs if p["noop"]}
    return [
        ("the past (SteveDesktop 1 slot, 2 from 8:25 PM PST; Archmagi 2)", real_slots, None, "loaded", None),
        ("SteveDesktop 1 slot, Archmagi 2", two(SteveDesktop=1), None, "loaded", None),
        ("SteveDesktop 2 slots, Archmagi 2", two(SteveDesktop=2), None, "loaded", None),
        ("SteveDesktop 3 slots, Archmagi 2", two(SteveDesktop=3), None, "loaded", None),
        ("SteveDesktop 4 slots, Archmagi 2", two(SteveDesktop=4), None, "loaded", None),
        ("Archmagi builds, SteveDesktop only publishes: 2 slots, checks as loaded", two(SteveDesktop=2),
         to("SteveDesktop"), "loaded", None),
        ("Archmagi builds, SteveDesktop only publishes: 2 slots, quiet (ESTIMATE)", two(SteveDesktop=2),
         to("SteveDesktop"), "quiet", None),
        ("Archmagi builds, SteveDesktop only publishes: 3 slots, quiet (ESTIMATE)", two(SteveDesktop=3),
         to("SteveDesktop"), "quiet", None),
        ("SteveDesktop builds, Archmagi only publishes: 2 slots, checks as loaded", two(), to("Archmagi"), "loaded",
         None),
        ("SteveDesktop builds, Archmagi only publishes: 2 slots, quiet (ESTIMATE)", two(), to("Archmagi"), "quiet",
         None),
        ("free-slot routing, SteveDesktop 1 + Archmagi 2", two(SteveDesktop=1), route_free_slot(two(SteveDesktop=1)),
         "loaded", None),
        ("free-slot routing, SteveDesktop 2 + Archmagi 2", two(), route_free_slot(two()), "loaded", None),
        ("a waiter whose work is on main leaves at once (bound), the past's slots", real_slots, None, "loaded",
         noop_leave),
        ("free-slot routing 2 + 2, and a waiter whose work is on main leaves", two(), route_free_slot(two()), "loaded",
         noop_leave),
    ]


def cases(recs=None, out=sys.stdout):
    """Steps 3 and 4. -> {case name: stats}."""
    recs = recs or load()
    say = lambda *a: print(*a, file=out)
    pubs, gap = prepare(recs)
    seed = seeds(pubs)
    fixed = calibrate(pubs, seed)
    quiet_fixed = {p["id"]: CHECKOUT_S for p in pubs}
    durs = {"loaded": make_dur(pubs, "loaded")[0], "quiet": make_dur(pubs, "quiet")[0]}
    ratios = make_dur(pubs, "loaded")[1]
    ws = [p for p in pubs if p["wide"] and p["measured"]]
    span = max(p["request"] for p in ws) - min(p["request"] for p in ws)
    say("STEPS 3-4: the cases on the same arrivals (%d wide publishes with a measured wait, %d independent; "
        "arrivals over %.1f h)" % (len(ws), sum(not p["wide"] for p in pubs), span / 3600))
    say("  per-test seconds, median ratio SteveDesktop / Archmagi for the same test (MEASURED): %.2f" %
        ratios[("Archmagi", "SteveDesktop")])
    say("  per-test seconds at each test's 10th percentile on both machines, median ratio (MEASURED): %.2f" %
        ratio_at(pubs, 0.1))
    say("  case | wait median / 95th pct, min | wait hours | finished wide publishes an hour | last ends, h | "
        "wide publishes served A/S | peak running checks (wanted) per machine, of its cores")
    mw = [p["wait"] for p in ws]
    say("  %-78s | %5.1f / %6.1f | %5.1f |  --  |  --   | %3d/%3d | --" % (
        "MEASURED: the record itself", statistics.median(mw) / 60, q(mw, 0.95) / 60, sum(mw) / 3600,
        sum(1 for p in ws if p["m"] == "Archmagi"), sum(1 for p in ws if p["m"] == "SteveDesktop")))
    res = {}
    for name, slots, route, mode, leave in case_list(pubs):
        seed_here = seed if slots is real_slots else None
        got, peak, wanted = replay(pubs, slots, route=route, dur=durs[mode],
                                   fixed=fixed if mode == "loaded" else quiet_fixed, leave=leave, seed=seed_here,
                                   checks=True)
        st = case_stats(pubs, got, span)
        res[name] = st
        say("  %-78s | %5.1f / %6.1f | %5.1f | %4.2f | %5.1f | %3d/%3d | %s" % (
            name, st["median_min"], st["p95_min"], st["wait_h"], st["per_hour"], st["last_h"],
            st["share"]["Archmagi"], st["share"]["SteveDesktop"],
            ", ".join("%s %d (%d) of %d" % (m[:5], peak[m], wanted[m], CORES[m]) for m in MACHINES)))
    noops = [p for p in pubs if p["noop"]]
    say("  wide publishes whose work was on main before they landed: %d; their measured waits %.1f h, holds %.1f h" % (
        len(noops), sum(p["wait"] for p in noops) / 3600, sum(p["hold"] for p in noops) / 3600))
    return res


def main(argv):
    if argv[:1] == ["extract"] and len(argv) == 3:
        print("kept %d records -> %s" % (extract(argv[1], argv[2]), RECORDS))
    elif argv == ["validate"]:
        validate()
    elif argv == ["cases"]:
        cases()
    elif argv == ["all"]:
        recs = load()
        validate(recs)
        print()
        cases(recs)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
