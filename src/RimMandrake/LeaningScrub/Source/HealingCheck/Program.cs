using System;
using RimMandrake.LeaningScrub;
class Program
{
    static int Main()
    {
        int cases=0, worst=0;
        foreach(int duration in new[]{0,1,249,250,251,60000})
        foreach(float rate in new[]{0f,.001f,.01f,.5f,1f})
        foreach(int delta in new[]{1,2,17,249,250,251,1000})
        for(int seed=1;seed<=32;seed++)
        {
            int left=duration, carry=0, elapsed=0, pulses=0;
            float severity=seed/32f;
            while(left>0)
            {
                int step=Math.Min(delta,left);
                int n=RM_HealingKernel.Advance(ref left,ref carry,step,true,rate);
                int expected=rate>0 ? (elapsed+step)/250-elapsed/250 : 0;
                worst=Math.Max(worst,Math.Abs(n-expected));
                elapsed+=step; pulses+=n;
                bool remove;
                float next=RM_HealingKernel.Reduce(severity,rate*n,0.001f,true,out remove);
                if(next>severity || next<0 || (remove && next!=0)) worst++;
                severity=next;
                cases++;
            }
            if(pulses!=(rate>0?duration/250:0)) worst++;
            int c=carry;
            if(RM_HealingKernel.Advance(ref left,ref carry,1000,true,rate)!=0 || carry!=c) worst++;
        }
        foreach(var form in new[]{"RM_RearingVenomvine","RM_QuenchVenomvine","RM_TwitcherVenomvine"})
        {
            if(RM_FormVisualKernel.Variant(form,true)==RM_FormVisualKernel.Variant(form,false)) worst++;
            if(RM_FormVisualKernel.Height(form,false)<=0f || RM_FormVisualKernel.Height(form,true)!=1f) worst++;
            cases+=2;
        }
        if(RM_FormVisualKernel.Variant("RM_RearingVenomvine",true)!="e" || RM_FormVisualKernel.Variant("RM_RearingVenomvine",false)!="h") worst++;
        if(RM_FormVisualKernel.Variant("RM_QuenchVenomvine",true)!="b" || RM_FormVisualKernel.Variant("RM_QuenchVenomvine",false)!="d") worst++;
        if(RM_FormVisualKernel.Height("RM_TwitcherVenomvine",false)>=1f) worst++;
        bool removed;
        if (RM_HealingKernel.Reduce(.5f, .125f, .125f, true, out removed) != .375f || removed) worst++;
        if (RM_HealingKernel.Reduce(.25f, .125f, .125f, true, out removed) != 0f || !removed) worst++;
        cases += 2;
        if(RM_HealingKernel.Reduce(.01f,.01f,.001f,false,out removed)!=.01f || removed) worst++;
        if(RM_HealingKernel.Refresh(500,250)!=500 || RM_HealingKernel.Refresh(1,60000)!=60000) worst++;
        int remaining=60000,remainder=249;
        if(RM_HealingKernel.Advance(ref remaining,ref remainder,1,false,.01f)!=0 || remaining!=59999) worst++;
        Console.WriteLine("healing worst="+worst+" limit=0 cases="+cases);
        return worst==0?0:1;
    }
}
