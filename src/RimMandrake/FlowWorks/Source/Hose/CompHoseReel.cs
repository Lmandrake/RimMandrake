using System.Collections.Generic;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;
using RimMandrake.FlowWorks.LiquidTypes;
using RimMandrake.Shared.Slack;

namespace RimMandrake.FlowWorks.Hose
{
    [DefOf]
    public static class HoseDefOf
    {
        public static ThingDef RM_HoseReel;

        static HoseDefOf() => DefOfHelper.EnsureInitializedInCtor(typeof(HoseDefOf));
    }

    /// <summary>What sits on the free end. Open (the default since owner review 2026-10-04 B8): a plain open hose end the
    /// hose's own width, no nozzle-style fitting. Appended last so saved names keep their meaning.</summary>
    public enum HoseEnd { Nozzle, EndCap, Open }

    public class CompProperties_HoseReel : CompProperties
    {
        public CompProperties_HoseReel() => compClass = typeof(CompHoseReel);
    }

    /// <summary>
    /// A hose reel / pump hookup (design 3.6): a plain vanilla Building carrying this comp. The laid hose is DATA on
    /// the reel (its free end cell and end piece), never per-cell things, so laying 40 cells is one click and a save
    /// names only our def (walk M9: a mod-less load drops the reel with vanilla's missing-def error). The look is
    /// recomputed from (reel, end, seed) after a load. The flat/plump state machine is saved here, so a load keeps
    /// the state. A COMP, not a Building subclass, for the same save reason as the aerial anchors.
    /// </summary>
    [StaticConstructorOnStartup]
    public class CompHoseReel : ThingComp
    {
        public bool laid;
        public IntVec3 far = IntVec3.Invalid;
        public HoseEnd end = HoseEnd.Open;
        /// <summary>Liquid networks L5 (rev 2 §3.4): what the free end does, saved as rmFreeEndRole, default Capped. Intake: a pump
        /// on this hose's network draws from the water under or beside it; Outflow: liquid leaves the network there. Inert while
        /// the end is coupled to something (then it is a plain connection). On a relay chain it is the reel whose hose ends free.</summary>
        public Machinery.RM_FreeEndRole freeEndRole = Machinery.RM_FreeEndRole.Capped;
        /// <summary>set_liquid_per_tank_and_outlet (FlowWorks 0.2.0): the liquid an Outflow end lets out, saved as rmOutflowLiquid. Null = unset:
        /// any liquid leaves, as in 0.1.0. A set end waits for its liquid (RM_LiquidPickerMath.OutflowAllows, RM_LiquidNet.OutflowAllows).</summary>
        public LiquidDef chosenLiquid;
        /// <summary>Liquid networks L8 (rev 2 §3.7): what the hose holds, saved as rmHoseHeldLiquid / rmHoseHeldUnits. Filled only
        /// out of committed moves that cross it; emptied out of its open end when it stops carrying (RM_LiquidSpill.DrainHeld).</summary>
        public RimMandrake.FlowWorks.LiquidTypes.LiquidDef heldLiquid;
        public int heldUnits;

        /// <summary>Units this hose holds when full: ceil(laid length x RM_HoseSettings.HoseUnitsPerCell), in decilitres.</summary>
        public int HeldCap => RM_HoseSettings.hoseHoldsLiquid && lay != null ? Machinery.RM_HoseHold.Capacity(lay.FlatLen, RM_HoseSettings.HoseUnitsPerCell) : 0;

        /// <summary>LIQUID_LITRES_MIGRATE_DRUMS_ARE_DRUMS: the volume model heldUnits was saved under (absent = 200 L units).</summary>
        private int volumeModel = RM_Volume.CurrentModel;
        /// <summary>The debug/test flow provider's input (gizmo in dev mode, HoseProbe "flow:").</summary>
        public bool debugFlowing;
        /// <summary>Runtime only (HOSE_SIGNAL_TAME_WITH_EXPIRY_TICK): the debug provider's lease. The map stamps the tick on
        /// which a debug-flagged reel upstream feeds this one (RM_MapComponent_Hoses.DebugLeased), with the topology version
        /// it was stamped under; Signal compares the tick instead of walking the relay chain. Cleared by EndLease.</summary>
        public int debugFedTick = int.MinValue;
        /// <summary>Runtime only: the map that registered this reel (Signal's debug provider reads it, no GetComponent).</summary>
        internal RM_MapComponent_Hoses hoseComp;
        public HoseStateMachine sm = new HoseStateMachine();
        /// <summary>Runtime only: the laid geometry and its cache keys, and the state history for the flicker check.</summary>
        public HoseLay lay;
        public string layKey;
        /// <summary>Runtime only: bumped whenever the lay is reset (layKey nulled by a change of deployment, an obstacle or a
        /// synchronous lay), so a background lay started before it is dropped when it lands, never applied
        /// (HoseLayQueue step 6, HOSE_LAY_FIX_STALE_EPOCH).</summary>
        public int layEpoch;
        /// <summary>Runtime only (HOSE_RECHECK_TAME_REPLAN_OFF_TICK): the corridor recheck found the hose's corridor moved and its
        /// replan (HoseReplanQueue) has not answered yet. Pending is never "no route": the hose stays laid, and carries no
        /// liquid (RM_HoseLinks.Live) until the answer lands. Not saved: a loaded game rechecks on its own schedule.</summary>
        public bool replanPending;
        public ulong corridorHash;
        /// <summary>Runtime only (HOSE_INVALIDATION_REWIRE_EVENT_DRIVEN): the corridor version when the live corridor hash last
        /// equalled corridorHash; 0 = never (the next recheck hashes). Reset by every lay.</summary>
        public long corridorSeenAt;
        /// <summary>Transient (not saved): bumped when a re-read of this reel's body port (Port) or free end (FreeEndOf) comes back
        /// different; part of the reel's RM_HoseLinks slot key, so a changed coupling re-reads its link at once
        /// (HOSE_INVALIDATION_REWIRE_EVENT_DRIVEN part b).</summary>
        public int linkInputSerial;
        public string lastProvider = "none";
        public bool lastSignal;
        // ---------------------------------------------------------------- real flow (hose port step 6, FINAL §3.2-3.4)
        /// <summary>Runtime: the flow lease. The hose shows flow while TicksGame &lt;= flowUntil; every successful transfer over a
        /// route through this hose extends it (RM_LiquidNet.Credit). Saved (HOSE_RELOAD_FIX_SPILLS_SAVED_FLOW): unsaved, it loaded as
        /// NoLease and the once-a-cycle drain check (RM_MapComponent_Hoses) read a working hose as stopped and spilled its held
        /// liquid before the pump's next transfer; TicksGame is saved too, so the lease resumes where it was. Cleared when the
        /// hose leaves Laid, on despawn, or when a lay fails or changes its endpoint.</summary>
        public int flowUntil = RimMandrake.FlowWorks.Machinery.RM_LiquidNetKernel.NoLease;
        /// <summary>Saved: the liquid the strand shows (its tint), and the pending candidate with when it started.</summary>
        public RimMandrake.FlowWorks.LiquidTypes.LiquidDef tintLiquid, lastLiquid;
        public int pendingSince;
        /// <summary>Runtime: the pending candidate's own lease (continuity), and this tick's credits (liquid -> units).</summary>
        public int pendingUntil = RimMandrake.FlowWorks.Machinery.RM_LiquidNetKernel.NoLease;
        public readonly Dictionary<string, int> tickCredits = new Dictionary<string, int>();
        public int creditTick = int.MinValue, lastCadence = 250;
        /// <summary>Runtime: the end cell the current lay was made to (a lay to a new end ends the lease).</summary>
        public IntVec3 layEnd = IntVec3.Invalid;
        /// <summary>A loaded hose with held liquid is waiting for its first lay result.</summary>
        internal bool restoringLay;
        /// <summary>State read: transfers credited to this hose this session (the probe's real-flow rows).</summary>
        public int creditsSeen, unitsSeen;
        /// <summary>State read (RIMMANDRAKE_CONNECT_HOSES_AT_TANK_PORT_FIRST_THEN_BEHIND): true while this laid end holds its tank's
        /// drawn spigot (TankDrawnPort), with the spigot's coupling point in map cells; written each time the end's port is
        /// resolved (RM_MapComponent_Hoses.PortEnd, every drawn frame) and cleared when the hose stops lying (Watch) or is
        /// wound in (DrawAll). Not saved.</summary>
        public bool drawnPortHeld;
        public float drawnPortX = -1f, drawnPortZ = -1f;
        // Last drawn spigot collar's distance from the bore. Negative when no collar was drawn.
        public float drawnPortCollarGap = -1f;

