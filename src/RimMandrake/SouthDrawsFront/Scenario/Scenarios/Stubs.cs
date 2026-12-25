// The smallest fake Verse/RimWorld that SouthDrawsFrontPawn.cs compiles against. Only the members it reads exist; a new
// one it starts reading breaks this build, which is the signal to extend the fake rather than to test around it.
// Pawn_DrawTracker.DrawPos below is vanilla 1.6's line (decomp Verse/Pawn_DrawTracker.cs:43) as the transpiler leaves
// it: SeededYOffset's read replaced by SouthDrawsFrontPawn.OrderedYOffset(this, pawn).
namespace UnityEngine.Rendering
{
    public enum IndexFormat { UInt16, UInt32 }
}

namespace UnityEngine
{
    using System;
    using System.Collections.Generic;

    public struct Vector3
    {
        public float x, y, z;
        public Vector3(float x, float y, float z) { this.x = x; this.y = y; this.z = z; }
    }
    public struct Vector2
    {
        public float x, y;
        public Vector2(float x, float y) { this.x = x; this.y = y; }
        public static Vector2 LerpUnclamped(Vector2 a, Vector2 b, float t) => new Vector2(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t);
    }
    public struct Vector4
    {
        public float x, y, z, w;
        public Vector4(float x, float y, float z, float w) { this.x = x; this.y = y; this.z = z; this.w = w; }
    }
    public struct Bounds { public Vector3 center; }
    public class Object { public static void Destroy(object o) { } }
    public struct Color
    {
        public float r, g, b, a;
        public Color(float r, float g, float b, float a) { this.r = r; this.g = g; this.b = b; this.a = a; }
        public static Color white => new Color(1f, 1f, 1f, 1f);
        private static byte ToByte(float v) => (byte)Mathf.RoundToInt((v < 0f ? 0f : v > 1f ? 1f : v) * 255f);
        public static implicit operator Color32(Color c) => new Color32(ToByte(c.r), ToByte(c.g), ToByte(c.b), ToByte(c.a));
    }
    public struct Color32
    {
        public byte r, g, b, a;
        public Color32(byte r, byte g, byte b, byte a) { this.r = r; this.g = g; this.b = b; this.a = a; }
        public static Color32 LerpUnclamped(Color32 a, Color32 b, float t) => new Color32(
            (byte)(a.r + (b.r - a.r) * t), (byte)(a.g + (b.g - a.g) * t), (byte)(a.b + (b.b - a.b) * t), (byte)(a.a + (b.a - a.a) * t));
    }
    public struct Rect : IEquatable<Rect>
    {
        public float x, y, width, height;
        public Rect(float x, float y, float width, float height) { this.x = x; this.y = y; this.width = width; this.height = height; }
        public Vector2 size => new Vector2(width, height);
        public Vector2 position => new Vector2(x, y);
        public static Rect MinMaxRect(float xmin, float ymin, float xmax, float ymax) => new Rect(xmin, ymin, xmax - xmin, ymax - ymin);
        public bool Equals(Rect o) => x == o.x && y == o.y && width == o.width && height == o.height;
        public override bool Equals(object o) => o is Rect r && Equals(r);
        public override int GetHashCode() => HashCode.Combine(x, y, width, height);
    }
    public enum FilterMode { Point, Bilinear, Trilinear }
    public enum TextureWrapMode { Repeat, Clamp }
    public enum TextureFormat { RGBA32 }
    public enum RenderTextureFormat { ARGB32 }
    public class Texture { public string name; public int width = 8, height = 8; public FilterMode filterMode; }
    public class Texture2D : Texture
    {
        public TextureWrapMode wrapMode;
        private Color32[] pixels;
        public Texture2D(int w, int h, TextureFormat f, bool mip) { width = w; height = h; pixels = new Color32[w * h]; }
        public void ReadPixels(Rect r, int destX, int destY)
        {
            for (int i = 0; i < pixels.Length; i++) pixels[i] = new Color32(255, 255, 255, 255);
        }
        public Color32[] GetPixels32() => (Color32[])pixels.Clone();
        public void SetPixels32(Color32[] px) => pixels = (Color32[])px.Clone();
        public void Apply(bool updateMipmaps, bool makeNoLongerReadable) { }
    }
    public class RenderTexture : Texture
    {
        public static RenderTexture active;
        public static RenderTexture GetTemporary(int w, int h, int depth, RenderTextureFormat f) => new RenderTexture { width = w, height = h };
        public static void ReleaseTemporary(RenderTexture rt) { }
    }
    public class Shader { }
    public class Material
    {
        public string name;
        public Texture mainTexture;
        public Color color;
        public int renderQueue = 2450;
        public Shader shader;
        public Material(Shader s = null) { shader = s; }
        private readonly Dictionary<int, float> floats = new Dictionary<int, float>();
        public float GetFloat(int id) => floats.TryGetValue(id, out float v) ? v : 0f;
        public void SetFloat(int id, float v) { floats[id] = v; }
        public Material(Material of) { name = of.name; mainTexture = of.mainTexture; color = of.color; renderQueue = of.renderQueue; shader = of.shader; }
    }
    public class Mesh
    {
        public string name;
        public Rendering.IndexFormat indexFormat;
        public readonly List<Vector3> Verts = new List<Vector3>();
        public readonly List<Vector3> Uvs = new List<Vector3>();
        public readonly List<Color32> Colors = new List<Color32>();
        public readonly List<int> Tris = new List<int>();
        public readonly Dictionary<int, List<Vector4>> Uv4 = new Dictionary<int, List<Vector4>>();
        public void MarkDynamic() { }
        public void RecalculateBounds() { }
        public Bounds bounds;
        public int vertexCount => Verts.Count;
        public void SetUVs(int channel, List<Vector4> u) => Uv4[channel] = new List<Vector4>(u);
        public void Clear() { Verts.Clear(); Uvs.Clear(); Colors.Clear(); Tris.Clear(); Uv4.Clear(); }
        public void SetVertices(List<Vector3> v) { Verts.Clear(); Verts.AddRange(v); }
        public void SetUVs(int channel, List<Vector3> u) { Uvs.Clear(); Uvs.AddRange(u); }
        public void SetColors(List<Color32> c) { Colors.Clear(); Colors.AddRange(c); }
        public void SetTriangles(List<int> t, int submesh) { Tris.Clear(); Tris.AddRange(t); }
    }
    public struct Matrix4x4
    {
        public float m11, m13;
        public static readonly Matrix4x4 identity = new Matrix4x4 { m11 = 1f };
    }
    public static class Graphics
    {
        public static readonly List<(Mesh mesh, Material mat)> Drawn = new List<(Mesh, Material)>();
        public static void Blit(Texture src, RenderTexture dst, Vector2 scale, Vector2 offset) { RenderTexture.active = dst; }
        public static void DrawMesh(Mesh mesh, Matrix4x4 matrix, Material mat, int layer) => Drawn.Add((mesh, mat));
    }
    public static class Time { public static int frameCount; }
    public static class Mathf
    {
        public static float Sin(float f) => (float)System.Math.Sin(f);
        public static float Min(float a, float b) => a < b ? a : b;
        public static float Max(float a, float b) => a > b ? a : b;
        public static int Min(int a, int b) => a < b ? a : b;
        public static int Max(int a, int b) => a > b ? a : b;
        public static int RoundToInt(float a) => (int)Math.Round(a);
        public static int Clamp(int v, int a, int b) => v < a ? a : v > b ? b : v;
        public static int FloorToInt(float a) => (int)Math.Floor(a);
        public static int CeilToInt(float a) => (int)Math.Ceiling(a);
        public static float Abs(float a) => a < 0f ? -a : a;
    }
}

