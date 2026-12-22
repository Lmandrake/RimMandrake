#!/usr/bin/env python3
"""Offline selftest for the TheForge north-star suite (validation.py): no game, no bridge.

`FGame` below is a small in-memory Forge: the mod's own parsed Defs answer jawa/get_defs and jawa/biome_probe, a
cycle state machine written from RM_GameCondition_ForgeCycle.cs (phase clock, gas wash, boiling rain and floods, the
freeze onto a temp-terrain layer, gardens, cracks, melt, the pulse/cycle/master gates), a creature model written from
RM_CompForgeCycleDormancy.cs (seal, wake, the dhuvvox clock), and
the voices' visual cue, plus the mod's `RMTheForge` debug actions. It proves two things the first live run cannot prove
on its own:

  1. a HEALTHY world passes every component (the suite's checks are not vacuously red), and
  2. each deliberate BREAK of the mod (a toggle that gates nothing, a phase that does nothing, a def that failed to
     load, a counter that lies, a loss that vanishes unannounced ...) turns exactly the component that exists for it
     red, so the checks can fail for the reason they are named for.

This is evidence about the SUITE, not about the game: the mock encodes the response shapes the suite ASSUMES (the
header of validation.py lists which are unproven live). Temporary terrain survives a top-terrain write and a condition's end, as on a real map, so a chain that
leaves a crust behind turns the next chain's site setup red.
Run: python3 src/RimMandrake/TheForge/selftest_theforge.py
"""
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
for p in (HERE, UTILS, os.path.join(UTILS, "modcheck")):
    if p not in sys.path:
        sys.path.insert(0, p)

import game_paths                                              # noqa: E402
import runner                                                  # noqa: E402
import validation as V                                         # noqa: E402
from northstar_driver.session import FastSession               # noqa: E402
from northstar_driver.transport import MockGame, MockTransport  # noqa: E402

FAILS = []

# phase length in ticks (the C# draws from a range; the mock uses a fixed value inside it)
LEN = {"StillHeat": 150000, "GasWash": 6250, "Rain": 18750, "Freeze": 30000, "Growth": 150000, "Cracks": 17500,
       "Melt": 5000}
NEXT = {"StillHeat": "GasWash", "GasWash": "Rain", "Rain": "Freeze", "Freeze": "Growth", "Growth": "Cracks",
        "Cracks": "Melt", "Melt": "StillHeat"}
HAZ_DEFAULTS = {"environmentalDamageEnabled": True, "weatherPulseEnabled": True}
SLOW_LEFT = 625
MIN_AWAKE = 5000


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, ("" if cond else detail)))
    if not cond:
        FAILS.append(name)


