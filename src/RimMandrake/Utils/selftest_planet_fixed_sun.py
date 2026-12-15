#!/usr/bin/env python3
"""PLANET_GEOMETRY_WIDEN_SUN_STANDS_STILL: the planet's sun geometry has ONE provider and Sun & Shade reads it.

Offline, source-level (the reader is reflection against RimWorld's def database, which no offline test can load):
  1. WeatherSuite's PlanetGeometryDef declares `public bool fixedSun;` (default false: no def or false = day/night world).
  2. The one shipped PlanetGeometryDef (Ash'karr, RimUtinni) sets <fixedSun>true</fixedSun>.
  3. CreatureBehaviors' RM_PlanetSunGeometry names the def's real full type name, and every field it reflects on
     (AccessTools.Field(geo, "x")) is a field the def declares: a rename on either side would read silently as "no def".
  4. RM_PlanetSunGeometry.cs and the sky-light files (RM_TidalSunGlowMath, RM_TidalSunGlowPatch,
     RM_SunFlareOcclusionPatch, RM_WorldSunPatch) are compiled: each has its own entry in RM_CreatureBehaviors.csproj,
     active in the Release Compile items (EnableDefaultCompileItems is false, and CreatureBehaviors still builds without the patch classes).
  5. Every sun resolver takes E and the bearing through RM_PlanetSunGeometry: ShadeGrid.ResolveSun and
     PinnedSun.ResolveGeometry call TrySunAt and no longer hand a biome extension's substellar point to SunGeometry;
     the world-view sun reads RM_PlanetSunGeometry and does no reflection of its own. Each resolver also USES the outputs:
     E is set once, straight from TrySunAt's elevation (a clamp around it only), the shadow direction is built from its
     bearing, and the resolver never reads the game clock (the sun must not move during play).
  6. The def's point is actually USED: Resolve binds substellarLat/Lon/fixedSun to the def's same-named fields and
     stores their values in the statics (no shadowing local); FixedSun returns the stored flag; SubstellarPoint returns them exactly when `loaded` (the fallback only otherwise); TrySunAt hands
     SubstellarPoint's output, not the fallback, to SunGeometry and derives E = 90 - arc.
  7. The map's sky light follows the fixed sun (inv_sky_light, sun_stands_still): RM_TidalSunGlowMath's glow is
     GlowFromElevation(90 - arc) with an arc of cos(lat) x cos(lon), so it depends on the sun's height alone and is the
     same west and east; the kernel reads no clock. ArcDegrees' C# body is read and evaluated on a 5-degree lat/lon grid
     against acos(cos(lat) x cos(lon)). RM_TidalSunGlowPatch is installed as a postfix on
     GenCelestial.CelestialSunGlow(PlanetTile,int) and, while the tidal lock's patch sits there and the setting is on,
     writes exactly GlowAt(lat, lon, band) over the borrowed lopsided value, with no clock read. Between re-checks the
     lock test returns its last reading, and it re-reads within 10 s; it reads the owners of
     Harmony.GetPatchInfo(target), and `target` is written once. The sun flare is blacked out while the ray from the
     world camera toward the sun hits the planet (radius 100, or the renderer's own radius in 50..200), and the postfix goes on the renderer's
     own Update (written once). Both settings default on, and the dusk-band setting defaults to the owner's 12.
     The glow CURVE follows the sun: GlowFromElevation's C# body is read and evaluated from E -90 to 90 (step 0.01). The
     glow stays in [0, 1], rises with E without jumps, reads day (> DayNightThreshold 0.6f, vanilla IsDaytime) at every
     E >= 0.01, never reads day at E <= 0, is 0 at and below the owner's 12-degree twilight band, and is 1 from
     FullDayElevationDegrees up to the zenith. A body the evaluator cannot read is a failure (fail closed).
     The glow kernel measures its arc from a substellar point fixed in code at (0, 0), so every shipped
     PlanetGeometryDef must put its substellarLat/Lon at (0, 0) too (an omitted field is the C# default 0); otherwise
     the glow's terminator sits off the sun that RM_PlanetSunGeometry gives every other resolver. The flare patch finds
     Planet Atmosphere's renderer by its measured names (type RW_PlanetAtmosphere.PlanetAtmosphereRenderer, fields
     materialSunFlear, sunFlareTexture, planetRadius, shader property sunFlareTexture), each lookup written once.
  8. Pinned-sun biomes clamp their drawn sky (inv_fixed_sun): the pinned E is Mathf.Clamp(rawElev, min, max) of the
     extension, the rendered shadow length is clamped to the extension's render range, and RM_PinnedSunPatches writes
     the pinned vector with the extension's clamped strength after SkyManagerUpdate whenever the pin is active.
Then each check is shown to fire on a planted defect in a temp copy. selftest_planet_fixed_sun_sky.py replays the six
defects of blind look LOOK-DirectSun-blind_round-1-c9b30b against a copy of this file, and
selftest_planet_fixed_sun_glow_curve.py replays the glow-curve defects of blind look LOOK-DirectSun-blind_round-1-6e3ce0,
selftest_planet_fixed_sun_flare_lock.py replays the flare and lock-cache defects of LOOK-DirectSun-blind_round-1-9c0175,
selftest_planet_fixed_sun_wiring.py replays the compile, wiring and arc defects of LOOK-DirectSun-blind_round-1-386152,
and selftest_planet_fixed_sun_glow_point.py replays the glow-point and flare-name defects of LOOK-DirectSun-blind_round-1-5442d9.

    python3 src/RimMandrake/Utils/selftest_planet_fixed_sun.py
"""
import glob
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", ".."))
WS = os.path.join(SRC, "RimMandrake", "WeatherSuite", "Source", "WeatherSuiteHook.cs")
GEO_DIR = os.path.join(SRC, "RimUtinni", "AshkarrWeatherSuite", "Defs")
CB = os.path.join(SRC, "RimMandrake", "CreatureBehaviors", "Source")
READER = os.path.join(CB, "RM_PlanetSunGeometry.cs")
CSPROJ = os.path.join(CB, "RM_CreatureBehaviors.csproj")
SHADE = os.path.join(CB, "RM_MapComponent_ShadeGrid.cs")
PINNED = os.path.join(CB, "RM_MapComponent_PinnedSun.cs")
WORLD = os.path.join(CB, "RM_WorldSunPatch.cs")
GLOW_MATH = os.path.join(CB, "RM_TidalSunGlowMath.cs")
GLOW_PATCH = os.path.join(CB, "RM_TidalSunGlowPatch.cs")
FLARE = os.path.join(CB, "RM_SunFlareOcclusionPatch.cs")
PINNED_PATCHES = os.path.join(CB, "RM_PinnedSunPatches.cs")
SETTINGS = os.path.join(CB, "RM_CreatureBehaviorsMod.cs")
SKY_LIGHT_COMPILED = ("RM_TidalSunGlowMath.cs", "RM_TidalSunGlowPatch.cs", "RM_SunFlareOcclusionPatch.cs", "RM_WorldSunPatch.cs")
CLOCK = r"\b(?:TicksGame|TicksAbs|TickManager|GenLocalDate|GenDate|GenTicks|DateTime|Time\.time|Rand)\b"


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def method_body(src, name):
    """Text of the first method `name(` from its opening brace to the matching close."""
    m = re.search(r"\b" + re.escape(name) + r"\s*\([^)]*\)\s*\{", src)
    if not m:
        return None
    i, depth = m.end() - 1, 0
    for j in range(i, len(src)):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        if depth == 0:
            return src[i:j + 1]
    return None


def strip_cs_comments(text):
    """C# source without // and /* */ comments (string literals kept), so commented-out code never counts."""
    return re.sub(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//[^\n]*',
                  lambda m: m.group(0) if m.group(0).startswith('"') else ("" if m.group(0).startswith("//") else " "),
                  text, flags=re.S)


