// JawaBenchStationButtons.cs - the buttons of a walk station: he clicks the sign (or the named object of the station), and what the
// station starts and what puts it back stand at the bottom of the screen, where the game draws the commands of a selected thing.
//
// The user, 2027-01-01, on a walk: "please include the objects I can click on to "start dust devil / reset this station" like you did
// with ignition, rather than debug actions alone. Search the menu sucks."
//
// The game half of JawaBenchStationButtonsCore.cs (how a button is written on a sign's line). JawaBenchStationReset.cs puts a station
// back. Like the signs the buttons are process memory: the sign file of the save keeps them, and nothing goes into the save.
//
//  * A button runs its steps in order: a debug action of the loaded mods by CATEGORY/NAME (a menu's entry: CATEGORY/NAME/ENTRY), on a
//    cell when it needs one; a button of a thing on the map, by the words on it; a mod setting (never written to his settings file, and put back with the station or at the next load);
//    the reset of the named ground.
//  * An action that asks where the mouse is gets the cell of the button for the length of that one call (the two Mouse hooks).
//  * The names are looked up when the sign is placed, so a wrong name is reported to the one who placed it, never found by his click.
//  * The hooks go on with the first sign that has buttons. A game without one runs none of this.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using LudeonTK;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Core = JawaBench.BridgeTools.JawaBenchStationButtonsCore;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchStationButtons
    {
        private sealed class Act { public string Name; public MethodInfo Method; public DebugActionAttribute Attribute; public DebugActionNode Node; }

        internal const float Room = 150f;                  // the height of the bottom of the screen that one row of commands takes, in UI units
        private static List<Act> _acts;                    // the debug actions of the loaded mods: the assemblies of a process never change
        private static List<string> _actNames;
        private static JawaReviewLabel _picked;            // the sign whose buttons stand at the bottom; its Game is a weak reference
        private static IntVec3? _cell;                     // while a button's action runs: where that action believes the mouse is
        private static readonly Core.Changed Before = new Core.Changed();      // the settings the buttons changed, and what they were
        private static readonly List<object> Shown = new List<object>();
        private static bool _attempted;
        internal static bool Hooked;
        internal static string HookError, LastPress;
        internal static int Presses;

        // ------------------------------------------------------------------------------------------------ on a sign

        /// <summary>Read the buttons field of a sign onto its label. Returns null, or what is wrong; the sign stands either way.</summary>
        internal static string Bind(Map map, JawaReviewLabel label, string field)
        {
            string why = Core.Parse(field, out List<Core.Button> buttons, out int[] at);
            if (why != null) return why;
            if (buttons.Count == 0) return null;
            if (at != null && !new IntVec3(at[0], 0, at[1]).InBounds(map)) return "the named object of this station lies outside the map";
            foreach (Core.Button b in buttons)
                foreach (Core.Step s in b.Steps)
                {
                    string bad = null;
                    if (s.Kind == Core.Kind.Action)
                    {
                        Act act = FindAct(s.Name, out bad);
                        if (act != null) bad = PlaceFault(act.Name, TypeOf(act), s);
                        if (act != null && bad == null) bad = Runnable(act, TypeOf(act), out _, out _);
                    }
                    else if (s.Kind == Core.Kind.Press) bad = FindCommand(map, s, out string none) == null ? none : null;
                    else if (s.Kind == Core.Kind.Setting && !FindSetting(s.Name, s.Value, out _, out _, out _, out string not)) bad = not;
                    if (bad == null && s.HasCell && !(new IntVec3(s.X, 0, s.Z).InBounds(map) && (s.Kind != Core.Kind.Reset || new IntVec3(s.X2, 0, s.Z2).InBounds(map))))
                        bad = "its place lies outside the map";
                    if (bad != null) return "button '" + b.Label + "': " + bad;
                }
            Install();
            if (!Hooked) return "the buttons cannot be drawn: " + HookError;
            label.ButtonsRaw = field;
            label.Buttons = buttons;
            label.ObjectAt = at == null ? (IntVec3?)null : new IntVec3(at[0], 0, at[1]);
            foreach (Core.Step s in buttons.SelectMany(b => b.Steps).Where(s => s.Kind == Core.Kind.Reset))
                JawaBenchStationReset.Remember(map, StationOf(label), AreaOf(s));
            return null;
        }

        /// <summary>The station of a sign, with its map: '1:S10', else '1:x,z'.</summary>
        internal static string StationOf(JawaReviewLabel l) => l.MapId + ":" + Core.Station(l.Text, l.X, l.Z);

        internal static CellRect AreaOf(Core.Step s) => CellRect.FromLimits(s.X, s.Z, s.X2, s.Z2);

        // ------------------------------------------------------------------------------------------------ the names

        private static Act FindAct(string asked, out string why)
        {
            if (_acts == null) ReadActs();
            int i = Core.Match(_actNames, asked, out why);
            if (i >= 0)
            {
                if (!IsMenu(_acts[i].Method)) return _acts[i];
                why = "'" + asked + "' opens a menu of choices: write CATEGORY/NAME/CHOICE";
                return null;
            }
            // an entry of a menu: the longest name that is a menu, then the entry
            for (int cut = asked.LastIndexOf('/'); cut > 0; cut = asked.LastIndexOf('/', cut - 1))
            {
                int parent = Core.Match(_actNames, asked.Substring(0, cut), out _);
                if (parent < 0 || !IsMenu(_acts[parent].Method)) continue;
                List<DebugActionNode> nodes = Entries(_acts[parent]);
                int k = Core.Match(nodes.Select(n => n.label ?? "").ToList(), asked.Substring(cut + 1), out why);
                return k < 0 ? null : new Act { Name = asked, Attribute = _acts[parent].Attribute, Node = nodes[k] };
            }
            return null;
        }

        private static DebugActionType TypeOf(Act act) => act.Node == null ? act.Attribute.actionType : act.Node.actionType;

        private static string PlaceFault(string name, DebugActionType type, Core.Step s) => Core.PlaceFault(name, type == DebugActionType.ToolWorld,
            type == DebugActionType.ToolMap || type == DebugActionType.ToolMapForPawns, s.HasCell);

        private static string Runnable(Act act, DebugActionType type, out Action go, out Action<Pawn> goPawn)
        {
            bool onPawns = type == DebugActionType.ToolMapForPawns;
            go = act.Node != null ? act.Node.action : act.Method.GetParameters().Length == 0 ? (Action)(() => act.Method.Invoke(null, null)) : null;
            goPawn = act.Node != null ? act.Node.pawnAction : act.Method.GetParameters().Length == 1 ? (Action<Pawn>)(p => act.Method.Invoke(null, new object[] { p })) : null;
            return (onPawns ? goPawn == null : go == null) ? "'" + act.Name + "' cannot be run from a button" : null;
        }

        private static bool IsMenu(MethodInfo m) => m.ReturnType == typeof(List<DebugActionNode>) || m.ReturnType == typeof(DebugActionNode);

        private static List<DebugActionNode> Entries(Act menu)
        {
            object made = menu.Method.Invoke(null, null);
            if (made is DebugActionNode node) { node.TrySetupChildren(); return node.children ?? new List<DebugActionNode>(); }
            return made as List<DebugActionNode> ?? new List<DebugActionNode>();
        }

        private static void ReadActs()
        {
            var found = new List<Act>();
            foreach (Type type in GenTypes.AllTypes)
            {
                MethodInfo[] methods;
                try { methods = type.GetMethods(BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic); }
                catch (Exception) { continue; }            // a type whose dependency is not loaded has no working action either
                foreach (MethodInfo m in methods)
                {
                    DebugActionAttribute a;
                    try { a = m.GetCustomAttribute<DebugActionAttribute>(); }
                    catch (Exception) { continue; }
                    if (a != null) found.Add(new Act { Name = (a.category ?? "General") + "/" + (string.IsNullOrEmpty(a.name) ? GenText.SplitCamelCase(m.Name) : a.name), Method = m, Attribute = a });
                }
            }
            _actNames = found.Select(a => a.Name).ToList();
            _acts = found;
        }

        private static bool FindSetting(string name, string text, out FieldInfo field, out object owner, out object value, out string why)
        {
            owner = value = null;
            int dot = name.LastIndexOf('.');
            Type type = AccessTools.TypeByName(name.Substring(0, dot));
            field = type == null ? null : AccessTools.Field(type, name.Substring(dot + 1));
            if (field == null) { why = "no loaded mod has the setting '" + name + "'"; return false; }
            if (!field.IsStatic)
            {
                FieldInfo of = AccessTools.Field(typeof(Mod), "modSettings");
                owner = LoadedModManager.ModHandles.Select(m => of.GetValue(m)).FirstOrDefault(s => s != null && type.IsInstanceOfType(s));
                if (owner == null) { why = "the settings that hold '" + name + "' are not loaded"; return false; }
            }
            try { value = field.FieldType == typeof(string) ? text : ParseHelper.FromString(text, field.FieldType); }
            catch (Exception e) { why = "'" + text + "' is no value of the setting '" + name + "' (" + e.Message + ")"; return false; }
            why = null;
            return true;
        }

        // ------------------------------------------------------------------------------------------------ a press

        /// <summary>Run a button. Returns null, or what went wrong. Without a station reset, `back` says what the reset could not bring back.</summary>
        internal static string Press(JawaReviewLabel label, Core.Button button, out string back)
        {
            back = null;
            Map map = Find.CurrentMap;
            if (map == null || map.uniqueID != label.MapId || WorldRendererUtility.WorldSelected) return "the map of this station is not in view";
            string station = StationOf(label);
            Presses++;
            LastPress = station + " " + button.Label;
            if (!button.Resets) JawaBenchStationReset.Pressed(station);
            foreach (Core.Step s in button.Steps)
            {
                try
                {
                    string why;
                    if (s.Kind == Core.Kind.Action) why = Run(map, s);
                    else if (s.Kind == Core.Kind.Press) why = PressThing(map, s);
                    else if (s.Kind == Core.Kind.Setting) why = Set(station, s);
                    else
                    {
                        SettingsBack(station);
                        why = JawaBenchStationReset.Restore(map, station, AreaOf(s), out back);
                    }
                    if (why != null) return why;
                }
                catch (Exception e)
                {
                    Exception real = e is TargetInvocationException && e.InnerException != null ? e.InnerException : e;
                    Log.Error("[JawaBench] station button '" + button.Label + "': " + real);
                    return (s.Name ?? "reset") + " failed: " + real.GetType().Name + ": " + real.Message;
                }
            }
            if (button.Resets) JawaBenchStationReset.Pressed(null);      // what comes on the map from now on is no station's doing
            return null;
        }

        private static string Run(Map map, Core.Step s)
        {
            Act act = FindAct(s.Name, out string why);
            if (act == null) return why;
            if (!act.Attribute.IsAllowedInCurrentGameState) return "the game does not allow '" + act.Name + "' now";
            DebugActionType type = TypeOf(act);
            bool onPawns = type == DebugActionType.ToolMapForPawns;
            string misplaced = PlaceFault(act.Name, type, s);
            if (misplaced != null) return misplaced;
            string unrunnable = Runnable(act, type, out Action go, out Action<Pawn> goPawn);
            if (unrunnable != null) return unrunnable;
            IntVec3 cell = new IntVec3(s.X, 0, s.Z);
            try
            {
                if (s.HasCell) _cell = cell;
                if (!onPawns) go();
                else
                {
                    List<Pawn> there = map.thingGrid.ThingsAt(cell).OfType<Pawn>().ToList();
                    if (there.Count == 0) return "nobody stands on " + s.X + "," + s.Z + ", where '" + act.Name + "' works";
                    foreach (Pawn p in there) goPawn(p);
                }
            }
            finally
            {
                _cell = null;
            }
            return null;
        }

        /// <summary>The button with these words, of a thing that stands on the cell of the step. Null with the cause, and with the buttons that are there.</summary>
        private static Command FindCommand(Map map, Core.Step s, out string why)
        {
            why = null;
            IntVec3 cell = new IntVec3(s.X, 0, s.Z);
            if (!cell.InBounds(map)) { why = "its place lies outside the map"; return null; }
            var there = new List<string>();
            foreach (Thing t in map.thingGrid.ThingsListAt(cell).ToList())
            {
                List<Command> has;
                try { has = t.GetGizmos().OfType<Command>().ToList(); }
                catch (Exception e) { there.Add(t.LabelShort + " would not show its buttons, " + e.GetType().Name); continue; }
                foreach (Command c in has)
                {
                    if (string.Equals(c.Label, s.Name, StringComparison.OrdinalIgnoreCase)) return c;
                    there.Add(c.Label);
                }
            }
            why = "nothing on " + s.X + "," + s.Z + " has the button '" + s.Name + "'" + (there.Count == 0 ? "" : " (there: " + string.Join(", ", there.Distinct()) + ")");
            return null;
        }

        private static string PressThing(Map map, Core.Step s)
        {
            Command c = FindCommand(map, s, out string why);
            if (c == null) return why;
            if (c.Disabled) return "'" + s.Name + "' is off now" + (string.IsNullOrEmpty(c.disabledReason) ? "" : ": " + c.disabledReason);
            c.ProcessInput(Event.current ?? new Event());
            return null;
        }

        private static string Set(string station, Core.Step s)
        {
            if (!FindSetting(s.Name, s.Value, out FieldInfo field, out object owner, out object value, out string why)) return why;
            object old = field.GetValue(owner);
            Before.Keep(station, field.DeclaringType.FullName + "." + field.Name, () => field.SetValue(owner, old));
            field.SetValue(owner, value);
            return null;
        }

        /// <summary>The settings that this station's buttons changed (null: every station's) get the value from before the first press.</summary>
        internal static void SettingsBack(string station) => Before.Back(station);

        // ------------------------------------------------------------------------------------------------ on the screen

        private static bool Here(JawaReviewLabel l) => l.Buttons != null && l.Game == Current.Game && Find.CurrentMap != null && l.MapId == Find.CurrentMap.uniqueID;

        /// <summary>The sign whose buttons stand now. A sign that was placed again with the same title is the same station.</summary>
        private static JawaReviewLabel Picked()
        {
            if (_picked == null) return null;
            var all = JawaBenchReviewLabelDrawer.Labels;
            if (!all.Contains(_picked)) _picked = all.FirstOrDefault(l => l.MapId == _picked.MapId && StationOf(l) == StationOf(_picked) && l.Buttons != null);
            return _picked != null && Here(_picked) ? _picked : null;
        }

        internal static string PickedStation => Picked() == null ? null : StationOf(_picked);

        /// <summary>The camera arrives at a station: its buttons stand there, without a click on the sign.</summary>
        internal static void Arrive(JawaReviewLabel label) => _picked = label != null && label.Buttons != null ? label : null;

        /// <summary>A left click on a sign that has buttons, read before the game reads a click on the map. Any other click on the map
        /// takes the buttons away and goes on to the game.</summary>
        internal static void OnInput()
        {
            Event e = Event.current;
            if (!Hooked || e.type != EventType.MouseDown || e.button != 0) return;
            if (Find.DesignatorManager.SelectedDesignator != null || Find.Targeter.IsTargeting || DebugTools.curTool != null) return;
            if (!WorldRendererUtility.DrawingMap || !JawaBenchReviewLabelDrawer.Visible) return;
            if (Find.WindowStack.GetWindowAt(UI.MousePosUIInvertedUseEventIfCan) != null) return;
            JawaReviewLabel hit = JawaBenchReviewLabelDrawer.SignAt(e.mousePosition);
            if (hit == null || !Here(hit))
            {
                _picked = null;
                return;
            }
            _picked = hit;
            Find.Selector.ClearSelection();
            e.Use();
        }

        private static List<Command_Action> Commands(JawaReviewLabel label)
        {
            if (label.Commands != null) return label.Commands;
            return label.Commands = label.Buttons.Select((b, i) =>
            {
                bool putsBack = b.Resets || b.Label.StartsWith("Reset", StringComparison.Ordinal);      // a reset made of steps has no ground of its own
                return new Command_Action
                {
                    defaultLabel = b.Label,
                    defaultDesc = (putsBack ? "Puts this station back as it stood when the map was loaded." : "Starts what this station shows.") + "\n\n" + label.Text,
                    icon = ContentFinder<Texture2D>.Get(putsBack ? "UI/Widgets/RotLeft" : "UI/TimeControls/TimeSpeedButton_Normal", false) ?? BaseContent.WhiteTex,
                    Order = i,
                    groupable = false,
                    action = () => Say(label, b, Press(label, b, out string back), back)
                };
            }).ToList();
        }

        private static void Say(JawaReviewLabel label, Core.Button button, string why, string back)
        {
            string name = StationOf(label).Substring(StationOf(label).IndexOf(':') + 1);
            if (why != null) Messages.Message(name + ", " + button.Label + ": " + why, MessageTypeDefOf.RejectInput, false);
            else if (button.Resets) Messages.Message(name + ": the station is back as it stood at the load" + (string.IsNullOrEmpty(back) ? "." : ", but not: " + back + "."), MessageTypeDefOf.NeutralEvent, false);
        }

        // ------------------------------------------------------------------------------------------------ the hooks

        private static void Install()
        {
            if (_attempted) return;
            _attempted = true;
            try
            {
                var h = new Harmony("mandrake.jawabench.stationbuttons");
                MethodInfo ui = AccessTools.Method(typeof(MapGizmoUtility), nameof(MapGizmoUtility.MapUIOnGUI)),
                    grid = AccessTools.Method(typeof(GizmoGridDrawer), nameof(GizmoGridDrawer.DrawGizmoGridFor)),
                    cell = AccessTools.Method(typeof(UI), nameof(UI.MouseCell)),
                    mouse = AccessTools.PropertyGetter(typeof(UI), nameof(UI.MousePositionOnUI));
                if (ui == null || grid == null || cell == null || mouse == null) { HookError = "a method of the game that the buttons need is gone"; return; }
                const BindingFlags F = BindingFlags.Static | BindingFlags.NonPublic;
                h.Patch(ui, postfix: new HarmonyMethod(typeof(JawaBenchStationButtons).GetMethod("CommandsPostfix", F)));
                h.Patch(grid, prefix: new HarmonyMethod(typeof(JawaBenchStationButtons).GetMethod("ObjectPrefix", F)));
                h.Patch(cell, prefix: new HarmonyMethod(typeof(JawaBenchStationButtons).GetMethod("MouseCellPrefix", F)));
                h.Patch(mouse, prefix: new HarmonyMethod(typeof(JawaBenchStationButtons).GetMethod("MousePlacePrefix", F)));
                Hooked = true;
            }
            catch (Exception e) { HookError = e.GetType().Name + ": " + e.Message; }
        }

        /// <summary>The commands of the picked station, drawn as the game draws those of a selected thing. Nothing is selected then, so the
        /// place is free; they begin where they would stand beside an open inspect pane, off the readout in the corner.</summary>
        private static void CommandsPostfix()
        {
            try
            {
                if (_picked == null || !Hooked || Find.ScreenshotModeHandler.Active || Find.Selector.NumSelected > 0 || !WorldRendererUtility.DrawingMap) return;
                var tab = Find.MainTabsRoot.OpenTab;
                if (tab != null && tab != MainButtonDefOf.Inspect) return;
                JawaReviewLabel label = Picked();
                if (label != null) GizmoGridDrawer.DrawGizmoGrid(Commands(label), 14f + InspectPaneUtility.PaneWidthFor(null), out _);
            }
            catch (Exception e) { Off("commands", e); }
        }

        /// <summary>The named object of a station is selected: its station's commands stand beside its own.</summary>
        private static void ObjectPrefix(ref IEnumerable<object> selectedObjects)
        {
            try
            {
                if (!Hooked || !WorldRendererUtility.DrawingMap) return;
                Thing one = Find.Selector.SingleSelectedThing;
                if (one == null || !one.Spawned) return;
                JawaReviewLabel label = null;
                foreach (JawaReviewLabel l in JawaBenchReviewLabelDrawer.Labels)
                    if (l.ObjectAt != null && Here(l) && one.OccupiedRect().Contains(l.ObjectAt.Value)) { label = l; break; }
                if (label == null) return;
                Shown.Clear();
                Shown.AddRange(selectedObjects);
                Shown.AddRange(Commands(label));
                selectedObjects = Shown;
            }
            catch (Exception e) { Off("named object", e); }
        }

        private static bool MouseCellPrefix(ref IntVec3 __result)
        {
            try
            {
                if (_cell == null) return true;
                __result = _cell.Value;
                return false;
            }
            catch (Exception e) { Off("mouse cell", e); return true; }
        }

        private static bool MousePlacePrefix(ref Vector2 __result)
        {
            try
            {
                if (_cell == null) return true;
                Vector2 p = _cell.Value.ToVector3Shifted().MapToUIPosition();
                __result = new Vector2(p.x, UI.screenHeight - p.y);
                return false;
            }
            catch (Exception e) { Off("mouse place", e); return true; }
        }

        /// <summary>A fault of our own, in a hook that runs every frame: the buttons go and say why, the signs stay.</summary>
        private static void Off(string where, Exception e)
        {
            Hooked = false;
            _cell = null;
            _picked = null;
            HookError = "buttons switched off (" + where + "): " + e.GetType().Name + ": " + e.Message;
        }
    }
}
