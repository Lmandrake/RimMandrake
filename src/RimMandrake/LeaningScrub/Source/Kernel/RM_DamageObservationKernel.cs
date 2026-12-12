// The native prefix supplies map/watch facts before damage can destroy the target.
// This decision has no Verse, Find, Unity, loaded-def or native clock dependency.
namespace RimMandrake.LeaningScrub
{
    public sealed class RM_DamageObservationState
    {
        public readonly object Capture;
        public readonly string CaptureId, Target;
        public RM_DamageObservationState(object capture, string captureId, string target)
        { Capture = capture; CaptureId = captureId; Target = target; }
    }

    public static class RM_DamageObservationKernel
    {
        public static RM_DamageObservationState Before(object capture, string captureId, string target, bool watched)
        { return capture != null && watched ? new RM_DamageObservationState(capture, captureId, target) : null; }

        public static bool Retains(RM_DamageObservationState state, object activeCapture, bool active, string captureId)
        { return state != null && object.ReferenceEquals(state.Capture, activeCapture) && active && state.CaptureId == captureId; }
    }
}
