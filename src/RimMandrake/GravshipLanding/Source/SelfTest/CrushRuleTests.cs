// The landing rule, bar by bar, with no game. Each test names one promise of design/Jawa/worldbuilding/gravship_landing_relaxation.md.
using System;
using System.Collections.Generic;

namespace RimMandrake.GravshipLanding.SelfTest
{
    internal static class CrushRuleTests
    {
        private const float Trunk = 6f;

        private sealed class Rocks : IRockWorld
        {
            private readonly string[] rows; public int Asked;
            public Rocks(params string[] rows) { this.rows = rows; }
            private char At(int x, int z) { return z < 0 || z >= rows.Length || x < 0 || x >= rows[z].Length ? '.' : rows[z][x]; }
            public bool IsRock(int x, int z) { Asked++; return At(x, z) == '#' || At(x, z) == 'M'; }
            public bool UnderMountain(int x, int z) { return At(x, z) == 'M'; }
        }

        private static ThingFacts Thing() { return new ThingFacts { destroyable = true }; }

        private static void Is(ThingVerdict want, ThingFacts f) { var got = RM_CrushKernel.JudgeThing(f, Trunk); if (got != want) throw new Exception("want " + want + ", got " + got); }
        private static void Is(GroundVerdict want, GroundFacts f) { var got = RM_CrushKernel.JudgeGround(f); if (got != want) throw new Exception("want " + want + ", got " + got); }
        private static void True(bool ok, string what) { if (!ok) throw new Exception(what); }

