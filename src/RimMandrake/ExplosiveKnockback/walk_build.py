"""Build Explosive Knockback 0.3.0's walk map: one fresh quicktest map with a station for each new or changed bar that the
owner's eye decides, each with a sign book.

Run under Windows python.exe from the repo root, the game up on the mod's small list (tier explosiveknockback_visit), the
bridge held, the RELEASE build (no proof hook is called). walk_stage.py runs it as the rebuild step of
design/concepts/ExplosiveKnockback/version/walk_stage.json:

    python.exe src/RimMandrake/ExplosiveKnockback/walk_build.py <out folder> [--save NAME] [--record-as NAME]

It writes <out>/walk_build.json (each station's rect, what each step read) and saves NAME (default EK_0.3.0_WALK) once the
stations stand; walk_stage then loads that save. Exit 0 built; 1 a station was refused (the line names it); 2 could not
look (no bridge, no fresh map).

Every blast is a real vanilla explosive set off by damage (CompExplosive -> GenExplosion, as scene_blast_show.py does), so
the map shows what a player's blast shows. The stations (absolute cells; the quicktest map is 250 x 250, the colony at its
centre, every station at least 60 cells from it):
  B1 LIVE   a high-explosive shell and an antigrain warhead side by side, unexploded, each with a countdown that runs only
            when he presses play: the shell goes off about 6 s in, the warhead about 16 s in (blast_show_scales_with_damage,
            blast_smoke_and_soot_are_ignitions). The show itself (flash, fireball, shake, ripple) lasts under 2 s and only
            a live blast shows it, so this station is the one place he sees it.
  B2 AFTER  the same two blasts set off during the build and left to settle: the two craters side by side (Ignition, on
            this list, lays the one smoke and soot; Explosive Knockback lays none).
  B2 START  its twin: the same two shells, nothing armed.
  B3        a sign for the Mod Settings switches of the blast show (blast_show_switches_off_clean): the screen is not on a map.
  T1 IN AIR a colonist thrown by a shell, in the air when this save was written, with a second colonist standing on the cell
            where the throw will come down (landing_impact_survives_reload: the impact of a landing on a pawn is the one
            the throwing blast carried, saved with the flight).
  T2 AFTER  the same throw played through before the save: the thrown colonist came down on the one standing there.
  T2 START  its twin: the colonist beside the shell, nothing armed.
The AFTER sites are set off first; the START sites are staged after them; the LIVE countdowns are set and the IN AIR throw
is set off last, and the save is written while that colonist is in the air.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for _p in (UTILS, os.path.join(UTILS, "modcheck"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

MOD = "ExplosiveKnockback"
SAVE = "EK_0.3.0_WALK"
SMALL, BIG = "Shell_HighExplosive", "Shell_AntigrainWarhead"
FLYER = "RM_PawnFlyer_Knockback"
SCAR = "RM_KnockbackBlast"
# the blast-show sites: the shell's centre and the warhead's centre 26 cells east of it (the warhead's 14.9-cell blast
# does not reach the shell's spot, and its 20-wide scar ends 16 cells from it); three rows 38 cells apart, so no
# warhead reaches another row
SHOW_X, BIG_DX = 22, 26
SHOW_Z = {"AFTER": 24, "START": 62, "LIVE": 100}
# the throws: a shell and a colonist one cell east of it (distance 1 from a 2.9-radius HE shell throws a 60 kg colonist
# 3 cells, RM_KnockbackMath.ThrowCells calibration; distance 2 threw only 1 cell so the flyer overlapped the standing
# colonist on walk_look arrival 2); three rows, each far outside the others' 2.9-cell blasts
THROW_X, THROW_DX = 84, 1
THROW_Z = {"AFTER": 24, "START": 62, "AIR": 100}
# the countdowns of the LIVE site (CompExplosive.countdownTicksLeft, saved with the shell, one off each game tick): then
# the shell's own wick (30-60 ticks for the shell, 60-120 for the warhead) burns before it goes off. Measured with 60 and
# 230: the scars were laid 109 and 337 ticks after the load (walk look 2, ArchBig, 2026-12-13); 300 and 900 put the blasts
# about 6 s and 16 s after he presses play at speed 1, as the signs say.
LIVE_COUNTDOWN = {SMALL: 300, BIG: 900}
# budget: danger=a blast or a throw that never resolves holds the build (and the game's lock) for ever; measured need:
# a shell's throw lands in under 60 ticks and every fleck of the show is gone in 120 (scene_blast_show.py SETTLE 300);
# the limits are 10 x that, and a station that does not reach its state is refused by name (exit 1)
SETTLE = 400
# budget: danger=Ignition blast smoke puffs from AFTER stations still drift as a faint grey haze at 890 ticks
# (walk_look_arrival_2 run 2, station 2 t05_x26_z21.png: 12 Blast airPuffs at x=23..28 with peak 0.0236 > VisibleThreshold
# 0.013); measured need: Ignition RM_BlastAftermathKernel (LingerSteps=10, AirStepTicks=60) + RM_PlumeKernel (keep=0.946,
# DiluteFloor=0.0005) drops all puffs of a radius-2.9 HE blast to 0 at air step 43 (2580 ticks); 2700 ticks clears them
SMOKE_SETTLE = 2700
SMOKE_SETTLE_CHUNK = 900
FLIGHT_MAX = 600
LAUNCH_MAX = 40
# budget: danger=a site where every try kills a colonist holds the build for ever; measured need: 3 deaths in 7 throws (walk
# builds 4 to 9, 2026-12-13); 8 tries leave about a 1-in-900 chance of a needless stop at that rate
THROW_TRIES = 8
ARMOUR = (("Apparel_FlakVest", None), ("Apparel_FlakPants", None), ("Apparel_AdvancedHelmet", "Plasteel"))
# the quicktest picks a random biome. The Rot's living ground digests outdoor filth, our scars too (the shell's crater was
# gone 272 ticks after its blast on an RM_TheRot quicktest: walk build 2, ArchBig, 2026-12-13, journal scar_gone by
# RM_MapComponent_AcceleratedRot), and other biomes of ours bring their own gas, ash and ground. The walk is staged on a
# base-game biome, as visit 4's walk was (AridShrubland); a map on another biome is started again.
BASE_BIOMES = {"TemperateForest", "BorealForest", "Tundra", "AridShrubland", "Desert", "ExtremeDesert", "TropicalRainforest",
               "TemperateSwamp", "ColdBog", "TropicalSwamp", "Grasslands", "Scrubland"}
# budget: danger=a world that never offers a base-game biome holds the build for ever; measured need: 1 in 2 quicktests (walk
# builds 1 and 2, 2026-12-13: a mountain map, then RM_TheRot); 8 tries leave a 1-in-256 chance of a needless stop at 1 in 2
QUICKTEST_TRIES = 8


class Refused(Exception):
    pass


def main(argv):
    out = argv[0] if argv and not argv[0].startswith("--") else os.path.join(REPO, "Transient", "explosiveknockback_walk")
    save = argv[argv.index("--save") + 1] if "--save" in argv else SAVE
    record_as = argv[argv.index("--record-as") + 1] if "--record-as" in argv else save
    os.makedirs(out, exist_ok=True)
    import reviewmap
    import look_changed_labels as LC
    import stage_review as SR
    rec = {"save": save, "steps": []}

    def note(k, v):
        rec["steps"].append({k: v})
        print(k, str(v)[:400], flush=True)

    try:
        B = reviewmap.LiveBridge()
    except Exception as e:  # noqa: BLE001
        print("COULD NOT LOOK: no bridge: %s" % e)
        return 2
    import subprocess
    for attempt in range(1, QUICKTEST_TRIES + 1):
        p = subprocess.run([sys.executable, os.path.join(REPO, "src", "RimMandrake", "bridgetools", "prove_quicktest_world.py")],
                           cwd=REPO, capture_output=True, text=True, timeout=900)
        note("quicktest %d" % attempt, (p.stdout or "").strip().splitlines()[-1:] + ["rc=%d" % p.returncode])
        if p.returncode != 0:
            print("COULD NOT LOOK: no fresh quicktest map")
            return 2
        biome = str(B.call("jawa/map_info").get("mapBiome") or "")
        note("biome", biome or "unread")
        if biome and biome in BASE_BIOMES:
            break
    else:
        print("COULD NOT LOOK: %d quicktest maps, none on a base-game biome %s" % (QUICKTEST_TRIES, sorted(BASE_BIOMES)))
        return 2

    class _RB(object):
        """stage_review's bridge surface: call(tool, args)."""

        def call(self, tool, args=None):
            return B.call(tool, **(args or {}))

    def spawn(defname, x, z, count=1):
        r = B.call("rimworld/spawn_thing", defName=defname, x=x, z=z, stackCount=count)
        tid = r.get("thingId") or (r.get("thing") or {}).get("thingId")
        if not tid:
            raise Refused("spawn %s at %d,%d: %s" % (defname, x, z, str(r)[:200]))
        return str(tid).replace("Thing_", "", 1)    # spawn_thing answers Thing_<ThingID>; jawa/damage and comp_set take the ThingID

    def colonist(x, z):
        r = B.call("jawa/spawn_pawn", kindDef="Colonist", x=x, z=z, faction="player", count=1)
        pid = ((r.get("pawns") or [{}])[0]).get("id")
        if not pid:
            raise Refused("spawn_pawn Colonist at %d,%d: %s" % (x, z, str(r)[:200]))
        # drafted: an undrafted spawned colonist lies down and its bed thought throws every tick (WreckedMachines walk
        # build 1, 2026-12-13), and a drafted one stays on its cell until he moves it
        B.call("jawa/set_draft", pawnId=pid, drafted=True)
        return pid

    def armour(pid, z):
        """Flak on the colonist, then the clothes it took off are cleared from the site: the colonist's own trousers,
        dropped by the flak trousers, were thrown by the shell and lay 3 cells off as a piece apart (walk look 5)."""
        for d, stuff in ARMOUR:
            w = B.call("jawa/pawn_gear", pawn=pid, action="wear", **dict({"def": d}, **({"stuff": stuff} if stuff else {})))
            if w.get("success") is not True:
                raise Refused("%s would not wear %s: %s" % (pid, d, str(w)[:200]))
        rc = (THROW_X - 4, z - 5, 14, 11)
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % rc, categories="Item")
        loose = [(t.get("defName") or t.get("def")) for t in things(rc) if str(t.get("category") or "") == "Item"
                 or str(t.get("defName") or t.get("def") or "").startswith("Apparel_")]
        if loose:
            raise Refused("loose items on the throw site at z %d after the flak: %s" % (z, loose))

    def detonate(tid):
        """Kill the shell by damage: CompExplosive sets it off at once (scene_blast_show.py's way)."""
        r = B.call("jawa/damage", thingId=tid, damageDef="Crush", amount=500)
        if r.get("success") is False:
            raise Refused("damage %s: %s" % (tid, str(r)[:200]))

    def things(rect, defname=None):
        kw = {"rect": "%d,%d,%d,%d" % tuple(rect), "limit": 400, "includePawns": True}
        if defname:
            kw["defName"] = defname
        return B.call("jawa/list_things", **kw).get("things") or []

    def flyers():
        return [t for t in (B.call("jawa/list_things", defName=FLYER, limit=50).get("things") or [])]

    def dest_of(fid):
        for path in ("destCell", "DestinationPos"):
            v = ((B.call("jawa/read_paths", of="thing:%s" % fid, path=path).get("values") or [{}])[0])
            if v.get("state") == "ok" and v.get("v") is not None:
                d = v["v"]
                if isinstance(d, dict):
                    return int(d.get("x")), int(d.get("z"))
                s = str(d).strip("() ").split(",")
                return int(s[0]), int(s[-1])
        return None

    def flight_ticks_of(fid):
        """-> (ticksFlying, ticksFlightTime) as ints when both read as numbers, else (None, None)."""
        vals = []
        for path in ("ticksFlying", "ticksFlightTime"):
            v = ((B.call("jawa/read_paths", of="thing:%s" % fid, path=path).get("values") or [{}])[0])
            if v.get("state") == "ok" and isinstance(v.get("v"), (int, float, str)):
                try:
                    vals.append(int(float(v["v"])))
                    continue
                except (ValueError, TypeError):
                    pass
            return None, None
        return vals[0], vals[1]

    def hurts(pid):
        """-> the pawn's hediffs as 'Bruise (Leg) 3.5', or None when jawa/pawn_get finds no such pawn (could not look)."""
        ps = B.call("jawa/pawn_get", pawn=pid).get("pawns") or []
        if not ps:
            return None
        return ["%s%s %.1f" % (h.get("def"), (" (%s)" % h.get("part")) if h.get("part") else "", float(h.get("severity") or 0))
                for h in (ps[0].get("hediffs") or [])]

    def new_wounds(before, now):
        """-> the hediffs of `now` that `before` did not hold (one for one), or None when `now` is unread."""
        if now is None:
            return None
        left = list(before)
        out = []
        for h in now:
            if h in left:
                left.remove(h)
            else:
                out.append(h)
        return out

    class Died(Exception):
        pass

    def throw(z, play_through):
        """throw_once until a staging leaves both colonists alive: the shell's own 50 Bomb damage kills the colonist two
        cells from it in some blasts (walk build 5, 2026-12-13: its corpse was thrown 2 cells; build 4: both lived). A dead
        try is cleared away, scar and all, and staged again on the same cells. -> throw_once's dict, with its tries."""
        for k in range(1, THROW_TRIES + 1):
            try:
                r = throw_once(z, play_through)
                r["tries"] = k
                return r
            except Died as e:
                note("throw at z %d, try %d" % (z, k), "a colonist died: %s; the site is cleared and staged again" % e)
                rc = (THROW_X - 4, z - 5, 14, 11)
                # jawa/destroy_batch never takes a pawn: a living one on the site goes by the game's own debug tool
                # (Actions\T: Destroy on its cell, as proof/scar_section_corner.py clears a cell), the dead lie as corpses
                for q in B.call("jawa/list_pawns", limit=200).get("pawns") or []:
                    qx, qz = q.get("x"), q.get("z")
                    if isinstance(qx, int) and isinstance(qz, int) and rc[0] <= qx < rc[0] + rc[2] and rc[1] <= qz < rc[1] + rc[3]:
                        B.call("rimworld/execute_debug_action", path="Actions\\T: Destroy", x=qx, z=qz)
                B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % rc, categories="Item,Filth,Building")
                left = [q for q in B.call("jawa/list_things", rect="%d,%d,%d,%d" % rc, limit=50, includePawns=True).get("things") or []]
                if left:
                    raise Refused("throw at z %d: the site is not clear after a death: %s" % (
                        z, [(q.get("defName") or q.get("def"), q.get("x"), q.get("z")) for q in left][:8]))
        raise Refused("throw at z %d: a colonist died in each of %d tries" % (z, THROW_TRIES))

    def throw_once(z, play_through):
        """A shell at (THROW_X, z) and a colonist two cells east of it; set off; a second colonist is put on the cell the
        flight comes down on while the first is in the air. play_through: step until it lands and read both. -> a dict;
        raises Died when a colonist is dead."""
        sx = THROW_X
        thrown = colonist(sx + THROW_DX, z)
        # flak armour: the shell's 50 Bomb damage killed the bare thrown colonist in 3 of 7 throws, and each death left a
        # "Death" and a burial letter in the save's letter stack that no bridge tool removes (walk builds 4 to 9)
        armour(thrown, z)
        sid = spawn(SMALL, sx, z)
        # a generated colonist brings old wounds from its backstory (a gunshot, a stab, scarification: walk build 7); the
        # sign names only what the blast and the landing added
        old_thrown = hurts(thrown) or []
        before = {f.get("thingId") or f.get("id") for f in flyers()}
        detonate(sid)
        fl, n = [], 0
        while n < LAUNCH_MAX:
            B.ticks(1)
            n += 1
            fl = [f for f in flyers() if (f.get("thingId") or f.get("id")) not in before]
            if fl:
                break
        if not fl:
            if hurts(thrown) is None:
                raise Died("the thrown colonist %s" % thrown)
            raise Refused("throw at z %d: no colonist in the air %d ticks after the shell: %s" % (z, n, hurts(thrown)))
        fid = fl[0].get("thingId") or fl[0].get("id")
        d = dest_of(fid)
        if d is None:
            raise Refused("throw at z %d: the flight's landing cell is unread (%s)" % (z, fid))
        stand = colonist(d[0], d[1])
        old_stand = hurts(stand) or []
        r = {"launched_after_ticks": n, "flyer": fid, "lands_at": d, "thrown": thrown, "standing": stand}
        if play_through:
            m = 0
            while m < FLIGHT_MAX and any((f.get("thingId") or f.get("id")) == fid for f in flyers()):
                B.ticks(5)
                m += 5
            if m >= FLIGHT_MAX:
                raise Refused("throw at z %d: still in the air after %d ticks" % (z, m))
            B.ticks(60)
            r.update(landed_after_ticks=m, thrown_hurt=new_wounds(old_thrown, hurts(thrown)),
                     standing_hurt=new_wounds(old_stand, hurts(stand)))
            if r["thrown_hurt"] is None or r["standing_hurt"] is None:     # jawa/pawn_get finds no dead pawn
                raise Died("thrown %s, standing %s" % (r["thrown_hurt"], r["standing_hurt"]))
            if not [h for h in r["standing_hurt"] if h.split()[0] in ("Bruise", "Crack")]:
                raise Refused("throw at z %d: the landing bruised nobody: %s" % (z, r))
        else:
            # step the saved mid-air throw to the apex of its arc (walk_look arrival 2: saving at ticksFlying=1 left the
            # flyer at ground height over its own shadow), keeping at least 4 ticks of margin before landing
            flying, total = flight_ticks_of(fid)
            if flying is not None and total is not None and total >= 6:
                target = min(total // 2, total - 4)
                step = target - flying
                if step > 0:
                    B.ticks(step)
                    r.update(mid_air_step=step, ticks_flying=flying + step, ticks_flight_time=total)
        return r

    def show_site(z, armed):
        """The shell and the warhead at row z, on open soil. No wall stands near: a wall two cells from the shell cut its
        crater to 3 wide (the scar fits before the first cell the blast cannot see, b63ce3f3e8; walk build 2). armed: 'detonate' sets both off now
        and lets them settle; 'countdown' sets their countdowns; None leaves them as they lie. -> a dict."""
        small = spawn(SMALL, SHOW_X, z)
        big = spawn(BIG, SHOW_X + BIG_DX, z)
        r = {"small": small, "big": big}
        if armed == "detonate":
            B.call("rimworld/jump_camera_to_cell", x=SHOW_X, z=z)
            detonate(small)
            B.ticks(SETTLE)
            B.call("rimworld/jump_camera_to_cell", x=SHOW_X + BIG_DX, z=z)
            detonate(big)
            B.ticks(SETTLE)
            r["scars"] = {k: sorted({(t.get("defName") or t.get("def")) for t in things(rc) if str((t.get("defName") or t.get("def")) or "").startswith(SCAR)})
                          for k, rc in (("small", (SHOW_X - 5, z - 5, 11, 11)), ("big", (SHOW_X + BIG_DX - 12, z - 12, 25, 25)))}
            r["vanilla_marks"] = len(things((SHOW_X - 14, z - 14, 54, 29), "Filth_BlastMark"))
            if not r["scars"]["small"] or not r["scars"]["big"]:
                raise Refused("AFTER blasts at row %d left no scar of ours: %s" % (z, r))
        elif armed == "countdown":
            for tid, d in ((small, SMALL), (big, BIG)):
                c = B.call("jawa/comp_set", thing=tid, comp="CompExplosive", member="countdownTicksLeft",
                           value=str(LIVE_COUNTDOWN[d]))
                if c.get("success") is not True:
                    raise Refused("countdown on %s: %s" % (tid, str(c)[:200]))
                r["countdown_" + d] = c.get("after")
        B.call("jawa/set_forbidden", rect="%d,%d,%d,1" % (SHOW_X - 1, z, BIG_DX + 3), forbidden=True)
        return r

    stations = {}
    try:
        mods = B.call("jawa/running_mods")
        ids = [str(m.get("packageId") or m).lower() for m in (mods.get("mods") or [])]
        note("ignition on the list", "mandrake.rm.ignition" in ids if ids else "unread")
        mi = B.call("jawa/map_info")
        sx, sz = int(mi.get("sizeX") or 0), int(mi.get("sizeZ") or 0)
        note("map", "%dx%d" % (sx, sz))
        if sx < 200 or sz < 200:
            raise Refused("the quicktest map is %dx%d; the stations need 200 x 200" % (sx, sz))
        B.call("jawa/destroy_bulk", filter="nonColonists", dryRun=False)     # wild animals off the map: they would walk in
        B.call("jawa/incident_queue_clear")
        B.call("jawa/weather_set", weather="Clear", lockWeather=True)
        SR.daylight(_RB(), ticks_after=2 * SETTLE + SMOKE_SETTLE + 300)
        # the ground of every station: bare soil open to the sky, nothing on it (a crater is laid on soil; a scar on rock or
        # a floor is a scorch, scene_blast_show.py V_SCAR_KIND)
        area = (6, 6, 104, 120)
        ar = "%d,%d,%d,%d" % area
        note("cleared", (B.call("jawa/destroy_batch", rects=ar, categories="Plant,Item,Filth,Building") or {}).get("perCategory"))
        note("unroofed", (B.call("jawa/set_roof_batch", ops="None:" + ar) or {}).get("cellsChanged"))
        note("soil", (B.call("jawa/set_terrain_batch", ops="Soil:" + ar) or {}).get("cellsChanged"))
        B.call("jawa/set_fog", action="unfog", rect=ar)
        # jawa/destroy_batch leaves what the game marks indestructible: a steam geyser stood a cell from the LIVE shell and
        # its hole and steam read as a crater and a second smoke before any blast (the fresh judge of walk look 3,
        # 2026-12-13). The game's own debug tool removes it, as proof/scar_section_corner.py clears a cell.
        left = [t for t in things(area) if not str(t.get("defName") or t.get("def") or "").startswith(("Filth_", "Plant_"))]
        for t in left:
            B.call("rimworld/execute_debug_action", path="Actions\\T: Destroy", x=t.get("x"), z=t.get("z"))
        left = [(t.get("defName") or t.get("def"), t.get("x"), t.get("z")) for t in things(area)
                if not str(t.get("defName") or t.get("def") or "").startswith(("Filth_", "Plant_"))]
        note("left in the area", left)
        if left:
            raise Refused("the station ground holds what no tool removed: %s" % left[:8])

        # the AFTER sites first, while nothing else stands on the map
        after = show_site(SHOW_Z["AFTER"], "detonate")
        note("B2 AFTER", after)
        t_after = throw(THROW_Z["AFTER"], play_through=True)
        note("T2 AFTER", t_after)
        # let Ignition's Blast smoke plumes from both AFTER blasts disperse completely before saving
        rem = SMOKE_SETTLE
        while rem > 0:
            step = min(SMOKE_SETTLE_CHUNK, rem)
            B.ticks(step)
            rem -= step
        note("AFTER smoke settled", SMOKE_SETTLE)
        # their START twins, nothing armed
        note("B2 START", show_site(SHOW_Z["START"], None))
        cs = colonist(THROW_X + THROW_DX, THROW_Z["START"])
        armour(cs, THROW_Z["START"])
        ss = spawn(SMALL, THROW_X, THROW_Z["START"])
        B.call("jawa/set_forbidden", rect="%d,%d,1,1" % (THROW_X, THROW_Z["START"]), forbidden=True)
        note("T2 START", {"shell": ss, "colonist": cs})
        # a scar laid on a rendered frame after a removed blast would show on a START site (walk_save.py of visit 1): none
        # of these shells went off, so none may be there
        for k in ("START",):
            sc = [(t.get("defName") or t.get("def")) for t in things((SHOW_X - 14, SHOW_Z[k] - 14, 54, 29)) if str((t.get("defName") or t.get("def")) or "").startswith(SCAR)]
            sc += [(t.get("defName") or t.get("def")) for t in things((THROW_X - 5, THROW_Z[k] - 5, 12, 11)) if str((t.get("defName") or t.get("def")) or "").startswith(SCAR)]
            if sc:
                raise Refused("a scar lies on a START site: %s" % sc)
        # the LIVE countdowns, then the throw that is in the air at the save
        live = show_site(SHOW_Z["LIVE"], "countdown")
        note("B1 LIVE", live)
        t_air = throw(THROW_Z["AIR"], play_through=False)
        note("T1 IN AIR", t_air)
        if not any((f.get("thingId") or f.get("id")) == t_air["flyer"] for f in flyers()):
            raise Refused("T1: the colonist landed before the save")
        B.call("jawa/kill_hostiles", destroyCorpses=True)
        # grass sown during the build's ticks (5 plants in the area, walk look 3): none of it belongs to a station
        note("plants cleared", (B.call("jawa/destroy_batch", rects=ar, categories="Plant") or {}).get("perCategory"))
        stations = {
            "Small and big blast, live": [SHOW_X - 8, SHOW_Z["LIVE"] - 12, BIG_DX + 22, 25],
            "Small and big blast AFTER": [SHOW_X - 8, SHOW_Z["AFTER"] - 12, BIG_DX + 22, 25],
            "Small and big blast START": [SHOW_X - 8, SHOW_Z["START"] - 12, BIG_DX + 22, 25],
            "Blast show switches": [SHOW_X - 8, SHOW_Z["LIVE"] + 14, 12, 4],
            "Thrown onto a colonist, in the air at the save": [THROW_X - 4, THROW_Z["AIR"] - 5, 14, 11],
            "Thrown onto a colonist AFTER": [THROW_X - 4, THROW_Z["AFTER"] - 5, 14, 11],
            "Thrown onto a colonist START": [THROW_X - 4, THROW_Z["START"] - 5, 14, 11],
        }
    except Refused as e:
        print("REFUSED %s" % e)
        rec["stations"] = stations
        with open(os.path.join(out, "walk_build.json"), "w", encoding="utf-8") as report:
            json.dump(rec, report, indent=1)
        return 1
    src = "src/RimMandrake/ExplosiveKnockback/"
    show_in = [src + "Source/RM_KnockbackShow.cs", src + "Source/RM_KnockbackShowPlan.cs", src + "Defs"]
    throw_in = [src + "Source/RM_MapComponent_Knockback.cs", src + "Source/RM_PawnFlyerPatches.cs", src + "Source/RM_KnockbackMath.cs"]
    th = t_after.get("thrown_hurt") or []
    st = t_after.get("standing_hurt") or []
    signs = [
        ("B1", "Small and big blast, live", show_in, (SHOW_X, SHOW_Z["LIVE"]),
         "A high-explosive shell and, 26 cells east, an antigrain warhead, each with a hidden CompExplosive countdown "
         "(no on-map timer, bar or fuse while paused) that runs when you press play: the shell goes off about 6 s in, "
         "the warhead about 16 s in (speed 1). Ignition lays the smoke and grey ash soot (on this list).",
         "Is the warhead's blast plainly the bigger show in flash, fireball, shake, ripple and scar? One smoke, one soot "
         "(Ignition's), never doubled?"),
        ("B2", "Small and big blast AFTER", show_in, (SHOW_X, SHOW_Z["AFTER"]),
         "The same two blasts, set off in the build and settled: Explosive Knockback's shell crater (with Ignition's "
         "scattered grey Filth_Ash soot around it) beside the warhead's much wider crater. Compare with START (z %d)."
         % SHOW_Z["START"],
         "Does the big scar read as the bigger blast? Any vanilla blast mark, or doubled soot?"),
        ("B2", "Small and big blast START", show_in, (SHOW_X, SHOW_Z["START"]),
         "As it stood before the blasts: the two shells; nothing is armed. The AFTER site is at z %d."
         % SHOW_Z["AFTER"], ""),
        ("B3", "Blast show switches", show_in + [src + "Source/RM_KnockbackMod.cs"], (SHOW_X - 4, SHOW_Z["LIVE"] + 19),
         "Not on this map: Options, Mod settings, Explosive Knockback, Blast show: Fire and flash, Screen shake, Air "
         "ripple, Crater scars, each on by default.",
         "With all four off, does a blast show only the game's own flash and mark (Ignition's smoke and soot stay), and are "
         "its throws the same?"),
        ("T1", "Thrown onto a colonist, in the air at the save", throw_in, (THROW_X, THROW_Z["AIR"]),
         "A shell threw a colonist in flak armour; this save was written while it was in the air, and a second colonist "
         "stands on the cell where the throw comes down (%d, %d)." % tuple(t_air["lands_at"]),
         "Press play: does the landing hurt both colonists as the AFTER site (z %d) did?" % THROW_Z["AFTER"]),
        ("T2", "Thrown onto a colonist AFTER", throw_in, (THROW_X, THROW_Z["AFTER"]),
         "The same throw played through before the save: the thrown colonist came down on the one standing at (%d, %d). "
         "Thrown: %s. Landed on: %s." % (t_after["lands_at"][0], t_after["lands_at"][1],
                                          ", ".join(th) or "unhurt", ", ".join(st) or "unhurt"),
         "Compare with the colonists of the IN AIR site (z %d) once they land." % THROW_Z["AIR"]),
        ("T2", "Thrown onto a colonist START", throw_in, (THROW_X, THROW_Z["START"]),
         "Set up as the AFTER site was before the shell: a colonist in flak armour one cell east of it (another person: the "
         "AFTER site's was thrown); nothing is armed. The second colonist of the AFTER "
         "site (z %d) is not here: it was put on the landing cell while the first was in the air." % THROW_Z["AFTER"], ""),
    ]
    # one labelled cell per site; a START twin shares its AFTER's sign key and name (walk_twins.py), not its cell
    cells = [{"key": "%s_%d" % (k, i), "name": n, "inputs": ins + [src + "walk_build.py"], "params": stations[n]}
             for i, (k, n, ins, _a, _l, _d) in enumerate(signs)]
    lab = LC.label_cells(MOD, cells, root=REPO)
    note("labels", lab.get("labels") or lab.get("why"))
    ops = []
    for i, (k, n, _ins, at, look, decide) in enumerate(signs):
        ops.append(reviewmap.sign_book(at[0], at[1] - 4, k, LC.sign_name(n, (lab.get("labels") or {}).get("%s_%d" % (k, i))),
                                       look=look, decide=decide))
    if lab.get("notes"):
        ops.append(reviewmap.sign_book(8, 128, "W0", "Notes", more=" ".join(lab["notes"])))
    placed = reviewmap.place_signs(B, ops)
    note("signs", {k: placed.get(k) for k in ("count", "refused")})
    if placed.get("success") is not True or placed.get("refused") or placed.get("count") != len(ops):
        print("REFUSED signs: expected %d sign books, placement returned %s" % (len(ops), placed))
        rec["stations"] = stations
        with open(os.path.join(out, "walk_build.json"), "w") as report:
            json.dump(rec, report, indent=1)
        return 1
    B.call("rimworld/pause_game", pause=True)
    if not any((f.get("thingId") or f.get("id")) == t_air["flyer"] for f in flyers()):
        print("REFUSED T1: the colonist landed before the save")
        return 1
    r = B.call("rimworld/save_game", saveName=save)
    note("save", r.get("success", r))
    if r.get("success") is False:
        print("REFUSED save %s: %s" % (save, r))
        return 1
    note("recorded", LC.record(MOD, record_as, cells, root=REPO))
    rec["stations"] = stations
    rec["at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with open(os.path.join(out, "walk_build.json"), "w", encoding="utf-8") as report:
        json.dump(rec, report, indent=1)
    print("BUILT %s: %d stations" % (save, len(stations)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
