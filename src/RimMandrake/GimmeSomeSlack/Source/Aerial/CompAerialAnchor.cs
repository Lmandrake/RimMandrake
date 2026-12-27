using System.Collections.Generic;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>One end of a span as this anchor stores it. Both ends store the same state; the lower thing id owns
    /// drawing and damage (AerialMath.Owns).</summary>
    public class SpanLink : IExposable
    {
        /// <summary>The partner THING (saved by reference); <see cref="other"/> is its anchor comp.</summary>
        public Thing otherThing;
        private CompAerialAnchor otherComp;
        public CompAerialAnchor other
        {
            get
            {
                if (otherComp == null || otherComp.parent != otherThing) otherComp = CompAerialAnchor.Of(otherThing);
                return otherComp;
            }
            set { otherComp = value; otherThing = value?.parent; }
        }
        public SpanState state = SpanState.Up;
        public float hp = SpanMaxHp;
        public int changedTick = -1;
        /// <summary>The tick a gale last snapped this span (-1 never): one letter for a gale holds over a load (GaleRule.LetterDue).</summary>
        public int galeTick = -1;
        public const float SpanMaxHp = 30f;

        public void ExposeData()
        {
            Scribe_References.Look(ref otherThing, "other");
            Scribe_Values.Look(ref state, "state", SpanState.Up);
            Scribe_Values.Look(ref hp, "hp", SpanMaxHp);
            Scribe_Values.Look(ref galeTick, "galeTick", -1);
        }
    }

    /// <summary>Cable lying on the floor at this anchor: a span whose far anchor died (toward its cell), or one half of
    /// a cut span (toward the cut point). While its anchor's net is live it shocks whoever touches it
    /// (FALLEN_WIRE_SHOCK_1, RM_FallenWireShock; the fallenWireShock setting).</summary>
    public class FallenCord : IExposable
    {
        public IntVec3 toward;
        /// <summary>AERIAL_CUT_POINT_PRECISION_1: the exact cut point (map units). NaN = not recorded (an older save, or a
        /// dead-anchor fall): lay toward the centre of <see cref="toward"/> as before.</summary>
        public float towardX = float.NaN, towardZ = float.NaN;
        public float length;

        public float AimX => float.IsNaN(towardX) ? toward.x + 0.5f : towardX;
        public float AimZ => float.IsNaN(towardZ) ? toward.z + 0.5f : towardZ;
        public int seed;
        /// <summary>thingIDNumber of the partner whose cut span this half belongs to; -1 = the partner is dead.</summary>
        public int cutPartner = -1;
        /// <summary>How many wires the broken span carried (round 3: every one of them falls). 0 = not recorded (an older
        /// save): this anchor's own insulator count, capped by the "wires per span" setting.</summary>
        public int wires;
        /// <summary>Polish (2026-11-24): anchor rotation when a ship-to-ground wire snapped at launch (-1 = not recorded),
        /// so PostSwapMap rotates the stump offset if the gravship lands turned.</summary>
        public int launchRot = -1;

        public void ExposeData()
        {
            Scribe_Values.Look(ref wires, "wires");
            Scribe_Values.Look(ref toward, "toward");
            Scribe_Values.Look(ref towardX, "towardX", float.NaN);
            Scribe_Values.Look(ref towardZ, "towardZ", float.NaN);
            Scribe_Values.Look(ref length, "length");
            Scribe_Values.Look(ref seed, "seed");
            Scribe_Values.Look(ref cutPartner, "cutPartner", -1);
            Scribe_Values.Look(ref launchRot, "launchRot", -1);
        }
    }

    public class CompProperties_AerialAnchor : CompProperties
    {
        public CompProperties_AerialAnchor() => compClass = typeof(CompAerialAnchor);
    }

    /// <summary>
    /// A mast, lamp mast or wall bracket (design 2.3): a plain vanilla Building + power transmitter carrying this comp;
    /// its linked partners count as its cardinal neighbours while a power net is being built (AerialPowerPatch).
    /// Links are saved here (rmAerialLinks); every topology change re-seeds both ends' nets (the despawn gap, design
    /// 2.2). A COMP, not a Building subclass, on purpose: a save then names only our DEFS, never a C# class of ours,
    /// so loading it without the mod gives vanilla's missing-def errors and nothing worse (walk M9b).
    /// The thing-like members below (Position, thingIDNumber, Map ...) forward to the parent.
    /// </summary>
    [StaticConstructorOnStartup]
    public class CompAerialAnchor : ThingComp
    {
        public static CompAerialAnchor Of(Thing t) => t is ThingWithComps tw && IsAnchorDef(t.def) ? tw.GetComp<CompAerialAnchor>() : null;

        private static readonly Dictionary<ThingDef, bool> anchorDefs = new Dictionary<ThingDef, bool>();

        public static bool IsAnchorDef(ThingDef d)
        {
            if (d == null) return false;
            if (!anchorDefs.TryGetValue(d, out bool v)) anchorDefs[d] = v = d.HasComp(typeof(CompAerialAnchor));
            return v;
        }

        public IntVec3 Position => parent.Position;
        public int thingIDNumber => parent.thingIDNumber;
        public bool Spawned => parent.Spawned;
        public Map Map => parent.Map;
        public Faction Faction => parent.Faction;
        public string LabelCap => parent.LabelCap;
        public ThingDef def => parent.def;
        public CompPower PowerComp => (parent as Building)?.PowerComp;

        /// <summary>TEST ONLY (AerialProbe "skipreseed:"): skip the despawn re-seed so validation_aerial.py can show the
        /// despawn gap is real -- a negative control for the fix, never a setting.</summary>
        public static bool debugSkipReseed;

        public List<SpanLink> links = new List<SpanLink>();
        public List<FallenCord> fallen = new List<FallenCord>();

        // fetched on first use, on the main thread (gizmos): a static initializer ran on the loading thread, where ContentFinder answers
        // null ("Tried to get a resource ... from a different thread"), and the buttons drew the missing-texture square (his walk of
        // 2026-11-20, row 9; selftest_gss_main_thread_textures.py refuses a texture in a static initializer)
        private static Texture2D iconLink, iconUnlink, iconRetract;
        internal static Texture2D IconLink => iconLink ??= ContentFinder<Texture2D>.Get("UI/Commands/TryReconnect", false);
        internal static Texture2D IconUnlink => iconUnlink ??= ContentFinder<Texture2D>.Get("UI/Designators/Cancel", false);
        internal static Texture2D IconRetract => iconRetract ??= ContentFinder<Texture2D>.Get("RimMandrake/GimmeSomeSlack/UI/RetractWires", false) ?? IconLink;

        public AerialAnchorExtension Ext => def.GetModExtension<AerialAnchorExtension>() ?? DefaultExt;
        private static readonly AerialAnchorExtension DefaultExt = new AerialAnchorExtension();

        public int MaxLinks => Ext.maxLinks;

        /// <summary>Phase 4: what this anchor's spans carry (AerialAnchorExtension.lineKind).</summary>
        public AerialLineKind Kind => Ext.lineKind;

        /// <summary>This anchor's longest span, cells (per kind: AerialLineProfiles.RangeFor).</summary>
        public float Range => AerialLineProfiles.RangeFor(Kind);

        /// <summary>Partners whose span is UP (or pending unlink, still strung) and who stand on this map: what the power postfix appends.
        /// Planned spans carry NO power until a colonist finishes stringing them (bar link_is_colonist_job).</summary>
        public IEnumerable<CompAerialAnchor> LivePartners
        {
            get
            {
                for (int i = 0; i < links.Count; i++)
                {
                    SpanLink l = links[i];
                    if (AerialMath.SpanCarriesPower(l.state) && l.other != null && l.other.Spawned && l.other.Map == Map) yield return l.other;
                }
            }
        }

        public SpanLink LinkTo(CompAerialAnchor b) => links.FirstOrDefault(l => l.other == b);

        /// <summary>The insulator point the wire hangs from (ground-plane coordinates; z is the fake height).</summary>
        public Vector3 AttachPoint => AerialMaterials.BracketInsulator(this) is Vector2 bi ? BasePoint + new Vector3(bi.x, 0f, bi.y) : BasePoint + new Vector3(0f, 0f, AerialMaterials.AttachZ(this));

        /// <summary>The insulator tips the span wires end on (B23), in ground-plane coordinates (z fakes height).</summary>
        public List<P2> InsulatorTips()
        {
            Vector3 b = BasePoint;
            var r = new List<P2>();
            foreach (P2 o in AerialMaterials.InsulatorsFor(this)) r.Add(new P2(b.x + o.X, b.z + o.Z));
            return r;
        }

        /// <summary>The anchor's foot. A wall-attached anchor (building.isAttachment, the bracket: owner review 2026-10-04 B7)
        /// is drawn ON the wall by its graphic's per-rotation draw offset, so its foot and insulator move with it.</summary>
        public Vector3 BasePoint
        {
            get
            {
                var b = new Vector3(Position.x + 0.5f, 0f, Position.z + 0.5f);
                // the offset of the graphic actually drawn: the anchor's STYLE (per-look plate-on-the-wall offsets)
                GraphicData gd = parent.def.building != null && parent.def.building.isAttachment ? StylePicker.GraphicDataOf(parent) : null;
                if (gd != null)
                {
                    Vector3 o = gd.DrawOffsetForRot(parent.Rotation);
                    b.x += o.x; b.z += o.z;
                }
                return b;
            }
        }

        /// <summary>How many wires the span between these two anchors carries (the same count SpanMesh draws).</summary>
        public static int WiresBetween(CompAerialAnchor a, CompAerialAnchor b)
        {
            Vector3 ba = a.BasePoint, bb = b.BasePoint;
            return AerialMath.SpanStrands(new P2(ba.x, ba.z), AerialMaterials.InsulatorsFor(a), new P2(bb.x, bb.z), AerialMaterials.InsulatorsFor(b), 0,
                                          AerialKinds.StrandCap(a.Kind, AerialSettings.maxStrands), AerialMaterials.SpanMats(a, b).Width).Count;
        }

        public static int FactionKey(Thing t) => t.Faction == null ? -1 : t.Faction.loadID;

        public AnchorInfo Info() => new AnchorInfo
        {
            Id = thingIDNumber, X = Position.x, Z = Position.z, Faction = FactionKey(parent), MaxLinks = MaxLinks,
            Roofed = Spawned && Map.roofGrid.Roofed(Position), Kind = Kind,
            Linked = links.Where(l => l.other != null).Select(l => l.other.thingIDNumber).ToList(),
        };

        // ------------------------------------------------------------------ lifecycle
        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            Map map = parent.Map;
            RM_MapComponent_Aerial comp = map.GetComponent<RM_MapComponent_Aerial>();
            comp?.Register(this);
            RoofOverMast.ClearUnder(parent);   // no roof over a standing pole (his walk of 2026-11-20, row 14)
            // GPT source read 2026-10-06 A6: an auto-link still queued when the game was saved (built while paused) is re-queued
            // Landing also spawns with respawningAfterLoad=false. The ship's links were decided at departure.
            if (!GravshipPlacementUtility.placingGravship && (!respawningAfterLoad || autoLinkPendingSaved) && AerialLineProfiles.KindBehaviour(Kind, AerialSettings.autoLink)) comp?.QueueAutoLink(this);
            autoLinkPendingSaved = false;
        }

        /// <summary>Runs after CompPower.PostDeSpawn (the power comp is listed first in the def), so vanilla has already
        /// queued this transmitter's deregistration, which destroys the shared net.</summary>
        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            bool killed = mode == DestroyMode.KillFinalize || mode == DestroyMode.KillFinalizeLeavingsOnly;
            var spans = LaunchSpans();
            HashSet<int> aboard = mode == DestroyMode.WillReplace ? GravshipAboardIds() : null;
            RemovalPlan plan = AerialMath.PlanRemoval(thingIDNumber, killed, spans, aboard, AerialSettings.keepWiresOnGravship);
            // the spans that snap because the ship takes off: the launch dialog names exactly these (AerialMath.LaunchWarning)
            List<int> snapped = AerialMath.SnappedAtLaunch(plan, aboard, killed);
            // the ship's own half of each snapped span: kept as an offset from this anchor, laid again where the ship lands
            launchSnapped.Clear();
            if (aboard != null)
                foreach (SpanLink l in links)
                    if (l.other != null && l.state == SpanState.Up && snapped.Contains(l.other.thingIDNumber))
                        AddLaunchSnapped(l);
                    else if (l.other != null && l.state == SpanState.Unlinking && snapped.Contains(l.other.thingIDNumber))
                        AddLaunchSnapped(l);
            void AddLaunchSnapped(SpanLink l) => launchSnapped.Add(new FallenCord
            {
                wires = WiresBetween(this, l.other),
                toward = l.other.Position - Position,
                length = Mathf.Min(Vector3.Distance(l.other.BasePoint, BasePoint) * 0.5f, SnappedStumpCells),
                seed = (int)AerialMath.Hash(thingIDNumber, l.other.thingIDNumber, 11),
                launchRot = parent.Rotation.AsInt,
            });
            var partners = links.Where(l => l.other != null && !plan.Kept.Contains(l.other.thingIDNumber)).Select(l => l.other).ToList();
            foreach (CompAerialAnchor p in partners)
            {
                p.links.RemoveAll(l => l.other == this);
                if (plan.Fallen.Any(f => f.Survivor == p.thingIDNumber) && p.Spawned)
                    p.fallen.Add(new FallenCord
                    {
                        wires = WiresBetween(p, this),
                        toward = Position,
                        length = Vector3.Distance(p.BasePoint, BasePoint) * 1.05f,
                        seed = (int)AerialMath.Hash(p.thingIDNumber, thingIDNumber, 7),
                    });
                // a cut half lying at the survivor stays (it is the survivor's own cable now). It keeps lying where it lies (its aim is the
                // cut point), but it now belongs to this pole's cell, like the cable that falls when a pole dies: a pole put up here takes
                // it back, and so does a link by hand (pass 12, played and reloaded: a span cut by a blast, then a mortar on its far pole;
                // the rebuilt pole never took that span back, because the cable still pointed at the cut seven cells away)
                foreach (FallenCord f in p.fallen)
                    if (f.cutPartner == thingIDNumber)
                    {
                        if (float.IsNaN(f.towardX)) { f.towardX = f.toward.x + 0.5f; f.towardZ = f.toward.z + 0.5f; }
                        f.cutPartner = -1;
                        f.toward = Position;
                    }
            }
            if (snapped.Count > 0) NotifyGroundedAtLaunch(snapped.Count);   // only a span that was up snaps
            // GS-1: spans to partners flying with us are kept. Cable lying at our foot is cleared either way: its
            // 'toward' cell is a map cell, meaningless after the ship lands somewhere else.
            links.RemoveAll(l => l.other == null || !plan.Kept.Contains(l.other.thingIDNumber));
            fallen.Clear();
            RM_MapComponent_Aerial comp = map?.GetComponent<RM_MapComponent_Aerial>();
            comp?.Deregister(this, map);
            // re-seed every former partner or its side stays net-less (design 2.2.3).
            foreach (CompAerialAnchor p in partners)
            {
                if (!plan.Reseed.Contains(p.thingIDNumber) || !p.Spawned) continue;
                if (!debugSkipReseed) Reseed(p);
                comp?.DirtyGround(p);
            }
            comp?.Notify_SpansChanged();
        }

        /// <summary>This anchor's spans as the take-off plans them (partner id, state; a dangling link is skipped). The launch
        /// dialog (LaunchWireWarning) reads the same list.</summary>
        public List<(int, SpanState)> LaunchSpans() => links.Where(l => l.other != null).Select(l => (l.other.thingIDNumber, l.state)).ToList();

        /// <summary>GS-1 (decompiled 1.6, GravshipUtility.GenerateGravship): the engine sets generatingGravship and
        /// Current.Game.Gravship, then despawns every ship thing with DestroyMode.WillReplace and respawns the SAME
        /// instances on landing. Non-null only inside that despawn loop, with the setting on: the anchor ids aboard.</summary>
        private static HashSet<int> GravshipAboardIds()
        {
            if (!GravshipUtility.generatingGravship) return null;     // the keep-wires setting decides only spans ABOARD (PlanRemoval)
            Gravship g = Current.Game?.Gravship;
            if (g == null) return null;
            if (aboardCacheFor != g)
            {
                aboardCacheFor = g;
                aboardCache = new HashSet<int>(g.Things.Where(t => Of(t) != null).Select(t => t.thingIDNumber));
            }
            return aboardCache;
        }

        /// <summary>The ship's halves of spans that snapped at launch, while the ship flies: `toward` holds the OFFSET to the
        /// partner left behind. Laid as fallen cable at landing (PostSwapMap). Saved: a flight can be saved.</summary>
        private List<FallenCord> launchSnapped = new List<FallenCord>();
        /// <summary>How much cable the ship keeps of a snapped span, in cells (the rest stays with the ground anchor).</summary>
        public const float SnappedStumpCells = 4f;
        public int LaunchSnappedCount => launchSnapped.Count;

        private static Gravship aboardCacheFor;
        private static HashSet<int> aboardCache;
        private static int groundedMessageTick = -1;

        private static void NotifyGroundedAtLaunch(int n)
        {
            int now = Find.TickManager?.TicksGame ?? 0;
            if (groundedMessageTick == now) return;     // one message per launch, not one per anchor
            groundedMessageTick = now;
            Messages.Message("Overhead wires from the ship to anchors on the ground snapped at launch.", MessageTypeDefOf.NegativeEvent, false);
        }

        /// <summary>GS-1: called once every ship thing has landed (GravshipPlacementUtility.PostSwapMap); both ends of a
        /// kept span now stand on the new map, so the nets are rebuilt and the spans redrawn.</summary>
        public override void PostSwapMap()
        {
            base.PostSwapMap();
            if (!Spawned) return;
            // the ship's half of each span that snapped at launch hangs from this anchor and lies toward where its partner stood,
            // rotated if the gravship landed turned (polish 2026-11-24)
            foreach (FallenCord f in launchSnapped)
            {
                int dx = f.toward.x, dz = f.toward.z;
                if (f.launchRot >= 0) (dx, dz) = AerialMath.RotateOffset(dx, dz, parent.Rotation.AsInt - f.launchRot);
                IntVec3 t = Position + new IntVec3(dx, 0, dz);
                f.toward = new IntVec3(Mathf.Clamp(t.x, 0, Map.Size.x - 1), 0, Mathf.Clamp(t.z, 0, Map.Size.z - 1));
                f.launchRot = -1;
                fallen.Add(f);
            }
            bool snapped = launchSnapped.Count > 0;
            launchSnapped.Clear();
            if (snapped) { RM_MapComponent_Aerial c0 = Map.GetComponent<RM_MapComponent_Aerial>(); c0?.DirtyGround(this); c0?.Notify_SpansChanged(); }
            links.RemoveAll(l => l.other == null || l.other.parent.Destroyed);
            if (links.Count == 0) return;
            Reseed(this);
            RM_MapComponent_Aerial comp = Map.GetComponent<RM_MapComponent_Aerial>();
            comp?.DirtyGround(this);
            comp?.Notify_SpansChanged();
        }

        /// <summary>A6: this anchor's auto-link was still queued at save time (written on save, read back on load).</summary>
        private bool autoLinkPendingSaved;

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Collections.Look(ref links, "rmAerialLinks", LookMode.Deep);
            Scribe_Collections.Look(ref fallen, "rmAerialFallen", LookMode.Deep);
            Scribe_Collections.Look(ref launchSnapped, "rmAerialLaunchSnapped", LookMode.Deep);
            if (Scribe.mode == LoadSaveMode.Saving)
                autoLinkPendingSaved = parent.Spawned && (parent.Map.GetComponent<RM_MapComponent_Aerial>()?.IsAutoLinkPending(this) ?? false);
            Scribe_Values.Look(ref autoLinkPendingSaved, "rmAerialAutoLinkPending", false);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                links ??= new List<SpanLink>();
                fallen ??= new List<FallenCord>();
                launchSnapped ??= new List<FallenCord>();
                links.RemoveAll(l => l == null || l.other == null);
            }
        }

        public static void Reseed(CompAerialAnchor a)
        {
            if (a == null || !a.Spawned || a.PowerComp == null) return;
            a.Map.powerNetManager.Notfiy_TransmitterTransmitsPowerNowChanged(a.PowerComp);
        }

        // ------------------------------------------------------------------ topology changes (all re-seed both ends)
        public static LinkVerdict Verdict(CompAerialAnchor a, Thing b) => Verdict(a, b, out _);

        /// <summary>The verdict of a "Link wire" click from <paramref name="a"/> onto <paramref name="b"/>, and what an Ok click
        /// does: a new span, or the cut span between the two put back up (AerialMath.LinkClick; owner, station 48, 2026-12-01).</summary>
        public static LinkVerdict Verdict(CompAerialAnchor a, Thing b, out LinkAct act)
        {
            act = LinkAct.Refuse;
            // GPT source read 2026-10-06 A5: either end destroyed while the targeter was open
            if (a == null || !a.Spawned || b == null || !b.Spawned) return LinkVerdict.Gone;
            // GPT review 2026-10-08 #16: a span never joins two maps (LivePartners would ignore it, leaving a dead slot)
            if (a.Map != b.Map) return LinkVerdict.Gone;
            CompAerialAnchor bb = Of(b);
            AnchorInfo bi = bb != null ? bb.Info() : new AnchorInfo { Id = b.thingIDNumber, X = b.Position.x, Z = b.Position.z, Faction = FactionKey(b), IsAnchor = false };
            bool cutBetween = bb != null && a.LinkTo(bb)?.state == SpanState.Cut && bb.LinkTo(a) != null;
            act = AerialMath.LinkClick(a.Info(), bi, a.Range, cutBetween, out LinkVerdict v);
            return v;
        }

        /// <param name="byHand">The Link wire button (the player's own act): when AerialSettings.wireWorkIsJob is on, places a
        /// Planned wire (carries no power until a colonist finishes stringing it); when off, acts at once. Each end also coils
        /// every broken wire it holds whose partner is gone (AerialMath.CordsTakenByLink; owner, walk of 0.3.0 station 48, 2026-12-01).
        /// Auto-link passes false and strings immediately as part of pole construction.</param>
        public static LinkVerdict TryLink(CompAerialAnchor a, Thing target, bool byHand = false)
        {
            CompAerialAnchor existingB = Of(target);
            if (a != null && existingB != null && a.LinkTo(existingB)?.state == SpanState.Unlinking)
            {
                CancelWireOrder(a, existingB);
                return LinkVerdict.Ok;
            }
            LinkVerdict v = Verdict(a, target, out LinkAct act);
            if (v != LinkVerdict.Ok) return v;
            CompAerialAnchor b = Of(target);
            bool useJob = byHand && ShockRule.WireWorkUsesJob(AerialSettings.wireWorkIsJob);
            if (act == LinkAct.Restore)
            {
                if (useJob)
                {
                    Restringing.SetDesignated(a.parent, true);
                    return v;
                }
                // the old severed pole: the cut span goes back up as one good span and its fallen halves go (Restring), then the
                // rejoin rule takes down any other cut span whose ends this joins again
                if (!Restring(a, b)) return LinkVerdict.AlreadyLinked;
                a.CoilCords(AerialMath.CordsTakenByLink(byHand, a.Info(), a.Cords()));
                b.CoilCords(AerialMath.CordsTakenByLink(byHand, b.Info(), b.Cords()));
                ClearRejoinedCuts(a);
                return v;
            }
            int now = Find.TickManager.TicksGame;
            SpanState initialState = AerialMath.OrderLink(false, SpanState.Up, useJob, !byHand) ?? SpanState.Up;
            if (initialState == SpanState.Up)
            {
                // a link by hand clears each end's broken wires of dead partners; any link takes the cable that fell toward this very
                // anchor (the one being strung again)
                a.CoilCords(AerialMath.CordsTakenByLink(byHand, a.Info(), a.Cords()));
                b.CoilCords(AerialMath.CordsTakenByLink(byHand, b.Info(), b.Cords()));
                a.fallen.RemoveAll(f => f.cutPartner == -1 && f.toward == b.Position);
                b.fallen.RemoveAll(f => f.cutPartner == -1 && f.toward == a.Position);
            }
            a.links.Add(new SpanLink { other = b, state = initialState, changedTick = now });
            b.links.Add(new SpanLink { other = a, state = initialState, changedTick = now });
            Changed(a, b);
            ClearRejoinedCuts(a);
            return v;
        }

        /// <summary>GSS 0.4.0 (bar link_is_colonist_job): finish a planned wire link job; brings the span Up so power flows.</summary>
        public static bool CompletePlannedLink(CompAerialAnchor a, CompAerialAnchor b)
        {
            if (a == null || b == null) return false;
            SpanLink la = a.LinkTo(b), lb = b.LinkTo(a);
            if (la == null || lb == null) return false;
            SpanState? next = AerialMath.CompleteLink(la.state);
            if (next == null) return false;
            if (a.Spawned && a.Map.roofGrid.Roofed(a.Position) || b.Spawned && b.Map.roofGrid.Roofed(b.Position)) return false;
            int now = Find.TickManager.TicksGame;
            la.state = lb.state = SpanState.Up;
            la.hp = lb.hp = SpanLink.SpanMaxHp;
            la.changedTick = lb.changedTick = now;
            a.CoilCords(AerialMath.CordsTakenByLink(true, a.Info(), a.Cords()));
            b.CoilCords(AerialMath.CordsTakenByLink(true, b.Info(), b.Cords()));
            a.fallen.RemoveAll(f => f.cutPartner == -1 && f.toward == b.Position);
            b.fallen.RemoveAll(f => f.cutPartner == -1 && f.toward == a.Position);
            Changed(a, b);
            ClearRejoinedCuts(a);
            return true;
        }

        /// <summary>GSS 0.4.0 (bar unlink_is_colonist_job): player unlink order. Delegates to <see cref="Unlink(CompAerialAnchor, CompAerialAnchor, bool)"/>
        /// with instant=false so wireWorkIsJob governs whether an Up span waits for a colonist or comes down at once.</summary>
        public static bool OrderUnlink(CompAerialAnchor a, CompAerialAnchor b) => Unlink(a, b, instant: false);

        /// <summary>GSS 0.4.0 (bars link_is_colonist_job, unlink_is_colonist_job): cancel a pending link or unlink order
        /// between <paramref name="a"/> and <paramref name="b"/>. A Planned link is removed cleanly; a pending Unlink reverts
        /// to Up without dropping power.</summary>
        public static bool CancelWireOrder(CompAerialAnchor a, CompAerialAnchor b)
        {
            if (a == null || b == null) return false;
            SpanLink la = a.LinkTo(b), lb = b.LinkTo(a);
            if (la == null || lb == null) return false;
            if (la.state == SpanState.Planned)
            {
                var (remove, _) = AerialMath.CancelLink(la.state);
                return remove && Unlink(a, b, instant: true);
            }
            SpanState? reverted = AerialMath.CancelUnlink(la.state);
            if (reverted != null)
            {
                la.state = lb.state = reverted.Value;
                la.changedTick = lb.changedTick = Find.TickManager.TicksGame;
                WireOrders.SyncDesignation(a);
                WireOrders.SyncDesignation(b);
                a.Map?.GetComponent<RM_MapComponent_Aerial>()?.Notify_SpansChanged();
                return true;
            }
            return false;
        }

        /// <summary>RIMMANDRAKE_CLEAR_CUT_SPAN_WHEN_NEW_LINKS_REJOIN_ITS_ENDS (owner, walk of 0.3.0, 2026-12-01: "Linking should
        /// have repaired the old lines."). After a link: each cut span whose two ends up spans now join is taken down the way an
        /// unlink takes it down, so its fallen halves, their sparks and their shock contacts go. The decision is
        /// AerialMath.CutSpansRejoined; this walks the anchors <paramref name="a"/> reaches by up spans and acts on the answer.</summary>
        private static void ClearRejoinedCuts(CompAerialAnchor a)
        {
            if (!AerialSettings.rejoinClearsCut || a?.Map == null) return;
            var reached = new Dictionary<int, CompAerialAnchor> { [a.thingIDNumber] = a };
            var queue = new Queue<CompAerialAnchor>();
            queue.Enqueue(a);
            var spans = new List<(int, int, SpanState)>();
            while (queue.Count > 0)
            {
                CompAerialAnchor x = queue.Dequeue();
                foreach (SpanLink l in x.links)
                {
                    CompAerialAnchor o = l.other;
                    if (o == null || !o.Spawned || o.Map != x.Map) continue;
                    spans.Add((x.thingIDNumber, o.thingIDNumber, l.state));
                    if (l.state == SpanState.Up && !reached.ContainsKey(o.thingIDNumber))
                    {
                        reached[o.thingIDNumber] = o;
                        queue.Enqueue(o);
                    }
                }
            }
            foreach ((int p, int q) in AerialMath.CutSpansRejoined(spans, a.thingIDNumber, AerialSettings.rejoinClearsCut))
                if (reached.TryGetValue(p, out CompAerialAnchor pa) && reached.TryGetValue(q, out CompAerialAnchor qa)) Unlink(pa, qa);
        }

        /// <summary>The broken wires lying round this anchor, as AerialMath reads them (CordInfo).</summary>
        internal List<CordInfo> Cords() =>
            fallen.Select(f => new CordInfo { Partner = f.cutPartner, AimX = f.AimX, AimZ = f.AimZ, TowardX = f.toward.x, TowardZ = f.toward.z }).ToList();

        /// <summary>Coil the fallen cords at these indices of <see cref="fallen"/> (the cable is coiled, not dropped): they leave
        /// the ground layer, and with them their sparks and shock contacts. Returns how many went.</summary>
        internal int CoilCords(List<int> idx)
        {
            if (idx == null || idx.Count == 0) return 0;
            int n = 0;
            foreach (int i in idx.Distinct().OrderByDescending(i => i))
                if (i >= 0 && i < fallen.Count) { fallen.RemoveAt(i); n++; }
            if (n > 0 && Spawned)
            {
                RM_MapComponent_Aerial comp = Map.GetComponent<RM_MapComponent_Aerial>();
                comp?.DirtyGround(this);
                comp?.Notify_SpansChanged();
            }
            return n;
        }

        public static bool Unlink(CompAerialAnchor a, CompAerialAnchor b, bool instant = false)
        {
            if (!instant && ShockRule.WireWorkUsesJob(AerialSettings.wireWorkIsJob))
            {
                SpanLink la = a.LinkTo(b), lb = b.LinkTo(a);
                if (la != null && lb != null)
                {
                    (bool remove, SpanState? next) = AerialMath.OrderUnlink(la.state, true);
                    if (!remove && next != null)
                    {
                        if (la.state == next.Value) return false;   // already ordered: it stays up until the colonist takes it down
                        la.state = lb.state = next.Value;
                        la.changedTick = lb.changedTick = Find.TickManager.TicksGame;
                        WireOrders.SyncDesignation(a);
                        WireOrders.SyncDesignation(b);
                        a.Map?.GetComponent<RM_MapComponent_Aerial>()?.Notify_SpansChanged();
                        return true;
                    }
                }
            }
            int n = a.links.RemoveAll(l => l.other == b) + b.links.RemoveAll(l => l.other == a);
            a.fallen.RemoveAll(f => f.cutPartner == b.thingIDNumber);
            b.fallen.RemoveAll(f => f.cutPartner == a.thingIDNumber);
            if (n > 0) Changed(a, b);
            return n > 0;
        }

        /// <summary>Part a span. dropHalves: each half falls from its anchor toward the cut point (explosion); false:
        /// both ends are coiled at the anchor (a roof built over an anchor).</summary>
        public static bool Cut(CompAerialAnchor a, CompAerialAnchor b, float atT, bool dropHalves)
        {
            SpanLink la = a.LinkTo(b), lb = b.LinkTo(a);
            if (la == null || lb == null || la.state == SpanState.Cut) return false;
            la.state = lb.state = SpanState.Cut;
            la.changedTick = lb.changedTick = Find.TickManager.TicksGame;
            la.hp = lb.hp = 0f;
            if (dropHalves)
            {
                Vector3 cut = Vector3.Lerp(a.BasePoint, b.BasePoint, Mathf.Clamp01(atT));
                var cell = new IntVec3(Mathf.FloorToInt(cut.x), 0, Mathf.FloorToInt(cut.z));
                a.fallen.Add(new FallenCord { wires = WiresBetween(a, b), toward = cell, towardX = cut.x, towardZ = cut.z, length = Vector3.Distance(a.BasePoint, cut) * 1.05f, seed = (int)AerialMath.Hash(a.thingIDNumber, b.thingIDNumber, 11), cutPartner = b.thingIDNumber });
                b.fallen.Add(new FallenCord { wires = WiresBetween(a, b), toward = cell, towardX = cut.x, towardZ = cut.z, length = Vector3.Distance(b.BasePoint, cut) * 1.05f, seed = (int)AerialMath.Hash(b.thingIDNumber, a.thingIDNumber, 11), cutPartner = a.thingIDNumber });
            }
            Changed(a, b);
            return true;
        }

        public static bool Restring(CompAerialAnchor a, CompAerialAnchor b)
        {
            SpanLink la = a.LinkTo(b), lb = b.LinkTo(a);
            if (la == null || lb == null || la.state == SpanState.Up) return false;
            if (a.Map.roofGrid.Roofed(a.Position) || b.Map.roofGrid.Roofed(b.Position)) return false;
            la.state = lb.state = SpanState.Up;
            la.hp = lb.hp = SpanLink.SpanMaxHp;
            la.changedTick = lb.changedTick = Find.TickManager.TicksGame;
            a.fallen.RemoveAll(f => f.cutPartner == b.thingIDNumber);
            b.fallen.RemoveAll(f => f.cutPartner == a.thingIDNumber);
            Changed(a, b);
            return true;
        }

        private static void Changed(CompAerialAnchor a, CompAerialAnchor b)
        {
            // a re-string or wire order outlives no span change
            foreach (CompAerialAnchor x in new[] { a, b })
            {
                if (x?.parent != null && x.Spawned && !Restringing.HasCut(x)) Restringing.SetDesignated(x.parent, false);
                if (x?.parent != null && x.Spawned && !Retracting.HasBrokenWires(x)) Retracting.SetDesignated(x.parent, false);
                if (x != null) WireOrders.SyncDesignation(x);
            }
            foreach (int id in AerialMath.ReseedOnLinkChange(a.thingIDNumber, b.thingIDNumber))
                Reseed(id == a.thingIDNumber ? a : b);
            RM_MapComponent_Aerial comp = a.Map?.GetComponent<RM_MapComponent_Aerial>();
            if (comp == null) return;
            comp.DirtyGround(a);
            comp.DirtyGround(b);
            comp.Notify_SpansChanged();
        }

        // ------------------------------------------------------------------ UX (design 2.4)
        public override IEnumerable<Gizmo> CompGetGizmosExtra()
        {
            foreach (Gizmo g in base.CompGetGizmosExtra()) yield return g;
            if (Faction != Faction.OfPlayer) yield break;
            bool pipe = Kind == AerialLineKind.Pipe;
            yield return new Command_Action
            {
                defaultLabel = pipe ? "Link pipe span" : "Link wire",
                defaultDesc = pipe
                    ? "Hang an overhead pipe from this pole to another of your pipe poles within " + Range.ToString("0") +
                      " cells. The span crosses pits, trenches and canals; it is not walkable. The poles must stand under open sky."
                    : "String an overhead wire from this anchor to another of your masts or brackets within " +
                      Range.ToString("0") + " cells. Linked anchors share one power grid. Wires may pass over roofed rooms; the anchors themselves must stand under open sky." +
                      " Click an anchor whose wire to this one was cut to put that wire back up.",
                icon = IconLink,
                action = () => Find.Targeter.BeginTargeting(new TargetingParameters
                {
                    canTargetBuildings = true, canTargetPawns = false, canTargetItems = false, mapObjectTargetsMustBeAutoAttackable = false,
                    validator = t => Of(t.Thing) != null && Verdict(this, t.Thing) == LinkVerdict.Ok,
                }, t =>
                {
                    LinkVerdict v = t.Thing != null ? TryLink(this, t.Thing, byHand: true) : LinkVerdict.NotAnchor;
                    if (v != LinkVerdict.Ok) Messages.Message("Cannot link: " + VerdictText(v, Kind), parent, MessageTypeDefOf.RejectInput, false);
                    else SoundDefOf.Tick_High.PlayOneShotOnCamera();
                }),
                // a full anchor that holds a cut span stays enabled: its old severed pole is still a target (the span is restored)
                Disabled = links.Count >= MaxLinks && !links.Any(l => l.state == SpanState.Cut && l.other != null),
                disabledReason = "All " + MaxLinks + " insulators are in use.",
            };
            // owner, walk of 0.3.0 station 48, 2026-12-01: "Unlink button should remain even on a lone pole if it has broken wires
            // hanging, so it can be used to undo them." A dead partner leaves no link behind (PostDeSpawn), only its fallen wires.
            if (AerialMath.ShowUnlink(Info(), Cords()))
            {
                yield return new Command_Action
                {
                    defaultLabel = pipe ? "Unlink pipe span" : "Unlink wire",
                    defaultDesc = pipe
                        ? "Take down one pipe span: click the pole at its other end (it is lowered and stacked, not dropped). Click a fallen pipe, or this pole, to clear the pipes of a pole that is gone."
                        : "Take down one wire: click the anchor at its other end. A cut wire's fallen halves go with it (the cable is coiled, not dropped)." +
                          " A wire whose far anchor is gone: click where it lies, or where that anchor stood; click this anchor to clear them all.",
                    icon = IconUnlink,
                    // owner, walk of 0.3.0 station 48, 2026-12-01: "Unlink Wire then needs to be improved so that you can click on the
                    // old severed pole and the dangerous wires vanish". It was a menu at the cursor; a click on the pole only closed it.
                    // A broken wire of a dead partner has no pole to click: the ground where it lies, or this anchor itself, is the target.
                    action = () => Find.Targeter.BeginTargeting(new TargetingParameters
                    {
                        canTargetBuildings = true, canTargetPawns = false, canTargetItems = false, mapObjectTargetsMustBeAutoAttackable = false,
                        canTargetLocations = true,
                        validator = t => (Of(t.Thing) is CompAerialAnchor o && o != this && AerialMath.UnlinkClick(Info(), o.Info()))
                                         || AerialMath.UnlinkCordClick(Info(), Cords(), t.Cell.x, t.Cell.z).Count > 0,
                    }, t =>
                    {
                        if (Of(t.Thing) is CompAerialAnchor o && o != this && AerialMath.UnlinkClick(Info(), o.Info()))
                        {
                            if (Unlink(this, o)) SoundDefOf.Tick_Low.PlayOneShotOnCamera();
                        }
                        else if (CoilCords(AerialMath.UnlinkCordClick(Info(), Cords(), t.Cell.x, t.Cell.z)) > 0) SoundDefOf.Tick_Low.PlayOneShotOnCamera();
                    }),
                };
                yield return new Command_Action
                {
                    defaultLabel = "Unlink all",
                    defaultDesc = "Take down every wire on this anchor, and clear every broken wire lying here whose far anchor is gone.",
                    icon = IconUnlink,
                    action = () => { foreach (CompAerialAnchor o in links.Select(l => l.other).Where(o => o != null).ToList()) Unlink(this, o); CoilCords(AerialMath.OrphanCords(Info(), Cords())); },
                };
            }
            if (links.Any(l => AerialMath.SpanHasPendingOrder(l.state) && l.other != null))
            {
                yield return new Command_Action
                {
                    defaultLabel = "Cancel wire order",
                    defaultDesc = "Cancel every pending wire link or unlink order on this anchor. Planned wires vanish; pending unlinks stay up and keep carrying power.",
                    icon = IconUnlink,
                    action = () =>
                    {
                        foreach (CompAerialAnchor o in links.Where(l => AerialMath.SpanHasPendingOrder(l.state) && l.other != null).Select(l => l.other).ToList())
                            CancelWireOrder(this, o);
                    },
                };
            }
            if (Retracting.HasBrokenWires(this))
            {
                bool retractMarked = Retracting.Designated(parent);
                yield return new Command_Action
                {
                    defaultLabel = retractMarked ? "Cancel retract" : "Safely retract wires",
                    defaultDesc = retractMarked
                        ? "Take the retract order off this anchor."
                        : "Order a constructor to walk to this anchor and safely wind every broken wire back to it (works even when the far pole is out of reach, destroyed, or flown away). The constructor is not shocked by those wires.",
                    icon = IconRetract,
                    action = () => Retracting.OrderRetract(this),
                };
            }
            if (links.Any(l => l.state == SpanState.Cut && l.other != null))
            {
                // owner by card 2026-10-15 ("Make it a colonist job"): the gizmo marks the anchor; a constructor does the work
                bool marked = Restringing.Designated(parent);
                yield return new Command_Action
                {
                    defaultLabel = marked ? "Cancel re-string" : "Re-string cut wires",
                    defaultDesc = marked
                        ? "Take the re-string order off this anchor."
                        : "Order a constructor to walk to the cut, haul the fallen halves back up and splice them (both anchors must be under open sky).",
                    icon = IconLink,
                    action = () => Restringing.SetDesignated(parent, !Restringing.Designated(parent)),
                };
            }
            if (Find.Selector.NumSelected > 1)
            {
                yield return new Command_Action
                {
                    defaultLabel = "Auto-link selected",
                    defaultDesc = "Link the selected anchors with the shortest wires in range, as many as their free insulators allow. With few insulators some anchors may stay unlinked.",
                    icon = IconLink,
                    action = AutoLinkSelected,
                };
            }
        }

        private static int autoLinkFrame = -1;

        /// <summary>Kruskal over the selection (AerialMath.MinimumSpanningLinks). A merged gizmo fires once per selected
        /// building, so it runs once per frame.</summary>
        private static void AutoLinkSelected()
        {
            if (autoLinkFrame == Time.frameCount) return;
            autoLinkFrame = Time.frameCount;
            List<CompAerialAnchor> sel = Find.Selector.SelectedObjects.OfType<Thing>().Select(Of)
                .Where(b => b != null && b.Spawned && b.Faction == Faction.OfPlayer).ToList();   // GPT read A4: never string someone else's anchors
            var byId = sel.ToDictionary(b => b.thingIDNumber);
            // phase 4: one spanning forest per kind, each at its own range (a pipe pole never links to a power mast)
            foreach ((int a, int b) in AutoLinkPairs(sel))
                TryLink(byId[a], byId[b].parent, byHand: true);
        }

        /// <summary>The pairs "Auto-link selected" strings: one spanning forest per kind, each at its own range.</summary>
        internal static List<(int, int)> AutoLinkPairs(IEnumerable<CompAerialAnchor> sel)
        {
            var pairs = new List<(int, int)>();
            foreach (IGrouping<AerialLineKind, CompAerialAnchor> g in sel.GroupBy(s => s.Kind))
                foreach ((int a, int b) in AerialMath.MinimumSpanningLinks(g.Select(s => s.Info()).ToList(), AerialLineProfiles.RangeFor(g.Key)))
                    pairs.Add((a, b));
            return pairs;
        }

        public static string VerdictText(LinkVerdict v) => VerdictText(v, AerialLineKind.Power);

        public static string VerdictText(LinkVerdict v, AerialLineKind kind)
        {
            switch (v)
            {
                case LinkVerdict.OutOfRange: return "too far (longest " + AerialLineProfiles.Noun(kind) + " " + AerialLineProfiles.RangeFor(kind).ToString("0") + " cells).";
                case LinkVerdict.WrongKind: return "overhead pipe and power wire never share poles: pipe poles link only to pipe poles.";
                case LinkVerdict.Foreign: return "that belongs to someone else. Linking would merge their grid with yours; use a power-tap clamp.";
                case LinkVerdict.NotAnchor: return kind == AerialLineKind.Pipe ? "pipe spans only hang between pipe poles." : "wires only run between masts and wall brackets.";
                case LinkVerdict.FullA: return "this anchor has no free insulator.";
                case LinkVerdict.FullB: return "that anchor has no free insulator.";
                case LinkVerdict.Roofed: return "an anchor under a roof cannot hold a wire.";
                case LinkVerdict.AlreadyLinked: return "already linked.";
                case LinkVerdict.Self: return "an anchor cannot link to itself.";
                case LinkVerdict.Gone: return "that anchor is gone.";
                default: return v.ToString();
            }
        }

        /// <summary>The first thing a person standing under this pole would remark on, as the tail of its key.</summary>
        private string PaneState()
        {
            if (links.Any(l => l.state == SpanState.Cut)) return "Cut";
            if (fallen.Count > 0) return "Down";
            if (links.Any(l => AerialMath.SpanHasPendingOrder(l.state))) return "Waiting";
            int up = links.Count(l => AerialMath.SpanIsPhysicallyUp(l.state));
            if (up == 0) return "Bare";
            return up >= MaxLinks ? "Full" : "Strung";
        }

        // ONE_CLICK_KEYS: RM_GSS_Pane_Mast_*
        public override string CompInspectStringExtra()
        {
            string s = base.CompInspectStringExtra();
            string mine = ("RM_GSS_Pane_Mast_" + PaneState() + (Kind == AerialLineKind.Pipe ? "_Pipe" : "_Power")).Translate().Resolve();
            return s.NullOrEmpty() ? mine : s + "\n" + mine;
        }

        public override IEnumerable<StatDrawEntry> SpecialDisplayStats()
        {
            int up = links.Count(l => AerialMath.SpanIsPhysicallyUp(l.state)), cut = links.Count(l => l.state == SpanState.Cut);
            int planned = links.Count(l => l.state == SpanState.Planned), unlinking = links.Count(l => l.state == SpanState.Unlinking);
            if (Kind == AerialLineKind.Pipe)
                yield return RM_PaneText.Row(parent, "RM_GSS_Card_Pipes_Label".Translate(), "RM_GSS_Card_Pipes_Value".Translate(up, MaxLinks),
                    "RM_GSS_Card_Pipes_Report".Translate(), 0);
            else
                yield return RM_PaneText.Row(parent, "RM_GSS_Card_Wires_Label".Translate(), "RM_GSS_Card_Wires_Value".Translate(up, MaxLinks),
                    "RM_GSS_Card_Wires_Report".Translate(), 0);
            if (Kind == AerialLineKind.Power && up > 0 && Spawned && AerialSettings.enabled && AerialSettings.galeBreaksWires && AerialSettings.galeBreakStrength > 0f)
                yield return RM_PaneText.Row(parent, "RM_GSS_Card_Gale_Label".Translate(), ("RM_GSS_Card_Gale_" + GaleWords()).Translate(), "RM_GSS_Card_Gale_Report".Translate(), 1);
            if (planned > 0) yield return RM_PaneText.Row(parent, "RM_GSS_Card_Planned_Label".Translate(), planned.ToString(), "RM_GSS_Card_Planned_Report".Translate(), 2);
            if (unlinking > 0) yield return RM_PaneText.Row(parent, "RM_GSS_Card_Unlinking_Label".Translate(), unlinking.ToString(), "RM_GSS_Card_Unlinking_Report".Translate(), 3);
            if (cut > 0) yield return RM_PaneText.Row(parent, "RM_GSS_Card_Cut_Label".Translate(), cut.ToString(), "RM_GSS_Card_Cut_Report".Translate(), 4);
            if (fallen.Count > 0) yield return RM_PaneText.Row(parent, "RM_GSS_Card_Down_Label".Translate(), fallen.Count.ToString(), "RM_GSS_Card_Down_Report".Translate(), 5);
        }

        /// <summary>How the wires here stand to the wind that blows now: the words of the one a gale would take first (GaleRule.Words).</summary>
        public string GaleWords()
        {
            RM_MapComponent_Aerial comp = Map?.GetComponent<RM_MapComponent_Aerial>();
            if (comp == null) return "Safe";
            double worst = -1, lee = 0;
            foreach (SpanLink l in links)
            {
                if (l.other == null || !l.other.Spawned || !AerialMath.SpanIsPhysicallyUp(l.state)) continue;
                double e = comp.GaleExposure(this, l.other, out double s);
                if (e > worst) { worst = e; lee = s; }
            }
            return GaleRule.Words(worst, lee);
        }

        public override void PostDrawExtraSelectionOverlays()
        {
            base.PostDrawExtraSelectionOverlays();
            float r = Mathf.Min(Range, GenRadial.MaxRadialPatternRadius - 0.01f);
            GenDraw.DrawRadiusRing(Position, r);
        }
    }
}
