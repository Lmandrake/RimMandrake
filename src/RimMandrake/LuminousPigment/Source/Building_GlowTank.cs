using System.Collections.Generic;
using RimWorld;
using UnityEngine;
using Verse;
using RimMandrake.Shared;

namespace RimMandrake.LuminousPigment
{
    // Spec §2.5. Building_PlantGrower + a seeding gate: the tank refuses to
    // grow anything until it holds one unit of fresh crowncarpet in its
    // CompRefuelable "seed culture" (fuelCapacity 1, consumeFuelOnlyWhenUsed
    // -- the seed is consumed once, on the first successful sow, not drained
    // per tick). A power outage longer than tankPowerGraceHours (Mod
    // Settings) kills the crop AND the seed culture -- a blackout costs a
    // mat, not just a crop (ruling).
    //
    // Ocean water (spec §2.5, DESIGN_PASS LP-2 / GLOW_TANK_LIQUID_FEED_1):
    // with FlowWorks loaded and tankNeedsWater on, the tank drinks salt or
    // boiling water from a FlowWorks liquid tank on its net (an adjacent
    // tank, or one on a hose run touching it) through FlowWorksWaterBridge.
    // It keeps a small reserve (RM_GlowTankWater); dry, the crop's growth
    // pauses (Patch_Plant_GrowthRate_GlowTank) and the inspect string says
    // so. Nothing dies of thirst. Without FlowWorks: power + seed alone.
    // IPlantToGrowSettable re-declared deliberately: Building_PlantGrower's
    // own CanAcceptSowNow() is a plain (non-virtual) implicit interface
    // implementation, RimSage-verified (RimWorld/Building_PlantGrower.cs:115,
    // no `virtual`). WorkGiver_GrowerSow calls it through an
    // IPlantToGrowSettable reference, so a plain C# override cannot reach
    // it -- re-listing the interface here plus a `new` method of the same
    // name rebinds the interface dispatch slot for THIS type, which is the
    // standard fix for hiding a non-virtual base member behind an interface.
    public class Building_GlowTank : Building_PlantGrower, IPlantToGrowSettable
    {
        private CompRefuelable seedComp;
        private CompPowerTrader powerComp;
        private int unpoweredTicks;
        private int waterReserveTicks;
        private string lastWaterDrawn;
        // The culture is established once the first sow has taken (the seed unit is consumed then); a blackout clears it.
        private bool established;
        /// <summary>GLOW_TANK_SEED_LIVE_SOW_1: an established culture glows on its own (Patch_CompRefuelable_GlowTankLit).</summary>
        public bool Established => established;

        private static int TicksPerUnit => RM_GlowTankWater.TicksPerUnit(LuminousPigmentSettings.tankWaterUnitsPerDay);

        private static bool WaterGateActive =>
            RM_GlowTankWater.GateActive(LuminousPigmentSettings.tankNeedsWater, FlowWorksWaterBridge.Present);

        /// <summary>True while the water gate applies and the reserve is empty: growth is paused.</summary>
        public bool Parched => RM_GlowTankWater.Parched(WaterGateActive, TicksPerUnit, waterReserveTicks);

        public override void SpawnSetup(Map map, bool respawningAfterLoad)
        {
            base.SpawnSetup(map, respawningAfterLoad);
            seedComp = GetComp<CompRefuelable>();
            powerComp = GetComp<CompPowerTrader>();
            LightLedger.Tag(GetComp<CompGlower>(), "deepfire");   // DEEPFIRE_WORLD_LIGHT_1: its glow is deepfire light
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Values.Look(ref unpoweredTicks, "rmGlowTankUnpoweredTicks", 0);
            Scribe_Values.Look(ref waterReserveTicks, "rmGlowTankWaterReserveTicks", 0);
            Scribe_Values.Look(ref lastWaterDrawn, "rmGlowTankLastWater");
            Scribe_Values.Look(ref established, "rmGlowTankEstablished", false);
        }

        public new bool CanAcceptSowNow()
        {
            if (!established && (seedComp == null || !seedComp.HasFuel)) return false;
            return base.CanAcceptSowNow();
        }

        public override string GetInspectString()
        {
            string text = base.GetInspectString();
            string water = WaterLine();
            return water == null ? Append(text, SeedLine()) : Append(Append(text, SeedLine()), water);
        }

        private bool WantsSeed => !established && seedComp != null && !seedComp.HasFuel;

        private string SeedLine()
        {
            if (WantsSeed) return "RM_LuminousPigment_Pane_GlowTank_NoSeed".Translate().Resolve();
            return Parched ? null : "RM_LuminousPigment_Pane_GlowTank_Wet".Translate().Resolve();
        }

        private static string Append(string text, string line)
        {
            if (line == null) return text;
            return string.IsNullOrEmpty(text) ? line : text + "\n" + line;
        }

        private string WaterLine()
        {
            if (Parched) return "RM_LuminousPigment_Pane_GlowTank_Dry".Translate().Resolve();
            if (WantsSeed || !DrinksWater) return null;
            int hours = Mathf.FloorToInt(waterReserveTicks / (float)GenDate.TicksPerHour);
            if (hours <= 0) return "RM_LuminousPigment_Pane_GlowTank_WaterUnderHour".Translate().Resolve();
            return hours == 1 ? "RM_LuminousPigment_Pane_GlowTank_WaterOneHour".Translate().Resolve()
                : "RM_LuminousPigment_Pane_GlowTank_WaterHours".Translate(RM_PaneText.NumberWord(hours)).Resolve();
        }