        /// <summary>A successful transfer moved <paramref name="units"/> of <paramref name="liquid"/> through this hose.</summary>
        public void CreditFlow(RimMandrake.FlowWorks.LiquidTypes.LiquidDef liquid, int units, int now, int cadence)
        {
            if (creditTick != now) ResolveTint(now);
            flowUntil = RimMandrake.FlowWorks.Machinery.RM_LiquidNetKernel.Lease(flowUntil, now, cadence);
            tickCredits.TryGetValue(liquid.defName, out int u);
            tickCredits[liquid.defName] = u + units;
            creditTick = now;
            lastCadence = cadence;
            creditsSeen++;
            unitsSeen += units;
        }

        /// <summary>Apply the finished tick's credits to the tint (one candidate per tick, most units, ties by name).</summary>
        public void ResolveTint(int now)
        {
            if (tickCredits.Count == 0 || creditTick == now) return;     // only a FINISHED tick's credits are resolved
            string cand = RimMandrake.FlowWorks.Machinery.RM_LiquidNetKernel.Candidate(tickCredits);
            tickCredits.Clear();
            string tint = tintLiquid?.defName, pend = lastLiquid?.defName;
            RimMandrake.FlowWorks.Machinery.RM_LiquidNetKernel.TintStep(ref tint, ref pend, ref pendingSince, ref pendingUntil, cand,
                creditTick, lastCadence, RM_HoseSettings.minPlumpDwell);
            tintLiquid = tint == null ? null : DefDatabase<RimMandrake.FlowWorks.LiquidTypes.LiquidDef>.GetNamedSilentFail(tint);
            lastLiquid = pend == null ? null : DefDatabase<RimMandrake.FlowWorks.LiquidTypes.LiquidDef>.GetNamedSilentFail(pend);
        }

        /// <summary>The hose stops carrying (wound, picked up, dropped, despawned, re-laid): the lease ends now. The tint is kept
        /// until the strand is Flat (it is how the strand last looked).</summary>
        public void EndLease()
        {
            restoringLay = false;
            flowUntil = RimMandrake.FlowWorks.Machinery.RM_LiquidNetKernel.NoLease;
            debugFedTick = int.MinValue;
            RM_MapComponent_Hoses.LeaseVersion++;   // HOSE_SIGNAL_TAME_WITH_EXPIRY_TICK: a cut ends every lease it fed this tick
            tickCredits.Clear();
        }
        public readonly List<KeyValuePair<int, HoseVis>> history = new List<KeyValuePair<int, HoseVis>>();
        /// <summary>Runtime only: the coupled pipe/tank (owner review round 2), refreshed by Port() at most every 60 ticks.</summary>
        public Thing port;
        internal RimMandrake.Shared.Slack.Cell portSide, portContact;
        public HosePortKind portKind = HosePortKind.None;
        /// <summary>Runtime: why the planner could not lay this hose (null when it could).</summary>
        public string lastLayReason;
        /// <summary>HOSE_BLOCKED_REROUTE_RETRACT_1: the last automatic reel-in (saved, so the inspect line survives a load).</summary>
        public string lastRetractReason;
        public int lastRetractTick = -1;
        /// <summary>Round 4: the hose a too-long route needed (cells) when it was retracted or refused, -1 = not measured.</summary>
        public float lastRetractNeed = -1f;
        private int portTick = int.MinValue;

        // ---------------------------------------------------------------- colonist-carried hose, stage S2 (saved)
        // hose_carry_design_2026-10-04.md sections 3 and 11. `laid` stays written and in step (= carry is Laid or
        // Dropped), so every older reader (flow tick, relays, probe, alert, reel art) is unchanged.
        /// <summary>Where the hose is: on the drum, being carried, lying out (set down or dropped), being wound in.</summary>
        public HoseCarryState carry = HoseCarryState.Stored;
        /// <summary>The cells the carrier WALKED (trail[0] = the reel cell the hose left from). EMPTY while Laid/Dropped =
        /// the planned route (a save from before this stage, the DEV instant lay and the probe's lay verb).</summary>
        public List<IntVec3> trail = new List<IntVec3>();
        /// <summary>The colonist holding the end (Carrying) or winding (Retracting); null otherwise.</summary>
        public Pawn carrier;
        /// <summary>Cells wound back in while Retracting.</summary>
        public float wound;
        /// <summary>Transient (not saved): the trail length when this wind began; -1 = not winding / not yet measured.</summary>
        private float windTotal = -1f;
        /// <summary>The player's order (nothing in S2 executes it: S3's WorkGiver takes it) and its target cell.</summary>
        public HosePendingOrder pending = HosePendingOrder.None;
        public IntVec3 pendingAt = IntVec3.Invalid;
        /// <summary>C7b-F2: the pending order was placed by the player since the end last dropped (a new order, not an
        /// interrupted one to resume). Saved as rmHosePendingFresh; an old save reads false (the old rule).</summary>
        public bool pendingFresh;
        /// <summary>S3 hook (design section 5 b): does this pawn's CURRENT job hold this reel? S3 replaces the default (the
        /// job targets the reel) with its driver-type test. Read by the 30-tick holder check.</summary>
        public static System.Func<Pawn, CompHoseReel, bool> HoldsReel = (p, r) => p.CurJob != null && p.CurJob.targetA.Thing == r.parent;

        /// <summary>The coupled neighbour (null = not connected), re-read at most every 60 ticks or when forced.</summary>
        public Thing Port(bool force = false)
        {
            int now = Find.TickManager?.TicksGame ?? 0;
            if (!force && HoseLive.PhasedFresh(now, portTick, 60, parent.thingIDNumber) && (port == null || port.Spawned)) return port;
            portTick = now;
            Thing was = port;
            port = HosePorts.Find(this, out portSide, out portContact, out portKind);
            if (port != was) linkInputSerial++;
            return port;
        }

        private static readonly Texture2D IconLay = ContentFinder<Texture2D>.Get("RimMandrake/FlowWorks/Hose/Nozzle", false);
        private static readonly Texture2D IconReel = ContentFinder<Texture2D>.Get("RimMandrake/FlowWorks/Hose/Reel_PumpHookup", false);
        private static readonly Texture2D IconEnd = ContentFinder<Texture2D>.Get("RimMandrake/FlowWorks/Hose/EndCap", false);

        public ulong Seed => (ulong)(parent.thingIDNumber * 7919L + 17);
        public float MaxLength => HoseMath.FiniteClamp(RM_HoseSettings.maxLength, 4f, 80f, (float)HoseMath.DefaultMaxLength);   // HOSE_SETTINGS_FIX_NAN_SHAPE

