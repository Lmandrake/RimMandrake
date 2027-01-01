using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using RimMandrake.Shared;

namespace RimMandrake.TrueWeight
{
    /// <summary>Mod Settings: seven plain switches and the numbers of the laws. The defaults are what ships.</summary>
    public class RM_WeightSettings : ModSettings
    {
        public static bool bodies = true, built = true, goods = true, designed = true, pull = true, wagons = true, holds = true;
        public static float roadDraft = 0.085f, softGround = 1f, largeHold = 6000f, lightHold = 1500f, airHold = 20000f, orbitalHold = 100000f, orbitalRoom = 200f;

        private static readonly FieldInfo[] fields = typeof(RM_WeightSettings).GetFields(BindingFlags.Public | BindingFlags.Static);
        private static readonly Dictionary<string, object> shipped = fields.ToDictionary(f => f.Name, f => f.GetValue(null));   // last: it reads the fields above
        public static void Defaults() { foreach (FieldInfo f in fields) f.SetValue(null, shipped[f.Name]); }

        /// <summary>The draft of a ground, as the player's slider lets it differ from the road.</summary>
        public static float Ground(float draft) => roadDraft + Mathf.Max(0f, draft - roadDraft) * softGround;

        public override void ExposeData()
        {
            Scribe_Values.Look(ref bodies, "bodies", true); Scribe_Values.Look(ref built, "built", true); Scribe_Values.Look(ref goods, "goods", true); Scribe_Values.Look(ref designed, "designed", true);
            Scribe_Values.Look(ref pull, "pull", true); Scribe_Values.Look(ref wagons, "wagons", true); Scribe_Values.Look(ref holds, "holds", true);
            Scribe_Values.Look(ref roadDraft, "roadDraft", 0.085f); Scribe_Values.Look(ref softGround, "softGround", 1f);
            Scribe_Values.Look(ref largeHold, "largeHold", 6000f); Scribe_Values.Look(ref lightHold, "lightHold", 1500f);
            Scribe_Values.Look(ref airHold, "airHold", 20000f); Scribe_Values.Look(ref orbitalHold, "orbitalHold", 100000f); Scribe_Values.Look(ref orbitalRoom, "orbitalRoom", 200f);
        }
    }

    public class RM_TrueWeightMod : Mod
    {
        private Vector2 scroll; private float height = 900f; private string search = "";
        public RM_TrueWeightMod(ModContentPack content) : base(content) { GetSettings<RM_WeightSettings>(); }
        public override string SettingsCategory() => "RM_Weight_Title".Translate();

