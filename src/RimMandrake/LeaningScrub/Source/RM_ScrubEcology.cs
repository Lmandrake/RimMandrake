using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimMandrake.CreatureBehaviors;
using RimMandrake.EnvironmentalHazards;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;

namespace RimMandrake.LeaningScrub
{
    // Data marks physical roles; none is enabled by a biome-name check.
    public class RM_EcologyExtension : DefModExtension
    {
        public bool canopyOnly;
        public bool cruststarGrazer;
    }
    public class RM_CompProperties_NativeEcology : CompProperties
    {
        public bool edgeAmbush, wallAmbush, denUser, finiteArms;
        public ThingDef denPlant, shedThing;
        public BodyPartDef shedPart;
        public RM_CompProperties_NativeEcology(){compClass=typeof(RM_CompNativeEcology);}
    }
    public class RM_CompNativeEcology : ThingComp
    {
        public RM_CompProperties_NativeEcology Props => (RM_CompProperties_NativeEcology)props;
        private Thing anchor;
        private IntVec3 fallback=IntVec3.Invalid, hold=IntVec3.Invalid;
        private int mapId=-1;
        private List<int> shedParts=new List<int>();
        private List<long> shedAt=new List<long>();
        private List<Hediff_MissingPart> shedWounds=new List<Hediff_MissingPart>();
        private Job holdJob;
        public Thing Anchor => anchor;
        public IntVec3 Hold => hold;
        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            if(mapId!=parent.Map.uniqueID){anchor=null;hold=fallback=parent.Position;}
            if(!fallback.IsValid)fallback=parent.Position;
            mapId=parent.Map.uniqueID;
            if(Props.edgeAmbush||Props.wallAmbush)parent.Map.GetComponent<RM_MapComponent_AmbushTraffic>()?.Register(this);
        }
        public override void PostDeSpawn(Map map,DestroyMode mode=DestroyMode.Vanish)
        {
            map.GetComponent<RM_MapComponent_AmbushTraffic>()?.Remove(this);
            base.PostDeSpawn(map,mode);
        }
        public override void PostExposeData()
        {
            Scribe_References.Look(ref anchor,"rmEcologyAnchor");
            Scribe_Values.Look(ref fallback,"rmEcologyFallback",IntVec3.Invalid);
            Scribe_Values.Look(ref hold,"rmEcologyHold",IntVec3.Invalid);
            Scribe_Values.Look(ref mapId,"rmEcologyMap",-1);
            Scribe_Collections.Look(ref shedParts,"rmShedParts",LookMode.Value);
            Scribe_Collections.Look(ref shedAt,"rmShedAt",LookMode.Value);
            Scribe_Collections.Look(ref shedWounds,"rmShedWounds",LookMode.Reference);
            if(Scribe.mode==LoadSaveMode.PostLoadInit){shedParts=shedParts??new List<int>();shedAt=shedAt??new List<long>();shedWounds=shedWounds??new List<Hediff_MissingPart>();}
        }
        public override void CompTickInterval(int delta)
        {
            base.CompTickInterval(delta);
            Pawn p=parent as Pawn;
            if(p==null||!p.Spawned||p.Dead)return;
            if(Props.finiteArms&&p.IsHashIntervalTick(60,delta))Regrow(p);
            if(Props.denUser&&p.IsHashIntervalTick(2500,delta))UpdateDen(p);
            if((Props.edgeAmbush||Props.wallAmbush)&&p.IsHashIntervalTick(30,delta))Ambush(p);
        }
        private void UpdateDen(Pawn p)
        {
            RM_CompHomeTether tether=p.TryGetComp<RM_CompHomeTether>();
            bool enabled=RM_WindCalendar.On(RM_LeaningScrubSettings.tanglefuzzDenEnabled)&&p.Faction==null;
            if(!enabled)
            {
                if(anchor!=null){anchor=null;tether?.SetHome(fallback);}
                return;
            }
            if(Props.denPlant==null)return;
            var candidates=new List<RM_EcologyKernel.Anchor>();
            var plants=parent.Map.listerThings.ThingsOfDef(Props.denPlant);
            for(int i=0;i<plants.Count;i++)
            {
                Thing plant=plants[i];
                bool inRange=(plant.Position-p.Position).LengthHorizontalSquared<=900||plant==anchor;
                if(inRange)candidates.Add(new RM_EcologyKernel.Anchor(plant.thingIDNumber,plant.Position.x,plant.Position.z,
                    p.CanReach(plant,PathEndMode.Touch,Danger.Some)));
            }
            int chosen=RM_EcologyKernel.ChooseAnchor(p.Position.x,p.Position.z,anchor?.thingIDNumber??-1,candidates,900);
            Thing next=chosen<0?null:plants.FirstOrDefault(t=>t.thingIDNumber==chosen);
            if(next!=anchor){anchor=next;tether?.SetHome(anchor?.Position??fallback);}
        }
        private static bool Idle(Pawn p)=>p.CurJob==null||p.CurJobDef==JobDefOf.Wait||p.CurJobDef==JobDefOf.Wait_Wander||p.CurJobDef==JobDefOf.GotoWander;
        private void EndHold(Pawn p)
        {
            if(holdJob!=null&&p.CurJob==holdJob)p.jobs.EndCurrentJob(JobCondition.InterruptForced);
            holdJob=null;hold=IntVec3.Invalid;
        }
        private bool NicheAt(Map map,IntVec3 c)
        {
            if(!c.InBounds(map)||!c.Standable(map))return false;
            int cover=0,open=0;
            for(int i=0;i<GenAdj.CardinalDirections.Length;i++)
            {
                IntVec3 n=c+GenAdj.CardinalDirections[i];if(!n.InBounds(map))continue;
                if(RM_ScrubEcology.CanopyAt(map,n))cover++;else if(n.Standable(map))open++;
            }
            return RM_EcologyKernel.Niche(Props.wallAmbush,RM_ScrubEcology.CanopyAt(map,c),cover,open);
        }
        private void Ambush(Pawn p)
        {
            bool on=RM_WindCalendar.On(Props.edgeAmbush?RM_LeaningScrubSettings.shokkaAmbushEnabled:RM_LeaningScrubSettings.fuzzviperAmbushEnabled);
            if(!RM_EcologyKernel.CanAct(on,true,!p.Dead&&!p.Downed&&p.Awake()&&!p.InMentalState,p.Faction==null)) {EndHold(p);return;}
            // Real needs and forced work win over niche occupation. Only the exact owned hold may be interrupted.
            if(p.CurJob?.playerForced==true)return;
            if(!Idle(p)&&p.CurJob!=holdJob){hold=IntVec3.Invalid;return;}
            if(!hold.IsValid||!NicheAt(p.Map,hold))
            {
                EndHold(p);
                foreach(IntVec3 c in GenRadial.RadialCellsAround(p.Position,12,true))
                    if(NicheAt(p.Map,c)&&p.CanReach(c,PathEndMode.OnCell,Danger.Some)){hold=c;break;}
                if(!hold.IsValid)return;
            }
            if(p.Position!=hold)
            {
                if(p.CurJob==null||p.CurJobDef!=JobDefOf.GotoWander)
                    p.jobs.StartJob(JobMaker.MakeJob(JobDefOf.GotoWander,hold),JobCondition.InterruptForced);
                return;
            }
            // Hold expires frequently so normal hunger, sleep and threats are reconsidered by vanilla.
            if(p.CurJob!=holdJob)
            {
                holdJob=JobMaker.MakeJob(JobDefOf.Wait_MaintainPosture);holdJob.expiryInterval=120;
                p.jobs.StartJob(holdJob,JobCondition.InterruptForced);
            }
        }
        // Called only after an actual path-follower cell transition, so speed and polling phase cannot hide traffic.
        public void NotifyTraffic(Pawn prey,IntVec3 was)
        {
            Pawn p=parent as Pawn;
            if(p==null||p.Map!=prey.Map||p.Position!=hold||p.CurJob!=holdJob||holdJob==null||p.Dead||p.Downed||p.InMentalState)return;
            bool on=RM_WindCalendar.On(Props.edgeAmbush?RM_LeaningScrubSettings.shokkaAmbushEnabled:RM_LeaningScrubSettings.fuzzviperAmbushEnabled);
            bool crossing=RM_EcologyKernel.Crossing(hold.x,hold.z,was.x,was.z,prey.Position.x,prey.Position.z,true);
            if(!on||!crossing)return; // no expensive native perception or reachability read for unrelated traffic
            bool eligible=p.Faction==null&&prey!=p&&!prey.Dead&&!prey.Downed&&prey.Faction==null&&prey.RaceProps.Animal&&prey.BodySize<=p.BodySize
                &&prey.def!=p.def&&FoodUtility.IsAcceptablePreyFor(p,prey);
            if(!eligible)return;
            bool visible=GenSight.LineOfSight(p.Position,prey.Position,p.Map);
            if(!visible)return;
            if(!RM_EcologyKernel.CanTrigger(on,true,eligible,visible,p.CanReach(prey,PathEndMode.Touch,Danger.Deadly),crossing))return;
            Job hunt=JobMaker.MakeJob(JobDefOf.PredatorHunt,prey);hunt.killIncappedTarget=true;
            p.jobs.StartJob(hunt,JobCondition.InterruptForced);holdJob=null;hold=IntVec3.Invalid;
        }
        public bool ShedOne(Pawn p)
        {
            if(!Props.finiteArms||Props.shedThing==null||Props.shedPart==null||p.health==null)return false;
            List<BodyPartRecord> available=p.health.hediffSet.GetNotMissingParts().Where(b=>b.def==Props.shedPart).ToList();
            // Off retains the finite conservation rule; it disables new losses instead of reverting to infinite bait.
            if(!RM_EcologyKernel.CanShed(RM_WindCalendar.On(RM_LeaningScrubSettings.visslerRegrowthEnabled),available.Count))return false;
            BodyPartRecord part=available[0];
            Thing item=ThingMaker.MakeThing(Props.shedThing);item.stackCount=1;
            if(!GenPlace.TryPlaceThing(item,p.Position,p.Map,ThingPlaceMode.Near)){item.Destroy();return false;}
            var missing=(Hediff_MissingPart)HediffMaker.MakeHediff(HediffDefOf.MissingBodyPart,p,part);
            missing.IsFresh=false; // self-autotomy seals the stump; a bait response must not bleed the animal to death.
            try { p.health.AddHediff(missing,part); }
            catch { if(!item.Destroyed)item.Destroy(); throw; }
            if(!p.health.hediffSet.hediffs.Contains(missing)) { if(!item.Destroyed)item.Destroy(); return false; }
            shedParts.Add(p.RaceProps.body.AllParts.IndexOf(part));shedAt.Add(Find.TickManager.TicksGame);shedWounds.Add(missing);
            return true;
        }
        private void Regrow(Pawn p)
        {
            if(shedParts.Count!=shedAt.Count||shedParts.Count!=shedWounds.Count){Log.Error("[RM LeaningScrub] Invalid finite-arm timer ledger for "+p.ThingID);return;}
            bool on=RM_WindCalendar.On(RM_LeaningScrubSettings.visslerRegrowthEnabled);
            for(int i=shedParts.Count-1;i>=0;i--)
            {
                int index=shedParts[i];
                if(index<0||index>=p.RaceProps.body.AllParts.Count){Log.Error("[RM LeaningScrub] Invalid shed part index for "+p.ThingID);continue;}
                BodyPartRecord part=p.RaceProps.body.AllParts[index];
                bool missing=shedWounds[i]!=null&&p.health.hediffSet.hediffs.Contains(shedWounds[i]);
                if(!missing){shedParts.RemoveAt(i);shedAt.RemoveAt(i);shedWounds.RemoveAt(i);continue;}
                if(part.parent!=null&&p.health.hediffSet.PartIsMissing(part.parent))continue;
                if(RM_EcologyKernel.Regrows(on,true,shedAt[i],Find.TickManager.TicksGame))
                {
                    p.health.RestorePart(part);shedParts.RemoveAt(i);shedAt.RemoveAt(i);shedWounds.RemoveAt(i);
                }
            }
        }
        public override string CompInspectStringExtra()
        {
            var lines=new List<string>();
            if(Props.denUser)lines.Add(anchor==null?"Root hollow: none":"Root hollow: "+anchor.ThingID);
            if(Props.edgeAmbush||Props.wallAmbush)lines.Add(hold.IsValid?"Ambush niche: "+hold:"Ambush niche: seeking");
            if(Props.finiteArms)lines.Add("Regrowing arms: "+shedParts.Count);
            return string.Join("\n",lines);
        }
        public string Export()=>"actor="+parent.ThingID+" map="+mapId+" anchor="+(anchor?.ThingID??"none")+" hold="+hold+" parts="+string.Join(",",shedParts)+" shedAt="+string.Join(",",shedAt);
    }

    // No extra clock or planet-wide scan: actual movement notifies only the registered niche predators on this map.
    public class RM_MapComponent_AmbushTraffic : MapComponent
    {
        private readonly List<RM_CompNativeEcology> observers=new List<RM_CompNativeEcology>();
        public RM_MapComponent_AmbushTraffic(Map map):base(map){}
        public void Register(RM_CompNativeEcology observer){if(!observers.Contains(observer))observers.Add(observer);}
        public void Remove(RM_CompNativeEcology observer){observers.Remove(observer);}
        public void Moved(Pawn prey,IntVec3 from)
        {
            for(int i=observers.Count-1;i>=0;i--)if(i<observers.Count)observers[i].NotifyTraffic(prey,from);
        }
        public override void MapRemoved(){observers.Clear();base.MapRemoved();}
    }

    public class RM_CompProperties_EcologyPlant : CompProperties
    {
        public bool condenses, lichen;
        public int interval=2500; // initial agent interval, range.md
        public List<WeatherDef> fogWeather=new List<WeatherDef>();
        public RM_CompProperties_EcologyPlant(){compClass=typeof(RM_CompEcologyPlant);}
    }
    public class RM_CompEcologyPlant : ThingComp
    {
        public RM_CompProperties_EcologyPlant Props=>(RM_CompProperties_EcologyPlant)props;
        private RM_EcologyKernel.Moisture moisture=new RM_EcologyKernel.Moisture();
        private float resource=.4f;
        private int lastTick=-1;
        public bool Wet=>Props.condenses&&RM_WindCalendar.On(RM_LeaningScrubSettings.pillowmossCondensationEnabled)&&moisture.Wet;
        public float Resource=>Props.lichen?resource:0;
        public override void CompTickLong()
        {
            base.CompTickLong();
            if(!parent.Spawned)return;
            int now=Find.TickManager.TicksGame;
            int elapsed=lastTick<0?0:Math.Max(0,Math.Min(Props.interval,now-lastTick));lastTick=now;
            bool before=Wet;
            if(Props.condenses)moisture.Step(RM_WindCalendar.On(RM_LeaningScrubSettings.pillowmossCondensationEnabled),
                Props.fogWeather.Contains(parent.Map.weatherManager.curWeather)&&!parent.Position.Roofed(parent.Map),elapsed,Props.interval);
            if(Props.lichen&&RM_WindCalendar.On(RM_LeaningScrubSettings.cruststarGrazingEnabled))resource=RM_EcologyKernel.Replenish(resource,elapsed,Props.interval);
            if(before!=Wet)parent.DirtyMapMesh(parent.Map);
        }
        public float Graze(Pawn p)
        {
            bool eligible=Props.lichen&&p?.def.GetModExtension<RM_EcologyExtension>()?.cruststarGrazer==true;
            float amount=RM_EcologyKernel.Graze(eligible&&RM_WindCalendar.On(RM_LeaningScrubSettings.cruststarGrazingEnabled),resource,p?.needs?.food?.NutritionWanted??0);
            resource-=amount;return amount;
        }
        public override void PostExposeData()
        {
            Scribe_Values.Look(ref moisture.FogTicks,"rmFogTicks",0);Scribe_Values.Look(ref moisture.DryTicks,"rmDryTicks",0);Scribe_Values.Look(ref moisture.Wet,"rmMossWet",false);
            Scribe_Values.Look(ref resource,"rmLichenResource",.4f);Scribe_Values.Look(ref lastTick,"rmEcologyPlantTick",-1);
            if(Scribe.mode==LoadSaveMode.PostLoadInit)resource=Mathf.Clamp(resource,0,.4f);
        }
        public override string CompInspectStringExtra()=>Props.condenses?"Ground beneath: "+(Wet?"wet (condensed fog)":"dry")+"; fog "+moisture.FogTicks+"/"+Props.interval:
            "Lichen nutrition: "+resource.ToString("F3")+" / 0.400";
        public string Export()=>"plant="+parent.ThingID+" wet="+Wet+" fogTicks="+moisture.FogTicks+" dryTicks="+moisture.DryTicks+" resource="+resource.ToString("R");
    }
    public class RM_PlantPillowmoss : Plant
    {
        public override Color DrawColor=>this.TryGetComp<RM_CompEcologyPlant>()?.Wet==true?new Color(.65f,.85f,1f):base.DrawColor;
    }
    [DefOf]
    public static class RM_EcologyDefOf
    {
        public static JobDef RM_GrazeCruststar;
        static RM_EcologyDefOf(){DefOfHelper.EnsureInitializedInCtor(typeof(RM_EcologyDefOf));}
    }
    public class RM_JobDriver_GrazeCruststar : JobDriver
    {
        public override bool TryMakePreToilReservations(bool errorOnFailed)=>pawn.Reserve(job.targetA,job,1,-1,null,errorOnFailed);
        protected override IEnumerable<Toil> MakeNewToils()
        {
            this.FailOnDespawnedNullOrForbidden(TargetIndex.A);
            this.FailOn(()=>!RM_WindCalendar.On(RM_LeaningScrubSettings.cruststarGrazingEnabled));
            yield return Toils_Goto.GotoThing(TargetIndex.A,PathEndMode.Touch);
            yield return Toils_General.Wait(180,TargetIndex.A);
            yield return Toils_General.Do(()=>
            {
                var plant=job.targetA.Thing?.TryGetComp<RM_CompEcologyPlant>();
                if(plant!=null&&pawn.needs?.food!=null)pawn.needs.food.CurLevel+=plant.Graze(pawn);
            });
        }
    }
    public class RM_CompProperties_CanopyInfo : CompProperties
    {
        public RM_CompProperties_CanopyInfo(){compClass=typeof(RM_CompCanopyInfo);}
    }
    public class RM_CompCanopyInfo : ThingComp
    {
        public override string CompInspectStringExtra()=>RM_EcologyKernel.CanopyExplanation(
            RM_WindCalendar.On(RM_LeaningScrubSettings.ribbonCanopyEnabled),
            parent.def.GetModExtension<RM_EcologyExtension>()?.canopyOnly==true);
    }
    [StaticConstructorOnStartup]
    public static class RM_ScrubEcology
    {
        static RM_ScrubEcology()
        {
            RM_RouteCellFilters.Register("leaningscrub.canopy", CanopyApplies, (map, cell) => !CanopyAt(map, cell));
            var harmony=new Harmony("mandrake.rm.leaningscrub.ecology");
            harmony.Patch(AccessTools.Method(typeof(JobGiver_GetFood),"TryGiveJob"),postfix:new HarmonyMethod(typeof(RM_ScrubEcology),nameof(FoodJob)));
            harmony.Patch(AccessTools.Method(typeof(Pawn_PathFollower),"GetPawnCellBaseCostOverride"),postfix:new HarmonyMethod(typeof(RM_ScrubEcology),nameof(WetCost)));
            harmony.Patch(AccessTools.Method(typeof(Pawn_PathFollower),"TryEnterNextPathCell"),
                prefix:new HarmonyMethod(typeof(RM_ScrubEcology),nameof(BeforeMove)),postfix:new HarmonyMethod(typeof(RM_ScrubEcology),nameof(AfterMove)));
        }
        public static bool CanopyAt(Map map,IntVec3 cell)
        {
            if(map==null||!cell.InBounds(map))return false;
            Plant p=cell.GetPlant(map);return p!=null&&p.def.HasModExtension<RM_RippleCoverExtension>();
        }
        public static bool CanopyApplies(Pawn pawn)=>!RM_EcologyKernel.CanopyStep(
            RM_WindCalendar.On(RM_LeaningScrubSettings.ribbonCanopyEnabled),pawn?.def.GetModExtension<RM_EcologyExtension>()?.canopyOnly==true,false);
        public static void BeforeMove(Pawn ___pawn,out IntVec3? __state){__state=___pawn?.Position;}
        public static void AfterMove(Pawn ___pawn,IntVec3? __state)
        {
            if(___pawn?.Map==null||!__state.HasValue||___pawn.Position==__state.Value)return;
            if(!RM_WindCalendar.On(RM_LeaningScrubSettings.shokkaAmbushEnabled)&&!RM_WindCalendar.On(RM_LeaningScrubSettings.fuzzviperAmbushEnabled))return;
            ___pawn.Map.GetComponent<RM_MapComponent_AmbushTraffic>()?.Moved(___pawn,__state.Value);
        }
        public static void WetCost(Pawn pawn,IntVec3 c,ref int? __result)
        {
            if(pawn?.Map==null||pawn.Flying||!c.InBounds(pawn.Map))return;
            if(c.GetPlant(pawn.Map)?.TryGetComp<RM_CompEcologyPlant>()?.Wet==true)__result=Math.Max(__result??0,12); // bounded wet footing, agent implementation
        }
        public static void FoodJob(Pawn pawn,ref Job __result)
        {
            if(pawn?.Map==null||pawn.def.GetModExtension<RM_EcologyExtension>()?.cruststarGrazer!=true||pawn.Dead||pawn.Downed||pawn.InMentalState
                ||pawn.needs?.food==null||pawn.needs.food.CurLevelPercentage>=pawn.RaceProps.FoodLevelPercentageWantEat
                ||!RM_WindCalendar.On(RM_LeaningScrubSettings.cruststarGrazingEnabled))return;
            Plant best=null;int distance=901;
            foreach(Thing t in pawn.Map.listerThings.ThingsInGroup(ThingRequestGroup.Plant))
            {
                var plant=t as Plant;var comp=plant?.TryGetComp<RM_CompEcologyPlant>();if(comp==null||comp.Resource<=0)continue;
                int d=(plant.Position-pawn.Position).LengthHorizontalSquared;
                if(d>=distance||plant.IsForbidden(pawn)||!pawn.CanReserveAndReach(plant,PathEndMode.Touch,Danger.Some))continue;
                distance=d;best=plant;
            }
            if(best!=null)__result=JobMaker.MakeJob(RM_EcologyDefOf.RM_GrazeCruststar,best);
        }
        // Read-only seam for scene collectors. It never creates actors, changes clocks, or starts a behavior.
        public static string Export(string unused)
        {
            Map map=Find.CurrentMap;if(map==null)return "UNMEASURED: no current map";
            var lines=new List<string>();
            foreach(Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                var comp=p.TryGetComp<RM_CompNativeEcology>();if(comp!=null)lines.Add(comp.Export());
            }
            foreach(Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Plant))
            {
                var comp=t.TryGetComp<RM_CompEcologyPlant>();if(comp!=null)lines.Add(comp.Export());
            }
            return string.Join("\n",lines);
        }
    }
}
