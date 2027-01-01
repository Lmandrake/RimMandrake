// JawaBenchReviewLabels.cs - floating text labels pinned to map cells, for human review maps.
//
// Owner, 2026-10-04: a "for the human" Northstar review configuration - a well presented tilemap with every
// station labelled IN WORLD. This is the dev-only labeller (never in a shipped mod).
//
// How it draws: a Harmony postfix on RimWorld.MapInterface.MapInterfaceOnGUI_BeforeMainTabs (decompiled 1.6:
// runs every OnGUI while a map is drawn, after MapComponentOnGUI) projects each label's cell centre with
// Vector3.MapToUIPosition and draws a dark box plus text. Installed lazily by the first jawa/ call of a session (JawaBenchInit) or review_label call.
//
// Deliberately NOT a MapComponent/GameComponent: those are found by reflection over every loaded assembly and
// are WRITTEN INTO THE SAVE, so a review save would carry a dev-assembly class name. Labels are process memory,
// keyed by map uniqueID: they survive pause, camera moves and save (they are simply not in it).
//
// SIGNS THAT COME BACK WITH THE SAVE (owner, 2026-10-15: "I need text signs added to the savegame to tell me what to
// DO at each station"). The save stays clean; the labels travel in a SIDECAR beside it:
//     <SaveDataFolder>/JawaBenchReviewSigns/<saveName>.txt   (for each map with labels: '# map <uniqueID>', then one add-op per line)
// A postfix on GameDataSaveLoader.SaveGame(string) writes it when the save file changes and the map carries labels (any save: the
// review builder's keeper, the owner's own re-save, an autosave); a prefix on LoadGame(string) remembers the name, and
// the first drawn frame of the loaded map reads the sidecar back. modcheck/reviewmap.write_signs writes the same file
// offline. ⚠️ All three hooks are installed by the first jawa/ call of the session (JawaBenchInit): a save loaded
// before ANY jawa/ call comes up bare, and the builder's --labels puts the labels back.
// A sub line may hold the two-character escape \n: each one is a line break (a sign: LOOK / DO / DECIDE lines). When
// the camera is zoomed out (a cell under 28 px) only the sub's first line is drawn, so signs never carpet the map.
//
// NEXT-STATION POSTS (the user, 2026-12-31): beside each station sign of a walk stand "Next: S5" and "Back: S3", which take the
// camera there; two keys do the same. JawaBenchStationPosts.cs draws them from here and reads the clicks (ClickPrefix).
//
// BUTTONS OF A STATION (the user, 2027-01-01): field 9 of an add-op line holds what a click on the sign offers at the bottom of the
// screen ("Start a dust devil", "Reset this station"). JawaBenchStationButtons.cs reads the field and shows the buttons.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using HarmonyLib;
using RimBridgeServer.Sdk;
using UnityEngine;
using RimWorld.Planet;
using Verse;

namespace JawaBench.BridgeTools
{
    internal sealed class JawaReviewLabel
    {
        public int MapId;
        public int X, Z;
        public string Text, Sub, Tag, SubRaw, SizeName;
        public Color Color;
        public GameFont Font;
        // Format (op field 8, 'key=value;key=value'; every key optional, so an op without it draws as before):
        // align = center (default, the old look) | left | right, for the title and the sub lines;
        // bg = #rrggbb[aa] box fill; sub = #rrggbb sub-line colour; title = tiny|small|medium title font (else size);
        // scene = x1,z1,x2,z2: the cells that the "Next" posts bring on the screen with this sign (without it they look for things near it).
        public string FmtRaw;
        public TextAnchor TitleAnchor = TextAnchor.UpperCenter, SubAnchor = TextAnchor.UpperCenter;
        public Color? BgColor, SubTextColor;
        public JawaBenchStationPostsCore.Box? Scene;
        public string ButtonsRaw;                                            // op field 9, as it was written
        public List<JawaBenchStationButtonsCore.Button> Buttons;             // null: a sign without buttons
        public IntVec3? ObjectAt;                                            // the named object that shows the buttons too
        public List<Command_Action> Commands;
        private readonly System.WeakReference<Game> _game = new System.WeakReference<Game>(null);
        public Game Game          // map uniqueIDs restart per game
        {
            get => _game.TryGetTarget(out var game) ? game : null;
            set => _game.SetTarget(value);
        }
    }

    internal static class JawaBenchReviewLabelDrawer
    {
        internal static readonly List<JawaReviewLabel> Labels = new List<JawaReviewLabel>();
        internal static bool Installed;
        internal static string InstallError;
        internal static int Draws;
        internal static bool Visible = true;
        private static bool _attempted;
        private static readonly Color Bg = new Color(0.10f, 0.07f, 0.04f, 0.82f);
        private static readonly Color SubColor = new Color(0.88f, 0.84f, 0.76f, 1f);
        internal static bool SidecarHooks;
        internal static bool PostsHook;          // the next-station posts are drawn only while their clicks are read
        internal static string PostsError;
        private static int _signsFrame = -10;
        private static readonly Dictionary<JawaReviewLabel, Rect> SignRects = new Dictionary<JawaReviewLabel, Rect>();
        internal static string SidecarError, PendingSave, LastSidecarRead, LastSidecarWritten;
        internal static int LastSidecarCount;
        internal static readonly List<string> ButtonsErrors = new List<string>();      // of the last sidecar that was read
        private static System.WeakReference<Map> _mapAtLoad;     // the sidecar waits for the current map to change
        private const float SignMinCellPx = 28f;

