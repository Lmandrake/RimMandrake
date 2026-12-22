// Loose blue ice keeps a closed room cold: no rack, no power, nothing to build
// (design/concepts/BlueDesert/design.md, "The hold"). Each pile lying in a
// closed room soaks up heat while the room is warmer than -5 C (cold wax
// stays safe up to -1 C) and melts away as it does. Outdoors, in a room open
// to the sky, or in a room already that cold, the ice loses nothing.
// The heat step and the ice it costs are RM_BlueKernel.Absorb (offline-fuzzed).
//
// Gate: RM_BlueDesertSettings.masterEnabled && looseIceEnabled. Off: the ice
// is only cargo and never melts.

using RimWorld;
using Verse;

namespace RimMandrake.BlueDesert
{
    public class CompProperties_LooseIce : CompProperties
    {
        /// <summary>Most cold one pile gives per second (negative; a vanilla cooler is -21).</summary>
        public float energyPerSecond = -12f;

        /// <summary>Heat one block absorbs before it is gone (500 = about one game hour of a pile's full draw).</summary>
        public float coldPerBlock = 500f;

        /// <summary>The room temperature the ice stops at.</summary>
        public float targetTemperature = -5f;

        public CompProperties_LooseIce()
        {
            compClass = typeof(RM_CompLooseIce);
        }
    }

    public class RM_CompLooseIce : ThingComp
    {
        private float melted;   // the part of the top block already gone, 0..1

        public CompProperties_LooseIce Props => (CompProperties_LooseIce)props;

        private Room ClosedRoom()
        {
            if (!RM_BlueDesertSettings.masterEnabled || !RM_BlueDesertSettings.looseIceEnabled || !parent.Spawned) return null;
            Room room = parent.Position.GetRoom(parent.Map);
            return room == null || room.UsesOutdoorTemperature ? null : room;
        }

        public override void CompTickRare()
        {
            base.CompTickRare();
            Room room = ClosedRoom();
            if (room == null) return;
            float tempChange = GenTemperature.ControlTemperatureTempChange(parent.Position, parent.Map,
                Props.energyPerSecond * 4.1666665f, Props.targetTemperature);
            float perBlock = RM_BlueKernel.ColdPerBlock(Props.coldPerBlock, RM_BlueDesertSettings.looseIceCapacityFactor);
            if (!RM_BlueKernel.Absorb(tempChange, room.CellCount, parent.stackCount - melted, perBlock, out tempChange, out float blocks)) return;
            room.Temperature += tempChange;
            int gone = RM_BlueKernel.MeltBlocks(parent.stackCount, ref melted, blocks);
            if (gone >= parent.stackCount) parent.Destroy();
            else if (gone > 0) parent.stackCount -= gone;
        }

        public override void PreAbsorbStack(Thing otherStack, int count)
        {
            base.PreAbsorbStack(otherStack, count);
            RM_CompLooseIce other = otherStack?.TryGetComp<RM_CompLooseIce>();
            if (other == null) return;
            int gone = RM_BlueKernel.MergeMelted(parent.stackCount, ref melted, otherStack.stackCount, ref other.melted, count);
            if (gone > 0) parent.stackCount -= gone;
        }

        public override void PostExposeData()
        {
            Scribe_Values.Look(ref melted, "melted", 0f);
        }

        public override string CompInspectStringExtra()
        {
            Room room = ClosedRoom();
            if (room == null) return null;
            return room.Temperature > Props.targetTemperature + 0.01f ? "Melting: cooling this room" : "Holding this room cold";
        }
    }
}
