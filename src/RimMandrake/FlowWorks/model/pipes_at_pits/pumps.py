"""The pump: what one pump does today, the Conductor's proposal (a pump is a rate), one other answer, and the liquid intake.
Pure Python, no game. Item RIMMANDRAKE_STUDY_PIPES_AT_PITS_OFFLINE_BEFORE_ANY_CSHARP, part 4 and part 3.

    python3 src/RimMandrake/FlowWorks/model/pipes_at_pits/pumps.py [--json FILE]

TODAY (read 2026-11-30, file:line on the result page):
  - A pump is a WORLD MOVER: each cycle (250 ticks) it lifts up to levelsPerCycle notches (1 notch = 1,000 L) from a wet cell
    in its reach or at an Intake hose end on its net into the net's tanks (Building_LiquidPump.Tick). RM_LiquidPump: 1 notch,
    reach 1.5; kludged pumping station 2, reach 4; repaired 4, reach 4.  1 notch/cycle = 10,000 L an hour (2,500 ticks/h).
  - Fixtures draw from the net's TANKS, not from pumps: a sprinkler head pays 0.5 L per square per hour (25 squares = 12.5 L/h).
  - Pressure is a YES/NO: a sprinkler sprays only when a working pump is a machine on its net component
    (RM_Sprinkle.HasPressure). A second pump adds nothing to that yes; it adds its own lift to the tank filling.
  - So one basic pump anywhere on a net carries about 800 sprinkler heads; tanks hold 16 kL (2x2) to 64 kL (tall).

MODELS (each a pure step over one cycle; liquids per net are kept apart, one liquid per run here):
  today      tanks feed fixtures without limit; pumps fill tanks at their rate; a fixture runs only if any pump works.
  rate       (the Conductor's) the network delivers at most the SUM of its working pumps' rates a cycle, shared among the
             fixtures in proportion to what each asks; the world is drawn first (through the pumps' sources), tanks make up a
             shortfall; any rate left over fills tanks. A pump whose source surface lies deeper than its LIFT moves nothing
             from that source (it can still push tank liquid). No pipe route enters either number.
  head       (the other answer) a tank is the pressure: fixtures draw from tanks without a pump (gravity, like a water tower);
             pumps only lift into tanks, at their rate, from no deeper than their lift. Many and larger pumps matter only as
             refill over the day and at deep sources.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field

CYCLES_PER_HOUR = 10          # 2,500 ticks an hour / RM_PumpMath.CycleTicks 250 [measured: the code's constants]
NOTCH_L = 1000                # RM_Volume.LitresPerNotch


@dataclass
class Pump:
    name: str
    rate_l_per_cycle: float       # litres a cycle
    lift_m: float                 # deepest source surface it can draw from, metres below its ground
    working: bool = True


@dataclass
class Net:
    pumps: list
    fixtures: dict                # name -> litres a cycle asked
    tank_l: float = 0.0
    tank_cap_l: float = 0.0
    source_surface_m: float = 0.0  # how far below ground the source's surface stands (0 = brim)
    source_l: float = float("inf")
    log: list = field(default_factory=list)


def _effective(p: Pump, surface_m: float) -> float:
    if not p.working:
        return 0.0
    return p.rate_l_per_cycle if surface_m <= p.lift_m else 0.0


def step_today(n: Net):
    lift = 0.0
    for p in n.pumps:
        if p.working:
            take = min(p.rate_l_per_cycle, n.tank_cap_l - n.tank_l - lift, n.source_l)
            lift += max(0.0, take)
    n.source_l -= lift
    n.tank_l += lift
    pressure = any(p.working for p in n.pumps)
    got = {}
    for f, ask in n.fixtures.items():
        g = ask if (pressure and n.tank_l >= ask) else 0.0   # all-or-nothing pulse (RM_SprinklerKernel.Decide: Dry below need)
        n.tank_l -= g
        got[f] = g
    n.log.append(got)
    return got


def step_rate(n: Net):
    world = sum(_effective(p, n.source_surface_m) for p in n.pumps)
    push = sum(p.rate_l_per_cycle for p in n.pumps if p.working)          # a pump pushes tank liquid at its rate, any depth
    ask = sum(n.fixtures.values())
    from_world = min(world, ask, n.source_l)
    from_tank = min(max(0.0, min(push, ask) - from_world), n.tank_l)
    delivered = from_world + from_tank
    share = delivered / ask if ask > 0 else 0.0
    got = {f: a * share for f, a in n.fixtures.items()}
    n.source_l -= from_world
    n.tank_l -= from_tank
    spare = max(0.0, min(world - from_world, n.source_l, n.tank_cap_l - n.tank_l))
    n.tank_l += spare
    n.source_l -= spare
    n.log.append(got)
    return got


def step_head(n: Net):
    world = sum(_effective(p, n.source_surface_m) for p in n.pumps)
    lift = max(0.0, min(world, n.tank_cap_l - n.tank_l, n.source_l))
    n.tank_l += lift
    n.source_l -= lift
    got = {}
    for f, a in n.fixtures.items():
        g = min(a, n.tank_l)
        n.tank_l -= g
        got[f] = g
    n.log.append(got)
    return got


STEPS = {"today": step_today, "rate": step_rate, "head": step_head}

# illustrative pump classes for the proposal (litres a cycle, lift in metres) [a choice: tuning, not a bar]
SMALL = (250.0, 4.0)       # 2,500 L/h, lifts from 4 m
BASIC = (1000.0, 8.0)      # today's RM_LiquidPump rate (1 notch a cycle), lifts from 8 m
LARGE = (4000.0, 20.0)     # today's repaired station rate, lifts from the deepest dig (20 m)
SPRINKLER = 12.5 / CYCLES_PER_HOUR      # litres a cycle: one head, 25 squares at the ruled 0.5 L/h
FOUNTAIN = 3600.0 / CYCLES_PER_HOUR      # litres a cycle: a fountain jet of 1 L/s [guess: not designed yet]


def scenarios():
    """(name, pumps, fixtures, tank litres, source surface depth m). Every net has a small tank (4 kL) unless it says
    'no tank' (today's pump needs a tank to put its lift in: Building_LiquidPump.TryDraw's FillPlan)."""
    def pumps(*specs):
        return [Pump(f"p{i}", r, l) for i, (r, l) in enumerate(specs)]

    T = 4000.0
    S = []
    S.append(("small pump, 4 sprinklers", pumps(SMALL), {f"s{i}": SPRINKLER for i in range(4)}, T, 0.0))
    S.append(("basic pump, 900 sprinklers", pumps(BASIC), {f"s{i}": SPRINKLER for i in range(900)}, T, 0.0))
    S.append(("small pump, 1 fountain", pumps(SMALL), {"f": FOUNTAIN}, T, 0.0))
    S.append(("basic pump, 1 fountain", pumps(BASIC), {"f": FOUNTAIN}, T, 0.0))
    S.append(("basic pump, 3 fountains", pumps(BASIC), {f"f{i}": FOUNTAIN for i in range(3)}, T, 0.0))
    S.append(("3 basic pumps, 3 fountains", pumps(BASIC, BASIC, BASIC), {f"f{i}": FOUNTAIN for i in range(3)}, T, 0.0))
    S.append(("large pump, 3 fountains", pumps(LARGE), {f"f{i}": FOUNTAIN for i in range(3)}, T, 0.0))
    S.append(("basic pump, 3 fountains, 64 kL tank", pumps(BASIC), {f"f{i}": FOUNTAIN for i in range(3)}, 64000.0, 0.0))
    S.append(("basic pump, 1 fountain, no tank", pumps(BASIC), {"f": FOUNTAIN}, 0.0, 0.0))
    S.append(("basic pump at a 12 m pit, 1 fountain", pumps(BASIC), {"f": FOUNTAIN}, T, 12.0))
    S.append(("large pump at a 12 m pit, 1 fountain", pumps(LARGE), {"f": FOUNTAIN}, T, 12.0))
    S.append(("basic + large at a 12 m pit, 3 fountains", pumps(BASIC, LARGE), {f"f{i}": FOUNTAIN for i in range(3)}, T, 12.0))
    return S


def simulate(model, pumps_, fixtures, tank_cap, surface_m, hours=24, tank_start=None):
    n = Net([Pump(p.name, p.rate_l_per_cycle, p.lift_m) for p in pumps_], dict(fixtures),
            tank_l=tank_cap if tank_start is None else tank_start, tank_cap_l=tank_cap, source_surface_m=surface_m)
    for _ in range(hours * CYCLES_PER_HOUR):
        STEPS[model](n)
    ask = sum(fixtures.values())
    shares = [sum(g.values()) / ask if ask else 0 for g in n.log]
    h = CYCLES_PER_HOUR
    flips = sum(1 for a, b in zip(shares, shares[1:]) if abs(a - b) > 0.5)
    return {"first_hour_share": round(sum(shares[:h]) / h, 3), "last_hour_share": round(sum(shares[-h:]) / h, 3),
            "flips": flips, "tank_end_l": round(n.tank_l)}


def checks():
    """The model's own checks: conservation, no flicker, a second pump matters under 'rate', lift gates a deep source."""
    bad = []
    # conservation under rate: what fixtures got + tank change = what left the source
    n = Net([Pump("a", 1000, 8)], {"f": 360, "g": 360}, tank_l=500, tank_cap_l=16000, source_l=50000)
    t0, s0, got = n.tank_l, n.source_l, 0.0
    for _ in range(500):
        got += sum(step_rate(n).values())
    if abs((s0 - n.source_l) - (got + n.tank_l - t0)) > 1e-6:
        bad.append("rate model does not conserve")
    one = simulate("rate", [Pump("a", *BASIC)], {f"f{i}": FOUNTAIN for i in range(3)}, 4000.0, 0.0)
    two = simulate("rate", [Pump("a", *BASIC), Pump("b", *BASIC)], {f"f{i}": FOUNTAIN for i in range(3)}, 4000.0, 0.0)
    if not two["last_hour_share"] > one["last_hour_share"]:
        bad.append("a second pump adds nothing under rate")
    deep = simulate("rate", [Pump("a", *BASIC)], {"f": FOUNTAIN}, 0.0, 12.0)
    if deep["last_hour_share"] != 0:
        bad.append("a pump draws from below its lift")
    for name, ps, fx, cap, surf in scenarios():
        for m in STEPS:
            r = simulate(m, ps, fx, cap, surf)
            if m == "rate" and r["flips"] > 1:
                bad.append(f"{name}: rate flickers ({r['flips']} flips)")
    return bad


