// Offline harness of JawaInstancedRoute (JawaFrameOrderRender.cs; RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK):
// the companion's capture renders through the engine's MeshBatchRenderer.RecordBatch, which sends every draw to DrawBatch, so an
// instanced draw (a fleck: smoke, glow) renders as one flat block. The route patches RecordBatch on the REAL engine here and reads
// the routing decision on real FinalDrawItem objects. No Vulkan device: nothing is drawn. Each unit prints "ok|FAIL <unit>: ...".
using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
using HarmonyLib;
using JawaBench.BridgeTools;
using Waylith.Rendering;

internal static class Program
{
    private static int _fails;

    private static void Check(bool cond, string unit, string msg)
    {
        Console.WriteLine((cond ? "ok   " : "FAIL ") + unit + ": " + msg);
        if (!cond) _fails++;
    }

    private static int Main()
    {
        string dir = Environment.GetEnvironmentVariable("JAWA_GAME_DIR");
        if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir)) { Console.WriteLine("UNMEASURED: JAWA_GAME_DIR unset or missing"); return 3; }
        // the engine's own dependencies (Brutal.*) load from the game folder, as in the game
        AssemblyLoadContext.Default.Resolving += (ctx, name) =>
        {
            string p = Path.Combine(dir, name.Name + ".dll");
            return File.Exists(p) ? ctx.LoadFromAssemblyPath(p) : null;
        };
        return Run();
    }

    private static FinalDrawItem Item(bool instanced)
    {
        var item = (FinalDrawItem)RuntimeHelpers.GetUninitializedObject(typeof(FinalDrawItem));
        if (instanced)
            typeof(FinalDrawItem).GetProperty("Instancing").GetSetMethod(true).Invoke(item, new object[] { InstancedDrawInfo.Direct(3, null) });
        return item;
    }

    // Reversing the branch preserves all three call counts but swaps the two draw paths.
    private static bool RoutesCorrectly(System.Collections.Generic.List<CodeInstruction> code)
    {
        int decision = code.FindIndex(ci => ci.Calls(typeof(JawaInstancedRoute).GetMethod(nameof(JawaInstancedRoute.UseInstanced))));
        if (decision < 0 || decision + 1 >= code.Count) return false;
        var branch = code[decision + 1];
        if ((branch.opcode != OpCodes.Brfalse && branch.opcode != OpCodes.Brfalse_S) || branch.operand is not Label plain)
            return false;

        int plainStart = code.FindIndex(ci => ci.labels.Contains(plain));
        int instancedCall = code.FindIndex(ci => ci.operand is MethodInfo m && m.Name == "DrawBatchInstanced");
        int plainCall = code.FindIndex(ci => ci.operand is MethodInfo m && m.Name == "DrawBatch");
        if (instancedCall <= decision + 1 || instancedCall >= plainStart || plainStart > plainCall) return false;

        var skip = code[instancedCall + 1];
        return (skip.opcode == OpCodes.Br || skip.opcode == OpCodes.Br_S) && skip.operand is Label end
            && code.FindIndex(ci => ci.labels.Contains(end)) > plainCall;
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static int Run()
    {
        string why = JawaInstancedRoute.Resolve();
        Check(why == null, "engine_methods_found", why ?? "DrawBatch and DrawBatchInstanced found on the engine's MeshBatchRenderer");

        FinalDrawItem inst = Item(true), plain = Item(false);
        JawaInstancedRoute.Active = false;
        Check(!JawaInstancedRoute.UseInstanced(inst), "route_off_outside_capture", "an instanced draw outside the capture keeps the engine's path");
        JawaInstancedRoute.Active = true;
        Check(JawaInstancedRoute.UseInstanced(inst), "route_instanced_in_capture", "an instanced draw in the capture goes to DrawBatchInstanced");
        Check(!JawaInstancedRoute.UseInstanced(plain), "route_plain_stays_plain", "a plain draw in the capture goes to DrawBatch");
        Check(!JawaInstancedRoute.UseInstanced(null), "route_null_stays_plain", "a null draw is never routed");
        JawaInstancedRoute.Active = false;

        JawaInstancedRoute.Install();
        Check(JawaInstancedRoute.Installed && JawaInstancedRoute.State == "installed", "patch_installs_on_engine", JawaInstancedRoute.State);

        MethodInfo record = AccessTools.Method(typeof(MeshBatchRenderer), "RecordBatch");
        var code = PatchProcessor.GetCurrentInstructions(record);
        int toInstanced = code.Count(ci => ci.operand is MethodInfo m && m.Name == "DrawBatchInstanced");
        int toPlain = code.Count(ci => ci.operand is MethodInfo m && m.Name == "DrawBatch");
        int toDecision = code.Count(ci => ci.operand is MethodInfo m && m.Name == nameof(JawaInstancedRoute.UseInstanced));
        Check(toInstanced == 1 && toPlain == 1 && toDecision == 1, "patched_recordbatch_calls_instanced",
            "patched RecordBatch calls DrawBatchInstanced " + toInstanced + ", DrawBatch " + toPlain + ", UseInstanced " + toDecision + " (want 1, 1, 1)");

        Check(RoutesCorrectly(code), "patched_recordbatch_branch_direction",
            "UseInstanced true calls DrawBatchInstanced and skips DrawBatch, false branches to DrawBatch");

        Console.WriteLine(_fails == 0 ? "ALL PASS" : _fails + " FAILED");
        return _fails == 0 ? 0 : 1;
    }
}
