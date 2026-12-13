"""scene_pawn_land_on_pawn_sizes.py - Explosive Knockback 0.2.0, the landing half of bar collision_bruise_by_size: a thrown
colonist that comes down on a pawn which walked onto its landing cell mid-flight bruises both, each by the other's size
(scene library 0.3.0). Items RIMMANDRAKE_BRUISE_KNOCKBACK_LANDING_ON_PAWN, RIMMANDRAKE_COVER_KNOCKBACK_BAR_HALVES_NO_LIVE_CHECK_SEES.

scene_pawn_arc_bruise_sizes reads the other half (a throw stopped mid-path by a standing pawn: RM_KnockbackPlan.Collide).
Its bruises never come from a landing, so the blind challenge's planted C_LANDING_BRUISE_SWAPPED (the amounts of
RM_PawnFlyerPatches.Landed swapped) passed it 11/11 (visit 1, 2026-11-25). This scene reads the landing.

Kind A. The stage save RM_Stage_ExplosiveKnockback on ArchSmall; four lanes, 10 cells apart, all of the player's faction:
  lane      blast at (7, z)   thrower colonist at (8, z)   walker at (10, z + 1), ordered onto (10, z)
  small     Squirrel (Mass 60 x 0.2 = 12 kg)      large  Muffalo (60 x 2.4 = 144 kg)
  colonist  Colonist (about 60 kg)                empty  no walker
The blast is jawa/explosion_at (Bomb, radius 2.9, damage 1) with "Bigger blasts throw harder" (blastPowerFromDamage) off and
the throw cap maxThrowCells at 2. One cell from a force-1 Bomb a colonist plans 3 cells or more (sc_mortar_throw), so the cap
makes every landing cell (10, z), on the lane's line, with no wall or pawn on the path at the blast. The walker stands one cell
off that line, 3.16 cells from the blast (outside 2.9), and is ordered onto (10, z) 2 ticks before the blast. A pawn's
position moves when its step ends (12 to 14 ticks for these three at 4.4 to 4.8 cells/s), and a flight of 2 cells lasts the
flyer's minimum, 0.3 s = 18 ticks (RM_PawnFlyer_Knockback flightDurationMin). So the walker is off the path when the throw is
planned and on the cell when the colonist lands: the case "a pawn that walks onto the landing cell mid-flight".

The checks (each prints PASS, FAIL or INVALID with what it read):
  V_LAND_REC <lane>  small, large, colonist: one `land_on_pawn` record names the thrower and the walker (INVALID when the
                     walker was not on the cell: the opportunity was missed, the mod is not judged)
  V_SMALL      the squirrel takes the larger hit: otherAmount > amount, and its new Bruise+Crush+Crack is larger (or it died)
  V_LARGE      the colonist takes the larger hit: amount > otherAmount, and its new Bruise+Crush+Crack is larger than the muffalo's
  V_ALIKE      two colonists: the split follows the masses (amount / otherAmount = otherMass / mass within 0.05) and each
               hit is at most the larger mass's share of 8.9 (two cells of wall impact, 1.25 / 2.25 x 2 x 4 per cell;
               4.45 for a like pair)
  V_NOT_DOWNED colonist lane: neither colonist is downed
  V_HEDIFF <lane>  the walker gained a Bruise, Crush or Crack hediff, and took its own share, not the thrower's: the light walker
                   (small) gains at least 1.5 x the thrower's amount; the heavy walker (large) gains no more than the
                   midpoint of the two amounts
  V_EMPTY      empty lane: the colonist launched, and no `land_on_pawn` record names it

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\ExplosiveKnockback\\proof\\scene_pawn_land_on_pawn_sizes.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\ExplosiveKnockback\\proof\\scene_pawn_land_on_pawn_sizes.py --plant no_bruise

The plant no_bruise turns impactDamageEnabled off: V_SMALL, V_LARGE and V_HEDIFF must FAIL. The build plant
C_LANDING_BRUISE_SWAPPED (design/concepts/ExplosiveKnockback/version/in_game/visit_1/plants/) must make V_SMALL and V_LARGE
FAIL. The 0.05 and 4.45 are the same rule as scene_pawn_arc_bruise_sizes. Visit 2 of 0.2.0 (ArchBig) ran that build plant
(PF_LANDING_BRUISE_SWAPPED, the walker given the thrower's amount): V_SMALL and V_LARGE stayed PASS (squirrel +1.318 against
colonist +1.100; colonist +5.624 against muffalo +4.946), so V_HEDIFF now reads which share the walker took: under the
plant small gains 1.14 to 1.32 (the thrower's 1.318; at least 1.98 wanted) and large 4.71 to 4.95 (at most 4.0), both FAIL.
"""
import json

import scene
from scene import cond as c

