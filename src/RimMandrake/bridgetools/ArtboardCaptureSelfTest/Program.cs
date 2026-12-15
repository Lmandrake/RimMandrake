// Regression harness for JawaBenchArtboardTools.ArtboardCapture: target "frame", and target "texture", whose render must go
// through JawaFrameOrderRender (the queued draws in the game frame's order), never a bare Camera.Render(), and put every camera
// and target back when that render throws (RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS).
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using JawaBench.BridgeTools;
using RimBridgeServer.Sdk;
using UnityEngine;
using Verse;

internal static class Program
{
    private static readonly List<string> Failures = new List<string>();

    private static void Check(bool cond, string msg)
    {
        if (!cond)
        {
            Failures.Add(msg);
            Console.WriteLine("FAIL: " + msg);
        }
    }

    private static bool Near(float a, float b) => Math.Abs(a - b) < 1e-4f;

    private static bool PropBool(object obj, string name)
    {
        var p = obj?.GetType().GetProperty(name);
        return p != null && p.GetValue(obj) is bool b && b;
    }

    private static string PropStr(object obj, string name)
    {
        var p = obj?.GetType().GetProperty(name);
        return p?.GetValue(obj)?.ToString();
    }

    private static void ResetWorld(out Map map, out Camera mainCam, out Camera waterCam, out RenderTexture prevRt)
    {
        map = new Map();
        Find.CurrentMap = map;
        Find.CameraDriver = new CameraDriver();
        mainCam = new Camera();
        mainCam.transform.position = new Vector3(100f, 30f, 100f);
        mainCam.orthographicSize = 24f;
        Find.Camera = mainCam;

        waterCam = new Camera();
        waterCam.transform.position = new Vector3(100f, 15f, 100f);
        waterCam.orthographicSize = 24f;
        Current.ProgramState = ProgramState.Playing;
        Current.SubcameraDriver = new SubcameraDriver(waterCam);
        RimWorld.Planet.WorldRendererUtility.DrawingMap = true;

        Screen.width = 1920;
        Screen.height = 1080;
        Time.frameCount = 10;
        prevRt = new RenderTexture(1920, 1080, 24, RenderTextureFormat.ARGB32);
        RenderTexture.active = prevRt;
        Texture2D.ThrowOnReadPixels = false;
        Texture2D.CreatedCount = 0;
        Texture2D.DestroyedCount = 0;
        JawaFrameOrderRender.Reset();
    }

    private static void DriveToEndOfFrame(CameraDriver drv, out bool hitEndOfFrame)
    {
        hitEndOfFrame = false;
        var co = drv.LastCoroutine;
        if (co == null) return;
        for (int guard = 0; guard < 20; guard++)
        {
            if (!co.MoveNext()) return;
            if (co.Current is WaitForEndOfFrame) { hitEndOfFrame = true; return; }
            Time.frameCount++;
        }
    }

    private static void DriveToCompletion(CameraDriver drv)
    {
        var co = drv.LastCoroutine;
        if (co == null) return;
        for (int guard = 0; guard < 20; guard++)
        {
            if (!co.MoveNext()) return;
            if (!(co.Current is WaitForEndOfFrame)) Time.frameCount++;
        }
    }

