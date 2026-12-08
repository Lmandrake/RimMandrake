using System;
using System.Diagnostics;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using RimBridgeServer.Sdk;

namespace JawaBench.BridgeTools
{
    // jawa/render_state -- does the game window draw frames now, and if not, why.
    // Why (RIMMANDRAKE_FIX_STEVE_TWO_SCREENSHOT_NEVER_WRITTEN_ON_WAYLITH): on RimWorld 1.7 (the Waylith host) a screenshot is
    // written only from a RENDERED frame (UnityStubs ScreenCapture -> RimWorldWaylith.Rendering.ScreenCaptureFeature,
    // armed in FrameRenderer.CaptureFrame). Waylith.EngineApplication.RunFrame renders only while IWindow.ShouldPresent
    // (surface, non-zero size, not occluded) and still runs the game update when it does not, so Root.Update keeps 60/s
    // while rimworld/screenshot_cell_rect times out ("Timed out waiting for RimWorld to finish writing the screenshot file",
    // Steve1 and Steve2 2026-12-05..07). Win32Window.UpdateOcclusion calls the window occluded when it is minimized
    // (IsIconic), the session is locked, the console display is off, or the shell cloaks it (another virtual desktop).
    // All read from Waylith.dll / Waylith.Windowing.dll decompiled 2026-12-08. Reflection only: a 1.6 (Unity) game has no
    // Waylith types and answers engine 'unity' with presenting null.
    public sealed partial class JawaBenchTerrainTools
    {
        [DllImport("user32.dll")] private static extern bool IsIconic(IntPtr hWnd);
        [DllImport("dwmapi.dll")] private static extern int DwmGetWindowAttribute(IntPtr hwnd, int attr, out uint value, int size);

        [Tool(
            "jawa/render_state",
            Description =
                "READ ONLY. Whether the game window draws frames now and, when it does not, why: minimized, session " +
                "locked, console display off, or cloaked by the shell (another virtual desktop). On RimWorld 1.7 (Waylith) " +
                "a window that does not present runs the game update but renders nothing, so rimworld/screenshot_cell_rect " +
                "and rimworld/take_screenshot time out. A 1.6 (Unity) game answers engine 'unity' and presenting null.",
            ResultDescription =
                "success, pid (the game process), engine ('waylith'|'unity'), presenting (bool or null: could not look), occluded, surfaceZero, " +
                "focused, minimized, sessionLocked, displayOff, cloaked (each bool or null: could not look), " +
                "noRenderForSeconds (null while it renders), reasons[] (the true causes by name), readErrors[].")]
        public static async Task<object> RenderState(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken)
        {
            return await ctx.MainThread.InvokeAsync<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                var errors = new System.Collections.Generic.List<string>();
                var appType = Type.GetType("Waylith.EngineApplication, Waylith");
                if (appType == null)
                    return new { success = true, pid = Process.GetCurrentProcess().Id, engine = "unity", presenting = (bool?)null,
                                 reasons = new string[0], readErrors = errors };
                const BindingFlags Any = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static;
                object app = null, window = null, platform = null;
                bool? presenting = null, occluded = null, focused = null, surfaceZero = null;
                bool? minimized = null, locked = null, displayOff = null, cloaked = null;
                double? noRenderFor = null;
                try { app = appType.GetProperty("Instance", Any)?.GetValue(null); }
                catch (Exception ex) { errors.Add("EngineApplication.Instance: " + ex.GetType().Name + ": " + ex.Message); }
                if (app != null)
                {
                    try { window = appType.GetProperty("Window", Any)?.GetValue(app); }
                    catch (Exception ex) { errors.Add("EngineApplication.Window: " + ex.GetType().Name + ": " + ex.Message); }
                    try
                    {
                        var since = appType.GetField("_noRenderSince", Any)?.GetValue(app) as float?;
                        var sw = appType.GetField("_stopwatch", Any)?.GetValue(app) as Stopwatch;
                        if (since.HasValue && sw != null) noRenderFor = Math.Round(sw.Elapsed.TotalSeconds - since.Value, 1);
                    }
                    catch (Exception ex) { errors.Add("_noRenderSince: " + ex.GetType().Name + ": " + ex.Message); }
                }
                else errors.Add("Waylith.EngineApplication.Instance is null");
                if (window != null)
                {
                    var wt = window.GetType();
                    presenting = ReadBool(window, wt, "ShouldPresent", errors);
                    occluded = ReadBool(window, wt, "IsOccluded", errors);
                    focused = ReadBool(window, wt, "IsFocused", errors);
                    try
                    {
                        var size = wt.GetProperty("SurfaceSize", Any)?.GetValue(window);
                        var isZero = size?.GetType().GetProperty("IsZero", Any)?.GetValue(size);
                        if (isZero is bool z) surfaceZero = z;
                    }
                    catch (Exception ex) { errors.Add("SurfaceSize: " + ex.GetType().Name + ": " + ex.Message); }
                    try { platform = wt.GetProperty("OwnerPlatform", Any)?.GetValue(window); }
                    catch (Exception ex) { errors.Add("OwnerPlatform: " + ex.GetType().Name + ": " + ex.Message); }
                }
                if (platform != null)
                {
                    locked = ReadBool(platform, platform.GetType(), "SessionLocked", errors);
                    displayOff = ReadBool(platform, platform.GetType(), "DisplayOff", errors);
                }
                try
                {
                    var hwnd = Process.GetCurrentProcess().MainWindowHandle;
                    if (hwnd != IntPtr.Zero)
                    {
                        minimized = IsIconic(hwnd);
                        if (DwmGetWindowAttribute(hwnd, 14 /* DWMWA_CLOAKED */, out uint c, 4) == 0) cloaked = (c & 2) != 0;
                        else errors.Add("DwmGetWindowAttribute(DWMWA_CLOAKED) failed");
                    }
                    else errors.Add("no main window handle");
                }
                catch (Exception ex) { errors.Add("window handle: " + ex.GetType().Name + ": " + ex.Message); }
                var reasons = new System.Collections.Generic.List<string>();
                if (minimized == true) reasons.Add("minimized");
                if (locked == true) reasons.Add("session locked");
                if (displayOff == true) reasons.Add("console display off");
                if (cloaked == true) reasons.Add("cloaked by the shell (another virtual desktop)");
                if (surfaceZero == true) reasons.Add("window surface has zero size");
                return new
                {
                    success = true, pid = Process.GetCurrentProcess().Id, engine = "waylith", presenting, occluded, surfaceZero, focused,
                    minimized, sessionLocked = locked, displayOff, cloaked,
                    noRenderForSeconds = noRenderFor, reasons, readErrors = errors,
                };
            }, cancellationToken).ConfigureAwait(false);
        }

        private static bool? ReadBool(object o, Type t, string name, System.Collections.Generic.List<string> errors)
        {
            try
            {
                var p = t.GetProperty(name, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance);
                if (p == null) { errors.Add(t.Name + "." + name + " not found"); return null; }
                return p.GetValue(o) as bool?;
            }
            catch (Exception ex) { errors.Add(t.Name + "." + name + ": " + ex.GetType().Name + ": " + ex.Message); return null; }
        }
    }
}
