// API read from both 1.6.4871 and 1.7.5028 decompiles, 2026-12-12:
// CompRefuelable.Refuel(List<Thing>) pops stacks, calls Refuel(float), clips capacity;
// ConsumeFuel(float) debits fuel; CompHeatPusher pushes heatPerSecond in CompTick/Rare.
// Adapter is material-driven and uses existing consumers; no shared def mutation.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.LeaningScrub
{
    public class RM_MaterialFuelExtension : DefModExtension
    {
        public bool premium;
    }

    public class RM_CompProperties_MaterialFuel : CompProperties
    {
        public RM_CompProperties_MaterialFuel() { compClass=typeof(RM_CompMaterialFuel); }
    }

    public class RM_SavedFuelCredit : IExposable
    {
        public string material;
        public double remaining;
        public double unitsPerItem;
        public bool premium;
        public void ExposeData()
        {
            Scribe_Values.Look(ref material,"material");
            Scribe_Values.Look(ref remaining,"remaining");
            Scribe_Values.Look(ref unitsPerItem,"unitsPerItem");
            Scribe_Values.Look(ref premium,"premium");
        }
    }

    public class RM_CompMaterialFuel : ThingComp
    {
        public List<RM_FuelCredit> Credits=new List<RM_FuelCredit>();
        private List<RM_SavedFuelCredit> saved;
        private double burnedSinceHeat, premiumSinceHeat, clippedCredit;
        public CompRefuelable Refuelable => parent.TryGetComp<CompRefuelable>();
        public static bool On => RM_LeaningScrubSettings.modEnabled && RM_LeaningScrubSettings.premiumCaneFuelEnabled;

        public void Record(string material,double added,double units,bool premium)
        {
            RM_FuelKernel.Record(Credits,material,added,units,premium);
        }

        public void Burn(double before,double used)
        {
            used=Math.Min(Math.Max(0,used),Math.Max(0,before));
            premiumSinceHeat+=RM_FuelKernel.Consume(Credits,before,used);
            burnedSinceHeat+=used;
        }

        public float HeatFactor()
        {
            // Integrate material consumed since the previous real heat push; a
            // mixed interval gets only its physically burned premium share.
            double premium=premiumSinceHeat, total=burnedSinceHeat;
            if(total<=0 && Refuelable!=null && Refuelable.Fuel>0)
            {
                total=Refuelable.Fuel;
                double unknown=Math.Max(0,total-RM_FuelKernel.Total(Credits));
                premium=unknown<=0 && Credits.Count>0 && Credits[0].Premium ? total : 0;
            }
            float factor=(float)RM_FuelKernel.HeatFactor(premium,total,RM_LeaningScrubSettings.premiumCaneHeatFactor,On);
            burnedSinceHeat=premiumSinceHeat=0;
            return factor;
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            if(Scribe.mode==LoadSaveMode.Saving)
                saved=Credits.Select(s=>new RM_SavedFuelCredit {material=s.Material,remaining=s.Remaining,unitsPerItem=s.UnitsPerItem,premium=s.Premium}).ToList();
            Scribe_Collections.Look(ref saved,"rmMaterialFuelCredits",LookMode.Deep);
            Scribe_Values.Look(ref burnedSinceHeat,"rmFuelBurnedSinceHeat");
            Scribe_Values.Look(ref premiumSinceHeat,"rmPremiumBurnedSinceHeat");
            Scribe_Values.Look(ref clippedCredit,"rmFuelClippedCredit");
            if(Scribe.mode==LoadSaveMode.PostLoadInit)
            {
                Credits=saved==null || saved.Any(s=>s==null) ? new List<RM_FuelCredit>() : saved.Select(s=>new RM_FuelCredit {Material=s.material,Remaining=s.remaining,UnitsPerItem=s.unitsPerItem,Premium=s.premium}).ToList();
                if((saved!=null && saved.Any(s=>s==null)) || !RM_FuelKernel.Valid(Credits,Refuelable?.Fuel ?? 0) || Credits.Any(s=>DefDatabase<ThingDef>.GetNamedSilentFail(s.Material)==null) || double.IsNaN(burnedSinceHeat) || double.IsInfinity(burnedSinceHeat) || double.IsNaN(premiumSinceHeat) || double.IsInfinity(premiumSinceHeat))
                {
                    Credits.Clear(); burnedSinceHeat=premiumSinceHeat=0;
                    Log.Warning("[RM LeaningScrub] Invalid material fuel evidence on "+parent+"; fuel retained without a premium heat claim.");
                }
                saved=null;
            }
        }

        public override string CompInspectStringExtra()
        {
            return "Material fuel credits: "+RM_FuelKernel.Total(Credits).ToString("0.##")+"; capacity-clipped credit: "+clippedCredit.ToString("0.##")+".";
        }

        public bool Intake(List<Thing> things)
        {
            var fuel=Refuelable;
            if(fuel==null)return true;
            double multiplier=fuel.Props.FuelMultiplierCurrentDifficulty;
            double available=things.Sum(t=>t.stackCount*Value(t)*multiplier);
            if(fuel.Props.atomicFueling && available<fuel.Props.fuelCapacity-fuel.Fuel)return false;
            while(things.Count>0 && fuel.Fuel<fuel.TargetFuelLevel)
            {
                int index=things.Count-1; Thing thing=things[index]; things.RemoveAt(index);
                double value=Value(thing);
                if(value<=0 || multiplier<=0)continue;
                double units=value*multiplier;
                int count=Math.Min(thing.stackCount,(int)Math.Min(int.MaxValue,Math.Ceiling((fuel.TargetFuelLevel-fuel.Fuel)/units)));
                if(count<=0)continue;
                float before=fuel.Fuel;
                RM_MaterialFuelPatches.intakeMaterial=thing.def.defName;
                RM_MaterialFuelPatches.intakePremium=On && thing.def.GetModExtension<RM_MaterialFuelExtension>()?.premium==true;
                RM_MaterialFuelPatches.intakeUnits=units;
                RM_MaterialFuelPatches.intakeCount=count;
                try { fuel.Refuel((float)(count*value)); }
                finally { RM_MaterialFuelPatches.intakeMaterial=null; }
                clippedCredit+=Math.Max(0,count*units-(fuel.Fuel-before));
                thing.SplitOff(count).Destroy();
            }
            return false;
        }

        internal static double Value(Thing thing)
        {
            if(!On || thing.def.GetModExtension<RM_MaterialFuelExtension>()?.premium!=true)return 1;
            return PremiumValue;
        }

        internal static float PremiumValue
        {
            get
            {
                float value=RM_LeaningScrubSettings.premiumCaneFuelValue;
                return float.IsNaN(value) || float.IsInfinity(value) ? 0 : Math.Max(0,value);
            }
        }

        public bool Eject()
        {
            var fuel=Refuelable;
            if(fuel==null)return true;
            // Eject physical whole items, not doubled wood from premium credit.
            // Fractional item credit is lost explicitly rather than minted.
            double unknown=Math.Max(0,fuel.Fuel-RM_FuelKernel.Total(Credits));
            var ordinary=fuel.Props.fuelFilter.AllowedThingDefs.FirstOrDefault();
            if(ordinary!=null)Drop(ordinary,(int)Math.Floor(unknown/Math.Max(double.Epsilon,fuel.Props.FuelMultiplierCurrentDifficulty)));
            foreach(var credit in Credits)
            {
                var def=DefDatabase<ThingDef>.GetNamedSilentFail(credit.Material);
                if(def!=null)Drop(def,(int)Math.Floor(credit.Remaining/credit.UnitsPerItem));
            }
            fuel.ConsumeFuel(fuel.Fuel);
            Credits.Clear(); burnedSinceHeat=premiumSinceHeat=0;
            return false;
        }

        private void Drop(ThingDef def,int count)
        {
            while(count>0)
            {
                Thing item=ThingMaker.MakeThing(def); item.stackCount=Math.Min(count,def.stackLimit); count-=item.stackCount;
                GenPlace.TryPlaceThing(item,parent.Position,parent.Map,ThingPlaceMode.Near); item.SetForbidden(true);
            }
        }
    }

    [StaticConstructorOnStartup]
    public static class RM_MaterialFuelPatches
    {
        [ThreadStatic] public static string intakeMaterial;
        [ThreadStatic] public static bool intakePremium;
        [ThreadStatic] public static double intakeUnits;
        [ThreadStatic] public static int intakeCount;
        static RM_MaterialFuelPatches()
        {
            var h=new Harmony("mandrake.rm.material-fuel");
            h.Patch(AccessTools.Method(typeof(CompRefuelable),"Refuel",new[]{typeof(List<Thing>)}),prefix:new HarmonyMethod(typeof(RM_MaterialFuelPatches),nameof(IntakePrefix)));
            h.Patch(AccessTools.Method(typeof(CompRefuelable),"Refuel",new[]{typeof(float)}),prefix:new HarmonyMethod(typeof(RM_MaterialFuelPatches),nameof(FuelBefore)),postfix:new HarmonyMethod(typeof(RM_MaterialFuelPatches),nameof(Refueled)));
            h.Patch(AccessTools.Method(typeof(CompRefuelable),"ConsumeFuel"),prefix:new HarmonyMethod(typeof(RM_MaterialFuelPatches),nameof(FuelBefore)),postfix:new HarmonyMethod(typeof(RM_MaterialFuelPatches),nameof(Consumed)));
            h.Patch(AccessTools.Method(typeof(CompRefuelable),"EjectFuel"),prefix:new HarmonyMethod(typeof(RM_MaterialFuelPatches),nameof(EjectPrefix)));
            h.Patch(AccessTools.Method(typeof(RefuelWorkGiverUtility), "FindBestFuel"), prefix: new HarmonyMethod(typeof(RM_MaterialFuelPatches), nameof(FindBestFuelPrefix)));
            h.Patch(AccessTools.Method(typeof(RefuelWorkGiverUtility), "FindAllFuel"), prefix: new HarmonyMethod(typeof(RM_MaterialFuelPatches), nameof(FindAllFuelPrefix)));
            foreach(string name in new[]{"CompTick","CompTickRare"})
                h.Patch(AccessTools.Method(typeof(CompHeatPusher),name),transpiler:new HarmonyMethod(typeof(RM_MaterialFuelPatches),nameof(HeatTranspiler)));
        }
        private static bool FilterZeroCredit(Thing consumer)
        {
            return RM_CompMaterialFuel.On && RM_CompMaterialFuel.PremiumValue <= 0
                && consumer.TryGetComp<RM_CompMaterialFuel>() != null;
        }

        // Use the native searches with a material-aware predicate only for the zero-credit setting.
        public static bool FindBestFuelPrefix(Pawn __0, Thing __1, ref Thing __result)
        {
            if (!FilterZeroCredit(__1)) return true;
            var filter = __1.TryGetComp<CompRefuelable>().Props.fuelFilter;
            __result = GenClosest.ClosestThingReachable(__0.Position, __0.Map, filter.BestThingRequest,
                PathEndMode.ClosestTouch, TraverseParms.For(__0), 9999f,
                t => !t.IsForbidden(__0) && __0.CanReserve(t) && filter.Allows(t) && RM_CompMaterialFuel.Value(t) > 0);
            return false;
        }

        public static bool FindAllFuelPrefix(Pawn __0, Thing __1, ref List<Thing> __result)
        {
            if (!FilterZeroCredit(__1)) return true;
            var fuel = __1.TryGetComp<CompRefuelable>();
            var filter = fuel.Props.fuelFilter;
            int count = fuel.GetFuelCountToFullyRefuel();
            __result = RefuelWorkGiverUtility.FindEnoughReservableThings(__0, __1.Position, new IntRange(count, count),
                t => filter.Allows(t) && RM_CompMaterialFuel.Value(t) > 0);
            return false;
        }

        public static bool IntakePrefix(CompRefuelable __instance,List<Thing> fuelThings) => __instance.parent.TryGetComp<RM_CompMaterialFuel>()?.Intake(fuelThings) ?? true;
        public static bool EjectPrefix(CompRefuelable __instance) => __instance.parent.TryGetComp<RM_CompMaterialFuel>()?.Eject() ?? true;
        public static void FuelBefore(CompRefuelable __instance,out float __state) { __state=__instance.Fuel; }
        public static void Refueled(CompRefuelable __instance,float __state)
        {
            var c=__instance.parent.TryGetComp<RM_CompMaterialFuel>(); if(c==null)return;
            if(__instance.Fuel<__state)c.Burn(__state,__state-__instance.Fuel);
            else
            {
                string material=intakeMaterial ?? __instance.Props.fuelFilter.AllowedThingDefs.FirstOrDefault()?.defName;
                if(intakeMaterial!=null)
                    // Actual post-refuel fuel is the capacity of this addition:
                    // engine rounding/clipping cannot mint material credit.
                    RM_FuelKernel.Add(c.Credits,material,intakeCount,intakeUnits,__instance.Fuel,__state,intakePremium);
                else if(material!=null)c.Record(material,__instance.Fuel-__state,__instance.Props.FuelMultiplierCurrentDifficulty,false);
            }
        }
        public static void Consumed(CompRefuelable __instance,float __state) { __instance.parent.TryGetComp<RM_CompMaterialFuel>()?.Burn(__state,__state-__instance.Fuel); }
        public static float ScaleHeat(float heat,CompHeatPusher comp) => heat*(comp.parent.TryGetComp<RM_CompMaterialFuel>()?.HeatFactor() ?? 1f);
        public static IEnumerable<CodeInstruction> HeatTranspiler(IEnumerable<CodeInstruction> source)
        {
            FieldInfo field=AccessTools.Field(typeof(CompProperties_HeatPusher),"heatPerSecond");
            foreach(var instruction in source)
            {
                yield return instruction;
                if(instruction.opcode==OpCodes.Ldfld && Equals(instruction.operand,field))
                {
                    yield return new CodeInstruction(OpCodes.Ldarg_0);
                    yield return new CodeInstruction(OpCodes.Call,AccessTools.Method(typeof(RM_MaterialFuelPatches),nameof(ScaleHeat)));
                }
            }
        }
    }
}
