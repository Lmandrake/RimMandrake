"""sc_smoke_weather_chokes (bar pyre_smoke_weather_chokes): one chain of the Pyrelands suite (validation.py registers it
through register()). The owner, 2026-11-13: "the choking smoke that sometimes come as its own weather". The bar as 0.3.0
restates it (record.json, OWNER:1796542563365057517): the smoke is declared to Ignition as weather smoke; a colonist out
in it carries Ignition's one lung condition with a readable sign; a colonist in a closed clean room is spared; the smoke
puts out no fire; the sky reads as smoke, not ash fall or rain. Since 0.3.0 Pyrelands has no smoke harm of its own
(RM_FE_SmokeChoke and MapComponent_RM_SmokeWeather retired): Smoke.xml declares RM_IgnitionWeatherSmoke, Ignition emits
smoke banks over every unroofed cell grid while the weather is on (Air.cs CollectWeatherSmokeEmissions), and each pawn's
RM_CompBreathingWatch turns the head-height smoke of its cell into the dose RM_SmokeInhalation shows (Breathing.cs,
RM_BreathingRule in Kernel/RM_GameRulesKernel.cs), with RM_EyeSting beside it.

  smoke_weather_chokes   A fresh load of the registered site. The weather is locked Clear and left to settle (a whole
                         transition, WeatherManager.TransitionLerpFactor's 4000 ticks), so no earlier rain is still in the
                         sky when the fire is read. The scene, on open ground: a 5 x 5 steel room, walled all round with no
                         door and roofed (a closed room), with colonist R inside; colonist O on open ground east of it, and
                         colonist M two cells north of O wearing a sealed mask (Apparel_VacsuitHelmet: the SHIP Cherry
                         Picker list cuts Apparel_GasMask, as Ignition's sc_breathing records); a
                         40 x 12 strip of grown ember grass far west of both, with Ignition's wind held blowing west
                         (PyrelandsFireFront.SetFrontWindForTest, renewed before each read: one fixture lasts 6000 ticks),
                         so the fire's own smoke drifts away from both pawns. Both colonists are made Baseliners (no gene
                         resists toxins) and drafted, so they stand idle on their cells (a drafted pawn never walks out of
                         smoke by itself: RM_BreathingRule.ShouldAvoid). Their health is read, the strip is lit on its east
                         column, and once the fire has taken the smoke is forced and locked (jawa/weather_set
                         RM_FE_Weather_Smoke).
    reads                every READ_STEP ticks for READ_HOURS: the weather (current, rainRate), both colonists' rows with
                         health, the fire and the ember grass on the strip. O is watched until its first read that shows the
                         smoke's sign with its capacity drop, then O and M are undrafted (released: their own AI may leave
                         the smoke, and nobody is kept in it to collapse); their later reads are not read. Captures of the sky over the
                         scene: under Clear before the smoke, at the first read where the sky is wholly smoke, and at the end.
    valid opportunity    the smoke stayed the weather at every read; each colonist stayed on its cell, alive, not downed, in
                         no mental state, with no hediff but the smoke's (RM_SmokeInhalation, RM_EyeSting; the retired
                         RM_FE_SmokeChoke is a verdict, never an opportunity) that it did not carry at the start, over its
                         watch (O and M up to their release, R to the end); M's sealed mask put on; O's
                         ToxicEnvironmentResistance under RES_MAX; the fire took before the smoke and the strip still held
                         grass at the first full-smoke read. Else UNMEASURED.
    success              O carries RM_SmokeInhalation under its label at a stage that lowers Breathing, with Breathing lowered
                         by at least half that stage's offset, and never the retired RM_FE_SmokeChoke; R never carries
                         RM_SmokeInhalation or RM_EyeSting and keeps its Breathing and Sight; at O's sign read M's lung
                         dose is at most MASK_SHARE of O's (a gas mask helps); a fire burns at the first
                         full-smoke read and the grass on the strip keeps falling over the hour after it; a blind judge
                         reads smoke on the captures (owed: UNMEASURED until a judge's verdict is given in $PYRE_SWC_JUDGE).
    forbidden            a rainRate over Fire.cs's extinguish line at any read (the only way weather puts a fire out); harm
                         to R; harm to O with no readable sign; a new Player.log error line.
    end                  READ_HOURS game hours after the smoke was forced.
    harness              the suite's heat guard takes a hot site's Heatstroke off both colonists right before each health
                         read (validation._heat_guard), so no stage of it lowers a capacity read here.

Ranges (the owner's 2026-11-16 rule: the bar's whole range before any code, offline):
  The game varies: the weather's blend (the sky's 4000-tick lerp; Ignition's banks follow curWeather at once), the banks'
  moving grid and the wind that carries them, so the smoke at O's cell; the pawn (flesh or not, ToxicEnvironmentResistance
  from genes and gear: a gas mask), its cell (unroofed, a closed room, a roof with open sides), Ignition's breathing and
  smoke switches and Pyrelands' smoke switch and frequency, the smoke's duration (10000~30000). Read live here: full smoke
  after a transition from Clear, a flesh Baseliner in the open, one beside it in a sealed mask, one in a closed roofed room,
  a grass fire under the smoke. An open doorway letting the banks in is Ignition's (sc_plumes, bank_reaches_doorway).
  Left out live, read offline (T_SMOKE_WEATHER_ACCEPT, T_SETTINGS_SWEEP_OFFLINE, Ignition's breathing tests): the
  switches off, the frequency, other gear, non-flesh pawns, the smoke's natural roll. Worldgen: none (standing ruling).

Run (the pyrelands tier on the joint list with Ignition, a free game, python.exe, the bridge env of that game):
    python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains smoke_weather_chokes
Offline: python3 src/RimMandrake/Pyrelands/selftest_pyrelands_smoke_weather_live.py
"""
import datetime
import json
import os
import re
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SMOKE = "RM_FE_Weather_Smoke"            # Defs/WeatherDefs/Smoke.xml
INHALE = "RM_SmokeInhalation"            # Ignition's one lung condition (Ignition Defs/HediffDefs/RM_Ignition_Hediffs.xml)
EYE = "RM_EyeSting"                      # Ignition's eye sign of the same smoke, set beside it (Breathing.cs Sample)
SMOKE_SIGNS = (INHALE, EYE)              # the hediffs the smoke itself gives: never an opportunity fault
RETIRED = "RM_FE_SmokeChoke"             # Pyrelands' own smoke hediff, retired in 0.3.0 (bar one_ash_one_smoke_harm)
WEATHER_SMOKE_EXT = "RM_IgnitionWeatherSmoke"   # the DefModExtension Smoke.xml declares (Ignition Source/Game/Air.cs)
GRASS = "RM_FE_Plant_EmberGrass"
FRONT = "RimMandrake.Pyrelands.PyrelandsFireFront"   # SetFrontWindForTest: Ignition's wind fixture (6000 ticks a call)
IGNITION = os.path.join(HERE, "..", "Ignition")
HEDIFF_XML = os.path.join(IGNITION, "Defs", "HediffDefs", "RM_Ignition_Hediffs.xml")
RULE_CS = os.path.join(IGNITION, "Source", "Kernel", "RM_GameRulesKernel.cs")
WEATHER_XML = os.path.join(HERE, "Defs", "WeatherDefs", "Smoke.xml")

