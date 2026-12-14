// JawaBenchRenderGuard.cs - keep RimWorld 1.7 (Waylith) rendering when Windows powers off the display.
// Item RIMMANDRAKE_TRACE_ARCHBIG_STOPS_DRAWING_FRAMES_BRIDGE_STILL_ANSWERS.
//
// WHY (proven 2026-12-07 from archived Player.log, TPS trace, Windows Kernel-Power Event 566, and decompiled Waylith):
//   On Windows, VIDEOIDLE (3600 s) powers off the display while unattended tests run overnight.
//   Waylith.Windowing.Backends.Win32.Win32Platform.OnPowerSetting receives WM_POWERBROADCAST
//   (GUID_CONSOLE_DISPLAY_STATE = 0), sets DisplayOff = true, and calls Win32Window.UpdateOcclusion().
//   UpdateOcclusion() passes `_platform.DisplayOff` into WindowBase.ReportOcclusion(...), setting
//   Window.IsOccluded = true and Window.ShouldPresent = false.
//   In Waylith.EngineApplication.RunFrame(), BeginFrame(), MainThreadSyncContext.Pump(), and
//   OnUpdate() (Root_Play.Update()) STILL run at 60 FPS - so RimBridge answers every read/write and
//   the TPS sampler logs 60 FPS with zero Player.log errors - and then `if (!flag7) return;` skips
//   FrameRenderer.CaptureFrame() (ImGui/OnGUI, ScreenCaptureFeature) and FrameEnqueued
//   (ScreenCapture.WritePendingScreenshots()). Result: jawa/take_screenshot silently writes no file,
//   rimworld/click_cell (injected in OnGUI) selects nothing, and JawaBenchHudLease never expires.
//
// FIX:
//   Prefix Waylith.Windowing.Backends.Win32.Win32Window.UpdateOcclusion() via reflection (zero
//   compile-time Waylith reference; clean no-op on 1.6 or non-Win32). When On is true and
//   `_platform.DisplayOff` is true, mask DisplayOff while UpdateOcclusion() evaluates
//   ReportOcclusion(IsIconic || SessionLocked || DisplayOff || IsCloakedByShell).
//   The finalizer restores the real display state so turning the guard off can reapply occlusion.
//   Minimized windows (IsIconic -> 0x0 swapchain), session locks, and shell cloaks stay occluded.
//   On Install(), trigger UpdateOcclusion() on the live window so a process launched while the
//   monitor is already powered off lifts its initial DisplayOff occlusion immediately.
//
// THREAD AFFINITY: Install() runs at bridge registration on the main thread; OcclusionPrefix runs
// on the window/main thread with its finalizer, and touches only Interlocked counters and `_platform.DisplayOff`.
// All tool calls run inside ctx.MainThread.InvokeAsync.

