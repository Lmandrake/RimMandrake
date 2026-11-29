#!/usr/bin/env python3
"""T_SETTINGS_SWEEP_OFFLINE (Pyrelands 0.1.0, RIMMANDRAKE_MOVE_PYRE_SETTINGS_SWEEP_OFFLINE): the settings sweep, off the game.

Static reads of the C# (comments stripped), for every public static bool/float/int/string of RM_PyrelandsSettings:
  scribed          exactly one Scribe_Values.Look, its key unique, its default equal to the field initializer
  shipped          the initializer equals the shipped behaviour: every switch on, except the ruled-off ones (world switch,
                   cross-biome, heavy ambient ash), and the ruled numbers (dry ash 0.70, watered 1.40, fresh-burn +0.50
                   on a 6-day clock)
  read             the field is read (RM_PyrelandsSettings.<name>) in a mechanic file outside the settings file
  gated            every switch the "Mod enabled" master declares is read only in files that consult
                   PyrelandsMechanicsGate.On (the static half of g10), and the declared set is the pinned set
  gate_wired       PyrelandsMechanicsGate.On is "Mod enabled" (pyrelandsEnabled) alone, a plain on/off with no biome in it:
                   the gate file holds no Baroque Biomes per-biome toggle, no roster key and no biome read (bar
                   mechanics_switch_plain_no_biome, his cards of 2026-11-21, which reverse the earlier "On = master AND the
                   shell's Pyrelands toggle" wiring; blind cycle 2 still holds: a gate that ignores "Mod enabled" is red)
  entry_gated      each pinned mechanic entry point (a Harmony postfix) consults the gate in ITS OWN body, not merely
                   somewhere in its file (cycle 2: an ungated postfix in a gated file stayed green); blind cycle 3 added the
                   furnace-beast heat-immunity prefix, and the wind carry's one predicate (MapComponent_BurnLine.WindCarries,
                   which both wind patches read) must consult the gate and its own switch in its own expression;
                   a disabled furnace bed-ignition tick discards the rest clock before it can roll on an unrelated cell
  clock_label      the fire-clock checkbox's label and tooltip name the biome's own fire fronts, which it also stops
                   (RIMMANDRAKE_FIX_PYRELANDS_FIRE_CLOCK_LABEL_SAYS_TRIBES_ONLY: it read as a Tribes-only switch)
  checkboxes       every bool setting is the `ref` of exactly one checkbox on the settings screen (blind cycle 3: the wind
                   checkbox bound to burnLineEnabled left "The wind carries the fire" toggling the burn line, every check green)
  sliders          every slider's range holds its field's shipped default (a range that excludes it moves the value the
                   first time the settings window draws)
  kernel_gates     the kernel's own gate predicates, evaluated over every input (blind cycle 4: a MechanicsOn that ignored the
                   Baroque Biomes toggle and a BurnStampMay that ignored "Mod enabled" left every check here green; the
                   MechanicsOn row left with the shell toggle, bar mechanics_switch_plain_no_biome):
                   BurnStampMay is false whenever the gate or its own switch is off;
                   and each of the six gate predicates shuts on its gate argument first (a bare conjunct, or a leading guard)
  gate_args        every caller of a kernel gate predicate hands it PyrelandsMechanicsGate.On at the gate's place (blind cycle 4:
                   BurnStampMay(true, ...) in a postfix that consults the gate elsewhere stayed green)
  wind_reads_pred  the wind carry's one predicate is what the wind patches read: WindCarriedFire.Governs reads WindCarries, and
                   both wind patches call Governs (blind cycle 4: Governs without WindCarries carried fire with every switch off)
  own_switch_stops a mechanic stopped by its own switch only (not by "Mod enabled") opens its tick with `if (!switch ...) return;`
                   (blind cycle 6: a sprayer carrier that foamed with its switch off stayed green, the probe's read counted as `read`)
  job_ends_off     a job a switch starts fails in every toil once the gate or that switch goes off (in-game visit 8: a fire-hawk
                   with an ember in its beak dropped it and lit grass 500 ticks after "Mod enabled" went off; 236 fires a day on)
  wind_tooltip     "The wind carries the fire" does not promise one cell a fire, no sideways step or a line no wider than it was lit:
                   the kernel's CarryPlan heals a cell aside and its FlankPlan opens and closes the flanks
  master_tooltip   the "Mod enabled" tooltip names every switch that ships on and is not declared under it
  reset_all        the Reset-all callback restores every writable setting and never writes a constant or readonly field
  opening_scar     yesterday's fire respects the ash dusting and fresh-burn bonus switches independently
  roster_weather   a running map refreshes the Clear/Ash Drift split when the effective gate changes in either direction
  fruit_landing    the fire's 3x3 scan requires fresh burn history on the landing cell, even with the fertility bonus off
  bonus_switch     the fresh-burn bonus a cell gives (MapComponent_PyrelandsAshField.BonusAt, the one read of the stamps for
                   fertility and the probe) is 0 at once with "A fresh burn feeds the ground" off, not when the old stamps age
                   out (blind cycle 1 of 0.2.0: BonusAt without its switch kept a scar fertile up to 6 days, every check green)
  fire_pace        the Fire pace setting (bar fire_catches_and_runs) ships RM_BurnKernel.FirePacePercentDefault, faster than
                   0.1.0; its slider runs FirePacePercentMin (0.1.0's pace) to FirePacePercentMax; and the wind-carry tick
                   passes the setting, not a constant, to both RM_BurnKernel.CarryTicks and RM_BurnKernel.CarryAge
  smoke_weather    the choking smoke weather (bar pyre_smoke_weather_chokes): ApplySettings writes its biome-table weight as
                   RM_FireEcoKernel.SmokeTableWeight(its XML weight, smokeWeatherEnabled, the gate, smokeWeatherFrequency); the
                   frequency ships 1 (the shipped weight) on a slider; the choke tick opens with `if (!gate || !smoke) return;`
Every planted fault must go red and the clean copy stay green.
Run: python3 <this file>      exit 0 = PASS, 1 = FAIL
"""
import glob
import itertools
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC_REL = "Source"
SETTINGS = "RM_PyrelandsMod.cs"
GATE = "PyrelandsMechanicsGate.On"
# Ruled values (owner): world switch OFF (card 2026-11-13); the cross-biome switches are gone, every mechanic runs by its
# conditions on any map (cards 2026-11-21, bar mechanics_switch_plain_no_biome, reversing 2026-10-15); 6-day fresh-burn clock (card 2026-11-05); dry 70%, watered 140%, fresh-burn +50% (code values the g3 correction pinned).
RULED = {"biomeGenerationEnabled": False, "ambientAshHeavy": False,
         "ashDryFertility": 0.70, "ashWateredFertility": 1.40, "freshBurnBonus": 0.50, "freshBurnDays": 6.0}