        public override void DoSettingsWindowContents(Rect inRect)
        {
            var view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(height, inRect.height));
            Widgets.BeginScrollView(inRect, ref scroll, view);
            var l = new Listing_Standard { ColumnWidth = Mathf.Min(view.width, 640f), maxOneColumn = true };
            l.Begin(view);
            search = SettingsKitDrawer.SearchBox(l, search);
            if (Head(l, "RM_Weight_SecMass"))
            {
                Box(l, "RM_Weight_SetBodies", ref RM_WeightSettings.bodies); Box(l, "RM_Weight_SetBuilt", ref RM_WeightSettings.built); Box(l, "RM_Weight_SetGoods", ref RM_WeightSettings.goods);
                Box(l, "RM_Weight_SetDesigned", ref RM_WeightSettings.designed);
            }
            if (Head(l, "RM_Weight_SecPull"))
            {
                Box(l, "RM_Weight_SetPull", ref RM_WeightSettings.pull); Box(l, "RM_Weight_SetWagons", ref RM_WeightSettings.wagons);
                float horse = RM_StrengthKernel.PullDay(RM_WeightDefOf.RM_StrengthLaw.law, RM_WeightDefOf.RM_StrengthLaw.law.builds.First(b => b.name == "hooves"), 829.4f);
                Slide(l, "RM_Weight_SetDraft", ref RM_WeightSettings.roadDraft, 0.03f, 0.25f, 0.005f, RM_WeightSettings.roadDraft.ToString("0.0%"), (horse / RM_WeightSettings.roadDraft).ToString("#,0"));
                Slide(l, "RM_Weight_SetGround", ref RM_WeightSettings.softGround, 0f, 1.5f, 0.05f, RM_WeightSettings.softGround.ToStringPercent());
                Slide(l, "RM_Weight_SetLarge", ref RM_WeightSettings.largeHold, 1000f, 12000f, 250f, RM_WeightSettings.largeHold.ToString("#,0"));
                Slide(l, "RM_Weight_SetLight", ref RM_WeightSettings.lightHold, 250f, 4000f, 50f, RM_WeightSettings.lightHold.ToString("#,0"));
            }
            if (Head(l, "RM_Weight_SecHolds"))
            {
                Box(l, "RM_Weight_SetHolds", ref RM_WeightSettings.holds);
                Slide(l, "RM_Weight_SetAir", ref RM_WeightSettings.airHold, 500f, 60000f, 500f, RM_WeightSettings.airHold.ToString("#,0"));
                Slide(l, "RM_Weight_SetOrbital", ref RM_WeightSettings.orbitalHold, 2000f, 250000f, 1000f, RM_WeightSettings.orbitalHold.ToString("#,0"));
                Slide(l, "RM_Weight_SetRoom", ref RM_WeightSettings.orbitalRoom, 20f, 1000f, 10f, RM_WeightSettings.orbitalRoom.ToString("#,0"));
            }
            l.Gap();
            if (l.ButtonText("RM_Weight_Defaults".Translate())) RM_WeightSettings.Defaults();
            height = l.CurHeight + 20f;
            l.End();
            Widgets.EndScrollView();
        }

        private bool Found(string key) => string.IsNullOrWhiteSpace(search) || SettingsKitCore.Matches(key.Translate().RawText, search);
        private bool Head(Listing_Standard l, string key)
        {
            l.GapLine(); Text.Font = GameFont.Medium; l.Label(key.Translate()); Text.Font = GameFont.Small;
            return true;
        }
        private void Box(Listing_Standard l, string key, ref bool v) { if (Found(key)) l.CheckboxLabeled(key.Translate(), ref v, (key + "Tip").Translate()); }
        private void Slide(Listing_Standard l, string key, ref float v, float min, float max, float step, string shown, string more = "")
        {
            if (!Found(key)) return;
            l.Label(key.Translate(shown, more), -1f, (key + "Tip").Translate());
            float x = l.Slider(v, min, max);
            if (Mathf.Abs(x - v) > step * 0.01f) v = Mathf.Round(x / step) * step;
        }

