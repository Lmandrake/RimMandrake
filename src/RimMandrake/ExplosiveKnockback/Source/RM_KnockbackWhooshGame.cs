using System;
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.Sound;

namespace RimMandrake.ExplosiveKnockback
{
    // The air wave in the game (0.4.0). Every rule is RM_KnockbackWhoosh.cs (Verse-free, tested offline); this file reads
    // the map, feeds the collector, runs each wave's front outward tick by tick and queues an ordinary throw request for
    // each thing the front reaches. Sources: every harmful explosion's centre (three or more side by side are one event),
    // each cell of FlowWorks liquid or spill that lights, each cell of a flash Ignition declares, each Cauldron gas cell
    // that burns (RM_KnockbackCompat hooks them by name; with those mods absent only the explosions feed it).

    [DefOf]
    public static class RM_KnockbackWhooshDefOf
    {
        public static FleckDef RM_KnockbackWhooshGust;
        public static SoundDef RM_KnockbackWhoosh;

        static RM_KnockbackWhooshDefOf()
        {
            DefOfHelper.EnsureInitializedInCtor(typeof(RM_KnockbackWhooshDefOf));
        }
    }

    /// <summary>The map as air reads it: walls, rock and closed doors stop it; an open door lets half through; cover
    /// (sandbags, a pit cover) does not stop air.</summary>
    public sealed class RM_MapKbAir : IKbAir
    {
        private readonly Map map;

        public RM_MapKbAir(Map map)
        {
            this.map = map;
        }

        public KbAirCell Air(int x, int z)
        {
            var c = new IntVec3(x, 0, z);
            if (!c.InBounds(map))
            {
                return KbAirCell.Blocked;
            }
            Building ed = c.GetEdifice(map);
            if (ed == null)
            {
                return KbAirCell.Open;
            }
            if (ed is Building_Door door)
            {
                return door.Open ? KbAirCell.Half : KbAirCell.Blocked;
            }
            return ed.def.Fillage == FillCategory.Full && !RM_KnockbackCompat.IsCover(ed) ? KbAirCell.Blocked : KbAirCell.Open;
        }
    }

    /// <summary>One map's air waves: the collector of source cells and the waves now running. Held by
    /// RM_MapComponent_Knockback. Not saved: a wave lasts under a second; a save taken while its front runs loads without
    /// the rest of that front (the throws already started are flights, and those are saved).</summary>
    public sealed class RM_WhooshState
    {
        /// <summary>Wave ids live far above any thing id an explosion can have, and positive: a wave's throw is a full throw.</summary>
        public const int IdBase = 1500000000;   // + (tick x 8 + n): no repeat after a load
        /// <summary>A thing a blast or a wave pushed is not pushed by a wave again for this long.</summary>
        public const int RepushTicks = 120;

        private sealed class Wave
        {
            public KbWhooshBatch batch;
            public int startTick;
            public List<KbWhooshHit>[] byDelay;
            public int queued;
            public int id;
        }

        private readonly Map map;
        private readonly RM_MapComponent_Knockback comp;
        private readonly KbWhoosh.Collector collector = new KbWhoosh.Collector();
        private readonly List<Wave> waves = new List<Wave>();

        /// <summary>Counters a live check reads (RM_KnockbackProof.Whoosh): waves started and things queued since load.</summary>
        public int Started;
        public int Queued;
        public float LastReach, LastCharge, LastForce;
        public int LastReached;
        /// <summary>0.4.5: pawns the wave burned, bruised or knocked down since load, and the last one's harm (a live check reads them).</summary>
        public int Harmed;
        public float LastBurn, LastBruise;
        public int LastKnock;

        public RM_WhooshState(Map map, RM_MapComponent_Knockback comp)
        {
            this.map = map;
            this.comp = comp;
        }

        public bool Idle => waves.Count == 0 && collector.PendingCount == 0 && collector.MemoryCount == 0;

        /// <summary>Cells seen catching fire (burning fuel, a gas flash) and the tick: a bounce never ends on one while it
        /// may still burn (KbPlanner.Rebound, review 003 EKR3-4). Not saved: a load forgets it, vanilla fire still counts.</summary>
        private readonly Dictionary<int, int> litAt = new Dictionary<int, int>();
        public const int HotTicks = 2500;