# The switches "Mod enabled" stops (RM_PyrelandsSettings.Masters, SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST, 2026-10-14).
GATED = {"ashDustingEnabled", "scorchFruitEnabled", "ashfallAccumulationEnabled", "freshBurnBonusEnabled", "ambientAshEnabled",
         "plantGrowthStagesEnabled", "wildPlantAllowlistEnabled", "scorchedRuinsEnabled", "burnLineEnabled",
         "fireHawkSpreadEnabled", "furnaceThermalEnabled", "fireClockEnabled", "burrowOnFireEnabled", "ashWaterFertilityEnabled",
         "blackRainDousingEnabled",
         # the plain default-on switches bar mechanics_switch_plain_no_biome added (vision.md 0.2.0)
         "herdThirstEnabled", "fireSenseEnabled", "mealBeforeFireDutyEnabled",
         # the choking smoke weather (bar pyre_smoke_weather_chokes, owner 2026-11-13)
         "smokeWeatherEnabled"}


def _strip(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"//[^\n]*", "", s)


def _val(v, typ, consts):
    v = v.strip()
    v = consts.get(v, v)
    if typ == "bool":
        return v == "true"
    if typ == "string":
        return v.strip('"')
    return round(float(v.rstrip("fFdD")), 6)


GATE_FILE = "PyrelandsMechanicsGate.cs"
GATE_EXPR = "RM_PyrelandsSettings.pyrelandsEnabled"
# What the gate file must not hold: the shell's per-biome toggle, its roster key, or any biome read (bar mechanics_switch_plain_no_biome).
GATE_FORBIDDEN = r"\bShellOn\b|\bShellPresent\b|\bRosterKey\b|\bshellEnabled\b|\bMechanicsOn\b|\.Biome\b|\bBiomeDef\s+\w+\s*=|IsPyrelandsMap"
# (file, class, method): mechanic entry points that must consult the gate themselves.
ENTRY_POINTS = [("PyrelandsAshField.cs", "PyrelandsAshFieldPatches", "FertilityPostfix"),
                ("FireEcologyHook.cs", "Patch_FireTick_BlackRainDouses", "Postfix"),
                ("FireEcologyHook.cs", "Patch_FireTick_AshAndScorchFruit", "Postfix"),
                ("FireEcologyHook.cs", "Patch_FilthMaker_NoAshOnAsh", "Postfix"),
                ("PyrelandsNoOrdinaryRain.cs", "PyrelandsNoOrdinaryRain", "Postfix_ChooseNextWeather"),
                ("Patch_FurnaceBeastHeatImmunity.cs", "Patch_FurnaceBeastHeatImmunity", "Prefix")]
# (file, property, the setting it must also read): expression-bodied predicates every entry point of a mechanic reads.
ENTRY_PROPERTIES = [("MapComponent_BurnLine.cs", "WindCarries", "windCarriesFireEnabled")]
# (file, class, method, switch): the entry point of a mechanic only its own switch stops; its first statement returns on that switch.
SWITCH_GUARDS = [("PyrelandsFoamPath.cs", "MapComponent_RM_FoamPath", "MapComponentTick", "sprayerFoamsPathEnabled")]
# (file, job driver class, switch): a job a switch starts ends when that switch or the gate goes off, so no job lands an effect after it.
JOB_GUARDS = [("JobDriver_RUT_FireHawkCarryEmber.cs", "JobDriver_RUT_FireHawkCarryEmber", "fireHawkSpreadEnabled"),
              ("RM_JobDriver_Burrow.cs", "RM_JobDriver_Burrow", "burrowOnFireEnabled")]
# A switch "Mod enabled" does not stop, and the words its tooltip names it by.
MASTER_LEAVES = {"sandShovelEnabled": "sand shovelling", "furnaceBeastGiant": "giant furnace-beast", "ullaiEnabled": "ullai spawning",
                 "sprayerFoamsPathEnabled": "firefoam sprayer"}


def _block(s, start):
    """The brace-matched body that opens at or after index start, or None."""
    i = s.find("{", start)
    if i < 0:
        return None
    d, j = 1, i + 1
    while d and j < len(s):
        d += {"{": 1, "}": -1}.get(s[j], 0)
        j += 1
    return s[i + 1:j - 1] if d == 0 else None


def _method_body(s, cls, meth):
    m = re.search(r"\bclass %s\b" % re.escape(cls), s)
    body = _block(s, m.end()) if m else None
    if body is None:
        return None
    mm = re.search(r"\b%s\s*\([^;{}]*\)\s*\{" % re.escape(meth), body)
    return _block(body, mm.end() - 1) if mm else None


def _num(v, consts):
    v = consts.get(v.strip(), v.strip())
    m = re.match(r"^(\w+)\s*\*\s*([\d.]+)f?$", v)
    if m and m.group(1) in consts:
        return float(consts[m.group(1)].rstrip("fFdD")) * float(m.group(2))
    try:
        return float(v.rstrip("fFdD"))
    except ValueError:
        return None


