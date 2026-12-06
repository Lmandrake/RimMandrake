using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimMandrake.GimmeSomeSlack.Core;
using RimWorld;
using UnityEngine;
using Verse;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>One styled cell as the cord layer reads it (stage 2).</summary>
    public sealed class CellStyle
    {
        public string Look, Colour;
        public bool Conduit;
    }

    /// <summary>
    /// Per-build style, STAGE 2: conduit runs (design/RimMandrake/messyconduit_style_per_build_design.md section 2, owner
    /// decisions 2026-10-04). Vanilla PowerConduit / WaterproofConduit / PowerSwitch get the engine's style field by guarded
    /// patch (Patches/RM_ConduitStyleable.xml) and carry one of the ThingStyleDefs in Defs/Aerial/RM_ConduitStyles.xml.
    /// This class adds, beside stage 1's StylePicker (which it leaves untouched):
    ///   * the build button's menu for conduit (4 looks, and for Modern: each colour, "one colour per run", "random mix")
    ///     and for the switch (4 looks); the designator style getter for these defs in every game mode;
    ///   * the switch drawn in its look, on and off (Building_PowerSwitch.Graphic postfix; legacy switches keep today's art);
    ///   * the vanilla floor lamp (StandingLamp, art round 5): same menu/getter/copy/Frame guard, NOT a run member (a lamp
    ///     ends a run); drawn by its ThingStyleDef's own graphic; unstyled (legacy) lamps keep vanilla art;
    ///   * the spawn hook that queues every new run member for the run rule (RM_MapComponent_ConduitRuns);
    ///   * the free "Restyle..." gizmo on any member and floor lamp (0.1.1: this item, all connected or all on map, then a
    ///     look); a lamp hooked to a run follows "all connected" unless it wears a look no member drew (ConduitStyles.LampFollowsRun);
    ///   * the stage-1 copy-carries-style and Frame guard patches extended to these defs (StyleIndex flags).
    /// The cord layer reads <see cref="CellStyles"/> to pick each piece's material.
    /// </summary>
    [StaticConstructorOnStartup]
    public static class ConduitStylePicker
    {
        private static readonly Dictionary<ThingDef, Dictionary<string, ThingStyleDef>> byDef = new Dictionary<ThingDef, Dictionary<string, ThingStyleDef>>();
        private static readonly Dictionary<ThingStyleDef, string[]> parsed = new Dictionary<ThingStyleDef, string[]>();
        private static readonly Dictionary<ThingDef, string> lastPicked = new Dictionary<ThingDef, string>();
        private static readonly HashSet<ThingDef> members = new HashSet<ThingDef>();
        private static readonly List<ThingDef> memberList = new List<ThingDef>();
        /// <summary>State read: style defs / defs missing, and defs that ended up WITHOUT the style field (patch skipped).</summary>
        public static readonly List<string> Missing = new List<string>();
        public static readonly List<string> NotStylable = new List<string>();
        public static int picks;

        /// <summary>The menu keys: the looks, plus Modern colour choices for conduit (Multi = one random colour per run).</summary>
        public static List<string> MenuKeys(bool conduit) => ConduitStyles.MenuKeys(conduit);

        static ConduitStylePicker()
        {
            StylePicker.IsStyled(null);                              // stage 1's registry and StyleIndex first
            var defs = new List<string>(ConduitStyles.ConduitDefs);
            defs.AddRange(ConduitStyles.SwitchDefs);
            defs.AddRange(ConduitStyles.ShockFloorDefs);
            defs.AddRange(ConduitStyles.LampDefs);
            foreach (string dn in defs)
            {
                ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(dn);
                if (d == null) { Missing.Add(dn); continue; }
                if (!d.CanBeStyled()) { NotStylable.Add(dn); continue; }
                var map = new Dictionary<string, ThingStyleDef>();
                foreach (string key in ConduitStyles.KeysFor(dn))
                {
                    string sn = dn + "_" + key;
                    ThingStyleDef s = DefDatabase<ThingStyleDef>.GetNamedSilentFail(sn);
                    if (s == null) { Missing.Add(sn); continue; }
                    map[key] = s;
                    ConduitStyles.TryParseKey(key, out string look, out string colour);
                    parsed[s] = new[] { look, colour };
                }
                byDef[d] = map;
            }
            foreach (string m in Missing) Log.Error("[GimmeSomeSlack] stage-2 style def missing: " + m);
            foreach (string m in NotStylable) Log.Warning("[GimmeSomeSlack] " + m + " has no style field (CompProperties_Styleable patch skipped?): its runs draw the default look");
            bool[] flags = StyleIndex.styled;
            foreach (ThingDef d in byDef.Keys) if (flags != null && d.index < flags.Length) flags[d.index] = true;
            // the member rule is ConduitStyles.IsRunMemberDef (Verse-free, T_LINE_RESTYLE_OFFLINE): the anchors, and the conduit
            // and switch defs that carry the style field; a lamp ends a run
            foreach (string dn in AerialStyles.StyledDefs.Concat(defs))
            {
                ThingDef d = DefDatabase<ThingDef>.GetNamedSilentFail(dn);
                if (d != null && ConduitStyles.IsRunMemberDef(dn, byDef.ContainsKey(d))) members.Add(d);
            }
            memberList.AddRange(members);
        }

        public static bool IsOurs(ThingDef d) => d != null && byDef.ContainsKey(d);
        public static bool IsMember(ThingDef d) => d != null && members.Contains(d);
        public static bool IsConduit(ThingDef d) => IsOurs(d) && ConduitStyles.IsConduitDef(d.defName);
        /// <summary>A styled lamp or battery (ConduitStyles.LampDefs; registered: it carries the style field): it gets "Restyle...".</summary>
        public static bool IsLamp(ThingDef d) => IsOurs(d) && ConduitStyles.IsLampDef(d.defName);
        public static IReadOnlyList<ThingDef> MemberDefs => memberList;

        public static ThingStyleDef StyleFor(ThingDef d, string key)
        {
            if (d == null || key == null) return null;
            if (byDef.TryGetValue(d, out Dictionary<string, ThingStyleDef> m)) return m.TryGetValue(key, out ThingStyleDef s) ? s : null;
            return AerialStyles.IsLook(key) ? StylePicker.StyleFor(d, key) : null;      // an anchor: the look alone
        }

        /// <summary>(look, colour) of a stored style: ours, or a stage-1 anchor style (colour null). Null look = none.</summary>
        public static string LookOf(ThingStyleDef s, out string colour)
        {
            colour = null;
            if (s == null) return null;
            if (parsed.TryGetValue(s, out string[] lc)) { colour = lc[1]; return lc[0]; }
            return StylePicker.LookOfStyle(s);
        }

        /// <summary>One of this mod's conduit / switch / lamp ThingStyleDefs (not an Ideology or other mod's style).</summary>
        public static bool IsOurStyle(ThingStyleDef s) => s != null && parsed.ContainsKey(s);

        public static string RawLook(Thing t) => LookOf(StylePicker.RawStyle(t), out _);
        public static string RawColour(Thing t) { LookOf(StylePicker.RawStyle(t), out string c); return c; }

        /// <summary>The key a new button starts on: the default look (Mod Setting `style`); a Modern conduit button starts on
        /// the default colour mode (`extCordColorMode` / `extCordColor`, keys unchanged): one colour, or one colour per run.</summary>
        public static string DefaultKey(ThingDef d)
        {
            string look = StylePicker.DefaultLook;
            if (look != "Modern" || !IsConduit(d)) return look;
            return GimmeSomeSlackSettings.extCordColorMode == ExtCordColorMode.Single
                ? ConduitStyles.Key("Modern", ConduitStyles.Colours[Mathf.Clamp(GimmeSomeSlackSettings.extCordColor, 0, ConduitStyles.Colours.Length - 1)])
                : ConduitStyles.Key("Modern", ConduitStyles.Multi);
        }

        public static string LastPicked(ThingDef d) => d != null && lastPicked.TryGetValue(d, out string k) ? k : null;
        public static void ClearPicks() => lastPicked.Clear();

        /// <summary>The menu key the button stands on now: a Copy's carried style, else the last pick, else the default.</summary>
        public static string ResolveKey(Designator_Build des)
        {
            ThingDef d = des?.PlacingDef as ThingDef;
            if (!IsOurs(d)) return null;
            if (des.styleOverridden)
            {
                string look = LookOf(des.styleDef, out string colour);
                return look != null ? ConduitStyles.Key(look, colour) : DefaultKey(d);
            }
            return LastPicked(d) ?? DefaultKey(d);
        }

        /// <summary>The style handed to the blueprint / god-mode building: "one colour per run" resolves to a random colour
        /// here (the adopt rule then makes the whole run that colour); everything else is its own style def.</summary>
        public static ThingStyleDef Resolve(Designator_Build des)
        {
            ThingDef d = des?.PlacingDef as ThingDef;
            string key = ResolveKey(des);
            if (key == null) return null;
            if (key == ConduitStyles.Key("Modern", ConduitStyles.Multi))
                key = ConduitStyles.Key("Modern", ConduitStyles.Colours[Rand.Range(0, ConduitStyles.Colours.Length)]);
            return StyleFor(d, key);
        }

        public static bool Pick(Designator_Build des, string key)
        {
            ThingDef d = des?.PlacingDef as ThingDef;
            if (!IsOurs(d) || !MenuKeys(IsConduit(d)).Contains(key)) return false;
            lastPicked[d] = key;
            des.styleOverridden = false;
            des.styleDef = key == ConduitStyles.Key("Modern", ConduitStyles.Multi) ? StyleFor(d, "Modern") : StyleFor(d, key);
            picks++;
            return true;
        }

        public static string Label(string key)
        {
            if (!ConduitStyles.TryParseKey(key, out string look, out string colour))
                return key == ConduitStyles.Key("Modern", ConduitStyles.Multi) ? "Modern: one colour per run (multicolour)" : key;
            if (colour == null) return look;
            if (colour == ConduitStyles.Mix) return "Modern: random mix of colours";
            return "Modern: " + colour.ToLowerInvariant();
        }

        /// <summary>A menu icon. 0.2.0 (bar look_menu_icons, T_LOOK_ICONS_OFFLINE): the look's own icon
        /// (ConduitStyles.LookIconPath, UI/Looks/&lt;Look&gt;), the same picture in the build menu and the Restyle menus. Only
        /// if that picture failed to load: the strand art of that look / colour for conduit, the style's own art otherwise,
        /// so an entry is never blank.</summary>
        public static Texture2D Icon(ThingDef d, string key)
        {
            string iconPath = ConduitStyles.LookIconPath(key);
            Texture2D lookIcon = iconPath == null ? null : RimMandrake.GimmeSomeSlack.SafeTex.Get(iconPath, false);
            if (lookIcon != null) return lookIcon;
            if (!IsConduit(d))
            {
                ThingStyleDef s = StyleFor(d, key);
                return s?.UIIcon ?? (Texture2D)Widgets.GetIconFor(d, null, s);
            }
            ConduitStyles.TryParseKey(key, out string look, out string colour);
            look = look ?? "Modern";
            int v = ConduitStyles.IsColour(colour) ? ConduitStyles.ColourIndex(colour) : 0;
            return RimMandrake.GimmeSomeSlack.SafeTex.Get(CordMaterials.StrandPathOf(look, v), false) ?? (Texture2D)Widgets.GetIconFor(d, null, null);
        }

        public static List<FloatMenuOption> MenuFor(Designator_Build des)
        {
            var list = new List<FloatMenuOption>();
            ThingDef d = des.PlacingDef as ThingDef;
            string cur = ResolveKey(des), def = DefaultKey(d);
            foreach (string key in MenuKeys(IsConduit(d)))
            {
                string k = key;
                if (key != ConduitStyles.Key("Modern", ConduitStyles.Multi) && StyleFor(d, key) == null) continue;
                string label = Label(key) + (key == cur ? " (current)" : "") + (key == def ? " - default" : "");
                list.Add(new FloatMenuOption(label, () => Pick(des, k), Icon(d, key), Color.white));
            }
            return list;
        }

        // ------------------------------------------------------------------ the cord layer's read
        /// <summary>Every styled run member's cell on the map -> its stored (look, colour). Unstyled members are absent (legacy).</summary>
        internal static Dictionary<Cell, CellStyle> CellStyles(Map map)
        {
            var d = new Dictionary<Cell, CellStyle>();
            foreach (ThingDef def in memberList)
            {
                bool conduit = IsConduit(def);
                foreach (Thing t in map.listerThings.ThingsOfDef(def))
                {
                    string look = LookOf(StylePicker.RawStyle(t), out string colour);
                    if (look == null) continue;
                    var c = new Cell(t.Position.x, t.Position.z);
                    if (d.TryGetValue(c, out CellStyle have) && have.Conduit) continue;
                    d[c] = new CellStyle { Look = look, Colour = colour, Conduit = conduit };
                }
            }
            return d;
        }

        // ------------------------------------------------------------------ the switch
        private static readonly Dictionary<string, Graphic> switchGraphics = new Dictionary<string, Graphic>();
        /// <summary>State read: the switch art path per look and state that resolved (null = art missing, vanilla shown).</summary>
        public static readonly Dictionary<string, string> SwitchPaths = new Dictionary<string, string>();

        public static string SwitchPath(string look, bool on, int drawn = Core.SwitchStubs.All) =>
            (look == "Scrapper" ? ConduitVisuals.SwitchTexPathOurs : CordMaterials.StyleDir + look + "/PowerSwitch") + (on ? "" : "_Off") + Core.SwitchStubs.Suffix(drawn);

        /// <summary>The switch drawn in a look and state (held clamped and with the same shader / size ConduitVisuals gives
        /// the Scrapper switch), or null when that art is missing. <paramref name="drawn"/>: the stubs it draws (SwitchStubs).</summary>
        public static Graphic SwitchGraphic(ThingDef switchDef, string look, bool on, int drawn = Core.SwitchStubs.All)
        {
            string path = SwitchPath(look, on, drawn);
            if (switchGraphics.TryGetValue(path, out Graphic g)) return g;
            Texture2D tex = RimMandrake.GimmeSomeSlack.SafeTex.Get(path, false);
            GraphicData gd = switchDef.graphicData;
            g = null;
            if (tex != null && gd != null)
            {
                tex.wrapMode = TextureWrapMode.Clamp;
                g = GraphicDatabase.Get<Graphic_Single>(path, (gd.shaderType ?? ShaderTypeDefOf.Cutout).Shader, gd.drawSize, Color.white);
            }
            switchGraphics[path] = g;
            SwitchPaths[path] = g == null ? null : path;
            return g;
        }

        // ------------------------------------------------------------------ placement hint
        private static IntVec3 hintCell = IntVec3.Invalid;
        private static int hintFrame = -1, hintMap = -1;
        private static string hintText;

        /// <summary>"joins Industrial run" / "bridges Modern + Industrial: Industrial wins" / (0.1.1) "joins a mixed-look run" for a cell, or null. Recomputed only
        /// when the mouse cell changes (or every 30 frames), so a long run costs one flood fill per cell moved.</summary>
        public static string JoinsHint(Map map, IntVec3 c)
        {
            // GPT pre-release D13: keyed by map too, so switching maps never shows the other map's hint for up to 30 frames
            if (c == hintCell && map.uniqueID == hintMap && Time.frameCount - hintFrame < 30) return hintText;
            hintCell = c; hintFrame = Time.frameCount; hintMap = map.uniqueID;
            hintText = null;
            RM_MapComponent_ConduitRuns runs = map.GetComponent<RM_MapComponent_ConduitRuns>();
            if (runs == null) return null;
            var seen = new HashSet<Thing>();
            var infos = new List<ConduitStyles.Run>();
            foreach (IntVec3 cell in GenAdj.CellsAdjacentCardinal(c, Rot4.North, IntVec2.One).Concat(new[] { c }))
            {
                if (!cell.InBounds(map)) continue;
                foreach (Thing t in cell.GetThingList(map))
                {
                    if (!IsMember(t.def) || seen.Contains(t)) continue;
                    List<Thing> run = runs.RunOf(t);
                    seen.UnionWith(run);
                    infos.Add(RM_MapComponent_ConduitRuns.Info(run));
                }
            }
            if (infos.Count == 0) return null;
            string Look(ConduitStyles.Run r) => r.Mixed ? "mixed-look" : r.Look ?? StylePicker.DefaultLook;
            var looks = infos.Select(Look).Distinct().ToList();
            ConduitStyles.Run win = infos[ConduitStyles.Winner(infos)];
            // 0.1.1 (design 2.5): a mixed run keeps its looks; a piece built onto it takes the look of the piece it touches
            if (infos.Count == 1 || looks.Count == 1) hintText = win.Mixed ? "joins a mixed-look run: takes the look of the piece it touches" : "joins " + looks[0] + " run";
            else if (win.Mixed) hintText = "bridges " + string.Join(" + ", looks) + " runs: the larger is mixed-look, so no run is repainted; takes the look it touches";
            else hintText = "bridges " + string.Join(" + ", looks) + " runs: " + Look(win) + " wins (most conduit)" + (infos.Any(r => r.Mixed) ? "; mixed-look runs keep their looks" : "");
            return hintText;
        }

        // ------------------------------------------------------------------ restyle gizmo
        /// <summary>0.1.1 (owner walk 2026-11-22, card "All three, now"; design 2.5): ONE "Restyle..." gizmo on a run member and
        /// on a floor lamp. It asks the reach first (<see cref="ReachMenu"/>: this item, all connected, all on map, each with
        /// the pieces it will repaint), then the look. RimWorld's float menu has no sub-menus, and a remembered right-click
        /// mode would be state the player cannot see, so the reach is asked every time.</summary>
        public static Command RestyleGizmo(Building b)
        {
            bool lamp = IsLamp(b.def);
            string cur = RawLook(b);
            return new Command_Action
            {
                defaultLabel = "Restyle...",
                defaultDesc = "Give this " + b.def.label + " another look (" + (cur ?? (lamp ? "vanilla" : StylePicker.DefaultLook)) + " now). " +
                              "First choose how far: this item only, everything connected to it, or everything you own on the map. " +
                              "Art only: it costs nothing and changes nothing else.\n\n" +
                              "Lamps and batteries hooked to a run change with it on \"All connected\", unless one wears a look no piece of the run had.",
                icon = lamp ? Icon(b.def, cur ?? StylePicker.DefaultLook)
                            : Icon(DefDatabase<ThingDef>.GetNamedSilentFail("PowerConduit") ?? b.def, ConduitStyles.Key(cur ?? StylePicker.DefaultLook, RawColour(b))),
                action = () => Find.WindowStack.Add(new FloatMenu(ReachMenu(b)))
            };
        }

        /// <summary>The first menu: the three reaches (ConduitStyles.Reach), each naming what it will repaint.</summary>
        public static List<FloatMenuOption> ReachMenu(Building b)
        {
            var opts = new List<FloatMenuOption>();
            RM_MapComponent_ConduitRuns runs = b.Map?.GetComponent<RM_MapComponent_ConduitRuns>();
            if (runs == null) return opts;
            bool lamp = IsLamp(b.def), god = DebugSettings.godMode;
            opts.Add(new FloatMenuOption(ConduitStyles.ReachLabel(ConduitStyles.Reach.Item) + ": this " + b.def.label + " only",
                () => Find.WindowStack.Add(new FloatMenu(LookMenu(b, ConduitStyles.Reach.Item)))));
            List<Thing> run = lamp ? runs.RunOfLamp(b) : runs.RunOf(b);
            if (run == null || run.Count == 0)
                opts.Add(new FloatMenuOption(ConduitStyles.ReachLabel(ConduitStyles.Reach.Connected) + ": not hooked to a cable run", null));
            else
            {
                List<Thing> fixtures = runs.LampsOf(run);
                int batteries = fixtures.Count(f => f.def.defName == ConduitStyles.BatteryDef);
                opts.Add(new FloatMenuOption(ConduitStyles.ReachLabel(ConduitStyles.Reach.Connected) + ": " + ConduitStyles.Count(run.Count, "piece", "pieces") + ConduitStyles.FixtureCount(fixtures.Count - batteries, batteries),
                    () => Find.WindowStack.Add(new FloatMenu(LookMenu(b, ConduitStyles.Reach.Connected)))));
            }
            runs.CountMap(god, out int mp, out int ml, out int mb);
            opts.Add(new FloatMenuOption(ConduitStyles.ReachLabel(ConduitStyles.Reach.Map) + ": " + ConduitStyles.Count(mp, "piece", "pieces") + ConduitStyles.FixtureCount(ml, mb) + (god ? " (god mode: every faction)" : " you own"),
                () => Find.WindowStack.Add(new FloatMenu(LookMenu(b, ConduitStyles.Reach.Map)))));
            return opts;
        }

        /// <summary>The second menu: the looks for that reach. A lamp alone takes the four looks and "Match its cable run";
        /// anything that repaints conduit offers the Modern colour choices too.</summary>
        public static List<FloatMenuOption> LookMenu(Building b, ConduitStyles.Reach reach)
        {
            var opts = new List<FloatMenuOption>();
            RM_MapComponent_ConduitRuns runs = b.Map?.GetComponent<RM_MapComponent_ConduitRuns>();
            if (runs == null) return opts;
            bool lamp = IsLamp(b.def);
            string cur = RawLook(b);
            if (lamp && reach == ConduitStyles.Reach.Item)
            {
                foreach (string look in AerialStyles.Looks)
                {
                    string k = look;
                    if (StyleFor(b.def, k) == null) continue;
                    opts.Add(new FloatMenuOption(look + (k == cur ? " (current)" : ""), () => runs.RestyleLamp(b, k, true), Icon(b.def, k), Color.white));
                }
                opts.Add(new FloatMenuOption("Match its cable run", () => runs.RestyleLamp(b, RM_MapComponent_ConduitRuns.LampMatchRun, true)));
                return opts;
            }
            ThingDef pc = DefDatabase<ThingDef>.GetNamedSilentFail("PowerConduit");
            bool piece = reach == ConduitStyles.Reach.Item;
            // the "(current)" mark: this piece's own look, or the one look its whole connected run draws; the map reach marks none
            string nowLook = cur, nowColour = IsConduit(b.def) ? RawColour(b) : null;
            bool nowMixed = reach == ConduitStyles.Reach.Map;
            if (reach == ConduitStyles.Reach.Connected)
            {
                List<Thing> run = lamp ? runs.RunOfLamp(b) : runs.RunOf(b);
                ConduitStyles.Run info = run == null || run.Count == 0 ? null : RM_MapComponent_ConduitRuns.Info(run);
                nowMixed = info == null || info.Mixed;
                nowLook = info == null ? null : info.Look ?? StylePicker.DefaultLook;
                nowColour = info?.Colour;
            }
            foreach (string key in MenuKeys(piece ? IsConduit(b.def) : true))
            {
                string k = key;
                Action act;
                if (reach == ConduitStyles.Reach.Item) act = () => runs.RestyleOne(b, k, true);
                else if (reach == ConduitStyles.Reach.Connected) act = lamp ? (Action)(() => runs.RestyleLampRun(b, k, true)) : () => runs.RestyleRun(b, k, true);
                else act = () => runs.RestyleAll(k, true, DebugSettings.godMode);
                opts.Add(new FloatMenuOption(Label(key) + (ConduitStyles.IsCurrentKey(key, nowLook, nowColour, nowMixed) ? " (current)" : ""), act, Icon(piece ? b.def : pc, key), Color.white));
            }
            return opts;
        }
    }

    // ---------------------------------------------------------------------- patches

    /// <summary>The conduit / switch build button opens its style menu (after vanilla selected the designator).</summary>
    [RimMandrake.Shared.PatchFeature("Messy cords: conduit run looks", typeof(GimmeSomeSlackSettings), "enabled")]
    [HarmonyPatch(typeof(Designator_Build), nameof(Designator_Build.ProcessInput))]
    internal static class Patch_DesignatorBuild_ProcessInput_Conduit
    {
        private static void Postfix(Designator_Build __instance)
        {
            try
            {
                if (!ConduitStylePicker.IsOurs(__instance.PlacingDef as ThingDef) || !GimmeSomeSlackSettings.enabled) return;
                if (Find.DesignatorManager.SelectedDesignator != __instance) return;
                List<FloatMenuOption> opts = ConduitStylePicker.MenuFor(__instance);
                if (opts.Count > 0) Find.WindowStack.Add(new FloatMenu(opts));
            }
            catch (Exception ex) { Log.ErrorOnce("[GimmeSomeSlack] conduit style menu: " + ex, 0x5E1E02); }
        }
    }

    /// <summary>For conduit and the switch the designator's style is the picked (or copied) one in every game mode.</summary>
    [RimMandrake.Shared.PatchFeature("Messy cords: conduit run looks", typeof(GimmeSomeSlackSettings), "enabled")]
    [HarmonyPatch(typeof(Designator_Build), nameof(Designator_Build.ThingStyleDefNonPreceptSource), MethodType.Getter)]
    internal static class Patch_DesignatorBuild_StyleGetter_Conduit
    {
        private static void Postfix(Designator_Build __instance, ref ThingStyleDef __result)
        {
            if (__instance.sourcePrecept != null || !ConduitStylePicker.IsOurs(__instance.PlacingDef as ThingDef)) return;
            // GPT pre-release D3: with the master switch off nothing new is built in a GSS look (the menu is gated too)
            if (!GimmeSomeSlackSettings.enabled) { if (ConduitStylePicker.IsOurStyle(__result)) __result = null; return; }
            __result = ConduitStylePicker.Resolve(__instance) ?? __result;
        }
    }

    /// <summary>GPT pre-release D3. A floor lamp's GSS style carries its own graphicData, so vanilla Thing.Graphic draws it
    /// whatever the settings say. Owner rule: each master switch brings the vanilla art back at once; with the cords master
    /// off, a lamp in one of OUR looks draws the def's own (vanilla) graphic. The stored style is kept, so switching the
    /// master back on restores the look. Off the hot path: one static bool read while the master is on.</summary>
    // always on: this IS the master-off path; forcing the master off on its failure would make things worse
    [RimMandrake.Shared.PatchFeature("Messy cords: vanilla lamp art when switched off")]
    [HarmonyPatch(typeof(Thing), nameof(Thing.Graphic), MethodType.Getter)]
    internal static class Patch_Thing_Graphic_LampMasterOff
    {
        private static void Postfix(Thing __instance, ref Graphic __result)
        {
            if (GimmeSomeSlackSettings.enabled || !ConduitStylePicker.IsLamp(__instance.def)) return;
            if (ConduitStylePicker.IsOurStyle(__instance.StyleDef)) __result = __instance.DefaultGraphic;
        }
    }

    /// <summary>The placement cursor says what the cell will join (design 2.3: "joins Industrial run", so nothing is a
    /// surprise): one neighbouring run -> its look; two or more looks -> which one wins (the run with most conduit cells).</summary>
    [RimMandrake.Shared.PatchFeature("Messy cords: conduit run looks", typeof(GimmeSomeSlackSettings), "enabled")]
    [HarmonyPatch(typeof(Designator_Build), nameof(Designator_Build.DrawMouseAttachments))]
    internal static class Patch_DesignatorBuild_JoinsHint
    {
        private static void Postfix(Designator_Build __instance)
        {
            try
            {
                if (!GimmeSomeSlackSettings.enabled || !ConduitStylePicker.IsMember(__instance.PlacingDef as ThingDef)) return;
                Map map = Find.CurrentMap;
                IntVec3 c = UI.MouseCell();
                if (map == null || !c.InBounds(map)) return;
                string hint = ConduitStylePicker.JoinsHint(map, c);
                if (hint != null) Widgets.MouseAttachedLabel(hint, 0f, 32f);
            }
            catch (Exception ex) { Log.ErrorOnce("[GimmeSomeSlack] joins hint: " + ex, 0x5E1E05); }
        }
    }

    /// <summary>A styled switch draws its look's art, on and off. Unstyled (legacy) switches and Scrapper keep the art
    /// ConduitVisuals gives today; with the cords off, vanilla's.</summary>
    [RimMandrake.Shared.PatchFeature("Messy cords: conduit run looks", typeof(GimmeSomeSlackSettings), "enabled")]
    [HarmonyPatch(typeof(Building_PowerSwitch), nameof(Building_PowerSwitch.Graphic), MethodType.Getter)]
    internal static class Patch_PowerSwitch_Graphic
    {
        private static void Postfix(Building_PowerSwitch __instance, ref Graphic __result)
        {
            if (!ConduitVisuals.Applied) return;
            string look = ConduitStylePicker.RawLook(__instance);
            // only the stubs a cord leaves by are drawn (bar cords_join_stubs_on_position_and_slope); a legacy (unstyled) switch draws the
            // Scrapper art when ConduitVisuals gave it ours, and keeps vanilla's otherwise
            int drawn = Core.SwitchStubs.All;
            Map map = __instance.MapHeld;
            if (map != null && __instance.def.size.x == 1 && __instance.def.size.z == 1)
                drawn = map.GetComponent<RM_MapComponent_CordGraph>()?.SwitchDrawnMask(__instance.Position) ?? Core.SwitchStubs.All;
            if (look == null)
            {
                if (drawn == Core.SwitchStubs.All || ConduitVisuals.SwitchTexPath() != ConduitVisuals.SwitchTexPathOurs) return;
                look = "Scrapper";
            }
            if (look == "Scrapper" && drawn == Core.SwitchStubs.All) return;
            bool on = __instance.GetComp<CompFlickable>()?.SwitchIsOn ?? true;
            Graphic g = ConduitStylePicker.SwitchGraphic(__instance.def, look, on, drawn);
            if (g != null) __result = g;
        }
    }

    /// <summary>Every new run member (conduit, switch, pole, bracket) is queued once for the run rule. Loading a save never
    /// queues: a loaded map is already resolved, and an older save must load unchanged.</summary>
    // toggle-off: stays ungated; the run rule writes only stored style (invisible while off, cords drawn vanilla), so a run built while off is not mixed-look when switched back on
    [RimMandrake.Shared.PatchFeature("Messy cords: conduit run looks", typeof(GimmeSomeSlackSettings), "enabled")]
    [HarmonyPatch(typeof(Building), nameof(Building.SpawnSetup))]
    internal static class Patch_Building_SpawnSetup_Runs
    {
        private static void Postfix(Building __instance, Map map, bool respawningAfterLoad)
        {
            if (respawningAfterLoad || map == null || !ConduitStylePicker.IsMember(__instance.def)) return;
            map.GetComponent<RM_MapComponent_ConduitRuns>()?.Queue(__instance);
        }
    }

    /// <summary>The "Restyle..." gizmo (three reaches, 0.1.1) on every run member and floor lamp the player owns.</summary>
    [RimMandrake.Shared.PatchFeature("Messy cords: conduit run looks", typeof(GimmeSomeSlackSettings), "enabled")]
    [HarmonyPatch(typeof(Building), nameof(Building.GetGizmos))]
    internal static class Patch_Building_GetGizmos_Restyle
    {
        private static IEnumerable<Gizmo> Postfix(IEnumerable<Gizmo> __result, Building __instance)
        {
            foreach (Gizmo g in __result) yield return g;
            if (!GimmeSomeSlackSettings.enabled || !__instance.Spawned || __instance.Faction != Faction.OfPlayer) yield break;
            if (ConduitStylePicker.IsMember(__instance.def) || ConduitStylePicker.IsLamp(__instance.def)) yield return ConduitStylePicker.RestyleGizmo(__instance);
        }
    }

    /// <summary>Linking two anchors (by hand, or auto-link) can join two runs: queue the bridge check.</summary>
    // toggle-off: stays ungated; a span joining two runs while off still settles one stored look, so the joined run is not mixed-look when switched back on
    [RimMandrake.Shared.PatchFeature("Messy cords: conduit run looks", typeof(GimmeSomeSlackSettings), "enabled")]
    [HarmonyPatch(typeof(CompAerialAnchor), nameof(CompAerialAnchor.TryLink))]
    internal static class Patch_TryLink_Bridge
    {
        private static void Postfix(CompAerialAnchor a, Thing target, LinkVerdict __result)
        {
            if (__result != LinkVerdict.Ok || a?.parent?.Map == null || target == null) return;
            // GPT deep review 2026-10-22 #1: the run-look rule is the ELECTRICAL run's; a pipe span joins no conduit run, and
            // RunOf() seeds on the pole plus its adjacent conduit, so a pipe link beside two power runs used to repaint one
            if (a.Kind != AerialLineKind.Power) return;
            a.parent.Map.GetComponent<RM_MapComponent_ConduitRuns>()?.QueueLink(a.parent, target);
        }
    }

    /// <summary>Re-stringing a cut span reconnects two anchors like TryLink does, so it can join two runs: queue the same bridge check.</summary>
    // toggle-off: stays ungated; a span rejoining two runs while off still settles one stored look, so the joined run is not mixed-look when switched back on
    [RimMandrake.Shared.PatchFeature("Messy cords: conduit run looks", typeof(GimmeSomeSlackSettings), "enabled")]
    [HarmonyPatch(typeof(CompAerialAnchor), nameof(CompAerialAnchor.Restring))]
    internal static class Patch_Restring_Bridge
    {
        private static void Postfix(CompAerialAnchor a, CompAerialAnchor b, bool __result)
        {
            if (!__result || a?.parent?.Map == null || b?.parent == null) return;
            // the run-look rule is the ELECTRICAL run's; a pipe span joins no conduit run (see Patch_TryLink_Bridge)
            if (a.Kind != AerialLineKind.Power) return;
            a.parent.Map.GetComponent<RM_MapComponent_ConduitRuns>()?.QueueLink(a.parent, b.parent);
        }
    }

    /// <summary>GSS 0.4.0: completing a planned link brings the span Up and can join two runs: queue the same bridge check.</summary>
    [RimMandrake.Shared.PatchFeature("Messy cords: conduit run looks", typeof(GimmeSomeSlackSettings), "enabled")]
    [HarmonyPatch(typeof(CompAerialAnchor), nameof(CompAerialAnchor.CompletePlannedLink))]
    internal static class Patch_CompletePlannedLink_Bridge
    {
        private static void Postfix(CompAerialAnchor a, CompAerialAnchor b, bool __result)
        {
            if (!__result || a?.parent?.Map == null || b?.parent == null) return;
            if (a.Kind != AerialLineKind.Power) return;
            a.parent.Map.GetComponent<RM_MapComponent_ConduitRuns>()?.QueueLink(a.parent, b.parent);
        }
    }
}
