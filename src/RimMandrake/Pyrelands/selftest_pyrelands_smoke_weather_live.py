#!/usr/bin/env python3
"""Offline test of smoke_weather_live.py (sc_smoke_weather_chokes, bar pyre_smoke_weather_chokes as 0.3.0 restates it).
No game.

  1. the pure helpers: the shipped numbers read from the defs and Ignition's kernel (the smoke rains nothing and declares
     Ignition weather smoke; Ignition's lung condition's label, stages and Breathing offsets; the breathing rule's rates),
     the read window against the cough at the weakest harmful smoke, the geometry (the room's ring, the gap, the strip,
     the firebreak, the map, the pad).
  2. each judge: its clean case passes, and each planted fault turns its own row red.
  3. the chain itself, run against a fake game (a twin of Ignition's breathing watch: a sample every 60 ticks, the dose
     rising by smoke x InhaleRate a second in harmful air and clearing under AvoidHarm, a closed roofed room breathing
     none of the weather's smoke, the AutoUndrafter): the clean game reads PASS in every component but the judge's (owed,
     UNMEASURED) and PASS with a judge's 'smoke'; each planted fault turns its own component red; a build without the
     smoke weather or Ignition's lung condition FAILs the stage: the red-first reading.
  4. the record: validation.py registers the chain.
Every row prints its worst value, its limit and its case count.
"""
import importlib.util
import math
import os
import random
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
N = {"run": 0, "bad": 0}


def check(name, ok, detail=""):
    N["run"] += 1
    if not ok:
        N["bad"] += 1
        print("FAIL  %s -- %s" % (name, str(detail)[:400]))


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sys.path[:0] = [HERE, os.path.join(HERE, "..", "Utils"), os.path.join(HERE, "..", "Utils", "modcheck")]
import validation as V  # noqa: E402

S = load("smoke_weather_live", "smoke_weather_live.py")
NUMS = S.breathing_numbers()
SPEC = S.hediff_spec(open(S.HEDIFF_XML, encoding="utf-8").read())
WTEXT = open(S.WEATHER_XML, encoding="utf-8").read()
RATES = S.weather_rates(WTEXT)
WSMOKE = S.weather_smoke(WTEXT)

# ---- 1. the pure helpers
print("[swc-st] breathing rule %r" % NUMS)
check("Ignition's breathing rule read (no rate missing)", all(isinstance(v, float) and v > 0 for v in NUMS.values()), NUMS)
check("Ignition's lung condition is in its defs", SPEC is not None, S.HEDIFF_XML)
SPEC = SPEC or {"label": None, "max": 1.0, "stages": []}
check("the lung condition has its label and three stages, each lowering Breathing",
      SPEC["label"] == "smoke inhalation" and len(SPEC["stages"]) == 3
      and all(st["caps"].get("Breathing", 0) < 0 for st in SPEC["stages"]), SPEC)
check("the stages start at the rule's cough, choke and collapse doses",
      [st["min"] for st in SPEC["stages"]] == [NUMS["cough"], NUMS["choke"], NUMS["collapse"]], (SPEC, NUMS))
check("the retired hediff is gone from Pyrelands' defs", S.hediff_spec(open(os.path.join(
    HERE, "Defs", "HediffDefs", "RM_PyrelandsHediffs.xml"), encoding="utf-8").read(), S.RETIRED) is None)
print("[swc-st] smoke rates %r (limit 0 each); weather smoke %r" % (RATES, WSMOKE))
check("the smoke rains, snows and sands nothing", RATES == {"rainRate": 0.0, "snowRate": 0.0, "sandRate": 0.0}, RATES)
check("the smoke declares Ignition weather smoke with an amount over the harm line",
      WSMOKE is not None and WSMOKE["amount"] >= NUMS["avoid"], WSMOKE)
check("weather_smoke reads None for a smoke that declares none",
      S.weather_smoke('<Defs><WeatherDef><defName>%s</defName></WeatherDef></Defs>' % S.SMOKE) is None)
check("stage_of: 0.1 cough, 0.35 choking, 0.9 collapse, None none",
      [(S.stage_of(x, SPEC) or {}).get("label") for x in (0.1, 0.35, 0.9, None)] == ["cough", "choking", "collapse", None])
ct = S.cough_ticks(NUMS["avoid"], NUMS)
print("[swc-st] the cough at the weakest harmful smoke (%.3f): %.0f ticks (limit <= %d, the watch); under it: %r"
      % (NUMS["avoid"], ct, S.READ_HOURS * S.HOUR, S.cough_ticks(NUMS["avoid"] / 2, NUMS)))
check("the watch reaches the cough at the weakest harmful smoke", ct is not None and ct <= S.READ_HOURS * S.HOUR, ct)
check("under the harm line the lungs never fill", S.cough_ticks(NUMS["avoid"] * 0.99, NUMS) is None)
check("the watch's reads are whole steps and reach an hour past full smoke",
      S.READ_HOURS * S.HOUR % S.READ_STEP == 0 and S.READ_HOURS * S.HOUR >= S.LERP_TICKS + S.HOUR + S.READ_STEP)
