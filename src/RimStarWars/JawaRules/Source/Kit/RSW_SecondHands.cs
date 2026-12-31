using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.StarWars.JawaRules
{
    /// <summary>What is too big for a small body, and who may be its second pair of hands. The rule reads the size of the body and the mass of the
    /// thing; it names no people. Every number is a first number for the later normalization (concept/SECOND_HANDS.md).</summary>
    public static class RSW_TooBig
    {
        public const float SmallBody = 0.8f, GunPerSize = 5f, HeavyPerSize = 12f;
        public const float AimAlone = 1.4f, AimHeavyAlone = 2f, ShellSpeed = 0.85f, HeavySpeed = 0.70f;

        /// <summary>The contract for other mods: a pawn that answers true here may steady a gun or carry with a Jawa although it is no colonist
        /// of the player (a droid that trusts, a droid that is posted). Droidworks declares its droids here.</summary>
        public static readonly List<Func<Pawn, Pawn, bool>> MayHelp = new List<Func<Pawn, Pawn, bool>>();

        public static bool Small(Pawn p) => p != null && p.RaceProps.Humanlike && p.BodySize <= SmallBody;

        /// <summary>0 fits, 1 a long gun that is too big, 2 a heavy weapon.</summary>
        public static int Gun(Pawn p)
        {
            ThingWithComps w = p?.equipment?.Primary;
            if (w == null || !w.def.IsRangedWeapon || !Small(p) || !RSW_JawaRulesSettings.tooBigEnabled) return 0;
            float m = w.def.GetStatValueAbstract(StatDefOf.Mass, w.Stuff);
            return m > HeavyPerSize * p.BodySize ? 2 : m > GunPerSize * p.BodySize ? 1 : 0;
        }

        public static bool CanBeSecond(Pawn lead, Pawn s)
        {
            if (s == null || s == lead || s.Dead || s.Downed || !s.Spawned || s.Map != lead.Map || !s.Awake() || s.InMentalState) return false;
            if (s.IsColonistPlayerControlled && s.RaceProps.Humanlike && s.RaceProps.IsFlesh) return true;   // a droid is asked through MayHelp
            for (int i = 0; i < MayHelp.Count; i++) if (MayHelp[i](lead, s)) return true;
            return false;
        }

        /// <summary>His second stands at his shoulder now.</summary>
        public static Pawn Steadier(Pawn lead)
        {
            Pawn s = JawaKitMemory.Instance?.SecondOf(lead);
            return s != null && CanBeSecond(lead, s) && s.Position.AdjacentTo8WayOrInside(lead.Position) && !s.pather.Moving ? s : null;
        }
    }

    public class StatPart_RSW_TooBig : StatPart
    {
        public bool speed;      // true: worn hard armour slows; false: a gun without a second is aimed longer

        private float Factor(StatRequest req, out string why)
        {
            why = null;
            if (!(req.Thing is Pawn p) || !RSW_TooBig.Small(p) || !RSW_JawaRulesSettings.tooBigEnabled) return 1f;
            if (speed)
            {
                float f = 1f;
                if (p.apparel != null)
                    foreach (Apparel a in p.apparel.WornApparel)
                    {
                        if (JawaKit.KindOf(a.def) != JawaGear.Armour) continue;
                        string g = JawaKit.ArmourGrade(a);
                        f = Mathf.Min(f, g == "Heavy" ? RSW_TooBig.HeavySpeed : g == "Shell" ? RSW_TooBig.ShellSpeed : 1f);
                    }
                if (f < 1f) why = "RSW_TooBig_Armour";
                return f;
            }
            int gun = RSW_TooBig.Gun(p);
            if (gun == 0 || RSW_TooBig.Steadier(p) != null) return 1f;
            why = gun == 2 ? "RSW_TooBig_HeavyGun" : "RSW_TooBig_Gun";
            return gun == 2 ? RSW_TooBig.AimHeavyAlone : RSW_TooBig.AimAlone;
        }

        /// <summary>The one he carries with, if this is a lead with the load in his hands: the two walk at the slower one's speed, less a fifth.</summary>
        private Pawn CarriesWith(StatRequest req)
        {
            if (!speed || RSW_Loads.pairs.Count == 0 || !(req.Thing is Pawn p)) return null;
            RSW_LoadPair e = RSW_Loads.Of(p);
            return e != null && e.lead == p && e.Together ? e.second : null;
        }

        [ThreadStatic] private static bool asked;      // the lead's pace asks for the helper's own speed: that one is answered plainly
        private bool Follows(StatRequest req, out Pawn lead)
        {
            lead = null;
            if (!speed || asked || RSW_Loads.pairs.Count == 0 || !(req.Thing is Pawn p)) return false;
            RSW_LoadPair e = RSW_Loads.Of(p);
            if (e == null || e.second != p || !e.Together) return false;
            lead = e.lead;
            return true;
        }

        public override void TransformValue(StatRequest req, ref float val)
        {
            val *= Factor(req, out _);
            Pawn s = CarriesWith(req);
            if (s != null) { asked = true; try { val = Mathf.Min(val, s.GetStatValue(StatDefOf.MoveSpeed)) * RSW_Loads.PairSpeed; } finally { asked = false; } }
            else if (Follows(req, out Pawn lead))
            {
                // he keeps two squares from the lead, for a dead machine is that long: the same pace, faster or slower until the distance is right, whether he walks behind or ahead
                Pawn me = (Pawn)req.Thing;
                float pace = lead.GetStatValue(StatDefOf.MoveSpeed), gap = (RSW_Loads.At(lead) - me.Position.ToVector3()).magnitude;     // the game asks as he begins a step: he is where he stands
                IntVec3 to = lead.pather.Moving ? lead.pather.Destination.Cell : lead.Position;
                bool ahead = me.Position.DistanceToSquared(to) < lead.Position.DistanceToSquared(to);
                float change = gap > 2.15f ? 1.25f : gap < 1.75f ? 0.7f : 1f;
                val = Mathf.Min(val, pace * (ahead ? 2f - change : change));
            }
            else if (speed && req.Thing is Pawn d && RSW_Loads.Dragged(d) != null) val *= RSW_Loads.DragSpeed;
        }
        public override string ExplanationPart(StatRequest req)
        {
            float f = Factor(req, out string why);
            string line = why == null ? null : (string)(why.Translate() + ": x" + f.ToStringPercent());
            Pawn s = CarriesWith(req);
            Thing drags = s == null && speed && req.Thing is Pawn d ? RSW_Loads.Dragged(d) : null;
            if (s == null && drags == null) return line;
            string with = drags != null ? "RSW_Load_Drag".Translate(drags.LabelShort) + ": x" + RSW_Loads.DragSpeed.ToStringPercent() : "RSW_Load_Speed".Translate(s.LabelShort) + ": x" + RSW_Loads.PairSpeed.ToStringPercent();
            return line == null ? with : line + "\n" + with;
        }
    }

    /// <summary>Alone with a long gun that is too big, he is thrown back a step when the burst ends, also when it ends early. A heavy weapon is
    /// set down before it fires (the long aim), so it throws nobody.</summary>
    public static class Patch_ThrownBack
    {
        public static void Postfix(Verb __instance, int ___burstShotsLeft, int ___lastShotTick)
        {
            if (___burstShotsLeft > 0 || !(__instance.caster is Pawn p) || !p.Spawned || __instance.IsMeleeAttack) return;
            if (___lastShotTick < Find.TickManager.TicksGame - __instance.verbProps.ticksBetweenBurstShots - 1) return;   // nothing left the barrel
            if (__instance.EquipmentSource == null || __instance.EquipmentSource != p.equipment?.Primary) return;
            if (RSW_TooBig.Gun(p) != 1 || RSW_TooBig.Steadier(p) != null) return;
            Vector3 away = (p.Position - __instance.CurrentTarget.Cell).ToVector3();
            if (away.sqrMagnitude < 0.5f) return;
            away.Normalize();
            IntVec3 step = new IntVec3(Mathf.RoundToInt(away.x), 0, Mathf.RoundToInt(away.z)), at = p.Position;
            at += step;
            // never through the corner of a wall: with one side shut he slides along the open one, with both shut he stays
            if (step.x != 0 && step.z != 0)
            {
                bool openX = Open(p.Position + new IntVec3(step.x, 0, 0), p.Map), openZ = Open(p.Position + new IntVec3(0, 0, step.z), p.Map);
                if (!openX && !openZ) return;
                if (!openX) at.x = p.Position.x;
                if (!openZ) at.z = p.Position.z;
            }
            if (!Open(at, p.Map) || !at.Standable(p.Map) || at.GetFirstPawn(p.Map) != null) return;
            FleckMaker.ThrowDustPuff(p.DrawPos, p.Map, 0.8f);
            p.Position = at;
            p.Notify_Teleported(false);        // he keeps his aim; only his feet moved
        }

        private static bool Open(IntVec3 c, Map map) => c.InBounds(map) && c.Walkable(map) && c.GetDoor(map) == null;
    }

    /// <summary>The second follows the lead, stands at his shoulder and does not shoot.</summary>
    public class JobDriver_RSW_BeSecond : JobDriver
    {
        private Pawn Lead => (Pawn)job.targetA.Thing;
        public override bool TryMakePreToilReservations(bool errorOnFailed) => true;
        public override string GetReport() => "RSW_Second_Report".Translate(Lead.LabelShort);

        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDespawnedOrNull(TargetIndex.A);
            AddFailCondition(() => JawaKitMemory.Instance?.SecondOf(Lead) != pawn || Lead.Dead || Lead.Downed);
            Toil walk = Beside(pawn, () => Lead);
            Action beside = walk.tickAction;
            walk.tickAction = () =>
            {
                if (Lead.pather.Moving) { beside(); return; }
                bool near = pawn.Position.AdjacentTo8WayOrInside(Lead.Position) && pawn.Position != Lead.Position;
                if (pawn.pather.Moving && spot.IsValid && pawn.pather.Destination.Cell == spot && spot.AdjacentTo8WayOrInside(Lead.Position)) { walk.handlingFacing = false; return; }
                if (pawn.IsHashIntervalTick(15) && (!near || InFront(pawn.Position)) && BestSpot(out spot))
                {
                    walk.handlingFacing = false;
                    pawn.pather.StartPath(spot, PathEndMode.OnCell);
                    return;
                }
                beside();
            };
            yield return walk;
        }

        private IntVec3 spot = IntVec3.Invalid;

        /// <summary>Where the gun points: at the target of now, else of the last shot, else where he looks.</summary>
        private Vector3 Aim()
        {
            LocalTargetInfo t = Lead.TargetCurrentlyAimingAt;
            if (!t.IsValid && Find.TickManager.TicksGame - Lead.mindState.lastAttackTargetTick < 2500) t = Lead.mindState.lastAttackedTarget;
            Vector3 d = t.IsValid ? (t.Cell - Lead.Position).ToVector3() : Vector3.zero;
            return d.sqrMagnitude > 0.5f ? d.normalized : Lead.Rotation.FacingCell.ToVector3();
        }

        private bool InFront(IntVec3 c) => Vector3.Dot((c - Lead.Position).ToVector3().normalized, Aim()) > 0.35f;

        /// <summary>The free square at the shooter's shoulder, behind the gun and never before its muzzle.</summary>
        private bool BestSpot(out IntVec3 best)
        {
            best = IntVec3.Invalid;
            float least = float.MaxValue;
            Vector3 aim = Aim();
            for (int i = 0; i < 8; i++)
            {
                IntVec3 c = Lead.Position + GenAdj.AdjacentCells[i];
                if (!c.InBounds(Map) || !c.Standable(Map) || c.GetDoor(Map) != null || c.IsForbidden(pawn)) continue;
                Pawn there = c.GetFirstPawn(Map);
                if (there != null && there != pawn) continue;
                float dot = Vector3.Dot((c - Lead.Position).ToVector3().normalized, aim);
                if (dot > 0.35f || !c.InHorDistOf(pawn.Position, 60f) || !GenSight.LineOfSight(c, Lead.Position, Map) || !pawn.CanReach(c, PathEndMode.OnCell, Danger.Deadly)) continue;
                float score = 0.5f * (dot + 1f) + 0.3f * c.DistanceTo(Lead.Position) + 0.02f * c.DistanceTo(pawn.Position);     // straight behind him and close, where hands reach
                if (score < least) { least = score; best = c; }
            }
            return best.IsValid && best != pawn.Position;
        }

        /// <summary>Stands at his shoulder and walks when he walks.</summary>
        public static Toil Beside(Pawn pawn, Func<Pawn> lead)
        {
            Toil stay = ToilMaker.MakeToil("RSW_BeSecond");
            stay.defaultCompleteMode = ToilCompleteMode.Never;
            stay.tickAction = () =>
            {
                stay.handlingFacing = !pawn.pather.Moving;
                if (pawn.Position.AdjacentTo8WayOrInside(lead().Position) && pawn.Position != lead().Position)
                {
                    if (pawn.pather.Moving && !lead().pather.Moving) pawn.pather.StopDead();
                    if (!pawn.pather.Moving) pawn.Rotation = lead().Rotation;
                    return;
                }
                if (pawn.IsHashIntervalTick(15) && (!pawn.pather.Moving || pawn.pather.Destination.Cell != lead().Position)) pawn.pather.StartPath(lead(), PathEndMode.Touch);
            };
            return stay;
        }
    }

    /// <summary>The buttons on a drafted small person who holds a gun that is too big.</summary>
    public static class Patch_SecondGizmo
    {
        public static IEnumerable<Gizmo> Postfix(IEnumerable<Gizmo> __result, Pawn __instance)
        {
            foreach (Gizmo g in __result) yield return g;
            Pawn lead = __instance;
            if (lead.Drafted && lead.IsColonistPlayerControlled && lead.apparel != null && JawaKit.Wears(lead, JawaGear.Rack))
            {
                Apparel rack = lead.apparel.WornApparel.Find(a => JawaKit.KindOf(a.def) == JawaGear.Rack);
                yield return new Command_Action
                {
                    defaultLabel = "RSW_Rack_Drop".Translate(), defaultDesc = "RSW_Rack_DropDesc".Translate(), icon = rack.def.uiIcon,
                    action = () => lead.apparel.TryDrop(rack, out _, lead.PositionHeld, false),
                };
            }
            if (!lead.Drafted || !lead.IsColonistPlayerControlled || RSW_TooBig.Gun(lead) == 0) yield break;
            Pawn now = JawaKitMemory.Instance?.SecondOf(lead);
            if (now != null)
            {
                yield return new Command_Action
                {
                    defaultLabel = "RSW_Second_Release".Translate(now.LabelShort), defaultDesc = "RSW_Second_ReleaseDesc".Translate(),
                    icon = ContentFinder<Texture2D>.Get("RSW_JawaKit/Item/Second", false) ?? BaseContent.BadTex, action = () => JawaKitMemory.Instance.Pair(lead, null),
                };
                yield break;
            }
            yield return new Command_Action
            {
                groupable = false,
                defaultLabel = "RSW_Second_Call".Translate(), defaultDesc = "RSW_Second_CallDesc".Translate(),
                icon = ContentFinder<Texture2D>.Get("RSW_JawaKit/Item/Second", false) ?? BaseContent.BadTex,
                action = () => Find.Targeter.BeginTargeting(new TargetingParameters { canTargetPawns = true, canTargetBuildings = false, validator = t => t.Thing is Pawn s && RSW_TooBig.CanBeSecond(lead, s) && s.CanReach(lead, PathEndMode.Touch, Danger.Deadly) },
                    t => JawaKitMemory.Instance.Pair(lead, t.Pawn)),
            };
        }
    }

    /// <summary>Each of a pair says who the other is; one who is alone with a gun that is too big says that it needs a second.</summary>
    public static class Patch_SecondLine
    {
        public static void Postfix(Pawn __instance, ref string __result)
        {
            RSW_LoadPair e = RSW_Loads.pairs.Count == 0 ? null : RSW_Loads.Of(__instance);
            Thing drags = RSW_Loads.Dragged(__instance);
            if (drags != null)
            {
                string alone = "RSW_Load_Drag".Translate(drags.LabelShort);
                __result = __result.NullOrEmpty() ? alone : __result.TrimEnd() + "\n" + alone;
            }
            if (e != null && e.lead == __instance && e.second != null && (e.Carrying || __instance.CurJob?.targetA.Thing == e.thing))
            {
                string who = (e.Together ? "RSW_Load_Lead" : "RSW_Load_Coming").Translate(e.second.LabelShort);
                __result = __result.NullOrEmpty() ? who : __result.TrimEnd() + "\n" + who;
            }
            if (!__instance.Drafted) return;
            int gun = RSW_TooBig.Gun(__instance);
            if (gun == 0) return;
            Pawn s = JawaKitMemory.Instance?.SecondOf(__instance);
            string line = s == null ? (gun == 2 ? "RSW_Second_NeedHeavy" : "RSW_Second_Need").Translate()
                : RSW_TooBig.Steadier(__instance) != null ? "RSW_Second_With".Translate(s.LabelShort) : "RSW_Second_Coming".Translate(s.LabelShort);
            __result = __result.NullOrEmpty() ? line : __result.TrimEnd() + "\n" + line;
        }
    }
}