        internal static string SidecarDir => Path.Combine(GenFilePaths.SaveDataFolderPath, "JawaBenchReviewSigns");

        internal static string SidecarPath(string saveName)
        {
            foreach (char c in Path.GetInvalidFileNameChars()) saveName = saveName.Replace(c, '_');
            return Path.Combine(SidecarDir, saveName + ".txt");
        }

        internal static string OpLine(JawaReviewLabel l)
        {
            return l.X.ToString(CultureInfo.InvariantCulture) + "|" + l.Z.ToString(CultureInfo.InvariantCulture) + "|" +
                   l.Text + "|" + (l.SubRaw ?? "") + "|#" + ColorUtility.ToHtmlStringRGB(l.Color) + "|" +
                   (l.SizeName ?? "medium") + "|" + (l.Tag ?? "") +
                   (string.IsNullOrEmpty(l.FmtRaw) && l.ButtonsRaw == null ? "" : "|" + l.FmtRaw) + (l.ButtonsRaw == null ? "" : "|" + l.ButtonsRaw);
        }

        /// <summary>The sign under this place of the screen, as the signs were drawn last, or null.</summary>
        internal static JawaReviewLabel SignAt(Vector2 mouse) =>
            Time.frameCount - _signsFrame > 2 ? null : SignRects.LastOrDefault(p => p.Value.Contains(mouse)).Key;

        /// <summary>Parse one add-op line onto a map. Returns null on success, else the refusal. A sign whose buttons are wrong still
        /// stands, without them: `buttons` says why.</summary>
        internal static string AddOp(Map map, string line, string defaultTag, out string buttons)
        {
            buttons = null;
            string[] f = line.Split('|');
            if (f.Length < 3 || !int.TryParse(f[0], NumberStyles.Integer, CultureInfo.InvariantCulture, out int x)
                || !int.TryParse(f[1], NumberStyles.Integer, CultureInfo.InvariantCulture, out int z))
                return "need x|z|text";
            if (!new IntVec3(x, 0, z).InBounds(map)) return "cell out of bounds";
            Color col = new Color(1f, 0.82f, 0.50f, 1f);
            if (f.Length > 4 && f[4].Length > 0 && !ColorUtility.TryParseHtmlString(f[4], out col)) return "bad colour " + f[4];
            GameFont font = GameFont.Medium;
            string sz = "medium";
            if (f.Length > 5 && f[5].Length > 0)
            {
                sz = f[5].ToLowerInvariant();
                if (sz == "tiny") font = GameFont.Tiny;
                else if (sz == "small") font = GameFont.Small;
                else if (sz != "medium") return "size must be tiny/small/medium";
            }
            string raw = f.Length > 3 ? f[3] : null;
            var label = new JawaReviewLabel
            {
                MapId = map.uniqueID, Game = Current.Game, X = x, Z = z, Text = f[2], SubRaw = raw,
                Sub = raw == null ? null : raw.Replace("\\n", "\n"),
                Color = col, Font = font, SizeName = sz,
                Tag = f.Length > 6 && f[6].Length > 0 ? f[6] : (defaultTag ?? "")
            };
            if (f.Length > 7 && f[7].Trim().Length > 0)
            {
                string why = ApplyFormat(label, f[7].Trim());
                if (why != null) return why;
            }
            Labels.Add(label);
            if (f.Length > 8 && f[8].Trim().Length > 0) buttons = JawaBenchStationButtons.Bind(map, label, f[8].Trim());
            return null;
        }

        /// <summary>Parse op field 8 ('key=value;...') onto a label. Returns null on success, else the refusal: an
        /// unknown key or value is refused, never ignored, so a caller learns at once that its look did not take.</summary>
        internal static string ApplyFormat(JawaReviewLabel l, string fmt)
        {
            foreach (string part in fmt.Split(';'))
            {
                string kv = part.Trim();
                if (kv.Length == 0) continue;
                int eq = kv.IndexOf('=');
                if (eq <= 0) return "format '" + kv + "' is not key=value";
                string k = kv.Substring(0, eq).Trim().ToLowerInvariant(), v = kv.Substring(eq + 1).Trim();
                string vl = v.ToLowerInvariant();
                if (k == "align")
                {
                    TextAnchor a;
                    if (vl == "left") a = TextAnchor.UpperLeft;
                    else if (vl == "center" || vl == "centre") a = TextAnchor.UpperCenter;
                    else if (vl == "right") a = TextAnchor.UpperRight;
                    else return "align must be left/center/right";
                    l.TitleAnchor = l.SubAnchor = a;
                }
                else if (k == "bg")
                {
                    if (!ColorUtility.TryParseHtmlString(v, out Color c)) return "bad bg colour " + v;
                    l.BgColor = c;
                }
                else if (k == "sub")
                {
                    if (!ColorUtility.TryParseHtmlString(v, out Color c)) return "bad sub colour " + v;
                    l.SubTextColor = c;
                }
                else if (k == "title")
                {
                    if (vl == "tiny") l.Font = GameFont.Tiny;
                    else if (vl == "small") l.Font = GameFont.Small;
                    else if (vl == "medium") l.Font = GameFont.Medium;
                    else return "title must be tiny/small/medium";
                }
                else if (k == "scene")
                {
                    l.Scene = JawaBenchStationPostsCore.NamedScene(v);
                    if (l.Scene == null) return "scene must be x1,z1,x2,z2 (lower left and upper right cell), not " + v;
                }
                else return "unknown format key '" + k + "' (align, bg, scene, sub, title)";
            }
            l.FmtRaw = fmt;
            return null;
        }

