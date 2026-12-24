// JawaBenchFixedSunPlaces.cs - WRITTEN BY fixed_sun_places.py --write; do not edit by hand.
// The tile of Ash'karr whose light a test map of each biome gets: tile, latitude, longitude. "" is the start yard.
using System.Collections.Generic;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchFixedSunPlaces
    {
        internal static readonly Dictionary<string, FixedSunPlace> Table = new Dictionary<string, FixedSunPlace>
        {
            { "", new FixedSunPlace(17007, 13.2779f, 53.8845f) },   // sun +35.0
            { "RM_Abyss", new FixedSunPlace(15379, -17.2127f, -109.1037f) },   // sun -18.2
            { "RM_BlueDesert", new FixedSunPlace(14921, -7.8188f, 135.2696f) },   // sun -44.7
            { "RM_Cauldron", new FixedSunPlace(7919, -47.7499f, -91.8825f) },   // sun -1.3
            { "RM_ChillCrater", new FixedSunPlace(18975, -2.4912f, -176.1001f) },   // sun -85.4
            { "RM_Contagion", new FixedSunPlace(11897, -16.4116f, -57.1549f) },   // sun +31.4
            { "RM_FE_Pyrelands", new FixedSunPlace(3152, -32.8805f, -10.7918f) },   // sun +55.6
            { "RM_FeverWood", new FixedSunPlace(11921, 19.5187f, -44.0653f) },   // sun +42.6
            { "RM_FloodedCanyon", new FixedSunPlace(20254, -65.2685f, 29.4960f) },   // sun +21.4
            { "RM_GelatinousSlime", new FixedSunPlace(37, 78.9500f, 90.0000f) },   // sun +0.0
            { "RM_Greentide", new FixedSunPlace(21327, -23.7954f, -39.0035f) },   // sun +45.3
            { "RM_GreySea", new FixedSunPlace(268, 7.0166f, 90.0000f) },   // sun +0.0
            { "RM_LanternDeeps", new FixedSunPlace(5936, -50.4527f, -156.5264f) },   // sun -35.7
            { "RM_LeaningScrub", new FixedSunPlace(16091, -58.4565f, 73.9008f) },   // sun +8.3
            { "RM_LongShade", new FixedSunPlace(347, 75.4542f, 15.7143f) },   // sun +14.0
            { "RM_Miasma", new FixedSunPlace(5040, -25.8524f, -46.0367f) },   // sun +38.7
            { "RM_Pyrelands", new FixedSunPlace(3152, -32.8805f, -10.7918f) },   // sun +55.6
            { "RM_RustCathedral", new FixedSunPlace(14569, 9.9354f, -3.9086f) },   // sun +79.3
            { "RM_SeabedFloor_GreySea", new FixedSunPlace(268, 7.0166f, 90.0000f) },   // sun +0.0
            { "RM_SeabedFloor_TheChill", new FixedSunPlace(18975, -2.4912f, -176.1001f) },   // sun -85.4
            { "RM_SeabedFloor_TheScald", new FixedSunPlace(19443, 2.6868f, -35.8440f) },   // sun +54.1
            { "RM_SeabedFloor_TwilightSea", new FixedSunPlace(12684, 15.5282f, -88.6459f) },   // sun +1.3
            { "RM_SleepingIce", new FixedSunPlace(5936, -50.4527f, -156.5264f) },   // sun -35.7
            { "RM_Stillsand", new FixedSunPlace(11454, 20.9904f, 41.8821f) },   // sun +44.0
            { "RM_TheChill", new FixedSunPlace(18975, -2.4912f, -176.1001f) },   // sun -85.4
            { "RM_TheForge", new FixedSunPlace(3655, -14.6435f, -28.0759f) },   // sun +58.6
            { "RM_TheRot", new FixedSunPlace(5199, 56.8678f, -138.6661f) },   // sun -24.2
            { "RM_TheScald", new FixedSunPlace(19443, 2.6868f, -35.8440f) },   // sun +54.1
            { "RM_TheSump", new FixedSunPlace(7476, 41.0520f, -104.1609f) },   // sun -10.6
            { "RM_TwilightSea", new FixedSunPlace(12684, 15.5282f, -88.6459f) },   // sun +1.3
            { "RM_Warscar", new FixedSunPlace(675, 18.6529f, 0.0000f) },   // sun +71.3
            { "RM_Wastes", new FixedSunPlace(12115, -8.5064f, -97.7067f) },   // sun -7.6
            { "RM_Webwork", new FixedSunPlace(21308, -21.3027f, -33.9175f) },   // sun +50.6
            { "RM_WeepingStones", new FixedSunPlace(9230, 4.8869f, -59.1600f) },   // sun +30.7
            { "RUT_Abyss", new FixedSunPlace(15379, -17.2127f, -109.1037f) },   // sun -18.2
            { "RUT_AridShrubland", new FixedSunPlace(16091, -58.4565f, 73.9008f) },   // sun +8.3
            { "RUT_BlueDesert", new FixedSunPlace(14921, -7.8188f, 135.2696f) },   // sun -44.7
            { "RUT_Cauldron", new FixedSunPlace(7919, -47.7499f, -91.8825f) },   // sun -1.3
            { "RUT_Contagion", new FixedSunPlace(11897, -16.4116f, -57.1549f) },   // sun +31.4
            { "RUT_CrackedLands", new FixedSunPlace(20254, -65.2685f, 29.4960f) },   // sun +21.4
            { "RUT_Desert", new FixedSunPlace(347, 75.4542f, 15.7143f) },   // sun +14.0
            { "RUT_ExtremeDesert", new FixedSunPlace(11454, 20.9904f, 41.8821f) },   // sun +44.0
            { "RUT_FeverWood", new FixedSunPlace(11921, 19.5187f, -44.0653f) },   // sun +42.6
            { "RUT_ForsakenCrags", new FixedSunPlace(15379, -17.2127f, -109.1037f) },   // sun -18.2
            { "RUT_Greentide", new FixedSunPlace(21327, -23.7954f, -39.0035f) },   // sun +45.3
            { "RUT_GreySea", new FixedSunPlace(268, 7.0166f, 90.0000f) },   // sun +0.0
            { "RUT_Miasma", new FixedSunPlace(5040, -25.8524f, -46.0367f) },   // sun +38.7
            { "RUT_NightsideIce", new FixedSunPlace(5936, -50.4527f, -156.5264f) },   // sun -35.7
            { "RUT_PoisonForest", new FixedSunPlace(7919, -47.7499f, -91.8825f) },   // sun -1.3
            { "RUT_PropaneLake", new FixedSunPlace(18975, -2.4912f, -176.1001f) },   // sun -85.4
            { "RUT_RustCathedral", new FixedSunPlace(14569, 9.9354f, -3.9086f) },   // sun +79.3
            { "RUT_Scarlands", new FixedSunPlace(675, 18.6529f, 0.0000f) },   // sun +71.3
            { "RUT_SleepingIce", new FixedSunPlace(5936, -50.4527f, -156.5264f) },   // sun -35.7
            { "RUT_Slime", new FixedSunPlace(37, 78.9500f, 90.0000f) },   // sun +0.0
            { "RUT_Sump", new FixedSunPlace(7476, 41.0520f, -104.1609f) },   // sun -10.6
            { "RUT_TheForge", new FixedSunPlace(3655, -14.6435f, -28.0759f) },   // sun +58.6
            { "RUT_TheRot", new FixedSunPlace(5199, 56.8678f, -138.6661f) },   // sun -24.2
            { "RUT_TheScald", new FixedSunPlace(19443, 2.6868f, -35.8440f) },   // sun +54.1
            { "RUT_TwilightSea", new FixedSunPlace(12684, 15.5282f, -88.6459f) },   // sun +1.3
            { "RUT_Umbra", new FixedSunPlace(18896, -14.5792f, -154.9902f) },   // sun -61.3
            { "RUT_Wasteland", new FixedSunPlace(12115, -8.5064f, -97.7067f) },   // sun -7.6
            { "RUT_Wastes", new FixedSunPlace(12115, -8.5064f, -97.7067f) },   // sun -7.6
            { "RUT_Webwork", new FixedSunPlace(21308, -21.3027f, -33.9175f) },   // sun +50.6
            { "RUT_WeepingStones", new FixedSunPlace(9230, 4.8869f, -59.1600f) },   // sun +30.7
            { "ZBiome_Grasslands", new FixedSunPlace(3152, -32.8805f, -10.7918f) },   // sun +55.6
        };
    }
}
