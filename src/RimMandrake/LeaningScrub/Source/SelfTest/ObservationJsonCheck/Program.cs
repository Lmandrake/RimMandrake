// deliberately NOT in the adjacent csproj; selftest_observation_json.py builds this generated native fixture.
using System;
using System.IO;
using System.Globalization;
using System.Collections.Generic;
using RimMandrake.LeaningScrub;
class Program
{
 static void Main(string[] args)
 {
  var culture=(CultureInfo)CultureInfo.InvariantCulture.Clone();
  culture.NumberFormat.NumberDecimalSeparator=",";
  CultureInfo.CurrentCulture=culture;
  using(var output=new StreamWriter(args[0]))
  {
   Action<object,double> number=(value,expected)=>output.WriteLine("number\t"+BitConverter.DoubleToInt64Bits(expected).ToString("x16")+"\t"+RM_StallFormsObservation.Json(value));
   foreach(uint sign in new[]{0u,0x80000000u})for(uint exp=0;exp<255;exp++)foreach(uint mantissa in new[]{0u,1u,0x3fffffu,0x7ffffeu,0x7fffffu})
   {float value=BitConverter.Int32BitsToSingle(unchecked((int)(sign|(exp<<23)|mantissa)));number(value,(double)value);}
   foreach(ulong sign in new[]{0ul,0x8000000000000000ul})for(ulong exp=0;exp<2047;exp++)foreach(ulong mantissa in new[]{0ul,1ul,0x7fffffffffffful,0xffffffffffffeul,0xffffffffffffful})
   {double value=BitConverter.Int64BitsToDouble(unchecked((long)(sign|(exp<<52)|mantissa)));number(value,value);}
   foreach(float pivot in new[]{0.05f,0.95f,4.05f,0.8f,0.65f,1f})
   {number(pivot,pivot);number(MathF.BitDecrement(pivot),MathF.BitDecrement(pivot));number(MathF.BitIncrement(pivot),MathF.BitIncrement(pivot));}
   for(int i=1;i<=32;i++){float f=i;number(f,f);number(MathF.BitDecrement(f),MathF.BitDecrement(f));number(MathF.BitIncrement(f),MathF.BitIncrement(f));}
   foreach(object value in new object[]{sbyte.MinValue,byte.MaxValue,short.MinValue,ushort.MaxValue,int.MinValue,uint.MaxValue,long.MinValue,long.MaxValue,ulong.MaxValue,decimal.MaxValue,decimal.MinValue,1.5m,-0.05m,12345678901234567890.123456789m})
    output.WriteLine("exact\t"+Convert.ToString(value,CultureInfo.InvariantCulture)+"\t"+RM_StallFormsObservation.Json(value));
   foreach(object value in new object[]{float.NaN,float.NegativeInfinity,float.PositiveInfinity,double.NaN,double.NegativeInfinity,double.PositiveInfinity,DateTime.UnixEpoch,'x',DayOfWeek.Monday})
   {bool refused=false;try{RM_StallFormsObservation.Json(value);}catch(FormatException){refused=true;}output.WriteLine("refusal\t"+(refused?"yes":"no"));}
   var nested=new Dictionary<string,object>{{"bank",4.05f},{"ready",MathF.BitDecrement(1f)},{"flags",new object[]{true,false,null,"quoted \" native"}}};
   output.WriteLine("nested\t"+RM_StallFormsObservation.Json(nested));
  }
 }
}
