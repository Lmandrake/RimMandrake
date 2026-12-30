"""Run the Deep light sampler and listen job against small stand-ins for the engine.

The fixture supplies source-specific glow buffers for a blocked and open torch.
It also starts a listen job before disabling the droid-pull setting.
Requires a local .NET SDK. No game process or Unity assembly is loaded.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

source = Path(__file__).resolve().parents[1] / "LanternDeeps/Source"
dark = (source / "MapComponent_LanternDeepDarkness.cs").read_text(encoding="utf-8")
part = dark[dark.index("\t\tprivate static readonly AccessTools.FieldRef<GlowGrid, HashSet"):dark.index("\t\tprivate static void DrawSomething")]
dead = (source / "RM_WorkingDead.cs").read_text(encoding="utf-8")
driver = dead[dead.index("    public class JobDriver_RM_Listen"):dead.index("    // ── Bridge proofs")]
stub = """
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RimMandrake.LanternDeeps;
namespace RimMandrake.LanternDeeps {
class MapComponent_LanternDeepDarkness {
    public Map map = new();
    INSERT_LIGHT
}
INSERT_JOB
}
class Program {
    static int Main() {
        int fails = 0;
        var component = new MapComponent_LanternDeepDarkness();
        var cell = new IntVec3(2);
        component.map.glowGrid.Torch(new Color32(0));
        if (component.BroughtLightAt(cell) != 0f) { Console.WriteLine("FAIL blocked torch counted on native-lit cell"); fails++; }
        component.map.glowGrid.Torch(new Color32(100));
        if (component.BroughtLightAt(cell) != 0.5f) { Console.WriteLine("FAIL unblocked torch did not count"); fails++; }
        var job = new JobDriver_RM_ListenToShardMind();
        job.Start();
        if (job.Failed()) { Console.WriteLine("FAIL listening with switch on"); fails++; }
        LanternDeepsSettings.shardMindDroidPullEnabled = false;
        if (!job.Failed()) { Console.WriteLine("FAIL active listening continued after switch off"); fails++; }
        if (fails == 0) Console.WriteLine("lanterndeeps runtime fixtures: OK");
        return fails == 0 ? 0 : 1;
    }
}
public class LanternDeepsSettings {
    public static bool safeLanternEnabled = true, shardMindDroidPullEnabled = true;
}
public struct IntVec3 {
    public int x;
    public IntVec3(int x) { this.x = x; }
    public float DistanceTo(IntVec3 other) => Math.Abs(x - other.x);
}
public class Faction { public static Faction OfPlayer = new(); }
public class ThingDef { public string defName = "TorchLamp"; }
public class Thing { public ThingDef def = new(); public Faction Faction = Faction.OfPlayer; public IntVec3 Position; public int thingIDNumber = 1; }
public class Plant : Thing {}
public class Building : Thing {}
public class Pawn : Thing { public Pather pather = new(); public Rotation rotationTracker = new(); }
public class Pather { public void StopDead() {} }
public class Rotation { public void FaceTarget(object target) {} }
public class CompGlower { public float GlowRadius = 8f; public Thing parent = new Building(); }
public class Map { public GlowGrid glowGrid = new(); }
public struct Color32 {
    public byte r, g, b;
    public Color32(byte strength) { r = g = b = strength; }
}
public struct Rect { public bool Contains(IntVec3 cell) => true; }
public struct GlowLight {
    public bool isTerrain;
    public int id, localGlowPoolIndex;
    public Rect AffectedRect => new();
    public int WorldToLocalIndex(in IntVec3 cell) => 0;
}
public struct LocalGlowArea { public Color32[] colors; }
public struct NativeList<T> {
    public T[] items;
    public bool IsCreated => items != null;
    public int Length => items.Length;
    public T this[int i] => items[i];
}
public class GlowGrid {
    public class GlowPool { public NativeList<LocalGlowArea> pool; }
    private HashSet<CompGlower> litGlowers = new() {
        new(),
        new() { parent = new Plant { thingIDNumber = 2, Faction = null } },
    };
    private NativeList<GlowLight> lights = new() { items = new[] {
        new GlowLight { id = 1 },
        new GlowLight { id = 2, localGlowPoolIndex = 1 },
    } };
    private GlowPool glowPool = new();
    public void Torch(Color32 contribution) {
        glowPool.pool.items = new[] {
            new LocalGlowArea { colors = new[] { contribution } },
            new LocalGlowArea { colors = new[] { new Color32(100) } },
        };
    }
    public float GroundGlowAt(IntVec3 cell) => 0.5f;
    public void GlowGridUpdate_First() {}
}
public static class AccessTools {
    public delegate ref F FieldRef<T,F>(T instance);
    public static FieldInfo Field(Type type, string name) => type.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
    public static FieldRef<T,F> FieldRefAccess<T,F>(string name) {
        var method = new System.Reflection.Emit.DynamicMethod("getref", typeof(F).MakeByRefType(), new[] { typeof(T) }, typeof(T), true);
        var il = method.GetILGenerator();
        il.Emit(System.Reflection.Emit.OpCodes.Ldarg_0);
        il.Emit(System.Reflection.Emit.OpCodes.Ldflda, Field(typeof(T), name));
        il.Emit(System.Reflection.Emit.OpCodes.Ret);
        return (FieldRef<T,F>)method.CreateDelegate(typeof(FieldRef<T,F>));
    }
}
public static class Mathf {
    public static float Max(float a, float b) => Math.Max(a, b);
    public static float Min(float a, float b) => Math.Min(a, b);
}
public class Job { public int expiryInterval = 2400; public object targetA; }
public enum TargetIndex { A }
public enum ToilCompleteMode { Delay }
public class Toil { public Action initAction, tickAction; public ToilCompleteMode defaultCompleteMode; public int defaultDuration; }
public static class ToilMaker { public static Toil MakeToil(string name) => new(); }
public abstract class JobDriver {
    protected Job job = new();
    protected Pawn pawn = new();
    protected List<Func<bool>> conditions = new();
    public void FailOnDespawnedOrNull(TargetIndex target) {}
    public void FailOn(Func<bool> condition) => conditions.Add(condition);
    public void Start() { _ = MakeNewToils().ToList(); }
    public bool Failed() => conditions.Any(condition => condition());
    public abstract bool TryMakePreToilReservations(bool errorOnFailed);
    protected abstract IEnumerable<Toil> MakeNewToils();
}
"""
def main():
    dotnet = shutil.which("dotnet") or str(Path.home() / ".dotnet/dotnet")
    env = dict(os.environ)
    env.setdefault("DOTNET_SYSTEM_GLOBALIZATION_INVARIANT", "1")
    version = subprocess.check_output([dotnet, "--version"], env=env, text=True).strip()
    framework = "net%s.0" % version.split(".")[0]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path / "Regression.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            f'<TargetFramework>{framework}</TargetFramework><OutputType>Exe</OutputType>'
            '</PropertyGroup></Project>', encoding="utf-8"
        )
        (path / "Program.cs").write_text(stub.replace("INSERT_LIGHT", part).replace("INSERT_JOB", driver), encoding="utf-8")
        (path / "Kernel.cs").write_text((source / "RM_DeepGroundKernel.cs").read_text(encoding="utf-8"), encoding="utf-8")
        return subprocess.call([dotnet, "run", "--project", str(path)], env=env)


if __name__ == "__main__":
    raise SystemExit(main())