def facts(mod):
    out = []

    def fact(name, bad, detail=""):
        out.append((name, not bad, "; ".join(bad)[:400] if bad else detail))

    src_dir = os.path.join(mod, SRC_REL)
    ms = _strip(open(os.path.join(src_dir, SETTINGS)).read())
    consts = dict(re.findall(r"public const \w+ (\w+)\s*=\s*([^;]+);", ms))
    fields = {n: (t, _val(v, t, consts)) for t, n, v in re.findall(r"public static (bool|float|int|string) (\w+)\s*=\s*([^;]+);", ms)}
    looks = re.findall(r"Scribe_Values\.Look\(ref (\w+),\s*\"(\w+)\",\s*([^)]+)\)", ms)
    bad = []
    for n, (t, v) in fields.items():
        mine = [l for l in looks if l[0] == n]
        if len(mine) != 1:
            bad.append("%s: %d Scribe lines" % (n, len(mine)))
        elif _val(mine[0][2], t, consts) != v:
            bad.append("%s: Scribe default %s, initializer %s" % (n, mine[0][2].strip(), v))
    keys = [l[1] for l in looks]
    bad += ["duplicate Scribe key %s" % k for k in set(keys) if keys.count(k) > 1]
    bad += ["Scribe of unknown field %s" % l[0] for l in looks if l[0] not in fields]
    fact("scribed", bad, "%d fields, %d Scribe lines" % (len(fields), len(looks)))
    bad = []
    for n, (t, v) in fields.items():
        want = RULED.get(n, True if t == "bool" else None)
        if want is not None and v != want:
            bad.append("%s ships %s, ruled %s" % (n, v, want))
    fact("shipped", bad, "%d switches on, %d ruled values" % (sum(1 for t, v in fields.values() if t == "bool" and v), len(RULED)))
    code = {}
    for f in glob.glob(os.path.join(src_dir, "**", "*.cs"), recursive=True):
        if os.path.basename(f) == SETTINGS or os.sep + "SelfTest" + os.sep in f:
            continue
        code[os.path.relpath(f, src_dir)] = _strip(open(f, errors="replace").read())
    fact("reset_all", _reset_failures(ms, fields), "the callback restores every writable setting")
    fact("opening_scar", _scar_failures(code["PyrelandsFireFront.cs"]), "each scar write obeys its own switch")
    fact("roster_weather", _weather_failures(code["PyrelandsAshField.cs"]), "the split follows the effective gate in both directions")
    fact("bonus_switch", _bonus_switch_failures(code["PyrelandsAshField.cs"]),
         "the cell's fresh-burn bonus reads its own switch first")
    fact("fruit_landing", _fruit_failures(code["FireEcologyHook.cs"], code["PyrelandsAshField.cs"]),
         "the source and its neighbours need their own recent burn, independent of fertility")
    readers = {n: [f for f, s in code.items() if re.search(r"\bRM_PyrelandsSettings\.%s\b" % n, s)] for n in fields}
    fact("read", ["%s has no reader outside the settings file" % n for n, r in readers.items() if not r and n != "pyrelandsEnabled"]
         + ([] if re.search(r"\bOn\s*=>\s*" + re.escape(GATE_EXPR) + r"\s*;", code.get(GATE_FILE, "")) else ["pyrelandsEnabled not fed to the gate"]),
         "%d fields read" % sum(1 for r in readers.values() if r))
    m = re.search(r'\.Declare\("pyrelandsEnabled",([^)]*)\)', ms)
    declared = set(re.findall(r'"(\w+)"', m.group(1))) if m else set()
    bad = ["declared gated set differs: +%s -%s" % (sorted(declared - GATED), sorted(GATED - declared))] if declared != GATED else []
    for n in sorted(GATED):
        for f in readers.get(n, []):
            if GATE not in code[f]:
                bad.append("%s read in %s, which never consults %s" % (n, f, GATE))
    fact("gated", bad, "%d gated switches, %d read sites" % (len(GATED), sum(len(readers.get(n, [])) for n in GATED)))
    g = code.get(GATE_FILE, "")
    bad = []
    if not re.search(r"\bOn\s*=>\s*" + re.escape(GATE_EXPR) + r"\s*;", g):
        bad.append("PyrelandsMechanicsGate.On is not " + GATE_EXPR + " alone")
    gate_class = _block(g, g.find("class PyrelandsMechanicsGate")) if "class PyrelandsMechanicsGate" in g else ""
    for hit in sorted(set(re.findall(GATE_FORBIDDEN, gate_class or ""))):
        bad.append("the gate holds %s (a shell toggle or a biome read)" % hit)
    fact("gate_wired", bad, "On = Mod enabled alone, no shell toggle, no biome")
    bad = []
    for f, cls, meth in ENTRY_POINTS:
        body = _method_body(code.get(f, ""), cls, meth)
        if body is None:
            bad.append("%s.%s not found in %s" % (cls, meth, f))
        elif GATE not in body:
            bad.append("%s.%s never consults %s" % (cls, meth, GATE))
    for f, prop, setting in ENTRY_PROPERTIES:
        m = re.search(r"\b%s\s*=>([^;]*);" % re.escape(prop), code.get(f, ""))
        if not m:
            bad.append("%s not found in %s" % (prop, f))
            continue
        if GATE not in m.group(1):
            bad.append("%s never consults %s" % (prop, GATE))
        if "RM_PyrelandsSettings.%s" % setting not in m.group(1):
            bad.append("%s never reads its switch %s" % (prop, setting))
    bed = _method_body(code.get("CompFurnaceBedIgnition.cs", ""), "CompFurnaceBedIgnition", "CompTickInterval") or ""
    bed = re.sub(r"\s+", "", bed)
    if not bed.startswith("base.CompTickInterval(delta);if(!PyrelandsMechanicsGate.On||"
                          "!RM_PyrelandsSettings.furnaceThermalEnabled){restingTicks=0;return;}"):
        bad.append("disabled furnace bed ignition leaves stale rest for the next enabled wake roll")
    fact("entry_gated", bad, "%d entry points and %d predicates consult the gate; disabled bed ignition discards rest"
         % (len(ENTRY_POINTS), len(ENTRY_PROPERTIES)))
    clock = re.findall(r"CheckboxLabeled\(([^;]*?),\s*ref fireClockEnabled\s*,([^;]*)\);", ms)
    fact("clock_label", ["no fire-clock checkbox"] if not clock else
         ["the fire-clock %s does not name the biome's fire fronts it stops" % w for w, x in
          (("label", clock[0][0]), ("tooltip", clock[0][1])) if not re.search(r"fire fronts?", x, re.I)])
    def tip(name):
        m = re.search(r"CheckboxLabeled\([^;]*?,\s*ref %s\s*,([^;]*)\);" % name, ms)
        return "".join(re.findall(r'"([^"]*)"', m.group(1))) if m else ""

    wind = tip("windCarriesFireEnabled")
    fact("wind_tooltip", ["no wind tooltip"] if not re.search(r"downwind", wind, re.I) else
         ["the wind tooltip says %r" % m.group(0) for m in
          re.finditer(r"never spreads? back or sideways|never sideways|as wide as what was lit|lights one cell", wind, re.I)])
    under = {m.group(1): set(re.findall(r'"(\w+)"', m.group(2))) for m in re.finditer(r'\.Declare\("(\w+)",([^)]*)\)', ms)}
    stopped, todo = set(), ["pyrelandsEnabled"]
    while todo:
        new = under.get(todo.pop(), set()) - stopped
        stopped |= new
        todo += new
    left = [n for n, (t, v) in fields.items() if t == "bool" and v and n != "pyrelandsEnabled" and n not in stopped]
    master = tip("pyrelandsEnabled").lower()
    fact("master_tooltip", ["\"Mod enabled\" leaves %s on and its tooltip does not name it" % n for n in left
                            if n not in MASTER_LEAVES or MASTER_LEAVES[n] not in master], "%d switches left on, each named" % len(left))
    refs = re.findall(r"CheckboxLabeled\([^;]*?,\s*ref (\w+)", ms)
    bools = [n for n, (t, v) in fields.items() if t == "bool"]
    fact("checkboxes", ["%s is the ref of %d checkboxes" % (n, refs.count(n)) for n in bools if refs.count(n) != 1]
         + ["a checkbox binds %s, not a bool setting" % r for r in sorted(set(refs)) if r not in bools],
         "%d bool settings, each bound by exactly one checkbox" % len(bools))
    bad = []
    sliders = re.findall(r"(\w+)\s*=\s*(?:Mathf\.RoundToInt\(|\(int\)\s*)?list\.Slider\((\w+),\s*([^,]+),\s*([^)]+)\)", ms)
    for target, arg, lo, hi in sliders:
        if target not in fields:
            continue
        d, l, h = fields[target][1], _num(lo, consts), _num(hi, consts)
        if l is None or d < l - 1e-6 or (h is not None and d > h + 1e-6):
            bad.append("%s ships %s outside its slider [%s, %s]" % (target, d, lo.strip(), hi.strip()))
    fact("sliders", bad if sliders else ["no slider found"], "%d sliders hold their defaults" % len(sliders))
    kern = code.get(os.path.join("Kernel", "RM_FireEcoKernel.cs"), "")
    bad = []
    for meth, ok_fn in KERNEL_GATES:
        names, expr = _return_expr(kern, meth)
        if expr is None:
            bad.append("%s is not one `return <bool expression>;` in RM_FireEcoKernel.cs" % meth)
            continue
        for combo in itertools.product((False, True), repeat=len(names)):
            env = dict(zip(names, combo))
            try:
                got = bool(eval(expr, {"__builtins__": {}}, env))
            except Exception as e:  # an expression the reader cannot evaluate is not a passed gate
                bad.append("%s: cannot evaluate %r (%s)" % (meth, expr, e))
                break
            want = ok_fn(*combo)
            if want is not None and got != want:
                bad.append("%s%s = %s, wants %s" % (meth, combo, got, want))
                break
    # each kernel gate predicate shuts on its own gate argument: a bare conjunct of its one return, or a guard that returns
    # false / 0 first (blind cycle 4: BlackRainDouseAmount without `!gateOn ||` stayed green here)
    kernels = {k: v for k, v in code.items() if k.startswith("Kernel" + os.sep)}
    for meth, pos in GATE_ARGS:
        src = next((v for v in kernels.values() if re.search(r"\bstatic\s+\w+\s+%s\s*\(" % re.escape(meth), v)), None)
        m = re.search(r"\bstatic\s+\w+\s+%s\s*\(([^)]*)\)\s*\{" % re.escape(meth), src or "")
        if not m:
            bad.append("%s not found in the kernels" % meth)
            continue
        params = [x.split()[-1] for x in m.group(1).split(",") if x.strip()]
        gate = params[pos] if len(params) > pos else None
        body = re.sub(r"\s+", " ", _block(src, m.end() - 1) or "")
        conj = re.match(r"^ ?return ([^;]+);", body)
        ok = bool(conj) and "||" not in conj.group(1) and gate in [t.strip() for t in conj.group(1).split("&&")]
        g = re.match(r"^ ?if \(([^{};]*?)\) \{? ?return (false|0f?|0\.0f?);", body)
        ok = ok or bool(g) and ("!" + gate) in [t.strip().replace("! ", "!") for t in g.group(1).split("||")]
        if not ok:
            bad.append("%s does not shut on its gate argument %s first" % (meth, gate))
    fact("kernel_gates", bad, "%d kernel gate predicates hold over every input; %d shut on their gate argument" % (len(KERNEL_GATES), len(GATE_ARGS)))
    bad = []
    for meth, pos in GATE_ARGS:
        calls = 0
        for f, s in code.items():
            if f.startswith("Kernel" + os.sep):
                continue
            for m in re.finditer(r"\.%s\(" % re.escape(meth), s):
                args = _call_args(s, m.end() - 1)
                calls += 1
                if args is None or len(args) <= pos or args[pos] != GATE:
                    bad.append("%s in %s: gate argument %r, not %s" % (meth, f, args[pos] if args and len(args) > pos else None, GATE))
        if not calls:
            bad.append("%s has no caller (renamed?)" % meth)
    fact("gate_args", bad, "%d kernel gate predicates take %s from every caller" % (len(GATE_ARGS), GATE))
    hook = code.get("FireEcologyHook.cs", "")
    bad = []
    gov = _method_body(hook, "WindCarriedFire", "Governs")
    if gov is None or not re.search(r"\.WindCarries\b", gov):
        bad.append("WindCarriedFire.Governs does not read MapComponent_BurnLine.WindCarries")
    for cls, meth in (("Patch_FireTick_WindCarries", "Postfix"), ("Patch_FireTrySpread_WindInstead", "Prefix")):
        b = _method_body(hook, cls, meth)
        if b is None or "WindCarriedFire.Governs(" not in b:
            bad.append("%s.%s does not ask WindCarriedFire.Governs" % (cls, meth))
    fact("wind_reads_pred", bad, "both wind patches ask Governs, and Governs reads WindCarries")
    bad = []
    for f, cls, meth, switch in SWITCH_GUARDS:
        body = re.sub(r"\s+", " ", _method_body(code.get(f, ""), cls, meth) or "")
        g = re.match(r"^ ?if \(([^{};]*?)\) \{? ?return ?;", body)
        terms = [t.strip().replace("! ", "!") for t in g.group(1).split("||")] if g else []
        if "!RM_PyrelandsSettings.%s" % switch not in terms:
            bad.append("%s.%s does not return first on %s off" % (cls, meth, switch))
    fact("own_switch_stops", bad, "%d mechanics stop on their own switch" % len(SWITCH_GUARDS))
    bad = []
    for f, cls, switch in JOB_GUARDS:
        body = re.sub(r"\s+", "", _method_body(code.get(f, ""), cls, "MakeNewToils") or "")
        head = body.split("yieldreturn", 1)[0]   # before the first toil: every toil of the job fails on it
        ends = [set(m.group(1).split("||")) for m in re.finditer(r"this\.FailOn\(\(\)=>([^;&?]+)\);", head)]
        want = {"!" + GATE, "!RM_PyrelandsSettings.%s" % switch}
        if want not in ends:
            bad.append("%s does not fail every toil on %s off or %s off" % (cls, GATE, switch))
        if cls == "RM_JobDriver_Burrow" and "hide.AddFinishAction(()=>RemoveBurrowedHediff(pawn));" not in body:
            bad.append("RM_JobDriver_Burrow leaves its protection in place when the wait toil ends")
    fact("job_ends_off", bad, "%d job(s) in flight end when their switch or the gate goes off" % len(JOB_GUARDS))
    fact("fire_pace", _pace_failures(ms, fields, sliders, consts, code), "the slider is the kernel's range and the tick reads it")
    fact("smoke_weather", _smoke_failures(ms, fields, sliders, code),
         "the table weight follows the on/off, the gate and the frequency; the choke tick opens on both switches")
    return out


