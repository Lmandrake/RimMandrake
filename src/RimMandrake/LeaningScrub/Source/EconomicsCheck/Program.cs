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
    static void Near(double a,double b,string why) { worst=Math.Max(worst,Math.Abs(a-b)); Check(Math.Abs(a-b)<0.00001,why+": "+a+" != "+b); }
    static int Main()
    {
        try
        {
            for(int days=120;days<=600;days++)
            foreach(double scale in new[]{1.0,.1/days,1.0/(days*60000.0)})
            {
                var origin=RM_SmotherClaim.Begin(0,days,scale);
                long boundary=(long)int.MaxValue-origin.ScheduledDuration;
                for(int offset=-8;offset<=8;offset++)
                {
                    long raw=boundary+offset;if(raw<0||raw>int.MaxValue)continue;
                    var claim=RM_SmotherClaim.Begin((int)raw,days,scale);
                    bool expected=offset<=0;
                    if(claim.Valid!=expected)worst=1;
                    Check(claim.Valid==expected,"engine clock validity due="+claim.Due+" limit="+int.MaxValue);
                    Check(claim.Duration==origin.Duration&&claim.ScheduledDuration==origin.ScheduledDuration,"full owed duration/schedule not clipped at clock end");
                    Check(claim.Due==raw+origin.ScheduledDuration,"diagnostic retains the attempted full due");
                    if(!expected)Check(claim.Remaining(int.MaxValue)==int.MaxValue,"invalid overflow never becomes payable");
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
            foreach(double capacity in new[]{0.0,0.25,1.0,2.0,10.0,100.0})
            foreach(double initial in new[]{0.0,0.125,1.0,8.0})
            foreach(double value in new[]{0.0,0.5,1.0,2.0,4.0})
            foreach(int count in new[]{0,1,2,10})
            {
                double before=Math.Min(capacity,initial); var q=new List<RM_FuelCredit>();
                double accepted=RM_FuelKernel.Add(q,"cane",count,value,capacity,before,true);
                double wanted=count*value; Near(accepted,Math.Min(wanted,capacity-before),"credit clipped to capacity");
                Near(RM_FuelKernel.Total(q),accepted,"only actual fuel credited");
                double stored=accepted;
                var reload=RM_FuelKernel.Copy(q); Near(RM_FuelKernel.Total(reload),stored,"reload conserves credits");
                double consumed=RM_FuelKernel.Consume(reload,before+accepted,before+accepted/2);
                Near(consumed,accepted/2,"unknown initial fuel burns first");
                Near(RM_FuelKernel.Total(reload),accepted/2,"residual conserved");
                RM_FuelKernel.Consume(reload,before+accepted/2,9999);
                Near(RM_FuelKernel.Total(reload),0,"all credits exhausted");
            }
            var proof=RM_SmotherClaim.Begin(10,120f,1.0/1200.0);
            Check(proof.Duration==7200000 && proof.ScheduledDuration==6000 && proof.Due==6010,"proof scale preserves frozen uncompressed claim");
            Check(proof.Remaining(6009)==1 && proof.Remaining(6010)==0,"production due boundary uses schedule");
            Check(RM_SmotherClaim.Begin(10,120f,0).ScheduledDuration==7200000,"invalid proof scale uses real clock");
            var invalid=new List<RM_FuelCredit>{new RM_FuelCredit{Material="wood",Remaining=double.NaN,UnitsPerItem=1}};
            Check(!RM_FuelKernel.Valid(invalid,1),"invalid saved credits diagnosed");
            Check(!RM_FuelKernel.Valid(new List<RM_FuelCredit>{null},1),"null saved credit diagnosed");
            Near(RM_FuelKernel.HeatFactor(double.NaN,1,1.25,true),1,"invalid heat evidence never poisons temperature");
            Check(!new RM_SmotherClaim{Start=1,Duration=60000,Due=1}.Valid,"inconsistent saved due rejected");
            var mix=new List<RM_FuelCredit>(); RM_FuelKernel.Add(mix,"wood",1,1,20,0); RM_FuelKernel.Add(mix,"cane",2,2,20,1,true); RM_FuelKernel.Add(mix,"wood",1,1,20,5);
            Near(RM_FuelKernel.Consume(mix,6,1),0,"wood first has no cane heat");
            Near(RM_FuelKernel.Consume(mix,5,2),2,"then cane credit"); Check(mix[0].Material=="cane","ordered segment retains partial cane");
            Near(RM_FuelKernel.HeatFactor(1,1,1.25,true),1.25,"cane burns hotter"); Near(RM_FuelKernel.HeatFactor(1,1,1.25,false),1,"off leaves vanilla heat"); Near(RM_FuelKernel.HeatFactor(0,1,1.25,true),1,"wood unchanged"); Near(RM_FuelKernel.HeatFactor(1,1,0,true),0,"zero heat control");
            var rng=new Random(5303);
            for(int run=0;run<1000;run++)
            {
                var q=new List<RM_FuelCredit>(); double fuel=0,added=0,burned=0;
                for(int step=0;step<100;step++)
                {
                    if(rng.Next(2)==0){double delta=RM_FuelKernel.Add(q,rng.Next(2)==0?"wood":"cane",rng.Next(5),2,40,fuel); fuel+=delta;added+=delta;}
                    else {double n=Math.Min(fuel,rng.NextDouble()*4);RM_FuelKernel.Consume(q,fuel,n);fuel-=n;burned+=n;}
                    if(step%9==0)q=RM_FuelKernel.Copy(q);
                    Near(RM_FuelKernel.Total(q),fuel,"mixed stream conservation"); Near(added-burned,fuel,"input-output balance");
                }
            }
            Console.WriteLine("PASS economics worst="+worst+" limit=0.00001 cases="+cases+" (clock boundaries, mixed credits, clipping, heat, reload, 100000 seeded operations)"); return 0;
        }
        catch(Exception e){Console.WriteLine("FAIL economics worst="+worst+" limit=0.00001 cases="+cases+" "+e);return 1;}
    }
}