def check(files):
    """files: dict key -> text (geometry xml is a list of texts). Returns list of failure strings."""
    files = dict(files)
    for key in ("ws", "reader", "shade", "pinned", "world", "glow_math", "glow_patch", "flare", "pinned_patches", "settings"):
        files[key] = strip_cs_comments(files[key])
    fails = []
    ws = files["ws"]
    ns = re.search(r"namespace\s+([\w.]+)", ws)
    cls = re.search(r"public\s+class\s+PlanetGeometryDef\s*:\s*Def\s*\{(.*?)\n    \}", ws, re.S)
    if not ns or not cls:
        return ["ws: PlanetGeometryDef class not found"]
    fields = dict((n, t) for t, n in re.findall(r"public\s+(\w+)\s+(\w+)\s*(?:=[^;]*)?;", cls.group(1)))
    full = ns.group(1) + ".PlanetGeometryDef"
    if fields.get("fixedSun") != "bool":
        fails.append("1 ws: PlanetGeometryDef has no `public bool fixedSun;`")
    elif re.search(r"public\s+bool\s+fixedSun\s*=\s*(?!\s*false\s*;)", cls.group(1)):
        fails.append("1 ws: fixedSun defaults to true; a def that omits it must mean a day/night world")
    elif re.search(r"(?<!public bool )\bfixedSun\s*(?:[|&^]?=(?!=))", cls.group(1)):
        fails.append("1 ws: PlanetGeometryDef assigns fixedSun in its body (a constructor or method); only the XML may set it")

    geos = []
    for text in files["geo"]:
        for d in ET.fromstring(text):
            if d.tag == full or d.tag.endswith("PlanetGeometryDef"):
                geos.append(d)
    if len(geos) != 1:
        fails.append(f"2 geo: {len(geos)} PlanetGeometryDef defs shipped, expected exactly one")
    for d in geos:
        if d.tag != full:
            fails.append(f"2 geo: def tag {d.tag} is not the class's full name {full}")
        if (d.get("Abstract") or "").strip().lower() == "true":
            fails.append(f"2 geo: {d.findtext('defName')} is Abstract, so the def database holds no instance to read")
        if (d.findtext("fixedSun") or "").strip() != "true":
            fails.append(f"2 geo: {d.findtext('defName')} does not set <fixedSun>true</fixedSun> (Ash'karr's sun stands still)")
        # Blind look LOOK-DirectSun-blind_round-1-5442d9: RM_TidalSunGlowMath.ArcDegrees measures from (0, 0), fixed in
        # code (pinned in clause 7). A def at substellarLon 30 put tile (0,-60) on the horizon (glow 0.6) while the
        # glow read full day (1.0), and the check stayed green.
        for f in ("substellarLat", "substellarLon"):
            raw = (d.findtext(f) or "0").strip()
            try:
                val = float(raw)
            except ValueError:
                val = None
            if val != 0.0:
                fails.append(f"7 glow point: {d.findtext('defName')} sets {f} {raw!r}, but RM_TidalSunGlowMath measures the "
                             "glow's arc from (0, 0), so the sky light would not follow the planet's sun")

    rd = files["reader"]
    m = re.search(r'PlanetGeometryDefType\s*=\s*"([^"]+)"', rd)
    if not m or m.group(1) != full:
        fails.append(f"3 reader: PlanetGeometryDefType is {m.group(1) if m else None!r}, not {full!r}")
    reflected = re.findall(r'AccessTools\.Field\(\s*geo\s*,\s*"(\w+)"\s*\)', rd)
    if "fixedSun" not in reflected:
        fails.append("3 reader: RM_PlanetSunGeometry never reads fixedSun")
    for f in ("substellarLat", "substellarLon"):
        if fields.get(f) != "float":
            fails.append(f"3 ws: PlanetGeometryDef.{f} is {fields.get(f)!r}, not float (the reader casts it with (float))")
    for f in reflected:
        if f not in fields:
            fails.append(f"3 reader: reflects on field {f!r}, which PlanetGeometryDef does not declare")

    csproj = re.sub(r"<!--.*?-->", "", files["csproj"], flags=re.S)
    original, compiled = files["release_compile"]
    if files["csproj"] != original:
        # A project plant needs its own MSBuild evaluation. All other plants reuse the real one.
        with tempfile.TemporaryDirectory() as tmp:
            project = os.path.join(tmp, os.path.basename(CSPROJ))
            with open(project, "w", encoding="utf-8") as f:
                f.write(files["csproj"])
            compiled = release_compile(project)
    if "RM_PlanetSunGeometry.cs" not in compiled or '<Compile Include="RM_PlanetSunGeometry.cs" />' not in csproj:
        fails.append("4 csproj: RM_PlanetSunGeometry.cs is not compiled into CreatureBehaviors")
    # The sky-light files: without an entry the patch class is never built, and CreatureBehaviors still builds without
    # it, so the borrowed glow stays, the flare shows through the planet, or the world sun is not pinned (blind look
    # LOOK-DirectSun-blind_round-1-386152).
    for name in SKY_LIGHT_COMPILED:
        if name not in compiled or not re.search(r'<Compile\s+Include="' + re.escape(name) + r'"\s*/>', csproj):
            fails.append("4 csproj: sky-light file " + name + " is not compiled into CreatureBehaviors")

    for key, meth in (("shade", "ResolveSun"), ("pinned", "ResolveGeometry")):
        body = method_body(files[key], meth)
        if body is None:
            fails.append(f"5 {key}: method {meth} not found")
            continue
        if "RM_PlanetSunGeometry.TrySunAt(" not in body:
            fails.append(f"5 {key}: {meth} does not take E and the bearing from RM_PlanetSunGeometry.TrySunAt")
        # The fallback point is the caller's own (a pinned sky's substellar point, or Ash'karr's 0,0 in the shade grid since
        # DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES); what this pins is the order (tile, lat, lon, out E, out bearing).
        call = re.search(r"RM_PlanetSunGeometry\.TrySunAt\(\s*map\.Tile\s*,\s*[\w.]*[Ll]at\w*\s*,\s*[\w.]*[Ll]on\w*\s*,"
                         r"\s*out\s+float\s+(\w+)\s*,\s*out\s+float\s+(\w+)\s*\)", body)
        if not call or not re.search("elev", call.group(1), re.I) or not re.search("bearing", call.group(2), re.I):
            fails.append(f"5 {key}: {meth}'s TrySunAt call is not (map.Tile, lat, lon, out <elevation>, out <bearing>) in that order")
        elif re.search(r"\b(?:" + call.group(1) + "|" + call.group(2) + r")\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)", body[call.end():]):
            fails.append(f"5 {key}: {meth} overwrites TrySunAt's E or bearing after receiving them")
        if call:
            # The outputs must also be USED: E is set once, straight from TrySunAt's elevation (only a clamp around it),
            # and the shadow direction is built from TrySunAt's bearing. Without this, a resolver could call TrySunAt and
            # then take E or the bearing from the fallback point, and the map's sun would not be the planet's.
            elev, bear = call.group(1), call.group(2)
            after = strip_cs_comments(body[call.end():])
            target, dirv = {"shade": ("sunElevationDeg", "sunShadowDir"), "pinned": ("elevationDegrees", "shadowDirection")}[key]
            sets = re.findall(r"\b" + target + r"\s*=(?!=)\s*([^;]+);", after)
            if len(sets) != 1 or not re.match(r"[\w.]+\(\s*" + elev + r"\s*[,)]", sets[0].strip()):
                fails.append(f"5 {key}: {meth}'s E is not set once, straight from TrySunAt's {elev} ({target} = {sets})")
            bm = re.search(r"\bfloat\s+(\w+)\s*=\s*" + bear + r"\s*\*\s*Mathf\.Deg2Rad\s*;", after)
            if not bm or not re.search(r"\b" + dirv + r"\s*=\s*new\s+Vector2\(\s*-Mathf\.Sin\(\s*" + bm.group(1)
                                       + r"\s*\)\s*,\s*-Mathf\.Cos\(\s*" + bm.group(1) + r"\s*\)\s*\)\s*;", after):
                fails.append(f"5 {key}: {meth}'s bearing does not build {dirv} from TrySunAt's {bear}")
        if re.search(r"\b(?:TicksGame|TicksAbs|TickManager|GenLocalDate|GenDate)\b", strip_cs_comments(body)):
            fails.append(f"5 {key}: {meth} reads the game clock, so the map's sun could move during play")
        if re.search(r"SunGeometry\([^;]*ext\.substellar", body):
            fails.append(f"5 {key}: {meth} still hands the biome extension's substellar point to SunGeometry")
    if not re.search(r"private\s+static\s+Vector3\?\s+pinned\s*;", files["world"]):
        fails.append("5 world: the cache is not declared `private static Vector3? pinned;` (must start empty)")
    if len(re.findall(r"\bpinned\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)", files["world"])) != 1:
        fails.append("5 world: `pinned` is assigned somewhere other than PinnedDirection's one store")
    if not re.search(r"\[StaticConstructorOnStartup\]\s*public\s+static\s+class\s+RM_WorldSunPatch\b", files["world"]):
        fails.append("5 world: RM_WorldSunPatch is not [StaticConstructorOnStartup], so its postfix is never installed")
    if not re.search(r"AccessTools\.Method\(\s*typeof\(\s*GenCelestial\s*\)\s*,\s*nameof\(\s*GenCelestial\.CurSunPositionInWorldSpace\s*\)\s*\)"
                     r"[\s\S]*?\.Patch\(\s*target\s*,\s*postfix\s*:\s*new\s+HarmonyMethod\(\s*typeof\(\s*RM_WorldSunPatch\s*\)\.GetMethod\(\s*nameof\(\s*Postfix_CurSunPositionInWorldSpace\s*\)\s*\)",
                     files["world"]):
        fails.append("5 world: the static constructor does not patch GenCelestial.CurSunPositionInWorldSpace with Postfix_CurSunPositionInWorldSpace")
    post = method_body(files["world"], "Postfix_CurSunPositionInWorldSpace")
    if post is None or not re.match(r"\{\s*if\s*\(\s*!\s*RM_WorldStarsMath\.PinsWorldSun\(\s*RM_CreatureBehaviorsSettings\.worldSunPinned\s*,\s*Current\.ProgramState\s*==\s*ProgramState\.Playing\s*\)\s*\)"
                                     r"\s*\{\s*return\s*;\s*\}\s*__result\s*=\s*PinnedDirection\(\)\s*;\s*\}$", post):
        fails.append("5 world: the world-sun postfix is not `if (!PinsWorldSun(setting, Playing)) return; __result = PinnedDirection();`")
    world = method_body(files["world"], "PinnedDirection")
    if world is None or "RM_PlanetSunGeometry." not in world:
        fails.append("5 world: PinnedDirection does not read RM_PlanetSunGeometry")
    elif not re.search(r"if\s*\(\s*RM_PlanetSunGeometry\.Loaded\s*\)\s*\{\s*RM_PlanetSunGeometry\.SubstellarPoint\(\s*0f\s*,\s*0f\s*,\s*out\s+lat\s*,\s*out\s+lon\s*\)\s*;"
                       r"\s*source\s*=[^;]*;\s*\}\s*else\s*\{\s*foreach\s*\(\s*BiomeDef\b", world):
        fails.append("5 world: PinnedDirection does not take (lat, lon) from RM_PlanetSunGeometry.SubstellarPoint when a def is loaded, with the biome fallback only in the else")
    elif not re.match(r"\{\s*if\s*\(\s*pinned\.HasValue\s*\)\s*return\s+pinned\.Value\s*;\s*float\s+lat\s*=\s*0f\s*,\s*lon\s*=\s*0f\s*;", world):
        fails.append("5 world: PinnedDirection does not open with `if (pinned.HasValue) return pinned.Value; float lat = 0f, lon = 0f;`")
    elif not re.search(r"\}\s*catch\s*\(\s*Exception\s+e\s*\)\s*\{[^{}]*\}\s*RM_WorldStarsMath\.SubstellarDirection\(", world):
        fails.append("5 world: something runs between the try/catch and SubstellarDirection (it could overwrite the def's lat/lon)")
    elif not re.search(r"SubstellarDirection\(\s*lat\s*,\s*lon\s*,\s*out\s+float\s+x\s*,\s*out\s+float\s+y\s*,\s*out\s+float\s+z\s*\)\s*;"
                       r"\s*pinned\s*=\s*new\s+Vector3\(\s*x\s*,\s*y\s*,\s*z\s*\)\s*;\s*Log\.Message\([^;]*\)\s*;\s*return\s+pinned\.Value\s*;\s*\}$", world):
        fails.append("5 world: PinnedDirection does not hand (lat, lon) to SubstellarDirection and return new Vector3(x, y, z)")
    elif "GetTypeInAnyAssembly" in world or "AccessTools.Field" in world:
        fails.append("5 world: PinnedDirection reflects on the geometry def itself (a second reader)")

    for f in reader_use_fails(rd):
        fails.append(f)
    fails += sky_light_fails(files)
    fails += pinned_sky_fails(files)
    return fails


def ws(pat):
    """A literal C# snippet as a regex: any run of whitespace matches any whitespace, and none is also allowed
    around punctuation."""
    out = []
    for tok in re.findall(r"\w+|\s+|.", pat):
        out.append(r"\s*" if tok.isspace() else re.escape(tok))
    return r"\s*".join(x for x in out if x != r"\s*")


def f32(x):
    """x rounded to a C# float (IEEE single)."""
    return struct.unpack("f", struct.pack("f", float(x)))[0]


def cs_acos(x):
    """C#'s Math.Acos: NaN outside [-1, 1] (Python's math.acos raises instead)."""
    return math.acos(x) if -1.0 <= x <= 1.0 else float("nan")


CS_TOKEN = re.compile(r"\s*(?:(\d+\.\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?|\d+(?:[eE][-+]?\d+)?)([fFdD]?)"
                      r"|([A-Za-z_][\w.]*)|(<=|>=|==|!=|&&|\|\||[-+*/<>!(){};=,?:]))")
CS_FUNCS = {"Math.Sin": "math.sin", "Math.Cos": "math.cos", "Math.Tan": "math.tan", "Math.Sqrt": "math.sqrt",
            "Math.Acos": "_acos", "Math.Abs": "abs", "Math.Min": "min", "Math.Max": "max", "Math.PI": "math.pi"}
CS_TYPES = ("double", "float", "var")