check("each read's wait stays under AutoUndrafter's delay", S.READ_STEP < S.UNDRAFT_TICKS, (S.READ_STEP, S.UNDRAFT_TICKS))

g = S.geometry(S.PAD)
rx, rz, rw, rh = g["room"]
check("the ring is the room's 24 edge cells", len(g["ring"]) == 24 and len(set(g["ring"])) == 24, len(g["ring"]))
check("R stands inside the room, O outside it", rx < g["R"][0] < rx + rw - 1 and rz < g["R"][1] < rz + rh - 1
      and not (rx <= g["O"][0] < rx + rw), g)
gap = rx - (g["strip"][0] + g["strip"][2])
print("[swc-st] strip to wall gap %d (limit > 5); firebreak %d (limit > 5)" % (gap, S.FIREBREAK))
check("the strip ends GAP cells west of the wall", gap == S.GAP and gap > 5, gap)
check("the spark is the strip's east column", g["spark"][0] == g["strip"][0] + g["strip"][2] - 1 and g["spark"][2] == 1)
inside = lambda r, o: r[0] >= o[0] and r[1] >= o[1] and r[0] + r[2] <= o[0] + o[2] and r[1] + r[3] <= o[1] + o[3]
check("strip, room and the outdoor colonists lie in the scene", inside(g["strip"], g["scene"])
      and inside(g["room"], g["scene"]) and all(inside((g[w][0], g[w][1], 1, 1), g["scene"]) for w in ("O", "M"))
      and not (rx <= g["M"][0] < rx + rw) and g["M"] != g["O"], g)
check("the scene fits a 250 map at PAD, and a pad at the corner does not", S.fits(g, (250, 250))
      and not S.fits(S.geometry((10, 10)), (250, 250)))
# the pad (SITE, ArchSmall 2026-11-27, site 1 tile 1496: a geyser stood in PAD's scene; the stage read UNMEASURED)
GEYSERS_SITE1 = [(69, 157), (57, 233), (28, 97), (143, 221)]   # MEASURED: list_things SteamGeyser, 4 of 4, that map
check("the measured site: the geyser at (143, 221) blocks PAD's scene", S.blocked(S.geometry(S.PAD), GEYSERS_SITE1)
      == [(143, 221)], S.blocked(S.geometry(S.PAD), GEYSERS_SITE1))
p1 = S.pick_pad(GEYSERS_SITE1, (250, 250))
print("[swc-st] measured site 1: pad %r (PAD %r)" % (p1, S.PAD))
check("the measured site: the pad picked fits and no geyser touches it", p1 is not None and p1 != S.PAD
      and S.fits(S.geometry(p1), (250, 250)) and not S.blocked(S.geometry(p1), GEYSERS_SITE1), p1)
check("no geyser: the pad is PAD", S.pick_pad([], (250, 250)) == S.PAD)
check("a geyser one cell beyond the firebreak's reach does not block; one inside it does",
      not S.blocked(S.geometry(S.PAD), [(S.geometry(S.PAD)["big"][0] - 3, S.PAD[1])])
      and S.blocked(S.geometry(S.PAD), [(S.geometry(S.PAD)["big"][0] - 2, S.PAD[1])]))
dense = [(x, z) for x in range(0, 250, 8) for z in range(0, 250, 8)]
check("geysers every 8 cells: no pad, None (the stage reads UNMEASURED SITE)", S.pick_pad(dense, (250, 250)) is None)
# the sweep: what the game varies here is the geysers' number and cells (and the map's size, 250 on the fixture)
rng = random.Random(1127)
LAYOUTS, none, worst_n, bad = 3000, 0, None, []
for i in range(LAYOUTS):
    n = rng.randint(0, 16)
    size = rng.choice(((250, 250), (200, 200), (275, 275), (325, 325)))
    gs = [(rng.randrange(size[0] - 1), rng.randrange(size[1] - 1)) for _ in range(n)]
    pp = S.pick_pad(gs, size)
    if pp is None:
        none += 1
        worst_n = n if worst_n is None else min(worst_n, n)
    elif not S.fits(S.geometry(pp), size) or S.blocked(S.geometry(pp), gs):
        bad.append((size, gs, pp))
print("[swc-st] pad sweep: %d layouts (0..16 geysers, maps 200..325): %d with no pad (fewest geysers then %r), "
      "%d picks that do not fit or touch a geyser (limit 0)" % (LAYOUTS, none, worst_n, len(bad)))
check("pad sweep: every pad picked fits and touches no geyser", not bad, bad[:2])
check("pad sweep: a pad is found on every layout of up to 16 geysers", none == 0, (none, worst_n))
print("[swc-st] capture ppc %d for %r (long side %d px, limit %d)" % (S.shot_ppc(g["sky"]), g["sky"][2:],
                                                                      S.shot_ppc(g["sky"]) * 48, S.SHOT_PX))
