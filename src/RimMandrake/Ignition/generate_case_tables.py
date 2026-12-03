#!/usr/bin/env python3
"""Generate deterministic JSON case tables for RimMandrake.Ignition pure-C# kernels.

Reads the kept Python simulator (`design/specs/2026-12-01-ignition-engine-proof/sim`)
directly for moving fire edge, ember flight/landing, plume puffs, and room exchange,
and evaluates the deterministic reference wind composition model (saved phase & seeds).

Usage:
    python3 src/RimMandrake/Ignition/generate_case_tables.py          # write JSON tables
    python3 src/RimMandrake/Ignition/generate_case_tables.py --check  # verify committed tables match
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SIM_DIR = REPO / "design" / "specs" / "2026-12-01-ignition-engine-proof" / "sim"
OUT_DIR = HERE / "Source" / "SelfTest" / "CaseTables"

if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from embers import (  # noqa: E402
    EMISSION_INTERVAL,
    EmberField,
    Flight,
    drift as ember_drift,
    drift_speed,
    ember_rate,
    flight_seconds,
    ignition_chance,
    source_heat,
)
from gas import AIR_STEP, HARM  # noqa: E402
from kernel import KernelFire, travel  # noqa: E402
from model import (  # noqa: E402
    FUEL,
    STEP,
    TICKS_PER_SECOND,
    Burn,
    Fuel,
    Simulation,
    WetLine,
    Wind,
    World,
    bearing,
)
from plumes import BIN, CLUSTER, LIFETIME, PUFF_BUDGET, PlumeSmoke, Puff  # noqa: E402
from scenarios import barn, start, steady  # noqa: E402
from vanilla import VanillaFire  # noqa: E402


# ---------------------------------------------------------------------------
# Deterministic reference wind composition model (matches RM_WindKernel.cs)
# Uses exact SplitMix64 / float64 math so C# and Python agree bit-for-bit.
# ---------------------------------------------------------------------------

MASK64 = (1 << 64) - 1


def splitmix64_next(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & MASK64
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
    z = (z ^ (z >> 31)) & MASK64
    return state, z


def u64_to_unit(v: int) -> float:
    return (v >> 11) * (1.0 / float(1 << 53))


def wrap_degrees(deg: float) -> float:
    return deg % 360.0


def angular_diff_deg(from_deg: float, to_deg: float) -> float:
    d = (to_deg - from_deg + 180.0) % 360.0 - 180.0
    return d


def wind_compose_step(
    *,
    tick: int,
    weather_strength: float,
    weather_bearing_deg: float,
    prevailing_enabled: bool,
    prevailing_bearing_deg: float,
    prevailing_bias: float,
    phase_bias: float,
    phase_gust: float,
    phase_lull: float,
    bias_seed: int,
    gust_seed: int,
    local_sources: list[dict],
    query_cell: tuple[int, int],
    calm_threshold: float = 0.08,
) -> dict:
    # Deterministic per-seed phase offsets derived from saved seeds
    _, b_raw = splitmix64_next(bias_seed & MASK64)
    _, g_raw = splitmix64_next(gust_seed & MASK64)
    bias_offset = u64_to_unit(b_raw) * 2.0 * math.pi
    gust_offset = u64_to_unit(g_raw) * 2.0 * math.pi

    # Slow-changing bearing drift (degrees) and strength envelopes
    slow_drift_deg = 22.0 * math.sin(phase_bias + bias_offset) + 9.0 * math.cos(0.47 * phase_bias + 1.3 * bias_offset)
    gust_wave = 0.5 + 0.5 * math.sin(phase_gust + gust_offset)
    lull_wave = 0.5 + 0.5 * math.cos(phase_lull + 0.7 * gust_offset)

    # Gusts boost up to +45%, lulls can drop down to 0 (true calm)
    envelope = (0.75 + 0.70 * (gust_wave ** 2)) * (0.0 + 1.0 * (lull_wave ** 1.5))
    base_strength = max(0.0, weather_strength * envelope)

    # Compose bearing: weather bearing + slow drift, optionally pulled toward prevailing
    raw_bearing = wrap_degrees(weather_bearing_deg + slow_drift_deg)
    if prevailing_enabled and prevailing_bias > 0.0:
        pull = max(0.0, min(1.0, prevailing_bias))
        delta = angular_diff_deg(raw_bearing, prevailing_bearing_deg)
        composed_bearing = wrap_degrees(raw_bearing + delta * pull)
    else:
        composed_bearing = raw_bearing

    rad = math.radians(composed_bearing)
    vx = base_strength * math.cos(rad)
    vy = base_strength * math.sin(rad)

    # Local bounded sources: "fan" (directional push) or "fire_inflow" (draws air inward toward hot center)
    qx, qy = query_cell
    for src in local_sources:
        if not src.get("active", True):
            continue
        sx, sy = src["x"], src["y"]
        radius = float(src["radius"])
        strength = float(src["strength"])
        if radius <= 0.0 or strength <= 0.0:
            continue
        dx = qx - sx
        dy = qy - sy
        dist = math.hypot(dx, dy)
        if dist > radius:
            continue
        falloff = max(0.0, 1.0 - dist / radius)
        kind = src["kind"]
        if kind == "fan":
            frad = math.radians(float(src["bearing_deg"]))
            vx += strength * falloff * math.cos(frad)
            vy += strength * falloff * math.sin(frad)
        elif kind == "fire_inflow":
            if dist > 1e-6:
                vx += (-dx / dist) * strength * falloff
                vy += (-dy / dist) * strength * falloff

    total_strength = math.hypot(vx, vy)
    if total_strength < calm_threshold:
        return {
            "strength": 0.0,
            "bearing_deg": composed_bearing,
            "vx": 0.0,
            "vy": 0.0,
            "is_calm": True,
        }
    out_bearing = wrap_degrees(math.degrees(math.atan2(vy, vx)))
    return {
        "strength": total_strength,
        "bearing_deg": out_bearing,
        "vx": vx,
        "vy": vy,
        "is_calm": False,
    }


def build_wind_cases() -> dict:
    samples = []
    configs = [
        ("ordinary_east_no_prevailing", 6.0, 0.0, False, 0.0, 0.0, 0.25, 0.80, 0.30, 101, 202, [], (50, 50)),
        ("ordinary_oblique_27deg", 6.0, 27.0, False, 0.0, 0.0, 1.10, 1.40, 0.20, 101, 202, [], (50, 50)),
        ("prevailing_bias_south_pull", 6.0, 27.0, True, 90.0, 0.45, 1.10, 1.40, 0.20, 101, 202, [], (50, 50)),
        ("true_calm_lull_zero_vector", 6.0, 45.0, False, 0.0, 0.0, 0.50, 0.50, 2.95, 101, 202, [], (50, 50)),
        ("gale_strong_gust", 22.0, 135.0, False, 0.0, 0.0, 0.0, 1.57, 0.0, 303, 404, [], (50, 50)),
        (
            "fan_inside_radius",
            2.0,
            0.0,
            False,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            7,
            13,
            [{"kind": "fan", "x": 50, "y": 50, "radius": 8.0, "strength": 5.0, "bearing_deg": 90.0, "active": True}],
            (54, 50),
        ),
        (
            "fan_outside_radius_no_leak",
            2.0,
            0.0,
            False,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            7,
            13,
            [{"kind": "fan", "x": 50, "y": 50, "radius": 8.0, "strength": 5.0, "bearing_deg": 90.0, "active": True}],
            (62, 50),
        ),
        (
            "fan_unpowered_zero_drive",
            2.0,
            0.0,
            False,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            7,
            13,
            [{"kind": "fan", "x": 50, "y": 50, "radius": 8.0, "strength": 5.0, "bearing_deg": 90.0, "active": False}],
            (52, 50),
        ),
        (
            "fire_inflow_draws_toward_hot_center",
            1.5,
            0.0,
            False,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            19,
            29,
            [{"kind": "fire_inflow", "x": 60, "y": 50, "radius": 15.0, "strength": 4.0, "bearing_deg": 0.0, "active": True}],
            (65, 50),
        ),
    ]
    for (
        name,
        ws,
        wb,
        prev_on,
        prev_deg,
        prev_bias,
        p_bias,
        p_gust,
        p_lull,
        b_seed,
        g_seed,
        sources,
        qcell,
    ) in configs:
        out = wind_compose_step(
            tick=0,
            weather_strength=ws,
            weather_bearing_deg=wb,
            prevailing_enabled=prev_on,
            prevailing_bearing_deg=prev_deg,
            prevailing_bias=prev_bias,
            phase_bias=p_bias,
            phase_gust=p_gust,
            phase_lull=p_lull,
            bias_seed=b_seed,
            gust_seed=g_seed,
            local_sources=sources,
            query_cell=qcell,
        )
        samples.append(
            {
                "name": name,
                "weather_strength": ws,
                "weather_bearing_deg": wb,
                "prevailing_enabled": prev_on,
                "prevailing_bearing_deg": prev_deg,
                "prevailing_bias": prev_bias,
                "phase_bias": p_bias,
                "phase_gust": p_gust,
                "phase_lull": p_lull,
                "bias_seed": b_seed,
                "gust_seed": g_seed,
                "local_sources": sources,
                "query_x": qcell[0],
                "query_y": qcell[1],
                "expected": out,
            }
        )

    # Multi-step phase evolution trace (advancing phase deterministically per step)
    trace = []
    pb, pg, pl = 0.1, 0.2, 0.3
    for step_idx in range(1, 13):
        pb += 0.015 * 10
        pg += 0.085 * 10
        pl += 0.040 * 10
        res = wind_compose_step(
            tick=step_idx * 10,
            weather_strength=8.0,
            weather_bearing_deg=40.0,
            prevailing_enabled=True,
            prevailing_bearing_deg=110.0,
            prevailing_bias=0.35,
            phase_bias=pb,
            phase_gust=pg,
            phase_lull=pl,
            bias_seed=777,
            gust_seed=888,
            local_sources=[],
            query_cell=(10, 10),
        )
        trace.append({"tick": step_idx * 10, "phase_bias": pb, "phase_gust": pg, "phase_lull": pl, "expected": res})

    return {
        "schema": "ignition_wind_cases_v1",
        "source": "reference wind composition kernel matching plan.md Wind section",
        "samples": samples,
        "phase_trace": {
            "initial_phase_bias": 0.1,
            "initial_phase_gust": 0.2,
            "initial_phase_lull": 0.3,
            "rate_bias_per_tick": 0.015,
            "rate_gust_per_tick": 0.085,
            "rate_lull_per_tick": 0.040,
            "bias_seed": 777,
            "gust_seed": 888,
            "weather_strength": 8.0,
            "weather_bearing_deg": 40.0,
            "prevailing_enabled": True,
            "prevailing_bearing_deg": 110.0,
            "prevailing_bias": 0.35,
            "steps": trace,
        },
    }


def build_fire_edge_cases() -> dict:
    # 1. Travel duration table directly from sim/kernel.py::travel
    travel_cases = []
    for strength, direction in [(0.0, 0.0), (6.0, 0.0), (6.0, 27.0), (14.0, 45.0), (22.0, 13.0)]:
        w = Wind(strength, direction)
        for dryness in (0.0, 0.3, 0.7, 1.0):
            for flam in (0.65, 1.0):
                for dx, dy in [(1, 0), (0, 1), (-1, 0), (1, 1), (-1, -1)]:
                    dur = travel(w, dryness, flam, dx, dy, 1.0)
                    travel_cases.append(
                        {
                            "wind_strength": strength,
                            "wind_bearing_deg": direction,
                            "dryness": dryness,
                            "flammability": flam,
                            "dx": dx,
                            "dy": dy,
                            "pace": 1.0,
                            "expected_ticks": None if math.isinf(dur) else dur,
                            "is_infinite": math.isinf(dur),
                        }
                    )

    # 2. Lifetime table directly from sim/kernel.py::KernelFire.lifetime
    lifetime_cases = []
    for fuel_enum, profile in FUEL.items():
        for dryness in (0.0, 0.5, 1.0):
            lifetime_cases.append(
                {
                    "fuel": fuel_enum.name,
                    "dryness": dryness,
                    "expected_ticks": KernelFire.lifetime(profile, dryness),
                }
            )

    # 3. Full scenario: oblique wind + 90-deg turn (matches test_kernel_follows_an_oblique_wind_and_turn)
    turn_tick = 1200
    sim_turn = Simulation(World(), KernelFire(), wind=lambda t: Wind(10, 27 if t < turn_tick else 117), embers=False)
    start(sim_turn, [(85, 85)])
    sim_turn.advance(turn_tick)
    before = sorted(sim_turn.ignited)
    before_bounds = {
        "count": len(before),
        "min_x": min(x for x, _ in before),
        "max_x": max(x for x, _ in before),
        "min_y": min(y for _, y in before),
        "max_y": max(y for _, y in before),
        "active_fire_count": len(sim_turn.fire),
    }
    sim_turn.advance(2400)
    after = sorted(sim_turn.ignited)
    after_bounds = {
        "count": len(after),
        "min_x": min(x for x, _ in after),
        "max_x": max(x for x, _ in after),
        "min_y": min(y for _, y in after),
        "max_y": max(y for _, y in after),
        "active_fire_count": len(sim_turn.fire),
    }

    # 4. Bare break stop (matches test_kernel_direct_edge_stops_at_break)
    w_break = World()
    w_break.fill(91, 0, 97, 250, Fuel.BARE)
    sim_break = Simulation(w_break, KernelFire(), wind=steady(22, 13), embers=False)
    start(sim_break, [(86, 125)])
    sim_break.advance(1800)
    break_bounds = {
        "count": len(sim_break.ignited),
        "max_x": max(x for x, _ in sim_break.ignited),
        "active_fire_count": len(sim_break.fire),
    }

    # 5. Wet line drains and live edge re-heats newly exposed fuel
    w_wet = World()
    sim_wet = Simulation(w_wet, KernelFire(), wind=steady(6, 0), embers=False)
    wet = WetLine(sim_wet, 89, 120, 91, 131)
    start(sim_wet, [(86, 125)])
    sim_wet.advance(600)
    wet_before_drain_max_x = max(x for x, _ in sim_wet.ignited)
    wet.drain(sim_wet)
    sim_wet.advance(1800)
    wet_after_drain_max_x = max(x for x, _ in sim_wet.ignited)

    return {
        "schema": "ignition_fire_edge_cases_v1",
        "source": "design/specs/2026-12-01-ignition-engine-proof/sim/kernel.py",
        "travel_cases": travel_cases,
        "lifetime_cases": lifetime_cases,
        "oblique_turn_scenario": {
            "start_cell": [85, 85],
            "start_size": 1.35,
            "wind_before": {"strength": 10.0, "bearing_deg": 27.0},
            "wind_after": {"strength": 10.0, "bearing_deg": 117.0},
            "turn_tick": turn_tick,
            "end_tick": 2400,
            "expected_before": before_bounds,
            "expected_after": after_bounds,
        },
        "bare_break_scenario": {
            "start_cell": [86, 125],
            "start_size": 1.35,
            "break_x0": 91,
            "break_x1": 97,
            "wind": {"strength": 22.0, "bearing_deg": 13.0},
            "end_tick": 1800,
            "expected": break_bounds,
        },
        "wet_drain_scenario": {
            "start_cell": [86, 125],
            "start_size": 1.35,
            "wet_rect": [89, 120, 91, 131],
            "wind": {"strength": 6.0, "bearing_deg": 0.0},
            "drain_tick": 600,
            "end_tick": 1800,
            "expected_before_drain_max_x": wet_before_drain_max_x,
            "expected_after_drain_max_x": wet_after_drain_max_x,
            "expected_ignited_count": len(sim_wet.ignited),
        },
    }


def build_ember_cases() -> dict:
    # 1. Pure formula tables from sim/embers.py
    source_heat_cases = []
    for fuel_enum in (Fuel.DRY, Fuel.GREEN, Fuel.BRUSH, Fuel.WOOD):
        dur = KernelFire.lifetime(FUEL[fuel_enum], 1.0)
        burn = Burn(born=0, starts_at=1.35, ends=dur, fuel=fuel_enum)
        for dryness in (0.3, 0.7, 1.0):
            for tick in (60, 300, dur - 120):
                source_heat_cases.append(
                    {
                        "fuel": fuel_enum.name,
                        "born": 0,
                        "starts_at": 1.35,
                        "ends": dur,
                        "dryness": dryness,
                        "tick": tick,
                        "expected": source_heat(burn, dryness, tick),
                    }
                )

    rate_cases = []
    for heat in (0.2, 0.8, 1.5, 2.2):
        for wind_s in (0.0, 6.0, 18.0, 24.0):
            rate_cases.append({"heat": heat, "wind_strength": wind_s, "expected": ember_rate(heat, wind_s)})

    flight_sec_cases = [
        {"heat": h, "expected": flight_seconds(h)} for h in (0.1, 0.5, 1.0, 1.5, 2.0)
    ]

    drift_cases = []
    for strength, bearing_deg in [(0.0, 0.0), (6.0, 0.0), (12.0, 35.0), (18.0, 90.0), (24.0, 215.0)]:
        w = Wind(strength, bearing_deg)
        dx, dy = ember_drift(w)
        drift_cases.append(
            {
                "wind_strength": strength,
                "wind_bearing_deg": bearing_deg,
                "expected_speed": drift_speed(strength),
                "expected_dx": dx,
                "expected_dy": dy,
            }
        )

    ignition_cases = []
    for heat in (0.2, 0.6, 1.0, 1.5):
        for flam in (0.0, 0.35, 0.65, 1.0):
            ignition_cases.append(
                {"heat": heat, "flammability": flam, "expected": ignition_chance(heat, flam)}
            )

    # 2. Trajectory, remaining heat, and mid-flight wind turn from Flight + EmberField
    flight = Flight(
        source=(100, 100),
        launched=50,
        lands=140,
        heat=1.4,
        scatter_x=0.35,
        scatter_y=-0.42,
        wind_x=1.2,
        wind_y=0.4,
        roll=0.25,
    )
    coords_cases = []
    for tick, wx, wy in [(50, 1.2, 0.4), (80, 3.8, 0.4), (110, 4.9, 2.1), (140, 4.9, 4.6)]:
        x, y, h = EmberField.coordinates(flight, tick, wx, wy)
        coords_cases.append(
            {
                "tick": tick,
                "wind_x": wx,
                "wind_y": wy,
                "expected_x": x,
                "expected_y": y,
                "expected_height": h,
            }
        )

    # Projection under steady wind
    ef = EmberField(drift_scale=1.0)
    ef.wind_x = 3.8
    ef.wind_y = 0.4
    px, py, ph = ef.project(flight, 80, Wind(18.0, 90.0))

    return {
        "schema": "ignition_ember_cases_v1",
        "source": "design/specs/2026-12-01-ignition-engine-proof/sim/embers.py",
        "constants": {
            "emission_interval": EMISSION_INTERVAL,
            "step": STEP,
            "ticks_per_second": TICKS_PER_SECOND,
        },
        "source_heat_cases": source_heat_cases,
        "ember_rate_cases": rate_cases,
        "flight_seconds_cases": flight_sec_cases,
        "drift_cases": drift_cases,
        "ignition_chance_cases": ignition_cases,
        "flight_sample": {
            "source": [100, 100],
            "launched": 50,
            "lands": 140,
            "heat": 1.4,
            "scatter_x": 0.35,
            "scatter_y": -0.42,
            "wind_x": 1.2,
            "wind_y": 0.4,
            "roll": 0.25,
            "expected_remaining_heat": flight.remaining_heat,
            "expected_can_light_dry": ignition_chance(flight.remaining_heat, 1.0) > flight.roll,
            "expected_can_light_zero_flam": ignition_chance(flight.remaining_heat, 0.0) > flight.roll,
            "coordinates": coords_cases,
            "project_at_tick_80_wind_18_south": {
                "current_wind_x": 3.8,
                "current_wind_y": 0.4,
                "wind_strength": 18.0,
                "wind_bearing_deg": 90.0,
                "expected_x": px,
                "expected_y": py,
                "expected_height": ph,
            },
        },
    }


def build_plume_cases() -> dict:
    # 1. Wind turn leaves old smoke in place and new emissions turn (matches test_plumes_leave_old_smoke_in_place_when_wind_turns)
    w_turn = World()
    w_turn.hearths[50, 50] = 1.0
    air_turn = PlumeSmoke()
    sim_turn = Simulation(w_turn, VanillaFire(), air_turn, lambda t: Wind(6, 0 if t < 1200 else 90))
    sim_turn.advance(1140)
    turn_probes_1140 = {
        "57,50": air_turn.density((57, 50), w_turn),
        "50,57": air_turn.density((50, 57), w_turn),
        "50,50": air_turn.density((50, 50), w_turn),
        "puff_count": len(air_turn.puffs),
    }
    sim_turn.advance(1320)
    turn_probes_1320 = {
        "57,55": air_turn.density((57, 55), w_turn),
        "50,56": air_turn.density((50, 56), w_turn),
        "50,50": air_turn.density((50, 50), w_turn),
        "puff_count": len(air_turn.puffs),
    }

    # 2. Hard wind connected trail (matches test_very_hard_wind_does_not_turn_a_steady_plume_into_dots)
    w_hard = World()
    w_hard.hearths[50, 50] = 0.7
    air_hard = PlumeSmoke()
    sim_hard = Simulation(w_hard, VanillaFire(), air_hard, steady(22))
    sim_hard.advance(1200)
    hard_line = [air_hard.density((x, 50), w_hard) for x in range(50, 65)]

    # 3. Puff budget merge preserves mass & centroid (matches test_puff_budget_keeps_mass_and_centroid)
    air_merge = PlumeSmoke()
    air_merge.puffs = [Puff(float(x), float(y), 0.6, 0.8, x % 11) for x in range(0, 200, 2) for y in range(0, 200, 2)]
    mass_before = sum(p.mass for p in air_merge.puffs)
    x_moment_before = sum(p.x * p.mass for p in air_merge.puffs)
    y_moment_before = sum(p.y * p.mass for p in air_merge.puffs)
    air_merge.merge_puffs()
    merge_case = {
        "input_count": 10000,
        "expected_count": len(air_merge.puffs),
        "expected_mass_before": mass_before,
        "expected_mass_after": sum(p.mass for p in air_merge.puffs),
        "expected_x_moment": x_moment_before,
        "expected_y_moment": y_moment_before,
    }

    # 4. Immediate withdrawal reflects in index
    air_wd = PlumeSmoke()
    air_wd.puffs = [Puff(50.0, 50.0, 0.3, 0.8)]
    air_wd.rebuild_index(None)
    wd_before = air_wd.outdoor_density((50, 50))
    wd_removed = air_wd.withdraw((50, 50), 0.3, None)
    wd_after = air_wd.outdoor_density((50, 50))

    return {
        "schema": "ignition_plume_cases_v1",
        "source": "design/specs/2026-12-01-ignition-engine-proof/sim/plumes.py",
        "constants": {
            "air_step": AIR_STEP,
            "cluster": CLUSTER,
            "bin": BIN,
            "lifetime": LIFETIME,
            "puff_budget": PUFF_BUDGET,
        },
        "wind_turn_scenario": {
            "hearth": [50, 50],
            "hearth_amount": 1.0,
            "wind_before": {"strength": 6.0, "bearing_deg": 0.0},
            "wind_after": {"strength": 6.0, "bearing_deg": 90.0},
            "turn_tick": 1200,
            "probe_1140": turn_probes_1140,
            "probe_1320": turn_probes_1320,
        },
        "hard_wind_scenario": {
            "hearth": [50, 50],
            "hearth_amount": 0.7,
            "wind": {"strength": 22.0, "bearing_deg": 0.0},
            "end_tick": 1200,
            "x_range": [50, 65],
            "y": 50,
            "expected_densities": hard_line,
            "expected_min_density": min(hard_line),
            "expected_puff_count": len(air_hard.puffs),
        },
        "merge_budget_case": merge_case,
        "withdraw_case": {
            "puff": {"x": 50.0, "y": 50.0, "mass": 0.3, "variance": 0.8},
            "cell": [50, 50],
            "requested": 0.3,
            "expected_before": wd_before,
            "expected_removed": wd_removed,
            "expected_after": wd_after,
        },
    }


def build_room_exchange_cases() -> dict:
    # 1. Three barn scenarios at tick 3600 and 36000 (matches test_campfire_vent_capacity_and_layering)
    barn_cases = []
    for name, opened, hearths in [
        ("open_one_hearth", True, 1),
        ("shut_one_hearth", False, 1),
        ("open_two_hearths", True, 2),
    ]:
        w = barn(opened, hearths)
        air = PlumeSmoke()
        sim = Simulation(w, VanillaFire(), air)
        sim.advance(3600)
        layers_3600 = list(air.layers)
        sim.advance(36000)
        layers_36000 = list(air.layers)
        barn_cases.append(
            {
                "name": name,
                "door_open": opened,
                "hearths": hearths,
                "room_lo": list(w.room.lo),
                "room_hi": list(w.room.hi),
                "room_door": list(w.room.door),
                "room_outside": list(w.room.outside),
                "hearth_cells": [[c[0], c[1], amt] for c, amt in sorted(w.hearths.items())],
                "expected_layers_3600": layers_3600,
                "expected_layers_36000": layers_36000,
                "expected_head_reaches_harm_36000": layers_36000[1] >= HARM,
            }
        )

    # 2. Burned door vents like open door
    w_burned = barn(False, 1)
    air_burned = PlumeSmoke()
    sim_burned = Simulation(w_burned, VanillaFire(), air_burned)
    w_burned.breaches.add(w_burned.room.door)
    w_burned.set(w_burned.room.door, Fuel.BURNED)
    sim_burned.advance(36000)

    # 3. East wall breach vents outside
    w_breach = barn(False, 1)
    w_breach.breaches.add((110, 120))
    w_breach.set((110, 120), Fuel.BURNED)
    air_breach = PlumeSmoke()
    sim_breach = Simulation(w_breach, VanillaFire(), air_breach, steady(6))
    sim_breach.advance(3600)

    # 4. Outside plume entering open door vs sealed clean room sheltering
    outside_ingress = []
    for name, opened in [("sealed_clean_shelters", False), ("open_door_admits_outside_plume", True)]:
        w_out = barn(opened, 0)
        # Put an outdoor fire emitter just upwind of the door (door outside is 111, 117; wind blows west = 180)
        w_out.hearths[113, 117] = 1.5
        air_out = PlumeSmoke()
        sim_out = Simulation(w_out, VanillaFire(), air_out, steady(6, 180))
        sim_out.advance(2400)
        outside_ingress.append(
            {
                "name": name,
                "door_open": opened,
                "outside_hearth": [113, 117, 1.5],
                "wind": {"strength": 6.0, "bearing_deg": 180.0},
                "end_tick": 2400,
                "expected_layers": list(air_out.layers),
                "expected_outside_door_density": air_out.outdoor_density(w_out.room.outside),
            }
        )

    return {
        "schema": "ignition_room_exchange_cases_v1",
        "source": "design/specs/2026-12-01-ignition-engine-proof/sim/rooms.py",
        "harm_threshold": HARM,
        "barn_cases": barn_cases,
        "burned_door_case": {
            "expected_layers_36000": list(air_burned.layers),
            "expected_head_below_harm": air_burned.layers[1] < HARM,
        },
        "east_wall_breach_case": {
            "breach_cell": [110, 120],
            "probe_outside": [111, 120],
            "wind": {"strength": 6.0, "bearing_deg": 0.0},
            "end_tick": 3600,
            "expected_layers_3600": list(air_breach.layers),
            "expected_outside_density_3600": air_breach.density((111, 120), w_breach),
        },
        "outside_plume_ingress_cases": outside_ingress,
    }


GENERATORS = {
    "wind_cases.json": build_wind_cases,
    "fire_edge_cases.json": build_fire_edge_cases,
    "ember_cases.json": build_ember_cases,
    "plume_cases.json": build_plume_cases,
    "room_exchange_cases.json": build_room_exchange_cases,
}


# The check names what must match: keys, list lengths, strings, bools and ints exactly; floats to
# FLOAT_REL_TOL. The tolerance absorbs last-ulp libm differences between platforms (macOS and glibc
# give 1-ulp different sin/pow results, measured 2026-12-02 on Archmagi); the C# harness itself
# compares at 1e-9, so a difference below this tolerance cannot change a kernel verdict.
FLOAT_REL_TOL = 1e-12


def table_diff(committed, fresh, where: str = "$") -> str | None:
    """Return the first path where the committed table differs from the fresh one, or None."""
    if isinstance(fresh, bool) or isinstance(committed, bool):
        return None if committed is fresh else f"{where}: {committed!r} != {fresh!r}"
    if isinstance(fresh, float) or isinstance(committed, float):
        if not isinstance(committed, (int, float)) or not isinstance(fresh, (int, float)):
            return f"{where}: {committed!r} != {fresh!r}"
        if math.isclose(committed, fresh, rel_tol=FLOAT_REL_TOL, abs_tol=FLOAT_REL_TOL):
            return None
        return f"{where}: {committed!r} != {fresh!r}"
    if type(committed) is not type(fresh):
        return f"{where}: type {type(committed).__name__} != {type(fresh).__name__}"
    if isinstance(fresh, dict):
        if set(committed) != set(fresh):
            return f"{where}: keys {sorted(set(committed) ^ set(fresh))} differ"
        for k in sorted(fresh):
            d = table_diff(committed[k], fresh[k], f"{where}.{k}")
            if d:
                return d
        return None
    if isinstance(fresh, list):
        if len(committed) != len(fresh):
            return f"{where}: length {len(committed)} != {len(fresh)}"
        for i, (a, b) in enumerate(zip(committed, fresh)):
            d = table_diff(a, b, f"{where}[{i}]")
            if d:
                return d
        return None
    return None if committed == fresh else f"{where}: {committed!r} != {fresh!r}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="verify committed case tables match simulator output")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mismatches = []
    for filename, fn in GENERATORS.items():
        data = fn()
        rendered = json.dumps(data, indent=2, sort_keys=True) + "\n"
        path = OUT_DIR / filename
        if args.check:
            if not path.is_file():
                mismatches.append(f"MISSING {path}")
            else:
                try:
                    committed = json.loads(path.read_text(encoding="utf-8"))
                except ValueError as exc:
                    mismatches.append(f"STALE {path} (unreadable JSON: {exc})")
                    continue
                diff = table_diff(committed, json.loads(rendered))
                if diff:
                    mismatches.append(f"STALE {path} ({diff})")
        else:
            path.write_text(rendered, encoding="utf-8")
            print(f"WROTE {path.relative_to(REPO)} ({len(rendered)} bytes)")

    if args.check:
        if mismatches:
            for m in mismatches:
                print(m)
            print(f"CASE_TABLES: FAIL ({len(mismatches)} mismatch(es))")
            return 1
        print(f"CASE_TABLES: PASS ({len(GENERATORS)}/5 tables match kept simulator)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