def _smoke_failures(ms, fields, sliders, code):
    """The choking smoke weather's two settings reach the game (bar pyre_smoke_weather_chokes)."""
    bad = []
    if fields.get("smokeWeatherFrequency", (None, None))[1] != 1.0:
        bad.append("smokeWeatherFrequency ships %r, not 1 (the shipped table weight)" % (fields.get("smokeWeatherFrequency", (None, None))[1],))
    if "smokeWeatherFrequency" not in [s[0] for s in sliders]:
        bad.append("smokeWeatherFrequency has no slider")
    apply = _method_body(code.get("PyrelandsAshField.cs", ""), "PyrelandsAshFieldPatches", "ApplySettings") or ""
    if "bool gateOn = PyrelandsMechanicsGate.On;" not in apply:
        bad.append("ApplySettings does not read the effective gate")
    if not re.search(r"if \(smokeWeightXml < 0f\) smokeWeightXml = r\.commonality;\s*r\.commonality = RM_FireEcoKernel\.SmokeTableWeight\("
                     r"smokeWeightXml, RM_PyrelandsSettings\.smokeWeatherEnabled, gateOn,\s*RM_PyrelandsSettings\.smokeWeatherFrequency\);", apply):
        bad.append("ApplySettings does not write the smoke weight from its XML weight, its on/off, the gate and its frequency")
    tick = _method_body(code.get("PyrelandsSmokeWeather.cs", ""), "MapComponent_RM_SmokeWeather", "MapComponentTick") or ""
    if not re.search(r"if \(!PyrelandsMechanicsGate\.On \|\| !RM_PyrelandsSettings\.smokeWeatherEnabled\) return;", tick):
        bad.append("the choke tick does not stop on the gate and the smoke switch")
    if not re.search(r"SmokeSeverityGain\(PyrelandsMechanicsGate\.On, RM_PyrelandsSettings\.smokeWeatherEnabled,", tick):
        bad.append("the choke tick does not hand the gain both switches")
    return bad


