using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;
using Verse.AI;
using Verse.AI.Group;

namespace RimMandrake.Graffiti
{
    // Probes of the Graffiti 0.1.0 bundle (bundle_0_1_0.md steps 3 and 4): the raid's marks and the breach pick read with no raid.
    public static partial class RM_GraffitiProof
    {
        /// <summary>"n[/twin]": n hostile pawns of one enemy faction, held outside the site's closed room (spawned and never ticked), each
        /// given its lord's leaving toil at once, so the mod's exit tagger (RaidExitTaggerMod) tags as a raid's leaving would; the pawns
        /// then leave the map unseen. No raid is sent and nobody fights. With "twin" the first pawn also paints its exit tag's def under
        /// the room's roof at the same tick (sc_weathered_raid_mark's roofed twin, of the same faction). Two lines: HELD (as RaidStart's
        /// RAID line) and EXIT (as RaidExit's), then TWIN.</summary>
        public static string HeldExit(string args)
        {
            string[] w = (args ?? "").Split('/');
            int n = 1;
            if (w.Length > 0 && int.TryParse(w[0], out int parsed)) n = System.Math.Max(1, System.Math.Min(6, parsed));
            bool twin = w.Contains("twin");
            string r = Setup(out Map map);
            if (r != null) return r;
            raidFaction = Enemy();
            if (raidFaction == null) return "REFUSED no humanlike enemy faction in this game";
            BuildInterior(map);
            // A door in the room's west wall: a colonist the walls closed in (BuildInterior moves anyone on the ring inside) could never reach
            // the exterior tags, and every Scrub order of them waited out its clock (visit 1 on ArchBig, 2026-12-06). A door keeps the room closed.
            IntVec3 doorAt = Cell(0, 2);
            foreach (Thing t in doorAt.GetThingList(map).ToList()) if (t.def == ThingDefOf.Wall && !t.Destroyed) t.Destroy(DestroyMode.Vanish);
            Thing door = ThingMaker.MakeThing(ThingDefOf.Door, ThingDefOf.Steel);
            door.SetFaction(Faction.OfPlayer);
            GenSpawn.Spawn(door, doorAt, map);
            // The raiders stand SOUTH of the room, two cells off its south wall, whose front face (row -1) is the exterior face a mark can
            // sit on. North of the room they saw only the main wall's hidden back face and no front face lay within the tagger's reach (6):
            // every leaving tagged nothing (visit 1 on ArchBig, 2026-12-06: eligible 0 on five chains). The band is cleared first: the site
            // proper (BuildSite) is the room's own rectangle.
            foreach (IntVec3 c in new CellRect(origin.x, origin.z - 4, W, 4))
            {
                if (!c.InBounds(map)) return "REFUSED the band south of the site is out of bounds at " + c;
                foreach (Thing t in c.GetThingList(map).ToList())
                {
                    if (t is Pawn pp && pp.Faction == Faction.OfPlayer) continue;
                    if (!t.Destroyed) t.Destroy(DestroyMode.Vanish);
                }
                map.terrainGrid.SetTerrain(c, TerrainDefOf.Concrete);
                map.roofGrid.SetRoof(c, null);
                map.fogGrid.Unfog(c);
                map.areaManager.Home[c] = true;
            }
            raiders = new List<Pawn>();
            raidTick = Find.TickManager.TicksGame;
            for (int i = 0; i < n; i++)
            {
                Pawn p = EnemyPawn(raidFaction);
                GenSpawn.Spawn(p, Cell(2 + 3 * i, -2), map);
                raiders.Add(p);
            }
            raidLord = LordMaker.MakeNewLord(raidFaction, new LordJob_AssaultColony(raidFaction, canKidnap: false, canTimeoutOrFlee: false,
                sappers: false, useAvoidGridSmart: false, canSteal: false), map, raiders);
            string held = "HELD spawned " + raiders.Count + " | faction " + raidFaction.Name + " | marksIn "
                + Marks(map).Count(m => m.makerFaction == raidFaction && m.placedTick >= raidTick) + " | toil " + raidLord.CurLordToil?.GetType().Name;
            List<Pawn> heldPawns = raiders.ToList();      // RaidExit retires and clears raiders: the twin reads its tag's maker from this copy
            string exit = RaidExit("x");
            string twinLine = "";
            if (twin)
            {
                Filth_Mark tag = Marks(map).FirstOrDefault(m => m.placedTick >= raidTick && m.maker != null && heldPawns.Contains(m.maker));
                Pawn painter = tag?.maker;
                IntVec3 cell;
                if (tag == null || painter == null)
                {
                    twinLine = "TWIN REFUSED no exit tag to copy";
                }
                // The room's own front face, under its roof: the main wall's inside row (Face). TryFindWallMarkCellNear is the exit tagger's
                // finder and takes exterior cells only, so it never found one in here (visit 1 on ArchBig, 2026-12-06: TWIN REFUSED every run).
                else if (!(cell = Face(W / 2)).Roofed(map) || !GraffitiJobUtility.OnFace(cell, map))
                {
                    twinLine = "TWIN REFUSED no roofed face in the room at " + cell;
                }
                else
                {
                    Filth_Mark copy = Filth_Mark.MakeMark(cell, map, tag.def, painter, fit: tag.fit);
                    twinLine = copy == null ? "TWIN REFUSED MakeMark placed nothing"
                        : "TWIN id " + copy.ThingID + " at " + copy.Position + " def " + copy.def.defName + " roofed " + B(copy.Position.Roofed(map))
                          + " faction " + (copy.makerFaction?.Name ?? "-") + " sameFaction " + B(copy.makerFaction == raidFaction)
                          + " tick " + copy.placedTick + " tagTick " + tag.placedTick;
                }
            }
            return held + "\n" + exit + (twinLine.Length > 0 ? "\n" + twinLine : "");
        }

