using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.MovingDunes
{
    /// <summary>
    /// A stack the dune swallowed — MOVING_DUNES_DESIGN.md §3 "Burial of items".
    ///
    /// Why a container at all, rather than leaving the item where it is and letting
    /// <c>hideAtSnowOrSandDepth</c> hide it: a hidden-but-present item stays selectable,
    /// haulable, reservable and deteriorating. That reads as a rendering bug, not as
    /// burial. Despawning the stack into a ThingOwner gets the pause on deterioration
    /// for free — <c>SteadyEnvironmentEffects</c> only walks things standing in cells —
    /// and makes the reveal a real event.
    ///
    /// The cache is an ITEM, not a building: a full-fillage edifice would zero its own
    /// cell's sand depth (<c>SandGrid.CanCoexistWithSand</c>), which would erode the very
    /// dune that made it and reveal it instantly.
    /// </summary>
    public class Thing_BuriedCache : ThingWithComps, IThingHolder
    {
        private ThingOwner innerContainer;

        /// <summary>Absolute tick this cache was created. Used only for the inspect
        /// string and for the oldest-first choice when a map is at its cache cap.</summary>
        public int buriedAtTick = -1;

        /// <summary>The covering this cache lies under: null for sand (the dune), or the id of a registered depth provider
        /// (DuneBurialUtility.RegisterDepthProvider), e.g. Ignition's ash. Saved; an old cache reads null and still reads sand.</summary>
        public string depthProvider;

        /// <summary>The ThingID of each buried thing, for a reader that cannot open the container (kept with the contents).</summary>
        public List<string> contentIds = new List<string>();

        public Thing_BuriedCache()
        {
            innerContainer = new ThingOwner<Thing>(this, oneStackOnly: false);
        }

        public ThingOwner GetDirectlyHeldThings()
        {
            return innerContainer;
        }

        public void GetChildHolders(List<IThingHolder> outChildren)
        {
            ThingOwnerUtility.AppendThingHoldersFromThings(outChildren, GetDirectlyHeldThings());
        }

        public int ContentsCount
        {
            get { return innerContainer.Count; }
        }

        public override void ExposeData()
        {
            base.ExposeData();
            Scribe_Deep.Look(ref innerContainer, "innerContainer", this);
            Scribe_Values.Look(ref buriedAtTick, "buriedAtTick", -1);
            Scribe_Values.Look(ref depthProvider, "depthProvider");
            if (Scribe.mode == LoadSaveMode.PostLoadInit && innerContainer == null)
            {
                innerContainer = new ThingOwner<Thing>(this, oneStackOnly: false);
            }
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                NoteContents();
            }
        }

        public override void SpawnSetup(Map map, bool respawningAfterLoad)
        {
            base.SpawnSetup(map, respawningAfterLoad);
            if (buriedAtTick < 0)
            {
                buriedAtTick = Find.TickManager.TicksGame;
            }
        }

        /// <summary>Takes a thing into the cache. The thing may be spawned (it is
        /// despawned into the container) or already loose in another holder.</summary>
        public bool Accept(Thing thing)
        {
            if (!RM_CacheKernel.Accepts(thing == null, thing != null && thing.Destroyed, thing == this))
            {
                return false;
            }
            // A spawned thing's holdingOwner is the MAP's ThingOwner, and ThingOwner
            // refuses to transfer to or from a map ("They must be spawned or despawned
            // manually", ThingOwner.cs:744) — so despawn first, always.
            if (thing.Spawned)
            {
                thing.DeSpawn();
            }
            bool took = thing.holdingOwner != null
                ? thing.holdingOwner.TryTransferToContainer(thing, innerContainer, thing.stackCount, RM_CacheKernel.MergeStacksInCache) > 0
                : innerContainer.TryAdd(thing, RM_CacheKernel.MergeStacksInCache);
            NoteContents();
            return took;
        }

        /// <summary>Rewrite contentIds from the container.</summary>
        public void NoteContents()
        {
            if (contentIds == null) contentIds = new List<string>();
            contentIds.Clear();
            if (innerContainer == null) return;
            for (int i = 0; i < innerContainer.Count; i++)
            {
                contentIds.Add(innerContainer[i].ThingID);
            }
        }

        /// <summary>Absorbs another cache's contents, then destroys it. Caches merge per
        /// cell so a drifting front cannot leave a stack of containers on one tile.</summary>
        public void Absorb(Thing_BuriedCache other)
        {
            if (other == null || other == this || other.Destroyed)
            {
                return;
            }
            other.innerContainer.TryTransferAllToContainer(innerContainer, RM_CacheKernel.MergeStacksInCache);
            NoteContents();
            buriedAtTick = RM_CacheKernel.AbsorbTick(buriedAtTick, other.buriedAtTick);
            other.Destroy();
        }

        public override void TickRare()
        {
            base.TickRare();
            if (!Spawned)
            {
                return;
            }
            if (!string.IsNullOrEmpty(depthProvider))
            {
                float pd, reveal;
                bool registered = DuneBurialUtility.TryProviderDepth(depthProvider, Map, Position, out pd, out reveal);
                if (RM_CacheKernel.ShouldRevealProvided(registered, pd, reveal))
                {
                    Reveal();
                }
                return;
            }
            RM_DuneMaterialDef material = DuneFieldRegistry.MaterialOn(Map);
            // A cache on a map that is no longer a dune field (the mod's biome binding
            // was removed, or the thing was carried to an ordinary map) must not become
            // a permanent one-way hole: it reveals on the vanilla reveal depth instead.
            if (RM_CacheKernel.ShouldReveal(Position.GetSandDepth(Map), material != null, material != null ? material.revealDepth : 0f))
            {
                Reveal();
            }
        }

        /// <summary>The erosion reveal: drop everything back onto the map and vanish.</summary>
        public void Reveal()
        {
            if (!Spawned)
            {
                return;
            }
            Map map = Map;
            IntVec3 pos = Position;
            // each stack comes back as itself: never onto a cell that holds a stack of the same def (a Near drop would merge
            // into it and retire the payload's ThingID); a stack with no such cell nearby stays buried for a later reveal
            for (int i = innerContainer.Count - 1; i >= 0; i--)
            {
                Thing t = innerContainer[i];
                ThingDef def = t.def;
                Thing dropped;
                innerContainer.TryDrop(t, pos, map, ThingPlaceMode.Near, out dropped, null,
                    c => c.GetFirstThing(map, def) == null);
            }
            NoteContents();
            if (innerContainer.Count > 0)
            {
                return;
            }
            Destroy();
        }

        public override void Destroy(DestroyMode mode = DestroyMode.Vanish)
        {
            Map map = Map;
            IntVec3 pos = Position;
            bool drop = innerContainer.Count > 0 && map != null && mode != DestroyMode.Vanish;
            base.Destroy(mode);
            if (drop)
            {
                innerContainer.TryDropAll(pos, map, ThingPlaceMode.Near);
            }
            innerContainer.ClearAndDestroyContentsOrPassToWorld();
        }

        public override string GetInspectString()
        {
            string text = base.GetInspectString();
            if (!text.NullOrEmpty())
            {
                text += "\n";
            }
            text += "RM_Dunes_CacheContents".Translate() + ": " + innerContainer.ContentsString.CapitalizeFirst();
            if (Spawned)
            {
                float pd, reveal;
                float shown = !string.IsNullOrEmpty(depthProvider) && DuneBurialUtility.TryProviderDepth(depthProvider, Map, Position, out pd, out reveal)
                    ? pd : Position.GetSandDepth(Map);
                text += "\n" + "RM_Dunes_CacheDepth".Translate(shown.ToStringPercent());
            }
            return text;
        }

        public override IEnumerable<Gizmo> GetGizmos()
        {
            foreach (Gizmo g in base.GetGizmos())
            {
                yield return g;
            }
            if (DebugSettings.ShowDevGizmos)
            {
                yield return new Command_Action
                {
                    defaultLabel = "DEV: Reveal cache",
                    action = Reveal,
                };
            }
        }
    }
}