        /// <summary>Write the labels of every map of this game beside the save. Returns the count written (0 = no file written).</summary>
        internal static int WriteSidecar(string saveName)
        {
            if (Current.Game == null || string.IsNullOrEmpty(saveName)) return 0;
            var mine = Labels.Where(l => l.Game == Current.Game && Find.Maps.Any(m => m.uniqueID == l.MapId)).ToList();
            if (mine.Count == 0)
            {
                // A resave with no labels removes the old sidecar, or the next load would bring back labels the save no longer has.
                try { if (File.Exists(SidecarPath(saveName))) File.Delete(SidecarPath(saveName)); } catch (IOException) { } catch (UnauthorizedAccessException) { }
                return 0;
            }
            Directory.CreateDirectory(SidecarDir);
            File.WriteAllLines(SidecarPath(saveName), JawaBenchStationPostsCore.SignFile(
                mine.GroupBy(l => l.MapId).Select(g => new KeyValuePair<int, List<string>>(g.Key, g.Select(OpLine).ToList()))));
            LastSidecarWritten = saveName;
            return mine.Count;
        }

        /// <summary>Read a sidecar onto its maps (a header's map id when that map is loaded, else, in a file of one map, the current
        /// map), replacing the labels of those maps. Returns labels added, or -1 when there is no sidecar.</summary>
        internal static int ReadSidecar(string saveName)
        {
            string p = SidecarPath(saveName);
            if (!File.Exists(p)) return -1;
            if (Find.CurrentMap == null) return -1;
            Labels.RemoveAll(l => l.Game != Current.Game);
            var parts = JawaBenchStationPostsCore.ReadSignFile(File.ReadAllLines(p));
            int n = 0;
            ButtonsErrors.Clear();
            foreach (var part in parts)
            {
                Map map = Find.Maps.FirstOrDefault(m => m.uniqueID == part.Key) ?? (parts.Count == 1 ? Find.CurrentMap : null);
                if (map == null) continue;
                Labels.RemoveAll(l => l.MapId == map.uniqueID);
                foreach (string line in part.Value)
                {
                    if (AddOp(map, line, "", out string bad) == null) n++;
                    if (bad != null) ButtonsErrors.Add(bad);
                }
            }
            LastSidecarRead = saveName;
            LastSidecarCount = n;
            return n;
        }

        private static void SavePrefix(string fileName, out DateTime? __state)
        {
            __state = null;
            try
            {
                var saved = new FileInfo(GenFilePaths.FilePathForSavedGame(fileName));
                __state = saved.LastWriteTimeUtc;
            }
            catch (Exception e) { SidecarError = "inspect " + fileName + ": " + e.Message; }
        }

        private static void SavePostfix(string fileName, bool __runOriginal, DateTime? __state)
        {
            if (!__runOriginal || !__state.HasValue) return;
            try
            {
                var saved = new FileInfo(GenFilePaths.FilePathForSavedGame(fileName));
                if (!saved.Exists || saved.LastWriteTimeUtc == __state) return;
                WriteSidecar(fileName);
            }
            catch (Exception e) { SidecarError = "write " + fileName + ": " + e.GetType().Name + ": " + e.Message; }
        }

        private static void LoadPrefix(string saveFileName)
        {
            // the old game's labels go with it: map uniqueIDs restart per save (a fresh map 0 would inherit them)
            try
            {
                Labels.Clear();
                JawaBenchStationReset.Forget();
                PendingSave = saveFileName;
                _mapAtLoad = new System.WeakReference<Map>(Find.CurrentMap);
            }
            catch (Exception e) { SidecarError = "load " + saveFileName + ": " + e.GetType().Name + ": " + e.Message; }
        }

        private static void TryPendingSidecar()
        {
            // LoadGame only QUEUES the load: until it runs, the old map is still current and still Playing
            if (PendingSave == null || Current.ProgramState != ProgramState.Playing) return;
            var map = Find.CurrentMap;
            if (map == null || (_mapAtLoad != null && _mapAtLoad.TryGetTarget(out var before) && ReferenceEquals(map, before))) return;
            string name = PendingSave;
            PendingSave = null;
            _mapAtLoad = null;
            try { ReadSidecar(name); }
            catch (Exception e) { SidecarError = "read " + name + ": " + e.GetType().Name + ": " + e.Message; }
        }