def cs_function(body, params, consts):
    """A Python callable for a C# method body of plain float maths: blocks, if/else, typed or bare assignments and
    returns, over params, locals, the class's consts and Math.*. Anything else raises ValueError, so a body this
    reader cannot follow fails the check instead of passing it."""
    toks, i = [], 0
    while i < len(body):
        m = CS_TOKEN.match(body, i)
        if not m or m.end() == i:
            if body[i:].strip() == "":
                break
            raise ValueError("unreadable text at " + repr(body[i:i + 20]))
        num, suf, name, op = m.groups()
        toks.append(("num", num, suf.lower()) if num else ("id", name) if name else ("op", op))
        i = m.end()
    names = {p: t for p, t in params}
    pos = [0]

    def peek(k=0):
        return toks[pos[0] + k] if pos[0] + k < len(toks) else ("eof", "")

    def take(want=None):
        t = peek()
        if want is not None and t[1] != want:
            raise ValueError("expected %r, got %r" % (want, t[1]))
        pos[0] += 1
        return t

    def expr(stop):
        out, depth = [], 0
        while True:
            t = peek()
            if t[0] == "eof":
                raise ValueError("unterminated expression")
            if t[0] == "op" and depth == 0 and t[1] in stop:
                return " ".join(out)
            take()
            if t[0] == "num":
                out.append("_f32(%s)" % t[1] if t[2] == "f" else t[1])
            elif t[0] == "id":
                if t[1] in CS_FUNCS:
                    out.append(CS_FUNCS[t[1]])
                elif t[1] in names:
                    out.append(t[1])
                elif t[1] in consts:
                    out.append(repr(consts[t[1]]))
                else:
                    raise ValueError("unknown name " + t[1])
            else:
                o = t[1]
                if o == "(" and peek()[1] in ("float", "double") and peek(1)[1] == ")":
                    cast = take()[1]
                    take(")")
                    out.append("_f32" if cast == "float" else "float")
                    continue
                if o in ("?", ":", "=", ";", "{", "}"):
                    raise ValueError("unsupported operator " + o)
                depth += {"(": 1, ")": -1}.get(o, 0)
                out.append({"&&": "and", "||": "or", "!": "not"}.get(o, o))

    def stmt(ind):
        t = peek()
        pad = "    " * ind
        if t[1] == "{":
            take("{")
            lines = []
            while peek()[1] != "}":
                lines += stmt(ind)
            take("}")
            return lines or [pad + "pass"]
        if t == ("id", "if"):
            take()
            take("(")
            cond = expr((")",))
            take(")")
            lines = [pad + "if %s:" % cond] + stmt(ind + 1)
            if peek() == ("id", "else"):
                take()
                lines += [pad + "else:"] + stmt(ind + 1)
            return lines
        if t == ("id", "return"):
            take()
            e = expr((";",))
            take(";")
            return [pad + "return " + e]
        typ = None
        if t == ("id", "const") and peek(1)[0] == "id" and peek(1)[1] in CS_TYPES:
            take()
            t = peek()
        if t[0] == "id" and t[1] in CS_TYPES and peek(1)[0] == "id":
            typ = take()[1]
        n = take()
        if n[0] != "id" or (typ is None and n[1] not in names):
            raise ValueError("unsupported statement at " + repr(n[1]))
        if typ is not None:
            names[n[1]] = typ
        take("=")
        e = expr((";",))
        take(";")
        return [pad + "%s = %s" % (n[1], "_f32(%s)" % e if names[n[1]] == "float" else e)]

    lines = stmt(1)
    if pos[0] != len(toks):
        raise ValueError("text after the body")
    src = "def _fn(%s):\n" % ", ".join(p for p, _ in params) + "\n".join(lines) + "\n"
    env = {"_f32": f32, "_acos": cs_acos, "math": math, "__builtins__": {"abs": abs, "min": min, "max": max, "float": float}}
    exec(src, env)
    return env["_fn"]


def arc_value_fails(body):
    """Clause 7, the arc VALUE: E = 90 - arc is the sun's real height only if ArcDegrees is the great-circle arc
    acos(cos(lat) x cos(lon)). Its text alone does not say so: a later write to c (blind look
    LOOK-DirectSun-blind_round-1-386152: `c = c + 0.05;`) moves the terminator ~3 degrees and lights the night side."""
    try:
        arc = cs_function(body, [("latDeg", "double"), ("lonDeg", "double")], {})
        off = []
        for lat in range(-90, 91, 5):
            for lon in range(-180, 181, 5):
                want = math.degrees(math.acos(max(-1.0, min(1.0, math.cos(math.radians(lat)) * math.cos(math.radians(lon))))))
                got = float(arc(float(lat), float(lon)))
                if not abs(got - want) <= 1e-6:  # NaN (C#'s Math.Acos outside [-1, 1]) is off too
                    off.append((lat, lon, want, got))
    except Exception as e:  # an unreadable body fails closed
        return ["7 glow arc: cannot evaluate ArcDegrees' body (%s), so the sun's height is unchecked" % e]
    if off:
        lat, lon, want, got = off[0]
        return ["7 glow arc: ArcDegrees(%d, %d) is %r, not the great-circle arc %.4f (%d of 2701 grid tiles off), so the "
                "light does not follow the sun's real height" % (lat, lon, got, want, len(off))]
    return []


def glow_curve_fails(gm, body):
    """Clause 7, the glow CURVE: the sky light follows the sun (day side day, night side night, brighter as it climbs)."""
    consts = {n: f32(v) if t == "float" else float(v) for t, n, v in
              re.findall(r"public\s+const\s+(float|double)\s+(\w+)\s*=\s*([-\d.]+)[fFdD]?\s*;", gm)}
    thr, band, full = (consts.get(k) for k in ("DayNightThreshold", "DefaultTwilightBandDegrees", "FullDayElevationDegrees"))
    fails = []
    if thr != f32(0.6):
        fails.append("7 glow curve: DayNightThreshold is %r, not 0.6f (vanilla GenCelestial.IsDaytime is glow > 0.6)" % thr)
    if band != 12.0:
        fails.append("7 glow curve: DefaultTwilightBandDegrees is %r, not the owner's 12 (card 2026-10-20)" % band)
    if full is None or not 0.0 < full <= 90.0:
        fails.append("7 glow curve: FullDayElevationDegrees is %r, not in (0, 90]" % full)
    if fails:
        return fails
    try:
        glow = cs_function(body, [("elevationDeg", "double"), ("twilightBandDegrees", "float")], consts)
        es = [k / 100.0 for k in range(-9000, 9001)]
        gs = [float(glow(e, f32(band))) for e in es]
    except Exception as e:  # an unreadable body fails closed
        return ["7 glow curve: cannot evaluate GlowFromElevation's body (%s), so the curve is unchecked" % e]
    bad = [(e, g) for e, g in zip(es, gs) if not 0.0 <= g <= 1.0]
    if bad:
        fails.append("7 glow curve: glow leaves [0, 1] (E=%g glow=%r)" % bad[0])
    drops = [(es[k + 1], gs[k], gs[k + 1]) for k in range(len(gs) - 1) if gs[k + 1] < gs[k] - 1e-7]
    if drops:
        fails.append("7 glow curve: glow falls as the sun climbs (E=%g: %r -> %r), so the light does not follow the sun" % drops[0])
    jumps = [(es[k + 1], gs[k + 1] - gs[k]) for k in range(len(gs) - 1) if abs(gs[k + 1] - gs[k]) > 0.01]
    if jumps:
        fails.append("7 glow curve: glow jumps by %r at E=%g (the curve breaks)" % (jumps[0][1], jumps[0][0]))
    dark_day = [(e, g) for e, g in zip(es, gs) if e >= 0.01 and not g > thr]
    if dark_day:
        fails.append("7 glow curve: the day side reads night (E=%g glow=%r is not > DayNightThreshold)" % dark_day[0])
    lit_night = [(e, g) for e, g in zip(es, gs) if e <= 0.0 and g > thr]
    if lit_night:
        fails.append("7 glow curve: the night side reads day (E=%g glow=%r > DayNightThreshold)" % lit_night[0])
    not_dark = [(e, g) for e, g in zip(es, gs) if e <= -band and g != 0.0]
    if not_dark:
        fails.append("7 glow curve: deep night is not dark (E=%g glow=%r at or below the twilight band)" % not_dark[0])
    not_full = [(e, g) for e, g in zip(es, gs) if e >= full and g != 1.0]
    if not_full:
        fails.append("7 glow curve: the sun high in the sky is not full glow (E=%g glow=%r)" % not_full[0])
    return fails


