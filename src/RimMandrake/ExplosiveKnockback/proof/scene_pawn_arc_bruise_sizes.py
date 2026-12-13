"""scene_pawn_arc_bruise_sizes.py - Explosive Knockback 0.2.0, sc_pawn_arc_bruise_sizes: a thrown colonist that meets a
standing pawn bruises both, and the lighter one takes the larger hit (scene library 0.3.0).

Bar (design/concepts/ExplosiveKnockback/record.json): collision_bruise_by_size. The kernel's split is decided offline
(CollisionBruise(own, other) = 2 x impactDamagePerCell x impactFactor x other / (own + other)); this scene reads what only
the game can show: on a real throw the hit lands on the right body, in hediffs, and nobody is downed by a bruise.
Masses (Races_Animal_Base Mass 60 x baseBodySize, StatPart_BodySize): Squirrel 0.2 -> 12 kg, Elephant 4.0 -> 240 kg, a
human about 60 kg. Expected: into a squirrel the colonist takes ~1.3 and the squirrel ~6.7 (it may die of it); into an
elephant the colonist takes ~6.4 and the elephant ~1.6; into a colonist ~4 each.

Kind A. A fresh quicktest map on ArchSmall; one clean station; four lanes, 10 cells apart, each set off alone:
  lane     blast at (6, z)   thrower colonist at (8, z)   standing in its path at (9, z), all of the player's faction
  small    Squirrel          large    Elephant            colonist  Colonist            empty     nothing
The standing pawn is 3 cells from the blast, outside its 2.9 radius: only the bruise can touch it. The blast is
jawa/explosion_at (Bomb, radius 2.9, damage 1) with the player's setting "Bigger blasts throw harder"
(blastPowerFromDamage) off, so it pushes at the Bomb's plain force and harms by 1: a real shell is 50 Bomb (Damages_Misc
defaultDamage 50; the shell's comp has no override) and would down or kill the thrown colonist, which hides the bar.
The C# proofs staged their pawn throws the same way (RM_KnockbackProof.Boom, realPower false). No raid, no hostile pawn.

The checks (each prints PASS or FAIL with what it read):
  V_BRUISE_REC <lane>  small, large, colonist: one `bruise` record names the thrower and the standing pawn
  V_SMALL       the squirrel takes the larger hit: journal otherAmount > amount, and its new Bruise+Crush severity is
                larger than the colonist's (a dead squirrel counts as the larger hit)
  V_LARGE       the colonist takes the larger hit: amount > otherAmount, and its new Bruise+Crush is larger than the
                elephant's
  V_ALIKE       two colonists: amount / otherAmount within [0.8, 1.25] and the split follows the masses
                (amount / otherAmount = otherMass / mass within 0.05, the kernel's identity)
  V_NOT_DOWNED  colonist lane: neither colonist is Downed after the bruise
  V_HEDIFF <lane>  the standing pawn gained a Bruise or Crush hediff (the journal's bruise is a real one)
  V_EMPTY       empty lane: no `bruise` record, and the launch reads hitOther false
  SHOTS         <lane>_after, 120 ticks after each blast

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\ExplosiveKnockback\\proof\\scene_pawn_arc_bruise_sizes.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\ExplosiveKnockback\\proof\\scene_pawn_arc_bruise_sizes.py --plant no_bruise

UNRUN until Stage 6: written 2026-11-24 by RIMMANDRAKE_AUTOBUILD_EXPLOSIVEKNOCKBACK_SIX_BARS_LEFT and never run live.
The plant `no_bruise` turns impactDamageEnabled off: V_SMALL, V_LARGE and V_HEDIFF must then FAIL. The tolerances
0.8/1.25 and 0.05 are our own rule (the bar says "alike", no number; 0.05 covers the journal's 0.### rounding).
Open points for the first run:
  - `explode` is NOT_BUILT: the blast is s.raw jawa/explosion_at, and the settings write is s.raw jawa/mod_settings_field;
    both stamp the run EXPLORED, so it counts for no bar until `explode` (and a settings verb) is built.
  - the colonists are not drafted (`order` is NOT_BUILT): a colonist that steps off its cell in the one tick before the
    blast lands is read as a wrong lane (V_BRUISE_REC fails and says where it stood).
  - the landing-on case (a colonist thrown onto a pawn at the end of its flight: `land_on_pawn`) is not staged: where a
    throw ends depends on the cells a 6-cell flight clears, and no lane here stages it reliably. Open, not claimed.
"""
import json

import scene
from scene import cond as c