        internal static void Install()
        {
            if (_attempted) return;
            _attempted = true;
            try
            {
                var t = AccessTools.TypeByName("RimWorld.MapInterface");
                var m = t == null ? null : AccessTools.Method(t, "MapInterfaceOnGUI_BeforeMainTabs");
                if (m == null) { InstallError = "RimWorld.MapInterface.MapInterfaceOnGUI_BeforeMainTabs not found"; return; }
                var h = new Harmony("mandrake.jawabench.reviewlabels");
                const System.Reflection.BindingFlags F = System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic;
                h.Patch(m, postfix: new HarmonyMethod(typeof(JawaBenchReviewLabelDrawer).GetMethod("Postfix", F)));
                Installed = true;
                try
                {
                    var clicks = AccessTools.Method(t, "HandleMapClicks");
                    if (clicks == null) PostsError = "RimWorld.MapInterface.HandleMapClicks not found";
                    else
                    {
                        h.Patch(clicks, prefix: new HarmonyMethod(typeof(JawaBenchReviewLabelDrawer).GetMethod("ClickPrefix", F)));
                        PostsHook = true;
                    }
                }
                catch (Exception e3) { PostsError = "clicks hook: " + e3.GetType().Name + ": " + e3.Message; }
                try
                {
                    var save = AccessTools.Method(typeof(GameDataSaveLoader), nameof(GameDataSaveLoader.SaveGame), new[] { typeof(string) });
                    var load = AccessTools.Method(typeof(GameDataSaveLoader), nameof(GameDataSaveLoader.LoadGame), new[] { typeof(string) });
                    if (save == null || load == null) { SidecarError = "GameDataSaveLoader.SaveGame/LoadGame(string) not found"; return; }
                    h.Patch(save, prefix: new HarmonyMethod(typeof(JawaBenchReviewLabelDrawer).GetMethod("SavePrefix", F)),
                        postfix: new HarmonyMethod(typeof(JawaBenchReviewLabelDrawer).GetMethod("SavePostfix", F)));
                    h.Patch(load, prefix: new HarmonyMethod(typeof(JawaBenchReviewLabelDrawer).GetMethod("LoadPrefix", F)));
                    SidecarHooks = true;
                }
                catch (Exception e2) { SidecarError = "sidecar hooks: " + e2.GetType().Name + ": " + e2.Message; }
            }
            catch (Exception e) { InstallError = e.GetType().Name + ": " + e.Message; }
        }

        private static void ClickPrefix()
        {
            try { if (Labels.Count > 0) JawaBenchStationButtons.OnInput(); }
            catch (Exception e)
            {
                JawaBenchStationButtons.Hooked = false;
                JawaBenchStationButtons.HookError = "buttons switched off after a click: " + e.GetType().Name + ": " + e.Message;
            }
            try { if (PostsHook && Labels.Count > 0) JawaBenchStationPosts.OnInput(); }
            catch (Exception e)
            {
                PostsHook = false;      // a throwing hook would spam every click: the posts go, the signs stay
                PostsError = "posts switched off after a click: " + e.GetType().Name + ": " + e.Message;
            }
        }

        /// <summary>What a label draws under its title: the whole sub, or its first line when the camera is far.</summary>
        private static string SubOf(JawaReviewLabel l, bool whole) =>
            whole || l.Sub == null || l.Sub.IndexOf('\n') < 0 ? l.Sub : l.Sub.Substring(0, l.Sub.IndexOf('\n'));

        /// <summary>The size of a label's box on the screen. Leaves Text.Font changed.</summary>
        internal static Vector2 SizeOf(JawaReviewLabel l, bool whole)
        {
            Text.Font = l.Font;
            Vector2 s1 = Text.CalcSize(l.Text), s2 = Vector2.zero;
            string sub = SubOf(l, whole);
            if (!string.IsNullOrEmpty(sub)) { Text.Font = GameFont.Small; s2 = Text.CalcSize(sub); }
            return new Vector2(Mathf.Max(s1.x, s2.x) + 14f, s1.y + s2.y + 6f);
        }

