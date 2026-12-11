// pour_spreads_inspect_tells (FlowWorks 0.2.0), prefix SheetTint: the production RM_SheetTintMath, fed the shipped
// LiquidDef colours and clarities (Defs/LiquidTypes/LiquidDefs/RM_LiquidDefRegistry.xml).
// WHAT WAS SEEN (live look 2026-12-11, station "two pours"): 1600 of poured tar read as a faint grey film beside the water:
// the sheet took tar's brim terrain colour (86,82,88, a texture tint) at alpha 0.30 / 0.55 / 0.72.
//
// THE TWO READINGS (luma of the sheet laid over bare soil (0.45,0.36,0.26), as a share of the soil's own luma):
//   - works: tar <= 0.75 at the film tier and <= 0.60 from the sheet tier up (it reads dark).
//   - fails (the judged tint): tar's terrain grey gives 0.97 (film) and 0.95 (sheet): the ground shows straight through.
//   A clear liquid (clarity 1) keeps the shipped translucent alphas. Between the two readings: UNDECIDED, a look decides.
// LEFT OUT: the water sheet (its own materials, unchanged) and the on-screen picture (the live pour station).
using System;
using System.Globalization;
using System.Linq;
using System.Xml.Linq;
using RimMandrake.FlowWorks.Sheet;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class SheetTintChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static readonly (float r, float g, float b) Soil = (0.45f, 0.36f, 0.26f);

        private static (float r, float g, float b, float clarity) Liquid(string defName)
        {
            var doc = XDocument.Load(System.IO.Path.Combine(ContainerMatFixture.Root(), "LiquidDefs", "RM_LiquidDefRegistry.xml"));
            var d = doc.Root.Elements("RimMandrake.FlowWorks.LiquidTypes.LiquidDef").First(e => (string)e.Element("defName") == defName);
            string c = ((string)d.Element("color")).Trim('(', ')', ' ');
            float[] v = c.Split(',').Select(s => float.Parse(s.Trim(), CultureInfo.InvariantCulture)).ToArray();
            if (v.Length >= 3 && v.Any(x => x > 1f)) v = v.Select(x => x / 255f).ToArray();
            string see = (string)d.Element("surfaceLook")?.Element("seeThrough");
            float clarity = see != null ? float.Parse(see, CultureInfo.InvariantCulture) : 0f;
            return (v[0], v[1], v[2], clarity);
        }

        private static float Share(float r, float g, float b, float a)
        {
            RM_SheetTintMath.Over(r, g, b, a, Soil.r, Soil.g, Soil.b, out float sr, out float sg, out float sb);
            return RM_SheetTintMath.Luma(sr, sg, sb) / RM_SheetTintMath.Luma(Soil.r, Soil.g, Soil.b);
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("SheetTint_tar_reads_dark_clear_stays_translucent", () =>
            {
                var tar = Liquid("RM_Liquid_Tar");
                Console.WriteLine($"        tar colour ({tar.r:F2},{tar.g:F2},{tar.b:F2}) clarity {tar.clarity:F2}");
                Assert(tar.clarity <= 0f, $"tar's clarity reads {tar.clarity}: it is an opaque liquid");
                float[] limit = { 0.75f, 0.60f, 0.60f };
                for (int tier = 1; tier <= 3; tier++)
                {
                    RM_SheetTintMath.Tint(tar.r, tar.g, tar.b, tar.clarity, tier, out float r, out float g, out float b, out float a);
                    float share = Share(r, g, b, a);
                    Console.WriteLine($"        tar tier {tier}: alpha {a:F2}, luma share of the soil {share:F2} (limit {limit[tier - 1]:F2})");
                    Assert(share <= limit[tier - 1], $"tar at tier {tier} reads {share:F2} of the soil's luma: it must read dark");
                }
                // the judged reading, kept as the fail side of the instrument: terrain grey at the old alphas
                float old = Share(86 / 255f, 82 / 255f, 88 / 255f, 0.30f);
                Console.WriteLine($"        the judged tint (brim terrain grey at 0.30): share {old:F2}");
                Assert(old > 0.9f, "the instrument no longer separates the judged tint");
                // a clear liquid keeps the shipped translucent tints; chemfuel (clarity 0.35) lies between
                for (int tier = 1; tier <= 3; tier++)
                {
                    RM_SheetTintMath.Tint(0.5f, 0.5f, 0.5f, 1f, tier, out _, out _, out _, out float ca);
                    Assert(Math.Abs(ca - RM_SheetTintMath.ClearAlpha[tier - 1]) < 1e-5f, $"clear liquid tier {tier}: alpha {ca}");
                }
                var fuel = Liquid("RM_Liquid_Chemfuel");
                RM_SheetTintMath.Tint(fuel.r, fuel.g, fuel.b, fuel.clarity, 2, out _, out _, out _, out float fa);
                Assert(fa > RM_SheetTintMath.ClearAlpha[1] && fa < RM_SheetTintMath.OpaqueAlpha[1], $"chemfuel sheet alpha {fa} not between clear and opaque");
                // the tint is the liquid's own colour
                RM_SheetTintMath.Tint(tar.r, tar.g, tar.b, 0f, 2, out float tr, out float tg, out float tb, out _);
                Assert(tr == tar.r && tg == tar.g && tb == tar.b, "the sheet colour is not the liquid's own");
                RM_SheetTintMath.Tint(tar.r, tar.g, tar.b, 0f, 0, out _, out _, out _, out float none);
                Assert(none == 0f, "a dry cell drew a sheet");
            });
        }
    }
}
