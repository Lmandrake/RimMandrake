// swale_soaks_and_enriches (FlowWorks 0.2.0, offline decider T_SWALE_FLOOR_OFFLINE, prefix SwaleFloor):
// "RM_Swale is a TerrainDef floor with a designation category and no Building ThingDef of that name; nothing references
// the old ThingDef; a swale cell soaks faster than plain soil and turns its neighbours fertile over time."
//
// THE RANGE (what the game can vary for this bar), written before converting RM_Swale to a TerrainDef floor:
//   - Defs check: FlowWorks_Terrain.xml defines TerrainDef RM_Swale with designationCategory; FlowWorks_ThingDefs.xml
//     has NO ThingDef named RM_Swale; RM_SubmergeDraw.cs has no ThingDef lookup for RM_Swale.
//   - Soak rate sweep across plain soil soak values (0.5..10 cm/day): swale strictly exceeds plain soil.
//   - Enrichment ladder Sand (0) -> Soil (1) -> SoilRich (2, capped) under fed vs dry vs disabled over ticks.
// LEFT OUT, and why: live floor texture rendering & terrain swap animation (live scene scene_swale_soaks).
using System;
using System.IO;
using System.Linq;
using System.Xml.Linq;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class SwaleFloorChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static void Report(string what, int worst, int limit, int count, string first)
        {
            Console.WriteLine("        " + what + ": worst " + worst + ", limit " + limit + ", cases " + count + (first == null ? "" : "; first: " + first));
            Assert(worst <= limit, what + ": worst " + worst + " over limit " + limit + " in " + count + " cases" + (first == null ? "" : "; first: " + first));
        }

        private static string ModRoot() => Path.GetDirectoryName(Path.GetDirectoryName(ContainerMatFixture.Root()));

        public static void Run(Action<string, Action> Case)
        {
            Case("SwaleFloor_terrain_soak_and_enrich_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                // Defs: RM_Swale MUST be a TerrainDef with designationCategory, and NO Building ThingDef of that name
                var thingDoc = XDocument.Load(Path.Combine(ModRoot(), "Defs", "Canals", "ThingDefs", "FlowWorks_ThingDefs.xml"));
                bool hasOldThing = thingDoc.Root.Elements("ThingDef").Any(e => (string)e.Element("defName") == "RM_Swale");
                Need(!hasOldThing, "FlowWorks_ThingDefs.xml still defines a Building ThingDef named RM_Swale");

                var terrDoc = XDocument.Load(Path.Combine(ModRoot(), "Defs", "Canals", "TerrainDefs", "FlowWorks_Terrain.xml"));
                var swaleTerr = terrDoc.Root.Elements("TerrainDef").FirstOrDefault(e => (string)e.Element("defName") == "RM_Swale");
                Need(swaleTerr != null, "FlowWorks_Terrain.xml missing TerrainDef RM_Swale");
                if (swaleTerr != null)
                {
                    Need(!string.IsNullOrWhiteSpace((string)swaleTerr.Element("designationCategory")),
                        "TerrainDef RM_Swale missing designationCategory");
                    Need(!string.IsNullOrWhiteSpace((string)swaleTerr.Element("texturePath")),
                        "TerrainDef RM_Swale missing texturePath");
                }

                // Soak sweep: swale floor strictly faster than plain soil across all soil rates
                foreach (float soilSoak in new[] { 0.5f, 1.0f, 2.0f, 4.0f, 10.0f })
                {
                    float plain = RM_SwaleFloorMath.SoakCmPerDay(false, soilSoak);
                    float swale = RM_SwaleFloorMath.SoakCmPerDay(true, soilSoak);
                    Need(swale > plain, $"soilSoak={soilSoak}: swale {swale} not faster than plain {plain}");
                }

                // Enrichment ladder: Sand(0)->Soil(1)->SoilRich(2), capped at 2; dry & disabled advance nothing
                Need(RM_SwaleFloorMath.NextFertilityRung(0, 3) == 1, "Sand must step to Soil");
                Need(RM_SwaleFloorMath.NextFertilityRung(1, 3) == 2, "Soil must step to SoilRich");
                Need(RM_SwaleFloorMath.NextFertilityRung(2, 3) == -1, "SoilRich top rung must be capped");
                Need(RM_SwaleFloorMath.NextFertilityRung(-1, 3) == -1, "off-ladder terrain must not step");

                float prog = 0f;
                int drySteps = RM_SwaleFloorMath.StepEnrichment(true, false, 1f, 60000, 60000, ref prog);
                int offSteps = RM_SwaleFloorMath.StepEnrichment(false, true, 1f, 60000, 60000, ref prog);
                Need(drySteps == 0 && offSteps == 0 && prog == 0f, "dry or disabled swale must not accumulate enrichment");

                int fedSteps = 0;
                for (int i = 0; i < 240; i++)
                    fedSteps += RM_SwaleFloorMath.StepEnrichment(true, true, 1f, 250, 60000, ref prog);
                Need(fedSteps == 1, $"1 fed day of 250-tick pulses yielded {fedSteps} steps, expected 1");

                Report("swale TerrainDef, soak rate, and fertility enrichment", bad, 0, n, first);
            });

            Case("SwaleFloor_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string swaleCs = RiverSwitchFlipChecks.Src(Path.Combine("Swale", "RM_Swale.cs"));
                Need(swaleCs.Contains("class RM_MapComponent_Swale"), "RM_Swale.cs missing RM_MapComponent_Swale floor ticker");
                Need(swaleCs.Contains("RM_SwaleFloorMath.StepEnrichment"), "RM_Swale.cs does not call RM_SwaleFloorMath.StepEnrichment");

                string sheetCs = RiverSwitchFlipChecks.Src(Path.Combine("Sheet", "RM_MapComponent_Sheet.cs"));
                Need(sheetCs.Contains("RM_SwaleFloorMath.SoakCmPerDay"), "RM_MapComponent_Sheet.cs does not wire swale floor soak rate");

                string subCs = RiverSwitchFlipChecks.Src(Path.Combine("Superdeep", "RM_SubmergeDraw.cs"));
                Need(!subCs.Contains("GetNamedSilentFail(\"RM_Swale\")"), "RM_SubmergeDraw.cs still references old ThingDef RM_Swale");

                string csproj = RiverSwitchFlipChecks.Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("Swale\\RM_SwaleFloorMath.cs"), "RM_SwaleFloorMath.cs missing from mod csproj");

                Report("swale floor runtime wiring", bad, 0, n, first);
            });
        }
    }
}
