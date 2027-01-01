// Selftest of RM_MapComponent_BiomeSound: who may call, and from which cell a voice comes
// (design/specs/2026-12-31-sources-and-acoustics/boundary.md).
using System;
using System.Linq;
using Verse;

namespace RimMandrake.CreatureBehaviors.BiomeSourcesSelfTest
{
    internal static class Program
    {
        private static int failed, passed;

        private static void Case(string name, bool ok, string got)
        {
            if (ok) passed++; else failed++;
            Console.WriteLine((ok ? "PASS " : "FAIL ") + name + (ok ? "" : ": " + got));
        }

        private static int Main()
        {
            UnderTheSand();
            Everywhere();
            Unseen();
            Console.WriteLine(failed == 0 ? passed + " passed" : failed + " FAILED of " + (passed + failed));
            return failed == 0 ? 0 : 1;
        }

        private static RM_MapComponent_BiomeSound On(RM_BiomeSoundExtension place, IntVec3 camera, CellRect view)
        {
            Map map = new Map();
            map.Biome.modExtensions.Add(place);
            Find.CurrentMap = map;
            Find.CameraDriver.MapPosition = camera;
            Find.CameraDriver.CurrentViewRect = view;
            map.loading = true;      // the game makes the component of a saved map before the map has its tile
            RM_MapComponent_BiomeSound here = new RM_MapComponent_BiomeSound(map);
            map.components.Add(here);
            map.loading = false;
            here.FinalizeInit();
            return here;
        }

        private static void Frames(RM_MapComponent_BiomeSound here, int count)
        {
            for (int i = 0; i < count; i++)
            {
                UnityEngine.Time.realtimeSinceStartup += 0.5f;
                here.MapComponentUpdate();
            }
        }

        private static string Swimmer(bool fromUnderSand, bool submerged)
        {
            RM_MapComponent_BiomeSound here = On(new RM_BiomeSoundExtension(), new IntVec3(200, 0, 200), default);
            Pawn p = new Pawn { thingIDNumber = 7, Map = here.map, comp = new RM_CompSandSwim { Submerged = submerged } };
            p.invisible = submerged;     // the submerged hediff hides the pawn
            p.def.modExtensions.Add(new RM_VoiceExtension { fromUnderSand = fromUnderSand, call = new SoundDef() });
            here.map.mapPawns.AllPawnsSpawned.Add(p);
            return RM_MapComponent_BiomeSound.CallNow(7, "call");
        }

        private static void UnderTheSand()
        {
            Case("a beast that calls from under the sand may call while it swims there", Swimmer(true, true) == "called", Swimmer(true, true));
            Case("any other beast under the sand is silent", Swimmer(false, true) != "called", "");
            Case("a beast on top of the sand calls", Swimmer(false, false) == "called", Swimmer(false, false));
        }

        private static void Everywhere()
        {
            SoundDef drip = new SoundDef { defName = "RM_Drip" };
            RM_BiomeSoundExtension place = new RM_BiomeSoundExtension();
            place.groundVoices.Add(new RM_GroundVoice { sound = drip, meanSeconds = 0.5f, reach = 36f });
            IntVec3 camera = new IntVec3(120, 0, 120);
            CellRect view = new CellRect { minX = 40, minZ = 75, maxX = 199, maxZ = 164 };         // wider than 2 * reach, off map center
            RM_MapComponent_BiomeSound here = On(place, camera, view);
            Frames(here, 60);
            Case("a ground voice that is heard everywhere comes from near the camera",
                drip.played.Count > 5 && drip.played.All(c => c.InBounds(here.map) && c.InHorDistOf(camera, 36f)),
                drip.played.Count + " plays, the first at " + (drip.played.Count > 0 ? drip.played[0].x + "," + drip.played[0].z : "-"));
        }

        private static void Unseen()
        {
            SoundDef wail = new SoundDef { defName = "RM_Wail" };
            RM_BiomeSoundExtension place = new RM_BiomeSoundExtension();
            place.unseen.Add(new RM_UnseenVoice { sound = wail, meanSeconds = 0.5f, outside = new FloatRange(20f, 20f) });
            CellRect view = new CellRect { minX = 120, minZ = 155, maxX = 279, maxZ = 244 };       // zoomed out: 160 x 90
            RM_MapComponent_BiomeSound here = On(place, view.CenterCell, view);
            Frames(here, 600);
            int inside = wail.played.Count(view.Contains);
            int invalid = wail.played.Count(c => !c.InBounds(here.map) || (c.x == 0 && c.y == 0 && c.z == 0));
            Case("an unseen voice comes from outside the picture", wail.played.Count > 50 && inside == 0 && invalid == 0,
                inside + " in the picture, " + invalid + " out of bounds/default of " + wail.played.Count);
        }
    }
}
