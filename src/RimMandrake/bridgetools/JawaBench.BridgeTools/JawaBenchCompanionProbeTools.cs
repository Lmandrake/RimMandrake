// JawaBenchCompanionProbeTools.cs - BELT_COMPANION_PROBE_TOOLS_1.
//
// Three read/drive tools that exist so a mod's first script can observe state the
// stock bridge cannot reach (round 6 of the 2026-10-03 belt left these checks
// UNMEASURED): a private/inner comp field (RM_CompKethrelShell.stage / LoadKg), a
// pure static helper (RM_ZennaqLightning.Redirect), and Thing.AmbientTemperature
// on a pawn (the Pyrelands furnace-warmth postfix is invisible to cell_temperature
// because it patches the PAWN-level getter).
//
// Mod settings: jawa/mod_settings_field (JawaBenchModSettingsFieldTools.cs) already
// gets and sets any static OR instance settings field by type name. Not duplicated.
//
// THREAD AFFINITY: everything touching a Map/Thing runs inside ctx.MainThread.

using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using RimWorld;
using RimBridgeServer.Sdk;
using Verse;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        private static Thing ProbeFindThing(string idOrDef, out string how)
        {
            how = null;
            if (string.IsNullOrEmpty(idOrDef)) return null;
            foreach (Map m in Find.Maps)
            {
                List<Thing> all = m.listerThings.AllThings;
                for (int i = 0; i < all.Count; i++)
                {
                    if (all[i].ThingID == idOrDef) { how = "ThingID"; return all[i]; }
                }
            }
            foreach (Map m in Find.Maps)
            {
                // a pawn of that kind/def, first spawned one (colonists are not preferred)
                foreach (Pawn p in m.mapPawns.AllPawnsSpawned)
                {
                    if (p.def.defName == idOrDef || (p.kindDef != null && p.kindDef.defName == idOrDef))
                    { how = "first pawn of def/kind"; return p; }
                }
                ThingDef td = DefDatabase<ThingDef>.GetNamedSilentFail(idOrDef);
                if (td != null)
                {
                    List<Thing> l = m.listerThings.ThingsOfDef(td);
                    if (l.Count > 0) { how = "first thing of def"; return l[0]; }
                }
            }
            return null;
        }

        // The text of a value is JawaBenchRenderCore's (tested offline: bridgetools/selftest_render_core.py); the game's own
        // types come in here, as its leaf.
        private static string ProbeRender(object v) =>
            JawaBenchRenderCore.Render(v, 0, JawaBenchRenderCore.DefaultLimit, 1, ProbeLeaf, null);

        private static string ProbeLeaf(object v)
        {
            if (v is Def d) return v.GetType().Name + ":" + d.defName;
            if (v is Thing th) return th.ThingID;
            if (v is IntVec3 c) return c.ToString();
            return null;
        }

        [Tool(
            "jawa/comp_read",
            Description =
                "Reflectively read a ThingComp on a live thing, INCLUDING private fields and non-indexer " +
                "properties. thing = a ThingID (e.g. 'Kethrel123') or a ThingDef/PawnKindDef defName " +
                "(first spawned match on any map). comp = a substring of the comp's type name (e.g. " +
                "'KethrelShell'); an ambiguous substring is refused with the candidates. members = " +
                "comma list of field/property names to read; blank reads EVERY instance field. " +
                "Collections render as a count plus the first 12 entries (ThingOwner counts its held " +
                "things). READ-ONLY. A member that does not exist is reported under missing[], never " +
                "silently dropped.",
            ResultDescription = "success, thing, resolvedBy, compType, values{name:text}, missing[], ticksGame.")]
        public static async Task<object> CompRead(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "ThingID or defName.")] string thing,
            [ToolParameter(Description = "Substring of the comp type name.")] string comp,
            [ToolParameter(Description = "Comma list of members; blank = all instance fields.")] string members = null)
        {
            return await ctx.OnMain(() =>
            {
                if (Current.ProgramState != ProgramState.Playing) return Fail("Not in a loaded game.");
                Thing t = ProbeFindThing(thing, out string how);
                if (t == null) return Fail("No thing matched '" + thing + "'.");
                if (!(t is ThingWithComps twc)) return Fail(t.ThingID + " is not ThingWithComps.");
                var hits = twc.AllComps.Where(x => x.GetType().Name.IndexOf(comp ?? "", StringComparison.OrdinalIgnoreCase) >= 0).ToList();
                if (hits.Count == 0) return Fail("No comp matches '" + comp + "'.", new { comps = twc.AllComps.Select(x => x.GetType().Name).ToList() });
                if (hits.Count > 1) return Fail("Ambiguous comp substring.", new { candidates = hits.Select(x => x.GetType().Name).ToList() });
                object c = hits[0];
                Type ct = c.GetType();
                const BindingFlags F = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.FlattenHierarchy;
                var values = new Dictionary<string, string>();
                var missing = new List<string>();
                if (string.IsNullOrWhiteSpace(members))
                {
                    for (Type tt = ct; tt != null && tt != typeof(ThingComp) && tt != typeof(object); tt = tt.BaseType)
                        foreach (FieldInfo fi in tt.GetFields(F | BindingFlags.DeclaredOnly))
                            if (!values.ContainsKey(fi.Name))
                            {
                                try { values[fi.Name] = ProbeRenderOwner(fi.GetValue(c)); }
                                catch (Exception e) { values[fi.Name] = "ERR " + e.GetType().Name; }
                            }
                }
                else
                {
                    foreach (string raw in members.Split(','))
                    {
                        string name = raw.Trim();
                        if (name.Length == 0) continue;
                        FieldInfo fi = null;
                        for (Type tt = ct; tt != null && fi == null; tt = tt.BaseType) fi = tt.GetField(name, F | BindingFlags.DeclaredOnly);
                        PropertyInfo pi = fi == null ? ct.GetProperty(name, F) : null;
                        try
                        {
                            if (fi != null) values[name] = ProbeRenderOwner(fi.GetValue(c));
                            else if (pi != null && pi.GetIndexParameters().Length == 0 && pi.CanRead) values[name] = ProbeRenderOwner(pi.GetValue(c));
                            else missing.Add(name);
                        }
                        catch (Exception e) { values[name] = "ERR " + (e.InnerException ?? e).GetType().Name + ": " + (e.InnerException ?? e).Message; }
                    }
                }
                return (object)new { success = true, thing = t.ThingID, resolvedBy = how, compType = ct.FullName, values, missing, ticksGame = TicksGameSafe() };
            }, cancellationToken);
        }

        private static string ProbeRenderOwner(object v) =>
            ProbeRenderOwner(v, JawaBenchRenderCore.DefaultLimit, 1, null);

        /// <summary>A member's value as text: a ThingOwner as its count and first `limit` held things, anything else by
        /// JawaBenchRenderCore to `depth` levels; cut.Any is set when a collection had more than `limit` entries.</summary>
        private static string ProbeRenderOwner(object v, int limit, int depth, JawaBenchRenderCore.Cut cut)
        {
            if (v is ThingOwner o)
            {
                if (o.Count > limit && cut != null) cut.Any = true;
                return "ThingOwner count=" + o.Count + " [" + string.Join(", ", o.Take(limit).Select(x => x.ThingID + "x" + x.stackCount)) + "]";
            }
            return JawaBenchRenderCore.Render(v, 0, limit, depth, ProbeLeaf, cut);
        }

