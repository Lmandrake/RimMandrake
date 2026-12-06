using System;
using System.Collections.Generic;
using System.Reflection;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// FALLEN_WIRE_SHOCK_1 (GS-2 + X-7). A live fallen wire is dangerous to everyone, colonists included.
    /// Owner ruling, typed on the card 2026-10-08: "doesn't have to be instantly lethal. Death should be rare,
    /// instead it knocks people out and throws them back a little (more realistic). Only people with weak heart
    /// conditions or existing heart damage get taken out."
    ///
    /// Shock: a flesh pawn on a cell a live fallen strand lies across is thrown back a cell or two away from the
    /// wire and knocked out (RM_FallenWireShock caps Consciousness, so vanilla downs it). A pawn with a weak
    /// heart (vanilla HeartArteryBlockage, an ongoing HeartAttack, or a damaged natural heart) instead gets
    /// vanilla HeartAttack at its lethal severity: the death reads as a heart attack.
    ///
    /// Fire: a live end lying in spilled fuel lights it. Vanilla Filth_Fuel on the tip cell, or FlowWorks'
    /// burnable liquid through a soft reflection lookup of RM_MapComponent_Excavation.LiquidFire.IgniteNow, so
    /// this mod needs nothing from FlowWorks and a missing or renamed member just turns that half off.
    ///
    /// Contact cells are rebuilt on the aerial component's 250-tick sweep (that is when liveness and lays are
    /// refreshed); pawns are checked every <see cref="CheckInterval"/> ticks so a pawn walking across a wire is
    /// caught. Numbers are PROVISIONAL.
    ///
    /// The colonist on the re-string job (design 2.6) is not shocked by the wires of the cut he is sent to splice: he walks to
    /// the cut, where the live half lies, and handles that wire as the job's own work (GSS_RESTRING_DIAGNOSE_FIXER_GETS_ZAPPED:
    /// L1 2026-10-15 downed him 2/2). Any other live wire, on his way there or anywhere else, shocks him (<see cref="OnOwnCut"/>).
    /// </summary>
    public static class RM_FallenWireShock
    {
        // GPT deep review 2026-10-22 #4: 20 let a pawn walking at normal speed (~13 ticks a cell) cross a contact between two
        // checks; 4 catches anything slower than 4 ticks a cell. The contact set is small, so the extra checks are cheap.
        public const int CheckInterval = 4;
        /// <summary>Chance per 250-tick sweep that a live end in fuel lights it. PROVISIONAL.</summary>
        public const float IgniteChancePerSweep = 0.35f;

        private static HediffDef shockDef, heartAttackDef, arteryBlockageDef;
        private static bool defsResolved;

        public static int shocks, kills, ignitions, empStuns, staggers, knockouts, shockFloorZaps;
        public static string lastZapMessage = "";
        public static string lastZapOutcome = "";

        private static void ResolveDefs()
        {
            if (defsResolved) return;
            defsResolved = true;
            shockDef = DefDatabase<HediffDef>.GetNamedSilentFail("RM_FallenWireShock");
            heartAttackDef = DefDatabase<HediffDef>.GetNamedSilentFail("HeartAttack");
            arteryBlockageDef = DefDatabase<HediffDef>.GetNamedSilentFail("HeartArteryBlockage");
        }

        /// <summary>Contact cells (cell index -> the live end's tip) of every live fallen strand on the map.</summary>
        /// <param name="dropped">When given, filled with the contact cells another mod's dropped cords gave (LineKind.DroppedCord).</param>
        public static void RebuildContacts(RM_MapComponent_Aerial aerial, Map map, Dictionary<int, IntVec3> contacts, List<IntVec3> tips,
                                           HashSet<int> dropped = null)
        {
            contacts.Clear();
            tips.Clear();
            dropped?.Clear();
            AerialSettings.SyncDerived();
            if (!ShockRule.KindBites(ShockRule.Now(AerialSettings.shockOn, AerialSettings.shockReach), LineKind.DownedSpan) && !AerialSettings.fallenWireIgnites) return;
            // the overhead-lines master governs our own spans only: another mod's dropped cord is not an overhead line, so
            // ExternalContacts runs with the master off (blind challenge 2026-11-15, RIMMANDRAKE_UNGATE_GSS_DROPPED_CORDS_FROM_OVERHEAD_MASTER)
            if (AerialSettings.enabled)
            foreach (CompAerialAnchor a in aerial.Anchors)
            {
                if (a.fallen.Count == 0 || !(aerial.FallenLiveCached(a) ?? false)) continue;
                IntVec3 home = a.Position;
                foreach (FallenCord f in a.fallen)
                {
                    foreach (FallenLay l in aerial.Lays(a, f))
                    {
                        if (!l.TipGrounded) continue;           // the whole cable still hangs: nothing touches the ground
                        IntVec3 tip = CellOf(l.Tip);
                        if (tip.InBounds(map)) tips.Add(tip);
                        // GPT pre-release C3: never the hanging part (thin air); every cell the drawn ground wire crosses (bar fallen_wire_curves_onto_ground)
                        foreach ((int x, int z) gc in AerialMath.GroundCells(l))
                        {
                            var c = new IntVec3(gc.x, 0, gc.z);
                            if (c == home || !c.InBounds(map)) continue;
                            contacts[map.cellIndices.CellToIndex(c)] = tip;
                        }
                        if (tip != home && tip.InBounds(map)) contacts[map.cellIndices.CellToIndex(tip)] = tip;
                    }
                }
            }
            ExternalContacts(map, contacts, tips, dropped);
        }

        // ------------------------------------------------------------------ live wires another mod dropped
        /// <summary>PIPE_POLES_BUILD_SAG_WITH_SUBSTANCE phase 3: other mods' live fallen wires (FlowWorks: a powered power cord a
        /// collapsing bridge deck dropped into the hole). Each source answers, for a map, its live contact cells (cell -> that
        /// wire's live tip); they shock and ignite exactly like an aerial strand, under the same settings. The types are
        /// BCL + Verse only, so a caller needs no reference to this assembly: FlowWorks finds this by name (soft reflection),
        /// the mirror of how this file finds FlowWorks' liquid fire. The source owns liveness; this side never caches it beyond
        /// one contact rebuild.</summary>
        private static readonly List<Func<Map, IEnumerable<KeyValuePair<IntVec3, IntVec3>>>> liveWireSources =
            new List<Func<Map, IEnumerable<KeyValuePair<IntVec3, IntVec3>>>>();

        /// <summary>State read: contact cells the external sources gave at the last rebuild (all maps).</summary>
        public static int externalContacts;
        public static int LiveWireSourceCount => liveWireSources.Count;

        /// <summary>Public entry point for another mod's live fallen wires. Registering the same delegate twice is a no-op.</summary>
        public static void RegisterLiveWireSource(Func<Map, IEnumerable<KeyValuePair<IntVec3, IntVec3>>> source)
        {
            if (source != null && !liveWireSources.Contains(source)) liveWireSources.Add(source);
        }

        /// <summary>Public entry point: a source's live wires on this map changed; rebuild the contacts on the next tick.</summary>
        public static void LiveWiresChanged(Map map)
        {
            map?.GetComponent<RM_MapComponent_Aerial>()?.MarkContactsDirty();
        }

        private static void ExternalContacts(Map map, Dictionary<int, IntVec3> contacts, List<IntVec3> tips, HashSet<int> dropped)
        {
            externalContacts = 0;
            for (int s = 0; s < liveWireSources.Count; s++)
            {
                try
                {
                    IEnumerable<KeyValuePair<IntVec3, IntVec3>> got = liveWireSources[s](map);
                    if (got == null) continue;
                    foreach (KeyValuePair<IntVec3, IntVec3> kv in got)
                    {
                        if (!kv.Key.InBounds(map)) continue;
                        contacts[map.cellIndices.CellToIndex(kv.Key)] = kv.Value.InBounds(map) ? kv.Value : kv.Key;
                        dropped?.Add(map.cellIndices.CellToIndex(kv.Key));
                        externalContacts++;
                        if (kv.Value.InBounds(map) && !tips.Contains(kv.Value)) tips.Add(kv.Value);
                    }
                }
                catch (Exception e)
                {
                    Log.ErrorOnce("[GimmeSomeSlack] an external live-wire source threw; its wires are skipped: " + e, 0x6A5E8 + s);
                }
            }
        }

        private static IntVec3 CellOf(P2 p) => new IntVec3((int)Math.Floor(p.X), 0, (int)Math.Floor(p.Z));

        /// <summary>Shock every flesh pawn standing on a contact cell, by ShockRule (the shockReach setting: a fallen span and a
        /// dropped cord are both downed lines, biting under Only downed lines and All).</summary>
        public static void CheckPawns(Map map, Dictionary<int, IntVec3> contacts, HashSet<int> dropped = null)
        {
            // GPT pre-release C2: the master switch still counts for our own spans (below; contacts are also dropped at once on any lay change);
            // a dropped cord bites with the overhead-lines master off; our own span contacts may still be listed for a moment after
            // the master is switched off, so those are skipped here
            if (contacts.Count == 0 || ShockRule.Now(AerialSettings.shockOn, AerialSettings.shockReach) == ShockReach.None) return;
            ResolveDefs();
            if (shockDef == null) return;
            List<Pawn> hit = null;
            foreach (KeyValuePair<int, IntVec3> kv in contacts)
            {
                IntVec3 c = map.cellIndices.IndexToCell(kv.Key);
                LineKind kind = dropped != null && dropped.Contains(kv.Key) ? LineKind.DroppedCord : LineKind.DownedSpan;
                if (kind == LineKind.DownedSpan && !AerialSettings.enabled) continue;
                List<Thing> things = map.thingGrid.ThingsListAtFast(c);
                for (int i = 0; i < things.Count; i++)
                {
                    if (things[i] is Pawn p && ShockRule.Takes(ShockRule.Now(AerialSettings.shockOn, AerialSettings.shockReach), kind, true, true, p.Dead, AlreadyOut(p), OnOwnCut(p, map, c)))
                        (hit ??= new List<Pawn>()).Add(p);
                }
            }
            if (hit == null) return;
            foreach (Pawn p in hit)
            {
                if (p.Spawned && !p.Dead) Shock(p, contacts);
            }
        }

        /// <summary>GSS 0.4.0 (bar new_switches_plain_default_on): true when shock floors are active on the current map.</summary>
        public static bool ShockFloorActiveNow(bool gridPowered = true) =>
            ShockRule.ShockFloorLive(AerialSettings.shockOn, AerialSettings.shockFloorsEnabled, gridPowered);

        /// <summary>GSS 0.4.0 (bars shock_floor_laid_like_floor, shock_floor_zaps_crossers): collect all currently
        /// powered shock floor cells on <paramref name="map"/>.</summary>
        public static void RebuildShockFloorContacts(Map map, Dictionary<int, Building> shockFloors)
        {
            shockFloors.Clear();
            if (map == null || !ShockFloorRule.IsLive(AerialSettings.shockOn, AerialSettings.shockFloorsEnabled, true)) return;
            ThingDef sfDef = DefDatabase<ThingDef>.GetNamedSilentFail(ShockFloorRule.DefName);
            if (sfDef == null) return;
            List<Thing> things = map.listerThings.ThingsOfDef(sfDef);
            for (int i = 0; i < things.Count; i++)
            {
                if (!(things[i] is Building b) || !b.Spawned) continue;
                PowerNet net = b.PowerComp?.PowerNet;
                bool powered = net != null && ShockFloorRule.GridHasPower(
                    net.CurrentStoredEnergy(),
                    net.CurrentEnergyGainRate() / CompPower.WattsToWattDaysPerTick,
                    net.HasActivePowerSource);
                if (!ShockFloorRule.IsLive(AerialSettings.shockOn, AerialSettings.shockFloorsEnabled, powered)) continue;
                shockFloors[map.cellIndices.CellToIndex(b.Position)] = b;
            }
        }

        /// <summary>True when <paramref name="p"/> is currently building or repairing the shock floor on <paramref name="c"/>.</summary>
        public static bool IsBuildingOrRepairingShockFloor(Pawn p, IntVec3 c)
        {
            Verse.AI.Job job = p.CurJob;
            if (job == null) return false;
            bool isBuildOrRepair = job.def == JobDefOf.FinishFrame || job.def == JobDefOf.Repair || job.def == JobDefOf.HaulToContainer;
            if (!isBuildOrRepair) return false;
            IntVec3 tc = job.targetA.HasThing ? job.targetA.Thing.Position : job.targetA.Cell;
            return ShockFloorRule.BuilderExempt(c.x, c.z, tc.x, tc.z, true);
        }

        /// <summary>Drain <see cref="ShockFloorRule.ZapEnergyDrawWd"/> from the shock floor's PowerNet batteries on a zap.</summary>
        public static bool DrainShockFloorNet(Building floor)
        {
            PowerNet net = floor?.PowerComp?.PowerNet;
            if (net == null) return false;
            double stored = net.CurrentStoredEnergy();
            double surplusW = net.CurrentEnergyGainRate() / CompPower.WattsToWattDaysPerTick;
            double before = stored;
            bool ok = ShockFloorRule.DrainOnZap(ref stored, surplusW, ShockFloorRule.ZapEnergyDrawWd);
            double toDraw = before - stored;
            if (toDraw > 0.001 && net.batteryComps != null && net.batteryComps.Count > 0)
            {
                float rem = (float)toDraw;
                for (int i = 0; i < net.batteryComps.Count && rem > 0.001f; i++)
                {
                    CompPowerBattery bat = net.batteryComps[i];
                    if (bat == null || bat.StoredEnergy <= 0f) continue;
                    float take = Mathf.Min(bat.StoredEnergy, rem);
                    bat.DrawPower(take);
                    rem -= take;
                }
            }
            return ok;
        }

        /// <summary>Shock crossers on live shock floor cells, draining grid power per zap.</summary>
        public static void CheckShockFloorPawns(Map map, Dictionary<int, Building> shockFloors)
        {
            if (shockFloors == null || shockFloors.Count == 0) return;
            if (!ShockFloorRule.IsLive(AerialSettings.shockOn, AerialSettings.shockFloorsEnabled, true)) return;
            ResolveDefs();
            if (shockDef == null) return;
            List<(Pawn p, Building floor)> hit = null;
            foreach (var kv in shockFloors)
            {
                Building floor = kv.Value;
                if (floor == null || !floor.Spawned) continue;
                PowerNet net = floor.PowerComp?.PowerNet;
                bool powered = net != null && ShockFloorRule.GridHasPower(
                    net.CurrentStoredEnergy(),
                    net.CurrentEnergyGainRate() / CompPower.WattsToWattDaysPerTick,
                    net.HasActivePowerSource);
                if (!powered) continue;
                IntVec3 c = floor.Position;
                List<Thing> things = map.thingGrid.ThingsListAtFast(c);
                for (int i = 0; i < things.Count; i++)
                {
                    if (things[i] is Pawn p && ShockFloorRule.CanZap(AerialSettings.shockOn, AerialSettings.shockFloorsEnabled, powered, p.Dead, AlreadyOut(p), IsBuildingOrRepairingShockFloor(p, c)))
                        (hit ??= new List<(Pawn, Building)>()).Add((p, floor));
                }
            }
            if (hit == null) return;
            var contacts = new Dictionary<int, IntVec3>(shockFloors.Count);
            foreach (var kv in shockFloors) contacts[kv.Key] = kv.Value.Position;
            bool drainedAny = false;
            foreach (var (p, floor) in hit)
            {
                if (!p.Spawned || p.Dead) continue;
                if (!DrainShockFloorNet(floor)) continue;
                drainedAny = true;
                shockFloorZaps++;
                Shock(p, contacts, "a shock floor");
            }
            if (drainedAny) map.GetComponent<RM_MapComponent_Aerial>()?.MarkContactsDirty();
        }

        /// <summary>GSS 0.4.0 (bars live_wire_electrifies_liquid, electrified_liquid_shown_and_cut, liquid_conducts_by_its_nature):
        /// flood-fill connected conductive liquid cells from all live wire sources on <paramref name="map"/>.</summary>
        public static void RebuildLiquidContacts(Map map, IEnumerable<LiquidSource> sources, Dictionary<int, ElectrifiedCell> liquidCells)
        {
            liquidCells.Clear();
            if (map == null || !ShockRule.LiquidElectrifies(AerialSettings.shockOn, AerialSettings.electrifiedLiquidEnabled, true)) return;
            var filled = ConductiveLiquid.FloodFill(
                map.Size.x, map.Size.z,
                (x, z) => ConductivityRegistry.Of(map.terrainGrid.TerrainAt(map.cellIndices.CellToIndex(x, z))),
                sources,
                AerialSettings.shockOn, AerialSettings.electrifiedLiquidEnabled);
            foreach (var kv in filled)
                liquidCells[map.cellIndices.CellToIndex(kv.Key.x, kv.Key.z)] = kv.Value;
        }

        /// <summary>Shock pawns standing in electrified conductive liquid cells, even at distance from the source wire.</summary>
        public static void CheckLiquidPawns(Map map, Dictionary<int, ElectrifiedCell> liquidCells)
        {
            if (liquidCells == null || liquidCells.Count == 0 || !ShockRule.LiquidElectrifies(AerialSettings.shockOn, AerialSettings.electrifiedLiquidEnabled, true)) return;
            if (ShockRule.Now(AerialSettings.shockOn, AerialSettings.shockReach) == ShockReach.None) return;
            ResolveDefs();
            if (shockDef == null) return;
            List<(Pawn p, IntVec3 src)> hit = null;
            foreach (var kv in liquidCells)
            {
                IntVec3 c = map.cellIndices.IndexToCell(kv.Key);
                List<Thing> things = map.thingGrid.ThingsListAtFast(c);
                for (int i = 0; i < things.Count; i++)
                {
                    if (things[i] is Pawn p && ShockRule.Takes(ShockRule.Now(AerialSettings.shockOn, AerialSettings.shockReach), LineKind.DownedSpan, true, true, p.Dead, AlreadyOut(p), false))
                        (hit ??= new List<(Pawn, IntVec3)>()).Add((p, new IntVec3(kv.Value.SourceX, 0, kv.Value.SourceZ)));
                }
            }
            if (hit == null) return;
            var srcMap = new Dictionary<int, IntVec3>(hit.Count);
            foreach (var (p, src) in hit)
            {
                if (!p.Spawned || p.Dead) continue;
                srcMap[map.cellIndices.CellToIndex(p.Position)] = src;
                Shock(p, srcMap, "electrified water");
            }
        }

        /// <summary>The re-string worker's exemption, scoped (review 2026-10-15): he is on RM_RestringSpan AND <paramref name="c"/>
        /// lies on a wire of the cut that job splices: either fallen half of any cut span of the anchor he was sent to
        /// (RestringAll splices every one of them). Walking across any other live wire, he is shocked like anyone else.</summary>
        public static bool OnOwnCut(Pawn p, Map map, IntVec3 c)
        {
            if (OnOwnRetract(p, map, c)) return true;
            if (p.CurJobDef != Restringing.Job) return false;
            CompAerialAnchor a = CompAerialAnchor.Of(p.CurJob.targetA.Thing);
            RM_MapComponent_Aerial aerial = map.GetComponent<RM_MapComponent_Aerial>();
            if (a == null || aerial == null) return false;
            foreach (SpanLink l in a.links)
            {
                if (l.state != SpanState.Cut || l.other == null) continue;
                if (HalfTouches(aerial, map, a, l.other.thingIDNumber, c) || HalfTouches(aerial, map, l.other, a.thingIDNumber, c)) return true;
            }
            return false;
        }

        /// <summary>GSS 0.4.0 (bar retract_broken_wires_job): scoped retract exemption. A colonist running RM_RetractWires
        /// on anchor A is not shocked by the broken wires belonging to A, while any live wire owned by another pole B
        /// still shocks him.</summary>
        public static bool OnOwnRetract(Pawn p, Map map, IntVec3 c)
        {
            if (p.CurJobDef != Retracting.Job) return false;
            CompAerialAnchor a = CompAerialAnchor.Of(p.CurJob.targetA.Thing);
            RM_MapComponent_Aerial aerial = map.GetComponent<RM_MapComponent_Aerial>();
            if (a == null || aerial == null || !a.Spawned || a.Map != map) return false;
            if (!AerialMath.RetractExempt(true, a.thingIDNumber, a.thingIDNumber)) return false;
            foreach (FallenCord f in a.fallen)
                foreach (FallenLay lay in aerial.Lays(a, f))
                    if (AerialMath.LayTouches(lay, c.x, c.z)) return true;
            return false;
        }

        /// <summary>Does <paramref name="c"/> lie on the grounded part of <paramref name="x"/>'s fallen half of its cut span to
        /// <paramref name="partner"/>?</summary>
        private static bool HalfTouches(RM_MapComponent_Aerial aerial, Map map, CompAerialAnchor x, int partner, IntVec3 c)
        {
            if (!x.Spawned || x.Map != map) return false;
            foreach (FallenCord f in x.fallen)
            {
                if (f.cutPartner != partner) continue;
                foreach (FallenLay lay in aerial.Lays(x, f))
                    if (AerialMath.LayTouches(lay, c.x, c.z)) return true;
            }
            return false;
        }

        /// <summary>A pawn already knocked out by a shock or currently stunned by a recent stagger/EMP is not
        /// re-shocked while it lies there or recovers.</summary>
        internal static bool AlreadyOut(Pawn p)
        {
            ResolveDefs();
            if (p.stances?.stunner?.Stunned == true) return true;
            if (shockDef == null) return false;
            Hediff h = p.health.hediffSet.GetFirstHediffOfDef(shockDef);
            return h != null && h.Severity >= 0.3f;
        }

        /// <summary>True once the shock hediff resolved (a missing def turns every shock off, never throws).</summary>
        internal static bool Ready() { ResolveDefs(); return shockDef != null; }

        public static void Shock(Pawn p, Dictionary<int, IntVec3> contacts) => Shock(p, contacts, "a live fallen wire");

        /// <param name="source">What bit, for the player's message ("a live fallen wire", "a sparking cord end", "a shock floor", "electrified water").</param>
        public static void Shock(Pawn p, Dictionary<int, IntVec3> contacts, string source)
        {
            ResolveDefs();
            Map map = p.Map;
            IntVec3 at = p.Position;
            ZapBodyKind body = ZapRule.ClassifyBody(p.RaceProps.IsFlesh, p.RaceProps.Humanlike, p.RaceProps.IsMechanoid);
            bool weak = body != ZapBodyKind.Mechanical && WeakHeart(p);
            ZapDecision dec = ZapRule.Evaluate(body, p.BodySize, weak, p.Dead, AlreadyOut(p));
            if (dec.Outcome == ZapOutcome.None) return;

            IntVec3 tip = contacts != null && contacts.TryGetValue(map.cellIndices.CellToIndex(at), out IntVec3 t) ? t : at;
            Vector3 v = at.ToVector3Shifted();
            if (dec.ThrowsSparks)
            {
                FleckMaker.ThrowMicroSparks(v, map);
                FleckMaker.ThrowLightningGlow(v, map, dec.EmpSparks ? 1.5f : 1.2f);
            }
            if (dec.PlaysCrack) SoundDefOf.Power_OffSmall?.PlayOneShot(new TargetInfo(at, map));
            shocks++;
            lastZapOutcome = dec.Outcome.ToString();
            string msg = ZapRule.FormatMessage(p.LabelShort, source, dec.Outcome, p.Possessive());
            lastZapMessage = msg;

            if (dec.Outcome == ZapOutcome.HeartAttackDeath && heartAttackDef != null)
            {
                kills++;
                BodyPartRecord heart = HeartOf(p);
                Hediff ha = HediffMaker.MakeHediff(heartAttackDef, p, heart);
                ha.Severity = 1f;
                p.health.AddHediff(ha, heart);
                if (!p.Dead) p.Kill(null, ha);
                if (ZapRule.ShouldNotifyPlayer(p.Faction == Faction.OfPlayer, dec.Outcome))
                    Messages.Message(msg, new TargetInfo(at, map), MessageTypeDefOf.PawnDeath);
                return;
            }

            if (dec.Outcome == ZapOutcome.EmpStun)
            {
                empStuns++;
                p.TakeDamage(new DamageInfo(DamageDefOf.EMP, 10f, 0f, -1f, null));
                if (p.stances?.stunner != null && !p.stances.stunner.Stunned)
                    p.stances.stunner.StunFor(dec.StunTicks, null, addBattleLog: false);
                if (ZapRule.ShouldNotifyPlayer(p.Faction == Faction.OfPlayer, dec.Outcome))
                    Messages.Message(msg, p, MessageTypeDefOf.NegativeHealthEvent);
                return;
            }

            if (dec.Outcome == ZapOutcome.StaggerAndBurn)
            {
                staggers++;
                p.stances?.stunner?.StunFor(dec.StunTicks, null, addBattleLog: false);
                if (dec.BurnDamage > 0f && DamageDefOf.Burn != null)
                    p.TakeDamage(new DamageInfo(DamageDefOf.Burn, dec.BurnDamage, 0f, -1f, null));
                if (ZapRule.ShouldNotifyPlayer(p.Faction == Faction.OfPlayer, dec.Outcome))
                    Messages.Message(msg, p, MessageTypeDefOf.NegativeHealthEvent);
                return;
            }

            // KnockbackAndKnockout (humanoid or person-sized animal)
            knockouts++;
            if (dec.Knockback && contacts != null) Knockback(p, at, tip, contacts);
            if (shockDef != null)
            {
                Hediff h = p.health.hediffSet.GetFirstHediffOfDef(shockDef);
                if (h != null) h.Severity = 1f;
                else p.health.AddHediff(shockDef);
            }
            if (dec.BurnDamage > 0f && DamageDefOf.Burn != null)
                p.TakeDamage(new DamageInfo(DamageDefOf.Burn, dec.BurnDamage, 0f, -1f, null));
            if (ZapRule.ShouldNotifyPlayer(p.Faction == Faction.OfPlayer, dec.Outcome))
                Messages.Message(msg, p, MessageTypeDefOf.NegativeHealthEvent);
        }

        /// <summary>Weak heart: vanilla artery blockage, a heart attack already under way, or a natural heart that is
        /// damaged (below full part health). An artificial heart is not "heart damage".</summary>
        public static bool WeakHeart(Pawn p)
        {
            ResolveDefs();
            HediffSet hs = p.health.hediffSet;
            if (arteryBlockageDef != null && hs.HasHediff(arteryBlockageDef)) return true;
            if (heartAttackDef != null && hs.HasHediff(heartAttackDef)) return true;
            BodyPartRecord heart = HeartOf(p);
            if (heart == null || hs.PartIsMissing(heart) || hs.HasDirectlyAddedPartFor(heart)) return false;
            return hs.GetPartHealth(heart) < heart.def.GetMaxHealth(p) - 0.01f;
        }

        private static BodyPartRecord HeartOf(Pawn p)
        {
            List<BodyPartRecord> parts = p.RaceProps.body.AllParts;
            for (int i = 0; i < parts.Count; i++)
                if (parts[i].def == BodyPartDefOf.Heart) return parts[i];
            return null;
        }

        /// <summary>"Throws them back a little": up to AerialSettings.fallenWireKnockback cells, OFF the wire: away from its
        /// live end when that way is clear, otherwise the nearest turn from it whose first cell is standable and not on a live
        /// wire (GPT pre-release C6: mid-strand, "away from the tip" runs along the wire and used to stop at once), stopping
        /// at the first cell that is not standable or is itself on a live wire.</summary>
        private static void Knockback(Pawn p, IntVec3 at, IntVec3 tip, Dictionary<int, IntVec3> contacts)
        {
            int cells = Mathf.Clamp(AerialSettings.fallenWireKnockback, 0, 3);
            if (cells == 0) return;
            Map map = p.Map;
            IntVec3 away = at - tip;
            (int dx, int dz)? d = AerialMath.KnockbackDir(away.x, away.z, Rand.Range(0, 8), (dx, dz) =>
            {
                IntVec3 c = at + new IntVec3(dx, 0, dz);
                return c.InBounds(map) && c.Standable(map) && !contacts.ContainsKey(map.cellIndices.CellToIndex(c));
            });
            if (d == null) return;
            var dir = new IntVec3(d.Value.dx, 0, d.Value.dz);
            IntVec3 dest = at;
            for (int i = 1; i <= cells; i++)
            {
                IntVec3 c = at + new IntVec3(dir.x * i, 0, dir.z * i);
                if (!c.InBounds(map) || !c.Standable(map) || contacts.ContainsKey(map.cellIndices.CellToIndex(c))) break;
                dest = c;
            }
            if (dest == at) return;
            p.Position = dest;
            p.Notify_Teleported(true, true);
        }

        // ------------------------------------------------------------------ X-7: a live end lights spilled fuel
        private static Type excavationType;
        private static PropertyInfo liquidFireProp;
        private static MethodInfo igniteNow;
        private static bool flowWorksResolved;

        private static void ResolveFlowWorks()
        {
            if (flowWorksResolved) return;
            flowWorksResolved = true;
            try
            {
                excavationType = GenTypes.GetTypeInAnyAssembly("RimMandrake.FlowWorks.RM_MapComponent_Excavation");
                if (excavationType == null) return;
                liquidFireProp = excavationType.GetProperty("LiquidFire", BindingFlags.Public | BindingFlags.Instance);
                igniteNow = liquidFireProp?.PropertyType.GetMethod("IgniteNow", BindingFlags.Public | BindingFlags.Instance, null,
                    new[] { typeof(Map), excavationType, typeof(IntVec3) }, null);
                if (igniteNow == null)
                    Log.Warning("[GimmeSomeSlack] FlowWorks is loaded but RM_LiquidFire.IgniteNow(Map, RM_MapComponent_Excavation, IntVec3) " +
                                "was not found; live fallen wires will not light FlowWorks liquids.");
            }
            catch (Exception e)
            {
                igniteNow = null;
                Log.Warning("[GimmeSomeSlack] FlowWorks ignition lookup failed; live fallen wires will not light its liquids: " + e.Message);
            }
        }

        public static bool FlowWorksIgnitionAvailable { get { ResolveFlowWorks(); return igniteNow != null; } }

        /// <summary>Each live end lying in spilled fuel may light it this sweep.</summary>
        public static void TryIgnite(Map map, List<IntVec3> tips)
        {
            if (tips.Count == 0 || !AerialSettings.fallenWireIgnites) return;
            foreach (IntVec3 c in tips)
            {
                if (!Rand.Chance(IgniteChancePerSweep)) continue;
                if (IgniteAt(map, c)) ignitions++;
            }
        }

        public static bool IgniteAt(Map map, IntVec3 c)
        {
            // GSS 0.4.0 (T_IGNITION_SPARK_ROUTE_OFFLINE): with Ignition loaded, route live-wire ignition through
            // Ignition's IgnitionLaw (SubmitFireAttempt, cause "live wire"); fall back to 0.3.0 behaviour when absent.
            bool ignitionPresent = IgnitionBridge.IgnitionLawAvailable;
            return AerialMath.RouteLiveWireIgnition(
                ignitionPresent,
                cause =>
                {
                    bool lit = IgnitionBridge.TrySubmitFireAttempt(map, c, 260f, cause, null, out bool active);
                    if (active) return lit;
                    return FallbackIgniteAt(map, c);
                },
                () => FallbackIgniteAt(map, c));
        }

        private static bool FallbackIgniteAt(Map map, IntVec3 c)
        {
            if (c.GetFirstThing(map, ThingDefOf.Filth_Fuel) != null && FireUtility.TryStartFireIn(c, map, 0.4f, null))
                return true;
            ResolveFlowWorks();
            if (igniteNow == null) return false;
            try
            {
                MapComponent ex = map.GetComponent(excavationType);
                object fire = ex != null ? liquidFireProp.GetValue(ex) : null;
                return fire != null && (bool)igniteNow.Invoke(fire, new object[] { map, ex, c });
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[GimmeSomeSlack] live fallen wire: FlowWorks ignition threw; that half is off: " + e, 0x6A5E7);
                igniteNow = null;
                return false;
            }
        }
    }
}