GAME = "ArchSmall"
STAGE = "RM_Stage_ExplosiveKnockback"
SETTINGS = "RimMandrake.ExplosiveKnockback.RimMandrakeExplosiveKnockbackSettings"
JOURNAL = "RimMandrake.ExplosiveKnockback.RM_KnockbackJournal"
STATION = (20, 20, 30, 44)
RADIUS = 2.9
CAP = 2                          # maxThrowCells for the scene: every landing cell is (10, z)
LANES = {"small": ("Squirrel", 6), "large": ("Muffalo", 16), "colonist": ("Colonist", 26), "empty": (None, 36)}
ORDER = ["small", "large", "colonist", "empty"]
LEAD = 2                         # ticks between the walkers' order and the blasts
SETTLE = 240
HURT = ("Bruise", "Crush", "Crack")   # blunt on a bone part is a Crack (visit 4: the muffalo's 2.374 share came as a Crack)


land_sizes = scene.contract(
    claim="a thrown colonist that lands on a pawn which walked onto its landing cell bruises both, the lighter one harder, and downs nobody",
    kind="A",
    exposure=c.value("thrower_empty", "positionInt.x") > STATION[0] + 8,
    success=[c.played(SETTLE)],
    forbidden=[],
    end=SETTLE, limit=SETTLE + LEAD + 900)


def at(x, z):
    return STATION[0] + x, STATION[1] + z


_MARK = []


def mark_journal(s):
    v = s.read("static:" + JOURNAL, "lines")
    lines = list(v.v) if v.state == "ok" and isinstance(v.v, (list, tuple)) else []
    _MARK[:] = [lines[-1] if lines else None, len(lines)]


def since_mark(raw):
    raw = list(raw)
    if not _MARK or _MARK[0] is None:
        return raw
    last, n = _MARK
    if 0 < n <= len(raw) and raw[n - 1] == last:
        return raw[n:]
    for i in range(min(n, len(raw)) - 1, -1, -1):
        if raw[i] == last:
            return raw[i + 1:]
    return raw


def journal(s):
    v = s.read("static:" + JOURNAL, "lines")
    if v.state != "ok":
        return [], "journal %s" % v.state
    recs = []
    for line in since_mark(v.v if isinstance(v.v, (list, tuple)) else str(v.v).splitlines()):
        line = str(line).strip()
        if line.startswith("{"):
            try:
                recs.append(json.loads(line))
            except ValueError:
                pass
    return recs, None


def walker_cell_at(samples, walker, tick):
    # The trace records a first value and subsequent changes for each field.
    fields = {walker + ".positionInt.x": None, walker + ".positionInt.z": None}
    for sample in samples:
        name = sample.get("name")
        if name in fields and sample["tick"] <= tick:
            fields[name] = sample.get("v") if sample.get("st") == "ok" else None
    return tuple(fields.values())


def thing_id(s, alias):
    d, n = s.read(alias, "def.defName"), s.read(alias, "thingIDNumber")
    return ("%s%d" % (d.v, int(float(n.v))), int(float(n.v))) if d.state == "ok" and n.state == "ok" else (None, None)


def hurt(s, alias):
    """-> (Bruise+Crush+Crack severity, hediff count, dead) or None when the pawn cannot be read (a dead animal reads gone)."""
    n = s.read(alias, "health.hediffSet.hediffs._size")
    dead = s.read(alias, "Dead")
    if n.state != "ok":
        return None
    reads = []
    for i in range(int(n.v)):
        reads += [(alias, "health.hediffSet.hediffs[%d].def.defName" % i), (alias, "health.hediffSet.hediffs[%d].severityInt" % i)]
    vals = s.read_many(reads=reads) if reads else []
    sev = 0.0
    for i in range(0, len(vals), 2):
        if vals[i].state == "ok" and str(vals[i].v) in HURT and vals[i + 1].state == "ok":
            sev += float(vals[i + 1].v)
    return sev, int(n.v), dead.state == "ok" and str(dead.v) == "True"


cast = {}
for name in ORDER:
    kind, z = LANES[name]
    cast["thrower_" + name] = dict(kind="Colonist", at=(8, z), faction="player")
    if kind:
        cast["walker_" + name] = dict(kind=kind, at=(10, z + 1), faction="player")

entries = [
    {"typeName": SETTINGS, "field": "blastPowerFromDamage", "value": "False"},
    {"typeName": SETTINGS, "field": "maxThrowCells", "value": str(CAP)},
]
if scene.plant() == "no_bruise":
    entries.append({"typeName": SETTINGS, "field": "impactDamageEnabled", "value": "False"})
overlay = {"name": "ek_plant_no_bruise" if scene.plant() == "no_bruise" else "ek_unit_power_cap2", "entries": entries}

