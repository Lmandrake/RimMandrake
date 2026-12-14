// Offline engine/bridge fixture for the real texture census and cold-load probe.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using UnityEngine;
using Verse;
using RimBridgeServer.Sdk;

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        private static int TicksGameSafe() => 0;
    }

    internal static class JawaBenchSessionHealth
    {
        internal static string Fields() => "";
    }

    internal static class JawaBenchStallDump
    {
        internal static double LoaderSeconds;
        internal static Dictionary<int, double> NativeThreads()
        {
            var counters = Enumerable.Range(1, 8).ToDictionary(id => id, id => 60.0 + id);
            counters[9] = LoaderSeconds;
            counters[10] = double.NaN;
            return counters;
        }
    }

    internal static class Program
    {
        private static int failures;

        private static void Check(bool ok, string description)
        {
            Console.WriteLine((ok ? "PASS " : "FAIL ") + description);
            if (!ok) failures++;
        }

        private static async Task<Dictionary<int, double>> SampleThreads()
        {
            var reply = await JawaBenchTerrainTools.LoadStallProbe(new IRimBridgeContext(), CancellationToken.None);
            return JsonSerializer.SerializeToElement(reply).GetProperty("topThreads").EnumerateArray()
                .ToDictionary(thread => thread.GetProperty("id").GetInt32(), thread => thread.GetProperty("cpuSeconds").GetDouble());
        }

        private static async Task<int> Main()
        {
            var texture = new Texture2D { name = "loose" };
            var mod = new ModContentPack();
            mod.GetContentHolder<Texture2D>().contentList.Add("loose", texture);
            LoadedModManager.RunningModsListForReading.Add(mod);
            Resources.Textures = new Texture[] { texture, new Texture2D { name = "unowned" } };
            var reply = await JawaBenchTerrainTools.TextureMemory(new IRimBridgeContext(), CancellationToken.None, mod.PackageId);
            var census = JsonSerializer.SerializeToElement(reply);
            var totals = census.GetProperty("totals");
            var owner = census.GetProperty("mods")[0];
            var loose = owner.GetProperty("top")[0];
            var unowned = census.GetProperty("other")[0];
            Check(owner.GetProperty("packageId").GetString() == mod.PackageId &&
                  loose.GetProperty("name").GetString() == "loose" &&
                  unowned.GetProperty("name").GetString() == "unowned",
                "the census reports the loose texture under its mod and the unowned texture under other");
            var buckets = census.GetProperty("buckets");
            Check(new[] { totals, owner, loose, unowned }.All(row =>
                    row.GetProperty("gpuBytes").ValueKind == JsonValueKind.Null &&
                    row.GetProperty("cpuBytes").ValueKind == JsonValueKind.Null),
                "1.7 leaves GPU and CPU bytes unknown in totals, mod and texture rows");
            Check(buckets.EnumerateObject().Count() == 5 &&
                  buckets.EnumerateObject().All(bucket => bucket.Value.ValueKind == JsonValueKind.Null),
                "1.7 leaves each GPU bucket unknown");

            var first = await SampleThreads();
            JawaBenchStallDump.LoaderSeconds = 30;
            var second = await SampleThreads();
            Check(first.TryGetValue(9, out double before) && second.TryGetValue(9, out double after) &&
                  after - before == 30 && !second.ContainsKey(10),
                "a spinning loader is visible in both snapshots even below eight older threads");
            return failures == 0 ? 0 : 1;
        }
    }
}

namespace RimBridgeServer.Sdk
{
    [AttributeUsage(AttributeTargets.Method)]
    public sealed class ToolAttribute : Attribute
    {
        public ToolAttribute(string name) { }
        public string Description { get; set; }
        public string ResultDescription { get; set; }
    }

    [AttributeUsage(AttributeTargets.Parameter)]
    public sealed class ToolParameterAttribute : Attribute
    {
        public string Description { get; set; }
    }

    public sealed class IRimBridgeContext
    {
        public IRimBridgeContext MainThread => this;
        public Task<T> InvokeAsync<T>(Func<T> invoke) => Task.FromResult(invoke());
        public Task<T> InvokeAsync<T>(Func<T> invoke, CancellationToken cancellationToken) => Task.FromResult(invoke());
        public Task InvokeAsync(Action invoke) { invoke(); return Task.CompletedTask; }
        public Task InvokeAsync(Action invoke, CancellationToken cancellationToken) { invoke(); return Task.CompletedTask; }
    }
}

namespace Verse
{
    internal static class LongEventHandler { }
    internal static class StaticConstructorOnStartupUtility { public static bool coreStaticAssetsLoaded => true; }
    internal static class Current { public static string ProgramState => "Entry"; }
    internal static class Prefs { public static bool TextureCompression => true; }

    internal static class LoadedModManager
    {
        public static List<ModContentPack> RunningModsListForReading { get; } = new List<ModContentPack>();
    }

    internal sealed class ModContentPack
    {
        public string PackageId => "probe.mod";
        public string PackageIdPlayerFacing => PackageId;
        public string Name => PackageId;
        public BundleHolder assetBundles => null;
        private readonly ContentHolder<Texture2D> textures = new ContentHolder<Texture2D>();
        public ContentHolder<T> GetContentHolder<T>() => (ContentHolder<T>)(object)textures;
    }

    internal sealed class BundleHolder { public List<AssetBundle> loadedAssetBundles => null; }
    internal sealed class ContentHolder<T> { public Dictionary<string, T> contentList = new Dictionary<string, T>(); }
}

namespace UnityEngine
{
    internal class Texture
    {
        private static int next;
        private readonly int id = ++next;
        public int GetInstanceID() => id;
        public string name;
        public int width => 4;
        public int height => 4;
        public int mipmapCount => 1;
        public bool isReadable => true;
        public Experimental.Rendering.GraphicsFormat graphicsFormat => Experimental.Rendering.GraphicsFormat.Rgba;
        public Rendering.TextureDimension dimension => Rendering.TextureDimension.Tex2D;
    }

    internal sealed class Texture2D : Texture { }
    internal sealed class Texture2DArray : Texture { public int depth => 1; }
    internal sealed class Texture3D : Texture { public int depth => 1; }
    internal sealed class AssetBundle { public string[] GetAllAssetNames() => Array.Empty<string>(); }
    internal sealed class RenderTexture : Texture
    {
        public int volumeDepth => 1;
        public int antiAliasing => 1;
        public bool IsCreated() => true;
    }

    internal static class Resources
    {
        public static Texture[] Textures;
        public static T[] FindObjectsOfTypeAll<T>() => Textures.Cast<T>().ToArray();
    }

    internal static class Time { public static float realtimeSinceStartup => 1; }
    internal static class SystemInfo { public static int graphicsMemorySize => 1; }
}

namespace UnityEngine.Rendering
{
    internal enum TextureDimension { Tex2D, Cube, CubeArray, Tex2DArray, Tex3D }
}

namespace UnityEngine.Experimental.Rendering
{
    internal enum GraphicsFormat { None, Rgba }
}

namespace UnityEngine.Profiling
{
    internal static class Profiler { public static long GetRuntimeMemorySizeLong(Texture texture) => 64; }
}