    private static async Task<int> Main()
    {
        string tmpDir = Path.Combine(Path.GetTempPath(), "artboard_capture_selftest_" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(tmpDir);
        try
        {
            await TestWaterDepthAlignedAndRestored(tmpDir);
            await TestNullCameraFailsCleanlyAndDisarms(tmpDir);
            await TestMapChangeFailsCleanlyAndDoesNotWrite(tmpDir, afterEndOfFrame: false);
            await TestMapChangeFailsCleanlyAndDoesNotWrite(tmpDir, afterEndOfFrame: true);
            await TestStaleTokenAfterEndOfFrameDoesNotWrite(tmpDir);
            await TestReadPixelsExceptionCleansUpTextureAndState(tmpDir);
            await TestTextureRendersInFrameOrder(tmpDir);
            await TestTextureRenderThrowRestoresEverything(tmpDir);
            await TestVariantsMapChangeDoesNotRender(tmpDir, openWorldView: false);
            await TestVariantsMapChangeDoesNotRender(tmpDir, openWorldView: true);
            await TestTextureReadPixelsThrowDestroysTexture(tmpDir);
        }
        finally
        {
            try { Directory.Delete(tmpDir, true); } catch { }
        }

        if (Failures.Count > 0)
        {
            Console.WriteLine("FAILED: " + Failures.Count + " check(s)");
            return 1;
        }
        Console.WriteLine("PASS: all ArtboardCapture target=frame and target=texture regression checks passed");
        return 0;
    }

    private static async Task TestWaterDepthAlignedAndRestored(string tmpDir)
    {
        ResetWorld(out _, out var mainCam, out var waterCam, out var prevRt);
        string png = Path.Combine(tmpDir, "water_aligned.png");
        var ctx = new FakeContext();
        Task<object> task = JawaBenchTerrainTools.ArtboardCapture(
            ctx, CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64, path: png, frames: 2, target: "frame");

        DriveToEndOfFrame(Find.CameraDriver, out bool hitEof);
        Check(hitEof, "water test: coroutine must yield WaitForEndOfFrame");

        float wantCx = 26 + 9 / 2f;
        float wantCz = 136 + 9 / 2f;
        float wantSize = 9 / 2f * 1080f / (9 * 64);

        Check(Near(mainCam.transform.position.x, wantCx) && Near(mainCam.transform.position.z, wantCz),
            "water test: main camera positioned on rect at WaitForEndOfFrame");
        Check(Near(mainCam.orthographicSize, wantSize),
            "water test: main camera orthographicSize matches ppc at WaitForEndOfFrame");
        Check(Near(waterCam.transform.position.x, wantCx) && Near(waterCam.transform.position.z, wantCz) && Near(waterCam.transform.position.y, 15f),
            "water test: WaterDepth subcamera must be positioned on rect (keeping its y) at WaitForEndOfFrame, got " +
            waterCam.transform.position.x + "," + waterCam.transform.position.y + "," + waterCam.transform.position.z);
        Check(Near(waterCam.orthographicSize, wantSize),
            "water test: WaterDepth subcamera orthographicSize must match main camera at WaitForEndOfFrame, got " +
            waterCam.orthographicSize + " want " + wantSize);

        DriveToCompletion(Find.CameraDriver);
        object res = await task;
        Check(PropBool(res, "success"), "water test: capture must succeed");
        Check(File.Exists(png), "water test: PNG must be written");
        Check(Near(mainCam.transform.position.x, 100f) && Near(mainCam.transform.position.z, 100f) && Near(mainCam.orthographicSize, 24f),
            "water test: main camera must be restored after capture");
        Check(Near(waterCam.transform.position.x, 100f) && Near(waterCam.transform.position.y, 15f) && Near(waterCam.transform.position.z, 100f) && Near(waterCam.orthographicSize, 24f),
            "water test: WaterDepth subcamera must be restored after capture");
        Check(ReferenceEquals(RenderTexture.active, prevRt),
            "water test: RenderTexture.active must be restored after capture");
        Check(!JawaArtboardCapture.Armed, "water test: Armed must be cleared");
    }

    private static async Task TestNullCameraFailsCleanlyAndDisarms(string tmpDir)
    {
        ResetWorld(out _, out _, out _, out _);
        string png = Path.Combine(tmpDir, "null_cam.png");
        var ctx = new FakeContext();
        Task<object> task = JawaBenchTerrainTools.ArtboardCapture(
            ctx, CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64, path: png, frames: 2, timeoutMs: 1000, target: "frame");

        // Camera vanishes before render frame.
        Find.Camera = null;
        Exception threw = null;
        try { DriveToCompletion(Find.CameraDriver); }
        catch (Exception e) { threw = e; }

        Check(threw == null, "null camera: coroutine must not throw unhandled exception, threw " + threw?.GetType().Name);
        Check(!JawaArtboardCapture.Armed, "null camera: Armed must be cleared");
        if (task.IsCompleted)
        {
            object res = await task;
            Check(!PropBool(res, "success"), "null camera: result must report failure");
        }
        else
        {
            Check(false, "null camera: tcs must complete immediately instead of hanging until timeout");
            Interlocked.Increment(ref JawaArtboardCapture.Token);
            JawaArtboardCapture.Armed = false;
            typeof(JawaBenchTerrainTools).GetField("artboardBusy", BindingFlags.Static | BindingFlags.NonPublic)?.SetValue(null, false);
        }

        // Verify a subsequent capture is not blocked by leaked artboardBusy.
        ResetWorld(out _, out _, out _, out _);
        string png2 = Path.Combine(tmpDir, "after_null_cam.png");
        Task<object> task2 = JawaBenchTerrainTools.ArtboardCapture(
            ctx, CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64, path: png2, frames: 2, target: "frame");
        DriveToCompletion(Find.CameraDriver);
        object res2 = await task2;
        Check(PropBool(res2, "success"), "null camera: subsequent capture must not be blocked by artboardBusy, got " + PropStr(res2, "error"));
    }

    private static async Task TestMapChangeFailsCleanlyAndDoesNotWrite(string tmpDir, bool afterEndOfFrame)
    {
        ResetWorld(out _, out _, out _, out _);
        string phase = afterEndOfFrame ? "after_end_of_frame" : "before_end_of_frame";
        string png = Path.Combine(tmpDir, $"map_changed_{phase}.png");
        var ctx = new FakeContext();
        Task<object> task = JawaBenchTerrainTools.ArtboardCapture(
            ctx, CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64, path: png, frames: 2, target: "frame");

        if (afterEndOfFrame)
        {
            DriveToEndOfFrame(Find.CameraDriver, out bool hitEof);
            Check(hitEof, "map change: coroutine must reach WaitForEndOfFrame");
        }

        Find.CurrentMap = new Map();
        DriveToCompletion(Find.CameraDriver);
        object res = await task;
        Check(!PropBool(res, "success"), "map change: capture must fail when current map changed");
        Check(!File.Exists(png), "map change: PNG must not be written");
        Check(!JawaArtboardCapture.Armed, "map change: Armed must be cleared");
    }

    private static async Task TestStaleTokenAfterEndOfFrameDoesNotWrite(string tmpDir)
    {
        ResetWorld(out _, out var mainCam, out var waterCam, out var prevRt);
        string png = Path.Combine(tmpDir, "stale_token.png");
        var ctx = new FakeContext();
        Task<object> task = JawaBenchTerrainTools.ArtboardCapture(
            ctx, CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64, path: png, frames: 2, target: "frame");

        DriveToEndOfFrame(Find.CameraDriver, out bool hitEof);
        Check(hitEof, "stale token: coroutine must reach WaitForEndOfFrame");

        // Simulate caller timeout disarm between camera move and WaitForEndOfFrame resume.
        Interlocked.Increment(ref JawaArtboardCapture.Token);
        JawaArtboardCapture.Armed = false;
        typeof(JawaBenchTerrainTools).GetField("artboardBusy", BindingFlags.Static | BindingFlags.NonPublic)?.SetValue(null, false);

        DriveToCompletion(Find.CameraDriver);
        await task;
        Check(!File.Exists(png), "stale token: timed-out capture must not write PNG after WaitForEndOfFrame");
        Check(Near(mainCam.transform.position.x, 100f) && Near(mainCam.orthographicSize, 24f),
            "stale token: main camera must still be restored");
        Check(Near(waterCam.transform.position.x, 100f) && Near(waterCam.orthographicSize, 24f),
            "stale token: WaterDepth subcamera must still be restored");
        Check(ReferenceEquals(RenderTexture.active, prevRt),
            "stale token: RenderTexture.active must still be restored");
    }

    private static async Task TestReadPixelsExceptionCleansUpTextureAndState(string tmpDir)
    {
        ResetWorld(out _, out var mainCam, out var waterCam, out var prevRt);
        Texture2D.ThrowOnReadPixels = true;
        string png = Path.Combine(tmpDir, "readpixels_fail.png");
        var ctx = new FakeContext();
        Task<object> task = JawaBenchTerrainTools.ArtboardCapture(
            ctx, CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64, path: png, frames: 2, target: "frame");

        DriveToCompletion(Find.CameraDriver);
        object res = await task;
        Check(!PropBool(res, "success"), "readpixels fail: capture must report failure");
        Check(Texture2D.CreatedCount > 0 && Texture2D.DestroyedCount == Texture2D.CreatedCount,
            "readpixels fail: Texture2D must be destroyed in finally (created=" + Texture2D.CreatedCount + ", destroyed=" + Texture2D.DestroyedCount + ")");
        Check(Near(mainCam.transform.position.x, 100f) && Near(mainCam.orthographicSize, 24f),
            "readpixels fail: main camera must be restored");
        Check(Near(waterCam.transform.position.x, 100f) && Near(waterCam.orthographicSize, 24f),
            "readpixels fail: WaterDepth subcamera must be restored");
        Check(ReferenceEquals(RenderTexture.active, prevRt),
            "readpixels fail: RenderTexture.active must be restored");
        Check(!JawaArtboardCapture.Armed, "readpixels fail: Armed must be cleared");
    }
    private static async Task TestTextureRendersInFrameOrder(string tmpDir)
    {
        ResetWorld(out _, out var mainCam, out var waterCam, out var prevRt);
        string png = Path.Combine(tmpDir, "texture_frame_order.png");
        var ctx = new FakeContext();
        Task<object> task = JawaBenchTerrainTools.ArtboardCapture(
            ctx, CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64, path: png, frames: 2, target: "texture");
        DriveToCompletion(Find.CameraDriver);
        object res = await task;
        Check(PropBool(res, "success"), "texture: capture must succeed, got " + PropStr(res, "error"));
        Check(File.Exists(png), "texture: PNG must be written");
        Check(JawaFrameOrderRender.Calls == 1 && ReferenceEquals(JawaFrameOrderRender.LastCamera, mainCam),
            "texture: the main camera must render once through JawaFrameOrderRender, got " + JawaFrameOrderRender.Calls);
        Check(JawaFrameOrderRender.DepthRankAtRender, "texture: must use transparent depth ranks");
        Check(!JawaFrameOrderRender.KeepGrabAtRender, "texture: must leave out scene-grab draws");
        Check(mainCam.RenderCalls == 0, "texture: the main camera must never Camera.Render() (raw submission order), got " + mainCam.RenderCalls);
        Check(waterCam.RenderCalls == 1, "texture: the WaterDepth subcamera must render once first, got " + waterCam.RenderCalls);
        Check(JawaFrameOrderRender.TargetAtRender != null && JawaFrameOrderRender.SizeAtRender == 9 / 2f,
            "texture: the main camera must hold the RenderTexture and the rect's size while it renders");
        Check(Near(mainCam.transform.position.x, 100f) && Near(mainCam.orthographicSize, 24f) && mainCam.targetTexture == null,
            "texture: main camera must be restored after capture");
        Check(ReferenceEquals(RenderTexture.active, prevRt), "texture: RenderTexture.active must be restored");
        Check(Texture2D.CreatedCount == 1 && Texture2D.DestroyedCount == 1, "texture: the read-back Texture2D must be destroyed");
        Check(!JawaArtboardCapture.Armed, "texture: Armed must be cleared");
    }

    private static async Task TestVariantsMapChangeDoesNotRender(string tmpDir, bool openWorldView)
    {
        ResetWorld(out _, out var mainCam, out var waterCam, out _);
        string prefix = openWorldView ? "variants_world_view" : "variants_map_changed";
        Task<object> task = JawaBenchTerrainTools.ArtboardVariants(
            new FakeContext(), CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64,
            dir: tmpDir, prefix: prefix, variants: "framesort", frames: 4);
        Check(JawaArtboardCapture.Armed, prefix + ": variants must arm before the view changes");
        var driver = Find.CameraDriver;
        Check(driver.LastCoroutine.MoveNext(), prefix + ": variants must wait for a frame");
        if (openWorldView)
            RimWorld.Planet.WorldRendererUtility.DrawingMap = false;
        else
            Find.CurrentMap = new Map();
        DriveToCompletion(driver);
        object res = await task;
        Check(!PropBool(res, "success"), prefix + ": variants must refuse after the map view changes");
        Check(!File.Exists(Path.Combine(tmpDir, prefix + "_framesort.png")), prefix + ": no PNG may be written");
        Check(JawaFrameOrderRender.Calls == 0 && mainCam.RenderCalls == 0 && waterCam.RenderCalls == 0,
            prefix + ": neither camera may render");
        Check(!JawaArtboardCapture.Armed, prefix + ": Armed must be cleared");

        RimWorld.Planet.WorldRendererUtility.DrawingMap = true;
        Task<object> retry = JawaBenchTerrainTools.ArtboardVariants(
            new FakeContext(), CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64,
            dir: tmpDir, prefix: prefix + "_retry", variants: "framesort", frames: 4);
        DriveToCompletion(driver);
        Check(PropBool(await retry, "success"), prefix + ": variants must accept a new capture");
        Check(File.Exists(Path.Combine(tmpDir, prefix + "_retry_framesort.png")), prefix + ": retry must write a PNG");
    }

    private static async Task TestTextureRenderThrowRestoresEverything(string tmpDir)
    {
        ResetWorld(out _, out var mainCam, out var waterCam, out var prevRt);
        JawaFrameOrderRender.Throw = true;
        string png = Path.Combine(tmpDir, "texture_render_throws.png");
        var ctx = new FakeContext();
        Task<object> task = JawaBenchTerrainTools.ArtboardCapture(
            ctx, CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64, path: png, frames: 2, target: "texture");
        DriveToCompletion(Find.CameraDriver);
        object res = await task;
        Check(!PropBool(res, "success"), "texture throw: capture must report failure");
        Check(!File.Exists(png), "texture throw: no PNG may be written");
        Check(Near(mainCam.transform.position.x, 100f) && Near(mainCam.orthographicSize, 24f) && mainCam.targetTexture == null,
            "texture throw: main camera must be restored");
        Check(Near(waterCam.transform.position.x, 100f) && Near(waterCam.orthographicSize, 24f),
            "texture throw: WaterDepth subcamera must be restored");
        Check(ReferenceEquals(RenderTexture.active, prevRt), "texture throw: RenderTexture.active must be restored");
        Check(Texture2D.DestroyedCount == Texture2D.CreatedCount, "texture throw: no Texture2D may leak");
        Check(!JawaArtboardCapture.Armed, "texture throw: Armed must be cleared");
    }
    private static async Task TestTextureReadPixelsThrowDestroysTexture(string tmpDir)
    {
        ResetWorld(out _, out var mainCam, out _, out var prevRt);
        Texture2D.ThrowOnReadPixels = true;
        string png = Path.Combine(tmpDir, "texture_readpixels_throws.png");
        var ctx = new FakeContext();
        Task<object> task = JawaBenchTerrainTools.ArtboardCapture(
            ctx, CancellationToken.None, x: 26, z: 136, w: 9, h: 9, ppc: 64, path: png, frames: 2, target: "texture");
        DriveToCompletion(Find.CameraDriver);
        object res = await task;
        Check(!PropBool(res, "success"), "texture readpixels throw: capture must report failure");
        Check(Texture2D.CreatedCount == 1 && Texture2D.DestroyedCount == 1,
            "texture readpixels throw: the Texture2D must be destroyed (created=" + Texture2D.CreatedCount + ", destroyed=" + Texture2D.DestroyedCount + ")");
        Check(Near(mainCam.transform.position.x, 100f) && mainCam.targetTexture == null, "texture readpixels throw: main camera must be restored");
        Check(ReferenceEquals(RenderTexture.active, prevRt), "texture readpixels throw: RenderTexture.active must be restored");
    }
}

// The frame-order renderer of the companion (JawaFrameOrderRender.cs) reads the 1.7 engine's draw queue, which this harness
// has not: its stand-in records the call and the camera's state at that moment.
namespace JawaBench.BridgeTools
{
    internal static class JawaFrameOrderRender
    {
        public static int Calls;
        public static bool Throw;
        public static UnityEngine.Camera LastCamera;
        public static UnityEngine.RenderTexture TargetAtRender;
        public static float SizeAtRender;
        public static bool DepthRankAtRender;
        public static bool KeepGrabAtRender;
        internal static List<string> LastGrabSkipped = new List<string>();
        internal static int QueueOf(in Waylith.Rendering.MeshDrawCommand command) => 0;
        public static void Reset() { Calls = 0; Throw = false; LastCamera = null; TargetAtRender = null; SizeAtRender = 0f; DepthRankAtRender = false; KeepGrabAtRender = false; }
        internal static int Render(UnityEngine.Camera c, bool depthRank = true, bool keepGrab = false)
        {
            Calls++;
            LastCamera = c;
            TargetAtRender = c.targetTexture;
            SizeAtRender = c.orthographicSize;
            DepthRankAtRender = depthRank;
            KeepGrabAtRender = keepGrab;
            if (Throw) throw new InvalidOperationException("simulated frame-order render failure");
            return 7;
        }
    }
}

// ── Minimal stubs for HarmonyLib, RimBridgeServer.Sdk, UnityEngine, RimWorld, Verse ──

namespace Waylith.Rendering
{
    public struct MeshDrawCommand { }
    public static class MeshDrawSubmission
    {
        public static void CopyPendingCommands(List<MeshDrawCommand> commands, int cullingMask) { }
    }
}

namespace HarmonyLib
{
    public static class AccessTools
    {
        public static MethodInfo PropertyGetter(Type t, string name) => t?.GetProperty(name)?.GetGetMethod();
    }
    public class HarmonyMethod { public HarmonyMethod(MethodInfo m) { } }
    public class Harmony
    {
        public Harmony(string id) { }
        public void Patch(MethodInfo orig, HarmonyMethod postfix = null) { }
    }
}

namespace RimBridgeServer.Sdk
{
    public sealed class ToolAttribute : Attribute
    {
        public ToolAttribute(string name) { }
        public string Description { get; set; }
        public string ResultDescription { get; set; }
    }
    public sealed class ToolParameterAttribute : Attribute
    {
        public string Description { get; set; }
        public string DefaultValue { get; set; }
    }
    public interface IRimBridgeContext { MainThread MainThread { get; } }
    public sealed class MainThread
    {
        public Task<T> InvokeAsync<T>(Func<T> body) => Task.FromResult(body());
        public Task<T> InvokeAsync<T>(Func<T> body, CancellationToken ct) => Task.FromResult(body());
        public Task InvokeAsync(Action body) { body(); return Task.CompletedTask; }
        public Task InvokeAsync(Action body, CancellationToken ct) { body(); return Task.CompletedTask; }
    }
    public sealed class FakeContext : IRimBridgeContext { public MainThread MainThread { get; } = new MainThread(); }
}

namespace UnityEngine
{
    public struct Vector2
    {
        public float x, y;
        public Vector2(float x, float y) { this.x = x; this.y = y; }
        public static Vector2 one => new Vector2(1f, 1f);
    }
    public struct Vector3
    {
        public float x, y, z;
        public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }
        public static Vector3 zero => new Vector3(0f, 0f, 0f);
        public static bool operator ==(Vector3 a, Vector3 b) => a.x == b.x && a.y == b.y && a.z == b.z;
        public static bool operator !=(Vector3 a, Vector3 b) => !(a == b);
        public override bool Equals(object o) => o is Vector3 v && this == v;
        public override int GetHashCode() => HashCode.Combine(x, y, z);
    }
    public struct Rect
    {
        public float x, y, width, height;
        public Rect(float x, float y, float w, float h) { this.x = x; this.y = y; width = w; height = h; }
    }
    public class Transform { public Vector3 position, eulerAngles; }
    public class Object
    {
        public static void Destroy(Object obj)
        {
            if (obj is Texture2D) Texture2D.DestroyedCount++;
        }
    }
    public enum RenderTextureFormat { ARGB32 }
    public class RenderTexture : Object
    {
        public static RenderTexture active;
        public int antiAliasing;
        public RenderTexture(int w, int h, int depth, RenderTextureFormat fmt) { }
        public void Create() { }
        public void Release() { }
    }
    public enum TextureFormat { RGB24 }
    public class Texture2D : Object
    {
        public static bool ThrowOnReadPixels;
        public static int CreatedCount;
        public static int DestroyedCount;
        public Texture2D(int w, int h, TextureFormat fmt, bool mip) { CreatedCount++; }
        public void ReadPixels(Rect source, int destX, int destY)
        {
            if (ThrowOnReadPixels) throw new InvalidOperationException("simulated ReadPixels failure");
        }
        public void Apply(bool updateMipmaps) { }
        public byte[] EncodeToPNG() => new byte[] { 0x89, 0x50, 0x4E, 0x47 };
    }
    public class Camera
    {
        public Transform transform { get; } = new Transform();
        public float orthographicSize;
        public int clearFlags, cullingMask;
        public bool orthographic;
        public float nearClipPlane, farClipPlane;
        public float aspect;
        public RenderTexture targetTexture;
        public int RenderCalls;
        public void Render() { RenderCalls++; }
        public void ResetAspect() { }
    }
    public static class Screen { public static int width = 1920, height = 1080; }
    public static class Time { public static int frameCount; }
    public sealed class WaitForEndOfFrame { }
}

