// JawaBenchHeadless.cs - what a headless game (RimWorld 1.7 started with -Headless; SteveH1) needs each frame.
// Page: design/specs/2026-12-23-more-test-games/boundary.md. A game with a window never enters it.
//
// 1. The screen size of the interface. The game sets UI.screenWidth and UI.screenHeight in Root.OnGUI, which a headless
//    game never runs, so both stay 0 and CameraDriver.CurrentViewRect is int.MinValue. Mod code that reads the view then
//    throws each frame (FlowWorks RM_LiquidSurface: 8,677 errors in 10 s) until the log reaches its limit and stops, and a
//    log check after that is blind (measured 2026-12-23).
// 2. The pace: JawaBenchHeadlessCore.SleepMs.
// 3. A long event with a text waits until its window was drawn once (LongEventHandler.UpdateCurrentSynchronousEvent). A
//    headless game draws none, so a gravship that arrives at a new map waited for ever for that map (NomadH1, 2026-12-24).
//    The event is marked as drawn, and it runs in this frame.

using System;
using System.Diagnostics;
using System.Threading;
using Verse;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchHeadless
    {
        internal static readonly bool Headless = GenCommandLine.CommandLineArgPassed("Headless");
        private static readonly System.Reflection.FieldInfo CurrentEvent = typeof(LongEventHandler).GetField("currentEvent",
            System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public);
        private static System.Reflection.FieldInfo _drawn;
        private static long _workStart;

        /// <summary>Start of Root.Update, on the main thread (JawaBenchTpsSampler.RootPrefix, before it starts its clock).</summary>
        internal static void FrameStart()
        {
            if (!Headless) return;
            if (UI.screenWidth <= 0 || UI.screenHeight <= 0) UI.ApplyUIScale();
            object waits = CurrentEvent?.GetValue(null);
            if (waits != null)
            {
                if (_drawn == null) _drawn = waits.GetType().GetField("alreadyDisplayed");
                _drawn?.SetValue(waits, true);
            }
            if (_workStart != 0)
            {
                int ms = JawaBenchHeadlessCore.SleepMs((Stopwatch.GetTimestamp() - _workStart) * 1000.0 / Stopwatch.Frequency);
                if (ms > 0) Thread.Sleep(ms);
            }
            _workStart = Stopwatch.GetTimestamp();
        }
    }
}
