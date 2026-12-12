// Player targetability of actual Ripple concealment; no Verse/Unity dependency.
namespace RimMandrake.LeaningScrub
{
 public static class RM_RippleTargetingKernel
 {
  public static bool KeepTarget(bool engineAllows,bool active,bool playerAction,bool ownHediff,bool psychologicallyInvisible)
  {
   return engineAllows && !(active && playerAction && ownHediff && psychologicallyInvisible);
  }
 }
}
