// Execute the production tick and draw callbacks without a Unity player.
using System;
using System.Collections.Generic;
using UnityEngine;
using Verse;

namespace RimMandrake.LeaningScrub.SelfTest
{
    internal static class LeaningScrubGaleDustCheck
    {
        public static bool Run()
        {
            var east = new Map { Heading = new Vector2(1, 0) };
            var west = new Map { Heading = new Vector2(-1, 0) };
            var overlay = new RM_WeatherOverlay_GaleDust();
            overlay.DrawOverlay(east);
            var eastBefore = east.DrawnOffsets;
            overlay.DrawOverlay(west);
            var westBefore = west.DrawnOffsets;

            overlay.TickOverlay(east, 1);
            overlay.TickOverlay(west, 1);
            overlay.DrawOverlay(east);
            overlay.DrawOverlay(west);

            bool pass = east.DrawnOffsets.first.x < eastBefore.first.x
                && east.DrawnOffsets.second.x < eastBefore.second.x
                && west.DrawnOffsets.first.x > westBefore.first.x
                && west.DrawnOffsets.second.x > westBefore.second.x;
            Console.WriteLine(pass ? "PASS Gale dust pans independently on opposite-wind maps"
                : "FAIL Gale dust offsets did not advance downwind on both opposite-wind maps");
            return pass;
        }
    }
}

namespace UnityEngine
{
    public struct Vector2
    {
        public float x, y;
        public Vector2(float x, float y) { this.x = x; this.y = y; }
        public static Vector2 zero => default;
        public static Vector2 operator -(Vector2 a, Vector2 b) => new Vector2(a.x - b.x, a.y - b.y);
        public static Vector2 operator *(Vector2 a, float k) => new Vector2(a.x * k, a.y * k);
        public static float Dot(Vector2 a, Vector2 b) => a.x * b.x + a.y * b.y;
        public string ToString(string format) => $"({x.ToString(format)}, {y.ToString(format)})";
    }

    public struct Color { public Color(float r, float g, float b) { } }
    public static class Shader
    {
        public static int PropertyToID(string name) => name == "_MainTex" ? 1 : 2;
    }
    public class Texture2D { }

    public class Material
    {
        private readonly Dictionary<int, Vector2> offsets = new Dictionary<int, Vector2>();
        public Material() { }
        public Material(Material original) { }
        public string name;
        public bool HasProperty(int property) => true;
        public void SetTexture(int property, Texture2D texture) { }
        public Vector2 GetTextureScale(int property) => new Vector2(1, 1);
        public Vector2 GetTextureOffset(int property) => offsets.GetValueOrDefault(property);
        public void SetTextureOffset(int property, Vector2 offset) => offsets[property] = offset;
    }
}

namespace Verse
{
    public class StaticConstructorOnStartupAttribute : Attribute { }
    public class Map
    {
        public Vector2 Heading;
        public (Vector2 first, Vector2 second) DrawnOffsets;
        public WeatherManager weatherManager;
    }
    public class WeatherManager { public WeatherDef curWeather; }
    public class WeatherDef
    {
        public string defName;
        public List<Type> overlayClasses;
    }
    public static class DefDatabase<T> { public static T GetNamedSilentFail(string name) => default; }
    public static class MatLoader { public static Material LoadMat(string path) => new Material(); }
    public static class ContentFinder<T> { public static T Get(string path, bool reportFailure) => default; }
    public static class Log { public static void ErrorOnce(string message, int key) => throw new Exception(message); }
    public static class Find
    {
        public static Map CurrentMap;
        public static TickManager TickManager = new TickManager();
    }
    public class TickManager
    {
        public int TicksGame => 1;
        public float TickRateMultiplier => 1;
    }
    public class WeatherOverlayDualPanner
    {
        protected Material worldOverlayMat;
        protected Color ForcedOverlayColor;
        protected float worldOverlayPanSpeed1, worldOverlayPanSpeed2;
        protected Vector2 worldPanDir1, worldPanDir2;

        public virtual void TickOverlay(Map map, float lerpFactor) { }
        public virtual void DrawOverlay(Map map)
        {
            map.DrawnOffsets = (worldOverlayMat.GetTextureOffset(Shader.PropertyToID("_MainTex")),
                worldOverlayMat.GetTextureOffset(Shader.PropertyToID("_MainTex2")));
        }
        public virtual void Reset() { }
    }
}

namespace RimMandrake.LeaningScrub
{
    public class RM_MapComponent_Lean
    {
        public Vector2 Downwind;
        public static RM_MapComponent_Lean For(Map map) => new RM_MapComponent_Lean { Downwind = map.Heading };
    }
    public static class RM_WindCalendar { public static bool On(bool enabled) => enabled; }
    public static class RM_LeaningScrubSettings { public static bool galeDustOverlayEnabled = true; }
}