def intake_cases():
    """Part 3, the intake (outside reading point 12: no separate mouth depth). Its mouth is at the floor of its cell; it gives
    while the cell holds liquid AND the surface is within the lift of a working pump on its net."""
    out = []
    for pool_m, surface_m, lift_m in ((4.0, 0.0, 8.0), (4.0, 3.0, 8.0), (12.0, 9.0, 8.0), (12.0, 9.0, 20.0), (4.0, 4.0, 8.0)):
        dry = surface_m >= pool_m
        draws = not dry and surface_m <= lift_m
        reads = "dry" if dry else ("drawing" if draws else "too deep for the pumps on this net")
        out.append({"pool_depth_m": pool_m, "surface_below_brim_m": surface_m, "best_lift_m": lift_m, "draws": draws,
                    "reads": reads})
    return out


# ── the recommended transaction (outside reading points 7, 8, 9, 11): what the C# would do, in integer decilitres ─────────
@dataclass
class Ask:
    name: str
    liquid: str
    dl: int            # decilitres asked this cycle
    pulse: bool        # a whole pulse (a sprinkler): all or nothing, served first


def settle_recommended(pumps, surface_m, source_dl, tanks_dl: dict, cap_dl: int, source_liquid: str, asks):
    """One component, one cycle, one transaction:
      1. lift: each working pump whose lift reaches the source's surface lifts up to its rate into the tanks (room-limited);
      2. budget: B = the sum of the working pumps' rates, in dL;
      3. whole pulses first, in a stable order (by name), each only if the budget left and its liquid's stock cover it;
      4. the flows share the rest in proportion to their asks, each ask first capped by its liquid's stock; integer dL by
         largest remainder, ties by name; exactly the total given is debited.
    Returns (got: name -> dL, source_dl, tanks_dl)."""
    tanks = dict(tanks_dl)
    held = sum(tanks.values())
    for p in pumps:
        if p.working and surface_m <= p.lift_m:
            take = int(min(p.rate_l_per_cycle * 10, max(0, cap_dl - held), source_dl))
            if take > 0:
                tanks[source_liquid] = tanks.get(source_liquid, 0) + take
                held += take
                source_dl -= take
    budget = int(sum(p.rate_l_per_cycle * 10 for p in pumps if p.working))
    got = {a.name: 0 for a in asks}
    for a in sorted((a for a in asks if a.pulse), key=lambda a: a.name):
        if a.dl <= budget and a.dl <= tanks.get(a.liquid, 0):
            got[a.name] = a.dl
            budget -= a.dl
            tanks[a.liquid] -= a.dl
    flows = sorted((a for a in asks if not a.pulse), key=lambda a: a.name)
    # cap each ask by its liquid's stock (shared by the asks of that liquid in proportion)
    capped = {}
    for liq in sorted({a.liquid for a in flows}):
        mine = [a for a in flows if a.liquid == liq]
        want = sum(a.dl for a in mine)
        have = tanks.get(liq, 0)
        for a, q in zip(mine, _share([a.dl for a in mine], min(want, have), [a.name for a in mine])):
            capped[a.name] = q
    total = sum(capped.values())
    give = min(total, budget)
    names = [a.name for a in flows]
    for a, q in zip(flows, _share([capped[n] for n in names], give, names)):
        got[a.name] = q
        tanks[a.liquid] = tanks.get(a.liquid, 0) - q
    return got, source_dl, tanks


