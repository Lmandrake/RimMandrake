// Lights tell the story (0.2.0 bar 8). A level's permanent picture is cold; this comp draws its light over it, only while the
// machine has power: fire layers (the smelter: "It's the presence of (or malfunctioning levels of) flame and smoke within") and
// lamp spots (soft glows at the picture's dark fixtures). How the light moves is the level's: Kludged gutters, each channel on its
// own; Refurbished holds and now and then surges; the Original is steady. The rule and the curves are the kernel's
// (Kernel/RM_WreckedMachinesLights.cs); this file reads the machine and draws. Nothing is saved and nothing ticks: the strength is
// a function of a clock that runs with the game (it stands still while the game is paused) and of the thing's id.
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using PipeSystem;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.WreckedMachines
{
    /// <summary>A whole-picture layer drawn over the cold picture (same canvas, same facings: a Graphic_Multi path).</summary>
    public class RM_LightLayer
    {
        public string texPath;
        /// <summary>Layers of one channel move together; a Kludged machine's channels each go their own way.</summary>
        public int channel;
        /// <summary>Fire dims while the machine waits for work; a lamp does not.</summary>
        public bool fire = true;
        /// <summary>A bloom layer is added light, shown only by the part of the strength above 1 (a surge, a flare).</summary>
        public bool bloom;
    }

    /// <summary>A soft glow at one place of the picture. `at` and `size` are parts of the picture (0..1; at = left-to-right,
    /// top-to-bottom), so a spot is read off the texture and holds whatever the draw size is.</summary>
    public class RM_LightSpot
    {
        public Vector2 at = new Vector2(0.5f, 0.5f);
        public Vector2 size = new Vector2(0.1f, 0.1f);
        public float angle;
        public Color color = Color.white;
        public int channel;
        public bool fire;
    }

    public class CompProperties_LevelLights : CompProperties
    {
        /// <summary>Gutter, Surge or Steady; empty: by the level (Kludged gutters, Refurbished surges, the Original is steady).</summary>
        public string style;
        public List<RM_LightLayer> layers = new List<RM_LightLayer>();
        public List<RM_LightSpot> spotsSouth = new List<RM_LightSpot>(), spotsEast = new List<RM_LightSpot>(),
            spotsNorth = new List<RM_LightSpot>(), spotsWest = new List<RM_LightSpot>();

        /// <summary>Smoke of the fire while the machine works: where it leaves the picture, per facing (parts of the picture like a
        /// spot's `at`; x below 0 = none for that facing). A Kludged machine coughs it out in fits; the others breathe evenly.</summary>
        public Vector2 smokeSouth = new Vector2(-1f, -1f), smokeEast = new Vector2(-1f, -1f), smokeNorth = new Vector2(-1f, -1f),
            smokeWest = new Vector2(-1f, -1f);

        public Vector2 SmokeFor(Rot4 rot)
        {
            switch (rot.AsInt) { case 0: return smokeNorth; case 1: return smokeEast; case 3: return smokeWest; default: return smokeSouth; }
        }

        public CompProperties_LevelLights()
        {
            compClass = typeof(CompLevelLights);
        }

        private static readonly List<RM_LightSpot> NoSpots = new List<RM_LightSpot>();

        /// <summary>The lamps of one facing. A machine with one picture for every facing (not rotatable) has only spotsSouth. A
        /// rotatable machine with no spotsNorth shows no lamp from behind: its back is another picture.</summary>
        public List<RM_LightSpot> SpotsFor(Rot4 rot, bool rotatable)
        {
            if (!rotatable) return spotsSouth;
            switch (rot.AsInt)
            {
                case 0: return spotsNorth.Count > 0 ? spotsNorth : NoSpots;
                case 1: return spotsEast;
                case 3: return spotsWest.Count > 0 ? spotsWest : spotsEast;
                default: return spotsSouth;
            }
        }

        public override IEnumerable<string> ConfigErrors(ThingDef parentDef)
        {
            foreach (string e in base.ConfigErrors(parentDef)) yield return e;
            if (parentDef.drawerType == DrawerType.MapMeshOnly)
                yield return parentDef.defName + " has level lights but is drawn by the map mesh only: its lights would never show";
        }
    }

    /// <summary>The clock of every light: seconds of unpaused play, at real speed (a light at speed 3 does not flicker three times
    /// as fast). Advanced once a frame by whoever draws first.</summary>
    public static class RM_LightClock
    {
        private static double now;
        private static int frame = -1;

        public static double Now
        {
            get
            {
                int f = Time.frameCount;
                if (f != frame)
                {
                    frame = f;
                    if (Find.TickManager != null && !Find.TickManager.Paused) now += Mathf.Min(Time.deltaTime, 0.1f);
                }
                return now;
            }
        }

        /// <summary>The proof's hand on the clock (a paused game stands still; a trace needs time to pass).</summary>
        public static void Advance(double seconds) { now += seconds; }
    }

    [StaticConstructorOnStartup]
    public class CompLevelLights : ThingComp, IThingGlower
    {
        public const string GlowPath = "WreckedMachines/Lights/Glow";
        private static readonly Material GlowMat = MaterialPool.MatFrom(GlowPath, ShaderDatabase.MoteGlow);
        private static readonly MaterialPropertyBlock Block = new MaterialPropertyBlock();
        private static readonly Dictionary<string, Graphic> LayerGraphics = new Dictionary<string, Graphic>();

        private CompPowerTrader power;
        private CompAdvancedResourceProcessor processor;
        private int level = -1, style;
        private int cachedState, cachedAt = -9999, cachedFrame = -9999;
        private double nextSmoke;
        private Graphic[] layerGraphics;   // one per Props.layers entry, resolved once: PostDraw builds no string

        public CompProperties_LevelLights Props => (CompProperties_LevelLights)props;

        public int Level => level;
        public int Style => style;

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            power = parent.TryGetComp<CompPowerTrader>();
            processor = parent.TryGetComp<CompAdvancedResourceProcessor>();
            RM_MachineLines.LineOf(parent.def, out level);
            if (level < 0) level = RM_WreckedMachinesKernel.Original;
            switch (Props.style)
            {
                case "Gutter": style = RM_WreckedMachinesLights.Gutter; break;
                case "Surge": style = RM_WreckedMachinesLights.Surge; break;
                case "Steady": style = RM_WreckedMachinesLights.Steady; break;
                default: style = RM_WreckedMachinesLights.StyleOf(level); break;
            }
            cachedAt = -9999;
            layerGraphics = null;
            glower = Props.layers.Count > 0 ? parent.TryGetComp<CompGlower>() : null;
            glower?.UpdateLit(parent.Map);
        }

        private CompGlower glower;     // only a machine with fire: its light on the ground follows the fire

        /// <summary>Asked by the base game's glower. A machine with no fire layers keeps the light it always had.</summary>
        public bool ShouldBeLitNow() => Props.layers.Count == 0 || (parent.Spawned && level >= 0 && StateNow() == RM_WreckedMachinesLights.Working);

        public override void CompTick()
        {
            if (glower != null && parent.IsHashIntervalTick(60)) glower.UpdateLit(parent.Map);
        }

        public override void CompTickRare() => glower?.UpdateLit(parent.Map);

        /// <summary>Dark, Idle or Working now, read from the machine (the kernel's rule).</summary>
        public int StateNow()
        {
            bool running = false;
            if (processor != null)
            {
                Process p = processor.Process;
                // "at work" as the donor's own comp reads it for its heat (Process != null && !Process.MissingIngredients):
                // Process.IsRunning turns false in a Forever bill once the hoppers are empty, while the load still cooks.
                running = processor.AllCompsOn && p != null && !p.MissingIngredients && !p.PickUpReady;
            }
            return RM_WreckedMachinesLights.State(level, WreckedMachinesSettings.lightsTellTheStory, power != null && power.PowerOn,
                parent.IsBrokenDown(), processor != null, running);
        }

        private int State()
        {
            int tick = Find.TickManager.TicksGame;
            // paused, the tick stands still: a switch flicked or a setting changed then is read by frames instead
            int frame = Time.frameCount;
            if (tick - cachedAt >= 15 || tick < cachedAt || frame - cachedFrame >= 30 || frame < cachedFrame)
            {
                cachedState = StateNow();
                cachedAt = tick;
                cachedFrame = frame;
            }
            return cachedState;
        }

        private static Graphic LayerGraphic(RM_LightLayer l, GraphicData gd)
        {
            string key = l.texPath + (l.bloom ? "|b" : "|a") + gd.drawSize;
            if (!LayerGraphics.TryGetValue(key, out Graphic g))
            {
                g = GraphicDatabase.Get<Graphic_Multi>(l.texPath, l.bloom ? ShaderDatabase.MoteGlow : ShaderDatabase.TransparentPostLight,   // fire is not dimmed by the night (WM-R12)
                   
                    gd.drawSize, Color.white, Color.white, gd, null);
                LayerGraphics[key] = g;
            }
            return g;
        }

        /// <summary>The fire's smoke, only while the machine works and the game runs (the clock stands still in a pause). Kludged:
        /// fits and gaps, thick; Refurbished: an even thin breath with a puff now and then; the Original: a faint even breath.</summary>
        private void Smoke(int state, double t, Rot4 rot, GraphicData gd, Vector3 basePos)
        {
            if (state != RM_WreckedMachinesLights.Working) return;
            Vector2 at = Props.SmokeFor(rot);
            if (at.x < 0f || t < nextSmoke || parent.Map == null) return;
            if (nextSmoke <= 0 || t - nextSmoke > 10) { nextSmoke = t + 0.2; return; }
            Vector2 size = gd.drawSize;
            if (rot.IsHorizontal && parent.Graphic != null && !parent.Graphic.ShouldDrawRotated && gd.graphicClass != typeof(Graphic_Single))
                size = new Vector2(size.y, size.x);
            Vector3 pos = basePos;
            pos.x += (at.x - 0.5f) * size.x;
            pos.z += (0.5f - at.y) * size.y;
            float puff; double wait;
            if (style == RM_WreckedMachinesLights.Gutter) { puff = Rand.Range(0.7f, 1.5f); wait = Rand.Chance(0.3f) ? Rand.Range(1.5f, 3.5f) : Rand.Range(0.12f, 0.5f); }
            else if (style == RM_WreckedMachinesLights.Surge) { puff = Rand.Chance(0.15f) ? 1.1f : 0.6f; wait = 1.6; }
            else { puff = 0.45f; wait = 2.4; }
            FleckMaker.ThrowSmoke(pos, parent.Map, puff);
            nextSmoke = t + wait;
        }

        public override void PostDraw()
        {
            if (parent.def.graphicData == null) return;
            int state = State();
            if (state == RM_WreckedMachinesLights.Dark) return;
            double t = RM_LightClock.Now;
            int seed = parent.thingIDNumber;
            Rot4 rot = parent.Rotation;
            GraphicData gd = parent.def.graphicData;
            Vector3 basePos = parent.DrawPos + Altitudes.AltIncVect;

            List<RM_LightLayer> layers = Props.layers;
            for (int i = 0; i < layers.Count; i++)
            {
                RM_LightLayer l = layers[i];
                float s = RM_WreckedMachinesLights.Strength(style, state, t, seed, l.channel, l.fire);
                float a = l.bloom ? Mathf.Clamp01(s - 1f) : Mathf.Clamp01(s);
                if (a < 0.01f) continue;
                if (layerGraphics == null || layerGraphics.Length != layers.Count) layerGraphics = new Graphic[layers.Count];
                Graphic g = layerGraphics[i] ?? (layerGraphics[i] = LayerGraphic(l, gd));
                Block.Clear();
                Block.SetColor(ShaderPropertyIDs.Color, new Color(1f, 1f, 1f, a));
                Vector3 pos = basePos + g.DrawOffset(rot);
                if (l.bloom) pos += Altitudes.AltIncVect;
                Graphics.DrawMesh(g.MeshAt(rot), pos, g.QuatFromRot(rot), g.MatAt(rot, parent), 0, null, 0, Block);
            }

            Smoke(state, t, rot, gd, basePos);

            List<RM_LightSpot> spots = Props.SpotsFor(rot, parent.def.rotatable);
            if (spots.Count == 0) return;
            Vector2 size = gd.drawSize;
            if (rot.IsHorizontal && parent.Graphic != null && !parent.Graphic.ShouldDrawRotated && parent.def.graphicData.graphicClass != typeof(Graphic_Single))
                size = new Vector2(size.y, size.x);
            Vector3 off = parent.Graphic != null ? parent.Graphic.DrawOffset(rot) : Vector3.zero;
            // west lamps borrowed from the east, on a picture the game flips (the fire layers flip with their mesh)
            bool mirror = RM_WreckedMachinesLights.MirrorsSpots(parent.def.rotatable && rot == Rot4.West, Props.spotsWest.Count > 0,
                parent.Graphic != null && parent.Graphic.WestFlipped);
            for (int i = 0; i < spots.Count; i++)
            {
                RM_LightSpot sp = spots[i];
                float s = RM_WreckedMachinesLights.Strength(style, state, t, seed, sp.channel, sp.fire);
                if (s < 0.01f) continue;
                Vector3 pos = basePos + off + Altitudes.AltIncVect;
                pos.x += (RM_WreckedMachinesLights.SpotX(sp.at.x, mirror) - 0.5f) * size.x;
                pos.z += (0.5f - sp.at.y) * size.y;
                // above 1 the glow swells a little as well as brightening
                float swell = 1f + 0.35f * Mathf.Clamp01(s - 1f);
                Vector3 scale = new Vector3(sp.size.x * size.x * swell, 1f, sp.size.y * size.y * swell);
                Color c = sp.color;
                c.a *= Mathf.Min(s, 1.4f) / 1.4f + 0.0001f;
                Block.Clear();
                Block.SetColor(ShaderPropertyIDs.Color, c);
                Graphics.DrawMesh(MeshPool.plane10, Matrix4x4.TRS(pos, Quaternion.AngleAxis(RM_WreckedMachinesLights.SpotAngle(sp.angle, mirror), Vector3.up), scale), GlowMat, 0, null, 0, Block);
            }
        }

        /// <summary>The proof's line: "LIGHT state &lt;Dark|Idle|Working&gt; | style ... | level n | layers n | spots n | strengths a,b,..".</summary>
        public string Describe()
        {
            int state = StateNow();
            var sb = new StringBuilder();
            sb.Append("LIGHT state ").Append(StateName(state)).Append(" | style ").Append(StyleName(style)).Append(" | level ").Append(level)
              .Append(" | layers ").Append(Props.layers.Count).Append(" | spots ").Append(Props.SpotsFor(parent.Rotation, parent.def.rotatable).Count).Append(" | strengths ");
            double t = RM_LightClock.Now;
            var seen = new HashSet<int>();
            bool first = true;
            foreach (RM_LightLayer l in Props.layers)
                if (!l.bloom && seen.Add(l.channel))
                {
                    if (!first) sb.Append(',');
                    first = false;
                    sb.Append(RM_WreckedMachinesLights.Strength(style, state, t, parent.thingIDNumber, l.channel, l.fire).ToString("0.###", CultureInfo.InvariantCulture));
                }
            foreach (RM_LightSpot s in Props.SpotsFor(parent.Rotation, parent.def.rotatable))
                if (seen.Add(1000 + s.channel))
                {
                    if (!first) sb.Append(',');
                    first = false;
                    sb.Append(RM_WreckedMachinesLights.Strength(style, state, t, parent.thingIDNumber, s.channel, s.fire).ToString("0.###", CultureInfo.InvariantCulture));
                }
            return sb.ToString();
        }

        public static string StateName(int s) => s == RM_WreckedMachinesLights.Working ? "Working" : s == RM_WreckedMachinesLights.Idle ? "Idle" : "Dark";

        public static string StyleName(int s) => s == RM_WreckedMachinesLights.Gutter ? "Gutter" : s == RM_WreckedMachinesLights.Surge ? "Surge" : "Steady";
    }
}
