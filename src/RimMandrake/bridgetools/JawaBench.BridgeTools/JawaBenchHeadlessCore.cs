// JawaBenchHeadlessCore.cs - how long a headless game sleeps before its next frame. Pure: no game reference, so
// TpsMathSelfTest runs it. Page: design/specs/2026-12-23-more-test-games/boundary.md.

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchHeadlessCore
    {
        /// <summary>One frame of a 60 fps game, in ms: the rate that a windowed game runs at.</summary>
        internal const double FrameMs = 1000.0 / 60.0;

        /// <summary>A frame that worked for this long is busy (a tick run, a load): it is followed at once.</summary>
        internal const double BusyMs = FrameMs / 2.0;

        /// <summary>-> the whole ms to sleep before a frame. The engine's headless loop has no frame rate cap: SteveH1 ran
        /// 25,000 empty frames a second and used one core at the menu (2026-12-23). An idle frame is paced to 60 fps; a
        /// busy one is not, so a tick run keeps its full speed.</summary>
        internal static int SleepMs(double lastFrameWorkMs)
        {
            if (!(lastFrameWorkMs >= 0) || lastFrameWorkMs >= BusyMs) return 0;     // NaN and a clock step read as busy
            return (int)(FrameMs - lastFrameWorkMs);
        }
    }
}
