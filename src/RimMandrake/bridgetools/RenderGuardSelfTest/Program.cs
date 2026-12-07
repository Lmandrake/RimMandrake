// Run RenderGuardSelfTest with the installed 1.7 Harmony. Fake window, real patch and tool.
using System;
using System.Runtime.CompilerServices;
using System.Threading;
using System.Threading.Tasks;
using JawaBench.BridgeTools;
using RimBridgeServer.Sdk;
using Waylith;
using Waylith.Windowing.Backends.Win32;

var app = EngineApplication.Instance;
JawaBenchRenderGuard.Install();
Check(JawaBenchRenderGuard.Installed, JawaBenchRenderGuard.InstallError);
app.WindowSystem.DisplayOff = true;
app.Window.UpdateOcclusion();
Check(app.Window.ShouldPresent, "guard on must keep presenting");
await JawaBenchTerrainTools.RenderState(new Context(), CancellationToken.None, "off");
Check(!app.Window.ShouldPresent, "guard off must restore occlusion while the display is still off");

await JawaBenchTerrainTools.RenderState(new Context(), CancellationToken.None, "on");
Check(app.Window.ShouldPresent, "guard on must restore presentation");
app.WindowSystem.SessionLocked = true;
app.Window.UpdateOcclusion();
Check(!app.Window.ShouldPresent, "the guard must preserve session-lock occlusion");
app.WindowSystem.SessionLocked = false;
app.Window.ThrowOnUpdate = true;
try { app.Window.UpdateOcclusion(); throw new InvalidOperationException("expected the window exception"); }
catch (WindowFault) { }
Check(app.WindowSystem.DisplayOff, "a throwing update must leave the display power state intact");
Console.WriteLine("PASS render guard toggles preserve display power state");

static void Check(bool ok, string message)
{
    if (!ok) throw new Exception(message);
}

sealed class Context : IRimBridgeContext
{
    public MainThread MainThread { get; } = new MainThread();
}

namespace Waylith
{
    sealed class EngineApplication
    {
        internal static EngineApplication Instance { get; } = new EngineApplication();
        internal Win32Platform WindowSystem { get; } = new Win32Platform();
        internal Win32Window Window { get; }

        private EngineApplication() { Window = new Win32Window(WindowSystem); }
    }
}

namespace Waylith.Windowing.Backends.Win32
{
    sealed class WindowFault : Exception { }

    sealed class Win32Platform
    {
        internal bool DisplayOff { get; set; }
        internal bool SessionLocked { get; set; }
    }

    sealed class Win32Window
    {
        private readonly Win32Platform _platform;
        internal Win32Window(Win32Platform platform) { _platform = platform; }
        internal bool ThrowOnUpdate { get; set; }
        internal bool ShouldPresent { get; private set; } = true;

        [MethodImpl(MethodImplOptions.NoInlining)]
        internal void UpdateOcclusion()
        {
            if (ThrowOnUpdate) throw new WindowFault();
            ShouldPresent = !_platform.DisplayOff && !_platform.SessionLocked;
        }
    }
}

namespace RimBridgeServer.Sdk
{
    sealed class ToolAttribute : Attribute
    {
        public ToolAttribute(string name) { }
        public string Description { get; set; }
        public string ResultDescription { get; set; }
    }

    sealed class ToolParameterAttribute : Attribute
    {
        public string Description { get; set; }
        public string DefaultValue { get; set; }
    }

    public interface IRimBridgeContext
    {
        MainThread MainThread { get; }
    }

    public sealed class MainThread
    {
        public Task<T> InvokeAsync<T>(Func<T> body) => Task.FromResult(body());
    }
}

namespace Verse
{
    static class Log
    {
        internal static void Warning(string message) => Console.Error.WriteLine(message);
    }
}

namespace JawaBench.BridgeTools
{
    public sealed partial class JawaBenchTerrainTools
    {
        private static object Fail(string message) => throw new Exception(message);
        private static int TicksGameSafe() => 0;
    }
}