rows = {}
with scene.open(GAME, contract=land_sizes, needs={"mods": ["ExplosiveKnockback"], "map": STAGE, "calm": "standard", "overlay": overlay}) as s:
    mark_journal(s)
    s.stage(station=STATION, cast=cast)
    for name in ORDER:
        kind, z = LANES[name]
        t, w = "thrower_" + name, ("walker_" + name if kind else None)
        rows[name] = dict(thrower=t, walker=w, ids={"thrower": thing_id(s, t), "walker": thing_id(s, w) if w else (None, None)},
                          before={"thrower": hurt(s, t), "walker": hurt(s, w) if w else None},
                          start=s.read(t, "positionInt").v, land=at(8 + CAP, z))
    for name in ORDER:              # every walker ordered on one tick, every blast on one tick LEAD ticks later
        w = rows[name]["walker"]
        if w:
            lx, lz = rows[name]["land"]
            eff = s.act.job(w, "Goto", cell=(lx, lz))
            got = eff.observed.get("reply") or {}
            rows[name]["order"] = {k: got.get(k) for k in ("success", "accepted", "afterJobDef", "nowRunningRequested", "error", "message") if k in got}
    s.run(until=LEAD, limit=LEAD + 60)
    for name in ORDER:
        _k, z = LANES[name]
        bx, bz = at(7, z)
        s.act.explode((bx, bz), radius=RADIUS, kind="Bomb", amount=1)
    tracks = [c.track(r["walker"], path) for r in rows.values() if r["walker"]
              for path in ("positionInt.x", "positionInt.z")]
    settled = s.run(until=SETTLE, limit=SETTLE + 120, record=tracks)
    with open(settled.trace, encoding="utf-8") as trace:
        samples = [entry for entry in map(json.loads, trace) if entry.get("rec") == "track"]
    recs, err = journal(s)
    for name in ORDER:
        r = rows[name]
        tid = r["ids"]["thrower"][0]
        r["recs"] = [x for x in recs if x.get("thing") == tid and x.get("type") in ("launch", "land_on_pawn", "bruise", "land", "redirect")]
        r["err"] = err
        r["after"] = {"thrower": hurt(s, r["thrower"]), "walker": hurt(s, r["walker"]) if r["walker"] else None}
        corpse = None
        if r["walker"] and r["after"]["walker"] is None:
            _kind, z = LANES[name]
            lane_box = (STATION[0], STATION[1] + z - 4, STATION[2], 9)
            defs = s.read_many(rect=lane_box, path="def.defName")
            hit = next((v for v in defs if v.state == "ok" and str(v.v) == "Corpse_" + _kind), None)
            if hit is not None:
                corpse = {"id": hit.of[len("thing:"):], "def": "Corpse_" + _kind}
        r["corpse"] = corpse
        r["downed"] = {k: (lambda v: None if v.state != "ok" else str(v.v) == "True")(s.read(a, "Downed")) for k, a in
                       (("thrower", r["thrower"]), ("walker", r["walker"])) if a}
    s.shot((STATION[0] + 4, STATION[1] + 2, 10, 38), name="lanes_after")
    folder = s.run_dir

fails = invalid = 0
CHECKS = []


def row(verdict, ident, text):
    global fails, invalid
    fails += verdict == "FAIL"
    invalid += verdict == "INVALID"
    print("%s %s: %s" % (verdict, ident, text))
    CHECKS.append({"id": ident, "verdict": verdict, "text": text})   # the judge reads these rows (scene_contracts/judge.md)


def rec_of(name, kind):
    return [x for x in rows[name]["recs"] if x.get("type") == kind]


def num(rec, key):
    try:
        return float(rec.get(key))
    except (TypeError, ValueError, AttributeError):
        return None


def gain(name, who):
    b, a = rows[name]["before"][who], rows[name]["after"][who]
    return None if a is None or b is None else a[0] - b[0]


