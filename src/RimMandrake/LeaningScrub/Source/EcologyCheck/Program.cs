using System;
using System.Collections.Generic;
using RimMandrake.LeaningScrub;

static class Program
{
    static int cases;
    static void Check(bool ok,string message) { cases++; if(!ok) throw new Exception(message); }
    static int Main()
    {
        try
        {
            for(int bits=0;bits<64;bits++)
            {
                Check(RM_EcologyKernel.CanTrigger((bits&1)!=0,(bits&2)!=0,(bits&4)!=0,(bits&8)!=0,(bits&16)!=0,(bits&32)!=0)==(bits==63),"ambush perception regimes");
                bool on=(bits&1)!=0, marked=(bits&2)!=0, cover=(bits&4)!=0, open=(bits&8)!=0, alive=(bits&16)!=0, wild=(bits&32)!=0;
                Check(RM_EcologyKernel.CanopyStep(on,marked,cover)==(!on||!marked||cover),"bare canopy step");
                Check(RM_EcologyKernel.CanAct(on,marked,alive,wild)==(on&&marked&&alive&&wild),"eligibility");
                Check(RM_EcologyKernel.Niche(false,cover,cover?2:0,open?1:0)==(!cover&&open&&false),"edge niche outside cover");
                Check(RM_EcologyKernel.Niche(true,cover,cover?2:0,open?1:0)==(cover&&open),"wall niche");
            }
            for(int bits=0;bits<4;bits++)
            {
                bool enabled=(bits&1)!=0,marked=(bits&2)!=0;
                string why=RM_EcologyKernel.CanopyExplanation(enabled,marked);
                Check((why!=null)==(enabled&&marked),"canopy inspect obeys actual restriction");
                Check(why==null||why.IndexOf("canopy",StringComparison.OrdinalIgnoreCase)>=0&&why.IndexOf("gap",StringComparison.OrdinalIgnoreCase)>=0,"canopy inspect explains physical gap");
            }
            for(int nearbyCover=0;nearbyCover<=4;nearbyCover++) for(int nearbyOpen=0;nearbyOpen<=4;nearbyOpen++)
            {
                Check(RM_EcologyKernel.Niche(false,false,nearbyCover,nearbyOpen)==(nearbyCover>0&&nearbyOpen>0),"edge neighbor regimes");
                Check(RM_EcologyKernel.Niche(true,true,nearbyCover,nearbyOpen)==(nearbyCover>=2&&nearbyOpen>0),"wall neighbor regimes");
            }
            Check(RM_EcologyKernel.Niche(false,false,1,1),"edge gap");
            Check(!RM_EcologyKernel.Niche(false,true,3,1),"edge inside cover");
            for(int x=-8;x<=8;x++) for(int z=-8;z<=8;z++)
            {
                bool inside=x*x+z*z<=4;
                Check(RM_EcologyKernel.Crossing(0,0,8,8,x,z,true)==inside,"traffic crossing radius");
                Check(!RM_EcologyKernel.Crossing(0,0,x,z,x,z,false),"stationary prey");
                Check(!RM_EcologyKernel.Crossing(0,0,0,0,x,z,true),"already inside");
            }
            for(int interval=1;interval<=2500;interval+=2499)
            {
                for(int t=0;t<=interval+1;t++)
                {
                    var wet=new RM_EcologyKernel.Moisture(); wet.Step(true,true,t,interval);
                    Check(wet.Wet==(t>=interval),"fog boundary");
                    wet.Step(true,false,Math.Max(0,interval-1),interval); Check(wet.Wet==(t>=interval),"dry before");
                    wet.Step(true,false,1,interval); Check(!wet.Wet,"dry expiry");
                    wet.Step(false,true,interval,interval);Check(!wet.Wet,"off moisture");
                }
            }
            var den=new List<RM_EcologyKernel.Anchor>{new RM_EcologyKernel.Anchor(4,1,0,true),new RM_EcologyKernel.Anchor(2,-1,0,true)};
            Check(RM_EcologyKernel.ChooseAnchor(0,0,-1,den,144)==2,"tie by stable ID");
            Check(RM_EcologyKernel.ChooseAnchor(100,100,4,den,144)==4,"existing anchor sticky");
            den[0]=new RM_EcologyKernel.Anchor(4,1,0,false);
            Check(RM_EcologyKernel.ChooseAnchor(0,0,4,den,144)==2,"unreachable clears");
            den.Clear(); Check(RM_EcologyKernel.ChooseAnchor(0,0,4,den,144)==-1,"removed anchor");
            for(int parts=0;parts<=12;parts++) for(int shed=0;shed<=parts+1;shed++)
                Check(RM_EcologyKernel.CanShed(true,parts-shed)==(shed<parts),"finite anatomical exhaustion");
            const long season=15L*60000; // independent plan.md oracle, never the implementation's own constant
            Check(RM_EcologyKernel.SeasonTicks==season,"declared 15-day season");
            for(long now=season-2;now<=season+2;now++)
                Check(RM_EcologyKernel.Regrows(true,true,0,now)==(now>=season),"season boundary");
            Check(!RM_EcologyKernel.Regrows(false,true,0,RM_EcologyKernel.SeasonTicks),"regrowth off");
            Check(!RM_EcologyKernel.Regrows(true,false,0,RM_EcologyKernel.SeasonTicks),"no missing anatomy");
            for(int r=0;r<=400;r++) for(int h=0;h<=10;h++)
            {
                float resource=r/1000f,want=h/10f;
                float debit=RM_EcologyKernel.Graze(true,resource,want);
                Check(debit>=0&&debit<=resource&&debit<=want&&debit<=.1f,"grazing conservation");
                Check(RM_EcologyKernel.Graze(false,resource,want)==0,"grazing off");
                Check(RM_EcologyKernel.Replenish(resource,2500,2500)<=.400001f,"resource bound");
            }
            Check(Math.Abs(RM_EcologyKernel.Replenish(0f,2500,2500)-.05f)<.000001f,"depleted resource recovers");
            Check(RM_EcologyKernel.Replenish(.39f,2500,2500)==.4f,"replenishment caps at capacity");
            Console.WriteLine("PASS ecology worst=0 violations; limit=0; cases="+cases);return 0;
        }
        catch(Exception e){Console.WriteLine("FAIL ecology worst=1 violation; limit=0; cases="+cases+"; "+e.Message);return 1;}
    }
}
