"""Airborne embers shared by the fire, the landing check and the renderer."""
from dataclasses import dataclass
from functools import lru_cache
from heapq import heappop, heappush
from itertools import count
from math import ceil, exp, expm1

from model import FUEL, STEP, TICKS_PER_SECOND, Cell, Fuel, inside

EMISSION_INTERVAL = TICKS_PER_SECOND


def source_heat(burn, dryness, tick):
    maturity = -expm1(-(tick - burn.born) / 1500)
    fuel_heat = .6 + .4 * FUEL[burn.fuel].duration / FUEL[Fuel.DRY].duration
    remaining_fuel = -expm1(-(burn.ends - tick) / 240)
    size = burn.starts_at + (1.75 - burn.starts_at) * maturity
    return fuel_heat * (.08 + .92 * dryness) * size * remaining_fuel


def ember_rate(heat, wind):
    return (.45 + .55 * heat) * (1 + .055 * wind)


def flight_seconds(heat):
    return .15 + .73 * heat


def drift_speed(wind):
    return 10.5 * (wind / 24) ** 3.1


@lru_cache(maxsize=256)
def drift(wind):
    speed = drift_speed(wind.strength) * STEP / TICKS_PER_SECOND
    wx, wy = wind.vector
    return wx * speed, wy * speed


def ignition_chance(heat, flammability):
    return -expm1(-.95 * heat ** 4 * flammability)


@dataclass(frozen=True, slots=True)
class Flight:
    source: Cell
    launched: int
    lands: int
    heat: float
    scatter_x: float
    scatter_y: float
    wind_x: float
    wind_y: float
    roll: float

    @property
    def remaining_heat(self):
        return self.heat * exp(-(self.lands - self.launched) / (120 + 60 * self.heat))


@dataclass(frozen=True, slots=True)
class Landing:
    flight: Flight
    target: Cell
    lit: bool

    def can_light(self, flammability):
        return self.flight.roll < ignition_chance(self.flight.remaining_heat, flammability)


class EmberField:
    def __init__(self, drift_scale=1.):
        self.drift_scale = drift_scale
        self.wind_x = self.wind_y = 0.
        self.sources = []
        self.arrivals = []
        self.flights = {}
        self.serials = count()

    def light(self, sim, cell, burn):
        phases = EMISSION_INTERVAL // STEP
        phase = 1 + (53 * cell[0] + 97 * cell[1]) % phases
        heappush(self.sources, (sim.tick + phase * STEP, cell, burn.born))

    def launch(self, sim, source, heat):
        rng = sim.ember_random
        duration = flight_seconds(heat) * rng.uniform(.70, 1.30)
        duration_ticks = ceil(duration * TICKS_PER_SECOND / STEP) * STEP
        flight = Flight(source, sim.tick, sim.tick + duration_ticks, heat,
                        rng.uniform(-.88, .88), rng.uniform(-.88, .88),
                        self.wind_x, self.wind_y, rng.random())
        serial = next(self.serials)
        self.flights[serial] = flight
        heappush(self.arrivals, (flight.lands, serial))
        if sim.work:
            sim.work.charge(10 + len(self.arrivals).bit_length(), source)

    @staticmethod
    def coordinates(flight, tick, wind_x, wind_y):
        part = (tick - flight.launched) / (flight.lands - flight.launched)
        x, y = flight.source
        height = (1 - part) * (.15 + 4 * part * (.25 + .7 * flight.heat))
        return (x + wind_x - flight.wind_x + part * flight.scatter_x,
                y + wind_y - flight.wind_y + part * flight.scatter_y, height)

    def position(self, flight, tick):
        return self.coordinates(flight, tick, self.wind_x, self.wind_y)

    def project(self, flight, tick, wind):
        """Where this live ember would land if the displayed wind held."""
        dx, dy = drift(wind)
        steps = (flight.lands - tick) / STEP * self.drift_scale
        return self.coordinates(flight, flight.lands, self.wind_x + steps * dx, self.wind_y + steps * dy)

    def step(self, sim, wind_before, wind_now):
        if not (self.sources or self.arrivals):
            return
        dx, dy = drift(wind_before)
        self.wind_x += dx * self.drift_scale
        self.wind_y += dy * self.drift_scale
        if sim.work:
            sim.work.charge(4)
        while self.arrivals and self.arrivals[0][0] <= sim.tick:
            _, serial = heappop(self.arrivals)
            flight = self.flights.pop(serial)
            x, y, _ = self.position(flight, sim.tick)
            target = round(x), round(y)
            event = Landing(flight, target, False)
            lit = (sim.available(target) and event.can_light(sim.world.flammability(target))
                   and sim.light(target))
            if lit:
                sim.spots.add(target)
                event = Landing(flight, target, True)
            if sim.ember_observer:
                sim.ember_observer(event)
            if sim.work:
                sim.work.charge(11 + len(self.arrivals).bit_length(), target if inside(target) else None)
        while self.sources and self.sources[0][0] <= sim.tick:
            when, cell, born = heappop(self.sources)
            burn = sim.fire.get(cell)
            if sim.work:
                sim.work.charge(5 + len(self.sources).bit_length(), cell)
            if burn is None or burn.born != born:
                continue
            heat = source_heat(burn, sim.world.dryness_at(cell), when)
            # Poisson count in one emission interval, with no weather or heat gate.
            stop = exp(-ember_rate(heat, wind_now.strength) * EMISSION_INTERVAL / TICKS_PER_SECOND)
            draw = sim.ember_random.random()
            while draw > stop:
                self.launch(sim, cell, heat)
                draw *= sim.ember_random.random()
            if when + EMISSION_INTERVAL < burn.ends:
                heappush(self.sources, (when + EMISSION_INTERVAL, cell, born))
