using System;
using System.Collections.Generic;
using System.Text;
namespace RimMandrake.LeaningScrub
{
 public sealed class RM_EconomyCaptureKernel
 {
  // MapFileCompressor recreates explicitly compressible things without their
  // old ThingID. Natural stone/chunks are outside this resource instrument.
  public static bool ObserveItem(bool item,bool saveCompressible)=>item&&!saveCompressible;
  public bool Active;public string Id,Failure;
  public int EventLimit,ObjectLimit;
  public List<string> Events=new List<string>(),Watched=new List<string>();
  public bool Begin(string id,int eventLimit,int objectLimit)
  {
   if(Active||string.IsNullOrEmpty(id)||eventLimit<=0||objectLimit<=0)return false;
   Active=true;Id=id;Failure=null;EventLimit=eventLimit;ObjectLimit=objectLimit;Events.Clear();Watched.Clear();return true;
  }
  public bool Watch(string id)
  {
   if(!Active||Failure!=null||string.IsNullOrEmpty(id))return false;
   if(Watched.Contains(id))return true;
   if(Watched.Count>=ObjectLimit){Failure="object overflow";return false;}
   Watched.Add(id);return true;
  }
  public bool Append(string json)
  {
   if(!Active||Failure!=null)return false;
   if(Events.Count>=EventLimit){Failure="event overflow";return false;}
   Events.Add(json);return true;
  }
  public void Stop(){Active=false;}
  public static string Quote(string value)
  {
   if(value==null)return "null";
   var b=new StringBuilder("\"");foreach(char c in value)
    switch(c){case '"':b.Append("\\\"");break;case '\\':b.Append("\\\\");break;case '\n':b.Append("\\n");break;case '\r':b.Append("\\r");break;case '\t':b.Append("\\t");break;
     default:if(c<32)b.Append("\\u"+((int)c).ToString("x4"));else b.Append(c);break;}
   return b.Append('"').ToString();
  }
 }
}