        private static bool DrinksWater => WaterGateActive && TicksPerUnit > 0;

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            foreach (StatDrawEntry e in base.SpecialDisplayStats())
            {
                yield return e;
            }
            yield return RM_PaneText.Row(this, "RM_LuminousPigment_Card_TankSeed_Label".Translate(),
                "RM_LuminousPigment_Card_TankSeed_Value".Translate(), "RM_LuminousPigment_Card_TankSeed_Report".Translate(), 0);
            if (DrinksWater)
            {
                yield return RM_PaneText.Row(this, "RM_LuminousPigment_Card_TankWater_Label".Translate(), ReserveValue(),
                    "RM_LuminousPigment_Card_TankWater_Report".Translate(LuminousPigmentSettings.tankWaterUnitsPerDay.ToString("0.#")), 1);
                yield return RM_PaneText.Row(this, "RM_LuminousPigment_Card_TankSource_Label".Translate(),
                    "RM_LuminousPigment_Card_TankSource_Value".Translate(), "RM_LuminousPigment_Card_TankSource_Report".Translate(), 2);
                yield return RM_PaneText.Row(this, "RM_LuminousPigment_Card_TankDry_Label".Translate(),
                    "RM_LuminousPigment_Card_TankDry_Value".Translate(), "RM_LuminousPigment_Card_TankDry_Report".Translate(), 3);
            }
            else
            {
                yield return RM_PaneText.Row(this, "RM_LuminousPigment_Card_TankSource_Label".Translate(),
                    "RM_LuminousPigment_Card_TankSource_ValueNone".Translate(), "RM_LuminousPigment_Card_TankSource_ReportNone".Translate(), 2);
            }
            float grace = LuminousPigmentSettings.tankPowerGraceHours;
            yield return RM_PaneText.Row(this, "RM_LuminousPigment_Card_TankPower_Label".Translate(),
                grace > 0f ? "RM_LuminousPigment_Card_TankPower_Value".Translate(grace.ToString("0.#")) : "RM_LuminousPigment_Card_TankPower_ValueNever".Translate(),
                grace > 0f ? "RM_LuminousPigment_Card_TankPower_Report".Translate() : "RM_LuminousPigment_Card_TankPower_ReportNever".Translate(), 4);
        }

        private string ReserveValue()
        {
            if (Parched) return "RM_LuminousPigment_Card_TankWater_ValueDry".Translate().Resolve();
            string key = lastWaterDrawn == RM_GlowTankWater.BoilingWater ? "RM_LuminousPigment_Card_TankWater_ValueBoiling"
                : lastWaterDrawn == RM_GlowTankWater.SaltWater ? "RM_LuminousPigment_Card_TankWater_ValueSalt" : "RM_LuminousPigment_Card_TankWater_Value";
            return key.Translate((waterReserveTicks / (float)GenDate.TicksPerHour).ToString("0.0")).Resolve();
        }

        /// <summary>LP-2: drink while running, top up from the net at the refill mark.</summary>
        private void TickWater()
        {
            if (!WaterGateActive) return;
            int perUnit = TicksPerUnit;
            if (perUnit <= 0) return;
            if (powerComp == null || powerComp.PowerOn)
            {
                waterReserveTicks = RM_GlowTankWater.Drain(waterReserveTicks, GenTicks.TickRareInterval);
            }
            if (RM_GlowTankWater.WantsDraw(waterReserveTicks, perUnit))
            {
                string drawn = FlowWorksWaterBridge.TryDrawOceanUnit(this);
                if (drawn != null)
                {
                    waterReserveTicks = RM_GlowTankWater.Refill(waterReserveTicks, perUnit);
                    lastWaterDrawn = drawn;
                }
            }
        }

        /// <summary>First successful sow: a plant stands in the tank, so the seed unit is spent and the culture lives on its own.</summary>
        private void TryEstablish()
        {
            if (established || seedComp == null || !seedComp.HasFuel) return;
            foreach (IntVec3 cell in this.OccupiedRect())
            {
                if (cell.GetPlant(Map) != null)
                {
                    established = true;           // set first: the RanOutOfFuel signal re-reads the glow
                    seedComp.ConsumeFuel(seedComp.Fuel);
                    GetComp<CompGlower>()?.UpdateLit(Map);
                    return;
                }
            }
        }

        public override void TickRare()
        {
            base.TickRare();
            TickWater();
            TryEstablish();

            if (powerComp == null) return;
            if (powerComp.PowerOn)
            {
                unpoweredTicks = 0;
                return;
            }

            unpoweredTicks += GenTicks.TickRareInterval;
            int graceTicks = (int)(LuminousPigmentSettings.tankPowerGraceHours * 2500f); // 2500 ticks/hour
            if (graceTicks <= 0) return; // grace disabled by settings (0h) never kills.
            if (unpoweredTicks < graceTicks) return;

            // Blackout past the grace window: the culture and any crop die.
            unpoweredTicks = 0;
            established = false;
            if (seedComp != null && seedComp.HasFuel)
            {
                seedComp.ConsumeFuel(seedComp.Fuel);
            }
            GetComp<CompGlower>()?.UpdateLit(Map);
            foreach (IntVec3 cell in this.OccupiedRect())
            {
                Plant plant = cell.GetPlant(Map);
                if (plant != null && plant.def.defName == "RM_CrowncarpetCultured")
                {
                    plant.Destroy(DestroyMode.Vanish);
                }
            }
        }
    }
}
