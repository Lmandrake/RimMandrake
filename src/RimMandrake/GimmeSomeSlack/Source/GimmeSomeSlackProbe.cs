using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using System.Text;
using HarmonyLib;
using RimMandrake.GimmeSomeSlack.Core;
using RimWorld;
using Verse;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack
{
    /// <summary>
    /// The functional script's state-read channel (validation.py live tier). No companion tool is
    /// needed: the script writes <see cref="request"/> with the existing jawa/mod_settings_field
    /// tool (it reads/writes any public static field by type name), the current map's
    /// RM_MapComponent_CordGraph services it on its next MapComponentUpdate (every frame, paused or
    /// not), and the answer lands in <see cref="result"/> as JSON with <see cref="serial"/> bumped.
    ///
    /// Commands (Run): census | rect: | strands: | fresh | artfit | motion | styles | settingscats | colonists | poll |
    /// rebuild | motionreset | select:/deselect | pawn: | set:&lt;settingsField&gt;=&lt;value&gt; | defaults | settingsroundtrip |
    /// sameframe:x,z,w,h / sameframe:clear (A8: spawns and destroys ONE steel wall).
    /// Read-only except set/defaults/settingsroundtrip (settings), poll/rebuild/motionreset (caches and counters), sameframe (one wall),
    /// select/deselect (the selection) and pawn: (drafts or teleports a colonist).
    /// </summary>
    public static class GimmeSomeSlackProbe
    {
        public static string request = "";
        public static string result = "";
        public static int serial;
        /// <summary>The current command finished an owed build before it read (census "settledForRead").</summary>
        private static bool readSettled;

        // Main-thread bridge fixture. Capture only during this battery's synchronous DrawAt call.
        private static GenDraw.FillableBarRequest? capturedBar;
        private static void CaptureBar(GenDraw.FillableBarRequest __0)
        {
            if (capturedBar.HasValue) throw new InvalidOperationException("Multiple bars in the Scrapper draw");
            capturedBar = __0;
        }

        /// <summary>jawa/static_call ScrapperArt lampID|northBatteryID. Pass its result to
        /// selftest_gimmesomeslack.py --no-export --scrapper-live to judge against the shipped PNGs.</summary>
        public static string ScrapperArt(Thing lamp, Building_Battery battery)
        {
            if (lamp.def.defName != "StandingLamp" || lamp.Graphic.path != DefDatabase<ThingStyleDef>.GetNamed("StandingLamp_Scrapper").graphicData.texPath
                || battery.Rotation != Rot4.North || battery.Graphic.path != DefDatabase<ThingStyleDef>.GetNamed("Battery_Scrapper").graphicData.texPath)
                throw new ArgumentException("Expected a Scrapper standing lamp and a north-facing Scrapper battery");

            float dropDz = Aerial.RM_MapComponent_Aerial.DeviceHome(lamp, battery.Position).z - lamp.TrueCenter().z;
            var origin = battery.DrawPos;
            var harmony = new Harmony("RimMandrake.GimmeSomeSlack.ScrapperArt");
            MethodInfo target = AccessTools.Method(typeof(GenDraw), nameof(GenDraw.DrawFillableBar));
            MethodInfo prefix = AccessTools.Method(typeof(GimmeSomeSlackProbe), nameof(CaptureBar));
            try
            {
                harmony.Patch(target, prefix: new HarmonyMethod(prefix));
                AccessTools.Method(typeof(Building_Battery), "DrawAt").Invoke(battery, new object[] { origin, false });
                var r = capturedBar ?? throw new InvalidOperationException("No battery bar reached GenDraw");
                if (r.preRotationOffset != UnityEngine.Vector2.zero)
                    throw new InvalidOperationException("Unexpected battery bar pre-rotation offset");
                return FormattableString.Invariant($"{{\"dropDz\":{dropDz},\"dx\":{r.center.x - origin.x},\"dz\":{r.center.z - origin.z},\"length\":{r.size.x},\"thickness\":{r.size.y},\"margin\":{r.margin},\"vertical\":{(r.rotation.IsHorizontal ? "true" : "false")}}}");
            }
            finally
            {
                capturedBar = null;
                harmony.Unpatch(target, prefix);
            }
        }

        public static void Service(Map map, RM_MapComponent_CordGraph comp)
        {
            if (string.IsNullOrEmpty(request) || Find.CurrentMap != map) return;
            string cmd = request.Trim();
            request = "";
            string res;
            try { res = Run(map, comp, cmd); }
            catch (Exception ex) { res = "{\"success\":false,\"cmd\":" + J.S(cmd) + ",\"error\":" + J.S(ex.ToString()) + "}"; }
            result = res;
            serial++;
        }

        // ---------------------------------------------------------------- site reveal verbs (validation_core.reveal), the same
        // shape as FlowWorks' HoseProbe answers them since the hose port moved that probe out of this mod
        private static string PawnJson(Pawn p) =>
            "{\"id\":" + p.thingIDNumber + ",\"name\":" + J.S(p.LabelShort) + ",\"pos\":[" + p.Position.x + "," + p.Position.z + "],\"drafted\":" + J.B(p.Drafted) +
            ",\"downed\":" + J.B(p.Downed) + ",\"job\":" + J.S(p.CurJobDef?.defName) + "}";

        /// <summary>colonists: every free colonist on this map with position, draft and job.</summary>
        private static string Colonists(Map map) =>
            "{\"success\":true,\"cmd\":\"colonists\",\"pawns\":[" + string.Join(",", map.mapPawns.FreeColonistsSpawned.Select(PawnJson)) + "]}";

        /// <summary>pawn:&lt;id&gt;=draft|undraft|tp:x,z -- stage a colonist (the fog reveal walks one to a site and back).</summary>
        private static string PawnVerb(Map map, string cmd)
        {
            string arg = cmd.Substring(5), val = "";
            int eq = arg.IndexOf('=');
            if (eq >= 0) { val = arg.Substring(eq + 1); arg = arg.Substring(0, eq); }
            Pawn p = int.TryParse(arg.Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out int n)
                ? map.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.thingIDNumber == n) : null;
            if (p == null) return "{\"success\":false,\"cmd\":" + J.S(cmd) + ",\"error\":\"no such pawn on this map\"}";
            if (val == "draft" || val == "undraft")
            {
                if (p.drafter == null) return "{\"success\":false,\"cmd\":" + J.S(cmd) + ",\"error\":\"pawn cannot be drafted\"}";
                p.drafter.Drafted = val == "draft";
            }
            else if (val.StartsWith("tp:"))
            {
                string[] t = val.Substring(3).Split(',');
                var c = new IntVec3(int.Parse(t[0], CultureInfo.InvariantCulture), 0, int.Parse(t[1], CultureInfo.InvariantCulture));
                if (!c.InBounds(map) || !c.Standable(map)) return "{\"success\":false,\"cmd\":" + J.S(cmd) + ",\"error\":\"cell not standable\"}";
                p.jobs?.StopAll();
                p.pather?.StopDead();
                p.Position = c;
                p.Notify_Teleported(true, true);
            }
            else if (val.Length > 0) return "{\"success\":false,\"cmd\":" + J.S(cmd) + ",\"error\":\"pawn verb must be draft|undraft|tp:x,z\"}";
            return "{\"success\":true,\"cmd\":" + J.S(cmd) + ",\"pawn\":" + PawnJson(p) + "}";
        }

        private static string Run(Map map, RM_MapComponent_CordGraph comp, string cmd)
        {
            // RIMMANDRAKE_SETTLE_SLACK_CUT_CENSUS_DEAD_END_POLL_LATE: a read of the laid set never answers from before a build the
            // component owes (a frame's build shows the previous pieces until the graph and lay workers land)
            readSettled = ProbeRead.ReadsLaidSet(cmd) && comp.SettleForRead();
            if (cmd == "census") return Census(map, comp);
            if (cmd == "colonists") return Colonists(map);                                   // site reveal (validation_core.reveal)
            if (cmd.StartsWith("pawn:")) return PawnVerb(map, cmd);
            if (cmd == "rebuild") { comp.Rebuild(true); return "{\"success\":true,\"cmd\":\"rebuild\",\"planned\":" + comp.LastPlanned + ",\"reused\":" + comp.LastReused + "}"; }
            if (cmd == "poll") { int f = comp.PollLive(); return "{\"success\":true,\"cmd\":\"poll\",\"flips\":" + f + "}"; }
            if (cmd == "fresh") return Fresh(map, comp);
            if (cmd == "artfit") return ArtFit(map, comp);
            if (cmd == "shapetable") return ShapeTable(comp);
            if (cmd == "kinks") return KinkTable(comp);
            if (cmd == "shapeaudit") return ShapeAudit(comp);
            if (cmd == "bends") return BendTable(comp);
            if (cmd.StartsWith("worlddump:")) return WorldDump(map, comp, cmd.Substring(10));
            if (cmd.StartsWith("strandsnear:")) return StrandsNear(comp, cmd.Substring(12));
            if (cmd == "doorstrays") return "{\"success\":true,\"cmd\":\"doorstrays\",\"strands\":" + comp.Pieces.Sum(p => p.Strands.Count) + ",\"strays\":" + comp.Pieces.Sum(p => p.Strands.Sum(q => q.DoorStrays)) + "}";
            if (cmd == "slack") return SlackTable(comp);
            if (cmd == "statics") return Statics();
            if (cmd == "switchlights") return SwitchLights(map);   // sc_switch_light (bar switch_light_reads_state)
            if (cmd.StartsWith("battery:")) return Battery(map, cmd.Substring(8));   // sc_switch_light: power comes and goes
            if (cmd.StartsWith("flick:")) return Flick(map, cmd.Substring(6));   // sc_switch_off_ends (his walk of 2026-11-20, row 1)
            if (cmd.StartsWith("ends:")) return EndsNear(comp, cmd.Substring(5));
            if (cmd.StartsWith("endkind:")) return EndKind(comp, cmd.Substring(8));   // RIMMANDRAKE_FIX_SLACK_CORD_ENDS_OWNER_CAUGHT_TWO
            if (cmd.StartsWith("joins:")) return Joins(comp, cmd.Substring(6));       // RIMMANDRAKE_BIND_SLACK_STUB_ANGLE_RULE_FOURTH_ASK
            if (cmd == "holes" || cmd.StartsWith("holes:")) return Holes(comp, cmd.Length > 6 ? cmd.Substring(6) : "");
            if (cmd == "wallfeed" || cmd.StartsWith("wallfeed:")) return WallFeedRead(map, comp, cmd.Length > 9 ? cmd.Substring(9) : "");   // his walk of 2026-12-15 7:26 AM (Core/WallFeed.cs)   // owner's walk of 2026-11-24: a cord is drawn into its hole
            if (cmd.StartsWith("under:")) return UnderAt(map, comp, cmd.Substring(6));   // sc_cords_under_items (bar cords_draw_under_things)
            if (cmd == "motion") return Motion(map, comp);
            if (cmd == "motionreset")
            {
                RM_MapComponent_CordGraph.SparksThrown = 0;
                return "{\"success\":true,\"cmd\":\"motionreset\"}";
            }
            // GSS_SLICE_FIX_LONE_REBUILD_HITS_140MS: open a fresh slice window before a spawn (winMaxSliceMs & co in motion)
            if (cmd == "slicereset") { comp.ResetSliceWindow(); return "{\"success\":true,\"cmd\":\"slicereset\"}"; }
            if (cmd.StartsWith("select:"))
            {
                // select the first powered thing at x,z (validation's selection-highlight row, B5)
                string[] xz = cmd.Substring(7).Split(',');
                var c = new IntVec3(int.Parse(xz[0], CultureInfo.InvariantCulture), 0, int.Parse(xz[1], CultureInfo.InvariantCulture));
                Thing t = c.InBounds(map) ? c.GetThingList(map).FirstOrDefault(x => x.TryGetComp<CompPower>() != null) : null;
                Find.Selector.ClearSelection();
                if (t != null) Find.Selector.Select(t, playSound: false, forceDesignatorDeselect: false);
                return "{\"success\":" + J.B(t != null) + ",\"cmd\":" + J.S(cmd) + ",\"thing\":" + J.S(t?.def.defName) + "}";
            }
            if (cmd == "deselect") { Find.Selector.ClearSelection(); return "{\"success\":true,\"cmd\":\"deselect\"}"; }
            if (cmd == "defaults")
            {
                GimmeSomeSlackSettings.ResetToDefaults();
                GimmeSomeSlackSettings.Apply();
                return "{\"success\":true,\"cmd\":\"defaults\"}";
            }
            // RIMMANDRAKE_TRIM_GSS_PROOF_SETTINGS_READS_THIRTY_SEVEN_PERCENT: "setmany:[defaults;]k=v;k2=v2" sets every key and
            // applies ONCE (each Apply regenerates the whole map, ~375 ms on a full list; a matrix board wrote defaults and then
            // each key with its own Apply). A key that does not take is reported in set/errors; the others still apply.
            if (cmd.StartsWith("setmany:"))
            {
                var done = new List<string>();
                var errs = new List<string>();
                foreach (string tok in cmd.Substring(8).Split(';').Select(t => t.Trim()).Where(t => t.Length > 0))
                {
                    if (tok == "defaults") { GimmeSomeSlackSettings.ResetToDefaults(); continue; }
                    string[] kv = tok.Split(new[] { '=' }, 2);
                    FieldInfo fi = kv.Length == 2 ? typeof(GimmeSomeSlackSettings).GetField(kv[0], BindingFlags.Public | BindingFlags.Static) : null;
                    try
                    {
                        if (fi == null) throw new ArgumentException(kv.Length == 2 ? "no settings field " + kv[0] : "not key=value");
                        fi.SetValue(null, fi.FieldType.IsEnum ? Enum.Parse(fi.FieldType, kv[1]) : Convert.ChangeType(kv[1], fi.FieldType, CultureInfo.InvariantCulture));
                        done.Add(J.S(kv[0]) + ":true");
                    }
                    catch (Exception e) { done.Add(J.S(kv[0]) + ":false"); errs.Add(J.S(kv[0]) + ":" + J.S(e.Message)); }
                }
                GimmeSomeSlackSettings.Apply();
                return "{\"success\":" + J.B(errs.Count == 0) + ",\"cmd\":\"setmany\",\"set\":{" + string.Join(",", done) + "},\"errors\":{" + string.Join(",", errs) + "}}";
            }
            if (cmd.StartsWith("set:"))
            {
                string[] kv = cmd.Substring(4).Split(new[] { '=' }, 2);
                FieldInfo fi = typeof(GimmeSomeSlackSettings).GetField(kv[0], BindingFlags.Public | BindingFlags.Static);
                if (fi == null) return "{\"success\":false,\"cmd\":" + J.S(cmd) + ",\"error\":" + J.S("no settings field " + kv[0]) + "}";
                object v = fi.FieldType.IsEnum ? Enum.Parse(fi.FieldType, kv[1]) : Convert.ChangeType(kv[1], fi.FieldType, CultureInfo.InvariantCulture);
                fi.SetValue(null, v);
                GimmeSomeSlackSettings.Apply();
                return "{\"success\":true,\"cmd\":" + J.S(cmd) + ",\"value\":" + J.S(Convert.ToString(fi.GetValue(null), CultureInfo.InvariantCulture)) + "}";
            }
            if (cmd.StartsWith("rect:")) return RectCensus(map, comp, cmd.Substring(5));   // lane E matrix runner
            if (cmd.StartsWith("strands:")) return StrandPaths(map, comp, cmd.Substring(8)); // CORD_STATIC_DYNAMIC_HANDOFF_1
            if (cmd.StartsWith("sameframe:")) return SameFrame(map, comp, cmd.Substring(10)); // GPT pre-release A8
            if (cmd == "settingscats")                                                       // B27: one Mod Settings entry
            {
                var mine = LoadedModManager.ModHandles.Where(m => m.Content?.PackageId == "mandrake.rm.gimmesomeslack").ToList();
                var listed = mine.Where(m => !m.SettingsCategory().NullOrEmpty()).Select(m => m.SettingsCategory()).ToList();
                return "{\"success\":true,\"cmd\":\"settingscats\",\"modHandles\":" + mine.Count + ",\"listed\":[" +
                       string.Join(",", listed.Select(J.S)) + "]}";
            }
            if (cmd == "styles") return StyleProbe.Report(map, comp);                       // lane C art styles
            if (cmd == "settingsroundtrip") return StyleProbe.SettingsRoundTrip();         // lane C
            // GPT pre-release B25: the command is its own JSON string (it may hold a quote), never pasted inside the error text
            return "{\"success\":false,\"cmd\":" + J.S(cmd) + ",\"error\":\"unknown command\"}";
        }

        /// <summary>CORD_STATIC_DYNAMIC_HANDOFF_1: "x,z,w,h" -- every strand of every piece with a point inside the rect,
        /// with how it is drawn RIGHT NOW: printedStatic (in the static mesh its owner section printed at its last
        /// regenerate, SectionLayer_RM_MessyCords.PrintedStatic), dynamic (always false since wind moves no ground cord,
        /// owner 2026-11-16), paths = the two summed (1 is correct; 0 = drawn by neither, 2 = drawn twice).
        /// ownerPrinted=false means the owner section has not regenerated since load (off screen) and printedStatic is
        /// UNMEASURED for it. Read-only.</summary>
        private static string StrandPaths(Map map, RM_MapComponent_CordGraph comp, string args)
        {
            int[] a = args.Split(',').Select(t => int.Parse(t.Trim(), CultureInfo.InvariantCulture)).ToArray();
            int x0 = a[0], z0 = a[1], x1 = a[0] + a[2] - 1, z1 = a[1] + a[3] - 1;
            var sb = new StringBuilder("{\"success\":true,\"cmd\":\"strands\"");
            void F(string k, string v) => sb.Append(",\"").Append(k).Append("\":").Append(v);
            F("ticksGame", Find.TickManager.TicksGame.ToString());
            F("windSpeed", J.D(map.windManager.WindSpeed));   // B7: the no-ground-sway row needs wind to mean anything
            var rows = new List<string>();
            int bad = 0;
            foreach (LaidPiece p in comp.Pieces)
            {
                IntVec3 own = CordWorldAdapter.I(p.Owner);
                IntVec3 botLeft = new IntVec3(own.x / Section.Size * Section.Size, 0, own.z / Section.Size * Section.Size);
                string skey = SectionLayer_RM_MessyCords.SectionKey(map, botLeft);
                bool ownerPrinted = SectionLayer_RM_MessyCords.PrintedStatic.TryGetValue(skey, out HashSet<string> printed);
                for (int i = 0; i < p.Strands.Count; i++)
                {
                    CordStrand s = p.Strands[i];
                    if (s.Pts == null || !s.Pts.Any(q => { IntVec3 c = CordWorldAdapter.I(q.Floor); return c.x >= x0 && c.x <= x1 && c.z >= z0 && c.z <= z1; })) continue;
                    bool st = ownerPrinted && printed.Contains(p.Key + "#" + i);
                    const bool dyn = false;
                    int paths = (st ? 1 : 0) + (dyn ? 1 : 0);
                    if (ownerPrinted && paths != 1) bad++;
                    IntVec3 pin = s.Pts.Count > 0 ? CordWorldAdapter.I(s.Pts[0].Floor) : IntVec3.Invalid;
                    rows.Add("{\"key\":" + J.S(p.Key + "#" + i) + ",\"owner\":" + J.S(own.x + "," + own.z) + ",\"ownerSection\":" + J.S(skey)
                        + ",\"pin\":" + J.S(pin.x + "," + pin.z) + ",\"pinSection\":" + J.S(pin.InBounds(map) ? SectionLayer_RM_MessyCords.SectionKey(map, new IntVec3(pin.x / Section.Size * Section.Size, 0, pin.z / Section.Size * Section.Size)) : "off")
                        + ",\"lifted\":" + J.B(s.Lifted)
                        + ",\"ownerPrinted\":" + J.B(ownerPrinted) + ",\"printedStatic\":" + J.B(st) + ",\"dynamic\":" + J.B(dyn) + ",\"paths\":" + paths + "}");
                }
            }
            F("strandCount", rows.Count.ToString());
            F("badPaths", bad.ToString());
            F("strands", "[" + string.Join(",", rows) + "]");
            return sb.Append("}").ToString();
        }

        /// <summary>Lane E (Northstar matrix runner, 2026-10-02): the census restricted to one scene's rect
        /// "x,z,w,h[,maxPts]" -- every graph node inside it (type, cell, live, wall terminal), the cord edges with an
        /// end inside it, its laid pieces (strands, decals, unwalkable vertices, per-edge hashes, a scene geometry
        /// hash), the strand bounding box (sprawl), the distinct power nets of the transmitters inside it, and the
        /// laid vertices themselves (decimated to maxPts) for the screenshot wire mask. Read-only.</summary>
        private static string RectCensus(Map map, RM_MapComponent_CordGraph comp, string args)
        {
            int[] a = args.Split(',').Select(s => int.Parse(s.Trim(), CultureInfo.InvariantCulture)).ToArray();
            int x0 = a[0], z0 = a[1], x1 = a[0] + a[2] - 1, z1 = a[1] + a[3] - 1, maxPts = a.Length > 4 ? a[4] : 4000;
            bool In(int x, int z) => x >= x0 && x <= x1 && z >= z0 && z <= z1;
            var sb = new StringBuilder("{\"success\":true,\"cmd\":\"rect\"");
            void F(string k, string v) => sb.Append(",\"").Append(k).Append("\":").Append(v);
            F("ticksGame", Find.TickManager.TicksGame.ToString());
            F("enabled", J.B(GimmeSomeSlackSettings.enabled));
            F("rect", "[" + x0 + "," + z0 + "," + a[2] + "," + a[3] + "]");
            var nets = new HashSet<PowerNet>();
            foreach (PowerNet n in map.powerNetManager.AllNetsListForReading)
                if (n.transmitters.Any(t => t?.parent != null && In(t.parent.Position.x, t.parent.Position.z))) nets.Add(n);
            F("nets", nets.Count.ToString());
            F("netsLive", nets.Count(n => n.HasActivePowerSource).ToString());
            CordGraph gr = comp.Graph;
            if (gr == null || !GimmeSomeSlackSettings.enabled) { sb.Append(",\"graph\":false}"); return sb.ToString(); }
            F("graph", "true");
            F("conduitCells", gr.Cells.Count(c => In(c.X, c.Z)).ToString());
            var nodes = new List<string>();
            foreach (CordNode nd in gr.Nodes.Values.Where(n => In(n.Cell.X, n.Cell.Z)))
            {
                PowerNet net = map.powerNetGrid.TransmittedPowerNetAt(CordWorldAdapter.I(nd.Cell));
                bool? reg = comp.EndLive(nd.Cell);
                nodes.Add("{\"t\":" + J.S(nd.OracleName) + ",\"c\":[" + nd.Cell.X + "," + nd.Cell.Z + "],\"netLive\":" +
                          J.B(net != null && net.HasActivePowerSource) + ",\"reg\":" + (reg.HasValue ? J.B(reg.Value) : "null") +
                          ",\"wt\":" + J.B(nd.WallTerminal) + "}");
            }
            F("nodes", J.Arr(nodes));
            int edges = 0, across = 0, unnetted = 0;
            foreach (CordEdge e in gr.CordEdges())
            {
                Cell ca = gr.CellOf(e.A), cb = gr.CellOf(e.B);
                if (!In(ca.X, ca.Z) && !In(cb.X, cb.Z)) continue;
                edges++;
                PowerNet na = map.powerNetGrid.TransmittedPowerNetAt(CordWorldAdapter.I(ca));
                PowerNet nb = map.powerNetGrid.TransmittedPowerNetAt(CordWorldAdapter.I(cb));
                if (na == null || nb == null) unnetted++; else if (na != nb) across++;
            }
            F("cordEdges", edges.ToString());
            F("cordsAcrossNets", across.ToString());
            F("cordEndsWithoutNet", unnetted.ToString());
            CordWorld w = comp.LastWorld;
            var mine = comp.Pieces.Where(p => In(p.Owner.X, p.Owner.Z)).OrderBy(p => p.Key, StringComparer.Ordinal).ToList();
            int strands = 0, bad = 0, fell = 0, unroutable = 0, total = 0;
            double bx0 = double.MaxValue, bz0 = double.MaxValue, bx1 = double.MinValue, bz1 = double.MinValue;
            // GPT pre-release B23: cords OWNED outside the rect but laid into it are counted by the edge census above, so their
            // vertices inside the rect are audited too (verticesInUnwalkable); the other fields stay per owned piece
            int incoming = 0;
            if (w != null)
                foreach (LaidPiece p in comp.Pieces)
                {
                    if (In(p.Owner.X, p.Owner.Z)) continue;
                    bool entered = false;
                    foreach (CordStrand s in p.Strands)
                    {
                        if (s.OverFace) continue;
                        List<V2> tq = CordAudit.TrimUnderArt(w, s.Pts);
                        for (int i = 1; i < tq.Count - 1; i++)
                        {
                            Cell f = tq[i].Floor;
                            if (!In(f.X, f.Z)) continue;
                            entered = true;
                            if (!w.IsWalkable(f)) bad++;
                        }
                    }
                    if (entered) incoming++;
                }
            foreach (LaidPiece p in mine)
            {
                if (p.Unroutable) unroutable++;
                foreach (CordStrand s in p.Strands)
                {
                    strands++;
                    if (s.FellBack) fell++;
                    total += s.Pts.Count;
                    foreach (V2 q in s.Pts) { bx0 = Math.Min(bx0, q.X); bz0 = Math.Min(bz0, q.Z); bx1 = Math.Max(bx1, q.X); bz1 = Math.Max(bz1, q.Z); }
                    if (s.OverFace || w == null) continue;
                    List<V2> tq = CordAudit.TrimUnderArt(w, s.Pts);            // the SelfTest's floor rule, one instrument
                    for (int i = 1; i < tq.Count - 1; i++) if (!w.IsWalkable(tq[i].Floor)) bad++;
                }
            }
            F("pieces", mine.Count.ToString());
            F("strands", strands.ToString());
            F("verticesInUnwalkable", bad.ToString());
            F("incomingPieces", incoming.ToString());
            F("fellBack", fell.ToString());
            F("unroutable", unroutable.ToString());
            F("dives", mine.Sum(p => p.Dives).ToString());
            F("laidPoints", total.ToString());
            F("strandBBox", strands == 0 ? "null" : "[" + J.D(bx0) + "," + J.D(bz0) + "," + J.D(bx1) + "," + J.D(bz1) + "]");
            F("decals", "{" + string.Join(",", mine.SelectMany(p => p.Decals).GroupBy(d => d.Kind.ToString()).OrderBy(x => x.Key)
                .Select(x => J.S(x.Key) + ":" + x.Count())) + "}");
            var ends = new List<string>();
            foreach (LaidPiece p in mine)
                foreach (CordEnd e in p.Ends)
                {
                    PowerNet net = map.powerNetGrid.TransmittedPowerNetAt(CordWorldAdapter.I(e.NetCell));
                    bool? reg = comp.EndLive(e.NetCell);
                    ends.Add("{\"cell\":[" + e.NetCell.X + "," + e.NetCell.Z + "],\"wall\":" + J.B(e.Wall) + ",\"registryLive\":" +
                             (reg.HasValue ? J.B(reg.Value) : "null") + ",\"netLive\":" + J.B(net != null && net.HasActivePowerSource) + "}");
                }
            F("ends", J.Arr(ends));
            ulong hsh = 1469598103934665603UL;
            var per = new List<string>();
            foreach (LaidPiece p in mine.Where(x => x.EndA != null))
            {
                ulong h = p.GeometryHash();
                hsh = (hsh ^ h) * 1099511628211UL;
                per.Add(J.S(EdgeName(p)) + ":" + J.S(h.ToString("x16")));
            }
            F("edgeHashes", "{" + string.Join(",", per) + "}");
            F("geometryHash", J.S(hsh.ToString("x16")));
            int stride = Math.Max(1, (total + maxPts - 1) / Math.Max(1, maxPts));
            var lines = new List<string>();
            foreach (LaidPiece p in mine)
                foreach (CordStrand s in p.Strands)
                {
                    var pts = new List<string>();
                    for (int i = 0; i < s.Pts.Count; i += stride) pts.Add("[" + J.D(s.Pts[i].X) + "," + J.D(s.Pts[i].Z) + "]");
                    V2 last = s.Pts[s.Pts.Count - 1];
                    if ((s.Pts.Count - 1) % stride != 0) pts.Add("[" + J.D(last.X) + "," + J.D(last.Z) + "]");
                    if (pts.Count >= 2) lines.Add("[" + string.Join(",", pts) + "]");
                }
            F("polyStride", stride.ToString());
            F("polylines", J.Arr(lines));
            sb.Append("}");
            return sb.ToString();
        }

        private static string EdgeName(LaidPiece p) => p.EndA + "|" + p.EndB;

        /// <summary>GPT pre-release B26: a list setting (excludedConduits) as a JSON array of its elements, not its type name.</summary>
        internal static string SettingJson(object v)
        {
            if (v is System.Collections.IEnumerable e && !(v is string))
                return "[" + string.Join(",", e.Cast<object>().Select(o => J.S(Convert.ToString(o, CultureInfo.InvariantCulture)))) + "]";
            return J.S(Convert.ToString(v, CultureInfo.InvariantCulture));
        }

        /// <summary>A from-scratch build on the live map with the inputs production builds with (Fresh, SameFrame).</summary>
        private static List<LaidPiece> FreshPieces(Map map) => RM_MapComponent_CordGraph.FreshBuild(map);

        /// <summary>Order-free fingerprint of a set of laid pieces (key + geometry hash of every cord edge).</summary>
        private static string SceneHash(IEnumerable<LaidPiece> pieces)
        {
            ulong h = 1469598103934665603UL;
            foreach (string k in pieces.Where(p => p.EndA != null).Select(p => p.Key + "=" + p.GeometryHash().ToString("x16")).OrderBy(x => x, StringComparer.Ordinal))
                foreach (char ch in k) { h ^= ch; h *= 1099511628211UL; }
            return h.ToString("x16");
        }

        internal static Thing sameFrameWall;   // emptied by GssSessionReset: a Thing from a prior game must never pass the Map check (Codex review 2026-11-09)
        private static Map sameFrameMap;

        /// <summary>GPT pre-release A8 (the builtFrame latch): ALL inside one frame (this runs in MapComponentUpdate) --
        /// comp.Rebuild() latches builtFrame, then ONE steel wall is spawned on the middle cell of a plain floor strand
        /// inside "x,z,w,h" (an empty standable cell, no building), then every section around the cell is put through
        /// vanilla Section.TryUpdate(view), which regenerates our layer (PiecesForSection sees builtFrame == this
        /// frame) and CONSUMES the dirty flags, exactly what MapDrawerUpdate would do. Reports whether the wall
        /// changes the route at all (pre-wall pieces vs a fresh build with the wall) and whether the component's pieces
        /// were still the pre-wall set right after the in-frame regenerate (inFrameStale: the latch held). The harness
        /// waits 2 frames and runs `fresh`. "sameframe:clear" destroys the wall. Writes: one wall.</summary>
        /// <summary>Destroys the tracked probe wall where it stands, if it still stands on the map it was spawned on (the
        /// session reset forgets a prior game's wall, so a Thing from another game is never touched).</summary>
        private static bool DestroySameFrameWall()
        {
            bool had = sameFrameWall != null && sameFrameMap != null && sameFrameWall.Spawned && sameFrameWall.Map == sameFrameMap;
            if (had) sameFrameWall.Destroy(DestroyMode.Vanish);
            return had;
        }

        /// <summary>Forgets the probe wall and its map (session reset, and after every clear).</summary>
        internal static void ResetSameFrame() { sameFrameWall = null; sameFrameMap = null; }

        private static string SameFrame(Map map, RM_MapComponent_CordGraph comp, string args)
        {
            if (args == "clear")
            {
                bool had = DestroySameFrameWall();
                ResetSameFrame();
                return "{\"success\":true,\"cmd\":\"sameframe:clear\",\"destroyed\":" + J.B(had) + "}";
            }
            int[] a = args.Split(',').Select(t => int.Parse(t.Trim(), CultureInfo.InvariantCulture)).ToArray();
            var rect = new CellRect(a[0], a[1], a[2], a[3]);
            DestroySameFrameWall();   // review: never leave an earlier wall behind, on whichever map of this game it stands
            ResetSameFrame();
            int frame = UnityEngine.Time.frameCount;
            comp.Rebuild(true);
            string pre = SceneHash(comp.Pieces);
            string freshPre = SceneHash(FreshPieces(map));   // review: "the wall changed the route" compares fresh with fresh
            IntVec3 cell = IntVec3.Invalid;
            foreach (CordStrand s in comp.Pieces.SelectMany(p => p.Strands))
            {
                if (s.Lifted || s.OverFace || s.Pts == null || s.Pts.Count < 3) continue;
                IntVec3 c = CordWorldAdapter.I(s.Pts[s.Pts.Count / 2].Floor);
                if (!rect.Contains(c) || !c.InBounds(map) || !c.Standable(map) || c.GetEdifice(map) != null) continue;
                if (c.GetThingList(map).Any(t => t is Building || t is Pawn)) continue;
                cell = c;
                break;
            }
            if (!cell.IsValid)
                return "{\"success\":false,\"cmd\":\"sameframe\",\"error\":\"no empty plain floor strand cell in the rect\"}";
            Thing wall = ThingMaker.MakeThing(ThingDefOf.Wall, ThingDefOf.Steel);
            wall.SetFaction(Faction.OfPlayer);
            sameFrameWall = GenSpawn.Spawn(wall, cell, map);
            sameFrameMap = map;
            bool haveView = Find.CurrentMap == map && Find.CameraDriver != null;
            CellRect view = haveView ? Find.CameraDriver.CurrentViewRect : CellRect.Empty;
            int regenerated = 0, sectionsTried = 0;
            var seen = new HashSet<Section>();
            foreach (IntVec3 c in CellRect.CenteredOn(cell, 1).ClipInsideMap(map))
            {
                Section sec = map.mapDrawer.SectionAt(c);
                if (sec == null || !seen.Add(sec)) continue;
                sectionsTried++;
                if (sec.TryUpdate(view)) regenerated++;
            }
            string after = SceneHash(comp.Pieces);
            string freshNow = SceneHash(FreshPieces(map));
            bool sameFrameKept = UnityEngine.Time.frameCount == frame;
            return "{\"success\":true,\"cmd\":\"sameframe\",\"cell\":" + J.S(cell.x + "," + cell.z) + ",\"frame\":" + frame +
                   ",\"oneFrame\":" + J.B(sameFrameKept) + ",\"onScreen\":" + J.B(haveView && view.Contains(cell)) +
                   ",\"sectionsTried\":" + sectionsTried + ",\"sectionsRegenerated\":" + regenerated +
                   ",\"preHash\":" + J.S(pre) + ",\"afterRegenHash\":" + J.S(after) + ",\"freshHash\":" + J.S(freshNow) +
                   ",\"freshPreHash\":" + J.S(freshPre) +
                   ",\"wallChangesRoute\":" + J.B(freshNow != freshPre) + ",\"inFrameStale\":" + J.B(freshNow != freshPre && after == pre) + "}";
        }

        private static string Fresh(Map map, RM_MapComponent_CordGraph comp)
        {
            List<LaidPiece> fresh = FreshPieces(map);
            var cur = comp.Pieces.Where(p => p.EndA != null).ToDictionary(p => p.Key, p => p.GeometryHash());
            int same = 0, diff = 0, missing = 0;
            var freshKeys = new HashSet<string>();
            foreach (LaidPiece p in fresh.Where(p => p.EndA != null))
            {
                freshKeys.Add(p.Key);
                if (!cur.TryGetValue(p.Key, out ulong h)) missing++;
                else if (h == p.GeometryHash()) same++;
                else diff++;
            }
            int extra = cur.Keys.Count(k => !freshKeys.Contains(k));
            // the keys either side holds alone (RIMMANDRAKE_EXPLAIN_GSS_D2_SPLIT_ONCE_IN_TWELVE: "missing 1 + extra 1" never named its edge)
            string only(IEnumerable<string> ks) => "[" + string.Join(",", ks.Take(12).Select(J.S)) + "]";
            return "{\"success\":true,\"cmd\":\"fresh\",\"edges\":" + fresh.Count(p => p.EndA != null) + ",\"same\":" + same +
                   ",\"different\":" + diff + ",\"missing\":" + missing + ",\"extra\":" + extra + ",\"offscreenRebuilds\":" + comp.OffscreenRebuilds + ",\"pending\":" + comp.LastPending +
                   ",\"freshOnly\":" + only(freshKeys.Where(k => !cur.ContainsKey(k))) + ",\"liveOnly\":" + only(cur.Keys.Where(k => !freshKeys.Contains(k))) + "}";
        }

        /// <summary>Polish pass 2026-10-02: the art-fit audit on the LIVE laid pieces (the same
        /// Core.CordAudit the SelfTest runs), every decal's pose, the render queues our materials hold,
        /// and the queue/shader/altitude of whatever wall and rock edifices our stubs sit on.</summary>
        /// <summary>cord_shape_variation_probe: the pairwise shape distance table per length class of the cords now laid.</summary>
        private static string ShapeTable(RM_MapComponent_CordGraph comp)
        {
            var inv = CultureInfo.InvariantCulture;
            string one(ShapeClass c) => "{\"length\":" + c.Length + ",\"cords\":" + c.Cords + ",\"pairs\":" + c.Pairs + ",\"tooAlike\":" + c.TooAlike +
                ",\"min\":" + (c.Pairs > 0 ? c.MinDistance.ToString("0.000", inv) : "null") + ",\"mean\":" + c.MeanDistance.ToString("0.000", inv) + "}";
            List<ShapeClass> t = CordShape.Table(comp.Pieces);
            return "{\"success\":true,\"cmd\":\"shapetable\",\"tooAlikeBelow\":" + CordShape.TooAlikeBelow.ToString("0.00", inv) +
                   ",\"classes\":[" + string.Join(",", t.Select(one)) + "]}";
        }

        /// <summary>never_taut_straight_cord as a number: laid length over the chord of every cord strand spanning 3+ cells, tautest first.
        /// A straight line reads 1 through the same arithmetic.</summary>
        private static string SlackTable(RM_MapComponent_CordGraph comp)
        {
            var inv = CultureInfo.InvariantCulture;
            var all = new List<KeyValuePair<double, string>>();
            foreach (LaidPiece p in comp.Pieces)
            {
                if (p.EndA == null || p.Unroutable) continue;
                foreach (CordStrand s in p.Strands)
                {
                    if (s.OverFace || s.Pts.Count < 2) continue;
                    double len = 0;
                    for (int i = 1; i < s.Pts.Count; i++) len += Math.Sqrt(Math.Pow(s.Pts[i].X - s.Pts[i - 1].X, 2) + Math.Pow(s.Pts[i].Z - s.Pts[i - 1].Z, 2));
                    V2 a = s.Pts[0], b = s.Pts[s.Pts.Count - 1];
                    double chord = Math.Sqrt(Math.Pow(b.X - a.X, 2) + Math.Pow(b.Z - a.Z, 2));
                    if (chord < 3) continue;
                    double r = len / chord;
                    all.Add(new KeyValuePair<double, string>(r, "{\"key\":" + J.S(p.Key) + ",\"chord\":" + chord.ToString("0.0", inv) + ",\"ratio\":" + r.ToString("0.000", inv) + "}"));
                }
            }
            all.Sort((x, y) => x.Key.CompareTo(y.Key));
            return "{\"success\":true,\"cmd\":\"slack\",\"strands\":" + all.Count + ",\"under115\":" + all.Count(k => k.Key < 1.15) + ",\"under13\":" + all.Count(k => k.Key < 1.3) +
                   ",\"median\":" + (all.Count > 0 ? all[all.Count / 2].Key.ToString("0.000", inv) : "null") +
                   ",\"tautest\":[" + string.Join(",", all.Take(12).Select(k => k.Value)) + "]}";
        }

        /// <summary>The session-wide tables GssSessionReset empties, read back (sc_statics_new_game).</summary>
        private static string Statics()
        {
            return "{\"success\":true,\"cmd\":\"statics\",\"resets\":" + GssSessionReset.resets + ",\"taps\":" + Aerial.TapRegistry.Count +
                   ",\"conduitPick\":" + J.S(Aerial.ConduitStylePicker.LastPicked(ThingDefOf.PowerConduit) ?? "") + ",\"skipReseed\":" + J.B(Aerial.CompAerialAnchor.debugSkipReseed) + "}";
        }

        /// <summary>Sharp corners and straight rods on every laid strand (CordShapeAudit), as drawn.</summary>
        private static string ShapeAudit(RM_MapComponent_CordGraph comp)
        {
            var t = new CordShapeAudit.Tally();
            foreach (LaidPiece p in comp.Pieces)
                foreach (CordStrand s in p.Strands) t.Add(p, s);
            return "{\"success\":true,\"cmd\":\"shapeaudit\",\"audit\":" + t.Json() + "}";
        }

        /// <summary>strandsnear:x,z,r -- the polyline of every strand passing within r cells of a point.</summary>
        private static string StrandsNear(RM_MapComponent_CordGraph comp, string args)
        {
            var inv = CultureInfo.InvariantCulture;
            double[] a = args.Split(',').Select(t => double.Parse(t, inv)).ToArray();
            var at = new V2(a[0], a[1]);
            var rows = new List<string>();
            foreach (LaidPiece p in comp.Pieces)
                foreach (CordStrand s in p.Strands)
                    if (s.Pts != null && s.Pts.Any(q => V2.Dist(q, at) <= a[2]))
                        rows.Add("{\"piece\":" + J.S(p.EndA == null ? p.Key : p.EndA + "|" + p.EndB) + ",\"pts\":[" + string.Join(",", s.Pts.Select(q => "[" + q.X.ToString("0.###", inv) + "," + q.Z.ToString("0.###", inv) + "]")) + "]}");
            return "{\"success\":true,\"cmd\":\"strandsnear\",\"rows\":[" + string.Join(",", rows) + "]}";
        }

        /// <summary>worlddump:NAME -- this map's cord world, options and live cells as JSON beside the game's saves, for the offline shape lab (SelfTest --lab).</summary>
        private static string WorldDump(Map map, RM_MapComponent_CordGraph comp, string name)
        {
            CordWorld w = CordWorldAdapter.Snapshot(map);
            BuildOptions opt = RM_MapComponent_CordGraph.MapBuildOptions(map, out Dictionary<Cell, Aerial.CellStyle> styled, out _, out _);
            var inv = CultureInfo.InvariantCulture;
            string L(IEnumerable<Cell> cs) => "[" + string.Join(",", cs.Select(c => "[" + c.X + "," + c.Z + "]")) + "]";
            var conduit = w.ConduitCells().ToList();
            var blocked = new List<string>();
            var doors = new List<Cell>();
            var buried = new List<Cell>();
            var busy = new List<Cell>();
            var furniture = new List<Cell>();
            var costs = new List<string>();
            CompPower[] powers = CordWorldAdapter.MachinePowerComps(map).ToArray();
            var powerById = new Dictionary<string, CompPower>(StringComparer.Ordinal);
            foreach (CompPower c in powers)
            {
                powerById["t" + c.parent.thingIDNumber] = c;
                powerById["c" + c.parent.thingIDNumber] = c;
            }
            var shown = new HashSet<string>(w.Machines.Select(m => m.Id), StringComparer.Ordinal);
            var incoming = new HashSet<string>(w.Machines.SelectMany(m => m.MachineLinks), StringComparer.Ordinal);
            string ParentFields(string id)
            {
                powerById.TryGetValue(id, out CompPower c);
                Thing p = c?.connectParent?.parent;
                return ",\"connectParent\":" + (p == null ? "null" : "[" + p.Position.x + "," + p.Position.z + "]")
                    + ",\"parentDraw\":" + (p == null ? "null" : J.S(ConduitVisuals.HookupTo(p).ToString()));
            }
            var unhooked = new List<string>();
            foreach (CompPower c in powers)
            {
                Thing th = c.parent;
                string suffix = th.thingIDNumber.ToString();
                if (shown.Contains("t" + suffix) || shown.Contains("c" + suffix)) continue;
                string id = (c.TransmitsPowerNow ? "t" : "c") + suffix;
                CellRect r = th.OccupiedRect();
                unhooked.Add("{\"id\":" + J.S(id) + ",\"x\":" + r.minX + ",\"z\":" + r.minZ
                    + ",\"w\":" + r.Width + ",\"h\":" + r.Height + ParentFields(id)
                    + ",\"hasHookup\":false,\"hasLink\":" + J.B(incoming.Contains(id)) + "}");
            }
            for (int z = 0; z < w.Height; z++)
                for (int x = 0; x < w.Width; x++)
                {
                    var c = new Cell(x, z);
                    if (!w.IsWalkable(c)) blocked.Add("[" + x + "," + z + "," + (int)w.BlockAt(c) + "]");
                    if (w.IsDoor(c)) doors.Add(c);
                    if (w.IsWalkable(c) && w.IsBuried(c)) buried.Add(c);
                    if (w.IsBusy(c)) busy.Add(c);
                    if (w.IsFurniture(c)) furniture.Add(c);
                    if (w.ExtraCost(c) != 0f) costs.Add("[" + x + "," + z + "," + w.ExtraCost(c).ToString(inv) + "]");
                }
            var machines = w.Machines.Select(m => "{\"id\":" + J.S(m.Id) + ",\"def\":" + J.S(m.DefName ?? "") + ",\"baseDz\":" + m.BaseDz.ToString(inv) + ",\"kind\":" + (int)m.Kind + ",\"x\":" + m.X0 + ",\"z\":" + m.Z0 + ",\"w\":" + m.W + ",\"h\":" + m.H + ",\"hookups\":" + L(m.Hookups)
                + ",\"links\":[" + string.Join(",", m.MachineLinks.Select(J.S)) + "],\"insets\":[" + m.InsetS.ToString(inv) + "," + m.InsetN.ToString(inv) + "," + m.InsetE.ToString(inv) + "," + m.InsetW.ToString(inv) + "]"
                + ParentFields(m.Id) + ",\"hasHookup\":" + J.B(m.Hookups.Count > 0)
                + ",\"hasLink\":" + J.B(m.MachineLinks.Count > 0 || incoming.Contains(m.Id))
                + (m.HasHome ? ",\"home\":[" + m.HomeX + "," + m.HomeZ + "]" : "") + (m.Foot ? ",\"foot\":true" : "") + ",\"side\":" + J.B(m.SidePorts) + "}");
            string text = "{\"w\":" + w.Width + ",\"h\":" + w.Height + ",\"conduit\":" + L(conduit) + ",\"blocked\":[" + string.Join(",", blocked) + "],\"doors\":" + L(doors) + ",\"buried\":" + L(buried) + ",\"busy\":" + L(busy) + ",\"furniture\":" + L(furniture) + ",\"costs\":[" + string.Join(",", costs) + "]"
                + ",\"connectParentData\":true,\"unhooked\":[" + string.Join(",", unhooked) + "]"
                + ",\"machines\":[" + string.Join(",", machines) + "],\"live\":" + L(conduit.Where(c => CordWorldAdapter.IsLive(map, c)))
                + ",\"strips\":" + L(styled.Where(kv => kv.Value.Look == "Modern").Select(kv => kv.Key)) + ",\"boxes\":" + L(styled.Where(kv => kv.Value.Look != "Modern").Select(kv => kv.Key))
                // each styled cell's look, and the default look's plug boot: a look decides where its device plug ends (BuildOptions.PlugBootAt)
                + ",\"looks\":[" + string.Join(",", styled.Select(kv => "[" + kv.Key.X + "," + kv.Key.Z + "," + J.S(kv.Value.Look) + "]")) + "]"
                + ",\"opt\":{\"boot\":" + opt.PlugBoot.ToString("0.###", inv) + ",\"tangles\":" + J.B(opt.Tangles) + ",\"needless\":" + J.B(opt.NeedlessLoops) + ",\"tangleMin\":" + opt.TangleMin + ",\"strips\":" + J.B(opt.Pile == PileArt.Strips) + ",\"dive\":" + J.B(opt.DiveThrough)
                + ",\"slide\":" + J.B(opt.SlideUnder) + ",\"seed\":" + opt.Seed + ",\"slack\":" + opt.Lay.SlackScale.ToString(inv) + ",\"maxExtra\":" + opt.Lay.MaxExtra.ToString(inv) + ",\"cordsMax\":" + opt.Lay.CordsMax
                + ",\"straight\":[" + string.Join(",", opt.StraightPlugIds.Select(J.S)) + "]}}";
            string dir = System.IO.Path.Combine(GenFilePaths.SaveDataFolderPath, "GssWorlds");
            System.IO.Directory.CreateDirectory(dir);
            string path = System.IO.Path.Combine(dir, name + ".json");
            System.IO.File.WriteAllText(path, text);
            return "{\"success\":true,\"cmd\":\"worlddump\",\"path\":" + J.S(path) + ",\"bytes\":" + text.Length + "}";
        }

        /// <summary>never_taut_straight_cord's count (CordShapeAudit.Bends): every bend tighter than 90 degrees within a cell on every laid floor strand, ends included, with what forces it.</summary>
        private static string BendTable(RM_MapComponent_CordGraph comp)
        {
            var t = new CordShapeAudit.BendTally();
            CordWorld w = comp.LastWorld;
            foreach (LaidPiece p in comp.Pieces)
                foreach (CordStrand s in p.Strands) t.Add(w, p, s);
            return "{\"success\":true,\"cmd\":\"bends\",\"world\":" + J.B(w != null) + ",\"tally\":" + t.Json() + "}";
        }

        /// <summary>Where a laid strand folds back on itself (CordShape.Kinks), grouped by how the piece ends.</summary>
        private static string KinkTable(RM_MapComponent_CordGraph comp)
        {
            var inv = CultureInfo.InvariantCulture;
            var rows = new List<string>();
            int strands = 0, kinks = 0;
            foreach (LaidPiece p in comp.Pieces)
                foreach (CordStrand s in p.Strands)
                {
                    strands++;
                    foreach (V2 k in CordShape.Kinks(s.Pts))
                    {
                        kinks++;
                        if (rows.Count < 200)
                            rows.Add("{\"x\":" + k.X.ToString("0.00", inv) + ",\"z\":" + k.Z.ToString("0.00", inv) + ",\"piece\":" + J.S(p.EndA == null ? p.Key : p.EndA + "|" + p.EndB) + "}");
                    }
                }
            return "{\"success\":true,\"cmd\":\"kinks\",\"strands\":" + strands + ",\"kinks\":" + kinks + ",\"rows\":[" + string.Join(",", rows) + "]}";
        }

        /// <summary>ends:x,z,r -- every strand with an end within r cells of a point: what it is and where its two ends lie.</summary>
        /// <summary>flick:x,z=on|off -- set the flick switch of the building at a cell (a power switch) as a colonist's flick would leave it,
        /// at once (CompFlickable.SwitchIsOn sends FlickedOn/FlickedOff, so vanilla rebuilds the nets and the cords re-lay).</summary>
        /// <summary>sc_switch_light: every spawned power switch on the map, its lamp as the rule reads it now (closed, powered, the
        /// setting), and the lamps drawn last frame by state (SwitchLightDraw). A switch off screen reads but was not drawn.</summary>
        private static string SwitchLights(Map map)
        {
            var rows = new List<string>();
            foreach (ThingDef d in SwitchLightDraw.SwitchDefs())
                foreach (Thing t in map.listerThings.ThingsOfDef(d))
                {
                    if (!(t is Building_PowerSwitch sw) || !sw.Spawned) continue;
                    SwitchLamp lamp = SwitchLightDraw.LampOf(sw, GimmeSomeSlackSettings.switchLight, out bool closed, out bool powered);
                    rows.Add("{\"pos\":[" + sw.Position.x + "," + sw.Position.z + "],\"lamp\":" + J.S(lamp.ToString()) + ",\"closed\":" + J.B(closed) +
                             ",\"powered\":" + J.B(powered) + "}");
                }
            return "{\"success\":true,\"cmd\":\"switchlights\",\"setting\":" + J.B(GimmeSomeSlackSettings.switchLight) + ",\"switches\":[" +
                   string.Join(",", rows) + "],\"drawnGlowOut\":" + SwitchLightDraw.LastGlowOut + ",\"drawnGreen\":" + SwitchLightDraw.LastGreen + ",\"drawnRed\":" + SwitchLightDraw.LastRed +
                   ",\"drawnDark\":" + SwitchLightDraw.LastDark + "}";
        }

        /// <summary>battery:x,z=full|empty: fill or drain the battery at the cell, so a scene can bring power and take it away
        /// without a generator, weather or time (sc_switch_light).</summary>
        private static string Battery(Map map, string args)
        {
            var inv = CultureInfo.InvariantCulture;
            string[] kv = args.Split('=');
            string[] a = kv[0].Split(',');
            var c = new IntVec3(int.Parse(a[0], inv), 0, int.Parse(a[1], inv));
            if (!c.InBounds(map)) return "{\"success\":false,\"cmd\":\"battery\",\"error\":\"out of bounds\"}";
            CompPowerBattery b = map.thingGrid.ThingsListAt(c).Select(t => (t as ThingWithComps)?.GetComp<CompPowerBattery>()).FirstOrDefault(x => x != null);
            if (b == null) return "{\"success\":false,\"cmd\":\"battery\",\"error\":\"no battery at the cell\"}";
            string how = kv.Length > 1 ? kv[1].Trim() : "";
            if (how == "full") b.SetStoredEnergyPct(1f);          // vanilla's own DEV: Fill / DEV: Empty
            else if (how == "empty") b.SetStoredEnergyPct(0f);
            else return "{\"success\":false,\"cmd\":\"battery\",\"error\":\"want =full or =empty\"}";
            return "{\"success\":true,\"cmd\":\"battery\",\"storedWd\":" + b.StoredEnergy.ToString("0.###", inv) + "}";
        }

        private static string Flick(Map map, string args)
        {
            var inv = CultureInfo.InvariantCulture;
            string[] kv = args.Split('=');
            string[] a = kv[0].Split(',');
            var c = new IntVec3(int.Parse(a[0], inv), 0, int.Parse(a[1], inv));
            bool on = kv.Length > 1 && kv[1].Trim() == "on";
            if (!c.InBounds(map)) return "{\"success\":false,\"cmd\":\"flick\",\"error\":\"out of bounds\"}";
            CompFlickable fl = map.thingGrid.ThingsListAt(c).Select(t => (t as ThingWithComps)?.GetComp<CompFlickable>()).FirstOrDefault(f => f != null);
            if (fl == null) return "{\"success\":false,\"cmd\":\"flick\",\"error\":\"no flick switch at the cell\"}";
            fl.SwitchIsOn = on;
            return "{\"success\":true,\"cmd\":\"flick\",\"on\":" + (fl.SwitchIsOn ? "true" : "false") + ",\"thing\":" + J.S(fl.parent.def.defName) + "}";
        }

        private static string EndsNear(RM_MapComponent_CordGraph comp, string args)
        {
            var inv = CultureInfo.InvariantCulture;
            double[] a = args.Split(',').Select(t => double.Parse(t, inv)).ToArray();
            var at = new V2(a[0], a[1]);
            var rows = new List<string>();
            foreach (LaidPiece p in comp.Pieces)
                foreach (CordStrand s in p.Strands)
                {
                    if (s.Pts == null || s.Pts.Count < 2) continue;
                    V2 e0 = s.Pts[0], e1 = s.Pts[s.Pts.Count - 1];
                    if (V2.Dist(e0, at) > a[2] && V2.Dist(e1, at) > a[2]) continue;
                    rows.Add("{\"piece\":" + J.S(p.EndA == null ? p.Key : p.EndA + "|" + p.EndB) + ",\"a\":[" + e0.X.ToString("0.00", inv) + "," + e0.Z.ToString("0.00", inv) + "],\"b\":[" +
                             e1.X.ToString("0.00", inv) + "," + e1.Z.ToString("0.00", inv) + "],\"overFace\":" + J.B(s.OverFace) + ",\"pts\":" + s.Pts.Count + "}");
                }
            return "{\"success\":true,\"cmd\":\"ends\",\"rows\":[" + string.Join(",", rows) + "]}";
        }

        /// <summary>sc_cords_under_items (bar cords_draw_under_things, owner by card 2026-11-14): at one cell, every thing standing there with its draw
        /// altitude and its material's render queue, beside the cord's (strand and junction piece) and how much of a floor cord the liquid over the cell
        /// lets show (CordUnderLiquid; 1 without FlowWorks). Read only; the scene decides from it.</summary>
        private static string UnderAt(Map map, RM_MapComponent_CordGraph comp, string args)
        {
            var inv = CultureInfo.InvariantCulture;
            string[] a = args.Split(',');
            var c = new IntVec3(int.Parse(a[0], inv), 0, int.Parse(a[1], inv));
            if (!c.InBounds(map)) return "{\"success\":false,\"error\":\"out of bounds\"}";
            var things = new List<string>();
            foreach (Thing t in map.thingGrid.ThingsListAt(c))
            {
                int q = -1;
                // whether the thing's material writes depth (then it hides a cord at a lower altitude whichever is queued first): its
                // shader's RenderType is Transparent when it writes none (vanilla's Cutout family reads TransparentCutout or Opaque)
                string shader = "", depth = "null";
                try
                {
                    UnityEngine.Material tm = t.Graphic?.MatSingle;
                    q = tm?.renderQueue ?? -1;
                    if (tm != null && tm.shader != null)
                    {
                        shader = tm.shader.name;
                        // by the shader's family: vanilla's Cutout shaders (Custom/Cutout, CutoutComplex, CutoutSkin, CutoutPlant ...) write
                        // depth, its Transparent and Mote shaders write none; any other shader is unknown (null) and the reader keeps
                        // its queue rule. (The RenderType tag does not say: Custom/Cutout carries "Transparent" and writes depth; visit 1's
                        // own pictures show a junction piece queued 2901 hidden under steel queued 2900.)
                        depth = shader.Contains("Cutout") ? "true" : shader.Contains("Transparent") || shader.Contains("Mote") ? "false" : "null";
                    }
                }
                catch (Exception) { }
                things.Add("{\"def\":" + J.S(t.def.defName) + ",\"category\":" + J.S(t.def.category.ToString()) + ",\"layer\":" + J.S(t.def.altitudeLayer.ToString()) +
                           ",\"altitude\":" + J.D(t.def.Altitude) + ",\"queue\":" + q + ",\"shader\":" + J.S(shader) + ",\"depth\":" + depth + "}");
            }
            int strands = 0, pieces = 0;
            var kinds = new List<string>();
            foreach (LaidPiece p in comp.Pieces)
            {
                foreach (CordStrand s in p.Strands)
                    if (!s.OverFace && s.Pts != null && s.Pts.Any(v => v.Floor.X == c.x && v.Floor.Z == c.z)) strands++;
                foreach (CordDecal d in p.Decals)
                    if (!d.OverFace && d.Pos.Floor.X == c.x && d.Pos.Floor.Z == c.z) { pieces++; kinds.Add(J.S(d.Kind.ToString())); }
            }
            return "{\"success\":true,\"cmd\":\"under\",\"cell\":[" + c.x + "," + c.z + "],\"things\":[" + string.Join(",", things) + "]" +
                   ",\"cord\":{\"strands\":" + strands + ",\"pieces\":" + pieces + ",\"kinds\":[" + string.Join(",", kinds) + "]" +
                   ",\"altitude\":" + J.D(AltitudeLayer.Conduits.AltitudeFor()) + ",\"strandQueue\":" + CordMaterials.StrandQueue + ",\"pieceQueue\":" + CordMaterials.PieceQueue +
                   ",\"seen\":" + J.D(CordUnderLiquid.SeenAt(map, c.x + 0.5, c.z + 0.5)) + "}}";
        }

        /// <summary>RIMMANDRAKE_FIX_SLACK_CORD_ENDS_OWNER_CAUGHT_TWO (owner look 2026-11-16): the offline instrument (Core/CordEndAudit) on the live
        /// pieces inside x,z,w,h: every end one kind (never a fitting and a loose end at one point, no sparks off a fitting) and every box arm and
        /// switch stub a cord takes left on its line and slope. Read only.</summary>
        private static string EndKind(RM_MapComponent_CordGraph comp, string args)
        {
            if (comp.Graph == null || comp.LastWorld == null) return "{\"success\":false,\"error\":\"no graph\"}";
            var inv = CultureInfo.InvariantCulture;
            double[] a = args.Split(',').Select(t => double.Parse(t, inv)).ToArray();
            bool In(V2 q) => q.X >= a[0] && q.X <= a[0] + a[2] && q.Z >= a[1] && q.Z <= a[1] + a[3];
            List<LaidPiece> ps = comp.Pieces.ToList();
            CordEndAudit.EndRead e = CordEndAudit.Ends(comp.Graph, ps, "live", In);
            CordEndAudit.SlopeRead s = CordEndAudit.Slopes(comp.LastWorld, comp.Graph, ps, "live", In);
            var sb = new StringBuilder("{\"success\":true,\"cmd\":\"endkind\"");
            void F(string k, string v) => sb.Append(",\"").Append(k).Append("\":").Append(v);
            F("ends", e.Ends.ToString()); F("both", e.Both.ToString()); F("fitSparks", e.FitSparks.ToString()); F("none", e.None.ToString());
            F("terminalsFitted", e.TerminalsFitted.ToString()); F("wallTerminalsLoose", e.WallTerminalsLoose.ToString()); F("stubsLoose", e.StubsLoose.ToString());
            F("arms", s.Arms.ToString()); F("taken", s.Taken.ToString()); F("offLine", s.OffLine.ToString()); F("offSlope", s.OffSlope.ToString());
            F("short", s.Short.ToString()); F("empty", s.Empty.ToString()); F("emptyAllowed", s.EmptyAllowed.ToString());
            F("worstDeg", J.D(s.WorstDeg)); F("worstPos", J.D(s.WorstPos));
            F("bad", J.Arr(e.Bad.Concat(s.Bad).Take(8).Select(J.S)));
            return sb.Append('}').ToString();
        }

        /// <summary>RIMMANDRAKE_BIND_SLACK_STUB_ANGLE_RULE_FOURTH_ASK (owner 2026-11-16): the position-and-slope rule on the live pieces in a rect
        /// (x,z,w,h), through the offline instrument (Core/StubJoinAudit.cs): stubs, live ends, and runs ending inside a wall or rock.</summary>
        private static string Joins(RM_MapComponent_CordGraph comp, string args)
        {
            if (comp.Graph == null || comp.LastWorld == null) return "{\"success\":false,\"error\":\"no graph\"}";
            var inv = CultureInfo.InvariantCulture;
            double[] a = args.Split(',').Select(t => double.Parse(t, inv)).ToArray();
            bool In(V2 q) => q.X >= a[0] && q.X <= a[0] + a[2] && q.Z >= a[1] && q.Z <= a[1] + a[3];
            List<LaidPiece> ps = comp.Pieces.ToList();
            // each run's plug boot follows its look, as the component's own build reads it
            BuildOptions opt = RM_MapComponent_CordGraph.MapBuildOptions(comp.map);
            StubJoins.JoinRead j = StubJoins.Joins(comp.LastWorld, ps, opt, "live", In);
            StubJoins.LiveRead l = StubJoins.LiveEnds(ps, "live", keep: In);
            CordEndAudit.EndRead e = CordEndAudit.Ends(comp.Graph, ps, "live", In);
            var sb = new StringBuilder("{\"success\":true,\"cmd\":\"joins\"");
            void F(string k, string v) => sb.Append(",\"").Append(k).Append("\":").Append(v);
            F("stubs", j.Stubs.ToString()); F("taken", j.Taken.ToString()); F("offLine", j.OffLine.ToString()); F("offSlope", j.OffSlope.ToString());
            F("empty", j.Empty.ToString()); F("worstDeg", J.D(j.WorstDeg)); F("worstPos", J.D(j.WorstPos));
            F("byKind", "{" + string.Join(",", j.ByKind.Select(kv => J.S(kv.Key) + ":[" + string.Join(",", kv.Value) + "]")) + "}");
            F("liveTails", l.Tails.ToString()); F("liveOffSlope", l.OffSlope.ToString()); F("livePinched", l.Pinched.ToString());
            F("liveWorstDeg", J.D(l.WorstDeg)); F("liveMinR", J.D(l.Tails > 0 ? l.MinR : 0));
            // live ends CordLiveEnd could not place, and those lying still (RIMMANDRAKE_LAY_SLACK_CLOSE_FITTINGS_TWENTY_ONE_UNLAID: the offline
            // families enumerate what the grid can place; this reads what the game, with every mod, did place)
            int unlaid = 0, still = 0;
            foreach (LaidPiece lp in ps)
                foreach (CordStrand ls in lp.Strands)
                    foreach (CordLiveEnd.Result lr in new[] { ls.LiveLaidA, ls.LiveLaidB })
                    {
                        if (lr == null || lr.Pts == null || lr.Pts.Count == 0 || !In(lr.Pts[lr.Pts.Count - 1])) continue;
                        if (lr.Kind == CordLiveEnd.Kind.None) unlaid++;
                        if (lr.Kind == CordLiveEnd.Kind.Still) still++;
                    }
            F("liveUnlaid", unlaid.ToString()); F("liveStill", still.ToString());
            F("wallTerminalsLoose", e.WallTerminalsLoose.ToString());
            F("bad", J.Arr(j.Bad.Concat(l.Bad).Concat(e.Bad.Where(x => x.Contains("inside the wall or rock"))).Take(16).Select(J.S)));
            return sb.Append('}').ToString();
        }

        /// <summary>"holes" or "holes:x,z,w,h": every wall plate and rock hole drawn (in the rect), and how deep each cord that ends there is drawn into its black
        /// (HoleEntry.Audit over the leads the section layer prints).</summary>
        private static string Holes(RM_MapComponent_CordGraph comp, string args)
        {
            double[] a = args.Length == 0 ? null : args.Split(',').Select(t => double.Parse(t, CultureInfo.InvariantCulture)).ToArray();
            var r = new HoleEntry.Read();
            foreach (LaidPiece p in comp.Pieces)
                HoleEntry.Audit(r, p, HoleEntry.Leads(p), d => a == null || d.Pos.X >= a[0] && d.Pos.X <= a[0] + a[2] && d.Pos.Z >= a[1] && d.Pos.Z <= a[1] + a[3]);
            return "{\"success\":true,\"cmd\":\"holes\",\"holes\":" + r.Holes + ",\"ends\":" + r.Ends + ",\"notIn\":" + r.NotIn + ",\"noBlack\":" + r.NoBlack + ",\"bare\":" + r.Bare +
                   ",\"leadsPrinted\":" + SectionLayer_RM_MessyCords.LeadsPrinted +
                   ",\"by\":{" + string.Join(",", r.By.Select(kv => J.S(kv.Key) + ":{\"cords\":" + kv.Value.Count + ",\"drawnTo\":[" + J.D(kv.Value.Min(x => x.End)) + "," + J.D(kv.Value.Max(x => x.End)) +
                   "],\"black\":[" + J.D(kv.Value.Min(x => x.Near)) + "," + J.D(kv.Value.Max(x => x.Far)) + "]}")) + "},\"bad\":" + J.Arr(r.Bad.Take(12).Select(J.S)) + "}";
        }

        /// <summary>"wallfeed" or "wallfeed:x,z,w,h": every wall-mounted powered device (MachineInfo.HasHome) of the last graph in the rect: its
        /// wall cell, whether that cell holds a conduit (WallFeed.HomeHoldsConduit), vanilla's connectParent cell, the cords drawn to it,
        /// the strand points over its cell or its wall cell, and the census of plates on a wall device's spot (WallFeed.PlatesOnDevices).</summary>
        private static string WallFeedRead(Map map, RM_MapComponent_CordGraph comp, string args)
        {
            CordGraph g = comp.Graph;
            if (g == null) return "{\"success\":false,\"error\":\"no graph\"}";
            int[] a = args.Length == 0 ? null : args.Split(',').Select(t => int.Parse(t, CultureInfo.InvariantCulture)).ToArray();
            bool In(int x, int z) => a == null || x >= a[0] && x < a[0] + a[2] && z >= a[1] && z < a[1] + a[3];
            var pieces = comp.Pieces.ToList();
            var rows = new List<string>();
            foreach (MachineInfo m in g.World.Machines)
            {
                if (!m.HasHome || !In(m.X0, m.Z0)) continue;
                Thing th = null;
                if (m.Id != null && m.Id.Length > 1 && int.TryParse(m.Id.Substring(1), out int tid))
                    th = map.listerThings.AllThings.FirstOrDefault(t => t.thingIDNumber == tid);
                Thing p = th?.TryGetComp<CompPower>()?.connectParent?.parent;
                int cords = g.CordEdges().Count(e => e.A.Equals(VId.Mach(m.Id)) || e.B.Equals(VId.Mach(m.Id)));
                int pts = pieces.Sum(pc => pc.Strands.Sum(st => st.Pts.Count(q => q.X > m.X0 + 0.05 && q.X < m.X0 + m.W - 0.05
                    && q.Z > Math.Min(m.Z0, m.HomeZ) + 0.05 && q.Z < Math.Max(m.Z0 + m.H, m.HomeZ + 1) - 0.05)));
                rows.Add("{\"id\":" + J.S(m.Id) + ",\"def\":" + J.S(m.DefName) + ",\"x\":" + m.X0 + ",\"z\":" + m.Z0 + ",\"home\":[" + m.HomeX + "," + m.HomeZ + "]"
                    + ",\"homeConduit\":" + J.B(WallFeed.HomeHoldsConduit(g.World, m)) + ",\"connectParent\":" + (p == null ? "null" : "[" + p.Position.x + "," + p.Position.z + "]")
                    + ",\"hookups\":[" + string.Join(",", m.Hookups.Select(c => "[" + c.X + "," + c.Z + "]")) + "],\"cords\":" + cords + ",\"pointsAt\":" + pts + "}");
            }
            List<string> plates = WallFeed.PlatesOnDevices(g.World.Machines.Where(m => In(m.X0, m.Z0)), pieces);
            return "{\"success\":true,\"cmd\":\"wallfeed\",\"devices\":[" + string.Join(",", rows) + "],\"platesOnDevices\":" + J.Arr(plates.Select(J.S)) + "}";
        }

        private static string ArtFit(Map map, RM_MapComponent_CordGraph comp)
        {
            if (comp.Graph == null) return "{\"success\":false,\"error\":\"no graph\"}";
            ArtFitResult r = CordAudit.ArtFit(comp.Graph, comp.Pieces.ToList(), c => comp.EndLive(c) ?? CordWorldAdapter.IsLive(map, c));
            var sb = new StringBuilder("{\"success\":true,\"cmd\":\"artfit\"");
            void F(string k, string v) => sb.Append(",\"").Append(k).Append("\":").Append(v);
            F("faults", r.Faults.ToString());
            F("junctions", r.Junctions.ToString()); F("junctionFaults", r.JunctionFaults.ToString());
            F("plugEnds", r.PlugEnds.ToString()); F("plugFaults", r.PlugFaults.ToString());
            F("stubs", r.Stubs.ToString()); F("stubFaults", r.StubFaults.ToString());
            F("deadEnds", r.DeadEnds.ToString()); F("deadFaults", r.DeadFaults.ToString());
            F("deadOffLine", J.Arr(r.DeadOffLine.Select(J.D)));
            F("liveEnds", r.LiveEnds.ToString()); F("liveFaults", r.LiveFaults.ToString());
            F("liveArrivalDeg", J.Arr(r.LiveArrivalDeg.Select(J.D)));
            F("messages", J.Arr(r.Messages.Take(12).Select(J.S)));
            F("decalList", J.Arr(comp.Pieces.SelectMany(p => p.Decals).Select(d =>
                "{\"k\":" + J.S(d.Kind.ToString()) + ",\"x\":" + J.D(d.Pos.X) + ",\"z\":" + J.D(d.Pos.Z) + ",\"deg\":" + J.D(d.Angle * 180 / Math.PI) + ",\"s\":" + J.D(d.Scale) + "}")));
            F("queues", "{\"strand\":" + CordMaterials.StrandQueue + ",\"shadow\":" + (CordMaterials.Shadow?.renderQueue ?? -1) +
                        ",\"piece\":" + (CordMaterials.Decal(DecalKind.JunctionTin)?.renderQueue ?? -1) +
                        ",\"face\":" + (CordMaterials.Decal(DecalKind.StubWall)?.renderQueue ?? -1) +
                        ",\"strandFace\":" + (CordMaterials.StrandFace?.renderQueue ?? -1) + "}");
            F("altitudes", "{\"conduits\":" + J.D(AltitudeLayer.Conduits.AltitudeFor()) + ",\"building\":" + J.D(AltitudeLayer.Building.AltitudeFor()) +
                           ",\"face\":" + J.D(AltitudeLayer.BuildingOnTop.AltitudeFor() + SectionLayer_RM_MessyCords.FaceLift) + "}");
            var seen = new List<string>();
            foreach (CordNode nd in comp.Graph.Nodes.Values.Where(n => n.Type == NodeType.StubWall || n.Type == NodeType.StubRock))
            {
                Building ed = map.edificeGrid[CordWorldAdapter.I(nd.Buried)];
                if (ed == null) continue;
                UnityEngine.Material m = ed.Graphic?.MatSingle;
                if (ed.Graphic is Graphic_Linked gl) m = gl.SubGraphic?.MatSingle ?? m;
                seen.Add("{\"node\":" + J.S(nd.Type.ToString()) + ",\"def\":" + J.S(ed.def.defName) + ",\"shader\":" + J.S(m?.shader?.name) +
                         ",\"queue\":" + (m?.renderQueue ?? -1) + ",\"altitude\":" + J.D(ed.def.Altitude) + "}");
            }
            F("faceEdifices", J.Arr(seen));
            F("glowDraws", RM_MapComponent_CordGraph.LastGlowDraws.ToString());
            sb.Append("}");
            return sb.ToString();
        }

        /// <summary>Phase 1b lane A state reads: whip/highlight counters of the last drawn frame, the
        /// downed-wire state histogram since motionreset, LOD and cutscene state, and per-net cord counts.</summary>
        private static string Motion(Map map, RM_MapComponent_CordGraph comp)
        {
            var sb = new StringBuilder("{\"success\":true,\"cmd\":\"motion\"");
            void F(string k, string v) => sb.Append(",\"").Append(k).Append("\":").Append(v);
            F("ticksGame", Find.TickManager.TicksGame.ToString());
            F("paused", J.B(Find.TickManager.Paused));
            F("frame", UnityEngine.Time.frameCount.ToString());
            F("whipDraws", RM_MapComponent_CordGraph.WhipDraws.ToString());
            F("sparkTips", J.Arr(comp.SparkEnds().Where(e => !e.Wall).Select(e =>
            {
                V2 now = comp.SparkTipNow(e);
                return "{\"laid\":[" + J.D(e.Tip.X) + "," + J.D(e.Tip.Z) + "],\"now\":[" + J.D(now.X) + "," + J.D(now.Z) + "]}";
            }).ToList()));
            int whipTails = comp.Pieces.Sum(p => p.Strands.Sum(x => (x.WhipA > 0 ? 1 : 0) + (x.WhipB > 0 ? 1 : 0)));
            F("whipTails", whipTails.ToString());
            int liveFloorEnds = comp.Pieces.Sum(p => p.Ends.Count(e => !e.Wall && (comp.EndLive(e.NetCell) ?? false)));
            int deadFloorEnds = comp.Pieces.Sum(p => p.Ends.Count(e => !e.Wall && !(comp.EndLive(e.NetCell) ?? false)));
            F("liveFloorEnds", liveFloorEnds.ToString());
            F("deadFloorEnds", deadFloorEnds.ToString());
            // SPARK_EFFECT_BUDGET_REWORK_1: the one shared visible-first spark set (glow, sparks, downed wires)
            var liveAll = comp.Pieces.SelectMany(p => p.Ends).Where(e => comp.EndLive(e.NetCell) ?? false).ToList();
            List<CordEnd> sset = comp.SparkEnds();
            bool haveView = Find.CurrentMap == map && Find.CameraDriver != null;
            CellRect vr = haveView ? Find.CameraDriver.CurrentViewRect.ExpandedBy(2) : CellRect.Empty;
            bool OnScreen(CordEnd e) => haveView && vr.Contains(new IntVec3((int)e.Tip.X, 0, (int)e.Tip.Z));
            F("liveEndsAll", liveAll.Count.ToString());
            F("liveEndsOnScreen", liveAll.Count(OnScreen).ToString());
            F("sparkSet", sset.Count.ToString());
            F("sparkSetOnScreen", sset.Count(OnScreen).ToString());
            F("maxSparkingEnds", GimmeSomeSlackSettings.maxSparkingEnds.ToString());
            F("sparksThrown", RM_MapComponent_CordGraph.SparksThrown.ToString());
            F("liveWallEnds", comp.Pieces.Sum(p => p.Ends.Count(e => e.Wall && (comp.EndLive(e.NetCell) ?? false))).ToString());
            F("glowDraws", RM_MapComponent_CordGraph.LastGlowDraws.ToString());
            F("highlightCords", RM_MapComponent_CordGraph.HighlightCords.ToString());
            F("highlightStubs", RM_MapComponent_CordGraph.HighlightStubs.ToString());
            F("highlightNet", J.S(RM_MapComponent_CordGraph.HighlightNetId));
            PowerNet sel = comp.SelectedNet();
            F("selectedNet", J.S(sel?.GetHashCode().ToString()));
            var perNet = comp.Pieces.GroupBy(p => comp.NetOf(p.Owner)?.GetHashCode().ToString() ?? "none")
                .Select(gp => J.S(gp.Key) + ":" + gp.Sum(p => p.Strands.Count));
            F("cordsPerNet", "{" + string.Join(",", perNet) + "}");
            F("lodSetting", J.B(GimmeSomeSlackSettings.lod));
            F("zoom", J.S(Find.CameraDriver.CurrentZoom.ToString()));
            F("lodFarNow", J.B(SectionLayer_RM_MessyCords.FarNow));
            F("lastDrawFar", J.B(SectionLayer_RM_MessyCords.LastDrawFar));
            // GSS_HOOKUP_CABLE_PROBE_HIDDEN_CONDUIT (GPT pre-release B13): what the vanilla hookup-wire patch did, counted
            F("hookupCablesPrinted", ConduitVisuals.HookupCablesPrinted.ToString());
            F("hookupWiresSuppressed", ConduitVisuals.HookupWiresSuppressed.ToString());
            int lodSm = 0, lodOn = 0, fullSm = 0, fullOn = 0;
            var sections = Traverse.Create(map.mapDrawer).Field("sections").GetValue<Section[,]>();
            if (sections != null)
                foreach (Section sec in sections)
                    foreach (SectionLayer l in Traverse.Create(sec).Field("layers").GetValue<List<SectionLayer>>())
                    {
                        if (!(l is SectionLayer_RM_MessyCords cl)) continue;
                        foreach (LayerSubMesh m in l.subMeshes.Where(m => m.finalized && m.verts.Count > 0))
                        {
                            if (CordMaterials.IsLod(m.material)) { lodSm++; if (!m.disabled) lodOn++; }
                            else { fullSm++; if (!m.disabled) fullOn++; }
                        }
                    }
            F("lodSubMeshes", lodSm.ToString()); F("lodEnabled", lodOn.ToString());
            F("fullSubMeshes", fullSm.ToString()); F("fullEnabled", fullOn.ToString());
            F("cutsceneInProgress", J.B(WorldComponent_GravshipController.CutsceneInProgress));
            F("cutsceneHides", J.B(SectionLayer_RM_MessyCords.CutsceneHides));
            F("cutsceneSkips", SectionLayer_RM_MessyCords.CutsceneSkips.ToString());
            CordGraph g = comp.Graph;
            if (g != null)
            {
                F("tangles", g.Nodes.Values.Count(n => n.Type == NodeType.Tangle).ToString());
                F("tangleMinUsed", g.tangleMin.ToString());
                F("mergedStubs", g.MergedStubs.ToString());
                F("stubs", g.Nodes.Values.Count(n => n.IsStub).ToString());
            }
            var settled = comp.Pieces.SelectMany(p => p.Strands).Where(x => x.Settle != null).ToList();
            F("settledStrands", settled.Count.ToString());
            F("settleMaxStretch", J.D(settled.Count == 0 ? 0 : settled.Max(x => x.Settle.MaxStretch)));
            F("settleMaxLenDev", J.D(settled.Count == 0 ? 0 : settled.Max(x => Math.Abs(x.Settle.SettledLen / Math.Max(1e-9, x.Settle.RestLen) - 1))));
            F("endHeaps", settled.Sum(x => x.Settle.EndHeaps).ToString());
            F("litStrips", comp.Pieces.Sum(p => p.Decals.Count(d => d.Kind == DecalKind.PowerStrip)).ToString());
            F("darkStrips", comp.Pieces.Sum(p => p.Decals.Count(d => d.Kind == DecalKind.PowerStripDark)).ToString());
            // a Modern junction draws a strip too (d_modern_junction_strip), on its own net: the tangle rows read their own strips
            Func<LaidPiece, bool> isTangle = p => p.Key != null && p.Key.StartsWith("tangle:");
            F("tangleLitStrips", comp.Pieces.Where(isTangle).Sum(p => p.Decals.Count(d => d.Kind == DecalKind.PowerStrip)).ToString());
            F("tangleDarkStrips", comp.Pieces.Where(isTangle).Sum(p => p.Decals.Count(d => d.Kind == DecalKind.PowerStripDark)).ToString());
            F("lastRebuildMs", J.D(comp.LastRebuildMs));
            F("builds", comp.Builds.ToString());       // GSS_SNAPSHOT_MEASURE_REBUILD_PER_DIG live re-measure
            F("farSkips", comp.FarSkips.ToString());
            // round 3: far skips are counted when a dirty event is classified (off screen too); regenSkips are the layer
            // regenerates answered without a build; pending/slicedBuilds/maxSliceMs show a planned build laid over frames
            F("lastFarSkip", J.S(comp.LastFarSkip));
            F("regenSkips", comp.RegenSkips.ToString());
            F("pending", comp.LastPending.ToString());
            F("slicedBuilds", comp.SlicedBuilds.ToString());
            F("maxSliceMs", J.D(comp.MaxSliceMs));
            // GSS_SLICE_FIX_LONE_REBUILD_HITS_140MS: a slice is the WHOLE Rebuild (snapshot, Build and the publish tail); one a
            // gen-0 collection landed in is counted apart (sliceGcHits) and kept out of the noGc maxima; win* since slicereset
            F("maxSliceNoGcMs", J.D(comp.MaxSliceNoGcMs));
            F("sliceGcHits", comp.SliceGcHits.ToString());
            F("winMaxSliceMs", J.D(comp.WinMaxSliceMs));
            F("winMaxSliceNoGcMs", J.D(comp.WinMaxSliceNoGcMs));
            F("winSlices", comp.WinSlices.ToString());
            F("winSliceGcHits", comp.WinSliceGcHits.ToString());
            F("gcGen0", GC.CollectionCount(0).ToString());
            // GSS round 9: the window's max / max-uncollected / first slice as WHOLE records (rebuildPhasesMs below is only the
            // last rebuild's), frames the coalescing gate held, and whether Unity runs the collector incrementally (then a
            // collection's slices need not move gcGen0, so the noGc maxima can still hold a pause: read gapMs and heapDelta)
            F("sliceWindow", comp.Window.Json());
            F("coalesceHolds", comp.CoalesceHolds.ToString());
            // GSS_BUILD_FIX_SLICE_GROWS_WITH_CORDS round 10: snapshots served by a refilled retired world / by a new one
            F("snapPoolReused", comp.SnapPool.Reused.ToString());
            F("snapPoolAllocated", comp.SnapPool.Allocated.ToString());
            F("gcIncremental", UnityEngine.Scripting.GarbageCollector.isIncremental ? "true" : "false");
            F("gcGen1", GC.CollectionCount(1).ToString());
            F("gcGen2", GC.CollectionCount(2).ToString());
            // GSS_SLICE_FIX_EDGE_OVERSHOOTS_BUDGET: the lay worker (a frame's build lays no edge: laidOnCaller stays 0)
            F("lastLanded", comp.LastLanded.ToString());
            F("laidOnCaller", comp.LastLaidOnCaller.ToString());
            F("layBatches", comp.BuilderForProbe.LayBatches.ToString());
            F("layFault", J.S(comp.BuilderForProbe.LastLayFault));
            F("graphReuses", comp.GraphReuses.ToString());
            F("reachHotBlocks", comp.Reach == null ? "-1" : comp.Reach.All ? "\"all\"" : comp.Reach.HotBlocks.ToString());
            // round 2: where a rebuild's time goes, how the snapshot base was kept, and what forced the last rebuild / re-reduce
            CordBuilder bld = comp.BuilderForProbe;
            F("rebuildPhasesMs", "{" + string.Join(",", new[] {
                "\"snapBase\":" + J.D(comp.LastSnapBaseMs), "\"snapClone\":" + J.D(comp.LastSnapCloneMs), "\"snapPower\":" + J.D(comp.LastSnapPowerMs),
                "\"tapIds\":" + J.D(comp.LastTapIdsMs), "\"styles\":" + J.D(comp.LastStylesMs), "\"build\":" + J.D(comp.LastBuildMs),
                "\"bInputs\":" + J.D(bld.PhInputsMs), "\"bReduce\":" + J.D(bld.PhReduceMs), "\"bEdges\":" + J.D(bld.PhEdgesMs),
                "\"bKeys\":" + J.D(bld.PhKeyMs), "\"bCorridor\":" + J.D(bld.PhCorridorMs), "\"bNodes\":" + J.D(bld.PhNodesMs),
                "\"bReach\":" + J.D(bld.PhReachMs), "\"total\":" + J.D(comp.LastRebuildMs), "\"tail\":" + J.D(comp.LastTailMs),
                "\"tSeeds\":" + J.D(comp.LastSeedsMs), "\"tMaterials\":" + J.D(comp.LastMaterialsMs), "\"tSig\":" + J.D(comp.LastSigMs),
                "\"tSigSections\":" + comp.LastSigSections }) + "}");
            F("snapFullScans", comp.Snap.FullScans.ToString());
            F("snapUses", comp.Snap.Uses.ToString());
            F("snapLastPatched", comp.Snap.LastPatched.ToString());
            F("snapMismatches", comp.Snap.Mismatches.ToString());
            F("snapLastFullWhy", J.S(comp.Snap.LastFullWhy));
            F("snapLastMismatch", J.S(comp.Snap.LastMismatch));
            F("relevantEvents", comp.RelevantEvents.ToString());
            F("lastRelevant", J.S(comp.LastRelevant));
            F("lastReduceWhy", J.S(comp.LastReduceWhy));
            F("laidPoints", comp.Pieces.Sum(p => p.Strands.Sum(x => x.Pts.Count)).ToString());
            sb.Append("}");
            return sb.ToString();
        }

        private static string Census(Map map, RM_MapComponent_CordGraph comp)
        {
            var sb = new StringBuilder("{\"success\":true,\"cmd\":\"census\"");
            void F(string k, string v) => sb.Append(",\"").Append(k).Append("\":").Append(v);
            F("ticksGame", Find.TickManager.TicksGame.ToString());
            F("enabled", J.B(GimmeSomeSlackSettings.enabled));
            F("settings", "{" + string.Join(",", typeof(GimmeSomeSlackSettings).GetFields(BindingFlags.Public | BindingFlags.Static)
                .Select(f => J.S(f.Name) + ":" + SettingJson(f.GetValue(null)))) + "}");
            F("invisibleApplied", J.B(ConduitVisuals.Applied));
            F("texPaths", "{" + string.Join(",", ConduitVisuals.CurrentTexPaths().Select(kv => J.S(kv.Key) + ":" + J.S(kv.Value))) + "}");
            // what a spawned PowerConduit actually renders with: the linked graphic's inner texture
            Thing anyConduit = map.listerThings.AllThings.FirstOrDefault(t => ConduitVisuals.IsTarget(t.def));
            string tex = null;
            if (anyConduit != null)
            {
                Graphic g = anyConduit.Graphic;
                Graphic inner = g is Graphic_Linked gl ? gl.SubGraphic : g;
                tex = inner?.MatSingle?.mainTexture?.name;
            }
            F("spawnedConduitTexture", J.S(tex));
            F("hookupWiresSuppressed", ConduitVisuals.HookupWiresSuppressed.ToString());
            F("hookupCablesPrinted", ConduitVisuals.HookupCablesPrinted.ToString());   // B13 reads it from census (it was only in motion)
            F("overlayWiresPrinted", ConduitVisuals.OverlayWiresPrinted.ToString());
            F("builds", comp.Builds.ToString());
            F("lastPlanned", comp.LastPlanned.ToString());
            // after the settle: 0 unless the complete build failed (then the pieces are the last published set, never a verdict)
            F("pending", comp.LastPending.ToString());
            F("settledForRead", J.B(readSettled));
            F("settledReads", comp.SettledReads.ToString());
            F("lastReused", comp.LastReused.ToString());
            CordGraph gr = comp.Graph;
            CordWorld w = comp.LastWorld;
            if (gr != null && w != null && GimmeSomeSlackSettings.enabled)
            {
                F("conduitCells", gr.Cells.Count.ToString());
                F("buriedCells", gr.BuriedCells.Count.ToString());
                F("nodeTypes", "{" + string.Join(",", gr.Nodes.Values.GroupBy(n => n.OracleName).OrderBy(x => x.Key)
                    .Select(x => J.S(x.Key) + ":" + x.Count())) + "}");
                F("cordEdges", gr.CordEdges().Count().ToString());
                F("hiddenEdges", gr.Edges.Count(e => e.Hidden).ToString());
                // design §8.2.2 / walk line 2: no cord edge joins two different PowerNets
                int across = 0, unnetted = 0;
                var crossing = new List<string>();
                foreach (CordEdge e in gr.CordEdges())
                {
                    PowerNet na = map.powerNetGrid.TransmittedPowerNetAt(CordWorldAdapter.I(gr.CellOf(e.A)));
                    PowerNet nb = map.powerNetGrid.TransmittedPowerNetAt(CordWorldAdapter.I(gr.CellOf(e.B)));
                    if (na == null || nb == null) unnetted++;
                    else if (na != nb) { across++; crossing.Add(gr.Nodes[e.A].Cell + "-" + gr.Nodes[e.B].Cell); }
                }
                F("cordsAcrossNets", across.ToString());
                F("cordsAcrossNetsList", J.Arr(crossing.Select(J.S)));
                F("cordEndsWithoutNet", unnetted.ToString());
                int strands = 0, bad = 0, vtx = 0, fell = 0, unroutable = 0;
                foreach (LaidPiece p in comp.Pieces)
                {
                    if (p.Unroutable) unroutable++;
                    foreach (CordStrand s in p.Strands)
                    {
                        strands++;
                        if (s.FellBack) fell++;
                        if (s.OverFace) continue;
                        List<V2> q = CordAudit.TrimUnderArt(w, s.Pts);         // the SelfTest's floor rule, one instrument
                        for (int i = 1; i < q.Count - 1; i++)
                        {
                            vtx++;
                            if (!w.IsWalkable(q[i].Floor)) bad++;
                        }
                    }
                }
                F("pieces", comp.Pieces.Count.ToString());
                F("decals", "{" + string.Join(",", comp.Pieces.SelectMany(p => p.Decals).GroupBy(d => d.Kind.ToString()).OrderBy(x => x.Key)
                    .Select(x => J.S(x.Key) + ":" + x.Count())) + "}");
                F("strands", strands.ToString());
                F("interiorVertices", vtx.ToString());
                F("verticesInUnwalkable", bad.ToString());
                F("fellBack", fell.ToString());
                F("unroutable", unroutable.ToString());
                F("dives", comp.Pieces.Sum(p => p.Dives).ToString());        // barrier crossings dived through (diveThrough, row M11)
                var ends = new List<string>();
                foreach (LaidPiece p in comp.Pieces)
                    foreach (CordEnd e in p.Ends)
                    {
                        PowerNet net = map.powerNetGrid.TransmittedPowerNetAt(CordWorldAdapter.I(e.NetCell));
                        bool? reg = comp.EndLive(e.NetCell);
                        ends.Add("{\"cell\":[" + e.NetCell.X + "," + e.NetCell.Z + "],\"tip\":[" + J.D(e.Tip.X) + "," + J.D(e.Tip.Z) +
                                 "],\"wall\":" + J.B(e.Wall) + ",\"registryLive\":" + (reg.HasValue ? J.B(reg.Value) : "null") +
                                 ",\"netLive\":" + J.B(net != null && net.HasActivePowerSource) + ",\"net\":" + (net == null ? "null" : J.S(net.GetHashCode().ToString())) + "}");
                    }
                F("ends", J.Arr(ends));
                ulong total = 1469598103934665603UL;
                var per = new List<string>();
                foreach (LaidPiece p in comp.Pieces.Where(x => x.EndA != null).OrderBy(x => x.Key, StringComparer.Ordinal))
                {
                    ulong h = p.GeometryHash();
                    total = (total ^ h) * 1099511628211UL;
                    per.Add(J.S(EdgeName(p)) + ":" + J.S(h.ToString("x16")));
                }
                F("edgeHashes", "{" + string.Join(",", per) + "}");
                F("geometryHash", J.S(total.ToString("x16")));
            }
            // what the drawer and the vanilla overlay actually hold in their section meshes
            int ourVerts = 0, ourSections = 0, connectorVerts = 0;
            bool ourVisible = false;
            var sections = Traverse.Create(map.mapDrawer).Field("sections").GetValue<Section[,]>();
            if (sections != null)
                foreach (Section s in sections)
                {
                    var layers = Traverse.Create(s).Field("layers").GetValue<List<SectionLayer>>();
                    foreach (SectionLayer l in layers)
                    {
                        if (l is SectionLayer_RM_MessyCords)
                        {
                            ourVisible |= l.Visible;
                            int v = l.subMeshes.Where(m => m.finalized).Sum(m => m.verts.Count);
                            ourVerts += v;
                            if (v > 0) ourSections++;
                        }
                        else if (l is SectionLayer_ThingsPowerGrid)
                            connectorVerts += l.subMeshes.Where(m => m.material == PowerOverlayMats.MatConnectorLine).Sum(m => m.verts.Count);
                    }
                }
            F("layerVisible", J.B(ourVisible));
            F("layerVerts", ourVerts.ToString());
            F("layerSectionsWithCords", ourSections.ToString());
            F("overlayConnectorVerts", connectorVerts.ToString());
            sb.Append("}");
            return sb.ToString();
        }

        /// <summary>Tiny JSON helpers (the game ships no JSON library we may rely on).</summary>
        private static class J
        {
            public static string S(string s)
            {
                if (s == null) return "null";
                var b = new StringBuilder("\"");
                foreach (char c in s)
                {
                    if (c == '"' || c == '\\') b.Append('\\').Append(c);
                    else if (c < 32) b.Append("\\u").Append(((int)c).ToString("x4"));
                    else b.Append(c);
                }
                return b.Append('"').ToString();
            }
            public static string B(bool b) => b ? "true" : "false";
            public static string D(double d) => d.ToString("0.###", CultureInfo.InvariantCulture);
            public static string Arr(IEnumerable<string> items) => "[" + string.Join(",", items) + "]";
        }
    }
}
