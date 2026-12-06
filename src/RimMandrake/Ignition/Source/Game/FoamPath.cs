// Firefoam sprayer pathing (bar foam_path_through_fire, Ignition 0.2.0; moved from Pyrelands with its 3 fixes).
// Each tick on a map with fire, an awake undrafted player colonist carrying RM_IgnitionFirefoamSprayer automatically foams
// the first burning cell in its way (own cell, path ahead, or 8-neighbour of either) without interrupting its ordered job.
// Fix 1: switching foamPathEnabled off cancels an auto-started warmup mid-aim while keeping manual/drafted aim intact.
// Fix 2: a sleeping carrier never auto-fires (!p.Awake()).
// Fix 3: RM_IgnitionFirefoamSprayer description states that a shield belt blocks it.
using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        public const string SprayerDefName = "RM_IgnitionFirefoamSprayer";

        private static ThingDef sprayerDef;
        private static bool sprayerDefLooked;

        // Tracks warmups started by automatic foam so switching foamPathEnabled off cancels only auto shots immediately.
        private readonly Dictionary<Pawn, Stance_Warmup> autoFoamWarmups = new Dictionary<Pawn, Stance_Warmup>();
        private readonly List<Pawn> foamStale = new List<Pawn>();
        private readonly List<IntVec3> foamAhead = new List<IntVec3>();
        private readonly List<int> foamAheadX = new List<int>();
        private readonly List<int> foamAheadZ = new List<int>();

        internal static ThingDef SprayerDef
        {
            get
            {
                if (!sprayerDefLooked)
                {
                    sprayerDef = DefDatabase<ThingDef>.GetNamedSilentFail(SprayerDefName);
                    sprayerDefLooked = true;
                }
                return sprayerDef;
            }
        }

        internal static Verb SprayerVerb(Pawn p)
        {
            if (p?.equipment?.Primary == null || SprayerDef == null || p.equipment.Primary.def != SprayerDef) return null;
            return p.equipment.PrimaryEq?.PrimaryVerb;
        }

        /// <summary>True while the pawn is aiming the firefoam sprayer (Stance_Warmup on its verb).
        /// Fire sense leaves such a pawn alone so a step-away job does not cancel the foam shot.</summary>
        public static bool AimingSprayer(Pawn p)
        {
            Verb v = SprayerVerb(p);
            return v != null && p.stances?.curStance is Stance_Warmup w && w.verb == v;
        }

        private void TickFoamPath(int t)
        {
            if (SprayerDef == null) return;
            bool enabled = RM_IgnitionSettings.foamPathEnabled;

            // Fix 1: cancel any auto-started warmup on the very next tick when automatic foam is switched off,
            // and prune any pawn that finished aiming, died, despawned, or changed faction.
            if (autoFoamWarmups.Count > 0)
            {
                foamStale.Clear();
                foreach (KeyValuePair<Pawn, Stance_Warmup> kv in autoFoamWarmups)
                {
                    Pawn p = kv.Key;
                    Stance_Warmup tracked = kv.Value;
                    if (p == null || p.Destroyed || !p.Spawned || p.Map != map || p.Faction != Faction.OfPlayer)
                    {
                        foamStale.Add(p);
                        continue;
                    }
                    bool warming = p.stances?.curStance == tracked;
                    if (!warming)
                    {
                        foamStale.Add(p);
                        continue;
                    }
                    if (RM_FoamPathKernel.ShouldCancelAutoWarmup(enabled, true, p.Drafted, warming))
                    {
                        p.stances.CancelBusyStanceSoft();
                        foamStale.Add(p);
                    }
                }
                for (int i = 0; i < foamStale.Count; i++) autoFoamWarmups.Remove(foamStale[i]);
            }

            if (!enabled) return;
            if (map.listerThings.ThingsOfDef(ThingDefOf.Fire).Count == 0) return;

            List<Pawn> pawns = map.mapPawns.SpawnedPawnsInFaction(Faction.OfPlayer);
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p.equipment?.Primary?.def == SprayerDef) TryAutoFoam(p, enabled);
            }
        }

        private void TryAutoFoam(Pawn p, bool enabled)
        {
            Verb verb = SprayerVerb(p);
            bool sleeping = !p.Awake();
            RM_FoamGate gate = RM_FoamPathKernel.Gate(
                enabled,
                verb != null,
                p.RaceProps.Humanlike && p.Faction == Faction.OfPlayer,
                p.Drafted,
                sleeping,
                p.Downed || p.InMentalState || p.IsBurning(),
                !(p.stances?.curStance is Stance_Mobile),
                verb != null && verb.Available() && verb.state != VerbState.Bursting);
            if (gate != RM_FoamGate.Foam) return;

            foamAhead.Clear();
            foamAheadX.Clear();
            foamAheadZ.Clear();
            Pawn_PathFollower pather = p.pather;
            if (pather != null && pather.Moving)
            {
                if (pather.nextCell.IsValid && pather.nextCell != p.Position) foamAhead.Add(pather.nextCell);
                if (pather.curPath != null && pather.curPath.Found && !pather.curPath.Finished)
                {
                    var peek = pather.curPath.PeekNextCells(RM_FoamPathKernel.LookAheadCells, 0);
                    foamAhead.AddRange(peek);
                }
            }
            for (int i = 0; i < foamAhead.Count; i++)
            {
                foamAheadX.Add(foamAhead[i].x);
                foamAheadZ.Add(foamAhead[i].z);
            }
            Map m = map;
            bool Burning(int x, int z)
            {
                var c = new IntVec3(x, 0, z);
                return c.InBounds(m) && c.ContainsStaticFire(m);
            }
            bool CanHit(int x, int z) => verb.CanHitTarget(new LocalTargetInfo(new IntVec3(x, 0, z)));
            if (!RM_FoamPathKernel.PickTarget(p.Position.x, p.Position.z, foamAheadX, foamAheadZ, Burning, CanHit, out int tx, out int tz))
                return;

            var target = new IntVec3(tx, 0, tz);
            if (verb.TryStartCastOn(new LocalTargetInfo(target), surpriseAttack: false, canHitNonTargetPawns: false))
            {
                foamCastsStarted++;
                if (p.stances?.curStance is Stance_Warmup warmup && warmup.verb == verb)
                    autoFoamWarmups[p] = warmup;
            }
        }
    }
}
