using System.Linq;
using LudeonTK;
using RimMandrake.ExplosiveGrowth;
using RimWorld;
using Verse;

namespace RimMandrake.CrackedLands
{
    // Bridge/dev-mode reachable test surface, same pattern as the sibling
    // FluidCanals mod's own FluidCanalsDebugActions: a live proof of the
    // flood cycle should not depend on waiting out floodPeriodDays
    // (20 in-game days by default) in real time.
    public static class RM_CrackedLandsDebugActions
    {
        private const string CAT = "RMCrackedLands";

        [DebugAction(CAT, "Arm chime + flood soon (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ArmSoon()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            RM_MapComponent_CanyonFlood comp = map.GetComponent<RM_MapComponent_CanyonFlood>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_CanyonFlood on this map."); return; }
            comp.DebugArmFloodSoon();
            Log.Message("[RMCrackedLandsDebug] chime armed for next tick. " + comp.DebugStateReport());
        }

        // FLOOD_WITNESS_EVENT_1: drives the PRODUCTION verb the flood-witness quest calls (ArmFlood), not a debug shortcut:
        // the wall in one in-game day with the full warning on the way, on any biome.
        [DebugAction(CAT, "Arm plot flood, wall in 1 day (production ArmFlood, current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ArmPlotFlood()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            RM_MapComponent_CanyonFlood comp = map.GetComponent<RM_MapComponent_CanyonFlood>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_CanyonFlood on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] ArmFlood(60000): " + comp.ArmFlood(60000) + " " + comp.DebugStateReport());
        }

