// The few types that HeldPictures.cs names, with no game behind them.
using System;
using System.Collections.Generic;
using System.Reflection;

namespace UnityEngine
{
    public class Texture { public string name; }
    public class Texture2D : Texture { }
    public class Shader { public static int PropertyToID(string name) => name.GetHashCode(); }
    public class Material
    {
        public string name;
        public readonly Dictionary<int, Texture> slots = new Dictionary<int, Texture>();
        public bool HasProperty(int id) => slots.ContainsKey(id);
        public Texture GetTexture(int id) => slots[id];
        public void SetTexture(int id, Texture t) => slots[id] = t;
    }
}

namespace HarmonyLib
{
    public static class AccessTools
    {
        public static FieldInfo Field(Type type, string name) => type.GetField(name, BindingFlags.Static | BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
    }
}

namespace Verse
{
    using UnityEngine;

    public class StaticConstructorOnStartup : Attribute { }
    public static class ShaderPropertyIDs { public static readonly int MaskTex = Shader.PropertyToID("_MaskTex"); }
    public static class LongEventHandler
    {
        public static readonly List<Action> waiting = new List<Action>();
        public static void ExecuteWhenFinished(Action a) => waiting.Add(a);
    }
    public static class Log
    {
        public static readonly List<string> warnings = new List<string>();
        public static void Warning(string s) => warnings.Add(s);
    }
    public static class ContentFinder<T> where T : class
    {
        public static readonly Dictionary<string, T> theGames = new Dictionary<string, T>(), theMods = new Dictionary<string, T>();
        public static T TryFindAssetInModBundles(string path) => theGames.TryGetValue(path, out T t) ? t : null;
        public static T Get(string path, bool reportFailure) => theMods.TryGetValue(path, out T t) ? t : TryFindAssetInModBundles(path);
    }
    public class ModAssemblyHandler { public List<Assembly> loadedAssemblies = new List<Assembly>(); }
    public class ModContentHolder<T> { public Dictionary<string, T> contentList = new Dictionary<string, T>(); }
    public class ModContentPack
    {
        public ModAssemblyHandler assemblies = new ModAssemblyHandler();
        public ModContentHolder<Texture2D> textures = new ModContentHolder<Texture2D>();
        public ModContentHolder<T> GetContentHolder<T>() => (ModContentHolder<T>)(object)textures;
    }
    public static class LoadedModManager { public static List<ModContentPack> RunningModsListForReading = new List<ModContentPack>(); }
    public static class GenTypes
    {
        public static List<Type> types = new List<Type>();
        public static List<Type> AllTypesWithAttribute<T>() where T : Attribute => types;
    }
    public struct MaterialRequest { public int n; }
    public static class MaterialPool { private static readonly Dictionary<MaterialRequest, Material> matDictionary = new Dictionary<MaterialRequest, Material>(); public static Dictionary<MaterialRequest, Material> All => matDictionary; }
}
