using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.Sound;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// Runtime side of the aerial lines on one map (design 2.2-2.6). Saves NOTHING (links live on the anchors);
    /// kept out of the save by Patch_Map_ExposeComponents_SkipAerial, like the cord component.
    ///  * auto-link queue (a new anchor links on the tick after it spawns, once its faction is set)
    ///  * the 250-tick watchdog: every UP span's two ends must share one non-null PowerNet, else both are re-seeded and
    ///    netRepairs counts it (a non-zero netRepairs in a clean test is a defect signal, not a success)
    ///  * roof sweep: a roof over an anchor cuts its spans (coiled, no sparks)
    ///  * fallen cords: live/dead poll, sparks and the per-frame glow at live tips; a live strand shocks and can ignite
    ///    (FALLEN_WIRE_SHOCK_1, RM_FallenWireShock, behind the fallenWireShock / fallenWireIgnites settings)
    ///  * per-frame span drawing from cached meshes; CPU sway deforms only spans in view
    /// </summary>
    [StaticConstructorOnStartup]
    public class RM_MapComponent_Aerial : MapComponent
    {
        private readonly HashSet<CompAerialAnchor> anchors = new HashSet<CompAerialAnchor>();
        private readonly HashSet<CompPowerTap> taps = new HashSet<CompPowerTap>();
        private readonly List<CompAerialAnchor> pendingAuto = new List<CompAerialAnchor>();
        /// <summary>The tick each queued anchor was queued: a pole that never gets a faction (a map-gen ruin) gives up after
        /// <see cref="AutoLinkGiveUpTicks"/> instead of keeping the per-tick queue pass alive for the whole game.</summary>
        private readonly Dictionary<CompAerialAnchor, int> pendingSince = new Dictionary<CompAerialAnchor, int>();
        private const int AutoLinkGiveUpTicks = 600;
        private readonly Dictionary<long, SpanMesh> meshes = new Dictionary<long, SpanMesh>();
        private readonly Dictionary<int, bool> anchorLive = new Dictionary<int, bool>();
        private readonly Dictionary<FallenCord, List<FallenLay>> lays = new Dictionary<FallenCord, List<FallenLay>>();
        /// <summary>FALLEN_WIRE_SHOCK_1: cells a live fallen strand lies across (cell index -> its live end), and the live
        /// ends themselves; rebuilt on the 250-tick sweep. Transient: a load rebuilds them within one sweep.</summary>
        private readonly Dictionary<int, IntVec3> shockCells = new Dictionary<int, IntVec3>();
        private readonly List<IntVec3> liveTips = new List<IntVec3>();
        /// <summary>The shock cells another mod's dropped cords gave (LineKind.DroppedCord), rebuilt with shockCells.</summary>
        private readonly HashSet<int> droppedCells = new HashSet<int>();
        /// <summary>GSS 0.4.0 (bars live_wire_electrifies_liquid, electrified_liquid_shown_and_cut, liquid_conducts_by_its_nature):
        /// connected conductive liquid cells made live by a live wire end. Rebuilt with shockCells and cleared immediately on power cut or switch off.</summary>
        private readonly Dictionary<int, ElectrifiedCell> liquidCells = new Dictionary<int, ElectrifiedCell>();
        private bool liquidNotified;
        public int liquidCrackles;
        /// <summary>GSS 0.4.0 (bars shock_floor_laid_like_floor, shock_floor_zaps_crossers): currently powered shock floor cells.</summary>
        private readonly Dictionary<int, Building> shockFloorCells = new Dictionary<int, Building>();
        public int shockFloorSparks;
        public int ShockCellCount => shockCells.Count;
        public int LiquidCellCount => liquidCells.Count;
        public int ShockFloorCellCount => shockFloorCells.Count;
        public bool IsShockFloorLiveAt(IntVec3 c) => map != null && c.InBounds(map) && shockFloorCells.ContainsKey(map.cellIndices.CellToIndex(c));
        public bool lastIgnitionWindAvailable;
        public double lastIgnitionWindVx, lastIgnitionWindVz;
        public bool lastIgnitionWindCalm;
        public double lastSpanLean;
        public bool TryGetElectrifiedLiquid(IntVec3 c, out ElectrifiedCell info)
        {
            info = default;
            if (map == null || !c.InBounds(map) || liquidCells.Count == 0) return false;
            return liquidCells.TryGetValue(map.cellIndices.CellToIndex(c), out info);
        }
        /// <summary>State read (census, GSS_FALLEN_WIRE_FIX_SHOCK_OUTLIVES_WIRE): the cached shock cells, and how many of them a
        /// rebuild from the map as it stands NOW would not produce (an orphan = a shock cell that outlived its wire). Read-only for
        /// the live contacts: the fresh rebuild goes into scratch collections. Only a probe calls this.</summary>
        public (List<IntVec3> cells, int orphans, int fresh) ShockCellAudit()
        {
            var freshCells = new Dictionary<int, IntVec3>();
            var freshTips = new List<IntVec3>();
            int ext = RM_FallenWireShock.externalContacts;
            RM_FallenWireShock.RebuildContacts(this, map, freshCells, freshTips);
            RM_FallenWireShock.externalContacts = ext;          // the live rebuild's reading, not the probe's
            var cells = new List<IntVec3>(shockCells.Count);
            int orphans = 0;
            foreach (int k in shockCells.Keys)
            {
                cells.Add(map.cellIndices.IndexToCell(k));
                if (!freshCells.ContainsKey(k)) orphans++;
            }
            return (cells, orphans, freshCells.Count);
        }
        /// <summary>Set by every lay change (DirtyCell); the next tick rebuilds the contacts instead of waiting for the sweep.</summary>
        private bool contactsDirty;
        /// <summary>RM_FallenWireShock.LiveWiresChanged: another mod's live fallen wires moved; rebuild contacts next tick.</summary>
        public void MarkContactsDirty() => contactsDirty = true;

        public int netRepairs, roofCuts, explosionCuts, autoLinks, watchdogRuns;
        /// <summary>State read (AerialProbe census): what the ground layer printed per section of THIS map at its last
        /// regenerate (verts, fallen wires, shadows). GPT pre-release C17.</summary>
        public readonly Dictionary<IntVec3, (int verts, int fallen, int shadows)> groundPrinted = new Dictionary<IntVec3, (int, int, int)>();
        public int lastSwayDraws, lastSpanDraws, lastTopDraws, lastGlowDraws, lastDropDraws;
        public string lastSwayReason = "";
        /// <summary>The sway clock of the last drawn frame (AerialMath.AdvanceSwayClock); NaN until the first frame.</summary>
        public double swayClock = double.NaN;
        /// <summary>Review stations (RIMMANDRAKE_CLEAN_SLACK_SWAY_POLE_WIRES_ONLY_NOT_CONDUIT, the owner's sway matrix): a span whose
        /// midpoint cell is listed ("x,z,Look,wind") always sways in that look at that fixed wind, so one map can show every
        /// look x wind cell side by side. Not saved (this component never is); empty on every ordinary map. Set by the probe's swaystation:.</summary>
        public List<string> reviewSwayStations = new List<string>();
        private Dictionary<(int, int), (WireSwayLook, float)> stationCache;

        public void SetReviewStations(List<string> st) { reviewSwayStations = st ?? new List<string>(); stationCache = null; }

        private bool ReviewStation(SpanMesh m, out WireSwayLook look, out float wind)
        {
            look = AerialSettings.swayLook; wind = 0;
            if (reviewSwayStations.Count == 0) return false;
            if (stationCache == null)
            {
                stationCache = new Dictionary<(int, int), (WireSwayLook, float)>();
                foreach (string e in reviewSwayStations)
                {
                    string[] p = e.Split(',');
                    if (p.Length == 4 && int.TryParse(p[0], out int x) && int.TryParse(p[1], out int z) && Enum.TryParse(p[2], out WireSwayLook lk) &&
                        float.TryParse(p[3], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float w))
                        stationCache[(x, z)] = (lk, w);
                }
            }
            if (!stationCache.TryGetValue(((int)Math.Floor(m.MidX), (int)Math.Floor(m.MidZ)), out var v)) return false;
            look = v.Item1; wind = v.Item2;
            return true;
        }

        public RM_MapComponent_Aerial(Map map) : base(map) { }

        public IEnumerable<CompAerialAnchor> Anchors => anchors.Where(a => a.Spawned);
        public IEnumerable<CompPowerTap> Taps => taps.Where(t => t.parent.Spawned);

        public void Register(CompAerialAnchor a) { anchors.Add(a); DirtyGround(a); }
        public void Deregister(CompAerialAnchor a, Map onMap = null)
        {
            anchors.Remove(a);
            pendingAuto.Remove(a);
            pendingSince.Remove(a);
            anchorLive.Remove(a.thingIDNumber);
            DirtyCell(a.Position);
        }
        public void Register(CompPowerTap t) => taps.Add(t);
        public void Deregister(CompPowerTap t) => taps.Remove(t);
        public void QueueAutoLink(CompAerialAnchor a) { if (!pendingAuto.Contains(a)) { pendingAuto.Add(a); pendingSince[a] = Find.TickManager.TicksGame; } }
        public bool IsAutoLinkPending(CompAerialAnchor a) => pendingAuto.Contains(a);

        public void Notify_SpansChanged()
        {
            ClearSpanMeshes();      // local drops re-sign themselves every frame (DrawLocalDrops)
            AerialLineProfiles.FireSpansChanged(map);   // phase-5 seam: FlowWorks' pipe edge rebuilds on any span change
        }

        /// <summary>GPT source read 2026-10-06 A18: the cached span meshes are Unity objects; clearing the cache used to drop them
        /// without Object.Destroy (a leak per span per change).</summary>
        private void ClearSpanMeshes()
        {
            if (meshes.Count == 0) return;
            spanWinds.Clear();
            foreach (var kv in meshes)
            {
                if (kv.Value == null) continue;
                spanWinds[kv.Key] = kv.Value.wind;
                if (kv.Value.mesh != null) UnityEngine.Object.Destroy(kv.Value.mesh);
            }
            meshes.Clear();
        }
        /// <summary>The wind each span was following when its mesh was dropped. Every link change on the map rebuilds every
        /// mesh; without this, all the wires jumped to the raw wind of that moment when one wire was strung or broke.</summary>
        private readonly Dictionary<long, SpanMesh.Wind> spanWinds = new Dictionary<long, SpanMesh.Wind>();

        /// <summary>GPT deep review 2026-10-22 #10: span, fallen-wire and local-drop meshes are native Unity objects; free them
        /// with the map (RM_MapComponent_CordGraph.MapRemoved does the same for the floor layer).</summary>
        public override void MapRemoved()
        {
            base.MapRemoved();
            ClearSpanMeshes();
            spanWinds.Clear();
            foreach (var kv in drops.Values)
            {
                if (kv.Value.hang != null) UnityEngine.Object.Destroy(kv.Value.hang);
                if (kv.Value.ground != null) UnityEngine.Object.Destroy(kv.Value.ground);
            }
            drops.Clear();
            foreach (var kv in dropMeshes.Values) if (kv.Value != null) foreach (Mesh m in kv.Value) if (m != null) UnityEngine.Object.Destroy(m);
            dropMeshes.Clear();
            foreach (Mesh m in tailMeshes.Values) if (m != null) UnityEngine.Object.Destroy(m);
            tailMeshes.Clear();
            if (frayCropMesh != null) { UnityEngine.Object.Destroy(frayCropMesh); frayCropMesh = null; }
            tailCursors.Clear();
            lays.Clear();
            laySig.Clear();
        }

        public void Notify_SettingsChanged()
        {
            contactsDirty = true;
            ClearSpanMeshes();
            foreach (CompAerialAnchor a in Anchors) DirtyGround(a);
        }

        /// <summary>Re-print the ground layer (span shadows, fallen cords) of the section holding this anchor.</summary>
        public void DirtyGround(CompAerialAnchor a)
        {
            if (a != null) DirtyCell(a.Position);
        }

        private void DirtyCell(IntVec3 c)
        {
            contactsDirty = true;                                   // GPT pre-release C2: shock contacts follow the lays at once
            if (Current.ProgramState != ProgramState.Playing) return;
            if (!c.InBounds(map)) return;
            // GPT pre-release C9: only the lays of the anchor at c (and of gone anchors / gone fallen cords) are dropped. Clearing
            // every lay re-laid a REMOTE anchor's wire with its new signature while its own section, holding the frayed end,
            // was never re-printed, and the 250-tick ground check then saw no change: the fray stayed at the old place.
            foreach (var kv in laySig.Where(kv => kv.Value.a.Position == c || !kv.Value.a.Spawned || !kv.Value.a.fallen.Contains(kv.Key)).ToList())
            {
                RetireFallenLay(kv.Key);
            }
            foreach (FallenCord f in lays.Keys.Where(f => !laySig.ContainsKey(f)).ToList()) RetireFallenLay(f);
            foreach (var kv in drops.Values)
            {
                if (kv.Value.hang != null) UnityEngine.Object.Destroy(kv.Value.hang);
                if (kv.Value.ground != null) UnityEngine.Object.Destroy(kv.Value.ground);
            }
            drops.Clear();
            try { if (map.mapDrawer.SectionAt(c) == null) return; }
            catch (NullReferenceException) { return; }              // section array not built yet (map load)
            map.mapDrawer.MapMeshDirty(c, AerialDefOf.RM_AerialLines);
        }

        // ------------------------------------------------------------------ ticks
        public override void MapComponentTick()
        {
            int now = Find.TickManager.TicksGame;
            if (pendingAuto.Count > 0) ProcessAutoLinks();
            bool sweep = now % 250 == (map.uniqueID * 7 + 31) % 250;
            if (contactsDirty && !sweep)
            {
                PollFallen();
                contactsDirty = false;
                RM_FallenWireShock.RebuildContacts(this, map, shockCells, liveTips, droppedCells);
                RM_FallenWireShock.RebuildShockFloorContacts(map, shockFloorCells);
                RebuildLiquid();
                RM_LiveWirePathCost.Sync(map, shockCells, liquidCells, shockFloorCells);
            }
            if (sweep)
            {
                contactsDirty = false;
                Watchdog();
                OwnerMismatchSweep();
                RoofSweep();
                PollFallen();
                FallenGroundCheck();
                RM_FallenWireShock.RebuildContacts(this, map, shockCells, liveTips, droppedCells);
                RM_FallenWireShock.RebuildShockFloorContacts(map, shockFloorCells);
                RebuildLiquid();
                RM_LiveWirePathCost.Sync(map, shockCells, liquidCells, shockFloorCells);
                RM_FallenWireShock.TryIgnite(map, liveTips);
                TapRegistry.Prune();
            }
            if (now % RM_FallenWireShock.CheckInterval == 0)
            {
                if (shockCells.Count > 0) RM_FallenWireShock.CheckPawns(map, shockCells, droppedCells);
                if (shockFloorCells.Count > 0) RM_FallenWireShock.CheckShockFloorPawns(map, shockFloorCells);
                if (liquidCells.Count > 0) RM_FallenWireShock.CheckLiquidPawns(map, liquidCells);
            }
            Sparks(now);
            GaleTick(now);
            ShockFloorSparks(now);
            LiquidCrackle(now);
            TapSparks(now);
        }

        public void RebuildLiquid()
        {
            int prevCount = liquidCells.Count;
            if (!ShockRule.LiquidElectrifies(AerialSettings.shockOn, AerialSettings.electrifiedLiquidEnabled, true))
            {
                liquidCells.Clear();
                liquidNotified = false;
                return;
            }
            var sources = new List<LiquidSource>();
            foreach (IntVec3 tip in liveTips)
                sources.Add(new LiquidSource(tip.x, tip.z, LiquidSourceKind.FallenWire, true));
            foreach (int idx in droppedCells)
            {
                IntVec3 c = map.cellIndices.IndexToCell(idx);
                sources.Add(new LiquidSource(c.x, c.z, LiquidSourceKind.DroppedCord, true));
            }
            foreach (Building sf in shockFloorCells.Values)
            {
                if (sf != null && sf.Spawned)
                    sources.Add(new LiquidSource(sf.Position.x, sf.Position.z, LiquidSourceKind.ShockFloor, true));
            }
            RM_MapComponent_CordGraph cg = map.GetComponent<RM_MapComponent_CordGraph>();
            if (cg != null && ShockRule.KindBites(ShockRule.Now(AerialSettings.shockOn, AerialSettings.shockReach), LineKind.FloorEnd))
            {
                foreach (CordEnd e in cg.AllEnds())
                {
                    if (cg.EndLive(e.NetCell) != true) continue;
                    (int ex, int ez) = ShockRule.EndCell(e.Tip.X, e.Tip.Z);
                    sources.Add(new LiquidSource(ex, ez, LiquidSourceKind.FloorEnd, true));
                }
            }
            RM_FallenWireShock.RebuildLiquidContacts(map, sources, liquidCells);
            if (liquidCells.Count == 0)
            {
                liquidNotified = false;
                return;
            }
            if (prevCount == 0 && !liquidNotified && Current.ProgramState == ProgramState.Playing)
            {
                liquidNotified = true;
                foreach (ElectrifiedCell first in liquidCells.Values)
                {
                    var src = new IntVec3(first.SourceX, 0, first.SourceZ);
                    Messages.Message($"Live wire at ({src.x}, {src.z}) is electrifying connected water. Cut the power!",
                        new TargetInfo(src, map), MessageTypeDefOf.NegativeEvent, false);
                    break;
                }
            }
        }

        private void ShockFloorSparks(int tick)
        {
            if (shockFloorCells.Count == 0 || !ShockFloorRule.SparksNow(AerialSettings.shockOn, AerialSettings.shockFloorsEnabled, true)) return;
            if (Find.CurrentMap != map || !SparksAllowed) return;
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(2);
            foreach (var kv in shockFloorCells)
            {
                if (((tick + kv.Key * 13) & 31) != 0) continue;
                Building b = kv.Value;
                if (b == null || !b.Spawned || !view.Contains(b.Position)) continue;
                Vector3 v = b.Position.ToVector3Shifted();
                TipSparks.ThrowLocal(map, v.x, v.z);
                if (((tick + kv.Key) & 63) == 0) FleckMaker.ThrowLightningGlow(v, map, 0.40f);
                shockFloorSparks++;
            }
        }

        private void LiquidCrackle(int tick)
        {
            if (liquidCells.Count == 0 || !ShockRule.LiquidElectrifies(AerialSettings.shockOn, AerialSettings.electrifiedLiquidEnabled, true)) return;
            if (Find.CurrentMap != map || !SparksAllowed) return;
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(2);
            foreach (var kv in liquidCells)
            {
                if (((tick + kv.Key * 17) & 31) != 0) continue;
                IntVec3 c = map.cellIndices.IndexToCell(kv.Key);
                if (!view.Contains(c)) continue;
                Vector3 v = c.ToVector3Shifted();
                // Pull crackle spawn slightly inward away from adjacent dry land so sparks never spill onto dirt.
                float sx = v.x, sz = v.z;
                bool hasN = (c + IntVec3.North).InBounds(map) && liquidCells.ContainsKey(map.cellIndices.CellToIndex(c + IntVec3.North));
                bool hasS = (c + IntVec3.South).InBounds(map) && liquidCells.ContainsKey(map.cellIndices.CellToIndex(c + IntVec3.South));
                bool hasE = (c + IntVec3.East).InBounds(map) && liquidCells.ContainsKey(map.cellIndices.CellToIndex(c + IntVec3.East));
                bool hasW = (c + IntVec3.West).InBounds(map) && liquidCells.ContainsKey(map.cellIndices.CellToIndex(c + IntVec3.West));
                if (!hasN && hasS) sz -= 0.24f; else if (hasN && !hasS) sz += 0.18f;
                if (!hasE && hasW) sx -= 0.18f; else if (hasE && !hasW) sx += 0.18f;
                TipSparks.ThrowLocal(map, sx, sz);
                liquidCrackles++;
            }
        }

        // ------------------------------------------------------------------ the power-tap clamp: a NODE both grids cable into (round 3)
        /// <summary>Round 3 (owner 2026-10-04): "the enemy grid ... will look like the same art. So the bite should just be 'on
        /// top of' whatever's being drawn in the middle of their node there ... the power tap should be considered a Node that
        /// both power systems now must connect with their cables." The tap is a node of the cord graph that BOTH nets' cables
        /// run into (CordWorldAdapter: its machine hooks our connectParent conduit AND the conduit it bites), and the clamp
        /// (Aerial/TapClamp: jaws only, no drawn line of its own since round 3) is drawn ON TOP of that node. v3 art (owner
        /// 2026-10-11, "clamped vertically DOWN onto the wire itself"): an upright clamp whose bite is the canvas centre, so
        /// the jaws sit ON their cord just in from the node and the art turns only to lay its jaws along that cord
        /// (AerialMath.TapClampPose; offline check TapClampPoseChecks). Size PROVISIONAL (the composites were judged at 1.5).</summary>
        public const float TapSize = 1.5f;
        public int lastTapDraws, tapSparks;
        /// <summary>Clamp material per look (art round 5: Aerial/Styles/&lt;Look&gt;/TapClamp, Scrapper = root), null = art missing.</summary>
        private static readonly Dictionary<string, Material> tapMats = new Dictionary<string, Material>();
        /// <summary>State read: the clamp art path each look resolved to (a look whose own art is missing falls back to root).</summary>
        public static readonly Dictionary<string, string> TapPaths = new Dictionary<string, string>();

        /// <summary>The look a clamp draws in: the look of the run member it bites (legacy / none = the default look).</summary>
        public static string TapLookOf(CompPowerTap t)
        {
            t.VictimNet(out Thing v);
            return ConduitStyles.TapLook(v == null ? null : ConduitStylePicker.RawLook(v), StylePicker.DefaultLook);
        }

        public static Material TapMat(string look)
        {
            if (look == null) look = "Scrapper";
            if (tapMats.TryGetValue(look, out Material m)) return m;
            string path = ConduitStyles.TapClampPath(AerialMaterials.AerialDir, look);
            Texture2D tex = RimMandrake.GimmeSomeSlack.SafeTex.Get(path, false);
            if (tex == null && look != "Scrapper")
            {
                Log.WarningOnce("[GimmeSomeSlack] tap clamp art missing for " + look + " (" + path + "): drawing the root clamp", path.GetHashCode());
                path = ConduitStyles.TapClampPath(AerialMaterials.AerialDir, null);
                tex = RimMandrake.GimmeSomeSlack.SafeTex.Get(path, false);
            }
            // above every cord material (strands 3000, plugs 3001, wall faces 3002): the clamp sits ON the meeting cables
            m = tex == null ? null : MaterialPool.MatFrom(new MaterialRequest(tex, ShaderDatabase.Transparent) { renderQueue = RimMandrake.Shared.Slack.DrawOrder.TapClampQueue(CordMaterials.StrandQueue) });
            tapMats[look] = m;
            TapPaths[look] = m == null ? null : path;
            return m;
        }

        /// <summary>The clamp's pose: <paramref name="bite"/> = where its jaws grip THEIR cord (also the mesh centre, the v3
        /// art's bite being its canvas centre), <paramref name="angle"/> = the AngleAxis turn about +y. False = nothing bitten.</summary>
        public static bool TapBite(CompPowerTap t, out Vector3 bite, out Vector3 centre, out float angle)
        {
            Vector3 home = t.parent.TrueCenter();
            t.VictimNet(out Thing v);
            Vector3 ours = t.Trader?.connectParent?.parent != null ? t.Trader.connectParent.parent.TrueCenter() : home;
            Vector3 toV = v != null ? v.TrueCenter() - home : Vector3.zero;
            AerialMath.TapClampPose(new P2(home.x, home.z), new P2(toV.x, toV.z), new P2(ours.x - home.x, ours.z - home.z),
                out P2 b, out double ang, out _, out _);
            bite = new Vector3((float)b.X, home.y, (float)b.Z);
            centre = bite;
            angle = (float)ang;
            return v != null;
        }

        private void DrawTaps(CellRect view)
        {
            lastTapDraws = 0;
            float y = AltitudeLayer.BuildingOnTop.AltitudeFor();
            foreach (CompPowerTap t in Taps)
            {
                if (!view.Contains(t.parent.Position)) continue;
                Material tapMat = TapMat(TapLookOf(t));
                if (tapMat == null) continue;
                TapBite(t, out _, out Vector3 c, out float ang);
                c.y = y;
                Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(c, Quaternion.AngleAxis(ang, Vector3.up), new Vector3(TapSize, 1f, TapSize)), tapMat, 0);
                lastTapDraws++;
            }
        }

        /// <summary>A clamp that is drawing power now spits a few sparks from its jaws now and then (look only).</summary>
        private void TapSparks(int tick)
        {
            if (!AerialSettings.enabled || GimmeSomeSlackSettings.sparkIntensity <= 0.01f || Find.CurrentMap != map) return;
            if (GimmeSomeSlackSettings.sparksOnlyOverlay && !OverlayDrawHandler.ShouldDrawPowerGrid) return;
            foreach (CompPowerTap t in Taps)
            {
                if (t.lastStolenW <= 0f) continue;
                int seed = (int)(AerialMath.Hash(t.parent.thingIDNumber, 0x7A9) & 0x7fff);
                int period = Mathf.Max(40, Mathf.RoundToInt((150 + seed % 120) / GimmeSomeSlackSettings.sparkIntensity));
                if ((tick + seed) % period != 0) continue;
                if (!TapBite(t, out Vector3 bite, out _, out _)) continue;
                bite.y = AltitudeLayer.MoteOverhead.AltitudeFor();
                FleckMaker.ThrowMicroSparks(bite, map);
                if (((tick / period + seed) % 3) == 0) FleckMaker.ThrowLightningGlow(bite, map, 0.35f);
                tapSparks++;
            }
        }

        private void ProcessAutoLinks()
        {
            map.GetComponent<RM_MapComponent_ConduitRuns>()?.ProcessPending();      // a new pole adopts its run's look first
            // Polish (2026-11-24): sort queued simultaneous poles spatially so a batch (e.g. x = 0, 1, 5, 6) chains instead of pairing
            var ordered = pendingAuto.OrderBy(p => p.Spawned ? p.Position.x : int.MaxValue)
                                     .ThenBy(p => p.Spawned ? p.Position.z : int.MaxValue)
                                     .ThenBy(p => p.thingIDNumber)
                                     .ToList();
            foreach (CompAerialAnchor a in ordered)
            {
                if (!a.Spawned) { pendingAuto.Remove(a); pendingSince.Remove(a); continue; }
                if (a.Faction == null)                                 // build_batch may set the faction a moment later
                {
                    if (!pendingSince.TryGetValue(a, out int since) || Find.TickManager.TicksGame - since > AutoLinkGiveUpTicks)
                    {
                        pendingAuto.Remove(a);
                        pendingSince.Remove(a);
                    }
                    continue;
                }
                pendingAuto.Remove(a);
                pendingSince.Remove(a);
                if (!AerialLineProfiles.KindBehaviour(a.Kind, AerialSettings.autoLink)) continue;   // each kind's own switch
                // stage 2 (design 2.3): auto-link only links to a run of the SAME look; linking two looks by hand is a bridge
                var others = AutoLinkCandidates(AerialLineProfiles.LookOfThing(a.parent), a, a.Position, a.Kind);
                int pick = AerialMath.AutoLinkPick(a.Info(), others.Select(o => o.Info()).ToList(), a.Range);
                if (pick >= 0)
                {
                    CompAerialAnchor nearest = others.First(o => o.thingIDNumber == pick);
                    TryAutoLink(a, nearest, false);
                }
                // A replacement can take back a fallen span from each neighbour, even beyond the nearest auto-link.
                foreach (CompAerialAnchor o in others)
                {
                    if (o.fallen.Count == 0 || o.links.Any(l => l.other == a)) continue;
                    TryAutoLink(a, o, true);
                }
            }
        }

        private void TryAutoLink(CompAerialAnchor a, CompAerialAnchor other, bool requireOrphan)
        {
            FallenCord orphan = AerialMath.ClosestOrphan(other.fallen,
                f => f.cutPartner == -1 ? f.toward.DistanceToSquared(a.Position) : int.MaxValue);
            if (requireOrphan && orphan == null) return;

            // orphans only (cutPartner -1): TryLink may also clear a cut span it rejoins (ClearRejoinedCuts), and those halves
            // are no orphan picked up
            int Orphans() => a.fallen.Count(f => f.cutPartner == -1) + other.fallen.Count(f => f.cutPartner == -1);
            int fallenBefore = Orphans();
            if (CompAerialAnchor.TryLink(a, other.parent) != LinkVerdict.Ok) return;
            autoLinks++;
            // TryLink picks up exact-cell wires. Only use proximity when that link picked up none.
            if (Orphans() < fallenBefore) orphanRelinks++;
            else if (orphan != null && other.fallen.Remove(orphan))
            {
                orphanRelinks++;
                DirtyGround(other);
            }
        }

        public int orphanRelinks;

        /// <summary>The anchors auto-link may pick for a pole of <paramref name="look"/> at <paramref name="at"/>: same look only
        /// (design 2.3). Shared by the real auto-link and the placement ghost's preview line (GPT pre-release C11: the ghost
        /// used to pick from every anchor, so its line could point at a pole the real link would never take).</summary>
        public List<CompAerialAnchor> AutoLinkCandidates(string look, CompAerialAnchor self, IntVec3 at, AerialLineKind kind = AerialLineKind.Power) =>
            Anchors.Where(o => o != self && o.Position != at && o.Kind == kind && AerialLineProfiles.LookOfThing(o.parent) == look).ToList();

        public static int NetId(PowerNet n) => n == null ? -1 : System.Runtime.CompilerServices.RuntimeHelpers.GetHashCode(n) & 0x7fffffff;

        /// <summary>
        /// The net a transmitter REALLY belongs to, or null. LEARNED live 2026-10-02 (M14 control): PowerNetManager.
        /// DeletePowerNet drops a net from the manager and the grid but never clears CompPower.transNet, so after the
        /// despawn gap both stranded sides still point at the SAME deleted net -- "same non-null net" reads healthy
        /// while no power flows (the net is no longer ticked). Only a net still registered with the manager counts.
        /// </summary>
        public static PowerNet Registered(Map map, PowerNet n) =>
            n != null && map != null && map.powerNetManager.AllNetsListForReading.Contains(n) ? n : null;

        public static PowerNet NetOf(CompAerialAnchor a) => a?.PowerComp == null || !a.Spawned ? null : Registered(a.Map, a.PowerComp.PowerNet);

        /// <summary>Design 2.2.4. Spans changed within the last 2 ticks are skipped: their nets are rebuilt on the next
        /// MapPreTick and reading them now would count a repair that is not one.</summary>
        public int Watchdog()
        {
            watchdogRuns++;
            int now = Find.TickManager.TicksGame;
            var reads = new List<SpanNetRead>();
            var pairs = new List<(CompAerialAnchor, CompAerialAnchor)>();
            foreach (CompAerialAnchor a in Anchors)
                foreach (SpanLink l in a.links)
                {
                    if (!AerialKinds.CarriesPower(a.Kind)) break;   // phase 4: a pipe span has no power net to repair
                    if (l.other == null || !l.other.Spawned || !AerialMath.Owns(a.thingIDNumber, l.other.thingIDNumber)) continue;
                    if (l.changedTick >= now - 2) continue;
                    reads.Add(new SpanNetRead { Span = pairs.Count, State = l.state, NetA = NetId(NetOf(a)), NetB = NetId(NetOf(l.other)) });
                    pairs.Add((a, l.other));
                }
            List<int> rep = AerialMath.WatchdogRepairs(reads);
            foreach (int i in rep)
            {
                netRepairs++;
                CompAerialAnchor.Reseed(pairs[i].Item1);
                CompAerialAnchor.Reseed(pairs[i].Item2);
            }
            return rep.Count;
        }

        private void RoofSweep()
        {
            foreach (CompAerialAnchor a in Anchors.ToList())
            {
                if (!map.roofGrid.Roofed(a.Position)) continue;
                var up = a.links.Where(l => AerialMath.SpanIsPhysicallyUp(l.state) && l.other != null).Select(l => l.other).ToList();
                if (up.Count == 0) continue;
                foreach (CompAerialAnchor o in up)
                    if (CompAerialAnchor.Cut(a, o, 0.5f, false)) roofCuts++;
                if (a.Faction == Faction.OfPlayer)
                    Messages.Message(a.LabelCap + ": a roof was built over it, so its overhead wires were taken down.", a.parent, MessageTypeDefOf.NegativeEvent, false);
            }
        }

        // Vanilla checks transmitters for active sources. A clamp supplies power as a connector trader.
        public bool AnchorLive(CompAerialAnchor a) => NetOf(a) is PowerNet n && (n.HasActivePowerSource ||
            n.powerComps.Any(t => t.PowerOn && t.PowerOutput > 0f && t.parent.GetComp<CompPowerTap>() != null));

        /// <summary>GS-5: coil any wire whose two ends belong to different owners (a pole was claimed or captured).</summary>
        public int OwnerMismatchSweep()
        {
            if (!AerialLineProfiles.AnyKindOn) return 0;
            int cut = 0;
            foreach (CompAerialAnchor a in Anchors.ToList())
            {
                if (!AerialLineProfiles.KindBehaviour(a.Kind, AerialSettings.cutWiresOnOwnerChange)) continue;
                foreach (CompAerialAnchor o in a.links.Select(l => l.other).Where(o => o != null && CompAerialAnchor.FactionKey(o.parent) != CompAerialAnchor.FactionKey(a.parent)).ToList())
                    if (CompAerialAnchor.Unlink(a, o, instant: true)) cut++;
            }
            if (cut > 0) Messages.Message("Wires between poles of different owners were taken down and coiled.", MessageTypeDefOf.NeutralEvent, false);
            return cut;
        }

        public int PollFallen()
        {
            int flips = 0;
            foreach (CompAerialAnchor a in Anchors)
            {
                if (a.fallen.Count == 0) continue;
                bool live = AnchorLive(a);
                if (anchorLive.TryGetValue(a.thingIDNumber, out bool was) && was == live) continue;
                anchorLive[a.thingIDNumber] = live;
                flips++;
                DirtyGround(a);
            }
            return flips;
        }

        public bool? FallenLiveCached(CompAerialAnchor a) => anchorLive.TryGetValue(a.thingIDNumber, out bool v) ? v : (bool?)null;

        /// <summary>The fallen / cut wires of <paramref name="f"/> (round 3: EVERY wire the span carried falls, f.wires of
        /// them); each is ONE cable from its insulator down to the break on the ground (B21), Tip = its end at the break.
        /// Cached until the ground or the look changes.</summary>
        public List<FallenLay> Lays(CompAerialAnchor a, FallenCord f)
        {
            if (lays.TryGetValue(f, out List<FallenLay> l)) return l;
            Vector3 b = a.BasePoint;
            List<P2> tips = a.InsulatorTips();
            if (tips.Count == 0) tips.Add(new P2(a.AttachPoint.x, a.AttachPoint.z));
            PathGrid pg = map.pathing.Normal.pathGrid;
            IntVec3 home = a.Position;
            Func<int, int, bool> walk = (x, z) => FallenGroundClear(map, new IntVec3(x, 0, z), home, pg);
            int n = f.wires > 0 ? f.wires : AerialMath.StrandCount(tips.Count, tips.Count, AerialSettings.maxStrands);
            l = AerialMath.LayFallenStrands(tips, new P2(b.x, b.z), new P2(f.AimX, f.AimZ), f.length, f.seed, n, walk, AerialMaterials.AnchorMats(a).Width, AerialMaterials.MastBodyFor(a));
            lays[f] = l;
            laySig[f] = (a, WalkSig(a.Position, f.length));
            return l;
        }

        /// <summary>True when a fallen wire may route across <paramref name="c"/>: walkable and free of solid non-conduit
        /// buildings (Battery, PowerSwitch, Heater, Walls, other Masts), while allowing conduits, ShockFloor, dirt, and water.</summary>
        private static bool FallenGroundClear(Map map, IntVec3 c, IntVec3 home, PathGrid pg)
        {
            if (!c.InBounds(map)) return false;
            if (c == home) return true;
            if (!pg.WalkableFast(c)) return false;
            List<Thing> things = c.GetThingList(map);
            for (int i = 0; i < things.Count; i++)
            {
                if (!(things[i] is Building b)) continue;
                if (b.def.building != null && b.def.building.isPowerConduit) continue;
                if (b.def.altitudeLayer >= AltitudeLayer.Building) return false;
            }
            return true;
        }

        // Cursors retain their lay's points, and meshes own native Unity storage.
        // Both have exactly the lifetime of the cached fallen lay they animate.
        private void RetireFallenLay(FallenCord f)
        {
            if (lays.TryGetValue(f, out List<FallenLay> old))
                foreach (FallenLay l in old) tailCursors.Remove(l);
            lays.Remove(f);
            laySig.Remove(f);
            if (tailMeshes.TryGetValue(f, out Mesh mesh) && mesh != null) UnityEngine.Object.Destroy(mesh);
            tailMeshes.Remove(f);
        }

        // GPT source read 2026-10-06 A8: a fallen wire's lay was cached until DirtyCell, which nothing walkability-related calls,
        // so a wall built across a fallen wire left it drawn through the wall. Each cached lay keeps a walkability signature of
        // the ground it can reach; the 250-tick sweep re-prints when one changes.
        private readonly Dictionary<FallenCord, (CompAerialAnchor a, ulong sig)> laySig = new Dictionary<FallenCord, (CompAerialAnchor a, ulong sig)>();

        private ulong WalkSig(IntVec3 home, float length)
        {
            int r = Mathf.CeilToInt(length) + 2;
            PathGrid pg = map.pathing.Normal.pathGrid;
            ulong h = 1469598103934665603UL;
            for (int z = home.z - r; z <= home.z + r; z++)
                for (int x = home.x - r; x <= home.x + r; x++)
                {
                    var c = new IntVec3(x, 0, z);
                    h = (h ^ (ulong)(!c.InBounds(map) ? 3 : FallenGroundClear(map, c, home, pg) ? 1 : 2)) * 1099511628211UL;
                }
            return h;
        }

        private void FallenGroundCheck()
        {
            var changed = new List<IntVec3>();
            foreach (var kv in laySig.ToList())
            {
                if (!lays.ContainsKey(kv.Key) || !kv.Value.a.Spawned) { RetireFallenLay(kv.Key); continue; }
                if (WalkSig(kv.Value.a.Position, kv.Key.length) != kv.Value.sig) changed.Add(kv.Value.a.Position);
            }
            if (changed.Count == 0) return;
            foreach (IntVec3 c in changed) DirtyCell(c);      // drops that anchor's cached lays and signatures, re-prints its section
        }

        /// <summary>The middle fallen wire of <paramref name="f"/> (sparks, glow, the probe's single-wire fields).</summary>
        public FallenLay Lay(CompAerialAnchor a, FallenCord f)
        {
            List<FallenLay> l = Lays(a, f);
            return l[l.Count / 2];
        }

        /// <summary>The Cables tab's "Breaks and sparks" settings govern fallen overhead wires too (2026-10-14 settings audit:
        /// these used a fixed cap of 24 and ignored "sparks only while the power overlay is open"). Fallen wires keep their own
        /// budget of the same size, apart from the cords' (wires and cords never compete for one cap).</summary>
        private static int MaxSparkingEnds => Mathf.Clamp(GimmeSomeSlackSettings.maxSparkingEnds, 1, 200);

        private static bool SparksAllowed =>
            GimmeSomeSlackSettings.breakReadout && GimmeSomeSlackSettings.sparkIntensity > 0.01f &&
            (!GimmeSomeSlackSettings.sparksOnlyOverlay || OverlayDrawHandler.ShouldDrawPowerGrid);

        private void Sparks(int tick)
        {
            if (!AerialSettings.enabled || !SparksAllowed) return;
            int n = 0;
            foreach (CompAerialAnchor a in Anchors)
            {
                if (a.fallen.Count == 0 || !(FallenLiveCached(a) ?? false)) continue;
                foreach (FallenCord f in a.fallen)
                {
                    if (++n > MaxSparkingEnds) return;
                    int period = Mathf.Max(8, Mathf.RoundToInt(TipSparks.Period / GimmeSomeSlackSettings.sparkIntensity));
                    List<FallenLay> ls = Lays(a, f);
                    // every wire's own end sparks, each in its turn
                    for (int w = 0; w < ls.Count; w++)
                    {
                        if ((tick + (f.seed & 0x7fff) + w * period / ls.Count) % period != 0) continue;
                        FallenLay l = ls[w];
                        TipSparks.Throw(map, (float)l.TipNow.X, (float)l.TipNow.Z, (float)l.OutNow.X, (float)l.OutNow.Z);
                    }
                }
            }
        }

        // ------------------------------------------------------------------ explosions (design 2.6) + kinetic sway (Q3)
        /// <summary>A span a kinetic blast set swinging: when, how hard (0..1), which way. Transient (not saved): a
        /// swing lasts AerialMath.BlastSwayTicks, and a load mid-swing simply starts at rest.</summary>
        public struct BlastSwing { public int tick; public double kick; public int side; }
        private readonly Dictionary<long, BlastSwing> swings = new Dictionary<long, BlastSwing>();
        public int kineticSways;

        private static long SwingKey(CompAerialAnchor a, CompAerialAnchor b) => ((long)a.thingIDNumber << 32) ^ (uint)b.thingIDNumber;

        /// <summary>The swing on the owner-ordered span a-b now, if any (state read: AerialProbe, selftests).</summary>
        public bool SwingOf(CompAerialAnchor a, CompAerialAnchor b, out BlastSwing s, out int age)
        {
            age = -1;
            if (!swings.TryGetValue(SwingKey(a, b), out s)) return false;
            age = Find.TickManager.TicksGame - s.tick;
            if (age >= AerialMath.BlastSwayTicks) { swings.Remove(SwingKey(a, b)); return false; }
            return true;
        }

        public int Notify_Explosion(IntVec3 center, float radius, float damage) =>
            Notify_Blast(center, radius, damage, AerialMath.BlastKindFor(true, false, damage, AerialSettings.explosionsCut, AerialSettings.kineticSway));

        /// <summary>Applies one blast to every standing span its radius reaches. Cut: wound, and part at hp 0 (design 2.6).
        /// Sway: no wound, no cut; the span swings (owner Q3, 2026-10-06). Returns spans cut or swayed.</summary>
        public int Notify_Blast(IntVec3 center, float radius, float damage, AerialMath.BlastKind kind)
        {
            if (kind == AerialMath.BlastKind.None) return 0;
            int n = 0, now = Find.TickManager.TicksGame;
            var c = new P2(center.x + 0.5, center.z + 0.5);
            foreach (CompAerialAnchor a in Anchors.ToList())
                foreach (SpanLink l in a.links.ToList())
                {
                    if (!AerialMath.SpanIsPhysicallyUp(l.state) || l.other == null || !AerialMath.Owns(a.thingIDNumber, l.other.thingIDNumber)) continue;
                    var pa = new P2(a.BasePoint.x, a.BasePoint.z);
                    var pb = new P2(l.other.BasePoint.x, l.other.BasePoint.z);
                    AerialMath.SpanBlast r = AerialMath.BlastSpan(pa, pb, c, radius, l.hp, damage, kind);
                    if (!r.Hit) continue;
                    if (kind == AerialMath.BlastKind.Sway)
                    {
                        swings[SwingKey(a, l.other)] = new BlastSwing { tick = now, kick = r.Kick, side = r.Side };
                        n++; kineticSways++;
                        continue;
                    }
                    SpanLink back = l.other.LinkTo(a);
                    l.hp = (float)r.Hp;
                    if (back != null) back.hp = l.hp;
                    if (!r.Cut) continue;
                    if (CompAerialAnchor.Cut(a, l.other, (float)AerialMath.ClosestT(pa, pb, c), true)) { n++; explosionCuts++; }
                }
            return n;
        }

        // ------------------------------------------------------------------ the gale (his words 2026-12-27: "REALLY high winds
        // should actually sometimes break the power lines"; the rules are GaleRule.cs)
        /// <summary>Each power span's wind as the gale rule reads it (vanilla scale, a gust held a few seconds). Transient.</summary>
        private readonly Dictionary<long, (double wind, int tick)> galeHeld = new Dictionary<long, (double, int)>();
        /// <summary>The span that strains now (none: null), the tick it began, and whether it goes at A's insulator or B's.</summary>
        private CompAerialAnchor strainA, strainB;
        private int strainSince;
        private bool strainAtA, strainForced;
        private GaleRule.Watch gale = GaleRule.Watch.New;
        private bool galeStateRead;
        /// <summary>The last wire a gale took on this map (-1 none): read back after a load from SpanLink.galeTick.</summary>
        private int lastGaleSnap = -1;
        public int galeStrains, galeSnaps, galeLetters;
        /// <summary>State read (AerialProbe "gale"): the strongest wind on any power span at the last look, vanilla's scale.</summary>
        public double galeWindNow;
        public (int a, int b, int age) Straining => strainA == null ? (-1, -1, -1) : (strainA.thingIDNumber, strainB.thingIDNumber, Find.TickManager.TicksGame - strainSince);

        /// <summary>How hard this span is drawn straining, 0..1.</summary>
        private double GaleStrain(CompAerialAnchor a, CompAerialAnchor b, int tick) =>
            strainA == a && strainB == b ? GaleRule.Shown(tick - strainSince) : 0;

        /// <summary>The wind on a span as a gale blows it: speed on vanilla's scale, how squarely it crosses the wire (0..1), and
        /// the way it blows (0,0: vanilla's wind has no direction).</summary>
        private (double wind, double across, double vx, double vz) GaleWindOn(CompAerialAnchor a, CompAerialAnchor b)
        {
            Vector3 pa = a.BasePoint, pb = b.BasePoint;
            if (IgnitionBridge.WindAvailable &&
                IgnitionBridge.TryGetWindAt(map, new IntVec3(Mathf.FloorToInt((pa.x + pb.x) / 2), 0, Mathf.FloorToInt((pa.z + pb.z) / 2)), out double vx, out double vz, out bool calm))
            {
                double v = Math.Sqrt(vx * vx + vz * vz), len = Math.Max(0.01, Vector3.Distance(pa, pb));
                if (calm || v < 1e-6) return (0, 0.7071, 0, 0);
                return (v / IgnitionBridge.WindPerVanilla, Math.Abs(AerialMath.CrossSpanWind((pb.x - pa.x) / len, (pb.z - pa.z) / len, vx, vz)) / v, vx / v, vz / v);
            }
            return (map.windManager.WindSpeed, 0.7071, 0, 0);
        }

        /// <summary>How the span stands to the wind that blows on it now (GaleRule.Exposure), and its shelter 0..1.</summary>
        public double GaleExposure(CompAerialAnchor a, CompAerialAnchor b, out double shelter)
        {
            var w = GaleWindOn(a, b);
            Vector3 pa = a.BasePoint, pb = b.BasePoint;
            shelter = GaleRule.Shelter(pa.x, pa.z, pb.x, pb.z, w.vx, w.vz,
                (x, z) => { var c = new IntVec3(x, 0, z); return c.InBounds(map) && c.Filled(map); },
                (x, z) => { var c = new IntVec3(x, 0, z); return c.InBounds(map) && c.Roofed(map); });
            return GaleRule.Exposure(Vector3.Distance(pa, pb), AerialLineProfiles.SagFor(a.Kind), w.across, shelter);
        }

        private void GaleTick(int now)
        {
            bool look = now % GaleRule.CheckTicks == (map.uniqueID * 13 + 7) % GaleRule.CheckTicks;
            if (strainA == null && !look) return;
            if (!AerialSettings.enabled || !AerialSettings.galeBreaksWires || AerialSettings.galeBreakStrength <= 0f) { strainA = strainB = null; galeWindNow = 0; return; }
            if (!galeStateRead)
            {
                galeStateRead = true;
                foreach (CompAerialAnchor a in Anchors) foreach (SpanLink l in a.links) lastGaleSnap = Math.Max(lastGaleSnap, l.galeTick);
            }
            bool ignition = IgnitionBridge.WindAvailable;
            if (look)
            {
                double most = 0;
                int spans = 0;
                CompAerialAnchor nextA = null, nextB = null;
                bool may = GaleRule.MayBegin(strainA != null, now, lastGaleSnap);
                foreach (CompAerialAnchor a in Anchors)
                {
                    if (a.Kind != AerialLineKind.Power) continue;     // a pipe on poles never breaks by the wind
                    foreach (SpanLink l in a.links)
                    {
                        if (l.other == null || !l.other.Spawned || !AerialMath.SpanIsPhysicallyUp(l.state) || !AerialMath.Owns(a.thingIDNumber, l.other.thingIDNumber)) continue;
                        long key = SwingKey(a, l.other);
                        var w = GaleWindOn(a, l.other);
                        galeHeld.TryGetValue(key, out var last);
                        double held = GaleRule.HoldGust(last.wind, w.wind, GaleRule.CheckTicks / 60.0);
                        galeHeld[key] = (held, now);
                        spans++;
                        most = Math.Max(most, held);
                        if (!may || nextA != null || GaleRule.Force(held, ignition) <= 0) continue;
                        // one roll: shelter only lowers the chance, so the cells round a span are read only when the open ground's chance hits
                        float roll = Rand.Value;
                        double open = GaleRule.Exposure(Vector3.Distance(a.BasePoint, l.other.BasePoint), AerialLineProfiles.SagFor(a.Kind), w.across, 0);
                        if (roll >= GaleRule.Chance(held, ignition, open, AerialSettings.galeBreakStrength)) continue;
                        if (roll < GaleRule.Chance(held, ignition, GaleExposure(a, l.other, out _), AerialSettings.galeBreakStrength)) { nextA = a; nextB = l.other; }
                    }
                }
                galeWindNow = most;
                if (galeHeld.Count > spans)     // spans gone since the last look
                    foreach (long k in galeHeld.Where(kv => kv.Value.tick != now).Select(kv => kv.Key).ToList()) galeHeld.Remove(k);
                gale.Look(GaleRule.Force(most, ignition) > 0, now);
                if (nextA != null) BeginStrain(nextA, nextB, now);
            }
            if (strainA == null) return;
            SpanLink link = strainA.Spawned && strainB.Spawned ? strainA.LinkTo(strainB) : null;
            if (link == null || !AerialMath.SpanIsPhysicallyUp(link.state)) { strainA = strainB = null; return; }
            galeHeld.TryGetValue(SwingKey(strainA, strainB), out var on);
            switch (GaleRule.Next(now - strainSince, strainForced ? GaleRule.Full(ignition) : on.wind, ignition))
            {
                case GaleRule.Strain.Eases: strainA = strainB = null; return;
                case GaleRule.Strain.Snaps: Snap(now); return;
                default: StrainSparks(now); return;
            }
        }

        /// <summary>A span begins to strain toward its snap (the rule above, or the probe's galestrain: and the debug action).</summary>
        public void BeginStrain(CompAerialAnchor a, CompAerialAnchor b, int now, bool forced = false)
        {
            if (!AerialMath.Owns(a.thingIDNumber, b.thingIDNumber)) (a, b) = (b, a);
            strainA = a; strainB = b; strainSince = now; strainAtA = Rand.Bool; strainForced = forced;
            galeStrains++;
        }

        /// <summary>The debug menu: click a mast and one of its wires strains and snaps, whatever the wind.</summary>
        [LudeonTK.DebugAction("Gimme Some Slack", "Snap a power line (click its mast)", actionType = LudeonTK.DebugActionType.ToolMap, allowedGameStates = LudeonTK.AllowedGameStates.PlayingOnMap)]
        private static void DebugSnap()
        {
            Map map = Find.CurrentMap;
            CompAerialAnchor a = UI.MouseCell().GetThingList(map).Select(CompAerialAnchor.Of).FirstOrDefault(x => x != null && x.Kind == AerialLineKind.Power);
            CompAerialAnchor b = a?.links.FirstOrDefault(l => l.other != null && l.other.Spawned && AerialMath.SpanIsPhysicallyUp(l.state))?.other;
            string no = a == null ? "No power mast stands there." : b == null ? "No wire hangs from that mast." :
                !AerialSettings.enabled || !AerialSettings.galeBreaksWires || AerialSettings.galeBreakStrength <= 0f ? "Gales break no power lines: that switch is off in Mod Settings." : null;
            if (no != null) { Messages.Message(no, MessageTypeDefOf.RejectInput, false); return; }
            map.GetComponent<RM_MapComponent_Aerial>()?.BeginStrain(a, b, Find.TickManager.TicksGame, true);
        }

        private void Snap(int now)
        {
            CompAerialAnchor a = strainA, b = strainB;
            strainA = strainB = null;
            bool live = AnchorLive(a);
            P2 tip = StrainTip(a, b, 0);
            SpanLink la = a.LinkTo(b), lb = b.LinkTo(a);
            if (!CompAerialAnchor.Cut(a, b, strainAtA ? 0.12f : 0.88f, true)) return;
            if (la != null) la.galeTick = now;
            if (lb != null) lb.galeTick = now;
            int before = lastGaleSnap;
            lastGaleSnap = now;
            galeSnaps++;
            var at = new IntVec3((int)Math.Floor(tip.X), 0, (int)Math.Floor(tip.Z)).ClampInsideMap(map);
            var target = new TargetInfo(at, map);
            DefDatabase<SoundDef>.GetNamedSilentFail("BuildingDestroyed_Metal_Small")?.PlayOneShot(target);
            if (live)
            {
                DefDatabase<SoundDef>.GetNamedSilentFail("Zap_Loud")?.PlayOneShot(target);
                if (SparksAllowed) for (int i = 0; i < 10; i++) TipSparks.Throw(map, (float)tip.X, (float)tip.Z, Rand.Range(-1f, 1f), Rand.Range(-1f, 1f));
                if (Find.CurrentMap == map) FleckMaker.ThrowLightningGlow(new Vector3((float)tip.X, 0f, (float)tip.Z), map, 0.8f);
            }
            if (a.parent.Faction != Faction.OfPlayer && b.parent.Faction != Faction.OfPlayer) return;
            if (!GaleRule.LetterDue(gale.Since, before, now)) return;
            Find.LetterStack.ReceiveLetter("RM_GSS_Letter_GaleSnap_Label".Translate(), "RM_GSS_Letter_GaleSnap_Text".Translate(),
                LetterDefOf.NegativeEvent, new LookTargets(target));
            galeLetters++;
        }

        /// <summary>The insulator tip that is giving way: wire <paramref name="wire"/>'s end on the pole the span goes at.</summary>
        private P2 StrainTip(CompAerialAnchor a, CompAerialAnchor b, int wire)
        {
            CompAerialAnchor at = strainAtA ? a : b;
            List<P2> tips = at.InsulatorTips();
            return tips.Count == 0 ? new P2(at.AttachPoint.x, at.AttachPoint.z) : tips[wire % tips.Count];
        }

        private void StrainSparks(int now)
        {
            int age = now - strainSince;
            if (Find.CurrentMap != map || !SparksAllowed || !AnchorLive(strainA)) return;
            // now and then at first, a steady spit at the end
            int period = Mathf.Max(4, Mathf.RoundToInt((float)(26 - 18 * GaleRule.Shown(age)) / Mathf.Max(0.2f, GimmeSomeSlackSettings.sparkIntensity)));
            if (age % period != 0) return;
            P2 tip = StrainTip(strainA, strainB, age / period / 3);
            for (int i = 0; i < 1 + Mathf.RoundToInt(3f * (float)GaleRule.Shown(age)); i++) TipSparks.Throw(map, (float)tip.X, (float)tip.Z, Rand.Range(-0.6f, 0.6f), -1f);
            if (age / period % 4 == 1)
            {
                FleckMaker.ThrowLightningGlow(new Vector3((float)tip.X, 0f, (float)tip.Z), map, 0.35f);
                DefDatabase<SoundDef>.GetNamedSilentFail("Zap_Quiet")?.PlayOneShot(new TargetInfo(new IntVec3((int)Math.Floor(tip.X), 0, (int)Math.Floor(tip.Z)).ClampInsideMap(map), map));
            }
        }
        // ---- end of the gale

        // ------------------------------------------------------------------ drawing
        public override void MapComponentUpdate()
        {
            AerialProbe.Service(map, this);
            lastSpanDraws = lastSwayDraws = lastTopDraws = lastGlowDraws = lastDropDraws = 0;
            if (!AerialLineProfiles.AnyKindOn || Find.CurrentMap != map || RimWorld.Planet.WorldRendererUtility.WorldSelected) return;
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(3);
            float wind = map.windManager.WindSpeed;
            bool sway = WireSway.Active(map, out lastSwayReason);
            bool ignitionWindOn = IgnitionBridge.WindAvailable && AerialSettings.sway != WireSwayMode.Off &&
                AerialMath.WireSwayPrefAllows((int)AerialSettings.sway, Prefs.PlantWindSway) && AerialSettings.swayStrength > 0.001f;
            lastIgnitionWindAvailable = IgnitionBridge.WindAvailable;
            lastSpanLean = 0;
            // the sway clock (game seconds, a double: a float of TicksGame / 60 loses whole ticks on a long game)
            swayClock = AerialMath.AdvanceSwayClock(swayClock, Time.deltaTime, Find.TickManager.TickRateMultiplier, Find.TickManager.TicksGame / 60.0);
            int tick = Find.TickManager.TicksGame;
            float spanY = SpanAltitude;
            foreach (CompAerialAnchor a in Anchors)
            {
                if (!AerialLineProfiles.KindOn(a.Kind)) continue;   // each kind's own switch: the power master hides wires only
                Material top = AerialMaterials.Top(AerialMaterials.TopPathFor(a));
                if (top != null && view.Contains(a.Position))
                {
                    var pos = new Vector3(a.Position.x + 0.5f, TopAltitude, a.Position.z + 0.5f + AerialMaterials.TopOffsetZ(a));
                    Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(pos, Quaternion.identity, new Vector3(top.mainTexture != null ? top.mainTexture.width / 128f : 1f, 1f, 1f)), top, 0);
                    lastTopDraws++;
                }
                foreach (SpanLink l in a.links)
                {
                    if (l.other == null || !l.other.Spawned || !AerialMath.Owns(a.thingIDNumber, l.other.thingIDNumber)) continue;
                    if (l.state == SpanState.Planned)
                    {
                        SpanMesh pm = MeshFor(a, l.other, spanY);
                        if (pm == null || !pm.rect.Overlaps(view)) continue;
                        pm.Rest();
                        Graphics.DrawMesh(pm.mesh, Matrix4x4.identity, AerialMaterials.PlannedSpan ?? pm.mat, 0);
                        lastSpanDraws++;
                        continue;
                    }
                    if (!AerialMath.SpanIsPhysicallyUp(l.state)) continue;
                    SpanMesh m = MeshFor(a, l.other, spanY);
                    if (m == null || !m.rect.Overlaps(view)) continue;
                    bool swung = SwingOf(a, l.other, out BlastSwing bs, out int age);
                    if (!AerialKinds.Sways(a.Kind)) m.Rest();   // phase 4: a pipe span is rigid, it never sways
                    else
                    {
                        float blastAmp = 0.12f * Mathf.Max(AerialSettings.swayStrength, 0.25f), strength = AerialSettings.swayStrength;
                        double speed = 0, cross = 0;
                        WireSwayLook look = AerialSettings.swayLook;
                        if (ReviewStation(m, out WireSwayLook stLook, out float stWind))
                        {
                            look = stLook; speed = stWind; strength = Mathf.Max(strength, 0.25f);
                            cross = AerialMath.VanillaCross(m.Dir.X, m.Dir.Z, speed);
                        }
                        else if (ignitionWindOn && m.ReadIgnitionWind(map, tick, swayClock))
                        {
                            lastIgnitionWindVx = m.wind.RawVx;
                            lastIgnitionWindVz = m.wind.RawVz;
                            lastIgnitionWindCalm = m.wind.RawCalm;
                            AerialMath.SpanWind w = m.wind.Span;
                            speed = w.Calm ? 0 : Math.Sqrt(w.Vx * w.Vx + w.Vz * w.Vz);
                            cross = w.Calm ? 0 : AerialMath.CrossSpanWind(m.Dir.X, m.Dir.Z, w.Vx, w.Vz);
                        }
                        else if (sway)
                        {
                            speed = wind;
                            cross = AerialMath.VanillaCross(m.Dir.X, m.Dir.Z, speed);
                        }
                        if ((speed <= 0 || strength <= 0.001f) && !swung) m.Rest();
                        else
                        {
                            m.Sway(look, swayClock, speed, cross, strength, GaleStrain(a, l.other, tick), swung ? age : -1, bs.kick, bs.side, blastAmp);
                            lastSwayDraws++;
                        }
                        lastSpanLean = m.LastLean;
                    }
                    Graphics.DrawMesh(m.mesh, Matrix4x4.identity, m.mat, 0);
                    lastSpanDraws++;
                }
                // B11/B21: a cut / orphaned wire is ONE cable from the insulator down to the break on the ground, split
                // into hanging (OverheadQueue at SpanAltitude > TopAltitude, so it draws cleanly on top of the insulator)
                // and grounded (GroundSpan at StrandQueue / groundY, so it draws cleanly under pole footplates and buildings).
                AerialMaterials.LookMats own = a.fallen.Count > 0 ? AerialMaterials.AnchorMats(a) : null;
                if (own?.Span != null)
                {
                    Material groundMat = own.GroundSpan ?? own.Span;
                    var viewBounds = new Bounds(view.CenterVector3, new Vector3(view.Width, 100f, view.Height));
                    foreach (FallenCord f in a.fallen)
                    {
                        var pair = WireMeshes(a, f, spanY);
                        bool drew = false;
                        if (pair.hang != null && pair.hang.bounds.Intersects(viewBounds))
                        {
                            Graphics.DrawMesh(pair.hang, Matrix4x4.identity, own.Span, 0);
                            drew = true;
                        }
                        if (pair.ground != null && pair.ground.bounds.Intersects(viewBounds))
                        {
                            Graphics.DrawMesh(pair.ground, Matrix4x4.identity, groundMat, 0);
                            drew = true;
                        }
                        if (drew) lastDropDraws++;
                    }
                }
            }
            if (!AerialSettings.enabled) return;   // drops, clamps and live-end glow are power-only
            DrawLocalDrops(view);
            DrawTaps(view);
            DrawFallenTails(view);
            DrawFallenGlow();
            DrawShockFloorState(view);
        }

        // ------------------------------------------------------------------ local drops (owner round 2, 2026-10-04)
        public int lastLocalDrops;
        private readonly Dictionary<long, KeyValuePair<int, Mesh[]>> dropMeshes = new Dictionary<long, KeyValuePair<int, Mesh[]>>();
        private readonly HashSet<long> dropUsed = new HashSet<long>();

        /// <summary>The things that hang off this pole locally: the devices vanilla wired to it (connectChildren) and the
        /// transmitters standing cardinally beside it (a battery: joined by adjacency, drawn by nothing until round 2).
        /// Our invisible conduit is the cord graph's; other anchors are spans.</summary>
        public static List<Thing> LocalConnections(CompAerialAnchor a)
        {
            var r = new List<Thing>();
            LocalConnections(a, r);
            return r;
        }

        /// <summary>As <see cref="LocalConnections(CompAerialAnchor)"/> but fills a caller-owned list (cleared first): the
        /// per-frame drop drawing reuses one.</summary>
        public static void LocalConnections(CompAerialAnchor a, List<Thing> r)
        {
            r.Clear();
            if (!AerialKinds.CarriesPower(a.Kind)) return;   // phase 4: a pipe pole hangs no drop wires to the devices beside it
            CompPower pc = a.PowerComp;
            if (pc?.connectChildren != null)
                foreach (CompPower c in pc.connectChildren)
                    if (c?.parent != null && c.parent.Spawned && !r.Contains(c.parent)) r.Add(c.parent);
            if (!a.Spawned) return;
            foreach (IntVec3 adj in GenAdj.CellsAdjacentCardinal(a.parent))
            {
                if (!adj.InBounds(a.Map)) continue;
                foreach (Thing t in adj.GetThingList(a.Map))
                {
                    if (!(t is Building b) || r.Contains(t) || CompAerialAnchor.Of(t) != null) continue;
                    if (t.def.building != null && t.def.building.isPowerConduit) continue;
                    CompPower p = b.PowerComp;
                    if (p == null || !p.Props.transmitsPower) continue;
                    r.Add(t);
                }
            }
        }

        private readonly List<Thing> devsScratch = new List<Thing>();

        /// <summary>Each local connection is a cord on the ground from under the pole's foot to the device's centroid (owner, sitting
        /// 2026-11-08 12:20 PM: "Items should connect to the bottom of a power pole (beneath its base), not run a line up to the top of the
        /// power pole"; it used to hang from a crossarm terminal). It lies at floor-cord altitude, so it goes in under the pole's art and
        /// under the device's.</summary>
        private void DrawLocalDrops(CellRect view)
        {
            lastLocalDrops = 0;
            if (!AerialSettings.enabled || AerialMaterials.Span == null) return;
            dropUsed.Clear();
            CellRect near = view.ExpandedBy(6);
            List<Thing> devs = devsScratch;
            foreach (CompAerialAnchor a in Anchors)
            {
                if (!near.Contains(a.Position)) continue;
                LocalConnections(a, devs);
                if (devs.Count == 0) continue;
                AerialMaterials.LookMats lm = AerialMaterials.For(AerialMaterials.LookOf(a));
                if (lm.Span == null) continue;
                Vector3 bp = a.BasePoint;
                var foot = new P2(bp.x, bp.z);
                foreach (Thing d in devs)
                {
                    long key = ((long)a.thingIDNumber << 32) ^ (uint)d.thingIDNumber;
                    dropUsed.Add(key);
                    Vector3 c = DeviceHome(d, a.Position);
                    int sig = Gen.HashCombineInt(Gen.HashCombineInt(c.GetHashCode(), foot.X.GetHashCode() ^ foot.Z.GetHashCode()),
                                                 Gen.HashCombineInt(Mathf.RoundToInt(lm.Width * lm.DrawScale * 1000f), d.Rotation.AsInt));
                    // it lies on open floor: a wall built across it re-lays it (under the wall, when nothing clears)
                    sig = Gen.HashCombineInt(sig, (int)DropGroundSig(a.Position, c));
                    if (!dropMeshes.TryGetValue(key, out var kv) || kv.Key != sig)
                    {
                        if (kv.Value != null) foreach (Mesh old in kv.Value) if (old != null) UnityEngine.Object.Destroy(old);
                        kv = new KeyValuePair<int, Mesh[]>(sig, DropMeshes(d, a, new P2(c.x, c.z), foot, lm.Width, lm.DrawScale));
                        dropMeshes[key] = kv;
                    }
                    Material dropMat = lm.GroundSpan ?? lm.Span;
                    foreach (Mesh m in kv.Value)
                        if (m != null) Graphics.DrawMesh(m, Matrix4x4.identity, dropMat, 0);
                    lastLocalDrops++;
                }
            }
            if (dropMeshes.Count > dropUsed.Count * 2 + 32)
                foreach (long k in dropMeshes.Keys.Where(k => !dropUsed.Contains(k)).ToList())
                {
                    foreach (Mesh old in dropMeshes[k].Value) if (old != null) UnityEngine.Object.Destroy(old);
                    dropMeshes.Remove(k);
                }
        }

        /// <summary>Where a device's drop starts: its centroid, or (round 4, owner 2026-10-04 station 19: cords to wall devices
        /// "should just go up to and beneath the wall that contains the device") the centre of the wall a wall-mounted device
        /// hangs on, beneath that wall.</summary>
        public static Vector3 DeviceHome(Thing d)
        {
            if (d.def.building != null && d.def.building.isAttachment && d.Spawned)
            {
                Thing wall = GenConstruct.GetWallAttachedTo(d);
                if (wall != null) return wall.Position.ToVector3Shifted();
            }
            return d.TrueCenter();
        }

        /// <summary>For a multi-cell non-attachment building right beside a pole (e.g. a 1x2 Battery beside an AerialMast),
        /// anchor its ground drop at the cell nearest the pole instead of TrueCenter() so the cord never shifts half a cell
        /// north behind the pole's shaft.</summary>
        public static Vector3 DeviceHome(Thing d, IntVec3 anchorPos)
        {
            if (d.def.building != null && d.def.building.isAttachment && d.Spawned)
                return DeviceHome(d);
            CellRect r = d.OccupiedRect();
            if (r.Area > 1)
            {
                IntVec3 best = d.Position;
                int bestDist = int.MaxValue;
                foreach (IntVec3 c in r)
                {
                    int d2 = (c.x - anchorPos.x) * (c.x - anchorPos.x) + (c.z - anchorPos.z) * (c.z - anchorPos.z);
                    if (d2 < bestDist) { bestDist = d2; best = c; }
                }
                if (bestDist <= 2) return best.ToVector3Shifted();
            }
            Vector3 home = d.TrueCenter();
            // a one-cell floor building whose art stands on a base (a standing lamp): the drop ends under the middle of that
            // base, as its floor cord does (Core/ArtFoot.cs). At the centre it ended on the lamp's stem (his sitting of
            // 2026-12-14, 11:18 PM PST: "Power cord goes RIGHT into a lamp midsection rather than underneath its base as intended")
            if (r.Area == 1 && CompAerialAnchor.Of(d) == null)
                home.z += (float)ArtFoot.DropEndDz(ArtFootRegistry.For(d));
            return home;
        }

        /// <summary>A walkability signature of the ground a drop from the mast at <paramref name="home"/> to <paramref name="dev"/> can lie on.</summary>
        private ulong DropGroundSig(IntVec3 home, Vector3 dev)
        {
            PathGrid pg = map.pathing.Normal.pathGrid;
            int x0 = Math.Min(home.x, (int)dev.x) - 2, x1 = Math.Max(home.x, (int)dev.x) + 2, z0 = Math.Min(home.z, (int)dev.z) - 2, z1 = Math.Max(home.z, (int)dev.z) + 2;
            ulong h = 1469598103934665603UL;
            for (int z = z0; z <= z1; z++)
                for (int x = x0; x <= x1; x++)
                {
                    var q = new IntVec3(x, 0, z);
                    h = (h ^ (ulong)(!q.InBounds(map) ? 3 : pg.WalkableFast(q) ? 1 : 2)) * 1099511628211UL;
                }
            return h ^ (h >> 32);
        }

        /// <summary>The drop's mesh: <see cref="AerialMath.LayFootDrop"/>'s too-long cord from the anchor's foot, lying on the ground under
        /// pawns and buildings like any floor cord, so it goes in under the pole's art and the device's.</summary>
        private static Mesh[] DropMeshes(Thing d, CompAerialAnchor a, P2 from, P2 foot, float width, float drawScale = 1f)
        {
            Func<int, int, bool> walk = (x, z) => true;
            Map map = a.parent.Map;
            if (map != null)
            {
                PathGrid pg = map.pathing.Normal.pathGrid;
                IntVec3 home = a.Position;
                CellRect dr = d.OccupiedRect();
                Thing wall = d.def.building != null && d.def.building.isAttachment && d.Spawned ? GenConstruct.GetWallAttachedTo(d) : null;
                IntVec3 wallAt = wall?.Position ?? IntVec3.Invalid;
                walk = (x, z) =>
                {
                    var q = new IntVec3(x, 0, z);
                    if (!q.InBounds(map)) return false;
                    return q == home || q == wallAt || dr.Contains(q) || pg.WalkableFast(q);
                };
            }
            P2? exitDir = null;
            if (d is Building_PowerSwitch && d.Spawned)
            {
                int dx = a.Position.x - d.Position.x, dz = a.Position.z - d.Position.z;
                if (Math.Abs(dx) + Math.Abs(dz) == 1) exitDir = new P2(dx, dz);
            }
            FallenLay lay = AerialMath.LayFootDrop(foot, from, d.thingIDNumber, walk, exitDir);
            float groundY = AltitudeLayer.Conduits.AltitudeFor() + 0.004f;   // the fallen wire's ground altitude: under pawns, like any floor cord
            return new[] { Ribbon(lay.Pts, groundY, "RM_AerialDropGround", width, drawScale) };
        }

        private static Mesh Ribbon(List<P2> pts, float y, string name, float width, float drawScale = 1f)
        {
            if (pts.Count < 2) return null;
            var verts = new List<Vector3>(); var uvs = new List<Vector2>(); var tris = new List<int>();
            float w = width, hw = width * drawScale;   // the texture tiles by the core width; the ribbon holds the softened edges
            double u = 0;
            for (int i = 0; i < pts.Count; i++)
            {
                P2 prev = i > 0 ? pts[i - 1] : pts[i], next = i < pts.Count - 1 ? pts[i + 1] : pts[i];
                double tx = next.X - prev.X, tz = next.Z - prev.Z, tl = Math.Sqrt(tx * tx + tz * tz);
                if (tl < 1e-9) { tx = 0; tz = 1; tl = 1; }
                double nx = -tz / tl * hw / 2, nz = tx / tl * hw / 2;
                if (i > 0) u += P2.Dist(pts[i - 1], pts[i]) / (w * 4);
                verts.Add(new Vector3((float)(pts[i].X + nx), y, (float)(pts[i].Z + nz)));
                verts.Add(new Vector3((float)(pts[i].X - nx), y, (float)(pts[i].Z - nz)));
                uvs.Add(new Vector2((float)u, 1f)); uvs.Add(new Vector2((float)u, 0f));
                if (i == 0) continue;
                int q = 2 * (i - 1);
                tris.Add(q); tris.Add(q + 2); tris.Add(q + 3);
                tris.Add(q); tris.Add(q + 3); tris.Add(q + 1);
            }
            var m = new Mesh { name = name };
            m.SetVertices(verts); m.SetUVs(0, uvs); m.SetTriangles(tris, 0); m.RecalculateBounds();
            return m;
        }

        public static float SpanAltitude => AltitudeLayer.PawnState.AltitudeFor(RimMandrake.Shared.Slack.DrawOrder.SpanInc);
        public static float TopAltitude => AltitudeLayer.PawnState.AltitudeFor(RimMandrake.Shared.Slack.DrawOrder.TopInc);

        // Round 5 (owner 2026-10-04: "Make the lamps on the lamp masts like ordinary lights, not frozen bright sparkles. Make
        // them the same as the wall lights normally used."): no lit-head sprite. Like vanilla WallLamp / StandingLamp the mast
        // is its look's art plus a CompGlower, and the light is the glow grid's alone.

        private static Material shockFloorDimMat;
        private static ThingDef shockFloorDefCached;
        private static bool shockFloorDefLooked;

        /// <summary>Per-frame live/dead shock-floor visual state (works while paused): live cells draw pulsing electric
        /// spark glints; dead or switched-off cells draw a dark unpowered shade so the safe strip reads clearly darker.</summary>
        private void DrawShockFloorState(CellRect view)
        {
            if (!shockFloorDefLooked)
            {
                shockFloorDefCached = DefDatabase<ThingDef>.GetNamedSilentFail(ShockFloorRule.DefName);
                shockFloorDefLooked = true;
            }
            if (shockFloorDefCached == null) return;
            List<Thing> floors = map.listerThings.ThingsOfDef(shockFloorDefCached);
            if (floors == null || floors.Count == 0) return;
            if (shockFloorDimMat == null)
                shockFloorDimMat = MaterialPool.MatFrom(new MaterialRequest(BaseContent.WhiteTex, ShaderDatabase.Transparent,
                    new Color(0.03f, 0.03f, 0.05f, ShockFloorRule.DeadOverlayAlpha)) { renderQueue = CordMaterials.StrandQueue + 1 });
            bool canSpark = SparksAllowed && AerialMaterials.Glow != null
                && ShockFloorRule.SparksNow(AerialSettings.shockOn, AerialSettings.shockFloorsEnabled, true);
            float t = Time.realtimeSinceStartup;
            float yDim = AltitudeLayer.Conduits.AltitudeFor() + Altitudes.AltInc * 0.5f;
            float yGlow = AltitudeLayer.MoteLow.AltitudeFor();
            for (int i = 0; i < floors.Count; i++)
            {
                Thing f = floors[i];
                if (f == null || !f.Spawned) continue;
                IntVec3 c = f.Position;
                if (!view.Contains(c) || map.fogGrid.IsFogged(c)) continue;
                int idx = map.cellIndices.CellToIndex(c);
                bool live = canSpark && shockFloorCells.ContainsKey(idx);
                if (live)
                {
                    var offs = ShockFloorRule.LiveGlintOffsets(c.x, c.z);
                    for (int g = 0; g < offs.Length; g++)
                    {
                        float k = Mathf.PerlinNoise(t * 7f + g * 1.9f, ((idx + g * 53) & 0xff) * 0.29f);
                        float size = (0.20f + 0.22f * k * k) * Mathf.Min(1.5f, GimmeSomeSlackSettings.sparkIntensity);
                        Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(c.x + 0.5f + offs[g].dx, yGlow, c.z + 0.5f + offs[g].dz),
                            Quaternion.identity, new Vector3(size, 1f, size)), AerialMaterials.Glow, 0);
                    }
                }
                else
                {
                    Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3(c.x + 0.5f, yDim, c.z + 0.5f),
                        Quaternion.identity, Vector3.one), shockFloorDimMat, 0);
                }
            }
        }

        private void DrawFallenGlow()
        {
            if (!SparksAllowed || AerialMaterials.Glow == null) return;
            float t = Time.realtimeSinceStartup;
            float y = AltitudeLayer.MoteLow.AltitudeFor();
            int n = 0;
            foreach (CompAerialAnchor a in Anchors)
            {
                if (a.fallen.Count == 0 || !(FallenLiveCached(a) ?? false)) continue;
                foreach (FallenCord f in a.fallen)
                {
                    if (++n > MaxSparkingEnds) return;
                    List<FallenLay> ls = Lays(a, f);
                    for (int w = 0; w < ls.Count; w++)
                    {
                        FallenLay l = ls[w];
                        float k = Mathf.PerlinNoise(t * 9f, ((f.seed + w * 37) & 0xff) * 0.37f);
                        float pop = Mathf.Repeat(t * 0.8f + ((f.seed + w * 37) & 0xff) * 0.0173f, 1f);
                        float size = (0.30f + 0.32f * k * k + (pop < 0.09f ? 0.45f * (1f - pop / 0.09f) : 0f)) * Mathf.Min(1.5f, GimmeSomeSlackSettings.sparkIntensity);
                        Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(new Vector3((float)l.TipNow.X, y, (float)l.TipNow.Z), Quaternion.identity, new Vector3(size, 1f, size)), AerialMaterials.Glow, 0);
                        lastGlowDraws++;
                    }
                }
            }
        }

        /// <summary>Do this anchor's fallen wires writhe? Live, and the Cables tab's whip setting on: the same rule as a floor cord's live end.</summary>
        public bool FallenWrithes(CompAerialAnchor a) =>
            GimmeSomeSlackSettings.whip && GimmeSomeSlackSettings.breakReadout && (FallenLiveCached(a) ?? false);

        private readonly Dictionary<FallenCord, Mesh> tailMeshes = new Dictionary<FallenCord, Mesh>();
        private readonly Dictionary<FallenLay, CordMotion.WhipCursor> tailCursors = new Dictionary<FallenLay, CordMotion.WhipCursor>();
        private readonly List<V2> tailLaid = new List<V2>(), tailBent = new List<V2>();
        private readonly List<Vector3> tailV = new List<Vector3>();
        private readonly List<Vector2> tailU = new List<Vector2>();
        private readonly List<int> tailT = new List<int>();

        private Func<int, int, bool> tailOpen;
        private Func<int, int, bool> TailOpen => tailOpen ?? (tailOpen = (x, z) =>
        {
            var c = new IntVec3(x, 0, z);
            return c.InBounds(map) && map.pathing.Normal.pathGrid.WalkableFast(c);
        });

        /// <summary>The writhing end of every live fallen wire, drawn per frame like a floor cord's whip tail (<see cref="WireMesh"/> stops where it starts), with its
        /// frayed end on it. The spark and glow read TipNow (owner 2026-11-07: "the spark of the cut powerline should follow the writhing edge of the cable").</summary>
        private void DrawFallenTails(CellRect view)
        {
            float now = Time.realtimeSinceStartup;
            float y = AltitudeLayer.Conduits.AltitudeFor() + 0.004f;
            bool still = SectionLayer_RM_MessyCords.FarNow;
            int n = 0;
            foreach (CompAerialAnchor a in Anchors)
            {
                if (a.fallen.Count == 0 || !FallenWrithes(a)) continue;
                AerialMaterials.LookMats lm = AerialMaterials.AnchorMats(a);
                float fw = AerialMath.FallenWidth(lm.Width);   // the fallen wire's width, the same as WireMeshes draws its laid part
                foreach (FallenCord f in a.fallen)
                {
                    tailV.Clear(); tailU.Clear(); tailT.Clear();
                    bool animate = !still && ++n <= MaxSparkingEnds;
                    bool seen = false;
                    foreach (FallenLay l in Lays(a, f))
                    {
                        int cnt = AerialMath.WireTailCount(l, CordMotion.WireWhipLen);
                        if (cnt == 0) continue;
                        tailLaid.Clear();
                        for (int i = l.Pts.Count - cnt; i < l.Pts.Count; i++) tailLaid.Add(new V2(l.Pts[i].X, l.Pts[i].Z));
                        List<V2> bent = tailLaid;
                        if (animate)
                        {
                            tailCursors.TryGetValue(l, out CordMotion.WhipCursor cur);
                            CordMotion.WhipRoom(tailLaid, CordMotion.WireWhipAmp, TailOpen, out double roomPos, out double roomNeg);
                            CordMotion.WhipInto(tailLaid, now, unchecked((ulong)(long)(f.seed * 2654435761L + l.Pts.Count)), CordMotion.WireWhipAmp, tailBent, ref cur, roomPos, roomNeg);
                            tailCursors[l] = cur;
                            bent = tailBent;
                        }
                        V2 tip = bent[bent.Count - 1], way = (tip - bent[Math.Max(0, bent.Count - 2)]).Norm();
                        l.TipNow = new P2(tip.X, tip.Z);
                        l.OutNow = new P2(way.X, way.Z);
                        if (!view.Contains(new IntVec3((int)tip.X, 0, (int)tip.Z))) continue;
                        seen = true;
                        var uList = new List<double>(bent.Count);
                        double uAcc = 0;
                        for (int i = 0; i < bent.Count; i++)
                        {
                            if (i > 0) uAcc += V2.Dist(bent[i - 1], bent[i]) / (fw * 4.0);
                            uList.Add(uAcc);
                        }
                        var stations = new List<UvRun.Station>(bent.Count + 4);
                        UvRun.Stations(uList, stations);
                        for (int si = 0; si < stations.Count; si++)
                        {
                            UvRun.Station st = stations[si];
                            int i1 = st.I, i0 = i1 > 0 ? i1 - 1 : 0;
                            double px = bent[i0].X + (bent[i1].X - bent[i0].X) * st.T;
                            double pz = bent[i0].Z + (bent[i1].Z - bent[i0].Z) * st.T;
                            V2 p0 = bent[Math.Max(0, i0 - 1)], p1 = bent[Math.Min(bent.Count - 1, i1 + 1)];
                            V2 d = (p1 - p0).Norm();
                            float w = fw * lm.DrawScale / 2f;
                            int vIdx = tailV.Count;
                            tailV.Add(new Vector3((float)px - (float)d.Z * w, y, (float)pz + (float)d.X * w));
                            tailV.Add(new Vector3((float)px + (float)d.Z * w, y, (float)pz - (float)d.X * w));
                            tailU.Add(new Vector2((float)st.U, 1f)); tailU.Add(new Vector2((float)st.U, 0f));
                            if (!st.Opens && si > 0)
                            {
                                int q = vIdx - 2;
                                tailT.Add(q); tailT.Add(q + 2); tailT.Add(q + 3);
                                tailT.Add(q); tailT.Add(q + 3); tailT.Add(q + 1);
                            }
                        }
                        float ang = (float)Math.Atan2(way.Z, way.X) * Mathf.Rad2Deg;
                        // the cut end's frayed tip in the look's own cable family, its band no wider than the wire (look of 2026-12-15: "an
                        // orange blob about twice as wide as the thin black wire")
                        float sz = (float)AerialMath.FrayTipHeight(fw, lm.Look);
                        float sx = (float)(sz * (1.0 - CordBuilder.FrayU0));
                        double fwd = sx * 0.5 - CordBuilder.FrayOverlap * sz / CordBuilder.FrayScale;
                        var frayPos = new Vector3((float)(tip.X + way.X * fwd), y + 0.002f, (float)(tip.Z + way.Z * fwd));
                        Material fray = lm.Fray ?? AerialMaterials.FrayLive;
                        if (fray != null) Graphics.DrawMesh(FrayCropMesh(), Matrix4x4.TRS(frayPos, Quaternion.Euler(0f, -ang, 0f), new Vector3(sx, 1f, sz)), fray, 0);
                    }
                    if (!seen || lm.Span == null) continue;
                    if (!tailMeshes.TryGetValue(f, out Mesh m) || m == null) tailMeshes[f] = m = new Mesh { name = "RM_AerialFallenTail" };
                    m.Clear();
                    m.SetVertices(tailV); m.SetUVs(0, tailU); m.SetTriangles(tailT, 0); m.RecalculateBounds();
                    Graphics.DrawMesh(m, Matrix4x4.identity, lm.GroundSpan ?? lm.Span, 0);
                }
            }
        }

        private Mesh frayCropMesh;

        private Mesh FrayCropMesh()
        {
            if (frayCropMesh != null) return frayCropMesh;
            float u0 = (float)CordBuilder.FrayU0;
            frayCropMesh = new Mesh
            {
                name = "RM_AerialFrayCropQuad",
                vertices = new[] { new Vector3(-0.5f, 0f, -0.5f), new Vector3(-0.5f, 0f, 0.5f), new Vector3(0.5f, 0f, 0.5f), new Vector3(0.5f, 0f, -0.5f) },
                uv = new[] { new Vector2(u0, 0f), new Vector2(u0, 1f), new Vector2(1f, 1f), new Vector2(1f, 0f) },
                triangles = new[] { 0, 1, 2, 0, 2, 3 }
            };
            frayCropMesh.RecalculateBounds();
            return frayCropMesh;
        }

        public int SpanMeshCount => meshes.Count;

        private readonly Dictionary<FallenCord, KeyValuePair<int, (Mesh hang, Mesh ground)>> drops =
            new Dictionary<FallenCord, KeyValuePair<int, (Mesh hang, Mesh ground)>>();

        /// <summary>Back-compat single-mesh accessor (returns hanging mesh or ground mesh).</summary>
        public Mesh WireMesh(CompAerialAnchor a, FallenCord f, float y)
        {
            var pair = WireMeshes(a, f, y);
            return pair.hang ?? pair.ground;
        }

        /// <summary>The fallen wire split into hanging (SpanAltitude, OverheadQueue: sorts strictly above TopAltitude so
        /// the wire leaves the insulator cap cleanly) and grounded (groundY, StrandQueue: sorts under pole footplates and
        /// buildings like any floor cord).</summary>
        public (Mesh hang, Mesh ground) WireMeshes(CompAerialAnchor a, FallenCord f, float y)
        {
            float w = AerialMath.FallenWidth(AerialMaterials.AnchorMats(a).Width);   // thinner than its span (walk 2026-12-15: "too stiff and thick")
            int sig = Gen.HashCombineInt(a.Position.GetHashCode(), Mathf.RoundToInt(w * AerialMaterials.AnchorMats(a).DrawScale * 1000f));
            sig = Gen.HashCombineInt(sig, Mathf.RoundToInt(AerialMaterials.AttachZ(a) * 1000f));
            bool writhes = FallenWrithes(a);
            sig = Gen.HashCombineInt(sig, writhes ? 1 : 0);
            if (drops.TryGetValue(f, out var kv) && kv.Key == sig) return kv.Value;
            var hVerts = new List<Vector3>(); var hUvs = new List<Vector2>(); var hTris = new List<int>();
            var gVerts = new List<Vector3>(); var gUvs = new List<Vector2>(); var gTris = new List<int>();
            float groundY = AltitudeLayer.Conduits.AltitudeFor() + 0.004f;
            foreach (FallenLay lay in Lays(a, f))
            {
                List<P2> pts = lay.Pts;
                if (pts.Count < 2) continue;
                int tail = writhes ? AerialMath.WireTailCount(lay, CordMotion.WireWhipLen) : 0;
                if (tail > 0) pts = pts.GetRange(0, pts.Count - tail + 1);
                lay.TipNow = lay.Tip;
                // the hang and its bend draw over the pole, and so does the wire while it still lies on the pole's foot: the bend onto the
                // ground shows (walk 2026-12-15); from where it leaves the foot it draws at ground level, under buildings
                int split = AerialMath.FallenHangSplit(lay, pts, new P2(a.BasePoint.x, a.BasePoint.z), AerialMaterials.MastBodyFor(a), w);
                if (split >= 1)
                    AppendFallenRibbon(pts, 0, split, y, w, true, hVerts, hUvs, hTris, AerialMaterials.AnchorMats(a).DrawScale);
                if (split < pts.Count - 1)
                    AppendFallenRibbon(pts, split, pts.Count - 1, groundY, w, false, gVerts, gUvs, gTris, AerialMaterials.AnchorMats(a).DrawScale);
            }
            Mesh mh = null, mg = null;
            if (hVerts.Count > 0)
            {
                mh = new Mesh { name = "RM_AerialFallenHang" };
                mh.SetVertices(hVerts); mh.SetUVs(0, hUvs); mh.SetTriangles(hTris, 0); mh.RecalculateBounds();
            }
            if (gVerts.Count > 0)
            {
                mg = new Mesh { name = "RM_AerialFallenGround" };
                mg.SetVertices(gVerts); mg.SetUVs(0, gUvs); mg.SetTriangles(gTris, 0); mg.RecalculateBounds();
            }
            if (drops.TryGetValue(f, out var old))
            {
                if (old.Value.hang != null) UnityEngine.Object.Destroy(old.Value.hang);
                if (old.Value.ground != null) UnityEngine.Object.Destroy(old.Value.ground);
            }
            var res = (mh, mg);
            drops[f] = new KeyValuePair<int, (Mesh hang, Mesh ground)>(sig, res);
            return res;
        }

        private static void AppendFallenRibbon(List<P2> pts, int from, int to, float vy, float w, bool taperStart,
                                               List<Vector3> verts, List<Vector2> uvs, List<int> tris, float drawScale = 1f)
        {
            int count = to - from + 1;
            if (count < 2) return;
            var uList = new List<double>(count);
            var arc = new double[count];
            double u = 0;
            for (int k = 0; k < count; k++)
            {
                if (k > 0)
                {
                    double step = P2.Dist(pts[from + k - 1], pts[from + k]);
                    arc[k] = arc[k - 1] + step;
                    u += step / (w * 4.0);
                }
                uList.Add(u);
            }
            var stations = new List<UvRun.Station>(count + 4);
            UvRun.Stations(uList, stations);
            for (int si = 0; si < stations.Count; si++)
            {
                UvRun.Station st = stations[si];
                int k1 = st.I, k0 = k1 > 0 ? k1 - 1 : 0;
                int g0 = from + k0, g1 = from + k1;
                double px = pts[g0].X + (pts[g1].X - pts[g0].X) * st.T;
                double pz = pts[g0].Z + (pts[g1].Z - pts[g0].Z) * st.T;
                P2 prev = g0 > 0 ? pts[g0 - 1] : pts[g0], next = g1 < pts.Count - 1 ? pts[g1 + 1] : pts[g1];
                double tx = next.X - prev.X, tz = next.Z - prev.Z, tl = Math.Sqrt(tx * tx + tz * tz);
                if (tl < 1e-9) { tx = 0; tz = -1; tl = 1; }
                double distFromStart = arc[k0] + (arc[k1] - arc[k0]) * st.T;
                double hw = (taperStart ? AerialMath.SpanHalfWidth(w, distFromStart) : w * 0.5) * drawScale;
                double nx = -tz / tl * hw, nz = tx / tl * hw;
                int vIdx = verts.Count;
                verts.Add(new Vector3((float)(px + nx), vy, (float)(pz + nz)));
                verts.Add(new Vector3((float)(px - nx), vy, (float)(pz - nz)));
                uvs.Add(new Vector2((float)st.U, 1f)); uvs.Add(new Vector2((float)st.U, 0f));
                if (!st.Opens && si > 0)
                {
                    int q = vIdx - 2;
                    tris.Add(q); tris.Add(q + 2); tris.Add(q + 3);
                    tris.Add(q); tris.Add(q + 3); tris.Add(q + 1);
                }
            }
        }

        /// <summary>State read (AerialProbe "styles"): the span mesh as drawn now, built if missing.</summary>
        public SpanMesh SpanMeshFor(CompAerialAnchor a, CompAerialAnchor b) => MeshFor(a, b, SpanAltitude);

        private SpanMesh MeshFor(CompAerialAnchor a, CompAerialAnchor b, float y)
        {
            long key = ((long)a.thingIDNumber << 32) ^ (uint)b.thingIDNumber;
            int sig = Gen.HashCombineInt(a.Position.GetHashCode(), b.Position.GetHashCode());
            sig = Gen.HashCombineInt(sig, Mathf.RoundToInt(AerialLineProfiles.SagFor(a.Kind) * 1000f) * 7 + AerialSettings.maxStrands);
            sig = Gen.HashCombineInt(sig, (int)a.Kind + (AerialSettings.dripLoops ? 16 : 0));
            // per-build style: the span's look (AerialMaterials.SpanLookOf) and BOTH poles' looks (their insulator rows)
            AerialMaterials.LookMats lm = AerialMaterials.SpanMats(a, b);
            sig = Gen.HashCombineInt(sig, Mathf.RoundToInt(lm.Width * lm.DrawScale * 1000f));
            sig = Gen.HashCombineInt(sig, Mathf.RoundToInt((AerialMaterials.AttachZ(a) + 7f * AerialMaterials.AttachZ(b)) * 1000f));
            sig = Gen.HashCombineInt(sig, Gen.HashCombineInt(lm.Look.GetHashCode(), (AerialMaterials.LookOf(a) + "|" + AerialMaterials.LookOf(b)).GetHashCode()));
            if (meshes.TryGetValue(key, out SpanMesh m) && m.sig == sig) return m;
            if (m?.mesh != null) UnityEngine.Object.Destroy(m.mesh);     // A18: the stale span's mesh, replaced below
            SpanMesh.Wind kept = m?.wind;
            m = SpanMesh.Build(a, b, y, sig, lm);
            if (kept == null) spanWinds.TryGetValue(key, out kept);
            if (kept != null) m.wind = kept;
            spanWinds.Remove(key);
            meshes[key] = m;
            return m;
        }

        public static int SpanSeed(CompAerialAnchor a, CompAerialAnchor b) =>
            (int)(AerialMath.Hash(Math.Min(a.thingIDNumber, b.thingIDNumber), Math.Max(a.thingIDNumber, b.thingIDNumber), 3) & 0x7fffffff);
    }

    /// <summary>One span's cached ribbon mesh (all its strands). Static unless swaying; sway rewrites the vertices of
    /// spans in view only, so a paused game holds the pose (game-tick clock).</summary>
    public class SpanMesh
    {
        public Mesh mesh;
        /// <summary>The span's cable (its look's, AerialMaterials.SpanLookOf) and the look it was built in (state read).</summary>
        public Material mat;
        public string look;
        public int sig, seed;
        public CellRect rect;
        private readonly List<List<P2>> strands = new List<List<P2>>();
        private readonly List<List<UvRun.Station>> strandStations = new List<List<UvRun.Station>>();
        /// <summary>State read: each strand's end points and insulator indices (B23).</summary>
        public List<AerialMath.SpanStrand> ends = new List<AerialMath.SpanStrand>();
        private readonly List<double[]> strandTs = new List<double[]>();
        /// <summary>How the wires of this span move: each its own swing (SpanMotion.cs).</summary>
        private SpanMotion motion;
        private double[] px, pz, cum;       // one strand's drawn points of the frame being written
        private double midX, midZ;
        public double MidX => midX;
        public double MidZ => midZ;
        public double LastLean { get; private set; }
        private Vector3[] verts;
        private P2 dir;
        public P2 Dir => dir;
        private float y;
        private bool atRest = true;
        /// <summary>The span look's cable width (AerialMaterials.WidthOf; set from the look's mats when the mesh is built).</summary>
        public float Width = AerialMaterials.WireWidth;
        /// <summary>How much wider than <see cref="Width"/> the ribbon is drawn (the look's softened cable, AerialMaterials.LookMats.DrawScale).</summary>
        public float DrawScale = 1f;
        public int Verts => verts?.Length ?? 0;
        /// <summary>State read (AerialProbe "styles", proof row M21 dripLoops): the sampled point count of each strand as
        /// built (SpanCurve or SpanCurveDrip), in <see cref="ends"/> order.</summary>
        public List<int> StrandPoints => strands.Select(s => s.Count).ToList();

        public static SpanMesh Build(CompAerialAnchor a, CompAerialAnchor b, float y, int sig, AerialMaterials.LookMats lm)
        {
            var m = new SpanMesh { sig = sig, y = y, seed = RM_MapComponent_Aerial.SpanSeed(a, b), mat = lm.Span, look = lm.Look, Width = lm.Width, DrawScale = lm.DrawScale };
            Vector3 ba = a.BasePoint, bb = b.BasePoint;
            double len = Math.Max(0.01, Vector3.Distance(ba, bb));
            m.dir = new P2((bb.x - ba.x) / len, (bb.z - ba.z) / len);
            m.midX = (ba.x + bb.x) / 2; m.midZ = (ba.z + bb.z) / 2;
            // B23: one wire per insulator, each ending exactly on an insulator tip of each pole
            // phase 4: per kind (a pipe span: one strand, its own sag, no drip loop)
            AerialLineKind kind = a.Kind;
            float sagK = AerialLineProfiles.SagFor(kind);
            m.ends = AerialMath.SpanStrands(new P2(ba.x, ba.z), AerialMaterials.InsulatorsFor(a), new P2(bb.x, bb.z), AerialMaterials.InsulatorsFor(b), m.seed, AerialKinds.StrandCap(kind, AerialSettings.maxStrands), lm.Width);
            List<List<P2>> curves = AerialMath.SpanStrandCurves(m.ends, new P2(ba.x, ba.z), new P2(bb.x, bb.z), sagK, AerialKinds.Drips(kind, AerialSettings.dripLoops), AerialSettings.DripDepth, AerialSettings.DripReach);
            var sags = new List<double>();
            int most = 2;
            for (int k = 0; k < m.ends.Count; k++)
            {
                AerialMath.SpanStrand s = m.ends[k];
                List<P2> c = curves[k];
                m.strands.Add(c);
                sags.Add(Math.Max(0, sagK * s.SagMul) * P2.Dist(s.A, s.B));
                most = Math.Max(most, c.Count);
                // sway pins by the projected fraction (drip-loop samples are not uniform in t)
                m.strandTs.Add(c.Select(q => AerialMath.ProjectT(s.A, s.B, q)).ToArray());
            }
            m.px = new double[most]; m.pz = new double[most]; m.cum = new double[most];
            if (m.ends.Count > 0) m.motion = new SpanMotion(m.ends, curves, sags, new P2(ba.x, ba.z), new P2(bb.x, bb.z), lm.Width, m.seed);
            var uvs = new List<Vector2>();
            var tris = new List<int>();
            int minX = int.MaxValue, minZ = int.MaxValue, maxX = int.MinValue, maxZ = int.MinValue;
            foreach (List<P2> s in m.strands)
            {
                var uList = new List<double>(s.Count);
                double u = 0;
                for (int i = 0; i < s.Count; i++)
                {
                    if (i > 0) u += P2.Dist(s[i - 1], s[i]) / (m.Width * 4);
                    uList.Add(u);
                    minX = Math.Min(minX, (int)Math.Floor(s[i].X)); maxX = Math.Max(maxX, (int)Math.Floor(s[i].X));
                    minZ = Math.Min(minZ, (int)Math.Floor(s[i].Z)); maxZ = Math.Max(maxZ, (int)Math.Floor(s[i].Z));
                }
                var stations = new List<UvRun.Station>(s.Count + 4);
                UvRun.Stations(uList, stations);
                m.strandStations.Add(stations);
                for (int si = 0; si < stations.Count; si++)
                {
                    UvRun.Station st = stations[si];
                    int vIdx = uvs.Count;
                    uvs.Add(new Vector2((float)st.U, 1f));
                    uvs.Add(new Vector2((float)st.U, 0f));
                    if (!st.Opens && si > 0)
                    {
                        int q = vIdx - 2;
                        tris.Add(q); tris.Add(q + 2); tris.Add(q + 3);
                        tris.Add(q); tris.Add(q + 3); tris.Add(q + 1);
                    }
                }
            }
            m.verts = new Vector3[uvs.Count];
            // the room a gale or a blast swings the wires through, so a wire that swings into view is drawn
            float swingRoom = 0.5f + 1.7f * (float)(sags.Count > 0 ? sags.Max() : 0);
            int cells = 1 + Mathf.CeilToInt(swingRoom);
            m.rect = CellRect.FromLimits(minX - cells, minZ - cells, maxX + cells, maxZ + cells);
            m.mesh = new Mesh { name = "RM_AerialSpan" };
            m.mesh.MarkDynamic();
            m.WriteVerts(false);
            m.mesh.vertices = m.verts;
            m.mesh.uv = uvs.ToArray();
            m.mesh.SetTriangles(tris, 0);
            m.mesh.RecalculateBounds();
            Bounds bounds = m.mesh.bounds;
            m.mesh.bounds = new Bounds(bounds.center, bounds.size + new Vector3(2f * swingRoom, 0f, 2f * swingRoom));
            return m;
        }

        public void Rest()
        {
            LastLean = 0;
            if (atRest) return;
            WriteVerts(false);
            Upload();
            atRest = true;
        }

        /// <summary>Blow the span: <paramref name="wind"/> and its part across the span on vanilla's scale, how near it is to
        /// snapping in a gale (<paramref name="strain"/>, GaleRule.Shown), plus, while <paramref name="blastAge"/> is in
        /// [0, BlastSwayTicks), a kinetic blast's swing.</summary>
        public void Sway(WireSwayLook look, double time, double wind, double cross, float strength, double strain, int blastAge, double kick, int side, float blastAmp)
        {
            bool moves = motion != null && motion.Pose(look, time, wind, cross, strength, strain);
            LastLean = moves ? motion.Lean : 0;
            WriteVerts(moves, blastAge, kick, side, blastAmp);
            Upload();
            atRest = false;
        }

        /// <summary>The bounds were set at build with room for the widest swing, so they stay as they are.</summary>
        private void Upload() => mesh.vertices = verts;

        /// <summary>One span's Ignition wind: the last raw reading and the wind its sway follows (AerialMath.FollowIgnitionWind).</summary>
        public sealed class Wind
        {
            public AerialMath.SpanWind Span;
            public double RawVx, RawVz;
            public bool RawCalm;
            public int ReadTick = -1;
            public double Clock = double.NaN;
        }
        public Wind wind = new Wind();
        /// <summary>Ticks between two readings of Ignition's wind for one span (Ignition renews its sample every 15).</summary>
        private const int WindReadTicks = 5;

        /// <summary>Follow Ignition's wind at mid-span up to <paramref name="clock"/>, the sway clock. False: no Ignition here.</summary>
        public bool ReadIgnitionWind(Map map, int tick, double clock)
        {
            if (wind.ReadTick < 0 || tick < wind.ReadTick || tick - wind.ReadTick >= WindReadTicks)
            {
                if (!IgnitionBridge.TryGetWindAt(map, new IntVec3((int)Math.Floor(midX), 0, (int)Math.Floor(midZ)), out double vx, out double vz, out bool calm)) return false;
                wind.RawVx = vx; wind.RawVz = vz; wind.RawCalm = calm; wind.ReadTick = tick;
            }
            // since this span was last drawn: one off the screen for a minute has caught up with the wind when it comes back
            double step = double.IsNaN(wind.Clock) ? 0 : Math.Max(0, clock - wind.Clock);
            wind.Clock = clock;
            AerialMath.FollowIgnitionWind(ref wind.Span, wind.RawVx, wind.RawVz, wind.RawCalm, step, IgnitionBridge.WindPerVanilla);
            return true;
        }

        /// <summary>Ribbon vertices; each sample moved as SpanMotion has its wire now (sideways along the span's ground normal,
        /// rising toward the chord as it swings out), the insulator samples (t 0 and 1) never moved.</summary>
        private void WriteVerts(bool moves, int blastAge = -1, double kick = 0, int side = 0, float blastAmp = 0f)
        {
            double normX = -dir.Z, normZ = dir.X;
            int v = 0;
            for (int si = 0; si < strands.Count; si++)
            {
                List<P2> s = strands[si];
                double[] at = strandTs[si];
                int n = s.Count;
                for (int i = 0; i < n; i++)
                {
                    double off = 0, rise = 0;
                    if (moves) motion.At(si, at[i], out off, out rise);
                    if (blastAge >= 0) off += AerialMath.BlastSway(at[i], blastAge, kick, side, blastAmp, seed + si * 977);
                    px[i] = s[i].X + normX * off;
                    pz[i] = s[i].Z + normZ * off + rise;
                    if (i == 0) { cum[0] = 0; continue; }
                    double ex = px[i] - px[i - 1], ez = pz[i] - pz[i - 1];
                    cum[i] = cum[i - 1] + Math.Sqrt(ex * ex + ez * ez);
                }
                double totalLen = cum[n - 1];
                List<UvRun.Station> stations = strandStations[si];
                for (int k = 0; k < stations.Count; k++)
                {
                    UvRun.Station st = stations[k];
                    int i1 = st.I, i0 = i1 > 0 ? i1 - 1 : 0;
                    double x = px[i0] + (px[i1] - px[i0]) * st.T, z = pz[i0] + (pz[i1] - pz[i0]) * st.T;
                    int before = i0 > 0 ? i0 - 1 : i0, after = i1 < n - 1 ? i1 + 1 : i1;
                    double tx = px[after] - px[before], tz = pz[after] - pz[before], tl = Math.Sqrt(tx * tx + tz * tz);
                    if (tl < 1e-9) { tx = dir.X; tz = dir.Z; tl = 1; }
                    double sHere = cum[i0] + (cum[i1] - cum[i0]) * st.T;
                    double hw = AerialMath.SpanHalfWidth(Width, Math.Min(sHere, totalLen - sHere)) * DrawScale;
                    double nx = -tz / tl * hw, nz = tx / tl * hw;
                    verts[v] = new Vector3((float)(x + nx), y, (float)(z + nz));
                    verts[v + 1] = new Vector3((float)(x - nx), y, (float)(z - nz));
                    v += 2;
                }
            }
        }
    }

    /// <summary>
    /// The pole-wire wind-sway hook (design 2.5; ground cords never sway, owner 2026-11-16): ONE switch and one answer
    /// for "should wires move now", so the two lanes never disagree. Spans always sway on the CPU (no shader path for
    /// spans). The two "on" modes differ in one thing (2026-10-10 build-out: a setting must do something): Auto follows
    /// the game's plant-sway preference like the plants do; Always sways the wires even with plant sway off.
    /// </summary>
    public static class WireSway
    {
        public static bool Active(Map map, out string reason)
        {
            if (AerialSettings.sway == WireSwayMode.Off) { reason = "setting off"; return false; }
            if (!AerialMath.WireSwayPrefAllows((int)AerialSettings.sway, Prefs.PlantWindSway)) { reason = "game plant-sway preference off"; return false; }
            if (map == null || map.windManager.WindSpeed < 0.01f) { reason = "no wind"; return false; }
            if (AerialSettings.swayStrength <= 0.001f) { reason = "strength 0"; return false; }
            reason = Prefs.PlantWindSway ? "cpu" : "cpu (Always: plant-sway preference overridden)";
            return true;
        }
    }

    /// <summary>Keeps RM_MapComponent_Aerial out of the save (as the cord component is kept out): a save loads clean
    /// without the mod's component class. Links are on the anchors.</summary>
    // always on: save bookkeeping, keeps the component out of every save whatever the settings say
    [RimMandrake.Shared.PatchFeature("Overhead lines: save stays loadable without the mod")]
    [HarmonyPatch(typeof(Map), "ExposeComponents")]
    internal static class Patch_Map_ExposeComponents_SkipAerial
    {
        internal sealed class Held { public int Index; public MapComponent Comp; }

        // Take these components before default-priority filters (including FlowWorks).
        [HarmonyPriority(Priority.First - 0)]
        private static void Prefix(Map __instance, out Held __state)
        {
            __state = null;
            if (Scribe.mode != LoadSaveMode.Saving) return;
            List<MapComponent> list = __instance.components;
            int i = list.FindIndex(c => c is RM_MapComponent_Aerial);
            if (i < 0) return;
            __state = new Held { Index = i, Comp = list[i] };
            list.RemoveAt(i);
        }

        // Restore in reverse prefix order so each saved index refers to the same list.
        [HarmonyPriority(Priority.Last + 0)]
        private static void Finalizer(Map __instance, Held __state)
        {
            if (__state != null)
            {
                List<MapComponent> list = __instance.components;
                list.RemoveAll(c => c is RM_MapComponent_Aerial);
                list.Insert(Math.Min(__state.Index, list.Count), __state.Comp);
            }
        }
    }

    /// <summary>Explosions cut spans whose ground line they reach (design 2.6). GenExplosion.DoExplosion signature read in
    /// decompiled 1.6 (center, map, radius, damType, instigator, damAmount = -1, ...).</summary>
    [RimMandrake.Shared.PatchFeature("Overhead lines: explosions cut wires", typeof(AerialSettings), "explosionsCut")]
    [HarmonyPatch(typeof(GenExplosion), nameof(GenExplosion.DoExplosion))]
    internal static class Patch_GenExplosion_CutSpans
    {
        /// <summary>Kinetic Arms marks its throw-not-wound blasts with a DefModExtension named RM_KineticBlastExtension
        /// (matched by NAME: this mod cannot reference that assembly). Kinetic Arms' "Kinetic blasts cut aerial cords"
        /// setting removes the marker, and they cut again.</summary>
        internal static bool IsKineticBlast(DamageDef d)
        {
            if (d.modExtensions == null) return false;
            for (int i = 0; i < d.modExtensions.Count; i++)
            {
                if (d.modExtensions[i]?.GetType().Name == "RM_KineticBlastExtension") return true;
            }
            return false;
        }

        private static void Postfix(IntVec3 center, Map map, float radius, DamageDef damType, int damAmount)
        {
            try
            {
                if (map == null || damType == null || !damType.harmsHealth) return;
                float dmg = damAmount >= 0 ? damAmount : damType.defaultDamage;
                // owner Q3 (2026-10-06): a kinetic blast sways cords and never cuts them; only real explosions cut
                AerialMath.BlastKind kind = AerialMath.BlastKindFor(damType.harmsHealth, IsKineticBlast(damType), dmg,
                    AerialSettings.explosionsCut, AerialSettings.kineticSway);
                map.GetComponent<RM_MapComponent_Aerial>()?.Notify_Blast(center, radius, dmg, kind);
            }
            catch (Exception ex) { Log.ErrorOnce("[GimmeSomeSlack] aerial explosion hook: " + ex, 0x7A9E12); }
        }
    }
}