land = {}
for name in ("small", "large", "colonist"):
    r = rows[name]
    wid = r["ids"]["walker"][1]
    hits = [x for x in rec_of(name, "land_on_pawn") if x.get("pawnId") == wid]
    launch = rec_of(name, "launch")
    to = launch[0].get("to") if launch else None
    landed = rec_of(name, "land")
    landing = landed[0] if len(landed) == 1 else {}
    actual = landing.get("at")
    tick = landing.get("tick")
    walker_cell = walker_cell_at(samples, r["walker"], tick) if isinstance(tick, int) else None
    occupied = actual is not None and walker_cell == tuple(actual)
    if hits:
        land[name] = hits[0]
        row("PASS", "V_LAND_REC " + name, "land_on_pawn %s" % {k: hits[0].get(k) for k in ("pawn", "mass", "otherMass", "amount", "otherAmount")})
    elif not occupied:
        row("INVALID", "V_LAND_REC " + name,
            "no verified opportunity: launch to %s (want %s), landing at %s on tick %s, walker then %s, order %s" %
            (to, r["land"], actual, tick, walker_cell, r.get("order")))
    else:
        row("FAIL", "V_LAND_REC " + name,
            "the colonist landed on %s on tick %s with the walker there and no land_on_pawn record" % (actual, tick))
    if name in land:
        g = gain(name, "walker")
        share, own = num(hits[0], "otherAmount"), num(hits[0], "amount")
        killed = name == "small" and share is not None and share > 0 and (
            bool(r.get("corpse")) or bool(r["after"]["walker"] and r["after"]["walker"][2]))
        # the walker took its own share, not the thrower's (PF_LANDING_BRUISE_SWAPPED). A small walker's injury is capped by
        # the body part it lands on (a squirrel read 3.68 and 6.66 of a 6.682 share), so the light lane asks for at least 1.5
        # times the thrower's amount; the heavy lane asks for no more than the midpoint of the two shares.
        if name == "small":
            want = None if own is None else 1.5 * own
            fits = g is not None and want is not None and g >= want
            how = " (at least 1.5 x the thrower's %s = %s: %s)" % (own, want, fits)
        elif name == "large":
            want = None if own is None or share is None else (own + share) / 2
            fits = g is not None and want is not None and g <= want
            how = " (at most the midpoint %s of %s and %s: %s)" % (want, own, share, fits)
        else:
            fits, how = True, ""
        row("PASS" if killed or (g is not None and g > 0 and fits) else "FAIL", "V_HEDIFF " + name,
            "walker's new Bruise+Crush+Crack %s, its share otherAmount %s%s (before %s, after %s%s)" % (
                g, share, how, r["before"]["walker"], r["after"]["walker"],
                "; killed by the bruise, corpse %s" % r["corpse"].get("id") if killed and r.get("corpse") else ""))


def pair(name):
    rec = land.get(name)
    return (num(rec, "amount"), num(rec, "otherAmount")) if rec else (None, None)


a, o = pair("small")
if "small" in land:
    gs, gw = gain("small", "thrower"), gain("small", "walker")
    dead = o is not None and o > 0 and (
        bool(rows["small"].get("corpse")) or bool(rows["small"]["after"]["walker"] and rows["small"]["after"]["walker"][2]))
    row("PASS" if a is not None and o is not None and o > a and (dead or (gs is not None and gw is not None and gw > gs)) else "FAIL", "V_SMALL",
        "colonist %s vs squirrel %s; hediffs colonist +%s vs squirrel +%s (squirrel dead %s)" % (a, o, gs, gw, dead))
a, o = pair("large")
if "large" in land:
    gl, gw = gain("large", "thrower"), gain("large", "walker")
    row("PASS" if a is not None and o is not None and a > o and gl is not None and gw is not None and gl > gw else "FAIL", "V_LARGE",
        "colonist %s vs muffalo %s; hediffs colonist +%s vs muffalo +%s" % (a, o, gl, gw))
a, o = pair("colonist")
if "colonist" in land:
    m, om = num(land["colonist"], "mass"), num(land["colonist"], "otherMass")
    ratio = a / o if a and o else None
    follows = ratio is not None and m and om and abs(ratio - om / m) <= 0.05
    # the 4.45 is the like pair's half of 8.9 (two cells of wall impact); the fixture's colonists are not always alike (visit 2:
    # 48.83 and 62.58 kg read 4.494 with the split right), so the cap is the larger mass's share of the same 8.9
    cap = 8.9 * max(m, om) / (m + om) if m and om else 4.45
    light = a is not None and o is not None and max(a, o) <= cap
    row("PASS" if follows and light else "FAIL", "V_ALIKE", "amount %s / otherAmount %s = %s; masses %s, %s -> %s (limit +-0.05); both at most %.3f: %s" % (
        a, o, ratio, m, om, (om / m) if m and om else None, cap, light))
    d = rows["colonist"]["downed"]
    row("PASS" if d.get("thrower") is False and d.get("walker") is False else "FAIL", "V_NOT_DOWNED", "thrower downed %s, walker downed %s" % (
        d.get("thrower"), d.get("walker")))
el, eh = rec_of("empty", "launch"), rec_of("empty", "land_on_pawn")
row("PASS" if len(el) == 1 and not eh else "FAIL", "V_EMPTY", "%d launch record(s) to %s, %d land_on_pawn record(s)" % (
    len(el), [x.get("to") for x in el], len(eh)))
print("%s sc_pawn_land_on_pawn_sizes: %d failing, %d invalid row(s); pictures in %s" % (
    "PASS" if fails == 0 and invalid == 0 else ("FAIL" if fails else "INVALID"), fails, invalid, folder))
print(scene.judge(folder, checks=CHECKS))