HOUR = 2500                    # one game hour (validation.TEN_HOUR)
LERP_TICKS = 4000              # WeatherManager.TransitionLerpFactor: curWeatherAge / 4000 (decompile rw16)
BREATH_STEP = 60               # RM_IgnitionMapComponent.BreathStepTicks: one breathing sample a second
RAIN_LINE = 0.01               # Fire.cs:312 (decompile rw16): RainRate > 0.01 puts out a fire under open sky
READ_HOURS = 4                 # the watch after the smoke goes on: the first full-smoke read and the hour after it (fire),
#                                and the cough at the weakest harmful smoke (AvoidHarm) by 6000 ticks (the selftest prints it)
READ_STEP = 625                # our own rule: a read every quarter hour, so O is released soon after its sign shows
#                                (full smoke at a bank, 0.65, takes a drafted pawn from cough to collapse in about 2 hours)
RES_MAX = 0.5                  # our own rule: O breathes at least half the smoke (Breathing.cs ReadGear: the lung dose is
#                                cut by min(0.95, ToxicEnvironmentResistance); a gas mask reads over this line)
MASK = "Apparel_VacsuitHelmet"   # the sealed mask the shipped game keeps (Ignition sc_breathing: Cherry Picker's SHIP
#                                list cuts Apparel_GasMask and Apparel_ClothMask); immuneToToxGasExposure: ReadGear's 0.95
MASK_SHARE = 0.5               # our own rule for "a gas mask helps": the masked colonist's lung dose at most half the bare
#                                one's at the bare one's sign read (ReadGear's 0.95 leaves it near 0)
CAP_EPS = 1e-3                 # our own rule: a capacity read back through JSON, a change under it is no change
BASELINER = "Baseliner"        # XenotypeDef (Data/Biotech/Defs/GeneDefs/XenotypeDefs.xml): no gene at all
PAD = (130, 215)               # our own pick, tried first: the scene (80 x 29 with its firebreak) fits a 250 map
PAD_STEP = 5                   # our own rule: when PAD's ground holds a thing no clearing removes, the next pads tried
#                                lie on a 5-cell grid, nearest PAD first (pick_pad)
STUCK_REACH = 1                # our own rule: a geyser's 2 x 2 footprint grown by one cell on each side, whatever its
#                                rotation (SteamGeyser size (2,2), destroyable false: Core Buildings_Natural.xml)
BEARING = 180                  # west, in Ignition's convention (0 = +x east, 90 = +z north; the way the air moves):
#                                the fire's smoke drifts away from both colonists
STRIP_W, STRIP_H = 40, 12      # the fire's strip, far longer than the gap a fire must keep burning through
FIREBREAK = 6                  # cleared ground around the scene
GAP = 10                       # cells between the strip and the room's wall, so the fire cannot reach R
UNDRAFT_TICKS = 10000          # AutoUndrafter.UndraftDelay (decompile rw16): a drafted pawn left waiting this long with no
#                                threat is undrafted and goes to work. ArchSmall 2026-11-27: undrafted at the 3rd read, O
#                                walked 18 cells off to the fire, R paced its room; every pawn check UNMEASURED
REDRAFT = True                 # our own rule: each held colonist is undrafted and drafted again before each read's wait
#                                (Notify_Drafted restarts the delay), so no wait reaches UNDRAFT_TICKS
TAKE_TICKS = 250               # our own pick: the spark's first spread before the smoke goes on
SHOT_PX = 1500                 # a capture's long side at most (the agents' image limit)
CAL_CELLS = 6                  # our own rule: the first capture's zoom probe, a rect this small at the sky's middle.
#                                play_zoom.shoot probes its first rect at the zoom the last call left, and refuses when
#                                that rect does not fit the screen (ArchSmall 2026-11-27: the 50 x 50 sky, 'Requested cell
#                                rectangle does not fit in the viewport'); a 6 x 6 rect fits at any zoom a scene leaves
PLANT_ENV = "PYRE_PLANT_SWC"   # the planted scene fault for the live twin: unroof (R's roof taken off as the smoke goes
#                                on, so the room is no longer closed; smoke_spares_roofed must FAIL)
JUDGE_ENV = "PYRE_SWC_JUDGE"   # a blind judge's verdict on the manifest's captures: "smoke" passes, anything else fails
OUT_ENV = "RM_SWC_DIR"