#if JAWA_GM_TOOLS
        // RIMMANDRAKE_DECIDE_SLACK_WALK_BAR_CODE_PLAYS_NO_WEEK (2026-11-24): the write twin of comp_read. A daily charge could be
        // seen only by playing the day (Gimme Some Slack's tap goodwill: 60,000 ticks); with the comp's own counter set just
        // short of its deadline, the mod's own next event makes the charge.
        [Tool(
            "jawa/comp_set",
            Description =
                "Reflectively WRITE one scalar instance field (private and inherited ones too) of a ThingComp on a live thing: " +
                "int and every integer width, float/double/decimal, bool, string, enum. thing = a ThingID or a defName (first " +
                "spawned match); comp = a substring of the comp's type name, an ambiguous one refused with the candidates. " +
                "Properties, lists, consts and readonly fields are refused; a refusal writes nothing. For putting a counter " +
                "near its deadline so the mod's own code acts on its next tick. GM-gated.",
            ResultDescription = "success, thing, resolvedBy, compType, member, before, after (read back), ticksGame.")]
        public static async Task<object> CompSet(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "ThingID or defName.")] string thing,
            [ToolParameter(Description = "Substring of the comp type name.")] string comp,
            [ToolParameter(Description = "The field's name.")] string member,
            [ToolParameter(Description = "The value, as text.")] string value)
        {
            return await ctx.OnMain(() =>
            {
                if (Current.ProgramState != ProgramState.Playing) return Fail("Not in a loaded game.");
                Thing t = ProbeFindThing(thing, out string how);
                if (t == null) return Fail("No thing matched '" + thing + "'.");
                if (!(t is ThingWithComps twc)) return Fail(t.ThingID + " is not ThingWithComps.");
                var hits = twc.AllComps.Where(x => x.GetType().Name.IndexOf(comp ?? "", StringComparison.OrdinalIgnoreCase) >= 0).ToList();
                if (hits.Count == 0) return Fail("No comp matches '" + comp + "'.", new { comps = twc.AllComps.Select(x => x.GetType().Name).ToList() });
                if (hits.Count > 1) return Fail("Ambiguous comp substring.", new { candidates = hits.Select(x => x.GetType().Name).ToList() });
                string err = JawaBenchStaticCallArgsCore.SetField(hits[0], member, value, out object before, out object after);
                if (err != null) return Fail(err);
                return (object)new { success = true, thing = t.ThingID, resolvedBy = how, compType = hits[0].GetType().FullName, member,
                                     before = ProbeRender(before), after = ProbeRender(after), ticksGame = TicksGameSafe() };
            }, cancellationToken);
        }