GAME = "ArchSmall"
# a stage save (stage_map.py make ArchSmall --kind settlement --save RM_Stage_ExplosiveKnockback): every roof and
# destroyable thing cleared. A fixed station on a fresh quicktest map can lie under mountain roof: on 2026-11-24 the
# colonist was gone by tick 3 under collapsed rocks and the stack buried (APPARATUS FAULT of the first run).
STAGE = "RM_Stage_ExplosiveKnockback"
SETTINGS = "RimMandrake.ExplosiveKnockback.RimMandrakeExplosiveKnockbackSettings"
JOURNAL = "RimMandrake.ExplosiveKnockback.RM_KnockbackJournal"
STATION = (20, 20, 30, 44)
RADIUS = 2.9                    # Shell_HighExplosive's explosiveRadius (Items_Resource_Shell.xml)
LANES = {"small": ("Squirrel", 6), "large": ("Elephant", 16), "colonist": ("Colonist", 26), "empty": (None, 36)}
ORDER = ["small", "large", "colonist", "empty"]
SETTLE = 240                    # ticks after each blast: a 6-cell throw lands well inside it
HURT = ("Bruise", "Crush")      # Blunt's hediffSkin and hediff (Damages_MeleeWeapon.xml); the blast's Bomb gives Shredded/Crack
OTHER_HURT = ("Bruise", "Crush", "Crack")   # standing pawn at x=9 is 3.0 cells > RADIUS 2.9 (never hit by Bomb); Blunt's hediffSolid is Crack (e.g. Elephant tusk/bone)

bruise_sizes = scene.contract(
    claim="a thrown colonist that meets a standing pawn bruises both, the lighter one harder, and downs nobody",
    kind="A",
    exposure=c.value("thrower_empty", "positionInt.x") > STATION[0] + 8,     # a blast of this staging really throws
    success=[c.played(SETTLE)],                              # the judged run is the last: the last lane's settle
    forbidden=[],
    end=SETTLE, limit=len(ORDER) * SETTLE + 900)


def at(x, z):
    return STATION[0] + x, STATION[1] + z



# The journal is a static list: it outlives a load. Every run of a scene loads the same stage save, so its thing ids and
# ticks repeat, and a filter on tick or id cannot tell this run's records from the last run's. mark_journal keeps the
# last line already there when the session opens; since_mark keeps only the lines after it (the list trims its oldest
# 1000 lines at 4000, so the mark is a line's text, not a position; a mark trimmed away means every line is this run's).
_MARK = []


def mark_journal(s):
    v = s.read("static:" + JOURNAL, "lines")
    lines = list(v.v) if v.state == "ok" and isinstance(v.v, (list, tuple)) else []
    _MARK[:] = [lines[-1] if lines else None, len(lines)]
    print("INFO journal mark: %d line(s) before this run" % len(lines))


def since_mark(raw):
    raw = list(raw)
    if not _MARK or _MARK[0] is None:
        return raw
    last, n = _MARK
    # by position while the list has not trimmed (the line before the cut is still the mark); a run on the same save
    # writes lines identical to the last run's, so the mark's text alone can cut inside this run's own lines
    if 0 < n <= len(raw) and raw[n - 1] == last:
        return raw[n:]
    for i in range(min(n, len(raw)) - 1, -1, -1):   # trimmed: the mark moved toward the front, never past position n
        if raw[i] == last:
            return raw[i + 1:]
    return raw


def journal(s):
    v = s.read("static:" + JOURNAL, "lines")
    if v.state != "ok":
        return None, "journal %s" % v.state
    raw = since_mark(v.v if isinstance(v.v, (list, tuple)) else str(v.v).splitlines())
    recs = []
    for line in raw:
        line = str(line).strip()
        if line.startswith("{"):
            try:
                recs.append(json.loads(line))
            except ValueError:
                pass
    return recs, None


def thing_id(s, alias):
    d, n = s.read(alias, "def.defName"), s.read(alias, "thingIDNumber")
    return "%s%d" % (d.v, int(float(n.v))) if d.state == "ok" and n.state == "ok" else None   # an id reads back as a float


def hurt(s, alias, kinds=HURT):
    """-> (new-injury severity of `kinds`, hediff count, dead) or None when the pawn cannot be read."""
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
        if vals[i].state == "ok" and str(vals[i].v) in kinds and vals[i + 1].state == "ok":
            sev += float(vals[i + 1].v)
    return sev, int(n.v), dead.state == "ok" and str(dead.v) == "True"


def lane_fire(s, name, rows):
    """Read a lane's pawns and set off its blast, on the paused tick that every lane shares."""
    _kind, z = LANES[name]
    thrower, other = "thrower_" + name, ("other_" + name if LANES[name][0] else None)
    ids = {"thrower": thing_id(s, thrower), "other": thing_id(s, other) if other else None}
    before = {"thrower": hurt(s, thrower), "other": hurt(s, other, OTHER_HURT) if other else None}
    start = s.read(thrower, "positionInt")
    bx, bz = at(6, z)
    s.act.explode((bx, bz), radius=RADIUS, kind="Bomb", amount=1)
    rows[name] = dict(ids=ids, before=before, start=start.v, t0=start.tick, blast=(bx, bz), thrower=thrower, other=other)


