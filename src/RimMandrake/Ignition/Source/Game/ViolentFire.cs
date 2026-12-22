// A violent fuel fire (0.1.5): the game side of RM_ViolentFireKernel. The contract is CompProperties_RM_IgnitionViolentFlame:
// a mod whose burning fuel is drawn by its own flame thing (FlowWorks's burning chemfuel) puts it on that ThingDef (a patch
// in its own Patches/, guarded by Ignition being loaded). Ignition then reads each spawned flame of that def, and each vanilla
// fire on the ground it soaked (RM_ViolentFireKernel.SoakTicks), as a violent fire cell.
using System;
using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    /// <summary>Ignition's contract for a violent fuel fire, put on the flame ThingDef (a ThingWithComps) by the mod that owns
    /// the fuel. heat: the cell's heat in units of RM_ViolentFireKernel.ViolentHeat (1 = twice a full wood fire); violence:
    /// how fiercely its tongues leap (1 = chemfuel).</summary>
    public class CompProperties_RM_IgnitionViolentFlame : CompProperties
    {
        public float heat = 1f;
        public float violence = 1f;
        /// <summary>The kind of fire it is (0.2.0: chemfuel unless its mod says Oil, Gas or Strange).</summary>
        public RM_FireKind kind = RM_FireKind.Chemfuel;

        public RM_FireKind Kind => kind == RM_FireKind.None ? RM_FireKind.Chemfuel : kind;

        public CompProperties_RM_IgnitionViolentFlame()
        {
            compClass = typeof(CompRM_IgnitionViolentFlame);
        }
    }

    /// <summary>Tells Ignition the moment a violent flame appears: its own flame may burn down within the second, and the
    /// fires it lights keep burning on the soaked ground round it.</summary>
    public class CompRM_IgnitionViolentFlame : ThingComp
    {
        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            var m = parent.Map?.GetComponent<RM_IgnitionMapComponent>();
            if (m == null) return;
            var p = (CompProperties_RM_IgnitionViolentFlame)props;
            m.NoteViolentFlame(parent.Position, p);
            // it stands in the map's grid of kinds, so a pool of such flames is drawn as a few great ones (0.2.0)
            m.NoteFlame(parent.Position, p.Kind, true);
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish) =>
            map?.GetComponent<RM_IgnitionMapComponent>()?.NoteFlame(parent.Position, RM_FireKind.None, false);
    }

    /// <summary>Ground a violent flame burned on: when, how hot, how fierce, which fuel.</summary>
    public readonly struct ViolentSoak
    {
        public readonly int Tick;
        public readonly float Heat, Violence;
        public readonly RM_FireKind Kind;

        public ViolentSoak(int tick, float heat, float violence, RM_FireKind kind) { Tick = tick; Heat = heat; Violence = violence; Kind = kind; }
    }

    public partial class RM_IgnitionMapComponent
    {
        private static List<KeyValuePair<ThingDef, CompProperties_RM_IgnitionViolentFlame>> violentDefs;
        /// <summary>Soaked cells: index -> when and what fuel. Saved (ExposeKinds): the fire the fuel lit keeps its kind.</summary>
        private readonly Dictionary<int, ViolentSoak> violentSoak = new Dictionary<int, ViolentSoak>();
        /// <summary>The violent fire cells as of the last heat step (or a flame noted since), with their violence.</summary>
        private readonly List<(int x, int z)> violentCells = new List<(int x, int z)>();
        private readonly List<float> violentViolence = new List<float>();
        private readonly HashSet<int> violentSeen = new HashSet<int>();
        private float violentScale = 1f;
        /// <summary>Counters a live check reads (RM_IgnitionViolentFireProof): cells at the last step, flames noted, tongues drawn.</summary>
        public int ViolentCellsLast, ViolentFlamesNoted, ViolentFiresOnSoak;
        public static int ViolentTonguesDrawn;
        private System.Random violentRng;

        private static List<KeyValuePair<ThingDef, CompProperties_RM_IgnitionViolentFlame>> ViolentDefs()
        {
            if (violentDefs != null) return violentDefs;
            violentDefs = new List<KeyValuePair<ThingDef, CompProperties_RM_IgnitionViolentFlame>>();
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                var cp = d.GetCompProperties<CompProperties_RM_IgnitionViolentFlame>();
                if (cp != null) violentDefs.Add(new KeyValuePair<ThingDef, CompProperties_RM_IgnitionViolentFlame>(d, cp));
            }
            return violentDefs;
        }

        public void NoteViolentFlame(IntVec3 c, CompProperties_RM_IgnitionViolentFlame p)
        {
            if (!RM_IgnitionSettings.violentFuelFireEnabled || p == null || !c.InBounds(map)) return;
            int now = Find.TickManager.TicksGame;
            ViolentFlamesNoted++;
            for (int k = 0; k < 9; k++)
            {
                IntVec3 n = k == 8 ? c : c + GenAdj.AdjacentCells[k];
                if (n.InBounds(map)) violentSoak[Idx(n)] = new ViolentSoak(now, p.heat, p.violence, p.Kind);
            }
            int i = Idx(c);
            if (violentSeen.Add(i))
            {
                violentCells.Add((c.x, c.z));     // drawn at once: its own flame may be gone before the next heat step
                violentViolence.Add(p.violence);
            }
        }

        private void AddViolent(IntVec3 c, float heat, float violence)
        {
            int i = Idx(c);
            PutHeat(c, RM_ViolentFireKernel.CellHeat(violentScale * heat));
            if (violentSeen.Add(i))
            {
                violentCells.Add((c.x, c.z));
                violentViolence.Add(violence);
            }
        }

        /// <summary>Called from WriteSourceHeat: each violent flame, and each vanilla fire on soaked ground, is a heat source
        /// at twice a full wood fire and a violent cell for the look and the radiant heat.</summary>
        private void WriteViolentHeat()
        {
            violentCells.Clear();
            violentViolence.Clear();
            violentSeen.Clear();
            ViolentCellsLast = 0;
            ViolentFiresOnSoak = 0;
            violentScale = Math.Max(0f, RM_IgnitionSettings.violentFireHeatScale);
            if (!RM_IgnitionSettings.violentFuelFireEnabled)
            {
                violentSoak.Clear();
                return;
            }
            int now = Find.TickManager.TicksGame;
            foreach (KeyValuePair<ThingDef, CompProperties_RM_IgnitionViolentFlame> kv in ViolentDefs())
            {
                List<Thing> flames = map.listerThings.ThingsOfDef(kv.Key);
                for (int k = 0; k < flames.Count; k++)
                    if (flames[k].Spawned) AddViolent(flames[k].Position, kv.Value.heat, kv.Value.violence);
            }
            if (violentSoak.Count > 0)
            {
                List<int> dry = null;
                foreach (KeyValuePair<int, ViolentSoak> kv in violentSoak)
                    if (!RM_ViolentFireKernel.Soaked(kv.Value.Tick, now)) (dry ?? (dry = new List<int>())).Add(kv.Key);
                if (dry != null) foreach (int i in dry) violentSoak.Remove(i);
            }
            if (violentSoak.Count > 0 || ChemfuelFires > 0)
            {
                List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
                bool kinds = RM_IgnitionSettings.fireKindsBehaviourEnabled;
                for (int k = 0; k < fires.Count; k++)
                {
                    var f = (Fire)fires[k];
                    if (!f.Spawned || f.parent != null) continue;
                    if (violentSoak.TryGetValue(Idx(f.Position), out ViolentSoak soak))
                    {
                        AddViolent(f.Position, soak.Heat, soak.Violence);
                        ViolentFiresOnSoak++;
                    }
                    // 0.2.0: every chemfuel fire is a violent one, whoever lit it
                    else if (kinds && CompRM_IgnitionFireKind.KindOf(f) == RM_FireKind.Chemfuel)
                        AddViolent(f.Position, Mathf.Clamp(f.fireSize / 1.2f, 0.3f, 1f), 1f);
                }
            }
            ViolentCellsLast = violentCells.Count;
        }

        /// <summary>The radiant heat of the violent fires at a cell, 0..1 (RM_CompHeatExposure adds it to the walls').</summary>
        public float ViolentRadiantAt(IntVec3 c)
        {
            if (violentCells.Count == 0 || !RM_IgnitionSettings.violentFuelFireEnabled) return 0f;
            return (float)RM_ViolentFireKernel.RadiantAt(violentCells, c.x, c.z, violentScale);
        }

        private static FleckDef tongueFleck, glowFleck;

        /// <summary>The look: every TongueStepTicks, leaping twisting tongues of flame with glow pulses and dark rolling smoke
        /// over the violent cells in view (a bounded sample of a huge blaze).</summary>
        private void TickViolentLook(int t)
        {
            if (t % RM_ViolentFireKernel.TongueStepTicks != 0 || violentCells.Count == 0 || !RM_IgnitionSettings.violentFuelFireEnabled) return;
            if (Find.CurrentMap != map) return;
            // tongues: Biotech's animated flame, drawn transparent (an additive glow tongue piled into a white blob, seen live
            // 2026-12-21); the rare glow pulse is the additive spew flame
            tongueFleck = DefDatabase<FleckDef>.GetNamedSilentFail(RM_IgnitionSettings.fireKindsLookEnabled ? "RM_IgnitionChemTongue" : "FireAnimated") ?? FleckDefOf.FireGlow;
            if (glowFleck == null) glowFleck = DefDatabase<FleckDef>.GetNamedSilentFail("FireSpew_A") ?? FleckDefOf.FireGlow;
            if (violentRng == null) violentRng = new System.Random(map.uniqueID * 7919 + 17);
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(2);
            int stride = RM_ViolentFireKernel.Stride(violentCells.Count);
            for (int i = violentRng.Next(stride); i < violentCells.Count; i += stride)
            {
                var c = new IntVec3(violentCells[i].x, 0, violentCells[i].z);
                if (!view.Contains(c)) continue;
                // the tongues leap from the great flames of a pool, not from each of its cells (0.2.0)
                bool great = RM_IgnitionSettings.fireKindsLookEnabled;
                if (great && !LeadsPool(c)) continue;
                Vector3 root = c.ToVector3Shifted();
                foreach (FlameTongue f in RM_ViolentFireKernel.Tongues(violentViolence[i], violentRng))
                {
                    Vector3 at = root + new Vector3((float)f.OffsetX, 0f, (float)f.OffsetZ);
                    FleckCreationData d = FleckMaker.GetDataStatic(great ? at + new Vector3(0f, 0f, 0.7f) : at, map, tongueFleck, (float)f.Scale * (great ? 0.75f : 1f));
                    d.velocityAngle = (float)f.AngleDeg;
                    d.velocitySpeed = (float)f.Speed;
                    d.rotationRate = (float)f.RotationRateDeg;
                    map.flecks.CreateFleck(d);
                    ViolentTonguesDrawn++;
                    if (f.Glow && !great)
                    {
                        FleckCreationData gd = FleckMaker.GetDataStatic(at, map, glowFleck, 0.8f + 0.4f * (float)f.Scale);
                        gd.velocityAngle = (float)f.AngleDeg;
                        gd.velocitySpeed = (float)f.Speed * 1.3f;
                        map.flecks.CreateFleck(gd);
                    }
                    if (f.Roil && FleckDefOf.Smoke != null)
                    {
                        FleckCreationData s = FleckMaker.GetDataStatic(at + new Vector3(0f, 0f, 0.7f), map, FleckDefOf.Smoke, 1.4f + (float)f.Scale * 0.9f);
                        s.velocityAngle = (float)f.AngleDeg * 0.5f;
                        s.velocitySpeed = 0.6f + (float)f.Speed * 0.4f;
                        s.rotationRate = (float)f.RotationRateDeg;          // the smoke rolls as it rises
                        s.instanceColor = new Color(0.1f, 0.08f, 0.07f, 0.75f);
                        map.flecks.CreateFleck(s);
                    }
                }
            }
        }
    }

    /// <summary>Proof read (bridge static_call): "VIOLENT cells=N tongues=T enabled=b scale=s radiantAt(x,z)=r".</summary>
    public static class RM_IgnitionViolentFireProof
    {
        public static string Read(string arg)
        {
            Map map = Find.CurrentMap;
            var m = map?.GetComponent<RM_IgnitionMapComponent>();
            if (m == null) return "NONE no map";
            string r = "";
            string[] a = (arg ?? "").Split(',');
            if (a.Length == 2 && int.TryParse(a[0].Trim(), out int x) && int.TryParse(a[1].Trim(), out int z))
                r = " radiantAt(" + x + "," + z + ")=" + m.ViolentRadiantAt(new IntVec3(x, 0, z)).ToString("0.###", System.Globalization.CultureInfo.InvariantCulture);
            return "VIOLENT cells=" + m.ViolentCellsLast + " noted=" + m.ViolentFlamesNoted + " firesOnSoak=" + m.ViolentFiresOnSoak
                + " tongues=" + RM_IgnitionMapComponent.ViolentTonguesDrawn
                + " enabled=" + RM_IgnitionSettings.violentFuelFireEnabled + " scale=" + RM_IgnitionSettings.violentFireHeatScale + r;
        }
    }
}