def sky_light_fails(files):
    """Clause 7: the sky light is the fixed sun's (glow kernel, glow postfix, flare, settings)."""
    fails = []
    gm, gp, fl, st = files["glow_math"], files["glow_patch"], files["flare"], files["settings"]
    # Kernel: glow is a function of E alone, E = 90 - arc, and the arc is even in longitude and latitude.
    if not re.search(ws("public static float GlowAt(double latDeg, double lonDeg, float twilightBandDegrees)"
                        " => GlowFromElevation(90.0 - ArcDegrees(latDeg, lonDeg), twilightBandDegrees);"), gm):
        fails.append("7 glow: GlowAt is not exactly GlowFromElevation(90.0 - ArcDegrees(latDeg, lonDeg), band), "
                     "so the glow may not be a function of the sun's height alone")
    arc = method_body(gm, "ArcDegrees")
    if arc is None or not re.search(ws("double c = Math.Cos(latDeg * d2r) * Math.Cos(lonDeg * d2r);"), arc) \
            or not re.search(ws("return Math.Acos(c) / d2r;"), arc) \
            or len(re.findall(r"\blonDeg\b", arc)) != 1 or len(re.findall(r"\blatDeg\b", arc)) != 1:
        fails.append("7 glow: ArcDegrees is not acos(cos(lat) x cos(lon)) with each of lat and lon read once, "
                     "so west and east (or north and south) may differ")
    if arc is not None:
        fails += arc_value_fails(arc)
    gfe = re.search(ws("public static float GlowFromElevation(double elevationDeg, float twilightBandDegrees)"), gm)
    body = method_body(gm, "GlowFromElevation")
    if not gfe or body is None:
        fails.append("7 glow: GlowFromElevation(double elevationDeg, float twilightBandDegrees) not found")
    elif re.search(r"\b(?:latDeg|lonDeg|longLat|tile)\b", body):
        fails.append("7 glow: GlowFromElevation reads a position, not the sun's height alone")
    if gfe and body is not None:
        fails += glow_curve_fails(gm, body)
    if re.search(CLOCK, gm):
        fails.append("7 glow: RM_TidalSunGlowMath reads a clock or a random source, so the sky light could move during play")
    # Postfix: installed on CelestialSunGlow(PlanetTile,int); writes GlowAt over the borrowed value.
    if not re.search(r"\[StaticConstructorOnStartup\]\s*public\s+static\s+class\s+RM_TidalSunGlowPatch\b", gp):
        fails.append("7 glow patch: RM_TidalSunGlowPatch is not [StaticConstructorOnStartup], so its postfix is never installed")
    if not re.search(ws("target = AccessTools.Method(typeof(GenCelestial), nameof(GenCelestial.CelestialSunGlow),"
                        " new[] { typeof(PlanetTile), typeof(int) });"), gp) \
            or not re.search(ws(".Patch(target, postfix: new HarmonyMethod(typeof(RM_TidalSunGlowPatch),"
                                " nameof(Postfix_CelestialSunGlow)));"), gp):
        fails.append("7 glow patch: the static constructor does not patch GenCelestial.CelestialSunGlow(PlanetTile,int) "
                     "with Postfix_CelestialSunGlow")
    if len(re.findall(r"(?<![\w.])target\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)", gp)) != 1:
        fails.append("7 glow patch: `target` is written somewhere other than its one CelestialSunGlow(PlanetTile,int) lookup, "
                     "so the postfix may go on another method")
    post = method_body(gp, "Postfix_CelestialSunGlow")
    want = ws("{ if (!RM_CreatureBehaviorsSettings.tidalSunGlowByGeometry || !TidalLockActive()) return;"
              " try { if (Find.WorldGrid == null) return; Vector2 longLat = Find.WorldGrid.LongLatOf(tile);"
              " __result = RM_TidalSunGlowMath.GlowAt(longLat.y, longLat.x, RM_CreatureBehaviorsSettings.tidalTwilightBandDegrees); }"
              " catch (Exception e) {") + r"[^{}]*\}\s*\}$"
    if not re.search(ws("public static void Postfix_CelestialSunGlow(PlanetTile tile, ref float __result)"), gp):
        fails.append("7 glow patch: signature is not Postfix_CelestialSunGlow(PlanetTile tile, ref float __result)")
    if post is None or not re.match(want, post):
        fails.append("7 glow patch: the postfix is not `if (!setting || !TidalLockActive()) return; ... "
                     "__result = GlowAt(longLat.y, longLat.x, band);`, so the borrowed lopsided light may stay")
    if post is not None and re.search(CLOCK, post):
        fails.append("7 glow patch: the postfix reads the game clock, so the sky light could move during play")
    lock = method_body(gp, "TidalLockActive")
    if not re.search(ws('public const string TidalLockHarmonyId = "7f.alienworlds.tidallylocked";'), gp) or lock is None \
            or not re.search(ws("if (owner == TidalLockHarmonyId) { active = true; break; }"), lock) \
            or not re.search(ws("lockActive = active;"), lock) or not re.search(ws("return active; }") + "$", lock):
        fails.append("7 glow patch: TidalLockActive does not report true exactly while the tidal lock's patch sits on the method")
    # The cached branch answers every call between re-checks (blind look LOOK-DirectSun-blind_round-1-9c0175): it must
    # return the last reading, re-read within 10 s, and nothing else may write the cache.
    elif not re.search(ws("Patches info = target == null ? null : Harmony.GetPatchInfo(target);"
                          " if (info != null) { foreach (string owner in info.Owners) {"), lock):
        fails.append("7 glow patch: TidalLockActive does not read the owners of Harmony.GetPatchInfo(target), "
                     "so the tidal lock's patch may never be seen")
    elif not re.match(ws("{ int now = Environment.TickCount; if (checkedOnce && now - nextCheckMs < 0) return lockActive;"
                         " bool active = false;"), lock):
        fails.append("7 glow patch: TidalLockActive does not open with `int now = Environment.TickCount; "
                     "if (checkedOnce && now - nextCheckMs < 0) return lockActive;`, so between re-checks the borrowed glow may stay")
    else:
        nxt = re.search(r"\bnextCheckMs\s*=\s*now\s*\+\s*(\d+)\s*;\s*checkedOnce\s*=\s*true\s*;\s*return\s+active\s*;\s*\}$", lock)
        writes = [(n, len(re.findall(r"(?<![\w.])" + n + r"\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)", gp)))
                  for n in ("lockActive", "nextCheckMs", "checkedOnce")]
        if not nxt or not 0 < int(nxt.group(1)) <= 10000:
            fails.append("7 glow patch: TidalLockActive does not end with `nextCheckMs = now + N; checkedOnce = true; return active;` "
                         "with N in (0, 10000] ms, so the lock state may go stale")
        elif writes != [("lockActive", 1), ("nextCheckMs", 2), ("checkedOnce", 1)]:
            fails.append("7 glow patch: the lock cache is written somewhere other than TidalLockActive's one store (%s)" % writes)
    # Flare: blacked out while the camera-to-sun ray hits the planet.
    if not re.search(r"\[StaticConstructorOnStartup\]\s*public\s+static\s+class\s+RM_SunFlareOcclusionPatch\b", fl) \
            or not re.search(ws(".Patch(update, postfix: new HarmonyMethod(typeof(RM_SunFlareOcclusionPatch), nameof(Postfix_Update)));"), fl):
        fails.append("7 flare: RM_SunFlareOcclusionPatch does not install Postfix_Update on the renderer's Update")
    if not re.search(ws('MethodInfo update = AccessTools.Method(t, "Update");'), fl) \
            or len(re.findall(r"(?<![\w.])update\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)", fl)) != 1:
        fails.append("7 flare: `update` is not the renderer's own Update, written once, so the flare postfix may never run")
    # The renderer and its members are found by the names measured live 2026-10-20 in RW_PlanetAtmosphere (blind look
    # LOOK-DirectSun-blind_round-1-5442d9: a renamed type made the patch return silently, a renamed material field made
    # it bail, and the check stayed green). Each lookup is written once, so a later write cannot redirect it.
    for snip, why in (('Type t = AccessTools.TypeByName("RW_PlanetAtmosphere.PlanetAtmosphereRenderer");', "renderer type"),
                      ('fMaterial = AccessTools.Field(t, "materialSunFlear");', "flare material field"),
                      ('fTexture = AccessTools.Field(t, "sunFlareTexture");', "flare texture field"),
                      ('fRadius = AccessTools.Field(t, "planetRadius");', "planet radius field"),
                      ('private static readonly int propFlare = Shader.PropertyToID("sunFlareTexture");', "flare shader property")):
        if not re.search(ws(snip), fl):
            fails.append("7 flare: the " + why + " is not Planet Atmosphere's measured name (`" + snip + "` missing), "
                         "so the flare patch may never find the renderer")
    for n in ("t", "fMaterial", "fTexture", "fRadius"):
        if len(re.findall(r"(?<![\w.])" + n + r"\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)", fl)) != 1:
            fails.append("7 flare: `" + n + "` is written somewhere other than its one lookup by name")
    fu = method_body(fl, "Postfix_Update") or ""
    # The occluder, the eye and the guard around the ray test decide whether the flare can hide at all (blind look
    # LOOK-DirectSun-blind_round-1-9c0175: a 0.001 radius or a guard that is never true left the flare always on).
    for snip, why in (("Material mat = fMaterial.GetValue(__instance) as Material;", "does not read the flare material it looked up"),
                      ("Texture own = fTexture.GetValue(__instance) as Texture;", "does not read the flare texture it looked up"),
                      ("bool hide = false;", "starts hidden"),
                      ("if (RM_CreatureBehaviorsSettings.sunFlareHiddenBehindPlanet && Find.World != null)", "is not gated on the setting alone"),
                      ("Camera cam = Find.WorldCamera; if (cam != null) { float r = 100f;", "does not start the ray at the world camera with the planet's default radius 100"),
                      ("if (fRadius != null && fRadius.GetValue(__instance) is float pr && pr > 50f && pr < 200f) r = pr;",
                       "does not take the renderer's own planet radius (sane range 50..200 only)"),
                      ("Vector3 sun = GenCelestial.CurSunPositionInWorldSpace();", "does not aim at the world's sun"),
                      ("if (sun.sqrMagnitude > 1e-8f) hide = RayHitsPlanet(cam.transform.position, sun.normalized, r);",
                       "does not hide by the camera-to-sun ray whenever the sun has a direction"),
                      ("Texture want = hide ? (Texture)Texture2D.blackTexture : own;", "does not black the flare when hidden"),
                      ("if (mat.GetTexture(propFlare) != want) mat.SetTexture(propFlare, want);", "does not write the texture")):
        if not re.search(ws(snip), fu):
            fails.append("7 flare: Postfix_Update " + why + " (`" + snip + "` missing)")
    if len(re.findall(r"\bhide\s*(?:[|&^]?=(?!=))", fu)) != 2:
        fails.append("7 flare: `hide` is set somewhere other than its declaration and the ray test")
    if len(re.findall(r"(?<![\w.])r\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)", fu)) != 2:
        fails.append("7 flare: the planet radius `r` is set somewhere other than its default and the renderer's radius")
    ray = method_body(fl, "RayHitsPlanet")
    if ray is None or not re.match(ws("{ float b = Vector3.Dot(eye, dir); float c = eye.sqrMagnitude - r * r;"
                                      " if (c <= 0f) return false; if (b >= 0f) return false; return b * b - c > 0f; }") + "$", ray):
        fails.append("7 flare: RayHitsPlanet is not the ray-sphere test (eye outside, planet in front, discriminant > 0)")
    for name in ("tidalSunGlowByGeometry", "sunFlareHiddenBehindPlanet"):
        if not re.search(r"public\s+static\s+bool\s+" + name + r"\s*=\s*true\s*;", st) \
                or not re.search(ws('Scribe_Values.Look(ref ' + name + ', "' + name + '", true);'), st):
            fails.append("7 settings: " + name + " does not default on (field and Scribe), so a new game keeps the borrowed sky")
    if not re.search(ws("public static float tidalTwilightBandDegrees = RM_TidalSunGlowMath.DefaultTwilightBandDegrees;"), st) \
            or not re.search(ws('Scribe_Values.Look(ref tidalTwilightBandDegrees, "tidalTwilightBandDegrees",'
                                ' RM_TidalSunGlowMath.DefaultTwilightBandDegrees);'), st):
        fails.append("7 settings: tidalTwilightBandDegrees does not default to RM_TidalSunGlowMath.DefaultTwilightBandDegrees "
                     "(field and Scribe), so the game's dusk band is not the owner's 12 degrees")
    return fails


def pinned_sky_fails(files):
    """Clause 8: a pinned-sun biome clamps its drawn sky."""
    fails = []
    pn, pp = files["pinned"], files["pinned_patches"]
    res = method_body(pn, "ResolveGeometry") or ""
    if not re.search(ws("elevationDegrees = Mathf.Clamp(rawElev, ext.minElevationDegrees, ext.maxElevationDegrees);"), res):
        fails.append("8 pinned: ResolveGeometry does not clamp E to [ext.minElevationDegrees, ext.maxElevationDegrees]")
    rsv = re.search(r"public\s+Vector2\s+RenderedShadowVector\s*\{\s*get\s*(\{.*?\n            \})", pn, re.S)
    if not rsv or not re.search(ws("float length = Mathf.Clamp(ShadowLengthPerHeight * ext.renderLengthScale,"
                                   " ext.minRenderLength, ext.maxRenderLength); return shadowDirection * length;"), rsv.group(1)):
        fails.append("8 pinned: RenderedShadowVector does not clamp the drawn shadow length to [ext.minRenderLength, ext.maxRenderLength]")
    if not re.search(r"\[StaticConstructorOnStartup\]\s*public\s+static\s+class\s+RM_PinnedSunPatches\b", pp) \
            or not re.search(ws("AccessTools.Method(typeof(SkyManager), nameof(SkyManager.SkyManagerUpdate))"), pp) \
            or not re.search(ws("harmony.Patch(target, postfix: new HarmonyMethod(typeof(RM_PinnedSunPatches), nameof(Postfix_SkyManagerUpdate)));"), pp):
        fails.append("8 pinned patch: Postfix_SkyManagerUpdate is not installed on SkyManager.SkyManagerUpdate")
    post = method_body(pp, "Postfix_SkyManagerUpdate")
    want = ws("{ try { if (___map == null || ___map != Find.CurrentMap || ___map.gameConditionManager.IsAlwaysDarkOutside) { return; }"
              " RM_MapComponent_PinnedSun pin = RM_MapComponent_PinnedSun.For(___map); if (pin == null || !pin.PinsShadow) { return; }"
              " Vector2 v = pin.RenderedShadowVector; float strength = pin.IsActive ? Mathf.Clamp01(pin.Extension.shadowStrength) : 1f;"
              " Shader.SetGlobalVector(ShaderPropertyIDs.MapSunLightDirection, new Vector4(v.x, 0f, v.y, strength)); }"
              " catch (Exception e) {") + r"[^{}]*\}\s*\}$"
    if post is None or not re.match(want, post):
        fails.append("8 pinned patch: Postfix_SkyManagerUpdate does not write the pinned vector with the clamped strength "
                     "whenever the pin holds the shadow on the current map (full opacity on a shadow-only pin)")
    return fails


