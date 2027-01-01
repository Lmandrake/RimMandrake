// JawaBenchStationButtonsCore.cs - the pure half of the buttons of a walk station (JawaBenchStationButtons.cs shows and presses them,
// JawaBenchStationReset.cs puts a station back): how a button is written on a sign's line, which debug action a name means, and
// whose doing a thing is that came on the map after the load. No RimWorld and no Unity here: StationButtonsSelfTest proves it offline.
//
// The user, 2027-01-01, on a walk: "please include the objects I can click on to "start dust devil / reset this station" like you did
// with ignition, rather than debug actions alone. Search the menu sucks."
//
// The buttons of a sign are field 9 of its add-op line, after the format, so the sign file of a save keeps them:
//     [@x,z;]label~step~step;label~step        (@x,z: the cell of the named object that shows the buttons too, beside the sign)
//     step:  action:CATEGORY/NAME[@x,z]   press:LABEL@x,z (a button of the thing that stands on that cell)   setting:TYPE.FIELD=VALUE
//            reset:x1,z1,x2,z2
// Inside a label, a name or a value the characters % ; ~ | @ = and a line break stand as %XX (walk.py buttons_field writes them).

using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchStationButtonsCore
    {
        internal enum Kind { Action, Press, Setting, Reset }

        internal sealed class Step
        {
            public Kind Kind;
            public string Name;             // action: CATEGORY/NAME; press: the label of the button; setting: TYPE.FIELD
            public string Value;            // setting: the value to set
            public bool HasCell;
            public int X, Z, X2, Z2;        // action, press: the cell to click (X, Z); reset: the lower left and the upper right cell
        }

        internal sealed class Button
        {
            public string Label;
            public List<Step> Steps = new List<Step>();
            public bool Resets => Steps.Any(s => s.Kind == Kind.Reset);
        }

        private static string Plain(string text)
        {
            var b = new StringBuilder();
            for (int i = 0; i < text.Length; i++)
                if (text[i] == '%' && i + 2 < text.Length && int.TryParse(text.Substring(i + 1, 2), NumberStyles.HexNumber, CultureInfo.InvariantCulture, out int c))
                {
                    b.Append((char)c);
                    i += 2;
                }
                else b.Append(text[i]);
            return b.ToString();
        }

        private static int[] Numbers(string text, int count)
        {
            string[] p = (text ?? "").Split(',');
            if (p.Length != count) return null;
            var n = new int[count];
            for (int i = 0; i < count; i++)
                if (!int.TryParse(p[i], NumberStyles.Integer, CultureInfo.InvariantCulture, out n[i])) return null;
            return n;
        }

        /// <summary>The name of a station, from its sign: 'S10' for a walk's sign (its title as the posts read it), else the cell of the sign.</summary>
        internal static string Station(string title, int x, int z) =>
            JawaBenchStationPostsCore.ParseStation(title, out int number, out _) ? "S" + number : x + "," + z;

        /// <summary>The field of a sign line -> its buttons. Returns null on success, else what is wrong: a button that could do nothing is
        /// refused when the sign is placed, never found out by his click.</summary>
        internal static string Parse(string field, out List<Button> buttons, out int[] at)
        {
            buttons = new List<Button>();
            at = null;
            foreach (string raw in (field ?? "").Split(';'))
            {
                if (raw.Trim().Length == 0) continue;
                if (raw.Trim()[0] == '@')
                {
                    at = Numbers(raw.Trim().Substring(1), 2);
                    if (at == null) return "the named object of a station is @x,z, not " + raw.Trim();
                    continue;
                }
                string[] parts = raw.Split('~');
                var b = new Button { Label = Plain(parts[0]).Trim() };
                if (b.Label.Length == 0) return "a button has no label";
                if (parts.Length < 2) return "button '" + b.Label + "' does nothing: it has no step";
                if (buttons.Any(o => o.Label == b.Label)) return "two buttons are called '" + b.Label + "'";
                foreach (string part in parts.Skip(1))
                {
                    string why = ParseStep(part.Trim(), out Step step);
                    if (why != null) return "button '" + b.Label + "': " + why;
                    b.Steps.Add(step);
                }
                buttons.Add(b);
            }
            return null;
        }

        private static string ParseStep(string text, out Step step)
        {
            step = null;
            int colon = text.IndexOf(':');
            string kind = colon < 0 ? text : text.Substring(0, colon), rest = colon < 0 ? "" : text.Substring(colon + 1);
            if (kind == "action" || kind == "press")
            {
                var s = new Step { Kind = kind == "press" ? Kind.Press : Kind.Action };
                int at = rest.LastIndexOf('@');
                if (at >= 0)
                {
                    int[] c = Numbers(rest.Substring(at + 1), 2);
                    if (c == null) return "the place of " + (kind == "press" ? "a press" : "an action") + " must be x,z, not " + rest.Substring(at + 1);
                    s.HasCell = true;
                    s.X = c[0];
                    s.Z = c[1];
                    rest = rest.Substring(0, at);
                }
                s.Name = Plain(rest).Trim();
                if (s.Kind == Kind.Press)
                {
                    if (s.Name.Length == 0 || !s.HasCell) return "a press is LABEL@x,z (the words on the button, the cell of the thing that has it), not '" + text + "'";
                    step = s;
                    return null;
                }
                int slash = s.Name.IndexOf('/');
                if (slash <= 0 || slash == s.Name.Length - 1) return "an action is CATEGORY/NAME, not '" + s.Name + "'";
                step = s;
                return null;
            }
            if (kind == "setting")
            {
                int eq = rest.IndexOf('=');
                string name = eq < 0 ? "" : Plain(rest.Substring(0, eq)).Trim();
                if (eq < 0 || name.LastIndexOf('.') <= 0 || name.EndsWith(".")) return "a setting is TYPE.FIELD=VALUE, not '" + rest + "'";
                step = new Step { Kind = Kind.Setting, Name = name, Value = Plain(rest.Substring(eq + 1)) };
                return null;
            }
            if (kind == "reset")
            {
                int[] n = Numbers(rest, 4);
                if (n == null || n[2] < n[0] || n[3] < n[1]) return "a reset needs x1,z1,x2,z2 (lower left and upper right cell), not '" + rest + "'";
                step = new Step { Kind = Kind.Reset, X = n[0], Z = n[1], X2 = n[2], Z2 = n[3], HasCell = true };
                return null;
            }
            return "'" + kind + "' is no step (action, press, setting, reset)";
        }

        /// <summary>The action that a plan means by CATEGORY/NAME, among the names of the loaded mods: the same name, else the one action whose
        /// name begins with it (a plan writes "Wind: start a short haboob", the menu adds what it does in brackets). -1 with the cause
        /// when none or several fit: a button never does a thing that somebody guessed.</summary>
        internal static int Match(IList<string> names, string asked, out string why)
        {
            why = null;
            int same = -1, count = 0, begins = -1;
            for (int i = 0; i < names.Count; i++)
            {
                if (string.Equals(names[i], asked, StringComparison.OrdinalIgnoreCase)) { same = i; break; }
                if (names[i].StartsWith(asked, StringComparison.OrdinalIgnoreCase)) { begins = i; count++; }
            }
            if (same >= 0) return same;
            if (count == 1) return begins;
            why = count == 0 ? "no loaded mod has the debug action '" + asked + "'" : count + " debug actions begin with '" + asked + "': write the whole name";
            return -1;
        }

        /// <summary>A press of a station's button: which station, and the game tick.</summary>
        internal struct Press { public string Station; public int Tick; }

        /// <summary>Did this station bring what appeared on the map at this tick? It did when the last button pressed before it was the
        /// station's own. What came before any press, or after a press at another station, is not its doing.</summary>
        internal static bool Brought(IList<Press> presses, string station, int tick)
        {
            string last = null;
            foreach (Press p in presses)
                if (p.Tick <= tick) last = p.Station;
            return last != null && last == station;
        }
    }
}
