using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;

namespace RimMandrake.LeaningScrub
{
 // Native facts must arrive in Python as the same numbers. In particular a
 // float is promoted before formatting: float's own shortest round-trip text
 // round-trips to float, but can name a different number when read as double.
 public static class RM_ObservationJsonKernel
 {
  static string Floating(double value)
  {
   if(double.IsNaN(value)||double.IsInfinity(value))throw new FormatException("nonfinite native value");
   if(value==0d)return BitConverter.DoubleToInt64Bits(value)<0?"-0.0":"0.0";
   return value.ToString("R",CultureInfo.InvariantCulture);
  }

  public static string Json(object value)
  {
   if(value==null)return "null";
   if(value is string text)return RM_EconomyCaptureKernel.Quote(text);
   if(value is bool flag)return flag?"true":"false";
   if(value is IDictionary dictionary)
   {
    var cells=new List<string>();
    foreach(DictionaryEntry pair in dictionary)cells.Add(Json(pair.Key.ToString())+":"+Json(pair.Value));
    return "{"+string.Join(",",cells)+"}";
   }
   if(value is IEnumerable sequence)
   {
    var cells=new List<string>();foreach(object cell in sequence)cells.Add(Json(cell));
    return "["+string.Join(",",cells)+"]";
   }
   if(value is float single)return Floating((double)single);
   if(value is double number)return Floating(number);
   // Do not pass integers or decimal through double: large exact values lose
   // digits there even though their JSON decimal spelling is representable.
   if(value is sbyte||value is byte||value is short||value is ushort||value is int||value is uint||value is long||value is ulong||value is decimal)
    return Convert.ToString(value,CultureInfo.InvariantCulture);
   throw new FormatException("unsupported native observation type "+value.GetType().FullName);
  }
 }
}