        private static void Postfix()
        {
            try
            {
                if (Event.current.type != EventType.Repaint) return;
                TryPendingSidecar();
                if (!Visible || Labels.Count == 0) return;
                Map map = Find.CurrentMap;
                if (map == null || !WorldRendererUtility.DrawingMap) return;
                int id = map.uniqueID;
                Vector2 c0 = new Vector3(0.5f, 0f, 0.5f).MapToUIPosition();
                Vector2 c1 = new Vector3(1.5f, 0f, 0.5f).MapToUIPosition();
                float cellPx = Mathf.Abs(c1.x - c0.x);
                bool zoomedOut = cellPx < SignMinCellPx;
                SignRects.Clear();
                _signsFrame = Time.frameCount;
                GameFont oldFont = Text.Font;
                TextAnchor oldAnchor = Text.Anchor;
                Color oldColor = GUI.color;
                try
                {
                foreach (JawaReviewLabel l in Labels)
                {
                    if (l.MapId != id || l.Game != Current.Game) continue;
                    Vector2 p = new Vector3(l.X + 0.5f, 0f, l.Z + 0.5f).MapToUIPosition();
                    if (p.x < -400 || p.y < -100 || p.x > UI.screenWidth + 400 || p.y > UI.screenHeight + 100) continue;
                    Text.Font = l.Font;
                    Vector2 s1 = Text.CalcSize(l.Text);
                    Vector2 s2 = Vector2.zero;
                    string sub = SubOf(l, !zoomedOut || (PostsHook && JawaBenchStationPosts.DrawsWhole(l)));
                    if (!string.IsNullOrEmpty(sub)) { Text.Font = GameFont.Small; s2 = Text.CalcSize(sub); }
                    float w = Mathf.Max(s1.x, s2.x) + 14f, hgt = s1.y + s2.y + 6f;
                    var r = new Rect(p.x - w / 2f, p.y - hgt / 2f, w, hgt);
                    SignRects[l] = r;
                    Widgets.DrawBoxSolid(r, l.BgColor ?? Bg);
                    GUI.color = l.Color;
                    Widgets.DrawBox(r, l.Buttons != null ? 3 : 1);      // a sign with buttons looks like one that can be clicked
                    // A left or right anchor keeps 7 px off each border; centre keeps the old full-width rect, so a
                    // centred sign wraps and draws exactly as before (a rect only CalcSize wide may wrap its last word).
                    bool centred = l.TitleAnchor == TextAnchor.UpperCenter;
                    var inner = centred ? new Rect(r.x, r.y, w, hgt) : new Rect(r.x + 7f, r.y, w - 7f, hgt);
                    Text.Anchor = l.TitleAnchor;
                    Text.Font = l.Font;
                    Widgets.Label(new Rect(inner.x, r.y + 2f, inner.width, s1.y + 2f), l.Text);
                    if (s2.y > 0)
                    {
                        GUI.color = l.SubTextColor ?? SubColor;
                        Text.Font = GameFont.Small;
                        Text.Anchor = l.SubAnchor;
                        Widgets.Label(new Rect(inner.x, r.y + 2f + s1.y, inner.width, s2.y + 2f), sub);
                    }
                    GUI.color = Color.white;
                }
                if (PostsHook)
                {
                    try { JawaBenchStationPosts.Draw(map, SignRects, cellPx); }
                    catch (Exception e)
                    {
                        PostsHook = false;      // the posts go, the signs stay
                        PostsError = "posts switched off after drawing: " + e.GetType().Name + ": " + e.Message;
                    }
                }
                }
                finally
                {
                    Text.Font = oldFont;
                    Text.Anchor = oldAnchor;
                    GUI.color = oldColor;
                }
                Draws++;
            }
            catch (Exception e)
            {
                Visible = false;      // a throwing OnGUI postfix would spam every frame: switch off, say why
                InstallError = "drawer disabled after exception: " + e.GetType().Name + ": " + e.Message;
            }
        }
    }