PACE_FIELD = "firePacePercent"


def _pace_failures(ms, fields, sliders, consts, code):
    """bar fire_catches_and_runs: the Fire pace's default and ends are the kernel's, and the carry tick reads the setting."""
    kern = code.get(os.path.join("Kernel", "RM_BurnKernel.cs"), "")
    k = {n: int(v) for n, v in re.findall(r"public const int (FirePacePercent(?:Min|Default|Max)) = (\d+);", kern)}
    if len(k) != 3:
        return ["RM_BurnKernel.cs lacks FirePacePercentMin/Default/Max (found %s)" % sorted(k)]
    bad = []
    if PACE_FIELD not in fields:
        return ["no %s setting" % PACE_FIELD]
    if fields[PACE_FIELD][1] != k["FirePacePercentDefault"]:
        bad.append("%s ships %s, the kernel's default is %s" % (PACE_FIELD, fields[PACE_FIELD][1], k["FirePacePercentDefault"]))
    if not k["FirePacePercentMin"] < k["FirePacePercentDefault"] <= k["FirePacePercentMax"]:
        bad.append("the shipped pace %s is not faster than 0.1.0's %s within the max %s" % (
            k["FirePacePercentDefault"], k["FirePacePercentMin"], k["FirePacePercentMax"]))
    mine = [(lo, hi) for t, a, lo, hi in sliders if t == PACE_FIELD]
    if len(mine) != 1:
        bad.append("%d sliders set %s" % (len(mine), PACE_FIELD))
    elif (_num(mine[0][0], consts), _num(mine[0][1], consts)) != (k["FirePacePercentMin"], k["FirePacePercentMax"]):
        bad.append("the Fire pace slider runs [%s, %s], the kernel's range is [%s, %s]" % (
            mine[0][0].strip(), mine[0][1].strip(), k["FirePacePercentMin"], k["FirePacePercentMax"]))
    body = _method_body(code.get("FireEcologyHook.cs", ""), "Patch_FireTick_WindCarries", "Postfix") or ""
    local = set(re.findall(r"\bint (\w+) = RM_PyrelandsSettings\.%s;" % PACE_FIELD, body))
    reads = local | {"RM_PyrelandsSettings." + PACE_FIELD}
    for meth, pos in (("CarryTicks", 0), ("CarryAge", 4)):
        calls = [_call_args(body, m.end() - 1) for m in re.finditer(r"RM_BurnKernel\.%s\(" % meth, body)]
        if not calls:
            bad.append("Patch_FireTick_WindCarries.Postfix never calls RM_BurnKernel.%s" % meth)
        for a in calls:
            if a is None or len(a) <= pos or a[pos] not in reads:
                bad.append("RM_BurnKernel.%s in the carry tick takes %r, not the Fire pace setting" % (meth, a[pos] if a and len(a) > pos else None))
    return bad


# (kernel method, the truth it must hold: args in signature order -> expected bool, or None = any)
KERNEL_GATES = [
    ("BurnStampMay", lambda gate, bonusOn, spawned, attached, scorchable:
        False if not gate or not bonusOn else (True if spawned and not attached and scorchable else None)),
]
# (kernel gate predicate, index of its gate argument at the call)
GATE_ARGS = [("BurnStampMay", 0), ("FireTickMayRoll", 0), ("BlackRainDouseAmount", 0), ("RainBecomesBlackRain", 2),
             ("DomeOnHeatHit", 2), ("TryClaimSighting", 2), ("SmokeSeverityGain", 0)]


def _return_expr(s, meth):
    """(parameter names, the body's one return expression as Python) of a `static bool meth(...)`, or (names, None)."""
    m = re.search(r"\bstatic\s+bool\s+%s\s*\(([^)]*)\)\s*\{" % re.escape(meth), s)
    if not m:
        return [], None
    names = [p.split()[-1] for p in m.group(1).split(",") if p.strip()]
    body = _block(s, m.end() - 1)
    r = re.fullmatch(r"\s*return\s+([^;]+);\s*", body or "")
    if not r:
        return names, None
    e = r.group(1)
    if re.search(r"[^\w\s&|!()]", e):
        return names, None
    e = e.replace("&&", " and ").replace("||", " or ")
    e = re.sub(r"!(?!=)", " not ", e)
    return names, e


def _call_args(s, i):
    """The top-level arguments of the call whose '(' is at index i, stripped, or None."""
    d, j, start, args = 0, i, i + 1, []
    while j < len(s):
        c = s[j]
        if c in "([{":
            d += 1
        elif c in ")]}":
            d -= 1
            if d == 0:
                args.append(s[start:j].strip())
                return [re.sub(r"\s+", " ", a) for a in args]
        elif c == "," and d == 1:
            args.append(s[start:j].strip())
            start = j + 1
        j += 1
    return None