using System;
using System.Reflection;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using Verse;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchRenderGuard
    {
        internal const string TargetType = "Waylith.Windowing.Backends.Win32.Win32Window";
        internal const string TargetMethod = "UpdateOcclusion";

        internal static bool Installed;
        internal static bool NotWaylith;
        internal static string InstallError;
        internal static bool On = true;
        internal static int Suppressed;
        internal static int Faults;

        private static readonly object Gate = new object();
        private static bool _attempted;

        private static Type _appType;
        private static PropertyInfo _appInstanceProp;
        private static PropertyInfo _appWindowProp;
        private static PropertyInfo _appWindowSystemProp;

        private static Type _win32WindowType;
        private static MethodInfo _updateOcclusionMethod;
        private static FieldInfo _platformField;

        private static Type _win32PlatformType;
        private static MethodInfo _displayOffGet;
        private static MethodInfo _displayOffSet;
        private static FieldInfo _displayOffField;
        private static MethodInfo _sessionLockedGet;

        private static PropertyInfo _shouldPresentProp;
        private static PropertyInfo _isOccludedProp;
        private static PropertyInfo _isVisibleProp;
        private static PropertyInfo _isFocusedProp;
        private static PropertyInfo _surfaceSizeProp;
        private static PropertyInfo _windowStateProp;

        internal sealed class RenderStateSnapshot
        {
            public bool Waylith;
            public bool? ShouldPresent;
            public bool? IsOccluded;
            public bool? IsVisible;
            public bool? IsFocused;
            public int? SurfaceWidth;
            public int? SurfaceHeight;
            public string WindowState;
            public bool? DisplayOff;
            public bool? SessionLocked;
            public string ReadError;

            public object GuardObject() => new
            {
                installed = Installed,
                notWaylith = NotWaylith,
                installError = InstallError,
                on = On,
                suppressed = Volatile.Read(ref Suppressed),
                faults = Volatile.Read(ref Faults)
            };
        }

        internal static void Install()
        {
            lock (Gate)
            {
                if (_attempted) return;
                _attempted = true;
                try
                {
                    ResolveTypes();
                    if (_appType == null)
                    {
                        NotWaylith = true;
                        return;
                    }
                    if (_win32WindowType == null || _updateOcclusionMethod == null)
                    {
                        InstallError = TargetType + "." + TargetMethod + " not found";
                        return;
                    }
                    if (_platformField == null || _displayOffGet == null || (_displayOffSet == null && _displayOffField == null))
                    {
                        InstallError = "Win32Window._platform or Win32Platform.DisplayOff accessor not found";
                        return;
                    }
                    new Harmony("mandrake.jawabench.renderguard").Patch(
                        _updateOcclusionMethod,
                        prefix: new HarmonyMethod(typeof(JawaBenchRenderGuard).GetMethod(
                            nameof(OcclusionPrefix), BindingFlags.Static | BindingFlags.NonPublic)),
                        finalizer: new HarmonyMethod(typeof(JawaBenchRenderGuard).GetMethod(
                            nameof(OcclusionFinalizer), BindingFlags.Static | BindingFlags.NonPublic)));
                    Installed = true;
                    // If the game launched while the monitor was already powered off, RegisterPowerSettingNotification
                    // already delivered DisplayOff=true before bridge registration. Re-evaluate now with the guard in place.
                    RefreshOcclusion(out _);
                }
                catch (Exception e)
                {
                    InstallError = e.GetType().Name + ": " + e.Message;
                }
                finally
                {
                    if (!Installed && !NotWaylith)
                    {
                        Log.Warning("[JawaBench] render guard NOT installed: " + InstallError +
                                    " - Waylith will stop drawing frames when Windows powers off the display.");
                    }
                }
            }
        }

        private static void ResolveTypes()
        {
            _appType = AccessTools.TypeByName("Waylith.EngineApplication");
            if (_appType == null) return;
            _appInstanceProp = AccessTools.Property(_appType, "Instance");
            _appWindowProp = AccessTools.Property(_appType, "Window");
            _appWindowSystemProp = AccessTools.Property(_appType, "WindowSystem");

            _win32WindowType = AccessTools.TypeByName(TargetType);
            if (_win32WindowType != null)
            {
                _updateOcclusionMethod = AccessTools.Method(_win32WindowType, TargetMethod, Type.EmptyTypes);
                _platformField = AccessTools.Field(_win32WindowType, "_platform");
            }

            _win32PlatformType = AccessTools.TypeByName("Waylith.Windowing.Backends.Win32.Win32Platform");
            if (_win32PlatformType != null)
            {
                var pDisp = AccessTools.Property(_win32PlatformType, "DisplayOff");
                _displayOffGet = pDisp?.GetGetMethod(true);
                _displayOffSet = pDisp?.GetSetMethod(true);
                _displayOffField = AccessTools.Field(_win32PlatformType, "<DisplayOff>k__BackingField");
                var pLock = AccessTools.Property(_win32PlatformType, "SessionLocked");
                _sessionLockedGet = pLock?.GetGetMethod(true);
            }

            var winBase = AccessTools.TypeByName("Waylith.Windowing.Core.WindowBase") ?? _win32WindowType;
            if (winBase != null)
            {
                _shouldPresentProp = AccessTools.Property(winBase, "ShouldPresent");
                _isOccludedProp = AccessTools.Property(winBase, "IsOccluded");
                _isVisibleProp = AccessTools.Property(winBase, "IsVisible");
                _isFocusedProp = AccessTools.Property(winBase, "IsFocused");
                _surfaceSizeProp = AccessTools.Property(winBase, "SurfaceSize");
                _windowStateProp = AccessTools.Property(winBase, "State");
            }
        }

        private static void OcclusionPrefix(object __instance, out object __state)
        {
            __state = null;
            try
            {
                if (!On || __instance == null || _platformField == null || _displayOffGet == null) return;
                object plat = _platformField.GetValue(__instance);
                if (plat == null) return;
                if ((bool)_displayOffGet.Invoke(plat, null))
                {
                    __state = plat;
                    WriteDisplayOff(plat, false);
                    Interlocked.Increment(ref Suppressed);
                }
            }
            catch
            {
                Interlocked.Increment(ref Faults);
            }
        }

        private static void OcclusionFinalizer(object __state)
        {
            if (__state == null) return;
            try { WriteDisplayOff(__state, true); }
            catch { Interlocked.Increment(ref Faults); }
        }

        private static void WriteDisplayOff(object platform, bool value)
        {
            if (_displayOffSet != null) _displayOffSet.Invoke(platform, new object[] { value });
            else _displayOffField.SetValue(platform, value);
        }

        private static void LiveObjects(out object app, out object win, out object plat)
        {
            app = null; win = null; plat = null;
            if (_appType == null) ResolveTypes();
            if (_appType == null || _appInstanceProp == null) return;
            app = _appInstanceProp.GetValue(null);
            if (app == null) return;
            win = _appWindowProp?.GetValue(app);
            plat = _appWindowSystemProp?.GetValue(app);
            if (plat == null && win != null && _platformField != null && _win32WindowType != null && _win32WindowType.IsInstanceOfType(win))
                plat = _platformField.GetValue(win);
        }

        internal static bool RefreshOcclusion(out string error)
        {
            error = null;
            try
            {
                LiveObjects(out _, out object win, out _);
                if (win == null || _updateOcclusionMethod == null || _win32WindowType == null || !_win32WindowType.IsInstanceOfType(win))
                {
                    error = "no live Win32Window to refresh";
                    return false;
                }
                _updateOcclusionMethod.Invoke(win, null);
                return true;
            }
            catch (Exception e)
            {
                error = (e.InnerException ?? e).GetType().Name + ": " + (e.InnerException ?? e).Message;
                return false;
            }
        }

        internal static bool SetDisplayOffAndRefresh(bool value, out string error)
        {
            error = null;
            try
            {
                LiveObjects(out _, out object win, out object plat);
                if (win == null || plat == null || _updateOcclusionMethod == null ||
                    _win32WindowType == null || !_win32WindowType.IsInstanceOfType(win) ||
                    _win32PlatformType == null || !_win32PlatformType.IsInstanceOfType(plat))
                {
                    error = "no live Waylith Win32Window/Win32Platform";
                    return false;
                }
                if (_displayOffSet == null && _displayOffField == null)
                { error = "Win32Platform.DisplayOff setter not found"; return false; }
                WriteDisplayOff(plat, value);

                _updateOcclusionMethod.Invoke(win, null);
                return true;
            }
            catch (Exception e)
            {
                error = (e.InnerException ?? e).GetType().Name + ": " + (e.InnerException ?? e).Message;
                return false;
            }
        }

        internal static RenderStateSnapshot ReadState()
        {
            var snap = new RenderStateSnapshot();
            try
            {
                LiveObjects(out object app, out object win, out object plat);
                snap.Waylith = _appType != null;
                if (!snap.Waylith || app == null) return snap;

                if (win != null)
                {
                    if (_shouldPresentProp != null) snap.ShouldPresent = _shouldPresentProp.GetValue(win) as bool?;
                    if (_isOccludedProp != null) snap.IsOccluded = _isOccludedProp.GetValue(win) as bool?;
                    if (_isVisibleProp != null) snap.IsVisible = _isVisibleProp.GetValue(win) as bool?;
                    if (_isFocusedProp != null) snap.IsFocused = _isFocusedProp.GetValue(win) as bool?;
                    if (_windowStateProp != null) snap.WindowState = _windowStateProp.GetValue(win)?.ToString();
                    if (_surfaceSizeProp != null)
                    {
                        object sz = _surfaceSizeProp.GetValue(win);
                        if (sz != null)
                        {
                            var wt = sz.GetType().GetProperty("Width");
                            var ht = sz.GetType().GetProperty("Height");
                            if (wt != null) snap.SurfaceWidth = wt.GetValue(sz) as int?;
                            if (ht != null) snap.SurfaceHeight = ht.GetValue(sz) as int?;
                        }
                    }
                }
                if (plat != null && _win32PlatformType != null && _win32PlatformType.IsInstanceOfType(plat))
                {
                    if (_displayOffGet != null) snap.DisplayOff = _displayOffGet.Invoke(plat, null) as bool?;
                    if (_sessionLockedGet != null) snap.SessionLocked = _sessionLockedGet.Invoke(plat, null) as bool?;
                }
            }
            catch (Exception e)
            {
                snap.ReadError = (e.InnerException ?? e).GetType().Name + ": " + (e.InnerException ?? e).Message;
            }
            return snap;
        }
    }

    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/render_state",
            Description =
                "Read or control the Waylith 1.7 display-off render guard (JawaBenchRenderGuard). " +
                "action='read' (default) reports Window.ShouldPresent, IsOccluded, DisplayOff, SessionLocked, " +
                "SurfaceSize, WindowState and the guard counters. 'on'/'off' toggles keeping frames presenting " +
                "when Windows powers off the display ('on' also clears any existing DisplayOff occlusion). " +
                "'simulate_display_off' and 'clear_display_off' exercise the Win32Window.UpdateOcclusion path " +
                "for red/green tests without changing physical monitor power.",
            ResultDescription =
                "success, action, waylith, shouldPresent, isOccluded, isVisible, isFocused, surfaceWidth, " +
                "surfaceHeight, windowState, displayOff, sessionLocked, readError, guard{installed, notWaylith, " +
                "installError, on, suppressed, faults}, ticksGame.")]
        public static async Task<object> RenderState(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "read | on | off | simulate_display_off | clear_display_off", DefaultValue = "read")]
            string action = "read")
        {
            return await ctx.OnMain<object>(() =>
            {
                cancellationToken.ThrowIfCancellationRequested();
                string act = (action ?? "read").Trim().ToLowerInvariant();
                if (act != "read" && act != "on" && act != "off" && act != "simulate_display_off" && act != "clear_display_off")
                    return Fail("action must be read, on, off, simulate_display_off or clear_display_off");

                JawaBenchRenderGuard.Install();

                if (act == "on" || act == "off")
                {
                    JawaBenchRenderGuard.On = act == "on";
                    if (JawaBenchRenderGuard.Installed)
                        JawaBenchRenderGuard.RefreshOcclusion(out _);
                }
                else if (act == "simulate_display_off")
                {
                    if (!JawaBenchRenderGuard.SetDisplayOffAndRefresh(true, out string err))
                        return Fail("simulate_display_off failed: " + err);
                }
                else if (act == "clear_display_off")
                {
                    if (!JawaBenchRenderGuard.SetDisplayOffAndRefresh(false, out string err))
                        return Fail("clear_display_off failed: " + err);
                }

                var rs = JawaBenchRenderGuard.ReadState();
                return new
                {
                    success = rs.ReadError == null,
                    message = rs.ReadError,
                    action = act,
                    waylith = rs.Waylith,
                    shouldPresent = rs.ShouldPresent,
                    isOccluded = rs.IsOccluded,
                    isVisible = rs.IsVisible,
                    isFocused = rs.IsFocused,
                    surfaceWidth = rs.SurfaceWidth,
                    surfaceHeight = rs.SurfaceHeight,
                    windowState = rs.WindowState,
                    displayOff = rs.DisplayOff,
                    sessionLocked = rs.SessionLocked,
                    readError = rs.ReadError,
                    guard = rs.GuardObject(),
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken).ConfigureAwait(false);
        }
    }
}
