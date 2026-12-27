using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using System.Text;
using RimWorld;
using Verse;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// The aerial lines' state-read channel for validation_aerial.py (same contract as GimmeSomeSlackProbe): the script
    /// writes <see cref="request"/> with jawa/mod_settings_field, RM_MapComponent_Aerial services it on its next
    /// MapComponentUpdate (every frame, paused or not), the JSON answer lands in <see cref="result"/> and
    /// <see cref="serial"/> is bumped.
    ///
    /// census | net:x,z | skipreseed:true|false | reseed:id | link:a,b | unlink:a,b | cut:a,b | restring:a,b (instant, harness) |
    /// restringorder:id | restringjob:id | restringstate:id | kill:id | dismantle:id | explode:x,z,r,dmg[,damageDefName|kinetic]
    /// | drawcost:N | gale | galestrain:a,b | watchdog | poll | set:field=value | defaults           (ids are thingIDNumber)
    /// per-build style (stage 1, validation_style.py): styles | place:def:Look:x,z[:rot]:god|build | finishbuild
    /// | reinstall:id:x,z | copy:id:x,z | clearpicks
    /// per-build style stage 2 (conduit runs, ConduitStyleProbe): cstyles[:x,z,w,h] | cplace:def:key:x,z:god|build
    /// | cline:def:key:x0,z0:x1,z1:god|build | cfinishbuild | cprocess | cclearpicks | crestyle:x,z:key | cdeconstruct:x,z
    /// </summary>
    public static class AerialProbe
    {
        /// <summary>Marks a blast as Kinetic Arms' mod does: the hook matches this extension by its type NAME, so a list without
        /// that mod can drive the real explosion path (explode:x,z,r,dmg,kinetic).</summary>
        private sealed class RM_KineticBlastExtension : DefModExtension { }

        private static DamageDef kineticDamage;

        private static DamageDef KineticDamage()
        {
            if (kineticDamage != null) return kineticDamage;
            var d = (DamageDef)typeof(object).GetMethod("MemberwiseClone", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).Invoke(DamageDefOf.Bomb, null);
            d.modExtensions = new List<DefModExtension> { new RM_KineticBlastExtension() };
            return kineticDamage = d;
        }

        public static string request = "";
        public static string result = "";
        public static int serial;

        public static void Service(Map map, RM_MapComponent_Aerial comp)
        {
            if (string.IsNullOrEmpty(request) || Find.CurrentMap != map) return;
            string cmd = request.TrimStart();
            // Preserve the requested damage selector verbatim so malformed names cannot become valid by trimming.
            if (!cmd.StartsWith("explode:")) cmd = cmd.TrimEnd();
            request = "";
            string res;
            try { res = Run(map, comp, cmd); }
            catch (Exception ex) { res = "{\"success\":false,\"cmd\":" + S(cmd) + ",\"error\":" + S(ex.ToString()) + "}"; }
            result = res;
            serial++;
        }

        private static Thing ById(Map map, int id) => map.listerThings.AllThings.FirstOrDefault(t => t.thingIDNumber == id);

        private static (CompAerialAnchor, CompAerialAnchor) Pair(Map map, string args)
        {
            int[] ids = args.Split(',').Select(s => int.Parse(s.Trim(), CultureInfo.InvariantCulture)).ToArray();
            return (CompAerialAnchor.Of(ById(map, ids[0])), CompAerialAnchor.Of(ById(map, ids[1])));
        }

        private static string Run(Map map, RM_MapComponent_Aerial comp, string cmd)
        {
            // 0.1.1 live rows (his walk of 2026-11-20): pole button icons (row 9), the mast's print layer (row 13), roofs over a pole (row 14)
            if (cmd == "icons")
                return Ok(cmd, "\"link\":" + B(CompAerialAnchor.IconLink != null) + ",\"unlink\":" + B(CompAerialAnchor.IconUnlink != null) +
                               ",\"retract\":" + B(CompAerialAnchor.IconRetract != null) +
                               ",\"linkName\":" + S(CompAerialAnchor.IconLink?.name ?? "") + ",\"unlinkName\":" + S(CompAerialAnchor.IconUnlink?.name ?? "") +
                               ",\"retractName\":" + S(CompAerialAnchor.IconRetract?.name ?? ""));
            if (cmd == "shockfloor")
            {
                comp.MarkContactsDirty();
                ThingDef sfDef = DefDatabase<ThingDef>.GetNamedSilentFail(ShockFloorRule.DefName);
                int total = sfDef != null ? map.listerThings.ThingsOfDef(sfDef).Count : 0;
                return Ok(cmd, "\"defExists\":" + B(sfDef != null) + ",\"total\":" + total +
                               ",\"liveCells\":" + comp.ShockFloorCellCount + ",\"sparks\":" + comp.shockFloorSparks +
                               ",\"zaps\":" + RM_FallenWireShock.shockFloorZaps +
                               ",\"menuVisible\":" + B(ShockRule.ShockFloorInBuildMenu(AerialSettings.shockFloorsEnabled)));
            }
            if (cmd == "zapstats")
                return Ok(cmd, "\"shocks\":" + RM_FallenWireShock.shocks + ",\"knockouts\":" + RM_FallenWireShock.knockouts +
                               ",\"staggers\":" + RM_FallenWireShock.staggers + ",\"empStuns\":" + RM_FallenWireShock.empStuns +
                               ",\"kills\":" + RM_FallenWireShock.kills +
                               ",\"lastOutcome\":" + S(RM_FallenWireShock.lastZapOutcome) +
                               ",\"lastMessage\":" + S(RM_FallenWireShock.lastZapMessage));
            if (cmd == "ignitionwind" || cmd == "spanlean")
            {
                bool avail = IgnitionBridge.TryGetWindAt(map, map.Center, out double wx, out double wz, out bool calm);
                return Ok(cmd, "\"available\":" + B(avail) + ",\"ignitionLawAvailable\":" + B(IgnitionBridge.IgnitionLawAvailable) +
                               ",\"vx\":" + F((float)wx) + ",\"vz\":" + F((float)wz) + ",\"calm\":" + B(calm) +
                               ",\"lastSpanLean\":" + F((float)comp.lastSpanLean) + ",\"swayClock\":" + F((float)comp.swayClock) +
                               ",\"ticksGame\":" + Find.TickManager.TicksGame + ",\"windPerVanilla\":" + F((float)IgnitionBridge.WindPerVanilla) +
                               ",\"vanillaWind\":" + F(map.windManager.WindSpeed));
            }
            if (cmd.StartsWith("drawlayer:") || cmd.StartsWith("roofgate:") || cmd.StartsWith("roofpaint:"))
            {
                string arg = cmd.Substring(cmd.IndexOf(':') + 1);
                int[] a = arg.Split(',').Select(t => int.Parse(t.Trim(), CultureInfo.InvariantCulture)).ToArray();
                var c = new IntVec3(a[0], 0, a[1]);
                if (!c.InBounds(map)) return "{\"success\":false,\"cmd\":" + S(cmd) + ",\"error\":\"out of bounds\"}";
                Thing mast = RoofOverMast.MastAt(map, c);
                if (cmd.StartsWith("drawlayer:"))
                    return Ok(cmd, "\"mast\":" + S(mast?.def.defName ?? "") + ",\"layer\":" + S(mast?.def.altitudeLayer.ToString() ?? ""));
                if (cmd.StartsWith("roofpaint:")) map.areaManager.BuildRoof[c] = true;   // the write auto-roof makes (AutoBuildRoofAreaSetter)
                AcceptanceReport r = new Designator_AreaBuildRoof().CanDesignateCell(c);
                return Ok(cmd, "\"mast\":" + S(mast?.LabelNoCount ?? "") + ",\"accepted\":" + B(r.Accepted) + ",\"reason\":" + S(r.Reason ?? "") +
                               ",\"buildRoof\":" + B(map.areaManager.BuildRoof[c]) + ",\"roofed\":" + B(map.roofGrid.Roofed(c)));
            }
            if (cmd == "census") return Census(map, comp);
            if (cmd == "liquid")
            {
                comp.RebuildLiquid();
                return Ok(cmd, "\"count\":" + comp.LiquidCellCount + ",\"crackles\":" + comp.liquidCrackles +
                               ",\"enabled\":" + B(ShockRule.LiquidElectrifies(AerialSettings.shockOn, AerialSettings.electrifiedLiquidEnabled, true)));
            }
            if (cmd.StartsWith("liquidat:"))
            {
                int[] lp = cmd.Substring(9).Split(',').Select(s => int.Parse(s.Trim(), CultureInfo.InvariantCulture)).ToArray();
                var lc = new IntVec3(lp[0], 0, lp[1]);
                if (!lc.InBounds(map)) return Fail(cmd, "out of bounds");
                TerrainDef td = map.terrainGrid.TerrainAt(lc);
                LiquidConductivity cond = ConductivityRegistry.Of(td);
                bool live = comp.TryGetElectrifiedLiquid(lc, out ElectrifiedCell info);
                string inspect = live ? ConductiveLiquid.InspectReadout(info.SourceX, info.SourceZ, info.SourceKind) : "";
                return Ok(cmd, "\"live\":" + B(live) + ",\"terrain\":" + S(td?.defName ?? "") + ",\"conductivity\":" + S(cond.ToString()) +
                               ",\"reach\":" + ConductiveLiquid.ReachOf(cond) + ",\"sourceX\":" + (live ? info.SourceX : -1) +
                               ",\"sourceZ\":" + (live ? info.SourceZ : -1) + ",\"distance\":" + (live ? info.Distance : -1) +
                               ",\"inspect\":" + S(inspect));
            }
            if (cmd == "fallenpts") return FallenPts(map, comp);   // 0.3.0 sc_fallen_wire_curve_look: the drawn points of every fallen wire
            if (cmd.StartsWith("c") && ConduitStyleProbe.Run(map, cmd) is string cres) return cres;   // stage 2: conduit runs
            if (cmd == "styles") return StyleProbeAerial.Styles(map, comp);
            if (cmd == "clearpicks") { StylePicker.ClearPicks(); return Ok(cmd, ""); }
            if (cmd == "finishbuild") return StyleProbeAerial.FinishBuild(map);
            if (cmd.StartsWith("place:")) return StyleProbeAerial.Place(map, cmd.Substring(6));
            if (cmd.StartsWith("reinstall:")) return StyleProbeAerial.Reinstall(map, cmd.Substring(10));
            if (cmd.StartsWith("copy:")) return StyleProbeAerial.Copy(map, cmd.Substring(5));
            if (cmd == "watchdog") return Ok(cmd, "\"repairs\":" + comp.Watchdog() + ",\"netRepairs\":" + comp.netRepairs);
            if (cmd == "alert") { var d = Alert_WireDown.Down(map); return Ok(cmd, "\"down\":" + d.Count + ",\"enabled\":" + B(AerialSettings.wireDownAlert) + ",\"ids\":[" + string.Join(",", d.Select(a => a.thingIDNumber.ToString(CultureInfo.InvariantCulture))) + "]"); }
            if (cmd == "ownersweep") return Ok(cmd, "\"cut\":" + comp.OwnerMismatchSweep());   // GS-5, explicit action (the sweep otherwise runs every 250 ticks)
            if (cmd.StartsWith("owner:"))   // owner:ID,player|hostile -- change a thing's faction without the claim UI (GS-5 probe)
            {
                string[] op = cmd.Substring(6).Split(',');
                Thing ot = ById(map, int.Parse(op[0], CultureInfo.InvariantCulture));
                if (ot == null || op.Length < 2) return Fail(cmd, "no such thing or no owner");
                Faction nf = op[1] == "player" ? Faction.OfPlayer : Find.FactionManager.AllFactionsListForReading.FirstOrDefault(f => !f.IsPlayer && f.HostileTo(Faction.OfPlayer));
                if (nf == null) return Fail(cmd, "no hostile faction");
                ot.SetFaction(nf);
                return Ok(cmd, "\"faction\":" + CompAerialAnchor.FactionKey(ot));
            }
            if (cmd == "poll") return Ok(cmd, "\"flips\":" + comp.PollFallen());
            if (cmd == "defaults") { AerialSettings.ResetToDefaults(); AerialSettings.Apply(); return Ok(cmd, ""); }
            if (cmd == "clearundestroyable")
            {
                var list = map.listerThings.AllThings.Where(t => t.Spawned && t is Building && !t.def.destroyable).ToList();
                foreach (Thing t in list) t.DeSpawn(DestroyMode.Vanish);
                return Ok(cmd, "\"removed\":" + list.Count);
            }
            if (cmd.StartsWith("net:")) return Net(map, cmd.Substring(4));
            if (cmd.StartsWith("skipreseed:")) { CompAerialAnchor.debugSkipReseed = cmd.EndsWith("true"); return Ok(cmd, "\"value\":" + B(CompAerialAnchor.debugSkipReseed)); }
            if (cmd.StartsWith("reseed:")) { CompAerialAnchor.Reseed(CompAerialAnchor.Of(ById(map, int.Parse(cmd.Substring(7), CultureInfo.InvariantCulture)))); return Ok(cmd, ""); }
            if (cmd.StartsWith("link:"))
            {
                var (a, b) = Pair(map, cmd.Substring(5));
                if (a == null) return Fail(cmd, "first id is not an anchor");
                Thing bt = b?.parent ?? ById(map, int.Parse(cmd.Substring(5).Split(',')[1], CultureInfo.InvariantCulture));
                if (bt == null) return Fail(cmd, "no such target");
                LinkVerdict v = CompAerialAnchor.TryLink(a, bt);
                return Ok(cmd, "\"verdict\":" + S(v.ToString()));
            }
            if (cmd.StartsWith("handlink:"))
            {
                var (a, b) = Pair(map, cmd.Substring(9));
                if (a == null) return Fail(cmd, "first id is not an anchor");
                Thing bt = b?.parent ?? ById(map, int.Parse(cmd.Substring(9).Split(',')[1], CultureInfo.InvariantCulture));
                if (bt == null) return Fail(cmd, "no such target");
                LinkVerdict v = CompAerialAnchor.TryLink(a, bt, byHand: true);
                SpanLink lnk = b != null ? a.LinkTo(b) : null;
                return Ok(cmd, "\"verdict\":" + S(v.ToString()) + ",\"state\":" + S(lnk != null ? lnk.state.ToString() : "None"));
            }
            if (cmd.StartsWith("handunlink:"))
            {
                var (a, b) = Pair(map, cmd.Substring(11));
                if (a == null || b == null) return Fail(cmd, "need two anchors");
                bool done = CompAerialAnchor.OrderUnlink(a, b);
                SpanLink lnk = a.LinkTo(b);
                return Ok(cmd, "\"done\":" + B(done) + ",\"state\":" + S(lnk != null ? lnk.state.ToString() : "Removed"));
            }
            if (cmd.StartsWith("cancelorder:"))
            {
                var (a, b) = Pair(map, cmd.Substring(12));
                if (a == null || b == null) return Fail(cmd, "need two anchors");
                bool done = CompAerialAnchor.CancelWireOrder(a, b);
                SpanLink lnk = a.LinkTo(b);
                return Ok(cmd, "\"done\":" + B(done) + ",\"state\":" + S(lnk != null ? lnk.state.ToString() : "Removed"));
            }
            if (cmd.StartsWith("wirejob:") || cmd.StartsWith("wirestate:"))
            {
                string verb = cmd.Substring(0, cmd.IndexOf(':'));
                CompAerialAnchor wa = CompAerialAnchor.Of(ById(map, int.Parse(cmd.Substring(verb.Length + 1), CultureInfo.InvariantCulture)));
                if (wa == null) return Fail(cmd, "not an anchor");
                string by = null;
                if (verb == "wirejob")
                {
                    var wg = new WorkGiver_WireOrder();
                    Pawn p = map.mapPawns.FreeColonistsSpawned.Where(c => !c.Downed && wg.HasJobOnThing(c, wa.parent, true))
                        .OrderBy(c => c.Position.DistanceToSquared(wa.Position)).FirstOrDefault();
                    if (p == null) return Fail(cmd, "no free colonist can take the wire order job");
                    p.jobs.TryTakeOrderedJob(wg.JobOnThing(p, wa.parent, true));
                    by = p.ThingID;
                }
                return Ok(cmd, "\"designated\":" + B(WireOrders.Designated(wa.parent)) +
                               ",\"up\":" + wa.links.Count(l => l.state == SpanState.Up) +
                               ",\"planned\":" + wa.links.Count(l => l.state == SpanState.Planned) +
                               ",\"unlinking\":" + wa.links.Count(l => l.state == SpanState.Unlinking) +
                               ",\"cut\":" + wa.links.Count(l => l.state == SpanState.Cut) +
                               ",\"jobsDone\":" + WireOrders.jobsDone + ",\"linksCompleted\":" + WireOrders.linksCompleted +
                               ",\"unlinksCompleted\":" + WireOrders.unlinksCompleted + (by != null ? ",\"by\":" + S(by) : ""));
            }
            if (cmd.StartsWith("retractorder:") || cmd.StartsWith("retractjob:") || cmd.StartsWith("retractstate:"))
            {
                string verb = cmd.Substring(0, cmd.IndexOf(':'));
                CompAerialAnchor ra = CompAerialAnchor.Of(ById(map, int.Parse(cmd.Substring(verb.Length + 1), CultureInfo.InvariantCulture)));
                if (ra == null) return Fail(cmd, "not an anchor");
                string by = null;
                if (verb == "retractorder") Retracting.OrderRetract(ra);
                else if (verb == "retractjob")
                {
                    Retracting.SetDesignated(ra.parent, true);
                    var wg = new WorkGiver_RetractWires();
                    Pawn p = map.mapPawns.FreeColonistsSpawned.Where(c => !c.Downed && wg.HasJobOnThing(c, ra.parent, true))
                        .OrderBy(c => c.Position.DistanceToSquared(ra.Position)).FirstOrDefault();
                    if (p == null) return Fail(cmd, "no free colonist can take the retract job");
                    p.jobs.TryTakeOrderedJob(wg.JobOnThing(p, ra.parent, true));
                    by = p.ThingID;
                }
                return Ok(cmd, "\"hasBroken\":" + B(Retracting.HasBrokenWires(ra)) +
                               ",\"designated\":" + B(Retracting.Designated(ra.parent)) +
                               ",\"fallen\":" + ra.fallen.Count +
                               ",\"cut\":" + ra.links.Count(l => l.state == SpanState.Cut) +
                               ",\"up\":" + ra.links.Count(l => l.state == SpanState.Up) +
                               ",\"jobsDone\":" + Retracting.jobsDone + ",\"wiresRetracted\":" + Retracting.wiresRetracted +
                               (by != null ? ",\"by\":" + S(by) : ""));
            }
            if (cmd.StartsWith("unlink:")) { var (a, b) = Pair(map, cmd.Substring(7)); return Ok(cmd, "\"done\":" + B(a != null && b != null && CompAerialAnchor.Unlink(a, b, instant: true))); }
            if (cmd.StartsWith("cut:")) { var (a, b) = Pair(map, cmd.Substring(4)); return Ok(cmd, "\"done\":" + B(a != null && b != null && CompAerialAnchor.Cut(a, b, 0.5f, true))); }
            // owner by card 2026-10-15: re-string is a colonist job. restringorder:id marks the anchor (the gizmo's call);
            // restringjob:id also hands the job to the nearest free colonist (the work giver's own job), so a script does not
            // wait for the work scheduler; restringstate:id reads the mark, the cut spans and the job counters
            if (cmd.StartsWith("restringorder:") || cmd.StartsWith("restringjob:") || cmd.StartsWith("restringstate:"))
            {
                string verb = cmd.Substring(0, cmd.IndexOf(':'));
                CompAerialAnchor ra = CompAerialAnchor.Of(ById(map, int.Parse(cmd.Substring(verb.Length + 1), CultureInfo.InvariantCulture)));
                if (ra == null) return Fail(cmd, "not an anchor");
                string by = null;
                if (verb != "restringstate") Restringing.SetDesignated(ra.parent, true);
                if (verb == "restringjob")
                {
                    var wg = new WorkGiver_RestringSpan();
                    Pawn p = map.mapPawns.FreeColonistsSpawned.Where(c => !c.Downed && wg.HasJobOnThing(c, ra.parent, true))
                        .OrderBy(c => c.Position.DistanceToSquared(ra.Position)).FirstOrDefault();
                    if (p == null) return Fail(cmd, "no free colonist can take the job");
                    p.jobs.TryTakeOrderedJob(wg.JobOnThing(p, ra.parent, true));
                    by = p.ThingID;
                }
                return Ok(cmd, "\"designated\":" + B(Restringing.Designated(ra.parent)) + ",\"cut\":" + ra.links.Count(l => l.state == SpanState.Cut) +
                               ",\"jobsDone\":" + Restringing.jobsDone + ",\"spansRestrung\":" + Restringing.spansRestrung + (by != null ? ",\"by\":" + S(by) : ""));
            }
            if (cmd.StartsWith("restringwhy:"))
            {
                CompAerialAnchor wa = CompAerialAnchor.Of(ById(map, int.Parse(cmd.Substring(12), CultureInfo.InvariantCulture)));
                if (wa == null) return Fail(cmd, "not an anchor");
                var wg = new WorkGiver_RestringSpan();
                var rows = map.mapPawns.FreeColonistsSpawned.Select(c => "{\"id\":" + c.thingIDNumber + ",\"drafted\":" + B(c.Drafted) + ",\"job\":" + S(c.CurJobDef?.defName ?? "") +
                    ",\"disabled\":" + B(c.WorkTypeIsDisabled(DefDatabase<WorkTypeDef>.GetNamed("Construction"))) + ",\"active\":" + B(c.workSettings != null && c.workSettings.WorkIsActive(DefDatabase<WorkTypeDef>.GetNamed("Construction"))) +
                    ",\"priority\":" + (c.workSettings?.GetPriority(DefDatabase<WorkTypeDef>.GetNamed("Construction")) ?? -1) + ",\"hasJob\":" + B(wg.HasJobOnThing(c, wa.parent)) +
                    ",\"forbidden\":" + B(wa.parent.IsForbidden(c)) + ",\"reserve\":" + B(Verse.AI.ReservationUtility.CanReserve(c, wa.parent)) + ",\"target\":" + B(Restringing.WorkTarget(c, wa).IsValid) + "}");
                return Ok(cmd, "\"restringable\":" + B(Restringing.Restringable(wa)) + ",\"pawns\":[" + string.Join(",", rows) + "]");
            }
            if (cmd.StartsWith("restring:")) { var (a, b) = Pair(map, cmd.Substring(9)); return Ok(cmd, "\"done\":" + B(a != null && b != null && CompAerialAnchor.Restring(a, b))); }
            if (cmd.StartsWith("kill:") || cmd.StartsWith("dismantle:"))
            {
                bool kill = cmd.StartsWith("kill:");
                Thing t = ById(map, int.Parse(cmd.Substring(kill ? 5 : 10), CultureInfo.InvariantCulture));
                if (t == null) return Fail(cmd, "no such thing");
                if (kill) t.Kill(); else t.Destroy(DestroyMode.Deconstruct);
                return Ok(cmd, "\"destroyed\":" + B(t.Destroyed));
            }
            if (cmd.StartsWith("explode:"))
            {
                string[] p = cmd.Substring(8).Split(',');
                string damageName = AerialMath.ExplodeDamageName(p);
                bool synthetic = AerialMath.ExplodeWantsKinetic(p);
                DamageDef damage = synthetic ? KineticDamage() : DefDatabase<DamageDef>.GetNamedSilentFail(damageName);
                if (damage == null) return Fail(cmd, "unknown damage defName " + damageName);
                var c = new IntVec3(int.Parse(p[0], CultureInfo.InvariantCulture), 0, int.Parse(p[1], CultureInfo.InvariantCulture));
                float r = float.Parse(p[2], CultureInfo.InvariantCulture);
                int dmg = int.Parse(p[3], CultureInfo.InvariantCulture);
                int reached = comp.Anchors.Sum(a => a.links.Count(l => l.state == SpanState.Up && l.other != null &&
                    AerialMath.Owns(a.thingIDNumber, l.other.thingIDNumber) && AerialMath.SpanHit(
                        new P2(a.BasePoint.x, a.BasePoint.z), new P2(l.other.BasePoint.x, l.other.BasePoint.z),
                        new P2(c.x + 0.5, c.z + 0.5), r)));
                int before = comp.explosionCuts, swaysBefore = comp.kineticSways;
                GenExplosion.DoExplosion(c, map, r, damage, null, dmg);
                return Ok(cmd, "\"cuts\":" + (comp.explosionCuts - before) + ",\"sways\":" + (comp.kineticSways - swaysBefore) +
                    ",\"damageDef\":" + S(damage.defName) + ",\"synthetic\":" + B(synthetic) +
                    ",\"kinetic\":" + B(Patch_GenExplosion_CutSpans.IsKineticBlast(damage)) +
                    ",\"harmsHealth\":" + B(damage.harmsHealth) + ",\"spansReached\":" + reached);
            }
            if (cmd.StartsWith("swaystation:"))   // swaystation:clear | swaystation:x,z,Look,wind;x,z,Look,wind;... (review matrix)
            {
                string body = cmd.Substring(12);
                var list = body == "clear" ? new List<string>() : body.Split(';').Where(e => e.Split(',').Length == 4).ToList();
                comp.SetReviewStations(list);
                return Ok(cmd, "\"stations\":" + list.Count);
            }
            if (cmd.StartsWith("drawcost:"))   // drawcost:N -- the milliseconds one drawing pass of the overhead lines takes, over N passes in this frame
            {
                int n = Math.Max(1, Math.Min(2000, int.Parse(cmd.Substring(9), CultureInfo.InvariantCulture)));
                var sw = System.Diagnostics.Stopwatch.StartNew();
                for (int i = 0; i < n; i++) comp.MapComponentUpdate();
                sw.Stop();
                return Ok(cmd, "\"ms\":" + F((float)(sw.Elapsed.TotalMilliseconds / n)) + ",\"spans\":" + comp.lastSpanDraws + ",\"swaying\":" + comp.lastSwayDraws);
            }
            if (cmd.StartsWith("gale"))   // gale | galestrain:a,b -- that span strains now and snaps, whatever the wind
            {
                bool begun = false;
                if (cmd != "gale")
                {
                    var (a, b) = Pair(map, cmd.Substring(11));
                    SpanLink gl = a == null || b == null ? null : a.LinkTo(b);
                    if (gl != null && a.Kind == AerialLineKind.Power && AerialMath.SpanIsPhysicallyUp(gl.state)) { comp.BeginStrain(a, b, Find.TickManager.TicksGame, true); begun = true; }
                }
                var st = comp.Straining;
                return Ok(cmd, "\"begun\":" + B(begun) + ",\"wind\":" + F((float)comp.galeWindNow) + ",\"from\":" + F((float)GaleRule.From(IgnitionBridge.WindAvailable)) +
                               ",\"strainA\":" + st.a + ",\"strainB\":" + st.b + ",\"strainAge\":" + st.age + ",\"strains\":" + comp.galeStrains +
                               ",\"snaps\":" + comp.galeSnaps + ",\"letters\":" + comp.galeLetters +
                               ",\"words\":[" + string.Join(",", comp.Anchors.Where(x => x.Kind == AerialLineKind.Power && x.links.Count > 0).Select(x => "{\"id\":" + x.thingIDNumber + ",\"words\":" + S(x.GaleWords()) + "}")) + "]");
            }
            if (cmd.StartsWith("set:"))
            {
                string[] kv = cmd.Substring(4).Split(new[] { '=' }, 2);
                FieldInfo fi = typeof(AerialSettings).GetField(kv[0], BindingFlags.Public | BindingFlags.Static);
                if (fi == null) return Fail(cmd, "no settings field " + kv[0]);
                object v = fi.FieldType.IsEnum ? Enum.Parse(fi.FieldType, kv[1]) : Convert.ChangeType(kv[1], fi.FieldType, CultureInfo.InvariantCulture);
                fi.SetValue(null, v);
                AerialSettings.Apply();
                return Ok(cmd, "\"value\":" + S(Convert.ToString(fi.GetValue(null), CultureInfo.InvariantCulture)));
            }
            return Fail(cmd, "unknown command");
        }

        private static string Net(Map map, string args)
        {
            string[] p = args.Split(',');
            var c = new IntVec3(int.Parse(p[0], CultureInfo.InvariantCulture), 0, int.Parse(p[1], CultureInfo.InvariantCulture));
            var sb = new StringBuilder();
            PowerNet n = map.powerNetGrid.TransmittedPowerNetAt(c);
            var things = new List<string>();
            foreach (Thing t in c.GetThingList(map))
            {
                if (!(t is ThingWithComps tw)) continue;
                CompPowerTrader tr = tw.GetComp<CompPowerTrader>();
                CompPowerBattery bat = tw.GetComp<CompPowerBattery>();
                CompPower pc = tw.GetComp<CompPower>();
                if (pc == null) continue;
                things.Add("{\"id\":" + t.thingIDNumber + ",\"def\":" + S(t.def.defName) + ",\"faction\":" + S(t.Faction?.Name) +
                           ",\"net\":" + RM_MapComponent_Aerial.NetId(RM_MapComponent_Aerial.Registered(map, pc.PowerNet)) + ",\"compNet\":" + RM_MapComponent_Aerial.NetId(pc.PowerNet) +
                           (tr != null ? ",\"powerOn\":" + B(tr.PowerOn) + ",\"outputW\":" + F(tr.PowerOutput) + ",\"wantsOn\":" + B(FlickUtility.WantsToBeOn(tw)) +
                                         ",\"needsPowerOverlay\":" + B(NeedsPowerOverlay(tr)) + ",\"connectParent\":" + (tr.connectParent?.parent?.thingIDNumber ?? -1) : "") +
                           (bat != null ? ",\"storedWd\":" + F(bat.StoredEnergy) : "") + "}");
            }
            sb.Append("{\"success\":true,\"cmd\":\"net\",\"x\":" + c.x + ",\"z\":" + c.z + ",\"net\":" + RM_MapComponent_Aerial.NetId(n));
            if (n != null)
                sb.Append(",\"live\":" + B(n.HasActivePowerSource) + ",\"gainW\":" + F(n.CurrentEnergyGainRate() / CompPower.WattsToWattDaysPerTick) +
                          ",\"storedWd\":" + F(n.CurrentStoredEnergy()) + ",\"transmitters\":" + n.transmitters.Count + ",\"powerComps\":" + n.powerComps.Count);
            sb.Append(",\"things\":[" + string.Join(",", things) + "]}");
            return sb.ToString();
        }

        private static readonly FieldInfo overlayNeedsPowerField = typeof(CompPowerTrader).GetField("overlayNeedsPower", BindingFlags.NonPublic | BindingFlags.Instance);

        /// <summary>State read (T4): is the vanilla NeedsPower bolt currently enabled on this trader (its private overlay handle)?</summary>
        private static bool NeedsPowerOverlay(CompPowerTrader tr)
        {
            return overlayNeedsPowerField?.GetValue(tr) != null;      // a boxed empty Nullable is null
        }

        private static string Census(Map map, RM_MapComponent_Aerial comp)
        {
            var sb = new StringBuilder();
            sb.Append("{\"success\":true,\"cmd\":\"census\",\"ticksGame\":" + Find.TickManager.TicksGame);
            // hose port M3: the overhead queues RL9 compares with FlowWorks' HoseProbe "queues.hose" (each mod reports its own)
            sb.Append(",\"queues\":{\"overhead\":" + AerialMaterials.OverheadQueue + ",\"spanMat\":" + (AerialMaterials.Span != null ? AerialMaterials.Span.renderQueue : -1) + "}");
            var anchors = comp.Anchors.OrderBy(a => a.thingIDNumber).ToList();
            int up = 0, cut = 0, fallenN = 0;
            var rows = new List<string>();
            foreach (CompAerialAnchor a in anchors)
            {
                var links = new List<string>();
                foreach (SpanLink l in a.links)
                {
                    if (l.state == SpanState.Up) up++; else if (l.state == SpanState.Cut) cut++;
                    links.Add("{\"other\":" + (l.other?.thingIDNumber ?? -1) + ",\"state\":" + S(l.state.ToString()) + ",\"hp\":" + F(l.hp) + "}");
                }
                var fl = new List<string>();
                foreach (FallenCord f in a.fallen)
                {
                    FallenLay lay = comp.Lay(a, f);
                    double len = 0;
                    for (int i = 1; i < lay.Pts.Count; i++) len += P2.Dist(lay.Pts[i - 1], lay.Pts[i]);
                    fl.Add("{\"toward\":[" + f.toward.x + "," + f.toward.z + "],\"cutPartner\":" + f.cutPartner + ",\"pts\":" + lay.Pts.Count +
                           ",\"wireStart\":[" + F((float)lay.Pts[0].X) + "," + F((float)lay.Pts[0].Z) + "],\"breakAt\":[" + F(f.AimX) + "," + F(f.AimZ) + "]" + ",\"laidLen\":" + F((float)len) + ",\"tip\":[" + F((float)lay.Tip.X) + "," + F((float)lay.Tip.Z) + "],\"blocked\":" + B(lay.Blocked) + ",\"wires\":" + comp.Lays(a, f).Count + ",\"wireEnds\":[" +
                           string.Join(",", comp.Lays(a, f).Select(w => "{\"laid\":[" + F((float)w.Tip.X) + "," + F((float)w.Tip.Z) + "],\"now\":[" + F((float)w.TipNow.X) + "," + F((float)w.TipNow.Z) + "],\"grounded\":" + B(w.TipGrounded) + "}")) + "],\"wireStarts\":[" +
                           string.Join(",", comp.Lays(a, f).Select(w => "[" + F((float)w.Pts[0].X) + "," + F((float)w.Pts[0].Z) + "]")) + "]}");
                    fallenN++;
                }
                PowerNet raw = a.PowerComp?.PowerNet;
                PowerNet n = RM_MapComponent_Aerial.NetOf(a);
                rows.Add("{\"id\":" + a.thingIDNumber + ",\"def\":" + S(a.def.defName) + ",\"x\":" + a.Position.x + ",\"z\":" + a.Position.z +
                         ",\"faction\":" + S(a.Faction?.Name) + ",\"net\":" + RM_MapComponent_Aerial.NetId(n) + ",\"compNet\":" + RM_MapComponent_Aerial.NetId(raw) +
                         ",\"gridNet\":" + RM_MapComponent_Aerial.NetId(map.powerNetGrid.TransmittedPowerNetAt(a.Position)) +
                         ",\"netLive\":" + B(n != null && n.HasActivePowerSource) +
                         ",\"fallenLive\":" + (comp.FallenLiveCached(a) is bool fv ? B(fv) : "null") +
                         ",\"links\":[" + string.Join(",", links) + "],\"fallen\":[" + string.Join(",", fl) + "]}");
            }
            var taps = new List<string>();
            foreach (CompPowerTap t in comp.Taps)
            {
                PowerNet v = t.VictimNet(out Thing vt);
                taps.Add("{\"id\":" + t.parent.thingIDNumber + ",\"ourNet\":" + RM_MapComponent_Aerial.NetId(RM_MapComponent_Aerial.Registered(map, t.Trader?.PowerNet)) + ",\"victimNet\":" + RM_MapComponent_Aerial.NetId(RM_MapComponent_Aerial.Registered(map, v)) +
                         ",\"victimFaction\":" + S(vt?.Faction?.Name) + ",\"outputW\":" + F(t.Trader?.PowerOutput ?? 0f) + ",\"powerOn\":" + B(t.Trader?.PowerOn ?? false) +
                         ",\"lastStolenW\":" + F(t.lastStolenW) + ",\"stolenTotalWd\":" + F(t.stolenTotalWd) + ",\"connected\":" + B(t.Trader?.connectParent != null) +
                         ",\"connectFaction\":" + S(t.Trader?.connectParent?.parent?.Faction?.Name) + "}");
            }
            sb.Append(",\"anchors\":[" + string.Join(",", rows) + "]");
            sb.Append(",\"spansUp\":" + up / 2 + ",\"spansCut\":" + cut / 2 + ",\"fallenCords\":" + fallenN);
            // GSS_FALLEN_WIRE_FIX_SHOCK_OUTLIVES_WIRE: the shock contacts themselves, so "shocked with no wire" is a reading, not
            // an inference from anchors[].fallen (a 2026-10-29 probe read top-level links/fallen keys this census never had: 0/0)
            var audit = comp.ShockCellAudit();
            sb.Append(",\"shockCells\":" + audit.cells.Count + ",\"shockOrphans\":" + audit.orphans + ",\"shockCellsFresh\":" + audit.fresh +
                      ",\"externalContacts\":" + RM_FallenWireShock.externalContacts +
                      ",\"shockCellList\":[" + string.Join(",", audit.cells.Take(200).Select(c => "[" + c.x + "," + c.z + "]")) + "]");
            sb.Append(",\"netRepairs\":" + comp.netRepairs + ",\"watchdogRuns\":" + comp.watchdogRuns + ",\"roofCuts\":" + comp.roofCuts +
                      ",\"explosionCuts\":" + comp.explosionCuts + ",\"kineticSways\":" + comp.kineticSways + ",\"autoLinks\":" + comp.autoLinks + ",\"orphanRelinks\":" + comp.orphanRelinks + ",\"liveWirePriced\":" + RM_LiveWirePathCost.CountOn(map) + ",\"postfixAppends\":" + AerialPowerScope.appendedCalls);
            sb.Append(",\"spanDraws\":" + comp.lastSpanDraws + ",\"swayDraws\":" + comp.lastSwayDraws + ",\"swayReason\":" + S(comp.lastSwayReason) + ",\"swayLook\":" + S(AerialSettings.swayLook.ToString()) +
                      ",\"topDraws\":" + comp.lastTopDraws + ",\"dropDraws\":" + comp.lastDropDraws + ",\"look\":" + S(AerialMaterials.Look) +
                      ",\"spanPath\":" + S(AerialMaterials.SpanPath) + ",\"spanWidth\":" + F(AerialMaterials.SpanWidth) +
                      ",\"poleTex\":{" + string.Join(",", AerialMaterials.PoleTex.Select(kv => S(kv.Key) + ":" + S(kv.Value))) + "}" + ",\"hookupCablesPrinted\":" + ConduitVisuals.HookupCablesPrinted + ",\"glowDraws\":" + comp.lastGlowDraws + ",\"spanMeshes\":" + comp.SpanMeshCount);
            // round 4: is each lamp mast powered and glowing (owner: "no illumination present")
            sb.Append(",\"lampMasts\":[" + string.Join(",", comp.Anchors.Where(a => a.def == AerialDefOf.RM_AerialLampMast).Select(a =>
                "{\"id\":" + a.thingIDNumber + ",\"powerOn\":" + B(a.parent.TryGetComp<CompPowerTrader>()?.PowerOn ?? false) +
                ",\"glows\":" + B(a.parent.TryGetComp<CompGlower>()?.Glows ?? false) + ",\"glowRadius\":" + F(a.parent.TryGetComp<CompGlower>()?.GlowRadius ?? 0f) + "}")) + "]");
            // C17: this map's sections summed (each section's last regenerate), never another map's last print
            sb.Append(",\"groundVerts\":" + comp.groundPrinted.Values.Sum(v => v.verts) + ",\"groundFallenPrinted\":" + comp.groundPrinted.Values.Sum(v => v.fallen) +
                      ",\"groundShadowsPrinted\":" + comp.groundPrinted.Values.Sum(v => v.shadows));
            sb.Append(",\"altitudes\":{\"pawn\":" + F(AltitudeLayer.Pawn.AltitudeFor()) + ",\"pawnState\":" + F(AltitudeLayer.PawnState.AltitudeFor()) +
                      ",\"span\":" + F(RM_MapComponent_Aerial.SpanAltitude) + ",\"top\":" + F(RM_MapComponent_Aerial.TopAltitude) +
                      ",\"blueprint\":" + F(AltitudeLayer.Blueprint.AltitudeFor()) + ",\"weather\":" + F(AltitudeLayer.Weather.AltitudeFor()) + "}");
            sb.Append(",\"taps\":[" + string.Join(",", taps) + "],\"tapGuardRefused\":" + Patch_ConnectToTransmitter_TapGuard.refused + ",\"tapEventsRaised\":" + TapEvents.raised);
            sb.Append(",\"wind\":" + F(map.windManager.WindSpeed) + ",\"plantSwayPref\":" + B(Prefs.PlantWindSway));
            sb.Append(",\"settings\":{" + string.Join(",", typeof(AerialSettings).GetFields(BindingFlags.Public | BindingFlags.Static)
                .Select(f => S(f.Name) + ":" + S(Convert.ToString(f.GetValue(null), CultureInfo.InvariantCulture)))) + "}");
            sb.Append("}");
            return sb.ToString();
        }

        internal static string Ok(string cmd, string body) => "{\"success\":true,\"cmd\":" + S(cmd) + (body.Length > 0 ? "," + body : "") + "}";
        internal static string Fail(string cmd, string why) => "{\"success\":false,\"cmd\":" + S(cmd) + ",\"error\":" + S(why) + "}";
        internal static string B(bool b) => b ? "true" : "false";
        internal static string F(float f) => float.IsNaN(f) || float.IsInfinity(f) ? "null" : f.ToString("0.####", CultureInfo.InvariantCulture);

        /// <summary>fallenpts: every fallen wire as it is drawn (bar fallen_wire_curves_onto_ground, 0.3.0): its anchor, whether it is live, the index of
        /// its touchdown and its points, its pole's foot (base) and its drawn width; and the ground cells AerialMath.GroundCells gives the shock contacts. The scene measures kinks and the cells
        /// under the drawn wire from these points in Python.</summary>
        private static string FallenPts(Map map, RM_MapComponent_Aerial comp)
        {
            var o = new List<string>();
            foreach (CompAerialAnchor a in comp.Anchors.OrderBy(x => x.thingIDNumber))
                foreach (FallenCord f in a.fallen)
                    foreach (FallenLay lay in comp.Lays(a, f))
                        o.Add("{\"anchor\":" + a.parent.thingIDNumber + ",\"at\":[" + a.parent.Position.x + "," + a.parent.Position.z + "],\"base\":[" + F(a.BasePoint.x) + "," + F(a.BasePoint.z) +
                              "],\"width\":" + F(AerialMath.FallenWidth(AerialMaterials.AnchorMats(a).Width)) + ",\"live\":" +
                              B(comp.FallenLiveCached(a) ?? false) + ",\"blocked\":" + B(lay.Blocked) + ",\"groundFrom\":" + lay.GroundFrom + ",\"pts\":[" +
                              string.Join(",", lay.Pts.Select(p => "[" + F((float)p.X) + "," + F((float)p.Z) + "]")) + "],\"groundCells\":[" +
                              string.Join(",", AerialMath.GroundCells(lay).Select(c => "[" + c.x + "," + c.z + "]")) + "]}");
            return Ok("fallenpts", "\"unkinkHooked\":" + B(AerialMath.FallenPolishHooked) + ",\"wires\":[" + string.Join(",", o) + "]");
        }

        internal static string S(string s)
        {
            if (s == null) return "null";
            var sb = new StringBuilder("\"");
            foreach (char ch in s)
            {
                if (ch == '"' || ch == '\\') sb.Append('\\').Append(ch);
                else if (ch < ' ') sb.Append("\\u").Append(((int)ch).ToString("x4"));
                else sb.Append(ch);
            }
            return sb.Append('"').ToString();
        }
    }
}