check("a capture's long side stays at or under SHOT_PX", S.shot_ppc(g["sky"]) * max(g["sky"][2:]) <= S.SHOT_PX)




# ---- 2. the judges
def prow(pid, cell, sev=None, caps=(1.0, 1.0), extra=(), label=None, eye=None, **kw):
    hs = [{"def": d, "label": d.lower(), "severity": 0.1} for d in extra]
    if sev is not None:
        st = S.stage_of(sev, SPEC)
        hs.append({"def": S.INHALE, "label": label or ("%s (%s)" % (SPEC["label"], st["label"]) if st else SPEC["label"]),
                   "severity": sev})
    if eye is not None:
        hs.append({"def": S.EYE, "label": "stinging eyes (watering)", "severity": eye})
    r = {"id": pid, "x": cell[0], "z": cell[1], "dead": False, "downed": False, "mentalState": None,
         "health": {"hediffs": hs, "capacities": {"Breathing": caps[0], "Sight": caps[1], "Moving": 1.0}}}
    r.update(kw)
    return r


def stage_caps(sev):
    st = S.stage_of(sev, SPEC)
    return (1.0 + st["caps"]["Breathing"], 0.95)


STEPS = S.READ_HOURS * S.HOUR // S.READ_STEP


def reads_of(o_sev=0.2, r_sev=None, fire=12, rain=0.0, weather=S.SMOKE, o_cell=None, extra=(), r_eye=None, m_share=0.0):
    out = []
    for k in range(1, STEPS + 1):
        s = o_sev * k / STEPS
        out.append({"tick": k * S.READ_STEP, "weather": weather, "rainRate": rain,
                    "O": prow("O", o_cell or g["O"], s, stage_caps(s) if S.stage_of(s, SPEC) else (1.0, 1.0),
                              extra=extra if k == 3 else (), eye=0.3),
                    "M": prow("M", g["M"], (s * m_share) or None, eye=0.15),
                    "R": prow("R", g["R"], r_sev, eye=r_eye), "fire": fire, "grass": 480 - 20 * k})
    return out


START = {"O": prow("O", g["O"]), "M": prow("M", g["M"]), "R": prow("R", g["R"])}
ok_all = lambda rows: all(r["ok"] for r in rows)
bad = lambda rows, part: any(not r["ok"] and part in r["check"] for r in rows)

check("full_smoke_read: the first read at or after 4000 ticks, and the first an hour after it",
      S.full_smoke_read(reads_of()) == (6, 10), S.full_smoke_read(reads_of()))
check("opportunity: the clean scene is valid (O's eye sting is the smoke's own sign)",
      ok_all(S.judge_opportunity(reads_of(), START, g, 0.0, 12)), S.judge_opportunity(reads_of(), START, g, 0.0, 12))
for name, kw, args, part in (
        ("weather drifts off smoke", {"weather": "Clear"}, (0.0, 12), "smoke is the weather"),
        ("O moved", {"o_cell": (g["O"][0] + 1, g["O"][1])}, (0.0, 12), "O stays"),
        ("O gains Heatstroke", {"extra": ("Heatstroke",)}, (0.0, 12), "O gains no hediff"),
        ("O wears a gas mask (res 0.6)", {}, (0.6, 12), "Resistance"),
        ("resistance unread", {}, (None, 12), "Resistance"),
        ("the fire never took", {}, (0.0, 0), "fire took")):
    check("opportunity: planted %s is caught" % name, bad(S.judge_opportunity(reads_of(**kw), START, g, *args), part))
check("opportunity: a mask that would not go on is caught",
      bad(S.judge_opportunity(reads_of(), START, g, 0.0, 12, None, False), "sealed mask"))
mw = reads_of()
mw[1]["M"]["x"] += 1
check("opportunity: M moving inside the watch is caught", bad(S.judge_opportunity(mw, START, g, 0.0, 12, 4), "M stays"))
downed = reads_of()
downed[4]["R"]["downed"] = True
check("opportunity: planted R downed is caught", bad(S.judge_opportunity(downed, START, g, 0.0, 12), "R alive"))
burnt = reads_of()
for r in burnt:
    r["grass"] = 0
check("opportunity: a strip burned out before full smoke is caught",
      bad(S.judge_opportunity(burnt, START, g, 0.0, 12), "still holds grass"))
late = reads_of(o_cell=(g["O"][0] + 3, g["O"][1]))
for r in late[:3]:
    r["O"]["x"] = g["O"][0]
check("opportunity: O's moves after its watch do not count, inside it they do",
      ok_all(S.judge_opportunity(late, START, g, 0.0, 12, 3)) and bad(S.judge_opportunity(late, START, g, 0.0, 12, 4), "O stays"))

