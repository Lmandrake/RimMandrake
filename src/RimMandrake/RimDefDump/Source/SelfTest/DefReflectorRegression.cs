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

        private sealed class InspectWindow : Window { }

        // Live game state hanging off a def once a game is loaded (MainButtonDef Inspect's tabWindowInt ->
        // lastSelectedThing -> holdingOwner wrote 358 MB of "<maxdepth:Plant>"; Archmagi 2026-12-13).
        private sealed class LiveHoldingDef : Def
        {
            public Window tabWindowInt = new InspectWindow();
            public Thing lastSelectedThing = new Thing();
            public ThingOwner holdingOwner = new ThingOwner();
            public Map map = new Map();
            public RimWorld.Planet.WorldObject worldObject = new RimWorld.Planet.WorldObject();
            public Game game = new Game();
        }

        private static bool LiveStateIsAReference()
        {
            using var output = new StringWriter();
            DefReflector.WriteDef(new JsonWriter(output, indent: false), new LiveHoldingDef());
            using var document = JsonDocument.Parse(output.ToString());
            JsonElement fields = document.RootElement.GetProperty("fields");
            foreach (string name in new[] { "tabWindowInt", "lastSelectedThing", "holdingOwner", "map", "worldObject", "game" })
            {
                if (!fields.TryGetProperty(name, out JsonElement v) || v.ValueKind != JsonValueKind.String
                    || !v.GetString().StartsWith("<live:", StringComparison.Ordinal))
                {
                    Console.WriteLine($"FAIL live {name} was expanded, not written as a <live:...> reference: {(fields.TryGetProperty(name, out JsonElement got) ? got.GetRawText() : "missing")}");
                    return false;
                }
            }
            Console.WriteLine("PASS a live window, thing, owner, map, world object and game are written as references");
            return true;
        }

        public static bool Run()
        {
            if (!LiveStateIsAReference()) return false;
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