        /// <summary>The reel's footprint (2x2 since round 3); the hose leaves it at its mouth (HoseReelRect.Mouth).</summary>
        public HoseReelRect Rect
        {
            get
            {
                CellRect rc = parent.OccupiedRect();
                return new HoseReelRect(rc.minX, rc.minZ, rc.Width, rc.Height) { Look = HoseLook.LookOfThing(parent), Rot = parent.Rotation.AsInt };   // the nozzle is measured per look; the outlet faces the reel's rotation
            }
        }

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            parent.Map.GetComponent<RM_MapComponent_Hoses>()?.Register(this);
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            // L8: packed up or destroyed, the hose empties where the reel stood (never back into a tank)
            Machinery.RM_LiquidSpill.DrainHeld(this, map, parent.Position);
            map.GetComponent<RM_MapComponent_Hoses>()?.Deregister(this);
            // packed up (minified, destroyed): the hose comes back onto the reel (ReelGone); a carrier's job fails on its
            // despawned target A
            SetCarry(HoseCarryState.Stored);
            trail.Clear();
            carrier = null;
            wound = 0f;
            pending = HosePendingOrder.None;
            pendingAt = IntVec3.Invalid;
            lay = null;
            port = null;
            sm.ResetFlat();
            EndLease();
            tintLiquid = lastLiquid = null;
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            // written in step with carry BEFORE rmHoseLaid is scribed (it used to be recomputed after, so had no effect)
            if (Scribe.mode == LoadSaveMode.Saving) laid = HoseCarryLoad.IsLaid(carry);
            Scribe_Values.Look(ref laid, "rmHoseLaid");
            // REEL_OUTLET_DECIDE_ALWAYS_GOES_WEST: a reel saved before the reel turned (no rmReelFacing) was unrotatable, so it
            // loads facing North; its outlet was west, so it is turned West, and moved one square east so a 2x2 keeps its
            // footprint (GenAdj.AdjustForRotation shifts an even-width rect one square west for West).
            int facingVersion = Scribe.mode == LoadSaveMode.Saving ? 1 : 0;
            Scribe_Values.Look(ref facingVersion, "rmReelFacing", 0);
            if (Scribe.mode == LoadSaveMode.LoadingVars && facingVersion == 0 && parent.Rotation == Rot4.North)
            {
                parent.Rotation = Rot4.West;
                if (parent.def.Size.x % 2 == 0) parent.Position += IntVec3.East;
            }
            Scribe_Values.Look(ref far, "rmHoseFar", IntVec3.Invalid);
            Scribe_Values.Look(ref end, "rmHoseEnd", HoseEnd.Open);
            Scribe_Values.Look(ref freeEndRole, "rmFreeEndRole", Machinery.RM_FreeEndRole.Capped);
            Scribe_Defs.Look(ref chosenLiquid, "rmOutflowLiquid");
            Scribe_Defs.Look(ref heldLiquid, "rmHoseHeldLiquid");
            Scribe_Values.Look(ref heldUnits, "rmHoseHeldUnits", 0);
            Scribe_Values.Look(ref flowUntil, "rmHoseFlowUntil", RimMandrake.FlowWorks.Machinery.RM_LiquidNetKernel.NoLease);
            Scribe_Values.Look(ref lastCadence, "rmHoseLastCadence", 250);
            Scribe_Values.Look(ref volumeModel, "rmVolumeModel", RM_Volume.LegacyModel);
            if (Scribe.mode == LoadSaveMode.LoadingVars && volumeModel < RM_Volume.CurrentModel)
            {
                heldUnits = RM_Volume.FromLegacyUnits(heldUnits);   // 200 L units -> decilitres, once
                volumeModel = RM_Volume.CurrentModel;
            }
            if (Scribe.mode == LoadSaveMode.PostLoadInit && heldLiquid == null && heldUnits > 0)
            {
                // the held liquid's def is gone (mod removed): cleared with one warning, as Building_LiquidTank does
                Log.Warning("[RimMandrake.FlowWorks] " + parent + " held " + heldUnits + " units of a liquid whose def is gone; cleared.");
                heldUnits = 0;
            }
            Scribe_Values.Look(ref debugFlowing, "rmHoseDebugFlow");
            Scribe_Values.Look(ref sm.State, "rmHoseState", HoseVis.Flat);
            Scribe_Values.Look(ref sm.Since, "rmHoseSince");
            Scribe_Values.Look(ref sm.B0, "rmHoseB0");
            Scribe_Values.Look(ref sm.LastTrue, "rmHoseLastTrue", int.MinValue / 2);
            Scribe_Values.Look(ref sm.PlumpSince, "rmHosePlumpSince");
            Scribe_Values.Look(ref sm.Transitions, "rmHoseTransitions");
            Scribe_Values.Look(ref lastRetractReason, "rmHoseRetractWhy");
            Scribe_Values.Look(ref lastRetractTick, "rmHoseRetractTick", -1);
            Scribe_Values.Look(ref lastRetractNeed, "rmHoseRetractNeed", -1f);
            // hose port step 6 (FINAL §3.4): the strand's tint and the pending candidate survive a load
            Scribe_Defs.Look(ref tintLiquid, "rmHoseTintLiquid");
            Scribe_Defs.Look(ref lastLiquid, "rmHoseLastLiquid");
            Scribe_Values.Look(ref pendingSince, "rmHosePendingSince");
            // S2 carry fields (design section 11); old keys above untouched
            Scribe_Values.Look(ref carry, "rmHoseCarry", HoseCarryState.Stored);
            Scribe_Collections.Look(ref trail, "rmHoseTrail", LookMode.Value);
            Scribe_References.Look(ref carrier, "rmHoseCarrier");
            Scribe_Values.Look(ref wound, "rmHoseWound");
            Scribe_Values.Look(ref pending, "rmHosePending", HosePendingOrder.None);
            Scribe_Values.Look(ref pendingAt, "rmHosePendingAt", IntVec3.Invalid);
            Scribe_Values.Look(ref pendingFresh, "rmHosePendingFresh");
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                if (trail == null) trail = new List<IntVec3>();
                // a save without rmHoseCarry: laid -> Laid on the planned route, exactly as before this stage
                carry = HoseCarryLoad.Resolve(laid, carry, trail.Count);
                laid = HoseCarryLoad.IsLaid(carry);
                if (laid && !far.IsValid && trail.Count > 0) far = trail[trail.Count - 1];
                if (laid && !far.IsValid) { carry = HoseCarryState.Stored; laid = false; trail.Clear(); }
                if (carry == HoseCarryState.Laid)
                {
                    layEnd = far;
                    restoringLay = heldUnits > 0;
                }
                if (carry != HoseCarryState.Carrying && carry != HoseCarryState.Retracting) carrier = null;
            }
        }

        // ---------------------------------------------------------------- S2: carry state on the reel
        private void SetCarry(HoseCarryState s)
        {
            if (s != HoseCarryState.Retracting) windTotal = -1f;
            if (s != HoseCarryState.Laid) EndLease();   // FINAL §3.2: only a Laid hose carries; its lease ends when it leaves Laid
            carry = s;
            bool was = laid;
            laid = HoseCarryLoad.IsLaid(s);
            RM_MapComponent_Hoses.RelayVersion++;   // review S1: the shared relay index re-reads the laid ends
            if (was != laid) RefreshLook();
        }

        /// <summary>Is any hose off the drum and drawable (laid/dropped with a free end, or carried/wound with a trail)?</summary>
        public bool HoseOut =>
            laid ? far.IsValid : (carry == HoseCarryState.Carrying || carry == HoseCarryState.Retracting) && trail.Count > 0;

        /// <summary>The free end's cell: far while Laid/Dropped, the trail's last cell while carried or wound.</summary>
        public IntVec3 EndCell => laid ? far : trail.Count > 0 ? trail[trail.Count - 1] : IntVec3.Invalid;

        /// <summary>The walked trail as planner cells (empty = planned route).</summary>
        internal List<Cell> TrailCells()
        {
            var l = new List<Cell>(trail.Count);
            foreach (IntVec3 c in trail) l.Add(new Cell(c.x, c.z));
            return l;
        }

        /// <summary>A short stable hash of the trail for the lay cache key ("" for an empty trail).</summary>
        public string TrailKey()
        {
            if (trail.Count == 0) return "";
            return "T" + trail.Count + ":" + TrailHash().ToString("x16");
        }

        /// <summary>The hash inside <see cref="TrailKey"/>, without building the string (HOSE_FRAME_SHRINK_PER_FRAME_GARBAGE).</summary>
        internal ulong TrailHash()
        {
            ulong h = 1469598103934665603UL;
            for (int i = 0; i < trail.Count; i++) { IntVec3 c = trail[i]; h = (h ^ (ulong)(uint)(c.x * 73856093 ^ c.z * 19349663)) * 1099511628211UL; }
            return h;
        }

        /// <summary>Per-frame key memos (RM_MapComponent_Hoses; never saved).</summary>
        internal HoseLayKeyMemo layKeyMemo;
        internal HoseDrawKeyMemo drawKeyMemo;

        private HoseTrail TrailOf(CordWorld w)
        {
            var t = new HoseTrail(Rect.Mouth, MaxLength);
            t.Cells.AddRange(TrailCells());
            return t;
        }

        private RM_MapComponent_Hoses Hoses => parent.Spawned ? parent.Map.GetComponent<RM_MapComponent_Hoses>() : null;

        /// <summary>The trail's pulled-taut length (cells), 0 with no trail. A planned (empty) trail reads the planned route.</summary>
        public float TrailLength()
        {
            RM_MapComponent_Hoses comp = Hoses;
            if (comp == null) return 0f;
            if (trail.Count == 0) return laid ? (float)System.Math.Max(0, HoseMath.RouteLength(comp.World(60), Rect, new Cell(far.x, far.z), MaxLength, false)) : 0f;
            CordWorld tw = comp.World(60);
            return (float)TrailOf(tw).PulledLength(tw);
        }

        /// <summary>A planned (empty-trail) hose about to be picked up or wound: its route becomes explicit cells.</summary>
        private void MaterializeTrail()
        {
            if (trail.Count > 0 || !far.IsValid) return;
            RM_MapComponent_Hoses comp = Hoses;
            var f = new Cell(far.x, far.z);
            Cell s = Rect.StartCellToward(f);
            List<Cell> path = comp == null ? null : HoseMath.RouteCells(comp.World(), s, f, HoseMath.SearchLengthBound(MaxLength), false);   // B2: the route install judged
            if (path == null) path = new List<Cell> { s, f };
            foreach (Cell c in path) trail.Add(new IntVec3(c.X, 0, c.Z));
        }

        /// <summary>Does the walked trail still run over hose-walkable cells (the 250-tick corridor check)? A wall built on it
        /// sends the hose back to a planned route (design section 8: the obstacle moved it).</summary>
        internal bool TrailWalkable(CordWorld w)
        {
            Cell? prev = null;
            foreach (IntVec3 c in trail)
            {
                var k = new Cell(c.x, c.z);
                if (!Rect.Contains(k) && !w.IsWalkable(k)) return false;
                // PIPE_POLES phase 6 (design §P5): a walked hose whose trail now steps between bands off a ramp or ladder (a
                // square dug under it, a ramp removed) is not walkable any more; the tick falls back to the planned route
                if (prev.HasValue && !w.StepAllowed(prev.Value, k)) return false;
                prev = k;
            }
            return true;
        }

        private void HoseChanged()
        {
            lay = null;
            RM_MapComponent_Hoses.LeaseVersion++;   // a reel with no lay passes no debug flag on (the lease restamps)
            layKey = null;
            layEpoch++;
        }

        /// <summary>A cell on or edge-adjacent to this reel: a Move order there means "bring the end back to the reel".</summary>
        public bool IsBringBack(IntVec3 c)
        {
            HoseReelRect r = Rect;
            return c.x >= r.X0 - 1 && c.x <= r.X0 + r.W && c.z >= r.Z0 - 1 && c.z <= r.Z0 + r.H;
        }

        // ---------------------------------------------------------------- S2: the five order methods (MP sync points, section 12)
        /// <summary>Relay redirection + loop refusal + the install check, shared by TryLay and the orders. Null = ok.</summary>
        private string ResolveTarget(ref IntVec3 target)
        {
            Map map = parent.Map;
            if (map == null) return "not spawned";
            RM_MapComponent_Hoses comp = map.GetComponent<RM_MapComponent_Hoses>();
            // CheckInstall answers null for a valid target: a `?? "no hose component"` here turned every valid lay
            // into a refusal (live lane F 2026-10-02: H2 "lay1: no hose component" while H1b's check read ok)
            if (comp == null) return "no hose component";
            // round 6, relays: aimed at another reel (its footprint or an intake cell), the hose ends on that reel's intake
            // nearest this reel's mouth; a chain may not loop back
            CompHoseReel relay = comp.ReelCovering(this, target);
            if (relay != null)
            {
                CordWorld w = comp.World();
                if (!HoseRelay.TryIntake(relay.Rect, Rect.Mouth, c => w.InBounds(c) && w.IsWalkable(c) && !Rect.Contains(c), out Cell intake))
                    return "the other reel's hose connector is blocked (clear the square in front of its brass nozzle, or turn it)";
                target = new IntVec3(intake.X, 0, intake.Z);
            }
            else
            {
                relay = comp.RelayAt(this, new Cell(target.x, target.z));
                if (relay == null)
                {
                    string portWhy = ApproachIfOnPort(comp, ref target);
                    if (portWhy != null) return portWhy;
                }
            }
            if (relay != null && comp.Loops(this, relay, true)) return "that reel already feeds this one (a chain may not loop back)";
            // REEL_LINK_FIX_IGNORES_THE_OBVIOUS_PORT: a reel has one drawn hose connector, so a second feeding hose would couple on
            // top of the first one's coupling
            if (relay != null && comp.FeedersOf(relay).Any(f => f != this)) return "that reel's hose connector already has a hose on it";
            return comp.CheckInstall(this, target);
        }

        /// <summary>Joints study 2026-10-22: aimed AT a pump or a port thing standing on an unwalkable square, the end
        /// goes to the free square beside it nearest this reel's mouth that couples to that same thing (HosePorts.FindAt), as an
        /// aim at another reel goes to its intake. Anything else is left unchanged (and judged as before).
        /// HOSE_TANK_LAY_FIX_ENDS_ON_LID: "solid" is read off the LIVE path grid, never the cached CordWorld snapshot -- the
        /// snapshot is per tick, so a tank built while paused read walkable, the aim fell through and the end lay ON the tank's
        /// lid; and an aim at a solid port with no free square in front of it is refused (HosePortRule.AimAtSolidPort) instead of
        /// falling through. Null = fine, else the refusal.</summary>
        private string ApproachIfOnPort(RM_MapComponent_Hoses comp, ref IntVec3 target)
        {
            Map map = parent.Map;
            if (map == null || !target.InBounds(map)) return null;
            bool walkable = target.Walkable(map);
            Thing port = null;
            foreach (Thing t in target.GetThingList(map))
            {
                // A walkable pump footprint still has its ports on the four sides.
                if (t != parent && (!walkable || t is Building_LiquidPump) && HosePorts.Classify(t) != HosePortKind.None) { port = t; break; }
            }
            if (port == null) return null;
            CordWorld w = comp.World();
            var cells = new List<Cell>();
            CellRect rc = port.OccupiedRect();
            foreach (IntVec3 c in rc.ExpandedBy(1).EdgeCells)
            {
                bool corner = (c.x < rc.minX || c.x > rc.maxX) && (c.z < rc.minZ || c.z > rc.maxZ);
                var cell = new Cell(c.x, c.z);
                if (corner || !c.InBounds(map) || !c.Walkable(map) || !w.IsWalkable(cell) || Rect.Contains(cell)) continue;
                if (HosePorts.FindAt(map, c, parent, out _, out _) != port) continue;
                if (port is Building_LiquidPump && comp.RelayAt(this, cell) != null) continue;
                if (port is Building_LiquidPump && comp.CheckInstall(this, c) != null) continue;
                cells.Add(cell);
            }
            string why = HosePortRule.AimAtSolidPort(true, port.LabelNoCount, cells, Rect.Mouth, out int pick);
            if (why != null) return why;
            target = new IntVec3(cells[pick].X, 0, cells[pick].Z);
            return null;
        }

        /// <summary>Player order: a colonist carries the end from the reel out to target. Null = placed, else why not.</summary>
        public string OrderDeploy(IntVec3 target)
        {
            if (carry != HoseCarryState.Stored) return "the hose is already out";
            string why = ResolveTarget(ref target);
            if (why != null) return why;
            pending = HosePendingOrder.Deploy;
            pendingAt = target;
            pendingFresh = true;
            return null;
        }

        /// <summary>Player order: a colonist picks up the free end and carries it to target (on/next to the reel = bring it back).</summary>
        public string OrderMove(IntVec3 target)
        {
            if (carry != HoseCarryState.Laid && carry != HoseCarryState.Dropped && carry != HoseCarryState.Carrying) return "no hose end is out";
            if (!IsBringBack(target))
            {
                string why = ResolveTarget(ref target);
                if (why != null) return why;
            }
            pending = HosePendingOrder.Move;
            pendingAt = target;
            pendingFresh = true;
            return null;
        }

        /// <summary>Player order: a colonist goes to the reel and winds the hose in.</summary>
        public string OrderRetract()
        {
            if (carry == HoseCarryState.Stored) return "the hose is already on the reel";
            pending = HosePendingOrder.Retract;
            pendingAt = IntVec3.Invalid;
            pendingFresh = true;
            return null;
        }

        /// <summary>Clears the order; a carrier mid-walk drops the end where he stands, a winder stops winding.</summary>
        public void CancelOrder()
        {
            pending = HosePendingOrder.None;
            pendingAt = IntVec3.Invalid;
            if (carry == HoseCarryState.Carrying) DropCarry(carrier, false);
            else if (carry == HoseCarryState.Retracting && carrier != null) StopWind(carrier);
        }

        /// <summary>DEV / probe staging: today's instant lay. Null = laid.</summary>
        public string DevLayInstant(IntVec3 target) => TryLay(target);

        // ---------------------------------------------------------------- S2: what S3's job drivers call
        /// <summary>The pawn grabs the end: at the reel mouth (Stored -> Carrying) or where it lies (Laid/Dropped -> Carrying).
        /// Idempotent for the current carrier. False = refused (another carrier, being wound, or nothing to pick up).</summary>
        public bool BeginCarry(Pawn p)
        {
            if (p == null) return false;
            if (carry == HoseCarryState.Carrying) return carrier == p;
            HoseCarryEvent e = carry == HoseCarryState.Stored ? HoseCarryEvent.Grab : HoseCarryEvent.PickUp;
            HoseCarryState? n = HoseCarryTable.Next(carry, e);
            if (n == null) return false;
            // C7b-F2: a colonist took the order up; if he is interrupted what survives is a resume (gated by auto-resume).
            // A NEW order placed meanwhile sets it fresh again and is never demoted by the drop.
            pendingFresh = false;
            if (carry == HoseCarryState.Stored)
            {
                trail.Clear();
                IntVec3 toward = pendingAt.IsValid ? pendingAt : p.Position;
                Cell s = Rect.StartCellToward(new Cell(toward.x, toward.z));
                trail.Add(new IntVec3(s.X, 0, s.Z));
                lastRetractReason = null;
                lastRetractNeed = -1f;
            }
            else MaterializeTrail();
            carrier = p;
            wound = 0f;
            sm.ResetFlat();
            SetCarry(n.Value);
            HoseChanged();
            return true;
        }

        /// <summary>The carrier entered <paramref name="cell"/> (call on every Position change). Appended/Truncated: carry on;
        /// Stowed: the end is back on the reel (Stored, a Move/Deploy order is done); Stretched: the hose is at full stretch,
        /// the end drops at the last cell that fitted and the order is cleared. The S3 driver ends its job on Stowed or
        /// Stretched. Unchanged when this pawn is not the carrier.</summary>
        public TrailStep CarrierStep(Pawn p, IntVec3 cell)
        {
            if (carry != HoseCarryState.Carrying || carrier != p || p == null || Hoses == null) return TrailStep.Unchanged;
            CordWorld w = Hoses.World(60);
            HoseTrail t = TrailOf(w);
            TrailStep r = t.Step(new Cell(cell.x, cell.z), w);
            if (r == TrailStep.Unchanged) return r;
            trail.Clear();
            foreach (Cell c in t.Cells) trail.Add(new IntVec3(c.X, 0, c.Z));
            if (r == TrailStep.Stowed)
            {
                trail.Clear();
                carrier = null;
                pending = HosePendingOrder.None;
                pendingAt = IntVec3.Invalid;
                SetCarry(HoseCarryState.Stored);
            }
            else if (r == TrailStep.Stretched)
            {
                far = trail[trail.Count - 1];
                RM_MapComponent_Hoses.RelayVersion++;
                carrier = null;
                pending = HosePendingOrder.None;
                pendingAt = IntVec3.Invalid;
                SetCarry(HoseCarryState.Dropped);
                if (parent.Faction == Faction.OfPlayer)
                    Messages.Message("Hose at full stretch: this reel holds " + MaxLength.ToString("0") + " squares of hose. The end lies where it stopped.",
                        new LookTargets(new TargetInfo(far, parent.Map)), MessageTypeDefOf.RejectInput, false);
            }
            HoseChanged();
            return r;
        }

        /// <summary>The carrier sets the end down at (or couples it to) target: Carrying -> Laid, order cleared. The target
        /// cell is stepped onto the trail first (a Touch arrival stands beside it; water, a tank side, a relay intake).</summary>
        public bool FinishCarry(Pawn p, IntVec3 target)
        {
            if (carry != HoseCarryState.Carrying || carrier != p || p == null) return false;
            if (target.IsValid) CarrierStep(p, target);
            if (carry != HoseCarryState.Carrying) return carry == HoseCarryState.Laid;
            far = trail[trail.Count - 1];
            RM_MapComponent_Hoses.RelayVersion++;
            carrier = null;
            pending = HosePendingOrder.None;
            pendingAt = IntVec3.Invalid;
            SetCarry(HoseCarryState.Laid);
            HoseChanged();
            return true;
        }

        /// <summary>Any interrupt: the end drops at the trail's last cell (Carrying -> Dropped). Idempotent: acts only when
        /// <paramref name="p"/> is the carrier (null = whoever holds it: the holder check, a cancel). keepPending: the
        /// order survives so an idle colonist resumes it (design section 2); false clears it (cancel, unreachable target).</summary>
        public bool DropCarry(Pawn p, bool keepPending = true)
        {
            if (carry != HoseCarryState.Carrying || (p != null && carrier != p)) return false;
            carrier = null;
            if (!keepPending) { pending = HosePendingOrder.None; pendingAt = IntVec3.Invalid; }
            if (trail.Count == 0) { SetCarry(HoseCarryState.Stored); HoseChanged(); return true; }
            far = trail[trail.Count - 1];
            RM_MapComponent_Hoses.RelayVersion++;
            SetCarry(HoseCarryState.Dropped);
            HoseChanged();
            return true;
        }

        /// <summary>The winder starts at the reel: Laid/Dropped -> Retracting. Idempotent for the current winder.</summary>
        public bool BeginWind(Pawn p)
        {
            if (p == null) return false;
            if (carry == HoseCarryState.Retracting) return carrier == p;
            HoseCarryState? n = HoseCarryTable.Next(carry, HoseCarryEvent.Wind);
            if (n == null) return false;
            pendingFresh = false;   // C7b-F2: the order is taken up; an interrupted wind is a resume
            MaterializeTrail();
            carrier = p;
            wound = 0f;
            windTotal = TrailLength();
            SetCarry(n.Value);
            HoseChanged();
            return true;
        }

        /// <summary>Wind <paramref name="cells"/> in. True when the hose is fully on the reel (Stored, order cleared).</summary>
        public bool WindBy(Pawn p, float cells)
        {
            if (carry != HoseCarryState.Retracting || carrier != p) return carry == HoseCarryState.Stored;
            wound += System.Math.Max(0f, cells);
            if (windTotal < 0f) windTotal = TrailLength();
            if (wound + 1e-4f < windTotal) return false;
            ReelIn();
            return true;
        }

        /// <summary>The winder was interrupted: Retracting -> Dropped with the trail shortened by what was wound.</summary>
        public bool StopWind(Pawn p)
        {
            if (carry != HoseCarryState.Retracting || (p != null && carrier != p)) return false;
            RM_MapComponent_Hoses comp = Hoses;
            if (comp != null && trail.Count > 0)
            {
                CordWorld w = comp.World(60);
                HoseTrail t = TrailOf(w);
                t.ShortenBy(wound, w);
                trail.Clear();
                foreach (Cell c in t.Cells) trail.Add(new IntVec3(c.X, 0, c.Z));
            }
            carrier = null;
            wound = 0f;
            if (trail.Count == 0) { ReelIn(); return true; }
            far = trail[trail.Count - 1];
            RM_MapComponent_Hoses.RelayVersion++;
            SetCarry(HoseCarryState.Dropped);
            HoseChanged();
            return true;
        }

        /// <summary>Design section 5 b (the RopingTick pattern), run every 30 ticks by the map component: the holder of a carried
        /// or winding hose must still be holding it, else the end drops (or the winding stops) where it is.</summary>
        public void HolderCheck()
        {
            if (carry == HoseCarryState.Carrying)
            {
                if (!HolderValid(carrier)) DropCarry(null, true);
            }
            else if (carry == HoseCarryState.Retracting)
            {
                // S2 has no auto-wind: a winder-less Retracting reel (only a damaged save) reels in at once, as the
                // corridor auto-retract does today
                if (carrier == null) ReelIn();
                else if (!HolderValid(carrier)) StopWind(null);
            }
        }

        public bool HolderValid(Pawn p)
        {
            if (p == null || p.Dead || !p.Spawned || p.Map != parent.Map || p.Downed) return false;
            if (p.InMentalState && p.MentalStateDef != MentalStateDefOf.Roaming) return false;
            if (p.IsBurning() || !p.Awake()) return false;
            return HoldsReel == null || HoldsReel(p, this);
        }

        /// <summary>Null when laid, else why not (also the gizmo's reject message). Since the carry stage (S2) this is the DEV
        /// instant lay and the probe's staging path: the hose lies on the PLANNED route (empty trail), any order is cleared.</summary>
        public string TryLay(IntVec3 target)
        {
            if (carry == HoseCarryState.Carrying || carry == HoseCarryState.Retracting) return "a colonist is handling this hose";
            string why = ResolveTarget(ref target);
            if (why != null) return why;
            far = target;
            RM_MapComponent_Hoses.RelayVersion++;
            trail.Clear();
            carrier = null;
            wound = 0f;
            pending = HosePendingOrder.None;
            pendingAt = IntVec3.Invalid;
            SetCarry(HoseCarryState.Laid);
            lastRetractReason = null;
            lastRetractNeed = -1f;
            lastLayReason = null;
            lay = null;
            layKey = null;
            layEpoch++;
            sm.ResetFlat();
            history.Clear();
            RefreshLook();
            return null;
        }

        /// <summary>HOSE_BLOCKED_REROUTE_RETRACT_1: no route within the hose's length remains, so the hose winds back
        /// onto the reel (never left laid but invisible), with a message pointing at the reel and the Alert_HoseRetracted
        /// entry. The free-end target is forgotten; the player lays it again.</summary>
        public void Retract(string why)
        {
            float need = why != null && why.StartsWith("route too long") ? NeedFor(far) : -1f;
            ReelIn();
            lastRetractReason = why;
            lastRetractNeed = need;
            lastRetractTick = Find.TickManager?.TicksGame ?? 0;
            if (parent.Spawned && parent.Faction == Faction.OfPlayer)
                Messages.Message("Hose reeled in: " + Explain(why, need) + " (an obstacle cut its route and no other route fits the hose).",
                    new LookTargets(parent), MessageTypeDefOf.NegativeEvent, false);
        }

        /// <summary>Round 4 (owner, station 23: "the hose disappeared"): the hose a route to target needs, pulled taut,
        /// with the route margin (cells), or -1.</summary>
        public float NeedFor(IntVec3 target)
        {
            RM_MapComponent_Hoses comp = parent.Spawned ? parent.Map.GetComponent<RM_MapComponent_Hoses>() : null;
            if (comp == null || !target.IsValid) return -1f;
            double len = HoseMath.RouteLength(comp.World(), Rect, new Cell(target.x, target.z), -1, false);   // B2: as CheckInstall
            return len < 0 ? -1f : (float)(len * HoseMath.RouteMargin);
        }

        /// <summary>A reason with the numbers that make it readable: "route too long: the way there needs about 36 cells of
        /// hose, this reel holds 40".</summary>
        public string Explain(string why, float need) =>
            why != null && why.StartsWith("route too long") && need > 0
                ? why + ": the way there needs about " + Mathf.CeilToInt(need) + " squares of hose, this reel holds " + MaxLength.ToString("0")
                : why;

        public void ReelIn()
        {
            SetCarry(HoseCarryState.Stored);
            trail.Clear();
            carrier = null;
            wound = 0f;
            pending = HosePendingOrder.None;
            pendingAt = IntVec3.Invalid;
            lay = null;
            layKey = null;
            layEpoch++;
            lastLayReason = null;
            sm.ResetFlat();
            history.Clear();
            RefreshLook();
        }

        /// <summary>Graphic_HoseReel picks stored vs deployed art at print time: reprint the reel's map mesh.</summary>
        private void RefreshLook()
        {
            if (parent.Spawned) parent.DirtyMapMesh(parent.Map);
        }

        /// <summary>A cell targeter whose click runs <paramref name="order"/>; a refusal is told with the reason's numbers.</summary>
        private void TargetCell(string refusal, System.Func<IntVec3, string> order)
        {
            var tp = new TargetingParameters { canTargetLocations = true, canTargetPawns = false, canTargetBuildings = true, canTargetItems = false };
            Find.Targeter.BeginTargeting(tp, t =>
            {
                string why = order(t.Cell);
                if (why != null) Messages.Message(refusal + Explain(why, why.StartsWith("route too long") ? NeedFor(t.Cell) : -1f) + ".", MessageTypeDefOf.RejectInput, false);
            }, caster: (Pawn)null);
        }

        /// <summary>Owner 2026-10-05 ("reels don't have a choose style option"): restyle this reel in place. The hose draws in the
        /// reel's look every frame (HoseStyles.HoseLook), so only the reel's own graphic needs refreshing.</summary>
        public void SetLook(string look)
        {
            ThingStyleDef sd = HoseLook.StyleFor(parent.def, look);
            if (sd == null) return;
            parent.SetStyleDef(sd);
            parent.Notify_ColorChanged();
        }

        /// <summary>Owner ruling 2026-10-04: the player path is a colonist doing it (orders here, jobs in S3); the instant
        /// lay / reel-in are DEBUG actions under Prefs.DevMode only, with no setting that restores them.</summary>
        public override IEnumerable<Gizmo> CompGetGizmosExtra()
        {
            foreach (Gizmo g in base.CompGetGizmosExtra()) yield return g;
            if (!RM_HoseSettings.enabled || parent.Faction != Faction.OfPlayer) yield break;
            string relayNote = "\n\nTo go farther, build another hose reel out in the field and run this hose onto it: the hose couples to that reel's side, " +
                               "and that reel runs its own " + MaxLength.ToString("0") + "-square hose onward. Whatever flows into a relay reel flows on through its hose.";
            if (carry == HoseCarryState.Stored)
                yield return new Command_Action
                {
                    defaultLabel = "Deploy hose",
                    defaultDesc = "Order a colonist to carry the hose's end out to a square up to " + MaxLength.ToString("0") + " squares away. " +
                                  "The hose unrolls behind them along the way they walk." + relayNote,
                    icon = IconLay,
                    action = () => TargetCell("Cannot deploy the hose there: ", OrderDeploy)
                };
            if (laid)
            {
                yield return new Command_Action
                {
                    defaultLabel = "Move hose end",
                    defaultDesc = "Order a colonist to pick up the hose's free end and carry it to another square. Choose a square beside the reel to bring the end back.",
                    icon = IconLay,
                    action = () => TargetCell("Cannot move the hose end there: ", OrderMove)
                };
                yield return new Command_Action
                {
                    defaultLabel = "Retract hose",
                    defaultDesc = "Order a colonist to go to the reel and wind the hose back in.",
                    icon = IconReel,
                    action = () => OrderRetract()
                };
            }
            // RIMMANDRAKE_SPREAD_FLOWWORKS_LOOK_ALONG_LINE_NOT_PIPES_ONLY (owner 2026-11-22): the reel's Choose style is its whole
            // connected line's (the reel, its hose, and every FlowWorks part the hose couples it to)
            Command_Action look = Machinery.PipeLook.LineLookGizmo(parent);
            if (look != null) yield return look;
            if (pending != HosePendingOrder.None || carry == HoseCarryState.Carrying || (carry == HoseCarryState.Retracting && carrier != null))
                yield return new Command_Action
                {
                    defaultLabel = "Cancel hose order",
                    defaultDesc = "Forget the hose order. A colonist carrying the end drops it where they stand; one winding it in stops.",
                    icon = IconEnd,
                    action = CancelOrder
                };
            yield return new Command_Action
            {
                defaultLabel = end == HoseEnd.Nozzle ? "End look: nozzle" : end == HoseEnd.EndCap ? "End look: cap" : "End look: plain",
                defaultDesc = "Changes only how the hose's free end is drawn: a plain hose end, a nozzle or a cap. It does not stop or start "
                            + "any flow: what the end does is the Free end button (Capped, Intake or Outflow).",
                icon = end == HoseEnd.Nozzle ? IconLay : IconEnd,
                action = () => end = end == HoseEnd.Open ? HoseEnd.Nozzle : end == HoseEnd.Nozzle ? HoseEnd.EndCap : HoseEnd.Open
            };
            if (RM_HoseSettings.freeEndRolesEnabled)
                yield return new Command_Action
                {
                    defaultLabel = "Free end: " + freeEndRole,
                    defaultDesc = "What this hose's loose end does (only while it lies free; coupled to something it is a plain connection):\n\n" +
                                  "Capped: nothing goes in or out.\nIntake: a pump on this hose's network draws from the water the end lies in (taking liquid " +
                                  "in always needs a pump).\nOutflow: liquid leaves the network here, from a pump or a tank set to Dump.",
                    icon = freeEndRole == Machinery.RM_FreeEndRole.Outflow ? IconLay : IconEnd,
                    action = () =>
                    {
                        freeEndRole = (Machinery.RM_FreeEndRole)(((int)freeEndRole + 1) % 3);
                        Machinery.RM_LiquidNet.Bump(parent.Map);
                    }
                };
            if (RM_HoseSettings.freeEndRolesEnabled && freeEndRole == Machinery.RM_FreeEndRole.Outflow && Machinery.RM_MachinerySettings.liquidPickerEnabled)
                yield return new Command_Action
                {
                    defaultLabel = chosenLiquid == null ? "Set liquid: any" : "Liquid: " + chosenLiquid.LabelCap,
                    defaultDesc = "Choose which liquid this Outflow end lets out. An end set to one liquid lets no other out; unset lets any out.",
                    icon = ContentFinder<UnityEngine.Texture2D>.Get("UI/Commands/SetTargetFuelLevel", false) ?? BaseContent.BadTex,
                    action = () => Machinery.RM_NetworkMonitor.OpenLiquidPickerMenu(chosenLiquid?.defName, true, picked => chosenLiquid = picked),
                };
            if (!Prefs.DevMode) yield break;
            if (HoseCarryTable.Next(carry, HoseCarryEvent.DevLay) != null)
                yield return new Command_Action
                {
                    defaultLabel = "DEV: lay hose instantly",
                    defaultDesc = "Debug action: lay the hose at once on its planned route, no colonist needed.",
                    icon = IconLay,
                    action = () => TargetCell("Cannot lay the hose there: ", DevLayInstant)
                };
            if (carry != HoseCarryState.Stored && HoseCarryTable.Next(carry, HoseCarryEvent.DevReelIn) != null)
                yield return new Command_Action
                {
                    defaultLabel = "DEV: reel in instantly",
                    defaultDesc = "Debug action: wind the hose back onto the reel at once.",
                    icon = IconReel,
                    action = ReelIn
                };
            if (laid)
                yield return new Command_Toggle
                {
                    defaultLabel = "DEV: flow through hose",
                    defaultDesc = "Debug action: pretend liquid is moving through this hose, whether or not a pump or tank is feeding it.",
                    isActive = () => debugFlowing,
                    toggleAction = () => { debugFlowing = !debugFlowing; RM_MapComponent_Hoses.RelayVersion++; }
                };
        }

        /// <summary>Rev 2 §3.5/§3.6 (L7): an Intake end with no working pump on its network does nothing (ruling #3: taking liquid
        /// in needs a pump); an Outflow end with neither a pump nor a Dump tank on it does nothing. Said, not silent.</summary>
        private string RoleNeed()
        {
            if (freeEndRole == Machinery.RM_FreeEndRole.Capped || parent.Map == null) return "";
            Machinery.RM_NetComponents comps = Machinery.RM_LiquidNet.Components(parent.Map);
            foreach (Machinery.RM_NetLink l in Machinery.RM_HoseLinks.For(parent.Map).All)
            {
                if (l.Reel != this) continue;
                Machinery.RM_NetComponent c = comps.ComponentOf(l);
                if (c == null || c.Refused) return "";
                bool pump = c.Machines.Any(m => m is LiquidTypes.Building_LiquidPump p && p.Working);
                bool dump = c.Tanks.Any(t => t is LiquidTypes.Building_LiquidTank tk && tk.EffectiveMode == Machinery.RM_TankMode.Dump);
                // PIPE_LEVELLING_BUILD_WATER_FINDS_ITS_LEVEL: an end in a gravity-levelling link moves water with no pump, and its
                // own "Levelling: ..." line says so; a need line here would contradict it and push it below the pane (live 2026-11-12)
                if (Machinery.RM_Levelling.StateOf(parent.Map, this) != null) return "";
                // just loaded, or the pipes/hoses just changed: no levelling cycle has seen this network yet, so two open ends with no
                // pump may well be levelling (live 2026-11-12: a reloaded rig, and a freshly laid one, said "Intake needs a working
                // pump" until the next cycle); say nothing rather than something false
                if (!pump && c.Ports.Count >= 2 && RM_HoseSettings.gravityLevellingEnabled && !Machinery.RM_Levelling.SeenTopology(parent.Map)) return "";
                if (freeEndRole == Machinery.RM_FreeEndRole.Intake && !pump) return " Intake needs a working pump on this network.";
                if (freeEndRole == Machinery.RM_FreeEndRole.Outflow && !pump && !dump) return " Nothing drains here: needs a pump or a tank set to Dump.";
                return "";
            }
            return "";
        }

        public override void PostDrawExtraSelectionOverlays()
        {
            base.PostDrawExtraSelectionOverlays();
            if (!laid && RM_HoseSettings.enabled)
                GenDraw.DrawCircleOutline(new Vector3((float)Rect.Mouth.X, AltitudeLayer.MetaOverlays.AltitudeFor(), (float)Rect.Mouth.Z), MaxLength);   // from the mouth, as the install check measures (C8a-F4)
        }

        /// <summary>PIPE_POLES phase 7 (design §P9): a laid hose's crossing lines: disconnected by a raised drawbridge leaf, else
        /// the ramps and ladders it changes level by (RM_HoseBands.LevelChanges over its lay). Empty when there is nothing to say.</summary>
        internal string CrossingLines()
        {
            if (!parent.Spawned || !laid) return "";
            if (Pits.RM_Drawbridges.HoseCut(this)) return "\n" + Machinery.RM_LineReadoutMath.HoseLeafCut;
            if (lay == null) return "";
            RM_HoseBands.LevelChanges(parent.Map, lay.Flat, out int ramps, out int ladders);
            string s = Machinery.RM_LineReadoutMath.HoseLevelLine(ramps, ladders);
            return s == null ? "" : "\n" + s;
        }

        public override string CompInspectStringExtra()
        {
            Thing p = parent.Spawned ? Port() : null;
            RM_MapComponent_Hoses comp = parent.Spawned ? parent.Map.GetComponent<RM_MapComponent_Hoses>() : null;
            List<CompHoseReel> feeders = comp?.FeedersOf(this) ?? new List<CompHoseReel>();
            string conn = p != null ? "Connected to " + p.LabelShort + " (" + portKind.ToString().ToLower() + ")."
                        : feeders.Count > 0 ? "Relay: fed by the hose from another reel" + (feeders.Count > 1 ? " (+" + (feeders.Count - 1) + " more)" : "") + "."
                        : "Not connected: build it beside a pipe or tank, or lay another reel's hose onto it.";
            if (Rect.HasNozzle) conn += "\nHose leaves to the " + new[] { "north", "east", "south", "west" }[parent.Rotation.AsInt] + ".";
            string order = pending == HosePendingOrder.Deploy ? "\nOrdered: deploy the hose."
                         : pending == HosePendingOrder.Move ? "\nOrdered: move the hose end."
                         : pending == HosePendingOrder.Retract ? "\nOrdered: retract the hose." : "";
            if (carry == HoseCarryState.Carrying)
                return conn + "\nHose being carried" + (carrier != null ? " by " + carrier.LabelShort : "") + ", " + TrailLength().ToString("0") + " of " + MaxLength.ToString("0") + " squares out." + order;
            if (carry == HoseCarryState.Retracting)
                return conn + "\nHose being wound in" + (carrier != null ? " by " + carrier.LabelShort : "") + "." + order;
            if (!laid) return conn + "\nHose reeled in." + (lastRetractReason != null ? " Retracted automatically: " + Explain(lastRetractReason, lastRetractNeed) + "." : "") + order;
            if (carry == HoseCarryState.Dropped)
                return conn + "\nHose end dropped, " + TrailLength().ToString("0") + " of " + MaxLength.ToString("0") + " squares out." + order;
            string len = lay != null ? ", " + lay.FlatLen.ToString("0") + " of " + MaxLength.ToString("0") + " squares" : "";
            CompHoseReel relay = comp?.RelayOf(this);
            string to = relay != null ? " to a relay reel" : "";
            // the free end: what it is coupled to (another faction's tank names its faction) or "lying in <water> (no intake ...)"
            // the "(taking water in needs a pump: set this end to Intake)" hint is noise on an end already set to Intake, and false
            // on one in a gravity-levelling link, whose own Levelling line says water moves with no pump
            bool levelling = Machinery.RM_Levelling.StateOf(parent.Map, this) != null;
            bool quietHint = RM_HoseSettings.freeEndRolesEnabled && freeEndRole == Machinery.RM_FreeEndRole.Intake || levelling;
            string endLine = relay == null ? "\nFree end: " + this.FreeEnd().Describe(intakeHint: !quietHint) + "." : "";
            // a lip end beside a pit whose water stands below the lip reads "lying free" (hose band rule: water across a sheer
            // wall is out of a free end's reach), yet levelling, which resolves the end square and its 8 neighbours like a pump,
            // draws through it: say where it actually lies (judge, 2026-11-12)
            if (relay == null && levelling && this.FreeEnd().Kind == HoseEndKind.Free) endLine = "\nFree end: lying at the water's edge.";
            if (relay == null && RM_HoseSettings.freeEndRolesEnabled)
                endLine += (heldUnits > 0 ? " Holding " + RM_Volume.FormatUnits(heldUnits) + " " + heldLiquid?.label + "." : "") + " Role: " + freeEndRole + (this.FreeEnd().Port != null && freeEndRole != Machinery.RM_FreeEndRole.Capped ? " (inert while coupled)." : ".") + RoleNeed();
            // PIPE_LEVELLING_BUILD_WATER_FINDS_ITS_LEVEL (design P9): what passive levelling did at this end last cycle
            string levelLine = Machinery.RM_Levelling.Readout(parent.Map, this);
            // just loaded or just re-plumbed: no levelling cycle has seen this network yet, so there is no state to report
            if (levelLine.Length == 0 && relay == null && freeEndRole != Machinery.RM_FreeEndRole.Capped && RM_HoseSettings.enabled
                && RM_HoseSettings.gravityLevellingEnabled && !Machinery.RM_Levelling.SeenTopology(parent.Map))
                levelLine = "\nLevelling: checked on the next cycle.";
            endLine += levelLine;
            return conn + "\nHose laid" + to + len + " (" + sm.State.ToString().ToLower() + ")." + CrossingLines() + endLine + order;
        }
    }
}