ok_reads = reads_of()
n_ok = S.watch_end(ok_reads, START["O"], SPEC)
print("[swc-st] clean reads: O's watch ends at read %d of %d" % (n_ok, len(ok_reads)))
check("watch_end: the clean reads' watch ends at the first read with the sign", 0 < n_ok < len(ok_reads)
      and S.outdoor_sign(START["O"], ok_reads[n_ok - 1]["O"], SPEC)
      and not any(S.outdoor_sign(START["O"], r["O"], SPEC) for r in ok_reads[:n_ok - 1]), n_ok)
check("outdoor: the clean watch passes", ok_all(S.judge_outdoor(START["O"], ok_reads[:n_ok], SPEC)),
      S.judge_outdoor(START["O"], ok_reads[:n_ok], SPEC))
one = lambda row: [{"tick": 1250, "O": row}]
for name, rows, part in (
        ("no hediff", one(prow("O", g["O"])), "carries"),
        ("wrong label", one(prow("O", g["O"], 0.1, stage_caps(0.1), label="toxic buildup (minor)")), "label"),
        ("under the cough (0.02)", one(prow("O", g["O"], 0.02)), "stage lowers"),
        ("no Breathing drop", one(prow("O", g["O"], 0.1, (1.0, 0.95))), "Breathing lowered"),
        ("the retired hediff too", one(prow("O", g["O"], 0.1, stage_caps(0.1), extra=(S.RETIRED,))), "retired")):
    check("outdoor: planted %s is caught" % name, bad(S.judge_outdoor(START["O"], rows, SPEC), part))
check("outdoor: no reads is red", bad(S.judge_outdoor(START["O"], [], SPEC), "carries"))

check("mask: the clean watch passes (M bare of the lung condition)",
      ok_all(S.judge_mask(ok_reads[:n_ok], START["O"], SPEC)), S.judge_mask(ok_reads[:n_ok], START["O"], SPEC))
check("mask: M at 40% of O's dose passes, at 60% is caught",
      ok_all(S.judge_mask(reads_of(m_share=0.4)[:n_ok], START["O"], SPEC))
      and bad(S.judge_mask(reads_of(m_share=0.6)[:n_ok], START["O"], SPEC), "M's lung dose"))
check("mask: O with no sign is owed (None), never a pass", S.judge_mask(reads_of(o_sev=0.0), START["O"], SPEC)[0]["ok"] is None)
check("roofed: the clean reads pass", ok_all(S.judge_roofed(START["R"], reads_of())), S.judge_roofed(START["R"], reads_of()))
check("roofed: planted lung condition on R is caught", bad(S.judge_roofed(START["R"], reads_of(r_sev=0.05)),
                                                          "never carries %s" % S.INHALE))
check("roofed: planted eye sting on R is caught", bad(S.judge_roofed(START["R"], reads_of(r_eye=0.1)),
                                                     "never carries %s" % S.EYE))
low = reads_of()
low[2]["R"]["health"]["capacities"]["Breathing"] = 0.95
check("roofed: planted Breathing loss on R is caught", bad(S.judge_roofed(START["R"], low), "Breathing kept"))
check("roofed: no reads is red", bad(S.judge_roofed(START["R"], []), "never carries"))

check("fire: the clean reads pass", ok_all(S.judge_fire(reads_of())), S.judge_fire(reads_of()))
check("fire: planted rainRate 0.02 is caught", bad(S.judge_fire(reads_of(rain=0.02)), "rainRate"))
check("fire: planted rainRate unread is caught", bad(S.judge_fire(reads_of(rain=None)), "rainRate"))
check("fire: rainRate at the line (0.01) passes", ok_all(S.judge_fire(reads_of(rain=0.01))))
out = reads_of()
out[6]["fire"] = 0
check("fire: planted fire out at the first full-smoke read is caught", bad(S.judge_fire(out), "a fire burns"))
stall = reads_of()
stall[10]["grass"] = stall[6]["grass"]
check("fire: planted grass that stops falling is caught", bad(S.judge_fire(stall), "keeps falling"))

shots = [{"label": "a", "path": "/x/a.png"}, {"label": "b", "path": "/x/b.png"}]
o_, v_ = S.judge_captures(shots, None)
check("sky: no judge yet is owed (None), never a pass", v_[0]["ok"] is None and o_[0]["ok"])
check("sky: a judge's 'smoke' passes, 'ash fall' fails", S.judge_captures(shots, "Smoke")[1][0]["ok"] is True
      and S.judge_captures(shots, "ash fall")[1][0]["ok"] is False)
check("sky: a capture with no path is an invalid opportunity", not S.judge_captures(shots + [{"path": None}], "smoke")[0][0]["ok"])
check("error_lines keeps Error and Exception lines only", S.error_lines(
    [{"type": "Error", "text": "a"}, {"level": "exception", "text": "b"}, {"type": "Warning", "text": "c"}]) == ["a", "b"])


# ---- 3. the chain against a fake game
class Stop(Exception):
    pass


PROBE_FITS = 30   # the twin's screen at the zoom a scene leaves: cells, a 50 x 50 sky over it (MEASURED refusal)
FIELD = 0.3       # the twin's head-height smoke on an open cell under the weather (a bank passes at 0.65; drift between)