namespace RimMandrake.SouthDrawsFront
{
    using Verse;

    public static class SouthDrawsFrontSettings
    {
        public static bool southDrawsFront = true;
        public static bool crownsOverFog = true;
    }

    public static partial class SouthDrawsFrontPatches
    {
        private static bool pawnRouted = true, printRouted = true, animalsRouted = true, plantsOverRouted = true;
        public static float MatureCells(ThingDef def) => 0f;
    }
}

namespace RimWorld
{
    public static class VersionControl { public static int CurrentMajor = 1, CurrentMinor = 7; }
    public enum PawnPosture { Standing, LayingOnGroundNormal }
    public class Pawn_FlightTracker
    {
        public bool Flying;
        public float PositionOffsetFactor;
    }
}

namespace Verse
{
    using System.Collections.Generic;
    using RimMandrake.SouthDrawsFront;
    using UnityEngine;

    public struct IntVec3
    {
        public int x, y, z;
        public IntVec3(int x, int y, int z) { this.x = x; this.y = y; this.z = z; }
    }

    public struct CellRect
    {
        public int minX, maxX, minZ, maxZ;
        public bool Contains(IntVec3 c) => c.x >= minX && c.x <= maxX && c.z >= minZ && c.z <= maxZ;
    }

    public class CameraDriver { public CellRect CurrentViewRect; }

