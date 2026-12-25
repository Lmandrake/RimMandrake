using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
using Verse.AI;
using Verse.Sound;
using RimMandrake.CreatureBehaviors;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // STILLSAND_SAND_SWIM_REMAINDER_1: drift depth as swim ground (§2), sand fishing's stalker wake (§6),
    // and the Listening (§7). The thumper is in RM_Thumper.cs. Settings: RM_SandSwimRemSettings.
    // All hooks into other assemblies are SOFT: a missing MovingDunes or a renamed method logs once and
    // the feature is simply absent, never an exception per tick.
    // ════════════════════════════════════════════════════════════════════

    // ── §2 drift depth ────────────────────────────────────────────────
    // RM_SandSwimUtility.IsSwimTerrain (CreatureBehaviors) knows terrains only. A postfix adds: on a map
    // with a MovingDunes dune field, a cell whose vanilla sand depth (Map.sandGrid, which the dune engine
    // writes) is at or above driftSwimDepth is swim ground too, unless an impassable edifice stands on it.
    public static class RM_DriftSwim
    {
        private static Func<Map, bool> registryGet;
        private static bool lookupTried;

        public static bool DuneFieldActive(Map map)
        {
            if (!lookupTried)
            {
                lookupTried = true;
                Type reg = GenTypes.GetTypeInAnyAssembly("RimMandrake.MovingDunes.DuneFieldRegistry");
                MethodInfo mi = reg?.GetMethod("IsActive", BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(Map) }, null);
                registryGet = mi == null ? null : (Func<Map, bool>)Delegate.CreateDelegate(typeof(Func<Map, bool>), mi);
            }
            return registryGet != null && registryGet(map);
        }

        public static bool IsDriftSwimCell(IntVec3 c, Map map)
        {
            if (!RM_SandSwimRemSettings.driftSwimEnabled || map == null || !c.InBounds(map)) return false;
            if (!DuneFieldActive(map)) return false;
            SandGrid grid = map.sandGrid;
            if (grid == null || grid.GetDepth(c) < RM_SandSwimRemSettings.driftSwimDepth) return false;
            Building edifice = c.GetEdifice(map);
            if (edifice != null && edifice.def.passability == Traversability.Impassable) return false;
            TerrainDef t = c.GetTerrain(map);
            return t != null && !t.IsWater && !HardGround(t);
        }

        // Bar 4: rock and gravel are safe ground. A dune that drifts over them buries them but does not
        // make them swim ground: the swimmer cannot pass through the stone under the drift.
        public static bool HardGround(TerrainDef t)
        {
            if (t.defName == "Gravel") return true;
            if (t.IsFloor || t.layerable) return true;                     // a laid floor is as safe as rock
            if (t.smoothedTerrain != null) return true;                    // rough natural stone
            if (t.defName.EndsWith("_Smooth") || t.defName.EndsWith("_RoughHewn")) return true;
            return false;
        }

        // Drift is deep sand, so it is swim ground only for a swimmer that swims sand: one with an explicit
        // swimTerrains list naming no sand (RM_Shivven swims Ice only) stays out of it.
        public static void Postfix(IntVec3 c, Map map, RM_SandSwimExtension ext, ref bool __result)
        {
            if (__result) return;
            if (ext?.swimTerrains != null && ext.swimTerrains.Count > 0
                && !ext.swimTerrains.Contains(TerrainDefOf.Sand) && !ext.swimTerrains.Contains(TerrainDefOf.SoftSand)) return;
            if (IsDriftSwimCell(c, map)) __result = true;
        }
    }

    // ── §6 sand fishing ───────────────────────────────────────────────
    // A fishing session on deep sand is drumming. Once per session (a pawn newly seen on the Fish job
    // with the target on RM_DeepSand) rolls sandFishingWakeChance; on a hit the nearest submerged,
    // non-player swimmer in range gets a Goto to the fisher, so the wake is the warning.
    public class RM_MapComponent_SandFishing : MapComponent
    {
        private readonly HashSet<int> fishingNow = new HashSet<int>();
        private readonly HashSet<int> seen = new HashSet<int>();
        public int sessionsRolled;
        public int wakesDrawn;

        public RM_MapComponent_SandFishing(Map map) : base(map) { }

        public override void MapComponentTick()
        {
            if (Find.TickManager.TicksGame % 120 != 0 || !RM_SandSwimRemSettings.sandFishingWakeEnabled) return;
            JobDef fish = DefDatabase<JobDef>.GetNamedSilentFail("Fish");
            if (fish == null) return;
            seen.Clear();
            IReadOnlyList<Pawn> col = map.mapPawns.FreeColonistsSpawned;
            for (int i = 0; i < col.Count; i++)
            {
                Pawn p = col[i];
                Job j = p.CurJob;
                if (j == null || j.def != fish) continue;
                IntVec3 target = j.targetA.Cell;
                TerrainDef t = target.InBounds(map) ? target.GetTerrain(map) : null;
                if (t == null || t.defName != "RM_DeepSand") continue;
                seen.Add(p.thingIDNumber);
                if (fishingNow.Contains(p.thingIDNumber)) continue;
                RollSession(p);
            }
            fishingNow.Clear();
            foreach (int id in seen) fishingNow.Add(id);
        }

        public bool RollSession(Pawn fisher)
        {
            sessionsRolled++;
            if (!Rand.Chance(RM_SandSwimRemSettings.sandFishingWakeChance)) return false;
            int n = RM_SwimmerCalls.Call(map, fisher.Position, 45f, 1, 3);
            if (n > 0) wakesDrawn++;
            return n > 0;
        }
    }

    // ── §7 the Listening ──────────────────────────────────────────────
    // Wind hiss and saltation: two camera-attached sustainers whose "Wind" external parameter is the map's
    // WindManager speed (the SoundDef curves do the scaling); only on the map in view, only on a Stillsand
    // map. Deviation from the spec's "ride RM_MapComponent_ProximitySoundscape": that component is driven
    // by tagged Things near the listener and cannot scale on wind, so the bed is its own small component.
    // Singing dunes: a listener on MovingDunes' RM_DuneEvents.SandMoved notes each slab shed
    // from a cell (a slip face); a sampled one plays the song, and the first one near a player building
    // posts a one-line warning (scribed, once per map).
    public class RM_MapComponent_SandListening : MapComponent
    {
        private Sustainer hiss;
        private Sustainer saltation;
        private bool warned;
        private int lastSongTick = -99999;
        public int songsPlayed;

        public RM_MapComponent_SandListening(Map map) : base(map) { }

        public static bool IsStillsandMap(Map map)
        {
            return map?.Biome != null && map.Biome.defName.Contains("Stillsand");
        }

        public override void MapComponentTick()
        {
            if (!RM_SandSwimRemSettings.listeningHissEnabled || Find.CurrentMap != map || !IsStillsandMap(map))
            {
                End();
                return;
            }
            float wind = map.windManager.WindSpeed;
            // the hush at the cave's mouth: looked at from close by, the cave takes the wind away and leaves a drip in the dark
            if (Find.TickManager.TicksGame % 15 == 0) hushTarget = HushAtCamera();
            hush = Mathf.MoveTowards(hush, hushTarget, 0.012f);
            Maintain(ref hiss, RM_StillsandListeningDefOf.RM_SandHiss, wind);
            Maintain(ref saltation, RM_StillsandListeningDefOf.RM_SandSaltation, wind);
            if (hush > 0.5f && Find.TickManager.TicksGame >= nextDripTick)
            {
                if (nextDripTick >= 0) { RM_StillsandListeningDefOf.RM_CaveDrip?.PlayOneShot(SoundInfo.InMap(new TargetInfo(Find.CameraDriver.MapPosition, map))); drips++; }
                nextDripTick = Find.TickManager.TicksGame + Rand.Range(140, 620);
            }
        }

        private float hush, hushTarget;
        private int nextDripTick = -1;
        public int drips;
        public float Hush => hush;

        /// <summary>1 with the camera close over the opened cave, falling to 0 some eight cells outside it or from high up.</summary>
        private float HushAtCamera()
        {
            RM_MapComponent_PreciousCave cave = RM_MapComponent_PreciousCave.For(map);
            if (cave == null || !cave.hasCave || cave.caveCells.NullOrEmpty()) return 0f;
            float close = Mathf.InverseLerp(26f, 14f, Find.CameraDriver.RootSize);
            if (close <= 0f) return 0f;
            IntVec3 at = Find.CameraDriver.MapPosition;
            int best = int.MaxValue;
            // the mouth, once the drift is dug out: the way in is not among the chamber's cells
            if (cave.plugCell.IsValid && cave.plugCell.InBounds(map) && !cave.plugCell.Fogged(map)
                && cave.plugCell.GetEdifice(map)?.def.defName != "RM_CaveDriftPlug") best = (cave.plugCell - at).LengthHorizontalSquared;
            for (int i = 0; i < cave.caveCells.Count; i++)
            {
                IntVec3 c = cave.caveCells[i];
                int d = (c - at).LengthHorizontalSquared;
                if (d < best && c.InBounds(map) && !c.Fogged(map)) best = d;
            }
            return best == int.MaxValue ? 0f : close * Mathf.InverseLerp(8f, 2f, Mathf.Sqrt(best));
        }

        private void Maintain(ref Sustainer s, SoundDef def, float wind)
        {
            if (def == null) return;
            if (s == null || s.Ended) s = def.TrySpawnSustainer(SoundInfo.OnCamera(MaintenanceType.PerTick));
            if (s == null) return;
            s.Maintain();
            s.externalParams["Wind"] = wind;
            s.externalParams["Hush"] = hush;
        }

        public void End()
        {
            if (hiss != null && !hiss.Ended) hiss.End();
            if (saltation != null && !saltation.Ended) saltation.End();
            hiss = null; saltation = null;
        }

        public override void MapRemoved() { End(); base.MapRemoved(); }

        // A slab was shed from this cell by the dune engine.
        public void NoteSlipFace(IntVec3 cell)
        {
            if (!IsStillsandMap(map)) return;
            int now = Find.TickManager.TicksGame;
            if (now - lastSongTick < 900 || !Rand.Chance(0.25f)) return;
            lastSongTick = now;
            if (RM_SandSwimRemSettings.listeningSingingEnabled && Find.CurrentMap == map)
            {
                RM_StillsandListeningDefOf.RM_DuneSong?.PlayOneShot(new TargetInfo(cell, map));
                songsPlayed++;
            }
            if (!warned && RM_SandSwimRemSettings.listeningWarningEnabled)
            {
                float r = RM_SandSwimRemSettings.singingWarningCells;
                float r2 = r * r;
                List<Building> bs = map.listerBuildings.allBuildingsColonist;
                for (int i = 0; i < bs.Count; i++)
                {
                    if ((bs[i].Position - cell).LengthHorizontalSquared <= r2)
                    {
                        warned = true;
                        Messages.Message("A dune is singing near " + bs[i].LabelShort + ". A slip face that sings is moving.",
                            new LookTargets(new TargetInfo(cell, map)), MessageTypeDefOf.CautionInput, historical: false);
                        break;
                    }
                }
            }
        }

        public override void ExposeData()
        {
            Scribe_Values.Look(ref warned, "rmSingingWarned", false);
        }
    }

    [DefOf]
    public static class RM_StillsandListeningDefOf
    {
        public static SoundDef RM_SandHiss;
        public static SoundDef RM_SandSaltation;
        public static SoundDef RM_DuneSong;
        [MayRequireAnomaly] public static SoundDef RM_CaveDrip;   // its clips are Anomaly's; null without it (played with ?.)
        public static SoundDef RM_SandSwimRumble;
        public static SoundDef RM_SandSwimBreach;

        static RM_StillsandListeningDefOf() { DefOfHelper.EnsureInitializedInCtor(typeof(RM_StillsandListeningDefOf)); }
    }

    // Arms the soft Harmony hooks and gives every sand-swim consumer the Stillsand rumble and breach
    // sounds where its extension names none (so a consumer stays one extension; applies after restart).
    [StaticConstructorOnStartup]
    public static class RM_SandSwimRemainderStartup
    {
        public static bool driftPatched, songPatched;

        static RM_SandSwimRemainderStartup()
        {
            const string rule = "[RimMandrake.Stillsand] sand-swim remainder: ";
            Harmony h = new Harmony("mandrake.rm.stillsand.sandswimrem");
            try
            {
                MethodInfo swim = AccessTools.Method(typeof(RM_SandSwimUtility), "IsSwimTerrain");
                if (swim == null) Log.Warning(rule + "RM_SandSwimUtility.IsSwimTerrain not found; drift depth is not swim ground.");
                else { h.Patch(swim, postfix: new HarmonyMethod(typeof(RM_DriftSwim), "Postfix")); driftPatched = true; }
            }
            catch (Exception e) { Log.Warning(rule + "drift patch failed: " + e.Message); }
            try
            {
                // DUNE_MOVED_EVENT_1: listen to MovingDunes' "this sand actually moved" instead of patching a request.
                Type events = GenTypes.GetTypeInAnyAssembly("RimMandrake.MovingDunes.RM_DuneEvents");
                EventInfo ev = events?.GetEvent("SandMoved", BindingFlags.Public | BindingFlags.Static);
                if (ev != null)
                {
                    ev.AddEventHandler(null, new Action<Map, IntVec3, float, float>(SandMovedListener.OnSandMoved));
                    songPatched = true;
                }
            }
            catch (Exception e) { Log.Warning(rule + "singing-dune hook failed: " + e.Message); }

            // The rumble is given to every swimmer whose extension names none; RM_StillsandScope.Rumble (and Master) can
            // take it back and give it again at any time (ApplyRumble, from RM_StillsandScope.ApplyNow).
            foreach (ThingDef def in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                RM_SandSwimExtension ext = def.race == null ? null : def.GetModExtension<RM_SandSwimExtension>();
                if (ext == null) continue;
                if (ext.rumbleSound == null) rumbleGiven.Add(ext);
                if (ext.breachSound == null) ext.breachSound = RM_StillsandListeningDefOf.RM_SandSwimBreach;
            }
            ApplyRumble(RM_StillsandScope.Rumble);
        }

        private static readonly List<RM_SandSwimExtension> rumbleGiven = new List<RM_SandSwimExtension>();

        /// <summary>Gives (on) or takes back (off) Stillsand's rumble on the swimmers that had none of their own; the
        /// swimmer's comp ends a live rumble by itself on its next tick when the sound is gone.</summary>
        public static void ApplyRumble(bool on)
        {
            SoundDef s = on ? RM_StillsandListeningDefOf.RM_SandSwimRumble : null;
            foreach (RM_SandSwimExtension ext in rumbleGiven) ext.rumbleSound = s;
        }
    }

    public static class SandMovedListener
    {
        // Raised by MovingDunes only when a cell's sand depth really changed; a slab shed is a drop of 0.05 or more.
        public static void OnSandMoved(Map map, IntVec3 cell, float before, float after)
        {
            if (!RM_SandSwimRemSettings.listeningSingingEnabled && !RM_SandSwimRemSettings.listeningWarningEnabled) return;
            if (before - after < 0.0499f) return;
            map?.GetComponent<RM_MapComponent_SandListening>()?.NoteSlipFace(cell);
        }
    }
}