        public static List<string> Run(out int cases)
        {
            var fails = new List<string>(); int n = 0;
            Action<string, Action> t = (name, a) => { n++; try { a(); } catch (Exception e) { fails.Add("crush: " + name + ": " + e.Message); } };

            t("a machine, a wall, a ruin or a chunk is crushed", () => Is(ThingVerdict.Crush, Thing()));
            t("a small tree is crushed", () => { var f = Thing(); f.hasTrunk = true; f.drawnSize = 5.99f; Is(ThingVerdict.Crush, f); });
            t("a tree of six cells refuses", () => { var f = Thing(); f.hasTrunk = true; f.drawnSize = 6f; Is(ThingVerdict.Trunk, f); });
            t("a leaf mound of nine cells has no trunk and is crushed", () => { var f = Thing(); f.drawnSize = 9f; Is(ThingVerdict.Crush, f); });
            t("mountain rock refuses", () => { var f = Thing(); f.naturalRock = true; Is(ThingVerdict.MountainRock, f); });
            t("a boulder is crushed", () => { var f = Thing(); f.naturalRock = true; f.rockIsBoulder = true; Is(ThingVerdict.Crush, f); });
            t("the heart of a great bole refuses", () => { var f = Thing(); f.heartOfGreatThing = true; Is(ThingVerdict.GreatHeart, f); });
            t("a thing the game cannot destroy refuses", () => { var f = Thing(); f.destroyable = false; Is(ThingVerdict.Unbreakable, f); });
            t("a steam geyser is crushed", () => { var f = Thing(); f.destroyable = false; f.floorVent = true; Is(ThingVerdict.Crush, f); });
            t("a wastepack keeps its own refusal", () => { var f = Thing(); f.forbidsLanding = true; Is(ThingVerdict.Forbidden, f); });
            t("a person refuses", () => { var f = Thing(); f.isPawn = f.protectedPawn = true; Is(ThingVerdict.Person, f); });
            t("a wild animal does not refuse", () => { var f = Thing(); f.isPawn = true; Is(ThingVerdict.Crush, f); });
            t("a casket with a living person refuses", () => { var f = Thing(); f.holdsPeople = true; Is(ThingVerdict.Occupied, f); });

            t("plain ground lands", () => Is(GroundVerdict.Ground, new GroundFacts { walkable = true, baseGameAccepts = true }));
            t("shallow lava refuses though the base game accepts it", () => Is(GroundVerdict.Lava, new GroundFacts { dangerous = true, walkable = true, baseGameAccepts = true }));
            t("deep lava refuses", () => Is(GroundVerdict.Lava, new GroundFacts { dangerous = true, solidOrFixed = true }));
            t("deep water counts as overhang", () => Is(GroundVerdict.DeepWater, new GroundFacts { water = true, solidOrFixed = true }));
            t("shallow water is ground", () => Is(GroundVerdict.Ground, new GroundFacts { water = true, walkable = true, baseGameAccepts = true }));
            t("shallow acid is ground as the base game has it", () => Is(GroundVerdict.Ground, new GroundFacts { water = true, dangerous = true, walkable = true, baseGameAccepts = true }));
            t("a deep acid sea counts as overhang", () => Is(GroundVerdict.DeepWater, new GroundFacts { water = true, dangerous = true, solidOrFixed = true }));
            t("deep mud that is no water is ground", () => Is(GroundVerdict.Ground, new GroundFacts()));
            t("open space keeps the base game's answer", () => { Is(GroundVerdict.Unlandable, new GroundFacts { space = true }); Is(GroundVerdict.Ground, new GroundFacts { space = true, baseGameAccepts = true, solidOrFixed = true }); });
            t("solid ground that nothing may change refuses", () => Is(GroundVerdict.Unlandable, new GroundFacts { solidOrFixed = true }));

            t("size is the present drawn size", () =>
            {
                float grown = RM_CrushKernel.DrawnSize(1f, 8.6f, 11.5f, 1f), half = RM_CrushKernel.DrawnSize(1f, 0.6f, 11.4f, 0.5f), sapling = RM_CrushKernel.DrawnSize(1f, 0.5f, 16f, 0.05f), doubled = RM_CrushKernel.DrawnSize(2f, 1f, 3f, 1f);
                True(Math.Abs(grown - 11.5f) < 1e-4 && Math.Abs(half - 6f) < 1e-4 && sapling < 6f && sapling > 1f && Math.Abs(doubled - 6f) < 1e-4, grown + " " + half + " " + sapling + " " + doubled);
            });
            t("a tenth of the hull may hang over water", () =>
            {
                True(RM_CrushKernel.WaterAllowance(200, 0.1f) == 20, "200 cells: " + RM_CrushKernel.WaterAllowance(200, 0.1f));
                True(RM_CrushKernel.WaterAllowance(4317, 0.1f) == 431, "4317 cells: " + RM_CrushKernel.WaterAllowance(4317, 0.1f));
                True(RM_CrushKernel.WaterAllowance(200, 0f) == 0 && RM_CrushKernel.WaterAllowance(0, 0.5f) == 0, "zero share or zero hull must allow nothing");
            });
            t("a rock of nine cells is a boulder and one of ten is a mountain", () =>
            {
                True(RM_CrushKernel.IsBoulder(new Rocks("###", "###", "###"), 1, 1, 9), "nine cells");
                True(!RM_CrushKernel.IsBoulder(new Rocks("###", "###", "####"), 1, 1, 9), "ten cells");
            });
            t("rock that touches by a corner is one mass", () => True(!RM_CrushKernel.IsBoulder(new Rocks("###...", "###...", "###...", "...###"), 0, 0, 9), "twelve cells joined by a corner"));
            t("a small rock under a mountain roof is mountain rock", () => True(!RM_CrushKernel.IsBoulder(new Rocks("#M"), 0, 0, 9), "a mountain roof over the second cell"));
            t("a boulder limit of zero makes every rock refuse", () => True(!RM_CrushKernel.IsBoulder(new Rocks("#"), 0, 0, 0), "limit 0"));
            t("the walk over a mountain stops early", () =>
            {
                var rows = new string[60]; for (int i = 0; i < 60; i++) rows[i] = new string('#', 60);
                var w = new Rocks(rows); True(!RM_CrushKernel.IsBoulder(w, 30, 30, 9), "a mountain"); True(w.Asked < 200, w.Asked + " cells asked");
            });
            t("a person alone refuses only as a pawn", () =>
            {
                CellOutcome o = RM_CrushKernel.CombineCell(GroundVerdict.Ground, new[] { ThingVerdict.Person }, false, false);
                True(o.refused && o.refusedByPawn && o.blockerIndex == 0 && o.blocker == ThingVerdict.Person && !o.blockedByMountain && !o.blockedByFog, "pawn alone");
            });
            t("a later non-pawn blocker on a pawn's cell beats the pawn", () =>
            {
                CellOutcome o = RM_CrushKernel.CombineCell(GroundVerdict.Ground, new[] { ThingVerdict.Person, ThingVerdict.Forbidden }, false, false);
                True(o.refused && !o.refusedByPawn && o.blockerIndex == 1 && o.blocker == ThingVerdict.Forbidden, "pawn + wastepack: refusedByPawn=" + o.refusedByPawn + " blocker=" + o.blocker);
            });
            t("a thick mountain roof over a pawn beats the pawn", () =>
            {
                CellOutcome o = RM_CrushKernel.CombineCell(GroundVerdict.Ground, new[] { ThingVerdict.Person }, true, false);
                True(o.refused && !o.refusedByPawn && o.blockedByMountain && o.blockerIndex == -1, "pawn + thick roof: refusedByPawn=" + o.refusedByPawn + " mountain=" + o.blockedByMountain);
            });
            t("a fogged refusal never stays pawn-only", () =>
            {
                CellOutcome o = RM_CrushKernel.CombineCell(GroundVerdict.Ground, new[] { ThingVerdict.Person }, false, true);
                True(o.refused && !o.refusedByPawn && o.blockedByFog, "fogged pawn: refusedByPawn=" + o.refusedByPawn + " fog=" + o.blockedByFog);
            });
            t("rock under a thick mountain roof still names the rock", () =>
            {
                CellOutcome o = RM_CrushKernel.CombineCell(GroundVerdict.Ground, new[] { ThingVerdict.MountainRock }, true, false);
                True(o.refused && !o.refusedByPawn && !o.blockedByMountain && o.blockerIndex == 0 && o.blocker == ThingVerdict.MountainRock, "rock + thick roof");
            });
            cases = n;
            return fails;
        }
    }
}
