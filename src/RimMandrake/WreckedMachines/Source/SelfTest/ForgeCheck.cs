// Exercise the production Capture/Apply path without loading the optional mod.
using System;
using System.Collections.Generic;
using System.Linq;
using PipeSystem;
using Verse;
using RimMandrake.StarWars.Armoury;

namespace RimMandrake.StarWars.Armoury
{
    internal static class RSW_ArmourySettings { public static bool durasteelAlloyEnabled; }
}

namespace RimMandrake.WreckedMachines.SelfTest
{
    internal static class ForgeCheck
    {
        static ThingDef Forge(params ProcessDef[] jobs) => new ThingDef {
            props = new CompProperties_AdvancedResourceProcessor { processes = jobs.Where(j => j != null).ToList() }
        };

        public static int Run()
        {
            var dur = new ProcessDef { defName = "RSW_AlloyDurasteel" };
            var pla = new ProcessDef { defName = "VFEFactory_AlloyPlasteel" };
            var obs = new ProcessDef { defName = "VFEFactory_CreateObsidian" };
            var grav = new ProcessDef { defName = "VFEFactory_AlloyGravlite" };
            foreach (bool on in new[] { true, false })
            foreach (bool donorFirst in new[] { true, false })
            foreach (bool dlc in new[] { true, false })
            {
                RSW_ArmourySettings.durasteelAlloyEnabled = on;
                var line = new RM_MachineLineDef {
                    key = "alloyforge", original = Forge(on || !donorFirst ? dur : null, pla, dlc ? grav : null),
                    kludged = Forge(dur, dlc ? obs : null), refurbished = Forge(dur, pla, dlc ? obs : null)
                };
                RM_MachineLines.All = new[] { line };
                RM_ProcessLists.Capture();
                for (int pass = 0; pass < 2; pass++)
                {
                    RM_ProcessLists.Apply();
                    RM_ProcessLists.Row(line, out var k, out var r);
                    if (k.Contains(pla.defName) || k.Contains(grav.defName) || !r.Contains(pla.defName)
                        || k.Contains(obs.defName) != dlc || r.Contains(grav.defName) != dlc
                        || k.Count(x => x == dur.defName) != (on ? 1 : 0) || r.Count(x => x == dur.defName) != (on ? 1 : 0))
                        throw new Exception($"forge on={on} donorFirst={donorFirst} dlc={dlc} pass={pass}");
                }
            }
            Console.WriteLine("T_FORGE: PASS (on/off, both startup orders, with/without Odyssey, repeated apply)");
            return 0;
        }
    }
}
