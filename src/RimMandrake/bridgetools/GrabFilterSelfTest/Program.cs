// Offline harness of JawaFrameOrderRender.LeaveOutGrab (RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK): the
// off-screen capture leaves out each draw whose shader samples a scene grab (Shader.SceneGrab), because the texture renderer
// records no grab and such a draw paints a patch of the main frame's last grab over the rect. The draws here are REAL engine
// objects (Waylith.dll: MeshDrawCommand, Material, Shader, SceneGrabPoint), made without a device: no constructor that needs
// one runs; their fields are set as the engine's own constructors set them. Each unit prints "ok|FAIL <unit>: ...".
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Numerics;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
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
        AssemblyLoadContext.Default.Resolving += (ctx, name) =>
        {
            string p = Path.Combine(dir, name.Name + ".dll");
            return File.Exists(p) ? ctx.LoadFromAssemblyPath(p) : null;
        };
        return Run();
    }

    private static void Set(object o, string field, object value)
    {
        FieldInfo f = null;
        for (Type t = o.GetType(); t != null && f == null; t = t.BaseType)
            f = t.GetField(field, BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public);
        if (f == null) throw new MissingFieldException(o.GetType().Name, field);
        f.SetValue(o, value);
    }

    private static T Make<T>() => (T)RuntimeHelpers.GetUninitializedObject(typeof(T));

    /// <summary>A shader named key; grab: the scene grab it samples, or null for none (resolved, as Shader.SceneGrab caches it).</summary>
    private static Shader MakeShader(string key, string grab)
    {
        var sh = Make<Shader>();
        Set(sh, "<Key>k__BackingField", key);
        SceneGrabPoint point = null;
        if (grab != null)
        {
            point = Make<SceneGrabPoint>();
            Set(point, "<Name>k__BackingField", grab);
        }
        Set(sh, "sceneGrabPoint", point);
        Set(sh, "sceneGrabResolved", true);
        return sh;
    }

    private static Material MakeMaterial(string name, Shader shader)
    {
        var m = Make<Material>();
        Set(m, "debugName", name);
        Set(m, "shader", shader);
        return m;
    }

    private static MeshDrawCommand Draw(Material m) => new MeshDrawCommand(null, m, default, Matrix4x4.Identity, 0);

    [MethodImpl(MethodImplOptions.NoInlining)]
    private static int Run()
    {
        var plainShader = MakeShader("Transparent", null);
        var heatShader = MakeShader("MoteHeatDistortion", "Distortion");
        Material ground = MakeMaterial("Ground", plainShader), smoke = MakeMaterial("Smoke", plainShader);
        Material heat = MakeMaterial("MoteHeatDistortion_HeatDistortion", heatShader);
        Material noShader = MakeMaterial("NoShader", null);

        Check(JawaFrameOrderRender.GrabOf(Draw(heat)) == "Distortion" && JawaFrameOrderRender.GrabOf(Draw(ground)) == null,
            "grab_read_from_shader", "GrabOf reads the shader's scene grab: heat " + JawaFrameOrderRender.GrabOf(Draw(heat)) +
            ", ground " + (JawaFrameOrderRender.GrabOf(Draw(ground)) ?? "none"));

        var pending = new List<MeshDrawCommand> { Draw(ground), Draw(heat), Draw(smoke), Draw(heat), Draw(noShader) };
        var kept = JawaFrameOrderRender.LeaveOutGrab(pending, false, out List<string> skipped);
        string names = string.Join(",", kept.Select(d => d.Material?.DebugName));
        Check(names == "Ground,Smoke,NoShader", "grab_draw_left_out", "kept " + names + " (want Ground,Smoke,NoShader, in order)");
        Check(skipped.Count == 1 && skipped[0] == "MoteHeatDistortion_HeatDistortion (shader MoteHeatDistortion, grab Distortion) x2",
            "skipped_named_and_counted", "skipped [" + string.Join("; ", skipped) + "]");

        var expected = pending.ToArray();
        var all = JawaFrameOrderRender.LeaveOutGrab(pending, true, out List<string> none);
        Check(all.SequenceEqual(expected) && none.Count == 0, "keepgrab_keeps_every_draw",
            "keepGrab kept " + string.Join(",", all.Select(d => d.Material?.DebugName)) + ", skipped " + none.Count);

        var empty = JawaFrameOrderRender.LeaveOutGrab(new List<MeshDrawCommand>(), false, out List<string> e2);
        Check(empty.Count == 0 && e2.Count == 0, "no_draws_no_skips", "an empty frame gives nothing");

        Console.WriteLine(_fails == 0 ? "ALL PASS" : _fails + " FAILED");
        return _fails == 0 ? 0 : 1;
    }
}