    public static class Find
    {
        public static Map CurrentMap;
        public static CameraDriver CameraDriver = new CameraDriver();
    }

    public static class ShaderDatabase
    {
        public static readonly Shader Transparent = new Shader(), CutoutPlant = new Shader(), TransparentPlant = new Shader();
        public static Shader LoadShader(string path) => new Shader();
    }
    public class StaticConstructorOnStartupAttribute : System.Attribute { }
    public static class ShaderPropertyIDs { public static readonly int SwayHead = 1; }
    public static class DebugViewSettings { public static bool drawFog = true, drawLightingOverlay = true; }
    public static class WindManager { public static void Notify_PlantMaterialCreated(Material m) { } }
    public static class MatBases
    {
        public static readonly Material FogOfWar = new Material { name = "FogOfWar", renderQueue = 3175 };
        public static readonly Material LightOverlay = new Material { name = "LightOverlay", renderQueue = 3100, color = new Color(1f, 1f, 1f, 1f) };
    }
    public class BuildingProperties { public bool isNaturalRock; }
    public class RoofDef { public bool isNatural, isThickRoof; }
    public class Building : Thing { }
    public class EdificeGrid { public Building[] InnerArray; }
    public class RoofGrid
    {
        public RoofDef[] roofs;
        public RoofDef RoofAt(int i) => roofs[i];
    }
    public class GlowGrid
    {
        public Color32[] glow;
        public Color32 VisualGlowAt(int i) => glow[i];
    }
    public enum DrawPhase { ParallelPreDraw, Draw }
    public class Section { public const int Size = 17; public Map map; public IntVec3 botLeft; }
    public class SectionLayer_Things { }
    public class SectionLayer_ThingsGeneral : SectionLayer_Things { }

    public enum ThingRequestGroup { Corpse, Plant }

    public class ThingDef
    {
        public string defName = "Thing";
        public BuildingProperties building;
        public bool holdsRoof, blockLight;
        public AltitudeLayer altitudeLayer;
    }

    public class Thing
    {
        public IntVec3 Position;
        public ThingDef def = new ThingDef();
        public Vector3 DrawPos;
        public Map Map;
    }

    public class MapPawns { public List<Pawn> AllPawnsSpawned = new List<Pawn>(); }

    public class ListerThings
    {
        public List<Thing> Corpses = new List<Thing>();
        public List<Thing> Plants = new List<Thing>();
        public List<Thing> ThingsInGroup(ThingRequestGroup g) => g == ThingRequestGroup.Corpse ? Corpses : Plants;
    }

    public class FogGrid
    {
        private readonly HashSet<(int, int)> fogged = new HashSet<(int, int)>();
        public int across;
        public void SetFogged(IntVec3 c) => fogged.Add((c.x, c.z));
        public void Clear(IntVec3 c) => fogged.Remove((c.x, c.z));
        public bool IsFogged(int i) => fogged.Contains((i % across, i / across));
        public bool IsFogged(IntVec3 c) => fogged.Contains((c.x, c.z));
    }

