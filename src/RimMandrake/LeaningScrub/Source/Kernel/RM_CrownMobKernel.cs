// Verse-free extraction of RM_MapComponent_CrownMob's shipped decisions.
// Position/target squared distances, loaded radii, actual job and membership
// facts stay at the native edge. This kernel starts no job and no flight.
namespace RimMandrake.LeaningScrub
{
 public static class RM_CrownMobKernel
 {
  public static bool IsMobber(bool spawned,bool dead,bool downed,bool wild,bool sameMobberDef)
  {return sameMobberDef&&spawned&&!dead&&!downed&&wild;}
  public static bool Holds(float distanceSquared,bool gotoJob,bool targetValid,float targetDistanceSquared,float settleSquared)
  {return distanceSquared<=settleSquared||(gotoJob&&targetValid&&targetDistanceSquared<=settleSquared);}
  public static bool IsIdle(bool mental,bool forced,bool idleJob)
  {return !mental&&!forced&&idleJob;}
  public static bool HasRoom(int held,int capacity){return held<capacity;}
  public static bool CanSend(int held,int capacity,bool mobber,float distanceSquared,float settleSquared,float drawSquared,bool idle,bool heading)
  {return HasRoom(held,capacity)&&mobber&&distanceSquared>settleSquared&&distanceSquared<=drawSquared&&idle&&!heading;}
 }
}