def reader_use_fails(rd):
    """Clause 6: the def's substellar point flows from the def's fields to SunGeometry."""
    fails = []
    res = method_body(rd, "Resolve") or ""
    for typ, name in (("bool", "resolved"), ("bool", "loaded"), ("float", "substellarLat"), ("float", "substellarLon"),
                      ("bool", "fixedSun"), ("string", "defName")):
        if not re.search(r"private\s+static\s+" + typ + r"\s+" + name + r"\s*;", rd):
            fails.append(f"6 reader: static `{name}` is not declared `private static {typ} {name};` (no initializer)")
    if not re.match(r"\{\s*if\s*\(\s*resolved\s*\)\s*\{\s*return\s*;\s*\}\s*resolved\s*=\s*true\s*;", res):
        fails.append("6 reader: Resolve does not open with the read-once guard (if (resolved) return; resolved = true;)")
    flow = (r"Type\s+geo\s*=\s*GenTypes\.GetTypeInAnyAssembly\(\s*PlanetGeometryDefType\s*\)\s*;\s*if\s*\(\s*geo\s*==\s*null\s*\)\s*\{\s*return\s*;\s*\}",
            r"if\s*\(\s*fLat\s*==\s*null\s*\|\|\s*fLon\s*==\s*null\s*\)\s*\{[^{}]*return\s*;\s*\}",
            r"foreach\s*\(\s*Def\s+d\s+in\s+GenDefDatabase\.GetAllDefsInDatabaseForDef\(\s*geo\s*\)\s*\)\s*\{"
            r"\s*substellarLat\s*=\s*\(float\)\s*fLat\.GetValue\(\s*d\s*\)\s*;\s*substellarLon\s*=\s*\(float\)\s*fLon\.GetValue\(\s*d\s*\)\s*;"
            r"\s*fixedSun\s*=\s*fFixed\s*!=\s*null\s*&&\s*\(bool\)\s*fFixed\.GetValue\(\s*d\s*\)\s*;\s*defName\s*=\s*d\.defName\s*;"
            r"\s*loaded\s*=\s*true\s*;\s*break\s*;\s*\}")
    if not re.search(r'FieldInfo\s+fFixed\s*=\s*AccessTools\.Field\(\s*geo\s*,\s*"fixedSun"\s*\)\s*;\s*if\s*\(\s*fLat\s*==\s*null\s*\|\|\s*fLon\s*==\s*null\s*\)\s*\{[^{}]*return\s*;\s*\}\s*foreach\b', res):
        fails.append("6 reader: Resolve does not go straight from the field lookups through the missing-field guard into the def loop")
    if len(re.findall(r"\breturn\b", res)) != 3:
        fails.append(f"6 reader: Resolve has {res.count('return')} returns, expected 3 (read-once, no type, no fields)")
    for i, pat in enumerate(flow):
        if not re.search(pat, res):
            fails.append(("6 reader: Resolve's type lookup guard is not `if (geo == null) return;`",
                          "6 reader: Resolve's missing-field guard is not `if (fLat == null || fLon == null) ... return;`",
                          "6 reader: Resolve's def loop is not exactly: read lat, lon, fixedSun, defName from d; loaded = true; break")[i])
    for var, field in (("fLat", "substellarLat"), ("fLon", "substellarLon")):
        if not re.search(r"FieldInfo\s+" + var + r'\s*=\s*AccessTools\.Field\(\s*geo\s*,\s*"' + field + r'"\s*\)', res):
            fails.append(f"6 reader: Resolve does not bind {var} to the def's {field} field")
        if not re.search(r"(?m)^\s*" + field + r"\s*=\s*\(float\)\s*" + var + r"\.GetValue\(\s*d\s*\)\s*;", res):
            fails.append(f"6 reader: Resolve does not store the def's {field} ({var}.GetValue(d))")
    shadow = re.findall(r"\b(?!return\b|else\b|out\b|ref\b)(?:[A-Za-z_][\w.<>\[\]?]*\s+|,\s*)(substellarLat|substellarLon|loaded|fixedSun)\s*[;=,]", res)
    if shadow:
        fails.append(f"6 reader: Resolve declares a local {shadow[0]!r} that shadows the static field it must set")
    for name, n in (("substellarLat", 1), ("substellarLon", 1), ("fixedSun", 1), ("loaded", 2), ("resolved", 1)):
        writes = len(re.findall(r"(?<![\w.])" + name + r"\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)", rd))
        if writes != n:
            fails.append(f"6 reader: static `{name}` is written {writes} times, expected {n} (a later write could undo the def's value)")
    if not re.search(r"catch\s*\(\s*Exception\s+e\s*\)\s*\{\s*loaded\s*=\s*false\s*;", rd):
        fails.append("6 reader: `loaded = false;` is not the catch block's first statement (it must only undo a failed read)")
    if not re.search(r'FieldInfo\s+fFixed\s*=\s*AccessTools\.Field\(\s*geo\s*,\s*"fixedSun"\s*\)', res):
        fails.append("6 reader: Resolve does not bind fFixed to the def's fixedSun field")
    if not re.search(r"(?m)^\s*fixedSun\s*=\s*fFixed\s*!=\s*null\s*&&\s*\(bool\)\s*fFixed\.GetValue\(\s*d\s*\)\s*;", res):
        fails.append("6 reader: Resolve does not store the def's fixedSun (fFixed.GetValue(d))")
    if not re.search(r"public\s+static\s+bool\s+Loaded\s*\{\s*get\s*\{\s*Resolve\(\)\s*;\s*return\s+loaded\s*;\s*\}\s*\}", rd):
        fails.append("6 reader: Loaded does not return `loaded` after Resolve()")
    if not re.search(r"public\s+static\s+string\s+DefName\s*\{\s*get\s*\{\s*Resolve\(\)\s*;\s*return\s+defName\s*;\s*\}\s*\}", rd):
        fails.append("6 reader: DefName does not return `defName` after Resolve()")
    if not re.search(r"public\s+static\s+bool\s+FixedSun\s*\{\s*get\s*\{\s*Resolve\(\)\s*;\s*return\s+loaded\s*&&\s*fixedSun\s*;\s*\}\s*\}", rd):
        fails.append("6 reader: FixedSun does not return the def's stored fixedSun (loaded && fixedSun)")
    if not re.search(r"(?m)^\s*loaded\s*=\s*true\s*;", res):
        fails.append("6 reader: Resolve never sets loaded = true, so the def's point is never used")
    for sig, label in ((r"public\s+static\s+void\s+SubstellarPoint\(\s*float\s+fallbackLat\s*,\s*float\s+fallbackLon\s*,\s*out\s+float\s+lat\s*,\s*out\s+float\s+lon\s*\)", "SubstellarPoint(float fallbackLat, float fallbackLon, out float lat, out float lon)"),
                       (r"public\s+static\s+bool\s+TrySunAt\(\s*PlanetTile\s+tile\s*,\s*float\s+fallbackLat\s*,\s*float\s+fallbackLon\s*,\s*out\s+float\s+elevationDeg\s*,\s*out\s+float\s+bearingDeg\s*\)", "TrySunAt(PlanetTile tile, float fallbackLat, float fallbackLon, out float elevationDeg, out float bearingDeg)")):
        if not re.search(sig, rd):
            fails.append(f"6 reader: signature is not `{label}` (callers bind by position)")
    sp = method_body(rd, "SubstellarPoint")
    want = (r"^\{\s*Resolve\(\)\s*;\s*if\s*\(\s*loaded\s*\)\s*\{\s*lat\s*=\s*substellarLat\s*;\s*lon\s*=\s*substellarLon\s*;\s*\}"
            r"\s*else\s*\{\s*lat\s*=\s*fallbackLat\s*;\s*lon\s*=\s*fallbackLon\s*;\s*\}\s*\}$")
    if sp is None or not re.search(want, sp):
        fails.append("6 reader: SubstellarPoint does not return the def's substellarLat/Lon when loaded (fallback only otherwise)")
    ts = method_body(rd, "TrySunAt")
    if ts is None:
        fails.append("6 reader: TrySunAt not found")
    else:
        head = re.match(r"\{\s*elevationDeg\s*=\s*float\.NaN\s*;\s*bearingDeg\s*=\s*float\.NaN\s*;\s*"
                        r"if\s*\(\s*Find\.WorldGrid\s*==\s*null\s*\|\|\s*!\s*tile\.Valid\s*\)\s*\{\s*return\s+false\s*;\s*\}\s*"
                        r"Vector2\s+longLat\s*=\s*Find\.WorldGrid\.LongLatOf\(\s*tile\s*\)\s*;\s*SubstellarPoint\(", ts)
        if not head:
            fails.append("6 reader: TrySunAt's opening is not NaN outputs, `if (Find.WorldGrid == null || !tile.Valid) return false;`, LongLatOf(tile), then SubstellarPoint")
        m = re.search(r"SubstellarPoint\(\s*fallbackLat\s*,\s*fallbackLon\s*,\s*out\s+float\s+(\w+)\s*,\s*out\s+float\s+(\w+)\s*\)\s*;", ts)
        if not m:
            fails.append("6 reader: TrySunAt does not take the point from SubstellarPoint(fallbackLat, fallbackLon, out lat, out lon)")
        else:
            a, b = m.group(1), m.group(2)
            g = re.search(r"SunGeometry\(\s*longLat\.y\s*,\s*longLat\.x\s*,\s*" + a + r"\s*,\s*" + b
                          + r"\s*,\s*out\s+bearingDeg\s*,\s*out\s+float\s+(\w+)\s*\)", ts[m.end():])
            if not g:
                fails.append("6 reader: TrySunAt does not hand SubstellarPoint's lat/lon to SunGeometry for the bearing")
            elif re.search(r"\b(?:" + a + "|" + b + r")\s*(?:[-+*/]?=(?!=)|\+\+|--)", ts[m.end():m.end() + g.start()]):
                fails.append("6 reader: TrySunAt overwrites SubstellarPoint's lat/lon before SunGeometry uses them")
            else:
                after = ts[m.end() + g.end():]
                e = re.search(r"elevationDeg\s*=\s*90f\s*-\s*" + g.group(1) + r"\s*;", after)
                if not e:
                    fails.append("6 reader: TrySunAt does not derive E = 90 - arc from that SunGeometry call")
                elif re.search(r"\b" + g.group(1) + r"\s*(?:[-+*/]?=(?!=)|\+\+|--)", after[:e.start()]):
                    fails.append("6 reader: TrySunAt alters the arc between SunGeometry and E")
                if not re.match(r"\s*;\s*elevationDeg\s*=\s*90f\s*-\s*" + g.group(1) + r"\s*;\s*return\s+true\s*;\s*\}$", after):
                    fails.append("6 reader: TrySunAt does more than E = 90 - arc between SunGeometry and return true (outputs may be altered)")
                if not (e and re.match(r"\s*return\s+true\s*;\s*\}$", after[e.end():])):
                    fails.append("6 reader: TrySunAt does not return true right after deriving E")
                if re.search(r"\b(?:bearingDeg|elevationDeg)\s*(?:[-+*/]?=(?!=)|\+\+|--)", after[e.end():] if e else ""):
                    fails.append("6 reader: TrySunAt alters the bearing or E after deriving them")
    return fails