        public static bool HotCell(Map map, int x, int z)
        {
            var c = new IntVec3(x, 0, z);
            if (map == null || !c.InBounds(map))
            {
                return false;
            }
            if (c.ContainsStaticFire(map) || RM_KnockbackCompat.BurnableFluidAt(map, c))
            {
                return true;   // fire, or fuel that is burning or may catch any moment (a moat lights in runs)
            }
            RM_WhooshState w = map.GetComponent<RM_MapComponent_Knockback>()?.Whoosh;
            return w != null && w.litAt.TryGetValue(map.cellIndices.CellToIndex(c), out int t)
                && Find.TickManager.TicksGame - t <= HotTicks;
        }

        public void Note(IntVec3 c, float charge, float radius, KbWhooshKind kind)
        {
            if (kind != KbWhooshKind.Blast && c.InBounds(map))
            {
                if (litAt.Count > 4096)
                {
                    litAt.Clear();
                }
                litAt[map.cellIndices.CellToIndex(c)] = Find.TickManager.TicksGame;
            }
            if (!RimMandrakeExplosiveKnockbackSettings.enabled || !RimMandrakeExplosiveKnockbackSettings.whooshEnabled || !c.InBounds(map))
            {
                return;
            }
            collector.Add(c.x, c.z, charge, radius, kind, Find.TickManager.TicksGame);
        }

        public void Tick()
        {
            int now = Find.TickManager.TicksGame;
            if (!RimMandrakeExplosiveKnockbackSettings.enabled || !RimMandrakeExplosiveKnockbackSettings.whooshEnabled)
            {
                waves.Clear();        // switched off: the fronts still running stop here
                collector.Clear();
                return;
            }
            if (collector.PendingCount > 0 || collector.MemoryCount > 0)
            {
                List<KbWhooshBatch> due = collector.Close(now, RimMandrakeExplosiveKnockbackSettings.whooshStrength,
                    RimMandrakeExplosiveKnockbackSettings.whooshReachLimit);
                if (due != null && RimMandrakeExplosiveKnockbackSettings.enabled && RimMandrakeExplosiveKnockbackSettings.whooshEnabled)
                {
                    foreach (KbWhooshBatch b in due)
                    {
                        try
                        {
                            Start(b, now);
                        }
                        catch (Exception ex)
                        {
                            Log.ErrorOnce("[RM Explosive Knockback] air wave failed to start: " + ex, 0x4b575331);
                        }
                    }
                }
            }
            for (int i = waves.Count - 1; i >= 0; i--)
            {
                Wave w = waves[i];
                int step = now - w.startTick;
                if (step >= w.byDelay.Length)
                {
                    RM_KnockbackJournal.Add("whoosh_end", w.id, null, "queued", w.queued);
                    waves.RemoveAt(i);
                    continue;
                }
                if (step >= 0 && w.byDelay[step] != null)
                {
                    try
                    {
                        Release(w, w.byDelay[step], now);
                    }
                    catch (Exception ex)
                    {
                        Log.ErrorOnce("[RM Explosive Knockback] air wave front failed: " + ex, 0x4b575332);
                    }
                }
            }
        }

        private void Start(KbWhooshBatch b, int now)
        {
            if (!(b.force > 0f) || !(b.reach > 0f))
            {
                return;
            }
            List<KbWhooshHit> hits = KbWhoosh.Flood(new RM_MapKbAir(map), b.fresh, b.reach);
            int steps = KbWhoosh.DelayTicks(b.reach) + 2;
            var w = new Wave { batch = b, startTick = now, id = IdBase + (int)(((long)now * 8 + b.id) % 500000000L), byDelay = new List<KbWhooshHit>[steps] };
            foreach (KbWhooshHit h in hits)
            {
                int d = Math.Min(steps - 1, KbWhoosh.DelayTicks(h.dist));
                (w.byDelay[d] ?? (w.byDelay[d] = new List<KbWhooshHit>())).Add(h);
            }
            waves.Add(w);
            Started++;
            LastReach = b.reach;
            LastCharge = b.charge;
            LastForce = b.force;
            LastReached = hits.Count;
            var centre = new IntVec3(Mathf.RoundToInt(b.cx), 0, Mathf.RoundToInt(b.cz));
            RM_KnockbackJournal.Add("whoosh", w.id, null, "at", centre, "cells", b.fresh.Count, "body", b.body.Count, "charge", b.charge,
                "reach", b.reach, "force", b.force, "reached", hits.Count, "kind", b.fresh[0].kind.ToString());
            RM_KnockbackWhooshShow.Begin(map, centre, b);
        }

