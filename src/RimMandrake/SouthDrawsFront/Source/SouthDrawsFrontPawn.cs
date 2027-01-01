using Verse;

namespace RimMandrake.SouthDrawsFront
{
    // Pawn_DrawTracker.DrawPos calls this where it read SeededYOffset, a random number (SouthDrawsFrontPatches routes the call).
    // DrawPos is read many times a frame per pawn: field reads and arithmetic only, no allocation.
    public static class SouthDrawsFrontPawn
    {
        public static float OrderedYOffset(Pawn_DrawTracker tracker, Pawn pawn)
        {
            Map map = SouthDrawsFrontSettings.southDrawsFront ? pawn?.Map : null;
            if (map == null)
                return tracker.SeededYOffset;   // off, carried, in a container or a caravan: vanilla
            // On the ground: the Pawn layer itself. Its row is found when it is drawn (Band.cs).
            return pawn.flight != null && pawn.flight.Flying
                ? SouthDrawsFrontKernel.FlightOffset(tracker.tweener.TweenedPos.z, map.Size.z, pawn.flight.PositionOffsetFactor, pawn.thingIDNumber) : 0f;
        }
    }
}