SCENE = "sc_smoke_weather_chokes"   # its bay in range_saves.json: the standing save its own fresh load reads

def breathing_numbers(path=RULE_CS):
    """Pure. Ignition's breathing rule from RM_GameRulesKernel.cs -> {"inhale", "clear", "avoid", "cough", "choke",
    "collapse"} (None for one not found)."""
    with open(path, encoding="utf-8") as f:
        src = f.read()
    m = re.search(r"class\s+RM_BreathingRule\b(.*?)\n    }", src, re.S)
    body = m.group(1) if m else ""

    def num(name):
        n = re.search(r"const\s+double\s+%s\s*=\s*([0-9.]+)\s*;" % name, body)
        return float(n.group(1)) if n else None
    return {"inhale": num("InhaleRate"), "clear": num("ClearRate"), "avoid": num("AvoidHarm"), "cough": num("CoughDose"),
            "choke": num("ChokeDose"), "collapse": num("CollapseDose")}


def hediff_spec(text, defname=INHALE):
    """Pure. RM_Ignition_Hediffs.xml text -> {"label", "max", "stages": [{"min", "label", "caps": {cap: offset}}]} of
    `defname`; None when the def is absent."""
    root = ET.fromstring(text)
    for hd in root.iter("HediffDef"):
        if (hd.findtext("defName") or "").strip() != defname:
            continue
        stages = []
        for st in (hd.find("stages") or []):
            caps = dict(((c.findtext("capacity") or "").strip(), float(c.findtext("offset") or 0))
                        for c in st.iter("li") if c.findtext("capacity"))
            stages.append({"min": float(st.findtext("minSeverity") or 0), "label": (st.findtext("label") or "").strip(),
                           "caps": caps})
        return {"label": (hd.findtext("label") or "").strip(), "max": float(hd.findtext("maxSeverity") or 1),
                "stages": stages}
    return None


def weather_rates(text):
    """Pure. Smoke.xml text -> {"rainRate", "snowRate", "sandRate"} of RM_FE_Weather_Smoke; None when absent."""
    root = ET.fromstring(text)
    for wd in root.iter("WeatherDef"):
        if (wd.findtext("defName") or "").strip() == SMOKE:
            return dict((k, float(wd.findtext(k) or 0)) for k in ("rainRate", "snowRate", "sandRate"))
    return None


def weather_smoke(text):
    """Pure. Smoke.xml text -> {"amount", "spacing"} of the RM_IgnitionWeatherSmoke the smoke declares; None when it
    declares none (then Ignition emits no bank and nobody breathes the weather)."""
    root = ET.fromstring(text)
    for wd in root.iter("WeatherDef"):
        if (wd.findtext("defName") or "").strip() != SMOKE:
            continue
        for li in wd.iter("li"):
            if (li.get("Class") or "").endswith("." + WEATHER_SMOKE_EXT):
                return {"amount": float(li.findtext("amount") or 0.65), "spacing": int(li.findtext("spacing") or 18)}
    return None


def cough_ticks(smoke, nums):
    """Pure. Ticks a drafted pawn with no protection, at a steady head-height `smoke`, takes from a clean start to the
    cough (RM_BreathingRule.Step: under AvoidHarm the lungs clear faster than they fill: None, never)."""
    if smoke < nums["avoid"]:
        return None
    return nums["cough"] / (smoke * nums["inhale"]) * 60.0


def stage_of(severity, spec):
    """Pure. A severity -> the stage it falls in (the last stage whose min it reaches), None for no severity."""
    if severity is None or not spec or not spec["stages"]:
        return None
    best = None
    for st in spec["stages"]:
        if severity >= st["min"]:
            best = st
    return best


def sign_of(row, defname=INHALE):
    """Pure. A list_pawns(includeHealth) row -> {"severity", "label"} of its `defname` hediff, None if it has none."""
    for h in (((row or {}).get("health") or {}).get("hediffs") or []):
        if isinstance(h, dict) and h.get("def") == defname:
            return {"severity": h.get("severity"), "label": h.get("label")}
    return None


def caps_of(row):
    """Pure. A row -> {capacity: level} (only the capacities the pawn is capable of)."""
    return dict((k, float(v)) for k, v in ((((row or {}).get("health") or {}).get("capacities") or {}).items())
                if isinstance(v, (int, float)))


def hediff_defs(row):
    """Pure. A row -> the set of its hediff defNames."""
    return set(h.get("def") for h in (((row or {}).get("health") or {}).get("hediffs") or []) if isinstance(h, dict))


