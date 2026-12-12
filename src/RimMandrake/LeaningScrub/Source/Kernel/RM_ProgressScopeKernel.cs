using System;
namespace RimMandrake.LeaningScrub
{
 public static class RM_ProgressScopeKernel
 {
  public const int PhaseLimit=6000; // Locked per-predicate observed-tick budget.
  public static bool Open(bool sameGame,bool sameMap,bool sameSession,bool sameCapture,int start,int end,long tick)
  {return sameGame&&sameMap&&sameSession&&sameCapture&&start>=0&&end>=start&&(long)end-start<=PhaseLimit&&tick>=start&&tick<=end;}
  public static void Factor(double factor)
  {if(double.IsNaN(factor)||double.IsInfinity(factor)||factor<1||factor>int.MaxValue)throw new ArgumentException("native progress factor is not representable");}
  public static float Growth(float original,double factor)
  {
   Factor(factor);double result=original*factor;
   if(float.IsNaN(original)||float.IsInfinity(original)||original<0||double.IsNaN(result)||double.IsInfinity(result)||result>float.MaxValue)throw new OverflowException("native growth rate overflow");
   return (float)result;
  }
  public static int Loss(int original,double factor)
  {
   Factor(factor);double result=Math.Round(original*factor);
   if(original<0||double.IsNaN(result)||double.IsInfinity(result)||result>int.MaxValue)throw new OverflowException("native timer loss overflow");
   return (int)result;
  }
  public static int Age(int original,int elapsed,double factor)
  {
   Factor(factor);double result=original+Math.Floor(elapsed*factor);
   if(original<0||elapsed<0||double.IsNaN(result)||double.IsInfinity(result)||result>int.MaxValue)throw new OverflowException("native elapsed age overflow");
   return (int)result;
  }
 }
}
