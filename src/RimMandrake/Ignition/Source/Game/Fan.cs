// Gas drift and fans (bar fan): a powered RM_GasFan is a Fan local wind source along its facing (RM_WindKernel), and native
// gas (BlindSmoke, ToxGas, RotStink, DeadlifeDust, each kept apart) drifts with the local vector by RM_GasDriftRule, only
// into cells gas can enter. Off (gasDriftAndFansEnabled): no push and no drift; vanilla gas behaves as vanilla.
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        public const int GasDriftStepTicks = 60;
        private static readonly int[] GasShift = { 0, 8, 16, 24 };

        private void TickGasDrift(int t)
        {
            if (t % GasDriftStepTicks != 0 || !S.GasDriftAndFansEnabled || gasCells.Count == 0) return;
            GasGrid grid = map.gasGrid;
            if (grid == null) return;
            var cells = new List<int>(gasCells);
            for (int k = 0; k < 4; k++)
            {
                int shift = GasShift[k];
                var have = new List<int>();
                foreach (int i in cells) if (((grid.GetDirect(i) >> shift) & 0xFF) > 0) have.Add(i);
                if (have.Count == 0) continue;
                Dictionary<int, int> next = RM_GasDriftRule.Step(have,
                    i => (int)((grid.GetDirect(i) >> shift) & 0xFF),
                    i => new Vec2(cellWindX[i], cellWindZ[i]),
                    i => grid.GasCanMoveTo(CellOf(i)),
                    Width, Height, GasDriftStepTicks / 60.0);
                foreach (KeyValuePair<int, int> kv in next)
                {
                    uint packed = grid.GetDirect(kv.Key);
                    packed = (packed & ~(0xFFu << shift)) | ((uint)System.Math.Max(0, System.Math.Min(255, kv.Value)) << shift);
                    grid.SetDirect(kv.Key, packed);
                }
            }
        }
    }

    public partial class RM_CompGasFan
    {
        private CompProperties_GasFan FanProps => (CompProperties_GasFan)props;
        private string SourceId => "fan/" + parent.ThingID;

        public static double BearingOf(Rot4 r) => r == Rot4.East ? 0.0 : r == Rot4.North ? 90.0 : r == Rot4.West ? 180.0 : 270.0;

        public override void CompTick()
        {
            base.CompTick();
            if (!parent.IsHashIntervalTick(60) || !parent.Spawned) return;
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(parent.Map);
            if (m == null) return;
            var power = parent.TryGetComp<CompPowerTrader>();
            bool on = RM_IgnitionSettings.gasDriftAndFansEnabled && (power == null || power.PowerOn);
            pushing = on;
            if (!on) { m.RemoveLocalWindSource(SourceId); return; }
            IntVec3 o = parent.Position + parent.Rotation.FacingCell;
            m.RegisterLocalWindSource(new LocalWindSource(SourceId, LocalWindSourceKind.Fan, RM_IgnitionMapComponent.C2(o),
                FanProps.radius, FanProps.strength, BearingOf(parent.Rotation), true));
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            RM_IgnitionMapComponent.Of(map)?.RemoveLocalWindSource(SourceId);
            pushing = false;
        }
    }
}