def _reset_failures(src, fields):
    cls = "RM_PyrelandsSettings"
    body = _method_body(src, cls, "SnapshotDefaults") or ""
    guard = re.search(r"if\s*\((.*)\)\s*d\[f.Name\]\s*=", body, flags=re.S)
    if not guard:
        return ["cannot read the shipped-default snapshot filter"]
    expr = re.sub(r"f\.FieldType\s*==\s*typeof\((\w+)\)", r"type_ == '\1'", guard.group(1))
    expr = expr.replace("f.IsLiteral", "literal").replace("f.IsInitOnly", "readonly")
    expr = " ".join(expr.replace("&&", " and ").replace("||", " or ").replace("!", " not ").split())
    defaults = {name: value for name, (_, value) in fields.items()}
    candidates = [(name, typ, False, False) for name, (typ, _) in fields.items()]
    candidates += [(name, typ, True, False) for typ, name in re.findall(r"public const (\w+) (\w+)", src)]
    candidates += [("readonly probe", "float", False, True)]
    bad = []
    for name, type_, literal, readonly in candidates:
        if bool(eval(expr, {"__builtins__": {}}, dict(type_=type_, literal=literal, readonly=readonly))):
            if literal or readonly:
                bad.append("Reset all tries to write %s (%s)" % (name, "constant" if literal else "readonly"))
        else:
            defaults.pop(name, None)
    skipped = fields.keys() - defaults.keys()
    if skipped:
        bad.append("Reset all skips %s" % ", ".join(sorted(skipped)))
    reset = _method_body(src, cls, "ResetAllFields") or ""
    if "ResetFields(" not in reset or "shippedDefaults.Keys" not in reset:
        bad.append("Reset all does not pass the snapshot keys to ResetFields")
    writer = _method_body(src, cls, "ResetFields") or ""
    if "shippedDefaults.TryGetValue(n, out object v)" not in writer or "f.SetValue(null, v)" not in writer:
        bad.append("ResetFields does not restore the snapshotted value")
    return bad


def _scar_failures(src):
    body = _method_body(src, "PyrelandsYesterdayFire", "Lay") or ""
    bad = []
    for switch, write, outcome in (
            ("ashDustingEnabled", "PyrelandsDriftField.LayScarAsh", "lays ash"),
            ("freshBurnBonusEnabled", "ash?.StampBurn", "stamps fertility history")):
        if not re.search(r"if \(RM_PyrelandsSettings\.%s\)\s*%s\(" % (switch, re.escape(write)), body):
            bad.append("opening scar %s with %s off" % (outcome, switch))
    return bad


def _weather_failures(src):
    tick = _method_body(src, "MapComponent_PyrelandsAshField", "MapComponentTick") or ""
    cls = "PyrelandsAshFieldPatches"
    refresh = _method_body(src, cls, "RefreshWeatherIfGateChanged") or ""
    apply = _method_body(src, cls, "ApplySettings") or ""
    if not re.search(r"IntervalTicks != 0\) return;\s*" + cls + r"\.RefreshWeatherIfGateChanged\(\);\s*"
                     r"if \(!PyrelandsMechanicsGate\.On\) return;", tick):
        return ["roster off leaves Ash Drift at its enabled weight on the running map"]
    if not re.search(r"if \(lastWeatherGate != PyrelandsMechanicsGate\.On\)\s*ApplySettings\(\);", refresh):
        return ["weather refresh does not notice both effective gate transitions"]
    if ("bool gateOn = PyrelandsMechanicsGate.On;" not in apply or
            "ambientAshEnabled && gateOn" not in apply or
            not re.search(r"driftRec\.commonality = d;\s*clearRec\.commonality = cl;\s*lastWeatherGate = gateOn;", apply)):
        return ["applying weather weights does not split Clear by the effective gate and remember it"]
    return []


def _bonus_switch_failures(src):
    body = _method_body(src, "MapComponent_PyrelandsAshField", "BonusAt") or ""
    if not body:
        return ["MapComponent_PyrelandsAshField.BonusAt not found (the fresh-burn bonus read moved: point this fact at it)"]
    if not re.search(r"if \(!RM_PyrelandsSettings\.freshBurnBonusEnabled\b[^)]*\)\s*return 0f;", body):
        return ["a cell's fresh-burn bonus does not stop at once with freshBurnBonusEnabled off (BonusAt reads the stamps alone)"]
    return []


def _fruit_failures(src, ash_field):
    cls = "Patch_FireTick_AshAndScorchFruit"
    scan = _method_body(src, cls, "FirstLegalFruitSpot") or ""
    if not re.search(r"if \(RM_BurnKernel\.RecentBurn\(false, ash\.FruitBurnTickAt\(c\), now, GenDate\.TicksPerDay\)\s*"
                     r"&& RM_FireEcoKernel\.FruitLandingLegal\(", scan):
        return ["standing grass on the source lets a successful roll land on never-burned bare deep ash next door"]
    if "i < RM_FireEcoKernel.FruitSpotDx.Length" not in scan:
        return ["a recently burned bare neighbour must remain eligible"]
    tick = _method_body(src, cls, "Postfix") or ""
    if not re.search(r"if \(!RM_PyrelandsSettings\.freshBurnBonusEnabled\)\s*ash\?\.StampFruitBurn\(pos, Find\.TickManager\.TicksGame\);"
                     r".*FirstLegalFruitSpot\(pos, map\)", tick, flags=re.S):
        return ["a live ground fire with the fertility bonus off does not record its cell before the fruit scan"]
    lookup = _method_body(ash_field, "MapComponent_PyrelandsAshField", "FruitBurnTickAt") or ""
    if "BurnTickAt(c)" not in lookup or "fruitBurnTick[" not in lookup:
        return ["the fruit scan must read both fertility and fruit-only burn history for its candidate"]
    return []


