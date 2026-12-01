// T_SHOCK_SWITCH_OFFLINE (GimmeSomeSlack 0.3.0, bars shock_switch_plain and shock_reach_setting): the plain "Live wires can
// shock" switch on the PRODUCTION ShockRule (../Aerial/ShockRule.cs), then the source binding that every game half and the
// settings file feed it. The range read: the switch (on, off) x every reach value a file can hold (None, Only downed lines,
// All) x every line kind (floor end, fallen span, FlowWorks deck cord), for the reach in force, for a load and for a flip of
// the switch off and on. Left out: the shock itself (knock-out, weak heart, knockback) is Verse-bound; sc_shock_reach reads it
// live. Item RIMMANDRAKE_BUILD_SLACK_SHOCK_SWITCH_TWO_BARS_LEFT.
using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using RimMandrake.GimmeSomeSlack.Aerial;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class ShockSwitchChecks
    {
        private static void Check(bool ok, string msg) => Program.Check(ok, "shockswitch: " + msg);

        private static readonly ShockReach[] Reaches = (ShockReach[])Enum.GetValues(typeof(ShockReach));
        private static readonly LineKind[] Kinds = (LineKind[])Enum.GetValues(typeof(LineKind));

        public static void Run()
        {
            // 1. the reach in force: the switch off answers no shock for every kind and every reach; on, the chosen reach
            int cases = 0, wrong = 0;
            foreach (ShockReach reach in Reaches)
                foreach (LineKind kind in Kinds)
                {
                    cases += 2;
                    if (ShockRule.Takes(ShockRule.Now(false, reach), kind, true, true, false, false, false)) wrong++;
                    bool want = kind == LineKind.FloorEnd ? reach == ShockReach.All : reach != ShockReach.None;
                    if (ShockRule.Takes(ShockRule.Now(true, reach), kind, true, true, false, false, false) != want) wrong++;
                }
            Check(wrong == 0, $"switch x reach x kind: {cases} cases read, {wrong} wrong (worst allowed 0): off shocks nobody, on keeps the reach");

            // 2. a settings file loaded: a 0.2.0 file that chose None has no switch key, so the switch reads its default (on)
            var loads = new List<(bool on, ShockReach saved, bool wantOn, ShockReach wantReach, string what)>
            {
                (true, ShockReach.None, false, ShockReach.All, "a saved None (0.2.0) loads as switch off, reach All"),
                (false, ShockReach.None, false, ShockReach.All, "a saved None with the switch off loads as switch off, reach All"),
                (true, ShockReach.OnlyDownedLines, true, ShockReach.OnlyDownedLines, "a saved Only downed lines loads as switch on, that reach"),
                (true, ShockReach.All, true, ShockReach.All, "a saved All loads as switch on, reach All"),
                (false, ShockReach.OnlyDownedLines, false, ShockReach.OnlyDownedLines, "a switch saved off keeps its reach (Only downed lines)"),
                (false, ShockReach.All, false, ShockReach.All, "a switch saved off keeps its reach (All)"),
            };
            foreach (var l in loads)
            {
                (bool on, ShockReach r) = ShockRule.Loaded(l.on, l.saved);
                Check(on == l.wantOn && r == l.wantReach, $"{l.what} (got {(on ? "on" : "off")}, {r})");
            }
            (bool fOn, ShockReach fReach) = ShockRule.Loaded(true, ShockReach.All);
            Check(fOn && fReach == ShockReach.All, "fresh settings (defaults on, All) load as switch on, reach All");

            // 3. off and on again: the chosen reach holds, through a save and load while off
            foreach (ShockReach chosen in ShockRule.Choices)
            {
                (bool on1, ShockReach r1) = ShockRule.Loaded(false, chosen);       // switched off, saved, loaded
                bool held = !on1 && r1 == chosen;
                foreach (LineKind kind in Kinds)
                    held &= ShockRule.Takes(ShockRule.Now(true, r1), kind, true, true, false, false, false) ==
                            ShockRule.Takes(chosen, kind, true, true, false, false, false);
                Check(held, $"reach {chosen}: switched off, saved, loaded and on again, every kind bites as before");
            }
            Check(ShockRule.Choices.Length == 2 && Array.IndexOf(ShockRule.Choices, ShockReach.None) < 0 &&
                  Array.IndexOf(ShockRule.Choices, ShockReach.All) >= 0 && Array.IndexOf(ShockRule.Choices, ShockReach.OnlyDownedLines) >= 0,
                  "the reach offered is Only downed lines or All; None is the switch");

            SourceBinding();
        }

        /// <summary>The settings file and every game half feed ShockRule the switch with the reach. A planted copy that drops
        /// either goes red (PlantedIsCaught).</summary>
        private static void SourceBinding()
        {
            string dir = SwitchFlipChecks.AerialSourceDir();
            Check(dir != null, "the production Aerial source folder is found");
            if (dir == null) return;
            string settings = File.ReadAllText(Path.Combine(dir, "AerialSettings.cs"));
            foreach (string why in SettingsFaults(settings)) Check(false, "AerialSettings: " + why);
            Check(SettingsFaults(settings).Length == 0, "AerialSettings: the switch is saved, loaded with the None migration, reset, drawn, and above the reach");
            string graph = Path.Combine(Path.GetDirectoryName(dir), "RM_MapComponent_CordGraph.cs");
            var halves = new[] { Path.Combine(dir, "FloorEndShock.cs"), Path.Combine(dir, "RM_FallenWireShock.cs"),
                                 Path.Combine(dir, "RM_LiveWirePathCost.cs"), graph };
            foreach (string p in halves)
            {
                string src = File.Exists(p) ? File.ReadAllText(p) : "";
                string[] f = HalfFaults(src);
                Check(src.Length > 0 && f.Length == 0, $"{Path.GetFileName(p)} reads the reach only through ShockRule.Now(shockOn, shockReach)" +
                      (f.Length > 0 ? ": " + string.Join("; ", f) : ""));
            }
            PlantedIsCaught(settings, File.ReadAllText(halves[0]));
        }

        private static readonly Regex Bare = new Regex(@"AerialSettings\.shockReach\b");
        private static readonly Regex Wrapped = new Regex(@"ShockRule\.Now\(\s*(?:Aerial\.)?AerialSettings\.shockOn\s*,\s*(?:Aerial\.)?AerialSettings\.shockReach\s*\)");

        /// <summary>A game half that reads shockReach anywhere but inside ShockRule.Now(shockOn, shockReach) ignores the switch.</summary>
        internal static string[] HalfFaults(string src)
        {
            var f = new List<string>();
            string code = Regex.Replace(src, @"//[^\n]*", "");
            int bare = Bare.Matches(code).Count, wrapped = Wrapped.Matches(code).Count;
            if (bare == 0) f.Add("reads no shock setting");
            else if (bare != wrapped) f.Add($"{bare - wrapped} read(s) of shockReach outside ShockRule.Now(shockOn, shockReach)");
            return f.ToArray();
        }

        internal static string[] SettingsFaults(string s)
        {
            var f = new List<string>();
            if (!s.Contains("public static bool shockOn = true;")) f.Add("no 'public static bool shockOn = true;'");
            if (!s.Contains(@"Scribe_Values.Look(ref shockOn, ""shockOn"", true);")) f.Add("shockOn is not saved, default on");
            if (!Regex.IsMatch(s, @"Scribe\.mode == LoadSaveMode\.LoadingVars\)\s*\(shockOn, shockReach\) = ShockRule\.Loaded\(shockOn, shockReach\);"))
                f.Add("a load does not pass (shockOn, shockReach) through ShockRule.Loaded (a saved None would load as a reach)");
            if (!Regex.IsMatch(s, @"shockReach = ShockReach\.All;\s*shockOn = true;\s*SyncDerived\(\);")) f.Add("reset does not put the switch back on");
            if (!s.Contains("fallenWireShock = ShockRule.Now(shockOn, shockReach) != ShockReach.None;")) f.Add("the fallenWireShock mirror ignores the switch");
            if (!s.Contains(@"CheckboxLabeled(""Live wires can shock"", ref shockOn")) f.Add("the window draws no 'Live wires can shock' switch");
            if (!s.Contains("foreach (ShockReach r in ShockRule.Choices)")) f.Add("the window's reach list is not ShockRule.Choices (None would stay a reach)");
            if (!Regex.IsMatch(s, @"\.Declare\(""shockOn"", ""shockReach""")) f.Add("the reach is not declared under the switch (it does not grey out with it)");
            if (Regex.IsMatch(s, @"\.Independent\([^)]*""shockReach""")) f.Add("the reach is still listed as independent");
            return f.ToArray();
        }

        /// <summary>Watch the binding fail: each planted copy must be refused.</summary>
        private static void PlantedIsCaught(string settings, string floor)
        {
            string noMigrate = Regex.Replace(settings, @"if \(Scribe\.mode == LoadSaveMode\.LoadingVars\)[^\n]*\n", "");
            string dropReach = settings.Replace("ShockRule.Loaded(shockOn, shockReach)", "(shockOn, ShockReach.All)");
            string noReset = Regex.Replace(settings, @"(shockReach = ShockReach\.All;\s*)shockOn = true;", "$1");
            string bareFloor = floor.Replace("ShockRule.Now(AerialSettings.shockOn, AerialSettings.shockReach)", "AerialSettings.shockReach");
            Check(noMigrate != settings && SettingsFaults(noMigrate).Length > 0, "planted: a load with no None migration is refused");
            Check(dropReach != settings && SettingsFaults(dropReach).Length > 0, "planted: a load that drops the reach is refused");
            Check(noReset != settings && SettingsFaults(noReset).Length > 0, "planted: a reset that leaves the switch off is refused");
            Check(bareFloor != floor && HalfFaults(bareFloor).Length > 0, "planted: a floor end that reads the bare reach is refused");
        }
    }
}
