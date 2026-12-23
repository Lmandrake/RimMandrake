// ExplosiveGrowth reads the Baroque Biomes shell's roster toggle (RimMandrake.Biomes.RM_BiomesSettings). Beside no
// shell (a HanSolo run) RM_ExplosiveGrowth.csproj compiles this stand-in, in which every biome is on. Where
// ..\..\BiomesShell\Assemblies\RimMandrake.Biomes.dll exists, the project references the real shell instead.
using System.Collections.Generic;

namespace RimMandrake.Biomes
{
    public static class RM_BiomesSettings
    {
        public static readonly HashSet<string> mechanicsGated = new HashSet<string>();
        public static bool Enabled(string rosterKey) => true;
    }
}