def release_compile(project):
    """Evaluate the on-disk project once, including ItemGroup conditions and Compile removals."""
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")
    result = subprocess.run(
        [dotnet, "msbuild", project, "-nologo", "-p:Configuration=Release", "-getItem:Compile"],
        env={**os.environ, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1"},
        capture_output=True, text=True, check=True)
    items = json.loads(result.stdout)["Items"]["Compile"]
    return {os.path.relpath(item["FullPath"], os.path.dirname(project)) for item in items}


def load():
    geo = [read(p) for p in sorted(glob.glob(os.path.join(GEO_DIR, "**", "*.xml"), recursive=True))
           if "PlanetGeometryDef" in read(p)]
    project = read(CSPROJ)
    return {"ws": read(WS), "geo": geo, "reader": read(READER), "csproj": project,
            "release_compile": (project, release_compile(CSPROJ)),
            "shade": read(SHADE), "pinned": read(PINNED), "world": read(WORLD), "glow_math": read(GLOW_MATH),
            "glow_patch": read(GLOW_PATCH), "flare": read(FLARE), "pinned_patches": read(PINNED_PATCHES), "settings": read(SETTINGS)}


PLANTS = [
    ("field removed", "ws", "public bool fixedSun;", "public float fixedSunX;", "1 ws"),
    ("field commented out", "ws", "public bool fixedSun;", "// public bool fixedSun;", "1 ws"),
    ("reader store commented out", "reader", "substellarLat = (float)fLat.GetValue(d);", "/* substellarLat = (float)fLat.GetValue(d); */", "6 reader"),
    ("field defaults true", "ws", "public bool fixedSun;", "public bool fixedSun = true;", "defaults to true"),
    ("field defaults true in parentheses", "ws", "public bool fixedSun;", "public bool fixedSun = (true);", "defaults to true"),
    ("constructor sets fixedSun", "ws", "public bool fixedSun;", "public bool fixedSun;\n        public PlanetGeometryDef() { fixedSun = true; }", "1 ws: PlanetGeometryDef assigns fixedSun"),
    ("Ash'karr def made abstract", "geo", "<RimMandrake.StarWars.WeatherSuite.PlanetGeometryDef>", '<RimMandrake.StarWars.WeatherSuite.PlanetGeometryDef Abstract="True">', "2 geo: RUT_WS_AshkarrGeometry is Abstract"),
    ("Ash'karr sun moves", "geo", "<fixedSun>true</fixedSun>", "<fixedSun>false</fixedSun>", "2 geo"),
    ("Ash'karr omits fixedSun", "geo", "<fixedSun>true</fixedSun>", "", "2 geo"),
    ("latitude becomes double", "ws", "public float substellarLat", "public double substellarLat", "3 ws: PlanetGeometryDef.substellarLat"),
    ("type name drifts", "reader", '"RimMandrake.StarWars.WeatherSuite.PlanetGeometryDef"', '"RimMandrake.WeatherSuite.PlanetGeometryDef"', "3 reader"),
    ("reflected field renamed", "reader", 'AccessTools.Field(geo, "fixedSun")', 'AccessTools.Field(geo, "sunFixed")', "3 reader"),
    ("not compiled", "csproj", '<Compile Include="RM_PlanetSunGeometry.cs" />', "", "4 csproj"),
    ("compile entry commented out", "csproj", '<Compile Include="RM_PlanetSunGeometry.cs" />', '<!-- <Compile Include="RM_PlanetSunGeometry.cs" /> -->', "4 csproj"),
    ("shade grid bypasses the provider", "shade", "RM_PlanetSunGeometry.TrySunAt(", "RM_PlanetSunGeometry.TrySunAtX(", "5 shade"),
    ("pinned sky reads its own point", "pinned", "RM_PlanetSunGeometry.TrySunAt(map.Tile,",
     "SunGeometry(0f, 0f, ext.substellarLatitude, ext.substellarLongitude, out _, out _); RM_PlanetSunGeometry.TrySunAt(map.Tile,", "5 pinned"),
    ("SubstellarPoint ignores the def", "reader", "if (loaded)", "if (false)", "6 reader: SubstellarPoint"),
    ("SubstellarPoint inverted", "reader", "if (loaded)", "if (!loaded)", "6 reader: SubstellarPoint"),
    ("SubstellarPoint swaps lat/lon", "reader", "lat = substellarLat;", "lat = substellarLon;", "6 reader: SubstellarPoint"),
    ("Resolve never marks loaded", "reader", "loaded = true;", "loaded = false;", "6 reader: Resolve never"),
    ("Resolve stores the wrong value", "reader", "substellarLat = (float)fLat.GetValue(d);", "substellarLat = 0f;", "6 reader: Resolve does not store"),
    ("Resolve shadows the latitude", "reader", "substellarLat = (float)fLat.GetValue(d);", "float substellarLat = (float)fLat.GetValue(d);", "6 reader: Resolve does not store"),
    ("Resolve shadows loaded", "reader", "loaded = true;", "bool loaded = true;", "6 reader: Resolve never"),
    ("Resolve shadows the latitude, split", "reader", "substellarLat = (float)fLat.GetValue(d);", "float substellarLat; substellarLat = (float)fLat.GetValue(d);", "6 reader: Resolve declares a local"),
    ("Resolve shadows loaded, split", "reader", "                    loaded = true;", "                    bool loaded;\n                    loaded = true;", "6 reader: Resolve declares a local"),
    ("Resolve shadows the latitude, second declarator", "reader", "substellarLat = (float)fLat.GetValue(d);", "float unused, substellarLat; substellarLat = (float)fLat.GetValue(d);", "6 reader: Resolve declares a local"),
    ("TrySunAt overwrites the point", "reader", "SubstellarPoint(fallbackLat, fallbackLon, out float lat, out float lon);",
     "SubstellarPoint(fallbackLat, fallbackLon, out float lat, out float lon); lat = fallbackLat; lon = fallbackLon;", "6 reader: TrySunAt overwrites"),
    ("Resolve shadows fixedSun", "reader", "fixedSun = fFixed != null", "bool fixedSun = fFixed != null", "6 reader: Resolve declares a local"),
    ("Resolve drops fixedSun", "reader", "fixedSun = fFixed != null && (bool)fFixed.GetValue(d);", "fixedSun = false;", "6 reader: Resolve does not store the def's fixedSun"),
    ("FixedSun getter ignores the def", "reader", "return loaded && fixedSun;", "return false;", "6 reader: FixedSun does not"),
    ("Resolve binds the wrong field", "reader", 'AccessTools.Field(geo, "substellarLat")', 'AccessTools.Field(geo, "substellarLon")', "6 reader: Resolve does not bind"),
    ("TrySunAt skips SubstellarPoint", "reader", "SubstellarPoint(fallbackLat, fallbackLon, out float lat, out float lon);",
     "float lat = fallbackLat, lon = fallbackLon;", "6 reader: TrySunAt does not take"),
    ("TrySunAt feeds the fallback to SunGeometry", "reader", "SunGeometry(longLat.y, longLat.x, lat, lon,",
     "SunGeometry(longLat.y, longLat.x, fallbackLat, fallbackLon,", "6 reader: TrySunAt does not hand"),
    ("TrySunAt E ignores the arc", "reader", "elevationDeg = 90f - arcDeg;", "elevationDeg = 90f;", "6 reader: TrySunAt does not derive"),
    ("TrySunAt clamps the arc", "reader", "elevationDeg = 90f - arcDeg;", "arcDeg = Mathf.Min(90f, arcDeg); elevationDeg = 90f - arcDeg;", "6 reader: TrySunAt alters the arc"),
    ("TrySunAt rewrites the bearing", "reader", "elevationDeg = 90f - arcDeg;", "elevationDeg = 90f - arcDeg; bearingDeg = 0f;", "6 reader: TrySunAt alters the bearing"),
    ("Resolve guard inverted", "reader", "if (resolved)", "if (!resolved)", "6 reader: Resolve does not open"),
    ("TrySunAt reports failure", "reader", "elevationDeg = 90f - arcDeg;\n            return true;", "elevationDeg = 90f - arcDeg;\n            return false;", "6 reader: TrySunAt does not return true"),
    ("TrySunAt folds the bearing", "reader", "elevationDeg = 90f - arcDeg;", "bearingDeg = Mathf.Repeat(bearingDeg, 180f); elevationDeg = 90f - arcDeg;", "6 reader: TrySunAt does more than"),
    ("type guard inverted", "reader", "if (geo == null)", "if (geo != null)", "6 reader: Resolve's type lookup guard"),
    ("field guard inverted", "reader", "if (fLat == null || fLon == null)", "if (fLat != null || fLon != null)", "6 reader: Resolve's missing-field guard"),
    ("def loop dropped", "reader", "GenDefDatabase.GetAllDefsInDatabaseForDef(geo)", "new Def[0]", "6 reader: Resolve's def loop"),
    ("TrySunAt validity guard inverted", "reader", "|| !tile.Valid)", "|| tile.Valid)", "6 reader: TrySunAt's opening"),
    ("TrySunAt reads the wrong tile", "reader", "LongLatOf(tile)", "LongLatOf(PlanetTile.Invalid)", "6 reader: TrySunAt's opening"),
    ("shade grid swaps E and bearing", "shade", "out float rawElev, out float bearingDeg)", "out float bearingDeg, out float rawElev)", "5 shade: ResolveSun's TrySunAt call"),
    ("pinned sky swaps E and bearing", "pinned", "out float rawElev, out float bearingDeg)", "out float bearingDeg, out float rawElev)", "5 pinned: ResolveGeometry's TrySunAt call"),
    ("world sun swaps lat and lon", "world", "SubstellarPoint(0f, 0f, out lat, out lon)", "SubstellarPoint(0f, 0f, out lon, out lat)", "5 world: PinnedDirection does not take"),
    ("Loaded reports resolved", "reader", "Resolve(); return loaded; }", "Resolve(); return resolved; }", "6 reader: Loaded does not"),
    ("reader born resolved", "reader", "private static bool resolved;", "private static bool resolved = true;", "6 reader: static `resolved`"),
    ("world direction swaps lat and lon", "world", "SubstellarDirection(lat, lon,", "SubstellarDirection(lon, lat,", "5 world: PinnedDirection does not hand"),
    ("TrySunAt signature swaps outputs", "reader", "out float elevationDeg, out float bearingDeg)", "out float bearingDeg, out float elevationDeg)", "6 reader: signature is not `TrySunAt"),
    ("SubstellarPoint signature swaps fallbacks", "reader", "float fallbackLat, float fallbackLon, out float lat", "float fallbackLon, float fallbackLat, out float lat", "6 reader: signature is not `SubstellarPoint"),
    ("world direction swaps axes", "world", "pinned = new Vector3(x, y, z);", "pinned = new Vector3(z, y, x);", "5 world: PinnedDirection does not hand"),
    ("world cache guard inverted", "world", "if (pinned.HasValue)", "if (!pinned.HasValue)", "5 world: PinnedDirection does not open"),
    ("world fallback not exclusive", "world", "                else\n                {\n                    foreach (BiomeDef", "                {\n                    foreach (BiomeDef", "5 world: PinnedDirection does not take"),
    ("world cache born full", "world", "private static Vector3? pinned;", "private static Vector3? pinned = Vector3.zero;", "5 world: the cache is not declared"),
    ("world cache overwritten", "world", "pinned = new Vector3(x, y, z);", "pinned = new Vector3(x, y, z); pinned = Vector3.zero;", "5 world: `pinned` is assigned"),
    ("loaded reset after the read", "reader", "                if (loaded && fFixed == null)", "                loaded = false;\n                if (loaded && fFixed == null)", "6 reader: static `loaded` is written"),
    ("catch no longer resets loaded", "reader", "                loaded = false;\n                Log.Warning", "                Log.Warning", "6 reader: `loaded = false;` is not"),
    ("world point zeroed before conversion", "world", "            RM_WorldStarsMath.SubstellarDirection(", "            lat = lon = 0f;\n            RM_WorldStarsMath.SubstellarDirection(", "5 world: something runs between"),
    ("loaded set outside the loop", "reader", "                    loaded = true;\n                    break;\n                }", "                    break;\n                }\n                loaded = true;", "6 reader: Resolve's def loop"),
    ("world postfix flips the sun", "world", "__result = PinnedDirection();", "__result = -PinnedDirection();", "5 world: the world-sun postfix"),
    ("world direction negated", "world", "pinned = new Vector3(x, y, z);", "pinned = new Vector3(x, y, z); pinned *= -1f;", "5 world: `pinned` is assigned"),
    ("shade grid resets the bearing", "shade", "out float rawElev, out float bearingDeg))", "out float rawElev, out float bearingDeg)) { bearingDeg = 0f; } if (false)", "5 shade: ResolveSun overwrites"),
    ("pinned sky resets E", "pinned", "out float rawElev, out float bearingDeg))", "out float rawElev, out float bearingDeg)) { rawElev = 90f; } if (false)", "5 pinned: ResolveGeometry overwrites"),
    ("world postfix guard inverted", "world", "if (!RM_WorldStarsMath.PinsWorldSun(", "if (RM_WorldStarsMath.PinsWorldSun(", "5 world: the world-sun postfix"),
    ("world patch never installed", "world", "[StaticConstructorOnStartup]\n    public static class RM_WorldSunPatch", "public static class RM_WorldSunPatch", "5 world: RM_WorldSunPatch is not"),
    ("world patch targets the wrong method", "world", "nameof(GenCelestial.CurSunPositionInWorldSpace)", "nameof(GenCelestial.CurShadowStrength)", "5 world: the static constructor does not patch"),
    ("loaded cleared in a condition", "reader", "if (loaded && fFixed == null)", "if (loaded &= fFixed == null)", "6 reader: static `loaded` is written"),
    ("Resolve bails when fixedSun exists", "reader", 'FieldInfo fFixed = AccessTools.Field(geo, "fixedSun");', 'FieldInfo fFixed = AccessTools.Field(geo, "fixedSun"); if (fFixed != null) { return; }', "6 reader: Resolve does not go straight"),
    ("world sun reflects again", "world", "if (RM_PlanetSunGeometry.Loaded)", "var t = GenTypes.GetTypeInAnyAssembly(\"x\"); if (RM_PlanetSunGeometry.Loaded)", "5 world"),
    # Blind look LOOK-DirectSun-blind_round-1 (inv_fixed_sun, sun_stands_still): TrySunAt was called but its outputs
    # went unused, and check 5 stayed green. Each plant below takes E or the bearing from somewhere else.
    ("shade grid E from the fallback latitude", "shade", "sunElevationDeg = RM_SunHeatMath.ClampElevation(rawElev);",
     "sunElevationDeg = RM_SunHeatMath.ClampElevation(90f - Mathf.Abs(fbLat));", "5 shade: ResolveSun's E"),
    ("shade grid bearing from the fallback longitude", "shade", "float b = bearingDeg * Mathf.Deg2Rad;",
     "float b = fbLon * Mathf.Deg2Rad;", "5 shade: ResolveSun's bearing"),
    ("shade grid E drifts with the clock", "shade", "sunElevationDeg = RM_SunHeatMath.ClampElevation(rawElev);",
     "sunElevationDeg = RM_SunHeatMath.ClampElevation(rawElev + (Find.TickManager.TicksGame / 60000) * 5f);", "5 shade: ResolveSun"),
    ("pinned sky E from its own latitude", "pinned", "elevationDegrees = Mathf.Clamp(rawElev, ext.minElevationDegrees",
     "elevationDegrees = Mathf.Clamp(90f - Mathf.Abs(ext.substellarLatitude), ext.minElevationDegrees", "5 pinned: ResolveGeometry's E"),
    ("pinned sky bearing from its own longitude", "pinned", "float b = bearingDeg * Mathf.Deg2Rad;",
     "float b = ext.substellarLongitude * Mathf.Deg2Rad;", "5 pinned: ResolveGeometry's bearing"),
    ("shade grid direction ignores the bearing", "shade", "sunShadowDir = new Vector2(-Mathf.Sin(b), -Mathf.Cos(b));",
     "sunShadowDir = new Vector2(-Mathf.Sin(fbLon), -Mathf.Cos(fbLon));", "5 shade: ResolveSun's bearing"),
    ("shade grid reads the clock", "shade", "sunFixed = true;", "sunFixed = Find.TickManager.TicksGame >= 0;",
     "5 shade: ResolveSun reads the game clock"),
    # Blind look LOOK-DirectSun-blind_round-1-c9b30b (inv_sky_light, sun_stands_still, inv_fixed_sun): the check read no
    # sky-light file and no drawn-sky patch, so each defect below stayed green.
    ("glow lopsided west/east", "glow_math", "=> GlowFromElevation(90.0 - ArcDegrees(latDeg, lonDeg), twilightBandDegrees);",
     "=> GlowFromElevation(90.0 - ArcDegrees(latDeg, lonDeg) - 0.25 * lonDeg, twilightBandDegrees);", "7 glow: GlowAt"),
    ("arc reads longitude twice", "glow_math", "double c = Math.Cos(latDeg * d2r) * Math.Cos(lonDeg * d2r);",
     "double c = Math.Cos(latDeg * d2r) * Math.Cos(lonDeg * d2r) + 0.1 * Math.Sin(lonDeg * d2r);", "7 glow: ArcDegrees"),
    ("arc uses sine of longitude", "glow_math", "Math.Cos(lonDeg * d2r)", "Math.Sin(lonDeg * d2r)", "7 glow: ArcDegrees"),
    ("glow reads the clock", "glow_math", "if (f > 1.0) f = 1.0;", "if (f > 1.0) f = 1.0; f *= 1.0 + 0.1 * Math.Sin(DateTime.Now.Second);",
     "7 glow: RM_TidalSunGlowMath reads a clock"),
    ("glow postfix inert", "glow_patch", "if (!RM_CreatureBehaviorsSettings.tidalSunGlowByGeometry || !TidalLockActive()) return;",
     "if (true) return;", "7 glow patch: the postfix is not"),
    ("glow postfix keeps the borrowed value", "glow_patch", "__result = RM_TidalSunGlowMath.GlowAt(", "float unusedGlow = RM_TidalSunGlowMath.GlowAt(",
     "7 glow patch: the postfix is not"),
    ("glow postfix swaps lat and lon", "glow_patch", "GlowAt(longLat.y, longLat.x, ", "GlowAt(longLat.x, longLat.y, ", "7 glow patch: the postfix is not"),
    ("glow follows the clock", "glow_patch", "GlowAt(longLat.y, longLat.x, ", "GlowAt(longLat.y, longLat.x + GenTicks.TicksAbs / 2500f, ",
     "7 glow patch: the postfix reads the game clock"),
    ("glow patch never installed", "glow_patch", "[StaticConstructorOnStartup]\n    public static class RM_TidalSunGlowPatch",
     "public static class RM_TidalSunGlowPatch", "7 glow patch: RM_TidalSunGlowPatch is not"),
    ("glow patch on the wrong method", "glow_patch", "nameof(GenCelestial.CelestialSunGlow)", "nameof(GenCelestial.CurShadowStrength)",
     "7 glow patch: the static constructor does not patch"),
    ("lock never seen", "glow_patch", "if (owner == TidalLockHarmonyId) { active = true; break; }", "if (owner == TidalLockHarmonyId) { break; }",
     "7 glow patch: TidalLockActive"),
    ("glow setting defaults off", "settings", "public static bool tidalSunGlowByGeometry = true;", "public static bool tidalSunGlowByGeometry = false;",
     "7 settings: tidalSunGlowByGeometry"),
    # Blind look LOOK-DirectSun-blind_round-1-6e3ce0 (inv_sky_light): GlowFromElevation's values were never checked, so
    # a curve that darkened the day side stayed green. selftest_planet_fixed_sun_glow_curve.py replays these.
    ("glow day side dark", "glow_math", "return (float)(DayNightThreshold + (1.0 - DayNightThreshold) * f);",
     "return (float)(DayNightThreshold * (1.0 - f));", "7 glow curve: the day side reads night"),
    ("glow dusk band lit as day", "glow_math", "return (float)(DayNightThreshold * t * t * (3.0 - 2.0 * t));",
     "return (float)(DayNightThreshold + 0.1 * t);", "7 glow curve: the night side reads day"),
    ("glow deep night lit", "glow_math", "elevationDeg <= -twilightBandDegrees) return 0f;",
     "elevationDeg <= -twilightBandDegrees) return 0.3f;", "7 glow curve: deep night is not dark"),
    ("glow falls as the sun climbs", "glow_math", "return (float)(DayNightThreshold + (1.0 - DayNightThreshold) * f);",
     "return (float)(1.0 - (1.0 - DayNightThreshold) * f);", "7 glow curve: glow falls"),
    ("glow never full", "glow_math", "if (f > 1.0) f = 1.0;", "if (f > 0.5) f = 0.5;", "7 glow curve: the sun high in the sky"),
    ("glow threshold moved", "glow_math", "DayNightThreshold = 0.6f;", "DayNightThreshold = 0.5f;", "7 glow curve: DayNightThreshold"),
    ("glow band not the owner's", "glow_math", "DefaultTwilightBandDegrees = 12f;", "DefaultTwilightBandDegrees = 18f;",
     "7 glow curve: DefaultTwilightBandDegrees"),
    ("glow body unreadable", "glow_math", "if (f > 1.0) f = 1.0;", "f = f > 1.0 ? 1.0 : f;", "7 glow curve: cannot evaluate"),
    ("flare never hidden", "flare", "if (RM_CreatureBehaviorsSettings.sunFlareHiddenBehindPlanet && Find.World != null)",
     "if (false && RM_CreatureBehaviorsSettings.sunFlareHiddenBehindPlanet && Find.World != null)", "7 flare: Postfix_Update is not gated"),
    ("flare shown when hidden", "flare", "Texture want = hide ? (Texture)Texture2D.blackTexture : own;", "Texture want = own;",
     "7 flare: Postfix_Update does not black"),
    ("flare hide reset", "flare", "hide = RayHitsPlanet(cam.transform.position, sun.normalized, r);",
     "hide = RayHitsPlanet(cam.transform.position, sun.normalized, r); hide = false;", "7 flare: `hide` is set"),
    ("ray test inverted", "flare", "if (b >= 0f) return false;", "if (b < 0f) return false;", "7 flare: RayHitsPlanet"),
    # Blind look LOOK-DirectSun-blind_round-1-9c0175 (inv_sky_light): the occluder, the ray guard and the lock cache were
    # unread, so a flare that never hid and a glow override that was off between re-checks stayed green.
    # selftest_planet_fixed_sun_flare_lock.py replays these.
    ("flare occluder tiny", "flare", "float r = 100f;", "float r = 0.001f;", "7 flare: Postfix_Update does not start the ray"),
    ("flare radius override tiny", "flare", "pr > 50f && pr < 200f) r = pr;", "pr > 50f && pr < 200f) r = 0.001f;",
     "7 flare: Postfix_Update does not take the renderer's own planet radius"),
    ("flare ray guard never true", "flare", "if (sun.sqrMagnitude > 1e-8f)", "if (sun.sqrMagnitude > 1e8f)",
     "7 flare: Postfix_Update does not hide by the camera-to-sun ray"),
    ("flare radius overwritten", "flare", "Vector3 sun = GenCelestial.CurSunPositionInWorldSpace();",
     "r = 0.001f; Vector3 sun = GenCelestial.CurSunPositionInWorldSpace();", "7 flare: the planet radius `r` is set"),
    ("lock cache reports false", "glow_patch", "now - nextCheckMs < 0) return lockActive;", "now - nextCheckMs < 0) return false;",
     "7 glow patch: TidalLockActive does not open"),
    ("lock cache never refreshed", "glow_patch", "nextCheckMs = now + 2000;", "nextCheckMs = int.MaxValue;",
     "7 glow patch: TidalLockActive does not end"),
    ("lock cache cleared elsewhere", "glow_patch", "__result = RM_TidalSunGlowMath.GlowAt(",
     "lockActive = false; __result = RM_TidalSunGlowMath.GlowAt(", "7 glow patch:"),
    ("flare setting defaults off", "settings", 'Scribe_Values.Look(ref sunFlareHiddenBehindPlanet, "sunFlareHiddenBehindPlanet", true);',
     'Scribe_Values.Look(ref sunFlareHiddenBehindPlanet, "sunFlareHiddenBehindPlanet", false);', "7 settings: sunFlareHiddenBehindPlanet"),
    # Blind look LOOK-DirectSun-blind_round-1-386152 (inv_sky_light): compile entries, the lock lookup, the patch targets,
    # the arc's value and the dusk-band default were unread. selftest_planet_fixed_sun_wiring.py replays these.
    ("glow patch group disabled", "csproj", '<Compile Include="RM_TidalSunGlowPatch.cs" />',
     '''</ItemGroup><ItemGroup Condition="'1' == '0'"><Compile Include="RM_TidalSunGlowPatch.cs" /></ItemGroup><ItemGroup>''',
     "4 csproj: sky-light file RM_TidalSunGlowPatch.cs"),
    ("glow patch not compiled", "csproj", '<Compile Include="RM_TidalSunGlowPatch.cs" />', "", "4 csproj: sky-light file RM_TidalSunGlowPatch.cs"),
    ("glow kernel compile entry commented out", "csproj", '<Compile Include="RM_TidalSunGlowMath.cs" />',
     '<!-- <Compile Include="RM_TidalSunGlowMath.cs" /> -->', "4 csproj: sky-light file RM_TidalSunGlowMath.cs"),
    ("flare patch not compiled", "csproj", '<Compile Include="RM_SunFlareOcclusionPatch.cs" />', "", "4 csproj: sky-light file RM_SunFlareOcclusionPatch.cs"),
    ("world sun patch not compiled", "csproj", '<Compile Include="RM_WorldSunPatch.cs" />', "", "4 csproj: sky-light file RM_WorldSunPatch.cs"),
    ("lock check reads no patch info", "glow_patch", "target == null ? null : Harmony.GetPatchInfo(target);",
     "target == null ? null : (Patches)null;", "7 glow patch: TidalLockActive does not read the owners"),
    ("glow target rewritten", "glow_patch", "if (target == null)\n",
     "target = AccessTools.Method(typeof(GenCelestial), nameof(GenCelestial.CurCelestialSunGlow));\n                if (target == null)\n",
     "7 glow patch: `target` is written"),
    ("flare patches the wrong method", "flare", 'AccessTools.Method(t, "Update")', 'AccessTools.Method(t, "OnDestroy")', "7 flare: `update`"),
    ("arc shifted after the clamps", "glow_math", "if (c < -1.0) c = -1.0;", "if (c < -1.0) c = -1.0; c = c + 0.05;", "7 glow arc: ArcDegrees"),
    ("dusk band defaults to 0", "settings", "public static float tidalTwilightBandDegrees = RM_TidalSunGlowMath.DefaultTwilightBandDegrees;",
     "public static float tidalTwilightBandDegrees = 0f;", "7 settings: tidalTwilightBandDegrees"),
    ("pinned clamp dropped", "pinned", "Mathf.Clamp(rawElev, ext.minElevationDegrees, ext.maxElevationDegrees);", "Mathf.Max(rawElev, -90f);",
     "8 pinned: ResolveGeometry does not clamp"),
    ("pinned clamp to the wrong bound", "pinned", "Mathf.Clamp(rawElev, ext.minElevationDegrees, ext.maxElevationDegrees);",
     "Mathf.Clamp(rawElev, ext.minElevationDegrees, 90f);", "8 pinned: ResolveGeometry does not clamp"),
    ("drawn length unclamped", "pinned", "float length = Mathf.Clamp(ShadowLengthPerHeight * ext.renderLengthScale,",
     "float length = Mathf.Max(ShadowLengthPerHeight * ext.renderLengthScale,", "8 pinned: RenderedShadowVector"),
    ("pinned sky patch inert", "pinned_patches", "if (pin == null || !pin.PinsShadow)", "if (true)", "8 pinned patch: Postfix_SkyManagerUpdate does not write"),
    ("pinned sky strength unclamped", "pinned_patches", "float strength = pin.IsActive ? Mathf.Clamp01(pin.Extension.shadowStrength) : 1f;",
     "float strength = pin.IsActive ? pin.Extension.shadowStrength : 1f;", "8 pinned patch: Postfix_SkyManagerUpdate does not write"),
    ("pinned sky follows the real sun", "pinned_patches", "new Vector4(v.x, 0f, v.y, strength)", "new Vector4(v.x, 0f, v.y, GenCelestial.CurShadowStrength(___map))",
     "8 pinned patch: Postfix_SkyManagerUpdate does not write"),
    # Blind look LOOK-DirectSun-blind_round-1-5442d9 (inv_sky_light): the def's sun point and the flare's reflection
    # names were unread. selftest_planet_fixed_sun_glow_point.py replays these.
    ("Ash'karr sun point moved", "geo", "<substellarLon>0</substellarLon>", "<substellarLon>30</substellarLon>", "7 glow point"),
    ("Ash'karr sun point unreadable", "geo", "<substellarLat>0</substellarLat>", "<substellarLat>north</substellarLat>", "7 glow point"),
    ("flare renderer type renamed", "flare", '"RW_PlanetAtmosphere.PlanetAtmosphereRenderer"', '"RW_PlanetAtmosphere.PlanetRenderer"',
     "7 flare: the renderer type"),
    ("flare material field renamed", "flare", '"materialSunFlear"', '"materialSunFlare"', "7 flare: the flare material field"),
    ("flare texture field renamed", "flare", 'AccessTools.Field(t, "sunFlareTexture")', 'AccessTools.Field(t, "flareTexture")',
     "7 flare: the flare texture field"),
    ("flare radius field renamed", "flare", '"planetRadius"', '"radius"', "7 flare: the planet radius field"),
    ("flare shader property renamed", "flare", 'Shader.PropertyToID("sunFlareTexture")', 'Shader.PropertyToID("_MainTex")',
     "7 flare: the flare shader property"),
    ("flare material lookup rewritten", "flare", 'fRadius = AccessTools.Field(t, "planetRadius");',
     'fRadius = AccessTools.Field(t, "planetRadius"); fMaterial = AccessTools.Field(t, "material");', "7 flare: `fMaterial` is written"),
    ("flare material read from the texture", "flare", "Material mat = fMaterial.GetValue(__instance) as Material;",
     "Material mat = fTexture.GetValue(__instance) as Material;", "7 flare: Postfix_Update does not read the flare material"),
    ("pinned sky patch never installed", "pinned_patches", "[StaticConstructorOnStartup]\n    public static class RM_PinnedSunPatches",
     "public static class RM_PinnedSunPatches", "8 pinned patch: Postfix_SkyManagerUpdate is not installed"),
]


def main():
    files = load()
    bad = 0
    fails = check(files)
    for f in fails:
        print("FAIL real tree: " + f)
    bad += len(fails)
    if not fails:
        print("ok   real tree: fixedSun declared (bool, default false), Ash'karr sets it true, reader and 3 resolvers wired; "
              "glow by height alone, flare hidden, pinned sky clamped")
    for label, key, old, new, want in PLANTS:
        mutated = dict(files)
        if key == "geo":
            if not any(old in t for t in files["geo"]):
                print(f"FAIL plant {label}: pattern not found")
                bad += 1
                continue
            mutated["geo"] = [t.replace(old, new, 1) for t in files["geo"]]
        else:
            if old not in files[key]:
                print(f"FAIL plant {label}: pattern not found")
                bad += 1
                continue
            mutated[key] = files[key].replace(old, new, 1)
        hit = [f for f in check(mutated) if want in f]
        print(("ok   " if hit else "FAIL ") + f"plant {label}" + (f": {hit[0]}" if hit else ": not caught"))
        bad += not hit
    total = 1 + len(PLANTS)
    print(f"{'PASS' if not bad else 'FAIL'} selftest_planet_fixed_sun: {total - bad}/{total}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
