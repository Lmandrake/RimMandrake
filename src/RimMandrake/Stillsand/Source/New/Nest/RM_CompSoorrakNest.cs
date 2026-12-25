using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // The soorrak's home. A soorrak given a nest (RM_GenStep_SoorrakNest calls SetHome) lives from it:
    //  - at the nest it sleeps, lays and idles (vanilla AI in a 3x3 pocket: wander, LayDown, LayEgg lay in place);
    //  - hungry there (food below goOutBelowFood), or rested and on a whim (outingChance), it soars out to the nearest thing it can eat outside the rock
    //    (a plant or a corpse; else an open cell goOutDist away) and vanilla feeding takes over on the ground;
    //  - out there, it soars home when tired (rest below goHomeBelowRest), when an egg is due, when fed and it has
    //    been out an hour (chance per check), or after half a day out;
    //  - it only cuts in on idle jobs (wander, wait, lay egg/lie down away from home), never on eating or fighting.
    // It also counts its own movement: ticks moving in the air vs on foot, for the bar's "share of movement flown".
    // Switch: RM_ScopeAsk.SoorrakNest (off: no trips; the counters still count).
    // ════════════════════════════════════════════════════════════════════
    public class RM_CompProperties_SoorrakNest : CompProperties
    {
        public int checkIntervalTicks = 250;
        public float atHomeRadius = 2.5f;
        public float goOutBelowFood = 0.5f;
        public float outingChance = 0.017f;      // per check at home: about one outing every six hours
        public float outingMinRest = 0.6f;
        public float goHomeBelowRest = 0.4f;
        public float goHomeFedAbove = 0.85f;
        public float goHomeFedChance = 0.25f;
        public int minTicksOut = 2500;
        public int maxTicksOut = 30000;
        public float searchFoodRadius = 120f;
        public FloatRange goOutDist = new FloatRange(25f, 60f);

        public RM_CompProperties_SoorrakNest() { compClass = typeof(RM_CompSoorrakNest); }
    }

    [StaticConstructorOnStartup]
    public class RM_CompSoorrakNest : ThingComp
    {
        private IntVec3 home = IntVec3.Invalid;
        private int homeMapId = -1;
        private int leftHomeTick = -1;
        public int ticksFlown;
        public int ticksOnFoot;
        public int cellsFlown;
        public bool needRescue;
        public string lastDecision = "none";

        public RM_CompProperties_SoorrakNest Props => (RM_CompProperties_SoorrakNest)props;
        public IntVec3 Home => home;
        public bool HasHome => home.IsValid && parent.Map != null && homeMapId == parent.Map.uniqueID;

        public void SetHome(IntVec3 cell, Map map)
        {
            home = cell;
            homeMapId = map?.uniqueID ?? -1;
        }

        public bool AtHome(Pawn p) => HasHome && (p.Position - home).LengthHorizontalSquared <= Props.atHomeRadius * Props.atHomeRadius;

        // review_004 SR4-3: nothing lay on the ground under the flying bird, so it read as a standing one slid along. A soft shadow,
        // off to the side the sun throws it, far enough to say how high the bird is.
        private const float ShadowOff = 2.4f, ShadowSize = 2.6f;
        private static Material shadowMat;

        public override void PostDraw()
        {
            base.PostDraw();
            if (!(parent is Pawn p) || !p.Spawned || !p.Flying || !RM_ScopeAsk.SoorrakNest) return;
            if (shadowMat == null) shadowMat = MaterialPool.MatFrom("Things/Skyfaller/SkyfallerShadowCircle", ShaderDatabase.Transparent, new Color(1f, 1f, 1f, 0.55f));
            Vector2 dir = new Vector2(0.55f, -0.45f);
            CreatureBehaviors.RM_MapComponent_ShadeGrid grid = CreatureBehaviors.RM_MapComponent_ShadeGrid.For(p.Map);
            if (grid != null && grid.SunShadowDirection.sqrMagnitude > 1e-4f) dir = grid.SunShadowDirection;
            dir = dir.normalized * ShadowOff;
            Vector3 at = p.DrawPos;
            // over the unseen rock the bird is lifted above the fog and the rock's top: its shadow lies on that top
            float y = p.Position.Fogged(p.Map) ? AltitudeLayer.FogOfWar.AltitudeFor() + 0.08f : AltitudeLayer.Shadows.AltitudeFor();
            Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(at.x + dir.x, y, at.z + dir.y), Quaternion.identity, new Vector3(ShadowSize, 1f, ShadowSize * 0.7f)), shadowMat, 0);
        }

        public override void CompTick()
        {
            base.CompTick();
            if (!(parent is Pawn p) || !p.Spawned)
            {
                return;
            }
            bool soaring = p.CurJobDef != null && p.CurJobDef.defName == "RM_SoorrakSoar";
            if (p.Flying && (soaring || (p.pather != null && p.pather.Moving)))
            {
                ticksFlown++;
            }
            else if (!p.Flying && p.pather != null && p.pather.Moving)
            {
                ticksOnFoot++;
            }

            // Never left standing or lying inside the rock.
            if (RM_SoorrakFlightUtil.OverRock(p))
            {
                if (p.Flying && !soaring)
                {
                    RM_SoorrakFlightUtil.KeepAloft(p);
                }
                if (p.Downed || p.Dead)
                {
                    Fall(p);
                    return;
                }
                if (!soaring && (needRescue || p.IsHashIntervalTick(30)))
                {
                    Rescue(p);
                }
                return;
            }
            needRescue = false;

            if (!p.IsHashIntervalTick(Mathf.Max(30, Props.checkIntervalTicks)) || !RM_ScopeAsk.SoorrakNest || !HasHome)
            {
                return;
            }
            Decide(p);
        }

        private void Rescue(Pawn p)
        {
            needRescue = false;
            IntVec3 to = HasHome && (home - p.Position).LengthHorizontalSquared < 40 * 40 ? home : RM_SoorrakFlightUtil.NearestStandable(p.Map, p.Position);
            Job soar = to.IsValid ? RM_SoorrakFlightUtil.SoarTo(to) : null;
            if (soar != null && p.jobs != null)
            {
                p.jobs.StartJob(soar, JobCondition.InterruptForced, null, false, true);
                lastDecision = "out of the rock to " + to;
            }
        }

        private void Fall(Pawn p)
        {
            IntVec3 to = RM_SoorrakFlightUtil.NearestStandable(p.Map, p.Position);
            if (!to.IsValid)
            {
                return;
            }
            p.Position = to;
            p.Notify_Teleported(true, false);
            lastDecision = "fell to " + to;
        }

        private static bool Idle(Pawn p, bool awayFromHome)
        {
            Job cur = p.CurJob;
            if (cur == null)
            {
                return true;
            }
            JobDef d = cur.def;
            if (cur.playerForced)
            {
                return false;
            }
            if (d == JobDefOf.Wait_Wander || d == JobDefOf.GotoWander || d == JobDefOf.Wait || d == JobDefOf.Wait_MaintainPosture)
            {
                return true;
            }
            // Away from home it does not lie down or lay where it stands: it goes home for that.
            return awayFromHome && (d == JobDefOf.LayEgg || (d == JobDefOf.LayDown && p.Awake()));
        }

        private void Decide(Pawn p)
        {
            if (p.Dead || p.Downed || p.InMentalState || p.Faction != null || p.jobs == null || p.Drafted)
            {
                return;
            }
            int now = Find.TickManager.TicksGame;
            bool atHome = AtHome(p);
            float food = p.needs?.food?.CurLevelPercentage ?? 1f;
            float rest = p.needs?.rest?.CurLevelPercentage ?? 1f;
            if (atHome)
            {
                leftHomeTick = -1;
                bool hungry = food < Props.goOutBelowFood && rest >= Props.goHomeBelowRest;
                bool outing = !hungry && rest >= Props.outingMinRest && Rand.Chance(Props.outingChance);
                if ((hungry || outing) && Idle(p, false))
                {
                    IntVec3 to = FeedingCell(p);
                    if (to.IsValid)
                    {
                        Job soar = RM_SoorrakFlightUtil.SoarTo(to);
                        if (soar != null)
                        {
                            p.jobs.StartJob(soar, JobCondition.InterruptForced, null, false, true);
                            leftHomeTick = now;
                            lastDecision = (hungry ? "out to feed at " : "out on a circuit to ") + to;
                        }
                    }
                }
                return;
            }
            if (leftHomeTick < 0)
            {
                leftHomeTick = now;
            }
            int out_ = now - leftHomeTick;
            bool eggDue = p.TryGetComp<CompEggLayer>()?.CanLayNow ?? false;
            string why = null;
            if (rest < Props.goHomeBelowRest) why = "tired";
            else if (eggDue) why = "egg due";
            else if (out_ > Props.maxTicksOut && food > 0.5f) why = "long out";
            else if (out_ > Props.minTicksOut && food > Props.goHomeFedAbove && Rand.Chance(Props.goHomeFedChance)) why = "fed";
            if (why == null || !Idle(p, true))
            {
                return;
            }
            Job home_ = RM_SoorrakFlightUtil.SoarTo(home);
            if (home_ != null)
            {
                p.jobs.StartJob(home_, JobCondition.InterruptForced, null, false, true);
                lastDecision = "home (" + why + ")";
            }
        }

        /// <summary>The nearest edible plant or corpse outside the rock, else an open cell a fair way out.</summary>
        private IntVec3 FeedingCell(Pawn p)
        {
            Map map = p.Map;
            float r2 = Props.searchFoodRadius * Props.searchFoodRadius;
            TraverseParms walker = TraverseParms.For(TraverseMode.PassDoors);
            Thing best = null;
            float bestD = float.MaxValue;
            void Consider(List<Thing> things)
            {
                for (int i = 0; i < things.Count; i++)
                {
                    Thing t = things[i];
                    if (!t.Spawned || !t.IngestibleNow || !p.RaceProps.CanEverEat(t))
                    {
                        continue;
                    }
                    float d = (t.Position - home).LengthHorizontalSquared;
                    if (d > r2 || d >= bestD || d < 36f || t.Position.Roofed(map))
                    {
                        continue;
                    }
                    if (!map.reachability.CanReachMapEdge(t.Position, walker))
                    {
                        continue; // food inside the rock or a sealed room
                    }
                    bestD = d;
                    best = t;
                }
            }
            Consider(map.listerThings.ThingsInGroup(ThingRequestGroup.Corpse));
            Consider(map.listerThings.ThingsInGroup(ThingRequestGroup.Plant));
            if (best != null)
            {
                foreach (IntVec3 c in GenAdj.CellsAdjacent8Way(best))
                {
                    if (c.InBounds(map) && c.Standable(map) && !c.Roofed(map))
                    {
                        return c;
                    }
                }
            }
            for (int i = 0; i < 40; i++)
            {
                float ang = Rand.Range(0f, 360f);
                float dist = Props.goOutDist.RandomInRange;
                IntVec3 c = home + (Quaternion.AngleAxis(ang, Vector3.up) * Vector3.forward * dist).ToIntVec3();
                if (c.InBounds(map) && c.Standable(map) && !c.Roofed(map) && map.reachability.CanReachMapEdge(c, walker))
                {
                    return c;
                }
            }
            return IntVec3.Invalid;
        }

        public override string CompInspectStringExtra()
        {
            if (!HasHome || !RM_ScopeAsk.SoorrakNest)
            {
                return null;
            }
            Pawn p = parent as Pawn;
            return p != null && AtHome(p) ? "It sits on its nest." : "It is away from its nest, and keeps turning back toward it.";
        }

        /// <summary>The card (the i button): how far its nest is. The pane says only that it is away.</summary>
        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            Pawn p = parent as Pawn;
            if (!HasHome || !RM_ScopeAsk.SoorrakNest || p == null || !p.Spawned) yield break;
            yield return new StatDrawEntry(StatCategoryDefOf.BasicsPawn, "distance to its nest", Mathf.RoundToInt(p.Position.DistanceTo(home)) + " cells",
                "A soorrak keeps a nest and comes back to it. This is how far it is from that nest now.", 2050);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref home, "rmSoorrakHome", IntVec3.Invalid);
            Scribe_Values.Look(ref homeMapId, "rmSoorrakHomeMap", -1);
            Scribe_Values.Look(ref leftHomeTick, "rmSoorrakLeft", -1);
            Scribe_Values.Look(ref ticksFlown, "rmSoorrakTicksFlown", 0);
            Scribe_Values.Look(ref ticksOnFoot, "rmSoorrakTicksOnFoot", 0);
            Scribe_Values.Look(ref cellsFlown, "rmSoorrakCellsFlown", 0);
            Scribe_Values.Look(ref lastDecision, "rmSoorrakDecision", "none");
        }
    }
}
