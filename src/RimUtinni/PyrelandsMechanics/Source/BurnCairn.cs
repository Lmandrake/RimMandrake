using System.Collections.Generic;
using System.Text;
using RimMandrake.Pyrelands;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI.Group;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>
    /// The burn cairn. A rite party raises one where it lights the grass and sets another stone on it when it lights
    /// there again; the map keeps the Tribes' burns as a handful of cairns. A cairn counts its burns, and it reads the
    /// Pyrelands' fire clock: selected, it tells when the next burn is owed. It belongs to nobody the game knows (no
    /// faction: raiders ignore it, the colony cannot claim or deconstruct it), but it is the Tribes': a colonist, mech or
    /// turret of the colony that destroys one breaks the truce (GameComponent_RUT_TribesTruce.CairnThrownDown).
    /// </summary>
    public class Building_RUT_BurnCairn : Building
    {
        public const int MidStones = 3;
        public const int TallStones = 6;
        public const int BlameTicks = 600;

        private int burns = 1;
        private int raisedTick = -1;
        private int lastLitTick = -1;
        private int lastColonyHarmTick = -999999;
        private Thing lastColonyAttacker;

        private static readonly Dictionary<string, Graphic> graphics = new Dictionary<string, Graphic>();

        public int Burns => burns;
        public int LastLitTick => lastLitTick;

        public override void SpawnSetup(Map map, bool respawningAfterLoad)
        {
            base.SpawnSetup(map, respawningAfterLoad);
            if (!respawningAfterLoad && raisedTick < 0)
            {
                raisedTick = lastLitTick = Find.TickManager.TicksGame;
            }
        }

        public void AddStone()
        {
            burns++;
            lastLitTick = Find.TickManager.TicksGame;
            if (Spawned) DirtyMapMesh(Map);
        }

        internal void SetBurnsForTest(int n)
        {
            burns = Mathf.Max(1, n);
            if (Spawned) DirtyMapMesh(Map);
        }

        public string SizeName => burns >= TallStones ? "tall" : burns >= MidStones ? "mid" : "small";

        public override Graphic Graphic
        {
            get
            {
                string path = "RUT/Cairn/Cairn_" + SizeName;
                if (!graphics.TryGetValue(path, out Graphic g))
                {
                    GraphicData d = def.graphicData;
                    g = GraphicDatabase.Get<Graphic_Single>(path, d.shaderType?.Shader ?? ShaderDatabase.Cutout, d.drawSize, Color.white);
                    graphics[path] = g;
                }
                return g;
            }
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref burns, "burns", 1);
            Scribe_Values.Look(ref raisedTick, "raisedTick", -1);
            Scribe_Values.Look(ref lastLitTick, "lastLitTick", -1);
        }

        public override string GetInspectString()
        {
            StringBuilder sb = new StringBuilder();
            string baseText = base.GetInspectString();
            if (!baseText.NullOrEmpty()) sb.AppendLine(baseText);

            Faction tribes = PyrelandsFactions.TribesOrNull();
            if (tribes != null) sb.AppendLine("RUT_CairnRaisedBy".Translate(tribes.Name));

            int now = Find.TickManager.TicksGame;
            string ago = Mathf.Max(0, now - lastLitTick).ToStringTicksToPeriod(allowSeconds: false);
            sb.AppendLine(burns <= 1 ? "RUT_CairnBurnsOne".Translate(ago) : "RUT_CairnBurnsMany".Translate(burns, ago));

            if (PyrelandsMechanicsSettings.burnCairnEnabled && PyrelandsMechanicsGate.On)
            {
                sb.Append(NextBurnLine(Map, now));
            }
            return sb.ToString().TrimEndNewlines();
        }

        /// <summary>What the stones say of the next scheduled burn. The clock's own tick, read coarsely: "within hours"
        /// under half a day, else the period rounded to half days.</summary>
        internal static string NextBurnLine(Map map, int now)
        {
            MapComponent_BurnLine watch = MapComponent_BurnLine.For(map);
            int due = watch == null ? -1 : watch.NextScheduledBurnTick;
            if (due < 0) return "RUT_CairnNextUnknown".Translate();
            int left = due - now;
            if (left < GenDate.TicksPerDay / 2) return "RUT_CairnNextSoon".Translate();
            int halfDays = Mathf.RoundToInt(left / (GenDate.TicksPerDay / 2f));
            return "RUT_CairnNextDays".Translate((halfDays * (GenDate.TicksPerDay / 2)).ToStringTicksToPeriod(allowSeconds: false));
        }

        // Noted BEFORE the damage lands: the blow that destroys a thing calls Kill from inside the damage worker, and
        // PostApplyDamage only runs after it (measured 2026-12-18: a 400-point blow by a colonist left nobody to blame).
        public override void PreApplyDamage(ref DamageInfo dinfo, out bool absorbed)
        {
            base.PreApplyDamage(ref dinfo, out absorbed);
            if (absorbed) return;
            Thing by = dinfo.Instigator;
            if (by == null || by.Faction != Faction.OfPlayer) return;
            if (by is Pawn p && (p.RaceProps.Animal || p.InMentalState)) return;   // never what an animal or a madman does
            lastColonyHarmTick = Find.TickManager.TicksGame;
            lastColonyAttacker = by;
            if (Spawned && PyrelandsMechanicsSettings.burnCairnEnabled && PyrelandsMechanicsGate.On)
            {
                List<Lord> lords = Map.lordManager.lords;
                for (int i = 0; i < lords.Count; i++)
                {
                    if (lords[i].LordJob is LordJob_RUT_FireRite rite) { rite.NoteCairnBeaten(this, by); break; }
                }
            }
        }

        public override void Destroy(DestroyMode mode = DestroyMode.Vanish)
        {
            Map map = Map;
            bool thrownDown = mode == DestroyMode.KillFinalize && map != null
                && Find.TickManager.TicksGame - lastColonyHarmTick <= BlameTicks
                && PyrelandsMechanicsSettings.burnCairnEnabled && PyrelandsMechanicsGate.On;
            Thing attacker = lastColonyAttacker;
            base.Destroy(mode);
            if (thrownDown)
            {
                GameComponent_RUT_TribesTruce.Instance?.CairnThrownDown(map, attacker);
            }
        }
    }

    /// <summary>Raising cairns and keeping their number small.</summary>
    internal static class BurnCairns
    {
        internal const float SameCairnRadius = 12f;   // a rite lit this near a cairn adds a stone instead of raising another
        internal const int MaxOnMap = 6;              // past this the one longest unlit falls apart

        internal static List<Building_RUT_BurnCairn> On(Map map)
        {
            List<Building_RUT_BurnCairn> list = new List<Building_RUT_BurnCairn>();
            if (map == null || PyrelandsMechanicsDefOf.RUT_BurnCairn == null) return list;
            List<Thing> things = map.listerThings.ThingsOfDef(PyrelandsMechanicsDefOf.RUT_BurnCairn);
            for (int i = 0; i < things.Count; i++)
            {
                if (things[i] is Building_RUT_BurnCairn c && c.Spawned) list.Add(c);
            }
            return list;
        }

        /// <summary>Called when a rite party lights its line at `at`. Returns the cairn that now counts this burn.</summary>
        internal static Building_RUT_BurnCairn RaiseOrAddStone(Map map, IntVec3 at, bool tell)
        {
            if (!PyrelandsMechanicsSettings.burnCairnEnabled || !PyrelandsMechanicsGate.On || PyrelandsMechanicsDefOf.RUT_BurnCairn == null || map == null || !at.IsValid) return null;
            Faction tribes = PyrelandsFactions.TribesOrNull();
            List<Building_RUT_BurnCairn> cairns = On(map);

            Building_RUT_BurnCairn near = null;
            float best = SameCairnRadius * SameCairnRadius;
            for (int i = 0; i < cairns.Count; i++)
            {
                float d = (cairns[i].Position - at).LengthHorizontalSquared;
                if (d <= best) { best = d; near = cairns[i]; }
            }
            if (near != null)
            {
                near.AddStone();
                if (tell && tribes != null) Messages.Message("RUT_CairnStoneAdded".Translate(tribes.Name), new LookTargets(near), MessageTypeDefOf.NeutralEvent, historical: false);
                return near;
            }

            if (!TryFindCairnCell(map, at, out IntVec3 cell)) return null;
            Building_RUT_BurnCairn cairn = (Building_RUT_BurnCairn)GenSpawn.Spawn(ThingMaker.MakeThing(PyrelandsMechanicsDefOf.RUT_BurnCairn), cell, map, WipeMode.Vanish);
            FleckMaker.ThrowDustPuffThick(cell.ToVector3Shifted(), map, 1.6f, new Color(0.25f, 0.23f, 0.21f));
            if (tell && tribes != null) Messages.Message("RUT_CairnRaised".Translate(tribes.Name), new LookTargets(cairn), MessageTypeDefOf.NeutralEvent, historical: false);

            cairns.Add(cairn);
            while (cairns.Count > MaxOnMap)
            {
                int oldest = 0;
                for (int i = 1; i < cairns.Count; i++)
                {
                    if (cairns[i] != cairn && (cairns[oldest] == cairn || cairns[i].LastLitTick < cairns[oldest].LastLitTick)) oldest = i;
                }
                Building_RUT_BurnCairn gone = cairns[oldest];
                cairns.RemoveAt(oldest);
                FilthMaker.TryMakeFilth(gone.Position, map, ThingDefOf.Filth_RubbleRock, 2);
                gone.Destroy(DestroyMode.Vanish);
            }
            return cairn;
        }

        /// <summary>The nearest cell to where the fire is lit that can hold a cairn: open ground with nothing built on it,
        /// outside the colony's home area and not under a roof.</summary>
        private static bool TryFindCairnCell(Map map, IntVec3 at, out IntVec3 cell)
        {
            for (int i = 0; i < 49; i++)   // radius about 3.6
            {
                IntVec3 c = at + GenRadial.RadialPattern[i];
                if (!c.InBounds(map) || !c.Standable(map) || c.Fogged(map) || c.Roofed(map)) continue;
                if (c.GetEdifice(map) != null || map.areaManager.Home[c]) continue;
                if (c.GetTerrain(map).IsWater) continue;
                if (c.GetFirstItem(map) != null) continue;
                cell = c;
                return true;
            }
            cell = IntVec3.Invalid;
            return false;
        }
    }

    public class HediffCompProperties_RUT_DaughterFlame : HediffCompProperties
    {
        public HediffCompProperties_RUT_DaughterFlame()
        {
            compClass = typeof(HediffComp_RUT_DaughterFlame);
        }
    }

    /// <summary>The sacred fire in a bearer's hand: it glows as it is carried, and it falls when the bearer does.</summary>
    public class HediffComp_RUT_DaughterFlame : HediffComp
    {
        public const float DroppedFireSize = 0.5f;

        private bool fallen;

        public override bool CompShouldRemove => fallen;

        public override void CompExposeData()
        {
            Scribe_Values.Look(ref fallen, "fallen", false);
        }

        public override void CompPostTick(ref float severityAdjustment)
        {
            Pawn pawn = Pawn;
            if (fallen || pawn == null || !pawn.Spawned) return;
            if (pawn.Downed)
            {
                Fall();
                return;
            }
            // The switch went off: the brand is put out in the hand, it does not fall.
            if (pawn.IsHashIntervalTick(60) && (!PyrelandsMechanicsSettings.sacredFireEnabled || !PyrelandsMechanicsGate.On))
            {
                fallen = true;
                return;
            }
            if (pawn.IsHashIntervalTick(20))
            {
                Vector3 at = pawn.DrawPos + new Vector3(0.25f, 0f, 0.45f);
                FleckMaker.ThrowFireGlow(at, pawn.Map, 0.4f);
                if (pawn.IsHashIntervalTick(60)) FleckMaker.ThrowMicroSparks(at, pawn.Map);
            }
        }

        public override void Notify_PawnKilled()
        {
            if (!fallen && Pawn != null && Pawn.Spawned) Fall();
        }

        private void Fall()
        {
            fallen = true;
            Pawn pawn = Pawn;
            if (!PyrelandsMechanicsSettings.sacredFireEnabled || !PyrelandsMechanicsGate.On) return;
            Map map = pawn.Map;
            bool lit = false;
            for (int i = 0; i < 9 && !lit; i++)
            {
                IntVec3 c = pawn.Position + GenRadial.RadialPattern[i];
                if (c.InBounds(map)) lit = FireUtility.TryStartFireIn(c, map, DroppedFireSize, null);
            }
            if (lit)
            {
                Messages.Message("RUT_BrandFell".Translate(pawn.LabelShort), new LookTargets(pawn.Position, map), MessageTypeDefOf.NegativeEvent, historical: true);
            }
        }

        /// <summary>Give the brand to one of a party (the first on its feet). Returns the bearer.</summary>
        internal static Pawn GiveTo(Lord lord)
        {
            if (!PyrelandsMechanicsSettings.sacredFireEnabled || !PyrelandsMechanicsGate.On || lord == null || PyrelandsMechanicsDefOf.RUT_DaughterFlame == null) return null;
            List<Pawn> pawns = lord.ownedPawns;
            for (int i = 0; i < pawns.Count; i++)
            {
                if (pawns[i].health.hediffSet.HasHediff(PyrelandsMechanicsDefOf.RUT_DaughterFlame)) return pawns[i];
            }
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p == null || !p.Spawned || p.Dead || p.Downed) continue;
                p.health.AddHediff(PyrelandsMechanicsDefOf.RUT_DaughterFlame);
                return p;
            }
            return null;
        }
    }
}
