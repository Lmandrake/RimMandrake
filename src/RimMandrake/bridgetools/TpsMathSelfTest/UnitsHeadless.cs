// The pace of a headless game (JawaBenchHeadlessCore): an idle frame is held to 60 fps, a busy one is never slowed.
using C = JawaBench.BridgeTools.JawaBenchHeadlessCore;

namespace JawaBench.BridgeTools
{
    internal static partial class Units
    {
        private static void T_HeadlessIdleFrameIsPacedAndBusyFrameIsNot()
        {
            Check(C.SleepMs(0.04) == 16, "an empty frame sleeps to the 60 fps mark: " + C.SleepMs(0.04));
            Check(C.SleepMs(5) == 11, "a light frame sleeps the rest of its slot: " + C.SleepMs(5));
            Check(C.SleepMs(C.BusyMs) == 0 && C.SleepMs(400) == 0, "a busy frame is followed at once");
            Check(C.SleepMs(double.NaN) == 0 && C.SleepMs(-1) == 0, "a clock that cannot be read never adds a sleep");
        }
    }
}