        public override void WriteSettings()
        {
            base.WriteSettings();
            RM_TrueWeightStart.Write();
        }
    }

    [StaticConstructorOnStartup]
    public static class RM_TrueWeightStart
    {
        private const string Tag = "[RimMandrake.TrueWeight] ";
        private static bool ready;

        static RM_TrueWeightStart()
        {
            var h = new Harmony("mandrake.rm.trueweight");
            Type calc = typeof(CollectionsMassCalculator), way = typeof(Caravan_PathFollower), eta = typeof(CaravanArrivalTimeEstimator), day = typeof(TilesPerDayCalculator);
            Type ts = typeof(List<TransferableOneWay>), sb = typeof(StringBuilder), tile = typeof(PlanetTile);
            Apply(h, AccessTools.Method(typeof(CostListCalculator), "CostListAdjusted", new[] { typeof(BuildableDef), typeof(ThingDef), typeof(bool) }), typeof(Patch_RM_WeightCost), "cost", "a wall of stone takes twice as many");
            Apply(h, AccessTools.Method(typeof(StatWorker_MarketValue), "CalculatedBaseMarketValue"), typeof(Patch_RM_WeightPrice), "price", "a piece keeps its price");
            Apply(h, AccessTools.Method(typeof(ThingSetMaker), "Generate", new[] { typeof(ThingSetMakerParams) }), typeof(Patch_RM_WeightOld), "rewards", "a reward is picked at the base game's weights");
            Apply(h, AccessTools.Method(typeof(ThingSetMaker), "CanGenerate"), typeof(Patch_RM_WeightOld), "rewards-ask", "and so is the question before it");
            Apply(h, AccessTools.Method(AccessTools.TypeByName("RimWorld.RaidLootDistributor"), "DistributeLoot"), typeof(Patch_RM_WeightOld), "raid-loot", "raiders bring what they brought");
            Apply(h, AccessTools.Method(typeof(MassUtility), "Capacity"), typeof(Patch_RM_WeightPack), "pack", "a beast carries its real pack");
            Apply(h, AccessTools.Method(calc, "Capacity", new[] { typeof(List<ThingCount>), sb }), typeof(Patch_RM_WeightCapacity), "team", "the team's pull is the limit of a caravan with wagons");
            Apply(h, AccessTools.Method(calc, "CapacityTransferables"), typeof(Patch_RM_WeightAsk), "window", "the caravan window sees the wagons that you take");
            Apply(h, AccessTools.Method(calc, "CapacityLeftAfterTransfer"), typeof(Patch_RM_WeightAskLeft), "window-left", "and those that stay");
            Apply(h, AccessTools.Method(typeof(CaravanFormingUtility), "CapacityLeft"), typeof(Patch_RM_WeightAskForming), "forming", "and those that are being fetched");
            Apply(h, AccessTools.Method(typeof(JobDriver_PrepareCaravan_GatherItems), "IsUsableCarrier"), typeof(Patch_RM_WeightCarrier), "carrier", "beasts of a caravan with a wagon take its load");
            Apply(h, AccessTools.Method(typeof(Pawn_InventoryTracker), "TransferCaravanItemsToCarrier"), typeof(Patch_RM_WeightHandOver), "hand-over", "also when their own packs are full");
            Apply(h, AccessTools.Method(way, "CostToMove", new[] { typeof(int), tile, tile, typeof(int?), typeof(bool), sb, typeof(string), typeof(bool) }), typeof(Patch_RM_WeightGround), "ground", "soft ground slows a loaded wagon");
            Apply(h, AccessTools.Method(way, "CostToMove", new[] { typeof(Caravan), tile, tile, typeof(int?) }), typeof(Patch_RM_WeightWay), "way", "for a caravan on its way");
            Apply(h, AccessTools.Method(day, "ApproxTilesPerDay", new[] { typeof(Caravan), sb }), typeof(Patch_RM_WeightWay), "way-shown", "in its speed");
            Apply(h, AccessTools.Method(eta, "EstimatedTicksToArrive", new[] { typeof(Caravan), typeof(bool) }), typeof(Patch_RM_WeightWay), "way-arrives", "and in its time of arrival");
            Apply(h, AccessTools.Method(eta, "EstimatedTicksToArrive", new[] { tile, tile, typeof(Caravan) }), typeof(Patch_RM_WeightWay), "way-asked", "to any place");
            Apply(h, AccessTools.Method(day, "ApproxTilesPerDay", new[] { ts, typeof(float), typeof(float), tile, tile, typeof(bool), sb }), typeof(Patch_RM_WeightWayWindow), "way-window", "the window's speed counts the ground");
            Apply(h, AccessTools.Method(day, "ApproxTilesPerDayLeftAfterTransfer"), typeof(Patch_RM_WeightWayLeft), "way-window-left", "of both halves of a split");
            Apply(h, AccessTools.Method(day, "ApproxTilesPerDay", new[] { typeof(List<ThingCount>), typeof(float), typeof(float), tile, tile, typeof(bool), sb }), typeof(Patch_RM_WeightWayTrade), "way-trade", "and of a trade");
            Apply(h, AccessTools.PropertyGetter(typeof(Dialog_FormCaravan), "TicksToArrive"), typeof(Patch_RM_WeightWayDialog), "way-dialog", "and the days to the goal");
            Apply(h, AccessTools.Method(typeof(Dialog_LoadTransporters), "CheckForErrors"), typeof(Patch_RM_WeightRoomCheck), "room", "a full hold takes no more");
            Apply(h, AccessTools.Method(typeof(Dialog_LoadTransporters), "DoWindowContents"), typeof(Patch_RM_WeightRoomShown), "room-shown", "the window says how much room is left");
            Apply(h, AccessTools.Method(typeof(CompLaunchable), "CanLaunch"), typeof(Patch_RM_WeightRoomLaunch), "room-launch", "an overfull craft stays down");
            Apply(h, AccessTools.Method(typeof(CompTransporter), "CompInspectStringExtra"), typeof(Patch_RM_WeightRoomLine), "room-line", "an orbital craft names its room");
            // after every other mod's own start: what they write onto a def is then what we read
            LongEventHandler.ExecuteWhenFinished(Begin);
        }

        private static void Begin()
        {
            try
            {
                RM_Bodies.Load();
                List<StatPart> parts = StatDefOf.Mass.parts;
                int at = parts.FindIndex(p => p is StatPart_BodySize);
                parts.Insert(at + 1, new RM_StatPart_TrueWeight { parentStat = StatDefOf.Mass });
                ready = true;
                Write();
                Hands();
            }
            catch (Exception e) { Log.Error(Tag + "the masses could NOT be written, the base game's stand: " + e); }
        }

        /// <summary>Writes what the switches ask for onto the defs. It may run again at any time.</summary>
        public static void Write()
        {
            if (!ready) return;
            // in this order: each layer reads what the one below it wrote
            RM_Masses.Restore(); RM_Designed.Apply(); RM_Masses.Read(); RM_Masses.Apply(); RM_Holds.Apply();
            Log.Message(Tag + "written: " + RM_Masses.goodsChanged + " goods, " + RM_Masses.builtChanged + " built things, " + RM_Masses.recipesChanged + " recipes, " + RM_Designed.written + " designed things, " + RM_Bodies.All.Count() + " bodies, " + RM_Holds.kinds.Count + " shuttles");
        }

        /// <summary>Gimme A Hand asks each tool that bears a load which part is left for the hands. A wagon stands on its own wheels: a tenth.</summary>
        private static void Hands()
        {
            object tools = AccessTools.TypeByName("RimMandrake.GimmeAHand.RM_Hands")?.GetField("Tools")?.GetValue(null);
            if (tools is List<Func<Thing, float?>> l) l.Add(t => RM_Wagons.Of(t) != null ? 0.1f : (float?)null);
        }

        private static void Apply(Harmony h, MethodBase target, Type patch, string rule, string detail)
        {
            if (target == null) { Log.Error(Tag + rule + ": TARGET METHOD NOT FOUND, this rule is NOT in effect"); return; }
            try
            {
                MethodInfo pre = AccessTools.Method(patch, "Prefix"), post = AccessTools.Method(patch, "Postfix"), fin = AccessTools.Method(patch, "Finalizer");
                h.Patch(target, prefix: pre == null ? null : new HarmonyMethod(pre), postfix: post == null ? null : new HarmonyMethod(post), finalizer: fin == null ? null : new HarmonyMethod(fin));
                Log.Message(Tag + rule + ": armed; " + detail);
            }
            catch (Exception e) { Log.Error(Tag + rule + ": patch FAILED, rule NOT in effect: " + e.Message); }
        }
    }

    // ---- what things cost and what they are worth ----
    internal static class Patch_RM_WeightCost
    {
        public static bool Prefix(BuildableDef entDef, ThingDef stuff, ref List<ThingDefCountClass> __result)
        {
            List<ThingDefCountClass> l = RM_Masses.Cost(entDef, stuff);
            if (l == null) return true;
            __result = l; return false;
        }
    }
    internal static class Patch_RM_WeightPrice
    {
        public static void Postfix(BuildableDef def, ThingDef stuffDef, ref float __result) { __result += RM_Masses.PriceBack(def, stuffDef); }
    }
    internal static class Patch_RM_WeightOld
    {
        public static void Prefix() { RM_Masses.countingOld++; }
        public static void Finalizer() { RM_Masses.countingOld--; }
    }

    // ---- what a caravan moves ----
    internal static class Patch_RM_WeightPack
    {
        public static bool Prefix(Pawn p, StringBuilder explanation, ref float __result)
        {
            if (!RM_WeightSettings.pull || p == null || !MassUtility.CanEverCarryAnything(p)) return true;
            float? kg = RM_Bodies.Pack(p);
            if (!kg.HasValue) return true;
            __result = kg.Value;
            if (explanation != null)
            {
                if (explanation.Length > 0) explanation.AppendLine();
                explanation.Append("  - " + p.LabelShortCap + ": " + kg.Value.ToStringMassOffset());
            }
            return false;
        }
    }
    internal static class Patch_RM_WeightCapacity
    {
        public static bool Prefix(List<ThingCount> thingCounts, StringBuilder explanation, ref float __result)
        {
            float? kg = RM_Wagons.Capacity(thingCounts, explanation);
            if (!kg.HasValue) return true;
            __result = kg.Value; return false;
        }
    }
    internal static class Patch_RM_WeightAsk
    {
        public static void Prefix(List<TransferableOneWay> transferables) { RM_Wagons.AskStart(transferables, false); }
        public static void Finalizer() { RM_Wagons.AskEnd(); }
    }
    internal static class Patch_RM_WeightAskLeft
    {
        public static void Prefix(List<TransferableOneWay> transferables) { RM_Wagons.AskStart(transferables, true); }
        public static void Finalizer() { RM_Wagons.AskEnd(); }
    }
    internal static class Patch_RM_WeightAskForming
    {
        public static void Prefix(LordJob_FormAndSendCaravan lordJob) { RM_Wagons.AskStart(lordJob.transferables, false, mask: false); }
        public static void Finalizer() { RM_Wagons.AskEnd(); }
    }
    internal static class Patch_RM_WeightCarrier
    {
        public static void Postfix(Pawn p, Pawn forPawn, ref bool __result)
        {
            if (__result || p == null || !p.Spawned || p.Downed || !p.RaceProps.packAnimal || p.IsBurning() || p.inventory == null || p.inventory.UnloadEverything || !p.IsFormingCaravan()) return;
            if (RM_Wagons.Gathers(p) && forPawn.CanReach(p, Verse.AI.PathEndMode.Touch, Danger.Deadly)) __result = true;
        }
    }

    /// <summary>The base game hands nothing to a beast whose pack is full, and tries again until it gives up with an error. With a wagon the goods go over whole.</summary>
    internal static class Patch_RM_WeightHandOver
    {
        public static bool Prefix(Pawn_InventoryTracker __instance, Pawn_InventoryTracker carrierInventory, List<Thing> ___unpackedCaravanItems)
        {
            if (!MassUtility.IsOverEncumbered(carrierInventory.pawn) || !RM_Wagons.Gathers(carrierInventory.pawn)) return true;
            foreach (Thing t in ___unpackedCaravanItems.ToList())
            {
                if (__instance.innerContainer.Contains(t)) __instance.innerContainer.TryTransferToContainer(t, carrierInventory.innerContainer, t.stackCount);
                ___unpackedCaravanItems.Remove(t);
            }
            return false;
        }
    }

    // ---- how fast it goes ----
    internal static class Patch_RM_WeightGround
    {
        public static void Postfix(PlanetTile start, PlanetTile end, StringBuilder explanation, bool immobile, ref int __result) { if (!immobile) RM_Wagons.Slow(start, end, ref __result, explanation); }
    }
    internal static class Patch_RM_WeightWay
    {
        public static void Prefix(Caravan caravan) { RM_Wagons.WayStart(caravan); }
        public static void Finalizer() { RM_Wagons.WayEnd(); }
    }
    internal static class Patch_RM_WeightWayWindow
    {
        public static void Prefix(List<TransferableOneWay> transferables, float massUsage) { Start(transferables, false, massUsage); }
        public static void Finalizer() { RM_Wagons.WayEnd(); }
        internal static void Start(List<TransferableOneWay> ts, bool left, float usage)
        {
            RM_Wagons.AskStart(ts, left);
            try
            {
                var counts = new List<ThingCount>();
                foreach (TransferableOneWay t in ts)
                {
                    if (!t.HasAnyThing || !(t.AnyThing is Pawn)) continue;
                    if (left) for (int i = t.things.Count - 1; i >= t.CountToTransfer; i--) counts.Add(new ThingCount(t.things[i], 1));
                    else for (int i = 0; i < t.CountToTransfer; i++) counts.Add(new ThingCount(t.things[i], 1));
                }
                RM_Wagons.WayStart(counts, usage);
            }
            finally { RM_Wagons.AskEnd(); }
        }
    }
    internal static class Patch_RM_WeightWayLeft
    {
        public static void Prefix(List<TransferableOneWay> transferables, float massUsageLeftAfterTransfer) { Patch_RM_WeightWayWindow.Start(transferables, true, massUsageLeftAfterTransfer); }
        public static void Finalizer() { RM_Wagons.WayEnd(); }
    }
    internal static class Patch_RM_WeightWayTrade
    {
        public static void Prefix(List<ThingCount> thingCounts, float massUsage) { RM_Wagons.WayStart(thingCounts, massUsage); }
        public static void Finalizer() { RM_Wagons.WayEnd(); }
    }
    internal static class Patch_RM_WeightWayDialog
    {
        public static void Prefix(Dialog_FormCaravan __instance) { Patch_RM_WeightWayWindow.Start(__instance.transferables, false, __instance.MassUsage); }
        public static void Finalizer() { RM_Wagons.WayEnd(); }
    }

    // ---- the room of an orbital craft ----
    internal static class Patch_RM_WeightRoomCheck
    {
        public static void Postfix(List<CompTransporter> ___transporters, List<TransferableOneWay> ___transferables, ref bool __result)
        {
            if (!__result) return;
            float room = ___transporters.Sum(t => RM_Holds.Room(t));
            if (room <= 0f) return;
            float used = RM_Holds.Used(___transferables);
            if (used <= room) return;
            Messages.Message("RM_Weight_RoomFull".Translate(used.ToString("#,0.#"), room.ToString("#,0")), MessageTypeDefOf.RejectInput, false);
            __result = false;
        }
    }
    internal static class Patch_RM_WeightRoomShown
    {
        public static void Postfix(Rect inRect, List<CompTransporter> ___transporters, List<TransferableOneWay> ___transferables)
        {
            float room = ___transporters.Sum(t => RM_Holds.Room(t));
            if (room <= 0f) return;
            var r = new Rect(inRect.x, inRect.y + 6f, inRect.width - 12f, 24f);
            Text.Anchor = TextAnchor.MiddleRight;
            Widgets.Label(r, RM_Holds.Line(RM_Holds.Used(___transferables), room));
            Text.Anchor = TextAnchor.UpperLeft;
            TooltipHandler.TipRegion(new Rect(r.xMax - 260f, r.y, 260f, r.height), "RM_Weight_RoomTip".Translate());
        }
    }
    internal static class Patch_RM_WeightRoomLaunch
    {
        public static void Postfix(CompLaunchable __instance, ref AcceptanceReport __result)
        {
            if (!__result.Accepted) return;
            CompTransporter t = __instance.parent.GetComp<CompTransporter>();
            float room = RM_Holds.Room(t);
            if (room <= 0f) return;
            float used = RM_Holds.Used(t);
            if (used > room) __result = "RM_Weight_RoomFull".Translate(used.ToString("#,0.#"), room.ToString("#,0")).RawText;
        }
    }
    internal static class Patch_RM_WeightRoomLine
    {
        public static void Postfix(CompTransporter __instance, ref string __result)
        {
            float room = RM_Holds.Room(__instance);
            if (room > 0f) __result = (__result.NullOrEmpty() ? "" : __result + "\n") + RM_Holds.Line(RM_Holds.Used(__instance), room);
        }
    }
}