        /// <summary>The building a breaching raid's grid picks (BreachingGrid.FindBuildingToBreach, which BreachBiasHookMod postfixes), read
        /// with the bias on and with it off, from the north of the site's closed room toward its inside; a warning glyph is painted on the
        /// north face of the room's wall at dx 2, away from the straight path. No raid: a lord with no pawns holds the grid, then goes.
        /// One line: BREACH on (x, 0, z) off (x, 0, z) glyphWall (x, 0, z) glyphMark (x, 0, z)|none onBeside True|False offBeside True|False
        /// setting True|False (the setting is put back). The two grids share one Perlin seed, so vanilla's path is the same in both
        /// (vanilla's pick is random between grids only through that seed); the bias-on grid also holds the lure's added path. "Beside" = within the 3x3 around the glyph's cell, where BreachBiasHookMod
        /// looks. "noglyph" reads the same wall with no glyph on it.</summary>
        public static string BreachPick(string args)
        {
            string r = Setup(out Map map);
            if (r != null) return r;
            BuildInterior(map);
            ThingDef glyph = DefDatabase<ThingDef>.GetNamedSilentFail("RM_Graffiti_WarningGlyph");
            if (glyph == null) return "REFUSED no RM_Graffiti_WarningGlyph def";
            IntVec3 glyphAt = Cell(2, WallRow + 1);
            bool lure = args != "noglyph";       // "noglyph": sc_breach_pick_read's control, the same wall with no glyph on it
            foreach (Filth_Mark old in glyphAt.GetThingList(map).OfType<Filth_Mark>().ToList()) old.Destroy();
            if (lure && Filth_Mark.MakeMark(glyphAt, map, glyph, colonist, staged: true) == null) return "REFUSED the glyph was not placed at " + glyphAt;
            Faction enemy = Enemy();
            if (enemy == null) return "REFUSED no humanlike enemy faction in this game";
            Lord lord = LordMaker.MakeNewLord(enemy, new LordJob_DefendPoint(Cell(W / 2, H - 1)), map);
            bool had = RM_GraffitiSettings.breachBiasEnabled;
            try
            {
                int seed = Rand.Int;
                Thing on = Pick(NewBreachGrid(map, lord, seed, true)), off = Pick(NewBreachGrid(map, lord, seed, false));
                return "BREACH on " + (on?.Position.ToString() ?? "none") + " off " + (off?.Position.ToString() ?? "none")
                    + " glyphWall " + Cell(2, WallRow) + " glyphMark " + (lure ? glyphAt.ToString() : "none")
                    + " onBeside " + B(Beside(on, glyphAt)) + " offBeside " + B(Beside(off, glyphAt)) + " setting " + B(had);
            }
            finally
            {
                RM_GraffitiSettings.breachBiasEnabled = had;
                map.lordManager.RemoveLord(lord);
            }
        }

