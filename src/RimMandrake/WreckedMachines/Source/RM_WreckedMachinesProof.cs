// The proof type (DESIGN.md "The proof type"; the contract is written above the scenes in validation.py). Every method is static,
// takes string arguments only and returns text, one entry a line. It only reads: it changes nothing in the game, except
// PlantLighterWrecked, which stages the control row of sc_three_looks_rows.
// A thing argument is the thing's id text; the thing is found by the number at its end, so an id read before a repair still names
// the machine after it (the swap keeps the thing id number).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using PipeSystem;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.WreckedMachines
{
    public static class RM_WreckedMachinesProof
    {
        private static string B(bool b) => b ? "true" : "false";

        private static string F(float f) => f.ToString("0.#####", CultureInfo.InvariantCulture);

        private static string N(Def d) => d != null ? d.defName : "none";

        public static string Loaded()
        {
            Version v = typeof(RM_WreckedMachinesProof).Assembly.GetName().Version;
            return "LOADED version " + v.Major + "." + v.Minor + "." + Math.Max(0, v.Build) + " | lines " + RM_MachineLines.All.Count;
        }

        public static string Machines()
        {
            var sb = new StringBuilder();
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                sb.Append("MACHINE ").Append(l.key).Append(" | on ").Append(B(RM_MachineLines.IsOn(l)))
                  .Append(" | wrecked ").Append(N(l.wrecked)).Append(" | kludged ").Append(N(l.kludged))
                  .Append(" | refurbished ").Append(N(l.refurbished)).Append(" | original ").Append(N(l.original)).Append('\n');
            return sb.ToString().TrimEnd('\n');
        }

        public static string Settings()
        {
            var sb = new StringBuilder();
            foreach (FieldInfo f in typeof(WreckedMachinesSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
            {
                if (f.IsLiteral || f.IsInitOnly) continue;
                sb.Append("SETTING ").Append(f.Name).Append(" | value ").Append(WreckedMachinesSettings.ValueText(f.Name, f.GetValue(null)))
                  .Append(" | shipped ").Append(WreckedMachinesSettings.ShippedText(f.Name)).Append('\n');
            }
            return sb.ToString().TrimEnd('\n');
        }

        public static string Projects() => ProjectRows(null);

        /// <summary>Project rows from a fresh research tab's getter, including its Harmony filters.</summary>
        public static string VisibleProjects() => ProjectRows(new MainTabWindow_Research().VisibleResearchProjects);

        private static string ProjectRows(List<ResearchProjectDef> visible)
        {
            var sb = new StringBuilder();
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                for (int step = 1; step <= 2; step++)
                {
                    ResearchProjectDef p = RM_MachineLines.ProjectFor(l, step);
                    if (p != null && (visible == null || visible.Contains(p)))
                        sb.Append("PROJECT ").Append(p.defName).Append(" | line ").Append(l.key).Append(" | step ").Append(step).Append('\n');
                }
            return sb.ToString().TrimEnd('\n');
        }

        /// <summary>The thing whose id number is the digits at the end of `id`: spawned on any map, or inside a minified thing.</summary>
        public static Thing FindThing(string id)
        {
            if (string.IsNullOrEmpty(id) || Find.Maps == null) return null;
            int end = id.Length;
            while (end > 0 && char.IsWhiteSpace(id[end - 1])) end--;
            int start = end;
            while (start > 0 && char.IsDigit(id[start - 1])) start--;
            if (start == end || !int.TryParse(id.Substring(start, end - start), NumberStyles.Integer, CultureInfo.InvariantCulture, out int n))
                return null;
            foreach (Map m in Find.Maps)
                foreach (Thing t in m.listerThings.AllThings)
                {
                    if (t.thingIDNumber == n) return t;
                    if (t is MinifiedThing mt && mt.InnerThing != null && mt.InnerThing.thingIDNumber == n) return mt.InnerThing;
                }
            return null;
        }

        public static string Level(string id)
        {
            Thing t = FindThing(id);
            if (t == null) return "LEVEL none | line none | def none";
            RM_MachineLineDef l = RM_MachineLines.LineOf(t.def, out int level);
            string name = l != null && level >= RM_WreckedMachinesKernel.Wrecked && level <= RM_WreckedMachinesKernel.Refurbished
                ? RM_WreckedMachinesRepair.LevelName(level) : "none";
            return "LEVEL " + name + " | line " + (l != null ? l.key : "none") + " | def " + t.def.defName;
        }

        public static string Repair(string id)
        {
            CompWreckedMachine c = FindThing(id)?.TryGetComp<CompWreckedMachine>();
            return RM_WreckedMachinesRepair.ProofLine(c?.rec);
        }

        public static string SignalLog()
        {
            return string.Join("\n", RM_LevelLog.Lines);
        }

        /// <summary>What map generation may place now, read from the switches: "PLACE &lt;def&gt; | where &lt;ruin|ordinary&gt;".</summary>
        public static string Placement()
        {
            return string.Join("\n", RM_WreckPlacer.PlacementLines());
        }

        /// <summary>"ROOM true" when the cell x,z of the current map lies in a room of an ancient ruin (the rooms placement reads).</summary>
        public static string InRuinRoom(string xz)
        {
            string[] p = (xz ?? "").Split(',');
            if (p.Length != 2 || !int.TryParse(p[0].Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out int x)
                || !int.TryParse(p[1].Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out int z))
                return "REFUSED not a cell: " + (xz ?? "");
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED no current map";
            return "ROOM " + B(RM_WreckPlacer.InRuinRoom(map, new IntVec3(x, 0, z)));
        }

        private static readonly HarmonyLib.AccessTools.FieldRef<Thing, Graphic> GraphicOf =
            HarmonyLib.AccessTools.FieldRefAccess<Thing, Graphic>("graphicInt");

        /// <summary>The control row of sc_three_looks_rows, and the one proof method that changes the game: the first spawned Kludged
        /// machine of <paramref name="line"/> on the current map draws the Wrecked picture of its line in a lighter shade (its colour
        /// times <see cref="PlantLighten"/>), so a reader who tells the levels apart must call that row not told apart. The thing,
        /// its def and its level do not change; only its cached graphic (Thing.graphicInt, read by Thing.DefaultGraphic when the
        /// thing has no style) is replaced, and the map mesh of its cell is redrawn. A reload, or a style on the thing, ends it.
        /// -> "PLANTED &lt;Kludged def&gt; | thing &lt;id&gt; | drawn &lt;Wrecked texPath&gt;", or a REFUSED line that names why.</summary>
        public static string PlantLighterWrecked(string line)
        {
            RM_MachineLineDef l = RM_MachineLines.ByKey(line?.Trim());
            if (l == null) return "REFUSED no machine line " + (line ?? "");
            if (l.kludged == null || l.wrecked?.graphicData == null) return "REFUSED line " + l.key + " has no Kludged def or no Wrecked picture";
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED no current map";
            Thing k = map.listerThings.ThingsOfDef(l.kludged).FirstOrDefault(t => t.Spawned);
            if (k == null) return "REFUSED no spawned " + l.kludged.defName + " on the current map";
            if (k.StyleDef != null) return "REFUSED " + k.ThingID + " has a style, which draws over the planted picture";
            GraphicData gd = l.wrecked.graphicData;
            Graphic w = gd.Graphic;
            Color c = gd.color;
            Color lighter = new Color(c.r * PlantLighten, c.g * PlantLighten, c.b * PlantLighten, c.a);
            GraphicOf(k) = w.GetColoredVersion(w.Shader, lighter, gd.colorTwo);
            map.mapDrawer.MapMeshDirty(k.Position, MapMeshFlagDefOf.Things);
            return "PLANTED " + l.kludged.defName + " | thing " + k.ThingID + " | drawn " + gd.texPath;
        }

        /// <summary>The planted row's shade: the Wrecked picture's colour times this. Not a tuning of the mod: the control only needs a
        /// shade a reader can see differs from the Wrecked row beside it while it still reads as the Wrecked picture.</summary>
        public const float PlantLighten = 1.35f;

        /// <summary>The applied work speed of a machine against its Original (1). A machine our speed postfix has seen answers the
        /// factor it applied; one it has not seen answers the ratio of its level; anything else answers 1.</summary>
        public static string Speed(string id)
        {
            Thing t = FindThing(id);
            if (t == null) return "SPEED 1";
            return "SPEED " + F(RM_ProcessLists.SpeedFactor(t));
        }

        public static string Onboarding(string line)
        {
            RM_MachineLineDef l = RM_MachineLines.ByKey(line?.Trim());
            if (l == null) return "ROW " + (line ?? "") + " | kludged  | refurbished ";
            RM_ProcessLists.Row(l, out List<string> k, out List<string> r);
            return "ROW " + l.key + " | kludged " + string.Join(",", k) + " | refurbished " + string.Join(",", r);
        }

        /// <summary>What each repair of a line costs now, after the cost sliders: "COST line | step 1|2 | materials def:n,... | work n".
        /// The rows that validation.py's materialCostFactor drive reads.</summary>
        public static string Costs(string line)
        {
            RM_MachineLineDef l = RM_MachineLines.ByKey(line?.Trim());
            if (l == null) return "REFUSED no machine line " + (line ?? "");
            var sb = new StringBuilder();
            for (int step = 1; step <= 2; step++)
                sb.Append("COST ").Append(l.key).Append(" | step ").Append(step).Append(" | materials ")
                  .Append(string.Join(",", RM_MachineLines.StepCost(l, step).Select(c => c.thingDef.defName + ":" + c.count)))
                  .Append(" | work ").Append(F(RM_MachineLines.StepWork(l, step))).Append('\n');
            return sb.ToString().TrimEnd('\n');
        }

        public static string LineLabels()
        {
            return string.Join("\n", RM_MachineLines.All.Select(l => "LABEL " + l.key + " | label " + WreckedMachinesSettings.LineLabel(l)));
        }

        /// <summary>For each level def: the MD5 of the texture file the game loads for it from this mod (the first of the path's
        /// single, south and north files that exists), else a hash of the loaded texture's name and size.</summary>
        public static string TextureIds()
        {
            ModContentPack mod = LoadedModManager.RunningModsListForReading
                .FirstOrDefault(m => m.assemblies != null && m.assemblies.loadedAssemblies.Contains(typeof(RM_WreckedMachinesProof).Assembly));
            var sb = new StringBuilder();
            foreach (RM_MachineLineDef l in RM_MachineLines.All)
                foreach (ThingDef d in new[] { l.wrecked, l.kludged, l.refurbished })
                {
                    if (d == null) continue;
                    sb.Append("TEX ").Append(d.defName).Append(" | hash ").Append(TexHash(mod, d)).Append('\n');
                }
            return sb.ToString().TrimEnd('\n');
        }

        private static string TexHash(ModContentPack mod, ThingDef d)
        {
            string path = d.graphicData?.texPath;
            if (path.NullOrEmpty()) return "none";
            if (mod?.foldersToLoadDescendingOrder != null)
                foreach (string folder in mod.foldersToLoadDescendingOrder)
                    foreach (string suffix in new[] { "", "_south", "_north" })
                    {
                        string file = Path.Combine(Path.Combine(folder, "Textures"), path + suffix + ".png");
                        if (!File.Exists(file)) continue;
                        using (MD5 md5 = MD5.Create())
                            return BitConverter.ToString(md5.ComputeHash(File.ReadAllBytes(file))).Replace("-", "").ToLowerInvariant();
                    }
            Texture tex = d.graphic?.MatSingle?.mainTexture;
            if (tex == null) return "none";
            using (MD5 md5 = MD5.Create())
                return "loaded-" + BitConverter.ToString(md5.ComputeHash(Encoding.UTF8.GetBytes(tex.name + ":" + tex.width + "x" + tex.height)))
                    .Replace("-", "").ToLowerInvariant();
        }
    }
}