        private static long CellKey(int x, int z)
        {
            return ((long)x << 32) ^ (uint)z;
        }

        /// <summary>The step out of a burning patch for a thing standing in it: toward the side with the most unburned
        /// neighbours; on a channel burning evenly on both sides, one side picked by the thing's id (steady per thing).</summary>
        public static void EscapeStep(HashSet<long> burning, int x, int z, int thingId, out int ox, out int oz)
        {
            int sx = 0, sz = 0, n = 0;
            var open = new List<int>(8);
            for (int dx = -1; dx <= 1; dx++)
            {
                for (int dz = -1; dz <= 1; dz++)
                {
                    if ((dx != 0 || dz != 0) && !burning.Contains(CellKey(x + dx, z + dz)))
                    {
                        sx += dx; sz += dz; n++;
                        open.Add((dx + 1) * 3 + (dz + 1));
                    }
                }
            }
            if (sx != 0 || sz != 0)
            {
                ox = Math.Sign(sx);
                oz = Math.Sign(sz);
                return;
            }
            int pick = n > 0 ? open[(int)((uint)thingId % (uint)n)] : (int)((uint)thingId % 8u);
            if (n == 0 && pick >= 4) pick++;   // skip the centre cell
            ox = pick / 3 - 1;
            oz = pick % 3 - 1;
        }

        private void Release(Wave w, List<KbWhooshHit> hits, int now)
        {
            KbWhooshBatch b = w.batch;
            int id = w.id;
            bool containers = RimMandrakeExplosiveKnockbackSettings.shoveClosedContainers;
            RM_KnockbackWhooshShow.Front(map, hits, b);
            List<KeyValuePair<Pawn, float>> harm = null;   // applied after the front's cells are read: a death changes a cell's things
            var blastSrc = new HashSet<long>();
            var burning = new HashSet<long>();
            foreach (KbWhooshCell c in b.fresh)
            {
                if (c.kind == KbWhooshKind.Blast)
                {
                    blastSrc.Add(CellKey(c.x, c.z));
                }
                burning.Add(CellKey(c.x, c.z));
            }
            foreach (KbWhooshCell c in b.body)
            {
                burning.Add(CellKey(c.x, c.z));
            }
            for (int i = 0; i < hits.Count; i++)
            {
                KbWhooshHit h = hits[i];
                bool onSource = h.dist <= 0f;
                if (onSource && blastSrc.Contains(CellKey(h.sx, h.sz)))
                {
                    continue;   // inside a blast's own disc: the blast itself throws what is there
                }
                var cell = new IntVec3(h.x, 0, h.z);
                List<Thing> l = cell.GetThingList(map);
                for (int k = l.Count - 1; k >= 0; k--)
                {
                    Thing t = l[k];
                    bool ours = t is Pawn || t is Corpse || t.def.category == ThingCategory.Item
                        || (containers && t is Building && t.Position == cell && RM_KnockbackCompat.IsClosedContainer(t));
                    if (!ours || comp.PushedSince(t, now - RepushTicks))
                    {
                        continue;   // a blast or an earlier wave threw it a moment ago: one event, one throw
                    }
                    int fromX = h.ax, fromZ = h.az;
                    if (onSource)
                    {
                        // standing in the burning fuel itself: the air throws it out of the fire, toward the open side
                        EscapeStep(burning, h.x, h.z, t.thingIDNumber, out int ox, out int oz);
                        fromX = h.x - ox;
                        fromZ = h.z - oz;
                    }
                    float ex = h.x - fromX, ez = h.z - fromZ;
                    float straight = Mathf.Sqrt(ex * ex + ez * ez);
                    var cfg = new KbConfig { force = b.force, ownCap = 0, impactFactor = 0f, source = "whoosh", typeForce = b.force, damage = -1f, damageRatio = 1f };
                    comp.Enqueue(new KnockbackRequest
                    {
                        explosionId = id, centre = new IntVec3(fromX, 0, fromZ), radius = KbWhoosh.KernelRadius(straight, h.dist, b.reach),
                        damType = null, force = b.force, ownCap = 0, config = cfg, shield = null, instigator = null, thing = t,
                        takeoff = t.Position, tick = now, whoosh = true,
                    });
                    w.queued++;
                    Queued++;
                    if (t is Pawn hp)
                    {
                        (harm ?? (harm = new List<KeyValuePair<Pawn, float>>())).Add(new KeyValuePair<Pawn, float>(hp, h.dist));
                    }
                }
            }
            if (harm != null && RimMandrakeExplosiveKnockbackSettings.whooshHarmEnabled)
            {
                foreach (KeyValuePair<Pawn, float> kv in harm)
                {
                    HarmPawn(kv.Key, kv.Value, b, id);
                }
            }
        }

