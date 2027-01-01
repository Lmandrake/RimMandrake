#!/usr/bin/env python3
"""urn_pace.py - how many pieces a day a clan finds that looks for them, on the painted planet.

    python3 src/RimUtinni/Antiquities/tools/urn_pace.py      prints the table (needs the Windows .NET SDK, as the self-test does)

What is measured: the land tiles and the marked ancient ruins of the painted world (world/ASHKARR_WORLDMAP_*.csv); the pieces that each
place gives, from the mod's own supply (Source/PieceSupply.cs, with the shipped numbers); the pieces each stage needs (the research defs).
What is taken from the campaign model of the whole game: 260 days, 5 stops, a stop of 37 / 47 / 69 days (low, middle, high).
What is a named guess, and has lines of its own in the table: how long a party stays at home between two walks, how many ruins it sees on
one walk, how fast it walks, how much of a place it finds, and how well the clan chooses where the ship lands.

The play: the first landing is any land tile. For each later one the clan looks at a few land tiles and takes the one with unseen marked
ruins nearest. A party walks to the nearest ruin that it has not seen, searches it for half a day, goes on to the next one and walks home. It
sets out again so many days after it is back, and it turns home early when the ship would leave without it. When CARTOGRAPHY is
read, a vault opens every 20 days. What traders sell (at most 6 in the whole world) comes on top, and no table counts it.
"""
import concurrent.futures
import csv
import math
import os
import random
import statistics as st
import sys
import xml.etree.ElementTree as ET

MOD = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
REPO = os.path.abspath(os.path.join(MOD, "..", "..", ".."))
RUIN_MARKS = ("AncientRuins", "AncientGarrison", "AncientWarehouse", "AncientChemfuelRefinery", "AncientRuins_Frozen", "AncientLaunchSite")
DAYS, STOP = 260, (37, 47, 69)
REST, SPEED, FOUND = 12, 8, 0.9          # days at home between two walks, tiles a day, share of a place's pieces that the party finds
PER_WALK, LOOKS = 2, 5                   # ruins on one walk, land tiles that the clan looks at before a landing
VAULT_EVERY = 20
BAR = (0.15, 0.25)