    public class Map
    {
        public IntVec3 Size;
        public MapPawns mapPawns = new MapPawns();
        public ListerThings listerThings = new ListerThings();
        public FogGrid fogGrid = new FogGrid();
        public EdificeGrid edificeGrid = new EdificeGrid();
        public RoofGrid roofGrid = new RoofGrid();
        public GlowGrid glowGrid = new GlowGrid();
        public Map(int sizeZ)
        {
            Size = new IntVec3(sizeZ, 1, sizeZ);
            fogGrid.across = sizeZ;
            edificeGrid.InnerArray = new Building[sizeZ * sizeZ];
            roofGrid.roofs = new RoofDef[sizeZ * sizeZ];
            glowGrid.glow = new Color32[sizeZ * sizeZ];
        }
    }

    public class PawnTweener
    {
        public Vector3 TweenedPos;
    }

    public class PawnRenderTree
    {
        private List<PawnGraphicDrawRequest> drawRequests = new List<PawnGraphicDrawRequest>();
    }

    public class PawnRenderer
    {
        public Vector3 SilhouettePos;
        public PawnRenderTree renderTree = new PawnRenderTree();
    }

    public class Pawn
    {
        public const float PawnLayerAltitude = 23 * 0.36585367f;   // AltitudeLayer.Pawn.AltitudeFor()
        public string label;
        public ThingDef def = new ThingDef();
        public Map Map;
        public RimWorld.Pawn_FlightTracker flight;
        public Pawn_DrawTracker Drawer;
        public RaceProperties RaceProps = new RaceProperties();
        public AgeTracker ageTracker = new AgeTracker();
        public PawnKindDef kindDef = new PawnKindDef();
        public Gender gender;
        public bool Spawned = true;
        public bool Dead;
        public bool Hidden;
        public Corpse Corpse;
        public RimWorld.PawnPosture Posture = RimWorld.PawnPosture.Standing;
        public IntVec3 PositionHeld;
        public Map MapHeld => Map;
        public RimWorld.PawnPosture GetPosture() => Posture;

        public Pawn(string label, Map map, float x, float z, float seededYOffset)
        {
            this.label = label;
            def.defName = label;
            Map = map;
            PositionHeld = new IntVec3((int)x, 0, (int)z);
            Drawer = new Pawn_DrawTracker(this, seededYOffset);
            Drawer.tweener.TweenedPos = new Vector3(x, 0f, z);
        }
    }

    public enum Gender { None, Male, Female }
    public class RaceProperties { public bool Humanlike; }
    public class GraphicData { public UnityEngine.Vector2 drawSize; }
    public class PawnKindLifeStage { public GraphicData bodyGraphicData, femaleGraphicData; }
    public class PawnKindDef { public System.Collections.Generic.List<PawnKindLifeStage> lifeStages = new System.Collections.Generic.List<PawnKindLifeStage> { null }; }
    public class AgeTracker { public PawnKindLifeStage CurKindLifeStage; }
    public class Corpse : Thing { public bool Spawned = true; public Pawn InnerPawn; }
    public enum AltitudeLayer { DoorMoveable = 14, LayingPawn = 20, Pawn = 23, FogOfWar = 34 }
    public struct PawnDrawParms { public UnityEngine.Matrix4x4 matrix; public bool Portrait, DrawNow; }
    public struct PawnGraphicDrawRequest { public UnityEngine.Matrix4x4 preDrawnComputedMatrix; }
    public static class Extensions
    {
        public static float AltitudeFor(this AltitudeLayer a) => (int)a * 0.36585367f;
        public static bool NullOrEmpty<T>(this System.Collections.Generic.List<T> l) => l == null || l.Count == 0;
        public static bool IsHiddenFromPlayer(this Pawn p) => p.Hidden;
    }

    public class Pawn_DrawTracker
    {
        private Pawn pawn;
        public PawnTweener tweener = new PawnTweener();
        public PawnRenderer renderer = new PawnRenderer();
        public float SeededYOffset { get; }

        public Pawn_DrawTracker(Pawn pawn, float seeded) { this.pawn = pawn; SeededYOffset = seeded; }

        private float FlightYOffset() => pawn.flight == null ? 0f : 0.03658537f * pawn.flight.PositionOffsetFactor;

        public float DrawPosY => Pawn.PawnLayerAltitude + FlightYOffset() + SouthDrawsFrontPawn.OrderedYOffset(this, pawn);
    }
}
