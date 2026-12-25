using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.ExplosiveKnockback
{
    /// <summary>
    /// The hook (design §4.1): prefix + postfix on DamageWorker.ExplosionDamageThing. The prefix records
    /// eligibility BEFORE the base fills damagedThings (GPT #2: the base adds the thing first, then reads
    /// ignoredThings, so a postfix alone cannot tell "already hit" from "hit now"); the postfix only ENQUEUES
    /// immutable blast data. Nothing is despawned inside the explosion's cell loop. The name matches FlowWorks
    /// review row F10's probe regex RM_Patch_\w*(Knockback|Blowback|Stagger) on purpose.
    /// </summary>
    [HarmonyPatch(typeof(DamageWorker), "ExplosionDamageThing")]
    [RimMandrake.Shared.PatchFeature("Explosive knockback", typeof(RimMandrakeExplosiveKnockbackSettings), "enabled")]
    public static class RM_Patch_DamageWorker_ExplosionKnockback
    {
        public static float ForceOf(DamageDef def)
        {
            if (def == null)
            {
                return 0f;
            }
            RM_KnockbackExtension ext = def.GetModExtension<RM_KnockbackExtension>();
            if (ext != null)
            {
                return ext.force;
            }
            return def.harmsHealth ? RimMandrakeExplosiveKnockbackSettings.unpatchedHarmfulPercent / 100f : 0f;
        }

        /// <summary>The blast's own throw cap (0 = the global maximum).</summary>
        public static int OwnCapOf(DamageDef def)
        {
            return def?.GetModExtension<RM_KnockbackExtension>()?.maxThrowCells ?? 0;
        }

        /// <summary>This blast's whole configuration (design §2.1 lookup order): projectile ThingDef, weapon ThingDef,
        /// DamageDef, then the unpatched setting. What the two ThingDefs hold depends on the route (GPT #7): a grenade =
        /// projectile + grenade item; a mortar = shell projectile + the mortar; a turret = projectile + its gun; a trap's
        /// own DoExplosion usually neither. Tune on the projectile; the weapon is a fallback.</summary>
        public static KbConfig ConfigOf(Explosion explosion, DamageDef def)
        {
            KbConfig c = KbLookup.Resolve(explosion?.projectile?.GetModExtension<RM_KnockbackExtension>()?.ToConfig(),
                explosion?.weapon?.GetModExtension<RM_KnockbackExtension>()?.ToConfig(),
                def?.GetModExtension<RM_KnockbackExtension>()?.ToConfig(),
                def != null && def.harmsHealth, RimMandrakeExplosiveKnockbackSettings.unpatchedHarmfulPercent / 100f);
            // fire at half off (sheet: "off: fire throws nothing"): a fire damage type's own patched force is switched off; a
            // projectile's or weapon's own tuning is that weapon's and stays
            if (RM_KnockbackMath.FireSwitchedOff(RimMandrakeExplosiveKnockbackSettings.fireAtHalf, c.source, def?.defName, def?.hediff?.defName))
            {
                c.force = 0f;
            }
            // blast power (owner card 2026-11-13, "Type x damage"): the resolved force x this explosion's own damage over its
            // type's reference damage. Every config here is a fresh copy (ToConfig / Resolve), so scaling it is safe.
            if (explosion != null)
            {
                float dmg = explosion.damAmount;
#if RM_PROOFS
                if (ProofPowerDamage.TryGetValue(explosion.thingIDNumber, out float pd))
                {
                    dmg = pd;
                }
#endif
                c.typeForce = c.force;
                c.damage = dmg;
                c.damageRatio = RM_KnockbackMath.DamageRatio(dmg, RefDamageOf(def),
                    RimMandrakeExplosiveKnockbackSettings.blastPowerRefPercent, RimMandrakeExplosiveKnockbackSettings.blastPowerFromDamage);
                c.force *= c.damageRatio;
            }
            return c;
        }

        /// <summary>A fire damage type: Flame, or any type that burns (Anomaly's ElectricalBurn inherits Flame's patch).</summary>
        public static bool IsFire(DamageDef def)
        {
            return def != null && RM_KnockbackMath.IsFireDamage(def.defName, def.hediff?.defName);
        }

        /// <summary>A damage type's reference damage for blast power: its extension's refDamage when set, else its own
        /// defaultDamage (Bomb 50, Flame 10, BombSuper 550). 0 = none (ratio 1).</summary>
        public static float RefDamageOf(DamageDef def)
        {
            if (def == null)
            {
                return 0f;
            }
            float own = def.GetModExtension<RM_KnockbackExtension>()?.refDamage ?? 0f;
            return own > 0f ? own : def.defaultDamage;
        }

        /// <summary>Shield capture (owner Q4): the pawn whose damage is being applied right now, and the shield that
        /// absorbed it. Set by the prefix, filled by RM_Patch_CompShield_RecordAbsorb, read and cleared by the postfix —
        /// TakeDamage runs synchronously inside ExplosionDamageThing, so nothing else can interleave.</summary>
        internal static Pawn shieldWatch;
        internal static CompShield shieldAbsorbed;

        public static void Prefix(DamageWorker __instance, Explosion explosion, Thing t, List<Thing> damagedThings,
            List<Thing> ignoredThings, out KbConfig __state)
        {
            __state = null;
            if (!RimMandrakeExplosiveKnockbackSettings.enabled || t == null || explosion == null)
            {
                return;
            }
            spareThing = null;
            // owner 2026-11-12: goods inside a closed container are "protected due to its enclosed nature": no blast damage
            // from any explosion (fire included), decided before the base applies it
            if (t.def.category == ThingCategory.Item && RM_MapComponent_Knockback.InClosedContainer(t, explosion.Map)
#if RM_PROOFS
                && !ProofNoContentsShield
#endif
                )
            {
                spareThing = t;
                spareFactor = 0f; // still queued below: Execute journals it held ("closed_container") and never throws it
            }
            KbConfig cfg = ConfigOf(explosion, __instance.def);
            if (cfg.force <= 0f)
            {
                return; // first-line exit: fire, EMP, smoke... cost nothing
            }
            if (t.def.category == ThingCategory.Mote || t.def.category == ThingCategory.Ethereal)
            {
                return;
            }
            if (damagedThings != null && damagedThings.Contains(t))
            {
                return;
            }
            if (ignoredThings != null && ignoredThings.Contains(t))
            {
                return;
            }
            // a closed container itself is thrown whole (owner 2026-11-12); every other building is not ours
            bool container = t is Building && RimMandrakeExplosiveKnockbackSettings.shoveClosedContainers
                && RM_KnockbackCompat.IsClosedContainer(t);
            if (!(t is Pawn) && !(t is Corpse) && t.def.category != ThingCategory.Item && !container)
            {
                return;
            }
            __state = cfg;
            shieldWatch = t as Pawn;
            shieldAbsorbed = null;
            // owner ruling 2026-11-12: a stack this blast WILL throw takes reduced blast damage, decided here, before the
            // base applies the damage, so a stack the full blast would destroy survives to scatter
            float pct = RimMandrakeExplosiveKnockbackSettings.thrownGoodsBlastDamagePercent;
            if (pct < 100f && t.def.category == ThingCategory.Item && RM_MapComponent_Knockback.ItemWillBeThrown(t, explosion, cfg))
            {
                spareThing = t;
                spareFactor = pct < 0f ? 0f : pct / 100f;
            }
        }

        /// <summary>The item whose blast damage is being scaled right now (set by the prefix, read by
        /// RM_Patch_Thing_SpareThrownGoods, cleared by the postfix; TakeDamage runs synchronously inside).</summary>
        internal static Thing spareThing;
#if RM_PROOFS
        /// <summary>Planted break (RM_KnockbackProof.Plant nocontentsshield): goods in a closed container take blast damage.</summary>
        internal static bool ProofNoContentsShield;
#endif
        internal static float spareFactor = 1f;
#if RM_PROOFS
        /// <summary>Proof build only: explosion id -> the damage blast power reads instead of the explosion's own. The older
        /// scenes stage harmless 1-damage blasts and register their type's reference here, so they push exactly as before
        /// blast power existed (RM_KnockbackProof.Boom).</summary>
        internal static readonly Dictionary<int, float> ProofPowerDamage = new Dictionary<int, float>();
#endif

        public static void Postfix(DamageWorker __instance, Explosion explosion, Thing t, KbConfig __state)
        {
            CompShield shield = shieldWatch == t ? shieldAbsorbed : null;
            spareThing = null;
            shieldWatch = null;
            shieldAbsorbed = null;
            if (__state == null)
            {
                return;
            }
            Map map = explosion.Map;
            RM_MapComponent_Knockback comp = map?.GetComponent<RM_MapComponent_Knockback>();
            if (comp == null)
            {
                return;
            }
            comp.Enqueue(new KnockbackRequest
            {
                explosionId = explosion.thingIDNumber,
                centre = explosion.Position,
                radius = explosion.radius,
                damType = __instance.def,
                force = __state.force,
                ownCap = __state.ownCap,
                config = __state,
                shield = shield,
                instigator = explosion.instigator,
                thing = t,
                takeoff = t.Position,
                tick = Find.TickManager.TicksGame,
            });
        }

        /// <summary>Runs even when ExplosionDamageThing throws (the postfix then does not): a watch left set would scale an
        /// unrelated later hit on the same stack, or credit an unrelated shield absorb to this blast.</summary>
        public static void Finalizer()
        {
            spareThing = null;
            shieldWatch = null;
            shieldAbsorbed = null;
        }
    }

    /// <summary>Records the shield that absorbed an explosion's damage AT DAMAGE TIME (GPT #5): "still active afterwards"
    /// would miss a shield that absorbed and broke. Only while our ExplosionDamageThing prefix is watching that pawn.</summary>
    [HarmonyPatch(typeof(CompShield), nameof(CompShield.PostPreApplyDamage))]
    public static class RM_Patch_CompShield_RecordAbsorb
    {
        public static void Postfix(CompShield __instance, bool absorbed)
        {
            Pawn w = RM_Patch_DamageWorker_ExplosionKnockback.shieldWatch;
            // PawnOwner is protected; TakeDamage(t) only reaches t's own shields (worn or built in), so the watch is enough
            if (absorbed && w != null)
            {
                RM_Patch_DamageWorker_ExplosionKnockback.shieldAbsorbed = __instance;
            }
        }
    }

    public sealed class KnockbackRequest
    {
        public int explosionId;
        public IntVec3 centre;
        public float radius;
        public DamageDef damType;
        public float force;
        public int ownCap;
        public KbConfig config;
        public CompShield shield;   // the shield that absorbed this blast's damage, or null
        public Thing instigator;
        public Thing thing;
        public IntVec3 takeoff;
        public int tick;
        public bool gas;            // a burning-gas clump burst (GasBurst), not an explosion
        public bool whoosh;         // an air wave's push (RM_WhooshState), not an explosion
        public bool wind;           // a directed throw asked by another mod (ThrowDirected: Windswept's haboob)
    }
}

namespace RimMandrake.ExplosiveKnockback
{
    /// <summary>Owner ruling 2026-11-12 (RIMMANDRAKE_SPARE_THROWN_GOODS_SO_THEY_SCATTER): scales the blast's DamageInfo for
    /// the one stack the explosion prefix marked as about to be thrown. Reference compare only on every other call.</summary>
    [HarmonyPatch(typeof(Thing), nameof(Thing.TakeDamage))]
    public static class RM_Patch_Thing_SpareThrownGoods
    {
        public static void Prefix(Thing __instance, ref DamageInfo dinfo)
        {
            if (RM_Patch_DamageWorker_ExplosionKnockback.spareThing == null || __instance != RM_Patch_DamageWorker_ExplosionKnockback.spareThing)
            {
                return;
            }
            float before = dinfo.Amount;
            dinfo.SetAmount(before * RM_Patch_DamageWorker_ExplosionKnockback.spareFactor);
            RM_KnockbackJournal.Add("spared", -1, __instance, "blast", before, "taken", dinfo.Amount);
        }
    }
}