namespace RimWorld.Planet
{
    public static class WorldRendererUtility { public static bool DrawingMap = true; }
}

namespace RimWorld
{
    public class Faction { public static Faction OfPlayer { get; } = new Faction(); }
    public class Plant : Verse.Thing { public float Growth; }
    public class Blueprint : Verse.Thing { }
    public class Frame : Verse.Thing { }
    public class Filth : Verse.Thing { }
    public class JobDef { }
    public static class JobDefOf { public static JobDef Wait { get; } = new JobDef(); }
    public class SubcameraDef { }
    public static class SubcameraDefOf { public static SubcameraDef WaterDepth { get; } = new SubcameraDef(); }
    public static class GenStuff { public static Verse.ThingDef DefaultStuffFor(Verse.ThingDef td) => null; }
}

namespace Verse.AI
{
    public class Job { }
    public enum JobCondition { InterruptForced }
    public static class JobMaker { public static Job MakeJob(RimWorld.JobDef def, int expiry) => new Job(); }
    public class Pawn_JobTracker { public void StartJob(Job j, JobCondition c) { } }
}

namespace Verse
{
    public enum ProgramState { Entry, Playing }
    public enum TimeSpeed { Paused }
    public enum ThingCategory { None, Plant }
    public enum Traversability { Standable, Impassable }
    public enum DestroyMode { Vanish }
    public enum WipeMode { FullRefund, Vanish }
    public struct IntVec3
    {
        public int x, y, z;
        public IntVec3(int x, int y, int z) { this.x = x; this.y = y; this.z = z; }
        public static bool operator ==(IntVec3 a, IntVec3 b) => a.x == b.x && a.y == b.y && a.z == b.z;
        public static bool operator !=(IntVec3 a, IntVec3 b) => !(a == b);
        public override bool Equals(object o) => o is IntVec3 v && this == v;
        public override int GetHashCode() => HashCode.Combine(x, y, z);
        public List<Thing> GetThingList(Map m) => new List<Thing>();
        public Building GetEdifice(Map m) => null;
        public bool Standable(Map m) => true;
        public Pawn GetFirstPawn(Map m) => null;
    }
    public struct Rot4
    {
        public bool IsHorizontal => false;
        public string ToStringHuman() => "South";
    }
    public struct CellRect : IEnumerable<IntVec3>
    {
        public int minX, minZ, maxX, maxZ;
        public int Width => maxX - minX + 1;
        public int Height => maxZ - minZ + 1;
        public int Area => Width * Height;
        public static CellRect Empty => new CellRect(0, 0, 0, 0);
        public CellRect(int x, int z, int w, int h) { minX = x; minZ = z; maxX = x + w - 1; maxZ = z + h - 1; }
        public bool InBounds(Map m) => minX >= 0 && minZ >= 0 && maxX < m.Size.x && maxZ < m.Size.z;
        public CellRect ClipInsideMap(Map m) => this;
        public CellRect Encapsulate(CellRect o) => this;
        public IEnumerable<IntVec3> Cells
        {
            get
            {
                for (int cz = minZ; cz <= maxZ; cz++)
                    for (int cx = minX; cx <= maxX; cx++)
                        yield return new IntVec3(cx, 0, cz);
            }
        }
        public IEnumerator<IntVec3> GetEnumerator() => Cells.GetEnumerator();
        IEnumerator IEnumerable.GetEnumerator() => GetEnumerator();
    }
    public class Def { public string defName; }
    public class TerrainDef : Def { }
    public class ThingDef : Def
    {
        public ThingCategory category;
        public bool MadeFromStuff;
        public IntVec2 size = new IntVec2(1, 1);
        public Traversability passability;
        public bool rotatable;
    }
    public struct IntVec2 { public int x, z; public IntVec2(int x, int z) { this.x = x; this.z = z; } }
    public class PawnKindDef : Def { }
    public static class DefDatabase<T> where T : Def { public static T GetNamedSilentFail(string name) => null; }
    public class GraphicData { public Vector2 drawSize = Vector2.one; }
    public class Graphic { public Vector2 drawSize = Vector2.one; }
    public class PawnKindLifeStage { public GraphicData bodyGraphicData; }
    public class Pawn_AgeTracker { public PawnKindLifeStage CurKindLifeStage; }
    public class RaceProperties { public bool Humanlike; }
    public class Pawn_EquipmentTracker { public void DestroyAllEquipment() { } }
    public class Thing
    {
        public ThingDef def = new ThingDef();
        public RimWorld.Faction Faction;
        public IntVec3 Position;
        public Rot4 Rotation;
        public bool Destroyed;
        public bool Spawned;
        public string ThingID = "T1";
        public int thingIDNumber;
        public Vector3 DrawPos;
        public Graphic Graphic;
        public void Destroy(DestroyMode mode) { Destroyed = true; }
    }
    public class Building : Thing { }
    public class Mote : Thing { }
    public class Pawn : Thing
    {
        public string LabelShortCap = "Pawn";
        public Pawn_AgeTracker ageTracker;
        public RaceProperties RaceProps = new RaceProperties();
        public Pawn_EquipmentTracker equipment;
        public AI.Pawn_JobTracker jobs;
        public bool HostileTo(RimWorld.Faction f) => false;
    }
    public struct PawnGenerationRequest
    {
        public PawnGenerationRequest(PawnKindDef pk, RimWorld.Faction f, bool forceGenerateNewPawn = false) { }
    }
    public static class PawnGenerator { public static Pawn GeneratePawn(PawnGenerationRequest r) => new Pawn(); }
    public static class ThingMaker { public static Thing MakeThing(ThingDef td, ThingDef stuff) => new Thing { def = td }; }
    public static class GenAdj { public static CellRect OccupiedRect(IntVec3 c, Rot4 r, IntVec2 s) => new CellRect(c.x, c.z, s.x, s.z); }
    public static class GenSpawn { public static Thing Spawn(Thing t, IntVec3 c, Map m, Rot4 r, WipeMode w, bool respawningAfterLoad) => t; }
    public class MapPawns { public List<Pawn> AllPawnsSpawned { get; } = new List<Pawn>(); }
    public class RoofGrid { public void SetRoof(IntVec3 c, object r) { } public bool Roofed(IntVec3 c) => false; }
    public class SnowGrid { public void SetDepth(IntVec3 c, float d) { } }
    public class FogGrid { public bool IsFogged(IntVec3 c) => false; public void Unfog(IntVec3 c) { } }
    public class TerrainGrid
    {
        public TerrainDef TerrainAt(IntVec3 c) => null;
        public TerrainDef TempTerrainAt(IntVec3 c) => null;
        public void RemoveTempTerrain(IntVec3 c) { }
        public void SetTerrain(IntVec3 c, TerrainDef d) { }
    }
    public class SkyManager { public float CurSkyGlow => 1f; }
    public class Map
    {
        public IntVec3 Size { get; } = new IntVec3(250, 1, 250);
        public MapPawns mapPawns { get; } = new MapPawns();
        public RoofGrid roofGrid { get; } = new RoofGrid();
        public SnowGrid snowGrid { get; } = new SnowGrid();
        public FogGrid fogGrid { get; } = new FogGrid();
        public TerrainGrid terrainGrid { get; } = new TerrainGrid();
        public SkyManager skyManager { get; } = new SkyManager();
    }
    public class Selector { public void ClearSelection() { } }
    public class TickManager { public TimeSpeed CurTimeSpeed; public bool Paused => CurTimeSpeed == TimeSpeed.Paused; }
    public class CameraDriver
    {
        public CellRect CurrentViewRect => new CellRect(0, 0, 10, 10);
        public IEnumerator LastCoroutine { get; private set; }
        public void StartCoroutine(IEnumerator co) { LastCoroutine = co; }
    }
    public class SubcameraDriver
    {
        private readonly Camera _water;
        public SubcameraDriver(Camera water) { _water = water; }
        public Camera GetSubcamera(RimWorld.SubcameraDef def) => ReferenceEquals(def, RimWorld.SubcameraDefOf.WaterDepth) ? _water : null;
    }
    public static class Current
    {
        public static ProgramState ProgramState = ProgramState.Playing;
        public static SubcameraDriver SubcameraDriver;
    }
    public static class Find
    {
        public static Map CurrentMap;
        public static Camera Camera;
        public static CameraDriver CameraDriver;
        public static Selector Selector { get; } = new Selector();
        public static TickManager TickManager { get; } = new TickManager();
    }
}

namespace JawaBench.BridgeTools
{
    public enum JawaBenchSafetyCore { Test, Campaign }
    public static class JawaBenchCompanionSafety
    {
        public static JawaBenchSafetyCore Effective(out string why, out string src) { why = ""; src = ""; return JawaBenchSafetyCore.Test; }
    }
    public sealed partial class JawaBenchTerrainTools
    {
        private const int MaxOps = 1000;
        private static object Fail(string msg, object extra = null) => new { success = false, error = msg, extra };
        private static int TicksGameSafe() => 1234;
        private static object ResolveExcavationComponent(Map m, out Type t, out string err) { t = null; err = null; return null; }
        private static object QCall(object target, string name, params object[] args) => 0;
        private static Def QFluid(string name) => new Def { defName = name };
        private static List<string> DefSuggestions<T>(string name) => new List<string>();
        private static bool TryRot(string s, out Rot4 r) { r = default; return true; }
    }
}