S = "Source/"
MUTANTS = [
    ("Reset all includes constants", S + SETTINGS, "!f.IsLiteral && !f.IsInitOnly &&", "!f.IsInitOnly &&"),
    ("Reset all includes readonly fields", S + SETTINGS, "!f.IsLiteral && !f.IsInitOnly &&", "!f.IsLiteral &&"),
    ("scar ash ignores its switch", S + "PyrelandsFireFront.cs", "if (RM_PyrelandsSettings.ashDustingEnabled)", ""),
    ("scar stamp ignores its switch", S + "PyrelandsFireFront.cs", "if (RM_PyrelandsSettings.freshBurnBonusEnabled)", ""),
    ("roster change is not polled", S + "PyrelandsAshField.cs", "PyrelandsAshFieldPatches.RefreshWeatherIfGateChanged();", ""),
    ("weather refresh misses off transition", S + "PyrelandsAshField.cs", "if (lastWeatherGate != PyrelandsMechanicsGate.On)",
     "if (PyrelandsMechanicsGate.On && lastWeatherGate != PyrelandsMechanicsGate.On)"),
    ("the bonus ignores its switch", S + "PyrelandsAshField.cs",
     "if (!RM_PyrelandsSettings.freshBurnBonusEnabled || burnTick == null", "if (burnTick == null"),
    ("fruit can land on an unburned cell", S + "FireEcologyHook.cs",
     "if (RM_BurnKernel.RecentBurn(false, ash.FruitBurnTickAt(c), now, GenDate.TicksPerDay)\n                    && RM_FireEcoKernel.FruitLandingLegal(",
     "if (RM_FireEcoKernel.FruitLandingLegal("),
    ("fruit scan drops burned neighbours", S + "FireEcologyHook.cs", "i < RM_FireEcoKernel.FruitSpotDx.Length", "i < 1"),
    ("fruit loses history with bonus off", S + "FireEcologyHook.cs", "ash?.StampFruitBurn(pos, Find.TickManager.TicksGame);", "{ }"),
    ("fire clock reads as Tribes-only", "Source/RM_PyrelandsMod.cs", "Fire clock (the biome's fire fronts, flame",
     "Fire clock (flame"),
    ("Scribe default flipped", S + SETTINGS, 'Look(ref burnLineEnabled, "burnLineEnabled", true)', 'Look(ref burnLineEnabled, "burnLineEnabled", false)'),
    ("initializer flipped", S + SETTINGS, "public static bool burnLineEnabled = true;", "public static bool burnLineEnabled = false;"),
    ("world switch shipped on", S + SETTINGS, "public static bool biomeGenerationEnabled = false;", "public static bool biomeGenerationEnabled = true;"),
    ("dry ash 0.6", S + SETTINGS, "public static float ashDryFertility = 0.70f;", "public static float ashDryFertility = 0.60f;"),
    ("Scribe line dropped", S + SETTINGS, 'Scribe_Values.Look(ref ullaiEnabled, "ullaiEnabled", true);', ""),
    ("duplicate Scribe key", S + SETTINGS, '"ullaiHerdSizeMultiplier", 1f', '"ullaiEnabled", 1f'),
    ("reader dropped", S + "RM_TerrainDig.cs", "RM_PyrelandsSettings.sandShovelYieldMultiplier", "1f"),
    ("reader only in a comment", S + "RM_PyrelandsGiants.cs", "RM_PyrelandsSettings.furnaceBeastGiant", "true /* RM_PyrelandsSettings.furnaceBeastGiant */"),
    ("gate dropped at a read site", S + "PlantGrowthStages.cs", GATE, "true"),
    ("switch undeclared from the master", S + SETTINGS, '"burrowOnFireEnabled", "ashWaterFertilityEnabled", "blackRainDousingEnabled",', '"ashWaterFertilityEnabled", "blackRainDousingEnabled",'),
    ("herd thirst undeclared from the master", S + SETTINGS, '"herdThirstEnabled", "fireSenseEnabled"', '"fireSenseEnabled"'),
    ("gate ignores Mod enabled", S + GATE_FILE, "On => RM_PyrelandsSettings.pyrelandsEnabled;", "On => true;"),
    ("shell toggle gates again", S + GATE_FILE, "On => RM_PyrelandsSettings.pyrelandsEnabled;",
     "On => RM_PyrelandsSettings.pyrelandsEnabled && ShellOn;"),
    ("ash-field postfix ungated", S + "PyrelandsAshField.cs", "if (___map == null || !PyrelandsMechanicsGate.On) return;", "if (___map == null) return;"),
    ("black-rain douse ungated", S + "FireEcologyHook.cs", "BlackRainDouseAmount(PyrelandsMechanicsGate.On,", "BlackRainDouseAmount(true,"),
    ("rain swap ungated", S + "PyrelandsNoOrdinaryRain.cs", "black, PyrelandsMechanicsGate.On)", "black, true)"),
    ("slider range excludes its default", S + SETTINGS, "list.Slider(blackRainDousing, 0f, 100f)", "list.Slider(blackRainDousing, 50f, 100f)"),
    # blind challenge cycle 3 (each one stayed green before)
    ("shell toggle kept beside the gate", S + GATE_FILE, "On => RM_PyrelandsSettings.pyrelandsEnabled;",
     "On => RM_PyrelandsSettings.pyrelandsEnabled;\n        public static bool ShellOn => true;"),
    ("gate reads the biome", S + GATE_FILE, "On => RM_PyrelandsSettings.pyrelandsEnabled;",
     "On => RM_PyrelandsSettings.pyrelandsEnabled && Find.CurrentMap?.Biome?.defName == \"RM_Pyrelands\";"),
    ("heat immunity ungated", S + "Patch_FurnaceBeastHeatImmunity.cs", "if (!PyrelandsMechanicsGate.On || !RM_PyrelandsSettings.furnaceThermalEnabled)", "if (false)"),
    ("wind carry ungated", S + "MapComponent_BurnLine.cs", "WindCarries => PyrelandsMechanicsGate.On && RM_PyrelandsSettings.burnLineEnabled", "WindCarries => RM_PyrelandsSettings.burnLineEnabled"),
    ("wind carry ignores its switch", S + "MapComponent_BurnLine.cs", "&& RM_PyrelandsSettings.windCarriesFireEnabled;", ";"),
    ("wind checkbox bound to the burn line", S + SETTINGS, '"The wind carries the fire", ref windCarriesFireEnabled,', '"The wind carries the fire", ref burnLineEnabled,'),
    # blind challenge cycle 4 (each one stayed green before)
    ("burn stamp kernel ignores the master", S + "Kernel/RM_FireEcoKernel.cs", "return pyrelandsEnabled && bonusOn && spawned && !attachedToPawn && scorchable;",
     "return bonusOn && spawned && !attachedToPawn && scorchable;"),
    ("burn stamp caller passes true", S + "FireEcologyHook.cs", "BurnStampMay(PyrelandsMechanicsGate.On,", "BurnStampMay(true,"),
    ("wind patches ignore the wind predicate", S + "FireEcologyHook.cs", "if (burn == null || !burn.WindCarries) return false;", "if (burn == null) return false;"),
    ("dousing kernel ignores the gate", S + "Kernel/RM_FireEcoKernel.cs", "if (!gateOn || !enabled || !exposed", "if (!enabled || !exposed"),
    ("hawk letter kernel ignores the gate", S + "Kernel/RM_FireHawkRewardsKernel.cs", "|| !mechanicsOn ||", "||"),
    # blind challenge cycle 6 (each one stayed green before)
    ("wind tooltip as wide as lit", S + SETTINGS, "as a front whose edges wander", "as a line as wide as what was lit"),
    ("master tooltip drops the sprayer", S + SETTINGS, "the firefoam sprayer carrier's own foam, ", ""),
    ("sprayer carrier ignores its switch", S + "PyrelandsFoamPath.cs", "if (!RM_PyrelandsSettings.sprayerFoamsPathEnabled || SprayerDef == null) return;", "if (SprayerDef == null) return;"),
    ("sprayer carrier needs both", S + "PyrelandsFoamPath.cs", "if (!RM_PyrelandsSettings.sprayerFoamsPathEnabled || SprayerDef == null) return;", "if (!RM_PyrelandsSettings.sprayerFoamsPathEnabled && SprayerDef == null) return;"),
    # in-game visit 8
    ("ember carry outlives the switches", S + "JobDriver_RUT_FireHawkCarryEmber.cs", "this.FailOn(() => !PyrelandsMechanicsGate.On || !RM_PyrelandsSettings.fireHawkSpreadEnabled);", ""),
    ("ember carry outlives the gate", S + "JobDriver_RUT_FireHawkCarryEmber.cs", "!PyrelandsMechanicsGate.On || !RM_PyrelandsSettings.fireHawkSpreadEnabled);", "!RM_PyrelandsSettings.fireHawkSpreadEnabled);"),
    ("ember carry needs both off", S + "JobDriver_RUT_FireHawkCarryEmber.cs", "On || !RM_PyrelandsSettings.fireHawkSpreadEnabled);", "On && !RM_PyrelandsSettings.fireHawkSpreadEnabled);"),
    ("burrow outlives the gate", S + "RM_JobDriver_Burrow.cs", "!PyrelandsMechanicsGate.On || !RM_PyrelandsSettings.burrowOnFireEnabled);", "!RM_PyrelandsSettings.burrowOnFireEnabled);"),
    ("burrow outlives its switch", S + "RM_JobDriver_Burrow.cs", " || !RM_PyrelandsSettings.burrowOnFireEnabled);", ");"),
    ("burrow keeps the hediff on exit", S + "RM_JobDriver_Burrow.cs", "hide.AddFinishAction(() => RemoveBurrowedHediff(pawn));", ""),
    ("furnace keeps stale rest while off", S + "CompFurnaceBedIgnition.cs", "restingTicks = 0;", ""),
    ("fire pace low end is not 0.1.0's", S + SETTINGS, "list.Slider(firePacePercent, 100f, 250f)", "list.Slider(firePacePercent, 150f, 250f)"),
    ("fire pace ships unlike the kernel", S + SETTINGS, "public static int firePacePercent = 200;", "public static int firePacePercent = 150;"),
    ("fire pace kernel max moves", S + "Kernel/RM_BurnKernel.cs", "public const int FirePacePercentMax = 250;", "public const int FirePacePercentMax = 300;"),
    ("fire pace shipped at 0.1.0's", S + "Kernel/RM_BurnKernel.cs", "public const int FirePacePercentDefault = 200;", "public const int FirePacePercentDefault = 100;"),
    ("carry age ignores the fire pace", S + "FireEcologyHook.cs", "?.HitPoints ?? 0, pace);", "?.HitPoints ?? 0, RM_BurnKernel.FirePacePercentDefault);"),
    ("carry wait ignores the fire pace", S + "FireEcologyHook.cs", "RM_BurnKernel.CarryTicks(pace)) return;", "RM_BurnKernel.WindCarryTicks) return;"),
    # bar pyre_smoke_weather_chokes
    ("smoke switch not under the master", S + SETTINGS, ', "smokeWeatherEnabled")\n', ")\n"),
    ("smoke weight ignores its switch", S + "PyrelandsAshField.cs", "RM_PyrelandsSettings.smokeWeatherEnabled, gateOn,", "true, gateOn,"),
    ("smoke weight ignores the gate", S + "PyrelandsAshField.cs", "RM_PyrelandsSettings.smokeWeatherEnabled, gateOn,", "RM_PyrelandsSettings.smokeWeatherEnabled, true,"),
    ("smoke weight ignores the frequency", S + "PyrelandsAshField.cs", "RM_PyrelandsSettings.smokeWeatherFrequency);", "1f);"),
    ("smoke chokes with its switch off", S + "PyrelandsSmokeWeather.cs", " || !RM_PyrelandsSettings.smokeWeatherEnabled) return;", ") return;"),
    ("smoke chokes with the gate off", S + "PyrelandsSmokeWeather.cs", "SmokeSeverityGain(PyrelandsMechanicsGate.On,", "SmokeSeverityGain(true,"),
    ("smoke gain ignores the gate", S + "Kernel/RM_FireEcoKernel.cs", "if (!gateOn || !smokeOn || !breathes", "if (!smokeOn || !breathes"),
    ("smoke frequency ships doubled", S + SETTINGS, "public const float SmokeWeatherFrequencyDefault = 1f;", "public const float SmokeWeatherFrequencyDefault = 2f;"),
    ("smoke slider excludes the default", S + SETTINGS, "list.Slider(smokeWeatherFrequency, 0.25f, 3f)", "list.Slider(smokeWeatherFrequency, 1.5f, 3f)"),
]


