"""prove_colonists_every_map.py - live test of RIMMANDRAKE_READ_COLONISTS_ON_MAIN_THREAD_SITE_HOLD_VOIDS.

RimWorld 1.7 refuses rimworld/list_colonists currentMapOnly=False off the main thread ('Accessing map pawns off main
thread'), and modcheck's site hold (helpers.disease_traits_off, the Sickly sweep) voided every chain of a run on it.
On a loaded throwaway game (a quicktest), paused:
  0. reproduction, recorded only: what rimworld/list_colonists currentMapOnly=False answers on this build;
  1. a second map is generated on a free tile next to the home settlement, and one colonist spawned on it with the
     Sickly trait (Immunity -1); map 0 stays current, as at a site hold's start;
  2. jawa/colonists_every_map lists colonists of BOTH maps, the new colonist on the new map, with no readErrors;
  3. helpers.disease_traits_off (the site hold's own sweep) is verified and removes Sickly from the colonist on the
     map that is not current; jawa/pawn_traits reads it gone.
Kind A (deterministic): one valid run decides. The second map is left in the throwaway game.
Exit 0 green, 1 red, 2 the stage could not be set.
Run with Windows python from the repo root, the game picked by RM_GAME_INSTANCE:
  python.exe src\\RimMandrake\\bridgetools\\prove_colonists_every_map.py
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "..", "Utils"))
sys.path.insert(0, os.path.join(_HERE, "..", "Utils", "modcheck"))
import rimbridge_client as rb  # noqa: E402
import helpers as H  # noqa: E402

h, p, t = rb.resolve_endpoint()
S = rb.RimBridge(host=h, port=p, token=t, timeout=180.0)
S.connect()


def call(tool, **kw):
    try:
        return S.call(tool, kw) or {}
    except rb.RimBridgeError as e:      # a refusal may arrive as a tool error
        return {"success": False, "error": str(e)}


class _Session(object):
    """The modcheck session surface helpers.py reads: call(tool, **params) -> dict."""
    def call(self, tool, **kw):
        return call(tool, **kw)


def stage_fail(what, r):
    print("STAGE %s: %s" % (what, str(r)[:400]))
    sys.exit(2)


ok = True


def check(name, good, detail):
    global ok
    ok &= bool(good)
    print("%-4s %-60s %s" % ("PASS" if good else "FAIL", name, str(detail)[:400]))


import time  # noqa: E402
# rimworld/start_debug_game_ready can answer while the map is still MapInitializing (MEASURED 2026-12-08 on ArchSmall):
# wait for Playing. The deadline guards a game that never finishes its map; the measured map load is ~60 s.
_until = time.time() + 900
while (call("rimworld/get_ui_state") or {}).get("programState") != "Playing" and time.time() < _until:
    time.sleep(3)
mi0 = call("jawa/map_info")
if mi0.get("mapId") is None:
    stage_fail("no current map", mi0)
call("jawa/set_game_speed", speed="Paused")
home_map, home_tile = mi0["mapId"], mi0.get("tile")

old = call("rimworld/list_colonists", currentMapOnly=False)
print("INFO rimworld/list_colonists currentMapOnly=False answers: %s" % str(old)[:300])

# a free tile beside home: the first neighbour id that generates a fresh map
gen = None
for d in (3, -3, 5, -5, 8, -8, 13, -13, 21, -21):
    r = call("jawa/world_tile_map_generate", tile=int(home_tile) + d, sizeX=100, sizeZ=100)
    if r.get("success") is not False and r.get("mapId") is not None and not r.get("wasAlreadyGenerated"):
        gen = r
        break
if gen is None:
    stage_fail("no fresh second map on the tiles beside %s" % home_tile, r)
site_map = gen["mapId"]
sw = call("jawa/set_current_map", mapId=site_map)
mi1 = call("jawa/map_info")
if mi1.get("mapId") != site_map:
    stage_fail("set_current_map %s" % site_map, (sw, mi1))
sp = call("jawa/spawn_pawn", kindDef="Colonist", x=50, z=50, faction="PlayerColony", count=1)
pid = ((sp.get("pawns") or [{}])[0]).get("id")
if not pid:
    stage_fail("spawn a colonist on the second map", sp)
tr = call("jawa/pawn_traits", pawn=pid, action="add", trait="Immunity", degree=-1, force=True)
if not any(x.get("def") == "Immunity" and str(x.get("degree")) == "-1" for x in tr.get("traits") or []):
    stage_fail("give %s the Sickly trait" % pid, tr)
back = call("jawa/set_current_map", mapId=home_map)
if call("jawa/map_info").get("mapId") != home_map:
    stage_fail("make map %s current again" % home_map, back)

r = call("jawa/colonists_every_map")
rows = r.get("colonists") or []
maps = sorted(set(c.get("mapIndex") for c in rows))
mine = [c for c in rows if str(c.get("pawnId")) == str(pid)]
check("jawa/colonists_every_map answers on the main thread", r.get("success") is True and not r.get("readErrors"), r)
check("the roster holds colonists of two maps", len(maps) >= 2, "mapIndex values %s, %d rows" % (maps, len(rows)))
check("the new colonist reads on the second map, alive", len(mine) == 1 and mine[0].get("dead") is False
      and mine[0].get("mapUniqueId") == site_map, mine)

d = H.disease_traits_off(_Session())
after = call("jawa/pawn_traits", pawn=pid, action="list")
check("the site hold's Sickly sweep is verified", d.verified and not d.residue, d.as_dict())
check("the sweep read every colonist of both maps", d.evidence.get("colonists") == len(rows),
      "%s of %d" % (d.evidence.get("colonists"), len(rows)))
check("Sickly is gone from the colonist on the map that is not current",
      not any(x.get("def") == "Immunity" and str(x.get("degree")) == "-1" for x in after.get("traits") or []),
      after.get("traits"))
print("GREEN" if ok else "RED")
sys.exit(0 if ok else 1)
