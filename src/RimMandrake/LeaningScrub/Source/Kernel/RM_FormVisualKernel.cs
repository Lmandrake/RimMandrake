using System;
namespace RimMandrake.LeaningScrub
{
    public static class RM_FormVisualKernel
    {
        public static string Variant(string form, bool active)
        {
            switch(form)
            {
                case "RM_RearingVenomvine": return active ? "e" : "h";
                case "RM_QuenchVenomvine": return active ? "b" : "d";
                case "RM_TwitcherVenomvine": return active ? "a" : "c";
                default: throw new ArgumentException("No saved-state graphic for " + form);
            }
        }
        // Measured alpha-bounds heights of the existing resting (_h) and upright (_e) rearing images:
        // 193 and 242 pixels (256px canvases). Reuse that owned resting-cane proportion for the curled lash.
        public static float Height(string form, bool active) => form == "RM_TwitcherVenomvine" && !active ? 193f / 242f : 1f;
    }
}
