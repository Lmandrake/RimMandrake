using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.PaintedClothes
{
    [StaticConstructorOnStartup]
    public static class PaintedClothesStartup
    {
        static PaintedClothesStartup() { Wardrobe.Install(); Figure.Install(); Heads.Install(); HairUnderHats.Install(); }
    }

    // The painted people of the mod Faces: the woman and the Hulk have a torso slimmer than the game's, and the eyes of every
    // painted head sit higher than the edge of the game's hats. Is this person one of them now? Asked by name, so neither mod
    // needs the other. No Faces, or a Faces without these doors: no.
    internal static class PaintedPeople
    {
        private static readonly MethodInfo gene = Door("RM_FaceLookup", "ByGene"), head = Door("RM_FaceLookup", "ByHead"), torso = Door("RM_PawnRenderNode_Body", "Own");
        private static readonly FieldInfo eyes = Field("paintedEyes");

        private static MethodInfo Door(string type, string method)
        {
            Type t = AccessTools.TypeByName("RM_Faces." + type);
            MethodInfo m = t == null ? null : AccessTools.Method(t, method);
            if (t != null && m == null) Log.Warning(Wardrobe.LogTag + " the mod Faces has no " + type + "." + method + "; clothes on its painted people keep the size and place of the game's.");
            return m;
        }

        private static FieldInfo Field(string name)
        {
            Type t = AccessTools.TypeByName("RM_Faces.RM_FaceDef");
            return t == null ? null : AccessTools.Field(t, name);
        }

        private static object Record(Pawn p) => p == null || gene == null || head == null ? null : gene.Invoke(null, new object[] { p }) ?? head.Invoke(null, new object[] { p });

        public static bool Torso(Pawn p) => torso != null && Record(p) is object def && torso.Invoke(null, new[] { p, def }) != null;

        public static bool Head(Pawn p) => eyes != null && Record(p) is object def && true.Equals(eyes.GetValue(def));
    }

    // Which picture a worn garment gets. The game builds one graphic for a garment and a body in
    // ApparelGraphicRecordGetter.TryGetGraphicApparel; after it (and after every other mod's patch) this swaps the graphic:
    //   * the pictures at that path are the game's own, and we have painted them -> our painting (Textures/RM_PaintedClothes/<path>);
    //   * they are another mod's, and the player said yes to that mod -> the program takes the black outline off (RM_Unline.cs). A worker thread
    //     does it; until it is ready the garment shows as drawn. The new pictures live in memory only, under the content of this mod;
    //   * they are another mod's, and that mod brings the second set for the painted people itself (Textures/RM_PaintedClothes/OnPaintedBodies/<path>)
    //     -> they get it, and everybody else gets the mod's first set; so with the set for under a collar (Textures/RM_PaintedClothes/UnderCollars/<path>);
    //   * else the garment stays as drawn.
    // A hat of the first or the third kind has more sets than two: RM_Heads.cs picks the one for the head that wears it.
    // Main thread only, apart from the worker's queue.
    public static class Wardrobe
    {
        public const string HarmonyId = "mandrake.rm.paintedclothes";
        public const string LogTag = "[RimMandrake Painted Clothes]";
        internal const string Slim = Ours + "OnPaintedBodies/";
        internal const string Ours = "RM_PaintedClothes/";
        private const string Made = "RM_LinesOff";
        private static readonly string[] Sides = { "_north", "_east", "_south", "_west" };

        private enum State { AsDrawn, Painted, Waiting, LinesOff }

        private sealed class Garment
        {
            public State State;
            public string Path;                                        // where the pictures to use are
            public bool Mask;                                          // painted: a mask says which parts the dye leaves alone
            public string Slim;                                        // painted, for the body: the same for the painted people of the mod Faces, or null
            public List<Pawn> Wearers;                                 // who is to be drawn anew when the worker is ready
        }

        private sealed class Job
        {
            public string Path; public int Version; public string[] Side; public Picture[] Image, Mask; public Unline.Result[] Done; public Exception Fault;
            public float Fold, Round;
        }

        private static readonly Dictionary<string, Garment> garments = new Dictionary<string, Garment>();
        private static readonly ConcurrentQueue<Job> ready = new ConcurrentQueue<Job>();
        private static int version, working, madeCount;
        private static long madeMs;                                 // what the program cost, over all threads
        private static bool routed;
        private static MethodInfo standRecache;

        public static string Status
        {
            get
            {
                if (!routed) return "NOT patched: the clothes are the game's own. The log says why.";
                int Count(State s) => garments.Values.Count(g => g.State == s);
                return "Seen in this game so far: " + Count(State.Painted) + " painted, " + Count(State.LinesOff) + " with the outline taken off, "
                    + Count(State.AsDrawn) + " as drawn" + (working > 0 ? ", " + working + " in work." : ".");
            }
        }

        public static void Install()
        {
            try
            {
                var harmony = new Harmony(HarmonyId);
                MethodInfo getter = AccessTools.Method(typeof(ApparelGraphicRecordGetter), nameof(ApparelGraphicRecordGetter.TryGetGraphicApparel));
                MethodInfo update = AccessTools.Method(typeof(Root), nameof(Root.Update));
                if (getter == null || update == null) { Log.Error(LogTag + " the game has no " + (getter == null ? "TryGetGraphicApparel" : "Root.Update") + "; the clothes stay the game's own."); return; }
                harmony.Patch(getter, postfix: new HarmonyMethod(typeof(Wardrobe), nameof(AfterGetter)) { priority = Priority.Last });
                harmony.Patch(update, postfix: new HarmonyMethod(typeof(Wardrobe), nameof(AfterUpdate)));
                standRecache = AccessTools.Method(typeof(Building_OutfitStand), "RecacheGraphics");
                routed = true;
            }
            catch (Exception e) { Log.Error(LogTag + " could not patch the game; the clothes stay the game's own: " + e); }
        }

        private static void AfterGetter(Apparel apparel, bool forStatue, bool __result, ref ApparelGraphicRecord rec)
        {
            if (!__result || rec.graphic == null || rec.graphic.GetType() != typeof(Graphic_Multi)) return;
            string path = rec.graphic.path;
            if (path.NullOrEmpty() || path.StartsWith(Ours) || path.StartsWith(Made)) return;
            try
            {
                Garment g = Of(path, apparel?.Wearer);
                if (g.State != State.Painted && g.State != State.LinesOff) return;
                Shader shader = rec.graphic.Shader;
                if (g.State == State.Painted && !forStatue) shader = g.Mask ? ShaderDatabase.CutoutComplex : ShaderDatabase.Cutout;
                Pawn p = forStatue ? null : apparel?.Wearer;
                bool fitted = p?.story?.bodyType != null && path.EndsWith("_" + p.story.bodyType.defName);      // a garment of the body; else a hat
                string own = p == null ? g.Path : fitted ? HeadRules.Body(g.Path, g.Slim, Heads.CollarCut(p, path), g.Slim != null && PaintedPeople.Torso(p)) : Heads.Picture(p, path) ?? g.Path;
                rec = new ApparelGraphicRecord(GraphicDatabase.Get<Graphic_Multi>(own, shader, rec.graphic.drawSize, rec.graphic.color, rec.graphic.colorTwo), rec.sourceApparel);
            }
            catch (Exception e)
            {
                garments[path] = new Garment { State = State.AsDrawn };
                Log.ErrorOnce(LogTag + " the garment " + path + " stays as drawn: " + e, path.GetHashCode() ^ 0x52A1);
            }
        }

        private static Garment Of(string path, Pawn wearer)
        {
            if (garments.TryGetValue(path, out Garment g))
            {
                if (g.State == State.Waiting && wearer != null && !g.Wearers.Contains(wearer)) g.Wearers.Add(wearer);
                return g;
            }
            ModContentPack owner = Owner(path);
            if (PaintedClothesSettings.painted && owner == null && Sides.Any(s => Tex(Ours + path + s) != null))
                g = new Garment { State = State.Painted, Path = Ours + path, Mask = Sides.Any(s => Tex(Ours + path + s + "m") != null),
                    Slim = Sides.Any(s => Tex(Slim + path + s) != null) ? Slim + path : null };
            else if (owner != null && (Heads.AnySet(path) || Heads.AnyCollarCut(path)))        // a mod of painted clothes with its own set for the painted people or for under a collar
                g = new Garment { State = State.Painted, Path = path, Mask = Sides.Any(s => Tex(path + s + "m") != null), Slim = Sides.Any(s => Tex(Slim + path + s) != null) ? Slim + path : null };
            else if (owner != null && OutlineAnswers.On(owner.PackageId))
                g = Start(path, wearer);
            else g = new Garment { State = State.AsDrawn };
            garments[path] = g;
            return g;
        }

        internal static Dictionary<string, Texture2D> Mine => PaintedClothesMod.Pack.GetContentHolder<Texture2D>().contentList;

        internal static bool Drawn(string path) => Sides.Any(s => Tex(path + s) != null);

        // Who painted the hat at this path: we (a hat of the game), or its own mod, which brings sets for our heads. Nobody: it is a drawing.
        internal enum Painter { Nobody, Us, ItsMod }

        internal static Painter PaintedBy(string path)
        {
            if (path.NullOrEmpty()) return Painter.Nobody;
            ModContentPack owner = Owner(path);
            if (owner == null) return Drawn(Ours + path) ? Painter.Us : Painter.Nobody;
            return owner.GetContentHolder<Texture2D>().contentList.Keys.Any(k => k.StartsWith(Slim)) ? Painter.ItsMod : Painter.Nobody;
        }

        private static Texture2D Tex(string path) => ContentFinder<Texture2D>.Get(path, reportFailure: false);

        // The mods whose pictures people wear, our own too: clothes, armour, hats, packs, styles, and other pictures for the game's clothes.
        // A mod that brings a second set for the painted people is painted already and has no outline to take off.
        private static List<ModContentPack> clothing;
        public static List<ModContentPack> ClothingMods => clothing ??= FindClothingMods();

        private static List<ModContentPack> FindClothingMods()
        {
            var worn = new HashSet<string>(StringComparer.OrdinalIgnoreCase);       // a bundle writes its names in small letters
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
                if (d.apparel != null)
                {
                    worn.Add(d.apparel.wornGraphicPath ?? "");
                    if (d.apparel.wornGraphicPaths != null) worn.UnionWith(d.apparel.wornGraphicPaths);
                }
            foreach (ThingStyleDef s in DefDatabase<ThingStyleDef>.AllDefsListForReading) worn.Add(s.wornGraphicPath ?? "");
            worn.Remove("");
            bool Worn(string name)                                      // <path>_south, or <path>_<body>_south
            {
                if (!Sides.Any(s => name.EndsWith(s, StringComparison.OrdinalIgnoreCase))) return false;
                string path = name.Substring(0, name.LastIndexOf('_'));
                return worn.Contains(path) || path.LastIndexOf('_') is int body && body > 0 && worn.Contains(path.Substring(0, body));
            }
            string folder = "/" + GenFilePaths.ContentPath<Texture2D>().Replace('\\', '/');
            bool Bundled(string asset)
            {
                int at = asset.IndexOf(folder, StringComparison.OrdinalIgnoreCase), end = asset.LastIndexOf('.');
                return at >= 0 && end > at + folder.Length && Worn(asset.Substring(at + folder.Length, end - at - folder.Length));
            }
            return LoadedModManager.RunningModsListForReading.Where(m => !m.IsOfficialMod && m != PaintedClothesMod.Pack && !m.GetContentHolder<Texture2D>().contentList.Keys.Any(k => k.StartsWith(Slim))
                && (m.GetContentHolder<Texture2D>().contentList.Keys.Any(Worn) || m.assetBundles.loadedAssetBundles.Any(b => b.GetAllAssetNames().Any(Bundled)))).OrderBy(m => m.Name).ToList();
        }

        // The mod whose pictures stand at this path; null = the game's own.
        private static ModContentPack Owner(string path)
        {
            List<ModContentPack> mods = LoadedModManager.RunningModsListForReading;
            for (int i = mods.Count - 1; i >= 0; i--)
            {
                ModContentPack mod = mods[i];
                if (mod.IsOfficialMod) continue;
                Dictionary<string, Texture2D> list = mod.GetContentHolder<Texture2D>().contentList;
                foreach (string side in Sides)
                {
                    if (list.ContainsKey(path + side)) return mod;
                    foreach (AssetBundle bundle in mod.assetBundles.loadedAssetBundles)
                        foreach (string folder in new[] { mod.FolderName, mod.PackageIdPlayerFacing })
                            if (bundle.Contains(System.IO.Path.Combine("Assets", "Data", folder, GenFilePaths.ContentPath<Texture2D>()) + path + side + ".png")) return mod;
                }
            }
            return null;
        }

        private static Garment Start(string path, Pawn wearer)
        {
            string made = Made + version + "/" + path;
            if (Sides.Any(s => Mine.ContainsKey(made + s))) return new Garment { State = State.LinesOff, Path = made };      // made before a switch went off and on
            var side = new List<string>(); var image = new List<Picture>(); var mask = new List<Picture>();
            foreach (string s in Sides)
            {
                Texture2D t = Tex(path + s);
                if (t == null) continue;
                side.Add(s); image.Add(Read(t));
                // The path is shared by callers using different shaders.
                Texture2D m = Tex(path + s + "m");
                mask.Add(m == null ? null : Read(m));
            }
            if (side.Count == 0) return new Garment { State = State.AsDrawn };
            var job = new Job { Path = path, Version = version, Side = side.ToArray(), Image = image.ToArray(), Mask = mask.ToArray(),
                Fold = PaintedClothesSettings.fold, Round = PaintedClothesSettings.round };
            var g = new Garment { State = State.Waiting, Path = made, Wearers = new List<Pawn>() };
            if (wearer == null) { Work(job); Finish(job, g); return g; }                 // an outfit stand asks once: it gets the answer now
            g.Wearers.Add(wearer); working++;
            ThreadPool.QueueUserWorkItem(_ => { Work(job); ready.Enqueue(job); });
            return g;
        }

        private static void Work(Job job)
        {
            var watch = System.Diagnostics.Stopwatch.StartNew();
            try
            {
                job.Done = new Unline.Result[job.Image.Length];
                for (int i = 0; i < job.Image.Length; i++) job.Done[i] = Unline.Run(job.Image[i], job.Mask[i], job.Fold, job.Round);
            }
            catch (Exception e) { job.Fault = e; }
            Interlocked.Add(ref madeMs, watch.ElapsedMilliseconds); Interlocked.Add(ref madeCount, job.Image.Length);
        }

        private static void AfterUpdate()
        {
            OutlineOffer.Look();
            if (working == 0) return;
            while (ready.TryDequeue(out Job job))
            {
                working--;
                if (job.Version != version || !garments.TryGetValue(job.Path, out Garment g) || g.State != State.Waiting) continue;
                List<Pawn> wearers = g.Wearers;
                Finish(job, g);
                if (g.State != State.LinesOff) continue;
                foreach (Pawn p in wearers) if (!p.Discarded) p.Drawer?.renderer?.SetAllGraphicsDirty();
            }
        }

        private static void Finish(Job job, Garment g)
        {
            g.Wearers = null; g.State = State.AsDrawn;
            if (job.Fault != null) { Log.ErrorOnce(LogTag + " the garment " + job.Path + " stays as drawn: " + job.Fault, job.Path.GetHashCode() ^ 0x52A1); return; }
            if (job.Done.All(d => d.Width <= 0f)) return;                                 // drawn without an outline: nothing to take off
            for (int i = 0; i < job.Side.Length; i++)
            {
                string name = g.Path + job.Side[i]; bool same = job.Done[i].Width <= 0f;
                Mine[name] = same ? Tex(job.Path + job.Side[i]) : Write(job.Done[i].Image, name);
                if (job.Mask[i] != null) Mine[name + "m"] = same ? Tex(job.Path + job.Side[i] + "m") : Write(job.Done[i].Mask, name + "m");
            }
            g.State = State.LinesOff;
        }

        internal static Picture Read(Texture2D t)
        {
            Texture2D copy = TextureAtlasHelper.MakeReadableTextureInstance(t);
            Color32[] c = copy.GetPixels32(); int w = copy.width, h = copy.height; var b = new byte[w * h * 4];
            UnityEngine.Object.Destroy(copy);
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    Color32 p = c[(h - 1 - y) * w + x]; int i = (y * w + x) * 4;
                    b[i] = p.r; b[i + 1] = p.g; b[i + 2] = p.b; b[i + 3] = p.a;
                }
            return new Picture(w, h, b);
        }

        internal static Texture2D Write(Picture p, string name)
        {
            var c = new Color32[p.W * p.H];
            for (int y = 0; y < p.H; y++)
                for (int x = 0; x < p.W; x++)
                {
                    int i = (y * p.W + x) * 4; c[(p.H - 1 - y) * p.W + x] = new Color32(p.Rgba[i], p.Rgba[i + 1], p.Rgba[i + 2], p.Rgba[i + 3]);
                }
            var t = new Texture2D(p.W, p.H, TextureFormat.RGBA32, true) { name = name, filterMode = FilterMode.Trilinear, anisoLevel = 2, wrapMode = TextureWrapMode.Clamp };
            t.SetPixels32(c); t.Apply(true); t.Compress(true);
            return t;
        }

        // A setting changed: every garment is chosen anew, and everybody is drawn anew. `made`: the program itself has new values.
        public static void Changed(bool made)
        {
            if (made) version++;
            garments.Clear(); HairUnderHats.Changed();
            RedrawAll();
        }

        internal static void RedrawAll()
        {
            if (Current.ProgramState != ProgramState.Playing) return;
            foreach (Map map in Find.Maps)
                foreach (Thing thing in map.listerThings.AllThings)
                {
                    Pawn p = thing as Pawn ?? (thing as Corpse)?.InnerPawn;
                    if (p != null) p.Drawer?.renderer?.SetAllGraphicsDirty();
                    else if (thing is Building_OutfitStand) standRecache?.Invoke(thing, null);
                }
            foreach (Pawn p in Find.WorldPawns.AllPawnsAliveOrDead) p.Drawer?.renderer?.SetAllGraphicsDirty();
        }

        // For the live test: what each garment seen so far gets, and a switch as the settings window turns it (`lines`: for every other mod).
        public static string Looks(string part) => working + " in work; the program made " + madeCount + " pictures in " + madeMs + " ms\n" + string.Join("\n", garments.Where(e => e.Key.Contains(part.Trim())).Select(e => e.Value.State + " " + e.Key).OrderBy(s => s));

        public static string Switch(bool painted, bool lines)
        {
            PaintedClothesSettings.painted = painted; OutlineAnswers.Answer(ClothingMods.Select(m => m.PackageId), lines); Changed(false);
            return Status;
        }
    }
}