class Game(object):
    """A twin of Ignition's breathing watch under the forced smoke, over a 250 map, two colonists and a burning strip."""

    def __init__(self, fault=None, geysers=()):
        self.fault, self.clock, self.notes, self.geysers = fault, 0, [], list(geysers)
        self.weather, self.age, self.last, self.forced = "Clear", 0, "Clear", None
        self.pawns, self.roof, self.fire_on, self.burned, self.shots = {}, set(), False, 0, 0
        self.calibrated, self.shot_rects, self.wind_until = False, [], -1

    def smoke_at(self, p):
        if self.weather != S.SMOKE or self.fault == "no_hediff":
            return 0.0
        if p["cell"] in self.roof and not (self.fault == "roofed_hediff" and p["id"] == "R"):
            return 0.0
        return FIELD

    def breathe(self, p):
        """RM_BreathingRule.Step, written again for one 1-second sample (a sealed mask: ReadGear's 0.95)."""
        smoke = self.smoke_at(p) * (1.0 - (0.95 if p.get("mask") and self.fault != "mask_useless" else 0.0))
        inhaled = smoke * NUMS["inhale"]
        p["dose"] = max(0.0, p["dose"] + inhaled - NUMS["clear"]) if smoke < NUMS["avoid"] else p["dose"] + inhaled
        p["eye"] = smoke + (p["eye"] - smoke) * math.exp(-0.35)
        if p["eye"] < 1e-4:
            p["eye"] = 0.0

    def advance(self, n):
        for _ in range(int(n)):
            self.clock += 1
            self.age += 1
            if self.clock % S.BREATH_STEP == 0:
                for p in self.pawns.values():
                    self.breathe(p)
            for p in self.pawns.values():   # AutoUndrafter: drafted and waiting UNDRAFT_TICKS, the pawn goes to work
                if p.get("drafted") and self.clock - p["draftTick"] >= 10000:
                    p["drafted"] = False
            if self.fire_on and self.clock % 530 == 0 and self.burned < 40:
                self.burned += 1
            if self.fault == "burned_out" and self.forced is not None and self.clock - self.forced > 1000:
                self.burned, self.fire_on = 40, False
            if self.fault == "fire_out" and self.weather == S.SMOKE:
                self.fire_on = False

    def row(self, p):
        hs, caps = [], {"Breathing": 1.0, "Sight": 1.0, "Moving": 1.0}
        if p["dose"] >= 0.01:
            st = S.stage_of(p["dose"], SPEC)
            hs.append({"def": S.INHALE, "severity": p["dose"],
                       "label": "%s (%s)" % (SPEC["label"], st["label"]) if st else SPEC["label"]})
            if self.fault == "retired" and p["id"] == "O":
                hs.append({"def": S.RETIRED, "label": "smoke in the lungs", "severity": p["dose"]})
            if st and self.fault != "no_cap_drop":
                for k, v in st["caps"].items():
                    caps[k] = caps.get(k, 1.0) + v
        if self.fault == "roofed_retired" and p["id"] == "R" and self.weather == S.SMOKE:
            hs.append({"def": S.RETIRED, "label": "smoke in the lungs", "severity": 0.1})
        if p["eye"] >= 0.01:
            hs.append({"def": S.EYE, "label": "stinging eyes", "severity": p["eye"]})
            caps["Sight"] -= 0.5 * min(1.0, p["eye"])
        since = None if self.forced is None else self.clock - self.forced
        if self.fault == "heatstroke" and p["id"] == "O" and since is not None and since > 300:
            hs.append({"def": "Heatstroke", "label": "heatstroke (minor)", "severity": 0.05})
        x, z = p["cell"]
        if p.get("everDrafted") and not p.get("drafted"):   # undrafted (released or AutoUndrafter): it walks off
            x += 3
        if self.fault == "moved" and p["id"] == "O" and since is not None and since > 300:
            x += 2
        return {"id": p["id"], "x": x, "z": z, "dead": False, "downed": False, "mentalState": None,
                "health": {"hediffs": hs, "capacities": caps}}

    def call(self, tool, **kw):
        if tool == "jawa/set_draft":
            p = self.pawns.get(kw["pawnId"])
            if p is not None and bool(kw["drafted"]) != bool(p.get("drafted")):   # Drafted's setter: a no-op unchanged
                p["drafted"] = bool(kw["drafted"])
                if p["drafted"]:
                    p["draftTick"], p["everDrafted"] = self.clock, True
            return {"success": True}
        if tool == "jawa/weather_set":
            if self.fault != "not_smoke" or kw["weather"] != S.SMOKE:
                self.last, self.weather, self.age = self.weather, kw["weather"], 0
                if kw["weather"] == S.SMOKE:
                    self.forced = self.clock
            return {"success": True}
        if tool == "jawa/weather_get":
            rain = 0.02 if self.fault == "rain" and self.weather == S.SMOKE else 0.0
            return {"weather": {"current": self.weather, "last": self.last, "curWeatherAge": self.age, "rainRate": rain}}
        if tool == "jawa/list_pawns":
            return {"pawns": [self.row(p) for p in self.pawns.values()]}
        if tool == "jawa/pawn_stats":
            return {"stats": [{"defName": "ToxicEnvironmentResistance", "value": 0.0}], "refused": []}
        if tool == "jawa/pawn_gear":
            if self.fault == "wear_refused":
                return {"success": False, "error": "no such def"}
            if kw.get("action") == "wear" and kw.get("def") == S.MASK:
                self.pawns[kw["pawn"]]["mask"] = True
            return {"success": True}
        if tool == "jawa/static_call":
            if kw.get("method") == "SetFrontWindForTest":
                ok = self.fault != "no_wind"
                if ok:
                    self.wind_until = -1 if kw["args"] == "-1" else self.clock + 6000
                return {"success": True, "result": "True" if ok else "False"}
            return {"success": True, "result": None}
        if tool == "jawa/list_things":
            if self.fault == "things_unreadable":
                return {"success": False, "error": "timeout"}
            th = [{"def": "SteamGeyser", "x": x, "z": z} for x, z in self.geysers] if kw["defName"] == "SteamGeyser" \
                else []
            return {"success": True, "things": th, "countMatched": len(th), "scanned": 54669}
        if tool == "jawa/set_roof_batch":
            kind, rect = kw["ops"].split(":")
            x, z, w, h = [int(v) for v in rect.split(",")]
            cells = set((a, b) for a in range(x, x + w) for b in range(z, z + h))
            self.roof = self.roof | cells if kind != "None" else self.roof - cells
            return {"success": True}
        return {"success": True}