def lane_read(s, name, rows):
    r = rows[name]
    thrower, other, (bx, bz) = r.pop("thrower"), r.pop("other"), r.pop("blast")
    s.shot((bx - 2, bz - 3, 14, 7), name=name + "_after")
    recs, err = journal(s)
    mine = [x for x in (recs or []) if isinstance(x.get("tick"), (int, float)) and x["tick"] >= (r["t0"] or 0)
            and x.get("def") == "Human" and x.get("type") in ("bruise", "launch", "blocked")]
    after = {"thrower": hurt(s, thrower), "other": hurt(s, other, OTHER_HURT) if other else None}
    downed = {k: s.read(a, "Downed") for k, a in (("thrower", thrower), ("other", other)) if a}
    # a standing pawn the bruise killed is a corpse, and its hediffs no longer read through its alias (visit 3 of 0.2.0,
    # ArchBig: the squirrel took 6.68 and died, and V_HEDIFF small read None): find its corpse in the lane by def
    corpse = None
    if other and after["other"] is None:
        _kind, z = LANES[name]
        lane = (STATION[0], STATION[1] + z - 4, STATION[2], 9)
        defs = s.read_many(rect=lane, path="def.defName")
        hit = next((v for v in defs if v.state == "ok" and str(v.v) == "Corpse_" + _kind), None)
        if hit is not None:
            pos = s.read(hit.of, "positionInt")
            coords = [p.strip() for p in str(pos.v).split(",")] if pos.state == "ok" and pos.v is not None else []
            cx = coords[0] if len(coords) >= 2 else None
            cz = coords[2] if len(coords) >= 3 else (coords[1] if len(coords) == 2 else None)
            corpse = {"id": hit.of[len("thing:"):], "def": "Corpse_" + _kind, "x": cx, "z": cz}
    r.update(after=after, recs=mine, err=err, corpse=corpse,
             downed={k: (None if v.state != "ok" else str(v.v) == "True") for k, v in downed.items()})

cast = {}
for name in ORDER:
    kind, z = LANES[name]
    cast["thrower_" + name] = dict(kind="Colonist", at=(8, z), faction="player")
    if kind:
        cast["other_" + name] = dict(kind=kind, at=(9, z), faction="player")

entries = [{"typeName": SETTINGS, "field": "blastPowerFromDamage", "value": "False"}]
if scene.plant() == "no_bruise":
    entries.append({"typeName": SETTINGS, "field": "impactDamageEnabled", "value": "False"})
overlay = {"name": "ek_plant_no_bruise" if scene.plant() == "no_bruise" else "ek_unit_power", "entries": entries}

with scene.open(GAME, contract=bruise_sizes, needs={"mods": ["ExplosiveKnockback"], "map": STAGE, "calm": "standard", "overlay": overlay}) as s:
    mark_journal(s)
    s.stage(station=STATION, cast=cast)
    rows = {}
    # every lane's blast on one paused tick, then one settle: the cast is not drafted, and in the first form (a
    # settle per lane) the later lanes' pawns walked off their cells before their blast (2026-11-24, ArchSmall: the
    # large lane's colonist and elephant 4 cells away; APPARATUS FAULT). The lanes lie 10 cells apart; a blast reaches 2.9
    for name in ORDER:
        lane_fire(s, name, rows)
    s.run(until=SETTLE, limit=SETTLE + 120)
    for name in ORDER:
        lane_read(s, name, rows)
    folder = s.run_dir

fails = 0
CHECKS = []


def row(ok, ident, text):
    global fails
    fails += not ok
    print("%s %s: %s" % ("PASS" if ok else "FAIL", ident, text))
    CHECKS.append({"id": ident, "verdict": "PASS" if ok else "FAIL", "text": text})   # the judge reads these rows (scene_contracts/judge.md)


def bruises_of(name):
    r = rows[name]
    tid = r["ids"]["thrower"]
    return [rec for rec in r["recs"] if rec.get("type") == "bruise" and rec.get("thing") == tid]


def bruise_of(name):
    bs = bruises_of(name)
    return bs[0] if len(bs) == 1 else None


def gain(name, who):
    b, a = rows[name]["before"][who], rows[name]["after"][who]
    if a is None or b is None:
        return None
    return a[0] - b[0]


def num(rec, key):
    try:
        return float(rec.get(key))
    except (TypeError, ValueError, AttributeError):
        return None


