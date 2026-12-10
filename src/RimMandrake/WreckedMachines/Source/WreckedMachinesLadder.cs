using System.Collections.Generic;
using System.Reflection;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.WreckedMachines
{
    // ════════════════════════════════════════════════════════════════════
    // THE GRADE LADDER (owner ruling 2026-09-15, ruling 1).
    //
    //   Wrecked      0.001  inert; a dying power source flickers like a faint LED
    //   Kludged      0.2    works, badly, visibly bodged
    //   Refurbished  0.75   the ceiling a player normally reaches
    //   Original     1.0    the unmodified donor machine (never reached by repair;
    //                       a line switched off in Mod Settings builds it again)
    //
    // Nothing equals or exceeds the original (ruling 2). Every ratio is a
    // player-tunable default, applied here to the def from the ORIGINAL def's
    // own number, so the ladder cannot drift from its donor.
    //
    // An ancient machine steps up by repair where it stands (RM_MachineRepair.cs).
    // PlaceWorker_BuildOverLowerGrade below stays for the neighbours' own
    // ladders (built over the old footprint with replaceTags); no def of this
    // mod uses it.
    // ════════════════════════════════════════════════════════════════════
    public enum MachineGrade
    {
        Wrecked = 0,
        Kludged = 1,
        Refurbished = 2,
        Original = 3,
    }

    public class WreckedMachineGrade : DefModExtension
    {
        public MachineGrade grade = MachineGrade.Wrecked;

        // The ladder this def belongs to; equals the shared replaceTag.
        public string line;

        // The donor def every ratio is taken from. Null for the Original rung
        // itself, and for lines whose capability ratio is not applied
        // (factories: no per-class value has been set for them).
        public ThingDef original;

        // Projects a soothing psychic field (ThoughtWorker_SalvagedEmanatorSoothe).
        public bool emanates;

        // Who may lift this machine (rule R_lift; RM_Lift.cs; RM_WreckedMachinesKernel.LiftAllows). As shipped, any pawn. A layer above
        // narrows it by patching these fields: liftByAnyone false and one or more races, xenotypes or pawn kinds named (a name from a
        // mod that may be absent goes on its <li> with MayRequire). A pawn that matches one name may lift the machine by whatever
        // order it has; any other pawn may not, by any order. A narrowing that names nothing narrows nothing.
        public bool liftByAnyone = true;
        public List<ThingDef> liftRaces;
        public List<XenotypeDef> liftXenotypes;
        public List<PawnKindDef> liftPawnKinds;

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors()) yield return e;
            if (!liftByAnyone && (liftRaces?.Count ?? 0) + (liftXenotypes?.Count ?? 0) + (liftPawnKinds?.Count ?? 0) == 0)
                yield return "WreckedMachineGrade (line " + line + "): liftByAnyone is false and no race, xenotype or pawn kind is named; "
                             + "any pawn may still lift it (a narrowing that names nobody narrows nothing)";
        }

        public static float RatioFor(MachineGrade grade)
        {
            return RM_WreckedMachinesKernel.RatioFor((int)grade, WreckedMachinesSettings.Ladder);
        }
    }

    // A Kludged / Refurbished / Original machine is placed only over a lower
    // grade of its own line. Reinstalling an already-built machine (the
    // `thing` argument is set) is always allowed: a relic moved onto a ship is
    // still the same relic.
    public class PlaceWorker_BuildOverLowerGrade : PlaceWorker
    {
        public override AcceptanceReport AllowsPlacing(BuildableDef checkingDef, IntVec3 loc, Rot4 rot, Map map, Thing thingToIgnore = null, Thing thing = null)
        {
            WreckedMachineGrade ext = checkingDef.GetModExtension<WreckedMachineGrade>();
            var lines = new List<string>();
            var grades = new List<int>();
            if (WreckedMachinesSettings.requireLowerGradeUnderneath && thing == null && ext != null && ext.grade != MachineGrade.Wrecked)
            {
                List<Thing> things = loc.GetThingList(map);
                for (int i = 0; i < things.Count; i++)
                {
                    Thing t = things[i];
                    if (t == thingToIgnore || t.Position != loc) continue;
                    ThingDef d = t.def;
                    if (t is Blueprint || t is Frame)
                        d = t.def.entityDefToBuild as ThingDef;
                    WreckedMachineGrade other = d?.GetModExtension<WreckedMachineGrade>();
                    if (other != null)
                    {
                        lines.Add(other.line);
                        grades.Add((int)other.grade);
                    }
                }
            }
            if (RM_WreckedMachinesKernel.AllowsPlacing(WreckedMachinesSettings.requireLowerGradeUnderneath, thing != null, ext != null,
                    ext != null ? (int)ext.grade : 0, ext?.line, lines, grades))
                return true;
            return new AcceptanceReport("Must be built over a lower grade of the same machine, in the same place.");
        }
    }

    // The vanilla emanator's ThoughtWorker reads ThingDefOf.PsychicEmanator
    // only (RimSage, ThoughtWorker_PsychicEmanatorSoothe), so a salvaged
    // emanator needs its own worker. Stage 0 = Kludged, stage 1 = Refurbished;
    // the strongest powered emanator within range wins. Wrecked is inert.
    public class ThoughtWorker_SalvagedEmanatorSoothe : ThoughtWorker
    {
        private const float Radius = 15f;

        private static List<ThingDef> emanatorDefs;

        private static List<ThingDef> EmanatorDefs
        {
            get
            {
                if (emanatorDefs == null)
                {
                    emanatorDefs = new List<ThingDef>();
                    foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
                    {
                        WreckedMachineGrade ext = d.GetModExtension<WreckedMachineGrade>();
                        if (ext != null && ext.emanates && ext.grade != MachineGrade.Wrecked)
                            emanatorDefs.Add(d);
                    }
                }
                return emanatorDefs;
            }
        }

        protected override ThoughtState CurrentStateInternal(Pawn p)
        {
            if (!p.Spawned || !WreckedMachinesSettings.enableSalvagedEmanators)
                return false;
            int best = -1;
            List<ThingDef> defs = EmanatorDefs;
            for (int d = 0; d < defs.Count; d++)
            {
                int stage = RM_WreckedMachinesKernel.EmanatorStage((int)defs[d].GetModExtension<WreckedMachineGrade>().grade, def.stages.Count);
                if (stage <= best) continue;
                List<Thing> list = p.Map.listerThings.ThingsOfDef(defs[d]);
                for (int i = 0; i < list.Count; i++)
                {
                    CompPowerTrader power = list[i].TryGetComp<CompPowerTrader>();
                    if ((power == null || power.PowerOn) && p.Position.InHorDistOf(list[i].Position, Radius))
                    {
                        best = stage;
                        break;
                    }
                }
            }
            return best >= 0 ? ThoughtState.ActiveAtStage(best) : ThoughtState.Inactive;
        }
    }

    // Applies the ratio settings to the ladder defs. Called from
    // WreckedMachinesPatcher.Apply(), so it re-runs whenever settings close.
    public static class LadderPatcher
    {
        private static readonly FieldInfo BasePowerField =
            typeof(CompProperties_Power).GetField("basePowerConsumption", BindingFlags.Instance | BindingFlags.NonPublic);

        private static readonly ThoughtDef SalvagedSoothe =
            DefDatabase<ThoughtDef>.GetNamedSilentFail("RM_WM_SalvagedEmanatorSoothe");

        private static readonly ThoughtDef VanillaSoothe =
            DefDatabase<ThoughtDef>.GetNamedSilentFail("PsychicEmanatorSoothe");

        public static void Apply()
        {
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                WreckedMachineGrade ext = d.GetModExtension<WreckedMachineGrade>();
                if (ext == null || ext.original == null || ext.grade == MachineGrade.Original) continue;
                ScalePowerOutput(d, ext.original, (int)ext.grade, WreckedMachineGrade.RatioFor(ext.grade));
            }

            if (SalvagedSoothe != null && VanillaSoothe != null && VanillaSoothe.stages.Count > 0)
            {
                float baseMood = VanillaSoothe.stages[0].baseMoodEffect;
                if (SalvagedSoothe.stages.Count > 0)
                    SalvagedSoothe.stages[0].baseMoodEffect = RM_WreckedMachinesKernel.EmanatorMood(baseMood, WreckedMachinesSettings.Ladder.kludged);
                if (SalvagedSoothe.stages.Count > 1)
                    SalvagedSoothe.stages[1].baseMoodEffect = RM_WreckedMachinesKernel.EmanatorMood(baseMood, WreckedMachinesSettings.Ladder.refurbished);
            }
        }

        // Only power PRODUCERS scale (a negative basePowerConsumption): a
        // salvaged generator yields its ratio of the original's output. A
        // consumer keeps its own draw, because a bodge is not more efficient.
        private static void ScalePowerOutput(ThingDef def, ThingDef original, int grade, float ratio)
        {
            if (BasePowerField == null) return;
            CompProperties_Power mine = def.GetCompProperties<CompProperties_Power>();
            CompProperties_Power theirs = original.GetCompProperties<CompProperties_Power>();
            if (mine == null || theirs == null) return;
            float originalBase = (float)BasePowerField.GetValue(theirs);
            float? scaled = RM_WreckedMachinesKernel.ScaledPowerOutput(originalBase, grade, ratio);
            if (scaled == null) return;
            BasePowerField.SetValue(mine, scaled.Value);
        }
    }
}