def run(game, env=None, judge=None):
    verdicts, calls = {}, []

    class Comp(object):
        def __init__(self, name):
            self.name = name

        def __enter__(self):
            return self

        def __exit__(self, et, ev, tb):
            if et is None:
                verdicts[self.name] = "PASS"
            elif et is Stop:
                verdicts[self.name] = ev.args[0]
            else:
                verdicts[self.name] = "CRASH %s: %s" % (et.__name__, ev)
            return True

    class T(object):
        upstream_failed, anchor = False, None

        def __init__(self):
            self.session = types.SimpleNamespace(call=lambda tool, **kw: game.call(tool, **kw))

        def bridge_call(self, tool, **kw):
            calls.append(tool)
            if game.wind_until >= 0 and game.clock > game.wind_until:
                game.notes.append(("wind fixture lapsed", game.clock))
            return game.call(tool, **kw)

        def screenshot(self, name=None, rect=None, ppc=None):
            # play_zoom.shoot's refusal: its first rect is probed at the zoom the last call left, and a rect over
            # PROBE_FITS cells does not fit there (ArchSmall 2026-11-27: the 50 x 50 sky refused)
            if not game.calibrated and max(rect[2], rect[3]) > PROBE_FITS:
                stop("UNMEASURED")("play-zoom calibration: rect %r does not fit the viewport" % (rect,))
            game.calibrated = True
            game.shot_rects.append(tuple(rect))
            game.shots += 1
            return "/fake/%s.png" % name

    def stop(v):
        def f(*a):
            raise Stop(v, a[-1])
        return f

    def spawn(t, x, z):
        geo = S.geometry(t.anchor)   # the pad the chain picked
        pid = next(w for w in ("R", "M", "O") if (x, z) == tuple(geo[w]))
        game.pawns[pid] = {"id": pid, "cell": (x, z), "dose": 0.0, "eye": 0.0}
        return pid

    def get_defs(t, defs, fields, deep=True):
        if game.fault == "v010":
            stop("FAIL")("get_defs could not resolve %r" % defs)
        return {}

    def fire(t, rect, size=1.2):
        game.fire_on = True

    def count(t, d, rect=None):
        if d == "Fire":
            return 12 if game.fire_on else 0
        return 480 - 12 * game.burned

    def pad(t, xz):
        t.anchor = xz

    def open_ground(t, rect, margin=0, soil=None):
        """The real one's refusal: a geyser (destroyable false) left standing in the cleared rect is UNMEASURED SITE."""
        x, z, w, h = rect
        big = (x - margin, z - margin, w + 2 * margin, h + 2 * margin)
        left = [c for c in game.geysers if any(big[0] <= c[0] + i < big[0] + big[2] and big[1] <= c[1] + j < big[1] + big[3]
                                               for i in (0, 1) for j in (0, 1))]
        if left:
            stop("UNMEASURED")("SITE: %s could not be made open ground: %d SteamGeyser" % (V._rs(big), len(left)))

    def session_call(t, tool, **kw):
        r = t.session.call(tool, **kw)
        if not isinstance(r, dict) or r.get("success") is False:
            raise RuntimeError("%s refused: %r" % (tool, r))
        return r

    ns = types.SimpleNamespace(
        _teardown=lambda **k: (lambda fn: fn), _comp=lambda t, n, **k: Comp(n), _live=lambda t: True,
        _independent=lambda t: None, _unmeasured=stop("UNMEASURED"), _fail=stop("FAIL"),
        _wait=lambda t, n, fast=None: game.advance(n), _note=lambda t, k, v: game.notes.append((k, v)),
        _load_registered_site=lambda t, scene=None: (1, ""), _pad=pad, _rs=V._rs, _get_defs=get_defs, _map_size=lambda t: (250, 250),
        _ten_gate_on=lambda t: True, _set=lambda t, v: None, _extinguish=lambda t: None,
        _open_ground=open_ground, _spawn_colonist=spawn, RUIN_NOT_A_RUIN=V.RUIN_NOT_A_RUIN,
        _plants=lambda t, p, rect, growth=1.0: None, _fire=fire, _count=count, _log_mark=lambda t: 0,
        _log_since=lambda t, m, limit=1000: ([{"type": "Error", "text": "planted"}] if game.fault == "error_line"
                                             else [{"type": "Message", "text": "ok"}]),
        weather_name=V.weather_name, padded_inside=V.padded_inside, _heat_guarded=lambda t: False,
        _heat_guard=lambda t, why: None, _session_call=session_call)
    chains = {}
    S.register(types.SimpleNamespace(chain=lambda n: (lambda fn: chains.setdefault(n, fn))), ns)
    saved = dict((k, os.environ.get(k)) for k in (S.PLANT_ENV, S.OUT_ENV, S.JUDGE_ENV))
    os.environ[S.OUT_ENV] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "swc_selftest")
    for k, v in ((S.PLANT_ENV, env), (S.JUDGE_ENV, judge)):
        if v:
            os.environ[k] = v
        else:
            os.environ.pop(k, None)
    try:
        chains["smoke_weather_chokes"](T())
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return verdicts, calls


