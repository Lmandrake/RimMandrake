// How each kind of fire is drawn (0.2.0). The base game draws every flame with one class, Graphic_Flicker, which caps a flame at
// 1.2 cells and knows one set of pictures. While the look is on, Ignition draws the flames itself from its own frames
// (Textures/RM_Ignition/Fire/<kind>/FireA..D): a size, a flicker and a swell for each kind, a pool of chemfuel as a few great
// flames. The base game's own pictures are never replaced, so the switch gives its fire back at once.
using System.Collections.Generic;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Ignition
{
    [StaticConstructorOnStartup]
    public static class RM_FireKindDraw
    {
        public const string Folder = "RM_Ignition/Fire/";
        private static readonly string[] Names = { "FireA", "FireB", "FireC", "FireD" };
        /// <summary>By kind; [0] is the tame fire of a campfire, a torch or a brazier. A null entry: the pictures are missing
        /// and the base game draws that fire.</summary>
        private static readonly Material[][] frames = new Material[RM_FireKindKernel.Count][];
        private static readonly MaterialPropertyBlock fade = new MaterialPropertyBlock();
        private static readonly float GroundFlameY = AltitudeLayer.Gas.AltitudeFor() + 0.05f;
        /// <summary>A burning creature is always easy to see: its flame is never drawn smaller than this (cells, body size 1).</summary>
        private const float LeastOnCreature = 1.4f;
        private static readonly int ColorId = Shader.PropertyToID("_Color");

        /// <summary>Counters for a live check.</summary>
        public static int DrawnLastFrame, GreatLastFrame;
        private static int countFrame, drawn, great;

        static RM_FireKindDraw()
        {
            frames[0] = Load("Hearth");
            for (int k = 1; k < RM_FireKindKernel.Count; k++) frames[k] = Load(RM_FireKindKernel.Of((RM_FireKind)k).Look);
        }

        private static Material[] Load(string look)
        {
            var m = new Material[Names.Length];
            for (int i = 0; i < Names.Length; i++)
            {
                if (ContentFinder<Texture2D>.Get(Folder + look + "/" + Names[i], false) == null)
                {
                    Log.Warning("[Ignition] no picture " + Folder + look + "/" + Names[i] + "; that fire keeps the base game's look.");
                    return null;
                }
                m[i] = MaterialPool.MatFrom(Folder + look + "/" + Names[i], ShaderDatabase.TransparentPostLight);
            }
            return m;
        }

        /// <summary>Draws the flame and returns true, or returns false: the base game draws it.</summary>
        public static bool Draw(Graphic graphic, Vector3 loc, Rot4 rot, ThingDef def, Thing thing)
        {
            if (thing == null || !thing.Spawned) return false;
            if (thing is Fire f) return DrawFire(f, loc);
            if (graphic == CompFireOverlay.FireGraphic) return DrawHearth(loc, rot, thing);
            var violent = thing.TryGetComp<CompRM_IgnitionViolentFlame>();
            if (violent == null) return false;
            var props = (CompProperties_RM_IgnitionViolentFlame)violent.props;
            return DrawKind(props.Kind, thing, loc, 1.2f * Mathf.Clamp(props.violence, 0.3f, 1.2f), 1.0, true, false);
        }

        private static bool DrawFire(Fire f, Vector3 loc)
        {
            CompRM_IgnitionFireKind c = CompRM_IgnitionFireKind.Of(f);
            if (c == null || c.plainLook) return false;
            double body = f.parent is Pawn p ? p.BodySize : 1.0;
            return DrawKind(c.kind, f, loc, f.fireSize, body, f.parent == null, c.leansWest);
        }

        private static bool DrawKind(RM_FireKind kind, Thing t, Vector3 loc, float fireSize, double body, bool ground, bool leansWest)
        {
            RM_FireKindProfile p = RM_FireKindKernel.Of(kind);
            Material[] mats = p == null ? null : frames[(int)kind];
            if (mats == null) return false;
            Count();
            int seed = t.thingIDNumber;
            float scale = RM_IgnitionSettings.fireKindSizeScale;
            if (ground && (kind == RM_FireKind.Chemfuel || kind == RM_FireKind.Oil))
            {
                DrawPoolFlame(p, mats, t, loc, fireSize, kind == RM_FireKind.Chemfuel ? scale * RM_IgnitionSettings.chemfuelFlameScale : scale);
                return true;
            }
            int tick = Find.TickManager.TicksGame;
            float w = (float)(RM_FireKindKernel.DrawnSize(p, fireSize, body) * RM_FireKindKernel.FlareAt(p, tick, seed)) * scale;
            if (kind == RM_FireKind.Chemfuel) w *= 0.78f * RM_IgnitionSettings.chemfuelFlameScale;   // on a creature: great, and the creature still seen
            else if (!ground) w = Mathf.Max(w, LeastOnCreature * Mathf.Clamp((float)body, 0.8f, 2f));
            bool flip = kind == RM_FireKind.Grass ? leansWest : (seed & 1) == 0;
            if (ground)
            {
                int cell = RM_FireKindKernel.Mix(t.Position.x, t.Position.z);   // the cell's own, so a flame relit there does not jump
                loc.z += (float)p.Scatter * ((float)RM_FireKindKernel.Unit(cell) - 0.5f);
                loc.x += 0.5f * (float)p.Scatter * ((float)RM_FireKindKernel.Unit(cell + 1) - 0.5f);
                w *= 1f + 0.4f * (float)p.Scatter * ((float)RM_FireKindKernel.Unit(cell + 2) - 0.5f) * 2f;
            }
            Flame(p, mats, loc, w, tick, seed, flip, ground);
            return true;
        }

        /// <summary>One flame, its foot held near the cell's (or the creature's) own foot however tall it is.</summary>
        private static void Flame(RM_FireKindProfile p, Material[] mats, Vector3 loc, float w, int tick, int seed, bool flip, bool ground)
        {
            float h = w * (float)p.Aspect;
            int phase = tick + (int)(RM_FireKindKernel.Unit(seed) * 997);
            int step = phase / p.FrameTicks;
            Vector3 hop = GenRadial.RadialPattern[(phase / 15) % GenRadial.RadialPattern.Length].ToVector3() * (float)(0.05 * p.Jitter * Mathf.Min(w, 1.75f)) / GenRadial.MaxRadialPatternRadius;
            Vector3 pos = loc + hop;
            pos.z += 0.5f * h - (ground ? 0.44f + 0.06f * w : 0.5f);
            // a flame shines through its own smoke (the smoke field lies at Gas); of two flames that overlap the southern one
            // stands in front
            pos.y = GroundFlameY;
            pos.y += 0.02f * (1f - Mathf.Repeat(loc.z, 64f) / 64f);
            var matrix = Matrix4x4.TRS(pos, Quaternion.identity, new Vector3(w, 1f, h));
            Mesh mesh = flip ? MeshPool.plane10Flip : MeshPool.plane10;
            int a = Frame(step, seed);
            Graphics.DrawMesh(mesh, matrix, mats[a], 0);
            if (p.FrameTicks < 20) return;
            // a slow flame passes from frame to frame instead of jumping
            float into = (phase % p.FrameTicks) / (float)p.FrameTicks;
            int b = Frame(step + 1, seed);
            if (into <= 0.02f || a == b) return;
            fade.SetColor(ColorId, new Color(1f, 1f, 1f, into));
            matrix.m13 += 0.0004f;
            Graphics.DrawMesh(mesh, matrix, mats[b], 0, null, 0, fade);
        }

        /// <summary>The frame of a step: every four steps go through all four in an order of their own.</summary>
        private static int Frame(int step, int seed)
        {
            int turn = RM_FireKindKernel.Mix(seed, step >> 2) & 3;
            return ((step & 1) == 0 ? step + turn : turn - step) & 3;
        }

        // ------------------------------------------------------------ a pool of chemfuel or tar
        private struct Great { public float X, Z, W; public int Frame, Thing; }
        private static readonly Dictionary<long, Great> greats = new Dictionary<long, Great>();

        private static void DrawPoolFlame(RM_FireKindProfile p, Material[] mats, Thing t, Vector3 loc, float fireSize, float scale)
        {
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.OfFast(t.Map);
            IntVec3 c = t.Position;
            int width = t.Map.Size.x, height = t.Map.Size.z;
            RM_FireKindKernel.BlockOf(c.x, c.z, out int bx, out int bz);
            float sx = 0f, sz = 0f, size = 0f;
            int n = 0;
            bool leads = true, before = true;
            for (int k = 0; k < RM_FireKindKernel.BlockCells; k++)
            {
                int x = bx + k % RM_FireKindKernel.BlockWidth, z = bz + k / RM_FireKindKernel.BlockWidth;
                bool me = x == c.x && z == c.z;
                bool burns = me || m != null && x >= 0 && z >= 0 && x < width && z < height && m.StandingKind(z * width + x) == p.Kind;
                if (me) before = false;
                if (!burns) continue;
                if (before) leads = false;
                n++;
                sx += x + 0.5f;
                sz += z + 0.5f;
                size += me ? fireSize : Mathf.Max(0.1f, m.StandingSize(z * width + x));
            }
            if (!leads) return;
            int seed = RM_FireKindKernel.Mix(bx, bz) ^ t.Map.uniqueID;
            float w = (float)RM_FireKindKernel.PoolSize(p, size / n, n, seed) * scale;
            // the feet of the great flames stand in no line
            float off = n > 1 ? 1f : 0f;
            float tx = sx / n + off * 0.6f * ((float)RM_FireKindKernel.Unit(seed + 1) - 0.5f), tz = sz / n + off * 0.9f * ((float)RM_FireKindKernel.Unit(seed + 2) - 0.5f);
            // the great flame of a block moves and swells smoothly as its cells catch and burn out
            long key = ((long)t.Map.uniqueID << 32) ^ (uint)(bz * width + bx + 1);
            int frame = Time.frameCount;
            if (greats.TryGetValue(key, out Great g) && frame - g.Frame <= 2)
            {
                if (g.Frame == frame && g.Thing != t.thingIDNumber) return;    // two flames in the leading cell: one is drawn
                const float ease = 0.08f;
                if (g.Frame != frame) { g.X += (tx - g.X) * ease; g.Z += (tz - g.Z) * ease; g.W += (w - g.W) * ease; }
            }
            else { g.X = tx; g.Z = tz; g.W = w; }
            g.Frame = frame;
            g.Thing = t.thingIDNumber;
            if (greats.Count > 4000) greats.Clear();
            greats[key] = g;
            int tick = Find.TickManager.TicksGame;
            great++;
            Flame(p, mats, new Vector3(g.X, loc.y, g.Z), g.W * (float)RM_FireKindKernel.FlareAt(p, tick, seed), tick, seed, (seed & 1) == 0, true);
        }

        // ------------------------------------------------------------ campfires, torches, braziers
        private static bool DrawHearth(Vector3 loc, Rot4 rot, Thing thing)
        {
            var overlay = thing.TryGetComp<CompFireOverlayBase>();
            if (overlay == null) return false;
            // a pyre or an effigy alight is a great wood fire, not a hearth
            bool pyre = overlay is CompRitualFireOverlay;
            Material[] mats = frames[pyre ? (int)RM_FireKind.Wood : 0];
            if (mats == null) return false;
            Count();
            float size = overlay.FireSize;
            Vector3 pos = loc + overlay.Props.DrawOffsetForRot(rot);
            if (thing.Graphic?.data != null) pos += thing.Graphic.data.DrawOffsetForRot(rot);
            int seed = thing.thingIDNumber, tick = Find.TickManager.TicksGame;
            int phase = tick + (int)(RM_FireKindKernel.Unit(seed) * 997);
            pos += GenRadial.RadialPattern[(phase / 15) % GenRadial.RadialPattern.Length].ToVector3() * (0.04f * size) / GenRadial.MaxRadialPatternRadius;
            pos.y = GroundFlameY;
            float w = size * (pyre ? 1.25f : 1.05f);
            Graphics.DrawMesh((seed & 1) == 0 ? MeshPool.plane10Flip : MeshPool.plane10, Matrix4x4.TRS(pos, Quaternion.identity, new Vector3(w, 1f, w)), mats[Frame(phase / 15, seed)], 0);
            return true;
        }

        private static void Count()
        {
            if (countFrame != Time.frameCount) { countFrame = Time.frameCount; DrawnLastFrame = drawn; GreatLastFrame = great; drawn = 0; great = 0; }
            drawn++;
        }

        // ------------------------------------------------------------ smoke puffs, glow and sparks over a flame
        public const int PuffFires = 15, HeavyPuffFires = 45;

        /// <summary>What a flame throws up now and then: smoke in its own colour, its glow, an electrical fire's sparks.
        /// Returns the ticks to the next.</summary>
        public static int Throw(Fire f, RM_FireKind kind, RM_FireKindProfile p, int fireCount)
        {
            Vector3 at = f.DrawPos;
            Map map = f.Map;
            bool heavy = kind == RM_FireKind.Chemfuel || kind == RM_FireKind.Oil;
            float size = Mathf.Clamp(f.fireSize, 0.25f, 1.5f);
            if (p.PuffAlpha > 0 && fireCount < (heavy ? HeavyPuffFires : PuffFires) && at.ShouldSpawnMotesAt(map))
            {
                FleckCreationData d = FleckMaker.GetDataStatic(at + new Vector3(0f, 0f, kind == RM_FireKind.Chemfuel ? 1.9f : heavy ? 0.9f : 0.4f), map, FleckDefOf.Smoke, Rand.Range(1.5f, 2.5f) * size * (float)p.PuffScale * 0.8f);
                d.rotationRate = Rand.Range(-30f, 30f);
                d.velocityAngle = Rand.Range(15, 40);
                d.velocitySpeed = Rand.Range(0.5f, heavy ? 1.1f : 0.7f);
                float s = (float)p.PuffShade;
                d.instanceColor = new Color(s, s * 0.98f, s * 0.95f, (float)p.PuffAlpha);
                map.flecks.CreateFleck(d);
            }
            // the glow adds light: over a pool only its leading cells throw one, faint and red, or the flames drown in yellow
            bool pool = kind == RM_FireKind.Chemfuel && f.parent == null;
            if (f.fireSize > 0.4f && fireCount < 400 && (!pool || RM_IgnitionMapComponent.OfFast(map)?.LeadsPool(f.Position) != false) && at.ShouldSpawnMotesAt(map))
            {
                float reach = Mathf.Clamp((float)p.LightRadius / 4f, 0.6f, 2.2f);
                FleckCreationData d = FleckMaker.GetDataStatic(at, map, FleckDefOf.FireGlow, Rand.Range(3.5f, 5f) * size * reach);
                d.rotationRate = Rand.Range(-3f, 3f);
                d.velocityAngle = Rand.Range(0, 360);
                d.velocitySpeed = 0.12f;
                d.instanceColor = new Color(Mathf.Min(1f, p.LightR / 220f), Mathf.Min(1f, p.LightG / 170f), Mathf.Min(1f, p.LightB / 130f), 1f);
                if (pool) d.instanceColor = new Color(1f, 0.42f, 0.14f, 0.35f);
                map.flecks.CreateFleck(d);
            }
            if (kind == RM_FireKind.Electrical && at.ShouldSpawnMotesAt(map))
            {
                FleckMaker.ThrowMicroSparks(at, map);
                if (Rand.Chance(0.35f)) FleckMaker.ThrowLightningGlow(at, map, 0.35f);
                return Rand.Range(25, 80);
            }
            if (kind == RM_FireKind.Strange && Rand.Chance(0.5f) && at.ShouldSpawnMotesAt(map)) FleckMaker.ThrowMicroSparks(at, map);
            return heavy ? Rand.Range(45, 80) : (int)Mathf.Lerp(200f, 130f, size / 2f) + Rand.Range(0, 10);
        }
    }

    [HarmonyPatch(typeof(Graphic_Flicker), nameof(Graphic_Flicker.DrawWorker))]
    public static class Patch_Graphic_Flicker_DrawWorker_Kinds
    {
        public static bool Prefix(Graphic_Flicker __instance, Vector3 loc, Rot4 rot, ThingDef thingDef, Thing thing) =>
            !RM_IgnitionSettings.fireKindsLookEnabled || !RM_FireKindDraw.Draw(__instance, loc, rot, thingDef, thing);
    }

    [HarmonyPatch(typeof(Fire), "SpawnSmokeParticles")]
    public static class Patch_Fire_SpawnSmokeParticles_Kinds
    {
        public static bool Prefix(Fire __instance, ref int ___ticksUntilSmoke, int ___fireCount)
        {
            if (!RM_IgnitionSettings.fireKindsLookEnabled) return true;
            CompRM_IgnitionFireKind c = CompRM_IgnitionFireKind.Of(__instance);
            if (c?.Profile == null || c.plainLook) return true;
            ___ticksUntilSmoke = RM_FireKindDraw.Throw(__instance, c.kind, c.Profile, ___fireCount);
            return false;
        }
    }
}