def main():
    bad = 0
    for name, ok, det in facts(HERE):
        print("%-10s %s  %s" % (name, "ok  " if ok else "FAIL", det))
        bad += not ok
    tmp = tempfile.mkdtemp(prefix="pyre_settings_mut_")
    red = 0
    try:
        base = os.path.join(tmp, "base")
        shutil.copytree(os.path.join(HERE, "Source"), os.path.join(base, "Source"))
        if not all(ok for _, ok, _ in facts(base)):
            print("FAIL: the unchanged copy is not green")
            return 1
        for i, (label, rel, old, new) in enumerate(MUTANTS):
            m = os.path.join(tmp, "m%d" % i)
            shutil.copytree(base, m)
            p = os.path.join(m, rel)
            t = open(p, errors="replace").read()
            if old not in t:
                print("mutant %-36s ANCHOR MISSING (%r)" % (label, old))
                bad += 1
                continue
            open(p, "w").write(t.replace(old, new))
            fails = [n for n, ok, _ in facts(m) if not ok]
            print("mutant %-36s %s %s" % (label, "red " if fails else "NOT CAUGHT", ",".join(fails)))
            bad += not fails
            red += bool(fails)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if bad:
        print("FAIL: %d fact(s) or mutant(s) wrong" % bad)
        return 1
    print("PASS: every Pyrelands setting scribed, shipped as ruled, read and gated; %d of %d mutants red, the clean copy green"
          % (red, len(MUTANTS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
