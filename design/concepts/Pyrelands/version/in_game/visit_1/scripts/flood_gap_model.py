#!/usr/bin/env python3
"""Visit 1 continuation 2 (a record of an experiment that was superseded): can fuel gaps in Pyrelands' own map stop the
flood on Ignition's edge kernel? Superseded by the cause: the staged site's Tutor storyteller held the weather at Clear, and
the biome's own weather ends a big fire (4b41da3c82); this model has no weather. The kernel's Python
model (selftest_pyrelands_burn_share_ignition_kernel.py's case) with ONE map change per case, burned share at each day end
for DAYS days, calm and ordinary wind. Cases: base (synthetic_map cover 0.97); cover_<c> (grass on a random share c of
the plantable cells); bands_<w>_<p> (bare bands w cells wide every p cells, both axes); scars_<s> (old burned discs, radius
6-14, covering about s of the map, as a fresh map's mosaic of earlier burns). Writes evidence/flood_gap_model.json.
python3 flood_gap_model.py"""
import json, os, random, sys
H = os.path.dirname(os.path.abspath(__file__)); VD = os.path.dirname(H)
ROOT = os.path.normpath(os.path.join(VD, *[".."] * 6))
sys.path.insert(0, os.path.join(ROOT, "design", "specs", "2026-12-01-ignition-engine-proof", "sim"))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Pyrelands"))
import model as M  # noqa: E402   Ignition's edge kernel, the Python model RM_FireEdgeKernel.cs was ported from
from kernel import KernelFire  # noqa: E402
import pyre_burn_sim as PB  # noqa: E402
import types  # noqa: E402
# the case of the deleted kernel selftest (it claimed a mod fault; the flood was the site's held Clear, 4b41da3c82):
# an opening front of 28 cells, calm air and an ordinary wind, weather left out (the model has none)
K = types.SimpleNamespace(M=M, PB=PB, KernelFire=KernelFire, DAY=60000, SHARE_MOST=0.5, OPENING=28,
                          CASES=(("calm", M.Wind(0.0, 0.0)), ("ordinary wind", M.Wind(6.0, 270.0))))
DAYS = 4
EMBERS = os.environ.get("FLOOD_EMBERS") == "1"   # Ignition's ember spotting (the model's EmberField) on: a gap can be jumped


def build(case, seed=0):
    plant, plantable = PB.synthetic_map(M.SIZE, seed)
    rng = random.Random(seed + 7)
    fuel_at = lambda x, z: bool(plant[z, x])
    if case.startswith("cover_"):
        c = float(case.split("_")[1])
        fuel_at = lambda x, z: bool(plantable[z, x]) and rng.random() < c
    w = M.World(default=M.Fuel.STONE)
    n = 0
    for z in range(M.SIZE):
        for x in range(M.SIZE):
            if fuel_at(x, z):
                w.set((x, z), M.Fuel.DRY)
    if case.startswith("bands_"):
        _, bw, per = case.split("_"); bw, per = int(bw), int(per)
        for z in range(M.SIZE):
            for x in range(M.SIZE):
                if x % per < bw or z % per < bw:
                    w.set((x, z), M.Fuel.STONE)
    if case.startswith("scars_"):
        s = float(case.split("_")[1]); target = s * M.SIZE * M.SIZE; done = set()
        while len(done) < target:
            cx, cz, r = rng.randrange(M.SIZE), rng.randrange(M.SIZE), rng.randint(6, 14)
            for z in range(max(0, cz - r), min(M.SIZE, cz + r + 1)):
                for x in range(max(0, cx - r), min(M.SIZE, cx + r + 1)):
                    if (x - cx) ** 2 + (z - cz) ** 2 <= r * r:
                        done.add((x, z))
        for c in done:
            w.set(c, M.Fuel.BURNED)
    n = sum(1 for i in range(M.SIZE * M.SIZE) if w.fuel[i] == M.Fuel.DRY)
    return w, n


def run(case, wind):
    w, fuel = build(case)
    sim = M.Simulation(w, K.KernelFire(), wind=lambda _t, _w=wind: _w, embers=EMBERS)
    lit = 0
    for x in range(M.SIZE // 2 - 40, M.SIZE // 2 + 40):
        if lit >= K.OPENING:
            break
        for z in range(M.SIZE - 1, M.SIZE - 12, -1):
            if sim.light((x, z)):
                lit += 1
                break
    shares = []
    for d in range(1, DAYS + 1):
        sim.advance(d * K.DAY)
        spent = sum(1 for i in range(M.SIZE * M.SIZE) if sim.world.fuel[i] == M.Fuel.BURNED)
        shares.append(round((spent + len(sim.fire)) / float(fuel), 3) if not case.startswith("scars_") else None)
        if case.startswith("scars_"):   # the scars were BURNED before the fire: count only this fire's cells
            shares[-1] = round(len(sim.ignited) / float(fuel), 3)
        if not sim.fire:
            break
    return {"fuelCells": fuel, "lit": lit, "shares": shares, "worst": max(shares), "pass": max(shares) <= K.SHARE_MOST}


def main():
    cases = ["base", "cover_0.75", "cover_0.6", "cover_0.5", "bands_2_40", "bands_3_25", "bands_2_80", "bands_2_100", "bands_1_100", "scars_0.3", "scars_0.5"]
    out = {}
    for c in (os.environ.get("FLOOD_CASES") or "").split(",") if os.environ.get("FLOOD_CASES") else cases:
        out[c] = dict((name, run(c, wind)) for name, wind in K.CASES)
        print(c, json.dumps(dict((k, (v["shares"], v["pass"])) for k, v in out[c].items())), flush=True)
    json.dump(out, open(os.path.join(VD, "evidence", "flood_gap_model%s.json" % ("_embers" if EMBERS else "")), "w"), indent=1)


if __name__ == "__main__":
    main()