COMPS = ("smoke_weather_stage", "smoke_weather_reads", "smoke_chokes_outdoors", "smoke_mask_helps", "smoke_spares_roofed",
         "smoke_puts_out_no_fire", "smoke_sky_reads_as_smoke", "smoke_weather_no_error_line")
gc = Game()
clean, calls = run(gc, judge="smoke")
print("[swc-st] clean run, judge 'smoke': %r" % clean)
check("clean game with the judge's 'smoke': all eight components PASS",
      len(clean) == 8 and all(clean.get(c) == "PASS" for c in COMPS), clean)
check("clean game: the chain forced the weather, read health and the resistance, held the wind and drafted",
      all(x in calls for x in ("jawa/weather_set", "jawa/list_pawns", "jawa/pawn_stats", "jawa/static_call",
                               "jawa/set_draft", "jawa/pawn_genes", "jawa/build_batch", "jawa/pawn_gear")),
      sorted(set(calls)))
lapsed = [n for n in gc.notes if n[0] == "wind fixture lapsed"]
check("clean game: Ignition's wind fixture never lapsed while the chain ran, and was cleared at the end",
      not lapsed and gc.wind_until == -1, (lapsed[:1], gc.wind_until))
check("clean game: O and M were released (undrafted) after O's sign, R held to the end; M wore the mask",
      not gc.pawns["O"]["drafted"] and not gc.pawns["M"]["drafted"] and gc.pawns["R"]["drafted"]
      and gc.pawns["M"].get("mask") and not gc.pawns["O"].get("mask"), gc.pawns)
owed, _ = run(Game())
print("[swc-st] clean run, no judge: %r" % owed)
check("clean game with no judge: the sky is UNMEASURED (owed), every other component PASS",
      owed.get("smoke_sky_reads_as_smoke") == "UNMEASURED"
      and all(owed.get(c) == "PASS" for c in COMPS if c != "smoke_sky_reads_as_smoke"), owed)
FAULTS = {"no_hediff": ("smoke_chokes_outdoors", "FAIL"), "no_cap_drop": ("smoke_chokes_outdoors", "FAIL"),
          "retired": ("smoke_chokes_outdoors", "FAIL"), "mask_useless": ("smoke_mask_helps", "FAIL"),
          "wear_refused": ("smoke_mask_helps", "UNMEASURED"),
          "roofed_retired": ("smoke_spares_roofed", "FAIL"),
          "roofed_hediff": ("smoke_spares_roofed", "FAIL"), "fire_out": ("smoke_puts_out_no_fire", "FAIL"),
          "rain": ("smoke_puts_out_no_fire", "FAIL"), "not_smoke": ("smoke_weather_stage", "FAIL"),
          "burned_out": ("smoke_puts_out_no_fire", "UNMEASURED"), "no_wind": ("smoke_weather_stage", "UNMEASURED"),
          "moved": ("smoke_chokes_outdoors", "UNMEASURED"), "heatstroke": ("smoke_chokes_outdoors", "UNMEASURED"),
          "error_line": ("smoke_weather_no_error_line", "FAIL"), "v010": ("smoke_weather_stage", "FAIL")}