def rows(name):
    with open(os.path.join(REPO, "world", name), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def planet():
    tiles = rows("ASHKARR_WORLDMAP_tiles.csv")
    vec = {}
    for t in tiles:
        a, o = math.radians(float(t["lat"])), math.radians(float(t["lon"]))
        vec[t["tile"]] = (math.cos(a) * math.cos(o), math.cos(a) * math.sin(o), math.sin(a))
    ruins = [r["tile"] for r in rows("ASHKARR_WORLDMAP_mutators.csv") if set(r["mutators"].split(";")) & set(RUIN_MARKS)]
    step = 1.0746 * math.sqrt(4 * math.pi / len(tiles))      # from the middle of one tile to the next
    return [t["tile"] for t in tiles if t["water"] == "0"], ruins, vec, step


def stage_sizes():
    root = ET.parse(os.path.join(MOD, "Defs", "ResearchProjectDefs", "RUT_Antiquities_Research.xml")).getroot()
    return [int(d.findtext(".//artifactsRequired")) for d in root.findall("ResearchProjectDef")]


def walks(rng, world, rest, speed, per_walk, looks):
    """The day on which the party is home from each ruin."""
    land, ruins, vec, step = world
    unseen, out, day = set(ruins), [], 0.0

    def far(a, b):
        return math.acos(max(-1, min(1, sum(x * y for x, y in zip(vec[a], vec[b]))))) / step

    for stop in range(5):
        end = min(DAYS, day + rng.triangular(STOP[0], STOP[2], STOP[1]))
        choice = [rng.choice(land) for _ in range(looks if stop else 1)]
        home = min(choice, key=lambda t: sum(sorted(far(t, r) for r in unseen)[:4])) if len(choice) > 1 else choice[0]
        day += rest
        while True:
            at, now, seen = home, day, []
            while len(seen) < per_walk:
                r = min(unseen - set(seen), key=lambda r: far(at, r))
                there = now + far(at, r) / speed + 0.5
                if there + far(r, home) / speed > end:
                    break
                at, now = r, there
                seen.append(r)
            if not seen:
                break
            back = now + far(at, home) / speed
            unseen -= set(seen)
            out += [(back, "ruin", r) for r in seen]
            day = back + rest
        day = end
    return out


def read_day(finds, need, rng):
    """The day on which `need` pieces' worth is read; a key text counts twice once LANGUAGE is read, as in the game (base chance)."""
    have, sizes = 0, stage_sizes()
    for day, n in finds:
        for _ in range(n):
            past = sum(1 for i in range(1, 5) if have >= sum(sizes[:i + 1]))
            have += 2 if have >= sizes[0] and rng.random() < min(.5, .15 + .05 * past) else 1
        if have >= need:
            return day
    return None


def campaigns(supply, world, n, rest=REST, speed=SPEED, found=FOUND, per_walk=PER_WALK, looks=LOOKS):
    carto = sum(stage_sizes()[:4])

    def play(calendars):
        lines = []
        for i, c in enumerate(calendars):
            lines += ["world %d" % i] + ["%s %s 0" % (k, r) for _, k, r in c]
        got, out = iter(supply.play(lines)), []
        for i, c in enumerate(calendars):
            r = random.Random(1000 + i)
            out.append([(d, sum(r.random() < found for _ in range(next(got)))) for d, _, _ in c])
        return out

    cal = [walks(random.Random(i), world, rest, speed, per_walk, looks) for i in range(n)]
    opens = [read_day(f, carto, random.Random(i)) for i, f in enumerate(play(cal))]
    for c, day in zip(cal, opens):
        if day is not None:
            c += [(day + VAULT_EVERY * (k + 1), "vault", "v%d" % k) for k in range(6) if day + VAULT_EVERY * (k + 1) <= DAYS]
            c.sort()
    finds = play(cal)
    res = []
    for i, (f, day) in enumerate(zip(finds, opens)):
        last = day or DAYS
        res.append({"before": sum(x for d, x in f if d <= last) / last, "all": sum(x for _, x in f) / DAYS, "ruins": sum(k == "ruin" for _, k, _ in cal[i]),
                    "carto": day, "voice": read_day(f, sum(stage_sizes()), random.Random(i))})
    return res


def spread(v):
    v = sorted(v)
    return "%.2f (%.2f to %.2f)" % (st.median(v), v[len(v) // 10], v[len(v) * 9 // 10])


def line(name, res):
    c, v = [r["carto"] for r in res if r["carto"]], [r["voice"] for r in res if r["voice"]]
    return "| %s | %s | %s | %.0f | %s | %s |" % (name, spread([r["before"] for r in res]), spread([r["all"] for r in res]),
                                                st.median(r["ruins"] for r in res), "day %.0f in %d %%" % (st.median(c), 100 * len(c) / len(res)) if c else "never",
                                                "day %.0f in %d %%" % (st.median(v), 100 * len(v) / len(res)) if v else "never")


def check(supply, n=200):
    """Faults for the self-test: the clan of the shipped numbers finds 0.15 to 0.25 pieces a day in ruins."""
    res = campaigns(supply, planet(), n)
    mid = st.median(r["before"] for r in res)
    print("a clan that looks for pieces finds %s a day before the vaults open, %s with them" % (spread([r["before"] for r in res]), spread([r["all"] for r in res])))
    return [] if BAR[0] <= mid <= BAR[1] else ["a clan finds %.2f pieces a day, not %.2f to %.2f" % ((mid,) + BAR)]


def main():
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import selftest_urn_supply
    supply, world = selftest_urn_supply.Supply(), planet()
    print("%d land tiles, %d marked ruins\n" % (len(world[0]), len(world[1])))
    print("| case | pieces a day before the vaults open: middle (low to high tenth) | pieces a day, whole campaign | ruins seen | vaults open | all 48 read |\n|---|---|---|---|---|---|")
    cases = [("a clan that looks: %d days at home, %d ruins a walk, %d tiles a day, finds %d %%, chooses each landing from %d"
              % (REST, PER_WALK, SPEED, FOUND * 100, LOOKS), {})]
    cases += [("%d days at home" % v, {"rest": v}) for v in (4, 8, 16, 24)]
    cases += [("%d ruins a walk" % v if v > 1 else "1 ruin a walk", {"per_walk": v}) for v in (1, 3)]
    cases += [("lands anywhere" if v == 1 else "chooses each landing from %d" % v, {"looks": v}) for v in (1, 20)]
    cases += [("%d tiles a day" % v, {"speed": v}) for v in (5, 12)]
    cases += [("finds %d %%" % (v * 100), {"found": v}) for v in (0.7, 1.0)]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:      # each case waits most of its time for the supply program
        for text in pool.map(lambda c: line(c[0], campaigns(supply, world, 200, **c[1])), cases):
            print(text)


if __name__ == "__main__":
    main()
