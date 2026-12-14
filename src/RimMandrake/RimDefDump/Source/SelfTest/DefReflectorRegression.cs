using System;
using System.IO;
using System.Text.Json;
using Verse;

namespace RimMandrake.RimDefDump.SelfTest
{
    internal static class DefReflectorRegression
    {
        private class BaseDef : Def
        {
            public string icon = "base-icon";
            public string description = "inherited";
        }

        private sealed class DerivedDef : BaseDef
        {
            public new UnityEngine.Texture2D icon = new UnityEngine.Texture2D();
        }

        public static bool Run()
        {
            using var output = new StringWriter();
            DefReflector.WriteDef(new JsonWriter(output, indent: false), new DerivedDef());
            using var document = JsonDocument.Parse(output.ToString());
            JsonElement fields = document.RootElement.GetProperty("fields");

            // Expanding a hidden base field reports a value the mod's derived def does not use.
            if (fields.TryGetProperty("icon", out JsonElement icon))
            {
                Console.WriteLine($"FAIL hidden icon was emitted as {icon.GetRawText()}");
                return false;
            }

            if (fields.GetProperty("description").GetString() != "inherited")
            {
                Console.WriteLine("FAIL inherited description did not survive reflection");
                return false;
            }

            Console.WriteLine("PASS hidden Unity field suppresses the base field");
            return true;
        }
    }
}