for name in ("small", "large", "colonist"):
    bs = bruises_of(name)
    b = bs[0] if len(bs) == 1 else None
    r = rows[name]
    row(len(bs) == 1 and bs[0].get("other") == r["ids"]["other"], "V_BRUISE_REC " + name,
        "%d bruise record(s) %s (thrower %s, standing %s, thrower started at %s, %d record(s) read%s)" % (
            len(bs),
            [{k: x.get(k) for k in ("other", "mass", "otherMass", "amount", "otherAmount")} for x in bs],
            r["ids"]["thrower"], r["ids"]["other"], r["start"], len(r["recs"]), ", " + r["err"] if r["err"] else ""))
    g = gain(name, "other")
    share, own = (num(b, "otherAmount"), num(b, "amount")) if b is not None else (None, None)
    killed = name == "small" and bool(r.get("corpse")) and share is not None and share > 0   # the bruise killed it: its corpse lies in the lane
    # the standing pawn took its own share, not the thrower's (mirrors scene_pawn_land_on_pawn_sizes's share band)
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
    row((g is not None and g > 0 and fits) or killed, "V_HEDIFF " + name,
        "standing pawn's new Bruise+Crush severity %s, its share otherAmount %s%s (before %s, after %s%s)" % (
            g, share, how, r["before"]["other"], r["after"]["other"], "; killed by the bruise, corpse %s at %s,%s" % (
                r["corpse"].get("id"), r["corpse"].get("x"), r["corpse"].get("z")) if killed else ""))

bs, bl, bc = bruise_of("small"), bruise_of("large"), bruise_of("colonist")
amt = {n: (num(b, "amount"), num(b, "otherAmount")) if b else (None, None) for n, b in (("small", bs), ("large", bl), ("colonist", bc))}
gs, gso = gain("small", "thrower"), gain("small", "other")
squirrel_dead = bool(rows["small"].get("corpse")) or bool(rows["small"]["after"]["other"] and rows["small"]["after"]["other"][2])   # its corpse found, or it reads Dead
a, o = amt["small"]
row(a is not None and o is not None and o > a and (squirrel_dead or (gs is not None and gso is not None and gso > gs)), "V_SMALL",
    "journal colonist %s vs squirrel %s; hediffs colonist +%s vs squirrel +%s (squirrel dead %s)" % (a, o, gs, gso, squirrel_dead))
a, o = amt["large"]
gl, glo = gain("large", "thrower"), gain("large", "other")
row(a is not None and o is not None and a > o and gl is not None and glo is not None and gl > glo, "V_LARGE",
    "journal colonist %s vs elephant %s; hediffs colonist +%s vs elephant +%s" % (a, o, gl, glo))
a, o = amt["colonist"]
m, om = (num(bc, "mass"), num(bc, "otherMass")) if bc else (None, None)
ratio = a / o if a and o else None
follows = ratio is not None and m and om and abs(ratio - om / m) <= 0.05
# "about the same size" is the staging's: two colonists' masses vary with their gear (48.8 and 60.8 kg read 2026-11-24),
# so a pair further apart than 25% is no like pair and leaves the row UNLAID; the bar's claim is that the split follows
# the masses and stays light
like = bool(m and om and 0.8 <= om / m <= 1.25)
# a like pair (masses within 25%) takes at most 1.25 / 2.25 of two cells of wall impact each: 4.44 at the default 4 per cell
light = a is not None and o is not None and max(a, o) <= 4.45
row(like and bool(follows) and light, "V_ALIKE",
    "amount %s / otherAmount %s = %s; masses %s, %s -> otherMass/mass %s (limit +-0.05)%s; both at most 4.45: %s" % (
        a, o, ratio, m, om, (om / m) if m and om else None, "" if like else ": UNLAID (not a like pair)", light))
d = rows["colonist"]["downed"]
row(d.get("thrower") is False and d.get("other") is False, "V_NOT_DOWNED", "thrower downed %s, standing colonist downed %s" % (
    d.get("thrower"), d.get("other")))
er = rows["empty"]
tid = er["ids"]["thrower"]
eb = [x for x in er["recs"] if x.get("type") == "bruise" and x.get("thing") == tid]
el = [x for x in er["recs"] if x.get("type") == "launch" and x.get("thing") == tid]
row(not eb and len(el) == 1 and str(el[0].get("hitOther")).lower() == "false", "V_EMPTY",
    "%d bruise record(s), launch %s" % (len(eb), [{k: x.get(k) for k in ("stop", "hitOther", "cells")} for x in el]))
print("%s sc_pawn_arc_bruise_sizes: %d failing row(s); pictures in %s" % ("PASS" if fails == 0 else "FAIL", fails, folder))
print(scene.judge(folder, checks=CHECKS))