class FGame(MockGame):
    def __init__(self, brk=()):
        MockGame.__init__(self, sizex=200, sizez=200)
        self.brk = set(brk)
        self.paused = True
        self.known = {}
        for group, deftype, names, _ in V.GROUPS:
            for n in names:
                self.known[(deftype, n)] = "mandrake.rm.biomes"
        for k in (("DamageDef", "RM_Scald"), ("ThingDef", "GravEngine")):
            self.known[k] = "Ludeon.RimWorld" if k[1] == "GravEngine" else "mandrake.rm.biomes"
        if "missing_def" in self.brk:
            del self.known[("ThingDef", V.GROUPS[3][2][-1])]
        if "donor_shadow" in self.brk:
            self.known[("ThingDef", V.GROUPS[2][2][0])] = "some.donor.mod"
        if "no_scald_def" in self.brk:
            del self.known[("DamageDef", "RM_Scald")]
        self.temp = {}
        self.settings = {SET_FORGE: dict((k, _s(v)) for k, v in V.SETTINGS_DEFAULTS.items()),
                         V.HAZ_SETTINGS: dict((k, _s(v)) for k, v in HAZ_DEFAULTS.items())}
        if "settings_drift" in self.brk:
            self.settings[SET_FORGE]["forgeVoicesVisualCues"] = "True"
        self.cond = False
        self.cyc = None
        self.letters = []
        self.messages = []
        self.n_id = 100
        self.flash = (-1, -1)
        self.last_phase_voice = None
        self.plume_spawns = []     # tick each live front was spawned
        self.plume_total = 0
        self.plume_puddles = 0

    # ----------------------------------------------------------------- settings
    def S(self, field):
        v = self.settings[SET_FORGE][field]
        return str(v) == "True"

    def active(self, field):
        return self.S("modEnabled") and self.S(field)

    def cycle_active(self):
        return self.active("grandCycleEnabled") or "gate_grand_ignored" in self.brk

    def pulse_gate(self):
        return (self.settings[V.HAZ_SETTINGS]["weatherPulseEnabled"] == "True"
                and self.active("weatherPulseEnabled")) or "gate_pulse_ignored" in self.brk

    # ------------------------------------------------------------------ dispatcher
    def handle(self, tool, p):
        p = p or {}
        fn = getattr(self, "t_" + tool.replace("/", "_"), None)
        if fn is not None:
            return fn(p)
        return MockGame.handle(self, tool, p)

    # ---------------------------------------------------------------- time & ticking
    def t_rimworld_step_game_ticks(self, p):
        n = int(p.get("ticks") or 0)
        while n > 0:
            step = min(60, n)
            prev = self.ticks
            self.ticks += step
            n -= step
            self.world_tick(prev)
        return {"success": True}

    def t_jawa_time_set_ticks(self, p):
        self.ticks = int(p["ticks"])
        return {"success": True}

    def plume_tick(self, prev, now):
        fronts_on = self.active("plumeFrontsEnabled") or "plume_off_ignored" in self.brk
        if not fronts_on:
            self.plume_spawns = []
            return
        self.plume_spawns = [s0 for s0 in self.plume_spawns if now - s0 < 1800]
        if self.plume_spawns and "no_soak" not in self.brk and (self.active("plumeSoakEnabled") or "soak_off_ignored" in self.brk):
            self.plume_puddles += 4 * len(self.plume_spawns) * ((now - prev) // 15 + 1)

    def world_tick(self, prev):
        now = self.ticks
        self.plume_tick(prev, now)
        if self.cond and self.cyc is not None:
            self.cycle_tick(now, now // 60 != prev // 60)
        if now // 250 != prev // 250:
            for pw in self.pawns:
                if pw["kindDef"] in V.DORMANT_NATIVES and pw.get("faction") is None and not pw.get("dead"):
                    self.dorm_check(pw, now)

    # ------------------------------------------------------------------ the cycle
    class Cyc(object):
        def __init__(self):
            self.phase = "StillHeat"
            self.end = -1
            self.hiss = False
            self.gas_left = 0
            self.next_gas = -1
            self.floods_left = 0
            self.next_flood = -1
            self.seeded = False
            self.frozen = set()
            self.burst = False
            self.burst_end = 0
            self.last_voice = None
            self.c = dict(cycles=0, gasIgnitions=0, floods=0, cellsFrozen=0, cellsMelted=0, gardensSpawned=0,
                          gardensDrifted=0, meltDestroyed=0, meltPawnsBurned=0, meltRelocated=0,
                          swarmErupted=0, swarmResealed=0)
            self.swarm_live = 0

    def lava_cells(self):
        return [c for c, d in self.terrain.items() if d == "LavaDeep"]

    def emit(self, label):
        if self.active("cycleTelegraphLetters") or "telegraph_off_ignored" in self.brk:
            if "no_letters" not in self.brk:
                self.letters.append(label)

    def cycle_tick(self, now, interval):
        c = self.cyc
        # the voices' visual cue (RM_ForgeVoices.Tick): needs the voices on, the cycle on, a CHANGED phase
        voices = self.active("forgeVoicesEnabled") or "voices_off_ignored" in self.brk
        if not (voices and self.cycle_active()):
            c.last_voice = c.phase
        elif c.phase != c.last_voice:
            first = c.last_voice is None
            c.last_voice = c.phase
            if not first and (self.S("forgeVoicesVisualCues")) and "no_cue" not in self.brk:
                self.messages.append(V.CUE_TEXT[c.phase])
        if c.burst and now >= c.burst_end:
            c.burst = False
        if not interval:
            return
        if not (self.cycle_active() and self.pulse_gate()):
            if c.frozen:
                self.melt(c, gentle=True, batch=200)
            return
        if c.end < 0:
            self.enter(c, "StillHeat", now)
            return
        self.phase_work(c, now)
        if now >= c.end:
            self.advance(c, now)

    def phase_work(self, c, now):
        p = c.phase
        if p == "StillHeat":
            if not c.hiss and c.end - now <= 3750 and self.active("gasWashEnabled"):
                c.hiss = True
                if "no_hiss" not in self.brk:
                    self.emit(V.LETTERS["hiss"])
            elif not c.hiss and c.end - now <= 3750 and "hiss_ignores_gas_toggle" in self.brk:
                c.hiss = True
                self.emit(V.LETTERS["hiss"])
        elif p == "GasWash":
            if c.gas_left > 0 and now >= c.next_gas:
                c.gas_left -= 1
                if "no_gas" not in self.brk:
                    c.c["gasIgnitions"] += 5
                c.next_gas = now + max(1, (c.end - now) // (c.gas_left + 1))
        elif p == "Rain":
            if c.floods_left > 0 and now >= c.next_flood:
                c.floods_left -= 1
                if (self.active("cycleFloodingEnabled") or "flood_off_ignored" in self.brk) and "no_flood" not in self.brk:
                    c.c["floods"] += 1
                c.next_flood = now + max(1, (c.end - now) // (c.floods_left + 1))
        elif p == "Freeze":
            if self.active("lavaFreezeEnabled") or "freeze_off_ignored" in self.brk:
                self.freeze_all(c)
        elif p == "Growth":
            if not c.seeded:
                c.seeded = True
                if self.active("floatstoneBloomEnabled") or "bloom_off_ignored" in self.brk:
                    self.seed(c)
        elif p == "Cracks":
            self.crack_all(c)
        elif p == "Melt":
            self.melt(c, gentle=self.gentle(), batch=len(c.frozen))

    def gentle(self):
        """The melt spares what stands on the crust when meltBackDestroys is off (the toggle-ignored break always destroys)."""
        return False if "melt_gentle_ignored" in self.brk else not self.active("meltBackDestroys")

    def freeze_all(self, c):
        cells = [x for x in self.lava_cells() if x not in self.temp]
        if "freeze_partial" in self.brk:
            cells = cells[: len(cells) // 2]
        for x in cells:
            self.temp[x] = "RM_BasaltShingle"
            c.frozen.add(x)
            c.c["cellsFrozen"] += 1
        if "lava_touched" in self.brk:
            for x in cells[:3]:
                self.terrain[x] = "Soil"

    def seed(self, c):
        if "no_gardens" in self.brk:
            return
        cells = sorted(c.frozen)[: 7]
        for x in cells:
            self.things.setdefault(x, []).append("RM_FloatstoneGarden")
            c.c["gardensSpawned"] += 1

    def drift_gardens(self, c):
        n = 0
        for x in list(self.things):
            while "RM_FloatstoneGarden" in self.things[x]:
                self.things[x].remove("RM_FloatstoneGarden")
                n += 1
        if "garden_vanish" not in self.brk:
            c.c["gardensDrifted"] += n

    def live_gardens(self):
        return sum(ds.count("RM_FloatstoneGarden") for ds in self.things.values())

    def crack_all(self, c):
        for x in list(c.frozen):
            if self.temp.get(x):
                self.temp[x] = "RM_GlowingCrackCrust"

    def melt(self, c, gentle, batch):
        if "melt_keeps_crust" in self.brk and not gentle:
            batch = max(0, batch - 3)
        n = 0
        for x in sorted(c.frozen):
            if n >= batch:
                break
            n += 1
            c.frozen.discard(x)
            c.c["cellsMelted"] += 1
            self.temp.pop(x, None)
            ds = self.things.get(x, [])
            if not gentle:
                for d in list(ds):
                    if d in ("RM_FloatstoneGarden",):
                        continue
                    ds.remove(d)
                    if "melt_silent" not in self.brk:
                        c.c["meltDestroyed"] += 1
                for pw in list(self.pawns):
                    if (pw["x"], pw["z"]) == x:
                        pw["dead"] = True
                        self.pawns.remove(pw)
                        if "melt_silent" not in self.brk:
                            c.c["meltPawnsBurned"] += 1
                            c.c["meltDestroyed"] += 1
            else:
                for d in list(ds):
                    if d in ("RM_FloatstoneGarden",):
                        continue
                    ds.remove(d)
                    self.things.setdefault((x[0] + 9, x[1]), []).append(d)
                    c.c["meltRelocated"] += 1
                for pw in self.pawns:
                    if (pw["x"], pw["z"]) == x:
                        pw["x"] += 9
                        c.c["meltRelocated"] += 1

    def enter(self, c, nxt, now):
        c.phase = nxt
        c.end = now + LEN[nxt]
        if nxt == "StillHeat":
            c.hiss = False
            c.seeded = False
        elif nxt == "GasWash":
            c.gas_left = 2 if (self.active("gasWashEnabled") or "gas_off_ignored" in self.brk) else 0
            c.next_gas = now
        elif nxt == "Rain":
            if self.settings[V.HAZ_SETTINGS]["weatherPulseEnabled"] == "True":
                c.burst = True
                c.burst_end = now + LEN["Rain"]
                self.flash = (now, now + 5000)
            c.floods_left = 3
            c.next_flood = now + 1250
            if self.active("dhuvvoxSwarmEnabled") and "swarm_never_erupts" not in self.brk:
                c.swarm_live += 60
                c.c["swarmErupted"] += 60
        elif nxt == "Freeze":
            if "swarm_never_reseals" not in self.brk:
                c.c["swarmResealed"] += c.swarm_live
                c.swarm_live = 0
            if not c.frozen and (self.active("lavaFreezeEnabled") or "freeze_off_ignored" in self.brk) and self.lava_cells():
                self.emit(V.LETTERS["Freeze"])
        elif nxt == "Growth":
            self.flash = (now, c.end)
        elif nxt == "Cracks":
            self.drift_gardens(c)
            if c.frozen:
                self.emit(V.LETTERS["Cracks"])
        elif nxt == "Melt":
            if c.frozen:
                self.emit(V.LETTERS["Melt"])

    def advance(self, c, now):
        p = c.phase
        if p == "Freeze":
            nxt = "Growth" if c.frozen else "StillHeat"
        elif p == "Melt":
            if c.frozen:
                self.melt(c, gentle=self.gentle(), batch=len(c.frozen))
            nxt = "StillHeat"
            c.c["cycles"] += 1
        else:
            nxt = NEXT[p]
        self.enter(c, nxt, now)

    def debug_advance(self):
        c, now = self.cyc, self.ticks
        if c.end < 0:
            self.enter(c, "StillHeat", now)
            return
        if c.phase == "Freeze" and (self.active("lavaFreezeEnabled") or "freeze_off_ignored" in self.brk):
            self.freeze_all(c)
        elif c.phase == "Growth" and not c.seeded:
            c.seeded = True
            if self.active("floatstoneBloomEnabled") or "bloom_off_ignored" in self.brk:
                self.seed(c)
        elif c.phase == "Cracks":
            self.crack_all(c)
        self.advance(c, now)

    def report_line(self):
        c = self.cyc
        k = c.c
        return ("phase=%s endsIn=%d inBurst=%s frozen=%d gardensLive=%d cycles=%d gasIgnitions=%d floods=%d "
                "cellsFrozen=%d cellsMelted=%d gardensSpawned=%d gardensDrifted=%d meltDestroyed=%d "
                "meltPawnsBurned=%d meltRelocated=%d swarmLive=%d swarmErupted=%d swarmResealed=%d" % (
                    c.phase, c.end - self.ticks, c.burst, len(c.frozen), self.live_gardens(), k["cycles"],
                    k["gasIgnitions"], k["floods"], k["cellsFrozen"], k["cellsMelted"], k["gardensSpawned"],
                    k["gardensDrifted"], k["meltDestroyed"], k["meltPawnsBurned"], k["meltRelocated"],
                    c.swarm_live, k["swarmErupted"], k["swarmResealed"]))

    # ------------------------------------------------------------ game conditions & weather
    def t_jawa_game_condition(self, p):
        if p.get("condition") != V.COND:
            return {"success": False}
        if p.get("action") == "start":
            self.cond = True
            self.cyc = FGame.Cyc()
        else:
            self.cond = False
            self.cyc = None
        return {"success": True}

    def t_jawa_weather_get(self, p):
        w = "RM_ForgeStill"
        if self.cond and self.cyc is not None and self.cycle_active():
            if self.cyc.burst:
                w = "RM_BoilingRain" if "rain_wrong_weather" not in self.brk else "RM_ForgeStill"
            elif self.cyc.phase == "Freeze":
                w = "Fog"
        conds = [{"def": V.COND, "scope": "map", "affectsThisMap": True}] if self.cond else []
        return {"success": True, "weather": {"current": w}, "conditions": conds}

    def t_jawa_letter_list(self, p):
        return {"success": True, "count": len(self.letters), "letters": [{"label": l} for l in self.letters]}

    def t_rimworld_list_messages(self, p):
        return {"success": True, "messages": [{"text": m} for m in self.messages]}

    # --------------------------------------------------------------------- the debug actions
    def t_rimworld_list_debug_action_children(self, p):
        if p.get("path") == "Actions":
            return {"success": True, "children": [{"label": "RMTheForge", "path": "Actions\\RMTheForge"},
                                                  {"label": "Other", "path": "Actions\\Other"}]}
        return {"success": True, "children": [
            {"label": "Forge cycle: report state (current map)", "path": "Actions\\RMTheForge\\report"},
            {"label": "Forge cycle: advance one phase (current map)", "path": "Actions\\RMTheForge\\advance"},
            {"label": "Forge plumes: report (current map)", "path": "Actions\\RMTheForge\\plume_report"},
            {"label": "Forge plumes: spawn a front on a crust cell (mouse cell if none)", "path": "Actions\\RMTheForge\\plume_spawn"},
            {"label": "Forge sky: report (current map)", "path": "Actions\\RMTheForge\\sky_report"},
            {"label": "Forge sky: spawn a pasture test flock (current map)", "path": "Actions\\RMTheForge\\sky_flock"},
            {"label": "Forge sky: remove the pasture test flock (current map)", "path": "Actions\\RMTheForge\\sky_flock_remove"},
            {"label": "Dhoggur swell: report (newest dhoggur, current map)", "path": "Actions\\RMTheForge\\dhoggur_report"}]}

    def log(self, line):
        if "log_cap" in self.brk:
            return {"success": True, "effects": {"logCount": 0, "logs": []}}
        return {"success": True, "effects": {"logCount": 1, "logs": [{"message": line}]}}

    def sky_line(self):
        """The pasture read-back: a flock set down out of every leash walks home after ~1200 ticks unless the wander is
        unwired ('pasture_unwired', the stage-5 gap) or switched off."""
        flock = getattr(self, "sky_flock", None)
        if not flock:
            return "skyPastureGoverned=0 skyPastureHome=0 skyPastureWanders=0 skyFlockGoverned=0 skyFlockHome=0 skyFlockWanders=0"
        n, t0 = flock
        on = self.settings[SET_FORGE].get("skyColumnWanderEnabled", "True") == "True"
        walked = on and "pasture_unwired" not in self.brk and self.ticks - t0 >= 1200
        # 20 residents already at home: a bar reading the map-wide counters would pass on them alone ('pasture_unwired')
        g, h, w = (n if on else 0), (n if walked else 0), ((self.ticks - t0) // 200 if walked else 0)
        return "skyPastureGoverned=%d skyPastureHome=%d skyPastureWanders=%d skyFlockGoverned=%d skyFlockHome=%d " \
               "skyFlockWanders=%d" % (20 + g, 20 + h, 50 + w, g, h, w)

    def t_rimworld_execute_debug_action(self, p):
        path = p.get("path", "")
        if path.endswith("sky_flock_remove"):
            self.sky_flock_removed = getattr(self, "sky_flock_removed", 0) + 1
            gone, self.sky_flock = (self.sky_flock[0] if getattr(self, "sky_flock", None) else 0), None
            return self.log("[RMTheForgeDebug] skyFlockRemoved=%d" % gone)
        if path.endswith("sky_flock"):
            self.sky_flock = (6, self.ticks)
            if "flock_report_lost" in self.brk:   # the spawn landed but its tagged line did not (the log cap)
                return {"success": True, "effects": {"logs": []}}
            return self.log("[RMTheForgeDebug] skyFlockSpawned=6 skyFlockSpots=40 " + self.sky_line())
        if path.endswith("sky_report"):
            return self.log("[RMTheForgeDebug] skyColumnCells=120 " + self.sky_line())
        if path.endswith("dhoggur_report"):
            return self.log("[RMTheForgeDebug] " + self.dhoggur_line())
        if path.endswith("plume_report") or path.endswith("plume_spawn"):
            if path.endswith("plume_spawn"):
                self.plume_spawns.append(self.ticks)
                self.plume_total += 1
            return self.log("[RMTheForgeDebug] plumeLive=%d plumeSpawned=%d plumePuddles=%d plumeCells=%d" % (
                len(self.plume_spawns), self.plume_total, self.plume_puddles, 29 * len(self.plume_spawns)))
        if path.endswith("\\report") or path.endswith("\\advance"):
            if not self.cond or self.cyc is None:
                return self.log("[RMTheForgeDebug] no RM_GameCondition_ForgeCycle active on this map.")
            if path.endswith("\\advance"):
                self.debug_advance()
                return self.log("[RMTheForgeDebug] advanced. " + self.report_line())
            return self.log("[RMTheForgeDebug] " + self.report_line())
        if path.endswith("spun_reveal"):
            if not self.spun_revealed and "reveal_noop" not in self.brk:
                self.spun_revealed = True
                self.letters.append("Spunstone bonding")
        return self.log("[RMTheForgeDebug] spunstone points=0 revealed=%s projectHidden=%s canStart=False" % (
            self.spun_revealed, self.hidden()))

    def t_jawa_research_availability(self, p):
        return {"success": True, "isFinished": False, "isHidden": self.hidden()}

    # ------------------------------------------------------------------------- terrain
    def t_jawa_get_terrain_layers(self, p):
        x, z, w, h = [int(v) for v in str(p["rect"]).split(",")]
        cells = [{"x": cx, "z": cz, "top": self.terrain.get((cx, cz), "Soil"), "temp": self.temp.get((cx, cz))}
                 for cx in range(x, x + w) for cz in range(z, z + h)]
        return {"success": True, "cellsScanned": len(cells), "cellsMatchingFilter": len(cells), "returned": len(cells),
                "truncated": False, "cells": cells}

    def t_rimworld_get_cell_info(self, p):
        xz = (p["x"], p["z"])
        walk = self.terrain.get(xz, "Soil") != "LavaDeep" or bool(self.temp.get(xz))
        return {"success": True, "cell": {"walkable": walk, "things": []}}

    # ------------------------------------------------------------------------ pawns & things
    def t_jawa_set_plants(self, p):
        for op in str(p["ops"]).split(";"):
            name, rect = op.split(":")
            x, z, w, h = [int(v) for v in rect.split(",")]
            for cx in range(x, x + w):
                for cz in range(z, z + h):
                    self.things.setdefault((cx, cz), []).append(name)
        return {"success": True}

    def t_jawa_spawn_pawn(self, p):
        self.n_id += 1
        pid = "%s%d" % (p["kindDef"], self.n_id)
        fac = None if p.get("faction") == "none" else "Player"
        row = {"id": pid, "kindDef": p["kindDef"], "x": p["x"], "z": p["z"], "faction": fac, "dead": False,
               "awake": True, "awake_since": -1, "init": False, "hediffs": []}
        self.pawns.append(row)
        return {"success": True, "pawns": [{"id": pid}]}

    # ------------------------------------------------------------------ the dhoggur's swell (RM_ForgeDhoggurSwell.cs)
    def F(self, field):
        return float(self.settings[SET_FORGE][field])

    def dhog_on(self):
        return self.active("dhoggurSwellEnabled") or "dhoggur_off_ignored" in self.brk

    def dhog_update(self):
        now = self.ticks
        for pw in self.pawns:
            if pw["kindDef"] != V.DHOGGUR or pw.get("swell_end", -1) < 0 or "dhoggur_never_ends" in self.brk:
                continue
            if not self.dhog_on() or now >= pw["swell_end"]:
                end = min(now, pw["swell_end"]) if self.dhog_on() else now
                pw["swell_end"] = -1
                pw["cd_until"] = end + int(round(self.F("dhoggurCooldownDays") * 60000))
                pw["hediffs"] = [h for h in pw["hediffs"] if h != V.SWELL_HEDIFF]

    def t_jawa_damage(self, p):
        self.dhog_update()
        pw = next((q for q in self.pawns if q["id"] == p.get("thingId")), None)
        if pw is None:
            return {"success": False, "message": "no such thing"}
        by = p.get("instigatorId")
        inst = next((q for q in self.pawns if q["id"] == by), None) if by else None
        if by and inst is None:
            return {"success": False, "message": "No instigator with id '%s' on this map." % by}
        # live shape (MEASURED 2026-10-16): results[].totalDamageDealt; the fake's hide never deflects
        landed = {"success": True, "results": [{"id": pw["id"], "totalDamageDealt": float(p.get("amount") or 0),
                                                "instigatorId": by}]}
        if "dhoggur_instigator_dropped" in self.brk:
            landed["results"][0]["instigatorId"] = None
            inst = None
        if pw["kindDef"] != V.DHOGGUR:
            return landed
        src = "Pawn" if inst is not None else "Environment"
        if "dhoggur_source_misread" in self.brk:
            src = "Pawn"
        pw["last_src"] = src
        if "dhoggur_no_swell" in self.brk or not self.dhog_on():
            return landed
        env_ok = (self.S("dhoggurSwellEnvironmentTriggers") and "dhoggur_env_optin_ignored" not in self.brk) \
            or "dhoggur_env_swells" in self.brk
        if src == "Environment" and not env_ok:
            return landed
        if src == "Pawn" and "dhoggur_attack_ignored" in self.brk:
            return landed
        swollen = pw.get("swell_end", -1) >= 0
        rested = self.ticks >= pw.get("cd_until", 0) or "dhoggur_cooldown_ignored" in self.brk
        if (not swollen and rested) or (swollen and "dhoggur_refresh" in self.brk):
            pw["swell_end"] = self.ticks + int(round(self.F("dhoggurSwellHours") * 2500))
            if V.SWELL_HEDIFF not in pw["hediffs"]:
                pw["hediffs"].append(V.SWELL_HEDIFF)
        return landed

    def dhoggur_line(self):
        self.dhog_update()
        ds = [q for q in self.pawns if q["kindDef"] == V.DHOGGUR and not q.get("dead")]
        if not ds:
            return "no dhoggur on this map"
        pw = ds[-1]
        now = self.ticks
        sw = pw.get("swell_end", -1) >= 0
        k = self.F("dhoggurSwellScale") if sw and self.dhog_on() else 1.0
        if "dhoggur_scale_ignored" in self.brk and sw:
            k = 3.0
        size = 1.0 if "dhoggur_not_x3" in self.brk else k
        return ("dhoggur id=%s swollen=%s lastSource=%s hediff=%s ticksLeft=%d cooldownLeft=%d bodySize=%.3f healthScale=%.3f "
                "meleeFactor=%.3f fireSpit=%s manhunter=%s drawScale=%.3f swollenArt=False" % (
                    pw["id"], sw, pw.get("last_src", "none"), V.SWELL_HEDIFF in pw["hediffs"], max(0, pw["swell_end"] - now) if sw else 0,
                    0 if sw else max(0, pw.get("cd_until", 0) - now), 0.45 * size, 0.9 * size, k,
                    sw and "dhoggur_no_fire" not in self.brk,
                    sw and self.S("dhoggurSwellManhunts") and "dhoggur_not_angry" not in self.brk, k))

    def t_jawa_list_pawns(self, p):
        self.dhog_update()
        rows = []
        for q in self.pawns:
            if p.get("rect"):
                x, z, w, h = [int(v) for v in str(p["rect"]).split(",")]
                if not (x <= q["x"] < x + w and z <= q["z"] < z + h):
                    continue
            r = {"id": q["id"], "kindDef": q["kindDef"], "x": q["x"], "z": q["z"], "dead": q["dead"]}
            if p.get("includeHealth"):
                r["health"] = {"hediffs": [{"def": h} for h in q["hediffs"]]}
            rows.append(r)
        return {"success": True, "pawns": rows}

    def t_jawa_ordered_job(self, p):
        if p.get("jobDef") == "Harvest" and "harvest_noop" not in self.brk:
            d, rest = p["targetAId"].split("#", 1)
            cx, cz = [int(v) for v in rest.split("_")]
            if d in self.things.get((cx, cz), []):
                self.things[(cx, cz)].remove(d)
                self.things[(cx, cz)].append("RM_Floatstone")
        return {"success": True, "accepted": True, "nowRunningRequested": True}

    # ---------------------------------------------------------------------- creatures
    def flash_open(self, now):
        return self.flash[0] <= now < self.flash[1]

    def raining(self):
        c = self.cyc
        if not self.cond or c is None:
            return False
        return c.burst or (self.cycle_active() and c.phase == "Rain")

    def want_awake(self, pw, now):
        if "rain_not_waking" in self.brk and self.raining() and pw["kindDef"] == "RM_Julmox":
            return False
        if self.raining():
            return True
        if pw["kindDef"] in ("RM_Julmox", "RM_Dhuvvox") and self.flash_open(now) and "julmox_seals_flash" not in self.brk:
            return True
        if (pw["kindDef"] == "RM_Dhokkur" and "dhokkur_stays_awake_dry" in self.brk and self.cyc is not None
                and self.cyc.phase == "Growth"):
            return True
        return False

    def run_end(self, pw):
        now = self.ticks
        if self.flash_open(now):
            return self.flash[1]
        c = self.cyc
        if c is not None and self.cycle_active() and c.phase == "Rain":
            return c.end
        return -1

    def clock_on(self, pw):
        return pw["kindDef"] == "RM_Dhuvvox" and (self.active("dhuvvoxClockEnabled") or "clock_off_ignored" in self.brk)

    def dorm_check(self, pw, now):
        enabled = True if "dormancy_off_ignored" in self.brk else self.active("cycleDormancyEnabled")
        want = (not enabled) or self.want_awake(pw, now)
        if "never_seal" in self.brk:
            return
        if not pw["awake"]:
            if want:
                pw["awake"] = True
                pw["awake_since"] = now
            return
        first = not pw["init"]
        pw["init"] = True
        if pw["awake_since"] < 0:
            pw["awake_since"] = now
        # the dhuvvox slowing hediff (UpdateSlowing)
        if pw["kindDef"] == "RM_Dhuvvox":
            want_slow = False
            if self.clock_on(pw) and want:
                end = self.run_end(pw)
                left = end - now
                want_slow = end > 0 and 0 < left <= SLOW_LEFT
            has = "RM_DhuvvoxRunSlowing" in pw["hediffs"]
            if want_slow and not has:
                pw["hediffs"].append("RM_DhuvvoxRunSlowing")
            elif not want_slow and has:
                pw["hediffs"].remove("RM_DhuvvoxRunSlowing")
        if want:
            return
        if not first and now - pw["awake_since"] < MIN_AWAKE:
            return
        pw["awake"] = False
        pw["awake_since"] = -1

    def t_jawa_inspect_string(self, p):
        rows = []
        for tid in str(p.get("thingIds") or "").split(","):
            pw = next((q for q in self.pawns if q["id"] == tid), None)
            if pw is None:
                continue
            lines = []
            shown = self.active("cycleDormancyEnabled") or "dormancy_off_ignored" in self.brk
            if shown and not pw["awake"]:
                lines.append("Sealed, waiting out the dry.")
            elif pw["kindDef"] == "RM_Dhuvvox" and self.clock_on(pw) and "no_clock_text" not in self.brk:
                end = self.run_end(pw)
                left = end - self.ticks
                if end >= 0 and left > 0:
                    lines.append("Run ends in %d ticks, then it curls back into its nodule." % left)
                    if left <= SLOW_LEFT:
                        lines.append("Slowing.")
            rows.append({"id": tid, "defName": pw["kindDef"], "inspect": lines, "error": None})
        return {"success": True, "things": rows}

    # ---------------------------------------------------------------------- settings
    def t_jawa_mod_settings_field(self, p):
        store = self.settings.get(p.get("typeName"))
        if store is None:
            return {"success": False, "message": "no such type"}
        a = p.get("action")
        if a == "list":
            return {"success": True, "fields": [{"name": k, "value": v} for k, v in store.items()]}
        f = p.get("field")
        if f not in store:
            return {"success": False, "message": "no field"}
        if a == "set":
            store[f] = str(p.get("value"))
        return {"success": True, "value": store[f]}

    def t_rimworld_open_mod_settings(self, p):
        return {"success": True}

    def t_jawa_window_list_close(self, p):
        return {"success": True}

    # ---------------------------------------------------------------------------- defs
    def t_jawa_get_defs(self, p):
        rows, nf = [], []
        want = [f for f in (p.get("fields") or "").split(",") if f]
        specs = [s for s in str(p.get("defs") or "").split(";") if s]
        for spec in specs:
            typ, name = spec.split("/", 1)
            pkg = self.known.get((typ, name))
            if pkg is None and (typ, name) == ("BiomeDef", V.BIOME):
                pkg = "mandrake.rm.biomes"
            if pkg is None:
                rows.append({"requested": spec, "found": False, "defName": name})
                nf.append(spec)
                continue
            rows.append({"requested": spec, "found": True, "defName": name, "defType": typ, "packageId": pkg,
                         "fields": self._fields(typ, name, want)})
        return {"success": True, "requested": len(specs), "foundCount": len(specs) - len(nf), "notFound": nf,
                "defs": rows}

    def _fields(self, typ, name, want):
        f = {}
        if typ == "TerrainDef":
            f = {"temporary": not (name == "RM_PumiceRubble" and "terrain_not_temporary" in self.brk), "walkable": True}
        elif name in V.DORMANT_NATIVES:
            comps = [{"Class": "CompProperties_CanBeDormant", "startsDormant": True,
                      "jobDormancy": "no_jobdormancy" not in self.brk}]
            if "no_forge_comp" not in self.brk:
                comps.append({"Class": "RimMandrake.TheForge.CompProperties_ForgeCycleDormancy", "awakeDuringRain": True})
            f = {"comps": comps}
        elif name in V.FLYERS:
            sb = [{"stat": "MaxFlightTime", "value": 0.0 if "flyer_no_stat" in self.brk else 15.0},
                  {"stat": "MoveSpeed", "value": 4.0}]   # a positive neighbour stat must not carry a zero flight stat (GPT review)
            f = {"statBases": sb}
        elif name == "RM_Floatstone":
            f = {"generateCommonality": 1.0 if "floatstone_generated" in self.brk else 0.0, "tradeability": "All"}
        elif name in V.SPUNSTONE_PARTS:
            f = {"researchPrerequisites": ["BasicGravtech"] if ("parts_need_research" in self.brk and name == "RM_SpunstoneHull")
                 else []}
        elif typ == "BiomeDef":
            f = {"biomeMapConditions": [] if "no_map_condition" in self.brk else [V.COND],
                 "modExtensions": [{"Class": "RM_TheForgeBiomeRanges"}] + ([] if "no_heat_ext" in self.brk else
                                                                          [{"Class": "RM_AirHeatExtension", "condition": "RM_ForgeAirHeat"}])
                                  + ([{"Class": "RM_SunHeatExtension", "heatKind": "ambient"}] if "sun_number" in self.brk else []),
                 "terrainPatchMakers": [{"thresholds": [{"terrain": "CooledLava"}] + ([] if "no_lava_patch" in self.brk
                                                                                    else [{"terrain": "LavaDeep"}])}]}
        return dict((k, v) for k, v in f.items() if not want or k in want)

    def t_jawa_biome_probe(self, p):
        def live(roster, drop=None, zero=None):
            out = []
            for n, (c, req) in sorted(roster.items()):
                if req and req not in V.ACTIVE_ON_TIER:
                    continue
                if n == drop:
                    continue
                out.append({"defName": n, "commonality": 0.0 if n == zero else c})
            return out
        animals = live(V.BIOME_ANIMALS, zero="RM_Julmox" if "roster_zero" in self.brk else None)
        plants = live(V.BIOME_PLANTS, drop="RM_FireLavender" if "plant_row_missing" in self.brk else None)
        find = []
        for f in [f for f in str(p.get("find") or "").split(",") if f]:
            spawning = f in [a["defName"] for a in animals]
            find.append({"defName": f, "state": "spawning" if spawning else "absent"})
        return {"success": True, "biomes": [{
            "defName": p.get("biomes"),
            "animalDensity": 0.0 if "zero_density" in self.brk else V.BIOME_SCALARS.get("animalDensity"),
            "plantDensity": V.BIOME_SCALARS.get("plantDensity"),
            "wildAnimalCount": len(animals), "animalsListed": len(animals), "animals": animals,
            "wildPlantCount": len(plants), "plantsListed": len(plants), "plants": plants,
            "findResults": find}]}


SET_FORGE = V.SETTINGS


def _s(v):
    return str(v)


LAST_GAME = None


def run(brk=(), log_lines=()):
    fd, path = tempfile.mkstemp(suffix=".log")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("Bridge token: x\n" + "\n".join(log_lines) + "\n")
    saved = getattr(game_paths, "PLAYER_LOG", None)
    game_paths.PLAYER_LOG = path
    saved_mesh = dict(V.PLANT_MESH)
    if "bad_mesh" in brk:
        V.PLANT_MESH["RM_CinderCrust"] = "6"
    V._ACTIONS.clear()
    try:
        global LAST_GAME
        game = LAST_GAME = FGame(brk)
        s = FastSession(transport=MockTransport(game), strict=False)
        with s:
            res = runner.run_suite(V.suite, s, anchor=(75, 75), mod=None)
    finally:
        game_paths.PLAYER_LOG = saved
        V.PLANT_MESH.clear()
        V.PLANT_MESH.update(saved_mesh)
        os.unlink(path)
    out = {}
    for ch in res["chains"]:
        for c in ch["components"]:
            out["%s.%s" % (ch["name"], c["name"])] = (c["verdict"], c.get("detail") or "")
    return out


def reds(result):
    return sorted(k for k, (v, _) in result.items() if v == "FAIL")


def unmeasured(result):
    return sorted(k for k, (v, _) in result.items() if v == "UNMEASURED")


def main():
    # -- the instrument itself ------------------------------------------------------------------
    check("source parse is clean", not V._ERRORS, V._ERRORS)
    for group, _, names, floor in V.GROUPS:
        check("floor met: %s (%d >= %d)" % (group, len(names), floor), len(names) >= floor)
    check("seven phases derived from the enum", V.PHASES == ["StillHeat", "GasWash", "Rain", "Freeze", "Growth",
                                                             "Cracks", "Melt"], V.PHASES)
    check("44 settings fields derived from the C# (switch-offs of 2026-12-22 -9; ummisk +2, 2026-10-20; keelwork -2, 2026-10-23; sky pasture wander +2, 2026-11-03; column haze -1, 2026-11-21; air heat +2, 2026-11-26)", len(V.SETTINGS_DEFAULTS) == 44, sorted(V.SETTINGS_DEFAULTS))
    check("every wired toggle is a real settings field", set(V.WIRED) <= set(V.SETTINGS_DEFAULTS),
          sorted(set(V.WIRED) - set(V.SETTINGS_DEFAULTS)))
    check("the five scaffolding fields are exactly the unwired remainder", len(V.SCAFFOLDING) == 5, V.SCAFFOLDING)
    check("every phase has a cue text", sorted(V.CUE_TEXT) == sorted(V.PHASES), sorted(V.CUE_TEXT))
    cs = open(os.path.join(HERE, "Source", "RM_GameCondition_ForgeCycle.cs"), encoding="utf-8").read()
    check("every report token is printed by DebugStateReport",
          all(("%s=" % k) in cs.replace('" ', "").replace('"', "") or ("%s=" % k) in cs for k in V.REPORT_TOKENS),
          [k for k in V.REPORT_TOKENS if ("%s=" % k) not in cs])
    check("the debug action category is RMTheForge",
          'private const string CAT = "RMTheForge"' in open(os.path.join(HERE, "Source", "RM_ForgeCycleDebugActions.cs"),
                                                              encoding="utf-8").read())
    for lab in ("Forge cycle: report state", "Forge cycle: advance one phase", 
                "Forge plumes: report", "Forge plumes: spawn a front", "Forge sky: report", "Forge sky: spawn a pasture test flock",
                "Forge sky: remove the pasture test flock",
                "Dhoggur swell: report"):
        check("debug action label exists in the C#: %s" % lab,
              lab in open(os.path.join(HERE, "Source", "RM_ForgeCycleDebugActions.cs"), encoding="utf-8").read())
    check("the letter labels are in the C#", all(
        ('"%s"' % v) in cs for v in V.LETTERS.values()), [v for v in V.LETTERS.values() if ('"%s"' % v) not in cs])
    decl = V.suite.components_declared()
    check("the Mod Settings toggle floor is met (%d toggles)" % len(V.suite.toggles),
          set(V.suite.toggles) <= set(c["toggle"] for c in decl if c["toggle"]),
          sorted(set(V.suite.toggles) - set(c["toggle"] for c in decl if c["toggle"])))

    # Regression: the offline declaration probe (t.session is None) must walk every chain cleanly with no harness
    # TypeError (e.g. _inspect joining None pawn ids from _spawn_wild).
    from suite import _DeclarationProbe, TestContext as _TestContext
    probe = _DeclarationProbe()
    probe_bad = []
    for ch_name, ch_fn in V.suite.chains:
        probe.upstream_failed = False
        probe.latch_kind = None
        probe.latched_by = None
        ch_fn(probe)
        for c in probe.components:
            if c.verdict != "PASS":
                probe_bad.append("%s.%s: %s (%s)" % (ch_name, c.name, c.verdict, c.detail))
        probe.components = []
    check("offline declaration probe walks every chain cleanly (no harness error)", not probe_bad, probe_bad[:5])

    # Regression: upstream failures in dormancy (partial spawn in fresh_natives_seal) and dhoggur_swell (_reset_pad
    # failure before yx/yz are bound) must not raise KeyError/TypeError/UnboundLocalError in downstream components.
    class _SpyCtx(_TestContext):
        def __init__(self, session, anchor=(75, 75)):
            super(_SpyCtx, self).__init__(session, anchor=anchor)
            self.leaked = []

        def component(self, name, **kw):
            inner = super(_SpyCtx, self).component(name, **kw)
            spy = self

            class _Wrap(object):
                def __enter__(self):
                    return inner.__enter__()

                def __exit__(self, exc_type, exc, tb):
                    if exc_type is not None and spy.upstream_failed and issubclass(
                            exc_type, (TypeError, KeyError, UnboundLocalError)):
                        spy.leaked.append("%s: %s: %s" % (name, exc_type.__name__, exc))
                    return inner.__exit__(exc_type, exc, tb)
            return _Wrap()

    dorm_fn = dict(V.suite.chains)["dormancy"]
    g_dorm = FGame()
    orig_spawn = g_dorm.t_jawa_spawn_pawn
    spawn_n = [0]

    def fail_fourth_spawn(p):
        spawn_n[0] += 1
        if spawn_n[0] == 4:
            return {"success": False, "message": "injected spawn failure in fresh_natives_seal"}
        return orig_spawn(p)
    g_dorm.t_jawa_spawn_pawn = fail_fourth_spawn
    V._ACTIONS.clear()
    with FastSession(transport=MockTransport(g_dorm), strict=False) as s_dorm:
        ctx_dorm = _SpyCtx(s_dorm)
        dorm_fn(ctx_dorm)
    check("dormancy downstream components raise no KeyError/TypeError after partial fresh_natives_seal failure",
          not ctx_dorm.leaked, ctx_dorm.leaked)

    dhog_fn = dict(V.suite.chains)["dhoggur_swell"]
    g_dhog = FGame()
    g_dhog.temp[(105, 105)] = "RM_BasaltShingle"   # forces _reset_pad precondition FAIL inside site_ready_dhoggur
    V._ACTIONS.clear()
    with FastSession(transport=MockTransport(g_dhog), strict=False) as s_dhog:
        ctx_dhog = _SpyCtx(s_dhog)
        dhog_fn(ctx_dhog)
    check("dhoggur_swell downstream components raise no UnboundLocalError after _reset_pad failure",
          not ctx_dhog.leaked, ctx_dhog.leaked)

    # -- healthy world: every component passes --------------------------------------------------
    healthy = run()
    check("healthy: %d components all PASS" % len(healthy),
          healthy and all(v == "PASS" for v, _ in healthy.values()),
          {k: v for k, v in healthy.items() if v[0] != "PASS"})

    # -- each break turns its own component red -------------------------------------------------
    W = "cycle_walk."
    A = "cycle_arms."
    cases = [
        ("missing_def", {"defs_resolve.defs_resolve_items"}),
        ("donor_shadow", {"defs_resolve.defs_resolve_plants"}),
        ("bad_mesh", {"defs_resolve.plants_mesh_count_is_perfect_square"}),
        ("terrain_not_temporary", {"defs_resolve.cycle_terrains_are_temporary"}),
        ("no_scald_def", {"defs_resolve.scald_damage_def_resolves"}),
        ("no_jobdormancy", {"def_wiring.native_dormancy_comps_wired"}),
        ("no_forge_comp", {"def_wiring.native_dormancy_comps_wired"}),
        ("flyer_no_stat", {"def_wiring.flyers_carry_flight_stat"}),
        ("floatstone_generated", {"def_wiring.floatstone_only_from_gardens"}),
        ("parts_need_research", {"def_wiring.spunstone_parts_need_no_research"}),
        ("zero_density", {"biome_wiring.biome_densities_live"}),
        ("roster_zero", {"biome_wiring.wild_animals_wired"}),
        ("plant_row_missing", {"biome_wiring.wild_plants_wired"}),
        ("no_map_condition", {"biome_wiring.biome_map_condition_is_forge_pulse"}),
        ("no_heat_ext", {"biome_wiring.biome_declares_ambient_heat"}),
        ("sun_number", {"biome_wiring.biome_declares_ambient_heat"}),
        ("no_lava_patch", {"biome_wiring.biome_lava_patchmakers"}),
        ("settings_drift", {"settings.settings_at_shipped_defaults"}),
        ("no_gas", {W + "gas_wash_ignites"}),
        ("no_flood", {W + "rain_forces_boiling_weather_and_floods"}),
        ("rain_wrong_weather", {W + "rain_forces_boiling_weather_and_floods"}),
        ("swarm_never_erupts", {W + "rain_erupts_dhuvvox_swarm"}),   # the chain stops at the first red
        ("swarm_never_reseals", {W + "rain_end_reseals_swarm_with_signs"}),
        ("freeze_partial", {W + "freeze_crusts_lava", A + "bloom_off_no_gardens"}),   # both read the crust count
        ("lava_touched", {W + "freeze_crusts_lava", A + "bloom_off_no_gardens"}),
        ("no_gardens", {W + "growth_blooms_floatstone"}),
        ("garden_vanish", {W + "cracks_drift_gardens_and_glow"}),
        # a leaked crust also reddens every later chain's site setup: the precondition names the cause
        ("melt_keeps_crust", {W + "melt_restores_lava_and_counts_losses", A + "site_ready_arms", "plume_fronts.site_ready_plume",
                              "still_heat_hiss.site_ready_hiss", "voices.site_ready_voices",
                              "dormancy.site_ready_dormancy", "floatstone_harvest.site_ready_harvest",
                              "dhoggur_swell.site_ready_dhoggur"}),
        ("melt_silent", {W + "melt_restores_lava_and_counts_losses"}),
        ("no_letters", {W + "telegraph_letters_sent", "still_heat_hiss.hiss_letter_sent_before_gas_wash"}),
        ("gas_off_ignored", {A + "gas_wash_off_no_ignitions"}),
        ("flood_off_ignored", {A + "flooding_off_no_floods"}),
        ("freeze_off_ignored", {A + "freeze_off_closes_cycle_early"}),
        ("bloom_off_ignored", {A + "bloom_off_no_gardens"}),
        ("melt_gentle_ignored", {A + "melt_gentle_spares_pawn_and_items"}),
        ("telegraph_off_ignored", {A + "telegraph_off_sends_no_letters"}),
        ("gate_pulse_ignored", {A + "cycle_gate_off_pulse_toggle_never_starts"}),
        ("gate_grand_ignored", {A + "cycle_gate_off_grand_cycle_toggle_never_starts", A + "cycle_off_melts_back_gently"}),
        ("no_hiss", {"still_heat_hiss.hiss_letter_sent_before_gas_wash"}),
        ("hiss_ignores_gas_toggle", {"still_heat_hiss.hiss_not_sent_with_gas_wash_off"}),
        ("never_seal", {"dormancy.natives_seal_in_still_heat", "dormancy.fresh_natives_seal"}),
        ("dormancy_off_ignored", {"dormancy.dormancy_off_clears_sealed_line"}),
        ("rain_not_waking", {"dormancy.rain_wakes_all_natives"}),
        ("no_clock_text", {"dormancy.dhuvvox_clock_shows_countdown_and_slows"}),
        ("clock_off_ignored", {"dormancy.clock_off_removes_slowing"}),
        ("dhokkur_stays_awake_dry", {"dormancy.dry_growth_seals_dhokkur_only"}),
        ("julmox_seals_flash", {"dormancy.dry_growth_seals_dhokkur_only"}),
        ("voices_off_ignored", {"voices.voices_off_no_cue"}),
        ("no_cue", {"voices.visual_cue_message_names_phase"}),
        ("harvest_noop", {"floatstone_harvest.floatstone_garden_yields_floatstone"}),
        ("plume_off_ignored", {"plume_fronts.fronts_off_clears_fronts"}),
        ("soak_off_ignored", {"plume_fronts.soak_off_adds_no_puddles"}),
        ("no_soak", {"plume_fronts.plume_soaks_ground"}),
        ("dhoggur_no_swell", {"dhoggur_swell.provoked_dhoggur_swells_x3"}),
        ("dhoggur_not_x3", {"dhoggur_swell.provoked_dhoggur_swells_x3"}),
        ("dhoggur_no_fire", {"dhoggur_swell.swollen_dhoggur_spits_fire"}),
        ("dhoggur_not_angry", {"dhoggur_swell.swollen_wild_dhoggur_is_manhunter"}),
        ("dhoggur_scale_ignored", {"dhoggur_swell.scale_setting_is_read_live"}),
        ("dhoggur_refresh", {"dhoggur_swell.second_hit_does_not_refresh"}),
        ("dhoggur_never_ends", {"dhoggur_swell.swell_reverts_after_a_third_of_a_day"}),
        ("dhoggur_cooldown_ignored", {"dhoggur_swell.cooldown_blocks_a_new_swell"}),
        ("dhoggur_off_ignored", {"dhoggur_swell.switched_off_it_shrinks_at_once"}),
        # card 2026-10-16 "Only attacks and your colonists": the source filter
        ("dhoggur_env_swells", {"dhoggur_swell.rain_scald_does_not_swell"}),
        ("dhoggur_attack_ignored", {"dhoggur_swell.provoked_dhoggur_swells_x3"}),
        ("dhoggur_source_misread", {"dhoggur_swell.rain_scald_does_not_swell"}),
        ("dhoggur_env_optin_ignored", {"dhoggur_swell.environment_opt_in_swells"}),
        # FORGE_SKY_PASTURES_1 stage 5: a pasture wander that never runs leaves the flock out on the ash
        ("pasture_unwired", {"sky_pastures.sky_live_flock_reaches_columns"}),
    ]
    for brk in ((), ("pasture_unwired",), ("flock_report_lost",)):   # green, red and UNMEASURED all leave the map as found
        run(brk)
        check("the sky flock is removed after its bar (%s)" % (brk or "green"),
              getattr(LAST_GAME, "sky_flock_removed", 0) == 1 and getattr(LAST_GAME, "sky_flock", None) is None)
    for brk, want in cases:
        got = reds(run((brk,)))
        check("break %-26s reddens exactly %s" % (brk, sorted(want)), set(got) == want, "got %s" % got)

    # source-claim components must be able to fail: strip the wiring from the text they read and each must go red
    real = V._read_cs
    try:
        V._read_cs = lambda n: real(n).replace("GasType.BlindSmoke", "X").replace("RM_CompVaporDrifter", "X") \
            .replace("NoteCrusted(c)", "X") if n != "RM_TheForgeMod.cs" else real(n)
        bad = reds(run())
    finally:
        V._read_cs = real
    check("stripped plume source reddens the three source components",
          set(bad) == {"plume_fronts.plume_source_launches_from_new_crust",
                       "plume_fronts.plume_source_obscures_with_blind_smoke",
                       "plume_fronts.plume_source_exempts_vapour_adapted"}, bad)

    real = V._read_cs
    try:
        V._read_cs = lambda n: real(n).replace("spunstoneHullEnabled", "X") if n == "RM_ForgeSpunstoneParts.cs" else real(n)
        bad = reds(run())
    finally:
        V._read_cs = real
    check("stripped spunstone-hull gate reddens only the hull gate component",
          set(bad) == {"keelwork.spunstone_hull_gate_keyed_on_toggle"}, bad)

    real_t = V._read_text
    try:
        V._read_text = lambda r: real_t(r).replace("<li>RM_SpunstoneWeave</li>", "") if r.endswith("RM_TheForgeItems.xml") else real_t(r)
        bad = reds(run())
    finally:
        V._read_text = real_t
    check("floatstone without the weave category reddens the same component",
          set(bad) == {"keelwork.spunstone_parts_source_floatstone_only_and_gated"}, bad)

    real = V._read_cs
    try:
        V._read_cs = lambda n: real(n).replace("PostPostApplyDamage", "X") if n == "RM_ForgeDhoggurSwell.cs" else real(n)
        bad = reds(run())
    finally:
        V._read_cs = real
    check("stripped dhoggur damage trigger reddens only the source wiring component",
          set(bad) == {"dhoggur_swell.dhoggur_source_wiring"}, bad)

    # FORGE_SKY_PASTURES_1 clause 3, "no permanent overlay": each way the outline could outlive its selection must
    # redden only the highlight component (the blind checker's mutant first: the deselect branch draws, not clears)
    clear_blk = "                if (highlight.Count > 0)\n                {\n                    highlight.Clear();\n                }\n                return;"
    draw_call = "GenDraw.DrawFieldEdges(highlight, new Color(0.98f, 0.86f, 0.45f, 0.9f));"
    hl_mutants = [
        ("deselect draws instead of clearing", lambda c: c.replace(clear_blk, clear_blk.replace("highlight.Clear();", draw_call), 1)),
        ("deselect keeps the cells", lambda c: c.replace(clear_blk, clear_blk.replace("highlight.Clear();", ";"), 1)),
        ("deselect falls through to the draw", lambda c: c.replace(clear_blk, clear_blk.replace("return;", ""), 1)),
        ("outline drawn every frame from OnGUI", lambda c: c.replace("public override void MapComponentUpdate()",
            "public override void MapComponentOnGUI() { " + draw_call + " }\n        public override void MapComponentUpdate()", 1)),
        ("a cached selection outlives the deselect (GPT review)", lambda c: c.replace(
            "Pawn sel = Find.Selector.SingleSelectedThing as Pawn;", "Pawn sel = highlightFor ?? Find.Selector.SingleSelectedThing as Pawn;", 1)),
        ("the drifter is read from the cached pawn", lambda c: c.replace(
            "sel.TryGetComp<RM_CompVaporDrifter>();", "sel.TryGetComp<RM_CompVaporDrifter>();\n            if (d == null && highlightFor != null) d = highlightFor.TryGetComp<RM_CompVaporDrifter>();", 1)),
        ("switching drifters keeps the old outline (GPT review)", lambda c: c.replace(
            "sel != highlightFor || Time.frameCount", "sel != highlightFor && Time.frameCount", 1)),
        ("the toggle/off-map branch falls through to the draw (GPT review)", lambda c: c.replace(
            "                || Find.Selector == null)\n            {\n                return;", "                || Find.Selector == null)\n            {\n                ;", 1)),
        ("the highlight toggle polarity flipped (GPT review)", lambda c: c.replace(
            "if (!RM_TheForgeSettings.Active(RM_TheForgeSettings.skyColumnHighlightEnabled)",
            "if (RM_TheForgeSettings.Active(RM_TheForgeSettings.skyColumnHighlightEnabled)", 1)),
        ("outline drawn before the selection check", lambda c: c.replace("            Pawn sel = Find.Selector.SingleSelectedThing as Pawn;",
            "            " + draw_call + "\n            Pawn sel = Find.Selector.SingleSelectedThing as Pawn;", 1)),
    ]
    real = V._read_cs
    sky_src = real("RM_ForgeSkyPastures.cs")
    for label, mut in hl_mutants:
        mutated = mut(sky_src)
        check("highlight mutant applies to the source (%s)" % label, mutated != sky_src)
        try:
            V._read_cs = lambda n, m=mutated: m if n == "RM_ForgeSkyPastures.cs" else real(n)
            bad = reds(run())
        finally:
            V._read_cs = real
        check("highlight mutant (%s) reddens only the selection-only component" % label,
              set(bad) == {"sky_pastures.sky_source_highlight_is_selection_only"}, bad)

    # The pale mask is removed on every map, and the spirals read conditions, never the biome (owner, 2026-11-21: "it's the
    # constant pale region-selection-looking mask I object to"; a mechanic reads physical conditions, never the biome).
    # Each mutant puts back one piece of the old code; it reddens only the component that names that piece.
    spiral_gate = "if (!RM_SkyKernel.AshSpiralsShow(RM_TheForgeSettings.Active(RM_TheForgeSettings.skyAshSpiralsEnabled), columnCells.Count)"
    haze_layer = ("\n    public class SectionLayer_RM_SkyColumns : SectionLayer\n    {\n"
                  "        public SectionLayer_RM_SkyColumns(Section section) : base(section) { }\n    }\n")
    gate_mutants = [
        ("the haze layer is back (d07e03a938's SectionLayer_RM_SkyColumns)",
         lambda m: m.replace("    public class AshMote", haze_layer + "    public class AshMote", 1), None,
         "sky_pastures.sky_source_draws_no_column_haze"),
        ("the haze setting is back", None,
         lambda m: m.replace("public static bool skyAshSpiralsEnabled = true;",
                             "public static bool skyColumnGridEnabled = true;\n        public static bool skyAshSpiralsEnabled = true;", 1),
         "sky_pastures.sky_source_draws_no_column_haze"),
        ("spirals on a Forge map only (d07e03a938's biome gate)",
         lambda m: m.replace(spiral_gate, "if (!RM_SkyKernel.ColumnVisualsShow(RM_TheForgeSettings.Active("
                             "RM_TheForgeSettings.skyAshSpiralsEnabled), map.Biome?.defName)", 1), None,
         "sky_pastures.sky_source_spirals_are_cosmetic_flecks"),
        ("spirals gated by the setting alone, the column count unread",
         lambda m: m.replace(spiral_gate, "if (!RM_TheForgeSettings.Active(RM_TheForgeSettings.skyAshSpiralsEnabled)", 1), None,
         "sky_pastures.sky_source_spirals_are_cosmetic_flecks"),
    ]
    mod_src = real("RM_TheForgeMod.cs")
    for label, sky_mut, mod_mut, comp in gate_mutants:
        msky = sky_mut(sky_src) if sky_mut else sky_src
        mmod = mod_mut(mod_src) if mod_mut else mod_src
        check("gate mutant applies to the source (%s)" % label, msky != sky_src or mmod != mod_src)
        try:
            V._read_cs = lambda n, a=msky, b=mmod: a if n == "RM_ForgeSkyPastures.cs" else (b if n == "RM_TheForgeMod.cs" else real(n))
            bad = reds(run())
        finally:
            V._read_cs = real
        check("gate mutant (%s) reddens only %s" % (label, comp), set(bad) == {comp}, bad)
    # a MapMeshFlagDef planted in a Defs file (the overlay's dirty flag) reddens only the no-haze component
    rt0 = V._read_text
    try:
        V._read_text = lambda r: rt0(r).replace("</Defs>", "<MapMeshFlagDef><defName>RM_SkyColumns</defName></MapMeshFlagDef></Defs>", 1) \
            if r.endswith("RM_TheForgeNatives.xml") else rt0(r)
        bad = reds(run())
    finally:
        V._read_text = rt0
    check("gate mutant (a MapMeshFlagDef is back) reddens only the no-haze component",
          set(bad) == {"sky_pastures.sky_source_draws_no_column_haze"}, bad)

    # stage 5b homing (LIVE 2026-11-04: the PreWander insert alone lost to vanilla's sleep/eat nodes): losing the PreMain
    # homing, or deciding it outside the fuzzed kernel, reddens only the wiring component
    rt = V._read_text
    tree_rel = os.path.join("Defs", "ThinkTreeDefs", "RM_ThinkTree_ForgeSkyPasture.xml")
    try:
        V._read_text = lambda r: rt(r).replace("<insertTag>Animal_PreMain</insertTag>", "<insertTag>Animal_PreWander</insertTag>") \
            if r == tree_rel else rt(r)
        bad = reds(run())
    finally:
        V._read_text = rt
    check("homing moved behind the need nodes reddens only the pasture wiring component",
          set(bad) == {"sky_pastures.sky_source_pasture_wander_is_wired"}, bad)
    real_tree = rt(tree_rel)
    tree_muts = [
        ("homing and wander insert tags swapped (GPT review)", real_tree.replace("Animal_PreMain", "@@").replace(
            "<insertTag>Animal_PreWander</insertTag>", "<insertTag>Animal_PreMain</insertTag>").replace("@@", "Animal_PreWander")),
        ("homing node commented out (GPT review)", real_tree.replace(
            '<li Class="RimMandrake.TheForge.RM_JobGiver_SkyPastureHoming" />', '<!-- <li Class="RimMandrake.TheForge.RM_JobGiver_SkyPastureHoming" /> -->')),
    ]
    for label, mt in tree_muts:
        check("homing tree mutant applies (%s)" % label, mt != real_tree)
        try:
            V._read_text = lambda r, m=mt: m if r == tree_rel else rt(r)
            bad = reds(run())
        finally:
            V._read_text = rt
        check("homing tree mutant (%s) reddens only the pasture wiring component" % label,
              set(bad) == {"sky_pastures.sky_source_pasture_wander_is_wired"}, bad)
    guard = "if (!RM_SkyKernel.HomingWanted(true, atHome, root.IsValid, hungry, tired))"
    src_muts = [
        ("homing decided outside the kernel", sky_src.replace(guard, "if (atHome)", 1)),
        ("homing guard polarity flipped (GPT review)", sky_src.replace(guard, guard.replace("(!", "(", 1), 1)),
    ]
    for label, homing_mut in src_muts:
        check("homing source mutant applies (%s)" % label, homing_mut != sky_src)
        try:
            V._read_cs = lambda n, m=homing_mut: m if n == "RM_ForgeSkyPastures.cs" else real(n)
            bad = reds(run())
        finally:
            V._read_cs = real
        check("homing source mutant (%s) reddens only the pasture wiring component" % label,
              set(bad) == {"sky_pastures.sky_source_pasture_wander_is_wired"}, bad)
    check("the flock job census survives the token parse",
          V._tokens("skyFlockHome=3 skyFlockJobs=GotoWander:4,LayDown:2 x=1").get("skyFlockJobs") == "GotoWander:4,LayDown:2")

    # breaks whose effect is a broken instrument or a harness limit read UNMEASURED, never a pass and never a red
    dropped = run(("dhoggur_instigator_dropped",))
    check("break dhoggur_instigator_dropped (companion without instigatorId): the provoked arm is UNMEASURED, no red",
          dropped["dhoggur_swell.provoked_dhoggur_swells_x3"][0] == "UNMEASURED" and not reds(dropped), reds(dropped))
    un = unmeasured(run(("log_cap",)))
    check("break log_cap: every debug-action component is UNMEASURED, none PASS",
          "cycle_walk.cycle_starts_in_still_heat" in un and not reds(run(("log_cap",))), un[:6])

    # the log chain: an error line naming our content fails it; an unrelated game-wide error does not
    for line, label in (("Config error in RM_Dhokkur: lifeStages count mismatch", "a config error naming RM_Dhokkur"),
                        ("RM_CinderCrust must have plant.MaxMeshCount that is a perfect square.", "the mesh-count error"),
                        ("Could not resolve cross-reference to RimWorld.DamageDef named RM_Scald (RM_ForgePulse)",
                         "a dangling cross-reference naming RM_ForgePulse")):
        bad = run(log_lines=[line])
        check("break log: %s reddens only the log component" % label,
              reds(bad) == ["log_clean.player_log_names_no_forge_error"], reds(bad))
    other = run(log_lines=["Config error in SomeOtherMod_Thing: unrelated"])
    check("an error naming only another mod does not", not reds(other), reds(other))
    capped = run(log_lines=["Reached max messages limit. Stopping logging to avoid spam."])
    check("a log that hit RimWorld's message cap reads UNMEASURED, not PASS",
          capped["log_clean.player_log_names_no_forge_error"][0] == "UNMEASURED", capped["log_clean.player_log_names_no_forge_error"])

    # live_proof.py A2 reads the JobGiver from the DEPLOYED tree (get_defs cannot see a ThinkTreeDef's node types; LIVE
    # 2026-11-04 its token check read FAIL on a correct tree). The real repo tree passes; each mutant goes red.
    import importlib.util
    import tempfile
    spec = importlib.util.spec_from_file_location("forge_live_proof", os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_proof.py"))
    lp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lp)
    real = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Defs", "ThinkTreeDefs", "RM_ThinkTree_ForgeSkyPasture.xml")).read()
    about = '<?xml version="1.0"?><ModMetaData><packageId>Mandrake.RM.Biomes</packageId></ModMetaData>'

    def tree_case(files, pid=about):
        with tempfile.TemporaryDirectory() as mods:
            for mod, rel, text in files:
                os.makedirs(os.path.join(mods, mod, "About"), exist_ok=True)
                with open(os.path.join(mods, mod, "About", "About.xml"), "w") as f:
                    f.write(pid if mod == "RimMandrake.Biomes" else '<ModMetaData><packageId>other.mod</packageId></ModMetaData>')
                if rel:
                    path = os.path.join(mods, mod, rel)
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "w") as f:
                        f.write(text)
            return lp.deployed_tree_problems(lp.mod_folder(mods, lp.TREE_PACKAGE))
    at = "Biomes/TheForge/Defs/ThinkTreeDefs/RM_ThinkTree_ForgeSkyPasture.xml"
    check("live_proof A2: the repo's own tree, deployed, passes", tree_case([("RimMandrake.Biomes", at, real)]) == [],
          tree_case([("RimMandrake.Biomes", at, real)]))
    tree_mutants = [
        ("the JobGiver dropped from the tree", real.replace('<li Class="RimMandrake.TheForge.RM_JobGiver_SkyPastureWander" />', '<li Class="JobGiver_WanderAnywhere" />')),
        ("the JobGiver only in a comment", real.replace('<li Class="RimMandrake.TheForge.RM_JobGiver_SkyPastureWander" />', '<!-- RimMandrake.TheForge.RM_JobGiver_SkyPastureWander -->')),
        ("the JobGiver's namespace wrong", real.replace("RimMandrake.TheForge.RM_JobGiver", "RimMandrake.EnvironmentalHazards.RM_JobGiver")),
        ("the insert tag moved", real.replace("<insertTag>Animal_PreWander</insertTag>", "<insertTag>Humanlike_PostMentalState</insertTag>")),
        ("the defName renamed", real.replace("<defName>RM_ThinkTree_ForgeSkyPasture</defName>", "<defName>RM_ThinkTree_ForgeSkyPastureX</defName>")),
    ]
    for label, text in tree_mutants:
        got = tree_case([("RimMandrake.Biomes", at, text)])
        check("live_proof A2 mutant goes red: %s" % label, bool(got), got)
    dup = tree_case([("RimMandrake.Biomes", at, real), ("RimMandrake.Biomes", at.replace(".xml", "_copy.xml"), real)])
    check("live_proof A2 mutant goes red: the tree defined twice", bool(dup), dup)
    gone = tree_case([("RimMandrake.Biomes", None, None)])
    check("live_proof A2 mutant goes red: the tree not deployed", bool(gone), gone)
    elsewhere = tree_case([("RimMandrake.Biomes", None, None), ("OtherMod", at, real)])
    check("live_proof A2 mutant goes red: the tree only in another mod's folder", bool(elsewhere), elsewhere)
    nomod = tree_case([("RimMandrake.Biomes", at, real)], pid='<ModMetaData><packageId>mandrake.rm.other</packageId></ModMetaData>')
    check("live_proof A2 mutant goes red: no folder carries mandrake.rm.biomes", bool(nomod), nomod)

    print()
    if FAILS:
        print("FAILED: %d" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        return 1
    print("all TheForge suite selftests passed (%d breaks)" % (len(cases) + 13 + len(hl_mutants) + len(tree_mutants) + 4))
    return 0


if __name__ == "__main__":
    sys.exit(main())