        [DebugAction(CAT, "Start flood NOW (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void StartNow()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            RM_MapComponent_CanyonFlood comp = map.GetComponent<RM_MapComponent_CanyonFlood>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_CanyonFlood on this map."); return; }
            comp.DebugStartFloodNow();
            Log.Message("[RMCrackedLandsDebug] flood forced. " + comp.DebugStateReport());
        }

        [DebugAction(CAT, "Report flood state (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void Report()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            RM_MapComponent_CanyonFlood comp = map.GetComponent<RM_MapComponent_CanyonFlood>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_CanyonFlood on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] " + comp.DebugStateReport());
        }

        [DebugAction(CAT, "Recede flood NOW (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void RecedeNow()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            RM_MapComponent_CanyonFlood comp = map.GetComponent<RM_MapComponent_CanyonFlood>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_CanyonFlood on this map."); return; }
            comp.DebugRecedeSoon();
            Log.Message("[RMCrackedLandsDebug] recede armed for next tick. " + comp.DebugStateReport());
        }

        // CRACKEDLANDS_GPT_ENRICHMENT_1 verify: the recede feast and the
        // floodline salvage as a state read (cohort / salvage
        // counts and their clocks), never a screenshot hunt.
        [DebugAction(CAT, "Report recede aftermath (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ReportAftermath()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            RM_MapComponent_RecedeAftermath comp = map.GetComponent<RM_MapComponent_RecedeAftermath>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_RecedeAftermath on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] aftermath: " + comp.DebugStateReport());
        }

        // CRACKEDLANDS_SALVAGE_CLAIM_CREW_1 verify: the crew forced past the per-flood chance (a hostile
        // profile faction is set neutral first, since a quicktest world's rough factions often start hostile),
        // its state read, and the relation collapse driven through the production goodwill path.
        [DebugAction(CAT, "Force rival crew NOW (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ForceCrew()
        {
            RM_MapComponent_RecedeAftermath comp = Find.CurrentMap?.GetComponent<RM_MapComponent_RecedeAftermath>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_RecedeAftermath on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] forceCrew=" + comp.SendCrew(true).Replace(' ', '_') + " " + comp.DebugCrewReport());
        }

        [DebugAction(CAT, "Report rival crew (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ReportCrew()
        {
            RM_MapComponent_RecedeAftermath comp = Find.CurrentMap?.GetComponent<RM_MapComponent_RecedeAftermath>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_RecedeAftermath on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] " + comp.DebugCrewReport());
        }

        [DebugAction(CAT, "Collapse rival crew relations (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void CollapseCrew()
        {
            RM_MapComponent_RecedeAftermath comp = Find.CurrentMap?.GetComponent<RM_MapComponent_RecedeAftermath>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_RecedeAftermath on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] collapse=" + comp.DebugCollapseRelations() + " " + comp.DebugCrewReport());
        }

        [DebugAction(CAT, "Hasten scheduled rival crew (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void HastenCrew()
        {
            RM_MapComponent_RecedeAftermath comp = Find.CurrentMap?.GetComponent<RM_MapComponent_RecedeAftermath>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_RecedeAftermath on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] hasten=" + comp.DebugHastenCrew() + " " + comp.DebugCrewReport());
        }

        [DebugAction(CAT, "Dismiss rival crew (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void DismissCrew()
        {
            RM_MapComponent_RecedeAftermath comp = Find.CurrentMap?.GetComponent<RM_MapComponent_RecedeAftermath>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_RecedeAftermath on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] dismissed=" + comp.DebugDismissCrew() + " " + comp.DebugCrewReport());
        }

        [DebugAction(CAT, "Trade salvage with rival crew (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void TradeCrew()
        {
            RM_MapComponent_RecedeAftermath comp = Find.CurrentMap?.GetComponent<RM_MapComponent_RecedeAftermath>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_RecedeAftermath on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] " + comp.DebugTradeSalvage() + " " + comp.DebugCrewReport());
        }

        [DebugAction(CAT, "Order one slag claim hauled (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ClaimSlag()
        {
            RM_MapComponent_RecedeAftermath comp = Find.CurrentMap?.GetComponent<RM_MapComponent_RecedeAftermath>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_RecedeAftermath on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] claimSlag=" + comp.DebugClaimSlag() + " aftermath: " + comp.DebugStateReport());
        }

        // CRACKEDLANDS_MECHANICS_BUILD_1 verify: a STATE read of the seams on
        // the map (count per tier), so "fresh seams after a recede" is a
        // before/after number, never a screenshot hunt.
        [DebugAction(CAT, "Report fossil seams (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ReportSeams()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            int imp = map.listerThings.ThingsOfDef(RM_CrackedLandsDefOf.RM_FossilSeam_Impression).Count;
            int skel = map.listerThings.ThingsOfDef(RM_CrackedLandsDefOf.RM_FossilSeam_Skeleton).Count;
            int uniq = map.listerThings.ThingsOfDef(RM_CrackedLandsDefOf.RM_FossilSeam_Unique).Count;
            Log.Message("[RMCrackedLandsDebug] fossil seams: impression=" + imp + " skeleton=" + skel
                + " unique=" + uniq + " biome=" + map.Biome.defName);
        }

        // CRACKEDLANDS_LEDGES_OF_MERCY_1 verify: a STATE read of the refuge
        // (cells, seekers, who is on a ledge or running for one), never a
        // screenshot hunt.
        [DebugAction(CAT, "Report ledge refuge (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ReportRefuge()
        {
            RM_MapComponent_LedgeRefuge comp = Find.CurrentMap?.GetComponent<RM_MapComponent_LedgeRefuge>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_LedgeRefuge on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] " + comp.DebugStateReport());
        }

        // Runs the worldgen ledge carver on the CURRENT map (any biome), so a
        // quicktest map gets real ledges and anchors without a new
        // world. Ignores the worldgen setting; prints what it cut and the
        // refuge state after.
        [DebugAction(CAT, "Carve mercy ledges now (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void CarveLedges()
        {
            Map map = Find.CurrentMap;
            RM_MapComponent_LedgeRefuge comp = map?.GetComponent<RM_MapComponent_LedgeRefuge>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_LedgeRefuge on this map."); return; }
            RM_MercyLedges.Result r = RM_MercyLedges.Generate(map, null);
            Log.Message("[RMCrackedLandsDebug] carved ledges=" + r.ledges + " ledgeCells=" + r.ledgeCells
                + " anchorsPlaced=" + r.anchors + " " + comp.DebugStateReport());
        }

        // Test surface until a ledge def exists: nine standable dry cells
        // nearest the map centre become refuge cells.
        [DebugAction(CAT, "Mark debug refuge ledge at map centre (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void MarkRefuge()
        {
            Map map = Find.CurrentMap;
            RM_MapComponent_LedgeRefuge comp = map?.GetComponent<RM_MapComponent_LedgeRefuge>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_LedgeRefuge on this map."); return; }
            int n = comp.DebugMarkRefugeNear(map.Center, 9);
            Log.Message("[RMCrackedLandsDebug] marked=" + n + " " + comp.DebugStateReport());
        }

        [DebugAction(CAT, "Clear debug refuge ledges (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ClearRefuge()
        {
            RM_MapComponent_LedgeRefuge comp = Find.CurrentMap?.GetComponent<RM_MapComponent_LedgeRefuge>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_LedgeRefuge on this map."); return; }
            comp.DebugClearRefuge();
            Log.Message("[RMCrackedLandsDebug] cleared " + comp.DebugStateReport());
        }

        // Test surface: makes every player animal on the map a "trained
        // animal" (Obedience, completed) so the refuge seek can be proven.
        [DebugAction(CAT, "Teach player animals Obedience (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void TeachObedience()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            int n = 0;
            foreach (Pawn p in map.mapPawns.SpawnedPawnsInFaction(RimWorld.Faction.OfPlayer))
            {
                if (p.RaceProps.Animal && p.training != null)
                {
                    p.training.Train(RimWorld.TrainableDefOf.Obedience, null, complete: true);
                    n++;
                }
            }
            Log.Message("[RMCrackedLandsDebug] taught=" + n);
        }
        // CRACKEDLANDS_THREE_HEIGHT_FLORA_1 verify: STATE reads of the three flora laws, never a screenshot hunt.
        // The report counts every qirra / clasp / veqma on the map and how many stand where their law fails
        // (qirraOffWet, claspOffWall, veqmaOverGlow); the "try" actions place through the production route
        // (CanEverPlantAt, which carries the laws) at random cells, so a nonzero "off" count after them is a law leak.
        [DebugAction(CAT, "Report three-height flora (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void ReportFlora()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            RM_MapComponent_ThreeHeightFlora comp = map.GetComponent<RM_MapComponent_ThreeHeightFlora>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_ThreeHeightFlora on this map."); return; }
            Log.Message("[RMCrackedLandsDebug] flora: " + comp.DebugReport());
        }

        [DebugAction(CAT, "Try qirra and talus clasps on 600 random cells (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void TryFlora()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            int q = 0, c = 0, wallTried = 0, qOff = 0, cOff = 0;
            for (int i = 0; i < 600; i++)
            {
                IntVec3 cell = CellFinder.RandomCell(map);
                if (cell.GetPlant(map) != null || cell.GetEdifice(map) != null) continue;
                if (RM_FloraLaws.NaturalWallCardinals(cell, map) > 0) wallTried++;
                if (RM_ThreeHeightFloraDefOf.RM_QirraMat.CanEverPlantAt(cell, map))
                {
                    GenSpawn.Spawn(RM_ThreeHeightFloraDefOf.RM_QirraMat, cell, map);
                    q++;
                    if (!RM_FloraLaws.QirraGround(cell, map)) qOff++;
                }
                else if (RM_ThreeHeightFloraDefOf.RM_TalusClasp.CanEverPlantAt(cell, map))
                {
                    GenSpawn.Spawn(RM_ThreeHeightFloraDefOf.RM_TalusClasp, cell, map);
                    c++;
                    if (RM_FloraLaws.NaturalWallCardinals(cell, map) == 0) cOff++;
                }
            }
            // A wall-foot sweep too, so a map whose random cells missed every wall still tests the clasp's yes-side.
            foreach (IntVec3 cell in map.AllCells)
            {
                if (c >= 40) break;
                if (cell.GetPlant(map) == null && cell.GetEdifice(map) == null && RM_FloraLaws.NaturalWallCardinals(cell, map) > 0
                    && RM_ThreeHeightFloraDefOf.RM_TalusClasp.CanEverPlantAt(cell, map) && Rand.Chance(0.2f))
                {
                    GenSpawn.Spawn(RM_ThreeHeightFloraDefOf.RM_TalusClasp, cell, map);
                    c++;
                    if (RM_FloraLaws.NaturalWallCardinals(cell, map) == 0) cOff++;
                }
            }
            // The placed-off counts judge THIS action's placements only; the report's qirraOffWet / claspOffWall also
            // count older plants that are legitimately dying back after their law lapsed.
            Log.Message("[RMCrackedLandsDebug] flora try: qirraPlaced=" + q + " qirraPlacedOffWet=" + qOff + " claspPlaced=" + c
                + " claspPlacedOffWall=" + cOff + " wallFootTried=" + wallTried
                + " flora: " + map.GetComponent<RM_MapComponent_ThreeHeightFlora>()?.DebugReport());
        }

        [DebugAction(CAT, "Pry a crack with the first grown talus clasp (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void PryNow()
        {
            Map map = Find.CurrentMap;
            if (map == null) return;
            RM_MapComponent_ThreeHeightFlora comp = map.GetComponent<RM_MapComponent_ThreeHeightFlora>();
            if (comp == null) { Log.Error("[RMCrackedLandsDebug] no RM_MapComponent_ThreeHeightFlora on this map."); return; }
            foreach (Thing t in map.listerThings.ThingsOfDef(RM_ThreeHeightFloraDefOf.RM_TalusClasp))
            {
                Plant p = (Plant)t;
                p.Growth = 1f;
                IntVec3 cut = comp.TryPry(p, true);
                if (cut.IsValid)
                {
                    Log.Message("[RMCrackedLandsDebug] pried: cell=" + cut + " now=" + cut.GetEdifice(map)?.def.defName
                        + " flora: " + comp.DebugReport());
                    return;
                }
            }
            Log.Message("[RMCrackedLandsDebug] pried: none (no clasp touches non-resource natural rock) flora: " + comp.DebugReport());
        }

        // The whole watered route: soak the first grown clasp's cell, fill its charge, and let Explosive Plant Growth's own
        // sweep fire the top. Prints pries before and after, and whether the clasp still stands.
        [DebugAction(CAT, "Water the first grown talus clasp to its top (current map)",
            allowedGameStates = AllowedGameStates.PlayingOnMap)]
        private static void WaterClaspNow()
        {
            Map map = Find.CurrentMap;
            RM_MapComponent_ThreeHeightFlora comp = map?.GetComponent<RM_MapComponent_ThreeHeightFlora>();
            RM_MapComponent_ExplosiveGrowth eg = RM_MapComponent_ExplosiveGrowth.For(map);
            if (comp == null || eg == null) { Log.Error("[RMCrackedLandsDebug] no flora or Explosive Growth component on this map."); return; }
            foreach (Thing t in map.listerThings.ThingsOfDef(RM_ThreeHeightFloraDefOf.RM_TalusClasp).ToList())
            {
                Plant p = (Plant)t;
                if (!GenAdj.CardinalDirections.Any(d => RM_FossilStrata.IsNaturalWallRock(p.Position + d, map))) continue;
                p.Growth = 1f;
                bool soaked = ExplosiveGrowthAPI.Soak(map, p.Position, 0);
                bool cycles = eg.CyclesHere(p, RM_ExplosiveGrowthRegistry.For(p.def));
                int before = comp.pries;
                eg.DebugSetCharge(p, 1f);
                eg.DebugRunFullPass();
                Log.Message("[RMCrackedLandsDebug] watered: soaked=" + (soaked ? 1 : 0) + " cycles=" + (cycles ? 1 : 0)
                    + " priesBefore=" + before + " priesAfter=" + comp.pries + " claspStands=" + (p.Spawned ? 1 : 0)
                    + " flora: " + comp.DebugReport());
                return;
            }
            Log.Message("[RMCrackedLandsDebug] watered: none (no clasp touches non-resource natural rock) flora: " + comp.DebugReport());
        }
    }
}
