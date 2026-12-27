using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Verse;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>Wire sway (design 2.5), always drawn on the CPU: Auto follows the game's plant-sway preference, CPU ("Always")
    /// sways even with it off, Off never. Numeric values are AerialMath.WireSwayPrefAllows's contract.</summary>
    public enum WireSwayMode { Auto, CPU, Off }

    /// <summary>
    /// Aerial power lines settings (design 2.9). Kept in their own ModSettings (a second Mod class in this
    /// assembly, drawn as a tab of GimmeSomeSlackMod's one settings window, B27) so the floor-cord settings file is untouched.
    /// Static fields so jawa/mod_settings_field and AerialProbe "set:" can read and write them.
    /// Defaults = shipped behaviour.
    /// </summary>
    public class AerialSettings : ModSettings
    {
        /// <summary>Master switch. Off: anchors leave the architect menu and spans are hidden. Placed anchors stay
        /// (they are real buildings in the save) and their links keep carrying power, so a save is never broken.</summary>
        public static bool enabled = true;
        /// <summary>Longest span, cells (design guess 20; a playtest number).</summary>
        public static float maxSpan = 20f;
        /// <summary>Sag as a fraction of span length.</summary>
        public static float sag = 0.06f;
        /// <summary>A newly built anchor links to the nearest anchor in range with a free slot.</summary>
        public static bool autoLink = true;
        /// <summary>GSS 0.4.0 (bars link_is_colonist_job, unlink_is_colonist_job, retract_broken_wires_job, new_switches_plain_default_on):
        /// linking, unlinking and retracting pole wires are timed colonist jobs. Off: they act at once on the current map.</summary>
        public static bool wireWorkIsJob = true;
        /// <summary>Strands per span: 1 to this, seeded per span.</summary>
        public static int maxStrands = 3;
        public static WireSwayMode sway = WireSwayMode.Auto;
        public static float swayStrength = 1f;
        /// <summary>How a pole wire swings (owner 2026-11-16, "too stiff"; SpanMotion.Pose): Gust by default (his pick of
        /// the three at the walk of 2026-11-22: "the Gusts works best for overhead power lines").</summary>
        public static WireSwayLook swayLook = WireSwayLook.Gust;
        /// <summary>An explosion whose radius reaches a span's ground line cuts it.</summary>
        public static bool explosionsCut = true;
        /// <summary>A kinetic blast (Kinetic Arms' push wave) swings the spans it reaches; it never cuts them (owner Q3).</summary>
        public static bool kineticSway = true;
        /// <summary>A gale sometimes snaps an overhead power wire (his words 2026-12-27: "REALLY high winds should actually sometimes
        /// break the power lines"; GaleRule).</summary>
        public static bool galeBreaksWires = true;
        /// <summary>How readily: 1 = ten middling wires lose about one in a long gale (GaleRule.LostOfTenInALongGale).</summary>
        public static float galeBreakStrength = 1f;
        /// <summary>The one-way power tap clamp (owner 2026-10-02: build it now).</summary>
        public static bool tapsEnabled = true;
        /// <summary>Most a tap takes from the victim grid, watts.</summary>
        public static float tapRate = 500f;
        /// <summary>Raise TapEvents.Drained for consequence systems (PowerTheftConsequences: the caught-theft goodwill leak).</summary>
        public static bool tapEvents = true;
        /// <summary>POWER_THEFT_BUILD_SLOW_GOODWILL_LEAK (owner 2026-10-10: "If caught, steady goodwill drain (like living too
        /// close to a settlement)"): a clamp a victim-faction member has seen costs goodwill for every day it keeps draining.</summary>
        public static bool theftGoodwill = true;
        /// <summary>Goodwill lost per in-game day a caught clamp drains. Default 2 confirmed by the owner 2026-10-11 (rulings #7).</summary>
        public static int theftGoodwillPerDay = 2;
        /// <summary>How far (cells, with line of sight) a victim-faction member spots a clamp. Default 12 confirmed by the owner 2026-10-11 (rulings #7).</summary>
        public static float theftSightRange = 12f;
        /// <summary>GS-1: a span with both anchors aboard a launching gravship lands still strung.</summary>
        public static bool keepWiresOnGravship = true;
        /// <summary>GSS 0.3.0 (bar launch_warning_switch_off): the launch confirm dialog names each ground anchor whose wire to
        /// the ship will snap (LaunchWireWarning). Off: the dialog names nothing; the take-off snaps the same wires either way.</summary>
        public static bool warnSnapAtLaunch = true;
        /// <summary>GSS 0.3.0 fast add RIMMANDRAKE_CLEAR_CUT_SPAN_WHEN_NEW_LINKS_REJOIN_ITS_ENDS (bar rejoined_cut_wire_leaves_ground):
        /// a link that joins both ends of a cut span by up spans takes the cut span down, fallen halves and shock included
        /// (CompAerialAnchor.ClearRejoinedCuts). Off: the cut span stays on the ground until it is unlinked or re-strung.</summary>
        public static bool rejoinClearsCut = true;
        /// <summary>How far shock reaches (owner 2026-11-06: "Every sparking end shocks, but settable in settings to those three
        /// options: None, only downed lines, or all."): All = sparking floor-cord ends (FloorEndShock) and downed lines (fallen
        /// spans, FlowWorks' dropped deck cords: RM_FallenWireShock); Only downed lines = the latter. Since 0.3.0 None is the switch
        /// shockOn (below), not a reach the window offers; a 0.2.0 file that saved None loads as the switch off. A shock
        /// knocks out whoever it hits, colonists included, lethal only to a weak heart (FALLEN_WIRE_SHOCK_1). Floor ends do not
        /// read the aerial master switch. The rule is ShockRule.Takes.</summary>
        public static ShockReach shockReach = ShockReach.All;
        /// <summary>GSS 0.3.0 (bar shock_switch_plain): the plain "Live wires can shock" switch, on by default. Off: no live wire
        /// or sparking cord end shocks anyone, and the reach above is kept, so on again it holds. The reach in force is
        /// ShockRule.Now(shockOn, shockReach). A 0.2.0 file that chose None loads as this switch off, reach All (ShockRule.Loaded).</summary>
        public static bool shockOn = true;
        /// <summary>GSS 0.4.0 (bars shock_floor_laid_like_floor, shock_floor_zaps_crossers, new_switches_plain_default_on):
        /// plain on/off switch for shock floors. Off: leaves the build menu and existing shock floor acts as dead conduit.</summary>
        public static bool shockFloorsEnabled = true;
        /// <summary>GSS 0.4.0 (bars live_wire_electrifies_liquid, electrified_liquid_shown_and_cut, new_switches_plain_default_on):
        /// plain on/off switch for electrified liquid. Off: no remote zap and no liquid crackle on the current map.</summary>
        public static bool electrifiedLiquidEnabled = true;
        /// <summary>DERIVED, not a setting: ShockRule.Now(shockOn, shockReach) != None, refreshed by <see cref="SyncDerived"/> (load, reset, the window,
        /// every contact rebuild). Kept so readers of the old on/off name (FlowWorks lines_proof.py) read the truth; a write to
        /// it is overwritten at the next sync. Not saved, not drawn, not in the shipped-defaults table.</summary>
        public static bool fallenWireShock = true;

        /// <summary>Refresh the derived <see cref="fallenWireShock"/> from <see cref="shockReach"/>.</summary>
        public static void SyncDerived() { fallenWireShock = ShockRule.Now(shockOn, shockReach) != ShockReach.None; }
        /// <summary>FALLEN_WIRE_SHOCK_1 (X-7): a live end lying in spilled fuel can light it.</summary>
        public static bool fallenWireIgnites = true;
        /// <summary>Cells a shock throws a pawn back, 0-3. PROVISIONAL.</summary>
        public static int fallenWireKnockback = 2;
        /// <summary>WIRE_DOWN_ALERT_1: an Alert lists anchors with a cut or fallen wire, click to jump to it.</summary>
        public static bool wireDownAlert = true;
        /// <summary>GOS GS-5: when a pole changes owner, wires to the other owner's poles are coiled (a captured pole never fuses two grids).</summary>
        public static bool cutWiresOnOwnerChange = true;
        /// <summary>Design 2.5: each strand dips into a small drip loop below its insulator. Default OFF
        /// (AerialMath.DripLoopsDefault, his sitting of 2026-11-08).</summary>
        public static bool dripLoops = AerialMath.DripLoopsDefault;
        public const double DripDepth = 0.12, DripReach = 0.45;

        public override void ExposeData()
        {
            base.ExposeData();
            RimMandrake.Shared.PatchApplier.BeforeExpose(GetType());   // a feature forced off by a failed patch is never SAVED as off
            Scribe_Values.Look(ref enabled, "enabled", true);
            Scribe_Values.Look(ref maxSpan, "maxSpan", 20f);
            Scribe_Values.Look(ref sag, "sag", 0.06f);
            Scribe_Values.Look(ref autoLink, "autoLink", true);
            Scribe_Values.Look(ref wireWorkIsJob, "wireWorkIsJob", true);
            Scribe_Values.Look(ref maxStrands, "maxStrands", 3);
            Scribe_Values.Look(ref sway, "sway", WireSwayMode.Auto);
            Scribe_Values.Look(ref swayStrength, "swayStrength", 1f);
            Scribe_Values.Look(ref swayLook, "swayLook", WireSwayLook.Gust);
            Scribe_Values.Look(ref explosionsCut, "explosionsCut", true);
            Scribe_Values.Look(ref kineticSway, "kineticSway", true);
            Scribe_Values.Look(ref galeBreaksWires, "galeBreaksWires", true);
            Scribe_Values.Look(ref galeBreakStrength, "galeBreakStrength", 1f);
            Scribe_Values.Look(ref tapsEnabled, "tapsEnabled", true);
            Scribe_Values.Look(ref tapRate, "tapRate", 500f);
            Scribe_Values.Look(ref tapEvents, "tapEvents", true);
            Scribe_Values.Look(ref theftGoodwill, "theftGoodwill", true);
            Scribe_Values.Look(ref theftGoodwillPerDay, "theftGoodwillPerDay", 2);
            Scribe_Values.Look(ref theftSightRange, "theftSightRange", 12f);
            Scribe_Values.Look(ref keepWiresOnGravship, "keepWiresOnGravship", true);
            Scribe_Values.Look(ref warnSnapAtLaunch, "warnSnapAtLaunch", true);
            Scribe_Values.Look(ref rejoinClearsCut, "rejoinClearsCut", true);
            Scribe_Values.Look(ref shockReach, "shockReach", ShockReach.All);
            Scribe_Values.Look(ref shockOn, "shockOn", true);
            Scribe_Values.Look(ref shockFloorsEnabled, "shockFloorsEnabled", true);
            Scribe_Values.Look(ref electrifiedLiquidEnabled, "electrifiedLiquidEnabled", true);
            if (Scribe.mode == LoadSaveMode.LoadingVars) (shockOn, shockReach) = ShockRule.Loaded(shockOn, shockReach);
            Scribe_Values.Look(ref fallenWireIgnites, "fallenWireIgnites", true);
            Scribe_Values.Look(ref fallenWireKnockback, "fallenWireKnockback", 2);
            Scribe_Values.Look(ref wireDownAlert, "wireDownAlert", true);
            Scribe_Values.Look(ref cutWiresOnOwnerChange, "cutWiresOnOwnerChange", true);
            Scribe_Values.Look(ref dripLoops, "dripLoops", AerialMath.DripLoopsDefault);
            RimMandrake.Shared.PatchApplier.AfterExpose(GetType());
            SyncDerived();
        }

        public static void ResetToDefaults()
        {
            enabled = true;
            maxSpan = 20f;
            sag = 0.06f;
            autoLink = true;
            rejoinClearsCut = true;
            maxStrands = 3;
            wireWorkIsJob = true;
            sway = WireSwayMode.Auto;
            swayStrength = 1f;
            swayLook = WireSwayLook.Gust;
            explosionsCut = true;
            kineticSway = true;
            galeBreaksWires = true;
            galeBreakStrength = 1f;
            tapsEnabled = true;
            tapRate = 500f;
            tapEvents = true;
            theftGoodwill = true;
            theftGoodwillPerDay = 2;
            theftSightRange = 12f;
            keepWiresOnGravship = true;
            warnSnapAtLaunch = true;
            shockReach = ShockReach.All;
            shockOn = true;
            SyncDerived();
            shockFloorsEnabled = true;
            electrifiedLiquidEnabled = true;
            fallenWireIgnites = true;
            fallenWireKnockback = 2;
            wireDownAlert = true;
            cutWiresOnOwnerChange = true;
            dripLoops = AerialMath.DripLoopsDefault;
        }

        public static float Range => Mathf.Clamp(maxSpan, 4f, 40f);

        /// <summary>Make a change take effect: drop cached span meshes, redraw the ground layer.</summary>
        public static void Apply()
        {
            if (Current.ProgramState != ProgramState.Playing || Find.Maps == null) return;
            foreach (Map map in Find.Maps)
            {
                RM_MapComponent_Aerial c = map.GetComponent<RM_MapComponent_Aerial>();
                if (c == null) continue;
                c.Notify_SettingsChanged();
            }
        }

        public void DoWindowContents(Rect inRect)
        {
            // Scrolls; maxOneColumn is load-bearing: without it overflow wraps into a hidden second column.
            Rect view = new Rect(0f, 0f, inRect.width - 16f, Mathf.Max(viewHeight, inRect.height));
            Widgets.BeginScrollView(inRect, ref scrollPos, view);
            Listing_Standard list = new Listing_Standard { ColumnWidth = view.width, maxOneColumn = true };
            list.Begin(view);
            searchQuery = RimMandrake.Shared.SettingsKitDrawer.SearchBox(list, searchQuery);
            RimMandrake.Shared.SettingsKitMastersDrawer.ResetAllButton(list, "Gimme Some Slack (both tabs)", GimmeSomeSlackSettings.ResetEverything);

            if (Group(list, "Overhead power lines", RimMandrake.Shared.SettingScope.Now, new[] { "enabled", "maxSpan", "sag", "wireWorkIsJob", "autoLink", "rejoinClearsCut", "maxStrands", "dripLoops", "keepWiresOnGravship", "warnSnapAtLaunch" }))
            {
            list.CheckboxLabeled("Aerial power lines (master switch)", ref enabled,
                "Masts, lamp masts and wall brackets carry power over open ground on sagging overhead wires. Off: they leave the " +
                "architect menu and wires are hidden. Anchors already built stay and keep carrying power, so no save breaks. " +
                "This switch covers power lines only: pipe poles have their own switch in the Mod Settings of the mod that adds them.");
            list.Label("Longest span: " + maxSpan.ToString("0") + " cells");
            maxSpan = Mathf.Round(list.Slider(maxSpan, 8f, 40f));
            using (Dependent(list, "sag", "autoLink", "wireWorkIsJob"))
            {
            list.Label("Sag: " + (sag * 100f).ToString("0") + "% of the span length");
            sag = list.Slider(sag, 0f, 0.15f);
            list.CheckboxLabeled("Link new anchors automatically to the nearest one in range", ref autoLink);
            list.CheckboxLabeled("Wire work is a colonist job", ref wireWorkIsJob,
                "Linking, unlinking and retracting pole wires take a constructor and time. A planned wire draws faintly and carries no " +
                "power until strung; an unlink keeps power until taken down. Off: link, unlink and retract act at once. Applies now.");
            }
            list.CheckboxLabeled("Linking around a cut wire clears its fallen halves", ref rejoinClearsCut,
                "When new links join both ends of a cut wire again by wires that are up (a pole built between them and linked to " +
                "both), the cut wire is taken down as an unlink takes it: its fallen halves, their sparks and their shock go. Off: " +
                "the cut wire stays on the ground until you unlink it or re-string it. Applies to the next link.");
            list.Label("Wires per span: one per insulator, at most " + maxStrands);
            maxStrands = Mathf.RoundToInt(list.Slider(maxStrands, 1f, 3f));
            using (Dependent(list, "dripLoops"))
            {
            list.CheckboxLabeled("Drip loops at the insulators", ref dripLoops,
                "Each wire dips into a small loop just below its insulator before running across the span, the way linemen leave " +
                "slack at a pole. Off: the wire runs straight off the insulator. Applies now.");
            }
            list.CheckboxLabeled("Wires strung between two anchors on a gravship stay up through the flight", ref keepWiresOnGravship,
                "On: a wire with both anchors aboard lands still strung and still carrying power. Off: every wire between two anchors on the " +
                "ship is taken down and coiled at launch. Either way, a wire from the ship to an anchor left on the ground snaps at launch, with a message.");
            list.CheckboxLabeled("Warn before wires snap at launch", ref warnSnapAtLaunch,
                "On: the launch confirmation names each anchor left on the ground whose wire to the ship will snap, with its map cell, so " +
                "you can unlink it first. Off: the confirmation names none. The wires snap at launch either way.");
                list.GapLine();
            }

            if (Group(list, "Wire sway", RimMandrake.Shared.SettingScope.Now, new[] { "sway", "swayStrength", "swayLook" }))
            {
            using (Dependent(list, "sway", "swayStrength", "swayLook"))
            {
            list.Label("Wire sway in the wind");
            foreach (WireSwayMode m in Enum.GetValues(typeof(WireSwayMode)))
                if (list.RadioButton(m == WireSwayMode.Auto ? "Auto (follows the game's plant sway option)" : m == WireSwayMode.CPU ? "Always (even with plant sway off)" : "Off", sway == m))
                    sway = m;
            list.Label("Sway strength: " + swayStrength.ToString("0.0") + "x");
            swayStrength = list.Slider(swayStrength, 0f, 2f);
            list.Label("How the wires swing");
            foreach (WireSwayLook k in Enum.GetValues(typeof(WireSwayLook)))
                if (list.RadioButton(k == WireSwayLook.Pendulum ? "   Pendulum (each wire swings out and back whole)" :
                                     k == WireSwayLook.Rope ? "   Rope (each wire flexes and wanders as it swings)" :
                                     "   Gust (default: gusts run along the line from pole to pole)", swayLook == k))
                    swayLook = k;
            }
                list.GapLine();
            }

            if (Group(list, "Damage, shock and alerts", RimMandrake.Shared.SettingScope.Now, new[] { "explosionsCut", "kineticSway", "galeBreaksWires", "galeBreakStrength", "shockOn", "shockReach", "fallenWireKnockback", "shockFloorsEnabled", "electrifiedLiquidEnabled", "fallenWireIgnites", "wireDownAlert", "cutWiresOnOwnerChange" }))
            {
            list.CheckboxLabeled("Explosions cut wires (the halves hang and spark)", ref explosionsCut);
            list.CheckboxLabeled("Kinetic blasts (Kinetic Arms push waves) swing wires instead of cutting them", ref kineticSway,
                "A push wave never cuts a wire. Off: the wires ignore it.");
            using (Dependent(list, "galeBreaksWires", "galeBreakStrength"))
            {
            list.CheckboxLabeled("A gale can snap a power line", ref galeBreaksWires,
                "In the strongest winds a wire now and then whips itself to pieces. It strains and spits sparks for some seconds, then " +
                "snaps, and its ends come down. Long tight wires that stand across the wind go first; a wire behind a hill or a wall " +
                "is safer. Mend it like any cut wire. Pipes on poles never break this way. Off: no wind breaks a wire. Applies now.");
            using (Dependent(list, "galeBreakStrength"))
            {
            list.Label("How often: " + galeBreakStrength.ToString("0.0") + "x (at 1.0x, about one wire in ten in a long gale)");
            galeBreakStrength = Mathf.Round(list.Slider(galeBreakStrength, 0f, 5f) * 10f) / 10f;
            }
            }
            // the plain switch, then the reach under it (0.3.0: the owner's three values of 2026-11-06, None moved to the switch);
            // read with the overhead-lines master off: floor ends still bite
            list.CheckboxLabeled("Live wires can shock", ref shockOn,
                "Anyone, colonists included, who crosses a live line is thrown back and knocked out for a couple of hours. Only a " +
                "weak heart (artery blockage, a heart attack, or a damaged heart) is killed. A dead line is harmless, and so is the " +
                "colonist rebuilding that very conduit or re-stringing that very wire. Off: no live wire or sparking cord end shocks " +
                "anyone, and the reach below is kept for when you switch it on again. Applies now.");
            using (Dependent(list, "shockReach", "fallenWireKnockback", "shockFloorsEnabled", "electrifiedLiquidEnabled"))
            {
            list.Label("   How far shock reaches:");
            foreach (ShockReach r in ShockRule.Choices)
                if (list.RadioButton(r == ShockReach.All ? "All: sparking cord ends on the floor, and downed lines"
                                     : "Only downed lines: fallen overhead wires, and a Flow Works deck cord a collapse dropped", shockReach == r, 12f))
                    shockReach = r;
            list.Label("Shock throws the victim back: " + fallenWireKnockback + " cell(s)");
            fallenWireKnockback = Mathf.RoundToInt(list.Slider(fallenWireKnockback, 0f, 3f));
            list.CheckboxLabeled("Shock floors", ref shockFloorsEnabled,
                "Allows laying crude mats of frayed cable ends that carry power and zap crossers while live. Off: shock floors leave " +
                "the build menu and existing shock floors act as dead conduit. Applies now.");
            list.CheckboxLabeled("Live wires electrify liquid", ref electrifiedLiquidEnabled,
                "A live wire end lying in conductive liquid makes connected liquid cells live out to its conductivity reach, crackling " +
                "until power is cut. Off: no remote zap and no crackle. Applies now.");
            }
            SyncDerived();
            using (Dependent(list, "fallenWireIgnites", "wireDownAlert", "cutWiresOnOwnerChange"))
            {
            list.CheckboxLabeled("Live fallen wires light spilled fuel", ref fallenWireIgnites,
                "A live end lying in spilled chemfuel, or in a burnable Flow Works liquid when that mod is loaded, can set it alight. " +
                "Applies now.");
            list.CheckboxLabeled("Alert when a wire is cut or lying on the ground", ref wireDownAlert,
                "An alert lists each anchor with a cut or fallen wire; clicking it jumps to the anchor, where Re-string cut wires lives. " +
                "Applies now.");
            list.CheckboxLabeled("Claiming a pole cuts wires to the other owner", ref cutWiresOnOwnerChange,
                "When a pole changes hands, its wires to poles of a different owner are coiled, so capturing one enemy pole never fuses your grid with theirs. " +
                "Power-tap clamps are the one way to draw from another grid. Applies now.");
            }
                list.GapLine();
            }

            if (Group(list, "Power-tap clamps", RimMandrake.Shared.SettingScope.Now, new[] { "tapsEnabled", "tapRate", "tapEvents", "theftGoodwill", "theftGoodwillPerDay", "theftSightRange" }))
            {
            using (Dependent(list, "tapsEnabled", "tapRate", "tapEvents", "theftGoodwill", "theftGoodwillPerDay", "theftSightRange"))
            {
            list.CheckboxLabeled("Allow power-tap clamps on other factions' grids", ref tapsEnabled,
                "A clamp bitten onto someone else's conduit quietly drains their grid into yours, one way: the grids never merge.");
            using (Dependent(list, "tapRate", "tapEvents", "theftGoodwill", "theftGoodwillPerDay", "theftSightRange"))
            {
            list.Label("Tap rate: " + tapRate.ToString("0") + " W");
            tapRate = Mathf.Round(list.Slider(tapRate, 50f, 2000f) / 50f) * 50f;
            list.CheckboxLabeled("Taps have consequences", ref tapEvents,
                "Off: a clamp is never noticed and costs nothing. On: the consequences below apply. Applies now.");
            using (Dependent(list, "theftGoodwill", "theftGoodwillPerDay", "theftSightRange"))
            {
            list.CheckboxLabeled("Caught theft drains goodwill", ref theftGoodwill,
                "Once one of the victims sees a clamp, that faction's goodwill falls steadily for every day the clamp keeps draining, " +
                "like living too close to their settlement. Removing the clamp stops the drain. Applies now.");
            using (Dependent(list, "theftGoodwillPerDay", "theftSightRange"))
            {
            list.Label("Goodwill lost per day of caught theft: " + theftGoodwillPerDay);
            theftGoodwillPerDay = Mathf.RoundToInt(list.Slider(theftGoodwillPerDay, 0f, 10f));
            list.Label("Victims spot a clamp within " + theftSightRange.ToString("0") + " cells (line of sight)");
            theftSightRange = Mathf.Round(list.Slider(theftSightRange, 3f, 30f));
            }
            }
            }
            }
                list.GapLine();
            }

            viewHeight = Mathf.Max(list.CurHeight + 20f, inRect.height);
            list.End();
            Widgets.EndScrollView();
        }

        private static Vector2 scrollPos;
        private static float viewHeight = 1200f;

        /// <summary>SETTINGS_KIT_BUILD_GREY_SWITCHES_AT_LAST: master switches, from each setting's READ SITE (2026-10-14).
        /// "enabled" gates the span draw (sag, drip loops, sway), auto-link, the fallen-wire shock/ignition, the wire-down alert,
        /// the owner-change cut and the clamps, for POWER anchors only: a pipe pole reads FlowWorks' own switch instead
        /// (AerialLineProfiles.KindOn / KindBehaviour; owner by card 2026-10-21, "Their own switch."). Independent (read with the master off): longest span and wires per span (the
        /// anchor's manual link gizmos and strand count), the gravship flight rule, and both blast rules. Sway strength is not
        /// under the sway mode: a kinetic swing reads it with sway off. Clamp chain: tapsEnabled -> tapRate, tapEvents;
        /// tapEvents -> theftGoodwill (TapEvents.Raise -> PowerTheftConsequences.OnDrained) -> per-day loss, sight range.</summary>
        internal static readonly RimMandrake.Shared.SettingDependencies Masters = new RimMandrake.Shared.SettingDependencies()
            .Declare("enabled", "sag", "autoLink", "wireWorkIsJob", "dripLoops", "sway", "swayStrength", "swayLook", "galeBreaksWires", "fallenWireIgnites",
                     "wireDownAlert", "cutWiresOnOwnerChange", "tapsEnabled")
            .Declare("galeBreaksWires", "galeBreakStrength")
            .Declare("tapsEnabled", "tapRate", "tapEvents")
            .Declare("tapEvents", "theftGoodwill")
            .Declare("theftGoodwill", "theftGoodwillPerDay", "theftSightRange")
            .Declare("shockOn", "shockReach", "fallenWireKnockback", "shockFloorsEnabled", "electrifiedLiquidEnabled")
            .Independent("maxSpan", "maxStrands", "rejoinClearsCut", "keepWiresOnGravship", "warnSnapAtLaunch", "explosionsCut", "kineticSway", "shockOn")
            .Name("enabled", "Aerial power lines (master switch)").Name("shockOn", "Live wires can shock")
            .Name("galeBreaksWires", "A gale can snap a power line")
            .Name("tapsEnabled", "Allow power-tap clamps").Name("tapEvents", "Taps have consequences").Name("theftGoodwill", "Caught theft drains goodwill");

        private static object GetField(string n) => typeof(AerialSettings).GetField(n, BindingFlags.Public | BindingFlags.Static)?.GetValue(null);
        private static void SetField(string n, object v) => typeof(AerialSettings).GetField(n, BindingFlags.Public | BindingFlags.Static)?.SetValue(null, v);

        private static IDisposable Dependent(Listing_Standard list, params string[] keys) =>
            RimMandrake.Shared.SettingsKitMastersDrawer.Dependent(list, Masters, GetField, SetField, keys);

        /// <summary>Every overhead-line setting back to its shipped value (the field-initialiser snapshot).</summary>
        public static void ResetAllFields() { ResetFields(new List<string>(shippedDefaults.Keys).ToArray()); }

        // MOD_OPTIONS_RETROFIT_1: shipped value of every public static bool/float/int/string/enum setting, read from the field
        // initialisers. MUST stay the LAST static field initialiser in this class (C# runs them in textual order).
        private static readonly Dictionary<string, object> shippedDefaults = SnapshotDefaults();

        private static Dictionary<string, object> SnapshotDefaults()
        {
            var d = new Dictionary<string, object>();
            foreach (FieldInfo f in typeof(AerialSettings).GetFields(BindingFlags.Public | BindingFlags.Static))
                if (f.Name == nameof(fallenWireShock)) continue;   // derived from shockReach, not a setting
                else if (f.FieldType == typeof(bool) || f.FieldType == typeof(float) || f.FieldType == typeof(int) || f.FieldType == typeof(string) || f.FieldType.IsEnum)
                    d[f.Name] = f.GetValue(null);
            return d;
        }

        public static void ResetFields(string[] names)
        {
            foreach (string n in names)
            {
                FieldInfo f = typeof(AerialSettings).GetField(n, BindingFlags.Public | BindingFlags.Static);
                if (f != null && shippedDefaults.TryGetValue(n, out object v)) f.SetValue(null, v);
            }
        }

        private static string searchQuery = "";
        private static readonly HashSet<string> collapsedSections = new HashSet<string>();

        /// <summary>Section header (click to collapse), a scope tag line, and a per-section reset. Returns whether the controls
        /// should draw. Scope AUDITED per setting against its read site (2026-10-10): every Aerial setting is read live by a tick, placement, link, damage or launch handler (Apply() redraws on window close), none at world or map generation, so all are [now].</summary>
        private static bool Group(Listing_Standard list, string title, RimMandrake.Shared.SettingScope scope, string[] names, string tagOverride = null)
        {
            bool searching = !string.IsNullOrWhiteSpace(searchQuery);
            if (searching)
            {
                bool hit = RimMandrake.Shared.SettingsKitCore.Matches(title, searchQuery);
                foreach (string n in names) if (!hit && RimMandrake.Shared.SettingsKitCore.Matches(n, searchQuery)) hit = true;
                if (!hit) return false;
            }
            bool open = searching || !collapsedSections.Contains(title);
            Text.Font = GameFont.Medium;
            if (list.ButtonText((open ? "- " : "+ ") + title))
            {
                if (!collapsedSections.Remove(title)) collapsedSections.Add(title);
            }
            Text.Font = GameFont.Small;
            if (!open) return false;
            list.Label((tagOverride ?? RimMandrake.Shared.SettingsKitCore.ScopeTag(scope)) + (tagOverride != null
                ? " changes take effect the next time the game starts or loads"
                : scope == RimMandrake.Shared.SettingScope.NewMapsOnly ? " changes only affect maps (or planets) generated afterwards"
                : scope == RimMandrake.Shared.SettingScope.NextPulse ? " changes apply the next time it is rolled or offered"
                : " changes apply to what is on the map now"));
            RimMandrake.Shared.SettingsKitDrawer.ResetButton(list, () => ResetFields(names));
            return true;
        }
    }

    public class AerialLinesMod : Mod
    {
        public static AerialSettings Settings;

        // Harmony: GimmeSomeSlackMod.SettingsLoaded applies every [HarmonyPatch] in this assembly once, the aerial ones
        // included. Patching again here would double every patch.
        public AerialLinesMod(ModContentPack content) : base(content)
        {
            LegacyMigration.SettingsFiles(content);
            try { Settings = GetSettings<AerialSettings>(); }
            finally { GimmeSomeSlackMod.SettingsLoaded(); }   // Harmony applies once both settings files are loaded
        }

        /// <summary>B27: empty, so RimWorld lists no separate entry; drawn as a tab of GimmeSomeSlackMod's one window.</summary>
        public override string SettingsCategory() => "";

        public override void WriteSettings()
        {
            base.WriteSettings();
            AerialSettings.Apply();
        }

        public override void DoSettingsWindowContents(Rect inRect) => Settings.DoWindowContents(inRect);
    }
}