        /// <summary>sc_sigil's meme gate: a meme-gated glyph whose memes the colonist's ideoligion lacks is read out of the pool
        /// (GraffitiPool's meme gate), its first meme is added to that ideoligion and the gate read again, then the meme is taken off.
        /// One line: MEMEGATE def D meme M without True|False with True|False ideo NAME.</summary>
        public static string MemeGate(string args)
        {
            string r = Setup(out Map map);
            if (r != null) return r;
            Ideo ideo = GraffitiJobUtility.IdeoOf(colonist);
            if (ideo == null) return "REFUSED the colonist holds no ideoligion";
            var gate = HarmonyLib.AccessTools.Method(typeof(GraffitiPool), "MemeGateAllows");
            if (gate == null) return "REFUSED GraffitiPool.MemeGateAllows not found";
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                ModExtension_Graffiti ext = d.GetModExtension<ModExtension_Graffiti>();
                if (ext == null || ext.requiresAnyMeme.NullOrEmpty() || ext.requiresAnyMeme.Any(ideo.HasMeme)) continue;
                MemeDef meme = ext.requiresAnyMeme[0];
                bool without = (bool)gate.Invoke(null, new object[] { ext, colonist });
                ideo.memes.Add(meme);
                bool with;
                try { with = (bool)gate.Invoke(null, new object[] { ext, colonist }); }
                finally { ideo.memes.Remove(meme); }
                return "MEMEGATE def " + d.defName + " meme " + meme.defName + " without " + B(without) + " with " + B(with) + " ideo " + ideo.name;
            }
            return "REFUSED no meme-gated mark whose memes the colonist's ideoligion lacks";
        }

        /// <summary>A breach grid made with the bias on or off (the lure adds its path in CreateBreachPath), its Perlin seed fixed so
        /// that the on and off grids share vanilla's path.</summary>
        private static BreachingGrid NewBreachGrid(Map map, Lord lord, int seed, bool bias)
        {
            RM_GraffitiSettings.breachBiasEnabled = bias;
            // Rooms are rebuilt first: vanilla's CustomTuning.SetupOffsetGrid enumerates regionGrid.AllRooms, and a room read inside
            // that loop rebuilds dirty rooms and modifies the list ("Collection was modified", visit 1 on ArchSmall, after the glyph
            // was destroyed). A ticking map has rebuilt them before any lord makes its grid.
            map.regionAndRoomUpdater.TryRebuildDirtyRegionsAndRooms();
            Rand.PushState(seed);
            BreachingGrid grid;
            try { grid = new BreachingGrid(map, lord); }
            finally { Rand.PopState(); }
            grid.CreateBreachPath(Cell(W / 2, H - 1), Cell(W / 2, 2), 1, 2);
            return grid;
        }

        /// <summary>The grid's pick, with the bias setting it was made under.</summary>
        private static Thing Pick(BreachingGrid grid) => grid.FindBuildingToBreach();

        private static bool Beside(Thing t, IntVec3 cell)
        {
            if (t == null) return false;
            IntVec3 d = t.Position - cell;
            return System.Math.Abs(d.x) <= 1 && System.Math.Abs(d.z) <= 1;
        }
    }
}