def _share(weights, total, names):
    """Integer shares of total in proportion to weights; the remainder by largest fraction, ties by name."""
    W = sum(weights)
    if W <= 0 or total <= 0:
        return [0] * len(weights)
    exact = [w * total / W for w in weights]
    base = [int(e) for e in exact]
    left = total - sum(base)
    order = sorted(range(len(weights)), key=lambda i: (-(exact[i] - base[i]), names[i]))
    for i in order[:left]:
        base[i] += 1
    return base


def recommended_cases():
    """The cases the outside reading named, run through the recommended transaction for a day."""
    rows = []

    def run(name, pumps_, flows, pulses, tanks, cap, surface=0.0, liquid="water", hours=24):
        src = 10 ** 12
        tanks = dict(tanks)
        total0 = src + sum(tanks.values())
        given = {n: 0 for n in list(flows) + list(pulses)}
        missed_pulses = 0
        for cyc in range(hours * CYCLES_PER_HOUR):
            asks = [Ask(n, lq, dl, False) for n, (lq, dl) in flows.items()]
            due = cyc % CYCLES_PER_HOUR == 0
            if due:
                asks += [Ask(n, lq, dl, True) for n, (lq, dl) in pulses.items()]
            got, src, tanks = settle_recommended(pumps_, surface, src, tanks, cap, liquid, asks)
            for n, v in got.items():
                given[n] += v
            if due:
                missed_pulses += sum(1 for n in pulses if got[n] == 0)
        conserved = total0 == src + sum(tanks.values()) + sum(given.values())
        share = {n: round(given[n] / (hours * CYCLES_PER_HOUR * flows[n][1]), 3) for n in flows}
        rows.append({"case": name, "flow_share": share, "missed_sprinkler_pulses": missed_pulses, "conserved_exact": conserved})

    small = [Pump("small", *SMALL)]
    basic = [Pump("basic", *BASIC)]
    F = int(FOUNTAIN * 10)
    P = int(12.5 * 10)
    run("small pump, 1 fountain + 1 sprinkler (reading point 8)", small, {"fountain": ("water", F)},
        {"sprinkler": ("water", P)}, {"water": 40000}, 40000)
    run("basic pump, 3 fountains (1,000 L shared 3 ways: reading point 11)", basic,
        {f"f{i}": ("water", F) for i in range(3)}, {}, {"water": 40000}, 40000)
    run("water in the tanks, no oil; a water and an oil fountain (reading point 9)", basic,
        {"water_f": ("water", F), "oil_f": ("oil", F)}, {}, {"water": 40000}, 40000)
    run("basic pump at a 12 m pit, 1 fountain, 4 kL tank", basic, {"f": ("water", F)}, {}, {"water": 40000}, 40000,
        surface=12.0)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    rows = []
    for name, ps, fx, cap, surf in scenarios():
        row = {"scenario": name, "tank_l": cap, "source_m": surf}
        for m in STEPS:
            row[m] = simulate(m, ps, fx, cap, surf)
        rows.append(row)
    bad = checks()
    rec = recommended_cases()
    for r in rec:
        if not r["conserved_exact"]:
            bad.append(f"recommended transaction does not conserve: {r['case']}")
    if rec[0]["missed_sprinkler_pulses"] != 0:
        bad.append("a sprinkler starves beside a fountain")
    if rec[2]["flow_share"]["oil_f"] != 0 or rec[2]["flow_share"]["water_f"] < 0.99:
        bad.append("an unavailable liquid takes budget from an available one")
    out = {"rows": rows, "problems": bad, "intake": intake_cases(), "recommended": rec,
           "today_heads_per_basic_pump": round(BASIC[0] / SPRINKLER)}
    for r in rows:
        print(f"{r['scenario']:<42} " + "  ".join(
            f"{m}: {r[m]['first_hour_share']:.2f}/{r[m]['last_hour_share']:.2f} flips {r[m]['flips']}" for m in STEPS))
    print("heads per basic pump today:", out["today_heads_per_basic_pump"])
    for r in rec:
        print("recommended:", r)
    for r in out["intake"]:
        print("intake:", r)
    print("problems:", bad or "none")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=1)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
