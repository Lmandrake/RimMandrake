using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Repaint
{
    /// RimWorld 1.7 runs its static constructors once before any mod is loaded (Root.CheckGlobalInit queues StaticConstructorOnStartupUtility.CallAll).
    /// What they hold is then the game's own picture for good: the buttons Draft, Attack, Cancel, Cut plants, the blades of the wind turbine and the watermill. A picture that a
    /// mod ships at the same path is found by nobody who asked before. Once the mods are loaded, each held picture that this mod paints again is asked for again.
    [StaticConstructorOnStartup]
    public static class HeldPictures
    {
        private const BindingFlags Fields = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.DeclaredOnly;
        private static readonly Dictionary<string, List<string>> pathsByName = new Dictionary<string, List<string>>(StringComparer.OrdinalIgnoreCase);
        private static readonly HashSet<Texture> ours = new HashSet<Texture>();
        private static int fields, materials;

        static HeldPictures()
        {
            LongEventHandler.ExecuteWhenFinished(() => Renew(null));      // after the static constructors of every mod
        }

        /// The base game's pictures lie in the resources of the program, those of the expansions in the bundles of their mods (ContentFinder.Get looks in this order).
        /// The picture that the game finds now where it found `held` before; null when `held` is no picture that this mod paints again.
        private static Texture2D Now(Texture held)
        {
            if (held == null || ours.Contains(held) || !pathsByName.TryGetValue(held.name, out List<string> paths))
                return null;
            foreach (string path in paths)
                if (Resources.Load<Texture2D>(GenFilePaths.ContentPath<Texture2D>() + path) == held || ContentFinder<Texture2D>.TryFindAssetInModBundles(path) == held)
                {
                    Texture2D now = ContentFinder<Texture2D>.Get(path, false);
                    return ReferenceEquals(now, held) ? null : now;
                }
            return null;
        }

        /// With `left` null: every held picture is renewed. Else nothing changes, and `left` gets the name of each holder of an old picture.
        private static void Renew(List<string> left)
        {
            if (pathsByName.Count == 0)
                foreach (ModContentPack pack in LoadedModManager.RunningModsListForReading)
                    if (pack.assemblies.loadedAssemblies.Contains(typeof(HeldPictures).Assembly))
                        foreach (KeyValuePair<string, Texture2D> kv in pack.GetContentHolder<Texture2D>().contentList)
                        {
                            string name = kv.Key.Substring(kv.Key.LastIndexOf('/') + 1);
                            if (!pathsByName.TryGetValue(name, out List<string> paths))
                                pathsByName[name] = paths = new List<string>();
                            paths.Add(kv.Key);
                            ours.Add(kv.Value);
                        }

            foreach (Type type in GenTypes.AllTypesWithAttribute<StaticConstructorOnStartup>())
            {
                // Another mod's class may fail to be read (its static constructor threw, or a field's type is from an absent mod). Its own
                // pictures are then left; the other classes and the materials are still renewed.
                try
                {
                    Renew(type, left);
                }
                catch (Exception e)
                {
                    if (left == null)      // said once, at the start; Report() passes over the class again
                        Log.Warning("[Repaint] could not renew the pictures that " + type.FullName + " holds: " + e.GetType().Name + ": " + e.Message);
                }
            }

            foreach (DesignationCategoryDef category in DefDatabase<DesignationCategoryDef>.AllDefsListForReading)
                foreach (Designator button in category.AllResolvedDesignators)
                    Renew(button, left);

            var pool = AccessTools.Field(typeof(MaterialPool), "matDictionary").GetValue(null) as Dictionary<MaterialRequest, Material>;
            if (pool == null)
                return;
            foreach (Material material in pool.Values)
            {
                if (material == null)
                    continue;
                foreach (int slot in new[] { Shader.PropertyToID("_MainTex"), ShaderPropertyIDs.MaskTex })
                {
                    Texture2D now = material.HasProperty(slot) ? Now(material.GetTexture(slot)) : null;
                    if (now == null)
                        continue;
                    if (left == null) { material.SetTexture(slot, now); materials++; }
                    else left.Add(material.name);
                }
            }
        }

        /// A button of the build menus is made before the renewal; Designator_PlantsCut then copies the old picture of its class.
        private static void Renew(Designator button, List<string> left)
        {
            Texture2D now = Now(button.icon);
            if (now != null)
            {
                if (left == null) { button.icon = now; fields++; }
                else left.Add(button.GetType().Name + ".icon");
            }
            if (button is Designator_Dropdown many)
                foreach (Designator inside in many.Elements)
                    Renew(inside, left);
        }

        private static void Renew(Type type, List<string> left)
        {
            if (type.ContainsGenericParameters)
                return;
            foreach (FieldInfo field in type.GetFields(Fields))
            {
                if (field.IsLiteral)
                    continue;
                if (field.FieldType == typeof(Texture2D))
                {
                    Texture2D now = Now(field.GetValue(null) as Texture2D);
                    if (now == null)
                        continue;
                    if (left == null) { field.SetValue(null, now); fields++; }
                    else left.Add(type.Name + "." + field.Name);
                }
                else if (field.FieldType == typeof(Texture2D[]) && field.GetValue(null) is Texture2D[] many)
                    for (int i = 0; i < many.Length; i++)
                    {
                        Texture2D now = Now(many[i]);
                        if (now == null)
                            continue;
                        if (left == null) { many[i] = now; fields++; }
                        else left.Add(type.Name + "." + field.Name + "[" + i + "]");
                    }
            }
        }

        /// For repaint_live.py: how many held pictures were renewed at the start, and who still holds an old one.
        public static string Report()
        {
            var left = new List<string>();
            Renew(left);
            return "renewed fields=" + fields + " materials=" + materials + " left=" + left.Count + " " + string.Join(" ", left);
        }
    }
}