        /// <summary>The wave's own harm to one pawn it reached (KbWhoosh.Harm): a burn and a bruise through the pawn's armour
        /// as any hit, and a short stun (the knock-down). The throw is already queued; a pawn too heavy to fly is still
        /// knocked down.</summary>
        private void HarmPawn(Pawn p, float dist, KbWhooshBatch b, int id)
        {
            if (p == null || p.Dead || !p.Spawned || p.Map != map)
            {
                return;
            }
            KbWhoosh.Harm(dist, b.reach, b.force, RimMandrakeExplosiveKnockbackSettings.whooshBurnDamage,
                RimMandrakeExplosiveKnockbackSettings.whooshBruiseDamage, RimMandrakeExplosiveKnockbackSettings.whooshKnockdownTicks,
                out float burn, out float bruise, out int knock);
            if (burn <= 0f && bruise <= 0f && knock <= 0)
            {
                return;
            }
            float angle = Mathf.Atan2(p.Position.x - b.cx, p.Position.z - b.cz) * Mathf.Rad2Deg;
            try
            {
                // outside parts only: hot air singes the skin and a gust bruises it; it never burns a lung or cracks a bone
                // (seen live without this: a Burn on a lung and a Crack on a clavicle, 2026-12-21)
                if (burn > 0f)
                {
                    var d = new DamageInfo(DamageDefOf.Burn, burn, 0f, angle);
                    d.SetBodyRegion(BodyPartHeight.Undefined, BodyPartDepth.Outside);
                    p.TakeDamage(d);
                }
                if (bruise > 0f && !p.Dead)
                {
                    var d = new DamageInfo(DamageDefOf.Blunt, bruise, 0f, angle);
                    d.SetBodyRegion(BodyPartHeight.Undefined, BodyPartDepth.Outside);
                    p.TakeDamage(d);
                }
                if (knock > 0 && !p.Dead && p.stances?.stunner != null)
                {
                    p.stances.stunner.StunFor(knock, null, addBattleLog: false, showMote: true);
                }
            }
            catch (Exception ex)
            {
                Log.ErrorOnce("[RM Explosive Knockback] air wave harm failed: " + ex, 0x4b575334);
                return;
            }
            Harmed++;
            LastBurn = burn;
            LastBruise = bruise;
            LastKnock = knock;
            RM_KnockbackJournal.Add("whoosh_harm", id, p, "dist", dist, "burn", burn, "bruise", bruise, "knockTicks", knock, "dead", p.Dead);
        }
    }

    /// <summary>The wave's look and sound: one sound and one shake when it starts, and along its front a band of bent air
    /// and dust as it runs out, so the player sees how far it reached. Drawn only on the map in view.</summary>
    public static class RM_KnockbackWhooshShow
    {
        /// <summary>The most gusts drawn for one tick of one front (a long front is sampled evenly).</summary>
        public const int MaxGustsPerTick = 40;

        /// <summary>A moat catching run by run sounds once per this many ticks, not once per run.</summary>
        public const int SoundGapTicks = 60;
        private static int lastSoundTick = -100000;
        public static int GustsDrawn;
        public static int SoundsPlayed;
        public static float lastShakeKick;

        public static void Begin(Map map, IntVec3 centre, KbWhooshBatch b)
        {
            if (map != Find.CurrentMap || !centre.InBounds(map))
            {
                return;
            }
            SoundDef snd = RM_KnockbackWhooshDefOf.RM_KnockbackWhoosh;
            int now = Find.TickManager.TicksGame;
            if (snd != null && (now - lastSoundTick >= SoundGapTicks || now < lastSoundTick))
            {
                lastSoundTick = now;
                snd.PlayOneShot(new TargetInfo(centre, map));
                SoundsPlayed++;
            }
            if (RimMandrakeExplosiveKnockbackSettings.showScreenShake)
            {
                CameraDriver cam = Find.CameraDriver;
                IntVec3 view = cam.MapPosition;
                float d = Mathf.Sqrt((view.x - centre.x) * (view.x - centre.x) + (view.z - centre.z) * (view.z - centre.z));
                // a wave of charge 11 (a frag grenade's disc) shakes like a power-1 blast; the root rule is the show's own
                float mag = RM_KnockbackShowPlan.ShakeMag(b.charge / 11f, d, RimMandrakeExplosiveKnockbackSettings.showShakeStrength, 1f);
                if (mag > 0f)
                {
                    cam.shaker.DoShake(RM_KnockbackShowPlan.ShakeToAdd(cam.shaker.CurShakeMag, mag));
                    lastShakeKick = mag;
                }
            }
        }