def geometry(anchor):
    """Pure. The scene's cells from the pad -> dict of rects (x, z, w, h) and cells (x, z)."""
    ax, az = anchor
    room = (ax + 3, az - 3, 7, 7)                       # the steel ring and its 5 x 5 inside
    inner = (room[0] + 1, room[1] + 1, 5, 5)
    ring = [(x, z) for x in range(room[0], room[0] + 7) for z in range(room[1], room[1] + 7)
            if x in (room[0], room[0] + 6) or z in (room[1], room[1] + 6)]
    strip = (room[0] - GAP - STRIP_W, az - STRIP_H // 2, STRIP_W, STRIP_H)
    scene = (strip[0], az - 8, (ax + 20) - strip[0] + 1, 17)
    return {"room": room, "inner": inner, "ring": ring, "R": (ax + 6, az), "O": (ax + 16, az), "M": (ax + 16, az + 2), "strip": strip,
            "spark": (strip[0] + STRIP_W - 1, strip[1], 1, STRIP_H), "scene": scene,
            "big": (scene[0] - FIREBREAK, scene[1] - FIREBREAK, scene[2] + 2 * FIREBREAK, scene[3] + 2 * FIREBREAK),
            "sky": (ax - 24, az - 24, 48, 48)}


def fits(geo, size):
    """Pure. The scene with its firebreak lies inside the map."""
    x, z, w, h = geo["big"]
    return x >= 0 and z >= 0 and x + w <= size[0] and z + h <= size[1]


def blocked(geo, stuck):
    """Pure. The things no clearing removes (cells (x, z), each a 2 x 2 footprint from its cell) that touch the scene
    with its firebreak, which _open_ground must leave bare. SITE (ArchSmall, 2026-11-27, site 1 tile 1496): a steam
    geyser at (143, 221) stood in PAD's scene and the stage read UNMEASURED, 'could not be made open ground'."""
    x, z, w, h = geo["big"]
    r = STUCK_REACH
    return [c for c in stuck or [] if c[0] + 1 + r >= x and c[0] - r < x + w and c[1] + 1 + r >= z and c[1] - r < z + h]


def pick_pad(stuck, size, first=PAD, step=PAD_STEP):
    """Pure. The pad for this map: `first` when its scene fits and no stuck thing touches it, else the nearest pad on a
    `step` grid that does; None when no pad on the map does (the stage reads UNMEASURED SITE, never a verdict)."""
    grid = sorted(((ax, az) for ax in range(0, size[0], step) for az in range(0, size[1], step)),
                  key=lambda a: ((a[0] - first[0]) ** 2 + (a[1] - first[1]) ** 2, a))
    for a in [tuple(first)] + grid:
        g = geometry(a)
        if fits(g, size) and not blocked(g, stuck):
            return a
    return None


def _row(rows, name, ok, worst, limit, cases):
    rows.append({"check": name, "ok": ok, "worst": worst, "limit": limit, "cases": cases})


def _cell(row):
    return (row.get("x"), row.get("z")) if isinstance(row, dict) else None


def outdoor_sign(start, row, spec):
    """Pure. O's start row and one read row -> True when the row shows the smoke's sign: RM_SmokeInhalation under its
    label, at a stage that lowers Breathing, with Breathing lowered by at least half that offset."""
    s = sign_of(row)
    st = stage_of((s or {}).get("severity"), spec)
    off = abs((st or {}).get("caps", {}).get("Breathing", 0.0))
    c0, c1 = caps_of(start), caps_of(row)
    drop = (c0["Breathing"] - c1["Breathing"]) if "Breathing" in c0 and "Breathing" in c1 else None
    return bool(s and spec and str(s.get("label") or "").startswith(spec["label"]) and off > 0
                and drop is not None and drop >= off / 2 - 1e-9)


def watch_end(reads, start, spec):
    """Pure. The number of reads in O's watch: up to and including its first read with the smoke's sign (O is released
    after it), else every read."""
    for i, r in enumerate(reads):
        if outdoor_sign(start, r.get("O"), spec):
            return i + 1
    return len(reads)


def full_smoke_read(reads):
    """Pure. The index of the first read whose sky is wholly smoke (forced at tick 0, the lerp is whole at LERP_TICKS),
    and the index of the first read an hour after it; None for one the reads do not reach."""
    full = next((i for i, r in enumerate(reads) if r["tick"] >= LERP_TICKS), None)
    nxt = None if full is None else next((i for i, r in enumerate(reads) if r["tick"] >= reads[full]["tick"] + HOUR), None)
    return full, nxt


def judge_opportunity(reads, start, geo, res_o, fires_at_force, o_watch=None, mask_on=True):
    """Pure. reads [{"tick", "weather", "rainRate", "O", "M", "R", "fire", "grass"}] in tick order; start {"O", "R"} rows read
    before the smoke; res_o O's ToxicEnvironmentResistance; fires_at_force the fire count as the smoke went on; o_watch
    the number of reads in O's (and M's) watch (None: all); mask_on M's mask put on -> opportunity rows (a failed one is UNMEASURED: the scene, not the mod)."""
    opp = []
    n = len(reads)
    off = [r["weather"] for r in reads if r["weather"] != SMOKE]
    _row(opp, "the smoke is the weather at every read", n > 0 and not off, off[:1] or SMOKE, "== %s" % SMOKE, n)
    held = reads[:n if o_watch is None else o_watch]
    for who, watch in (("O", held), ("M", held), ("R", reads)):
        k = len(watch)
        want = tuple(geo[who])
        moved = [(r["tick"], _cell(r[who])) for r in watch if _cell(r[who]) != want]
        _row(opp, "%s stays on its cell" % who, k > 0 and not moved, moved[:1] or list(want), "== %r" % (want,), k)
        bad = [(r["tick"], "dead" if r[who].get("dead") else "downed" if r[who].get("downed") else r[who].get("mentalState"))
               for r in watch if r[who] and (r[who].get("dead") or r[who].get("downed") or r[who].get("mentalState"))]
        gone = [r["tick"] for r in watch if not r[who]]
        _row(opp, "%s alive, up and calm" % who, k > 0 and not bad and not gone, (bad or gone)[:1] or "ok",
             "no death, downing, mental state or missing row", k)
        base = hediff_defs(start.get(who))
        new = sorted(set(d for r in watch for d in hediff_defs(r[who]) - base - set(SMOKE_SIGNS) - {RETIRED}))
        _row(opp, "%s gains no hediff but the smoke's" % who, k > 0 and not new, new[:3] or [],
             "== [] (start %d)" % len(base), k)
    _row(opp, "M wears the sealed mask", bool(mask_on), mask_on, "pawn_gear wear %s took" % MASK, 1)
    _row(opp, "O's ToxicEnvironmentResistance", res_o is not None and res_o < RES_MAX, res_o, "< %.2f" % RES_MAX, 1)
    _row(opp, "the fire took before the smoke", bool(fires_at_force), fires_at_force, ">= 1 fire on the strip", 1)
    full, _ = full_smoke_read(reads)
    grass = None if full is None else reads[full].get("grass")
    _row(opp, "the strip still holds grass at the first full-smoke read", bool(grass), grass,
         "> 0 plants (else the fire burned out before the smoke was whole)", 1)
    return opp


FIRE_OPPORTUNITY = ("the fire took before the smoke", "the strip still holds grass at the first full-smoke read")
MASK_OPPORTUNITY = ("M wears the sealed mask",)


def judge_outdoor(start, reads, spec):
    """Pure. O's start row, the reads of O's watch, Ignition's hediff spec -> verdict rows, read at the first read with
    the smoke's sign (else the read where O's RM_SmokeInhalation is highest, else the last)."""
    ver = []
    pick = next((r for r in reads if outdoor_sign(start, r.get("O"), spec)), None)
    if pick is None:
        sevs = [((sign_of(r.get("O")) or {}).get("severity") or 0, i) for i, r in enumerate(reads)]
        pick = reads[max(sevs)[1]] if sevs else {}
    end = pick.get("O")
    s = sign_of(end)
    sev = s["severity"] if s else None
    at = pick.get("tick")
    _row(ver, "O carries %s" % INHALE, s is not None and isinstance(sev, (int, float)) and sev > 0, sev,
         "> 0 at tick %r" % at, len(reads))
    want = spec["label"] if spec else None
    got = (s or {}).get("label") or ""
    _row(ver, "O's sign reads its label", bool(want) and got.startswith(want), got or None, "starts %r" % want, 1)
    stage = stage_of(sev, spec)
    off = abs((stage or {}).get("caps", {}).get("Breathing", 0.0))
    _row(ver, "O's stage lowers Breathing", off > 0, (stage or {}).get("label"), "a stage of %r with a Breathing offset"
         % want, 1)
    c0, c1 = caps_of(start), caps_of(end)
    drop = (c0["Breathing"] - c1["Breathing"]) if "Breathing" in c0 and "Breathing" in c1 else None
    _row(ver, "O's Breathing lowered", drop is not None and off > 0 and drop >= off / 2 - 1e-9,
         None if drop is None else round(drop, 4), ">= %.3f (half the %s stage's offset)"
         % (off / 2, (stage or {}).get("label")), 1)
    old = [r.get("tick") for r in reads if sign_of(r.get("O"), RETIRED)]
    _row(ver, "O never carries the retired %s" % RETIRED, not old, old[:1] or 0, "== 0 reads with it", len(reads))
    return ver


def judge_mask(reads, start, spec):
    """Pure. The reads of O's watch -> verdict rows: at O's sign read M's lung dose is at most MASK_SHARE of O's (None,
    owed, when O never showed the sign: nothing to compare)."""
    ver = []
    pick = next((r for r in reads if outdoor_sign(start, r.get("O"), spec)), None)
    if pick is None:
        _row(ver, "M's lung dose at most %.0f%% of O's" % (MASK_SHARE * 100), None, None, "O showed no sign", len(reads))
        return ver
    o = (sign_of(pick.get("O")) or {}).get("severity") or 0.0
    m = (sign_of(pick.get("M")) or {}).get("severity") or 0.0
    _row(ver, "M's lung dose at most %.0f%% of O's" % (MASK_SHARE * 100), m <= MASK_SHARE * o, round(m, 4),
         "<= %.4f (O %.4f at tick %r)" % (MASK_SHARE * o, o, pick.get("tick")), 1)
    return ver


def judge_roofed(start, reads):
    """Pure. R's start row and every read -> verdict rows: no smoke hediffs, Breathing and Sight kept."""
    ver = []
    for d in SMOKE_SIGNS + (RETIRED,):
        had = [(r["tick"], (sign_of(r["R"], d) or {}).get("severity")) for r in reads if sign_of(r["R"], d)]
        _row(ver, "R never carries %s" % d, bool(reads) and not had, had[:1] or 0, "== 0 reads with it", len(reads))
    c0 = caps_of(start)
    for cap in ("Breathing", "Sight"):
        drops = [c0[cap] - caps_of(r["R"]).get(cap, -1.0) for r in reads] if cap in c0 else []
        worst = max(drops) if drops else None
        _row(ver, "R's %s kept" % cap, worst is not None and worst <= CAP_EPS, None if worst is None else round(worst, 4),
             "<= %g below the start" % CAP_EPS, len(drops))
    return ver


def judge_fire(reads):
    """Pure. reads -> verdict rows: no rain at any read, a fire at the first full-smoke read, the grass falling over the
    hour after it."""
    ver = []
    rains = [r.get("rainRate") for r in reads]
    worst = max([x for x in rains if isinstance(x, (int, float))] or [None]) if rains else None
    _row(ver, "rainRate under the smoke", bool(reads) and all(isinstance(x, (int, float)) for x in rains)
         and worst <= RAIN_LINE, worst, "<= %g (Fire.cs:312)" % RAIN_LINE, len(reads))
    full, nxt = full_smoke_read(reads)
    at = None if full is None else reads[full]
    later = None if nxt is None else reads[nxt]
    _row(ver, "a fire burns at the first full-smoke read", bool(at) and (at.get("fire") or 0) > 0,
         (at or {}).get("fire"), ">= 1 at tick %r" % (at or {}).get("tick"), 1)
    fell = None if not at or not later else (at.get("grass") or 0) - (later.get("grass") or 0)
    _row(ver, "the strip's grass keeps falling under full smoke", fell is not None and fell > 0, fell,
         "> 0 plants from tick %r to %r" % ((at or {}).get("tick"), (later or {}).get("tick")), 2)
    return ver


def judge_captures(shots, judge):
    """Pure. shots [{"label", "path"}], judge the blind judge's word (None: not yet read) -> (opp, ver)."""
    opp, ver = [], []
    _row(opp, "captures taken", bool(shots) and all(s.get("path") for s in shots),
         sum(1 for s in shots if s.get("path")), "== %d" % len(shots), len(shots))
    ok = None if judge is None else str(judge).strip().lower() == "smoke"
    _row(ver, "a blind judge reads smoke, not ash fall or rain", ok, judge, "'smoke' (judge on the manifest's captures)", 1)
    return opp, ver


def shot_ppc(rect):
    """Pure. Pixels per cell so the capture's long side stays at or under SHOT_PX, at least 4."""
    return max(4, SHOT_PX // max(rect[2], rect[3]))


def calibration_rect(rect, cells=None):
    """Pure. The zoom probe's rect: `cells` (CAL_CELLS) square at the middle of `rect`."""
    c = cells or CAL_CELLS
    return (rect[0] + (rect[2] - c) // 2, rect[1] + (rect[3] - c) // 2, c, c)


def error_lines(lines):
    """Pure. _log_since lines -> the error and exception lines (the contract: a new error line in Player.log)."""
    return [str(m.get("text", ""))[:240] for m in lines or []
            if str(m.get("type") or m.get("level") or "").lower() in ("error", "exception")]


def out_dir(stamp=None):
    """Where the manifest goes: $RM_SWC_DIR, else D:\\ClaudeWork\\rimmandrake\\smoke_weather\\<stamp>."""
    base = os.environ.get(OUT_ENV)
    if not base:
        root = r"D:\ClaudeWork\rimmandrake\smoke_weather" if os.name == "nt" else "/mnt/d/ClaudeWork/rimmandrake/smoke_weather"
        base = os.path.join(root, stamp or datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
    return base


def write_manifest(path_dir, data):
    os.makedirs(path_dir, exist_ok=True)
    p = os.path.join(path_dir, "manifest.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, default=str)
    return p


def print_rows(tag, rows):
    for r in rows:
        print("[swc-check] %s: %s: %s worst=%r limit=%s cases=%d" % (
            tag, r["check"], "ok" if r["ok"] else ("OWED" if r["ok"] is None else "NOT"), r["worst"], r["limit"],
            r["cases"]), flush=True)


def register(suite, V):
    """Adds smoke_weather_chokes to the Pyrelands suite. V is validation.py's namespace (its helpers and constants)."""
    state = {}

    def rows_of(t):
        r = t.bridge_call("jawa/list_pawns", includeHealth=True, includeCorpses=True, limit=500)
        if not V._live(t):
            return {}, {}, {}
        by = dict((p.get("id"), p) for p in ((r or {}).get("pawns") or []))
        return by.get(state.get("O")), by.get(state.get("M")), by.get(state.get("R"))

    def read(t, tick):
        g = state["geo"]
        if V._heat_guarded(t):   # the suite's heat guard (a hot site's Heatstroke off the colonists) right before the read,
            V._heat_guard(t, "smoke read")   # so a stage of it never lowers a capacity that is read here
        w = t.bridge_call("jawa/weather_get") or {}
        wd = w.get("weather") if isinstance(w, dict) else None
        o, m, r = rows_of(t)
        return {"tick": tick, "hour": round(tick / float(HOUR), 2), "weather": V.weather_name(wd),
                "rainRate": (wd or {}).get("rainRate"), "age": (wd or {}).get("curWeatherAge"), "O": o, "M": m, "R": r,
                "fire": V._count(t, "Fire", V._rs(g["big"])), "grass": V._count(t, GRASS, V._rs(g["strip"]))}

    def held():
        return [w for w in ("O", "M", "R") if state.get(w) and not (w in ("O", "M") and state.get("released"))]

    def redraft(t):
        for who in held():
            t.bridge_call("jawa/set_draft", pawnId=state[who], drafted=False)
            t.bridge_call("jawa/set_draft", pawnId=state[who], drafted=True)

    def wind(t):
        """Ignition's wind held west (one fixture lasts 6000 ticks, so it is renewed before each wait)."""
        r = t.bridge_call("jawa/static_call", type=FRONT, method="SetFrontWindForTest", args=str(BEARING))
        if V._live(t) and str((r or {}).get("result")).lower() != "true":
            V._unmeasured(t, "could not hold Ignition's wind at %d: %r" % (BEARING, r))

    def shot(t, label):
        rect = V.padded_inside(state["geo"]["sky"], V._map_size(t)) if V._live(t) else state["geo"]["sky"]
        if CAL_CELLS and not state.get("zoomProbe"):   # learns the zoom on a rect that fits; never judged, never listed
            state["zoomProbe"] = t.screenshot(name="swc_zoomprobe", rect=calibration_rect(rect), ppc=shot_ppc(rect))
        path = t.screenshot(name="swc_%s" % label, rect=tuple(rect), ppc=shot_ppc(rect))
        state["shots"].append({"label": label, "path": path, "rect": list(rect)})

    def stuck_things(t):
        """The cells of every thing on the map that no clearing removes (validation's RUIN_NOT_A_RUIN: the geysers);
        UNMEASURED when a count cannot be read, never an empty list read as none."""
        out = []
        for d in V.RUIN_NOT_A_RUIN:
            r = t.bridge_call("jawa/list_things", defName=d, limit=500)
            if not V._live(t):
                return []
            if not isinstance(r, dict) or "countMatched" not in r or not r.get("scanned") \
                    or len(r.get("things") or []) != r.get("countMatched"):
                V._unmeasured(t, "SITE: list_things(%s) unreadable: %r" % (d, str(r)[:200]))
            out += [(th.get("x"), th.get("z")) for th in r.get("things") or []]
        return out

    def save():
        state["manifest"] = write_manifest(state["dir"], dict(
            (k, state.get(k)) for k in ("scene", "pad", "stuck", "geo", "numbers", "spec", "res", "start", "reads",
                                        "released", "maskOn", "shots", "firesAtForce", "plantedFault", "judge")))

    def judged(t, tag, opp, ver):
        print_rows(tag, opp + ver)
        save()
        bad_o = [r for r in opp if not r["ok"]]
        bad_v = [r for r in ver if r["ok"] is False]
        owed = [r for r in ver if r["ok"] is None]
        V._note(t, "%s: the checks" % tag, {"manifest": state.get("manifest"), "not": [r["check"] for r in bad_o + bad_v],
                                            "owed": [r["check"] for r in owed]})
        if bad_o:
            V._unmeasured(t, "%s: %s" % (tag, "; ".join("%s %r (limit %s)" % (r["check"], r["worst"], r["limit"])
                                                        for r in bad_o)))
        if bad_v:
            V._fail("%s: %s" % (tag, "; ".join("%s %r (limit %s, %d cases)" % (r["check"], r["worst"], r["limit"],
                                                                               r["cases"]) for r in bad_v)))
        if owed:
            V._unmeasured(t, "%s: owed: %s (manifest %s)" % (tag, ", ".join(r["check"] for r in owed), state.get("manifest")))

    def opportunity(fire=False, mask=False):
        """The opportunity rows; the fire's own rows (the fire took, the strip held grass) bind only the fire's verdict,
        and the mask's row only the mask's."""
        rows = judge_opportunity(state["reads"], state["start"], state["geo"], state.get("res"),
                                 state.get("firesAtForce"), watch_end(state["reads"], state["start"]["O"], state["spec"]),
                                 state.get("maskOn"))
        return [r for r in rows if (fire or r["check"] not in FIRE_OPPORTUNITY)
                and (mask or r["check"] not in MASK_OPPORTUNITY)]

    @suite.chain("smoke_weather_chokes")
    @V._teardown(fire=True, weather=True)
    def smoke_weather_chokes(t):
        state.clear()
        state.update(dir=out_dir(), scene="sc_smoke_weather_chokes", shots=[], reads=[],
                     plantedFault=os.environ.get(PLANT_ENV) or None, judge=os.environ.get(JUDGE_ENV) or None)
        with open(HEDIFF_XML, encoding="utf-8") as f:
            spec = hediff_spec(f.read())
        state.update(spec=spec, numbers=breathing_numbers())
        with V._comp(t, "smoke_weather_stage"):
            if spec is None:
                V._fail("%s is not in %s: the smoke has no lung condition to show" % (INHALE, HEDIFF_XML))
            if V._live(t):
                mid, why = V._load_registered_site(t, SCENE)   # the contract: a fresh map
                if mid is None:
                    V._unmeasured(t, "SITE: %s" % why)
            # red-first (contract): a build without the smoke weather or without Ignition's lung condition is the FAIL
            V._get_defs(t, "WeatherDef/%s;HediffDef/%s" % (SMOKE, INHALE), "label")
            V._pad(t, PAD)
            if V._live(t):
                state["stuck"] = stuck_things(t)
                state["pad"] = pick_pad(state["stuck"], V._map_size(t))
                print("[swc-check] pad %r (PAD %r): %d stuck thing(s) on the map, %d in PAD's scene" % (
                    state["pad"], PAD, len(state["stuck"]), len(blocked(geometry(PAD), state["stuck"]))), flush=True)
                if state["pad"] is None:
                    V._unmeasured(t, "SITE: no pad on the map clears the geysers %r" % state["stuck"])
                V._pad(t, state["pad"])
            g = geometry(t.anchor)
            state["geo"] = g
            if V._live(t) and not fits(g, V._map_size(t)):
                V._unmeasured(t, "SITE: the scene %r does not fit the map %r" % (g["big"], V._map_size(t)))
            if state["plantedFault"]:
                V._note(t, "PLANTED FAULT", "%s=%s" % (PLANT_ENV, state["plantedFault"]))
            if V._live(t) and V._ten_gate_on(t) is not True:
                V._unmeasured(t, "PyrelandsMechanicsGate.On is not true: the mod's mechanics are off on this game")
            V._set(t, {"smokeWeatherEnabled": True})
            t.bridge_call("jawa/weather_set", weather="Clear", lockWeather=True)
            V._extinguish(t)
            V._open_ground(t, g["scene"], margin=FIREBREAK)
            t.bridge_call("jawa/build_batch", ops=";".join("Wall:%d,%d" % c for c in g["ring"]), stuff="Steel",
                          faction="player")
            t.bridge_call("jawa/set_roof_batch", ops="RoofConstructed:%s" % V._rs(g["room"]))
            state["O"] = V._spawn_colonist(t, *g["O"])
            state["R"] = V._spawn_colonist(t, *g["R"])
            state["M"] = V._spawn_colonist(t, *g["M"])
            res = {}
            for who in ("O", "M", "R"):
                pid = state[who]
                if pid:
                    t.bridge_call("jawa/pawn_genes", pawn=pid, action="xenotype", xenotype=BASELINER)
                    t.bridge_call("jawa/set_draft", pawnId=pid, drafted=True)
                    st = t.bridge_call("jawa/pawn_stats", pawn=pid, stats="ToxicEnvironmentResistance")
                    vals = dict((s.get("defName"), s.get("value")) for s in ((st or {}).get("stats") or []))
                    res[who] = vals.get("ToxicEnvironmentResistance")
            state["res"] = res.get("O")
            if state["M"]:
                worn = t.bridge_call("jawa/pawn_gear", pawn=state["M"], action="wear", **{"def": MASK, "quality": "Normal"})
                state["maskOn"] = isinstance(worn, dict) and worn.get("success") is not False
            V._plants(t, GRASS, g["strip"], growth=1.0)
            wind(t)
            V._wait(t, LERP_TICKS)     # Clear wholly in: no earlier weather's rain is left in the sky
            if V._heat_guarded(t):
                V._heat_guard(t, "smoke start read")
            o, m, r = rows_of(t)
            state["start"] = {"O": o, "M": m, "R": r, "res": res}
            shot(t, "clear_before")
            wind(t)
            V._fire(t, g["spark"])
            V._wait(t, TAKE_TICKS)
            state["firesAtForce"] = V._count(t, "Fire", V._rs(g["big"]))
            state["mark"] = V._log_mark(t)
            forced = SMOKE
            t.bridge_call("jawa/weather_set", weather=forced, lockWeather=True)   # unlocked by the chain's teardown
            now = V.weather_name(((t.bridge_call("jawa/weather_get") or {}).get("weather"))) if V._live(t) else SMOKE
            if state["plantedFault"] == "unroof":
                t.bridge_call("jawa/set_roof_batch", ops="None:%s" % V._rs(g["room"]))
            if V._live(t):
                save()
                if not state["O"] or not state["M"] or not state["R"]:
                    V._unmeasured(t, "a colonist could not be spawned: O %r, M %r, R %r" % (state["O"], state["M"],
                                                                                          state["R"]))
                if now != forced:
                    V._fail("the smoke could not be forced: weather_set %s left %r" % (forced, now))
        V._independent(t)
        with V._comp(t, "smoke_weather_reads"):
            if not state.get("start"):
                V._unmeasured(t, "the stage did not finish")
            full = None
            for k in range(1, READ_HOURS * HOUR // READ_STEP + 1):
                if REDRAFT:
                    redraft(t)
                wind(t)
                V._wait(t, READ_STEP)
                if not V._live(t):
                    break
                state["reads"].append(read(t, k * READ_STEP))
                if full is None and k * READ_STEP >= LERP_TICKS:
                    full = k
                    shot(t, "smoke_full")
                if not state.get("released") and outdoor_sign(state["start"]["O"], state["reads"][-1]["O"], state["spec"]):
                    # O shows the sign: O and M released, so nobody is kept in the smoke to collapse (later reads unread)
                    state["released"] = k * READ_STEP
                    for who in ("O", "M"):
                        t.bridge_call("jawa/set_draft", pawnId=state[who], drafted=False)
            shot(t, "smoke_end")
            if V._live(t):
                save()
                want = READ_HOURS * HOUR // READ_STEP
                print("[swc-check] reads: %d (limit %d); O released at tick %r" % (
                    len(state["reads"]), want, state.get("released")), flush=True)
                if len(state["reads"]) != want:
                    V._unmeasured(t, "%d reads of %d" % (len(state["reads"]), want))
        V._independent(t)
        with V._comp(t, "smoke_chokes_outdoors"):
            if V._live(t):
                if not state.get("reads"):
                    V._unmeasured(t, "no reads")
                n = watch_end(state["reads"], state["start"]["O"], state["spec"])
                judged(t, "outdoor", opportunity(), judge_outdoor(state["start"]["O"], state["reads"][:n], state["spec"]))
        V._independent(t)
        with V._comp(t, "smoke_mask_helps"):
            if V._live(t):
                if not state.get("reads"):
                    V._unmeasured(t, "no reads")
                n = watch_end(state["reads"], state["start"]["O"], state["spec"])
                judged(t, "mask", opportunity(mask=True), judge_mask(state["reads"][:n], state["start"]["O"], state["spec"]))
        V._independent(t)
        with V._comp(t, "smoke_spares_roofed"):
            if V._live(t):
                if not state.get("reads"):
                    V._unmeasured(t, "no reads")
                judged(t, "roofed", opportunity(), judge_roofed(state["start"]["R"], state["reads"]))
        V._independent(t)
        with V._comp(t, "smoke_puts_out_no_fire"):
            if V._live(t):
                if not state.get("reads"):
                    V._unmeasured(t, "no reads")
                judged(t, "fire", opportunity(fire=True), judge_fire(state["reads"]))
        V._independent(t)
        with V._comp(t, "smoke_sky_reads_as_smoke"):
            if V._live(t):
                opp, ver = judge_captures(state["shots"], state.get("judge"))
                judged(t, "sky", opp, ver)
        V._independent(t)
        with V._comp(t, "smoke_weather_no_error_line"):
            lines = V._log_since(t, state.get("mark"))
            if V._live(t):
                errs = error_lines(lines)
                print("[swc-check] error lines since the mark: %d (limit 0) of %d lines read" % (len(errs), len(lines)),
                      flush=True)
                V._note(t, "error lines since the scene's mark", {"errors": errs[:5], "lines": len(lines)})
                if errs:
                    V._fail("%d new error line(s) in the log: %r" % (len(errs), errs[:2]))
        # housekeeping (owner 2026-11-17): Ignition's wind fixture cleared, the room's roof off; the next chain loads a
        # fresh site anyway
        try:   # on the session: t.bridge_call is a no-op once a component failed, and the fixture must still go
            V._session_call(t, "jawa/static_call", type=FRONT, method="SetFrontWindForTest", args="-1")
        except Exception as e:   # a refused clear leaves a fixture that ends by itself within 6000 ticks: a note, no verdict
            if type(e).__name__ == "_NoGame":
                raise
            print("[swc-check] Ignition's wind fixture not cleared: %s" % e, flush=True)
        if state.get("geo"):
            t.bridge_call("jawa/set_roof_batch", ops="None:%s" % V._rs(state["geo"]["room"]))
