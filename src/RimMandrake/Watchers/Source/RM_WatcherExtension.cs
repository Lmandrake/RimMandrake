using System.Collections.Generic;
using Verse;

namespace RimMandrake.Watchers
{
    /// <summary>
    /// WATCHER_CREATURES_MOD_1, design §3. Put this on a race ThingDef to make it a watcher; the
    /// comp is injected by RM_WatcherStartup, so a member writes XML only. Every number here is a
    /// per-member value; the Mod Settings scale the radius and the delay for all members at once.
    /// </summary>
    public class RM_WatcherExtension : DefModExtension
    {
        /// <summary>The one medium it lives in (owner ruling, Q9). Empty = no medium lock (a cover
        /// watcher, hides anywhere). A member whose medium comes from another mod lists it with
        /// MayRequire; if that mod is absent the list is empty and the lock falls away.</summary>
        public List<TerrainDef> mediumTerrains = new List<TerrainDef>();

        /// <summary>A pawn that is not its own kind this close makes it hide (ruled flinch cue).</summary>
        public float flinchRadius = 6f;

        /// <summary>How far it looks for a pawn to turn and face.</summary>
        public float watchRadius = 14f;

        /// <summary>How long it stays under once hidden, before it may peek out again.</summary>
        public IntRange hideTicks = new IntRange(2500, 7500);

        /// <summary>The hediff that hides it. Must carry HediffComp_Invisibility with
        /// visibleToPlayer false, or it is not hidden at all.</summary>
        public HediffDef hiddenHediff;

        /// <summary>The Thing left on its cell while hidden (an RM_WatcherSign).</summary>
        public ThingDef signDef;

        /// <summary>A watch bout ends after this long so the think tree can re-decide (eat, sleep).</summary>
        public int maxWatchTicks = 2500;

        /// <summary>Chance a think-tree pass skips the watch and wanders on its medium instead.</summary>
        public float wanderChance = 0.15f;

        /// <summary>The fragility ceiling (owner ruling 2026-10-08: "Should take almost no damage to destroy them"). The startup audit
        /// logs an error when an adult of the race would survive more than this much damage (150 x race baseHealthScale).</summary>
        public float maxLethalDamage = 5f;

        /// <summary>What it leaves when it dies (owner ruling 2026-10-08: "Remains are of highly dubious value and kind of sad"). Set: the
        /// corpse is replaced by remainsCount of this item. Null: the ordinary corpse stays. Every member owes one (its death asset).</summary>
        public ThingDef remainsDef;

        public int remainsCount = 1;

        /// <summary>Extra items that ride the remains (owner 2026-10-08: the piinnok's remains carry its biosilica). Spawned with the
        /// remains when the corpse is swapped, only when remainsDef is set. Write each as <c>&lt;Def MayRequire="pkg"&gt;n&lt;/Def&gt;</c>; an entry
        /// whose mod is absent resolves to a null def and is skipped.</summary>
        public List<ThingDefCountClass> remainsCarries = new List<ThingDefCountClass>();

        /// <summary>Hidden and this hungry: it comes up so it can feed.</summary>
        public float emergeWhenFoodBelow = 0.25f;

        public float puffScale = 0.6f;

        /// <summary>Optional (empty = off, as every member but the Stillsand's piinnok): the folder of the eye's layer pictures (Base, Shine,
        /// Iris, Pupil, Glint, Lid_1..Lid_8, Dimple, Run). With it and render tree RM_WatcherEyeTree the member is a watching eye drawn by
        /// RM_WatcherEyeDraw: the dome stays put and the pupil follows what it watches; hiding is a lid, a sinking dome and a dimple.
        /// Such a member's signDef should draw nothing (the dimple is the eye's own layer) and its puffScale should be 0.</summary>
        public string eyeTexPath;

        /// <summary>The optional non-body flinch cues (gas, heat, fire, steam, shade, buried, light), owner ruling 2026-10-08.
        /// Null or an absent node = the member flinches from bodies only. See RM_WatcherCues.</summary>
        public RM_WatcherCues cues;

        public bool HasMedium => !mediumTerrains.NullOrEmpty();

        public bool IsMedium(TerrainDef t)
        {
            return !HasMedium || (t != null && mediumTerrains.Contains(t));
        }

        public override IEnumerable<string> ConfigErrors()
        {
            foreach (string e in base.ConfigErrors())
            {
                yield return e;
            }
            foreach (string err in RM_WatcherKernel.ConfigErrors(hiddenHediff != null, signDef != null,
                signDef != null && typeof(RM_WatcherSign).IsAssignableFrom(signDef.thingClass), flinchRadius, watchRadius,
                hideTicks.min, hideTicks.max, maxWatchTicks, wanderChance, emergeWhenFoodBelow, maxLethalDamage))
            {
                yield return "RM_WatcherExtension: " + err;
            }
            if (remainsDef != null && remainsCount <= 0)
            {
                yield return "RM_WatcherExtension: remainsCount must be positive when remainsDef is set";
            }
            if (cues != null)
            {
                foreach (string err in cues.ConfigErrors())
                {
                    yield return "RM_WatcherExtension: " + err;
                }
            }
        }
    }
}