        public static void Front(Map map, List<KbWhooshHit> hits, KbWhooshBatch b)
        {
            if (map != Find.CurrentMap || hits.Count == 0)
            {
                return;
            }
            FleckDef gust = RM_KnockbackWhooshDefOf.RM_KnockbackWhooshGust;
            CellRect view = Find.CameraDriver.CurrentViewRect.ExpandedBy(2);
            int stride = Math.Max(1, hits.Count / MaxGustsPerTick);
            for (int i = Rand.Range(0, stride); i < hits.Count; i += stride)
            {
                KbWhooshHit h = hits[i];
                var c = new IntVec3(h.x, 0, h.z);
                if (!view.Contains(c) || h.dist <= 0f)
                {
                    continue;
                }
                float fade = 1f - h.dist / Math.Max(1f, b.reach);     // weaker toward the rim
                Vector3 pos = c.ToVector3Shifted();
                float outward = Mathf.Atan2(h.x - h.ax, h.z - h.az) * Mathf.Rad2Deg;
                if (gust != null)
                {
                    FleckCreationData d = FleckMaker.GetDataStatic(pos, map, gust, 1.6f + 1.2f * fade);
                    d.rotation = Rand.Range(0f, 360f);
                    d.instanceColor = new Color(1f, 1f, 1f, 0.35f + 0.65f * fade);
                    // the gust drifts outward with the front
                    d.velocityAngle = outward;
                    d.velocitySpeed = 6f * fade + 1f;
                    map.flecks.CreateFleck(d);
                    GustsDrawn++;
                }
                // the band the eye follows: a pale puff of air on the front's cells, blown outward with it
                FleckCreationData puff = FleckMaker.GetDataStatic(pos + new Vector3(Rand.Range(-0.3f, 0.3f), 0f, Rand.Range(-0.3f, 0.3f)), map,
                    FleckDefOf.AirPuff, 1.3f + 1.5f * fade);
                puff.rotationRate = Rand.Range(-60f, 60f);
                puff.velocityAngle = outward + Rand.Range(-12f, 12f);
                puff.velocitySpeed = 2.5f + 4f * fade;
                puff.instanceColor = new Color(1f, 1f, 1f, 0.45f + 0.5f * fade);
                map.flecks.CreateFleck(puff);
                if (Rand.Chance(0.35f + 0.4f * fade) && c.Walkable(map))
                {
                    FleckMaker.ThrowDustPuff(pos, map, 0.9f + fade);
                }
            }
        }
    }

    /// <summary>Every harmful explosion's centre is a source cell: one alone is a plain blast (no wave), three or more
    /// side by side within a wick's time are a source bigger than one square. A postfix: the explosion has started.</summary>
    [HarmonyPatch(typeof(Explosion), nameof(Explosion.StartExplosion))]
    [RimMandrake.Shared.PatchFeature("Air wave", typeof(RimMandrakeExplosiveKnockbackSettings), "whooshEnabled")]
    public static class RM_Patch_Explosion_WhooshSource
    {
        public static void Postfix(Explosion __instance)
        {
            if (!RimMandrakeExplosiveKnockbackSettings.enabled || !RimMandrakeExplosiveKnockbackSettings.whooshEnabled)
            {
                return;
            }
            try
            {
                Map map = __instance.Map;
                RM_MapComponent_Knockback comp = map?.GetComponent<RM_MapComponent_Knockback>();
                if (comp == null || __instance.damType == null)
                {
                    return;
                }
                KbConfig cfg = RM_Patch_DamageWorker_ExplosionKnockback.ConfigOf(__instance, __instance.damType);
                if (cfg.force > 0f)
                {
                    comp.Whoosh.Note(__instance.Position, KbWhoosh.BlastCharge(__instance.radius, cfg.force), __instance.radius, KbWhooshKind.Blast);
                }
            }
            catch (Exception ex)
            {
                Log.ErrorOnce("[RM Explosive Knockback] air wave source read failed: " + ex, 0x4b575333);
            }
        }
    }
}