for fault, (comp, want) in sorted(FAULTS.items()):
    v, _ = run(Game(fault), judge="smoke")
    others = dict((k, x) for k, x in v.items() if k != comp and x != "PASS")
    print("[swc-st] planted %s: %s=%s (want %s), other reds %r" % (fault, comp, v.get(comp), want, others))
    check("planted %s turns %s %s" % (fault, comp, want), v.get(comp) == want, v)
    if fault in ("wear_refused", "burned_out"):   # a scene part's own opportunity binds only its own verdict
        check("planted %s: no other component is spoilt" % fault, not others, others)
    check("planted %s: no component crashes" % fault, not any(str(x).startswith("CRASH") for x in v.values()), v)
v, _ = run(Game(), env="unroof", judge="smoke")
print("[swc-st] planted scene %s=unroof: %r" % (S.PLANT_ENV, v))
check("the live twin's planted unroof fails smoke_spares_roofed", v.get("smoke_spares_roofed") == "FAIL", v)
v, _ = run(Game(), judge="ash fall")
check("a judge's 'ash fall' fails the sky", v.get("smoke_sky_reads_as_smoke") == "FAIL", v)
real_watch = S.watch_end
S.watch_end = lambda reads, start, spec: len(reads)   # the planted fault: O's moves after its release still counted
try:
    v, _ = run(Game(), judge="smoke")
finally:
    S.watch_end = real_watch
print("[swc-st] planted no watch window: outdoor %r" % v.get("smoke_chokes_outdoors"))
check("planted no watch window: the released O's walk reads UNMEASURED (the window is what keeps it out)",
      v.get("smoke_chokes_outdoors") == "UNMEASURED", v)

v, _ = run(Game(geysers=GEYSERS_SITE1), judge="smoke")
print("[swc-st] measured site 1 geysers, judge 'smoke': %r" % v)
check("the measured site's geysers: all eight components PASS (the pad moves off the geyser)",
      all(v.get(c) == "PASS" for c in COMPS), v)
real_pick = S.pick_pad
S.pick_pad = lambda stuck, size, **k: S.PAD   # the planted fault: the pre-repair scene, PAD whatever stands on it
try:
    v, _ = run(Game(geysers=GEYSERS_SITE1), judge="smoke")
finally:
    S.pick_pad = real_pick
print("[swc-st] planted pad=PAD on the measured site: %r" % v.get("smoke_weather_stage"))
check("planted pad=PAD on the measured site: the stage reads UNMEASURED (the live run's reading)",
      str(v.get("smoke_weather_stage")) == "UNMEASURED", v)
gm = Game()
v, _ = run(gm, judge="smoke")
print("[swc-st] zoom probe: first capture rect %r (limit <= %d cells), %d captures" % (
    gm.shot_rects[0] if gm.shot_rects else None, PROBE_FITS, len(gm.shot_rects)))
check("the first capture is the small zoom probe at the sky's middle, and the sky shots follow it",
      gm.shot_rects and gm.shot_rects[0][2:] == (S.CAL_CELLS, S.CAL_CELLS) and len(gm.shot_rects) == 4
      and all(r[2] > PROBE_FITS for r in gm.shot_rects[1:]), gm.shot_rects)
real_cal = S.CAL_CELLS
S.CAL_CELLS = 0   # the planted fault: the pre-repair scene, no probe before the 50 x 50 sky
try:
    v, _ = run(Game(), judge="smoke")
finally:
    S.CAL_CELLS = real_cal
print("[swc-st] planted no zoom probe: stage %r" % v.get("smoke_weather_stage"))
check("planted no zoom probe: the stage reads UNMEASURED (the live run's reading)",
      str(v.get("smoke_weather_stage")) == "UNMEASURED", v)
real_redraft = S.REDRAFT
S.REDRAFT = False   # the planted fault: the pre-repair scene, drafted once at the stage and left
try:
    v, _ = run(Game(), judge="smoke")
finally:
    S.REDRAFT = real_redraft
print("[swc-st] planted no redraft: %r" % v)
check("planted no redraft: the auto-undrafted R walks and the checks that watch R read UNMEASURED (the live reading)",
      all(v.get(c) == "UNMEASURED" for c in ("smoke_spares_roofed", "smoke_puts_out_no_fire")), v)
check("the probe rect lies at the middle of the sky", S.calibration_rect((10, 20, 50, 50)) == (32, 42, 6, 6))
v, _ = run(Game(fault="things_unreadable"), judge="smoke")
check("an unreadable geyser count: the stage reads UNMEASURED, never 'no geyser'",
      str(v.get("smoke_weather_stage")) == "UNMEASURED", v)

# ---- 4. the record
check("validation.py registers smoke_weather_chokes", any(
    k == "smoke_weather_chokes" or (isinstance(k, tuple) and k[0] == "smoke_weather_chokes") for k in V.suite.chains))

print("%s: %d checks, %d failed" % (os.path.basename(__file__), N["run"], N["bad"]))
sys.exit(1 if N["bad"] else 0)
