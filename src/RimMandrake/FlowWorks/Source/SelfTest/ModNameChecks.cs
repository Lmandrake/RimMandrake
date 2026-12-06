// mod_named_earth_and_water (FlowWorks 0.2.0, offline decider T_MOD_NAME_OFFLINE, prefix ModName):
// "The player finds the mod named 'FlowWorks: Earth & Water' in the mod list and at the head of its Mod Settings."
//
// THE RANGE (what the game can vary for this bar), written before the code:
//   - The player-visible mod name in About/About.xml (<name>), the unchanged packageId (<packageId>),
//     the first line of <description> naming both earth and water, and the Mod Settings category title
//     returned by RimMandrakeFlowWorksMod.SettingsCategory().
// THE REGIMES: shipped About.xml metadata, shipped Mod subclass SettingsCategory().
// LEFT OUT, and why: rendering of the RimWorld mod-list GUI widget itself (vanilla Verse UI; our
//   contract is the authored XML string and SettingsCategory() return value).
using System;
using System.IO;
using System.Xml.Linq;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class ModNameChecks
    {
        private const string ExpectedName = "FlowWorks: Earth & Water";
        private const string ExpectedPackageId = "mandrake.rm.flowworks";

        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static void Report(string what, int worst, int limit, int count, string first)
        {
            Console.WriteLine("        " + what + ": worst " + worst + ", limit " + limit + ", cases " + count + (first == null ? "" : "; first: " + first));
            Assert(worst <= limit, what + ": worst " + worst + " over limit " + limit + " in " + count + " cases" + (first == null ? "" : "; first: " + first));
        }

        private static string ModRoot()
        {
            // ContainerMatFixture.Root() is <ModRoot>/Defs/LiquidTypes
            return Path.GetDirectoryName(Path.GetDirectoryName(ContainerMatFixture.Root()));
        }

        private static string Body(string src, string signature)
        {
            int a = src.IndexOf(signature, StringComparison.Ordinal);
            Assert(a >= 0, "missing: " + signature);
            int open = src.IndexOf('{', a);
            int depth = 0;
            for (int i = open; i < src.Length; i++)
            {
                if (src[i] == '{') depth++;
                else if (src[i] == '}' && --depth == 0) return src.Substring(a, i - a + 1);
            }
            throw new Exception("unbalanced: " + signature);
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("ModName_about_xml_reads_earth_and_water", () =>
            {
                string aboutPath = Path.Combine(ModRoot(), "About", "About.xml");
                Assert(File.Exists(aboutPath), "About.xml missing at " + aboutPath);
                XDocument doc = XDocument.Load(aboutPath);
                XElement root = doc.Root;
                Assert(root != null && root.Name.LocalName == "ModMetaData", "About.xml root is not ModMetaData");

                int worst = 0;
                string first = null;
                string name = ((string)root.Element("name") ?? "").Trim();
                if (name != ExpectedName)
                {
                    worst++;
                    first ??= "About.xml <name> is '" + name + "', expected '" + ExpectedName + "'";
                }
                string pkg = ((string)root.Element("packageId") ?? "").Trim();
                if (pkg != ExpectedPackageId)
                {
                    worst++;
                    first ??= "About.xml <packageId> is '" + pkg + "', expected '" + ExpectedPackageId + "'";
                }
                string desc = ((string)root.Element("description") ?? "").Trim();
                int nl = desc.IndexOf('\n');
                string firstLine = nl >= 0 ? desc.Substring(0, nl) : desc;
                if (firstLine.IndexOf("earth", StringComparison.OrdinalIgnoreCase) < 0 ||
                    firstLine.IndexOf("water", StringComparison.OrdinalIgnoreCase) < 0)
                {
                    worst++;
                    first ??= "About.xml description first line lacks earth/water: '" + firstLine + "'";
                }
                Report("About.xml name, packageId and opening line", worst, 0, 3, first);
            });

            Case("ModName_settings_category_reads_earth_and_water", () =>
            {
                string src = RiverSwitchFlipChecks.Src("RimMandrakeFlowWorksMod.cs");
                string body = Body(src, "public override string SettingsCategory()");
                int worst = 0;
                string first = null;
                string expectedLiteral = "return \"" + ExpectedName + "\";";
                // blind cycle 1 (judge-1796584913): the title is what the method RETURNS, so its one return must be the literal; an
                // earlier return of another name (planted PF_NAME_SETTINGS_EARLY_RETURN) left the literal in place and passed.
                // Src() flattens whitespace, so the comments are stripped from the raw file before it is flattened
                string raw = File.ReadAllText(RiverSwitchFlipChecks.SrcPath("RimMandrakeFlowWorksMod.cs"));
                string code = RiverSwitchFlipChecks.Flat(System.Text.RegularExpressions.Regex.Replace(
                    Body(raw, "public override string SettingsCategory()"), "//[^\n]*", ""));
                int returns = System.Text.RegularExpressions.Regex.Matches(code, "\\breturn\\b").Count;
                if (!code.Contains(expectedLiteral) || returns != 1)
                {
                    worst++;
                    first = "RimMandrakeFlowWorksMod.SettingsCategory() does not return only \"" + ExpectedName + "\" (" + returns + " returns): " + body.Replace("\r", "").Replace("\n", " ");
                }
                Report("Mod Settings category title", worst, 0, 1, first);
            });
        }
    }
}
