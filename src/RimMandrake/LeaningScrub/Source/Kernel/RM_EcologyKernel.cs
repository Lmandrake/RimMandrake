using System;
using System.Collections.Generic;

namespace RimMandrake.LeaningScrub
{
    // Shipped ecology decisions; game objects and all mutation stay in RM_ScrubEcology.
    public static class RM_EcologyKernel
    {
        public const long SeasonTicks = 15L * 60000; // plan.md: one 15-day engine season
        public static bool CanAct(bool enabled, bool marked, bool alive, bool wild) => enabled && marked && alive && wild;
        public static bool CanTrigger(bool enabled,bool ready,bool eligiblePrey,bool visible,bool reachable,bool crossing)=>enabled&&ready&&eligiblePrey&&visible&&reachable&&crossing;
        public static bool CanopyStep(bool enabled, bool marked, bool canopy) => !enabled || !marked || canopy;
        public static string CanopyExplanation(bool enabled,bool marked) => CanopyStep(enabled,marked,false)
            ? null : "Canopy routes only: bare gaps prevent passage.";
        public static bool Niche(bool wall, bool coverHere, int coverNeighbors, int openNeighbors) =>
            wall ? coverHere && coverNeighbors >= 2 && openNeighbors > 0 : !coverHere && coverNeighbors > 0 && openNeighbors > 0;
        public static bool Crossing(int hx,int hz,int oldX,int oldZ,int x,int z,bool moving)
        {
            long ox=(long)oldX-hx, oz=(long)oldZ-hz, dx=(long)x-hx, dz=(long)z-hz;
            return moving && ox*ox+oz*oz>4 && dx*dx+dz*dz<=4;
        }
        public sealed class Moisture
        {
            public int FogTicks, DryTicks;
            public bool Wet;
            public void Step(bool enabled,bool fog,int delta,int interval)
            {
                if(!enabled){FogTicks=DryTicks=0;Wet=false;return;}
                if(delta<=0||interval<=0)return;
                if(fog){DryTicks=0;FogTicks=(int)Math.Min(interval,(long)FogTicks+delta);if(FogTicks>=interval)Wet=true;}
                else{FogTicks=0;DryTicks=(int)Math.Min(interval,(long)DryTicks+delta);if(DryTicks>=interval)Wet=false;}
            }
        }
        public struct Anchor
        {
            public int Id,X,Z; public bool Reachable;
            public Anchor(int id,int x,int z,bool reachable){Id=id;X=x;Z=z;Reachable=reachable;}
        }
        public static int ChooseAnchor(int x,int z,int current,List<Anchor> candidates,long maxDistanceSquared)
        {
            for(int i=0;i<candidates.Count;i++)if(candidates[i].Id==current&&candidates[i].Reachable)return current;
            int best=-1;long distance=maxDistanceSquared;
            for(int i=0;i<candidates.Count;i++)
            {
                var c=candidates[i];if(!c.Reachable)continue;
                long dx=(long)c.X-x,dz=(long)c.Z-z,d=dx*dx+dz*dz;
                if(d<distance||(d==distance&&(best<0||c.Id<best))){distance=d;best=c.Id;}
            }
            return best;
        }
        public static bool CanShed(bool enabled,int presentParts)=>enabled&&presentParts>0;
        public static bool Regrows(bool enabled,bool genuinelyMissing,long shedAt,long now)=>
            enabled&&genuinelyMissing&&now>=shedAt&&now-shedAt>=SeasonTicks;
        public static float Graze(bool enabled,float resource,float wanted)=>
            !enabled?0f:Math.Max(0f,Math.Min(.1f,Math.Min(resource,wanted)));
        public static float Replenish(float resource,int elapsed,int interval)=>
            Math.Max(0f,Math.Min(.4f,resource+(interval>0?Math.Max(0,elapsed)/(float)interval*.05f:0f)));
    }
}