    public sealed partial class JawaBenchTerrainTools
    {
        [Tool(
            "jawa/review_label",
            Description = "DEV ONLY (human review maps). Floating text labels pinned to map cells, drawn every frame " +
                "over the current map until cleared. action=add: ops is newline-separated label lines " +
                "'x|z|text[|sub[|#rrggbb[|tiny,small,medium[|tag[|format[|buttons]]]]]]]' (sub = a smaller second line; default colour " +
                "#ffd27f, size medium; format = 'key=value;...' with align=left|center|right (default center), bg=#rrggbb[aa], scene=x1,z1,x2,z2 (the cells the Next posts show with the sign), " +
                "sub=#rrggbb (sub-line colour), title=tiny|small|medium; an unknown key or value is refused). action=clear: removes the labels of the current map whose tag equals 'tag' (all " +
                "of this map's labels when tag is empty). action=list: returns them. action=show/hide toggles drawing. " +
                "Labels live in process memory only: NOT saved into the savegame, gone after a restart or a load (re-add " +
                "them), EXCEPT that every SaveGame writes the labels of all maps to a sidecar " +
                "(<SaveDataFolder>/JawaBenchReviewSigns/<save>.txt) and loading that save reads them back. A sub may hold " +
                "the escape \\n for line breaks (signs); zoomed out, only its first line draws. action=save_sidecar / " +
                "load_sidecar (saveName) does that by hand. Refuses an op with a cell out of bounds and reports each refusal. " +
                "Beside each station sign of a walk ('S5 ...', 'STATION 5: ...') the drawer puts two posts, 'Next: S6' and 'Back: S4', " +
                "that take the camera there on a click; two keys do the same. They need nothing from the caller; list returns them in posts. " +
                "In a tour (stations on several maps) the last station of a map leads to the next map. action=go takes the camera to a station " +
                "of any map ('station': S4 or 4; empty = the first board) in the next drawn frame; posts.lastGo of a later list shows it. " +
                "BUTTONS: a click on a sign whose op has the field buttons shows them as commands at the bottom of the screen. The field is " +
                "'[@x,z;]label~step~step;label~step'; a step is action:CATEGORY/NAME[@x,z] (a debug action of a loaded mod, a menu's entry as " +
                "CATEGORY/NAME/ENTRY), setting:TYPE.FIELD=VALUE, press:LABEL@x,z (the button with these words of a thing on that cell), or reset:x1,z1,x2,z2; @x,z is the cell of a named object that shows them too; " +
                "the characters % ; ~ | @ = inside a label, name or value are %XX. A wrong button is reported in buttonsRefused and its sign stands " +
                "without buttons. reset puts the things, people, ground, fire and weather of that rectangle back as they were when the sign was " +
                "first placed in this game or read with its save. It CANNOT bring back: what a mod remembers outside things and ground, things and people outside the " +
                "rectangle, goods merged into other stacks, visits and group orders, relations, research, the clock, a body that the game has discarded. " +
                "action=press runs the button 'button' of 'station' on the map in view. action=remember takes the picture that reset goes " +
                "back to again, now (of 'station', or of every station).",
            ResultDescription = "success, installed, added, refused[], buttonsRefused[], removed, count (this map), pressed and notBack (press), buttons (list: picked, presses, remembered[], errors[]), labels[] and posts (stops, at, keys, drawn[] with the " +
                "window pixel of each post's middle, lastGo, camera) for list, draws.")]
        public static async Task<object> ReviewLabel(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "add | clear | list | show | hide | go | press | remember | save_sidecar | load_sidecar")] string action = "list",
            [ToolParameter(Description = "add: newline-separated 'x|z|text[|sub[|#rrggbb[|size[|tag[|format[|buttons]]]]]]]'")] string ops = null,
            [ToolParameter(Description = "clear: only labels with this tag (empty = all on this map); add: default tag for ops without one")] string tag = null,
            [ToolParameter(Description = "save_sidecar / load_sidecar: the save name (no .rws) whose sign sidecar to write from / read onto its maps")] string saveName = null,
            [ToolParameter(Description = "go: the station (S4 or 4); empty = the first board of the tour. press, remember: the station (S4)")] string station = null,
            [ToolParameter(Description = "press: the label of the button, as the plan writes it")] string button = null,
            [ToolParameter(Description = "add, clear, list: the uniqueID of the map whose labels are meant; -1 = the map in view")] int mapId = -1)
        {
            return await ctx.OnMain(() =>
            {
                JawaBenchReviewLabelDrawer.Install();
                if (Find.CurrentMap == null) return Fail("No current map.");
                Map map = mapId < 0 ? Find.CurrentMap : Find.Maps.FirstOrDefault(m => m.uniqueID == mapId);
                if (map == null) return Fail("No loaded map has uniqueID " + mapId + ".");
                var L = JawaBenchReviewLabelDrawer.Labels;
                string act = (action ?? "list").Trim().ToLowerInvariant();
                int added = 0, removed = 0;
                var refused = new List<string>();
                var buttonsRefused = new List<string>();
                string notBack = null;
                if (act == "add")
                {
                    if (string.IsNullOrEmpty(ops)) return Fail("action=add needs ops.");
                    foreach (string raw in ops.Split('\n'))
                    {
                        string line = raw.Trim('\r', ' ');
                        if (line.Length == 0) continue;
                        string why = JawaBenchReviewLabelDrawer.AddOp(map, line, tag, out string bad);
                        if (bad != null) buttonsRefused.Add(line.Split('|')[2] + ": " + bad);
                        if (why == null) added++;
                        else refused.Add(line + " -> " + why);
                    }
                }
                else if (act == "save_sidecar" || act == "load_sidecar")
                {
                    if (string.IsNullOrEmpty(saveName)) return Fail("action=" + act + " needs saveName.");
                    try
                    {
                        if (act == "save_sidecar") added = JawaBenchReviewLabelDrawer.WriteSidecar(saveName);
                        else
                        {
                            added = JawaBenchReviewLabelDrawer.ReadSidecar(saveName);
                            if (added < 0) return Fail("no sidecar at " + JawaBenchReviewLabelDrawer.SidecarPath(saveName));
                            buttonsRefused.AddRange(JawaBenchReviewLabelDrawer.ButtonsErrors);
                        }
                    }
                    catch (Exception e) { return Fail(act + ": " + e.GetType().Name + ": " + e.Message); }
                }
                else if (act == "clear")
                {
                    removed = L.RemoveAll(l => (l.Game != Current.Game) ||
                                               (l.MapId == map.uniqueID && (string.IsNullOrEmpty(tag) || l.Tag == tag)));
                }
                else if (act == "go")
                {
                    int number = 0;
                    string want = (station ?? "").Trim().TrimStart('S', 's');
                    if (want.Length > 0 && !int.TryParse(want, NumberStyles.Integer, CultureInfo.InvariantCulture, out number)) return Fail("station '" + station + "' is no number.");
                    if (!JawaBenchStationPosts.Ask(map, number)) return Fail("No walk map has the station " + (want.Length == 0 ? "board" : "S" + number) + ".");
                }
                else if (act == "press")
                {
                    var on = L.Where(l => l.Buttons != null && l.Game == Current.Game && l.MapId == map.uniqueID &&
                        JawaBenchStationButtons.StationOf(l) == map.uniqueID + ":" + (station ?? "").Trim()).ToList();
                    var b = on.SelectMany(l => l.Buttons).FirstOrDefault(o => o.Label == button);
                    if (b == null) return Fail(on.Count == 0 ? "No sign of station '" + station + "' on this map has buttons."
                        : "Station " + station + " has no button '" + button + "'; it has: " + string.Join(", ", on.SelectMany(l => l.Buttons).Select(o => "'" + o.Label + "'")) + ".");
                    string why = JawaBenchStationButtons.Press(on.First(l => l.Buttons.Contains(b)), b, out notBack);
                    if (why != null) return Fail(station + ", " + button + ": " + why);
                }
                else if (act == "remember")
                {
                    added = JawaBenchStationReset.Again(map, string.IsNullOrEmpty(station) ? null : map.uniqueID + ":" + station.Trim());
                    if (added == 0) return Fail("No station " + station + " of this map has a reset button.");
                }
                else if (act == "show" || act == "hide")
                {
                    JawaBenchReviewLabelDrawer.Visible = act == "show";
                }
                else if (act != "list")
                {
                    return Fail("Unknown action '" + action + "'. Use add, clear, list, go, press, remember, show, hide, save_sidecar or load_sidecar.");
                }
                var mine = L.Where(l => l.MapId == map.uniqueID && l.Game == Current.Game).ToList();
                return (object)new
                {
                    success = JawaBenchReviewLabelDrawer.Installed && refused.Count == 0 && buttonsRefused.Count == 0,
                    action = act,
                    installed = JawaBenchReviewLabelDrawer.Installed,
                    installError = JawaBenchReviewLabelDrawer.InstallError,
                    sidecarHooks = JawaBenchReviewLabelDrawer.SidecarHooks,
                    sidecarError = JawaBenchReviewLabelDrawer.SidecarError,
                    sidecarDir = JawaBenchReviewLabelDrawer.SidecarDir,
                    lastSidecarRead = JawaBenchReviewLabelDrawer.LastSidecarRead,
                    lastSidecarCount = JawaBenchReviewLabelDrawer.LastSidecarCount,
                    lastSidecarWritten = JawaBenchReviewLabelDrawer.LastSidecarWritten,
                    visible = JawaBenchReviewLabelDrawer.Visible,
                    added, removed, refused, buttonsRefused,
                    pressed = act == "press" ? JawaBenchStationButtons.LastPress : null, notBack,
                    count = mine.Count,
                    draws = JawaBenchReviewLabelDrawer.Draws,
                    labels = act == "list" ? mine.Select(l => new { x = l.X, z = l.Z, text = l.Text, sub = l.Sub, tag = l.Tag, format = l.FmtRaw, buttons = l.ButtonsRaw }).ToList() : null,
                    postsHook = JawaBenchReviewLabelDrawer.PostsHook,
                    postsError = JawaBenchReviewLabelDrawer.PostsError,
                    buttons = act != "list" ? null : new
                    {
                        picked = JawaBenchStationButtons.PickedStation, presses = JawaBenchStationButtons.Presses, lastPress = JawaBenchStationButtons.LastPress,
                        remembered = JawaBenchStationReset.Read(), errors = JawaBenchReviewLabelDrawer.ButtonsErrors.ToList(), hookError = JawaBenchStationButtons.HookError
                    },
                    posts = act == "list" ? JawaBenchStationPosts.Read(map) : null,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken);
        }

        // ---------------------------------------------------------------------------------------- review signs
        // SIGNS IN THE SAVE ITSELF (BENCH, 2026-10-15: the signs "must survive a plain load by the owner with no agent
        // tool touching the game first"). The overlay labels above cannot: this assembly is loaded by RimBridgeServer
        // from BridgeTools/, NOT as a mod, so GenTypes (Assembly-CSharp + RunningMods' assemblies, decompiled 1.6
        // GenTypes.AllActiveAssemblies) never sees its classes - a MapComponent here would never be constructed and a
        // save naming it would log "Could not find class" - and none of its code runs before the first jawa/ call.
        // So a sign is a VANILLA object: a Core 1.5+ Novel (Verse.Book) whose own scribed fields carry the text -
        // title (its label: shown when the mouse is over it and on the inspect pane) and descriptionFlavor + description
        // (its info card, the i button). Forbidden, so no colonist reads or hauls it. Nothing of ours is in the save.
        private const string SignDef = "Novel";
        // STATION_SIGNS_FIX_LOOK_LIKE_BOOKS: FlowWorks' Book-class signboard; Novel is the fallback when it is not loaded.
        private const string SignBoardDef = "RM_StationSign";

        [Tool(
            "jawa/review_sign",
            Description = "DEV ONLY (human review maps). In-save signs that need no mod and no bridge to read: each is a " +
                "Verse.Book (an RM_StationSign when that def is loaded, else a vanilla Novel) whose title and description ARE the sign, spawned forbidden. action=place: " +
                "ops = newline-separated 'x|z|title|body' (body may hold the escape \\n for line breaks). action=clear: " +
                "destroys every sign Book (RM_StationSign or Novel) on the current map whose title starts with 'prefix' (default 'SIGN '). action=list: " +
                "returns them. Mouse-over shows the title; the info card shows the body.",
            ResultDescription = "success, placed[] {id,x,z}, refused[], removed, count, signs[] for list.")]
        public static async Task<object> ReviewSign(
            IRimBridgeContext ctx,
            CancellationToken cancellationToken,
            [ToolParameter(Description = "place | clear | list")] string action = "list",
            [ToolParameter(Description = "place: newline-separated 'x|z|title|body'")] string ops = null,
            [ToolParameter(Description = "clear/list: title prefix that marks a sign (default 'SIGN ')")] string prefix = "SIGN ")
        {
            return await ctx.OnMain(() =>
            {
                Map map = Find.CurrentMap;
                if (map == null) return Fail("No current map.");
                ThingDef novel = DefDatabase<ThingDef>.GetNamedSilentFail(SignDef);
                ThingDef def = DefDatabase<ThingDef>.GetNamedSilentFail(SignBoardDef) ?? novel;
                if (def == null) return Fail("Neither ThingDef " + SignBoardDef + " nor " + SignDef + " found (Novel is Core 1.5+).");
                var fTitle = AccessTools.Field(typeof(Book), "title");
                var fFlavor = AccessTools.Field(typeof(Book), "descriptionFlavor");
                var fDesc = AccessTools.Field(typeof(Book), "description");
                var fInval = AccessTools.Field(typeof(Book), "descCanBeInvalidated");
                if (fTitle == null || fFlavor == null || fDesc == null || fInval == null)
                    return Fail("Verse.Book fields title/descriptionFlavor/description/descCanBeInvalidated not found.");
                string pre = prefix ?? "SIGN ";
                string act = (action ?? "list").Trim().ToLowerInvariant();
                var placed = new List<object>();
                var refused = new List<string>();
                int removed = 0;
                Func<List<Book>> mine = () => map.listerThings.ThingsOfDef(def).Concat(
                        novel != null && novel != def ? map.listerThings.ThingsOfDef(novel) : new List<Thing>()).OfType<Book>()
                    .Where(b => (b.Title ?? "").StartsWith(pre, StringComparison.Ordinal)).ToList();
                if (act == "place")
                {
                    if (string.IsNullOrEmpty(ops)) return Fail("action=place needs ops.");
                    foreach (string raw in ops.Split('\n'))
                    {
                        string line = raw.Trim('\r', ' ');
                        if (line.Length == 0) continue;
                        string[] f = line.Split(new[] { '|' }, 4);
                        if (f.Length < 3 || !int.TryParse(f[0], NumberStyles.Integer, CultureInfo.InvariantCulture, out int x)
                            || !int.TryParse(f[1], NumberStyles.Integer, CultureInfo.InvariantCulture, out int z))
                        { refused.Add(line + " -> need x|z|title|body"); continue; }
                        var cell = new IntVec3(x, 0, z);
                        if (!cell.InBounds(map)) { refused.Add(line + " -> cell out of bounds"); continue; }
                        string title = f[2];
                        string body = (f.Length > 3 ? f[3] : "").Replace("\\n", "\n");
                        var book = (Book)ThingMaker.MakeThing(def);     // PostMake -> quality -> GenerateBook: overwritten below
                        fTitle.SetValue(book, title);
                        fFlavor.SetValue(book, body);
                        fDesc.SetValue(book, title + "\n\n" + body);
                        fInval.SetValue(book, false);
                        // BARREL_PAIR_FIX_SIZE_MISMATCH: vanilla draws every item 0.8x when its cell holds more than one
                        // (Graphic.Print, MultipleItemsPerCellDrawn), so a sign dropped on a staged barrel shrank it next to
                        // its twin. Put the sign on the nearest walkable cell that holds no item.
                        IntVec3 target = cell;
                        Func<IntVec3, bool> itemFree = c => c.InBounds(map) && c.Walkable(map)
                            && !c.GetThingList(map).Any(t => t.def.category == ThingCategory.Item);
                        if (!itemFree(cell))
                        {
                            foreach (IntVec3 c in GenRadial.RadialCellsAround(cell, 8f, false))
                                if (itemFree(c)) { target = c; break; }
                        }
                        if (!GenPlace.TryPlaceThing(book, target, map, ThingPlaceMode.Direct) &&
                            !GenPlace.TryPlaceThing(book, cell, map, ThingPlaceMode.Near))
                        {
                            if (!book.Destroyed) book.Destroy(DestroyMode.Vanish);
                            refused.Add(line + " -> could not place");
                            continue;
                        }
                        RimWorld.ForbidUtility.SetForbidden(book, true, warnOnFail: false);
                        placed.Add(new { id = book.ThingID, x = book.Position.x, z = book.Position.z, moved = book.Position != cell });
                    }
                }
                else if (act == "clear")
                {
                    foreach (Book b in mine()) { b.Destroy(DestroyMode.Vanish); removed++; }
                }
                else if (act != "list")
                {
                    return Fail("Unknown action '" + action + "'. Use place, clear or list.");
                }
                var now = mine();
                return (object)new
                {
                    success = refused.Count == 0,
                    action = act,
                    placed, refused, removed,
                    count = now.Count,
                    signs = act == "list" ? now.Select(b => new { id = b.ThingID, x = b.Position.x, z = b.Position.z, title = b.Title }).ToList() : null,
                    ticksGame = TicksGameSafe()
                };
            }, cancellationToken);
        }
    }
}
