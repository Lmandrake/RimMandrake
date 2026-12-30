using System;
using System.Collections.Generic;
using System.Linq;
using RimMandrake.GimmeSomeSlack.Core;
using RimWorld;
using Verse;
using Verse.AI;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack
{
    /// <summary>
    /// The power-network adapter: copies what the cord model reads out of a live Map into a
    /// Verse-free CordWorld (design §8.1 "How it reads the network"). Kept apart from the planner
    /// and the drawer on purpose (power_poles_and_flexible_pipe_assessment_2026-10-02.md): a later
    /// hose or suspended-wire adapter fills the same CordWorld from its own grids.
    /// </summary>
    public static class CordWorldAdapter
    {
        internal static Cell C(IntVec3 c) => new Cell(c.x, c.z);
        internal static IntVec3 I(Cell c) => new IntVec3(c.X, 0, c.Z);

        /// <summary>Every spawned machine power comp, including comps absent from the current net lists.
        /// Conduits themselves are cells, not machine nodes.</summary>
        internal static IEnumerable<CompPower> MachinePowerComps(Map map) =>
            map.listerThings.AllThings.OfType<ThingWithComps>()
                .Where(th => th.Spawned && !ConduitVisuals.IsTarget(th.def) && !ConduitVisuals.IsOtherConduit(th.def) && !ConduitVisuals.IsShockFloor(th.def))
                .SelectMany(th => th.AllComps.OfType<CompPower>());

        internal static CordWorld Snapshot(Map map) => Snapshot(map, null);

        /// <summary>GSS_SNAPSHOT_MEASURE_REBUILD_PER_DIG round 2: with a cache, the per-cell base (fog, walls, doors, water,
        /// trees, busy cells) is the cache's copy patched at the cells dirtied since the last snapshot, instead of a whole-map
        /// scan (5.5 ms live on a 325x325 map with no conduits at all); the power part is read fresh either way.
        /// <para>GSS_BUILD_FIX_SLICE_GROWS_WITH_CORDS round 10: with a pool, the copy of the base refills a retired snapshot
        /// world in place (SnapshotPool; <paramref name="holder"/> names the worlds its workers still read) instead of a new
        /// whole-map world per rebuild.</para></summary>
        internal static CordWorld Snapshot(Map map, SnapshotCache cache, SnapshotPool pool = null, CordBuilder holder = null)
        {
            long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
            // round 9: the cache's Base and the per-rebuild Clone (a whole-map array copy) are timed apart
            CordWorld b = cache != null ? cache.Base(map) : null;
            long tc = System.Diagnostics.Stopwatch.GetTimestamp();
            CordWorld world = b == null ? FullBase(map) : pool != null ? pool.Take(b, holder) : b.Clone();
            long t1 = System.Diagnostics.Stopwatch.GetTimestamp();
            FogGrid fog = map.fogGrid;
            AddPower(map, world, fog);
            if (cache != null)
            {
                cache.BaseMs = (t1 - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
                cache.CloneMs = (t1 - tc) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
                cache.PowerMs = (System.Diagnostics.Stopwatch.GetTimestamp() - t1) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
            }
            return world;
        }

        /// <summary>The whole-map per-cell scan: everything of the snapshot that is not the power network.</summary>
        internal static CordWorld FullBase(Map map) => FullBase(map, null);

        /// <summary>FullBase into <paramref name="into"/> (Reset in place; a new world when null or another size): the
        /// SnapshotCache's periodic check rescan refills its spare instead of allocating a whole-map world.</summary>
        /// <summary>Furniture a cord's slack should not wander under (<see cref="CordWorld.IsFurniture"/>): a building of two cells or more drawn over the floor,
        /// a bed, a table, a shelf, a dresser; not a door, a machine (it has its own rule), conduit, a wall or rock. Asked only of a walkable cell.</summary>
        private static bool Furniture(Building ed) =>
            ed != null && !(ed is Building_Door) && ed.def.building != null && !ed.def.building.isNaturalRock && ed.def.size.x * ed.def.size.z >= 2
            && ed.TryGetComp<CompPower>() == null && !ConduitVisuals.IsConduitRuin(ed.def) && !IsLinear(ed.def);

        /// <summary>A furniture cell's route cost (a tree's is 1.5): a cord goes round a bed by up to this many cells a cell rather than in under it.</summary>
        internal const float FurnitureCost = 3f;

        /// <summary>What an unfogged cell is to the cord model: the one reading of a cell, for the whole-map scan (FullBase) and the
        /// one-cell patch (PatchCell) alike. The rules are SnapshotBlock's; this only reads the game.</summary>
        private static BlockKind? KindAt(Map map, int idx, Building ed)
        {
            bool walkable = map.pathing.Normal.pathGrid.WalkableFast(idx);
            // GSS_WATER_STUB_FIX_PASSED_LAST_WEEK: deep water is Water even when a swim mod (FlowWorks R12) makes the path grid walkable
            TerrainDef t = map.terrainGrid.TerrainAt(idx);
            bool water = t != null && t.IsWater, impassable = t != null && t.passability == Traversability.Impassable;
            if (ed == null) return SnapshotBlock.Of(walkable, false, false, false, water, impassable, false, false);
            ThingDef d = ed.def;
            GraphicData gd = d.graphicData;
            LinkFlags links = gd != null ? gd.linkFlags : LinkFlags.None;
            bool rock = d.building != null && SnapshotBlock.RealRock(d.building.isNaturalRock, d.holdsRoof, (links & LinkFlags.Rock) != 0, (links & LinkFlags.Wall) != 0, d.IsSmoothed);
            return SnapshotBlock.Of(walkable, true, rock,
                ed.TryGetComp<CompPower>() != null || ConduitVisuals.IsConduitRuin(d), water, impassable, CordEntry.AtCorners(d.defName),
                SnapshotBlock.RealWall(d.building != null && d.building.isWall, d.holdsRoof, d.fillPercent, gd != null && gd.Linked));
        }

        internal static CordWorld FullBase(Map map, CordWorld into)
        {
            int w = map.Size.x, h = map.Size.z;
            CordWorld world;
            if (into != null && into.Width == w && into.Height == h) { into.Reset(); world = into; }
            else world = new CordWorld(w, h);
            CellIndices ci = map.cellIndices;
            FogGrid fog = map.fogGrid;
            for (int idx = 0; idx < w * h; idx++)
            {
                IntVec3 c = ci.IndexToCell(idx);
                var cell = new Cell(c.x, c.z);
                if (fog.IsFogged(idx)) { world.SetBlocked(cell, BlockKind.Rock); continue; }
                Building ed = map.edificeGrid[idx];
                if (ed is Building_Door) world.SetDoor(cell);
                BlockKind? k = KindAt(map, idx, ed);
                if (k.HasValue) world.SetBlocked(cell, k.Value);
                else if (Furniture(ed)) { world.SetFurniture(cell); world.SetExtraCost(cell, FurnitureCost); }
            }
            foreach (Plant p in map.listerThings.ThingsInGroup(ThingRequestGroup.Plant))
                if (p.def.plant != null && p.def.plant.IsTree) world.SetExtraCost(C(p.Position), 1.5f);
            MarkBusy(map, world);
            return world;
        }

        /// <summary>One cell of FullBase, recomputed into a base world: false when the cell lost a door or a busy mark (a
        /// CordWorld can only set those), and the caller rescans the whole map instead.</summary>
        internal static bool PatchCell(Map map, CordWorld world, int idx)
        {
            IntVec3 c = map.cellIndices.IndexToCell(idx);
            var cell = new Cell(c.x, c.z);
            BlockKind? k;
            bool door = false, furn = false;
            if (map.fogGrid.IsFogged(idx)) k = BlockKind.Rock;
            else
            {
                Building ed = map.edificeGrid[idx];
                door = ed is Building_Door;
                furn = Furniture(ed);
                k = KindAt(map, idx, ed);
            }
            bool tree = false, linear = false;
            List<Thing> things = map.thingGrid.ThingsListAtFast(idx);
            for (int i = 0; i < things.Count; i++)
            {
                ThingDef d = things[i].def;
                if (d.category == ThingCategory.Plant && d.plant != null && d.plant.IsTree) tree = true;
                if (d.IsBuildingArtificial && IsLinear(d) && things[i].Spawned) linear = true;
            }
            bool busy = linear && !k.HasValue;
            if ((world.IsDoor(cell) && !door) || (world.IsBusy(cell) && !busy)) return false;
            world.SetBlocked(cell, k ?? BlockKind.None);
            world.SetFurniture(cell, furn && !k.HasValue);
            if (door) world.SetDoor(cell);
            world.SetExtraCost(cell, tree ? 1.5f : furn && !k.HasValue ? FurnitureCost : 0f);
            if (busy) world.SetBusy(cell);
            return true;
        }

        /// <summary>Cells where two base worlds differ (block, door, route cost, busy): the cache's self-check.</summary>
        internal static int BaseDiff(CordWorld a, CordWorld b, out string first)
        {
            first = null;
            if (a.Width != b.Width || a.Height != b.Height) { first = "size"; return int.MaxValue; }
            int n = 0;
            for (int z = 0; z < a.Height; z++)
                for (int x = 0; x < a.Width; x++)
                {
                    var c = new Cell(x, z);
                    if (a.BlockAt(c) != b.BlockAt(c) || a.IsDoor(c) != b.IsDoor(c) || a.ExtraCost(c) != b.ExtraCost(c) || a.IsBusy(c) != b.IsBusy(c))
                    {
                        n++;
                        first ??= x + "," + z + ":" + a.BlockAt(c) + "/" + b.BlockAt(c);
                    }
                }
            return n;
        }

        private static void AddPower(Map map, CordWorld world, FogGrid fog)
        {
            var transmitterBuildings = new List<CompPower>();
            var transmitterMachines = new Dictionary<Thing, MachineInfo>();
            var connectors = new List<CompPower>();
            foreach (PowerNet net in map.powerNetManager.AllNetsListForReading)
            {
                foreach (CompPower t in net.transmitters)
                {
                    if (t?.parent == null || !t.parent.Spawned) continue;
                    ThingDef d = t.parent.def;
                    if (ConduitVisuals.IsTarget(d))
                    {
                        if (!fog.IsFogged(t.parent.Position)) world.SetConduit(C(t.parent.Position));
                    }
                    else if (ConduitVisuals.IsOtherConduit(d) || ConduitVisuals.IsShockFloor(d))
                    {
                        world.SetConduit(C(t.parent.Position));
                        world.SetForcedBuried(C(t.parent.Position));
                    }
                    else transmitterBuildings.Add(t);
                }
                foreach (CompPower c in net.connectors)
                    if (c?.parent != null && c.parent.Spawned) connectors.Add(c);
            }
            // an off power switch is in no power net, yet stays a node: its cords end on its stubs, unpowered, never cut
            // (his walk of 2026-11-20, row 1; Core/SwitchNode.cs decides, SelfTest/SwitchOffChecks.cs proves the lay)
            foreach (Thing th in map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial))
                if (th is Building_PowerSwitch sw && sw.Spawned && !sw.TransmitsPowerNow && sw.PowerComp != null
                    && Core.SwitchNode.JoinsGraph(false, true))
                    transmitterBuildings.Add(sw.PowerComp);
            // transmitter buildings (batteries, switches, generators): nodes hooked to the conduit around their footprint, one cord a run
            Dictionary<Cell, int> conduitRuns = null;
            var touching = new List<Cell>();
            foreach (CompPower t in transmitterBuildings)
            {
                Thing th = t.parent;
                // a power switch's art carries a stub mid each side: cords come in on those lines (owner 2026-11-16)
                var m = new MachineInfo { Id = "t" + th.thingIDNumber, Kind = KindOf(t, true), SidePorts = th is Building_PowerSwitch && th.def.size.x == 1 && th.def.size.z == 1 };
                CellRect r = th.OccupiedRect();
                m.X0 = r.minX; m.Z0 = r.minZ; m.W = r.Width; m.H = r.Height;
                touching.Clear();
                foreach (IntVec3 adj in GenAdj.CellsAdjacentCardinal(th))
                    if (world.IsConduit(C(adj)) && !touching.Contains(C(adj))) touching.Add(C(adj));
                m.Hookups.AddRange(HookupPick.PickCarrier(world, touching, ref conduitRuns));
                ArtInsets(th, m);
                SetWallHome(th, m);   // GPT source read 2026-10-06 A17: a wall-hung transmitter (the bracket) ends under its wall too
                // a standing pole or mast takes its floor cord under its foot (owner, sitting 2026-11-08: "Items should connect to the bottom of a power pole")
                if (!m.HasHome && Aerial.CompAerialAnchor.Of(th) != null && !(th.def.building?.isAttachment ?? false)) m.Foot = true;
                transmitterMachines[th] = m;
                if (m.Hookups.Count > 0) world.Machines.Add(m);
            }
            // round 3: a transmitter building touching no conduit but touching a drawn one (a solar panel against a solar panel or a battery)
            // is on that net through it: its cord runs to its neighbour (HookupPick.ChainTransmitters; CordGraph runs it again, idempotent)
            var tlist = transmitterMachines.Values.ToList();
            HookupPick.ChainTransmitters(tlist);
            foreach (MachineInfo m in tlist) if (m.Hookups.Count == 0 && m.MachineLinks.Count > 0 && !world.Machines.Contains(m)) world.Machines.Add(m);
            // connectors (consumers, generators, lamps, batteries wired by a hookup)
            foreach (CompPower c in connectors)
            {
                CompPower parent = c.connectParent;
                // GPT source read 2026-10-06 B9 (owner decision by question card 2026-10-06: draw a cord like any other
                // connection): a device wired to our conduit hooks that conduit cell; a device wired straight
                // to a battery, switch or other transmitter building links to that building's node. Only an aerial anchor keeps
                // its drop wire (RM_MapComponent_Aerial.DrawLocalDrops), the same rule Patch_PrintWirePieceConnecting applies.
                Thing pt = parent?.parent;
                if (pt == null || !pt.Spawned) continue;
                HookupDraw how = ConduitVisuals.HookupTo(pt);
                // a device wired straight to a pole keeps its drop wire and gets no cord of its own, EXCEPT when a same-net conduit run
                // ends under or beside it: that end is its cord too, never a loose live end that sparks and shocks beside a lit lamp
                // (seen live 2026-11-24, RIMMANDRAKE_HOOK_SLACK_POLE_LAMP_TO_CORD_END_BESIDE_IT)
                bool patchCable = how == HookupDraw.PatchCable;
                Thing th = c.parent;
                var m = new MachineInfo { Id = "c" + th.thingIDNumber, Kind = KindOf(c, false) };
                CellRect r = th.OccupiedRect();
                m.X0 = r.minX; m.Z0 = r.minZ; m.W = r.Width; m.H = r.Height;
                ArtInsets(th, m);
                SetWallHome(th, m);
                PowerNet cnet = c.PowerNet;
                Cell? parentCell = how == HookupDraw.ConduitCell ? C(pt.Position) : (Cell?)null;
                List<Cell> near = HookupPick.Pick(world, m, parentCell,
                    cell => cnet != null && map.powerNetGrid.TransmittedPowerNetAt(I(cell)) == cnet);
                if (near != null)
                {
                    // GSS_CORD_SILENCE_PHANTOM_SPARK: a same-net conduit end beside the device is its one cord
                    foreach (Cell hk in near) if (world.IsConduit(hk) && !m.Hookups.Contains(hk)) m.Hookups.Add(hk);
                    world.Machines.Add(m);
                }
                else if (patchCable) continue;
                else if (how == HookupDraw.ConduitCell)
                {
                    if (!world.IsConduit(C(pt.Position))) continue;     // a fogged conduit cell is not in the snapshot
                    m.Hookups.Add(C(pt.Position));
                    world.Machines.Add(m);
                }
                else if (transmitterMachines.TryGetValue(pt, out MachineInfo tm)) CordWorldLinks.LinkToMachine(world, m, tm);
            }
            AddRuinHookups(map, world, fog);
            AddTapNodes(map, world);
            AddParentHookups(map, world, transmitterMachines);
            // his walk of 2026-12-15: a wall-mounted device fed by a conduit of its own net inside its own wall draws no cord (Core/WallFeed.cs)
            Dictionary<string, CompPower> byIdComp = null;
            WallFeed.Apply(world, m =>
            {
                if (byIdComp == null)
                {
                    byIdComp = new Dictionary<string, CompPower>(StringComparer.Ordinal);
                    foreach (CompPower pc in MachinePowerComps(map)) byIdComp["c" + pc.parent.thingIDNumber] = pc;
                }
                return byIdComp.TryGetValue(m.Id, out CompPower cp) && cp.PowerNet != null
                    && map.powerNetGrid.TransmittedPowerNetAt(new IntVec3(m.HomeX, 0, m.HomeZ)) == cp.PowerNet;
            });
            // round 2: machines in id order, not power-net list order, so a net rebuilt in another order (a hypothesis for the
            // live far-dig re-reduce) leaves CordBuilder's graph inputs, and so the graph, unchanged. OrderBy is stable.
            List<MachineInfo> byId = world.Machines.OrderBy(m => m.Id, StringComparer.Ordinal).ToList();
            world.Machines.Clear();
            world.Machines.AddRange(byId);
        }

        /// <summary>The primary hookup for a lamp's run membership. Read the nearby conduit cells as AddPower would,
        /// so a cord built after the lamp can take its hookup even while vanilla keeps the original power parent.</summary>
        internal static Thing DrawnConnection(Thing lamp)
        {
            CompPower c = lamp.TryGetComp<CompPower>();
            Thing parent = c?.connectParent?.parent;
            PowerNet net = c?.PowerNet;
            if (parent?.Spawned != true || net == null || !net.connectors.Contains(c)) return parent;
            HookupDraw how = ConduitVisuals.HookupTo(parent);     // a pole parent too: a same-net conduit end beside the lamp is its drawn cord (AddPower)

            Map map = lamp.Map;
            Thing ConduitAt(Cell cell)
            {
                IntVec3 at = I(cell);
                if (!at.InBounds(map)) return null;
                foreach (Thing t in at.GetThingList(map))
                {
                    if (!t.Spawned || t.Position != at) continue;
                    if (!ConduitVisuals.IsOtherConduit(t.def) && !ConduitVisuals.IsShockFloor(t.def) &&
                        (!ConduitVisuals.IsTarget(t.def) || map.fogGrid.IsFogged(at))) continue;
                    CompPower transmitter = t.TryGetComp<CompPower>();
                    if (transmitter?.PowerNet?.transmitters.Contains(transmitter) == true) return t;
                }
                return null;
            }

            CellRect r = lamp.OccupiedRect();
            var footprint = new MachineInfo { X0 = r.minX, Z0 = r.minZ, W = r.Width, H = r.Height };
            Cell? parentCell = how == HookupDraw.ConduitCell ? C(parent.Position) : (Cell?)null;
            Cell? end = HookupPick.PickEnd(footprint, parentCell, cell => ConduitAt(cell) != null,
                cell => Cell.Dirs4.Count(dir => ConduitAt(cell + dir) != null),
                cell => map.powerNetGrid.TransmittedPowerNetAt(I(cell)) == net);
            Thing drawn = end.HasValue ? ConduitAt(end.Value) : null;
            return drawn != null && !ConduitVisuals.IsOtherConduit(drawn.def) ? drawn : parent;
        }

        /// <summary>A final fallback for every machine power comp: when no existing cord reaches it, draw its actual
        /// connectParent, including a nonadjacent parent within six cells. Existing hookups and incoming/outgoing machine
        /// links take precedence. PatchCable parents, including aerial anchors, retain their existing drawing.</summary>
        private static void AddParentHookups(Map map, CordWorld world, Dictionary<Thing, MachineInfo> transmitters)
        {
            var machines = new Dictionary<string, MachineInfo>(StringComparer.Ordinal);
            foreach (MachineInfo m in world.Machines) machines[m.Id] = m;
            var incoming = new HashSet<string>(world.Machines.SelectMany(m => m.MachineLinks));
            foreach (CompPower c in MachinePowerComps(map))
            {
                CompPower parent = c.connectParent;
                Thing pt = parent?.parent;
                if (pt == null || !pt.Spawned) continue;
                HookupDraw how = ConduitVisuals.HookupTo(pt);
                if (how == HookupDraw.PatchCable) continue;
                MachineInfo m = ParentMachine(c, transmitters, machines);
                if (m.Hookups.Count > 0 || m.MachineLinks.Count > 0 || incoming.Contains(m.Id)) continue;
                Cell? at = HookupPick.ParentHookup(
                    new Cell(m.X0, m.Z0), new Cell(m.X0 + m.W - 1, m.Z0 + m.H - 1), C(pt.Position),
                    cell => how == HookupDraw.MachineLink || world.IsConduit(cell));
                if (!at.HasValue) continue;
                if (how == HookupDraw.ConduitCell) m.Hookups.Add(at.Value);
                else
                {
                    MachineInfo tm = ParentMachine(parent, transmitters, machines);
                    if (tm.Id == m.Id) continue;
                    m.MachineLinks.Add(tm.Id);
                    incoming.Add(tm.Id);
                    if (!world.Machines.Contains(tm)) world.Machines.Add(tm);
                }
                if (!world.Machines.Contains(m)) world.Machines.Add(m);
            }
        }

        /// <summary>WRECKED_LINKS_FIX_RUINS_SNUB_THEIR_PIPES: a wrecked machine draws in the conduit touching it as its repaired
        /// tier does. The node exists only in this cord snapshot: the ruin has no CompPower and no power net is touched.</summary>
        private static void AddRuinHookups(Map map, CordWorld world, FogGrid fog)
        {
            foreach (ThingDef d in ConduitVisuals.ConduitRuinDefs)
            {
                foreach (Thing th in map.listerThings.ThingsOfDef(d))
                {
                    if (!th.Spawned || fog.IsFogged(th.Position)) continue;
                    var m = new MachineInfo { Id = "r" + th.thingIDNumber, Kind = MachineKind.Consumer };
                    CellRect r = th.OccupiedRect();
                    m.X0 = r.minX; m.Z0 = r.minZ; m.W = r.Width; m.H = r.Height;
                    ArtInsets(th, m);
                    SetWallHome(th, m);
                    List<Cell> near = HookupPick.PickRuin(world, m);
                    if (near == null) continue;
                    m.Hookups.AddRange(near);
                    world.Machines.Add(m);
                }
            }
        }

        /// <summary>CORD_LOOP_UNTANGLE_LASSOED_A_PIPE: every walkable, unfogged cell holding a drawn linear building (any linked
        /// graphic: pipes of any mod, power conduits of any net) is busy, so a cord's canned slack loop never lassoes it
        /// (CordLayer.Lassoes). Walls are linked too but already unwalkable; a hidden conduit draws nothing and is skipped.</summary>
        internal static void MarkBusy(Map map, CordWorld world)
        {
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.BuildingArtificial))
            {
                if (!IsLinear(t.def) || !t.Spawned) continue;
                foreach (IntVec3 c in t.OccupiedRect())
                {
                    Cell cell = C(c);
                    if (world.IsWalkable(cell)) world.SetBusy(cell);
                }
            }
        }

        /// <summary>A drawn linear building: its graphic links to its neighbours (pipes, conduits, fences).</summary>
        internal static bool IsLinear(ThingDef d) => d?.graphicData != null && d.graphicData.Linked && !ConduitVisuals.IsOtherConduit(d);

        /// <summary>Round 3 (owner 2026-10-04): "the power tap should be considered a Node that both power systems now must
        /// connect with their cables". The clamp is a connector of OUR net (its machine already hooks our conduit when it has a
        /// connectParent); here it also hooks the conduit cell it bites, or links the foreign transmitter building it bites,
        /// so THEIR cable runs into the clamp instead of ending beside it as a free sparking end. Draw-only: the power nets
        /// are untouched (the two grids never merge; CompPowerTap moves the energy).</summary>
        /// <summary>CORD_PLUG_FIX_FINDS_THE_PIPE_SLOT: the machine ids (AddTapNodes' "c" + thingIDNumber) of every tap clamp. The
        /// clamp IS a drawn connector, so both cords keep the straight plug into its jaws (BuildOptions.StraightPlugIds).</summary>
        internal static HashSet<string> TapIds(Map map)
        {
            var ids = new HashSet<string>();
            if (Aerial.AerialDefOf.RM_PowerTapClamp == null) return ids;
            foreach (Thing th in map.listerThings.ThingsOfDef(Aerial.AerialDefOf.RM_PowerTapClamp)) ids.Add("c" + th.thingIDNumber);
            return ids;
        }

        private static void AddTapNodes(Map map, CordWorld world)
        {
            if (Aerial.AerialDefOf.RM_PowerTapClamp == null) return;
            foreach (Thing th in map.listerThings.ThingsOfDef(Aerial.AerialDefOf.RM_PowerTapClamp))
            {
                Aerial.CompPowerTap tap = th.TryGetComp<Aerial.CompPowerTap>();
                if (tap == null || !th.Spawned) continue;
                tap.VictimNet(out Thing victim);
                if (victim == null) continue;
                string id = "c" + th.thingIDNumber;
                MachineInfo m = world.Machines.Find(x => x.Id == id);
                bool add = m == null;
                if (add)
                {
                    m = new MachineInfo { Id = id, Kind = MachineKind.Consumer };
                    CellRect r = th.OccupiedRect();
                    m.X0 = r.minX; m.Z0 = r.minZ; m.W = r.Width; m.H = r.Height;
                }
                Cell vc = C(victim.Position);
                if (world.IsConduit(vc)) { if (!m.Hookups.Contains(vc)) m.Hookups.Add(vc); }
                else
                {
                    string vid = "t" + victim.thingIDNumber;
                    if (world.Machines.Exists(x => x.Id == vid) && !m.MachineLinks.Contains(vid)) m.MachineLinks.Add(vid);
                }
                if (add && (m.Hookups.Count > 0 || m.MachineLinks.Count > 0)) world.Machines.Add(m);
            }
        }

        /// <summary>Round 4: a wall-mounted device's cord ends under the wall it hangs on (MachineInfo.HasHome) -- the same wall
        /// vanilla's PowerConnectionMaker.TryConnectToAnyPowerNet measures a wall attachment's connection from.</summary>
        internal static void SetWallHome(Thing th, MachineInfo m)
        {
            if (th?.def?.building == null || !th.def.building.isAttachment || !th.Spawned) return;
            Thing wall = GenConstruct.GetWallAttachedTo(th);
            if (wall == null) return;
            m.HasHome = true; m.HomeX = wall.Position.x; m.HomeZ = wall.Position.z;
            m.BaseDz = 0;
        }

        /// <summary>Where a machine's drawn art stands in from its footprint edge (owner review 2026-10-04 B10): the cord runs on
        /// that far under the art so it visibly plugs INTO the graphic. Measured from the shipped Core textures: the solar
        /// collector's panel stops 22 px of 256 above its bottom edge (only its legs reach the edge) = 0.34 cell of 4;
        /// +0.06 so the plug tucks under the panel. Unlisted machines: their art reaches the edge (0).</summary>
        public static readonly System.Collections.Generic.Dictionary<string, float[]> InsetsSNEW =
            new System.Collections.Generic.Dictionary<string, float[]> { { "SolarGenerator", new[] { 0.40f, 0f, 0f, 0f } } };

        private static MachineInfo ParentMachine(CompPower c, Dictionary<Thing, MachineInfo> transmitters,
            Dictionary<string, MachineInfo> machines)
        {
            Thing th = c.parent;
            if (transmitters.TryGetValue(th, out MachineInfo m)) return m;
            string suffix = th.thingIDNumber.ToString();
            if (machines.TryGetValue("t" + suffix, out m) || machines.TryGetValue("c" + suffix, out m)) return m;
            bool transmitter = c.TransmitsPowerNow;
            m = new MachineInfo { Id = (transmitter ? "t" : "c") + suffix, Kind = KindOf(c, transmitter) };
            CellRect r = th.OccupiedRect();
            m.X0 = r.minX; m.Z0 = r.minZ; m.W = r.Width; m.H = r.Height;
            ArtInsets(th, m);
            SetWallHome(th, m);
            if (!m.HasHome && Aerial.CompAerialAnchor.Of(th) != null && !(th.def.building?.isAttachment ?? false)) m.Foot = true;
            machines[m.Id] = m;
            return m;
        }

        /// <summary>The art insets and the base offset of a machine. A one-cell floor building whose drawn art stands on a base
        /// (a standing lamp of any look: a thin stem on a plate) takes its cord end at the middle of that base, measured from
        /// the picture it draws now (ArtFootRegistry, Core/ArtFoot.cs; owner 2026-11-08 "under to the base centre", and his
        /// sitting of 2026-12-14: "Power cord goes RIGHT into a lamp midsection rather than underneath its base as intended").</summary>
        private static void ArtInsets(Thing th, MachineInfo m)
        {
            ThingDef d = th?.def;
            m.DefName = d == null ? null : d.defName;
            m.BaseDz = 0;
            if (d == null) return;
            if (m.W == 1 && m.H == 1 && !m.HasHome && !m.Foot
                && !(d.building != null && d.building.isAttachment))
                m.BaseDz = ArtFoot.FloorEndDz(ArtFootRegistry.For(th), d.defName);
            if (InsetsSNEW.TryGetValue(d.defName, out float[] v))
            {
                m.InsetS = v[0]; m.InsetN = v[1]; m.InsetE = v[2]; m.InsetW = v[3];
            }
        }

        /// <summary>A standing lamp reads as a Consumer on purpose: the cord slides under it to the centroid like any other
        /// device, the look the owner walked on 2026-10-16. MachineKind.Lamp is the Python oracle's node type (its top-of-the-lamp
        /// plug point predates the centroid rule, round 2); only the oracle's scenes raise it.</summary>
        private static MachineKind KindOf(CompPower c, bool transmitter)
        {
            if (c is CompPowerPlant) return MachineKind.Source;
            if (c is CompPowerBattery) return MachineKind.Battery;
            if (transmitter) return MachineKind.Transmitter;
            return MachineKind.Consumer;
        }

        /// <summary>live = the net at that cell has an active power source (design §8.5).</summary>
        internal static bool IsLive(Map map, Cell c)
        {
            IntVec3 v = I(c);
            if (!v.InBounds(map)) return false;
            PowerNet net = map.powerNetGrid.TransmittedPowerNetAt(v);
            return net != null && net.HasActivePowerSource;
        }
    }

    /// <summary>GSS_SNAPSHOT_MEASURE_REBUILD_PER_DIG round 2: the snapshot base (FullBase) kept between rebuilds and patched at
    /// the cells a map-mesh event dirtied (each with its 8 neighbours). Whole-map rescans happen on the first use, after
    /// Invalidate, past Overflow dirty cells, when a patch would have to clear a door or busy mark, and every CheckEvery
    /// uses, where the rescan is compared with the patched copy and any difference is counted in Mismatches.</summary>
    internal sealed class SnapshotCache
    {
        public const int Overflow = 4096, CheckEvery = 64;
        private CordWorld baseWorld, spareBase;
        private readonly HashSet<int> dirty = new HashSet<int>();
        private bool overflow;
        private int sinceCheck;
        public int FullScans, Uses, LastPatched, Mismatches;
        public string LastFullWhy = "", LastMismatch = "";
        /// <summary>The last snapshot's base in ms (cache Base + Clone), the Clone part of it, and the power part.</summary>
        public double BaseMs, CloneMs, PowerMs;

        public void Invalidate(string why) { baseWorld = null; dirty.Clear(); overflow = false; LastFullWhy = why; }

        public void NoteCell(Map map, IntVec3 c)
        {
            if (baseWorld == null || overflow) return;
            for (int dz = -1; dz <= 1; dz++)
                for (int dx = -1; dx <= 1; dx++)
                {
                    var n = new IntVec3(c.x + dx, 0, c.z + dz);
                    if (n.InBounds(map)) dirty.Add(map.cellIndices.CellToIndex(n));
                }
            if (dirty.Count > Overflow) { overflow = true; dirty.Clear(); }
        }

        public CordWorld Base(Map map)
        {
            Uses++;
            LastPatched = 0;
            if (baseWorld != null && (baseWorld.Width != map.Size.x || baseWorld.Height != map.Size.z)) Invalidate("size");
            if (baseWorld != null && overflow) Invalidate("overflow");
            if (baseWorld != null)
            {
                foreach (int idx in dirty)
                {
                    if (!CordWorldAdapter.PatchCell(map, baseWorld, idx)) { Invalidate("cleared door/busy"); break; }
                    LastPatched++;
                }
            }
            dirty.Clear();
            if (baseWorld != null && ++sinceCheck >= CheckEvery)
            {
                sinceCheck = 0;
                // round 10: the rescan refills the spare (the base the previous check replaced) in place; the base is never
                // handed out (Snapshot copies it), so nothing else holds it
                CordWorld fresh = CordWorldAdapter.FullBase(map, spareBase);
                FullScans++;
                int n = CordWorldAdapter.BaseDiff(baseWorld, fresh, out string first);
                if (n > 0) { Mismatches += n; LastMismatch = first; LastFullWhy = "check"; }
                spareBase = baseWorld;
                baseWorld = fresh;
            }
            if (baseWorld == null)
            {
                baseWorld = CordWorldAdapter.FullBase(map, spareBase);
                spareBase = null;
                FullScans++;
                sinceCheck = 0;
            }
            return baseWorld;
        }
    }
}
