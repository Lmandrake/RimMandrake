"""scene_scar_inside_walls.py - Explosive Knockback 0.3.0, sc_scar_inside_walls: a blast scar stays on the blast's side of a
wall (scene library 0.3.0).

Bar (design/concepts/ExplosiveKnockback/record.json): blast_show_crater_scar ("A blast on open ground leaves an ugly scar
... bigger for a bigger blast"). A scar is one filth on the blast's cell drawn wider than its cell, so a wall does not clip
it: in in-game visit 4 of 0.3.0 a high-explosive shell against a storeroom's west wall drew its 7-cell scar through the wall
onto the ground outside (sc_storeroom_mortar_rebound_legs pictures, visit_4/strange.jsonl). RM_KnockbackShow.LayScar now
cuts the scar to the largest width whose half reaches no further than the near edge of the nearest ground cell the blast
cannot see (RM_KnockbackShowPlan.ScarClassInside; offline: SelfTestShow S_SCAR_INSIDE).

Kind A. The stage save; one clean station; along +x:
  room     a granite-walled room, inner (2..7, 3..7); a Shell_HighExplosive at inner (0, 2), against the west wall
  control  a Shell_HighExplosive alone on open ground at (18, 5), 10 cells from the room's east wall
Each shell is set off by damage (s.act.damage Crush, its hit points + 60), as scene_blast_show does.

The checks (each prints PASS or FAIL with what it read):
  V_LAID <lane>   one `scar` journal record at the shell's cell, laid
  V_INSIDE room   the drawn width's half <= the distance to the nearest ground cell behind the wall (2: the wall is one cell
                  thick) less half a cell: a scar of at most 3 cells
  V_OPEN control  the open-ground scar keeps the shell's planned width, 7 (vanilla's mortar mark; S_ANCHOR)
  SHOTS           room_after and control_after, after each blast

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\ExplosiveKnockback\\proof\\scene_scar_inside_walls.py

Red reading: the build before the cut (4c25998edf) draws the room's scar 7 wide (V_INSIDE FAIL).
"""
import json
import re

import scene
from scene import cond as c

GAME = "ArchSmall"
STAGE = "RM_Stage_ExplosiveKnockback"
JOURNAL = "RimMandrake.ExplosiveKnockback.RM_KnockbackJournal"
STATION = (20, 20, 24, 12)
SHELL = "Shell_HighExplosive"
ROOM = (2, 3, 6, 5)              # inner west x, inner south z, inner width, inner depth
SHELL_IN = (0, 2)                # inner cell of the room's shell: against the west wall, mid-depth
CONTROL = (18, 5)
BEHIND = 2.0                     # cells from the room's shell to the nearest ground cell behind the wall
OPEN_WIDTH = 7                   # a high-explosive shell's scar on open ground (RM_KnockbackShowPlan S_ANCHOR)
SETTLE = 120
LANES = ["room", "control"]

inside = scene.contract(
    claim="a blast scar stays on the blast's side of a wall, and keeps its size on open ground",
    kind="A",
    exposure=c.state("wall[0]", "positionInt") == "ok",       # the room really stood
    success=[c.played(SETTLE)],
    forbidden=[],
    end=SETTLE, limit=len(LANES) * SETTLE + 900)


def ring():
    ox, oz, w, d = ROOM
    cells = []
    for x in range(ox - 1, ox + w + 1):
        cells += [(x, oz - 1), (x, oz + d)]
    for z in range(oz, oz + d):
        cells += [(ox - 1, z), (ox + w, z)]
    return cells


def at(lane):
    if lane == "room":
        return ROOM[0] + SHELL_IN[0], ROOM[1] + SHELL_IN[1]
    return CONTROL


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
    if 0 < n <= len(raw) and raw[n - 1] == last:
        return raw[n:]
    for i in range(min(n, len(raw)) - 1, -1, -1):
        if raw[i] == last:
            return raw[i + 1:]
    return raw


def scars(s):
    v = s.read("static:" + JOURNAL, "lines")
    if v.state != "ok":
        return None, "journal %s" % v.state
    out = []
    for line in since_mark(v.v if isinstance(v.v, (list, tuple)) else str(v.v).splitlines()):
        line = str(line).strip()
        if line.startswith("{"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("type") == "scar":
                out.append(r)
    return out, None


def cell(v):
    if isinstance(v, (list, tuple)) and len(v) >= 2:
        try:
            return int(round(float(v[0]))), int(round(float(v[-1])))
        except (TypeError, ValueError):
            return None
    m = re.findall(r"-?\d+", str(v or ""))
    return (int(m[0]), int(m[-1])) if len(m) >= 2 else None


def width(defname):
    m = re.search(r"_(\d+)Wide$", str(defname or ""))
    return int(m.group(1)) if m else None


staged = {"wall": dict(thing="Wall", at=ring(), stuff="BlocksGranite")}
for lane in LANES:
    staged["shell_" + lane] = dict(thing=SHELL, at=at(lane))

with scene.open(GAME, contract=inside, needs={"mods": ["ExplosiveKnockback"], "map": STAGE, "calm": "standard"}) as s:
    mark_journal(s)
    s.stage(station=STATION, things=staged)
    for lane in LANES:
        alias = "shell_" + lane
        hp = s.read(alias, "hitPointsInt")
        s.act.damage(alias, (hp.v if hp.state == "ok" else 100) + 60, kind="Crush", name="blast_" + lane)
        s.run(until=SETTLE, limit=SETTLE + 120)
        x, z = at(lane)
        s.shot((STATION[0] + x - 5, STATION[1] + z - 5, 11, 11), name=lane + "_after")
    recs, err = scars(s)
    folder = s.run_dir

fails = 0
CHECKS = []


def row(ok, ident, text, verdict=None):
    global fails
    v = verdict or ("PASS" if ok else "FAIL")
    fails += v != "PASS"
    print("%s %s: %s" % (v, ident, text))
    CHECKS.append({"id": ident, "verdict": v, "text": text})


found = {}
for lane in LANES:
    want = (STATION[0] + at(lane)[0], STATION[1] + at(lane)[1])
    mine = [r for r in (recs or []) if cell(r.get("at")) == want]
    found[lane] = mine
    laid = [r for r in mine if str(r.get("laid")).lower() == "true"]
    if err or len(laid) != 1:
        row(False, "V_LAID " + lane, "%s; %d scar record(s) at %s: %s" % (err or "journal read", len(mine), want, mine),
            verdict="UNMEASURED")
    else:
        row(True, "V_LAID " + lane, "one laid scar at %s: %s" % (want, laid[0]))
    found[lane] = laid

if len(found["room"]) == 1:
    w = width(found["room"][0].get("def"))
    if w is None:
        row(False, "V_INSIDE room", "unreadable width in %r" % found["room"][0].get("def"), verdict="UNMEASURED")
    else:
        row(w * 0.5 <= BEHIND - 0.5, "V_INSIDE room", "drawn %d wide (half %.1f), ground behind the wall at %.1f cells: half "
            "at most %.1f; planned %s" % (w, w * 0.5, BEHIND, BEHIND - 0.5, found["room"][0].get("plannedWide")))
if len(found["control"]) == 1:
    w = width(found["control"][0].get("def"))
    row(w == OPEN_WIDTH, "V_OPEN control", "drawn %s wide, want %d (open ground: no cut)" % (w, OPEN_WIDTH))

print("%s sc_scar_inside_walls: %d failing row(s); pictures in %s" % ("PASS" if fails == 0 else "FAIL", fails, folder))
print(scene.judge(folder, checks=CHECKS))