#endif

        // RIMMANDRAKE_BUILD_PYRE_CONTROLS_NO_BRIDGE_TOOL_CAN_RUN (2026-11-21): the Thing twin of comp_read. A Harmony postfix on
        // an INSTANCE getter of the thing itself (Pyrelands' wet roots on Plant.GrowthRateFactor_Temperature) was readable by no
        // tool: comp_read reads comps, static_call reaches statics. Reading the property through reflection runs the patched
        // getter, so the value is the one the game uses.
        [Tool(
            "jawa/thing_read",
            Description =
                "Reflectively read fields and non-indexer properties of live THINGS themselves (not their comps: comp_read), " +
                "INCLUDING private members and Harmony-patched instance getters (the getter runs, so a postfix is in the value), " +
                "e.g. Plant.GrowthRateFactor_Temperature. Select by thingIds (comma ThingIDs), defName (comma list) and/or rect " +
                "'x,z,w,h' on the CURRENT map; at least one is required (a whole-map read is refused). members = comma list, " +
                "required; a dotted member (needs.food.FoodFallPerTick) walks one field or getter per segment, and a null part reads " +
                "'null'. A member a thing does not have is listed under that row's missing[], never dropped; a getter that " +
                "throws reads 'ERR <type>: <message>'. READ-ONLY.",
            ResultDescription = "success, rows[] (id, defName, x, z, className, values{name:text}, missing[]), matched, truncated, limit, ticksGame.")]
        // LIMIT (limit, 200): the danger is a reply that carries every thing on a map (inspect_string's note: a whole-map read
        // is how the bridge livelocks the game). A cut is reported in the reply's truncated flag, never silent.
        public static async Task<object> ThingRead(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Comma list of field/property names to read.")] string members,
            [ToolParameter(Description = "Comma-separated ThingIDs.", DefaultValue = null)] string thingIds = null,
            [ToolParameter(Description = "Exact defName, or a comma list. Combines with rect.", DefaultValue = null)] string defName = null,
            [ToolParameter(Description = "Rect filter 'x,z,w,h'. Combines with defName.", DefaultValue = null)] string rect = null,
            [ToolParameter(Description = "Cap on rows returned; the reply's truncated flag says when the cap cut the list.", DefaultValue = 200)] int limit = 200)
        {
            var names = (members ?? "").Split(',').Select(q => q.Trim()).Where(q => q.Length > 0).ToList();
            if (names.Count == 0) return Fail("Give members (a comma list of field or property names).");
            var wantIds = new HashSet<string>((thingIds ?? "").Split(',').Select(q => q.Trim()).Where(q => q.Length > 0), StringComparer.OrdinalIgnoreCase);
            var wantDefs = new HashSet<string>((defName ?? "").Split(',').Select(q => q.Trim()).Where(q => q.Length > 0), StringComparer.OrdinalIgnoreCase);
            if (wantIds.Count == 0 && wantDefs.Count == 0 && string.IsNullOrWhiteSpace(rect))
                return Fail("Give thingIds, defName or rect: a whole-map read is refused.");
            CellRect? box = null;
            if (!string.IsNullOrWhiteSpace(rect))
            {
                var p = rect.Split(',');
                if (p.Length != 4 || !int.TryParse(p[0].Trim(), out var rx) || !int.TryParse(p[1].Trim(), out var rz)
                    || !int.TryParse(p[2].Trim(), out var rw) || !int.TryParse(p[3].Trim(), out var rh))
                    return Fail("rect must be 'x,z,w,h', got '" + rect + "'.");
                box = new CellRect(rx, rz, rw, rh);
            }
            return await ctx.OnMain<object>(() =>
            {
                if (Current.ProgramState != ProgramState.Playing) return Fail("Not in a loaded game.");
                Map map = Find.CurrentMap;
                if (map == null) return Fail("No current map.");
                const BindingFlags F = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
                var rows = new List<object>();
                int matched = 0;
                foreach (Thing t in map.listerThings.AllThings)
                {
                    cancellationToken.ThrowIfCancellationRequested();
                    if (t == null) continue;
                    if (wantIds.Count > 0 && !wantIds.Contains(t.ThingID)) continue;
                    if (wantDefs.Count > 0 && !wantDefs.Contains(t.def?.defName ?? "")) continue;
                    if (box.HasValue && (!t.Spawned || !box.Value.Contains(t.Position))) continue;
                    matched++;
                    if (rows.Count >= limit) continue;
                    Type ty = t.GetType();
                    var values = new Dictionary<string, string>();
                    var missing = new List<string>();
                    foreach (string name in names)
                    {
                        // A dotted member ('needs.food.FoodFallPerTick') walks one field or getter per segment from the
                        // thing; a segment the current object's type lacks lists the whole name under missing[], and a
                        // null part reads "null" (the rest of the path is not reached).
                        try
                        {
                            object cur = t;
                            bool found = true;
                            foreach (string seg in name.Split('.'))
                            {
                                if (cur == null) break;
                                Type ct = cur.GetType();
                                FieldInfo fi = null;
                                for (Type tt = ct; tt != null && fi == null; tt = tt.BaseType) fi = tt.GetField(seg, F | BindingFlags.DeclaredOnly);
                                PropertyInfo pi = null;
                                if (fi == null)
                                    for (Type tt = ct; tt != null && pi == null; tt = tt.BaseType)
                                    {
                                        PropertyInfo cand = tt.GetProperty(seg, F | BindingFlags.DeclaredOnly);
                                        if (cand != null && cand.CanRead && cand.GetIndexParameters().Length == 0) pi = cand;
                                    }
                                if (fi != null) cur = fi.GetValue(cur);
                                else if (pi != null) cur = pi.GetValue(cur, null);
                                else { found = false; break; }
                            }
                            if (found) values[name] = ProbeRenderOwner(cur);
                            else missing.Add(name);
                        }
                        catch (Exception e)
                        {
                            Exception x = e.InnerException ?? e;
                            values[name] = "ERR " + x.GetType().Name + ": " + x.Message;
                        }
                    }
                    rows.Add(new
                    {
                        id = t.ThingID, defName = t.def?.defName,
                        x = t.Spawned ? t.Position.x : (int?)null, z = t.Spawned ? t.Position.z : (int?)null,
                        className = ty.FullName, values, missing,
                    });
                }
                return (object)new { success = true, rows, matched, truncated = matched > rows.Count, limit, ticksGame = TicksGameSafe() };
            }, cancellationToken);
        }

        [Tool(
            "jawa/thing_ambient_temp",
            Description =
                "Read Thing.AmbientTemperature (the PAWN-level getter that postfix mods patch - " +
                "jawa/cell_temperature reads the map grid and cannot see such a patch) beside the raw " +
                "grid values it is derived from: the cell's room/grid temperature and the map outdoor " +
                "temperature. A difference between ambient and cellTemp IS the patched contribution. " +
                "thing = ThingID or defName (first spawned match). READ-ONLY.",
            ResultDescription = "success, thing, cell, ambient, cellTemp, cellTempOk, outdoor, delta (ambient - cellTemp), ticksGame.")]
        public static async Task<object> ThingAmbientTemp(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "ThingID or defName.")] string thing)
        {
            return await ctx.OnMain(() =>
            {
                if (Current.ProgramState != ProgramState.Playing) return Fail("Not in a loaded game.");
                Thing t = ProbeFindThing(thing, out string how);
                if (t == null) return Fail("No thing matched '" + thing + "'.");
                if (!t.Spawned || t.Map == null) return Fail(t.ThingID + " is not spawned.");
                float ambient = t.AmbientTemperature;
                bool ok = GenTemperature.TryGetTemperatureForCell(t.Position, t.Map, out float cellTemp);
                float outdoor = t.Map.mapTemperature.OutdoorTemp;
                return (object)new
                {
                    success = true, thing = t.ThingID, resolvedBy = how, cell = t.Position.ToString(),
                    ambient, cellTemp, cellTempOk = ok, outdoor, delta = ambient - cellTemp, ticksGame = TicksGameSafe(),
                };
            }, cancellationToken);
        }

