using System;
using System.Collections.Generic;
using RimMandrake.LeaningScrub;
class Program
{
    // Clock domain: each configured whole day 120..600; normal and disclosed
    // compressed schedules; every integer start within eight ticks of the last
    // representable due, plus negative/wrapped starts. Starts above int.MaxValue
    // are excluded because native TicksGame is int. Duration is never shortened
    // to fit. Eight adjacent ticks densely resolve both sides of the found edge;
    // they are a test sampling region, not a gameplay rule.
    static int cases; static double worst;
    static void Check(bool good, string why) { cases++; if(!good)throw new Exception(why); }
    static int Main()
    {
        try
        {
            for(int days=120;days<=600;days++)
            foreach(double scale in new[]{1.0,.1/days,1.0/(days*60000.0)})
            {
                int duration=days*60000;
                int scheduled=(int)Math.Max(1,Math.Round(duration*scale));
                long boundary=(long)int.MaxValue-scheduled;
                for(int offset=-8;offset<=8;offset++)
                {
                    long raw=boundary+offset;if(raw<0||raw>int.MaxValue)continue;
                    var claim=RM_SmotherClaim.Begin((int)raw,days,scale);
                    bool expected=offset<=0;
                    if(claim.Valid!=expected)worst=1;
                    Check(claim.Valid==expected,"engine clock validity due="+claim.Due+" limit="+int.MaxValue);
                    Check(claim.Duration==duration&&claim.ScheduledDuration==scheduled,"full owed duration/schedule not clipped at clock end");
                    Check(claim.Due==raw+scheduled,"diagnostic retains the attempted full due");
                    if(!expected)Check(claim.Remaining(int.MaxValue)==int.MaxValue,"invalid overflow never becomes payable");
                    if(offset==0)Check(claim.Remaining(int.MaxValue)==0&&claim.Remaining(int.MaxValue-1)==1,"final representable due stays payable at int.MaxValue");
                    int installed=0,consumed=0;
                    bool committed=RM_SmotherClaim.Commit(claim,false,c=>{installed++;Check(object.ReferenceEquals(c,claim),"commit installs the measured candidate without recomputation");},()=>consumed++);
                    Check(committed==expected&&installed==(expected?1:0)&&consumed==(expected?1:0),"rejected begin neither creates a claim nor consumes a blanket");
                    Check(!RM_SmotherClaim.Commit(claim,true,c=>installed++,()=>consumed++),"duplicate commit refused");
                    Check(installed==(expected?1:0)&&consumed==(expected?1:0),"duplicate leaves both resources untouched");
                }
            }
            Check(RM_SmotherKernel.PassRuns(1,int.MaxValue,true),"final representable tick honors the last due interval");
            Check(!RM_SmotherKernel.PassRuns(0,int.MaxValue,true)&&!RM_SmotherKernel.PassRuns(1,int.MaxValue,false),"final sweep respects empty/off controls");
            foreach(int start in new[]{int.MinValue,-1})
            {
                var rejected=RM_SmotherClaim.Begin(start,120);
                Check(!rejected.Valid&&rejected.Start==start,"negative current start diagnosed without conversion");
                Check(!RM_SmotherClaim.Commit(rejected,false,c=>{throw new Exception("invalid installed");},()=>{throw new Exception("invalid consumed");}),"negative start does not create/consume");
            }
            foreach(int start in new[]{0,1,60000,int.MaxValue-1})
            foreach(float days in new[]{120f,600f,0f,-1f,float.NaN,float.PositiveInfinity})
            {
                var c=RM_SmotherClaim.Begin(start,days);
                bool valid=c.Due<=int.MaxValue;
                Check(c.Valid==valid,"frozen claim respects native clock");
                if(days==120f || days==600f)Check(c.Duration==(int)(days*60000),"plan days stay uncompressed"); Check(c.Duration>0 && c.Due>=c.Start,"positive overflow-safe duration/due");
                if(!valid){Check(c.Remaining(int.MaxValue)==int.MaxValue,"unrepresentable due cannot become payable");continue;}
                Check(c.Remaining(c.Due-1)==1,"before due"); Check(c.Remaining(c.Due)==0,"at due"); Check(c.Remaining(c.Due+1)==-1,"after due");
                // Existing claims have no dependency on a later settings value.
                RM_SmotherClaim.Begin(start,days==120f ? 600f : 120f);
                var copy=new RM_SmotherClaim {Start=c.Start,Duration=c.Duration,ScheduledDuration=c.ScheduledDuration,Due=c.Due};
                Check(copy.Remaining(c.Due-1)==1,"reload clock unchanged");
                Check(!new RM_SmotherClaim {Start=c.Start,Duration=0,Due=c.Due}.Valid,"invalid fields refused");
                Check(!new RM_SmotherClaim {Start=c.Start,Duration=c.Duration,ScheduledDuration=0,Due=c.Due}.Valid,"missing current schedule is diagnosed, never imported");
                Check(!new RM_SmotherClaim {Start=0,Duration=60000,ScheduledDuration=60000,Due=60000}.Valid,"historical short override not accepted as current schema");
            }
            var proof=RM_SmotherClaim.Begin(10,120f,1.0/1200.0);
            Check(proof.Duration==7200000 && proof.ScheduledDuration==6000 && proof.Due==6010,"proof scale preserves frozen uncompressed claim");
            Check(proof.Remaining(6009)==1 && proof.Remaining(6010)==0,"production due boundary uses schedule");
            foreach(double badScale in new[]{0.0,-1.0,double.NaN,double.PositiveInfinity,1.5})
                Check(RM_SmotherClaim.Begin(10,120f,badScale).ScheduledDuration==7200000,"invalid proof scale "+badScale+" uses real clock");
            Check(!new RM_SmotherClaim{Start=1,Duration=60000,Due=1}.Valid,"inconsistent saved due rejected");
            Console.WriteLine("PASS economics worst="+worst+" limit=0.00001 cases="+cases+" (clock boundaries, reload, refused begins)"); return 0;
        }
        catch(Exception e){Console.WriteLine("FAIL economics worst="+worst+" limit=0.00001 cases="+cases+" "+e);return 1;}
    }
}