#if JAWA_GM_TOOLS
        // Up to 12 ThingIDs of the wanted type on the current map, so a refusal names something callable.
        private static List<string> StaticCallThingCandidates(Type pt)
        {
            var outList = new List<string>();
            Map m = Find.CurrentMap ?? Find.Maps?.FirstOrDefault();
            if (m == null) return outList;
            IEnumerable<Thing> src = typeof(Pawn).IsAssignableFrom(pt) ? m.mapPawns.AllPawnsSpawned.Cast<Thing>() : m.listerThings.AllThings;
            foreach (Thing t in src)
            {
                if (!pt.IsInstanceOfType(t)) continue;
                outList.Add(t.ThingID);
                if (outList.Count >= 12) break;
            }
            return outList;
        }

        [Tool(
            "jawa/static_call",
            Description =
                "Invoke a PUBLIC STATIC method by type FullName + method name, for pure helpers a mod " +
                "script needs to exercise (e.g. RM_ZennaqLightning.Redirect). args = '|'-separated, " +
                "coerced by the parameter type: int/long and every integer width, float/double/decimal, bool, string, an enum by name or number, IntVec3 as 'x,y,z' (or 'x,z'), Vector2 as 'x,y', " +
                "Map as 'current' or a map index, a MapComponent subclass as 'current' or a map index (that map's component), ThingDef/any Def by defName, Thing/Pawn (or any Thing " +
                "subclass) by exact ThingID ('Human123') or bare thingIDNumber, current map first then every " +
                "map - refused with candidates when absent or not of the parameter's type; a void delegate (Action, " +
                "Action<T>) as 'noop', a callback that does nothing, or 'null'. Instance methods and " +
                "overload ambiguity are REFUSED with the candidate signatures. The return value is " +
                "rendered as text. Runs on the main thread. GM-gated: it can call anything public.",
            ResultDescription = "success, method (signature), result, ticksGame.")]
        public static async Task<object> StaticCall(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "Type.FullName, exact.")] string type,
            [ToolParameter(Description = "Method name.")] string method,
            [ToolParameter(Description = "'|'-separated arguments.")] string args = "")
        {
            return await ctx.OnMain(() =>
            {
                // the LIVE copy, never a pre-Prepatcher twin (see ResolveLiveType, RHOSSAK A3 2026-10-20)
                Type ty = ResolveLiveType(type, out _, out _);
                if (ty == null) return Fail("Type not found: " + type);
                string[] raw = string.IsNullOrEmpty(args) ? new string[0] : args.Split('|');
                var cands = ty.GetMethods(BindingFlags.Public | BindingFlags.Static)
                    .Where(m => m.Name == method && m.GetParameters().Length == raw.Length).ToList();
                if (cands.Count == 0) return Fail("No public static " + method + " with " + raw.Length + " params.",
                    new { available = ty.GetMethods(BindingFlags.Public | BindingFlags.Static).Where(m => m.Name == method).Select(m => m.ToString()).ToList() });
                if (cands.Count > 1) return Fail("Ambiguous overloads.", new { candidates = cands.Select(m => m.ToString()).ToList() });
                MethodInfo mi = cands[0];
                var ps = mi.GetParameters();
                var vals = new object[ps.Length];
                var resolved = new List<object>();
                for (int i = 0; i < ps.Length; i++)
                {
                    string a = raw[i].Trim();
                    Type pt = ps[i].ParameterType;
                    try
                    {
                        // scalars (every integer width, float/double/decimal, bool, string, enums): the Verse-free core
                        if (JawaBenchStaticCallArgsCore.Handles(pt)) vals[i] = JawaBenchStaticCallArgsCore.Coerce(pt, a);
                        else if (pt == typeof(IntVec3))
                        {
                            string[] z = a.Split(',');
                            vals[i] = z.Length == 2 ? new IntVec3(int.Parse(z[0]), 0, int.Parse(z[1])) : new IntVec3(int.Parse(z[0]), int.Parse(z[1]), int.Parse(z[2]));
                        }
                        else if (pt == typeof(UnityEngine.Vector2))
                        {
                            float[] f = JawaBenchStaticCallArgsCore.Floats(a, 2);
                            vals[i] = new UnityEngine.Vector2(f[0], f[1]);
                        }
                        else if (pt == typeof(Map))
                        {
                            vals[i] = a == "current" ? Find.CurrentMap : Find.Maps[int.Parse(a)];
                            if (vals[i] == null) return Fail("No map for argument " + i);
                        }
                        else if (typeof(MapComponent).IsAssignableFrom(pt))
                        {
                            // a map component arg ('current' or a map index): that map's component of the parameter's type
                            // (RM_SunHeatPatches.SunOffsetFor(Pawn, RM_MapComponent_ShadeGrid), DIRECT_SUN_LIVE_VERIFY_ANGLE_NOT_BIOME)
                            Map m = a == "current" ? Find.CurrentMap : Find.Maps[int.Parse(a)];
                            if (m == null) return Fail("No map for argument " + i);
                            vals[i] = m.GetComponent(pt);
                            if (vals[i] == null) return Fail("Map " + m.uniqueID + " has no " + pt.Name + " (arg " + i + ").");
                        }
                        else if (typeof(Def).IsAssignableFrom(pt))
                        {
                            if (a.Length == 0 || a == "null") { vals[i] = null; }
                            else
                            {
                                vals[i] = GenDefDatabase.GetDef(pt, a, false);
                                if (vals[i] == null) return Fail("No " + pt.Name + " named '" + a + "'.");
                            }
                        }
                        else if (typeof(Thing).IsAssignableFrom(pt))
                        {
                            // STATIC_CALL_WIDEN_PAWNS_NEED_NOT_APPLY: a Thing/Pawn arg by ThingID or thingIDNumber
                            if (a.Length == 0 || a == "null") { vals[i] = null; }
                            else
                            {
                                Thing found = StaticCallResolveThing(a, out string foundAt);
                                if (found == null)
                                    return Fail("No thing with ThingID or thingIDNumber '" + a + "' on any map (arg " + i + ", wants " + pt.Name + ").",
                                        new { candidates = StaticCallThingCandidates(pt) });
                                if (!pt.IsInstanceOfType(found))
                                    return Fail("Arg " + i + " '" + a + "' resolved to " + found.GetType().Name + " " + found.ThingID +
                                        " (" + foundAt + "), which is not a " + pt.Name + ".", new { candidates = StaticCallThingCandidates(pt) });
                                vals[i] = found;
                                resolved.Add(new { arg = i, thing = found.ThingID, type = found.GetType().Name, foundAt });
                            }
                        }
                        else if (JawaBenchStaticCallArgsCore.IsVoidDelegate(pt)) vals[i] = JawaBenchStaticCallArgsCore.Noop(pt, a);
                        else return Fail("Unsupported parameter type " + pt.Name + " (arg " + i + ").");
                    }
                    catch (Exception e) { return Fail("Cannot coerce arg " + i + " '" + a + "' to " + pt.Name + ": " + e.Message); }
                }
                try
                {
                    object r = mi.Invoke(null, vals);
                    return (object)new { success = true, method = mi.ToString(), result = ProbeRender(r), thingArgs = resolved, ticksGame = TicksGameSafe() };
                }
                catch (Exception e)
                {
                    Exception inner = e.InnerException ?? e;
                    // first stack frames too: an NRE inside a proof is otherwise unlocatable (the message is all the caller gets,
                    // and the log is reset by the runner); capped so a deep trace cannot bloat the reply
                    string st = inner.StackTrace ?? "";
                    string[] frames = st.Split('\n');
                    string top = string.Join(" <- ", frames.Take(6).Select(f => f.Trim()));
                    return Fail("Invoke threw " + inner.GetType().Name + ": " + inner.Message + (top.Length > 0 ? " | at " + top : ""));
                }
            }, cancellationToken);
        }
#endif
    }
}
